# Profiles

A profile says what a target provides: the session types and the operations of each contract. It is data. The check takes a profile as an input and knows no target by its name.

| File | Target |
|---|---|
| [linux.yaml](linux.yaml) | A program for Linux that a tool compiles from a scenario |
| [darwin.yaml](darwin.yaml) | A program for macOS that a tool compiles from a scenario |

There is no profile for the command `run` of a tool: `run` builds a program for the machine that runs it, so the profile of that target applies. `check`, `test` and `doc` use the profile of the operating system of their build target ([tool.md](../tool.md#the-build-target), section "The build target").

In this part of the specification the two profiles provide the same: the session types `local`, `sudo` and `ssh` of [sessions.md](../sessions.md), every operation of [operations.md](../operations.md), and the network operations and `fs.stream` of [network.md](../network.md). They differ when later parts add operations that only some targets have.

## Keys

| Key | Meaning |
|---|---|
| `profile` | The version of the format of the file: `1` |
| `name` | The name of the profile |
| `contracts` | What the target provides of each contract, by the `name` of the contract |
| `contracts.<name>.sessions` | The session types of the contract that the target provides |
| `contracts.<name>.operations` | The operations of the contract that the target provides. An operation has the name under which its contract declares it, under `commands` of the contract or of one of its interfaces |
| `prelude` | Optional. The operations of the prelude that are modules, by their names in [std/prelude/package.yaml](../../std/prelude/package.yaml), that the target provides |

[schema.json](schema.json) gives the form of a profile. A profile names only session types and operations that its contracts declare.

A profile can list any part of the operations of a contract, also a part of the operations of one interface. An interface is not a unit of a profile: a target can lack `exec` and provide the other operations of `host` that later parts add.

An operation that is a module is listed only together with every operation that its module can reach: the operations that it invokes, also through the modules that it imports and the operations of the prelude that it invokes ([language.md](../language.md), section 13.16). If the module of `package` runs `exec`, a profile that lists `package` lists `exec` too. So `RCL2104` is reported at the invocation in the scenario, never inside a module. The check of this repository holds this for every profile.

## The check

The check takes a profile as an input and reports `RCL2104` for anything outside it:

| Construct | The profile lacks | Position |
|---|---|---|
| An invocation of an operation | The operation | The first word of the head |
| An invocation of an operation of the prelude that is a module | The operation, under `prelude` | The first word of the head |
| An invocation of an operation of an interface | The session type of its target | The first word of the head |

In this part every operation of `host` works on the target, and the target is a session of the type `local` ([language.md](../language.md), section 12.12). So an invocation of `exec` needs both `exec` and `local`.

The check reports only what the scenario uses. A step that the build target removes uses nothing ([language.md](../language.md), section 40.5). A scenario that passes the check with a profile uses nothing outside it, so it does not fail later because the target lacks something.

A tool chooses the profile of its target ([tool.md](../tool.md)). A check case of the conformance suite that has no `profile` is checked with a profile that provides every session type and every operation of the contracts of the specification, and every operation of the prelude.
