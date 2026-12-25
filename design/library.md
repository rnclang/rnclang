# A scenario as a library

This document answers [#450](https://github.com/rnclang/rnclang/issues/450): how a program can run a scenario in its own process. The rules are in [spec/library.md](../spec/library.md). Here are the reasons and the trial.

## 1. Result

- **One shared library for one scenario, with one exported symbol.** The symbol gives a table of six functions.
- **JSON crosses the interface**, with the forms that a program has already: the argument file, the description, the event stream and the output.
- **The host gives everything**: arguments, secrets and options. The library reads no source of its own, writes no record and asks nobody.
- **The process belongs to the host.** The library changes nothing of it.
- **Version 0.** Nothing is promised before the language is stable, and there are no wrappers for other languages now.

## 2. The decisions

| Question of the issue | Decision | Reason |
|---|---|---|
| Form of the build | A shared library and a header | Two static libraries in one program have the same symbols of the runtime. A shared one hides them, so two libraries can even have two releases of the runtime |
| Several scenarios in one library | No | A host can load several libraries. One runtime for several scenarios saves space, and can come later with more symbols of the same form |
| Values | JSON | One set of functions for every scenario. Structures would change with each parameter, and a host in Go or Python would need them translated. The cost is one parse for each run |
| Secrets | A list of names and values | The value is bytes, and JSON has none. A secret in the arguments would also stand in one text with values that may be shown |
| Who erases a secret | Each side its own copy | The library cannot know what the host still needs |
| Events | One callback that the run waits for | A queue would need a limit and a rule for a full queue. A host that wants one puts the event into its own |
| Cancellation | A function for every thread | It is what the first and the second signal do for a program. It takes a lock, so a signal handler cannot call it |
| Faults of the runtime | They end the process | Unwinding needs its tables in the runtime and in the code of every scenario, and a host that goes on after a broken invariant has a run in an unknown state |
| Functions of the host | Left out | It is the same question as native operations of packages ([extensions.md](extensions.md)): a contract, a check, and what a dry run does. One answer should serve both |

## 3. The trial

A library was made by hand from the compiled scenario and a version of the runtime with the functions of the specification. A program in C ran it on macOS 27, on Ubuntu 24.04 with glibc and on Alpine 3.22 with musl, all on arm64.

The scenario has a secret, a process that gets it, a process that does not read 1 MB of its input, a group with `always`, a `sleep` and an output.

| What was tried | macOS | glibc | musl |
|---|---|---|---|
| Two runs one after the other, with events and the output | Works | Works | Works |
| A wrong argument, a missing secret, an unknown option: status 2 and no event | Works | Works | Works |
| `cancel` from inside `event`: `RCL5004`, and `always` runs | Works | Works | Works |
| `SIGINT` to the process in a run: the handler of the host gets it, and the run goes on | Works | Works | Works |
| 8 threads with 5 runs each at the same time | 40 of 40 | 40 of 40 | 40 of 40 |
| Afterwards the actions of `SIGINT`, `SIGPIPE`, `SIGTERM` and `SIGCHLD` and the signal mask | As before | As before | As before |
| Two copies of the library, loaded with `dlopen`, that run at the same time | Works | Works | Works |

The library exports one symbol. Without its symbol table it has 2.9 MB on Linux. It needs the C library and `libgcc_s`.

## 4. What the trial found

These things are right for a program and wrong for a library. The runtime needs a second form of them:

- **It forbids core dumps for the whole process.** On Linux it sets the attribute `dumpable` to 0, which also keeps a debugger away. On macOS it sets a limit.
- **Its messages name the command line**, as in `give it with --name`.
- **A dry run writes its report where the output belongs.**
- **Threads can end after the run.** On macOS one of them was there when `perform` returned, and gone half a second later. A call that hangs in the system cannot be ended at all. So the specification promises less than the first draft, and a host does not unload a library.

The runtime for Linux is built for musl today. A library needs the C library of its host, so a build for glibc needs a runtime of its own.

The work goes on in [runtime#358](https://github.com/rnclang/runtime/issues/358) and [runcil#707](https://github.com/rnclang/runcil/issues/707).
