# Profiles

A profile says what a system provides: the session types and the operations of each contract. It is data. The check takes profiles as an input and knows no system by its name.

| File | System |
|---|---|
| [linux.yaml](linux.yaml) | Linux |
| [darwin.yaml](darwin.yaml) | macOS |

## Execution contexts

An execution context is a place where a part of a scenario runs: the program, or a session. Each has a profile, and the profiles of a run are independent of each other.

| Execution context | Its profile | The profile says |
|---|---|---|
| The program | The profile whose `name` is the operating system of the build target ([language.md](../language.md), section 40.3) | Which operations the program performs itself, such as `message`, and which session types it can open |
| A session | The profile of the system of its machine ([sessions.md](../sessions.md), section 1.3) | Which operations a session on such a machine provides, such as `exec` and `package`, and which session types work through it, such as `sudo` |

A session of the type `local` has the profile of the program. An `ssh` session has `linux`, unless its setting `os` names another profile. A `sudo` session has the profile of the session that it works through. So a program for macOS that works on Linux machines over `ssh` is checked with `darwin.yaml` for its own steps and with `linux.yaml` for the steps on those machines.

There is no profile for the command `run` of a tool: `run` builds a program for the machine that runs it, so the profile of that build target is the profile of the program. `check`, `test` and `doc` use the build target that [tool.md](../tool.md#the-build-target), section "The build target", gives them.

The two profiles provide the same session types, `local`, `sudo` and `ssh` of sessions.md, and the same operations of the contracts: every operation of [operations.md](../operations.md) that has a contract, and the network operations and `fs.stream` of [network.md](../network.md). They differ in the prelude. `package`, `package.upgrade`, `service`, `service.restart`, `service.reload`, `user` and `user.group` work with the tools of Linux (operations.md, section 9), so only `linux.yaml` lists them.

## Keys

| Key | Meaning |
|---|---|
| `profile` | The version of the format of the file: `1` |
| `name` | The name of the profile. A build target names it with its operating system, and a session with a setting such as `os` of `ssh` |
| `kernel` | Optional. The name of the kernel of a machine with this system, as `uname -s` prints it: `Linux`, `Darwin`. `facts` gives the same name as `kernel` (operations.md, section 8.1). The run compares it with the name that a machine reports when a session opens (sessions.md, section 4.2). Without the key, no machine is compared |
| `contracts` | What the system provides of each contract, by the `name` of the contract |
| `contracts.<name>.sessions` | The session types of the contract that the system provides |
| `contracts.<name>.operations` | The operations of the contract that the system provides. An operation has the name under which its contract declares it, under `commands` of the contract or of one of its interfaces |
| `prelude` | Optional. The operations of the prelude that are modules, by their names in [std/prelude/package.yaml](../../std/prelude/package.yaml), that the system provides |

[schema.json](schema.json) gives the form of a profile. A profile names only session types and operations that its contracts declare.

A profile can list any part of the operations of a contract, also a part of the operations of one interface. An interface is not a unit of a profile: a system can lack `exec` and provide the other operations of `host` that later parts add.

An operation that is a module is listed only together with every operation that its module can reach: the operations that it invokes, also through the modules that it imports and the operations of the prelude that it invokes ([language.md](../language.md), section 13.16). If the module of `package` runs `exec`, a profile that lists `package` lists `exec` too. So `RCL2104` is reported at the invocation in the scenario, never inside a module of the prelude. The invocation is checked as one operation, with the profile of its target, and the operations inside its module are not checked again: a profile that lists `package` also answers for the `fail` that its module invokes. The check of this repository holds this for every profile.

## The check

The check reports `RCL2104` for anything that the profile of its execution context lacks:

| Construct | The profile | It lacks | Position |
|---|---|---|---|
| An invocation of an operation that needs a session: an operation of an interface, such as `exec`, or with an interface as its receiver, such as `http.get` | Of the session that the operation works on, its target | The operation | The name of the operation |
| An invocation of an operation of the prelude that is a module | Of its target | The operation, under `prelude` | The name of the operation |
| An invocation of an operation that needs no session, such as `message` | Of the program | The operation | The name of the operation |
| A session of a type that works through another session, such as `sudo` | Of that session | The session type | The type in the declaration of the session. Without a declaration, the name of the type where it stands for the session |
| A session of another type, such as `ssh` and `local` | Of the program | The session type | The same |
| An invocation of an operation that needs a session on the target of the entry scenario, where that target is the `local` session that nothing names | Of the program | The session type `local` | The name of the operation |

The name of the operation is the first word of the head, or the first word after the session and after the alias of the prelude if the head starts with them: `package` in `web.package "nginx"` and in `p.package "nginx"`.

The contract of a session type says where the profile of its sessions comes from, and whether the type works through another session ([contracts/README.md](../contracts/README.md)). A session type of a later part or of a package says it in the same way.

A module of a scenario or of a package is checked with the profiles that its invocations give it: once for each set of profiles of its target and of its required sessions (sessions.md, section 1.3). `RCL2104` then stands in the file of the module, at the operation that a profile lacks. The standard packages are checked in this way too: a profile does not list their operations.

The check reports only what the scenario uses. A step that the build target removes uses nothing ([language.md](../language.md), section 40.5). A scenario that passes the check uses nothing outside the profiles of its execution contexts, so it does not fail later because a system lacks something. This holds only if every machine has the system of its profile. The run verifies that when it opens a session that names its profile (sessions.md, section 4.2).

A tool chooses the profile of the program by its build target ([tool.md](../tool.md)). A case of the conformance suite that has neither `profile` nor `profiles` is checked with profiles that provide every session type and every operation of the contracts of the specification, and every operation of the prelude, for the program and for every session ([conformance/README.md](../../conformance/README.md)).
