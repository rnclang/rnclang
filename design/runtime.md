# The Runcil runtime

The runtime is a Rust library in the repository `rnclang/runtime`. It performs scenarios. `runcil build` links it into every program as bitcode ([architecture.md](architecture.md), section 7), and `runcil run` executes such a program. `runcil` itself does not load the runtime. It links one crate of it, the value library, to fold constants.

This document is not normative for the language. What a runtime must do is defined in `spec/`. [backends.md](backends.md), section 4, lists the documents.

Facts that were measured are marked **Measured**.

## 1. Decisions

| # | Decision |
|---|---|
| 1 | One engine performs steps, in a built program. `runcil run` executes a built program, so there is no second place where a scenario runs. The engine has one execution path. A mode with two cases decides what "perform" means: a run or a dry run |
| 2 | The engine is blocking code on threads of the operating system. It has no async runtime |
| 3 | `local` is written against the operating system. `ssh` and `sudo` share one implementation that drives a POSIX shell on the machine |
| 4 | SSH is the crate `russh`, with `ring` for cryptography. It is the only part of the runtime that uses `tokio`, on one thread |
| 5 | Network operations use a client inside the program: `rustls` on `ring`, with the root certificates of Mozilla compiled in. The connection starts from the machine of the session; through `ssh` it is a forwarded connection. No machine needs `curl`. This is the owner's decision |
| 6 | Omit every runtime component that the compiled program provably cannot use ([architecture.md](architecture.md), section 4.4). Operations, functions and session types already use direct symbol references |
| 7 | The composed operations are not in the runtime. They are Runcil modules in `std/` of the specification repository |
| 8 | A program with one `message` stays below 2.2 MB, one with network steps below 2.9 MB, and the installer with SSH and sudo at or below 4.5 MB. CI must check both link modes (see [the SSH check](https://github.com/rnclang/runcil/issues/818)). Every program has the client for HTTPS, because every program has `--otlp` (section 10) |
| 9 | Every run writes a record of what it did to a default place, line by line while it goes on. Nothing continues from a record: a run that failed is run again |
| 10 | Nothing waits forever for a machine. Every operation has a deadline by default, except `sleep`, which ends by itself, and the two prompts, which wait for a person. A connection is opened with three tries of 30 seconds each, and a machine whose connection was lost is waited for up to `reconnectTimeout`, and a process on another machine is ended when its deadline passes |
| 11 | Every sequence of steps is one kind of table, and one function of the engine runs it: the steps of a scenario, a group, a hook, a case, a handler and a module. A frame is written by one thread (section 13) |
| 12 | Every session is a row of one kind of table, whatever its type. One function of the engine opens it, verifies its system and closes it, and a session type implements one try to open (section 13.14) |

## 2. The repository

| Crate | Job |
|---|---|
| `rcl-value` | The value library: values, operators, standard functions, template services. No input or output, no dependency on the rest. It is the one crate that `runcil` links, for constant folding |
| `rcl-rt` | The rest of the runtime. It depends on `rcl-value` |
| `rcl-rt-pack` | A static library that exports the C interface. Building it gives the bitcode of a pack |
| `rcl-spec` | Fetches and verifies the pinned data of the specification ([architecture.md](architecture.md), section 2.3). A build tool; `rnclang/runcil` uses it too |
| `xtask` | Builds packs: bitcode, native objects, the interface files, the manifest |

Modules. The first four are the crate `rcl-value`; the others are `rcl-rt`.

| Module | Job | Uses |
|---|---|---|
| `value` | The value type, strings, lists, maps, records, type descriptions, the typed JSON notation | |
| `ops` | Operators: arithmetic, comparison, equality, order, presence, `in`, `is` | `value` |
| `func` | The standard functions, one submodule for each group: text, regular expressions, collections, maps, conversion, JSON, YAML, versions, quoting, encoding | `value` |
| `text` | Templates at run time: fragments, sections, margins | `value` |
| `engine` | Sequences, one execution of a step, policies, repetition, groups, selection, handlers, hooks, sessions and targets, deadlines, cancellation, modes | `value`, `event`, `host` |
| `host` | The interface of a machine, and its types: requests, results, failures, channels | `value` |
| `host::local` | The machine of the program | `host` |
| `host::posix` | A machine behind a channel that runs `sh`: the scripts, the framing, the parsing of answers | `host` |
| `host::ssh` | The SSH transport for `posix` | `host::posix`, `russh` |
| `host::sudo` | A wrapper around any machine | `host::posix` |
| `op` | The primitive operations: `message`, `sleep`, `fail`, `prompt`, `random.string`, `exec`, `file`, `fs.*`, `http.*`, `net.*` | `engine`, `host` |
| `net` | The HTTP client: requests, redirections, proxies, TLS, trust (section 6) | `host`, `rustls` |
| `event` | The events, the two sinks (text for a person, JSON lines), and the record of a run | `value` |
| `otlp` | A third sink, only with `--otlp`: it makes spans and log records of the events and sends them ([otlp.md](../spec/otlp.md)) | `event`, `net` |
| `secret` | Buffers that are wiped, the sources of secrets | |
| `cli` | The command line of a scenario: options from the parameter table, the argument file, the inventory options, help, exit statuses | `value`, `secret` |
| `abi` | The exported C functions. Thin wrappers around the modules above | all |
| `world` | The scripted host of the conformance protocol. Only in the `test` variant of a pack | `host` |

Rules:

- Nothing maps a name to an operation, a function or a session type at run time. Such a table would keep all of them in every program. A test builds a sample program and fails if a symbol of an unused operation is in it.
- `rcl-value` uses no process, no file, no socket and no clock. A test of its dependency list holds this. It is what makes the crate safe to link into the checker.
- No module uses a global. The engine gets its clock, its event sink and its session providers as parameters. This is what lets a test and the scripted host replace them.
- A change of an exported function changes the number of the interface, unless it only adds a function.

### 2.1. Crates from outside

| Crate | For | Notes |
|---|---|---|
| `libc` | Owners, groups, signals | |
| `saphyr-parser` | YAML: `yaml.decode`, the argument file, the inventory file | Confirmed. Pure Rust, MIT or Apache 2.0, one dependency. **Measured**: 33 KB in a static program. It gives events; the runtime builds values from them by the rules of `values.md`, and writes YAML itself. `runcil` reads its own YAML files with the same crate |
| `regex-lite`, or an engine of our own | Regular expressions | Section 10 |
| `sha2` | `sha256`, the digest of a download | |
| `russh`, `tokio` | `ssh` | Section 4.4 |
| `ring` | Cryptography for `ssh` and for TLS. Its C and assembly are in `rt-native.a` | One library for both |
| `rustls`, `webpki-roots`, `httparse` | The HTTPS client | Section 6 |

Each is behind one module, so that it can be replaced. `cargo deny` has an exception for the crate `webpki-roots` alone: `CDLA-Permissive-2.0`, the license of the certificate data. The list of allowed licenses stays as it is. `rnclang/runcil` has the same exception, because it downloads with the same crates.

## 3. The engine

### 3.1. Tables in, events out

The engine reads step tables. A table row has the operation, the position, and a function for each expression of the step. The LLVM backend writes the tables as constants of the program. A unit test of the engine builds them by hand, with closures in the place of generated functions.

A step that holds a sequence, such as a group or a step with a hook, names the table of that sequence in its row. Section 13 defines these tables and the frames of their names.

The engine publishes results into frames and reports events to a sink. It returns the status of the run, its error and its output.

### 3.2. One execution path

`spec/execution.md`, section 2, lists the steps of one execution. The engine has them once, in that order:

1. Guard.
2. Title.
3. Policies.
4. Arguments, and limits of the contract.
5. Tries, with waits, the deadline and `failedWhen`.
6. `changedWhen`, the output.
7. `on failure`.
8. `always`.
9. Publication.

An operation, a module invocation and a group go through the same nine steps. They differ in step 5, in what a try performs (section 13.6).

Everything that differs between a run and a dry run is in one place, the mode. It has two cases, and it is not a place for more.

| Question to the mode | Run | Dry run |
|---|---|---|
| Perform this operation, compare it, or leave it out? | Perform | By the capabilities of its contract |
| What does a left-out operation publish? | | The result of `dry-run.md`, section 5 |
| Does this failure end the run? | By the policies | Not after left-out work |
| What happens with an unknown value at this place? | Cannot occur | The table of `dry-run.md`, section 3.3 |

The Go engine had about 22 branches for dry runs in its main state machine. Here the state machine asks the mode and has no branch of its own. The first design had a third case, the resumed run. The owner dropped it ([architecture.md](architecture.md), section 10.2).

A try can still end with the outcome `unknown` inside a run: after a deadline, a cancellation or a lost connection. The engine decides from the outcome whether a failed try is tried again, and the author gives only the number of tries and the wait ([spec-review.md](spec-review.md), section 5.7):

| Outcome of the failed try | Tried again, if tries are left |
|---|---|
| `notStarted`, `completed` | Yes |
| `unknown` | Only if the operation is safe to repeat: its contract says so, it is `readOnly` or a `probe`, or it has `creates` or `removes` |

The wait between two tries is `delay`, always the same. The first design had four more policies for this (`backoff`, `maxDelay`, `retryOn`, `recovery`); they are gone.

### 3.3. Operations

An operation implements one interface: perform, with a context and bound arguments, giving a result or a failure. An operation that has a form for a dry run implements a second function, compare.

The facts that the engine needs about an operation come from a constant next to its code, and that constant is generated from the contract file: the argument names, which sinks are protected, the capabilities, the value of `changed` after a success, whether it is safe to repeat. The engine has no list of operation names.

`sh` and `probe` are forms of `exec`: their contracts have the key `formOf` (`spec/contracts/README.md`). They reach the runtime in two ways.

- `sh` is no operation of the runtime. The checker turns it into the `exec` of `operations.md`, section 3.7, and the plan holds that `exec`. The runtime has no symbol for `sh`.
- `probe` has an operation of its own in the runtime, `rcl_op_probe` (rnclang/runtime#133). A plain `exec` cannot accept every exit code, and its result has no field `ok`, so the checker cannot turn a probe into one. The plan keeps the operation `core/exec` with a field that names the form, `probe` (rnclang/runcil#328). The generator calls `rcl_op_probe` for that form; `abi.json` lists the symbol as `core/probe`. The operation performs the `exec` with `readOnly: true`, accepts every exit code, and adds `ok` by `operations.md`, section 3.8.

Events name a form by the operation of its `formOf`. The constant of `rcl_op_probe` carries `exec` from its contract, so the `started` and `finished` events of a probe name the operation `exec`, as the `world` and the `calls` of a run case do (`conformance/README.md`).

### 3.4. The record of a run

Decision, by the owner: every run writes a record, without an option. It is an audit log: who ran what, where, with which arguments, how it ended and what it changed. Nothing continues from it.

| Part | Decision |
|---|---|
| The place | The directory that `--history` or `RUNCIL_HISTORY` names. Otherwise `$XDG_STATE_HOME/runcil/history`. Otherwise, for root, `/var/lib/runcil/history` on Linux and `/var/db/runcil/history` on macOS; for every other user, `~/.local/state/runcil/history` |
| Turning it off | `--no-history`, or `RUNCIL_HISTORY=off` |
| The file | One file of JSON lines for each run, named by its start time and its id. Only the owner can enter the directory and read a file |
| When | A line is appended when it is known, with one write, while the run goes on. The file is made durable once, at the end |
| The first line | The id; the program, with the digests of its sources; the arguments, as events show them; the user and the machine; the start time |
| A line for a step | Each step that changed something or failed: position, title, operation, machine, status, and the code of a failure |
| A line for a handler | Each handler that was notified and did not run, with its machine |
| A line for a host | In a run over an inventory: the outcome of each host |
| The last line | The status, the exit status, the end time, and the count of steps by status. A run that was killed has no last line |
| Secrets | Redacted by the marks of the tables, as in events |
| Old records | When a run ends, it removes the records that are older than 90 days. `RUNCIL_HISTORY_DAYS` sets another number, and 0 keeps all |
| A dry run | Writes no record |
| A failure to write | A warning on standard error. The exit status of the run does not change |

- The record is needed most when the program that runs the scenario dies: a kill, a lack of memory, a terminal that is lost. The lines that were written are then in the file. Terraform began to save its state during an apply for this reason, in version 1.5.
- The cost is one small write for a step that changed something. A step that changed nothing writes no line. Nothing is flushed to the disk after a line: a line survives the death of the program without that, and only a loss of power can lose the last lines.
- The record is not a journal for a resume. It holds no result and no value, so nothing can be continued from it.
- Root has a place of its own, so that a run under `sudo` leaves no file of root in the home of a user.
- `run.id` is the id of the record, and `run.started` is its start time.
- `runcil history` reads the directory. It shows a record without a last line as `running`, with the steps that it has.

## 4. Machines

### 4.1. The interface

A machine runs processes and holds files. Every session type implements this, and nothing more:

| Call | Does |
|---|---|
| `exec` | Starts a program with arguments, environment, working directory and input. Gives the exit code or the signal, and the two outputs. Can be ended |
| `stat`, `list` | Describe a path or the entries of a directory |
| `read` | Opens a file and gives a reader |
| `write` | Makes a file have a content, owner, group and mode, replacing it in one step, with the `validate` and `backup` of the operation. Says whether it changed anything, and returns the warnings of section 6. Can only compare |
| `directory` | Makes a directory exist with an owner, group and mode, and creates the directories on the way. Says whether it changed anything |
| `remove` | Removes the entry at a path if it is of the kind that the call names: a regular file or a symbolic link, or an empty directory. Another kind is `RCL5203`. Says whether something was there |
| `link` | Makes a symbolic link |
| `create` | Creates a file with a content, owner, group and mode that nothing had the path of: a new file in the directory of the path, then a hard link to the path. Gives the content of the file that has the path instead, if there is one, also when another run made it first |
| `name` | The name of the machine for events |
| `kernel` | The name of the kernel of the machine, for a session type whose contract names its own profile. The engine compares it with the profile of the session at each opening (`sessions.md`, sections 1.3 and 4.2) |
| `connect` | Opens a TCP connection from the machine to a host and a port. Gives a channel of bytes. Can be ended |
| `settings` | Says, once for a session, which proxy the environment of the machine names and which certificates it trusts (section 6) |
| `bootId`, `reboot` | For the operation `reboot` (`operations.md`, section 5.3): reads the value that the system makes new at every start, and starts the restart of the system without waiting for it |

Every call that reaches the machine takes the limits of its try: the deadline and the cancellation of the run. When one of them comes first, the call fails with `RCL5003` or `RCL5004`. Behind a shell, the machine is asked to end the process of the call, as section 4.3 says, and the call does not wait for that end.

The operations `file`, `fs.*`, `directory` and the others are written against this interface once. `spec/operations.md` defines their results for every machine.

Four calls hold rules of the operations, because the order of the steps and the kind of the entry belong to the result of an operation (`operations.md`, chapters 4 and 5):

- `write` takes `validate` and `backup`. Both are steps between the creation of the new file and the rename (section 6), so an operation cannot do them before or after the call.
- `directory` is a call of its own. The operation `directory` (`operations.md`, section 4.7) creates a directory that only the user of the session can use, then sets its owner and group, then its mode. For an existing directory, `mode` compares the lowest nine bits and `fullMode` compares all twelve permission bits. When it changes a directory with `fullMode`, the operation checks those bits again with `fs.stat` because the system can silently drop a special bit. No other call creates a directory, and `write` is about files.
- `remove` takes the kind that it may remove: a regular file or a link for `file` with `state: "absent"`, an empty directory for `directory` with `state: "absent"`. Each operation fails with `RCL5203` on another kind, so the kind is checked in the call that sees the entry.
- `create` makes the file of `random.string` with `path` (`operations.md`, section 5.2). The hard link is the step that fails when another run made the file first, and the call then reads that file, so two runs agree on one value. `write` replaces a file, so it cannot do this. The call never replaces a file and never changes one that exists. A machine without it fails the operation with `RCL5006`.

A failure carries `changed`: `false`, unless the call made a change before it failed (`operations.md`, chapter 4). `write` sets an owner, a group or a mode in place, the owner and the group first, when only they differ; if the mode then fails, the owner has changed. `directory` can create the directories on the way and then fail on the owner. A write through a new file fails only before the rename, and its failure carries `false`, also when the copy for `backup` was made (`operations.md`, section 4.2).

### 4.2. `local`

Written against the operating system: `std::process`, `std::fs`, and `libc` for owners, groups and signals.

- It needs no shell, except for the operation `sh`.
- An owner or a group is a name or a number. A name is looked up in `/etc/passwd` or `/etc/group` first. Then, on Linux, with `getent` if the machine has it: a static program has no other name service. On macOS, with `getpwnam_r` or `getgrnam_r` of the system library. macOS has no `getent`, and its users are in its directory service, not in `/etc/passwd`. A program for macOS links `libSystem` ([architecture.md](architecture.md), section 4.1), so it can ask the directory service. Without this, `owner` with the name of a user of the Mac fails.
- `connect` resolves the name and tries each address in turn, with a limit for each, so that an address without a route does not use up the whole time. **Measured**: a plain connection to a name waited more than 90 seconds on an IPv6 address that had no route.

**A file system that hangs.** A file system can stop answering, such as one on a network whose server is gone, and nothing can end a system call that waits for it. So another thread, the helper, makes the calls on files and starts the processes: the working directory, the directories of `PATH` and the program can be on such a file system too. The calling thread waits for the helper and looks at the limits of the try (rnclang/runtime#234).

- When a limit passes, the helper takes no further step. It has one second to say how far it got, and a call that is only slow then fails like every other one: the target is as it was, and the new file is gone.
- After that second the calling thread gives the call up. It fails with `RCL5003` or `RCL5004` and the outcome `unknown`, and `changed` is `null` if the call can change something. The message names the path and says that the call is still in the kernel.
- The step that hangs can still be done when the file system answers again. No step comes after it, so a new file whose flush hung never takes the place of its target. A process that starts that late is ended with `SIGKILL` at once.
- The program does not wait for the helper when it ends. If the program ends first, a new file next to the target can stay. A call that not even `SIGKILL` ends keeps the process of the program in the system until the file system answers.
- A helper that is done waits for the next call. One that hangs is not used again, and the next call gets a new one. **Measured** on macOS (arm64): `lstat` takes 1 µs, 5 µs through a helper that waits, and 18 µs with a new thread for each call.
- The files that the program reads and writes for itself are not covered: its arguments, the inventory and the record of the run.

### 4.3. `posix`: a machine behind a shell

`ssh` and `sudo` reach a machine through a channel that starts a command and connects its input and outputs. Everything else is shared.

The code has two names for this (rnclang/runtime#142). A `Transport` is the way to start commands on a machine, which is what this section calls the channel of a machine. A `Channel` is one command that runs: its input, its two outputs, and its end or the loss of the connection. `sudo` is a transport over another transport (section 4.5), and section 13.19 says how a session type provides one.

- Each call is one start of `sh`. Its command line is a fixed bootstrap. The script for the call, the environment and the input follow on standard input.
- No value is ever part of a command line. This is the rule of `sessions.md`, and the bootstrap is how it is met.
- The answer is framed by a mark that is random for each call. Text that a login or `sudo` prints before the mark is ignored.
- The scripts find the program in `PATH`, tell "not found" from the exit code 127, and report a failure as a record that the runtime parses. Messages of the system are never parsed.
- A file is written with `cat` into a new file next to the target, which then takes its place with `mv`. `create` writes its new file in the same way and links it to the path with `ln`, which fails if something has the path. A file is read with `cat`. A directory is made with `mkdir`, `chown` and `chmod` in one script, in the order of section 4.1.
- When a deadline passes or the run is canceled, the machine starts one more `sh` through its channel. It sends `TERM`, and `KILL` five seconds later. On macOS it sends `STOP` to a group right before `KILL`, as on `local`, but not below `sudo`. The operation fails at once and does not wait for this. Closing the channel alone is not enough: a server need not end the process then. "Ending a process" below says what gets the two signals.
- The scripts use only the programs that `sessions.md`, section 5.3, lists. A test reads the scripts and fails for a program that is not on the list.
- The scripts are text resources of the crate, with a test for each against real shells: `dash`, `bash`, and the shell of BusyBox.

This design is taken from the Go engine, where it passed the run cases and tests against a real server.

**Ending a process.** The two signals go to a process group, so that what the program started ends with it. For this the shell of the script must lead a group. Job control does not give one: it needs a terminal, and a call has none. **Measured**: without a terminal, dash (Debian 12, Ubuntu 24.04) and the shell of BusyBox (Alpine 3.20) answer `set -m` with "can't access tty; job control turned off" and go on without it. bash keeps it. The first design used `set -m`.

The bootstrap takes two steps before it reads the script, so no value reaches a command line:

1. It tests with `kill -0 -$$` whether its shell leads a group. A channel can start the shell that way. OpenSSH runs every command in a session of its own, and a login shell that replaces itself by the command hands the lead to it. **Measured**: through OpenSSH 9.2 on Debian 12, the shell leads its group when the login shell is bash. It does not when the login shell is dash, and never under `sudo` 1.9.13. On macOS 27, `zsh -c` and `bash -c` replace themselves by a single command in the same way.
2. If the shell leads no group and the machine has `setsid`, the bootstrap replaces itself by `setsid sh` with the same fixed text. The shell then leads a new session and a new group, and it keeps its process id, so the channel still reports the exit code or the signal of the program itself. A shell that already leads a group must not take this step: `setsid` would start a child and end at once.

The shell then reports its process id, and whether it leads a group, before the script runs.

| The shell | `TERM` and `KILL` go to |
|---|---|
| Leads a group | The group: the process, and what it started that did not leave the group |
| Leads none: the machine has no `setsid`, and the channel did not start the shell as a leader | The process alone. What it started can go on, and the message of the failure says so |

- The tools: `kill`, which is built into `sh`; `sleep`, for the five seconds; and `setsid`, the one tool that a machine can lack. `setsid` is part of util-linux and of BusyBox. **Measured**: the images `debian:12`, `ubuntu:24.04`, `fedora:41`, `alpine:3.20` and `busybox` have it, and `redhat/ubi9-minimal` does not.
- macOS has no `setsid`. Through `ssh` the shell leads its group by step 1. Under `sudo` on a Mac, only the process itself is ended.
- **Measured**: `kill -TERM -N`, with the group as a negative number, is the one form that the `kill` of dash, bash and BusyBox all accept. BusyBox does not accept `--` before the number, and dash needs it after `-s`.
- **Measured**: a group of four processes, one of them with a parent that had ended, was gone after one `kill -TERM -N`, in dash, bash and the shell of BusyBox, without a terminal.
- **Measured**: `STOP` and `KILL` to a group in which a `sudo` runs a command leave the same as `KILL` alone, on macOS 15.8 and with both kinds of `sudo` on Ubuntu. A `sudo` around the group is another case. It stops itself with its command, nobody wakes it, and it stays on the machine: on macOS in 1 of 10 rounds with no pause between the two signals, and in 10 of 10 with 0.3 s (rnclang/runtime#301). So a call below `sudo` sends no `STOP`.
- The machine waits until the script that sends the signals has started, not until it ends. If the deadline passes before the shell has reported, or the connection is lost, the machine can only close the channel.
- Rejected: a walk through the tree of processes with `ps`. It misses a process whose parent has ended, and three of the six images above have no `ps`. Also rejected: a shell that stays as the parent of the program, which the job control of bash would need. The channel would then report the exit code of that shell, and a program that a signal ended would look like one that ended with a code.

**A process that outlives its connection.** `sessions.md`, section 5.4, has the rules. The request of `exec` says that the machine keeps the process and for how long. The result then says what is known about a process that the engine lost, and `resume` picks it up through a new connection.

- The program runs below the shell of the call, not in its place. Each output goes through `tee` into a file of the directory of the call, and through `cat` to the channel. The shell waits for the program, writes the exit code into a third file, and prints it with the mark of the call behind both outputs. The third file exists from the start and gets its final name only with its content, so a full disk cannot hide the end of the program. So an output that ends without this line is not complete, and the exit code never comes from the channel.
- The runtime takes that line out of the output, also if it arrives in pieces. Then it sends one word on the input of the shell, and the shell removes the directory. Without the word, the shell waits for the time that the request gave and then removes it.
- The second call says how many bytes of each output the runtime has. It first tries to make the directory itself, and in it a file that must not exist yet (`set -C` of the shell). Only one of the two calls can make that file, so either the program has started or it never will. A second file says so to a third call, if this answer is lost too. The directory then stays for at least 20 minutes, because the first call can still arrive until TCP gives up, after about 15 minutes on Linux.
- `mkdir` alone does not tell which call was first. The one of uutils 0.10, on Ubuntu 26.04, also reports success if another process makes the directory at the same moment. Both calls then took it for theirs.
- The calls for one directory have numbers. A call goes on until it sees that a later one is there. So an older call that was held up on its way takes nothing from a later one.
- "No directory" is a proof only as long as the machine would still have it. A machine removes the directory of a program that has ended when nobody asks for it, and a laptop can sleep through that time. So the runtime takes the time of the call from `CLOCK_BOOTTIME` on Linux and `CLOCK_MONOTONIC_RAW` on macOS, which go on during sleep, unlike `Instant`. A call that is older than the machine keeps a directory has the outcome `unknown`.
- The second call skips the bytes that the runtime has with `dd`, and `cat` goes on from there. Both read the same open file. `tail -c +N` in the place of `dd` fails on Ubuntu 26.04: its `tail`, of uutils 0.10, leaves the position of the file at the start, so the output came twice.
- "No directory" can also mean that the system started again, because `/tmp` and `/dev/shm` are empty then. So the first call that keeps a process on a connection is preceded by one that reads what is new at each start of the system: the boot id and the start time of the first process on Linux, and `kern.bootsessionuuid` on macOS. If it differs after the loss, or if the machine has none, the outcome is `unknown`. **Rejected**: to take a missing directory as "did not start". `exec ["reboot"]` would run again.
- A process is known by its id and the time of its start, so an id that the system gave to another process does no harm.
- A machine need not notice that the connection is gone. `cat` then waits for a reader, the pipes fill, and the program stops at its next output. The second call ends this `cat`, the shell reads the rest of the pipe into nothing, and the program goes on. Its output is in the file.
- `tee` ignores the signals that end the program, so what the program prints at its end is not lost. A `tee` that fails, as with a full disk, removes a file that stands for "complete". The program does not notice it.
- The scripts are sent without their comments: a shell reads its input byte by byte.
- **Measured** on macOS 27 with a local transport: a call of `true` takes 16 to 19 ms, and 30 to 42 ms with keeping. The difference is the cost of the processes around the program. It does not grow with the distance to the machine.
- **Measured** with bash 3.2 to 5.3: a shell tells an end by a signal from an exit code only by its message, such as `Killed`. From 5.1 on, bash has no message in its POSIX mode, which it has under the name `sh`, as on RHEL 9. So the script turns this mode off around the program.
- **Measured** with bash 3.2, the `sh` of macOS: a subshell whose program cannot start ends without its trap, so the script looks at the interpreter of a script file before it starts it. And a line that the shell could not write into a closed pipe stays in its buffer and lands in the next file, so the shell writes the word `go` from a subshell.
- Rejected: `nohup` and `setsid` in the place of the shell that waits. Nobody would then write the exit code. Also rejected: `systemd-run`, which needs rights and is not on every machine.

Not part of the MVP: one long-lived helper per session in the place of one `sh` for each call. The real remedy for many round trips is to compile the part of a scenario that concerns one host and run it there. `runcil build` makes that possible; the design is a later step.

### 4.4. `ssh`

Decision: the crate `russh`, version 0.67 or later, with the feature `ring` and without its default features.

Reasons:

- It is a client library in Rust that is maintained and complete for this use: keys, the agent, passwords, exec channels, a connection through another connection, keep-alive.
- Keys and passwords stay in the memory of the program. Nothing is written to a file, and no other program must be installed on the controller.
- Its behavior is the same on every controller.
- A command or a stream that nobody reads holds up only its own channel. **Measured**: this needs version 0.67, which gives a channel new window when its data is read. Version 0.66 gave it as data came, and stopped reading the connection when one channel was full. A copy whose source and target shared a connection then stopped until its deadline (rnclang/runtime#181).
- **Measured**: a client that logs in and runs a command is a static program of 1.59 MB. That is 1.16 MB more than the base.

What it costs:

- **Measured**: `russh` 0.66.2 does not build without `ring` or `aws-lc-rs`. Both hold C and assembly. That code is not in the bitcode. The pack carries it as native objects in `rt-native.a`, built by the CI of the project for each target. A user notices nothing.
- It needs `tokio`. **Measured**: `tokio` with a single-thread runtime, processes and timers adds 90 KB.

How it is used:

- One background thread runs a single-thread `tokio` runtime. It starts when the first SSH session opens. The engine stays blocking: a call sends a task to that thread and waits for its answer.
- One connection for each session, one channel for each call. A server that refuses a channel because too many are open is asked again.
- Login tries the key, then the agent, then the password, as `sessions.md` says. Nothing is asked on a terminal.
- After the login, the session runs `uname -s` once through its channel, before any call of a scenario, and gives the output as `kernel`. The engine compares it with the name that the program holds for the profile of the session, and fails the opening with `RCL5307` if they differ. The checker puts that name into the plan with the session: the runtime has no table of profiles. `sudo` and `local` implement no `kernel`: a `sudo` session has the machine of its `via`, and a program runs on its build target.
- A connection is opened with up to three tries, with waits of one and three seconds. Only a machine that cannot be reached leads to a further try: a failure before the login changed nothing, so the try is always safe. A refused key or login is never tried again. There is no setting for this; the record `reconnect` of GDX is gone. After a connection was lost, the tries go on for `reconnectTimeout`, 5 minutes by default: a person who works from a laptop loses the network for longer than four seconds (rnclang/rnclang#442). Each try has the limit `connectTimeout`, 30 seconds. The engine makes the tries, for every session type, and `ssh` implements one try (section 13.18).
- A failure to connect says which kind it is: the name does not resolve, the machine refuses, it does not answer, the login is refused, or the key of the machine is not the expected one. For a key that differs, the message shows both fingerprints and the line of the file of known hosts.
- The key of the machine is always verified, against `hostKey` or against the file of known hosts. The runtime reads and writes that file itself, in the format of OpenSSH. Writes are done one after the other inside the program, and under a lock on the file between programs: with many hosts, first contacts add keys at the same moment.
- `via` opens the connection through a channel of the other session.
- `connect` opens a channel of the kind `direct-tcpip`. The server makes the connection, so it starts from the machine, and the machine resolves the name. A server that forbids this fails the operation with `RCL5306`.

Rejected:

| Option | Reason |
|---|---|
| The program `ssh` of the controller | Nothing to link, and it reads the configuration of the user. But it must be installed where the program runs, its options differ between versions, and a key or a password from a secret can reach it only through a temporary agent or a helper program. It can come later as a session type of its own, for people who want exactly their OpenSSH setup |
| `makiko` | **Measured**: it builds without C code. It is a small project, and its completeness for keys and the agent is not verified |
| `ssh2`, `async-ssh2-lite` | **Measured**: they bring `libssh2` and OpenSSL, both C libraries that would have to be built for every target |
| `russh` with `aws-lc-rs` | The larger of the two C dependencies, and it needs `cmake` |

### 4.5. `sudo`, and `sudo` over `ssh`

`sudo` wraps the transport of another machine (section 4.3): it starts `sudo` there and lets `sudo` start `sh`. rnclang/runtime#143 built it, and this section follows what it found.

- Without a password the command is `sudo -k -n -u user`. With one it is `sudo -k -S -p '' -u user`: `sudo` reads the password from its standard input and prints no prompt. The password is the first line of the input and never an argument.
- `-k` makes `sudo` ignore the credentials that it cached for the user, and it leaves the cache as it was. Without it, whether `sudo` asks depends on an earlier `sudo` on the machine. A wrong or a missing password would pass while the cache is fresh and fail later in the run. With it, such a password fails on every call, also on the first. The first design had no `-k`.
- A password that holds a line break, or that starts with `rclmark-`, cannot be the first line of the input: `sudo` would read a part of it, or a later reader would take it for the mark of a call (section 4.3). The session refuses such a password with `RCL5305` when it opens, before anything starts on the machine.
- With a password, a call sends the password line and the line with its mark, and holds the rest of its input back until the shell of the call has reported on its standard output. Only then has `sudo` accepted the password. A `sudo` that refuses it and asks again reads the mark and then the end of the input. It never reads a line of the script, whose values can be secret. The wait has the limit `connectTimeout`.
- `sudo` is tested once, when the session opens, with a password and without one. The test starts the shell of a call through `sudo`. Its whole input is the password line, or nothing. If `sudo` accepts, the shell reads the end of the input where it waits for its mark, and ends with the exit code 125 of the bootstrap. Every other end, and a test that does not end within `connectTimeout`, is `RCL5305`. A refused password fails at once, without the wait. If the connection below is lost during the test, the failure is `RCL5304`. A cancellation ends the test with `RCL5004`. The deadline of the operation that waits ends it too, and the engine gives the opening the code of that stop (section 13.20).
- If `sudo` refuses a call, the call fails with `RCL5305`, and the message holds what `sudo` wrote to its standard error.
- The password stays in a buffer that is wiped when the session ends (section 8).
- `sudo` over `ssh` is this wrapper around an SSH channel. `sudo` over `local` is the same wrapper around a local process. `sudo` over `sudo` is the wrapper twice: each layer puts its password line before the mark and passes the lines up to the mark. There is no code for a combination.
- A `sudo` that needs a terminal is not supported. `sessions.md` requires the opposite of the machine.
- `connect` is that of the machine below. The network of a machine is the same for all its users.
- `sudo` reads no system: its machine is that of the session below, so it gives no `kernel` (section 13.18).

### 4.6. Not built now: one run on a machine at a time

Two runs on one machine at the same time can fight over files and over the lock of the package manager. Ansible has no protection against this, and Puppet and Terraform have a lock. For Runcil it is a later issue: a lock on the target that lives as long as the session, so that a crash or a lost connection releases it, and a second run that fails at once and names the first. Until then, files are replaced in one step, and `package` waits for the lock of the package manager.

### 4.7. One test matrix

`local` and `posix` are two implementations of one interface. They must not drift.

A single set of tests describes the behavior of a machine: every call, with the edge cases of `operations.md` (a link to nothing, a file that is not text, a program that is not found, a working directory that does not exist, an owner that cannot be kept). The set runs against `local`, against `ssh` to a container, against `sudo` over `local` and against `sudo` over `ssh`, in CI.

## 5. Processes

- A process is started without a shell and without a terminal. Its input is a pipe that the runtime closes after the input, or at once.
- The runtime searches `PATH` itself, in the environment that the process gets, as `operations.md` requires.
- The process is the leader of a new session, and so of a new process group. A process that had only a group of its own could open `/dev/tty`. The system stops it at the first read there, because its group is not in the foreground, and nobody continues it. **Measured** on macOS 27.3: `ssh-keygen` with an encrypted key and `sh` with `read` stop with `SIGTTOU` and `SIGTTIN`. In a session of their own they fail at once.
- Two threads read standard output and standard error to their ends. If the tool asked for it, each piece is also reported as an `output` event.
- When the run is canceled or a deadline passes, the runtime sends `SIGTERM` to the group, waits up to five seconds, and sends `SIGKILL`. On macOS it sends `SIGSTOP` right before `SIGKILL`: the members of a group get a signal there one after the other, and a stopped shell cannot run its next command when its child is dead (`sessions.md`, section 5.1). The operation fails with `RCL5004` or `RCL5003` at once and does not wait for that. A process on another machine is ended through its machine, with the same two signals (section 4.3).
- Every operation has a deadline, also when the scenario gives none: the default of its contract, which is 10 minutes when the contract names none ([spec-review.md](spec-review.md), section 5.7). The one exception is a contract that says `timeout: none`. `sleep`, `prompt` and `prompt.secret` have it, so they have a deadline only when the step gives one with `policy.timeout`.
- An input from a stream is copied by a third thread, in pieces of 64 KiB.

## 6. Files, HTTP and streams

**Files.** `write` on `local`:

1. Describe the target. Follow a link as `operations.md` says.
2. If the content is a value, read the target and compare.
3. Create a new file in the directory of the target with the mode `0o600`. Only the user of the session can read it.
4. Write the content.
5. If the content was a stream, compare the two files now.
6. If the new file replaces a file, give it the ACL and the extended attributes of that file, with an ACL whose mask and whose rights for others are empty. If that file has no ACL, remove the one that the new file has from its directory. Then set the owner and the group, and then the final mode, which also sets the mask. Fail with `RCL5202` if the machine refuses one of them.
7. On a machine with SELinux, give the new file the label of the file that it replaces, unless it has that label already: a file system with one label for all its files refuses every call that sets one. Fail with `RCL5202` if the machine refuses the label. A file that replaces nothing gets the label that the policy has for its path, with `restorecon`, after the rename of step 11.
8. If the operation has `validate`, run that command with the path of the new file as its last argument. If it fails, remove the new file and fail with `RCL5206`: the target is as it was.
9. Flush the new file to the disk.
10. If the operation has `backup` and the new file replaces a file that exists with other content, copy that file to the path of `backup`, as a write of its own: a new file next to it with the mode `0o600`, the content, the ACL, the attributes, the owner and the group of the target, then its mode without the bits above `0o777`, flushed, then renamed. If the path is a symbolic link, or if the ACL, the owner or the group cannot be set, the copy keeps `0o600` and the user of the session, and has no ACL. A copy that is there already gives neither its owner nor its group. If the copy fails, remove the new file of step 3 and fail with the code of the copy: the target is as it was.
11. Rename the new file over the target, or remove it if nothing differs. After a rename, run `restorecon` for a path that had no file, and flush the directory.

Steps 7 to 11 come from the problems of other tools. A file that is replaced without its label can no longer be read by its service (ansible/ansible#3412, #87285). A file such as `sudoers` or `sshd_config` that is wrong locks the operator out, so Ansible and Puppet both have a validation command. A rename without a flush can leave an empty file after a loss of power.

The owner of the copy in step 10 is a security rule. The mode of a file is chosen for its owner and its group. A copy that belongs to `root` and has the mode `4755` of a file of another user is a program that this user wrote and that runs as `root`. A copy with the mode `0640` and the group of the session shows the old content to the members of another group.

The ACL of step 6 is a security rule as well. In a file with an ACL, the bits of the group in the mode are the mask of the ACL, and the group itself can have fewer rights. A new file with the mode and without the ACL gives them to the group: a file with `group::---` and `user:backup:r--` has the mode `0640`. The attributes are those of the users. `security.capability` belongs to the old program and must not go to a new one.

The order of steps 3 to 6 is a security rule too. A new file gets its group from the directory or from the user. With the final mode from the first moment, say `0o640`, that group could read the content before the requested group is set. The mode comes after the owner for a second reason: changing the owner clears the set-user-ID and set-group-ID bits.

*After the rename nothing fails.* The rename is the point of success. Two things follow it: `restorecon` for a path that had no file, and the flush of the directory. If one of them fails, `write` still succeeds and says that the file changed. It returns a warning with the path and the reason, and the run prints it on standard error, as it does for a record that cannot be written.

- A failure at this point would hide the change. The file has its new content, so the next run finds nothing to do, reports no change and notifies no handler.
- A directory that was not flushed costs little. After a loss of power it holds the old file or the new one, each of them whole, and the next run sets it right.
- A file system that cannot flush a directory at all gives no warning.
- So every failure comes before the rename. After a failure the target is as it was, and no temporary file stays.

`posix` does the same in its script: `umask 077`, the content, the attributes and the ACL, `chown`, `chmod`, the label, the validation, `sync` of the file, the copy for `backup`, `mv`, then `restorecon` for a new path and `sync` of the directory. What follows `mv` cannot fail the call: the script reports it as a warning.

On Linux, the script copies the attributes with `cp --attributes-only --preserve=xattr`, where the `cp` of the machine knows that, and the ACL with `getfacl` and `setfacl`. On macOS, it copies the ACL with `ls -le` and `chmod -E`, and no attributes.

A new directory, those on the way included, a link and the file of `random.string` get the label of the policy with `restorecon` too. A link and a file get it as their last step, and a directory as soon as it is made: if its owner or its mode then fails, the next try finds a directory, and one that exists keeps its label. A failure there is a warning for the same reason.

*What a flush promises.*

| Machine | The flush | The promise |
|---|---|---|
| `local` on Linux | `fsync` | The data is on permanent storage |
| `local` on macOS | `fcntl` with `F_FULLFSYNC`, which is what `File::sync_all` of Rust calls there; `fsync` on a file system that does not have it | The same. `fsync` alone leaves the data in the cache of the drive |
| `posix` on Linux | `sync` with the path | The same, where `sync` flushes the file that it is given: GNU coreutils since 8.24, and a current BusyBox. An older `sync` ignores the path and flushes everything |
| `posix` on macOS | `sync` | None. `sync` there ignores the path and does not make the drive write its cache. A loss of power soon after a write can lose it, or leave a file that is not whole |

**Measured**: `sync` of macOS 27 ends with 0 for a path, also for one that does not exist. The NEWS file of GNU coreutils names release 8.24 as the first whose `sync` flushes a file that it is given, and the `sync` of BusyBox 1.36 takes a file too. The limit on macOS belongs to the shell: a script has no program there that makes the drive write its cache. A scenario that runs on the Mac itself writes through `local` and does not have the limit. Only `sudo` and `ssh` to a Mac do.

**HTTP.** Decision, by the owner: the runtime has its own HTTPS client. A built program sends requests from a bare host, without `curl`.

| Part | Decision |
|---|---|
| TLS | `rustls` 0.23 with the features `ring`, `std` and `tls12`, without its default features. TLS 1.2 and 1.3 |
| Cryptography | `ring`, which `ssh` already uses. A program with both pays for it once |
| HTTP | A client of our own for HTTP/1.1, the module `net`, with `httparse` for the head of an answer. One request on each connection |
| Root certificates | The Mozilla set of `webpki-roots`, compiled in, joined with the certificate store of the machine if it has one. `ca` of an operation replaces both |
| Proxy | `https_proxy`, `http_proxy`, `all_proxy` and `no_proxy` in the environment of the machine of the session. Proxies that speak HTTP |
| Where a connection starts | On the machine of the session, through `connect` of the machine interface |

*Where a request runs.* `network.md` says that a network operation runs on the machine of its session: the connection starts there, names are resolved there, and `localhost` is that machine. The client keeps this rule and needs no program on the machine.

| Session | `connect` | Certificate store and proxy variables |
|---|---|---|
| `local` | A socket of the program | Files and environment of the program |
| `ssh` | A forwarded connection through the session | Read through the session, once |
| `sudo` | That of the machine below | Read through `sudo`, once |

- TLS ends in the program. The server sees a connection from the machine of the session.
- The data of `net.download` and `net.upload` passes through the program. Through `ssh` it crosses the connection twice: from the server to the program, and from the program to the file. The text of GDX said that it does not pass through the engine; the port of `network.md` changes that sentence. A transfer of many gigabytes to a host is better done by a program of that host.
- A server that forbids forwarded connections (`AllowTcpForwarding no`) fails the operation with the new code `RCL5306 ForwardingRefused`. It is not started and not tried again. A connection that the machine could not make is `RCL5501`.
- The file of a download is written through `write` of the machine, as `file` writes a stream. Under `sudo` it belongs to the user of the session.
- For `sha256` of a target that exists, `local` reads the file itself. Another machine is asked for `sha256sum`, `shasum` or `openssl`. If it has none, the file is read through the session.
- `net.download` and `net.upload` speak `http` and `https`. The schemes `ftp`, `ftps` and `sftp` of GDX came with `curl` and go with it. A file of a machine that speaks SSH is reached with an `ssh` session.

*Trust.*

- Without `ca`, a server is trusted if its certificate leads to a root of the compiled-in set or of the store of the machine. The store is the first of these that exists: the file that `SSL_CERT_FILE` of the machine names, `/etc/ssl/certs/ca-certificates.crt`, `/etc/pki/tls/certs/ca-bundle.crt`, `/etc/ssl/ca-bundle.pem`, `/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem`, `/etc/ssl/cert.pem`. It is read as PEM, up to 4 MiB, and a certificate that cannot be read is passed over.
- Both sets are used, because each fails alone. An empty container has no store. A company puts its own authority into the store of its machines. **Measured**: with the certificate file of macOS alone, one public site failed with an unknown issuer; with the compiled-in set it passed.
- With `ca`, only the certificates of `ca` are trusted.
- A certificate is always verified. Nothing turns this off.
- The compiled-in set is as new as the pack. A newer `webpki-roots` is a new pack.
- On macOS only `/etc/ssl/cert.pem` is read. An authority that is only in the keychain is given with `ca` or `SSL_CERT_FILE`: reading the keychain needs a system framework, and a program links against `libSystem` only.

*Proxy.*

- For an `https` address: `https_proxy`, `HTTPS_PROXY`, `all_proxy`, `ALL_PROXY`, the first that is set. For an `http` address: `http_proxy` in lower case only, then the two `all_proxy` names. `no_proxy` or `NO_PROXY` lists what goes direct: `*`, names with their subdomains, addresses, and blocks in CIDR form, each with an optional port. `localhost` and the loopback addresses always go direct.
- The proxy is reached through `connect`, so it is the proxy as the machine of the session sees it. For `https` the client asks the proxy for a tunnel with `CONNECT`.
- A user name and a password in the address of the proxy are sent as Basic authentication. They are never shown.
- A proxy with another scheme than `http` fails the operation with `RCL5501`. It is not passed over in silence. Proxies over TLS and SOCKS can follow.

*The client.*

- A body with a known length has `Content-Length`. A stream of unknown length is sent in chunks. The client asks for no compression.
- A redirection is followed as `network.md`, section 4.3, says, and never from `https` to `http`. The login, the headers `Authorization`, `Cookie` and `Host`, and every header whose value is not public go only to the scheme, host and port of the first address.
- `connectTimeout` limits `connect`, the tunnel of a proxy and the TLS handshake together. The deadline of the operation and a cancellation end the channel.
- The address, the headers, the body and the credentials go to the server and nowhere else. No process gets them.

*Cost.* **Measured**, static programs for `x86_64` with musl, stripped:

| Program | Size |
|---|---|
| A TCP connection and a request written by hand | 418 KB |
| The same over `rustls`, `ring`, `webpki-roots` and `httparse` | 1,418 KB |
| That without the compiled-in roots | 1,352 KB |
| The same request with `ureq` | 1,684 KB |

A network step costs about 1.0 MB, of which the roots are 66 KB. Since `--otlp` every program holds the client, so the step itself costs little more. Before that a program without such a step paid nothing, because the operations are reached by symbol. **Measured** then: a scenario without the TLS operation had no symbol of `rustls`, `webpki` or `ring`, with merged bitcode and with native objects.

Rejected:

| Option | Reason |
|---|---|
| `curl` on the machine | The first design, and what GDX does. Nothing to link, and the data of a transfer stays on the machine. But a bare host has no `curl`, and the owner decided against it |
| `ureq` | **Measured**: 266 KB larger. It opens its own sockets; a connection that a machine opens would go through a part of its interface that it does not keep stable |
| `rustls` with `aws-lc-rs` | The default of `rustls`. A second and larger C library next to `ring`, which `ssh` needs |
| `native-tls`, OpenSSL | A C library to build for every target |
| Always connect from the program | `localhost` and the private names of a target would mean the controller. It breaks the rule of `network.md` |
| The store of the machine alone, or the compiled-in set alone | See "Trust" |

A known risk: `rustls` 0.23.49 marks its provider for `ring` as deprecated, because `ring` has no key exchange that resists a quantum computer. It works, and the code allows the warning at one place. If `rustls` removes the provider, the choice is made again for `ssh` and TLS together.

**Streams.** A stream is a small value: a path and a session, or bytes. An operation that takes one asks the machine of its file for a reader and copies in pieces of 64 KiB, with a test for cancellation between two pieces. When the file and its reader are on one machine, the path is handed to the machine and the bytes never reach the program. A request body and a download are the exception: the client is in the program.

## 7. Concurrency

Decision: threads of the operating system, and blocking calls.

- A repeated step with `concurrency: n` has up to `n` worker threads. An iteration starts only after the one before it has started, so the iterations that were reached are always the first of the collection.
- A group whose steps run at the same time uses the same workers, one batch after the other.
- One thread watches deadlines. One thread waits for signals.
- A cancellation is a flag that every blocking call checks, and a list of things to end: processes, channels, waits.
- Values are immutable and counted, so threads share them without a lock. A frame is written by one thread, and it does not change while another thread can read it (section 13.7).
- Events pass through one lock. The events of one frame keep their order.

Reasons:

- **Measured**: a program with threads, channels, a timeout and child processes is 476 KB. The same without threads is 431 KB.
- Blocking code needs no async runtime in a local program, and the engine has no async interfaces to design.
- The number of threads is the number of machines that are worked on at one time. That is tens, not thousands.

Rejected: an async engine on `tokio`. It is only 90 KB larger, so size does not decide. It would put async into every interface of the runtime to serve one session type.

## 8. Secrets in memory

- The level of a value is a fact of the source. The tables say which expressions are not public. The engine sets a flag while it evaluates such an expression, and every piece of memory that is allocated under the flag is wiped when it is freed.
- The buffers that hold a secret from its source are wiped in the same way.
- A program takes a secret from `--secret-env`, `--secret-file`, `--secret-fd`, the variable `RUNCIL_SECRET_name`, or a prompt. `--secret-fd name=N` reads the value from an open file descriptor to its end; this is how `runcil run` and an installer hand over a value without a file and without the environment. The variables `RUNCIL_SECRET_…`, and the variables that `--secret-env` names, are removed from the environment that the processes of the scenario inherit.
- A secret reaches a process through its input or its environment, and a remote machine through the input of the channel. It is never part of a command line. A test in CI runs a scenario with a secret and searches the arguments of every process that was started.
- Every program turns off core dumps for itself when it starts, also one without a secret parameter: a scenario can ask for a secret later, with `prompt.secret`.
- Redaction in events uses the marks of the tables. The runtime does not search output for secrets.
- The output of a process that got a value that is not public, in `env`, in `stdin` or through `expose`, is not public either, unless the step says `sensitive: false`. The checker decides this, so the marks of the tables already hold it. A failure of such a step still shows its code, its position, its machine and the exit code.

Not done: locking memory against swapping. It needs privileges that an installer often does not have.

## 9. Progress and events

A run reports events to a sink. There are two.

**Text, for a person**, on standard error. This is the default.

- One line for each step that has a title, when it ends: its status (`ok`, `changed`, `changed?`, `skipped`, `failed`), the title, and the duration if it is above one second. `changed?` stands for a success whose `changed` is null, as after most processes: nobody knows whether it changed something. `runcil history` writes the same word.
- A step whose guard is false prints no line. The title is evaluated after the guard, as `language.md` says, and it can need values that exist only when the guard is true. The last line counts the step as skipped. With `--verbose` it prints `skipped`, the name of the operation and the position.
- A group prints its title, and its steps are indented under it.
- On a terminal, the step that is running is shown with its elapsed time, and the line is rewritten when it ends. Without a terminal, only finished lines are written.
- A step with `each` shows a counter: 3 of 12.
- The text of `message` is printed as it is.
- A failure prints the code, the position, the machine, the title, and for a process the command as a list with redacted parts, the exit code and the end of both outputs, unless the result is sensitive.
- Without a terminal, a step that runs for more than a minute prints one line each minute: the machine, the step, the time so far. A log then shows a step that hangs.
- After a failure, the handlers that were notified and did not run are listed as pending, each with its machine (`execution.md`). A second run does not notify them again; `--run-handlers` performs every handler.
- A run over the hosts of an inventory ends with the hosts by outcome: changed, unchanged, failed, not reached, not started. For the hosts that failed or did not start it prints the value for `--limit`.
- The last line counts the steps by status and gives the duration. As in the record of the run, a step with `changed?` counts as changed: a run that wrongly says "0 changed" does more harm than one that names a change too many.
- Color only on a terminal, and never when `NO_COLOR` is set to a value that is not empty.
- `--verbose` also shows the output of processes while they run.

**JSON lines**, with `--events json`: the event stream of `events.md`. A program that embeds a built scenario reads this stream and draws its own progress.

The output of the scenario goes to standard output, as JSON, and nothing else of a run does. A host program reads the versions and states that a scenario collected from there. `--help` and `--version` print to standard output, end with the status 0 and run nothing. The program writes the output before the event `end` reaches the sinks, so that an output that is lost is in the exit status of the record and before the last event of the stream. An option that the program does not know is an error of the command line: standard error, and the status 2.

Both sinks are part of every built program. A program has the same options as `runcil run`.

**OpenTelemetry**, with `--otlp`: the spans and the log records of [otlp.md](../spec/otlp.md). It stands beside the two sinks and gets the same events, so what is not public cannot reach it. These are its rules inside the runtime:

- The sink only puts finished spans and records into a queue with a limit. Threads of its own encode and send them, one for each signal, so a slow collector never holds a step.
- The two encodings are written by hand. The messages of OTLP that a run needs are few, and a library for Protobuf would bring a code generator. A test compares the bytes with a text that `protoc` decoded with the official schemas.
- The connection is the HTTP client of section 6, from the machine of the program, also if the steps run elsewhere.
- The three variables with the headers for the collector often hold a token. A program that runs with `--otlp` removes these three, and no other one, from the environment that its processes get.

## 10. Size

**Measured**, for static programs on `x86_64` with musl, built with `opt-level = "z"`, fat LTO, one codegen unit, `panic = "abort"`, stripped:

| Program | Size |
|---|---|
| Standard library, arguments, one child process | 431 KB |
| The same with threads, channels and a timeout | 476 KB |
| A regular expression with `regex-lite` | 451 KB |
| The same with `regex` | 1,578 KB |
| `tokio`, one thread, a process and a timer | 521 KB |
| `russh` with `ring`, a login and a command | 1,591 KB |
| A request over TLS: `rustls` with `ring`, `webpki-roots`, `httparse` (Rust 1.100.1) | 1,418 KB, against 418 KB for the same request without TLS |
| A YAML document read as events with `saphyr-parser` (Rust 1.100.1) | 451 KB, against 418 KB |
| The probe runtime with a scenario of two steps, linked from bitcode | 411 KB (`amd64`), 374 KB (`arm64`), 304 KB (macOS `arm64`) |

Consequences:

- Regular expressions use `regex-lite`, or an engine of our own for the fixed subset that `values.md` defines. `regex` alone would cost more than a megabyte.
- The base of a Rust program is about 0.4 MB. Most of it is the standard library: formatting, panics, backtraces. A build of the standard library for size, which needs a nightly compiler in our CI and nothing from a user, can lower it. That is an issue after the MVP.

The first size column sets the limit that CI must use. The second gives the long-term aim.

| Program | Limit in CI | Aim |
|---|---|---|
| One `message` | 2.2 MB. Measured at milestone 1: 783 KB on `linux/amd64` | 450 KB |
| A local installer: processes, files, templates, regular expressions, JSON, `package`, `service`, `user` | 2.7 MB | 1.0 MB |
| The local installer with `http.get` and `net.download` | 2.9 MB | 2.2 MB |
| The local installer with `ssh` and `sudo` | 4.5 MB | 2.8 MB |
| With `ssh`, `sudo` and network steps. `ring` is counted once | 4.6 MB | 3.8 MB |

The aims are estimates. The limits are generous on purpose and are lowered as numbers arrive.

The program with one `message` reached 1,000,824 bytes on `linux/amd64` with the ssh sessions in the engine (rnclang/runtime#177). Since then two parts are linked only with the operations that need them: the difference of a file in a dry run (rnclang/runtime#184) and the machine of the program (rnclang/runtime#196). It had 914,744 bytes then, and the limit was 0.95 MB. With tags (rnclang/runtime#267) it has 954,256 bytes, so the limit was 1.0 MB again. This is what made it larger, on `linux/amd64`:

| Change | Bytes | What every program holds of it |
|---|---|---|
| Parameters from an inventory (rnclang/runtime#211) | about 7,700 | The options of a run over hosts and their errors. The reader of the file is linked only with a scenario that takes an inventory |
| The outcome of each host (rnclang/runtime#221) | about 6,800 | The place from which each parameter comes, and the progress of every running step |
| Messages that quote no secret (rnclang/runtime#240) | about 9,000 | Each message keeps its quotes apart, and the engine applies the level of the step |
| The outcome of modules and the wait of `once` (rnclang/runtime#256) | 3,232 | The change is in the engine |
| Limits for every call to a machine (rnclang/runtime#263) | about 6,000 | Each call of the machine of the program checks them |
| Tags (rnclang/runtime#267) | 7,072 | The options, their errors and the fields of the events. The pass, 16,600 bytes more, is linked only with a program that has tags |
| The export to OpenTelemetry (rnclang/runtime#333) | about 1,122,000 | The client for HTTPS with its cryptography and root certificates, the two encodings and the queue |

The last row is a decision and not an accident: `--otlp` is an option of every program, so that a run can be sent without a new build. It costs about as much as a network step: the program has 2,099,736 bytes with it, and the limit is 2.2 MB. The aims in the table are from the time before it. A build option that leaves the export out can follow with rnclang/runtime#150.

The 0.1 installer with SSH and sudo includes the exporter even without a network step. On `linux/amd64`, [the December 29 run](https://github.com/rnclang/runcil/actions/runs/52526022109) measured 4,383,896 bytes with merged input and 4,384,248 bytes with separate objects. The limit for this program rose from 4.2 MB to 4.5 MB (4,500,000 bytes). Its aim remains 2.8 MB. [rnclang/runcil#818](https://github.com/rnclang/runcil/issues/818) tracks when the check adopts the new limit.

The numbers come from different commits, so they do not add up exactly. A program with one `message` still retains engine code for groups, repetition, hooks, handlers and sessions. Common code reads the step tables at run time and refers to those implementations directly. [rnclang/runtime#150](https://github.com/rnclang/runtime/issues/150) tracks the change to generated references after 0.1 and before 1.0. Measure both link modes again when lowering the limit.

The argument file illustrates how the command line affects that decision. In 0.1 even a program with no parameters can read `--args-file`. After 0.1, the decision for such a program is to reject the option as a usage error before reading or forwarding the file. Its help and `--describe` must omit the option. The converter must stop producing an empty argument file and recommending it for that program. Test the rejection with a path that would block on read. A program whose parameters all have defaults still accepts arguments and needs its reader.

The limits and the aims are for programs as `runcil build` writes them: without debug sections and without local symbols. A panic backtrace of such a program shows no function names. With the runtime of rnclang/runtime 03bba59 the program for one `message` is 1,101,280 bytes with its symbol table and 849,176 bytes without it on `linux/amd64` (rnclang/runcil#355, rnclang/runtime#147).

For comparison: the Go implementation gave 1.8 MB for the smallest scenario.

## 11. What is tested, and where

| Test | Catches |
|---|---|
| Unit tests of `value`, `ops`, `func`, from the tables of `values.md` | A function that differs from the specification |
| Unit tests of the engine with step tables that a test builds by hand, and a scripted machine | A rule of execution that differs from `execution.md` |
| The cases of `evaluate` and `run`, with built programs, through the harness of `rnclang/runcil` and the world protocol | The same, end to end. This is the only way a case is run |
| The machine matrix of section 4.7 | Drift between `local` and `posix` |
| The scripts of `posix` against three shells | A shell that reads a script differently |
| A real SSH server and a real `sudo` in a container, and `sudo-rs` in a second one | Logging in, keys of machines, lost connections, another `sudo` |
| Every state operation twice on one machine | A `changed` that is true when nothing changed |
| A process that starts a child and never ends: on every machine of section 4.7, and in `posix` with each of the three shells, without a terminal | A deadline that leaves the process or its child |
| Real HTTP and HTTPS servers and a proxy in containers, on `local` and through `ssh` | Trust, redirections, proxies, a server that forbids forwarding |
| No secret in an argument | A leak through a side channel |
| Symbols of a sample program | An operation that stays in a program that does not use it |
| The size limits | Growth |
| A fuzz test: random valid plans, evaluated | A crash, and a difference between the checker's promise and the runtime |

## 12. Points that the first implementation raised

| Point | Decision |
|---|---|
| The YAML crate | `saphyr-parser`, as the first pull requests use it (section 2.1) |
| The text sink prints no `skipped` line for a step whose guard is false | Confirmed (section 9). `--verbose` shows such a step |
| `--help` prints to standard output | Confirmed. It ends with 0 and runs nothing |
| `NO_COLOR` acts only when it is not empty | Confirmed |
| `exec` fails with `RCL4005` when `env` is bound | Changed. A run case of slice 1 binds `env` and `workdir`, so both work from milestone 1 on ([architecture.md](architecture.md), section 5.7). `stdin`, `creates` and `removes` stay in milestone 3 |
| An unknown option ends with the status 2 | Confirmed |
| The toolchain is Rust 1.100.1 with LLVM 23, and the first measurements used 1.96 with LLVM 22 | Fine. The kit comes from the same release as the packs, so nothing can differ. The probe was repeated with 1.100.1 ([architecture.md](architecture.md), section 12, rows 19 to 23). Three things changed, and the pack and kit tasks follow them: the stub for macOS needs one more name, the tools for macOS load a shared LLVM, and cargo writes the bitcode to another place |
| The tables of `docs/abi.md` | Reviewed: [architecture.md](architecture.md), section 5.6 |

## 13. Sequences inside a step

A group, a hook, a case of a `match` step, a handler and a module each hold a sequence of steps ([execution.md](../spec/execution.md), section 1). Until now the engine ran one sequence, the entry scenario. This section says how every other sequence reaches the engine through the tables of the interface ([architecture.md](architecture.md), section 5), which frames hold its names, and what repetition, deadlines, cancellation and events need from the same structures.

It is the design for three issues of the engine, rnclang/runtime#18, #19 and #20, and for the generator, rnclang/runcil#28. Section 13.13 has a checklist for each.

Sections 13.14 to 13.24 add sessions to the same tables: where a session is declared, how a step names one, what the target of an execution is, who opens and closes a session, and what a session type provides. They are the design for rnclang/runtime#33, #134 and #62 and for rnclang/runcil#38 and #343.

Section 13.25 adds tags: which tables hold the tags of a step and what it reads, and how the engine selects the steps of a run before it starts ([tags.md](tags.md)).

### 13.1. Decisions

| # | Decision |
|---|---|
| 1 | Every sequence is one kind of table, `rcl_seq`: the slots of its frame, its steps, its handlers and its output. One function of the engine runs every sequence |
| 2 | A step names its sequences in its list of properties. A row of `rcl_prop` holds a function, a sequence, or both. `rcl_step` gets no field for a body, a hook or a case |
| 3 | There are two kinds of frames, and they alternate. A run of a sequence has a frame for the names that the sequence binds. An execution of a step has a frame of three slots, for the names of `each` and for `result` |
| 4 | Every expression of a step receives the frame of the step. This changes interface 1: until now such a function received the frame of the scenario, and `result` was in the slot of the step |
| 5 | A frame is written only by the thread that made it. Results of steps that run at the same time are published when all of them have ended. Frames need no lock |
| 6 | Handlers belong to a sequence. `notify` names a handler by the address of the sequence table of the handler |
| 7 | A module is a table, `rcl_module`: its name, its file, its parameters and its sequence. A module invocation is a step of the kind `invocation` that names a module in the place of an operation. An operation that is a module is the same step, with a flag in the module table |
| 8 | An operation, a module invocation and a group go through the one execution path of section 3.2. They differ in what a try performs |
| 9 | A deadline and a cancellation reach a nested sequence through a value that the engine passes down, the control. They need no table, no exported function and no code in a generated function |
| 10 | The interface gets no new function, and its number stays 1 |

### 13.2. The tables

The declarations are in C, for a reader. A table is an array of words ([architecture.md](architecture.md), section 5.1): `uintptr_t` is a number, and a pointer has the size of a word.

```c
typedef int32_t rcl_thunk(void *ctx, const void *frame, void *out);

/* New. A sequence: the steps of a module, a group, a hook, a case or a handler. */
struct rcl_seq {
    uintptr_t slots;                     /* the slots of the frame of the sequence */
    const struct rcl_step *steps;        /* optional */
    uintptr_t step_count;                /* optional */
    const struct rcl_handler *handlers;  /* optional: in the order of the declarations */
    uintptr_t handler_count;             /* optional */
    rcl_thunk *output;                   /* optional: called with the frame of the sequence */
    const struct rcl_session *sessions;  /* optional: the sessions of the sequence (section 13.15) */
    uintptr_t session_count;             /* optional */
};

/* New. A handler of a sequence. */
struct rcl_handler {
    const uint8_t *name;                 /* for the event `handler` */
    uintptr_t name_len;
    uintptr_t pos;                       /* the name in the declaration */
    const struct rcl_seq *seq;           /* its steps. No other handler has this table */
};

/* New. A module, as the head of an invocation names it. */
struct rcl_module {
    const uint8_t *name;                 /* the field `operation` of events */
    uintptr_t name_len;
    const uint8_t *file;                 /* the field `module` of events */
    uintptr_t file_len;
    const struct rcl_param *params;      /* optional: in the order of the declarations */
    uintptr_t param_count;               /* optional */
    const struct rcl_seq *seq;           /* the steps, the handlers and the output of its scenario */
    uintptr_t operation;                 /* optional: 1 for an operation that is a module */
    rcl_thunk *timeout;                  /* optional: gives the default deadline of such an operation */
    uintptr_t once;                      /* optional: 1 for `once: session` (section 13.18) */
};

/* Changed: `thunk` is optional now, and `seq` is new. */
struct rcl_prop {
    uintptr_t key;
    uintptr_t pos;
    rcl_thunk *thunk;                    /* optional */
    const struct rcl_seq *seq;           /* optional */
    const struct rcl_session *session;   /* optional: a session (section 13.15) */
};

/* Changed: `module` is new. */
struct rcl_step {
    uintptr_t kind;                      /* value, invocation, group, match or session */
    const void *op;                      /* optional: the address of rcl_op_... */
    uintptr_t pos;
    uintptr_t slot;
    const struct rcl_arg *args;          /* optional */
    uintptr_t arg_count;                 /* optional */
    const struct rcl_prop *props;        /* optional */
    uintptr_t prop_count;                /* optional */
    rcl_thunk *expr;                     /* optional */
    const struct rcl_module *module;     /* optional */
};

/* Changed: `reads` and `read_count` are new, and five fields are optional now. */
struct rcl_param {
    const uint8_t *name;
    uintptr_t name_len;
    const uint8_t *option;               /* optional now */
    uintptr_t option_len;                /* optional now */
    const struct rcl_type *type_ref;     /* optional now */
    const uint8_t *ty;                   /* optional now */
    uintptr_t ty_len;                    /* optional now */
    const uint8_t *default_text;         /* optional */
    uintptr_t default_len;               /* optional */
    const uint8_t *doc;                  /* optional */
    uintptr_t doc_len;                   /* optional */
    uintptr_t primary;
    uintptr_t slot;
    rcl_thunk *default_;                 /* optional. The field is named `default` */
    const uintptr_t *reads;              /* optional: the parameters that the default reads */
    uintptr_t read_count;                /* optional */
};

/* Changed: the handlers of the entry scenario are new. */
struct rcl_program {
    const struct rcl_position *positions;
    uintptr_t position_count;
    const struct rcl_param *params;      /* optional: in the order of the declarations */
    uintptr_t param_count;               /* optional */
    uintptr_t slots;
    const struct rcl_step *steps;        /* optional */
    uintptr_t step_count;                /* optional */
    rcl_thunk *output;                   /* optional */
    const struct rcl_handler *handlers;  /* optional */
    uintptr_t handler_count;             /* optional */
    const struct rcl_session *sessions;  /* optional: the sessions of the entry scenario (section 13.15) */
    uintptr_t session_count;             /* optional */
};
```

- The entry scenario stays inline in `rcl_program`. With the two new fields it holds what an `rcl_seq` holds, and the loader reads both into one structure. The entry of rnclang/runtime#131 takes program tables, so the table keeps its fields.
- `rcl_position` and `rcl_arg` do not change. An argument of a module invocation is an `rcl_arg` row with the name of the parameter.
- In `rcl_param`, `option`, `option_len`, `type_ref`, `ty` and `ty_len` become optional: only the command line reads them, so the generator leaves them zero in a module that is not an entry scenario.
- The rows of a table of parameters stand in the order of the declarations, in `rcl_program` and in `rcl_module`. `reads` lists the parameters whose values the default of a row reads, as indexes into the same table. The defaults are evaluated in the order of the declarations, each after the parameters that it reads ([language.md](../spec/language.md), section 13.14). Which parameters are bound is a fact of the run, so no order of the table can stand for this rule: the engine evaluates the default of a row after the defaults of the rows in `reads` that are not bound. The checker has refused a cycle.
- `timeout` of `rcl_module` is a function that gives a duration: the key `timeout` of the manifest. It reads no variable. Without it, an operation that is a module has the default of 10 minutes that a contract without the key has. A duration is a value and not a word, because nanoseconds do not fit a word of 32 bits.
- The generator writes one `rcl_seq` for each sequence of the source and one for each module. A module that is invoked in ten places is one table.
- It writes one `rcl_module` for each pair of a module and a name: the head of the invocation, such as `retention`, or the name of an operation of a manifest, such as `package`. Two aliases of one module are two `rcl_module` tables with the same `params` and `seq`.
- The address of an `rcl_seq` is the name of its sequence: the engine loads a sequence once by it, and `notify` names a handler by it. The generator therefore writes these tables as constants with a significant address, without `unnamed_addr`, so that the optimizer never merges two of them, and the arguments of a pack do not ask the linker to fold equal data.
- `sessions` and `session_count` of `rcl_seq` and `rcl_program`, `session` of `rcl_prop` and `once` of `rcl_module` came with sessions. Section 13.15 declares `rcl_session` and adds a kind of step and three keys.

**The kinds of a step.** `group` and `match` are new. `abi.json` gives the numbers.

| Kind | `op`, `module` | `slot` | `args` | `expr` | Properties |
|---|---|---|---|---|---|
| `value` | | The slot of the value | | The expression | |
| `invocation` | Exactly one of the two | The slot of the name after `as` plus 1, or 0 | By the name of the contract, or of the parameter | | `when`, `title`, `output`, the policies, `each`, `concurrency`, `maxFailures`, `on failure`, `always`, `notify`, `target`, `using` |
| `group` | | The same | | | `when`, `title`, `policy.timeout`, `policy.allowFail`, `each`, `concurrency`, `maxFailures`, `steps`, `on failure`, `always`, `on` |
| `match` | | The same | | | `subject`, `case`, `else` |

**The properties.** The keys of rnclang/runtime#128 keep their meaning. These are new:

| Key | `thunk` | `seq` | Rule |
|---|---|---|---|
| `each` | The collection | | The step is repeated |
| `concurrency`, `maxFailures` | An `int` of at least 1 | | `RCL4005` at `pos` for a smaller value |
| `steps` | | The steps of a group | Exactly once in a group. The `values` blocks of the group are `value` rows of this sequence, and the output and the handlers of the group are those of the table |
| `on failure`, `always` | | The steps of the hook | |
| `subject` | The subject of a `match` step | | `RCL4010` at `pos` if no case fits and the step has no `else` |
| `case` | One pattern: a function that gives the constant | The steps of the case | One row for each pattern, in the order of the source. The alternatives of one case name the same table. The output of a case is the output of its table |
| `else` | | The steps of the case | |
| `notify` | | The table of the handler | One row for each handler that the step names |

- `pos` of a row is the position of its value. For a sequence it is the first word of the block, for `case` the pattern, and for `notify` the name of the handler.
- A key stands once in a list, except `case`, `notify` and `using`.
- The loader refuses a table that the generator does not write: a key that the kind of the step does not have, a group without `steps`, an invocation with both or neither of `op` and `module`, a `notify` that names no handler of a sequence around the step, two handlers with one table. It evaluates nothing, as before.

**`abi.json`.** The generator reads all of this from the pack and holds none of it ([architecture.md](architecture.md), section 5.6):

| Key | New content |
|---|---|
| `tables` | `rcl_seq`, `rcl_handler`, `rcl_module`, and the new fields and marks of the other tables |
| `kinds` | `group`, `match` |
| `properties` | The keys of the table above |
| `results` | New. Two layouts that belong to no operation. `sequence` is the common fields and `output`: the result of a group, of a `match` step and of a module invocation. `repeated` is the common fields, `items` and `iterations`: the result of a repeated step. `items` is Missing if the step has no output |
| `step_frame` | New. The slots of the frame of a step by name: `first`, `element` and `result` |

Each of the two has one layout for all its results, as an operation has ([architecture.md](architecture.md), section 5.7), so a field has one index wherever the value came from.

### 13.3. Frames and slots

| Frame | The engine makes one | Slots | The frame around it |
|---|---|---|---|
| Of a sequence | For each run of a sequence | `slots` of the table. They hold what the sequence binds: parameters, entries of `values`, and results with a name after `as` | For the steps of a group, a hook and a case: the frame of the step that owns them. For a handler: the frame of the sequence that declares it. For a module and for the entry scenario: none |
| Of a step | For each execution of an invocation, a group or a `match` step: one for a step without `each`, one for every iteration. A repeated step has one more, for its collection and its limits | Three, the same for every step | The frame of the sequence that holds the step |

The slots of the frame of a step:

| Slot | Name in `abi.json` | Holds |
|---|---|---|
| 0 | `first` | The index or the key of the iteration. Missing in a step without `each` |
| 1 | `element` | The element of the iteration. Missing in a step without `each` |
| 2 | `result` | The name `result` of the step |

- The first two slots are those of the child frame of `rcl_collect`. The engine sets both for every iteration, also when the source binds one name.
- `result` is Missing at first. For `failedWhen`, `changedWhen` and `output` it is the result of the try. Its field `output` is what the body gave: the output of the contract or of the module, or Missing. `output` of the invocation replaces it. In the hooks, `result` is the result as it will be published.
- The names of `each` and `result` get no slot of a sequence.

Which frame a function receives:

| Function | Receives |
|---|---|
| The default of a parameter, an entry of `values`, a setting of a session (section 13.15), the output of a sequence (`output` of `rcl_seq` and of `rcl_program`) | The frame of the sequence |
| An argument and a property, also the pattern of a case | The frame of the step |

- `rcl_frame_get` and `rcl_frame_arg` do not change. A variable is a depth and a slot, and the depth counts frames outward from the frame that the function received ([architecture.md](architecture.md), section 5.3).
- The generator gives every name that a sequence binds a slot of the frame of that sequence. It keeps a stack of frames while it walks the plan, and the depth of a name is its distance on that stack.
- `slot` of a step names a slot of the frame of the sequence, for the name after `as`. The engine writes it when the step has ended. For a repeated step it is the result of the whole step. A step that reads `result` and has no name after `as` needs no slot there.
- A hook stands in the frame of its step, not in the frame of the steps of a group. A hook of a group reads `result` and the names around the group, and the names that the group binds stay private to it ([execution.md](../spec/execution.md), section 1).
- A frame is written only by the thread that made it, and it does not change while another thread can read it (section 13.7). A frame of a step is one small allocation for each execution.

An example:

```rcl
param fresh: bool

group "Install" as install:
    when: fresh

    values:
        dir: "/opt/app"

    steps:
        exec ["mkdir", "-p", dir] as made

    output: made.changed

    on failure:
        message "The installation failed: $(result.status)"
```

```text
frame of the scenario                  fresh, install
└── frame of the step `group`          first, element, result
    ├── frame of `steps`               dir, made
    │   └── frame of the step `exec`   first, element, result
    └── frame of `on failure`
        └── frame of the step `message`
```

| Expression | Its function receives | Reads | Depth, slot |
|---|---|---|---|
| `when: fresh` | The frame of the step `group` | `fresh` | 1, 0 |
| `["mkdir", "-p", dir]` | The frame of the step `exec` | `dir` | 1, 0 |
| `output: made.changed` | The frame of `steps` | `made` | 0, 1 |
| `result.status` in the hook | The frame of the step `message` | `result` of the group | 2, 2 |

### 13.4. What the generator writes

The rows are shown as text. A name such as `seq.steps` is a constant of the module.

**A group, with a hook.** The example of section 13.3:

```text
seq.steps    rcl_seq    slots 2
                        steps   { value, slot 0, expr }
                                { invocation, op rcl_op_exec, slot 2, args { cmd } }
                        output  the function of made.changed
seq.failure  rcl_seq    slots 0
                        steps   { invocation, op rcl_op_message, args { text } }
the step     rcl_step   kind group, slot 2
                        props   { when } { title }
                                { steps, seq.steps } { on failure, seq.failure }
```

A hook of an operation or of a module invocation is the same row, `{ on failure, seq }` or `{ always, seq }`, in the properties of that step.

**A `match` step.**

```rcl
param family: string

match family as packages:
    "debian", "ubuntu":
        exec "apt-get update"
        output: "apt"

    else:
        exec "dnf makecache"
        output: "dnf"
```

```text
seq.apt   rcl_seq   steps { invocation, exec }, output the function of "apt"
seq.dnf   rcl_seq   steps { invocation, exec }, output the function of "dnf"
the step  rcl_step  kind match, slot of packages plus 1
                    props { subject, the function of family }
                          { case, the function of "debian", seq.apt }
                          { case, the function of "ubuntu", seq.apt }
                          { else, seq.dnf }
```

**A handler.**

```rcl
param config: string

handler reload:
    exec "systemctl reload nginx"

group "Configure":
    steps:
        file "/etc/nginx/nginx.conf":
            content: config
            notify: reload
```

```text
seq.reload  rcl_seq      steps { invocation, exec }
the program rcl_program  handlers { "reload", pos, seq.reload }
the step    rcl_step     kind invocation, op rcl_op_file
                         props { notify, seq.reload }
```

A handler of a group is a row in `handlers` of the table of its `steps`.

**A repeated step.**

```rcl
param hosts: list[string]

exec ["ping", "-c", "1", host] as pings:
    each: host in hosts
    concurrency: 4
    output: result.exitCode
```

```text
the step  rcl_step  kind invocation, op rcl_op_exec, slot of pings plus 1
                    args  { cmd }
                    props { each, the function of hosts } { concurrency } { output }
```

`hosts` is read at depth 1. `host` is the slot `element` and `result` the slot `result`, both at depth 0. `pings` holds the result of the whole step, with the layout `repeated`. A repeated group and a repeated module invocation have the same three properties.

**A module invocation.**

```rcl
import "./retention.rcl" as retention

retention "/opt/releases" as cleanup:
    keep: 5
```

```text
seq.retention  rcl_seq     the steps, the handlers and the output of retention.rcl
mod.retention  rcl_module  name "retention", file "retention.rcl"
                           params { "dir", slot 0 } { "keep", slot 1, default }
                           seq seq.retention
the step       rcl_step    kind invocation, module mod.retention, slot of cleanup plus 1
                           args { "dir" } { "keep" }
```

- `forward` becomes arguments: one row for each parameter that it can bind. A function that gives Missing leaves its parameter unbound, and the default applies ([language.md](../spec/language.md), section 18.7).
- A conversion that a marker of a parameter asks for is part of the function of the argument. The engine converts nothing.
- For an operation that is a module, `name` is the name of the operation, `operation` is 1, and `timeout` is the function of the deadline of the manifest, if the manifest gives one.

### 13.5. Handlers

- The handlers of a scope are the rows `handlers` of its sequence: of the entry scenario, of a module, or of the steps of a group.
- The loader resolves every `notify` row once. It looks for the table of the row among the handlers of the sequences around the step, from the innermost outward, and stops at the sequence of the module: a module does not see the handlers of its caller. The result is a number of sequences outward and an index.
- A run of a sequence that has handlers keeps a list of those that were notified, in the order of the text ([handler-order.md](handler-order.md), section 2). An execution that succeeded with `changed: true` adds its handlers, after its output and before `always`. Executions on several threads can add to one list, so the list has a lock.
- When the steps of the sequence have succeeded, the engine runs the handlers of the list, one after the other, before the output of the sequence. A handler is a sequence like every other. Its frame stands in the frame of the sequence that declares it, so its steps see what the last step of the scope sees. A handler that a handler notifies takes its place in the same order, and the next one to run is the first in the list that did not run. A handler runs once for a run of its sequence.
- A step of a handler that fails is the failure of the sequence.
- When the sequence ends after a failure or a cancellation, each handler that is still in the list is reported in an event `handler` (section 13.9).
- With `--run-handlers` the list starts with every handler of the sequence, in the order of the declarations.

### 13.6. One execution, three bodies

The steps of one execution (section 3.2) are one function. An invocation of an operation, a module invocation and a group use it. They give it a body, and a try performs the body:

| Body | A try | Tries |
|---|---|---|
| An operation of the runtime | Performs the operation | By the policies |
| A module | Runs the sequence of the module in a new frame without a frame around it | One |
| A module that is an operation | The same | By the policies |
| A group | Runs the sequence of `steps` in a new frame inside the frame of the step | One |

The guard, the title, the policies, the output of the invocation, the hooks, `notify` and the publication are the same code for all of them.

**A module invocation** follows [language.md](../spec/language.md), section 13.14:

1. The arguments are evaluated in the frame of the step, in the order of the rows. The loader has matched each name with a parameter.
2. The engine makes the frame of the module and writes the bound arguments into the slots of their parameters. Then it evaluates the defaults of the other parameters with that frame, in the order of the table, each after the rows of its `reads` that are not bound (section 13.2). `rcl_frame_arg` still gives Missing for such a parameter.
3. The steps of the sequence run, then its handlers, then its output.
4. `output` of the invocation is evaluated in the frame of the step.

A run of a sequence returns what the result of its owner needs: the aggregate of `changed` over every operation that ran inside, also in hooks and handlers; its output or its failure; and what `outcome` of the owner needs by section 13.14 of language.md. That is whether a step inside has another outcome than `notStarted`, and the outcome of the failure. A group and a module invocation are such steps, with the outcome of their own results, and an output that cannot be evaluated is a failure with the outcome `completed`.

**An operation that is a module** ([language.md](../spec/language.md), section 13.16) differs in five points, all of them behind the flag `operation`:

- It reports as one step. The control of its sequence is quiet (section 13.8): no step inside reports an event, and no invocation inside has a default deadline, neither that of a contract nor `timeout` of a module table. Only a `policy.timeout` that the module writes gives a step inside a deadline.
- Its default deadline is `timeout` of its table, or 10 minutes. `policy.timeout` of the step replaces it.
- It has tries, as an operation has. The arguments and the defaults are bound once, and every try runs the sequence in a new frame with the same values.
- Its failure has the position of the invocation. The position inside the module is the field `inside` of the error, and the message does not change: a scenario can read it.
- A failure that the operation `fail` made keeps its code and a mark when it leaves the module. The mark is why such an operation is not tried again ([execution.md](../spec/execution.md), section 3.2). `fail` itself is rnclang/runtime#132.

**A `match` step** is not an execution: it has no guard, no policy and no hook. The engine makes the frame of the step, evaluates `subject`, and compares it with the patterns in the order of the rows. It runs the sequence of the first case that fits, or of `else`, in a frame inside the frame of the step. Its result has the layout `sequence`, by the rules of a group.

### 13.7. Repetition and steps at the same time

**A repeated step** (rnclang/runtime#19):

1. The engine makes a frame of the step and evaluates `each`, `concurrency` and `maxFailures` with it. Its three slots are Missing. So these functions receive what every property receives, and the names around the step are at depth 1.
2. For every element, in the order of a list or in ascending order of the keys of a map, it makes a frame of the step, sets `first` and `element`, and performs one execution with that frame, starting with the guard.
3. The thread that performs the step collects the results of the iterations and builds the result of the layout `repeated`. It is published like the result of every step: by the thread of the sequence, and for a step of a batch when the batch has ended.

**Workers.** With `concurrency` above 1, iterations run on worker threads (section 7).

- The workers are threads of a scope (`std::thread::scope`). They borrow the frames around them, and the thread that started them waits for them.
- A worker makes the frames of its own work: the frame of its step, and every frame inside it. It returns the result of its execution and writes to no frame that it did not make.
- Every worker has a context of its own. The `ctx` of a function holds the error of one evaluation.
- A function of the module keeps its state in the slots of its own stack ([architecture.md](architecture.md), section 5.5), so one function can run on several threads.

**The steps of a group at the same time** ([execution.md](../spec/execution.md), section 6.1). A batch is the rows of the sequence between two `value` rows, or between such a row and an end of the table. A row of the kind `session` bounds a batch as a `value` row does. The workers each perform one step of the batch. When the batch has ended, the thread of the group writes the results to their slots, in the order of the source, and evaluates the `value` rows that follow. No step of a batch reads the result of another, so nothing is lost by the wait. A group without `each` evaluates `concurrency` and `maxFailures` with the frame of its step, after its policies.

What threads share: the frames around them, which do not change; the list of notified handlers and the event sink, each behind a lock; the cancellation; the clock; the machines; and the sessions, each behind a lock of its own (section 13.18). A machine orders its own calls where it must: the world protocol takes one request at a time. The scripted clock of rnclang/runtime#23 moves when nothing in the run can go on, so the clock is told when a worker starts and ends and when a thread waits for workers.

### 13.8. Deadlines and cancellation

The function that runs a sequence takes a value, the control, and gives a copy to everything that it starts.

| Field | Holds | Changes |
|---|---|---|
| `depth` | The depth for events (section 13.9) | Plus one for the steps of a group, the sequence of a module and a hook |
| `quiet` | The sequence is inside an operation that is a module | Set by such an invocation |
| `deadlines` | The deadlines of the groups and module invocations around, as a chain | A group or an invocation with `policy.timeout` adds its own for its sequence |
| `cleanup` | The moment until which a cleanup may run, or none | Set when hooks start after a stop |
| `target` | The session that an operation without a session works on (section 13.17) | Set by `on` of a group for its steps, its handlers and its hooks, and by the session before the head of a module invocation for the sequence of the module |

The run has one more object, the cancellation: a state (running, canceled at a moment, aborted) and the list of what can be ended, which is processes, channels and waits (section 7). The signal thread and the scripted clock change the state.

A control is stopped when the run is canceled or one of its deadlines has passed.

1. A step, an iteration and a try start only under a control that is not stopped. A sequence whose next step cannot start fails at that step, with the code of rule 3. This is the rule of [execution.md](../spec/execution.md), section 8, for a cancellation, and of its section 3.5 for a deadline that passes while nothing runs. If no step would start, the group or the invocation that owns the deadline fails at its head.
2. A try runs until the earliest of its own deadline and the deadlines of its control. The call of the machine and the wait between two tries observe that moment and the cancellation.
3. What a stop ends fails with `RCL5004` for a cancellation and with `RCL5003` for a deadline. The cancellation wins if both hold. An execution does not tolerate such a failure and does not try again, whatever its policies say, because the stop belongs to its control.
4. The group or the invocation that owns the deadline is not under it: its own control is not stopped. It fails with `RCL5003` as with a failure of its own, and its `allowFail` can cover it.
5. The failure travels outward like every failure, and each execution on the way runs its hooks. An execution whose control is stopped runs them under a cleanup control: the stop that happened no longer counts, and `cleanup` is the moment of the stop plus the limit, 30 seconds unless the engine is set otherwise. Deadlines that have not passed still count. When `cleanup` passes, the hook step that runs is ended with `RCL5004`, and no hook step starts.
6. A cancellation ends every operation that runs, also one in a hook that started before it. It does not end the cleanup that it started itself. A second request aborts: it ends every cleanup at once.
7. A cleanup control is a control like every other. A cancellation that comes after it started, and a deadline of it that passes later, stop it. Rules 1 to 3 then hold: the hook step that runs is ended and ends its hook, and a hook that starts after that runs under a new cleanup control. Its `cleanup` is the earlier of the old moment and the new one, so a second stop never gives a cleanup more time.

So a cancellation reaches a nested sequence in two ways. Every start asks the control, and every blocking call is in the list of the cancellation. No function of a generated module takes part: an expression does not block, and it has no test of its own.

rnclang/runtime#18 builds the control with `depth`, `quiet` and `deadlines`, and the cleanup after a deadline. rnclang/runtime#20 adds the cancellation, the abort and the signals.

### 13.9. Events

The format is that of [events.md](../spec/events.md), and this design adds no field to it.

| Field | Comes from |
|---|---|
| `at` | `pos` of the step |
| `path`, `depth` | The control, which holds an entry for each group, module invocation and hook around the step. `depth` is their number, without those of the wrapper of a run over an inventory, and not the depth of a frame |
| `operation` | The name of the operation of the runtime, `name` of the module table, or `"group"` |
| `module` | `file` of the module table, if `operation` of the table is 0 |
| `args` | For a module, its parameters after the binding and the defaults |
| `index`, `key` | The place of the iteration in its collection, and the slot `first` if the collection is a map |

- The steps of a group, of a module and of a hook have the depth of their owner plus one. The steps of a case have the depth of the `match` step, and the steps of a handler have the depth of the steps of its scope: events.md counts groups, module invocations and hooks.
- A `match` step reports no event, and neither does a repeated step as a whole. Its iterations report their own. A step inside an operation that is a module reports none.
- An event passes through one lock. One thread performs an execution, so the events of an execution are in order.
- The entry of an iteration in `path` has its index and its key, so the events of steps that run at the same time can be paired (events.md, section 2). A quiet control adds no entry: a session that a step inside an operation that is a module opens is reported with the `at` and the `path` of the operation.
- The error of a run lists the module invocations that the failure left, from the innermost outward. An invocation of a module that is not an operation adds its `pos` to a failure that comes out of the module: of a default, a step, a handler or the output of the module. A failure of the guard, the title, a policy or an argument stands in the file of the caller and gets no entry.
- A pending handler is reported with `name` and `pos` of its `rcl_handler` row.

### 13.10. What changes in interface 1

| Change | Effect on a generator for the interface before |
|---|---|
| A function of a step receives the frame of the step. `result` is the slot `result` of that frame, and `slot` of a step is only the name after `as` | It breaks: such a generator reads the names of the scenario at depth 0 and `result` in the slot of the step |
| `rcl_prop` has `seq`, and its `thunk` is optional | None. A generator builds a row by the names of its fields and leaves an optional field that it does not know zero ([architecture.md](architecture.md), section 5.6) |
| `rcl_step` has `module`, and `rcl_program` has `handlers` and `handler_count` | None, for the same reason |
| Five fields of `rcl_param` are optional | None |
| `rcl_param` has `reads` and `read_count`, and its rows stand in the order of the declarations | None for the layout. With no `reads`, the defaults are evaluated in the order of the table, as before. That order is wrong for some sets of bound parameters, for the entry scenario too: the evaluate case "defaults in the order of their declaration" needs `reads` |
| The new tables, kinds, keys, `results` and `step_frame` | None |

- The break is the price of one rule. With it, `result` and the names of `each` are found in the same way in an operation, a group, an iteration and a hook, and no frame is written by two threads.
- `runcil` pins a pack from before the property list of rnclang/runtime#128. rnclang/runcil#28 moves to the list and to this rule in one step.
- The number of the interface stays 1 until the first release ([architecture.md](architecture.md), section 5.6).
- All changes of a layout land with rnclang/runtime#18. rnclang/runtime#19 adds three keys and the layout `repeated`. rnclang/runtime#20 changes nothing in the interface.

### 13.11. Rejected

| Option | Reason |
|---|---|
| A field of `rcl_step` for each sequence: the body, each hook, the cases | The row grows with every construct, most steps have none of them, and the cases need a list all the same. [architecture.md](architecture.md), section 5.6, moved the optional parts into a list for this reason |
| A second list in a step, `rcl_block`, with a key, a position and a sequence | Two lists of the same shape, two words more in every step, and two sets of keys. One more word in `rcl_prop` does the same |
| The names of a nested sequence in slots of the frame around it | An iteration needs a frame of its own in any case. Steps that run at the same time would then write one frame from several threads, with a lock or with a second rule for such steps |
| A frame for each sequence, and `result` in the slot of the step | The same writes from several threads for the steps of a batch, and two places for `result`: a slot of the sequence, or a slot of the iteration |
| `notify` by the name of the handler | A comparison of text at run time, and a second resolution of names next to that of the checker |
| `notify` by a depth and an index | A row with two numbers that fit no field, and arithmetic in the generator that only a run can test. An address is checked by the loader |
| Handlers as properties of the step that owns the scope | The entry scenario and a module have no such step. A handler belongs to a sequence |
| A kind of step for a module invocation, or for an operation that is a module | The execution is the same. Only the body differs, and the body is one word of the step |
| The default deadline of an operation that is a module as a `policy.timeout` that the generator writes | Inside another such operation the default must not count, and a policy that the module wrote must. The engine could not tell the two apart |
| That deadline as a word of `rcl_module` | A duration in nanoseconds does not fit a word of 32 bits |
| The rows of `rcl_param` in the order in which the defaults are evaluated, as before | The order depends on which parameters are bound, and `forward` and a Missing argument decide that during the run |
| A pointer to an `rcl_module` in the place of the fields of `rcl_program` | It breaks the table for no gain: the loader reads both forms into one structure |
| A sequence as a generated function that calls the engine for each step | The order of the steps, the failure paths, the hooks and the cancellation would be IR text. In tables they are one function of the engine, which a unit test drives with tables built by hand ([architecture.md](architecture.md), section 4.2) |
| A lock for each frame or slot | Not needed when a frame has one writer |
| A test of the cancellation in generated functions | An expression does not block |
| An id of the frame in every event | A change of the event format. Nothing in this design needs it |

### 13.12. Not designed here

| Part | Where it fits |
|---|---|
| The marks for redaction (rnclang/runtime#26) | The tables, as section 8 says. A setting of a session is an `rcl_arg` row, so the mark of an argument covers it |
| The secrets that `using` binds (rnclang/runtime#26) | Rows next to the session rows of `using` (section 13.15) |
| A dry run (rnclang/runtime#28) | The mode (section 3.2). The prediction of handlers reads the lists of section 13.5 |
| The list of hosts at the end of a run over an inventory (`inventory.md`, section 7; rnclang/runcil#39) | The results of the two groups of the wrapper (section 13.16) |
| A lock on the target (section 4.6; rnclang/runtime#63) | One more channel of a connection (section 13.19) |

Sessions, `on`, `using`, the target of a module and `once: session` stood in this table. Sections 13.14 to 13.24 design them.

### 13.13. Checklists

Section 13.24 has the checklists for sessions.

**rnclang/runtime#18: hooks, groups, selection, handlers, modules**

- Add `rcl_seq`, `rcl_handler` and `rcl_module`; `seq` in `rcl_prop`, `module` in `rcl_step`, `handlers` and `handler_count` in `rcl_program`; `reads`, `read_count` and the optional marks of `rcl_param`.
- Evaluate the defaults of parameters by `reads`, for the entry scenario and for a module.
- Add the kinds `group` and `match`, the keys `steps`, `on failure`, `always`, `subject`, `case`, `else` and `notify`, and `results.sequence` and `step_frame` in `abi.json`. Update `docs/abi.md`, the generated contract and `abi-test`.
- Load every sequence and every module once, by its address. Refuse the tables that section 13.2 lists. Resolve `notify`.
- Make a frame for each run of a sequence and for each execution of a step. Move `result` to the frame of the step, and update the hand-written module `abi.ll` and the tests that read `result`.
- Turn the function of one execution into one function with three bodies. Add the hooks and the `match` step.
- Run the handlers: the list, its order, once for a run of the sequence, `--run-handlers`, the pending events.
- Invoke modules: the binding, the defaults, the frame without a frame around it, the result, the invocations in the error of a run, and the five points of an operation that is a module.
- Pass the control: `depth`, `quiet`, `deadlines`, and the cleanup after a deadline. Take the depth of an event from it.
- Test each of these with tables that a test builds by hand, among them a step in a group that notifies a handler of the file.

**rnclang/runtime#19: repetition, concurrency, failure limits**

- Add the keys `each`, `concurrency` and `maxFailures`, and `results.repeated`.
- Perform a repeated step as section 13.7 says: the frame for the collection and the limits, a frame for every iteration, the result of the whole step.
- Run iterations and the steps of a batch on scoped worker threads: at most `concurrency` at a time, started in their order, none after `maxFailures` failures.
- Give every worker its own context. Share frames for reading only, and publish the results of a batch when it has ended.
- Put the list of notified handlers and the event sink behind a lock. Tell the clock about workers.

**rnclang/runtime#20: cancellation and signals**

- Add the cancellation of the run: its state, and the list of processes, channels and waits that it ends.
- Count a canceled run as a stop of every control. Run hooks under a cleanup control, and abort on a second request.
- Start the signal thread: `SIGINT`, `SIGTERM`, `SIGHUP` unless it was ignored at the start, and a second signal.
- Change no table and no key.

**rnclang/runcil#28: every kind of step, and modules**

- Read the tables by the names of their fields, and the kinds, the keys, `results` and `step_frame` from `abi.json`. A name that the pack does not know is an error of the build.
- Give every name a slot of the frame of its sequence. Keep the stack of frames of section 13.3 while walking the plan, and take every depth from it.
- Write one `rcl_seq` for each sequence and each module, without `unnamed_addr`, and one `rcl_module` for each pair of a module and a name. Keep the entry scenario in `rcl_program`.
- Write the parameters in the order of their declarations, with `reads`.
- Write the rows of section 13.4 for a group, a hook, a `match` step, a handler, a repeated step and a module invocation.
- Lower `forward` and the markers of parameters into the functions of arguments. Write `timeout` of the manifest into the table of an operation that is a module.
- Read the fields of a result by the index that `abi.json` gives: `result` of the operation, `results.sequence` or `results.repeated`.
- Pin the pack of rnclang/runtime#20, and add the example with a module, a repeated group and a handler.

### 13.14. Sessions: decisions

`sessions.md` says what a session is, and chapters 25 and 26 of `language.md` introduce the target, `on` and `using`. Until now the engine had one machine for every step, that of the program. Sections 13.14 to 13.24 put sessions into the tables of section 13.2 and say what the engine does with them.

| # | Decision |
|---|---|
| 1 | A session is a row of `rcl_session` in the table of the sequence that holds it: a managed session, a required session, and a session without a declaration. A run of the sequence has one session for each row |
| 2 | A step names a session by the address of its row, in the new field `session` of `rcl_prop`. The loader resolves the address, as it does for `notify`. Nothing names a session by a number or by text |
| 3 | The settings of a managed session are bound by a row of the step table, of the new kind `session`. It stands where the declaration stands among the `values` of its scope |
| 4 | Every execution has a target, and the target is a field of the control. `on` of a group and the session before the head of a module invocation change it. Nothing else does |
| 5 | A session type is reached by a symbol, `rcl_session_…`, as an operation is. `local`, `sudo`, `ssh` and every later type are rows of the same table and go through the same function of the engine |
| 6 | The engine owns the life of a session: the tries to open it, the operations that wait for one opening, the check of its system, a lost connection, the closing and the events. A session type owns one try to open, and the connection that the try gives |
| 7 | The kernel that a session expects is text in its row. The engine compares it at one place, after every try that gave a connection |
| 8 | `once: session` is one word of `rcl_module`. The result that is kept belongs to the connection of the session |
| 9 | The interface gets no new function, and its number stays 1. Every change adds a table, a kind, a key or an optional field |

### 13.15. The session tables

Section 13.2 has the complete declarations of `rcl_seq`, `rcl_prop`, `rcl_module` and `rcl_program`. This is the new table:

```c
/* New. A session of a sequence. */
struct rcl_session {
    uintptr_t kind;                      /* managed, required or undeclared */
    const uint8_t *name;                 /* the field `session` of events */
    uintptr_t name_len;
    const void *type;                    /* optional: the address of rcl_session_... */
    const struct rcl_session *via;       /* optional: the session that a setting names */
    const uint8_t *profile;              /* optional: the name of the profile of the session */
    uintptr_t profile_len;               /* optional */
    const uint8_t *kernel;               /* optional: the kernel of that profile */
    uintptr_t kernel_len;                /* optional */
};
```

| Table | New field | Holds |
|---|---|---|
| `rcl_seq`, `rcl_program` | `sessions`, `session_count` | The rows of the sessions of the sequence. Optional |
| `rcl_prop` | `session` | The address of a row. Optional |
| `rcl_module` | `once` | 1 for `once: session`. Optional |

**The kinds of a session.** `abi.json` gives the numbers, under `session_kinds`.

| Kind | In the source | `type` | Stands in the table of |
|---|---|---|---|
| `managed` | An entry of a `sessions` block | The symbol of its type | A scenario, or the `steps` of a group |
| `required` | `session name: T` | None. The type is a matter of the check | A module |
| `undeclared` | The name of a session type that stands for a session, such as `sudo` in `sudo.exec` (`sessions.md`, section 1.2) | The symbol of that type | A scenario, the `steps` of a group, a hook or a handler |

- `name` is the name of the declaration. An undeclared session has the name of its type, which is what the scenario writes.
- `type` is the address of a data symbol of the runtime, such as `rcl_session_ssh`. Generated code takes the address and never reads the symbol, as for an operation ([architecture.md](architecture.md), section 5.6). A program without an `ssh` session holds no code of `ssh`.
- `via` is the row of the session that a setting of the type holds: `via` of `sudo` and of `ssh`. A type has at most one such setting. It names a row that stands before its own in the same table, or a row of a sequence around. A null `via` means that the setting is not given. The type then says what the session works through: `sudo` works through the target (section 13.17), and `ssh` through nothing. `via: target` is a null `via` too, because of the types of the prelude only `sudo` accepts `target` there. No type has to tell the two apart; one that has to would need a word more in the row.
- `profile` and `kernel` are written for a type whose contract names its profile with `{argument: a}`, which is `ssh` (`contracts/README.md`): the name of the profile that the constant setting names, and the key `kernel` of that profile. A profile without the key leaves `kernel` null. Every other row leaves both null: `local` is the machine of the program, and `sudo` has the system of the session below.
- Both are constants of the declaration. So a module is one table also when it is checked for several sets of profiles (`sessions.md`, section 1.3): no row of a module holds the profile of its target or of a required session.

**The order of the rows.** The engine closes the sessions of a table in the reverse order of its rows (section 13.18).

1. The managed and the required sessions come first, in the order of their declarations.
2. The undeclared sessions follow, in the order of their first use in the source.
3. An undeclared session that a setting of a managed session names, as in `via: sudo`, stands before that session. `via` then names an earlier row, as it must. This is the place that `sessions.md`, section 1.2, gives it: just before the first session that names it.

An undeclared session belongs to the sequence that its use stands in. A case of a `match` step has no rows: a use in a case belongs to the sequence around the `match` step. A use in `on` of a group, or in a setting of a session of a group, belongs to the sequence that holds the group (`sessions.md`, section 1.2).

**The kind `session` of a step.** `abi.json` gives its number.

| Kind | `op`, `module` | `slot` | `args` | `expr` | Properties |
|---|---|---|---|---|---|
| `session` | | The index of a managed row in `sessions` of the same sequence | The settings that the declaration gives, by the name of the contract | | |

- The generator writes one such row for each managed session, also for one without settings. `pos` is the name of the session in its declaration.
- The rows stand in the order of the declarations, among the `value` rows as the source orders them: at the top of a scenario before every other row, and in a group together with the `values` of the group, before its steps (`sessions.md`, section 2.1).
- A setting is an `rcl_arg` row, also the constant `os`. The setting whose value is a session is not: it is `via` of the session row.
- The function of a setting receives the frame of the sequence, as the function of an entry of `values` does (section 13.3). A row of this kind has no frame of a step.
- A required and an undeclared session have no such row. `using` binds the first, and the second has no settings.

**The keys.** Each of the three has a `session`, and neither a function nor a sequence.

| Key | In | `session` | Rule |
|---|---|---|---|
| `on` | A group | The target of the group | The steps, the handlers and the hooks of the group work on it. It can name a managed row of the `steps` of the group itself |
| `target` | An invocation | The session before the head | An operation works on it. A module has it as the target of its sequence |
| `using` | A module invocation | The session that the caller binds | One row for each required row of the module, in the order of those rows |

- `pos` of a row is the name of the session: the value of `on`, the first name of the head, the value of the binding.
- A null `session` names the target of the scope that holds the step (`language.md`, section 25.10). Only `using` needs it. For `on: target` and `target.exec` the generator writes no row, because they change nothing.
- `on` and `target` stand once at most.
- `using` binds secrets too (`secrets.md`, section 6). A secret is data, and its binding belongs to rnclang/runtime#26 (section 13.12).

**The loader** resolves every address of a session row once: `session` of a property, and `via` of a row. It looks for the row in the tables of the sequences around the place, from the innermost outward, and stops at the sequence of the module, because a module sees no session of its caller. `on` also sees the table of the `steps` of its own group. The result is a number of sequences outward and an index. The loader refuses a table that the generator does not write:

- a row whose kind does not fit its table, and a required row in `rcl_program`: a tool refuses an entry scenario with a required session before it builds (`sessions.md`, section 3);
- a managed or an undeclared row without `type`, and a required row with one;
- a `via` on a type without such a setting, and a `via` that names its own row or a later row of its table;
- a managed row without a step of the kind `session` or with two, such steps in another order than their rows, one after a row that is neither a `value` nor a `session`, and a setting that the type does not have;
- an address that is no row of a table around the place;
- `on` outside a group, `target` or `using` outside an invocation, `using` on an operation, and a number of `using` rows that is not the number of required rows of the module;
- `once` in a module table that is no operation or that has parameters.

**`abi.json`.**

| Key | New content |
|---|---|
| `tables` | `rcl_session`, and the new fields of the other tables |
| `kinds` | `session` |
| `properties` | `on`, `target`, `using` |
| `session_kinds` | New. `managed`, `required`, `undeclared` |
| `sessions` | New. Every session type of the pack: its symbol; its name, formed as the name of an operation is, from the contract and the type, such as `ssh/ssh` and `core/sudo`; the names of its settings; and the name of the setting that holds a session, if it has one |

`abi.ll` declares the symbols. The generator compares the session types and the settings of the plan with `sessions`, as it compares operations ([architecture.md](architecture.md), section 5.6).

### 13.16. What the generator writes for sessions

The rows are shown as text, as in section 13.4. `ses.main[0]` is the address of the first row of the table `ses.main`. The generator writes these tables without `unnamed_addr`, as it writes an `rcl_seq`: an address names a session.

**Managed sessions, and a session before a head.**

```rcl
sessions:
    web: ssh:
        host: "web01"
        user: "deploy"
        agent: true
    root: sudo via: web

root.exec "systemctl restart app"
```

```text
ses.main     rcl_session  { managed, "web", type rcl_session_ssh, profile "linux", kernel "Linux" }
                          { managed, "root", type rcl_session_sudo, via ses.main[0] }
the program  rcl_program  sessions ses.main, 2
                          steps { session, slot 0, args { host } { user } { agent } }
                                { session, slot 1 }
                                { invocation, op rcl_op_exec, args { cmd }
                                  props { target, ses.main[1] } }
```

**A group with its own session, and `on`.**

```rcl
group "Restart the web server":
    sessions:
        root: sudo

    on: root

    steps:
        exec "nginx -t"
        exec "systemctl restart nginx"
```

```text
ses.steps  rcl_session  { managed, "root", type rcl_session_sudo }
seq.steps  rcl_seq      sessions ses.steps, 1
                        steps { session, slot 0 }
                              { invocation, op rcl_op_exec, args { cmd } }
                              { invocation, op rcl_op_exec, args { cmd } }
the step   rcl_step     kind group
                        props { title } { on, ses.steps[0] } { steps, seq.steps }
```

`root` has no `via`, so it works through the target around the group. The two steps have no `target` row: they work on the target of their control, which `on` set. A hook of this group would work on `root` too, and `root` is closed after it.

**A module on a session, and a session without a declaration.**

```rcl
import "./webserver.rcl"

param domain: string

exec "nginx -t"
sudo.webserver domain: domain
```

```text
ses.main     rcl_session  { undeclared, "sudo", type rcl_session_sudo }
the program  rcl_program  sessions ses.main, 1
                          steps { invocation, op rcl_op_exec, args { cmd } }
                                { invocation, module mod.webserver, args { "domain" }
                                  props { target, ses.main[0] } }
```

The table of `webserver.rcl` holds nothing about its target. A step there without a session has no `target` row, and it works on `sudo` in this invocation and on another session in the next.

**A required session, and `using`.** The module `archive.rcl`, and its caller:

```rcl
primary param path: string

session backup: host

backup.exec ["tar", "-czf", "/srv/backup/app.tar.gz", path]
```

```rcl
import "./archive.rcl"

sessions:
    storage: ssh:
        host: "backup01"
        user: "backup"
        agent: true

archive "/var/lib/app":
    using:
        backup: storage
```

```text
ses.archive  rcl_session  { required, "backup" }
seq.archive  rcl_seq      sessions ses.archive, 1
                          steps { invocation, op rcl_op_exec, args { cmd }
                                  props { target, ses.archive[0] } }
mod.archive  rcl_module   name "archive", params { "path" }, seq seq.archive
ses.main     rcl_session  { managed, "storage", type rcl_session_ssh, profile "linux", kernel "Linux" }
the program  rcl_program  sessions ses.main, 1
                          steps { session, slot 0, args { host } { user } { agent } }
                                { invocation, module mod.archive, args { "path" }
                                  props { using, ses.main[0] } }
```

**`once: session`.** The manifest of the prelude marks `facts` (`language.md`, section 13.16):

```text
mod.facts  rcl_module  name "facts", seq seq.facts, operation 1, once 1
```

**The sessions of the inventory wrapper.** The wrapper is a scenario that `runcil run` writes (`inventory.md`, section 5.2), and the generator treats it like every scenario. Each of its two groups has the sessions of one host, for every iteration. With `--become`, the first group is:

```text
ses.check  rcl_session  { managed, "remote", type rcl_session_ssh, profile "linux", kernel "Linux" }
                        { managed, "root", type rcl_session_sudo, via ses.check[0] }
seq.check  rcl_seq      sessions ses.check, 2
                        steps { value, hostEntries } { value, hostArgs }
                              { session, slot 0, args { host } { port } { user } { agent } { verify } }
                              { session, slot 1, args { user } }
                              { invocation, op rcl_op_fs_stat, args { path } }
the group  rcl_step     kind group
                        props { title } { each } { concurrency } { policy.allowFail }
                              { on, ses.check[1] } { steps, seq.check }
```

- `fs.stat "/"` is the first operation that needs `root`, so it opens `remote` and then `root`, and the engine verifies the system of the host there (section 13.18). The iteration ends, and both are closed. This is the whole check of `inventory.md`: the tables hold nothing for it.
- With `--os darwin` the row of `remote` has `profile "darwin"` and `kernel "Darwin"`, and its step has one more argument, `os`.
- The second group has the same two rows in a table of its own. Its step is the invocation of the entry scenario as a module. It has no `target` row: the module works on the target of the group.
- The options that add `identity` and the passwords add arguments to the two `session` steps.

### 13.17. The target

The control has the field `target`: a session. An operation that needs a session and has no `target` row works on it.

| Execution (`sessions.md`, section 1.1) | The engine |
|---|---|
| The entry scenario | `rcl_run` makes a session of the type `local` and puts it into the first control. No table names it |
| A group with `on` | Runs the steps of the group, with their handlers, and the hooks of the group under a control with the session of `on` |
| An operation with a `target` row | Performs its tries on that session. Its control does not change, so its hooks work on the target of the scope that holds the step |
| A module invocation | Runs the sequence of the module under a control with the session of its `target` row, or with the target of its own control |
| A hook, a handler, a case, and every other step | Use the control that they get |

- A copy of a control keeps the target, as it keeps the deadlines (section 13.8). So a module that is invoked on a session passes it on to every module that it invokes without one.
- Each run of a sequence has the sessions of its table (section 13.18). A resolved address is a number of sequences outward and an index, so the engine finds the session of a row from the run that holds the step, as it finds a handler.
- A module has no frame around it. It gets sessions from two places only: the target of its control, and the rows that `using` bound.

A null session stands for a target. Which one depends on the place:

| A null session in | Is |
|---|---|
| `using` | The target of the control of the step |
| `via` of a managed row of a scenario | The target of the run of the sequence |
| `via` of a managed row of the `steps` of a group | The target of the step of the group: the target around the group, also when `on` names another one (`language.md`, section 25.11) |
| `via` of an undeclared row | The target of the steps of its sequence. In a group with `on`, that is the session of `on` |

The rows of `via` hold for a type that works through the target without the setting, which is `sudo`. The engine takes that target when it makes the session, not when it opens it.

### 13.18. The life of a session

The states are those of `language.md`, section 26.2: idle, opening, ready, lost and closed.

**Made.** When a run of a sequence starts, the engine makes one session for each row of its table, in the state idle. A session of the type `local` is ready at once and stays so. A required row gets no new session. It gets the session that the `using` row of the invocation names: the same one that the caller uses, not a copy. For the `steps` of a group the sessions are made when the guard of the group was found true, before its title and its policies, so that the hooks of the group have their target whatever fails later.

**Bound.** A step of the kind `session` binds the settings of its row. The engine evaluates `args` in their order with the frame of the sequence, checks each value against the limits of the contract of the type (`RCL4005` at the value), and gives the values to the session. The loader has matched each name with a setting. The engine adds the defaults of the contract, which the constant of the type holds (section 13.19), so a session has every setting that has a value before anything asks to open it. An undeclared session has the defaults alone. A failure ends the run of the sequence, and its owner fails as `sessions.md`, section 2.1, says: the run, or the group or the module invocation as with a failure of its binding. In a module, the rows of the kind `session` stand at the top of its sequence and belong to the binding of the invocation: the engine runs them after the defaults of step 2 of section 13.6 and before it reports `started`, as a default that fails has no `started` either. Nothing of a session is evaluated at a later time.

A setting that accepts a sensitive value, such as `identity` and `password`, is evaluated under the flag of section 8. The session type keeps such a value in a buffer that is wiped when the session ends, as `sudo` keeps its password (section 4.5). No event shows a setting.

**Needed.** An operation needs its session before each try, after its arguments are bound (`sessions.md`, section 2.2). Its session is that of its `target` row, or the target of its control. The engine then makes the session ready:

1. First the session that it works through, by these same steps. A failure there is the failure of this opening.
2. A session that is ready stays as it is, if its connection has not ended, and if the session below still has the connection that this one was opened through.
3. Otherwise the engine opens it, with up to three tries. A try is one call of `open` of the session type (section 13.19), with the bound settings, the connection of the session below, and the limits of the try of the operation. After each try the engine reports `opening`. Only `RCL5301` leads to a further try, after a wait of one second and then of three, each of them a `waiting` event with `session`. This is the rule of `sessions.md`, section 6.3, for `ssh`. A try of `sudo` never fails with `RCL5301`, so `sudo` has one try.
   A session of `ssh` that lost its connection gets more tries, every ten seconds, until its `reconnectTimeout` is over. The engine asks the session type for this time; the option `--reconnect-timeout` takes its place. The moment of the first try after the loss is a part of the need, so the times of two sessions do not add up. The deadline of the operation moves by the time that such an opening took, also for a thread that waits for the opening of another one. An opening that a deadline or a cancellation ended leaves the session lost: the next one waits again. The tries of `reboot` (below) do not wait.
4. After a try that gave a connection, the engine verifies the system of the machine (below). Then the session is ready.
5. A failure leaves the session idle, but for the stop of step 3. The try of the operation fails with it, at the position of the operation, with the outcome `notStarted`. The operation is tried again by the rule of section 3.2, with one addition from `execution.md`, section 3.2: `RCL5302`, `RCL5303`, `RCL5305` and `RCL5307` are never tried again, whatever the outcome. A new try starts with step 1. A try that a loss of its own `ssh` session ended gives up to three further tries, which `attempts` of the policy does not count.

- An operation that the mode leaves out in a dry run does not need its session.
- An operation can say in its code that it does not need its session ready. `fs.stream` is the one that says so: it never opens its session.
- An operation can refuse its session before the engine opens it. `reboot` refuses the machine of the program (below). The try then fails without an opening.
- An operation can ask for one more session inside its try: the session of a stream that it reads is made ready by the same steps when the read begins (`network.md`, section 10.4). Its `opening` events follow the `started` of the try.
- A managed session whose settings were not bound cannot be opened. An operation that needs it fails before its try, with `RCL5006` and the outcome `notStarted` at its position, and its message names the session (`sessions.md`, section 2.2). It reports no `started` and no `opening`.
- The `started` event of a try follows the opening of its session, so it names the machine. A try whose opening failed has no `started`. A try without an opening has one, and it names a machine only if the session is ready: `fs.stream`, and a `reboot` that is refused.

**Verifying the system.** One place in the engine does it, for every type and for every opening: the first one, one after a lost connection, and one after `reboot`.

| After a try that gave a connection | The engine |
|---|---|
| The row has no `kernel`, or the machine of the connection gives none (`kernel` of section 4.1) | Compares nothing. The session is ready |
| Both have one, and the two names are equal | The session is ready |
| Both have one, and the two names differ | Gives the connection up: the type ends it, no `closed` event reports it, and the scripted host gets no request `close`, because the session was never open. The opening fails with `RCL5307`, and no further try follows. The message has the name of the machine, the kernel that it reported, and `profile` of the row |

- A machine that does not name its system, and a read that does not end in time, are failures of the try: `RCL5307` and `RCL5301`. The session type reports them, because the read is a part of its try and of its `connectTimeout` (`sessions.md`, section 4.2).
- `sudo` and `local` give no `kernel`, and their rows have none. Nothing is read, and nothing is compared.
- The scripted host gives the `kernel` of the answer to `open` (`conformance/README.md`), and the same code compares it.

**One opening for all.** Operations on several threads can need one session. The first of them opens it, and the others wait for that opening (`sessions.md`, section 6.3).

- A session has a lock for its state. A wait for an opening observes the limits of its own operation (section 13.20).
- When the opening succeeded, all of them go on. When it failed, each of them fails with its failure.
- When a stop of the first operation ended the opening, the `RCL5003` or `RCL5004` belongs to that operation alone. One of the others then opens the session.
- A session whose type has the capability `concurrentOperations` performs their calls at the same time. Without it, the engine lets one try at a time use the session (`sessions.md`, section 2.3).

**Lost.** A connection is lost when it says so, or when a call of its machine failed with `RCL5304`. A session that works through a lost session is lost too: its connection was made of the other one. A session of the type `sudo` has no connection of its own. When one of its calls fails with `RCL5304`, or its opening does, the connection that was lost is that of the first session below it that is not `sudo`. That session is lost, and so is every `sudo` session between the two. `local` loses no connection, so below a `sudo` over `local` nothing is lost.

A session of the type `ssh` with `via` has a connection of its own, and it works through that of the jump host. When its opening does not end in time, either machine can be the one that does not answer. So the try then asks the jump host: it sends a request that every server answers, and waits for the answer for five seconds, or for `connectTimeout` of the jump host if that is shorter (rnclang/runtime#238).

| The jump host | The try fails with |
|---|---|
| Answers | `RCL5301`: the machine behind it does not |
| Does not answer, or its connection has ended | `RCL5304`. The session of the jump host is lost, as for `sudo`, and the next try of the operation opens it again |

Rejected: to call the jump host lost after every `RCL5304` of a session behind it. The other sessions through the same jump host would lose their connections, and their results of `once: session`, because one machine was restarted.

- Nothing happens at that moment. The calls that run on the session fail with `RCL5304` and the outcome `unknown`. The next operation that needs the session opens it again, by step 3, if its type has the capability `reconnect`. `ssh` and `sudo` have it, and `local` loses no connection, so `sessions.md` has no rule yet for a type without it.
- An `exec` whose machine keeps the process is the exception (section 4.3). Its try does not end. The operation asks the engine for its session again, waits as step 3 says, and calls `resume` of the new machine. This repeats as often as the connection is lost. The time of these waits counts as time of the operation, unless the process did not start.
- A lost session is not closed, and no `closed` event reports it.

**Closed.** The engine closes the sessions of a run of a sequence in the reverse order of the rows. `via` names an earlier row or an outer one, so a session is closed before the session that it works through.

| Sessions | Are closed |
|---|---|
| Of a scenario, managed and undeclared | When the steps, the handlers and the output of the sequence have run, all in the reverse order of the rows |
| Undeclared, of the `steps` of a group, of a hook and of a handler | At the same moment of their sequence. For the `steps` of a group that is before its hooks, which are sequences of their own |
| Managed, of the `steps` of a group | After the hooks of the group (`sessions.md`, section 2.4) |
| Required | Never by the module. Their owner closes them |

- A session that is ready is closed with `close` of its connection, and the engine reports `closed`, with the message of a failure to close. Such a failure changes nothing else.
- A session that is idle or lost is not closed and reports nothing.
- The same holds after a failure and after a cancellation. The runs end in the same order then, and the hooks of a cleanup have run before the sessions of their scope are closed.

**What a connection keeps.** The results of the operations with `once: session` live as long as one connection, and a session that is opened again starts without them (`language.md`, section 13.16).

An invocation of a module whose table has `once` takes these steps in its try. Its session is found as for an operation: that of its `target` row, or the target of its control.

1. If its session is ready and the connection holds a result for the sequence of the module, the try gives that result: the output and `changed`. No step of the module runs.
2. Otherwise the sequence runs, as for every module. If it succeeds and the session is ready then, the connection keeps the output and `changed`, by the address of the `rcl_seq` of the module. A failure keeps nothing.
3. Two such invocations on one session run one after the other, so the second takes the result of the first.

The guard, the title, the policies, the events and the hooks of such an invocation are those of every execution (section 13.6). It is a step like the others, with a shorter try.

**`reboot`** (rnclang/runtime#62) is the one operation that works on a session and not only on a machine. The machine has two calls for it, `bootId` and `reboot` (section 4.1), and the operation takes five things from the engine:

| `operations.md`, section 5.3 | The engine gives the operation |
|---|---|
| The machine of the program is refused before anything opens | Its session before the opening, and whether that session is the machine of the program: a session of the type `local`, or one that works through such a session. A refusal is `RCL5006` |
| The boot id is read, and the reboot starts | Nothing new. The engine makes the session ready before the try, as for every operation, and `started` names the machine |
| The loss of the connection is expected | A way to mark the session as lost. The sessions on the same system are lost with it: the session below a `sudo`, and every session that works through one of them |
| One try to reach the system, every five seconds | An opening with a single try and without the waits of step 3, for the session and for those that it works through |
| The sessions that worked through it and were open are opened again | The sessions that were ready through its connection when the reboot started. A session records which sessions were opened through its connection |

### 13.19. Session types and connections

This is what a session type provides: in the runtime now, and in an extension later ([extensions.md](extensions.md), section 4.3). A machine of a new kind, or a new way to reach a machine, comes in through these three parts and changes nothing in the engine.

| Part | Is | Holds |
|---|---|---|
| The contract | Data of the specification or of a package (`contracts/README.md`) | The settings, the interfaces that the type implements, the capabilities `concurrentOperations` and `reconnect`, and `profile`: where a session of the type gets its profile |
| The symbol `rcl_session_…` | A constant of the runtime | The facts of the contract that the engine needs, generated from the contract file as for an operation (section 3.3), and the call `open` |
| The connection | What `open` gives | The machine, and what a session needs that works through this one |

`open` is one try to reach the machine. It takes the bound settings, the connection of the session that the type works through, if it has one, and the limits of the try: the deadline and the cancellation that the operation observes (section 13.20). It gives the name of the machine for events (`sessions.md`, sections 4.2 and 4.3), and with it a connection or a failure with a code of `sessions.md`, section 6.1. The limit `connectTimeout` is a setting, so `open` keeps it itself.

| Call of a connection | Gives or does |
|---|---|
| `machine` | The machine of section 4.1. The operations work on it |
| `transport` | For a machine behind a shell, its transport (section 4.3): how a session that works through this one starts a command there. `sudo` takes it. A machine of another kind has none |
| `lost` | Whether the connection has ended. It makes no call to the machine |
| `close` | Ends the connection. It does not wait for the machine |

The types of the prelude:

| Type | `open` | The connection |
|---|---|---|
| `local` | None. Its sessions are the machine of the program: they are always ready, report no event and are never closed | The machine `local`, and a transport that starts a local process |
| `sudo` | Makes a `sudo` transport over the transport of the connection below, and tests it once (section 4.5) | `posix` over that transport |
| `ssh` | Connects, through `connect` of the machine below if `via` names a session, logs in, and reads `uname -s` (section 4.4) | `posix` over a transport that opens a channel for each command. Its machine gives `kernel` |

A later type takes one of two ways:

- **A machine with a POSIX shell that is reached in a new way**, such as a container, a serial line or another SSH client. The type implements the two traits of section 4.3 (rnclang/runtime#142). A `Transport` starts a fixed command and copies an input to it. A `Channel` reports what the command writes, how it ends, or that the connection was lost. `posix` over the transport is the machine: the scripts, the framing, the ending of a process and the file calls come with it, and so does the read of the kernel.
- **A machine of another kind.** The type implements the machine interface of section 4.1 itself.

The profile of a session is a matter of the check (`sessions.md`, section 1.3). At run time a type does what the form of `profile` in its contract asks for:

| `profile` | The type at run time |
|---|---|
| `build` | Nothing. The session is on the machine of the program |
| `{session: a}` | Works through the connection of the session of `a`, which `open` receives. It reads no system |
| `{argument: a}` | Reads the name of the kernel in every try and gives it as `kernel` of its machine. The generator has written the name that the profile expects into the row, and the engine compares the two (section 13.18) |

**The provider.** The engine does not call `open` itself. It asks the provider of the run, one of its parameters (section 2), with the type, the settings and the connection below.

- The provider of a program calls `open` of the type. For a session of the type `local` it gives the machine of the program.
- The scripted host of the conformance protocol (rnclang/runtime#23) is another provider. It sends the request `open` with the name of the type, the settings and the name of the machine below, and makes a connection from the answer. The calls of that connection are requests `call`, and its `close` is the request `close`. For a session of the type `local` it gives a connection whose calls are requests with the machine `local`, without `open` and `close`.
- A unit test of the engine has a third, with machines that the test scripts.

### 13.20. Stops and events of a session

A session needs no control of its own (section 13.8).

- An opening belongs to the try of the operation that needs the session. Its tries, the waits between them and the wait for an opening of another thread observe the limits of that try: the earliest of its deadline and the deadlines of its control, and the cancellation of the run. So the tries to open count toward the deadline of the operation, unless the session lost its connection (`sessions.md`, section 6.3).
- A stop ends the try to open, or the wait. `open` of a type takes the limits and ends when they pass. The engine then looks at its control first: under a control that is stopped, the opening fails with `RCL5003` or `RCL5004`, by rule 3 of section 13.8, whatever code the try reported. The session stays idle, or lost if the opening was one after a loss, and the outcome is `notStarted`: the operation was not sent (`sessions.md`, section 6.4).
- No opening starts under a control that is stopped, because no try of an operation starts there (rule 1).
- A call on a session that is ready is ended through its machine, as before (sections 4.3 and 5). The session stays ready.
- The steps of a cleanup use sessions like every step, and can open one, under the cleanup control.
- Sessions are closed when their runs end, so after the hooks of a cleanup. `close` does not wait for the machine. It needs no deadline, and a second request to cancel does not skip it.
- A lost connection is no stop. It fails the calls that run on the session, and the policies of their steps decide what follows.

The events are those of [events.md](../spec/events.md), section 4. This design adds no field.

| Field | Comes from |
|---|---|
| `session` of `opening`, `closed` and `waiting` | `name` of the row that made the session, which is the name of the type for an undeclared row (`events.md`, section 4). A session that a module borrows keeps the name that its owner gave it. The target of the entry scenario has no row, and its name is `local` |
| `machine` of `opening` | The name that the try gave, also for a try that failed |
| `machine` of `closed`, of the events of a step and of `handler` | `name` of the machine of the connection. An event of a step whose session is not ready has none: `fs.stream`, and a `reboot` that is refused (`sessions.md`, section 9) |
| `at` of `opening`, and of a `waiting` between two tries to open | `pos` of the step whose try opens the session. Inside an operation that is a module, it is the invocation of that operation |
| `session` in the marker `$stream` | `name` of the row (`network.md`, section 10.5) |

- `opening`, `closed` and the `waiting` between two tries to open are reported under a quiet control too. They are events of a session, not of a step inside the operation.
- A session of the type `local` reports neither.
- `opening` is reported after its try, so that it names the machine that the try reached (`conformance/README.md`).
- For a session that works through another one, the events of the session below come first.

### 13.21. What sessions change in interface 1

| Change | Effect on a generator for the interface before |
|---|---|
| `rcl_seq` and `rcl_program` have `sessions` and `session_count`, `rcl_prop` has `session`, and `rcl_module` has `once` | None. All of them are optional, and a generator leaves an optional field that it does not know zero ([architecture.md](architecture.md), section 5.6) |
| The table `rcl_session`, the kind `session`, the keys `on`, `target` and `using`, and `session_kinds` and `sessions` in `abi.json` | None |
| An operation works on the target of its control | None. A program without session rows has one target, the machine of the program, as before |

- Nothing breaks for a generator that builds its tables by the names of `abi.json`. The four tables grow by one or two words, so a module that spells its tables out by hand has to follow: the test modules of the runtime.
- `runcil` refuses a step on another session than `local` today (rnclang/runcil#335). rnclang/runcil#38 removes the refusal when it pins the pack of rnclang/runtime#33.
- The number of the interface stays 1 ([architecture.md](architecture.md), section 5.6).
- The layouts land with rnclang/runtime#33. rnclang/runtime#134 and #62 change no table.

### 13.22. Rejected for sessions

| Option | Reason |
|---|---|
| One table of all sessions in `rcl_program`, and a session named by its index, as rnclang/rnclang#264 first sketched it | A declaration has a session for every run of its scope: each iteration of a group, each invocation of a module. A flat table says nothing about that, so the engine would need a second structure for the scopes. And an index is arithmetic in the generator that only a run can test; the loader checks an address (section 13.11) |
| A session named by a depth and an index, as a variable is | Two numbers that fit no field: the reason of section 13.11 for `notify` |
| A session named by its text | A comparison of text at run time, and a second resolution of names next to that of the checker |
| The settings in slots of the frame | No expression reads a setting. A secret would stay in the frame as long as the scope, and the setting that is a session is no value. The session keeps its settings, the protected ones in wiped buffers (section 8) |
| The settings in the row of the session, evaluated when the run of the sequence starts | A setting of a session of a group can read a value of the group that stands before it, and of two failures the first in the source must count. A row of the step table has that order already |
| A field of `rcl_step` for the target | Most steps have none: the reason of section 13.11 for the body and the hooks |
| One key for `on` and for the session before a head | They differ. `on` holds for the hooks and the handlers of the group, and the session before a head does not hold for the hooks of its step |
| A `target` row in every step of a module | A module is one table for all its callers, and each caller gives it another session. The control carries what differs between two runs of one table, as it carries the deadlines |
| The target in a slot of the frame | A hook, a handler and a module would each need a rule for where it stands. And a module has no frame around it |
| A second address in `rcl_prop`, for the required session that a `using` row binds | One more word in every property of every program, for one key. The order of the rows says the same, and the loader compares the counts |
| The declared sessions of a group in the frame of its step | That frame has three slots, the same for every step (section 13.3). And the settings read values of the `steps` of the group, so their rows stand there in any case |
| A session type as a number or a name in the row | A table from names to types would keep every type in every program (section 2). A symbol keeps `ssh` out of a program without an `ssh` session |
| A kind of row, or a path of its own in the engine, for each session type | The owner decided on one abstraction for every execution context (rnclang/rnclang#208). `local` is a type without `open`, `sudo` is a type that works through another connection, and a later transport is one more symbol |
| The tries to open inside each session type | The events, the waits, the scripted clock, the stops and the wait of other operations would be written once for each type. A type implements one try |
| The check of the kernel inside `ssh` | Every later type would repeat it, and a type would need the expected name. The engine has the row and compares at one place |
| A table of profiles in the runtime | Section 4.4 rejected it. The row holds the one name that the run needs |
| A connection that connects again by itself | The engine has to know of a loss: the operation that ran has the outcome `unknown`, the results that the connection kept are void, and the sessions that worked through it are lost too |
| Sessions closed when their last user has ended | `sessions.md` closes them when their scope ends, in the reverse order of the declarations, and the events show the order |
| `once: session` as a property of the invocation | It is a fact of the operation, the same for every invocation: one word of the module table |
| The results of `once` in a table of the run, by the name of the session | A name has a session for every run of its scope, and a result is void when its connection is. The connection is what the result describes |

### 13.23. Points that the specification decided

The tables do not depend on these points, but the engine needs an answer to each. rnclang/rnclang#269 asked them, and the specification answers them. rnclang/runtime#33 follows the specification.

| Point | The specification |
|---|---|
| An operation needs a session whose settings were not bound. It happens in a hook of a group whose `on` names a session of the group, after a setting or a policy of the group failed | `sessions.md`, section 2.2: the operation fails before it starts, with `RCL5006` and the outcome `notStarted`, at the operation. Nothing runs on any machine |
| A setting of a session at the top of a module fails | `sessions.md`, section 2.1, and `execution.md`, section 2: a failure of the binding of the invocation, as a failure of a default is |
| An undeclared session in a setting or in `on`: `via: sudo`, `on: sudo` | `sessions.md`, section 1.2: it counts as declared just before the first session that names it, and in a group it belongs to the sequence that holds the group |
| `machine` of the events of an `ssh` and of a `sudo` session in a real run | `sessions.md`, sections 4.2 and 4.3, and `events.md`, section 4: the setting `host` of `ssh`, and for `sudo` its user, `@` and the machine below, such as `root@web01` |
| `session` of the events of an undeclared session | `events.md`, section 4: the name of its type, `sudo` |
| The outcome of a try whose opening a deadline or a cancellation ended | `sessions.md`, section 6.4, and `execution.md`, sections 3.5 and 8: `notStarted` while the operation was certainly not sent, and `unknown` once it may have been sent |

The run cases of `conformance/run/session-lifetime.yaml` show points 1, 2, 3, 5 and 6. Point 4 needs a real machine: the scripted host names its machines itself.

### 13.24. Checklists for sessions

**rnclang/runtime#33: sessions in the engine**

- Add `rcl_session`; `sessions` and `session_count` in `rcl_seq` and `rcl_program`; `session` in `rcl_prop`; `once` in `rcl_module`; the kind `session`; the keys `on`, `target` and `using`; `session_kinds` and `sessions` in `abi.json`. Update `docs/abi.md`, the generated contract, `abi-test` and the modules that are written by hand.
- Export `rcl_session_local` and `rcl_session_sudo`, each with a constant that the build generates from its contract. `rcl_session_ssh` comes with rnclang/runtime#32.
- Load the session rows with their sequences. Resolve every address of a row. Refuse the tables that section 13.15 lists.
- Add `target` to the control. Set it from `on` for the steps, the handlers and the hooks of a group, and from a `target` row for the sequence of a module. Perform an operation on the session of its `target` row, or on the target.
- Make the sessions of a run of a sequence, bind their settings at the rows of the kind `session` with the frame of the sequence, add the defaults of the contract, and bind the required rows from `using`.
- Make a session ready before a try that needs it: the session below first, up to three tries, the `opening` and `waiting` events, one opening for the operations that wait, and the outcome `notStarted`, also when a stop ends the opening. Call `open` through the provider of the run.
- Fail an operation whose session has settings that were not bound with `RCL5006`, before its try. Bind the session rows of a module before the invocation reports `started`.
- Never try an operation again after `RCL5302`, `RCL5303` or `RCL5305` (`execution.md`, section 3.2).
- Give an operation the machine of the connection. Honor `concurrentOperations` and `reconnect`. Let an operation say that it does not need its session ready, as `fs.stream` does, and let it ask for the session of a stream inside its try (rnclang/runtime#36).
- Mark a session as lost, with those that work through it, and open it again when it is needed.
- Close in the reverse order of the rows at the moments of section 13.18, and report `closed`.
- Keep the results of `once` with the connection.
- Test each of these with tables that a test builds by hand and a provider of the test. Pass the run cases `sessions.yaml`, `targets.yaml` and `session-lifetime.yaml` and the cases of `recovery.yaml` that need a session, with the scripted host of rnclang/runtime#23.

**rnclang/runtime#134: the system of a machine**

- Add `kernel` to the machine interface. `posix` reads `uname -s` with a script. `ssh` reads it in its try, within `connectTimeout`, and keeps the name. `sudo` and `local` give none.
- Fail the try with `RCL5307` for a machine that gives no name, and with `RCL5301` for a read that does not end in time or that loses the connection.
- Compare the name with `kernel` of the row in the function that opens a session, after every try that gave a connection. On a difference, give the connection up without a `closed` event, fail with `RCL5307` and the message of section 13.18, and make no further try. Never try the operation again after `RCL5307`.
- Give the scripted connection the `kernel` of the answer to `open`, and send no `close` after a difference.
- Pass `conformance/run/profiles.yaml`. Test against a real server that a session with `os: "darwin"` to a Linux machine fails with `RCL5307` before any process of a scenario runs.

**rnclang/runtime#62: `reboot`**

- Add `bootId` and `reboot` to the machine interface. `posix` has a script for each, and the scripted host sends them as the calls `bootId` and `reboot` (`conformance/README.md`).
- Let an operation refuse its session before the engine opens it, and give `reboot` its session. Refuse a session that is the machine of the program with `RCL5006`.
- Read the boot id, start the reboot, and mark the sessions of that system as lost.
- Every five seconds, make one try to open the session with those that it works through, or read the boot id if the session is ready. Go on after `RCL5301`, and end with every other failure.
- When the boot id differs, open again the sessions that were ready through the connection, and succeed.
- Change no table.

**rnclang/runcil#38: sessions and targets in the checker and the backend**

- Put into the plan what the rows need: the sessions of each scenario and of each group in the order of their declarations (rnclang/runcil#350), the undeclared sessions of each sequence, the session of each `on`, of each head and of each binding of `using`, and `once` of an operation of a manifest.
- Read `rcl_session`, the new fields, the kind, the keys, `session_kinds` and `sessions` from `abi.json`. A session type or a setting that the pack does not know is an error of the build.
- Write one table of `rcl_session` rows for each sequence that has sessions, in the order of section 13.15 and without `unnamed_addr`.
- Write one row of the kind `session` for each managed session, among the `value` rows as the source orders them. The function of a setting reads its names from the frame of the sequence, at depth 0.
- Write the `on`, `target` and `using` rows with the address of the row. Write none for `on: target` and for the prefix `target`.
- Write `once` into the table of an operation that is a module.
- Remove the refusal of a step on another session than `local`, and pin the pack of rnclang/runtime#33.
- Pass the run cases of sessions as built programs.

**rnclang/runcil#343: the expected kernel**

- Take the profile of each session and its `kernel` from the plan (rnclang/runcil#350).
- Write `profile` and `kernel` into the row of a session whose type has `profile: {argument: a}`. Leave both null in every other row, also for a required session.
- Test that the program of an `ssh` session with `os: "darwin"` holds `Darwin`, and that a module that is invoked on sessions of two profiles is one table.

### 13.25. Tags and the selection

[tags.md](tags.md) is the design of tags: a step carries tags, and `--tags` and `--skip-tags` select the steps of a run. This section gives the tables and the work of the engine. The rules are in [execution.md](../spec/execution.md), section 11.

**Decisions.**

| # | Decision |
|---|---|
| 1 | The selection is a pass over the tables before the run starts. It evaluates nothing and opens nothing, so a selection that cannot run ends the program with the status 2 before the first step. The pass makes the program of the run: a copy of the loaded program without the steps that are left out. The engine runs that copy and has no code for tags |
| 2 | A program without `@tags` has no table of this section: one zero word in each sequence, and five in the program. It does not hold the code of the pass either: a program with tags names the pass by a symbol, `rcl_selection`, as it names its operations (section 1, decision 6) |
| 3 | The data of the selection stands beside the steps, in a table of its own with one row for each step. `rcl_step` and `rcl_prop` do not grow ([architecture.md](architecture.md), section 5.6) |
| 4 | A row holds the tags that its own directive writes. Inherited tags are known only when the program starts, because a module is one table for all its invocations, so the pass carries them down |
| 5 | A row lists what the functions of its step read. The pass needs it for the refusal now, and the modes that add steps (`--with-read-deps`, `--with-deps`) need nothing more from the generator |
| 6 | The interface gets no new function, and its number stays 1: the new tables and fields are optional |

**The tables.**

```c
/* New. A tag of the program. */
struct rcl_tag {
    const uint8_t *name;
    uintptr_t name_len;
};

/* New. A name that the functions of a row read. */
struct rcl_read {
    const struct rcl_step *step;         /* the row that binds the name: a step with a name after `as`, or a `value` row */
    uintptr_t pos;                       /* the name in the expression */
    uintptr_t output;                    /* optional: 1 if the expression reads the output of the result */
};

/* New. One row for each row of `steps` of a sequence. */
struct rcl_sel_step {
    const uintptr_t *tags;               /* optional: the symbols of `@tags` before the step, as indexes into `tags` of the program */
    uintptr_t tag_count;                 /* optional */
    const struct rcl_read *reads;        /* optional */
    uintptr_t read_count;                /* optional */
    uintptr_t read_only;                 /* optional: 1 if the argument `readOnly` of the invocation is the constant `true` */
};

/* New. The data of the selection of one sequence. */
struct rcl_sel {
    const struct rcl_sel_step *steps;    /* optional: as many rows as the sequence has steps, in their order */
    const uintptr_t *unit_tags;          /* optional: the symbols of `@unit.tags` of the file, for the sequence of a scenario */
    uintptr_t unit_tag_count;            /* optional */
    const struct rcl_read *output_reads; /* optional: what `output` of the sequence reads */
    uintptr_t output_read_count;         /* optional */
};
```

| Table | New field | Holds |
|---|---|---|
| `rcl_seq`, `rcl_program` | `sel` | The address of the `rcl_sel` of the sequence. Optional |
| `rcl_program` | `tags`, `tag_count` | The tags of the program, in ascending order of their names by bytes. Optional |
| `rcl_program` | `selection` | The address of `rcl_selection`, the data symbol of the pass. It is written exactly when `tags` is written. Optional |
| `rcl_program` | `select` | The address of the `rcl_module` where the selection starts. Optional: without it the selection starts at the program |

- A program has these tables if a file of it holds `@tags` or `@unit.tags` after the selection of source ([language.md](../spec/language.md), section 40.5). Then every sequence has an `rcl_sel`, also the sequence of a hook and of a handler: the selection does not reach into them, but the pass reads what their steps read. A program without a tag leaves `sel`, `tags` and `selection` zero.
- `tags` of the program holds every symbol of a `@tags` or `@unit.tags` of the program once, `always` and `never` only if a directive writes them. The engine finds the two special tags by their names.
- `tags` of a row holds the symbols of the directive before that step, in the order of the source. The generator does not add the tags of the steps around it, of the file or of an invocation.
- `unit_tags` is written for the sequence of a scenario: `rcl_program` for the entry file, and the `seq` of an `rcl_module`. The sequence of a group, a case, a hook and a handler leaves it zero.
- `reads` of a row lists every name of a step or of a `values` binding that an expression of the row reads: the guard, the title, the policies, the arguments, `each` and the limits, the subject of a `match` step, `output` and `outputs` of an invocation, the expression of a `value` row, and the settings of a row of the kind `session`. A name that is read several times stands once, with the position of its first read in the order of the source; `output` is 1 if one of the reads needs the output. A parameter, a name of `each`, `result`, a secret and a static resource are no reads: no step binds them.
- `step` of a read is the address of a row of `steps` of a sequence around the place, the sequence of the row included. It never names a row of another module: a module sees no name of its caller.
- `output` of a read is 1 unless the expression only reads common fields that are no output: `status`, `outcome`, `succeeded`, `failed`, `skipped`, `changed`, `attempts`, `duration` and `error`. A read of `output`, of `items`, of `iterations`, of a result field of a contract, of a field through the result ([language.md](../spec/language.md), section 39.8) and of the result as a whole needs the output. For a `value` row the flag means nothing and is 0.
- `read_only` is written for an invocation of an operation whose contract has `planning: conditional`. It is 1 when the checker knows that the argument `readOnly` is `true`: a literal, `exec.read`, `probe`, or a constant from `defaults`. The engine already knows from the constant of an operation whether its contract only reads (section 3.3). So the pass can tell three kinds of operations apart: one that only reads by its contract, one that only reads by the word of its author, and every other. Rule A does not use the field, and the engine does not load it yet.
- `select` is for a program that a tool writes around an entry scenario, the wrapper of [inventory.md](../spec/inventory.md), section 5. The steps of such a program are outside the selection, and the selection starts in the sequence of the named module, the entry scenario. The tags of the program are then the tags below that module. A wrapper can always write `select`: in a program without tags the loader accepts and ignores it.
- `selection` is the address of a data symbol of the runtime, as `op` of a step is (section 3.3). Generated code takes the address and never reads the symbol. It is what links the pass into the program, so a program without tags does not pay for it: measured, the pass is about 24 KB of a program for `linux/amd64` (rnclang/runtime#254).
- The sessions that a step uses are already in the tables: `on`, `target` and `using` rows, and `via` of a session row (section 13.15). The settings of a managed session are the arguments of its row of the kind `session`, and that row has its `reads`.

**The loader** resolves `step` of every read once, as it resolves a `notify` row: it looks for the row among the steps of the sequences around the place, from the innermost outward, and stops at the sequence of the module. The result is a number of sequences outward and an index. It refuses a table that the generator does not write: an `rcl_sel` whose sequence has steps and no `steps` rows; a tag index outside `tags` of the program; `tags` on a `value` or a `session` row; `unit_tags` on a sequence that is no scenario; a read that names no row around its place, a row that binds no name, or a row after its own in the same sequence; `sel` without `tags` of the program; `tags` without `selection`, and `selection` without `tags`; `tags` of the program that are not in ascending order, because `--list-tags` prints them as they stand; and `select` that names no module that a step of the program invokes.

**`abi.json`.**

| Key | New content |
|---|---|
| `tables` | `rcl_tag`, `rcl_read`, `rcl_sel_step`, `rcl_sel`, and the new fields of `rcl_seq` and `rcl_program` |

`abi.ll` declares `rcl_selection`, as it declares the symbols of operations. `abi.json` has no key of its own for it.

**What the generator writes.** The rows are shown as text, as in section 13.4.

```rcl
@tags(always)
facts as f

@tags(config)
file "/etc/app.conf" as conf:
    content: "family=$(f.output.os.family)\n"

values:
    restart: conf.changed == true

@tags(restart)
service.restart "app" when restart
```

```text
tags         rcl_tag    { "always" } { "config" } { "restart" }

sel.main     rcl_sel    steps   { tags [0] }
                                { tags [1], reads { step main[0], output 1 } }
                                { reads { step main[1] } }
                                { tags [2], reads { step main[2] } }

program      rcl_program  steps main, sel sel.main, tags tags, tag_count 3, selection rcl_selection
```

**The state of a sequence.** The selection is worked out in the pass before the run. The control of section 13.8 does not change. The pass goes down through the sequences with one of five states:

| State | Holds for | Its steps |
|---|---|---|
| outside | The program that `select` names a module of, until the sequence of that module starts | All are performed |
| whole | A hook, a handler, and the sequence of an operation that is a module | All are performed |
| barred | A sequence below a closed gate, or below a tag of `--skip-tags` | None is selected |
| not wanted | A sequence below no tag of `--tags` and no `always` | One is selected if its own tags make it wanted |
| wanted | A sequence below a tag of `--tags` or `always`, and every other sequence of a run without `--tags` | One is selected unless its own tags bar it |

`T` is the set of `--tags`, `S` that of `--skip-tags`. A list `L` of tags changes the state of what stands below it:

1. The states outside, whole and barred stay.
2. If `L` holds a tag of `S`, or holds `never` and no tag of `T`, the state is barred.
3. Otherwise, if `L` holds a tag of `T` or `always`, the state is wanted. Otherwise it stays.

The selection starts at the entry scenario, or at the module of `select`, with the state wanted without `--tags` and not wanted with it. The list `unit_tags` of a scenario acts at the start of its sequence, and the `tags` of a row act on the row and on its sequences. So five values take the place of the set of inherited tags.

- An invocation of an operation, also of an operation that is a module, is selected in the state wanted. In the states outside and whole it is performed like every step there.
- A group, a `match` step and an invocation of a module that is no operation are entered if a step of their sequences is selected or entered. The sequences of hooks do not count.
- If their sequences hold no operation, at any depth, they are entered in the state wanted too. The state is that of the sequence: for a module, the state after `unit_tags`. Such a step does not count as a selected operation in the second check of the pass.

**The pass before the run.** It runs after the arguments are bound and before the record starts, the secrets are asked for or a session is opened. It runs only if the program has `tags` and the command line has `--tags` or `--skip-tags`, or a list of the program holds `never`.

1. Every symbol of `T` and `S` is a tag of the program. Otherwise the command line is not valid.
2. With `--tags` or `--skip-tags`, at least one operation is selected. Otherwise the command line is not valid. A run without the two options can select nothing: it performs nothing and succeeds.
3. The reads are checked, from the roots: every selected operation and every entered step, with the hooks of each and the handlers that each can notify. With `--run-handlers`, every handler of an entered sequence is a root. Inside a hook, a handler and an operation that is a module, every step is a root.
4. A read of a root is followed to its row. A `value` row is followed to its own reads. A row of the kind `session` is reached from the session rows that a root uses, also through `via`, and followed to its reads. A step that is selected or entered has a result. If the read needs its output and the step holds a sequence with an output, `output_reads` of that sequence are followed: of the `steps` of a group, of every case of a `match` step, and of the module of an invocation.
5. A read that ends at a step that is neither selected nor entered is the refusal: `RCL2012`, at `pos` of the first read of the chain, with the position of that step. For a session that a root uses, the chain starts at the read of the setting. Of several refusals, the one with the first position is reported: by the bytes of the path of the file, then by the line, then by the column.

**The program of the run.** The pass makes a copy of the loaded program, and the engine runs the copy. The engine has no code for tags, and the pass and the run cannot disagree.

- A step that is neither selected nor entered is not in the copy. The pass gives a list of these steps beside the copy: the position, the tags and the reason of each, for a report and for the modes that add steps.
- A `value` row whose reads end at a step without a result stays as a row that gives Missing. It still separates two batches of a group with `concurrency` ([execution.md](../spec/execution.md), section 6.1).
- A row of the kind `session` whose reads end there stays without its settings. No step of the run uses that session, or the pass has refused.
- An output whose reads end there is absent, so the result of its owner has no output. If it is the output of the program, the run writes none, and the program says so in a warning.
- Handlers and the rows of the table of sessions stay in their places, so a `notify` and an address of a session name the same row as before.
- An operation that is a module is shared with the loaded program and not copied, so `once: session` finds its kept result. Another module is copied once for each state that reaches it, not once for each path.
- The settings of the sessions that a module declares at its top belong to the binding of its invocation (section 13.6). The copy keeps this boundary where the loaded sequence has it. A row never moves into the binding because the step before it is left out: a `value` row that follows such a step still fails as a part of the module, which `allowFail` of the invocation covers.

A run without a selection makes no copy: the program has no `tags`, or the command line has neither option and no list holds `never`. Handlers, hooks, deadlines, cancellation, sessions and the mode of a dry run need no change. They only see the steps of the copy.

**Events and the record.** A step that the selection leaves out reports nothing. The `start` line of the record and the event `end` have `tags` and `skipTags`: the tags that the option gave, each once, in ascending order of the bytes of the names ([tool.md](../spec/tool.md), [events.md](../spec/events.md)). An output that is not written gives an event `warning`.

**The options.** `--tags`, `--skip-tags` and `--list-tags` are options of a program ([tool.md](../spec/tool.md)). `--list-tags` prints `tags` of the program, one name on a line, and runs nothing. A program without tags prints nothing. `--tags` or `--skip-tags` with a symbol that the program does not have is an error of the command line, so in a program without tags every use of them is. Such a program needs no pass for this: the options and their errors are a part of the command line of every program.

**Not built now.** The owner decided that two modes follow, with provisional names: `--with-read-deps` adds the steps that a root reads and that only read, and `--with-deps` adds every step that a root reads. The tables above are enough for both: the pass already follows every read, `read_only` and the constant of an operation say what only reads, and a step that `--skip-tags` names is never added. A mode then turns a refusal of step 5 into a step that is performed, and its event says which read added it. Nothing of this is in the first version.

**Checklists.**

*The engine.*

- Add `rcl_tag`, `rcl_read`, `rcl_sel_step` and `rcl_sel`; `sel` in `rcl_seq` and `rcl_program`; `tags`, `tag_count`, `selection` and `select` in `rcl_program`. Export `rcl_selection`, and reach the pass only through it. Update `abi.json`, `abi.ll` and `docs/abi.md`.
- Load the tables with their sequences, resolve every read, and refuse the tables that this section lists.
- Add `--tags`, `--skip-tags` and `--list-tags` to the options of a program: lists with commas, repeated options, and the errors of [tool.md](../spec/tool.md).
- Make the pass before the run, with the five states and the three errors. Report `RCL2012` with both positions and end with the status 2.
- Make the program of the run in the pass: without the steps that the selection leaves out, with the marked rows and outputs emptied, and with each module copied once for each state. Give the list of the steps that are left out.
- Write `tags` and `skipTags` to the record and to the event `end`, and report a warning for an output that is not written.
- Test each of these with tables that a test builds by hand. Pass the run cases and the tool cases of `tags.yaml`.

*The checker and the generator.*

- Parse `@tags` and `@unit.tags`, check them (`RCL1201`, `RCL2011`), and keep them in the canonical text.
- Put into the plan: the tags of the program; the symbols of each directive, with their positions; `unit` tags of each file; for each step, each `values` binding, each managed session and each output, the names of steps and bindings that its expressions read, with the position and the flag `output`; and the constant `readOnly` of an invocation.
- Report `RCL2012` for the selection of a run without options.
- Write the tables of this section for a program that has a tag, with `selection`, and none for a program without one. Mark the entry scenario in the wrapper of a run over an inventory with `select`.
- Add `--tags`, `--skip-tags` and `--list-tags` to the options that a parameter cannot take (`RCL2210`), and list the tags of a scenario in `doc`.
- Pass the syntax, check and tool cases of tags, and the run cases as built programs.
