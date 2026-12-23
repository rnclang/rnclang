# Extensions: scenarios beyond the core

The prelude of Runcil is small and closed ([spec-review.md](spec-review.md), section 5.5). Everything else arrives in a package: the rest of the standard library, the modules of a team, and later an operation that needs real code.

This document defines the package, its two kinds of content, how a package is found and pinned, and the security rules. The normative text will be `spec/project.md`.

## 1. Decisions

| # | Decision |
|---|---|
| 1 | There is one unit of extension, the package. A scenario reaches it with `import` |
| 2 | A package can hold two kinds of operations: Runcil modules, and LLVM modules. They look the same to a scenario |
| 3 | Runcil modules are the first choice, and the only kind that is built now. The standard packages are written this way |
| 4 | An LLVM extension is for an operation that needs code: a client of a database, an API of a cloud. It is bitcode for each target, linked into the program like the runtime pack. It is a proposal for later, and nothing of it is in the MVP |
| 5 | No extension is an interpreter or a second program. Runcil runs no Python on any machine, and a built program starts no helper next to itself. This is the owner's decision. The first design had operations as separate programs with a protocol, and a bridge to the modules of Ansible; both are gone |
| 6 | A package is named in `runcil.yaml`, pinned by a digest in `runcil.lock`, and fetched by a command of its own. A check, a run and a build never fetch a package |
| 7 | Code of a package that is not Runcil is linked only if the project allows that package by name |

## 2. The two kinds

| | Runcil modules | An LLVM extension |
|---|---|---|
| What it is | `.rcl` files, with templates and resources | Bitcode for each target, with a contract file |
| Use | An operation that is made of other operations: a repository, a unit file, a firewall rule, a product of a team | An operation that needs a library or a protocol |
| Works on a target | Yes. It uses the target and the sessions that it is given | Yes, through the machine functions of the runtime |
| `runcil run`, `runcil build` | Compiled like the scenario | Linked like the runtime |
| Every target, every backend | Yes, with no extra work | Each target needs its bitcode; LLVM backend only |
| Dry run | Follows from its steps | The extension gives a function that compares, or the operation is left out |
| Trust | The language limits it: no effect but through operations | Full: it is code in the program |
| When | Milestones 4, 6 and 9 | Later, not scheduled |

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
| The contract keys `single`, `literal: command` and `utf8` | The marker of the parameter: the word `single`, `command` or `utf8` before its name |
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
- **After an unknown outcome**, the operation is tried again only if its manifest says `reconcile: true`. The author of the package states with it that the module can be performed again after an unknown outcome. The checker verifies what it can: every step of the module is an operation with that capability, a `probe`, or a process with `creates` or `removes`.
- **The linter** reports an import of a package that the project does not name.

## 4. An LLVM extension

This is a proposal. It says enough to show that the way is open and what it will cost. Three issues without a milestone hold the work.

For an operation that Runcil cannot express, and that must be part of the one program.

### 4.1. What a package ships

```yaml
operations:
  database:
    native: database
    contract: ./contracts/postgres.yaml

native:
  interface: 1
  packs:
    linux/amd64: {file: ext-linux-amd64.tar.zst, sha256: 9f86d081…}
    linux/arm64: {file: ext-linux-arm64.tar.zst, sha256: 2c26b46b…}
```

An extension pack is the counterpart of a runtime pack ([architecture.md](architecture.md), section 7.1):

| File | What it is |
|---|---|
| `ext.bc` | The bitcode of the extension, for the link mode `merged` |
| `ext.a` | The same as native objects, for the link mode `objects` |
| `ext.json` | The target, the triple, the LLVM version that wrote the bitcode, the number of the extension interface, the symbol of each operation, and the digest of every file |
| License texts | Of everything that the bitcode holds |

### 4.2. The contract

An operation of an extension has a contract in the format of `spec/contracts/`: its arguments with types, limits and sinks, its result fields, its capabilities and its default deadline. The checker uses the contract and never reads the bitcode. To a scenario the operation is like one of the prelude.

### 4.3. The interface

An extension is written against a C interface of the runtime, not against its Rust code. Any language that compiles to LLVM bitcode and exports C symbols can be used.

| Part | Form |
|---|---|
| An operation | One data symbol, `rcl_ext_<package>_<operation>`. It holds two function pointers: perform, and compare for a dry run, which can be null. A step names the symbol as it names `rcl_op_exec` |
| Perform | `i32 (ptr ctx, ptr args, ptr result)`. The arguments are values in the order of the contract, and the result fields are written as values in that order. The status is that of every runtime function |
| Values | The functions of interface 1: `rcl_v_…`, `rcl_list_new`, `rcl_map_new`, `rcl_rec_get` |
| The machine | New functions over the machine interface of [runtime.md](runtime.md), section 4.1: run a process, read and write a file, describe a path, open a connection. An extension works on the target of its step through them, on `local` and through `ssh` alike |
| A failure | A function that stores a code of the package, a text and the outcome in the context |
| The version | A symbol `rcl_ext_abi_N` of the runtime, with a number of its own. An extension for another number does not link |

- The engine keeps the control: guards, tries, deadlines, hooks, redaction and events. An extension performs one operation at a time.
- The bitcode must not be newer than the LLVM of the kit, which reads it. `ext.json` records the version, and `runcil` refuses a pack that is newer.
- The price is a C interface for operations that has to stay stable from release to release. Today that interface is inside the runtime and free to change. This is the main reason why the extension is later.

A session type of an extension is a transport: it reaches a machine of its own. Its contract names the profile of its sessions with the key `profile` ([contracts/README.md](../spec/contracts/README.md)), and its machine functions report the name of the kernel at each opening, so that the check and the run treat it like `ssh`. A transport for a system that `spec/profiles/` does not have needs a profile file from its package. Where a package puts that file is open, and it is part of the work on extensions.

### 4.4. Fetching, verifying and targets

- The packs of an extension belong to its package. `runcil pkg` fetches them with the package, `runcil.lock` pins each by its SHA-256, and they are unpacked under their digests, as the packs of the runtime are ([architecture.md](architecture.md), section 7.4).
- A check, a run and a build read what was fetched, and nothing else.
- An operation of an extension exists for the targets that its package has a pack for. For another target the check reports `RCL2104` at the invocation, as for an operation that a profile lacks.
- `lld` gets `ext.bc` or `ext.a` next to the runtime. An operation is in the program only if the scenario uses it. The digest of the pack is part of the key of the build cache.
- The project must allow the package by name (`allow.native`).

Rejected:

| Option | Reason |
|---|---|
| A separate program that speaks a protocol | The first design. A second file to carry inside the program, a process and pipes at run time, and a protocol to keep stable. The owner replaced it |
| An interpreter on the machine, such as Python for the modules of Ansible | The owner's decision: no Python, on no machine. A target then needs nothing but `sh` |
| A shared library that the program loads | A static program cannot load one |
| A Rust crate against the Rust types of the runtime | It binds an extension to one compiler version and to the inner types of one runtime release |

## 5. Finding and pinning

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
  native: []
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

- A package comes from a git repository at a tag, or from a directory of the project. There is no registry in this design. A registry can be added as a third source without a change to anything else.
- The digest is computed over the files of the package in a fixed order. It does not depend on git.
- `runcil pkg add name`, `runcil pkg fetch`, `runcil pkg update` and `runcil pkg verify` are the commands. Only they fetch packages.
- This rule is about packages. `runcil build` from the bare binary can still fetch a missing kit or pack of its own toolchain, pinned by a digest in the binary, and `--offline` forbids that ([architecture.md](architecture.md), section 7.3). No code and no module of a scenario ever comes from that fetch.
- Fetched packages are stored in `.runcil/packages/` of the project. A project can commit that directory, and then it needs no network at all.
- A check, a run and a build read that directory and the lock file. A package whose files do not have the digest of the lock file is the error `RCL2102`, at the `import`.
- The standard packages are part of `runcil`. They need no entry and no fetch. Their version is the version of `runcil`.
- A built program holds the modules of its packages as compiled code, and nothing of the manifest.

## 6. Security rules

1. **Nothing is fetched or started by a check.** Opening, formatting, linting or checking a scenario runs no code of a package and reads no network.
2. **Pinned by content.** Every package that is not a directory of the project has a digest in the lock file. A mismatch is an error before anything runs.
3. **Code needs a name on a list.** A package with an LLVM extension is used only if `allow.native` in `runcil.yaml` names it. Otherwise its `import` is the error `RCL2109 PackageNotAllowed`. This is a code of its own: `RCL2104` means that a target lacks an operation, and a caller must be able to tell the two apart. A package of Runcil modules needs no entry.
4. **A module gets what it is given.** A module of a package sees its arguments, the target, and the sessions and secrets that the caller binds with `using`. It cannot read a value, a secret or a session of the caller in another way. This is the isolation of every module.
5. **Secrets flow by the rules of the language.** A parameter of a package operation is a public sink, so a secret cannot reach it by accident. A package that needs a secret declares one, and the caller binds it in plain sight.
6. **No new names at the top level.** Everything of a package stands behind its alias. A package cannot replace an operation of the prelude. An alias with the first name of such an operation hides it in the file that declares the alias and nowhere else (language.md, section 13.10).
7. **The engine stays in control.** An operation of an extension performs one operation at a time. It cannot start steps, skip a guard, or write events of other steps.
8. **Signatures are optional, digests are not.** A later version can verify a signature of a publisher when a package is fetched. The pin by digest is what a build relies on.

What these rules do not give: the code of an LLVM extension can do whatever its user can do on the machine. Rule 3 makes that a decision that someone wrote down.

## 7. Order of work

| Step | Content | Milestone |
|---|---|---|
| 1 | Operations that are modules, inside `runcil`: the composed operations of the prelude and the first standard packages | 4 and 6 |
| 2 | `runcil.yaml`, `runcil.lock`, packages from a directory and from git, `runcil pkg` | 9 |
| 3 | LLVM extensions | Later, not scheduled |

[plan.md](plan.md) has the issues.
