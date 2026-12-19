# The plan

This is the order of work for the three repositories of Runcil: `rnclang/rnclang` (the specification), `rnclang/runcil` (the command) and `rnclang/runtime` (the runtime).

The aim is a working MVP first. Each issue below is one pull request. Its body says what to build and how to know that it is done, so that the person or the agent who takes it has no design decision left to make. Where a decision was needed, the design documents made it: [spec-review.md](spec-review.md), [sugar.md](sugar.md), [architecture.md](architecture.md), [backends.md](backends.md), [runtime.md](runtime.md), [ansible-coverage.md](ansible-coverage.md), [extensions.md](extensions.md).

`issues.yaml` holds the same issues as data, with the fields `repo`, `title`, `body`, `labels` and `depends_on`. The issue list of this document and that file are generated from one source.

## 1. Milestones

| # | Name | Result | Issues |
|---|---|---|---|
| 1 | The smallest end-to-end slice | One scenario is parsed, checked and formatted. `runcil build` makes a program for the host and for one other target. `runcil run` builds the program into a cache and executes it, and it runs a local command | 29 |
| 2 | The language of values | Types, expressions, presence, functions, templates, the short forms, the whole formatter. The cases of `syntax`, `check` and `evaluate` pass; the evaluate cases as built programs | 25 |
| 3 | Execution | Policies, hooks, groups, repetition, selection, handlers, modules, the event stream. The run cases pass, as built programs. The link of the full runtime is measured in two modes | 22 |
| 4 | The local machine | Files, secrets, prompts, and the composed operations as modules in `std/`: packages, services, users, facts, lines of a file | 12 |
| 5 | Dry runs | `--dry-run` with diffs, in `run` and in a built program | 4 |
| 6 | Advice and standard packages | `runcil lint`; repositories and keys, unit files, authorized keys | 6 |
| 7 | Other machines | `sudo`, `ssh`, the target, inventories, a run for each host. Release 0.1 | 11 |
| | **The MVP ends here** | | 109 |
| 8 | Network operations and streams | `http.*`, `net.*`, `fs.stream` | 4 |
| 9 | Packages | `runcil.yaml`, `runcil.lock`, `runcil pkg` | 3 |
| 10 | History and resumed runs | `--history`, `--resume` | 3 |
| 11 | The debugger | `runcil debug`, on a built program | 2 |
| 12 | Programs as extensions | The extension protocol | 3 |
| | Later, not scheduled | A kit of our own, smaller programs, large resources, more standard packages | 5 |
| | Phase 2 | Other target languages | 7 |

Two issues of the first plan are obsolete and are not counted: "rcl-eval and rcl-interp: `runcil run` for slice 1" and "rcl-eval, part 2: every expression". The owner decided that `runcil run` builds a program and executes it, as `go run` does, so `runcil` has no interpreter ([architecture.md](architecture.md), section 3). Both stay in the list with the label `obsolete`, so that they can be closed.

The MVP is what both ways of use need:

- An executor that runs scenario files against hosts, with an inventory, privileges, facts, state operations, a dry run with diffs, handlers, rolling runs, secrets and progress for a person.
- A program of about a megabyte that holds a scenario, is copied to a host and run there, or is called by an installer that reads its events and its output.

## 2. Rules for every issue

1. One issue is one pull request. It has tests, and `master` stays green.
2. The specification decides. If an implementation has to differ, the pull request changes the specification first, in `rnclang/rnclang`, and says so.
3. A change of the language comes with its conformance cases. A case never decides; the text does.
4. Nothing normative names an implementation language. Rust and LLVM are discussed in `design/` only.
5. A bug fix has a test that fails without it.
6. An issue of `rnclang/runcil` that adds a construct to the plan changes `spec/plan.md` in the same change, through a pull request in the specification repository that it links.
7. The specification is a git submodule at `rnclang/` in the two other repositories. A file of the specification that an issue calls `spec/diagnostics.yaml` or `conformance/run/…` is `rnclang/spec/diagnostics.yaml` or `rnclang/conformance/run/…` there.
8. The runtime repository has no parser and no checker. It tests itself with unit tests and with step tables that a test builds by hand. Where a runtime issue names conformance cases in its acceptance criteria, they are run with the harness of `rnclang/runcil`, with packs that are built from the branch of the runtime. If the harness cannot run them yet, the issue of `rnclang/runcil` that depends on the runtime issue closes that criterion.

### 2.1. Constraints for phase 2

[backends.md](backends.md), section 7, lists twelve constraints, B1 to B12, that keep other target languages possible. The issues that must respect one name it in their body. In short:

- The plan is the only input of a backend, and it holds nothing of LLVM or of the Rust runtime (B1 to B4, B6).
- Facts about operations are in contract files, profiles are data, and the composed operations are Runcil modules (B5, B7, B8).
- A built program is tested through a protocol, not through a Rust interface (B9).
- The specification describes the runtime, the command line and the exit statuses in terms of the language (B10, B11).
- `--lang` is reserved (B12).

### 2.2. What is ported from godexer

Text and cases of GDX move only where they still fit ([spec-review.md](spec-review.md), section 6.1). A script in the specification repository, `tools/port.py`, does the renaming, so that a move can be repeated and reviewed as a diff of the script, not of 600 KB of text.

Not ported: the YAML form and its 103 cases, everything about Version 1 and about Go, slots, traits, scenario embedding, `include`, and the roadmap. There is no converter and no guide for a move.

## 3. The three tracks

Within a milestone, the work of the three repositories runs side by side. The dependencies between them are few and named:

| From | To | What |
|---|---|---|
| Specification | Command | The grammar and the cases for a construct stand before its parser and checker |
| Specification | Runtime | The contract of an operation stands before its implementation |
| Runtime | Command | The functions of the C interface stand before the generator calls them. The command pins a tag of the runtime |
| Command | Specification | From release 0.1 on, the CI of the specification checks its examples and cases with a released `runcil` |

A release of `runcil` names one tag of the runtime and one tag of the specification. `toolchain.lock` holds the digests of the packs and kits for it ([architecture.md](architecture.md), section 7.4).

## 4. Risks

| Risk | What limits it |
|---|---|
| The Rust distribution changes the place or the form of `rust-lld` and `llvm-as` | The kit is built by one task, tested in CI, and described by a manifest. The issue "A kit of our own" is the way out |
| A link with the whole runtime is slow | **Measured** for a small runtime: about 3 seconds of processor time. Milestone 3 measures the real one. The optimization level of the link is an argument in `pack.json` |
| `russh` with `ring` is hard to build for a target | It is built in our CI only. The pack carries the objects. `makiko` builds without C code and is the fallback |
| `run` and `build` behave differently | They cannot. `run` executes the program that `build` writes. The one place where `runcil` computes a value, the folding of constants, uses the functions of the runtime and is tested against generated code |
| The first run of a changed scenario waits for a link | The build cache makes every later run start at once. The link uses optimization level 1. A second link mode with native objects took 0.01 seconds in a measurement; milestone 3 measures both modes with the full runtime, and the owner decides the default |
| A host without a kit cannot run scenarios: Linux with musl | Every built program runs there. The issue "A kit of our own" removes the limit |
| Programs grow | Size limits in CI from milestone 1 |
| The port of the specification takes longer than the code | The port is scripted, and it is split by milestone. An implementer can read the GDX text for a section that is not ported yet, with the renaming in mind |
| A new macOS breaks programs that are linked against a stub | The stub lists names only. CI runs built programs on the newest runner |
| The grammar with short forms is ambiguous | The issue "Review the grammar for ambiguity" runs a parser that keeps every parse over all cases |

## 5. Filing the issues

`issues.yaml` is a list in an order in which every issue stands after the issues that it depends on. A script can file it from top to bottom:

1. Create the labels that occur.
2. For each entry, create the issue in `repo` with `title`, `body` and `labels`.
3. Remember the link of each created issue by its title, and add a line "Depends on" with the links of `depends_on` to the body.

Titles are unique across the three repositories.

## 6. The issues

### Milestone 1: the smallest end-to-end slice

Slice 1 of the language is: parameters of the types `string`, `int` and `bool`; `values`; strings with insertions; the operators `==`, `!=`, `and`, `or`, `not` and `+`; the operations `message` and `exec` with a list or a command line; `when`, a description as a caption, properties on the line, `as`; `output`. It is small on purpose: every stage exists and is tested end to end before any stage grows.

The order in the command repository follows from the way `run` works: the parser and the checker, the generator, the toolchain and the kit, `build`, and then `run`, which is `build` with a cache and an `execve`. `run` is the last piece of the milestone, not the first.

#### 1. Set up the specification repository

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`, `ci`.

Depends on: nothing.

Create the layout of design/spec-review.md, section 6: `spec/`, `std/`, `conformance/`, `design/`, `examples/`. The repository already has the MIT license, a README, AGENTS.md and the community files, and `design/` holds the design documents. Extend the README with what is normative, and AGENTS.md with the rule that nothing outside `design/` names an implementation language.

CI runs on every pull request: links of Markdown files resolve; YAML files parse; a search finds none of the words `Rust`, `LLVM`, `cargo` and `crate` in `spec/`, `std/` and `conformance/`.

Acceptance criteria:

- The three CI checks run and pass on the empty layout.
- A pull request that adds the word `Rust` to a file under `spec/` fails CI.

#### 2. Port values.md, diagnostics.yaml and the conformance README

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`.

Depends on: "Set up the specification repository".

Move `portability.md` to `spec/values.md`, `diagnostics.yaml` to `spec/diagnostics.yaml` and `conformance/README.md` from the godexer repository at commit b657d6f. Apply the renaming of design/spec-review.md, section 5.1, with a script `tools/port.py` that stays in the repository, so that the move can be repeated.

Leave out the codes 1301 to 1307, 2207 and 2209. Add the header comment for the advice range 7xxx without any code. Keep the numbers of all other codes.

Acceptance criteria:

- `tools/port.py` produces the three files from a checkout of godexer without hand edits, apart from a list of replacements in the script.
- No file contains `GDX`, `gdx` or `godexer`.
- `diagnostics.yaml` parses, and every code has `name`, `title` and `at`.

#### 3. Specify slice 1 of the language: language.md and grammar.ebnf

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`.

Depends on: "Port values.md, diagnostics.yaml and the conformance README".

Write the first part of `spec/language.md` and `spec/grammar.ebnf`. Slice 1 is: source files and indentation; comments; identifiers; the literals of `string`, `int` and `bool`; strings in double and single quotes with `$name`, `$(expr)` and `$$`; `param` with the types `string`, `int`, `bool` and a constant default; `values` blocks; the operators `==`, `!=`, `and`, `or`, `not`, and `+` for two strings and for two integers; an invocation with a primary argument, `as`, `when` and `description`; a caption (design/sugar.md, S1); properties on the line of the step (S2); `output`.

Take the rules from gdx.md, sections 3, 6, 8, 10 and 12. State the target rule of design/spec-review.md, section 5.2, in one paragraph: an operation without a session works on the target, and the target of the entry scenario is the machine that runs the program.

Acceptance criteria:

- Every rule of slice 1 has a section, and every fenced `rcl` block uses slice 1 only.
- `grammar.ebnf` holds the productions of slice 1 in the notation of gdx.md, section 33, and a script `tools/ebnf_check.py` verifies that every name that is used is defined.
- `conformance/syntax/slice1.yaml` has at least 30 cases: accepted, rejected with code and position, and `formatted` for captions and line properties.

#### 4. Contracts and operations of slice 1: message and exec

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`.

Depends on: "Port values.md, diagnostics.yaml and the conformance README".

Write `spec/contracts/core.yaml` with the interface `host`, the session type `local`, and the commands `message` and `exec`. `exec` has `cmd` (a list, or a command line), `env`, `workdir`, `okCodes`, `readOnly`, and the result fields `stdout`, `stderr`, `exitCode` and `text`. `text` is `stdout` without white space at its end, by the rule of `trim`. The file has the key `contract: 1`.

Write `spec/operations.md`, sections "The result of an operation", "Arguments", "exec" and "message", from operations.md of godexer, sections 1 to 3.5 and 5. Port gdx.md, section 12.10, on command lines into language.md.

Add `spec/profiles/`: one YAML file for each kind of target, `linux.yaml` and `darwin.yaml`. There is no profile for `runcil run`: it builds a program for the host, so the profile of the host target applies. A file `run.yaml` that was already written is removed. A profile lists the session types and the operations that the target provides, by their contract names. README.md says that the check takes a profile as an input and reports `RCL2104` for anything outside it.

Acceptance criteria:

- `core.yaml` validates against a JSON Schema in `spec/contracts/schema.json`, which this issue adds.
- `conformance/run/slice1.yaml` has at least 15 run cases for `message` and `exec`: an accepted and an unaccepted exit code, a program that is not found, a guard that is false, `text`, a command line with an insertion.
- `conformance/check/slice1.yaml` has cases for the codes 2501 to 2503.

#### 5. tool.md, part 1: run, build, check, fmt, and the command line of a scenario

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`.

Depends on: "Port values.md, diagnostics.yaml and the conformance README".

Write `spec/tool.md` from command-line.md of godexer. Keep: the form of a command line, the project root, options from parameters, values, the argument file, what a tool writes to standard output and standard error, the exit statuses, cancellation by signals.

Change: the option of a parameter is its name in lower case with hyphens. The rule: a hyphen goes before every upper-case letter that follows a lower-case letter or a digit; an underscore becomes a hyphen; all letters become lower case. Two parameters with the same option are the new error `RCL2210 OptionCollision`, at the second parameter. So is a parameter whose option is one of the options of a tool, which this document lists: `--help`, `--version`, `--args-file`, `--secret-env`, `--secret-file`, `--dry-run`, `--exit-code`, `--events`, `--verbose`, `--inventory`, `--limit`.

Define the commands `run`, `check`, `fmt` (with `--check`, `--diff`, `-`) and `version`. Say of a compiled program only that it accepts the arguments that `run` accepts after the path. The command `build`, its options and the toolchain commands belong to one implementation; they are documented in `rnclang/runcil`, in `docs/build.md`, by the issue that implements them. Leave out everything about Go, YAML scenarios, history, resume and debugging; later issues add the last three.

Add the stage `tool` to the conformance suite: a case has `source`, `argv` (the arguments after the path), an optional `argsFile`, and either `args`, the bound arguments in the typed notation, or `status` with the exit status. A program in any language must pass these cases (constraint B11 of design/backends.md).

Acceptance criteria:

- The document names no implementation.
- `conformance/tool/options.yaml` has at least 25 cases: each form of an option, lists and maps, the positional parameter, `--`, a duplicate option, a missing required parameter.
- `RCL2210` is in `diagnostics.yaml` with a check case for each of its two causes.
- A table lists every exit status: 0, 1, 2, 3, 4.

#### 6. plan.md: the provisional format of the plan, for slice 1

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`, `plan`.

Depends on: "Specify slice 1 of the language: language.md and grammar.ebnf"; "Contracts and operations of slice 1: message and exec".

Write `spec/plan.md`. It defines the JSON form of the checked plan, format version 0, for the constructs of slice 1: files, variables with identifier, type, presence and level, a scenario with parameters, a sequence, a value block, an operation with its contract name and its expressions by role, expression nodes with type and position, and the command-line table. Define already how a static resource is named, though slice 1 has none: by its path, its size and its SHA-256 digest. Its bytes are never in the plan. A backend receives the bytes of the named resources next to the plan, from a resource store that maps a digest to bytes.

State what must not be in a plan, by design/backends.md, section 3.2, without naming an implementation: nothing of a code generator or of a runtime (no type, instruction, symbol, layout, pointer, offset or size of one), no path of the build machine, no value of a secret, no bytes of a resource, no source text apart from positions. State that version 0 gives no compatibility promise.

Acceptance criteria:

- A JSON Schema `spec/plan.schema.json` accepts the example plans of the document.
- The document says for every node kind which fields it has and what their order means.
- Constraint B3 of design/backends.md is written into AGENTS.md: a change of the plan changes this document in the same pull request.

#### 7. Set up the runtime repository

Repository: `rnclang/runtime`. Labels: `milestone-1`, `ci`.

Depends on: nothing.

Create a cargo workspace with the crates `rcl-rt`, `rcl-rt-pack` and `xtask`. Pin the toolchain in `rust-toolchain.toml` to the current stable release, with the targets `x86_64-unknown-linux-musl`, `aarch64-unknown-linux-musl`, `aarch64-apple-darwin` and `x86_64-apple-darwin`. Use edition 2024. License: MIT, as the LICENSE file of the repository says. Add `rnclang/rnclang` as a git submodule at `rnclang/`: build scripts read the contract files from `rnclang/spec/contracts/`.

CI: `cargo fmt --check`, `cargo clippy -- -D warnings`, `cargo test`, and `cargo deny check` with a list of allowed licenses (MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, Unicode-3.0, Zlib). Add AGENTS.md: every module has a module comment; no global state; no `unsafe` outside the module `abi` without a comment that says why it is sound. Also write down how conformance cases are used here: this repository has no parser and no checker, so it tests itself with unit tests and with step tables that a test builds by hand. Where an acceptance criterion of a runtime issue names conformance cases, run the harness of `rnclang/runcil` with packs that are built from the branch (`RUNCIL_TOOLCHAIN` names their directory) and with `rcl-value` patched to the branch. If that harness cannot run the cases yet, say so in the pull request; the issue of `rnclang/runcil` that depends on this one then closes the criterion.

Acceptance criteria:

- CI passes on Linux and on macOS runners.
- `cargo deny check` fails for a crate with a license that is not on the list.

#### 8. Values, part 1: the value type, strings, lists, records

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`.

Depends on: "Set up the runtime repository".

Implement the module `value` as design/architecture.md, section 5.2, describes it: a value of 16 bytes with a tag word and a payload word, the tags of that table, immutable counted objects behind pointers, strings as UTF-8 with a length, lists as arrays, records with fields by index and a pointer to a type description. This issue covers Missing, Null, `bool`, `int`, `string`, lists and records. Add the typed JSON notation of values.md, section 16, for these kinds, for reading and writing.

Acceptance criteria:

- A test asserts that a value is 16 bytes and that `Send` and `Sync` hold.
- A string value that points to static memory allocates nothing.
- The notation round-trips every kind of this issue.

#### 9. Operators and text forms for bool, int and string

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`.

Depends on: "Values, part 1: the value type, strings, lists, records".

Implement the module `ops` for slice 1: equality by values.md, the logical operators, integer addition with the overflow error `RCL4001`, string concatenation, and the text form of `bool`, `int` and `string` for insertions. Each function returns a result or an evaluation error with a code.

Acceptance criteria:

- Unit tests cover the tables of language.md for these operators, with the error cases.

#### 10. Engine, part 1: a sequence of steps

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `engine`.

Depends on: "Operators and text forms for bool, int and string".

Implement the module `engine` for a sequence of value blocks and operations, as design/runtime.md, section 3, describes it. A step table row has the operation, the position and a function for each of guard, description, each argument and output. The engine runs the steps of execution.md, section 2, without policies, hooks and repetition: guard, description, arguments, one try, output, publication. The first failure ends the run.

Frames hold variables by depth and slot. The engine takes its clock, its event sink and its machines as parameters; it has no global.

Define the operation interface of design/runtime.md, section 3.3, and the mode interface of section 3.2 with the one mode "run".

Acceptance criteria:

- A test drives the engine with closures in the place of generated functions and checks the published results.
- A step with a false guard publishes the skipped result of operations.md, section 1.3.
- No `static mut`, no lazy global.

#### 11. The machine interface, `local`, and the operations message and exec

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `host`.

Depends on: "Engine, part 1: a sequence of steps".

Define the machine interface of design/runtime.md, section 4.1. Implement `exec` for `local` by design/runtime.md, section 5, and operations.md, section 3: the search in `PATH` of the environment of the process, no shell, no terminal, a new process group, two reader threads, the result fields, the failures `RCL5101` to `RCL5104`.

Implement the operations `message` and `exec`. `sh` and `probe` are not operations of the runtime.

Acceptance criteria:

- Tests run real processes on Linux and macOS: exit codes, a program that is not found, a working directory that does not exist, output that is not valid UTF-8.
- A scripted machine that implements the interface exists for tests, and the engine runs a step table that a test builds by hand against it: an accepted and an unaccepted exit code, a program that is not found, a false guard. The run cases of slice 1 themselves are run from milestone 3 on, by the issue "Conformance harness: the run stage, in the process and with built programs".

#### 12. Events and the text sink

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `events`.

Depends on: "Engine, part 1: a sequence of steps".

Implement the module `event`: the events of events.md as a type, and the sink for a person of design/runtime.md, section 9: one line for each finished step with its status and description, the text of `message`, a failure block with code and position, a last line with counts and the duration. Rewrite the line of the running step on a terminal only. Use color on a terminal only, and never when `NO_COLOR` is set.

Acceptance criteria:

- A golden test compares the text for a run with one step of each status, with a fixed clock.
- Without a terminal the output has no escape sequence.

#### 13. The command line of a scenario

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `tool`.

Depends on: "Values, part 1: the value type, strings, lists, records".

Implement the module `cli` by tool.md: options from a table of parameters (name, option, type, default text, documentation), `--name=value` and `--name value`, `--` and the positional primary parameter, the argument file in YAML or JSON for the types of slice 1, `--help`, and the exit statuses. All errors of the arguments are reported together, and nothing runs.

A built program calls this module. `runcil run` builds a program and executes it, so it has the same command line and does not link this module. The usage line of `--help` names the program by the first element of its arguments, as it is: `runcil run` passes `runcil run <path>` there.

Acceptance criteria:

- Tests cover every row of the tables 'Options' and 'Values' of tool.md that slice 1 has.
- The cases of the stage `tool` pass.
- `--help` prints each parameter with its option, type, default and documentation comment.

#### 14. The C interface, version 1, for slice 1

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `abi`.

Depends on: "The machine interface, `local`, and the operations message and exec"; "Events and the text sink"; "The command line of a scenario".

Implement the module `abi` and the crate `rcl-rt-pack` by design/architecture.md, section 5. Rules: C linkage, names that start with `rcl_`, parameters that are pointers, `i32`, `i64` or `double` only, tables with fields of pointer size only. Export: `rcl_abi_1`; `rcl_run(argc, argv, program)`; the value functions `rcl_v_null`, `rcl_v_bool`, `rcl_v_int`, `rcl_v_str`, `rcl_v_copy`, `rcl_v_drop`, `rcl_list_new`; `rcl_frame_get`; the operators of slice 1; `rcl_str_build` for a string with insertions; the symbols `rcl_op_message` and `rcl_op_exec`.

A function of an expression has the signature `i32 (ptr ctx, ptr frame, ptr out)` and returns 0, 1 or 2.

The runtime has no table from names to operations: `runcil` does not load the runtime into its own process, so nothing looks an operation up by name. If the feature `registry` was already added, remove it.

Acceptance criteria:

- A test compiles a hand-written IR file that calls every exported function, links it with the bitcode, and runs it.
- A test fails if a table type has a field that is not of pointer size.
- `docs/abi.md` lists every exported function with its meaning.

#### 15. Packs: bitcode and native parts for the four targets

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `build`.

Depends on: "The C interface, version 1, for slice 1".

Implement `xtask pack --target <triple>` by design/architecture.md, section 7.1. It builds `rcl-rt-pack` as a static library with `--emit=llvm-bc` and the profile `opt-level = "z"`, `lto = "fat"`, `codegen-units = 1`, `panic = "abort"`. It copies `crt1.o`, `crti.o`, `crtn.o`, `libc.a` and `libunwind.a` from `self-contained` of the Rust sysroot for the musl targets, and `libcompiler_builtins` for all. It extracts `abi.ll` and `abi.json` from the bitcode: every defined function whose name starts with `rcl_`, as a declaration and as data. For the darwin targets it writes `libSystem.tbd` in the TBD version 4 format with the undefined symbols of a link of the whole runtime. It writes `pack.json` with the triple, the data layout, the arguments for the linker (with link-time optimization at level 1, `--lto-O1`: the bitcode is already optimized, and in a measurement level 2 doubled the time of a link for the same size), the versions of Rust and LLVM, the interface number and the SHA-256 of every file. It packs everything with the license texts into `pack-<os>-<arch>.tar.zst`.

CI builds the four packs on a tag and attaches them to the release with a file of digests. It reports the size of every part.

Acceptance criteria:

- The four archives are built in CI, on Linux runners for the Linux targets and on macOS runners for the darwin targets.
- A test links a two-step IR file against each pack with the linker of the pinned Rust release and runs the result where the runner can.
- `abi.json` lists every function of `docs/abi.md`, and nothing else.

#### 16. Set up the runcil repository

Repository: `rnclang/runcil`. Labels: `milestone-1`, `ci`.

Depends on: "Set up the specification repository"; "Set up the runtime repository".

Create a cargo workspace with the crates of design/architecture.md, section 2.1, as empty libraries, and the binary `runcil`. Pin the same toolchain as the runtime. Add `rnclang/rnclang` as a git submodule at `rnclang/`. The runtime is no dependency of this workspace: `runcil` builds programs from packs and does not load the runtime. From milestone 2 on, the checker links one crate of the runtime repository, `rcl-value`, to fold constants, and nothing else of it. The specification repository has the directories `spec/`, `std/` and `conformance/` at its root, so its files are `rnclang/spec/diagnostics.yaml`, `rnclang/std/prelude/` and `rnclang/conformance/` here. Where another issue of this repository names a file of the specification without this prefix, the prefix is meant. License: MIT, as the LICENSE file of the repository says.

CI as in the runtime repository, plus a test of the dependency graph: `rcl-plan` depends on no crate of the workspace but `rcl-diag`, and no crate depends on `rcl-rt`, `llvm-sys` or `inkwell` (constraints B1 and B2 of design/backends.md).

Acceptance criteria:

- CI passes on Linux and macOS.
- Adding `rcl-rt` to the dependencies of `rcl-plan` fails the graph test.

#### 17. rcl-diag: codes, positions and rendering

Repository: `rnclang/runcil`. Labels: `milestone-1`, `syntax`.

Depends on: "Set up the runcil repository"; "Port values.md, diagnostics.yaml and the conformance README".

Generate the table of codes from `rnclang/spec/diagnostics.yaml`, the file of the specification submodule, in a build script: code, name, title. Implement positions by values.md, section 17: line and column in code points, the name of the file from the project root. Implement a diagnostic with code, position, message and an optional second position, and its rendering with the source line.

Acceptance criteria:

- A code that is not in `diagnostics.yaml` cannot be constructed.
- A golden test shows the rendering of one diagnostic with and without color.

#### 18. Lexer: indentation, comments, numbers, durations, strings with insertions

Repository: `rnclang/runcil`. Labels: `milestone-1`, `syntax`.

Depends on: "rcl-diag: codes, positions and rendering"; "Specify slice 1 of the language: language.md and grammar.ebnf".

Implement the lexer of `rcl-syntax` by the lexical grammar: logical lines, indentation tokens, tabs as errors, comments and documentation comments kept in a side table by token, identifiers, integers with `0o`, the error for a leading zero, durations, strings in double quotes with escapes and the insertions `$name`, `$(expr)` and `$$`, strings in single quotes, brackets that make newlines insignificant, pipeline continuation lines. Text that comes out of an escape keeps the position of its source byte.

Block literals and `$[…]` are a later issue.

Acceptance criteria:

- The syntax cases of slice 1 that are lexical errors give the code and the position of the case.
- A fuzz target feeds arbitrary bytes and finds no panic in ten minutes.

#### 19. Parser, part 1: slice 1 with captions and line properties

Repository: `rnclang/runcil`. Labels: `milestone-1`, `syntax`.

Depends on: "Lexer: indentation, comments, numbers, durations, strings with insertions".

Implement the tree and the recursive descent parser for slice 1: parameters, value blocks, invocations with a head, a primary argument, `as` and a block of properties, the expressions of slice 1, `output`. Parse a caption (design/sugar.md, S1) into a node of its own, and properties on the line of a step (S2) into the same nodes as a block, with a flag.

The parser recovers at the next statement after an error. Every node has a span.

Acceptance criteria:

- All cases of `conformance/syntax/slice1.yaml` pass: accepted, or the first error with its code and position.
- A file with three independent syntax errors reports three.

#### 20. Formatter, part 1: slice 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `fmt`.

Depends on: "Parser, part 1: slice 1 with captions and line properties".

Implement `rcl-fmt` on the tokens and the tree: four spaces for each level, one space after a colon and around a binary operator, at most one empty line, no white space at the end of a line, a line feed at the end of the file, comments kept in place. Print a description that is a one-line string literal as a caption. Print a step on one line when it has at most three properties that can stand on a line and the line has at most 100 columns; otherwise as a block.

Acceptance criteria:

- The `formatted` cases of slice 1 pass.
- Formatting the output again changes nothing, for every case.

#### 21. rcl-plan: the plan types and their JSON form, for slice 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `plan`.

Depends on: "Set up the runcil repository"; "plan.md: the provisional format of the plan, for slice 1".

Implement the types of `spec/plan.md` and their JSON form, with a writer whose output is stable: fixed order of keys, no floating point. The crate has no dependency on the syntax tree: a plan holds positions, not nodes.

Acceptance criteria:

- Every example plan of `spec/plan.md` reads and writes back to the same bytes.
- The JSON output validates against `rnclang/spec/plan.schema.json`, the schema of the specification submodule, in a test.

#### 22. Checker, part 1: names and types of slice 1, message and exec

Repository: `rnclang/runcil`. Labels: `milestone-1`, `check`.

Depends on: "Parser, part 1: slice 1 with captions and line properties"; "rcl-plan: the plan types and their JSON form, for slice 1"; "Contracts and operations of slice 1: message and exec".

Implement `rcl-contract` for `core.yaml`, and `rcl-check` for slice 1: declared names, duplicate and unknown names, the types `string`, `int` and `bool`, the operators, insertions, the binding of an invocation against a contract (primary argument, named arguments, unknown and missing arguments), a command line split into words with the codes 2501 to 2503, the result of a step with `as`, and `output`. The checker turns a caption into `description` and produces the plan.

Diagnostics are ordered by position and then by code. An expression with an error has no type and causes no second diagnostic.

The checker takes a profile from `rnclang/spec/profiles/`, the directory of the specification submodule, as data and reports `RCL2104` for an operation outside it. It has no name of a target in its code (constraint B8).

Acceptance criteria:

- The check cases of slice 1 pass with code and position.
- A check case with a profile that lacks `exec` gives `RCL2104`.
- The plan of each accepted case validates against the schema.

#### 23. rcl-eval and rcl-interp: `runcil run` for slice 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `run`, `obsolete`.

Depends on: nothing.

Obsolete. The owner decided that `runcil run` works like `go run`: it builds the program as `runcil build` does and executes it. `runcil` has no interpreter of the plan, so the crates `rcl-eval` and `rcl-interp` are not written. The issue "`runcil run`: build into the cache and execute" replaces this one. Constants are folded by the checker; the issue "Checker, part 4: calls, overloads, pipelines, constants" covers that.

Acceptance criteria:

- None. Close this issue.

#### 24. The commands check, fmt, run and version

Repository: `rnclang/runcil`. Labels: `milestone-1`, `tool`.

Depends on: "Checker, part 1: names and types of slice 1, message and exec"; "Formatter, part 1: slice 1"; "tool.md, part 1: run, build, check, fmt, and the command line of a scenario".

Implement the command line of `runcil` by tool.md: `check`, `fmt` with `--check`, `--diff` and `-`, and `version`. Implement the exit statuses. `run` and `build` exist as commands and say that they are not implemented yet; the issues "`runcil build` for the host and for another target" and "`runcil run`: build into the cache and execute" add them. `--lang` with any value but `native` is an error of the command line that says the option is reserved (constraint B12).

Acceptance criteria:

- Integration tests start the binary and compare standard output, standard error and the exit status for each command.
- `runcil check` on a file with an error ends with 3 and prints the code and `file:line:column`.

#### 25. rcl-llvm, part 1: IR text for slice 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "rcl-plan: the plan types and their JSON form, for slice 1"; "The C interface, version 1, for slice 1".

Implement a small writer for LLVM IR text and the generator for slice 1 by design/architecture.md, sections 4.2 and 5. The module starts with the triple and the data layout from `pack.json` and with the content of `abi.ll`. It holds: constants for text and positions; one function for each expression, with slots for temporary values on its stack, one exit block that drops them, and an early jump to it on a status that is not 0; a table for each step and each sequence; the command-line table; and `main`, which calls `rcl_run`.

The generator learns every runtime function from `abi.json`. It contains no signature. An operation is named in the plan by its contract; the mapping to the symbol `rcl_op_…` is in this crate (constraint B4).

Acceptance criteria:

- Golden tests compare the IR of five small plans.
- The IR of every accepted slice 1 case is accepted by the IR assembler of the kit, in CI.
- The output is the same bytes for the same plan.

#### 26. rcl-toolchain: find, verify and fetch kits and packs

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "Set up the runcil repository".

Implement design/architecture.md, sections 7.3 and 7.4. `toolchain.lock` in the repository lists the SHA-256 of the kit archive of each host and of the pack archive of each target, for the pinned runtime; a build script compiles it into the binary. A part is looked for in `RUNCIL_TOOLCHAIN`, then in `../lib/runcil/` next to the binary, then in the cache of the user, then on the release page of this version. `--offline` and `RUNCIL_OFFLINE=1` forbid the last step. An archive is accepted only if its digest is in the table; it is unpacked into a directory named by the digest and made read-only.

Commands: `runcil toolchain list`, `fetch [--target t | --all]`, `install file…`, `verify`.

Acceptance criteria:

- An archive with one changed byte is refused by `install` and by `fetch`.
- With `--offline` and an empty cache, `fetch` fails with a message that names the files to install by hand.
- Tests use a local HTTP server in the place of the release page.

#### 27. xtask kit: the kit of a host from the Rust distribution

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "Set up the runcil repository".

Implement `xtask kit --host <triple>` by design/architecture.md, section 6.2. It reads the channel manifest of the pinned Rust release, downloads the components `rustc` and `llvm-tools` for the host, and checks them against the digests of the manifest. It takes `rust-lld`, `llvm-as`, the LLVM shared library where `rust-lld` needs one, and the license files. It keeps the relative paths of the distribution, so that the programs find their library. It writes `kit.json` with the host, the versions of Rust and LLVM, and the path of each program, and packs `kit-<host>.tar.zst`.

Hosts: `x86_64-unknown-linux-gnu`, `aarch64-unknown-linux-gnu`, `aarch64-apple-darwin`, `x86_64-apple-darwin`. A kit for hosts with musl is a later issue.

`xtask lock` downloads the packs of the pinned runtime release and the kits, and writes `toolchain.lock`. It refuses if the LLVM version of a kit differs from that of a pack.

Acceptance criteria:

- CI builds the four kits and reports their sizes.
- Each kit assembles and links the two-step sample of the pack tests for all four targets.

#### 28. `runcil build` for the host and for another target

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "rcl-llvm, part 1: IR text for slice 1"; "rcl-toolchain: find, verify and fetch kits and packs"; "xtask kit: the kit of a host from the Rust distribution"; "Packs: bitcode and native parts for the four targets"; "The commands check, fmt, run and version".

Implement `build` by design/architecture.md, section 4: check with the profile of the target, write `scenario.ll` into a temporary directory, run `llvm-as`, run `lld` with the flavor and the arguments that `pack.json` gives, and write the program without debug sections. Put these steps into one function of `rcl-llvm`, from a plan and a target to a program in a work directory: `run`, `test` and the conformance harness call the same function. Options: `-o`, `--target os/arch` with `linux/amd64`, `linux/arm64`, `darwin/arm64` and `darwin/amd64`, `--emit plan|llvm-ir|llvm-bc|bin`, `--offline`.

Nothing in the output depends on the time or on a path of the machine. Write `docs/build.md`: the options, the targets, and the toolchain commands.

Acceptance criteria:

- On a Linux x86-64 runner: a program for `linux/amd64` runs; a program for `linux/arm64` runs under user-mode emulation.
- On a macOS arm64 runner: programs for `darwin/arm64` and `darwin/amd64` run; a program for `linux/amd64` is built and has the expected file type.
- Two builds of one scenario give the same bytes.
- A scenario that uses only `message` gives a program without the symbol of `exec`.

#### 29. `runcil run`: build into the cache and execute

Repository: `rnclang/runcil`. Labels: `milestone-1`, `run`, `build`.

Depends on: "`runcil build` for the host and for another target".

Implement `run` by design/architecture.md, section 3. `run` works like `go run`: it checks the scenario with the profile of the host target, builds the program as `build` does, and executes it. `runcil` has no interpreter.

The steps: write the IR; compute the key of the build cache, which is the SHA-256 of the text `runcil cache 1`, the SHA-256 of the IR, the digest of the pack, the digest of the kit, and the link mode with the variant of the pack; on a miss, call the build function of `rcl-llvm`; then replace the process with the program (`execve`). The first element of the arguments is `runcil run <path>`. The options of the tool that a program has come next, then the arguments of the scenario.

Implement the crate `rcl-cache` by section 3.2: the directory (`RUNCIL_CACHE`, `$XDG_CACHE_HOME/runcil`, or the cache directory of the system); the layout `build/<two digits>/<key>/program` with the file `used`, and `work/` and `lock/`; an exclusive lock on the lock file of the key during a build, and a second lookup after the lock is taken; publication by a rename of the work directory; one rebuild if the entry is gone at the start. Refuse a cache directory that another user can write. Implement the trim: work directories older than a day, entries not used for 30 days, then the least recently used entries above 1 GiB or `RUNCIL_CACHE_SIZE`, and never an entry that was used in the last hour. It runs at most once a day, after a build. Implement `runcil cache dir`, `trim` and `clean`, and `--no-cache`. `runcil build` uses the same cache and copies the program to the place of `-o`.

Print `Building <path>` on standard error when a build takes more than half a second, on a terminal only, and remove the line afterwards.

Acceptance criteria:

- `runcil run hello.rcl --name World` prints the progress of the program and ends with its exit status. Standard output holds the output of the scenario and nothing else.
- A second run of the unchanged scenario starts neither `llvm-as` nor `lld`. The test uses a kit whose programs count their calls.
- A change of one literal gives another key. An edit inside a comment that moves no position gives the same key.
- Twenty runs of a new scenario that start at the same time all succeed, and the cache has one entry.
- `SIGINT` to the process id that `runcil run` was started with cancels the run of the program, and the exit status is 1.
- After a `run`, `runcil build -o file` writes the same bytes as the cached program and links nothing.
- With `--offline` and without a kit, `run` fails and names the archives to install.

#### 30. End-to-end test of milestone 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `ci`.

Depends on: "`runcil build` for the host and for another target"; "`runcil run`: build into the cache and execute".

Add `examples/hello.rcl` of slice 1 with a parameter, a value, a `message`, an `exec` with a caption and a guard, and an output. A CI job does, with the released binary layout of a full archive: `runcil fmt --check`, `runcil check`, `runcil run`, `runcil build`, `runcil build --target` for one other target, and runs both programs. `run` executes a built program: the program in the build cache after `runcil run` and the file that `runcil build` writes for the host must be the same bytes.

Add the size test of design/runtime.md, section 10: the program for one `message` is at most 600 KB on `linux/amd64`.

Acceptance criteria:

- The job passes on Linux and on macOS runners.
- A second `runcil run` of the unchanged scenario links nothing.
- The job needs no Rust toolchain in the step that runs `runcil`.
- The size of the built programs is printed in the job summary.

### Milestone 2: the language of values

Everything that needs no machine: the type system, expressions, functions, templates, and the syntax of the short forms. The cases of the stages `syntax`, `check` and `evaluate` are the measure. The evaluate cases are run as built programs.

#### 31. Conformance harness: the stages syntax, check and evaluate

Repository: `rnclang/runcil`. Labels: `milestone-2`, `conformance`.

Depends on: "End-to-end test of milestone 1".

Implement `rcl-conformance`: it reads the case files of `rnclang/conformance/`, the directory of the specification submodule, strictly (an unknown key is an error) and runs the stages `syntax`, `check` and `tool` by the README of that directory. The stage `tool` starts `runcil run` with the arguments of each case, on a scenario that prints its parameters as output. This builds a program, as every run does. The stage `evaluate` needs every expression as generated code; it comes with the issue "rcl-llvm, part 2: every expression; evaluate cases in built form". The harness prints one line for each failed case with the file, the name, and the expected and the actual result. A file `conformance/expected-failures.txt` in the runcil repository lists cases that are known to fail; the test fails for a case that fails and is not listed, and for a listed case that passes.

Acceptance criteria:

- `cargo test -p rcl-conformance` runs every case file of the stages `syntax`, `check` and `tool`.
- The list of expected failures is empty for slice 1.

#### 32. Port language.md: types, presence, parameters, expressions, pipelines, collections

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`.

Depends on: "Specify slice 1 of the language: language.md and grammar.ebnf".

Port gdx.md, sections 4 to 9 and 11, into `spec/language.md` with the renaming. Rewrite every example that uses an operation without a contract (finding C1 of design/spec-review.md). Extend `grammar.ebnf` to the productions of these sections.

Add to CI: every `RCL` code in a document is in `diagnostics.yaml`, and every code of `diagnostics.yaml` is named by a document (finding C10).

Acceptance criteria:

- The two code checks pass.
- No example uses `systemd.service`, `h.file`, `h.list`, `ssh.exec` or a session type `http`.

#### 33. Port language.md: strings, block literals, conversion, templates, resources

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`.

Depends on: "Port language.md: types, presence, parameters, expressions, pipelines, collections".

Port gdx.md, sections 10, 17, 22 and 23. The extension of an external template is `.rclt`. The function `quote.gdx` becomes `quote.rcl`.

Acceptance criteria:

- The sections are complete and the grammar has their productions.
- The code checks of CI pass.

#### 34. Specify the short forms

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `sugar`.

Depends on: "Port language.md: types, presence, parameters, expressions, pipelines, collections".

Add a section "Short forms" to language.md with the five rules of design/sugar.md, section 1, and one subsection for each of S1, S2, S3, S6, S7, S8, S9 and S10: the short form, the canonical form, and the diagnostics. For S3, dotted keys with the same first part must stand next to each other (`RCL1201` otherwise), so that the canonical block keeps the order of evaluation; a syntax case shows the error. S4 and S5 belong to the issue about sessions.

Grammar: a caption; properties and fields on a line; dotted keys; `defaults` with `for`; `as` optional in `import`; an invocation after the patterns of a case. Contracts: the key `single` of an argument. Add the codes that the short forms use, with their positions.

Add cases: syntax cases for S1, S2, S3, S8 and S10 with `formatted`; check cases for S6, S7 and S9, each with an accepted source and with the errors of design/sugar.md.

Acceptance criteria:

- Each short form has at least five cases.
- For each short form, one evaluate or run case shows that the short and the canonical text give the same result.

#### 35. Write format.md: the canonical text

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `fmt`.

Depends on: "Specify the short forms"; "Port language.md: strings, block literals, conversion, templates, resources".

Write `spec/format.md` (finding K1). Rules: indentation of four spaces; spaces around operators, after commas and colons, none inside brackets; at most one empty line, none at the start and one line feed at the end of a file; one empty line between declarations of different kinds and between steps that are blocks; comments keep their line and are indented with their block; string literals, numbers and the order of everything are never changed; a list in brackets that had a line break after its opening bracket keeps one element on each line with a comma after the last.

Rules for the short forms, from the column "Formatter" of design/sugar.md: caption, line limit of 100 columns, at most three properties on a line, a nested block with one entry as a dotted key, two or three fields on a line, a default alias left out, `target.` removed.

Acceptance criteria:

- Every rule has at least one `formatted` case in `conformance/syntax/format.yaml`.
- The document states that a formatted text is not changed by formatting.

#### 36. Review the grammar for ambiguity

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`.

Depends on: "Specify the short forms"; "Port language.md: strings, block literals, conversion, templates, resources".

Repeat the review of gdx.md, section 34, for the Runcil grammar (finding C18). Add `tools/grammar_review.py`: a chart parser that reads `grammar.ebnf`, keeps every parse, and runs over the sources of all syntax and check cases and all fenced `rcl` blocks. Write the results into an appendix of language.md: the places where a contextual token class decides, one paragraph each, for the new forms too: a caption against a quoted key, fields on a line against an expression, a dotted key against a field read, a case on one line against a value.

Acceptance criteria:

- The tool reports no source with more than one parse.
- CI runs the tool.

#### 37. Port the syntax cases

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `conformance`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources"; "Specify the short forms".

Port `conformance/syntax/*.yaml` of godexer with `tools/port.py`. Drop the cases of `include`, `embed` with fills, `slot`, `trait`, `use` and of the YAML form. Change `formatted` where format.md prints a short form.

Acceptance criteria:

- A table in the pull request lists every dropped case with its reason.
- All files validate against the case schema.

#### 38. Port the check cases, part 1

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `conformance`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources".

Port `conformance/check/accepted.yaml`, `errors.yaml` and `templates.yaml` of godexer. Drop the cases of dropped constructs. Keep code and position as they are, unless a rule of Runcil changes them; list those cases in the pull request.

Acceptance criteria:

- All files validate against the case schema.
- No case uses an operation without a contract.

#### 39. Port the evaluate cases and contracts/functions.yaml

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `conformance`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources".

Port `conformance/evaluate/*.yaml` and `contracts/functions.yaml`. Add the functions `base64.encode`, `base64.decode`, `hex.encode`, `hex.decode`, `sha256` and `concat` to the contract and to values.md, with their exact results: base64 is the standard alphabet with padding; `base64.decode` and `hex.decode` give `bytes` and fail with `RCL4006` for text that does not fit; `hex.encode` writes lower case; `sha256` takes `bytes` or a `string` as UTF-8 and gives 64 hexadecimal digits; `concat` takes two or more lists of one element type.

Acceptance criteria:

- Each new function has at least four evaluate cases, with an error case where it has one.

#### 40. Values, part 2: float, duration, datetime, bytes, maps, any

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Values, part 1: the value type, strings, lists, records".

Complete the module `value` for the remaining kinds of design/architecture.md, section 5.2. Maps are arrays of key and value, sorted by key in the order of code points. A `datetime` keeps seconds in the payload and nanoseconds in the tag word. Add the text forms and the parsing of values.md, sections 3 to 10, and the typed notation for all kinds.

Acceptance criteria:

- Unit tests cover the tables of values.md, sections 3 to 10.
- The shortest text form of a float round-trips for one million random values.

#### 41. Standard functions: text and regular expressions

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Values, part 2: float, duration, datetime, bytes, maps, any".

Implement the functions of the groups "Strings" and "Regular expressions" of `functions.yaml` by values.md, sections 2 and 14. For regular expressions: validate the pattern against the subset of values.md with a parser of our own, then compile it with the crate `regex-lite`. Do not use the crate `regex`: it adds more than a megabyte to a program (design/runtime.md, section 10).

Acceptance criteria:

- The evaluate cases `text.yaml` and `regex.yaml` pass.
- A pattern outside the subset is rejected with `RCL4011`, also when `regex-lite` would accept it.

#### 42. Standard functions: collections, maps, order, numbers, versions, quoting, encoding

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Values, part 2: float, duration, datetime, bytes, maps, any".

Implement the remaining pure functions of `functions.yaml` except conversion and documents: `len` to `chunk`, `keys` to `emptyMap`, `sort`, `sortBy`, `min` to `round`, `version.*`, `quote.*`, `escape.*`, `default`, `expose`, and the new `base64.*`, `hex.*`, `sha256` and `concat`. `sha256` uses the crate `sha2`.

Acceptance criteria:

- The evaluate cases `collections.yaml` and `operators.yaml` pass, and the cases of the new functions.

#### 43. Standard functions: conversion, JSON and YAML

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Values, part 2: float, duration, datetime, bytes, maps, any".

Implement `parse`, `convert`, `bind`, `json`, `yaml`, `json.decode` and `yaml.decode` by values.md, sections 10 to 13. JSON: a parser of our own that rejects duplicate keys and keeps integers exact. YAML: the crate `saphyr-parser` for events, and our own construction of values with the limits of values.md, section 18. Decoding against a type gives `RCL6103` with the path of the data.

Acceptance criteria:

- The evaluate cases `documents.yaml` pass.
- A program that calls no YAML function has no symbol of the YAML parser.

#### 44. Templates at run time

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Standard functions: text and regular expressions".

Implement the module `text`: the insertion of fragments with indentation and separators, sections, and the margin and chomping rules of block literals that are not done by the lexer, as language.md defines them.

Acceptance criteria:

- Unit tests cover fragments, indentation, separators and empty collections with the examples of language.md. The evaluate cases `templates.yaml` are run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).

#### 45. Split the value library into the crate rcl-value

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Standard functions: text and regular expressions"; "Standard functions: collections, maps, order, numbers, versions, quoting, encoding"; "Standard functions: conversion, JSON and YAML"; "Templates at run time".

Move the modules `value`, `ops`, `func` and `text` out of `rcl-rt` into a new crate of the workspace, `rcl-value`. `rcl-rt` depends on it. `rcl-value` depends on nothing else of the workspace and uses no process, no file, no socket and no clock.

`runcil` links this crate, and only this crate, to fold constant expressions in the checker (design/architecture.md, section 3.5). Its functions are therefore the ones that a built program runs, from the same revision.

Acceptance criteria:

- `cargo tree -p rcl-value` lists no other crate of the workspace. A test fails if the crate names `std::process`, `std::fs`, `std::net` or `std::time::SystemTime`.
- The packs are built from the same sources as before: the size of `rt.bc` changes by less than one percent.
- One tag of the repository is the revision of the packs and of `rcl-value`.

#### 46. C interface: every operator, function, collection and template service

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`, `abi`.

Depends on: "Standard functions: text and regular expressions"; "Standard functions: collections, maps, order, numbers, versions, quoting, encoding"; "Standard functions: conversion, JSON and YAML"; "Templates at run time".

Export the rest of the value library. One function for each operator and operand type. One symbol `rcl_fn_<name>` for each standard function, all with the signature `i32 (ptr ctx, i32 pos, ptr types, ptr args, i64 count, ptr out)`. Constructors for maps and records, field and index reads, the presence tests, `rcl_collect` and `rcl_match`, which call functions of the module for each element or case, and the template services.

The interface number stays 1 until the first release.

Acceptance criteria:

- `docs/abi.md` is complete for expressions.
- The pack test calls each new function once.

#### 47. Lexer and parser, part 2: the whole expression and declaration grammar

Repository: `rnclang/runcil`. Labels: `milestone-2`, `syntax`.

Depends on: "Conformance harness: the stages syntax, check and evaluate"; "Port language.md: strings, block literals, conversion, templates, resources".

Add block literals with margins and chomping, `$[…]`, types with arguments and `?`, `type` declarations with `embed`, `params` blocks, `primary`, lists and blocks of fields, typed construction, `collect`, `match` as a value, pipelines, calls with type arguments and named arguments, `template` with sections and `test`, `resources`, and `import`.

Acceptance criteria:

- The ported syntax cases for these constructs pass.
- The fuzz target of the lexer and one for the parser run ten minutes without a panic.

#### 48. Parser: the short forms

Repository: `rnclang/runcil`. Labels: `milestone-2`, `syntax`, `sugar`.

Depends on: "Lexer and parser, part 2: the whole expression and declaration grammar"; "Specify the short forms".

Add the forms S2 for blocks of fields, S3, S8 and S10 of design/sugar.md, and the `defaults` block. Each short form has a node or a flag of its own, so that the formatter can print what the author wrote. One level of fields on a line; a second level is an error with a hint to use a dotted key.

Acceptance criteria:

- The syntax cases of the short forms pass.

#### 49. Formatter, part 2: the whole grammar and format.md

Repository: `rnclang/runcil`. Labels: `milestone-2`, `fmt`.

Depends on: "Parser: the short forms"; "Write format.md: the canonical text"; "Port the syntax cases".

Extend the formatter to every construct and to every rule of format.md, with the choices between short and canonical forms. Add a fuzz test: for a random accepted source, the formatted text parses to a tree that equals the tree of the source apart from the short-form flags, and formatting twice gives the same text.

Acceptance criteria:

- All `formatted` cases pass.
- The fuzz test runs ten minutes without a finding.

#### 50. Checker, part 2: types, assignability, expected and common types

Repository: `rnclang/runcil`. Labels: `milestone-2`, `check`.

Depends on: "Lexer and parser, part 2: the whole expression and declaration grammar"; "Port the check cases, part 1".

Implement gdx.md, sections 4.1 to 4.11, as ported: composite and record types, embedding, generic types, `partial`, constraints, assignability, expected types and common types with the rule for integer literals, and the diagnostics of these sections.

Acceptance criteria:

- The check cases of these sections pass, or are on the list of expected failures with the issue that will remove them.

#### 51. Checker, part 3: presence, nullability and narrowing

Repository: `rnclang/runcil`. Labels: `milestone-2`, `check`.

Depends on: "Checker, part 2: types, assignability, expected and common types".

Implement language.md, sections on presence and on flow-sensitive checking: the presence of every expression, the places that accept a possibly missing or a nullable value, the tests and where their result holds, and the codes 2303 and 2304.

Acceptance criteria:

- The check cases of these sections pass.

#### 52. Checker, part 4: calls, overloads, pipelines, constants

Repository: `rnclang/runcil`. Labels: `milestone-2`, `check`.

Depends on: "Checker, part 3: presence, nullability and narrowing"; "Port the evaluate cases and contracts/functions.yaml"; "Split the value library into the crate rcl-value".

Implement the nine steps of a call, overloads, pipelines, `match` and `collect` as values, typed construction with `forward`, and constant expressions. Add the crate `rcl-fold` (design/architecture.md, section 3.5). It evaluates a constant expression, as language.md defines one, with the functions of the crate `rcl-value` of the runtime repository, at the tag of the packs. The checker reports an evaluation error of a constant with its own code. It writes the value of every other constant into the plan as a literal, so that a program never evaluates the expression again. A switch for tests, the variable `RUNCIL_FOLD=off`, keeps the reports and leaves the expressions in the plan. `rcl-fold` handles constants and nothing else: `runcil` has no evaluator for other expressions.

Acceptance criteria:

- The check cases of these sections pass.
- A fuzz test generates well-typed constant expressions and asserts that `rcl-fold` never meets a value whose kind differs from the checked type.
- The plan of `values:` with `a: 1 + 2` holds the literal 3, and with `RUNCIL_FOLD=off` it holds the addition.

#### 53. Checker, part 5: templates, tests, resources; `runcil test`

Repository: `rnclang/runcil`. Labels: `milestone-2`, `check`.

Depends on: "Checker, part 4: calls, overloads, pipelines, constants".

Implement templates with parameters, values, sections, the three kinds of body and external files, the rules for names inside a template, `render`, template tests, and `resources`. Add the project loader for files that a template or a resource names, with the path rules of language.md. The plan names a resource by its path, its size and its SHA-256 digest and holds no bytes. `rcl-plan` gets a resource store, a map from a digest to bytes that the loader fills; `rcl-llvm` takes the bytes from it. The command `runcil test` needs generated code for templates; the issue "`runcil test`: build and run the template tests" adds it.

Acceptance criteria:

- The check cases `templates.yaml` pass.
- The tests of a module are checked and not run: a test with a wrong type of `expect` is an error of the check.

#### 54. rcl-eval, part 2: every expression

Repository: `rnclang/runcil`. Labels: `milestone-2`, `run`, `obsolete`.

Depends on: nothing.

Obsolete. `runcil` has no evaluator for the expressions of a plan. Expressions are executed by generated code only; the issue "rcl-llvm, part 2: every expression; evaluate cases in built form" covers them. The plan types and `spec/plan.md` are extended by the checker issues that produce each node (constraint B3 of design/backends.md).

Acceptance criteria:

- None. Close this issue.

#### 55. rcl-llvm, part 2: every expression; evaluate cases in built form

Repository: `rnclang/runcil`. Labels: `milestone-2`, `build`.

Depends on: "Checker, part 5: templates, tests, resources; `runcil test`"; "C interface: every operator, function, collection and template service".

Extend the generator to every expression node. Loops stay in the runtime: `collect`, sections and `match` values call `rcl_collect`, `rcl_match` and the template services with functions of the module.

Extend the harness: for the stage `evaluate`, compile all cases of a file into one program, one scenario function for each case, and run the program once for each case with the case index and the arguments in the typed notation on standard input. Run the evaluate cases a second time with `RUNCIL_FOLD=off`: the outputs must equal those with folding (design/architecture.md, section 3.5). Extend the plan types and `spec/plan.md` where a node is still missing (constraint B3).

Acceptance criteria:

- All evaluate cases pass in built form, on `linux/amd64` in CI.
- One case file costs one link.
- The evaluate cases give the same outputs with folding turned off.
- A nightly job compiles 1,000 random well-typed expressions into one program and compares the kind of each result with its checked type.

#### 56. `runcil test`: build and run the template tests

Repository: `rnclang/runcil`. Labels: `milestone-2`, `tool`.

Depends on: "rcl-llvm, part 2: every expression; evaluate cases in built form".

Implement `runcil test` by tool.md and design/architecture.md, section 10.1. For the given files, `rcl-llvm` writes one test program: one function for each `test`, which renders the template with the input, compares the result with the expected value by the rule of `==`, and reports the file, the position and the name of a test that failed. `runcil` builds the program through the build cache and executes it. The exit status is 0 if all tests passed, 1 if one failed, 2 for an invalid command line, and 3 if a file has errors. The tests of imported modules are not run.

Acceptance criteria:

- `runcil test` ends with 1 for a test whose result differs, and names the file, the position and the test.
- A test whose template cannot be evaluated counts as failed.
- A second `runcil test` of unchanged files links nothing.

### Milestone 3: execution

The rules around a step, and modules. From here on the run cases are the measure. They are run as built programs, through the world protocol.

#### 57. Port execution.md and the language text on steps and control

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources".

Port execution.md, and gdx.md, sections 14 to 16, 21 and 27, into `spec/execution.md` and language.md. Change: a group accepts `policy` with `timeout` and `allowFail`, with the meaning that they have for a module invocation; another policy on a group is `RCL2105` at its name (finding C13). Keep one table of the policies, in execution.md (finding C16). The common result fields are a closed set (finding X5).

Acceptance criteria:

- A run case shows a group with `allowFail` whose failure lets the run go on, and one with `timeout`.
- language.md has no second table of policy defaults.

#### 58. operations.md: sleep, fail, sh, probe, creates and removes

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Contracts and operations of slice 1: message and exec".

Port operations.md of godexer, sections 3.6, 3.7, 5, 6 and 7, and gdx.md, section 12.11, on scripts. The variables of a script are `rcl_1`, `rcl_2`.

Add `probe` (design/sugar.md, section 4): it has the arguments of `exec` without `okCodes` and `readOnly`; it is performed as an `exec` with `readOnly: true` that accepts every exit code; its result has the fields of `exec` and `ok`, a `bool` that is true for the exit code 0. A dry run performs it. Add the contract key that marks an operation as another form of `exec`.

Acceptance criteria:

- Contracts of `sleep`, `fail`, `sh` and `probe` are in `core.yaml`.
- Run cases for `probe`: exit code 0, another code, a program that is not found.

#### 59. Port the language text on modules; one import statement

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources".

Port gdx.md, sections 13 and 18. Changes: `import` is the only statement that brings names in; a path that starts with `./` or `../` names a module file, every other path names a package; the direct form is the only form of a module invocation; `include`, `slot`, `fill`, `trait` and `use` are reserved words without a meaning. `embed` keeps its meaning in a `type` declaration and in a `params` block: record embedding stays. At the start of a statement `embed` is reserved, because scenario embedding is not part of Runcil. Remove the rule that a file name selects a YAML form.

Acceptance criteria:

- The reserved words are in the token classes of the grammar.
- A syntax case shows that `include x:` is an error with the code for a reserved name.
- A syntax case shows the same error for `embed "./x.rcl":` as a statement, and another one accepts `embed` in a `type` declaration and in a `params` block.

#### 60. Port events.md; add the event output

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Port values.md, diagnostics.yaml and the conformance README".

Port events.md. Add the event `output`: it has the common fields, `stream` with `stdout` or `stderr`, and `text`. A piece does not split a character. No such event is reported for a result field that is sensitive. A tool reports these events only when it is asked to (finding C4).

Acceptance criteria:

- The example of the document has an `output` event.
- README.md no longer says that the format is not fixed.

#### 61. Specify the world protocol for built programs

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`, `conformance`.

Depends on: "Port events.md; add the event output".

Extend `conformance/README.md` with the protocol of design/backends.md, section 4.1: the variable `RUNCIL_WORLD=fd:R,W`, one JSON object on each line, the messages `open`, `call`, `close`, `sleep` and `secret` with their answers, the clock of a case, and cancellation at a time of the case. Say how a harness passes the case index and the arguments, and how it reads events, output and status.

Acceptance criteria:

- The document has one complete exchange for a run case with two calls and a wait.
- It names no implementation language.

#### 62. Port the run and check cases of execution, processes and modules

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`, `conformance`.

Depends on: "Port execution.md and the language text on steps and control"; "operations.md: sleep, fail, sh, probe, creates and removes"; "Port the language text on modules; one import statement".

Port `conformance/run/execution.yaml`, `processes.yaml`, `modules.yaml`, `handlers.yaml`, `recovery.yaml`, `skip.yaml` and `conformance/check/execution.yaml`, `processes.yaml`, `modules.yaml`, `handlers.yaml`. Rewrite cases that use `include` to the direct form. Drop the recovery cases that need a session type other than `local`; the session milestone ports them.

Acceptance criteria:

- All files validate against the case schema.
- The pull request lists every case that was changed by hand, with the reason.

#### 63. Write runtime-contract.md, first version

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Port execution.md and the language text on steps and control"; "operations.md: sleep, fail, sh, probe, creates and removes".

Write `spec/runtime-contract.md` by design/backends.md, section 4: the table of services with the document that defines each, the levels 1 to 3 with the optional parts, and the closed list of capabilities (finding X4). Move every fact about an operation that an engine needs into the contract files, as new keys: `changed` after a success (`false`, `null` or `computed`), `repeatable`, and `form` for an operation that is another form of `exec` (constraint B5).

Acceptance criteria:

- For each operation of `core.yaml`, the contract answers: what does a dry run do, what is `changed` after a success, is it safe to perform again.
- The document names no symbol of an implementation (constraint B10).

#### 64. Engine, part 2: policies, tries, deadline, conditions, output

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `engine`.

Depends on: "Engine, part 1: a sequence of steps".

Implement execution.md, section 3: the evaluation of policies, tries with `attempts`, `delay`, `backoff` and `maxDelay`, the categories of `retryOn`, `recovery`, `failedWhen`, `changedWhen`, `allowFail`, and the deadline of `timeout`. The clock is the one that the engine was given, so a test does not wait.

Acceptance criteria:

- The run cases of policies pass with a scripted clock.
- The waits between tries equal the table of execution.md, section 3.2.

#### 65. Engine, part 3: hooks, groups, selection, handlers, modules

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `engine`.

Depends on: "Engine, part 2: policies, tries, deadline, conditions, output".

Implement `on failure` and `always`, groups with values, outputs and the policies `timeout` and `allowFail`, `match` steps, handlers with notification, deduplication and the order of execution.md, and module invocations: a frame of its own, defaults, the output, the result of language.md.

Acceptance criteria:

- The run cases `handlers.yaml`, `modules.yaml` and `skip.yaml` pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).

#### 66. Engine, part 4: repetition, concurrency, failure limits

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `engine`.

Depends on: "Engine, part 3: hooks, groups, selection, handlers, modules".

Implement execution.md, sections 5 and 6.1, with threads as design/runtime.md, section 7, describes: worker threads up to `concurrency`, iterations that start in the order of the collection, `maxFailures`, the aggregate result with `items` and `iterations`, batches of a group between value blocks. Events pass through one lock and keep the order of each frame.

Acceptance criteria:

- The run cases with `interleaved` pass.
- A test runs 200 iterations with `concurrency: 16` under the thread sanitizer of the nightly toolchain, in a CI job that may fail without blocking.

#### 67. Engine, part 5: cancellation and signals

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `engine`.

Depends on: "Engine, part 4: repetition, concurrency, failure limits".

Implement execution.md, section 8, and the signals of tool.md: a cancellation flag that every wait and every blocking call observes, the ending of running processes with `SIGTERM`, five seconds, then `SIGKILL` to the process group, hooks that still run within the cleanup limit of 30 seconds, a second signal that ends the cleanup, and `SIGHUP`.

Acceptance criteria:

- The run cases with `cancelAt` pass.
- A test sends `SIGINT` to a program that runs `sleep 60` in a child and finds no process left after one second.

#### 68. Processes complete: environment, working directory, input, creates and removes

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `host`.

Depends on: "The machine interface, `local`, and the operations message and exec".

Complete `exec` on `local`: `env` with the rules for names, `workdir`, `stdin` from a string or from bytes with a writer thread, `creates` and `removes` with the check by `stat`, and the `output` events when the sink asks for them.

Acceptance criteria:

- The run cases `processes.yaml` pass.
- A process that does not read its input does not block the engine.

#### 69. The JSON event sink

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `events`.

Depends on: "Events and the text sink"; "Engine, part 3: hooks, groups, selection, handlers, modules".

Implement the second sink of the module `event`: the stream of events.md, one JSON object on each line, with redaction by the marks of the step tables. The option `--events json` of the module `cli` selects it; `--verbose` asks the text sink for process output.

Acceptance criteria:

- A golden test compares the stream of a run with a group, a repeated step, a retry and a failure, with a fixed clock.

#### 70. The scripted host and the world protocol

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `conformance`.

Depends on: "Engine, part 5: cancellation and signals"; "Specify the world protocol for built programs".

Implement the module `world`, behind the cargo feature `world`: a machine provider that speaks the protocol of `conformance/README.md` over the file descriptors that `RUNCIL_WORLD` names, a clock that the harness moves, and secrets from the harness. `xtask pack --variant test` builds a pack with the feature. A pack without it has no code of this module.

Acceptance criteria:

- A test program built with the test pack passes five run cases that a Rust test drives over pipes.
- The symbols of the module are absent from the normal pack.

#### 71. Packs: the runtime also as native objects

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `build`.

Depends on: "Packs: bitcode and native parts for the four targets".

Extend `xtask pack`: put the static library that the build of `rcl-rt-pack` writes into the pack as `rt.a`. It holds the same runtime as `rt.bc`, as native objects, with one section for each function and each data item. `pack.json` gets two lists of arguments for the linker: `link.merged`, which names `rt.bc`, and `link.objects`, which names `rt.a` (design/architecture.md, section 4.3).

In a measurement with a small runtime, a link against native objects took 0.01 seconds of processor time, and a link that merges bitcode one to three seconds, for programs of the same size. `runcil run` builds a program on every change of a scenario, so the time of a link matters.

Acceptance criteria:

- The two-step sample links and runs in both modes, for every target that the runner can run.
- The symbol test for an unused operation passes in both modes.
- CI reports the size of `rt.a` and of the pack archive.

#### 72. Parser and checker: steps, results, policies, hooks, groups, repetition, selection, handlers

Repository: `rnclang/runcil`. Labels: `milestone-3`, `check`.

Depends on: "Checker, part 5: templates, tests, resources; `runcil test`"; "Port the run and check cases of execution, processes and modules".

Parse and check: `each` with one or two names, `concurrency`, `maxFailures`, `policy`, `notify`, `sensitive`, `on failure`, `always`, `group` with its parts and its policies, `match` steps, `handler`. Implement what the checker knows about results (language.md and execution.md, section 9), the rule for steps of one batch, and the diagnostics of execution.md, section 10. Turn `sh` and `probe` into `exec` by the contract key `form`. Extend the plan and `spec/plan.md`.

Acceptance criteria:

- The check cases `execution.yaml`, `processes.yaml` and `handlers.yaml` pass.

#### 73. Checker: modules, imports, forwarding, the project loader

Repository: `rnclang/runcil`. Labels: `milestone-3`, `check`.

Depends on: "Parser and checker: steps, results, policies, hooks, groups, repetition, selection, handlers".

Implement `rcl-project`: the project root, path rules, symbolic links, size limits. Implement imports with the default alias (S8), cycles, what a module exports, the generated types `Args`, `Params` and `Output`, direct invocation, `forward` with `only` and `except`, binding precedence, and the result of an invocation.

Acceptance criteria:

- The check cases `modules.yaml` pass.
- A path that leaves the project root is `RCL2106`.

#### 74. Checker: defaults, one item for a list, output fields through the result

Repository: `rnclang/runcil`. Labels: `milestone-3`, `check`, `sugar`.

Depends on: "Checker: modules, imports, forwarding, the project loader"; "Specify the short forms".

Implement S6, S7 and S9 of design/sugar.md. `defaults` copies its entries into each matching invocation of its scope that does not give them; the expression is checked at the `defaults` block. An argument whose contract has `single: true` accepts one element. A field read on a result that names no result field is rewritten to a read of the output. The plan holds the canonical form only (constraint B6).

Acceptance criteria:

- The check cases of S6, S7 and S9 pass.
- The plans of a short source and of its canonical source are equal apart from positions.

#### 75. rcl-interp and rcl-llvm, part 3: every kind of step, and modules

Repository: `rnclang/runcil`. Labels: `milestone-3`, `run`, `build`.

Depends on: "Checker: defaults, one item for a list, output fields through the result"; "Engine, part 5: cancellation and signals"; "Processes complete: environment, working directory, input, creates and removes".

Extend the LLVM backend to the whole plan: policies, hooks, groups, repeated steps, `match` steps, handlers, module invocations. It writes each sequence as a table and each module once. Export the needed table types from the runtime in the same change of `docs/abi.md`.

The crate `rcl-interp` of the first design does not exist. `runcil run` executes a built program, so this backend is the only reader of the plan that runs a scenario.

Acceptance criteria:

- `examples/` gets a scenario with a module, a repeated group and a handler. CI runs it with `runcil run` and compares its event stream and its output with golden files, apart from times.

#### 76. Conformance harness: the run stage, in the process and with built programs

Repository: `rnclang/runcil`. Labels: `milestone-3`, `conformance`.

Depends on: "rcl-interp and rcl-llvm, part 3: every kind of step, and modules"; "The scripted host and the world protocol"; "The JSON event sink".

Extend `rcl-conformance` to the stage `run`. The harness compiles all cases of a file into one program with the `test` variant of the pack and drives each case through the world protocol (constraint B9). It compares `calls` with the events of the run, and `status`, `output` and `error`.

A case is not run in the process of the harness. `runcil` does not load the runtime, and a case is run as a user runs a scenario: as a built program.

Acceptance criteria:

- All ported run cases pass on `linux/amd64`, on every pull request.
- One case file costs one link.
- The job reports its elapsed time. Above ten minutes, the case files are built in parallel.

#### 77. `--events json`, `--verbose` and progress on a terminal

Repository: `rnclang/runcil`. Labels: `milestone-3`, `tool`.

Depends on: "Conformance harness: the run stage, in the process and with built programs".

`runcil run` passes `--events text|json` and `--verbose` on to the program, which has them through the module `cli` of the runtime. Add the size test for the local sample of design/runtime.md, section 10.

Acceptance criteria:

- An integration test compares the JSON stream of `runcil run` for one scenario with a golden file, apart from times.

#### 78. Link modes merged and objects; measure the link of the full runtime

Repository: `rnclang/runcil`. Labels: `milestone-3`, `build`.

Depends on: "Packs: the runtime also as native objects"; "Conformance harness: the run stage, in the process and with built programs".

Add the option `--link merged|objects` to `build`, `run` and `test`, with `merged` as the default, and the variable `RUNCIL_LINK`. The mode is part of the key of the build cache.

Add a CI job on a Linux runner. It builds the three sample programs of design/runtime.md, section 10, in both modes with an empty cache. It writes into the job summary and into `docs/measurements.md`: the elapsed time and the processor time of the link, and the size of each program.

Acceptance criteria:

- The run cases of one case file pass in both modes.
- The numbers are in the pull request, with a note for the owner: which mode is the default is the owner's decision (design/architecture.md, section 3.4). The default stays `merged` in this pull request.

### Milestone 4: the local machine

Files, secrets and the first state operations. The composed operations are written in Runcil and live in the specification repository.

#### 79. operations.md: file, directory, link and the fs operations

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`.

Depends on: "operations.md: sleep, fail, sh, probe, creates and removes".

Port operations.md of godexer, section 4, with the names of design/spec-review.md, section 5.2: `file` (was `writefile`), `fs.read` (was `readfile`), `fs.stat`, `fs.list`, and `mode` (was `permissions`).

Replace one rule of GDX. There, a new file has its final permissions before it has its content. With an owner or a group to set, that mode could let a group read the content that the scenario did not name. In Runcil a new file is created so that only the user of the session can read it; it gets its content, then its owner and its group, then its mode, and only then takes the place of the target. `content` is a `string` or `bytes` in this issue; the type `stream` arrives with the network milestone. Add to `file`: `owner` and `group`, each a name or a number; `state` with `"present"` (the default) and `"absent"`; without `content`, the operation sets owner, group and mode of a file that exists and fails with `RCL5201` otherwise. Add `fs.bytes`: a path and `limit` (default 1048576), output `bytes`, failure `RCL5008` above the limit. Make `directory` a primitive operation with `owner`, `group`, `mode` and `state`; `"absent"` removes an empty directory and fails with `RCL5204` for one that is not empty. Add `link` with `to`: it makes a symbolic link, replaces a link that points elsewhere, and fails with `RCL5203` if the path is something else. State for each what it compares in a dry run.

Acceptance criteria:

- Each operation has its contract in `core.yaml` and a table of results and failures.
- The section on `file` gives the order for a new file: private, content, owner and group, mode, replace.
- Run cases cover every row of those tables.

#### 80. Port secrets.md; add prompt, prompt.secret, random.string and the record run

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`.

Depends on: "Port execution.md and the language text on steps and control".

Port secrets.md and gdx.md, section 24. The environment variable of a secret is `RUNCIL_SECRET_` and the name. Add one source for a program, next to `--secret-env` and `--secret-file`: `--secret-fd name=N` reads the value from the open file descriptor `N` to its end. State that the variables `RUNCIL_SECRET_…` are not passed on to the processes of a scenario. In the part of section 24.4 about files, replace "final permissions from the moment it holds the content" by the rule of operations.md: a new file is readable by the user of the session only, until it has its owner, its group and its mode.

Add to operations.md: `prompt` with the primary argument `text`, `default` and `allowEmpty`, output `string`; `prompt.secret` with `text`, `confirm` and `default`, output sensitive. Both read a line from the terminal of the program; without a terminal they give the default or fail with the new code `RCL5009 NoTerminal`. A dry run performs both. `random.string` with `length` (1 to 4096) and `alphabet` (default: letters and digits), output sensitive; a dry run gives an unknown output.

Add the predeclared record `run` to language.md: `started`, a `datetime`, and `id`, a `string`.

Acceptance criteria:

- Contracts and cases for the three operations.
- A check case shows that the output of `prompt.secret` is rejected in `message`.

#### 81. How a module is an operation; the layout of std/

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`, `std`.

Depends on: "Port the language text on modules; one import statement"; "Write runtime-contract.md, first version".

Add to language.md the rules of design/extensions.md, section 3.1: a manifest maps an operation name to a module; the parameters, the primary parameter and the output of the module are the contract; the operation is one step in the events; a failure inside is reported at the invocation with the inner position as a detail; its calls of `host` are not listed in `calls` of a run case.

Define the layout `std/prelude/` for the composed operations of the prelude, with one manifest, and `std/<name>/` for each standard package.

Acceptance criteria:

- `std/prelude/package.yaml` exists and validates against a schema that this issue adds.

#### 82. operations.md: facts, package, service, user

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`, `std`.

Depends on: "operations.md: file, directory, link and the fs operations"; "How a module is an operation; the layout of std/".

Port operations.md of godexer, sections 8 and 9, and write the modules in `std/prelude/`.

Changes: `facts` also gives `os.family` (by the table of section 9.2), `os.major` (an `int`, or missing) and `arch` (`amd64` for `x86_64`, `arm64` for `aarch64`, otherwise the machine type). `package` gets `version` (allowed with exactly one name; passed as `name=version` to `apt` and as `name-version` to the others) and the state `"latest"`. `service` keeps the states `started` and `stopped`; `service.restart` and `service.reload` are operations of their own with the calls that the old states had. New: `facts.user` (calls `id -u`, `id -un` and reads `HOME` with `sh`); `user` with `uid`, `group`, `groups` (marked `single`), `append`, `shell`, `home`, `system`, `state` (probe `getent passwd`, then `useradd`, `usermod` or `userdel`); `user.group` with `gid`, `system`, `state` (probe `getent group`, then `groupadd` or `groupdel`).

For each operation, list its calls of `host` in order, as the existing sections do.

Acceptance criteria:

- The run cases `state.yaml` and `facts.yaml` are ported and extended: each new argument and each new operation has cases for 'nothing to do', 'changes' and one failure.
- Each module in `std/prelude/` is at most 120 lines.

#### 83. operations.md: file.line and file.block

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`, `std`.

Depends on: "operations.md: facts, package, service, user".

Define and write as modules in `std/prelude/`:

`file.line path`: `line` (required), `match` (a pattern), `state`, `create` (default false), and `owner`, `group` and `mode`, which are passed on to `file`. Present without `match`: if no line equals `line`, append it. Present with `match`: replace the last line that matches; if none matches, append. Absent: remove every line that equals `line`, or that matches. The file must exist (`RCL5201`), unless `create` is true: then a file that does not exist counts as empty, and the present state creates it. A final line feed is kept or added.

`file.block path`: `content` (required), `marker` (default `# {mark} MANAGED BLOCK`, where `{mark}` becomes `BEGIN` and `END`), `state`, and `create`, `owner`, `group` and `mode` as for `file.line`. It replaces the lines between the two markers, or appends markers and content.

Both read with `fs.read`, compute the new text with pure functions, and write with `file`, so a dry run shows a diff.

Acceptance criteria:

- Run cases: the line is there, is not there, replaces a match; the block is new, is changed, is equal; a file that does not exist, without `create` (a failure) and with it (the file is made with the given owner, group and mode).

#### 84. local: stat, list, read, write, remove, link, owners and groups

Repository: `rnclang/runtime`. Labels: `milestone-4`, `runtime`, `host`.

Depends on: "The machine interface, `local`, and the operations message and exec".

Implement the file calls of the machine interface for `local` by design/runtime.md, section 6: describing a path without following a link, listing in the order of names, reading through a reader, and writing by its steps: compare; a new file with the mode `0o600`; content; flush; owner and group; the final mode; rename. Before it has its final owner, group and mode, the new file is readable by the user of the session only. Resolve an owner or group name through the files of the system, then through `getent`.

Acceptance criteria:

- Tests with a temporary directory cover every rule of operations.md for files: links, a missing directory, wrong kinds, a file that is not text, an owner that cannot be kept.
- After every failure the target is unchanged and no temporary file is left.
- A test writes a file with a group and the mode `0o640` into a directory with the set-group-ID bit and another group. A hook between the steps asserts that the new file has no permission bit for group or others until it has the requested group.

#### 85. Operations: file, fs.read, fs.bytes, fs.stat, fs.list, directory, link

Repository: `rnclang/runtime`. Labels: `milestone-4`, `runtime`.

Depends on: "local: stat, list, read, write, remove, link, owners and groups"; "operations.md: file, directory, link and the fs operations".

Implement the operations against the machine interface, each with its compare function for a dry run. Generate the constant facts of each operation (sinks, capabilities, `changed`, `repeatable`) from `core.yaml` in a build script; the engine reads these and has no list of operation names (constraint B5).

Acceptance criteria:

- The run cases of these operations pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).
- A search of the engine module finds no operation name in a string.

#### 86. Secrets: wiped memory, sources, redaction marks

Repository: `rnclang/runtime`. Labels: `milestone-4`, `runtime`, `secrets`.

Depends on: "Engine, part 3: hooks, groups, selection, handlers, modules"; "Port secrets.md; add prompt, prompt.secret, random.string and the record run".

Implement design/runtime.md, section 8, and secrets.md, section 8, for a program: the flag that makes allocations wiped on free while a sensitive expression is evaluated; the sources `--secret-env`, `--secret-file`, `--secret-fd`, the variable `RUNCIL_SECRET_name` and the prompt; removing the variables `RUNCIL_SECRET_…` from the environment that processes inherit; turning off core dumps when the first secret is loaded; redaction in both sinks by the marks of the tables.

Acceptance criteria:

- A test runs a scenario with a secret in `env` and in `stdin` and finds the secret in no argument of any process and in no event.
- All secrets that cannot be obtained are reported together, and the program ends with 2.
- A secret that is given with `--secret-fd` reaches the program. A process of the scenario sees no variable whose name starts with `RUNCIL_SECRET_`.

#### 87. Operations: prompt, prompt.secret, random.string; the record run

Repository: `rnclang/runtime`. Labels: `milestone-4`, `runtime`.

Depends on: "Secrets: wiped memory, sources, redaction marks".

Implement the three operations. Reading from the terminal opens `/dev/tty`; a secret is read without echo. `random.string` reads the random source of the system. The engine provides `run.started` and `run.id`; the id is the start time in UTC as `YYYYMMDDTHHMMSSZ`, a hyphen, and eight hexadecimal digits.

Acceptance criteria:

- Tests drive the prompts through a pseudo terminal.
- Without a terminal and without a default, `prompt` fails with `RCL5009`.

#### 88. Checker: secrets, levels, sinks, expose, sensitive

Repository: `rnclang/runcil`. Labels: `milestone-4`, `check`.

Depends on: "Checker: defaults, one item for a list, output fields through the result"; "Port secrets.md; add prompt, prompt.secret, random.string and the record run".

Implement secrets.md, sections 1 to 6 and 9: `secret` declarations, the three levels of every expression, the levels of result fields, the class of every sink from the contracts, `expose`, the property `sensitive`, secrets of a module through `using`, and the positions of `RCL2401`. Write the marks into the plan: which arguments and result fields are redacted, which expressions are not public.

Acceptance criteria:

- The check cases of secrets pass.
- The plan holds no value of a secret.

#### 89. Operations that are modules: std/prelude compiled into runcil

Repository: `rnclang/runcil`. Labels: `milestone-4`, `check`, `std`.

Depends on: "Checker: secrets, levels, sinks, expose, sensitive"; "How a module is an operation; the layout of std/"; "operations.md: facts, package, service, user".

Read `std/prelude/package.yaml` and its modules from the specification submodule at build time and compile them into the binary. The checker binds an invocation of such an operation against the parameters of its module. The engine gets a flag on the invocation that makes it one step in the events. The LLVM backend treats it as a module invocation (constraint B7).

Acceptance criteria:

- The run cases `state.yaml` and `facts.yaml` pass.
- A built program that uses `package` only has no code of the module of `user`.

#### 90. Secrets and the project manifest in `runcil run`

Repository: `rnclang/runcil`. Labels: `milestone-4`, `tool`.

Depends on: "Operations that are modules: std/prelude compiled into runcil"; "Operations: prompt, prompt.secret, random.string; the record run".

Read `runcil.yaml` at the project root: `language`, `secrets` with the sources `env`, `file` and `command`, and `limits`.

A built program reads no manifest. So before `runcil run` executes the program, it turns the source of every secret that no option of the command line gives into an option of the program: `env` into `--secret-env`, `file` into `--secret-file` with the path from the project root, and `command` into `--secret-fd`. For a command, `runcil` runs the program with an empty input, writes its standard output into a pipe, keeps the read end open across the `execve`, and passes its number. A value from a command can have at most 16 KiB; a larger one is an error that names the secret. The order of the sources is that of secrets.md, section 8.

Acceptance criteria:

- Integration tests cover each source and the order between them.
- A value from a command is in no argument and in no environment variable of the program.
- A key that the manifest does not know is an error of the command line.

### Milestone 5: dry runs

Check mode and diffs.

#### 91. Port dry-run.md and its cases

Repository: `rnclang/rnclang`. Labels: `milestone-5`, `spec`.

Depends on: "operations.md: file.line and file.block"; "Port secrets.md; add prompt, prompt.secret, random.string and the record run".

Port dry-run.md and `conformance/run/dry-run.yaml`. Remove the stale points of section 11 (findings C5 and C6). Add rows for the new operations: `probe`, `prompt` and `prompt.secret` are performed; `random.string` is left out; `file`, `directory` and `link` compare; `file.line` and `file.block` follow from their steps. Port the options `--dry-run` and `--exit-code` and the report into tool.md.

Acceptance criteria:

- Each operation of the prelude has a row in the table of section 2.
- New cases: a `file.line` that would change a file shows a diff; a `prompt` answers in a dry run.

#### 92. The dry-run mode: unknown values, states of a step, handlers

Repository: `rnclang/runtime`. Labels: `milestone-5`, `runtime`, `engine`.

Depends on: "Operations: file, fs.read, fs.bytes, fs.stat, fs.list, directory, link"; "Engine, part 5: cancellation and signals".

Implement the mode "dry run" behind the mode interface of design/runtime.md, section 3.2, without a new branch in the execution path: perform, compare or leave out by the capabilities of the contract; the result of a left-out operation; the five states of a step; steps that follow left-out work; the prediction of handlers; sessions that are not opened for left-out operations. Expression functions return the status 2 for unknown, and the engine applies the table of dry-run.md, section 3.3.

Acceptance criteria:

- The dry-run cases pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).
- The execution function of the engine has no test for the mode outside the calls of the mode interface.

#### 93. The report of a dry run, with diffs

Repository: `rnclang/runtime`. Labels: `milestone-5`, `runtime`, `events`.

Depends on: "The dry-run mode: unknown values, states of a step, handlers".

Add to the events the fields `state`, `diff` and `failure` of dry-run.md, section 9. Add the report for a person to the text sink: every planned or unknown step with its position, operation, description and `changed`; the diff of each file in the unified format, never for content that is not public; handlers that would run and that may run; a last line with counts. Implement `--exit-code` with the status 4.

Acceptance criteria:

- A golden test compares the report for a scenario with a changed file, an unknown guard and a handler.

#### 94. Unknown values in rcl-eval and rcl-llvm; `--dry-run`

Repository: `rnclang/runcil`. Labels: `milestone-5`, `run`, `build`.

Depends on: "The report of a dry run, with diffs"; "Operations that are modules: std/prelude compiled into runcil"; "Port dry-run.md and its cases".

The generated functions return the status of the runtime function that met an unknown value, and the engine applies dry-run.md, section 3.3. Add the tests for every kind of expression. `runcil run --dry-run` and `--exit-code` pass the options on to the program, which has the mode.

`runcil` has no evaluator of its own, so the crate `rcl-eval` of the title does not exist and nothing else changes in `runcil`.

Acceptance criteria:

- The dry-run cases pass.
- `runcil run --dry-run --exit-code` ends with 4 when a file would change and with 0 on a second run after a real run.

### Milestone 6: advice and the first standard packages

The linter, and the packages that the real tasks need most.

#### 95. Advice codes RCL7001 to RCL7014

Repository: `rnclang/rnclang`. Labels: `milestone-6`, `spec`, `lint`.

Depends on: "Port values.md, diagnostics.yaml and the conformance README".

Add the codes of design/architecture.md, section 9, to `diagnostics.yaml`, with name, title and position. Add a stage `lint` to the conformance suite: a case has `source` or `files`, and `advice`, the list of codes and positions that a linter reports, in order. A case can set rules to `off`. State in README.md that a tool need not report advice.

Acceptance criteria:

- Each code has at least one case that reports it and one that does not.

#### 96. rcl-lint: the framework and the rules that need the tree

Repository: `rnclang/runcil`. Labels: `milestone-6`, `lint`.

Depends on: "Formatter, part 2: the whole grammar and format.md"; "Advice codes RCL7001 to RCL7014".

Implement `runcil lint` by design/architecture.md, section 9: advice on standard error, `--deny`, the section `lint` of `runcil.yaml` with `off`, `advice` and `error`, and the comment `# lint: allow CODE` before a step. Implement the rules 7002, 7003, 7004, 7011 and 7013. Rule 7004 has a table from program names and first arguments to the operation that it suggests.

Acceptance criteria:

- The lint cases of these rules pass.
- `runcil lint` on a file that does not pass the check reports the errors and the advice of these rules.

#### 97. rcl-lint: the rules that need the check

Repository: `rnclang/runcil`. Labels: `milestone-6`, `lint`.

Depends on: "rcl-lint: the framework and the rules that need the tree"; "Checker: secrets, levels, sinks, expose, sensitive".

Implement the rules 7001, 7005, 7006, 7007, 7008, 7009, 7010, 7012 and 7014. The checker exposes what they need: uses of every variable and import, the contract of every invocation, constant guards, and the places where a short form applies.

Acceptance criteria:

- The lint cases of these rules pass.

#### 98. std/apt and std/yum: repositories and keys

Repository: `rnclang/rnclang`. Labels: `milestone-6`, `spec`, `std`.

Depends on: "operations.md: file.line and file.block".

Write the standard packages as Runcil modules, each with a section in a new document `spec/std.md` that gives arguments, calls of `host` and results.

`apt.repository url`: `name` (default: derived from the host of the URL), `suite`, `components` (default `["main"]`), `key` (bytes or text of the key), `arch`. It writes the key to `/etc/apt/keyrings/<name>.asc` and a deb822 file `/etc/apt/sources.list.d/<name>.sources`, both with `file`. `apt.key name`: only the key. `yum.repository name`: `baseurl`, `description`, `gpgkey`, `gpgcheck` (default true), `enabled`. It writes `/etc/yum.repos.d/<name>.repo`. `changed` is the aggregate. Neither refreshes the index; `package` with `refresh: true` does.

Acceptance criteria:

- Run cases for both packages: new, equal, changed.
- The modules use `file` only, so a dry run shows diffs.

#### 99. std/systemd and std/openssh: unit files and authorized keys

Repository: `rnclang/rnclang`. Labels: `milestone-6`, `spec`, `std`.

Depends on: "operations.md: file.line and file.block".

`systemd.unit name`: `content` (required), `state` (`present`, `absent`). It writes `/etc/systemd/system/<name>` with mode `0o644` and runs `systemctl daemon-reload` when the file changed. `systemd.reload`: runs `systemctl daemon-reload`.

`openssh.authorizedKey user`: `key` (one public key line), `state`. It finds the home directory with `getent passwd`, makes `.ssh` with mode `0o700` and the owner of the user, and keeps one line in `authorized_keys` with `file.line` and `create: true`, with the user as the owner, the primary group of the user as the group, and the mode `0o600`. A file that does not exist is created with that one line. A file that exists keeps its other lines.

Acceptance criteria:

- Run cases for each operation: nothing to do, changes, and a user that does not exist.
- A run case adds the first key of a user who has no `authorized_keys` file, and one adds a second key and keeps the first.

#### 100. Standard packages: imports that start with std/

Repository: `rnclang/runcil`. Labels: `milestone-6`, `check`, `std`.

Depends on: "Operations that are modules: std/prelude compiled into runcil"; "std/apt and std/yum: repositories and keys"; "std/systemd and std/openssh: unit files and authorized keys".

Resolve an import path that starts with `std/` to a package that is compiled into the binary from `std/<name>/` of the specification submodule. Its operations stand behind the alias. `defaults for apt.repository:` works. Rule 7014 of the linter and the error for an unknown package apply.

Acceptance criteria:

- `examples/` gets a scenario that adds a repository, installs a package and writes a unit; its run cases pass.
- A built program holds only the modules that the scenario uses.

### Milestone 7: other machines

Sessions, the target, inventories, and the first release. The MVP ends with this milestone.

#### 101. sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh

Repository: `rnclang/rnclang`. Labels: `milestone-7`, `spec`.

Depends on: "Port execution.md and the language text on steps and control"; "Specify the short forms".

Port sessions.md, gdx.md, sections 25 and 26, and `contracts/ssh.yaml`. `ssh` is a session type of the prelude.

Add the target by design/spec-review.md, section 5.2, and design/sugar.md, S4 and S5: every execution has a target; the property `on` of a group; a session before the head of a module invocation; a module invocation without one has the target of its caller; the predeclared name `target` of the type `session[host]`; `via` of `sudo` defaults to `target`; a session type whose settings all have defaults stands for a session of the sequence that uses it; a declared name cannot be the name of a session type of the prelude. Handlers and hooks have the target of the scope that declares them.

Port `conformance/check/sessions.yaml`, `run/sessions.yaml` and the recovery cases that were left out. Add cases for each new rule.

Acceptance criteria:

- A run case shows one module that runs on `local`, through `sudo` and through `ssh`, with equal `calls` apart from the machine.
- A check case shows `RCL2006` for a value named `sudo`.

#### 102. inventory.md: types, file, selection, the wrapper

Repository: `rnclang/rnclang`. Labels: `milestone-7`, `spec`.

Depends on: "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh".

Write `spec/inventory.md`. The types `Host` and `Inventory` of design/spec-review.md, section 5.4, go into `core.yaml`. The file is YAML or JSON with `hosts` (a map from name to `address`, `port`, `user`, `groups`, `vars`), `groups` (a map from name to `vars`) and `defaults` (`port`, `user`). Decoding gives the hosts in the order of their names; `vars` of the groups of a host, in the order of the group names, are merged under its own.

`--inventory file` (or `-` for standard input) and `--limit a,b,!c`: a name of a host or of a group selects, `!` excludes, and without a positive entry all hosts are selected.

A parameter of the type `Inventory` is bound to the selection (a second such parameter is the new error `RCL2211 AmbiguousInventory`, at that parameter), in `runcil run` and in a built program. Without such a parameter, `runcil run` runs the wrapper scenario that this document writes out: a group over the hosts with `concurrency` from `--forks` (default 5), `maxFailures` equal to the number of hosts, an `ssh` session from the host record and the options `--user`, `--identity-file`, `--ask-password`, `--verify`, a `sudo` session with `--become`, `--become-user` and `--ask-become-password`, and the entry scenario as a module with the target bound. A parameter of the type `Host` receives the host; a parameter whose name is a key of `vars` receives that value unless an option gives it. The output is a map from host name to output. A built program has no wrapper.

Acceptance criteria:

- The wrapper is given as Runcil source in the document.
- Run cases: three hosts with one unreachable; `--limit` with a group and an exclusion; a parameter from `vars`.

#### 103. host::posix: the scripts and the framing

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `host`.

Depends on: "local: stat, list, read, write, remove, link, owners and groups".

Implement design/runtime.md, section 4.3: the bootstrap, one script for each call of the machine interface, the random mark, the failure records, the search in `PATH`, GNU and BSD `stat`, and writing through a new file: it is created under `umask 077`, gets its content, then its owner and group, then its mode, and then replaces the target with `mv`. No value is part of a command line; `env`, the script and the input travel on standard input. The transport is an interface: start a command, write its input, read its two outputs, end it.

Tests run every script through a local transport with `dash`, `bash` and the shell of BusyBox.

Acceptance criteria:

- The machine tests of the file and process calls pass against the three shells.
- A test asserts that the command line of every call is one fixed text.

#### 104. host::sudo

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `host`.

Depends on: "host::posix: the scripts and the framing".

Implement design/runtime.md, section 4.5: a transport that wraps another transport with `sudo -n`, or `sudo -S` with an empty prompt and the password as the first line of the input, and `-u user`. Test the password once when the session opens. Map a refusal to `RCL5305`. `sudo` over `local` uses a local transport that starts processes.

Acceptance criteria:

- Tests in a container with a real `sudo`: without a password, with a password, a wrong password, a user that may not use `sudo`.

#### 105. host::ssh with russh

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `host`.

Depends on: "host::posix: the scripts and the framing".

Implement design/runtime.md, section 4.4. Use `russh` 0.66 or later with `default-features = false` and the features `ring`, `cipher-aes-ctr`, `kex-ecdh`, `key-ecdsa`, `key-rsa`, `key-encryption` and `hash-sha1`. Run one single-thread `tokio` runtime on a background thread that starts with the first session; a call of the machine interface sends a task and waits.

Settings by `contracts/ssh.yaml`: `identity` with `passphrase`, `agent`, `password`, tried in that order; `verify` and `knownHosts` with our own reader and writer of the OpenSSH format, hashed names and revoked keys included; `hostKey`; `via` through a channel of the other session; `connectTimeout`; `keepAlive` with three unanswered checks; `reconnect`. Map failures to `RCL5301` to `RCL5304` by the kind of the error, not by its text.

Extend `xtask pack`: compile the C and assembly of `ring` for each target with the C compiler of the runner and put the objects into `rt-native.a`.

Acceptance criteria:

- Tests against an OpenSSH server in a container: each login method, an unknown and a changed key of the machine, a jump host, a connection that is cut during a command.
- A program without an `ssh` session has no symbol of `russh`, `tokio` or `ring`.
- The size test: the sample with `ssh` and `sudo` is at most 3.5 MB.

#### 106. Sessions in the engine: targets, opening, sharing, closing, lost connections

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `engine`.

Depends on: "host::sudo"; "host::ssh with russh"; "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh".

Implement sessions.md, sections 2, 3 and 6: settings evaluated when a scope is entered; opening at the first use, shared by waiting operations; closing in reverse order when the scope ends; `concurrentOperations`; a lost connection with `RCL5304` and the outcome unknown; opening again; `recovery`. Each execution has a target; `on`, a session prefix and a module invocation set it.

Acceptance criteria:

- The run cases `sessions.yaml` and the remaining recovery cases pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).

#### 107. The machine test matrix

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `ci`.

Depends on: "Sessions in the engine: targets, opening, sharing, closing, lost connections".

Collect the machine tests into one set that takes a machine as its parameter (design/runtime.md, section 4.6). Run it in CI against `local`, `sudo` over `local`, `ssh` to a container, and `sudo` over `ssh`.

Acceptance criteria:

- One test function for each rule of operations.md about processes and files, run four times.
- A difference between two machines fails CI with the name of the rule.

#### 108. Checker and backends: sessions and targets

Repository: `rnclang/runcil`. Labels: `milestone-7`, `check`, `run`, `build`.

Depends on: "Unknown values in rcl-eval and rcl-llvm; `--dry-run`"; "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh"; "Sessions in the engine: targets, opening, sharing, closing, lost connections".

Parse and check `sessions` blocks, `session` declarations, `using`, `on`, a session before a head, `target`, and session types without a declaration (S4 and S5), with the diagnostics of sessions.md, section 8. The plan gives every execution its target explicitly. The formatter removes the prefix `target.`. Extend the LLVM backend.

Acceptance criteria:

- The check cases `sessions.yaml` pass.
- The run cases of sessions pass.

#### 109. Inventory in `runcil run`: selection, the wrapper, connection options

Repository: `rnclang/runcil`. Labels: `milestone-7`, `tool`.

Depends on: "Checker and backends: sessions and targets"; "inventory.md: types, file, selection, the wrapper".

Implement inventory.md. Decoding and `--limit` live in the module `cli` of the runtime, so a built program with an `Inventory` parameter has them too; this issue adds them there. `runcil run` builds the wrapper as a plan around the entry scenario when `--inventory` is given and the scenario has no such parameter. The program that it builds and executes then holds the wrapper. The connection options of inventory.md are parameters and secrets of the wrapper scenario, so they are options of that program. A run without `--inventory` builds the plain scenario, which is another entry of the build cache.

Acceptance criteria:

- The run cases of inventory.md pass.
- An integration test runs one scenario against two containers with `--become`.

#### 110. Release 0.1: binaries, kits, full archives, signatures

Repository: `rnclang/runcil`. Labels: `milestone-7`, `ci`, `release`.

Depends on: "Inventory in `runcil run`: selection, the wrapper, connection options"; "rcl-lint: the rules that need the check"; "Standard packages: imports that start with std/".

Add the release job. On a tag it builds `runcil` for the four hosts (the Linux binaries statically, with musl), the four kits, the full archive of each host with all four packs in the layout `bin/` and `lib/runcil/`, a file of SHA-256 digests, a signature of that file, and a provenance attestation of the forge. Add `runcil licenses --target os/arch`, which prints the notices from the license files of the pack. Write `docs/install.md`: the full archive is the way to install for everyone who runs or builds scenarios, because `run` builds a program and needs the kit and the pack of the host. The bare binary serves `check`, `fmt` and `lint`, and it fetches the rest on its first `run` or `build`.

Acceptance criteria:

- From a full archive on a machine without Rust and without a network: `runcil run` works, and `runcil build` works for all four targets.
- From the bare binary: `check` and `fmt` work without a network, and the first `run` fetches the kit and the pack of the host and verifies both.
- `toolchain.lock` of the tag matches the attached archives.

#### 111. Check every example of the specification with a released runcil

Repository: `rnclang/rnclang`. Labels: `milestone-7`, `spec`, `ci`.

Depends on: "Release 0.1: binaries, kits, full archives, signatures".

Add a CI job that downloads a pinned release of `runcil`, extracts every fenced `rcl` block of `spec/` and `examples/`, runs `runcil fmt --check` on each, and runs `runcil check` on the blocks that are marked as whole files with the info string `rcl file`. Run the conformance cases of all stages with the same binary and fail for a case that is not on its list of expected failures (finding C1 of design/spec-review.md).

Acceptance criteria:

- A pull request that adds an example with an unknown operation fails CI.
- The pinned version is one line in the workflow file.

### Milestone 8: network operations and streams

After the MVP.

#### 112. Port network.md with the new names

Repository: `rnclang/rnclang`. Labels: `milestone-8`, `spec`.

Depends on: "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh".

Port network.md, `contracts/http.yaml` as `contracts/net.yaml`, and the cases of `http` and of streams. `http.download` and `http.upload` become `net.download` and `net.upload` (finding C9). `read` goes; `fs.bytes` reads a file of a machine. Keep `fs.stream` and the type `stream`.

Acceptance criteria:

- All ported cases validate, and the cases of `read` are rewritten to `fs.bytes`.

#### 113. http and net operations through curl on the machine

Repository: `rnclang/runtime`. Labels: `milestone-8`, `runtime`.

Depends on: "Sessions in the engine: targets, opening, sharing, closing, lost connections"; "Port network.md with the new names".

Implement the requests, `http.check`, `net.download` and `net.upload` by network.md, section 3: a script that the `exec` of the session runs, the configuration of `curl` through a named pipe in a private directory, the framing of status, headers and body, the table from exit codes of `curl` to failures, and the digest tools for `sha256`. The same code serves every machine.

Acceptance criteria:

- The run cases of `http` pass.
- Tests against a local HTTP server on `local` and through `ssh`.
- A test finds no URL, header or password in any process argument.

#### 114. Streams: fs.stream, readers, copies between machines

Repository: `rnclang/runtime`. Labels: `milestone-8`, `runtime`.

Depends on: "http and net operations through curl on the machine".

Implement the stream value, `fs.stream`, the reader call of each machine, and the copy loop with pieces of 64 KiB and a test for cancellation. A stream whose file is on the machine of its reader is handed over as a path.

Acceptance criteria:

- The run cases of streams pass.
- A test copies a file of 1 GiB between two machines with a memory limit of 64 MiB.

#### 115. Checker and backends: the type stream

Repository: `rnclang/runcil`. Labels: `milestone-8`, `check`.

Depends on: "Streams: fs.stream, readers, copies between machines".

Implement the rules of network.md, section 10.3, with `RCL2402`, and the marker `$stream` in events. Extend the LLVM backend.

Acceptance criteria:

- The check cases of streams pass.

### Milestone 9: packages

Packages of other people, pinned by content.

#### 116. project.md: runcil.yaml, runcil.lock and packages

Repository: `rnclang/rnclang`. Labels: `milestone-9`, `spec`.

Depends on: "How a module is an operation; the layout of std/".

Write `spec/project.md` (finding C11) from design/extensions.md, sections 3 and 6: every key of `runcil.yaml` (`language`, `packages`, `allow`, `secrets`, `limits`, `lint`), `package.yaml`, `runcil.lock`, the digest of a package (SHA-256 over the sorted list of relative paths, each with the SHA-256 of its bytes), the directory `.runcil/packages/`, and the rule that a check, a run and a build never fetch a package: they read that directory and the lock file, and nothing else. The rule is about packages. Whether a tool fetches a part of its own toolchain for a build is its own business and is not a matter of this document. Define the error `RCL2102` for a package that is missing or does not have its digest, and the new error `RCL2108 PackageNotAllowed`, at the `import`, for a package with a program or with native code that `allow` does not name.

Acceptance criteria:

- A schema for each of the three files.
- The digest of an example package is given, so that an implementation can test its own.

#### 117. Packages from a directory and from git: `runcil pkg`

Repository: `rnclang/runcil`. Labels: `milestone-9`, `tool`.

Depends on: "project.md: runcil.yaml, runcil.lock and packages"; "Standard packages: imports that start with std/".

Implement `runcil pkg add`, `fetch`, `update` and `verify`. A git source is fetched with the program `git` of the machine at a tag; the commit and the digest go into the lock file. This is the only place where `runcil` needs `git`, and only for these commands.

Acceptance criteria:

- Tests with a local git repository: add, fetch into an empty project, a changed file that `verify` finds.
- `runcil check` with a network that is off works for a fetched project.

#### 118. Operations of packages in the checker and in build

Repository: `rnclang/runcil`. Labels: `milestone-9`, `check`.

Depends on: "Packages from a directory and from git: `runcil pkg`".

Resolve an import of a package through the lock file and `.runcil/packages/`. Check the digest when the package is loaded. Bind its operations as for standard packages. Imports between packages follow their manifests.

Acceptance criteria:

- A project with two packages, one of which imports the other, runs and builds.
- A package with a changed file is `RCL2102` at the `import`.

### Milestone 10: history and resumed runs

A third mode of the engine.

#### 119. Port resume.md and the history of runs

Repository: `rnclang/rnclang`. Labels: `milestone-10`, `spec`.

Depends on: "Port dry-run.md and its cases".

Port resume.md, the sections "History" and "Resume" of command-line.md into tool.md, and `conformance/run/resume.yaml`. The record keeps `run.started` and `run.id`. A record is refused if the program calls `random.string` in a step that the record took and whose output a later step reads; state this in the table of section 2 in the place of the rule about functions that are not deterministic.

Acceptance criteria:

- All resume cases validate.

#### 120. The record of a run and the resumed mode

Repository: `rnclang/runtime`. Labels: `milestone-10`, `runtime`, `engine`.

Depends on: "Port resume.md and the history of runs"; "The dry-run mode: unknown values, states of a step, handlers".

Implement the record of tool.md as a third event sink; the tests of a record before a run (resume.md, section 2), with the check for two programs that continue one record; and the mode "resumed run" behind the mode interface: the place of an execution, taken steps, hooks and groups that start again, handlers, values that are not kept, steps with an unknown outcome.

The program compares a record with the names and the digests of its own source files, which the generated module holds. The options `--history`, `--resume` and `--resume-unknown` belong to the module `cli`, so every program has them.

Acceptance criteria:

- The resume cases pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).

#### 121. `--history`, `--resume` and `runcil history`

Repository: `rnclang/runcil`. Labels: `milestone-10`, `tool`.

Depends on: "The record of a run and the resumed mode".

`runcil run` passes `--history`, `--resume` and `--resume-unknown` on to the program, which does the work (design/architecture.md, section 10.3). `rcl-llvm` writes the names and the SHA-256 digests of the source files of the scenario into the generated module, for the field `program` of a record. Implement `runcil history` by tool.md: it reads the records of a directory itself.

Acceptance criteria:

- Integration tests: a run that fails, is resumed, and succeeds; a record of another program is refused with the status 2.
- `runcil history dir --last` shows the steps of the last run.

### Milestone 11: the debugger

On a built program, through a debug variant of the runtime.

#### 122. The debug hook, the debug protocol and the debug variant of a pack

Repository: `rnclang/runtime`. Labels: `milestone-11`, `runtime`.

Depends on: "The scripted host and the world protocol"; "Sessions in the engine: targets, opening, sharing, closing, lost connections".

Add the module `debug` behind a cargo feature, and `xtask pack --variant debug` (design/architecture.md, section 10.2). Before every step (an operation, a module invocation, a group, a `match` step, a value block, an iteration of a repeated step) the engine calls a hook.

With `RUNCIL_DEBUG=fd:R,W` the hook serves a protocol of JSON lines over the two descriptors: set breakpoints by position; continue, step over, step into, step out; `paused` with the position and the reason; `ended` with the status; the logical frames; the variables of a frame, with names and types from the debug tables of the generated module and values in the typed notation, redacted where the tables mark them; the values of named variables, written as they are to a file descriptor that the request names, for a helper program; terminate, which cancels the run. Steps that run at the same time pause one after the other. Write the protocol down in `docs/debug-protocol.md`.

Acceptance criteria:

- A test program that is linked with the debug pack is driven over pipes: a breakpoint, the frames inside a repeated group, the variables with one redacted value, a step over an iteration, terminate.
- The symbols of the module are absent from the normal pack.

#### 123. `runcil debug`: the debug adapter

Repository: `rnclang/runcil`. Labels: `milestone-11`, `tool`.

Depends on: "Inventory in `runcil run`: selection, the wrapper, connection options"; "The debug hook, the debug protocol and the debug variant of a pack"; "Link modes merged and objects; measure the link of the full runtime".

Port the section "Debugging" of command-line.md into tool.md and implement `runcil debug` by design/architecture.md, section 10.2. A debug session runs a built program; `runcil` has no interpreter.

The crate `rcl-debug` is the adapter. It speaks the Debug Adapter Protocol on standard input and output. On `launch` it checks the scenario, builds the program with the `debug` variant of the pack and with the debug tables (the names and types of the variables of every frame) through the build cache, starts it as a child with `RUNCIL_DEBUG`, and translates between the two protocols: breakpoints, the three kinds of stepping, the logical frames, variables.

To evaluate an expression or the condition of a breakpoint, the adapter checks it with `rcl-check` in the scope of the paused step. For an expression that is not public it answers `[redacted]`. Otherwise it generates a helper program with one function for the expression, builds it with the link mode `objects` through the build cache, asks the program for the values of the variables that the expression reads, and runs the helper with them. A condition that is not public is evaluated in the same way, and only its truth value is used.

Acceptance criteria:

- A scripted client sets a breakpoint, reads a variable, evaluates an expression and steps over a repeated step.
- The same expression in the same scope is built once.
- A condition that is not public pauses the run when it is true, and its value is shown nowhere.

### Milestone 12: programs as extensions

The second kind of package content.

#### 124. extension-protocol.md, version 1

Repository: `rnclang/rnclang`. Labels: `milestone-12`, `spec`.

Depends on: "project.md: runcil.yaml, runcil.lock and packages"; "Specify the world protocol for built programs".

Write `spec/extension-protocol.md` from design/extensions.md, section 4: the messages `hello`, `ready`, `call`, `result`, `failure`, `cancel` and `log`, the modes `run` and `compare`, the digest of a contract, the environment and the working directory of the program, and the keys `program`, `contract` and `programs` of `package.yaml`.

Acceptance criteria:

- One complete exchange for a call, a failure and a cancellation.
- A schema for each message.

#### 125. Operations that are programs

Repository: `rnclang/runtime`. Labels: `milestone-12`, `runtime`.

Depends on: "extension-protocol.md, version 1".

Implement the engine side of the protocol: start at the first use, the handshake, calls with deadlines, cancellation, the end of the program with the run. In a built program the executable is a resource that is written into a private directory and removed at the end.

Acceptance criteria:

- Tests with a sample extension program: a call, a failure with a category that is retried, a cancellation, a wrong contract digest.

#### 126. Packages with programs: contracts and the allow list

Repository: `rnclang/runcil`. Labels: `milestone-12`, `check`.

Depends on: "Operations that are programs"; "Operations of packages in the checker and in build".

Load the contract files of a package. Refuse a package with a program unless `allow.programs` of `runcil.yaml` names it (`RCL2108` at the `import`). `runcil build` embeds the executable of the target platform.

Acceptance criteria:

- A project with the sample extension runs and builds.
- Without the entry in `allow`, the check fails with `RCL2108`, not with the code of an operation that a profile lacks.

### Later, not scheduled

Each of these has a measured or estimated gain, and none is needed for a release.

#### 127. A kit of our own: one static program for assembling and linking

Repository: `rnclang/runcil`. Labels: `later`, `build`.

Depends on: "Release 0.1: binaries, kits, full archives, signatures".

Build one program that holds the IR assembler and `lld` with the code generators for x86-64, AArch64 and WebAssembly, from the LLVM source of the pinned Rust release, statically linked, for each host, also for hosts with musl. The kit manifest names it. `runcil` does not change. `run` needs a kit, so a host with musl, such as Alpine, cannot run scenarios before this kit exists; it can run every built program.

Acceptance criteria:

- The kit archive of each host is at most 15 MB.
- All build tests pass with it.

#### 128. A standard library built for size

Repository: `rnclang/runtime`. Labels: `later`, `runtime`, `build`.

Depends on: "Packs: bitcode and native parts for the four targets".

Build the packs with a pinned nightly toolchain and a standard library that is compiled for size with immediate abort on panic. Measure the programs of design/runtime.md, section 10, before and after. Keep the change only if the base program shrinks by at least 100 KB.

Acceptance criteria:

- The measurements are in the pull request.

#### 129. Position-independent static programs for Linux

Repository: `rnclang/runtime`. Labels: `later`, `runtime`, `build`.

Depends on: "Packs: bitcode and native parts for the four targets".

Link Linux programs as static position-independent executables with `rcrt1.o`. Measure the size difference.

Acceptance criteria:

- The built programs are reported as static-pie by the tool `file`, and all build tests pass.

#### 130. Further standard packages

Repository: `rnclang/rnclang`. Labels: `later`, `spec`, `std`.

Depends on: "std/apt and std/yum: repositories and keys".

One pull request for each: `std/archive` (`archive.extract`), `std/cron` (`cron.job`), `std/iptables` (`iptables.rules`), `std/mount` (`mount.point`), `std/sysctl` (`sysctl.value`), `std/git` (`git.checkout`), `std/system` (host name, time zone), `std/machine` (`machine.reboot`), and `net.check` for a TCP port. Each follows the form of std.md: arguments, calls of `host`, results, cases.

Acceptance criteria:

- Each package has run cases for 'nothing to do', 'changes' and one failure.

#### 131. Embed large resources through the linker

Repository: `rnclang/runcil`. Labels: `later`, `build`.

Depends on: "rcl-llvm, part 2: every expression; evaluate cases in built form".

A static resource is a constant in the IR text. For a large file that text is three to four times the size of the file, and the assembler holds it in memory. Give a resource above 1 MiB to `lld` as a file instead: `--format=binary` for ELF, `-sectcreate` for Mach-O. The generated module refers to the start and the end of the data. The key of the build cache then uses the digest of the resource in the place of its bytes.

Acceptance criteria:

- A scenario with a resource of 500 MiB builds with less than 1 GiB of memory.
- A program reads a resource below the limit and one above it in the same way.

### Phase 2: other target languages

Not part of the MVP. [backends.md](backends.md) is the design. These issues carry the label `phase-2` and are filed when phase 2 starts, or now as a backlog.

#### 132. Freeze the plan format as version 1

Repository: `rnclang/rnclang`. Labels: `phase-2`, `plan`.

Depends on: "plan.md: the provisional format of the plan, for slice 1".

Review `spec/plan.md` against the needs of the first source backend. Remove what only one reader uses. Set the format version to 1 and state the compatibility rule: a reader of version 1 reads every later 1.x plan and ignores fields that it does not know.

Acceptance criteria:

- The review is a document in `design/` that lists every change with its reason.

#### 133. Review runtime-contract.md against a second runtime

Repository: `rnclang/rnclang`. Labels: `phase-2`.

Depends on: "Write runtime-contract.md, first version".

Write the test list of a runtime in another language from `runtime-contract.md` and the documents that it names, without reading the Rust runtime. Every question that the documents do not answer is a finding and is fixed in the specification.

Acceptance criteria:

- The list of findings, each with the pull request that closed it.

#### 134. Conformance harness for a program of any language

Repository: `rnclang/runcil`. Labels: `phase-2`, `conformance`.

Depends on: "Conformance harness: the run stage, in the process and with built programs".

Let the harness run a command that the user gives in the place of `runcil build`: the command gets the plan of a case file on standard input and must write a program. The harness then drives the program through the world protocol.

Acceptance criteria:

- The Rust target passes through this path with `runcil build` as the command.

#### 135. Backends as separate programs

Repository: `rnclang/runcil`. Labels: `phase-2`, `build`.

Depends on: "Freeze the plan format as version 1".

`runcil build --lang name` starts the program `runcil-backend-<name>` from the path, writes the plan to its standard input, and passes `-o`, the options after `--`, and `--resources dir`. That directory holds every static resource that the plan names, each in a file whose name is its SHA-256 digest in hexadecimal. Document the contract of such a program in `docs/backends.md` of the runcil repository.

Acceptance criteria:

- A sample backend that prints the number of steps of the plan, and the size of each resource from the directory, works through `--lang`.

#### 136. Go backend: the runtime library

Repository: `rnclang/runtime`. Labels: `phase-2`.

Depends on: "Review runtime-contract.md against a second runtime".

Create a repository for the Go runtime. Implement level 1 of the runtime contract, then level 2, each against the conformance cases. This issue tracks the work; it is split when phase 2 starts.

Acceptance criteria:

- The evaluate cases pass for level 1, and the local run cases for level 2.

#### 137. Go backend: the generator

Repository: `rnclang/runcil`. Labels: `phase-2`, `build`.

Depends on: "Backends as separate programs"; "Go backend: the runtime library".

Write `runcil-backend-go`: Go source from the plan, with a typed record for parameters and output, one function for a scenario, and an option for a program with the command line of the scenario.

Acceptance criteria:

- Every evaluate and local run case passes through the harness for any language.
- The generated code is formatted and builds without a warning of `go vet`.

#### 138. Further target languages

Repository: `rnclang/rnclang`. Labels: `phase-2`.

Depends on: "Go backend: the generator".

Decide the order of TypeScript, Python and Rust source as targets, and open the three issues for each: runtime, generator, conformance run.

Acceptance criteria:

- A decision document in `design/`.

## 7. The issues by repository

The same issues, in their order, for each repository. The number is that of section 6.

### `rnclang/rnclang`

| # | Milestone | Title |
|---|---|---|
| 1 | 1 | Set up the specification repository |
| 2 | 1 | Port values.md, diagnostics.yaml and the conformance README |
| 3 | 1 | Specify slice 1 of the language: language.md and grammar.ebnf |
| 4 | 1 | Contracts and operations of slice 1: message and exec |
| 5 | 1 | tool.md, part 1: run, build, check, fmt, and the command line of a scenario |
| 6 | 1 | plan.md: the provisional format of the plan, for slice 1 |
| 32 | 2 | Port language.md: types, presence, parameters, expressions, pipelines, collections |
| 33 | 2 | Port language.md: strings, block literals, conversion, templates, resources |
| 34 | 2 | Specify the short forms |
| 35 | 2 | Write format.md: the canonical text |
| 36 | 2 | Review the grammar for ambiguity |
| 37 | 2 | Port the syntax cases |
| 38 | 2 | Port the check cases, part 1 |
| 39 | 2 | Port the evaluate cases and contracts/functions.yaml |
| 57 | 3 | Port execution.md and the language text on steps and control |
| 58 | 3 | operations.md: sleep, fail, sh, probe, creates and removes |
| 59 | 3 | Port the language text on modules; one import statement |
| 60 | 3 | Port events.md; add the event output |
| 61 | 3 | Specify the world protocol for built programs |
| 62 | 3 | Port the run and check cases of execution, processes and modules |
| 63 | 3 | Write runtime-contract.md, first version |
| 79 | 4 | operations.md: file, directory, link and the fs operations |
| 80 | 4 | Port secrets.md; add prompt, prompt.secret, random.string and the record run |
| 81 | 4 | How a module is an operation; the layout of std/ |
| 82 | 4 | operations.md: facts, package, service, user |
| 83 | 4 | operations.md: file.line and file.block |
| 91 | 5 | Port dry-run.md and its cases |
| 95 | 6 | Advice codes RCL7001 to RCL7014 |
| 98 | 6 | std/apt and std/yum: repositories and keys |
| 99 | 6 | std/systemd and std/openssh: unit files and authorized keys |
| 101 | 7 | sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh |
| 102 | 7 | inventory.md: types, file, selection, the wrapper |
| 111 | 7 | Check every example of the specification with a released runcil |
| 112 | 8 | Port network.md with the new names |
| 116 | 9 | project.md: runcil.yaml, runcil.lock and packages |
| 119 | 10 | Port resume.md and the history of runs |
| 124 | 12 | extension-protocol.md, version 1 |
| 130 | later | Further standard packages |
| 132 | phase-2 | Freeze the plan format as version 1 |
| 133 | phase-2 | Review runtime-contract.md against a second runtime |
| 138 | phase-2 | Further target languages |

### `rnclang/runcil`

| # | Milestone | Title |
|---|---|---|
| 16 | 1 | Set up the runcil repository |
| 17 | 1 | rcl-diag: codes, positions and rendering |
| 18 | 1 | Lexer: indentation, comments, numbers, durations, strings with insertions |
| 19 | 1 | Parser, part 1: slice 1 with captions and line properties |
| 20 | 1 | Formatter, part 1: slice 1 |
| 21 | 1 | rcl-plan: the plan types and their JSON form, for slice 1 |
| 22 | 1 | Checker, part 1: names and types of slice 1, message and exec |
| 23 | 1 | rcl-eval and rcl-interp: `runcil run` for slice 1 (obsolete) |
| 24 | 1 | The commands check, fmt, run and version |
| 25 | 1 | rcl-llvm, part 1: IR text for slice 1 |
| 26 | 1 | rcl-toolchain: find, verify and fetch kits and packs |
| 27 | 1 | xtask kit: the kit of a host from the Rust distribution |
| 28 | 1 | `runcil build` for the host and for another target |
| 29 | 1 | `runcil run`: build into the cache and execute |
| 30 | 1 | End-to-end test of milestone 1 |
| 31 | 2 | Conformance harness: the stages syntax, check and evaluate |
| 47 | 2 | Lexer and parser, part 2: the whole expression and declaration grammar |
| 48 | 2 | Parser: the short forms |
| 49 | 2 | Formatter, part 2: the whole grammar and format.md |
| 50 | 2 | Checker, part 2: types, assignability, expected and common types |
| 51 | 2 | Checker, part 3: presence, nullability and narrowing |
| 52 | 2 | Checker, part 4: calls, overloads, pipelines, constants |
| 53 | 2 | Checker, part 5: templates, tests, resources; `runcil test` |
| 54 | 2 | rcl-eval, part 2: every expression (obsolete) |
| 55 | 2 | rcl-llvm, part 2: every expression; evaluate cases in built form |
| 56 | 2 | `runcil test`: build and run the template tests |
| 72 | 3 | Parser and checker: steps, results, policies, hooks, groups, repetition, selection, handlers |
| 73 | 3 | Checker: modules, imports, forwarding, the project loader |
| 74 | 3 | Checker: defaults, one item for a list, output fields through the result |
| 75 | 3 | rcl-interp and rcl-llvm, part 3: every kind of step, and modules |
| 76 | 3 | Conformance harness: the run stage, in the process and with built programs |
| 77 | 3 | `--events json`, `--verbose` and progress on a terminal |
| 78 | 3 | Link modes merged and objects; measure the link of the full runtime |
| 88 | 4 | Checker: secrets, levels, sinks, expose, sensitive |
| 89 | 4 | Operations that are modules: std/prelude compiled into runcil |
| 90 | 4 | Secrets and the project manifest in `runcil run` |
| 94 | 5 | Unknown values in rcl-eval and rcl-llvm; `--dry-run` |
| 96 | 6 | rcl-lint: the framework and the rules that need the tree |
| 97 | 6 | rcl-lint: the rules that need the check |
| 100 | 6 | Standard packages: imports that start with std/ |
| 108 | 7 | Checker and backends: sessions and targets |
| 109 | 7 | Inventory in `runcil run`: selection, the wrapper, connection options |
| 110 | 7 | Release 0.1: binaries, kits, full archives, signatures |
| 115 | 8 | Checker and backends: the type stream |
| 117 | 9 | Packages from a directory and from git: `runcil pkg` |
| 118 | 9 | Operations of packages in the checker and in build |
| 121 | 10 | `--history`, `--resume` and `runcil history` |
| 123 | 11 | `runcil debug`: the debug adapter |
| 126 | 12 | Packages with programs: contracts and the allow list |
| 127 | later | A kit of our own: one static program for assembling and linking |
| 131 | later | Embed large resources through the linker |
| 134 | phase-2 | Conformance harness for a program of any language |
| 135 | phase-2 | Backends as separate programs |
| 137 | phase-2 | Go backend: the generator |

### `rnclang/runtime`

| # | Milestone | Title |
|---|---|---|
| 7 | 1 | Set up the runtime repository |
| 8 | 1 | Values, part 1: the value type, strings, lists, records |
| 9 | 1 | Operators and text forms for bool, int and string |
| 10 | 1 | Engine, part 1: a sequence of steps |
| 11 | 1 | The machine interface, `local`, and the operations message and exec |
| 12 | 1 | Events and the text sink |
| 13 | 1 | The command line of a scenario |
| 14 | 1 | The C interface, version 1, for slice 1 |
| 15 | 1 | Packs: bitcode and native parts for the four targets |
| 40 | 2 | Values, part 2: float, duration, datetime, bytes, maps, any |
| 41 | 2 | Standard functions: text and regular expressions |
| 42 | 2 | Standard functions: collections, maps, order, numbers, versions, quoting, encoding |
| 43 | 2 | Standard functions: conversion, JSON and YAML |
| 44 | 2 | Templates at run time |
| 45 | 2 | Split the value library into the crate rcl-value |
| 46 | 2 | C interface: every operator, function, collection and template service |
| 64 | 3 | Engine, part 2: policies, tries, deadline, conditions, output |
| 65 | 3 | Engine, part 3: hooks, groups, selection, handlers, modules |
| 66 | 3 | Engine, part 4: repetition, concurrency, failure limits |
| 67 | 3 | Engine, part 5: cancellation and signals |
| 68 | 3 | Processes complete: environment, working directory, input, creates and removes |
| 69 | 3 | The JSON event sink |
| 70 | 3 | The scripted host and the world protocol |
| 71 | 3 | Packs: the runtime also as native objects |
| 84 | 4 | local: stat, list, read, write, remove, link, owners and groups |
| 85 | 4 | Operations: file, fs.read, fs.bytes, fs.stat, fs.list, directory, link |
| 86 | 4 | Secrets: wiped memory, sources, redaction marks |
| 87 | 4 | Operations: prompt, prompt.secret, random.string; the record run |
| 92 | 5 | The dry-run mode: unknown values, states of a step, handlers |
| 93 | 5 | The report of a dry run, with diffs |
| 103 | 7 | host::posix: the scripts and the framing |
| 104 | 7 | host::sudo |
| 105 | 7 | host::ssh with russh |
| 106 | 7 | Sessions in the engine: targets, opening, sharing, closing, lost connections |
| 107 | 7 | The machine test matrix |
| 113 | 8 | http and net operations through curl on the machine |
| 114 | 8 | Streams: fs.stream, readers, copies between machines |
| 120 | 10 | The record of a run and the resumed mode |
| 122 | 11 | The debug hook, the debug protocol and the debug variant of a pack |
| 125 | 12 | Operations that are programs |
| 128 | later | A standard library built for size |
| 129 | later | Position-independent static programs for Linux |
| 136 | phase-2 | Go backend: the runtime library |
