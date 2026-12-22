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
| 6 | Operations, functions and session types are reached by symbol, never through a table of names. A program holds only what its scenario uses |
| 7 | The composed operations are not in the runtime. They are Runcil modules in `std/` of the specification repository |
| 8 | A local-only program stays below 1.5 MB, one with network steps below 2.7 MB, and one with SSH below 3.5 MB. CI enforces the limits. A program pays only for what its scenario uses |
| 9 | Every run writes a record of what it did to a default place, line by line while it goes on. Nothing continues from a record: a run that failed is run again |
| 10 | Nothing waits forever for a machine. Every operation has a deadline by default, except `sleep`, which ends by itself, and the two prompts, which wait for a person. A connection is opened with three tries of 30 seconds each, and a process on another machine is ended when its deadline passes |
| 11 | Every sequence of steps is one kind of table, and one function of the engine runs it: the steps of a scenario, a group, a hook, a case, a handler and a module. A frame is written by one thread (section 13) |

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
| `engine` | Sequences, one execution of a step, policies, repetition, groups, selection, handlers, hooks, deadlines, cancellation, modes | `value`, `event`, `host` |
| `host` | The interface of a machine, and its types: requests, results, failures, channels | `value` |
| `host::local` | The machine of the program | `host` |
| `host::posix` | A machine behind a channel that runs `sh`: the scripts, the framing, the parsing of answers | `host` |
| `host::ssh` | The SSH transport for `posix` | `host::posix`, `russh` |
| `host::sudo` | A wrapper around any machine | `host::posix` |
| `op` | The primitive operations: `message`, `sleep`, `fail`, `prompt`, `random.string`, `exec`, `file`, `fs.*`, `http.*`, `net.*` | `engine`, `host` |
| `net` | The HTTP client: requests, redirections, proxies, TLS, trust (section 6) | `host`, `rustls` |
| `event` | The events, the two sinks (text for a person, JSON lines), and the record of a run | `value` |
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

The operations `file`, `fs.*`, `directory` and the others are written against this interface once. `spec/operations.md` defines their results for every machine.

Four calls hold rules of the operations, because the order of the steps and the kind of the entry belong to the result of an operation (`operations.md`, chapters 4 and 5):

- `write` takes `validate` and `backup`. Both are steps between the creation of the new file and the rename (section 6), so an operation cannot do them before or after the call.
- `directory` is a call of its own. The operation `directory` (`operations.md`, section 4.7) creates a directory that only the user of the session can use, then sets its owner and group, then its mode, and compares only the lowest nine bits of a directory that exists. No other call creates a directory, and `write` is about files.
- `remove` takes the kind that it may remove: a regular file or a link for `file` with `state: "absent"`, an empty directory for `directory` with `state: "absent"`. Each operation fails with `RCL5203` on another kind, so the kind is checked in the call that sees the entry.
- `create` makes the file of `random.string` with `path` (`operations.md`, section 5.2). The hard link is the step that fails when another run made the file first, and the call then reads that file, so two runs agree on one value. `write` replaces a file, so it cannot do this. The call never replaces a file and never changes one that exists. A machine without it fails the operation with `RCL5006`.

A failure carries `changed`: `false`, unless the call made a change before it failed (`operations.md`, chapter 4). `write` sets an owner, a group or a mode in place, the owner and the group first, when only they differ; if the mode then fails, the owner has changed. `directory` can create the directories on the way and then fail on the owner. A write through a new file fails only before the rename, and its failure carries `false`, also when the copy for `backup` was made (`operations.md`, section 4.2).

### 4.2. `local`

Written against the operating system: `std::process`, `std::fs`, and `libc` for owners, groups and signals.

- It needs no shell, except for the operation `sh`.
- An owner or a group is a name or a number. A name is looked up in `/etc/passwd` or `/etc/group` first. Then, on Linux, with `getent` if the machine has it: a static program has no other name service. On macOS, with `getpwnam_r` or `getgrnam_r` of the system library. macOS has no `getent`, and its users are in its directory service, not in `/etc/passwd`. A program for macOS links `libSystem` ([architecture.md](architecture.md), section 4.1), so it can ask the directory service. Without this, `owner` with the name of a user of the Mac fails.
- `connect` resolves the name and tries each address in turn, with a limit for each, so that an address without a route does not use up the whole time. **Measured**: a plain connection to a name waited more than 90 seconds on an IPv6 address that had no route.

### 4.3. `posix`: a machine behind a shell

`ssh` and `sudo` reach a machine through a channel that starts a command and connects its input and outputs. Everything else is shared.

- Each call is one start of `sh`. Its command line is a fixed bootstrap. The script for the call, the environment and the input follow on standard input.
- No value is ever part of a command line. This is the rule of `sessions.md`, and the bootstrap is how it is met.
- The answer is framed by a mark that is random for each call. Text that a login or `sudo` prints before the mark is ignored.
- The scripts find the program in `PATH`, tell "not found" from the exit code 127, and report a failure as a record that the runtime parses. Messages of the system are never parsed.
- A file is written with `cat` into a new file next to the target, which then takes its place with `mv`. `create` writes its new file in the same way and links it to the path with `ln`, which fails if something has the path. A file is read with `cat`. A directory is made with `mkdir`, `chown` and `chmod` in one script, in the order of section 4.1.
- When a deadline passes or the run is canceled, the machine starts one more `sh` through its channel. It sends `TERM`, and `KILL` five seconds later. The operation fails at once and does not wait for this. Closing the channel alone is not enough: a server need not end the process then. "Ending a process" below says what gets the two signals.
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
- The machine waits until the script that sends the signals has started, not until it ends. If the deadline passes before the shell has reported, or the connection is lost, the machine can only close the channel.
- Rejected: a walk through the tree of processes with `ps`. It misses a process whose parent has ended, and three of the six images above have no `ps`. Also rejected: a shell that stays as the parent of the program, which the job control of bash would need. The channel would then report the exit code of that shell, and a program that a signal ended would look like one that ended with a code.

Not part of the MVP: one long-lived helper per session in the place of one `sh` for each call. The real remedy for many round trips is to compile the part of a scenario that concerns one host and run it there. `runcil build` makes that possible; the design is a later step.

### 4.4. `ssh`

Decision: the crate `russh`, version 0.66 or later, with the feature `ring` and without its default features.

Reasons:

- It is a client library in Rust that is maintained and complete for this use: keys, the agent, passwords, exec channels, a connection through another connection, keep-alive.
- Keys and passwords stay in the memory of the program. Nothing is written to a file, and no other program must be installed on the controller.
- Its behavior is the same on every controller.
- **Measured**: a client that logs in and runs a command is a static program of 1.59 MB. That is 1.16 MB more than the base.

What it costs:

- **Measured**: `russh` 0.66.2 does not build without `ring` or `aws-lc-rs`. Both hold C and assembly. That code is not in the bitcode. The pack carries it as native objects in `rt-native.a`, built by the CI of the project for each target. A user notices nothing.
- It needs `tokio`. **Measured**: `tokio` with a single-thread runtime, processes and timers adds 90 KB.

How it is used:

- One background thread runs a single-thread `tokio` runtime. It starts when the first SSH session opens. The engine stays blocking: a call sends a task to that thread and waits for its answer.
- One connection for each session, one channel for each call. A server that refuses a channel because too many are open is asked again.
- Login tries the key, then the agent, then the password, as `sessions.md` says. Nothing is asked on a terminal.
- After the login, the session runs `uname -s` once through its channel, before any call of a scenario, and gives the output as `kernel`. The engine compares it with the name that the program holds for the profile of the session, and fails the opening with `RCL5307` if they differ. The checker puts that name into the plan with the session: the runtime has no table of profiles. `sudo` and `local` implement no `kernel`: a `sudo` session has the machine of its `via`, and a program runs on its build target.
- A connection is opened with up to three tries, with waits of one and three seconds. Only a machine that cannot be reached leads to a further try: a failure before the login changed nothing, so the try is always safe. A refused key or login is never tried again. There is no setting for this; the record `reconnect` of GDX is gone. Each try has the limit `connectTimeout`, 30 seconds.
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

`sudo` wraps the channel of another machine: it starts `sudo` there and lets `sudo` start `sh`.

- Without a password: `sudo -n`. With one: `sudo -S` with an empty prompt, and the password as the first line of the input.
- The password is tested once, when the session opens.
- If `sudo` refuses, the call fails with `RCL5305`.
- `sudo` over `ssh` is this wrapper around an SSH channel. `sudo` over `local` is the same wrapper around a local process. There is no code for the combination.
- A `sudo` that needs a terminal is not supported. `sessions.md` requires the opposite of the machine.
- `connect` is that of the machine below. The network of a machine is the same for all its users.

### 4.6. Not built now: one run on a machine at a time

Two runs on one machine at the same time can fight over files and over the lock of the package manager. Ansible has no protection against this, and Puppet and Terraform have a lock. For Runcil it is a later issue: a lock on the target that lives as long as the session, so that a crash or a lost connection releases it, and a second run that fails at once and names the first. Until then, files are replaced in one step, and `package` waits for the lock of the package manager.

### 4.7. One test matrix

`local` and `posix` are two implementations of one interface. They must not drift.

A single set of tests describes the behavior of a machine: every call, with the edge cases of `operations.md` (a link to nothing, a file that is not text, a program that is not found, a working directory that does not exist, an owner that cannot be kept). The set runs against `local`, against `ssh` to a container, against `sudo` over `local` and against `sudo` over `ssh`, in CI.

## 5. Processes

- A process is started without a shell and without a terminal. Its input is a pipe that the runtime closes after the input, or at once.
- The runtime searches `PATH` itself, in the environment that the process gets, as `operations.md` requires.
- The process is the leader of a new process group.
- Two threads read standard output and standard error to their ends. If the tool asked for it, each piece is also reported as an `output` event.
- When the run is canceled or a deadline passes, the runtime sends `SIGTERM` to the group, waits up to five seconds, and sends `SIGKILL`. The operation fails with `RCL5004` or `RCL5003` at once and does not wait for that. A process on another machine is ended through its machine, with the same two signals (section 4.3).
- Every operation has a deadline, also when the scenario gives none: the default of its contract, which is 10 minutes when the contract names none ([spec-review.md](spec-review.md), section 5.7). The one exception is a contract that says `timeout: none`. `sleep`, `prompt` and `prompt.secret` have it, so they have a deadline only when the step gives one with `policy.timeout`.
- An input from a stream is copied by a third thread, in pieces of 64 KiB.

## 6. Files, HTTP and streams

**Files.** `write` on `local`:

1. Describe the target. Follow a link as `operations.md` says.
2. If the content is a value, read the target and compare.
3. Create a new file in the directory of the target with the mode `0o600`. Only the user of the session can read it.
4. Write the content.
5. If the content was a stream, compare the two files now.
6. Set the owner and the group, and then the final mode.
7. On a machine with SELinux, give the new file the label of the file that it replaces. A file that replaces nothing gets the label that the policy has for its path, with `restorecon`, after the rename of step 11.
8. If the operation has `validate`, run that command with the path of the new file as its last argument. If it fails, remove the new file and fail with `RCL5206`: the target is as it was.
9. Flush the new file to the disk.
10. If the operation has `backup` and the new file replaces a file that exists with other content, copy that file to the path of `backup`, as a write of its own: a new file next to it with the mode of the target, or `0o600` if the path is a symbolic link, flushed, then renamed. If the copy fails, remove the new file of step 3 and fail with the code of the copy: the target is as it was.
11. Rename the new file over the target, or remove it if nothing differs. After a rename, run `restorecon` for a path that had no file, and flush the directory.

Steps 7 to 11 come from the problems of other tools. A file that is replaced without its label can no longer be read by its service (ansible/ansible#3412, #87285). A file such as `sudoers` or `sshd_config` that is wrong locks the operator out, so Ansible and Puppet both have a validation command. A rename without a flush can leave an empty file after a loss of power.

The order of steps 3 to 6 is a security rule. A new file gets its group from the directory or from the user. With the final mode from the first moment, say `0o640`, that group could read the content before the requested group is set. The mode comes after the owner for a second reason: changing the owner clears the set-user-ID and set-group-ID bits.

*After the rename nothing fails.* The rename is the point of success. Two things follow it: `restorecon` for a path that had no file, and the flush of the directory. If one of them fails, `write` still succeeds and says that the file changed. It returns a warning with the path and the reason, and the run prints it on standard error, as it does for a record that cannot be written.

- A failure at this point would hide the change. The file has its new content, so the next run finds nothing to do, reports no change and notifies no handler.
- A directory that was not flushed costs little. After a loss of power it holds the old file or the new one, each of them whole, and the next run sets it right.
- A file system that cannot flush a directory at all gives no warning.
- So every failure comes before the rename. After a failure the target is as it was, and no temporary file stays.

`posix` does the same in its script: `umask 077`, the content, `chown`, `chmod`, the label, the validation, `sync` of the file, the copy for `backup`, `mv`, then `restorecon` for a new path and `sync` of the directory. What follows `mv` cannot fail the call: the script reports it as a warning.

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

- For an `https` address: `https_proxy`, `HTTPS_PROXY`, `all_proxy`, `ALL_PROXY`, the first that is set. For an `http` address: `http_proxy` in lower case only, then the two `all_proxy` names. `no_proxy` or `NO_PROXY` lists what goes direct: `*`, names with their subdomains, addresses, and blocks in CIDR form, each with an optional port.
- The proxy is reached through `connect`, so it is the proxy as the machine of the session sees it. For `https` the client asks the proxy for a tunnel with `CONNECT`.
- A user name and a password in the address of the proxy are sent as Basic authentication. They are never shown.
- A proxy with another scheme than `http` fails the operation with `RCL5501`. It is not passed over in silence. Proxies over TLS and SOCKS can follow.

*The client.*

- A body with a known length has `Content-Length`. A stream of unknown length is sent in chunks. The client asks for no compression.
- A redirection is followed as `network.md` says for the operation. `user`, `password` and the headers `Authorization` and `Cookie` go only to the scheme, host and port of the first address.
- `connectTimeout` limits `connect`. The deadline of the operation and a cancellation end the channel.
- The address, the headers, the body and the credentials go to the server and nowhere else. No process gets them.

*Cost.* **Measured**, static programs for `x86_64` with musl, stripped:

| Program | Size |
|---|---|
| A TCP connection and a request written by hand | 418 KB |
| The same over `rustls`, `ring`, `webpki-roots` and `httparse` | 1,418 KB |
| That without the compiled-in roots | 1,352 KB |
| The same request with `ureq` | 1,684 KB |

A network step costs about 1.0 MB, of which the roots are 66 KB. A program without such a step pays nothing: the operations are reached by symbol. **Measured**: a scenario without the TLS operation had no symbol of `rustls`, `webpki` or `ring`, with merged bitcode and with native objects.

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
- A program takes a secret from `--secret-env`, `--secret-file`, `--secret-fd`, the variable `RUNCIL_SECRET_name`, or a prompt. `--secret-fd name=N` reads the value from an open file descriptor to its end; this is how `runcil run` and an installer hand over a value without a file and without the environment. The variables `RUNCIL_SECRET_…` are removed from the environment that the processes of the scenario inherit.
- A secret reaches a process through its input or its environment, and a remote machine through the input of the channel. It is never part of a command line. A test in CI runs a scenario with a secret and searches the arguments of every process that was started.
- When a program loads its first secret, it turns off core dumps for itself.
- Redaction in events uses the marks of the tables. The runtime does not search output for secrets.
- The output of a process that got a value that is not public, in `env`, in `stdin` or through `expose`, is not public either, unless the step says `sensitive: false`. The checker decides this, so the marks of the tables already hold it. A failure of such a step still shows its code, its position, its machine and the exit code.

Not done: locking memory against swapping. It needs privileges that an installer often does not have.

## 9. Progress and events

A run reports events to a sink. There are two.

**Text, for a person**, on standard error. This is the default.

- One line for each step that has a title, when it ends: its status (`ok`, `changed`, `skipped`, `failed`), the title, and the duration if it is above one second.
- A step whose guard is false prints no line. The title is evaluated after the guard, as `language.md` says, and it can need values that exist only when the guard is true. The last line counts the step as skipped. With `--verbose` it prints `skipped`, the name of the operation and the position.
- A group prints its title, and its steps are indented under it.
- On a terminal, the step that is running is shown with its elapsed time, and the line is rewritten when it ends. Without a terminal, only finished lines are written.
- A step with `each` shows a counter: 3 of 12.
- The text of `message` is printed as it is.
- A failure prints the code, the position, the machine, the title, and for a process the command as a list with redacted parts, the exit code and the end of both outputs, unless the result is sensitive.
- Without a terminal, a step that runs for more than a minute prints one line each minute: the machine, the step, the time so far. A log then shows a step that hangs.
- After a failure, the handlers that were notified and did not run are listed as pending, each with its machine (`execution.md`). A second run does not notify them again; `--run-handlers` performs every handler.
- A run over the hosts of an inventory ends with the hosts by outcome: changed, unchanged, failed, not reached, not started. For the hosts that failed or did not start it prints the value for `--limit`.
- The last line counts the steps by status and gives the duration.
- Color only on a terminal, and never when `NO_COLOR` is set to a value that is not empty.
- `--verbose` also shows the output of processes while they run.

**JSON lines**, with `--events json`: the event stream of `events.md`. A program that embeds a built scenario reads this stream and draws its own progress.

The output of the scenario goes to standard output, as JSON, and nothing else of a run does. A host program reads the versions and states that a scenario collected from there. `--help` and `--version` print to standard output, end with the status 0 and run nothing. An option that the program does not know is an error of the command line: standard error, and the status 2.

Both sinks are part of every built program. A program has the same options as `runcil run`.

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

The budget. The first column is what CI enforces. The second is the aim.

| Program | Limit in CI | Aim |
|---|---|---|
| One `message` | 1 MB. Measured at milestone 1: 783 KB on `linux/amd64` | 450 KB |
| A local installer: processes, files, templates, regular expressions, JSON, `package`, `service`, `user` | 1.5 MB | 1.0 MB |
| The local installer with `http.get` and `net.download` | 2.7 MB | 2.2 MB |
| The local installer with `ssh` and `sudo` | 3.5 MB | 2.8 MB |
| With `ssh`, `sudo` and network steps. `ring` is counted once | 4.6 MB | 3.8 MB |

The aims are estimates. The limits are generous on purpose and are lowered as numbers arrive.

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
};

/* Changed: `thunk` is optional now, and `seq` is new. */
struct rcl_prop {
    uintptr_t key;
    uintptr_t pos;
    rcl_thunk *thunk;                    /* optional */
    const struct rcl_seq *seq;           /* optional */
};

/* Changed: `module` is new. */
struct rcl_step {
    uintptr_t kind;                      /* value, invocation, group or match */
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

**The kinds of a step.** `group` and `match` are new. `abi.json` gives the numbers.

| Kind | `op`, `module` | `slot` | `args` | `expr` | Properties |
|---|---|---|---|---|---|
| `value` | | The slot of the value | | The expression | |
| `invocation` | Exactly one of the two | The slot of the name after `as` plus 1, or 0 | By the name of the contract, or of the parameter | | `when`, `title`, `output`, the policies, `each`, `concurrency`, `maxFailures`, `on failure`, `always`, `notify` |
| `group` | | The same | | | `when`, `title`, `policy.timeout`, `policy.allowFail`, `each`, `concurrency`, `maxFailures`, `steps`, `on failure`, `always` |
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
- A key stands once in a list, except `case` and `notify`.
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
| The default of a parameter, an entry of `values`, the output of a sequence (`output` of `rcl_seq` and of `rcl_program`) | The frame of the sequence |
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
- A run of a sequence that has handlers keeps a list of those that were notified, in the order of their first notification. An execution that succeeded with `changed: true` adds its handlers, after its output and before `always`. Executions on several threads can add to one list, so the list has a lock.
- When the steps of the sequence have succeeded, the engine runs the handlers of the list, one after the other, before the output of the sequence. A handler is a sequence like every other. Its frame stands in the frame of the sequence that declares it, so its steps see what the last step of the scope sees. A handler that a handler notifies joins the end of the list. A handler runs once for a run of its sequence.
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
- Its failure has the position of the invocation. The position inside the module is a detail of the message.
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

**The steps of a group at the same time** ([execution.md](../spec/execution.md), section 6.1). A batch is the rows of the sequence between two `value` rows, or between such a row and an end of the table. The workers each perform one step of the batch. When the batch has ended, the thread of the group writes the results to their slots, in the order of the source, and evaluates the `value` rows that follow. No step of a batch reads the result of another, so nothing is lost by the wait. A group without `each` evaluates `concurrency` and `maxFailures` with the frame of its step, after its policies.

What threads share: the frames around them, which do not change; the list of notified handlers and the event sink, each behind a lock; the cancellation; the clock; and the machines. A machine orders its own calls where it must: the world protocol takes one request at a time. The scripted clock of rnclang/runtime#23 moves when nothing in the run can go on, so the clock is told when a worker starts and ends and when a thread waits for workers.

### 13.8. Deadlines and cancellation

The function that runs a sequence takes a value, the control, and gives a copy to everything that it starts.

| Field | Holds | Changes |
|---|---|---|
| `depth` | The depth for events (section 13.9) | Plus one for the steps of a group, the sequence of a module and a hook |
| `quiet` | The sequence is inside an operation that is a module | Set by such an invocation |
| `deadlines` | The deadlines of the groups and module invocations around, as a chain | A group or an invocation with `policy.timeout` adds its own for its sequence |
| `cleanup` | The moment until which a cleanup may run, or none | Set when hooks start after a stop |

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
| `depth` | The control. It is not the depth of a frame |
| `operation` | The name of the operation of the runtime, `name` of the module table, or `"group"` |
| `module` | `file` of the module table, if `operation` of the table is 0 |
| `args` | For a module, its parameters after the binding and the defaults |
| `index`, `key` | The place of the iteration in its collection, and the slot `first` if the collection is a map |

- The steps of a group, of a module and of a hook have the depth of their owner plus one. The steps of a case have the depth of the `match` step, and the steps of a handler have the depth of the steps of its scope: events.md counts groups, module invocations and hooks.
- A `match` step reports no event, and neither does a repeated step as a whole. Its iterations report their own. A step inside an operation that is a module reports none.
- An event passes through one lock. One thread performs an execution, so the events of an execution are in order.
- A step inside an iteration does not name the iteration: events.md has no field for it. The conformance harness compares the calls of steps that ran at the same time as interleaved sequences and needs none.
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
| Sessions, `on`, `using`, and the target of a module (rnclang/runtime#33) | New keys in the property list, and a field of the control |
| `once: session` of an operation that is a module (rnclang/runtime#33) | An optional field of `rcl_module` |
| The marks for redaction (rnclang/runtime#26) | The tables, as section 8 says |
| A dry run (rnclang/runtime#28) | The mode (section 3.2). The prediction of handlers reads the lists of section 13.5 |

### 13.13. Checklists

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
