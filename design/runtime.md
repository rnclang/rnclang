# The Runcil runtime

The runtime is a Rust library in the repository `rnclang/runtime`. It performs scenarios. `runcil build` links it into every program as bitcode ([architecture.md](architecture.md), section 7), and `runcil run` executes such a program. `runcil` itself does not load the runtime. It links one crate of it, the value library, to fold constants.

This document is not normative for the language. What a runtime must do is defined in `spec/`, and `spec/runtime-contract.md` is the index ([backends.md](backends.md), section 4).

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
| 9 | Every run writes a record of what it did to a default place. Nothing continues from a record: a run that failed is run again |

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

Each is behind one module, so that it can be replaced. `cargo deny` allows one more license for `webpki-roots`: `CDLA-Permissive-2.0`, the license of the certificate data.

## 3. The engine

### 3.1. Tables in, events out

The engine reads step tables. A table row has the operation, the position, and a function for each expression of the step. The LLVM backend writes the tables as constants of the program. A unit test of the engine builds them by hand, with closures in the place of generated functions.

The engine publishes results into frames and reports events to a sink. It returns the status of the run, its error and its output.

### 3.2. One execution path

`spec/execution.md`, section 2, lists the steps of one execution. The engine has them once, in that order:

1. Guard.
2. Description.
3. Policies.
4. Arguments, and limits of the contract.
5. Tries, with waits, the deadline and `failedWhen`.
6. `changedWhen`, the output.
7. `on failure`.
8. `always`.
9. Publication.

Everything that differs between a run and a dry run is in one place, the mode. It has two cases, and it is not a place for more.

| Question to the mode | Run | Dry run |
|---|---|---|
| Perform this operation, compare it, or leave it out? | Perform | By the capabilities of its contract |
| What does a left-out operation publish? | | The result of `dry-run.md`, section 5 |
| Does this failure end the run? | By the policies | Not after left-out work |
| What happens with an unknown value at this place? | Cannot occur | The table of `dry-run.md`, section 3.3 |

The Go engine had about 22 branches for dry runs in its main state machine. Here the state machine asks the mode and has no branch of its own. The first design had a third case, the resumed run. The owner dropped it ([architecture.md](architecture.md), section 10.2).

A try can still end with the outcome `unknown` inside a run: after a deadline, a cancellation or a lost connection. The policies need this. Such a try is not tried again unless `recovery` says so (`execution.md`, section 3.2).

### 3.3. Operations

An operation implements one interface: perform, with a context and bound arguments, giving a result or a failure. An operation that has a form for a dry run implements a second function, compare.

The facts that the engine needs about an operation come from a constant next to its code, and that constant is generated from the contract file: the argument names, which sinks are protected, the capabilities, the value of `changed` after a success, whether it is safe to repeat. The engine has no list of operation names.

`sh` and `probe` are not operations of the runtime. The checker turns both into `exec`.

### 3.4. The record of a run

Decision, by the owner: every run writes a record, without an option. It is an audit log: who ran what, where, with which arguments, how it ended and what it changed. Nothing continues from it.

| Part | Decision |
|---|---|
| The place | The directory that `--history` or `RUNCIL_HISTORY` names. Otherwise `$XDG_STATE_HOME/runcil/history`. Otherwise, for root, `/var/lib/runcil/history` on Linux and `/var/db/runcil/history` on macOS; for every other user, `~/.local/state/runcil/history` |
| Turning it off | `--no-history`, or `RUNCIL_HISTORY=off` |
| The file | One JSON file for each run, named by its start time and its id. Only the owner can enter the directory and read a file |
| When | Once when the run starts, with the status `running`, and once when it ends, with a rename. A run that is killed leaves `running` |
| What | The id; the program, with the digests of its sources; the arguments, as events show them; the user and the machine; the times; the status and the exit status; the machines that were worked on; the count of steps by status; and one entry for each step that changed something: position, description, operation, machine |
| Secrets | Redacted by the marks of the tables, as in events |
| Old records | When a run ends, it removes the records that are older than 90 days. `RUNCIL_HISTORY_DAYS` sets another number, and 0 keeps all |
| A dry run | Writes no record |
| A failure to write | A warning on standard error. The exit status of the run does not change |

- Root has a place of its own, so that a run under `sudo` leaves no file of root in the home of a user.
- The entries are collected in memory and written at the end. Nothing is flushed after a step.
- `run.id` is the id of the record, and `run.started` is its start time.
- `runcil history` reads the directory. A run that was killed stays `running` there.

## 4. Machines

### 4.1. The interface

A machine runs processes and holds files. Every session type implements this, and nothing more:

| Call | Does |
|---|---|
| `exec` | Starts a program with arguments, environment, working directory and input. Gives the exit code or the signal, and the two outputs. Can be ended |
| `stat`, `list` | Describe a path or the entries of a directory |
| `read` | Opens a file and gives a reader |
| `write` | Makes a file have a content, owner, group and mode, replacing it in one step. Says whether it changed anything. Can only compare |
| `remove`, `link` | Remove a path; make a symbolic link |
| `name` | The name of the machine for events |
| `connect` | Opens a TCP connection from the machine to a host and a port. Gives a channel of bytes. Can be ended |
| `settings` | Says, once for a session, which proxy the environment of the machine names and which certificates it trusts (section 6) |

The operations `file`, `fs.*`, `directory` and the others are written against this interface once. `spec/operations.md` defines their results for every machine.

### 4.2. `local`

Written against the operating system: `std::process`, `std::fs`, and `libc` for owners, groups and signals.

- It needs no shell, except for the operation `sh`.
- An owner or a group is a name or a number. A name is looked up in the files of the system first, then with `getent` if the machine has it. A static program has no other name service.
- `connect` resolves the name and tries each address in turn, with a limit for each, so that an address without a route does not use up the whole time. **Measured**: a plain connection to a name waited more than 90 seconds on an IPv6 address that had no route.

### 4.3. `posix`: a machine behind a shell

`ssh` and `sudo` reach a machine through a channel that starts a command and connects its input and outputs. Everything else is shared.

- Each call is one start of `sh`. Its command line is a fixed bootstrap. The script for the call, the environment and the input follow on standard input.
- No value is ever part of a command line. This is the rule of `sessions.md`, and the bootstrap is how it is met.
- The answer is framed by a mark that is random for each call. Text that a login or `sudo` prints before the mark is ignored.
- The scripts find the program in `PATH`, tell "not found" from the exit code 127, and report a failure as a record that the runtime parses. Messages of the system are never parsed.
- A file is written with `cat` into a new file next to the target, which then takes its place with `mv`. A file is read with `cat`.
- The scripts are text resources of the crate, with a test for each against real shells: `dash`, `bash`, and the shell of BusyBox.

This design is taken from the Go engine, where it passed the run cases and tests against a real server.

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
- The key of the machine is always verified, against `hostKey` or against the file of known hosts. The runtime reads and writes that file itself, in the format of OpenSSH.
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

### 4.6. One test matrix

`local` and `posix` are two implementations of one interface. They must not drift.

A single set of tests describes the behavior of a machine: every call, with the edge cases of `operations.md` (a link to nothing, a file that is not text, a program that is not found, a working directory that does not exist, an owner that cannot be kept). The set runs against `local`, against `ssh` to a container, against `sudo` over `local` and against `sudo` over `ssh`, in CI.

## 5. Processes

- A process is started without a shell and without a terminal. Its input is a pipe that the runtime closes after the input, or at once.
- The runtime searches `PATH` itself, in the environment that the process gets, as `operations.md` requires.
- The process is the leader of a new process group.
- Two threads read standard output and standard error to their ends. If the tool asked for it, each piece is also reported as an `output` event.
- When the run is canceled or a deadline passes, the runtime sends `SIGTERM` to the group, waits up to five seconds, and sends `SIGKILL`. The operation fails with `RCL5004` or `RCL5003` at once and does not wait for that.
- An input from a stream is copied by a third thread, in pieces of 64 KiB.

## 6. Files, HTTP and streams

**Files.** `write` on `local`:

1. Describe the target. Follow a link as `operations.md` says.
2. If the content is a value, read the target and compare.
3. Create a new file in the directory of the target with the mode `0o600`. Only the user of the session can read it.
4. Write the content and flush it to the disk.
5. If the content was a stream, compare the two files now.
6. Set the owner and the group, and then the final mode.
7. Rename the new file over the target, or remove it if nothing differs.

The order of steps 3 to 6 is a security rule. A new file gets its group from the directory or from the user. With the final mode from the first moment, say `0o640`, that group could read the content before the requested group is set. The mode comes after the owner for a second reason: changing the owner clears the set-user-ID and set-group-ID bits.

`posix` does the same in its script: `umask 077`, the content, `chown`, `chmod`, `mv`.

After a failure the target is as it was, and no temporary file stays.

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
- Values are immutable and counted, so threads share them without a lock. A frame is written by one thread.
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

Not done: locking memory against swapping. It needs privileges that an installer often does not have.

## 9. Progress and events

A run reports events to a sink. There are two.

**Text, for a person**, on standard error. This is the default.

- One line for each step that has a description, when it ends: its status (`ok`, `changed`, `skipped`, `failed`), the description, and the duration if it is above one second.
- A step whose guard is false prints no line. The description is evaluated after the guard, as `language.md` says, and it can need values that exist only when the guard is true. The last line counts the step as skipped. With `--verbose` it prints `skipped`, the name of the operation and the position.
- A group prints its name, and its steps are indented under it.
- On a terminal, the step that is running is shown with its elapsed time, and the line is rewritten when it ends. Without a terminal, only finished lines are written.
- A step with `each` shows a counter: 3 of 12.
- The text of `message` is printed as it is.
- A failure prints the code, the position, the description, and the end of the standard error of a process, unless the result is sensitive.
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
| One `message` | 600 KB | 450 KB |
| A local installer: processes, files, templates, regular expressions, JSON, `package`, `service`, `user` | 1.5 MB | 1.0 MB |
| The local installer with `http.get` and `net.download` | 2.7 MB | 2.2 MB |
| The local installer with `ssh` and `sudo` | 3.5 MB | 2.8 MB |
| With `ssh`, `sudo` and network steps. `ring` is counted once | 4.6 MB | 3.8 MB |

The aims are estimates. The limits are generous on purpose and are lowered as numbers arrive.

For comparison: the Go implementation gave 1.8 MB for the smallest scenario.

## 11. What is tested, and where

| Test | Catches |
|---|---|
| Unit tests of `value`, `ops`, `func`, from the tables of `values.md` | A function that differs from the specification |
| Unit tests of the engine with step tables that a test builds by hand, and a scripted machine | A rule of execution that differs from `execution.md` |
| The cases of `evaluate` and `run`, with built programs, through the harness of `rnclang/runcil` and the world protocol | The same, end to end. This is the only way a case is run |
| The machine matrix of section 4.6 | Drift between `local` and `posix` |
| The scripts of `posix` against three shells | A shell that reads a script differently |
| A real SSH server and a real `sudo` in a container | Logging in, keys of machines, lost connections |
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
| `exec` fails with `RCL4005` when `env` is bound | Confirmed as a guard of the first version, until `exec` is completed in milestone 3. No run case of slice 1 binds `env` |
| An unknown option ends with the status 2 | Confirmed |
| The toolchain is Rust 1.100.1 with LLVM 23, and the first measurements used 1.96 with LLVM 22 | Fine. The kit comes from the same release as the packs, so nothing can differ. The probe was repeated with 1.100.1 ([architecture.md](architecture.md), section 12, rows 19 to 23). Three things changed, and the pack and kit tasks follow them: the stub for macOS needs one more name, the tools for macOS load a shared LLVM, and cargo writes the bitcode to another place |
| The tables of `docs/abi.md` | Reviewed: [architecture.md](architecture.md), section 5.6 |
