# Extensions: scenarios beyond the core

The prelude of Runcil is small and closed ([spec-review.md](spec-review.md), section 5.5). Everything else arrives in a package: the rest of the standard library, the modules of a team, an operation that needs real code.

This document defines the package, its three kinds of content, how a package is found and pinned, and the security rules. The normative text will be `spec/project.md` and `spec/extension-protocol.md`.

## 1. Decisions

| # | Decision |
|---|---|
| 1 | There is one unit of extension, the package. A scenario reaches it with `import` |
| 2 | A package can hold three kinds of operations: Runcil modules, a separate program, and native code. They look the same to a scenario |
| 3 | Runcil modules are the first choice and the only kind in the first package milestone. The standard packages are written this way |
| 4 | A separate program is for an operation that needs code: an API of a cloud, a database client. It runs on the machine of the program, speaks JSON lines, and can be written in any language |
| 5 | Native code is Rust, compiled to bitcode like the runtime. It is for operations that must be inside a small static program. It comes last |
| 6 | A package is named in `runcil.yaml`, pinned by a digest in `runcil.lock`, and fetched by a command of its own. A check, a run and a build never fetch a package |
| 7 | Code of a package that is not Runcil runs only if the project allows that package by name |
| 8 | An Ansible collection can be a package: its modules run unchanged, in Python, on the target. This is a bridge for people who come from Ansible. [ansible.md](ansible.md) defines it, and nothing else in this design depends on it |

## 2. The three kinds

| | Runcil modules | A separate program | Native code |
|---|---|---|---|
| What it is | `.rcl` files, with templates and resources | An executable for each platform | Rust, as bitcode for each target |
| Use | An operation that is made of other operations: a repository, a unit file, a firewall rule, a product of a team | An operation that needs a library or a protocol, on the controller | The same, inside a static program without a second file |
| Works on a target | Yes. It uses the target and the sessions that it is given | No. It works on the machine that runs the program | Yes, through the interface of a machine |
| `runcil run` | Yes | Yes | Yes. `run` builds a program in every case |
| `runcil build` | Compiled like the scenario | The executable becomes a resource of the program | Linked like the runtime |
| Every target, every backend | Yes, with no extra work | Each platform needs its executable | Each target needs its bitcode; LLVM backend only |
| Dry run | Follows from its steps | The program says what it would do | The code says what it would do |
| Trust | The language limits it: no effect but through operations | Full: it is a program | Full |
| When | First package milestone | After that | Last |

## 3. A package

```text
postgres/
    package.yaml
    database.rcl
    role.rcl
    templates/pg_hba.conf.rclt
    types.rcl
```

`package.yaml`:

```yaml
package: acme/postgres
version: 1.4.2
language: 1
description: Databases and roles of a PostgreSQL server.
license: Apache-2.0

operations:
  database:
    module: ./database.rcl
  role:
    module: ./role.rcl

types: ./types.rcl
```

- The name has two parts: who publishes it, and what it is. `std` is reserved.
- The version follows semantic versioning. A change of a parameter or of an output that breaks a caller is a new major version.
- `operations` maps a name to a module. The scenario writes `postgres.database "app"`.
- `types` names a module whose record types the package exports: `postgres.Grant`.
- A package can import other packages. Its own `package.yaml` names them with version ranges, and the lock file of the project pins them.

### 3.1. An operation that is a module

The contract of the operation is the module itself:

| Part of the contract | Comes from |
|---|---|
| Arguments, their types and defaults | The parameters of the module |
| The primary argument | The `primary param` |
| Documentation | The documentation comments |
| The output | `output` or `outputs` of the module |
| Sinks | A parameter is a public sink. A secret of the module is a protected one |
| Needs a target | It does, if it uses an operation of `host` without a session |
| Capabilities | Section 3.2 |

No contract file is written. The checker reads the module, as it does for an `import` of a file.

To the scenario it is one operation:

- It is one step in the progress and in the events. Its inner steps are reported only when the tool is asked to trace.
- A failure inside it is reported at the invocation, with the inner position as a detail.
- `changed` is the aggregate over its steps.
- `defaults for postgres.database:` works for it.

This is the mechanism that the GDX specification planned for the composed operations of the standard library. Runcil uses it for `package`, `service`, `user` and every standard package.

### 3.2. What the checker, the formatter and a dry run know

- **The checker** binds and checks an invocation against the parameters of the module, with the same diagnostics as for an operation of the prelude.
- **The formatter** needs nothing. An invocation of a package operation is an invocation.
- **A dry run** goes through the module. Its probes run, its operations that describe a state compare, and the rest is left out. The operation is planned if one of its steps is.
- **`recovery: "reconcile"`** is allowed for the operation if its manifest says `reconcile: true`. The author of the package states with it that the module can be performed again after an unknown outcome. The checker verifies what it can: every step of the module is an operation with that capability, a `probe`, or a process with `creates` or `removes`.
- **The linter** reports an import of a package that the project does not name.

## 4. An operation that is a program

For an operation that Runcil cannot express.

```yaml
operations:
  instance:
    program: instance
    contract: ./contracts/instance.yaml

programs:
  instance:
    linux/amd64: bin/instance-linux-amd64
    linux/arm64: bin/instance-linux-arm64
    darwin/arm64: bin/instance-darwin-arm64
```

- The contract is a file in the format of `spec/contracts/`. It gives the arguments with types, limits and sinks, the result fields, the capabilities and the failure codes. The checker uses the contract and never starts the program.
- The engine starts the program when the first operation of it is about to run, and ends it when the run ends.
- The protocol is JSON, one object on each line, on the standard input and output of the program. Values use the typed notation of `values.md`.

| Message | From | Content |
|---|---|---|
| `hello` | Engine | The version of the protocol, and the digest of the contract that the check used |
| `ready` | Program | The name and the version of the package, and the digest of its contract. If the digests differ, the engine ends the program and fails the step |
| `call` | Engine | An id, the operation, the arguments, the mode (`run` or `compare`), and the deadline |
| `result` | Program | The id, `changed`, the result fields, the output |
| `failure` | Program | The id, a code of the package, a message, the outcome, the category for retries |
| `cancel` | Engine | The id |
| `log` | Program | A text for the trace of the run |

- The engine keeps the control: guards, tries, waits, deadlines, concurrency, hooks, redaction. The program performs single operations.
- `compare` is the dry run: the program reads and says what it would change. A program whose contract has no `planning` capability is never called in a dry run.
- A sensitive argument travels in the message. The program must not log it. The engine redacts by the contract, as for every operation.
- The program runs on the machine of the engine. It has no target. Version 1 of the protocol has no way for the program to ask the engine for a file or a process on another machine.

In a built program, the executable of the target platform is a static resource. The program writes it into a new directory that only its user can enter, starts it from there, and removes it at the end. The size of the built program grows by the size of the executable. That is the price of this kind, and the reason for the third kind.

The protocol is the same shape as the world protocol of the conformance harness ([backends.md](backends.md), section 4.1). One implementation of JSON lines over pipes in the runtime serves both.

## 5. An operation that is native code

For an operation that must be part of a static program and cannot be a module.

- The author writes a Rust crate against a small interface crate of the runtime, `rcl-ext`. The crate implements the operation interface of [runtime.md](runtime.md), section 3.3.
- The author builds a pack for each target with `runcil ext build`, which drives the Rust toolchain that the runtime pins. The author needs Rust. A user of the package does not.
- The package ships the packs and a contract file, as in section 4.
- `runcil build` gives the bitcode to `lld` with the runtime. The operation is in the program only if the scenario uses it.

The cost is a hard binding: a native pack fits one version of the runtime interface and one LLVM. A package must publish a pack for each `runcil` release that it supports. For this reason:

- Native code is the last resort, and the manifest of a project must allow it by name.
- The interface `rcl-ext` is kept much smaller than the runtime: values, the machine interface, failures.
- It is not part of the MVP. The format is reserved: `native:` in `package.yaml`.

`runcil run` needs nothing special for native code. It builds a program for every scenario ([architecture.md](architecture.md), section 3), and the bitcode of the extension is one more input of that link. The digest of the extension pack is part of the key of the build cache.

Rejected: a shared library that `runcil` loads. It would not exist for a static program, and it would need a stable binary interface between two Rust builds.

Open for later: WebAssembly as a form for pure functions of a package. It would give functions that work in every backend. The component model was still moving when this was written.

## 6. Finding and pinning

`runcil.yaml`, at the root of the project:

```yaml
language: 1

packages:
  acme/postgres:
    git: https://git.example.com/acme/runcil-postgres
    version: "^1.4"
  ops/common:
    path: ./packages/common

allow:
  programs: [acme/cloud]
  native: []
  ansible: []
```

`runcil.lock`, written by the tool:

```yaml
packages:
  acme/postgres:
    version: 1.4.2
    git: https://git.example.com/acme/runcil-postgres
    commit: 9f1c0a7d5e3b4c2a8f6e1d0b7a9c5e3f1b2d4a6c
    sha256: 5c2d…
```

- A package comes from a git repository at a tag, or from a directory of the project. There is no registry of Runcil packages in this design. A registry can be added as a third source without a change to anything else. Galaxy is such a source, for Ansible collections only ([ansible.md](ansible.md)).
- The digest is computed over the files of the package in a fixed order. It does not depend on git.
- `runcil pkg add name`, `runcil pkg fetch`, `runcil pkg update` and `runcil pkg verify` are the commands. Only they fetch packages.
- This rule is about packages. `runcil build` from the bare binary can still fetch a missing kit or pack of its own toolchain, pinned by a digest in the binary, and `--offline` forbids that ([architecture.md](architecture.md), section 7.3). No code and no module of a scenario ever comes from that fetch.
- Fetched packages are stored in `.runcil/packages/` of the project. A project can commit that directory, and then it needs no network at all.
- A check, a run and a build read that directory and the lock file. A package whose files do not have the digest of the lock file is the error `RCL2102`, at the `import`.
- The standard packages are part of `runcil`. They need no entry and no fetch. Their version is the version of `runcil`.
- A built program holds the modules of its packages as compiled code, and nothing of the manifest.

## 7. Security rules

1. **Nothing is fetched or started by a check.** Opening, formatting, linting or checking a scenario runs no code of a package and reads no network.
2. **Pinned by content.** Every package that is not a directory of the project has a digest in the lock file. A mismatch is an error before anything runs.
3. **Code needs a name on a list.** A package with a program, with native code or with Ansible modules is used only if `allow` in `runcil.yaml` names it. Otherwise its `import` is the error `RCL2108 PackageNotAllowed`. This is a code of its own: `RCL2104` means that a target lacks an operation, and a caller must be able to tell the two apart. A package of Runcil modules needs no entry.
4. **A module gets what it is given.** A module of a package sees its arguments, the target, and the sessions and secrets that the caller binds with `using`. It cannot read a value, a secret or a session of the caller in another way. This is the isolation of every module.
5. **Secrets flow by the rules of the language.** A parameter of a package operation is a public sink, so a secret cannot reach it by accident. A package that needs a secret declares one, and the caller binds it in plain sight.
6. **No new names at the top level.** Everything of a package stands behind its alias. A package cannot replace an operation of the prelude.
7. **A program runs with little.** It gets a new empty working directory and an environment with `PATH` and the variables that its contract names. It is started by its path in the package store, never through `PATH`. In a built program it is started from a directory that only the user can enter.
8. **The contract is pinned with the code.** A program that reports another contract digest than the check used is ended.
9. **The engine stays in control.** A program or a native operation performs one operation at a time. It cannot start steps, skip a guard, or write events of other steps.
10. **Signatures are optional, digests are not.** A later version can verify a signature of a publisher when a package is fetched. The pin by digest is what a build relies on.

What these rules do not give: a program or native code of a package can do whatever its user can do on the machine. Rule 3 makes that a decision that someone wrote down.

## 8. Order of work

| Step | Content | Milestone |
|---|---|---|
| 1 | Operations that are modules, inside `runcil`: the composed operations of the prelude and the first standard packages | 4 and 6 |
| 2 | `runcil.yaml`, `runcil.lock`, packages from a directory and from git, `runcil pkg` | 9 |
| 3 | The extension protocol, and operations that are programs | 12 |
| 4 | Native code | Not scheduled |
| 5 | Ansible collections as packages ([ansible.md](ansible.md)) | After the MVP, as migration tooling |

[plan.md](plan.md) has the issues.
