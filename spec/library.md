# A scenario as a library

This document is normative for a tool that builds a scenario as a library. It belongs to [language.md](language.md), language version 1. A tool can leave this form of a build out. How it is told to make one is its choice. [design/library.md](../design/library.md) has the reasons and a trial.

A library holds one scenario. Another program, the *host* of this document, links or loads it and runs the scenario in its own process. The scenario is the same source as for a program. It cannot find out which of the two it is.

The interface has a version of its own. This is version 0: a later release of a tool can change it without keeping the old form.

## 1. What a tool writes

A tool writes two files:

- a shared library, which holds the runtime and the scenario and exports one symbol,
- a header for C, which declares the symbol and the types of section 2.

The library has a name, an identifier of C. The symbol is `<name>_library`. A tool takes the name from the name of the file that it writes, without `lib` and the ending. A name that is no identifier of C is an error of the command line (status 2). The name `runcil` is one as well.

Because no other symbol is visible, a process can hold several libraries, and each of them its own release of the runtime.

A library works with one C library. For Linux that is glibc or musl. A tool says in its documentation which one it builds for, and which release of it or of macOS a library needs.

## 2. The header

```c
#ifndef RUNCIL_LIBRARY_VERSION
#define RUNCIL_LIBRARY_VERSION 0

#include <stddef.h>
#include <stdint.h>

/* length bytes. Each can be zero, and no zero is needed after them. */
typedef struct runcil_text {
    const char *bytes;
    size_t length;
} runcil_text;

typedef struct runcil_secret {
    runcil_text name;
    runcil_text value;
} runcil_secret;

typedef struct runcil_request {
    runcil_text arguments;
    const runcil_secret *secrets;
    size_t secret_count;
    const runcil_text *options;
    size_t option_count;
    void (*event)(void *context, runcil_text event);
    void *context;
} runcil_request;

typedef struct runcil_run runcil_run;

typedef struct runcil_library {
    uint32_t version;
    runcil_text (*describe)(void);
    runcil_run *(*create)(const runcil_request *request);
    int32_t (*perform)(runcil_run *run);
    void (*cancel)(runcil_run *run);
    runcil_text (*result)(const runcil_run *run);
    void (*destroy)(runcil_run *run);
} runcil_library;

#endif

const runcil_library *site_library(void);
```

The last line is that of a library with the name `site`. The rest is the same in the header of every library of this version, so a host can include several.

`version` is `RUNCIL_LIBRARY_VERSION` of the tool that built the library. A host compares it with that of the header before it reads another field. This matters for a host that loads the library while it runs.

## 3. The functions

| Function | Result |
|---|---|
| `describe` | The object that the option `--describe` of a program prints ([tool.md](tool.md), section "Description"), with the options of section 4 in `options`. The text belongs to the library and stays valid |
| `create` | A run that has not started. It copies the request with its texts and arrays, so the host can release them at once. It does not copy what `context` points to: that stays valid until `perform` has returned. The result is never null |
| `perform` | Runs the scenario and returns when the run has ended. The value is the exit status that a program would have ([tool.md](tool.md), section "Exit status") |
| `cancel` | Cancels the run as the first signal cancels a program ([tool.md](tool.md), section "Cancellation"). A second call ends the cleanup at once. The function does not wait |
| `result` | The result of the run (section 6). The text belongs to the run and is valid until `destroy` |
| `destroy` | Releases the run. A null pointer is allowed |

- A run is performed once. A second call of `perform` runs nothing and returns the status of the first.
- `cancel` can be called on every thread between `create` and `destroy`, also while `perform` works, before it and after it. A run that was canceled before `perform` performs no step.
- `cancel` is not for a signal handler. A host that wants to cancel on a signal calls it on a thread.
- The other functions of one run are called one at a time. Before `perform` has returned, `result` is an empty text, and `destroy` is an error of the host.
- Runs do not know each other. A host can perform several at the same time, of one library or of several.

## 4. What the host gives

- **`arguments`** is an argument file in JSON ([tool.md](tool.md), section "Argument file"). An empty text is a run without arguments.
- **`secrets`** are the values of the secrets of the scenario by their names. A value is taken as it is, without a line break removed. For a secret of the type `string` it is UTF-8. This is the only source: the library reads no variable `RUNCIL_SECRET_…` and asks nobody. The library erases its copies when the run has ended. The host erases its own.
- **`options`** are options of a program, each written as on its command line in one text with its value, such as `--tags=config`. The list `options` of the description names those that this library takes, by the rules of [tool.md](tool.md), out of this table:

  | Option | Note |
  |---|---|
  | `--dry-run`, `--exit-code` | |
  | `--tags`, `--skip-tags`, `--run-handlers` | |
  | `--run-label`, `--otlp` | |
  | `--reconnect-timeout` | |
  | `--inventory`, `--limit`, `--forks`, `--max-failures` | `--inventory` names a file. The value `-` is an error, because a library does not read the standard input |
  | `--verbose` | The events have the output of processes |

  The other options of a program say where it reads and writes. A library has its interface for that.
- **`event`** gets the events of the run (section 5). A null pointer is a host that wants none.

`perform` checks the request: a name in `secrets` that the scenario does not declare or that stands twice, a secret that is missing, an option that is not in the table, and arguments that do not fit. If one of them is wrong, it runs nothing and returns 2, and the result has the messages.

## 5. Events

The library calls `event` for every event of the run, with `context` and one line of the event stream ([events.md](events.md)) without its line feed. The text is valid until the function returns.

- The calls come one after the other, in the order of the stream. They can come from different threads, and none of them has to be the thread of `perform`.
- The run waits for the function. A slow function makes a slow run.
- Inside the function a host can call `cancel`. It cannot call another function of the same run.
- The last event is `end`. No call comes after `perform` has returned.
- The function returns normally. It does not end its thread, and nothing like an exception or a `longjmp` leaves it.

## 6. The result

The result is one JSON object in UTF-8:

| Field | Value |
|---|---|
| `status` | What `perform` returned |
| `output` | The output of the scenario, as a program writes it. Absent without an output, after a run that failed and after a dry run, whose report is in the events |
| `end` | The event `end` ([events.md](events.md), section 6), with the error of a run that failed. Absent if nothing ran |
| `messages` | What was wrong with the request, for a person: a list of texts. They name parameters, secrets and options, and no command line. A text of `options` that does not start with `--` can be a value, so a message gives its place and not the text. Absent if nothing was wrong |

```json
{"status": 0, "output": {"release": "1.4.2"}, "end": {"version": 1, "event": "end", "time": "2026-12-25T09:30:12.418Z", "status": "success", "duration": "12.4s"}}
```

A sensitive value is in none of them. The rules for events and for the output of a program hold ([secrets.md](secrets.md), section 7).

## 7. The process of the host

A library is a guest. It does not do what a program does with its own process:

- **Signals.** It changes no handler and no signal mask of a thread of the host. The threads of the library block every signal that can be blocked, so a signal of the process reaches the host. A write to a pipe or a socket that nobody reads is an error of that write, and no `SIGPIPE` reaches the host.
- **Standard streams.** It reads none of them and writes to none, apart from the text of a fault (below). The text of `message` is in the events.
- **The terminal.** It opens none, and a `prompt` works as in a program without a terminal ([operations.md](operations.md), section 5.1). A process that a scenario starts, such as `sudo`, can still open the terminal of the host.
- **The environment.** It changes no variable. Processes that a scenario starts get the environment of the host, so a host does not keep secrets there. The host changes no variable while a run works.
- **The working directory.** It does not change it. A relative path of the scenario starts at the working directory of the host.
- **Files of the tool.** It writes no record of the run ([tool.md](tool.md), section "The record of a run"). A host that wants one keeps the events.
- **Threads.** The steps run on threads of the library, so the size of the stack of the thread that calls `perform` does not matter. When `perform` returns, no step works any more. A thread can still be ending then, and one that hangs in a call of the system, such as a read from a file server that does not answer, stays until that call returns. Such a thread calls nothing of the host.
- **Memory.** What the library has allocated, the library releases. No pointer goes to `free` of the host.
- **Limits and attributes.** It changes no limit and no attribute of the process. A program turns off core dumps before its first step, because its memory can hold a secret. A host does this itself, or decides against it.
- **Faults.** A failure of the scenario is a result. A fault of the runtime itself, such as a broken invariant or no memory, ends the process with `SIGABRT`, as it ends a program, and its text goes to standard error. It never unwinds into the host. A host that cannot accept this starts the scenario as a program.

A host keeps three rules in return:

- It waits only for child processes that it started: no `waitpid` for any child, and no `SIGCHLD` with the action `SIG_IGN`. Else a run cannot learn how its processes ended.
- After `fork` the child calls no function of a library before `exec`.
- A host that loads a library while it runs does not unload it.

A run in a library works on the machine of the host, with the rights of its process. A scenario is code: a host performs only a library that it trusts.

## 8. What is left out

- **A static library.** Two of them in one program have the same symbols of the runtime. A shared library avoids that.
- **Structures for the parameters and the output.** They would change with each parameter, and a host in another language would need them translated. JSON is one form for every scenario.
- **Operations of the host.** A scenario cannot call a function of the host. It needs a contract for such an operation, as the packages of [design/extensions.md](../design/extensions.md) do, and both should have one form.
- **Wrappers for other languages.** They can be built on this interface.
