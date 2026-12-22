# Backends: compiling Runcil to other languages

A scenario can be compiled to LLVM, and later to source code in another programming language: Go, Rust, TypeScript. Each target language needs a runtime of its own. That is phase 2, and it is not part of the MVP.

A shell backend is a later issue of the plan: it makes a script that runs on the target itself, so that nothing binary runs there.

This document says what phase 1 must do so that phase 2 needs no redesign. It belongs to [architecture.md](architecture.md).

## 1. Decisions

| # | Decision |
|---|---|
| 1 | The boundary between everything shared and a backend is the checked plan. A backend reads the plan, and the bytes of the static resources that the plan names. It reads nothing else |
| 2 | The plan has a JSON form with a version of its own. In phase 1 the crate `rcl-plan` defines and documents it, without a promise of compatibility. It is specified in `rnclang/rnclang` when phase 2 starts |
| 3 | What a runtime provides is defined by the documents of the specification, in terms of the language. They name no function of any implementation. One document that lists them all, `runtime-contract.md`, is written when phase 2 starts |
| 4 | How generated code calls its runtime is the business of each backend. The C interface of [architecture.md](architecture.md), section 5, is that of the LLVM backend only |
| 5 | A compiled program of any language is tested with the same conformance cases, through a protocol between the program and the harness |
| 6 | A backend is chosen with `runcil build --lang name`. The spelling is reserved now |

## 2. The layers

```text
source text      rcl-syntax      shared
tree             rcl-check       shared
plan  ------------------------- the boundary -------------------------
   |                            |
   LLVM backend                 source backend for a language
   (rcl-llvm)                   (phase 2)
   |                            |
   Rust runtime, as a pack      a runtime in that language
```

| Layer | Depends on a target | Holds |
|---|---|---|
| Lexer, parser, formatter | No | Text, tokens, the tree |
| Checker | Only through the profiles, which are data: what the system of the program and the system of each session provide | Names, types, presence, sensitivity, short forms, constant folding |
| Plan | No | Section 3 |
| Backend | Yes | The mapping of the plan to code and to calls of one runtime |
| Runtime | Yes | The services of section 4, in one programming language |

In phase 1 the plan has one reader that generates code, the LLVM backend. `runcil run` and `test` both go through it ([architecture.md](architecture.md), section 3). The first version of this design had a second reader, an interpreter; the owner removed it. Two things keep the plan honest without it: the JSON form with its schema, which tests compare, and the rule that the backend reads nothing but the plan and the resource store.

## 3. The plan

### 3.1. What it holds

The requirements of the GDX specification for the plan are taken over: complete, explicit in its order, low enough for a simple generator, without a reference to an implementation, typed, with positions, with sensitive values marked, and with resources named by a digest.

In detail:

- **Files.** The names of the source files. Each static resource by its path, its size and its SHA-256 digest. The bytes are not in the plan (section 3.3).
- **Types.** Every record type once, with its fields in order. Other types are written in the type grammar of the language.
- **Scenarios.** The entry and every module once: parameters with their defaults, required sessions and secrets, the sequence of steps, handlers, the output.
- **Variables.** Every parameter, value, result and iteration name is one variable with an identifier, a type, a presence, a level of sensitivity and the scope that owns it. A reference is the identifier, never a name.
- **Steps.** A value block, an operation, a module invocation, a group, a selection. An operation names its contract, such as `core/exec`. It has its expressions by role: guard, title, each argument, each policy, the conditions, the output. It says which sinks are protected and which result fields are sensitive.
- **Expressions.** A tree in which every node has its type and its position. Every call names one signature of one function. Conversions that the checker inserted are nodes.
- **Order.** The order of evaluation is the order of the nodes. Nothing is left to a rule that a reader of the plan would have to know.
- **Canonical form only.** No short form, no pipeline, no command line, no `sh`: the plan has the calls, the list of words and the `exec`.
- **The target of each execution.** Explicit: the session, or the target of the scope.
- **The command line.** For each parameter of the entry: its option, its type, its documentation.

### 3.2. What must not be in it

| Not in the plan | Reason |
|---|---|
| A type, an instruction or a data layout of LLVM | A source backend has no use for it |
| A name of the Rust runtime, a symbol, a signature, a slot number of a frame | The same |
| A pointer, an offset, a size in bytes | The same |
| A decision that depends on the target, other than through the profile | The plan of a scenario is the same for every backend that has the same profile |
| A path of the build machine | Builds are reproducible |
| The value of a secret | The plan can be stored and shown |
| Source text, apart from the positions | A backend needs no parser |
| The bytes of a static resource | A plan stays small and can be read by a person. An installer can hold a file of hundreds of megabytes |

A frame slot is a detail of one backend. The LLVM backend computes slots from the variables of the plan. A Go backend would declare a local variable for each instead.

### 3.3. Resources

A backend must put the bytes of every static resource into the program, and the plan does not hold them. So the input of a backend has two parts: the plan, and a resource store.

- The store maps a SHA-256 digest to bytes. It holds every resource that the plan names, and nothing else.
- Inside `runcil` it is an object that the project loader fills. The LLVM backend reads from it.
- A backend that is a separate program gets it as a directory, with one file for each resource, named by its digest in hexadecimal: `--resources dir`.
- A backend checks nothing against the project. The digest is the name, so a backend that wants to verify a file can.

Rejected: the bytes inside the plan, in base64. A plan with a large installer payload would be larger than the payload, and `--emit=plan` would no longer be something to read.

Rejected: the path of the resource in the project as the way to the bytes. A backend would then read the project, and the build would depend on where it runs.

### 3.4. Status of the format

- In phase 1 the JSON form is provisional. Its version is 0, and it can change with every release. `runcil build --emit=plan` writes it, and the tests of the checker compare it.
- The crate `rcl-plan` is its definition: the types, the JSON writer and reader, and the documentation of every node kind next to its type. A change of the plan is a change of that crate, in one repository.
- `spec/plan.md` and its JSON Schema are written when phase 2 starts, from the crate.
- It becomes version 1, and a compatibility promise, when a second backend that is not in the `runcil` repository reads it.

Rejected: to freeze the format before a backend generates code from it. The largest risk that the GDX roadmap names is a specification that runs ahead of the implementation.

The first design had `spec/plan.md` from the first milestone, and every issue that added a construct changed it through a pull request in a second repository. That was a cost on every checker issue for a phase that has not started, so the document was moved to phase 2. What keeps the plan fit for another backend costs nothing and stays: the constraints B1, B2, B4 and B6 of section 7, and the table of section 3.2.

## 4. The runtime contract

This table is the list of everything that a runtime provides. A runtime in any language implements it. The Rust runtime is the first.

The rules themselves are in the documents of the specification that the table names. In phase 1 this section is the only index. `spec/runtime-contract.md`, the same list as a document of the specification with the levels below, is written when phase 2 starts. The facts about each operation are in the contract files from phase 1 on.

| Service | Inputs, outputs, errors | Defined in |
|---|---|---|
| Values: the types, equality, order, text forms | | `values.md` |
| Operators | Operand types, result, evaluation errors | `language.md`, `values.md` |
| Standard functions | Signature, result, error cases, for each function | `contracts/functions.yaml`, `values.md` |
| One execution of a step: guard, binding, tries, waits, conditions, output, hooks | The result record, the failure codes | `execution.md`, `operations.md` |
| Repetition, groups, selection, handlers | Order, limits, aggregate results | `execution.md` |
| Deadlines and cancellation | `RCL5003`, `RCL5004`, the time for cleanup | `execution.md` |
| The primitive operations | Arguments, result fields, failures, outcome, `changed`, for each operation | `contracts/core.yaml`, `operations.md` |
| The session types | Settings, opening and closing, failures | `contracts/ssh.yaml`, `sessions.md` |
| Network operations and streams | Where a connection starts, what is trusted, the failures. Not whether the client is in the runtime or on the machine | `contracts/net.yaml`, `network.md` |
| Dry run: what each operation does, unknown values, the states of a step | Per operation: performed, compared or left out, by its capabilities | `dry-run.md`, the contracts |
| Sensitive values: sinks, redaction, private delivery | `RCL5002` | `secrets.md` |
| Events | The stream | `events.md` |
| The command line of a program, the sources of secrets, the exit status | | `tool.md` |
| The record of a run | The file, its place, what it holds | `tool.md` |

For each operation the contract file gives what the author of a runtime needs in one place: the arguments with their types and limits, the result fields, the failure codes with the outcome of each, the value of `changed`, the capabilities, and what a dry run does. Where a fact is in prose today, such as "`http.post` gives `changed: null`", it moves into the contract file. This is also what removes the hard-coded lists from the engine ([spec-review.md](spec-review.md), section 4).

A runtime states a level:

| Level | Provides | Passes |
|---|---|---|
| 1 | Values, operators, functions, templates | The cases of `evaluate` |
| 2 | Level 1, the engine, the operations on `local` | The cases of `run` that use no other session type |
| 3 | Level 2, `sudo`, `ssh`, network operations | All cases of `run` |
| Optional | Dry runs | The cases with `dryRun` |

The composed operations are not part of a runtime. They are Runcil modules in `std/`, and a backend compiles them like any module. A runtime can replace one with native code if the calls and the result stay the same.

### 4.1. Testing a runtime of any language

The run cases replace the machines with a script. A case is always run as a compiled program, so the script reaches the program through a protocol.

A runtime that takes part in the conformance tests has one more session provider, the scripted host. It is used when the program is started with `RUNCIL_WORLD` set.

- `RUNCIL_WORLD=fd:3,4` names two open file descriptors: the program reads answers from the first and writes requests to the second.
- A message is one JSON object on one line. Values use the typed notation of `values.md`.
- The program sends what it would do to a machine, and the harness answers with what the case says.

| The program sends | The harness answers |
|---|---|
| `open`, with the session type, its settings and the machine it works through | Success, with the kernel that an `ssh` machine reports, or a failure with a code |
| `call`, with the machine, the operation of `host` and its arguments | The result fields, or a failure, and the duration on the clock of the case |
| `close` | |
| `sleep`, with a duration | The harness moves the clock of the case. It also answers with a cancellation when the case cancels at that time |
| `secret`, with a name | The value |

The program reports its events as the event stream on standard error and its output on standard output, as every program does. The harness compares them with `calls`, `status`, `output` and `error` of the case.

The protocol is specified in `conformance/README.md`. It tests a runtime, not a real machine: how a session type talks to a server needs tests against real servers, in every language.

The Rust runtime needs this from the first milestone that builds programs. It is how the built form of a scenario is tested.

## 5. Choosing a backend

```text
runcil build scenario.rcl                              A program for the host
runcil build --target linux/arm64 scenario.rcl         A program for another target
runcil build --emit=plan scenario.rcl                  The plan as JSON
runcil build --emit=llvm-ir scenario.rcl               IR text
runcil build --lang go -o deploy_gen.go scenario.rcl   Source in another language (phase 2)
```

| Option | Values | Notes |
|---|---|---|
| `--lang` | `native` (default). Reserved: `go`, `rust`, `typescript` | A name that `runcil` does not have is looked up as a program `runcil-backend-<name>` on the path. It gets the plan on its standard input and the resources in a directory (section 3.3). Reserved; not in phase 1 |
| `--target` | `os/arch` | Only with `--lang native` |
| `--emit` | `plan`, `llvm-ir`, `llvm-bc`, `bin` | `plan` works with every backend. The others are stages of the native backend |
| `-o` | A file, or a directory for a backend that writes several files | |

In phase 1, `--lang` with any value but `native` is an error of the command line that says the option is reserved.

Rejected: a separate command such as `runcil gen`. The checks, the project and the options of the scenario are those of `build`.

Rejected: `--emit=go`. `--emit` stops the native backend at a stage. Another language is another backend, not a stage.

## 6. What a source backend will look like

This is a sketch, so that the constraints below can be judged. It is not a design.

- The backend writes one source file for a scenario and its modules. It has a typed record for the parameters, one for the output, and a function that runs the scenario. A host program calls the function. With an option the file is a program with the command line of the scenario.
- Expressions become expressions of the language where the types allow it, and calls of the runtime elsewhere.
- Steps become calls of the engine of that runtime, with functions of the language for guards, arguments and outputs.
- The runtime is a library of that language: values and functions, the engine, the operations, the session types.

The research for godexer measured this shape for Go: generated code with a small runtime gave a program of 1.95 MB, against 3.5 MB for an interpreter.

## 7. Constraints on phase 1

Each of these is a rule for the issues of phase 1. [plan.md](plan.md) repeats them where they apply.

| # | Constraint | Applies to |
|---|---|---|
| B1 | `rcl-plan` depends on no crate of LLVM and on no crate of the runtime. A test checks the dependency graph | The plan crate |
| B2 | A backend reads the plan through its public types only, and the bytes of resources from the resource store. It never reaches back into the tree or the checker | `rcl-llvm` |
| B3 | Removed. It said that every change of the plan types changes `spec/plan.md` in the same pull request. The document is written in phase 2 (section 3.4) | |
| B4 | An operation is named by its contract in the plan. The mapping from that name to a symbol is in the backend | `rcl-check`, `rcl-llvm` |
| B5 | Every fact about an operation that the engine needs is in its contract file: `changed` after a success, safe to repeat, what a dry run does. The engine has no list of operation names | The contracts, the engine |
| B6 | The checker removes every short form. A backend never sees one | `rcl-check` |
| B7 | The composed operations are Runcil modules in `std/`. The runtime has none of them in Rust, unless a measured need arises | `std/`, the runtime |
| B8 | A profile is a data file. The checker has no name of a system in its code: it takes the profile of the program by the build target, and the profile of a session by the key `profile` of the contract of its type | `rcl-check` |
| B9 | The built form of a scenario is tested through the protocol of section 4.1, not through a Rust interface | The harness, the runtime |
| B10 | A document of the specification names no symbol of the Rust runtime. What a runtime provides is written in terms of the language | The specification |
| B11 | The command line of a scenario, the sources of secrets and the exit statuses are specified in `tool.md` and tested by cases, so that a program in any language behaves the same | The specification, the runtime |
| B12 | The option `--lang` exists and refuses every value but `native` | The command |

## 8. Phase 2

These are not part of the MVP. [plan.md](plan.md) and `issues.yaml` list them with the label `phase-2`.

1. Write `spec/plan.md` and its schema from the crate `rcl-plan`. Freeze the plan format as version 1, after a review against the first source backend.
2. Write `runtime-contract.md`. Review it for completeness by writing the test list of a second runtime from it alone.
3. The harness runs a program of any language through the protocol.
4. Backends as separate programs: `runcil-backend-<name>`, the plan on standard input, the resources in a directory.
5. The Go backend: the runtime library, then the generator, then the conformance run.
6. Further languages, each as the same three steps: TypeScript, Rust source.

The order of languages is the owner's choice when phase 2 starts. Go is the suggested first one, because the research for it exists.
