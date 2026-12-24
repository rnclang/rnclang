# The plan

This is the order of work for the three repositories of Runcil: `rnclang/rnclang` (the specification), `rnclang/runcil` (the command) and `rnclang/runtime` (the runtime).

The aim is a working MVP first. Each issue below is one pull request. Its body says what to build and how to know that it is done, so that the person or the agent who takes it has no design decision left to make. Where a decision was needed, the design documents made it: [spec-review.md](spec-review.md), [sugar.md](sugar.md), [architecture.md](architecture.md), [backends.md](backends.md), [runtime.md](runtime.md), [ansible-coverage.md](ansible-coverage.md), [extensions.md](extensions.md), [ansible.md](ansible.md).

`issues.yaml` holds the same issues as data, with the fields `repo`, `title`, `body`, `labels` and `depends_on`. The issue list of this document and that file are generated from one source.

## 1. Milestones

| # | Name | Result | Issues |
|---|---|---|---|
| 1 | The smallest end-to-end slice | One scenario is parsed, checked and formatted. `runcil build` makes a program for the host and for one other target, with the bitcode of the runtime merged in. `runcil run` links the program against the runtime as native objects, keeps it in a cache and executes it, and it runs a local command | 36 |
| 2 | The language of values | Types, expressions, presence, functions, templates, the short forms, the whole formatter. The cases of `syntax`, `check` and `evaluate` pass; the evaluate cases as built programs | 25 |
| 3 | Execution | Policies, hooks, groups, repetition, selection, handlers, modules, the event stream. The run cases pass as built programs, in both link modes | 20 |
| 4 | The local machine | Files, secrets, prompts, and the composed operations as modules in `std/`: packages, services, users, facts, lines of a file | 12 |
| 5 | Dry runs | `--dry-run` with diffs, in `run` and in a built program | 4 |
| 6 | Advice and standard packages | `runcil lint`; repositories and keys, unit files, authorized keys | 6 |
| 7 | Other machines | `sudo`, `ssh`, the target, inventories, a run for each host with a check of every host before the first change, `reboot`. Release 0.1 | 13 |
| | **The MVP ends here** | | 116 |
| 8 | Network operations and streams | `http.*`, `net.*`, `fs.stream`, with an HTTPS client inside the program | 6 |
| 9 | Packages | `runcil.yaml`, `runcil.lock`, `runcil pkg` | 3 |
| 10 | The history of runs | A record of every run at a default place, written while the run goes on; `runcil history` | 3 |
| 11 | The debugger | Not built. Its issues are obsolete | 0 |
| 12 | Programs as extensions | Not built. An LLVM extension takes their place, as a proposal for later | 0 |
| | Migration from Ansible | `runcil convert` for playbooks and roles of the basic subset. No module of Ansible is run | 3 |
| | Later, not scheduled | A kit of our own, smaller programs, large resources, more standard packages, LLVM extensions | 10 |
| | Phase 2 | Other target languages; the plan and the runtime contract as documents of the specification | 9 |

The numbers after 7 are labels and not an order. After the MVP, packages (9) come first, because the standard packages and the migration tooling build on them. Network operations (8) and the history of runs (10) follow. The migration tooling has a lower priority than these.

Fifteen issues are obsolete and are not counted. They stay in the list with the label `obsolete`, so that they can be closed. Two belong to the interpreter of the first design; `runcil run` builds a program instead ([architecture.md](architecture.md), section 3). One ran network operations through `curl`; the runtime has its own client ([runtime.md](runtime.md), section 6). Three belong to resumed runs and two to the debugger, which are not built ([architecture.md](architecture.md), section 10.2). Four ran the modules of Ansible collections with Python, and three ran operations as separate programs. Runcil runs no Python and starts no second program ([extensions.md](extensions.md), section 1).

The MVP is what both ways of use need:

- An executor that runs scenario files against hosts, with an inventory, privileges, facts, state operations, a dry run with diffs, handlers, rolling runs, secrets and progress for a person.
- A program of about a megabyte that holds a scenario, is copied to a host and run there, or is called by an installer that reads its events and its output.

## 2. Rules for every issue

1. One issue is one pull request. It has tests, and `master` stays green.
2. The specification decides. If an implementation has to differ, the pull request changes the specification first, in `rnclang/rnclang`, and says so.
3. A change of the language comes with its conformance cases. A case never decides; the text does.
4. Nothing normative names an implementation language. Rust and LLVM are discussed in `design/` only.
5. A bug fix has a test that fails without it.
6. Removed. It said that an issue that adds a construct to the plan changes `spec/plan.md` in the specification repository. The plan is defined in the crate `rcl-plan` until phase 2 ([backends.md](backends.md), section 3.4). The number stays, because issues name rules 7 and 8.
7. No repository has a git submodule. The two other repositories pin a commit of the specification in the file `spec.lock` and download its files into the directory `rnclang/`, which git ignores ([architecture.md](architecture.md), section 2.3). A file of the specification that an issue calls `spec/diagnostics.yaml` or `conformance/run/…` is `rnclang/spec/diagnostics.yaml` or `rnclang/conformance/run/…` there. A change of the pin is a pull request that changes `spec.lock`.
8. The runtime repository has no parser and no checker. It tests itself with unit tests and with step tables that a test builds by hand. Where a runtime issue names conformance cases in its acceptance criteria, they are run with the harness of `rnclang/runcil`, with packs that are built from the branch of the runtime. If the harness cannot run them yet, the issue of `rnclang/runcil` that depends on the runtime issue closes that criterion.

### 2.1. Constraints for phase 2

[backends.md](backends.md), section 7, lists the constraints B1 to B12 that keep other target languages possible. B3 is removed. The issues that must respect one name it in their body. In short:

- The plan is the only input of a backend, and it holds nothing of LLVM or of the Rust runtime (B1, B2, B4, B6).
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
| Specification | Runtime, then command | Each pins a commit of the specification in `spec.lock`. A changed contract reaches the runtime first: a release of the command needs packs that were built from the same contract files |
| Command | Specification | From release 0.1 on, the CI of the specification checks its examples and cases with a released `runcil` |

A release of `runcil` names one tag of the runtime and one commit of the specification. `toolchain.lock` holds the digests of the packs and kits for it ([architecture.md](architecture.md), section 7.4).

## 4. Risks

| Risk | What limits it |
|---|---|
| No release of the runtime and no published kit exist yet | Nothing in milestones 1 to 6 needs one. `RUNCIL_TOOLCHAIN` takes packs and kits that were built on the machine, and CI builds its own. `toolchain.lock` starts empty, and one issue of milestone 7 fills it after the first releases, which are the owner's decision |
| The Rust distribution changes the place or the form of `rust-lld` and `llvm-as` | It did between Rust 1.96 and 1.100: the tools for macOS now load a shared LLVM. The kit is built by one task, tested in CI, and described by a manifest, so only that task changed. The issue "A kit of our own" is the way out |
| A link with the whole runtime is slow | `run` links against native objects: 0.02 seconds in a measurement. Only `build` merges bitcode: one to two seconds for a small runtime. Milestone 3 measures the real one |
| `russh` with `ring` is hard to build for a target | It is built in our CI only. The pack carries the objects. `makiko` builds without C code and is the fallback |
| `run` and `build` behave differently | Both link the same runtime code from one pack; only the optimization across the boundary differs. The cases run with `objects` on every pull request and with `merged` every night, and the end-to-end test compares the two. The one place where `runcil` computes a value, the folding of constants, uses the functions of the runtime and is tested against generated code |
| A host without a kit cannot run scenarios: Linux with musl | Every built program runs there. The issue "A kit of our own" removes the limit |
| Programs grow | Size limits in CI from milestone 1 |
| A program with a network step grows by a megabyte | **Measured**: 1.0 MB for TLS and the client. Every program has them since `--otlp` ([runtime.md](runtime.md), section 10). A size limit in CI |
| `rustls` drops its provider for `ring` | It marks the provider as deprecated today. `ring` serves `ssh` and TLS, so a change is one decision for both |
| An SSH server forbids forwarded connections | The step fails with `RCL5306` and says why. A program of the host can still be run with `exec` |
| The forge is down when a new clone builds | The archive of the pinned commit is in the cache of the user after the first download, and `RUNCIL_SPEC_DIR` takes a checkout |
| A run is killed and starts again from the beginning | Operations describe a state, so the second run skips what is done. A generated value is kept on the machine with `random.string` and `path`. The record of the killed run holds what it changed |
| A handler is notified, and a later step fails | The failed run lists the handler as pending, and `--run-handlers` performs it in the next run. Handlers do not run after a failure. A restart that the state of the machine decides is a later issue |
| A task has no operation in Runcil | A package of Runcil modules around the programs of the machine. Later an LLVM extension, linked into the program. Never an interpreter on a machine |
| A step hangs | Every operation that works on a machine has a deadline by default, a process on another machine is ended at its deadline, and a log shows a line each minute for a step that still runs |
| A machine gives no way to end a process together with what it started: it has no `setsid`, and the shell of the call leads no process group | The process itself is ended, and the failure says that what it started can be left. This is the case under `sudo` on a Mac ([runtime.md](runtime.md), section 4.3) |
| A host of an inventory cannot be reached, or `sudo` refuses | The session of every host is opened before the first step, and after the first host that failed no new host starts |
| A default deadline of 10 minutes is too short for a real command | The step fails with `RCL5003` and names the policy. `policy.timeout` on the step, or in `defaults`, gives it more |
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

The order in the command repository follows from the way `run` works: the parser and the checker, the generator, the toolchain and the kit, `build`, and then `run`, which is `build` with another link mode, a cache and an `execve`. `run` is the last piece of the milestone, not the first.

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

#### 5. Slice 1, corrections: `output` on a line, comments after a caption, one-entry `values`, RCL2102

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`.

Depends on: "Specify slice 1 of the language: language.md and grammar.ebnf"; "Contracts and operations of slice 1: message and exec".

Change the text of slice 1 by the decisions of design/sugar.md, S1 and S2, and design/spec-review.md, section 5.6.

- **`output` on the line of a head.** `output: expr` can stand on the line, like every property whose value is one expression: `exec "nproc" as cpus, output: result.text`. The form with a type, `output: string = expr`, cannot: it is `RCL1101`, at the `=`. Change sections 12.5 and 39.3 of language.md and the grammar. The formatter counts `output` without a type as one of the at most three properties of a line, and prints an invocation whose `output` has a type as a block.
- **A comment after a caption.** Comment lines between a caption and its invocation do not separate them. An empty line still does (`RCL1202`). The formatter keeps the comment where it is.
- **A `values` block on one line.** The formatter prints a `values` block on one line when it has one to three entries, each of them stands on one line, and the line is at most 100 columns long. A block with one entry was printed as a block before. A block of fields that holds a comment line is always printed as a block.
- **Keys of a block of fields.** Superseded by the issue "Keys of a map are expressions: language.md, the grammar, format.md and the cases": a key of a map is an expression, and a string key is written in quotes.
- **`RCL2102`.** Rename it to `PackageNotAvailable`, with the title "A package is not available" and the position "the path of the import". It no longer describes the `extension` declaration of GDX, which Runcil does not have. Change the list of replacements of `tools/port.py`, so that the script still produces the file. Its cases come with the packages.
- **Optional fields of a result.** The table of section 16.9 names two places in one row: a step that follows the operation, and the output of the scenario. Say that the condition "if the operation has no guard" holds for both.
- **A profile** can list any part of the operations of a contract file. Say so in `spec/profiles/README.md`.

Unary minus stays out of slice 1.

Acceptance criteria:

- `conformance/syntax/slice1.yaml` has cases for each of the first four points: accepted, rejected with code and position, and `formatted`.
- The cases that held the old rules are changed, not kept next to the new ones.
- `tools/check_diagnostics.py` passes.

#### 6. Keys of a map are expressions: language.md, the grammar, format.md and the cases

This completed milestone records the earlier decision. The literal-key rule
in [language.md](../spec/language.md), section 11.2, supersedes it under #126.

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`.

Depends on: "Slice 1, corrections: `output` on a line, comments after a caption, one-entry `values`, RCL2102".

The owner decided that a key of a map follows the general rules of the language (design/spec-review.md, section 5.2, keys of a map). Change language.md, grammar.ebnf, format.md, diagnostics.yaml and the cases.

- **language.md, section 11.2.** The expected type still decides what a block of fields is. In a map (`map[E]`, also under `?`), a key is an expression of the type `string`: a string literal in double quotes, which can hold insertions, or in single quotes; a name; or any expression in parentheses. A name without quotes is the name of a parameter, a value or a result, and not a string. The value of a key is present (`RCL2303`) and public (`RCL2401`). For each entry the key is evaluated and then the value, in the order of the source.
- **Other blocks.** A field of a record, including an anonymous record, takes an identifier or a string literal without an insertion. An insertion or parentheses there are `RCL1204`, at the opening quote or parenthesis. A `values` binding and an invocation property require identifiers. A quoted name there is `RCL1101`.
- **Two equal keys.** Two keys of a map that are equal constants, or the same name, are `RCL2204` at the second. Two keys that are equal only when the scenario runs are `RCL4007`, at the second of them. Change the position of `RCL4007` in diagnostics.yaml to: the word "collect", or the second of two equal keys of a block.
- **Section 39.4.** A dotted key is nesting and nothing else, also in a map: `a.b: v` is `a` with a block that holds `b: v`, and in a map both parts are then names. It is never a member access; a member access as a key is `(a.b): v`. Replace the example `env.PREFIX` by one with `policy`. A string key of a map has no dotted form.
- **grammar.ebnf and section 33.** `Key = ID | STR | RAW | "(" Expr ")"`, and a key in double quotes can hold insertions. The rule `RCL1204` for a key becomes a rule of the check, because only the expected type says whether a block is a map.
- **format.md.** The formatter never changes a key. Section 9.4 stays: a dotted key is printed only if both keys are identifiers. A block with one entry whose key is in quotes or in parentheses stands on the line of its key if it fits, by section 9.3.
- **Every example and every case** with a block that builds a map, such as `env`. A key that meant a string gets quotes: `env: "PREFIX": "/opt/app"`.

Acceptance criteria:

- Check cases: a name as a key that is not declared (`RCL2001`); a key of the type `int` (`RCL2301`); a key that can be missing (`RCL2303`); a secret as a key (`RCL2401`); two equal string keys, and the same name twice (`RCL2204`); an insertion and parentheses in a key of a record (`RCL1204`).
- Evaluate or run cases: a key with an insertion, a key from a name, a key from an expression in parentheses, and two keys that are equal only at run time (`RCL4007` at the second).
- Syntax cases with `formatted`: keys in quotes and in parentheses stay as they are, and `a.b: v` in a block of a map is printed as it is written.
- No example and no case has a key of a map without quotes that means a string. The checks of `tools/` pass.

#### 7. tool.md, part 1: run, build, check, fmt, and the command line of a scenario

Repository: `rnclang/rnclang`. Labels: `milestone-1`, `spec`.

Depends on: "Port values.md, diagnostics.yaml and the conformance README".

Write `spec/tool.md` from command-line.md of godexer. Keep: the form of a command line, the project root, options from parameters, values, the argument file, what a tool writes to standard output and standard error, the exit statuses, cancellation by signals.

Change: the option of a parameter is its name in lower case with hyphens. The rule: a hyphen goes before every upper-case letter that follows a lower-case letter or a digit; an underscore becomes a hyphen; all letters become lower case. Two parameters with the same option are the new error `RCL2210 OptionCollision`, at the second parameter. So is a parameter whose option is one of the options of a tool, which this document lists: `--help`, `--version`, `--args-file`, `--secret-env`, `--secret-file`, `--dry-run`, `--exit-code`, `--events`, `--verbose`, `--inventory`, `--limit`, and six that later issues define: `--secret-fd`, `--history`, `--no-history`, `--run-handlers`, `--forks`, `--max-failures`.

Define the commands `run`, `check`, `fmt` (with `--check`, `--diff`, `-`) and `version`. Say of a compiled program only that it accepts the arguments that `run` accepts after the path. The command `build`, its options and the toolchain commands belong to one implementation; they are documented in `rnclang/runcil`, in `docs/build.md`, by the issue that implements them. Leave out everything about Go, YAML scenarios, history, resume and debugging. A later issue adds the history of runs. Resumed runs and a debugger are not part of Runcil (design/architecture.md, section 10.2). State that `--help` and `--version` print to standard output, end with the status 0 and run nothing, and that an option that a tool does not know is an error of the command line with the status 2.

Add the stage `tool` to the conformance suite: a case has `source`, `argv` (the arguments after the path), an optional `argsFile`, and either `args`, the bound arguments in the typed notation, or `status` with the exit status. A program in any language must pass these cases (constraint B11 of design/backends.md).

Acceptance criteria:

- The document names no implementation.
- `conformance/tool/options.yaml` has at least 25 cases: each form of an option, lists and maps, the positional parameter, `--`, a duplicate option, a missing required parameter.
- `RCL2210` is in `diagnostics.yaml` with a check case for each of its two causes.
- A table lists every exit status: 0, 1, 2, 3, 4.

#### 8. Set up the runtime repository

Repository: `rnclang/runtime`. Labels: `milestone-1`, `ci`.

Depends on: nothing.

Create a cargo workspace with the crates `rcl-rt`, `rcl-rt-pack` and `xtask`. Pin the toolchain in `rust-toolchain.toml` to the current stable release, with the targets `x86_64-unknown-linux-musl`, `aarch64-unknown-linux-musl`, `aarch64-apple-darwin` and `x86_64-apple-darwin`. Use edition 2024. License: MIT, as the LICENSE file of the repository says. The data of the specification is not a submodule and is not kept in git. The issue "Replace the specification submodule with a pinned download" adds `spec.lock` and the directory `rnclang/`, which git ignores. Build scripts read the contract files from `rnclang/spec/contracts/`.

CI: `cargo fmt --check`, `cargo clippy -- -D warnings`, `cargo test`, and `cargo deny check` with a list of allowed licenses (MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, Unicode-3.0, Zlib). Add AGENTS.md: every module has a module comment; no global state; no `unsafe` outside the module `abi` without a comment that says why it is sound. Also write down how conformance cases are used here: this repository has no parser and no checker, so it tests itself with unit tests and with step tables that a test builds by hand. Where an acceptance criterion of a runtime issue names conformance cases, run the harness of `rnclang/runcil` with packs that are built from the branch (`RUNCIL_TOOLCHAIN` names their directory) and with `rcl-value` patched to the branch. If that harness cannot run the cases yet, say so in the pull request; the issue of `rnclang/runcil` that depends on this one then closes the criterion.

Acceptance criteria:

- CI passes on Linux and on macOS runners.
- `cargo deny check` fails for a crate with a license that is not on the list.

#### 9. Replace the specification submodule with a pinned download

Repository: `rnclang/runtime`. Labels: `milestone-1`, `ci`.

Depends on: "Set up the runtime repository".

The owner decided that no repository has a git submodule and that no copy of the specification is kept in git (design/architecture.md, section 2.3). This repository has the submodule `rnclang` since its setup. Remove it: delete `.gitmodules` and the entry `rnclang`, take `submodules: true` out of the checkouts of CI, and add `/rnclang/`, `/rnclang.new/`, `/rnclang.old/` and `/rnclang.lock` to `.gitignore`.

Add the library crate `rcl-spec` in `crates/rcl-spec`. It depends on `sha2` and on nothing else, and it runs the programs `curl` and `tar`. `rnclang/runcil` uses this crate as a git dependency.

- `spec.lock` at the root of the repository is text with one entry on each line: a comment, `repository <address>`, `commit <40 hexadecimal digits>`, `take <directories>`, and one line `file <SHA-256> <path>` for each file, sorted by path. The directories are `spec`, `std`, `conformance` and `examples`. A path with a space or with `..` is refused.
- `rcl_spec::ensure(root)` returns the directory with the files. If `RUNCIL_SPEC_DIR` is set, it is that directory, not verified, with a warning. Otherwise it hashes the files of `rnclang/`: if every file of the lock is there with its digest and no other file is (`.pin` aside), it is done. If not, it takes `<commit>.tar.gz` from the cache (`RUNCIL_SPEC_CACHE`, then `$XDG_CACHE_HOME/rnclang/spec/`, then `~/.cache/rnclang/spec/`) or downloads `<repository>/archive/<commit>.tar.gz` into it with `curl`, unpacks it with `tar` into `rnclang.new/` next to `rnclang/`, keeps the files of the lock, verifies each, and writes `.pin` with the commit into it. Then it renames an existing `rnclang/` to `rnclang.old/`, renames `rnclang.new/` to `rnclang/`, and removes `rnclang.old/`; one rename cannot replace a directory that has files. All of this holds an exclusive lock on `rnclang.lock` next to `rnclang/` (`std::fs::File::lock`), so a second process waits and then finds the files complete. A call first cleans up after a process that died, under the lock. If `rnclang/` is missing and `rnclang.old/` exists, the process died between the two renames, and the call renames `rnclang.old/` back. Then it removes `rnclang.new/` and `rnclang.old/`, whichever exist, and verifies `rnclang/` as usual. A first extraction that was interrupted has left only `rnclang.new/`: it is removed, and the files are fetched again. `spec.lock` is read while the lock is held, and written to a new file that then takes its place with a rename. A cached archive that gives a file with a wrong digest is removed by every command that reads it. A file that is missing or differs is an error that names it, and the archive is removed from the cache. With `RUNCIL_OFFLINE=1` or `CARGO_NET_OFFLINE=true` nothing is downloaded, and the error names the commit, the address and `RUNCIL_SPEC_DIR`.
- `rcl_spec::for_build()` is for a build script: it finds the root from `CARGO_MANIFEST_DIR`, calls `ensure`, and prints `cargo:rerun-if-changed` for `spec.lock` and `rnclang/.pin` and `rnclang/`, so that the next build restores an edited or deleted file, and `cargo:rerun-if-env-changed` for `RUNCIL_SPEC_DIR`. With `RUNCIL_SPEC_DIR` set, it also prints `cargo:rerun-if-changed` for that directory, so that cargo notices a file edited below it. `rcl_spec::dir()` is the same for a test.
- `rcl_spec::update(root, name)` resolves a tag or a branch with `git ls-remote`, takes a full commit id as it is, downloads the archive, writes `spec.lock` and fills `rnclang/`. It prints the old and the new commit, the address that compares them, and the files that were added, changed and removed.
- `xtask` gets the commands `spec` (calls `ensure` and prints the directory), `spec update <name>` and `spec check`. `spec check` builds the lock again from the archive of the pinned commit and fails if it differs from `spec.lock`.

CI runs `cargo xtask spec` and `cargo xtask spec check` as its first steps. Change AGENTS.md: the files of the specification are in `rnclang/`, which is downloaded; a change of the pin is a pull request that changes `spec.lock`.

Acceptance criteria:

- A new clone builds with `cargo build` and no other step, and the files are in `rnclang/` afterwards.
- A second build works with the network off. So does a build with an empty `rnclang/` and the archive in the cache.
- After one byte of a file in `rnclang/` is changed, the next `ensure` restores the directory. After one digest in `spec.lock` is changed, `ensure` fails and names the file.
- With only `rnclang.new/` in the root, as after a first extraction that was interrupted, `ensure` removes it and fills `rnclang/`. With `rnclang.old/` and `rnclang.new/` and no `rnclang/`, as after a death between the two renames, `ensure` puts the old directory back and verifies it.
- With `RUNCIL_OFFLINE=1`, an empty directory and an empty cache, the build fails and names the commit and the address.
- `cargo xtask spec check` fails after a hand edit of `spec.lock`.
- The tests take the archive from a `file://` address and use no network.
- The repository has no `.gitmodules`, and CI passes on Linux and on macOS.

#### 10. Values, part 1: the value type, strings, lists, records

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`.

Depends on: "Set up the runtime repository".

Implement the module `value` as design/architecture.md, section 5.2, describes it: a value of 16 bytes with a tag word and a payload word, the tags of that table, immutable counted objects behind pointers, strings as UTF-8 with a length, lists as arrays, records with fields by index and a pointer to a type description. This issue covers Missing, Null, `bool`, `int`, `string`, lists and records. Add the typed JSON notation of values.md, section 16, for these kinds, for reading and writing.

Acceptance criteria:

- A test asserts that a value is 16 bytes and that `Send` and `Sync` hold.
- A string value that points to static memory allocates nothing.
- The notation round-trips every kind of this issue.

#### 11. Operators and text forms for bool, int and string

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`.

Depends on: "Values, part 1: the value type, strings, lists, records".

Implement the module `ops` for slice 1: equality by values.md, the logical operators, integer addition with the overflow error `RCL4001`, string concatenation, and the text form of `bool`, `int` and `string` for insertions. Each function returns a result or an evaluation error with a code.

Acceptance criteria:

- Unit tests cover the tables of language.md for these operators, with the error cases.

#### 12. Engine, part 1: a sequence of steps

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `engine`.

Depends on: "Operators and text forms for bool, int and string".

Implement the module `engine` for a sequence of value blocks and operations, as design/runtime.md, section 3, describes it. A step table row has the operation, the position and a function for each of guard, description, each argument and output. The engine runs the steps of execution.md, section 2, without policies, hooks and repetition: guard, description, arguments, one try, output, publication. The first failure ends the run.

Frames hold variables by depth and slot. The engine takes its clock, its event sink and its machines as parameters; it has no global.

Define the operation interface of design/runtime.md, section 3.3, and the mode interface of section 3.2 with the one mode "run".

Acceptance criteria:

- A test drives the engine with closures in the place of generated functions and checks the published results.
- A step with a false guard publishes the skipped result of operations.md, section 1.3.
- No `static mut`, no lazy global.

#### 13. The machine interface, `local`, and the operations message and exec

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `host`.

Depends on: "Engine, part 1: a sequence of steps".

Define the machine interface of design/runtime.md, section 4.1. Implement `exec` for `local` by design/runtime.md, section 5, and operations.md, section 3: the search in `PATH` of the environment of the process, no shell, no terminal, a new process group, two reader threads, the result fields, the failures `RCL5101` to `RCL5104`.

Implement the operations `message` and `exec`. `sh` and `probe` are not operations of the runtime.

The first version of `exec` failed with `RCL4005` when `env` was bound. That guard goes with the issue "The C interface for slice 1, part 2: maps, joined lists, one layout of a result": a run case of slice 1 binds `env` and `workdir`, so both belong to milestone 1.

Acceptance criteria:

- Tests run real processes on Linux and macOS: exit codes, a program that is not found, a working directory that does not exist, output that is not valid UTF-8.
- A scripted machine that implements the interface exists for tests, and the engine runs a step table that a test builds by hand against it: an accepted and an unaccepted exit code, a program that is not found, a false guard. The run cases of slice 1 themselves are run from milestone 3 on, by the issue "Conformance harness: the run stage, in the process and with built programs".

#### 14. Events and the text sink

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `events`.

Depends on: "Engine, part 1: a sequence of steps".

Implement the module `event`: the events of events.md as a type, and the sink for a person of design/runtime.md, section 9: one line for each finished step with its status and description, the text of `message`, a failure block with code and position, a last line with counts and the duration. Rewrite the line of the running step on a terminal only. Use color on a terminal only, and never when `NO_COLOR` is set to a value that is not empty. A step whose guard is false prints no line: its description is evaluated after the guard and may not exist. The last line counts it as skipped.

Acceptance criteria:

- A golden test compares the text for a run with one step of each status, with a fixed clock.
- Without a terminal the output has no escape sequence.

#### 15. The command line of a scenario

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `tool`.

Depends on: "Values, part 1: the value type, strings, lists, records".

Implement the module `cli` by tool.md: options from a table of parameters (name, option, type, default text, documentation), `--name=value` and `--name value`, `--` and the positional primary parameter, the argument file in YAML or JSON for the types of slice 1, `--help`, and the exit statuses. All errors of the arguments are reported together, and nothing runs.

A built program calls this module. `runcil run` builds a program and executes it, so it has the same command line and does not link this module. The usage line of `--help` names the program by the first element of its arguments, as it is: `runcil run` passes `runcil run <path>` there.

`--help` prints to standard output, ends with the status 0 and runs nothing. An option that the program does not know is an error of the arguments, with the status 2.

Acceptance criteria:

- Tests cover every row of the tables 'Options' and 'Values' of tool.md that slice 1 has.
- The cases of the stage `tool` pass.
- `--help` prints each parameter with its option, type, default and documentation comment.

#### 16. The C interface, version 1, for slice 1

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `abi`.

Depends on: "The machine interface, `local`, and the operations message and exec"; "Events and the text sink"; "The command line of a scenario".

Implement the module `abi` and the crate `rcl-rt-pack` by design/architecture.md, section 5. Rules: C linkage, names that start with `rcl_`, parameters that are pointers, `i32`, `i64` or `double` only, tables with fields of pointer size only. Export: `rcl_abi_1`; `rcl_run(argc, argv, program)`; the value functions `rcl_v_null`, `rcl_v_bool`, `rcl_v_int`, `rcl_v_str`, `rcl_v_copy`, `rcl_v_drop`, `rcl_list_new`; `rcl_frame_get`; the operators of slice 1; `rcl_str_build` for a string with insertions; the symbols `rcl_op_message` and `rcl_op_exec`.

A function of an expression has the signature `i32 (ptr ctx, ptr frame, ptr out)` and returns 0, 1 or 2.

The runtime has no table from names to operations: `runcil` does not load the runtime into its own process, so nothing looks an operation up by name. If the feature `registry` was already added, remove it.

Three points from the review of the first tables (design/architecture.md, section 5.6). `rcl_run` gives the first element of the arguments to the usage line as it is; it does not cut it at a `/`. `rcl_frame_get` counts the depth outward from the frame that the function received: 0 is that frame. The module `registry` is not part of the crate. The issue "abi.json: tables, operations and data symbols" does the rest.

Acceptance criteria:

- A test compiles a hand-written IR file that calls every exported function, links it with the bitcode, and runs it.
- A test fails if a table type has a field that is not of pointer size.
- `docs/abi.md` lists every exported function with its meaning.

#### 17. Packs: bitcode and native parts for the four targets

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `build`.

Depends on: "The C interface, version 1, for slice 1".

Implement `xtask pack --target <triple>` by design/architecture.md, section 7.1. It builds `rcl-rt-pack` as a static library with `--emit=llvm-bc=<path>` (the task names the file, because the layout of the target directory of cargo differs between Rust releases) and the profile `opt-level = "z"`, `lto = "fat"`, `codegen-units = 1`, `panic = "abort"`. It copies `crt1.o`, `crti.o`, `crtn.o`, `libc.a` and `libunwind.a` from `self-contained` of the Rust sysroot for the musl targets, and `libcompiler_builtins` for all. It extracts `abi.ll` and `abi.json` from the bitcode: every defined function whose name starts with `rcl_`, as a declaration and as data. For the darwin targets it writes `libSystem.tbd` in the TBD version 4 format with the undefined symbols of a link of the whole runtime. The task makes this list at every build, and it is never a file in git: the standard library of Rust 1.100.1 imports `readdir`, which the one of 1.96 did not. It writes `pack.json` with the triple, the data layout, the arguments for the linker (with link-time optimization at level 1, `--lto-O1`: the bitcode is already optimized, and in a measurement level 2 doubled the time of a link for the same size), the versions of Rust and LLVM, the interface number, the commit of `spec.lock` with the SHA-256 of every contract file under `rnclang/spec/contracts/`, and the SHA-256 of every file of the pack. It packs everything with the license texts into `pack-<os>-<arch>.tar.zst`.

CI builds the four packs on a tag and attaches them to the release with a file of digests. It reports the size of every part.

Acceptance criteria:

- The four archives are built in CI, on Linux runners for the Linux targets and on macOS runners for the darwin targets.
- A test links a two-step IR file against each pack with the linker of the pinned Rust release and runs the result where the runner can.
- `abi.json` lists every function of `docs/abi.md`, and nothing else.

#### 18. Packs: the runtime also as native objects

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `build`.

Depends on: "Packs: bitcode and native parts for the four targets".

Extend `xtask pack`: put the static library that the build of `rcl-rt-pack` writes into the pack as `rt.a`. It holds the same runtime as `rt.bc`, from the same compilation, as native objects with one section for each function and each data item. `pack.json` gets two lists of arguments for the linker: `link.objects`, which names `rt.a`, and `link.merged`, which names `rt.bc` (design/architecture.md, section 4.3).

By a decision of the owner, `runcil run` links with `objects` and `runcil build` with `merged`. So `run` needs `rt.a` from its first version, and this issue belongs to milestone 1. In a measurement, a link against native objects took 0.02 seconds and a merged link one to two seconds, for programs of the same size.

Acceptance criteria:

- The two-step sample links and runs in both modes, for every target that the runner can run, and the two programs print the same.
- The symbol test for an unused operation passes in both modes.
- CI reports the size of `rt.a` and of the pack archive.

#### 19. abi.json: tables, operations and data symbols

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `abi`.

Depends on: "The C interface, version 1, for slice 1"; "Packs: bitcode and native parts for the four targets".

Apply the rules of design/architecture.md, section 5.6, so that the generator of `runcil` holds no layout and no name of its own.

`xtask pack` writes into `abi.json`, next to the functions: `tables`, with the name of each table and the names of its fields in their order, each marked as required or optional (optional: all bits zero is a valid value, meaning none or absent, and `table!` marks such a field), from the declarations that the runtime compiles (the macro `table!`); `kinds`, the numbers of the step kinds by name; and `operations`, with the symbol, the contract name, the argument names and the result fields of each operation, without and with an output, from its constant `OpInfo`. It writes into `abi.ll` a declaration of every data symbol `rcl_op_…`, with the type that the symbol has in the bitcode.

An argument name that an operation does not have stays a panic of the loader. It cannot occur any more: `rcl-llvm` checks the names when it writes the module.

Add to `docs/abi.md`: a field is found by its name; the loader turns a sequence into the structures of the engine once, by its address; nothing is evaluated while it loads.

The merged C interface counts the depth of `rcl_frame_get` from the frame of the entry scenario. Change it: the depth counts outward from the frame that the function received, and 0 is that frame (design/architecture.md, section 5.3). Update `docs/abi.md` and the test of the interface.

The issue "The C interface for slice 1, part 2: maps, joined lists, one layout of a result" later changes two points of this one: an operation has one list of result fields, and `abi.json` gives its name with the contract.

Acceptance criteria:

- `abi.json` of a pack lists the five tables of `docs/abi.md` with all their fields, and both operations with their arguments and result fields.
- A test adds a field to a table and shows that `abi.json` has it at its place.
- The hand-written module of the pack test takes the declarations of the operation symbols from `abi.ll` and has none of its own.

#### 20. The C interface for slice 1, part 2: maps, joined lists, one layout of a result

Repository: `rnclang/runtime`. Labels: `milestone-1`, `runtime`, `abi`.

Depends on: "abi.json: tables, operations and data symbols".

The generator of `runcil` found three things that interface 1 cannot express (design/architecture.md, section 5.7). Each answer is an added function or a change of data in `abi.json`, so the number of the interface stays 1.

- **Maps.** Export `i32 rcl_map_new(ptr ctx, ptr positions, ptr entries, i64 count, ptr out)`. `entries` points to `count` pairs of values: a key, which is a string, and then its value. `positions` points to `count` position indexes of 32 bits, one for each key. The function writes a map and returns 0. A key of a map is an expression (design/spec-review.md, section 5.2, keys of a map), so two keys can be equal at run time: the function then stores `RCL4007` at the position of the later of the two keys, and returns 1.
- **Joined lists.** Export `void rcl_list_concat(ptr lists, i64 count, ptr out)`. It writes one list with the elements of `count` lists, in their order. The generator uses it for a command line in which a `list[string]` spreads into words.
- **One layout of a result.** A result has the common fields, then `output`, then the fields of the contract, whether its step has an output or not. Without an output, the field is Missing. Take out the second record type of each operation, and `result_with_output` of `OpInfo` and of `abi.json`. `abi.json` gives one list, `result`. The record that the output of a step reads as `result` has no `output` yet; the result that the step publishes is a new record with the output in that field.
- **Names.** `OpInfo` gets the contract of its operation. `abi.json` gives the name of an operation as a plan has it: `core/message`, `core/exec`.
- **`env` of `exec`.** Take out the guard that fails every `env`. `exec` binds `env`, tests its names by operations.md, section 3.2 (not empty, no `=`, no U+0000; `RCL4005` otherwise), and gives the entries to the machine. `local` adds them to the environment of the process. A run case of slice 1 binds `env` and `workdir`.

Update `docs/abi.md`, the module of the pack test that is written by hand, and the test that compares `abi.json` with the document.

Acceptance criteria:

- The module of the pack test builds a map and a joined list and passes them as `env` and `cmd` of `exec`. The program prints the variable and the words.
- A test stores the result of a step with an output and of one without, and reads `stdout` of both at the same index.
- `abi.json` names the operations `core/message` and `core/exec`, and has no key `result_with_output`.
- For a step with `output: result`, the output is a record without `output`, and a later step reads `stdout` of it.
- A test of `exec` with the scripted machine sees the entries of `env`. A test on `local` sees the variable in the process. A name with `=` fails with `RCL4005` before a process starts.
- A test with two equal keys gets the status 1, and `RCL4007` at the position of the second key.

#### 21. Set up the runcil repository

Repository: `rnclang/runcil`. Labels: `milestone-1`, `ci`.

Depends on: "Set up the specification repository"; "Set up the runtime repository"; "Replace the specification submodule with a pinned download".

Create a cargo workspace with the crates of design/architecture.md, section 2.1, as empty libraries, and the binary `runcil`. Pin the same toolchain as the runtime. License: MIT, as the LICENSE file of the repository says.

The specification is not a submodule and is not in git (design/architecture.md, section 2.3). Add `spec.lock`, written by `cargo xtask spec update`; the entries `/rnclang/`, `/rnclang.new/`, `/rnclang.old/` and `/rnclang.lock` in `.gitignore`; and the `xtask` commands `spec`, `spec update` and `spec check`, which call the crate `rcl-spec` of the runtime repository. Take that crate as a git dependency with a fixed `rev`. A build script finds the files with `rcl_spec::for_build()`, and a test with `rcl_spec::dir()`. The files are in `rnclang/`, at their paths in the specification repository: `rnclang/spec/diagnostics.yaml`, `rnclang/std/prelude/`, `rnclang/conformance/`. Where another issue of this repository names a file of the specification without this prefix, the prefix is meant.

The runtime is no dependency of this workspace: `runcil` builds programs from packs and does not load the runtime. Two crates of the runtime repository are used: `rcl-spec`, a build tool, from this issue on, and `rcl-value`, from milestone 2 on, with which the checker folds constants. YAML is read with the crate `saphyr-parser`, as in the runtime.

CI as in the runtime repository, with `cargo xtask spec` and `cargo xtask spec check` as its first steps and a checkout without submodules. Add a test of the dependency graph: `rcl-plan` depends on no crate of the workspace but `rcl-diag`, and no crate depends on `rcl-rt`, `llvm-sys` or `inkwell` (constraints B1 and B2 of design/backends.md).

Acceptance criteria:

- CI passes on Linux and macOS.
- A new clone builds with `cargo build` alone, and again with the network off.
- Adding `rcl-rt` to the dependencies of `rcl-plan` fails the graph test.

#### 22. rcl-diag: codes, positions and rendering

Repository: `rnclang/runcil`. Labels: `milestone-1`, `syntax`.

Depends on: "Set up the runcil repository"; "Port values.md, diagnostics.yaml and the conformance README".

Generate the table of codes from `rnclang/spec/diagnostics.yaml` in a build script, which finds the pinned files of the specification with `rcl_spec::for_build()` (design/architecture.md, section 2.3): code, name, title. Implement positions by values.md, section 17: line and column in code points, the name of the file from the project root. Implement a diagnostic with code, position, message and an optional second position, and its rendering with the source line.

Acceptance criteria:

- A code that is not in `diagnostics.yaml` cannot be constructed.
- A golden test shows the rendering of one diagnostic with and without color.

#### 23. Lexer: indentation, comments, numbers, durations, strings with insertions

Repository: `rnclang/runcil`. Labels: `milestone-1`, `syntax`.

Depends on: "rcl-diag: codes, positions and rendering"; "Specify slice 1 of the language: language.md and grammar.ebnf".

Implement the lexer of `rcl-syntax` by the lexical grammar: logical lines, indentation tokens, tabs as errors, comments and documentation comments kept in a side table by token, identifiers, integers with `0o`, the error for a leading zero, durations, strings in double quotes with escapes and the insertions `$name`, `$(expr)` and `$$`, strings in single quotes, brackets that make newlines insignificant, pipeline continuation lines. Text that comes out of an escape keeps the position of its source byte.

Block literals and `$[…]` are a later issue.

Acceptance criteria:

- The syntax cases of slice 1 that are lexical errors give the code and the position of the case.
- A fuzz target feeds arbitrary bytes and finds no panic in ten minutes.

#### 24. Parser, part 1: slice 1 with captions and line properties

Repository: `rnclang/runcil`. Labels: `milestone-1`, `syntax`.

Depends on: "Lexer: indentation, comments, numbers, durations, strings with insertions"; "Slice 1, corrections: `output` on a line, comments after a caption, one-entry `values`, RCL2102".

Implement the tree and the recursive descent parser for slice 1: parameters, value blocks, invocations with a head, a primary argument, `as` and a block of properties, the expressions of slice 1, `output`. Parse a caption (design/sugar.md, S1) into a node of its own, and properties on the line of a step (S2) into the same nodes as a block, with a flag.

The parser recovers at the next statement after an error. Every node has a span.

Three rules of the corrected slice 1 text: comment lines between a caption and its invocation do not separate them; `output` without a type can stand on the line of a head, and with a type there it is `RCL1101` at the `=`; a key of a block of fields is an identifier or a string literal. The issue "Keys of a map are expressions: parser, checker, formatter and plan" later makes a key of a map an expression.

Acceptance criteria:

- All cases of `conformance/syntax/slice1.yaml` pass: accepted, or the first error with its code and position.
- A file with three independent syntax errors reports three.

#### 25. Formatter, part 1: slice 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `fmt`.

Depends on: "Parser, part 1: slice 1 with captions and line properties".

Implement `rcl-fmt` on the tokens and the tree: four spaces for each level, one space after a colon and around a binary operator, at most one empty line, no white space at the end of a line, a line feed at the end of the file, comments kept in place. Print a description that is a one-line string literal as a caption. Print a step on one line when it has at most three properties that can stand on a line and the line has at most 100 columns; otherwise as a block. `output` without a type counts as such a property; an invocation whose `output` has a type is a block. Print a `values` block on one line when it has one to three entries that stand on one line each and the line has at most 100 columns. A block that holds a comment line stays a block.

Acceptance criteria:

- The `formatted` cases of slice 1 pass.
- Formatting the output again changes nothing, for every case.

#### 26. rcl-plan: the plan types and their JSON form, for slice 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `plan`.

Depends on: "Set up the runcil repository".

Implement the plan for slice 1 by design/backends.md, section 3: files, variables with identifier, type, presence and level, a scenario with parameters, a sequence, a value block, an operation with its contract name and its expressions by role, expression nodes with type and position, and the command-line table. A static resource is named by its path, its size and its SHA-256 digest; its bytes are not in the plan. The crate has no dependency on the syntax tree: a plan holds positions, not nodes.

The crate is the definition of the plan in phase 1. Give it a JSON form with a writer whose output is stable: a fixed order of keys and no floating point. The form has the version 0 and no promise of compatibility. Document every node kind next to its type, with its fields and what their order means. `spec/plan.md` is not written in phase 1, and no issue changes a document of the specification when it adds a node (design/backends.md, section 3.4).

The plan holds nothing of design/backends.md, section 3.2: no type of LLVM or of the runtime, no symbol, no slot, no path of the build machine, no bytes of a resource (constraints B1 and B2).

Acceptance criteria:

- Every example plan in the tests of the crate reads and writes back to the same bytes.
- The documentation of the crate names every node kind and its fields; `cargo doc` has no warning for the crate.
- The dependency graph test of the workspace passes: the crate depends on `rcl-diag` and on nothing of LLVM or of the runtime.

#### 27. Checker, part 1: names and types of slice 1, message and exec

Repository: `rnclang/runcil`. Labels: `milestone-1`, `check`.

Depends on: "Parser, part 1: slice 1 with captions and line properties"; "rcl-plan: the plan types and their JSON form, for slice 1"; "Contracts and operations of slice 1: message and exec".

Implement `rcl-contract` for `core.yaml`, and `rcl-check` for slice 1: declared names, duplicate and unknown names, the types `string`, `int` and `bool`, the operators, insertions, the binding of an invocation against a contract (primary argument, named arguments, unknown and missing arguments), a command line split into words with the codes 2501 to 2503, the result of a step with `as`, and `output`. The checker turns a caption into `description` and produces the plan.

Diagnostics are ordered by position and then by code. An expression with an error has no type and causes no second diagnostic.

The checker takes a profile from `rnclang/spec/profiles/`, a directory of the pinned files of the specification, as data and reports `RCL2104` for an operation outside it. It has no name of a target in its code (constraint B8).

Acceptance criteria:

- The check cases of slice 1 pass with code and position.
- A check case with a profile that lacks `exec` gives `RCL2104`.
- The plan of each accepted case validates against the schema.

#### 28. rcl-eval and rcl-interp: `runcil run` for slice 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `run`, `obsolete`.

Depends on: nothing.

Obsolete. The owner decided that `runcil run` works like `go run`: it builds the program as `runcil build` does and executes it. `runcil` has no interpreter of the plan, so the crates `rcl-eval` and `rcl-interp` are not written. The issue "`runcil run`: build into the cache and execute" replaces this one. Constants are folded by the checker; the issue "Checker, part 4: calls, overloads, pipelines, constants" covers that.

Acceptance criteria:

- None. Close this issue.

#### 29. The commands check, fmt, run and version

Repository: `rnclang/runcil`. Labels: `milestone-1`, `tool`.

Depends on: "Checker, part 1: names and types of slice 1, message and exec"; "Formatter, part 1: slice 1"; "tool.md, part 1: run, build, check, fmt, and the command line of a scenario".

Implement the command line of `runcil` by tool.md: `check`, `fmt` with `--check`, `--diff` and `-`, and `version`. Implement the exit statuses. `run` and `build` exist as commands and say that they are not implemented yet; the issues "`runcil build` for the host and for another target" and "`runcil run`: build into the cache and execute" add them. `--lang` with any value but `native` is an error of the command line that says the option is reserved (constraint B12).

From this issue on the checker reports `RCL2210 OptionCollision`, for two parameters with one option and for a parameter whose option is an option of a tool. tool.md is pinned by then. Before that, the plan of such a scenario is refused when it is validated, so it is never built.

Acceptance criteria:

- Integration tests start the binary and compare standard output, standard error and the exit status for each command.
- `runcil check` on a file with an error ends with 3 and prints the code and `file:line:column`.
- Check cases for both causes of `RCL2210` pass.

#### 30. rcl-llvm, part 1: IR text for slice 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "rcl-plan: the plan types and their JSON form, for slice 1"; "The C interface, version 1, for slice 1"; "abi.json: tables, operations and data symbols".

Implement a small writer for LLVM IR text and the generator for slice 1 by design/architecture.md, sections 4.2 and 5. The module starts with the triple and the data layout from `pack.json` and with the content of `abi.ll`. It holds: constants for text and positions; one function for each expression, with slots for temporary values on its stack, one exit block that drops them, and an early jump to it on a status that is not 0; a table for each step and each sequence; the command-line table; and `main`, which calls `rcl_run`.

The generator learns every runtime function, every table and every operation from `abi.json` (design/architecture.md, section 5.6). It contains no signature and no layout: it builds a table by the names of its fields, and a field that `abi.json` does not have is an error of the build. An operation is named in the plan by its contract; `abi.json` gives its symbol, its argument names and the order of its result fields (constraint B4). An operation, an argument or a result field of the plan that the pack does not know is an error of the build. The message names the pack and the commits of the two `spec.lock` files.

Part 1 does not write three things, because interface 1 lacked what they need: a map, a command line in which a list spreads into words, and a field of a result value that is not a variable. For these the generator reports an error that names the position. The issue "rcl-llvm, slice 1, part 2: maps, lists that spread, fields of a result value" adds them.

Acceptance criteria:

- Golden tests compare the IR of five small plans.
- The IR of every accepted slice 1 case that needs none of those three things is accepted by the IR assembler of the pinned Rust release, in CI.
- The output is the same bytes for the same plan.
- A build against a pack whose `abi.json` lacks an argument of `exec` fails with that message, and no program is written.

#### 31. Keys of a map are expressions: parser, checker, formatter and plan

Repository: `rnclang/runcil`. Labels: `milestone-1`, `syntax`, `check`.

Depends on: "Keys of a map are expressions: language.md, the grammar, format.md and the cases"; "Checker, part 1: names and types of slice 1, message and exec"; "Formatter, part 1: slice 1"; "rcl-plan: the plan types and their JSON form, for slice 1".

Follow the change of the specification (design/spec-review.md, section 5.2, keys of a map). Move `spec.lock` to a commit that has it.

- **Parser.** A key of a block of fields is an identifier, a string literal, which can hold insertions, or an expression in parentheses. A dotted key stays nesting and is never a member access.
- **Checker.** In a block that builds a map, a key is an expression of the type `string`: the string, the name of the program, or the expression in parentheses, with `RCL2001`, `RCL2301`, `RCL2303` and `RCL2401` at the key. Two keys that are equal constants, or the same name, are `RCL2204`. For a record field, an insertion or parentheses are `RCL1204`. The grammar requires identifiers for `values` bindings and invocation properties.
- **Plan.** An entry of a `map` node has an expression for its key, with its position. The crate documents it.
- **Formatter.** It prints a key as it is written. The rule for dotted keys does not change.

Acceptance criteria:

- The check and syntax cases of the pinned specification pass.
- `runcil fmt` changes no `formatted` case of map keys.
- The plan of a block with a key in parentheses reads and writes back to the same bytes.

#### 32. rcl-llvm, slice 1, part 2: maps, lists that spread, fields of a result value

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "rcl-llvm, part 1: IR text for slice 1"; "The C interface for slice 1, part 2: maps, joined lists, one layout of a result"; "Keys of a map are expressions: parser, checker, formatter and plan".

Complete the generator for slice 1 with the additions of interface 1 (design/architecture.md, section 5.7).

- A `map` node becomes one call of `rcl_map_new`. Each key is an expression of the plan and is evaluated before its value. The keys and the values go into an array of pairs, and the position indexes of the keys into a constant array. A status that is not 0 jumps to the exit, as for every call that can fail.
- A `command` node without a spread value is one call of `rcl_list_new`. With one, each run of plain words becomes a list, and `rcl_list_concat` joins these lists and the spread values in the order of the source.
- A `field` node on any value of a result type is read by the index of its name in the list `result` of the operation in `abi.json`. The generator no longer needs a variable to know the layout, and `result_with_output` is gone.
- An operation of the plan is matched by its full name, such as `core/exec`.

Update the pack files of the tests to a pack of the runtime that has these changes.

Acceptance criteria:

- Every source of `conformance/check/slice1.yaml` and `conformance/run/slice1.yaml` that the checker accepts gives a module that the IR assembler accepts. None is refused for a map, a list in a command line or a field of a result value.
- Golden tests cover `env` with a key in quotes, with a key from a name and with a key in parentheses, a command line with a `list[string]`, and `output: result` with a field that a later step reads.
- A build against a pack without `rcl_map_new` fails with the message that names the pack.

#### 33. rcl-toolchain: find, verify and fetch kits and packs

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "Set up the runcil repository".

Implement design/architecture.md, sections 7.3 and 7.4.

**The lock.** `toolchain.lock` in the repository has the form of section 7.4: the tag and the address of the packs, the Rust release and the address of the kits, and one line with the SHA-256 and the name of each archive. A build script compiles it into the binary. Commit the file with its comment line only: no release of the runtime and no kit exist yet, and the issue "toolchain.lock from the first published packs and kits" fills it. Add `cargo xtask lock --from <directory>`, which writes the file from the archives `pack-*.tar.zst` and `kit-*.tar.zst` of a directory, with a `file:` address.

**Verified parts.** A part is found by the digest of its archive: in `../lib/runcil/<digest>/` next to the binary, then in `toolchain/<digest>/` of the cache, then at the address of the lock. A downloaded archive is checked against its digest, unpacked in `toolchain/tmp/`, made read-only, and renamed to its place. `--offline` and `RUNCIL_OFFLINE=1` forbid the download. With a lock that names no archive, a build without `RUNCIL_TOOLCHAIN` fails and says that this `runcil` has no released toolchain.

**Downloads** use the crate `ureq` with `rustls` on `ring` and the roots of `webpki-roots`, and follow the proxy variables of the environment. `webpki-roots` has the license `CDLA-Permissive-2.0`, which is not in the list of `deny.toml`. Add an exception for that one crate, and leave the list as it is.

**For development.** `RUNCIL_TOOLCHAIN` names one or more directories, separated by `:`. A pack is a directory below one of them that has a `pack.json` for the target, and a kit is one that has a `kit.json` for the host. This is what `cargo xtask pack` of the runtime and `cargo xtask kit` write. Such a part is used first and is not verified, and `runcil` prints a warning when it builds a program with it. A part that the directories do not have is a verified one. `xtask` builds a release with `RUNCIL_RELEASE=1`, which the build script turns into a `cfg`; such a `runcil` fails with a message if `RUNCIL_TOOLCHAIN` is set. Before a build, `runcil` compares the LLVM version of `kit.json` with that of `pack.json` and refuses a pair that differs. For the key of the build cache, the digest of such a part is the SHA-256 of its `pack.json` or `kit.json`.

**Commands:** `runcil toolchain list`, `fetch [--target t | --all]`, `install file…`, `verify`. `verify` checks the files of every unpacked part against the digests in its `pack.json` or `kit.json`.

Acceptance criteria:

- The tests of the verified way need no release: they write small archives, make a lock of them with `cargo xtask lock --from`, and serve them from a local HTTP server in the place of the release address. An archive with one changed byte is refused by `install` and by `fetch`.
- With `--offline` and an empty cache, `fetch` fails with a message that names the files to install by hand.
- A test with `RUNCIL_TOOLCHAIN` finds a pack and a kit in two directories. A CI job does the same with a pack that it built with `cargo xtask pack` from the pinned revision of the runtime. The warning is printed.
- A `runcil` that is built with `RUNCIL_RELEASE=1` fails when `RUNCIL_TOOLCHAIN` is set.
- `cargo deny check` passes, and fails without the exception for `webpki-roots`.

#### 34. xtask kit: the kit of a host from the Rust distribution

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "Set up the runcil repository".

Implement `cargo xtask kit --host <triple>` by design/architecture.md, section 6.2. It reads the channel manifest of the pinned Rust release, downloads the components `rustc` and `llvm-tools` for the host, and checks them against the digests of the manifest. It takes `rust-lld`, `llvm-as`, the LLVM shared library that they load, and the license files, and keeps the relative paths of the distribution, so that the programs find their library. Since Rust 1.100 this also holds for macOS: `rust-lld` and `llvm-as` load `libLLVM.dylib` and look for it in `../lib`, so the kit for macOS holds the library too.

It writes `kit.json` with the host, the versions of Rust and LLVM, the path of each program, and the SHA-256 of every file. It writes the directory `target/kits/<host>/` and the archive `target/kits/kit-<host>.tar.zst`. The archive has its entries in the order of their names, no times and no owners, and a fixed level of compression, so that two builds give the same bytes.

Hosts: `x86_64-unknown-linux-gnu`, `aarch64-unknown-linux-gnu`, `aarch64-apple-darwin`, `x86_64-apple-darwin`. A kit for hosts with musl is a later issue.

Nothing here needs a release. A kit is used through `RUNCIL_TOOLCHAIN=target/kits`, and the packs for the tests are built in the same CI job with `cargo xtask pack` from the pinned revision of the runtime. Publishing the kits and filling `toolchain.lock` is the issue "toolchain.lock from the first published packs and kits".

Acceptance criteria:

- CI builds the four kits and reports their sizes.
- Two builds of one kit give the same archive bytes.
- On a macOS runner, the kit of the host assembles and links the two-step sample of the pack tests for all four targets, with packs that the job built. On a Linux runner it does so for the two Linux targets.

#### 35. `runcil build` for the host and for another target

Repository: `rnclang/runcil`. Labels: `milestone-1`, `build`.

Depends on: "rcl-llvm, part 1: IR text for slice 1"; "rcl-toolchain: find, verify and fetch kits and packs"; "xtask kit: the kit of a host from the Rust distribution"; "Packs: bitcode and native parts for the four targets"; "The commands check, fmt, run and version"; "Packs: the runtime also as native objects".

Implement `build` by design/architecture.md, section 4: check with the profile of the target, write `scenario.ll` into a temporary directory, run `llvm-as`, run `lld` with the flavor and the arguments that `pack.json` gives for the link mode, `link.merged` or `link.objects`, and write the program without debug sections. Put these steps into one function of `rcl-llvm`, from a plan and a target to a program in a work directory: `run`, `test` and the conformance harness call the same function. Options: `-o`, `--target os/arch` with `linux/amd64`, `linux/arm64`, `darwin/arm64` and `darwin/amd64`, `--emit plan|llvm-ir|llvm-bc|bin`, `--link merged|objects`, `--offline`. The default link mode of `build` is `merged`, and the variable `RUNCIL_LINK` sets another default (design/architecture.md, section 4.3).

Nothing in the output depends on the time or on a path of the machine. Write `docs/build.md`: the options, the targets, and the toolchain commands.

Acceptance criteria:

- On a Linux x86-64 runner: a program for `linux/amd64` runs; a program for `linux/arm64` runs under user-mode emulation.
- On a macOS arm64 runner: programs for `darwin/arm64` and `darwin/amd64` run; a program for `linux/amd64` is built and has the expected file type.
- Two builds of one scenario give the same bytes.
- A scenario that uses only `message` gives a program without the symbol of `exec`.
- A program that is built with `--link objects` gives the same output and exit status as the merged one, and has no symbol of `exec` for a scenario that uses only `message`.

#### 36. `runcil run`: build into the cache and execute

Repository: `rnclang/runcil`. Labels: `milestone-1`, `run`, `build`.

Depends on: "`runcil build` for the host and for another target".

Implement `run` by design/architecture.md, section 3. `run` works like `go run`: it checks the scenario with the profile of the host target, builds the program with the function that `build` uses, and executes it. Its default link mode is `objects`: a link against the runtime as native objects takes hundredths of a second (design/architecture.md, sections 3.4 and 4.3). `--link merged` and the variable `RUNCIL_LINK` choose the other mode. `runcil` has no interpreter.

The steps: write the IR; compute the key of the build cache, which is the SHA-256 of the text `runcil cache 1`, the SHA-256 of the IR, the digest of the pack, the digest of the kit, and the link mode with the variant of the pack; on a miss, call the build function of `rcl-llvm`; then replace the process with the program (`execve`). The first element of the arguments is `runcil run <path>`. The options of the tool that a program has come next, then the arguments of the scenario.

Implement the crate `rcl-cache` by section 3.2: the directory (`RUNCIL_CACHE`, `$XDG_CACHE_HOME/runcil`, or the cache directory of the system); the layout `build/<two digits>/<key>/program` with the file `used`, and `work/` and `lock/`; an exclusive lock on the lock file of the key during a build, and a second lookup after the lock is taken; publication by a rename of the work directory; one rebuild if the entry is gone at the start. Refuse a cache directory that another user can write. Implement the trim: work directories older than a day, entries not used for 30 days, then the least recently used entries above 1 GiB or `RUNCIL_CACHE_SIZE`, and never an entry that was used in the last hour. It runs at most once a day, after a build. Implement `runcil cache dir`, `trim` and `clean`, and `--no-cache`. `runcil build` uses the same cache and copies the program to the place of `-o`.

Print `Building <path>` on standard error when a build takes more than half a second, on a terminal only, and remove the line afterwards.

Acceptance criteria:

- `runcil run hello.rcl --name World` prints the progress of the program and ends with its exit status. Standard output holds the output of the scenario and nothing else.
- A second run of the unchanged scenario starts neither `llvm-as` nor `lld`. The test uses a kit whose programs count their calls.
- A change of one literal gives another key. An edit inside a comment gives another key too, because the program holds the digest of each of its source files.
- Twenty runs of a new scenario that start at the same time all succeed, and the cache has one entry.
- `SIGINT` to the process id that `runcil run` was started with cancels the run of the program, and the exit status is 1.
- After a `run`, `runcil build --link objects -o file` writes the same bytes as the cached program and links nothing. `runcil build -o file` links a merged program, which is another entry of the cache.
- With `--offline` and without a kit, `run` fails and names the archives to install.

#### 37. End-to-end test of milestone 1

Repository: `rnclang/runcil`. Labels: `milestone-1`, `ci`.

Depends on: "`runcil build` for the host and for another target"; "`runcil run`: build into the cache and execute"; "rcl-llvm, slice 1, part 2: maps, lists that spread, fields of a result value".

Add `examples/hello.rcl` of slice 1 with a parameter, a value, a `message`, an `exec` with a caption and a guard, and an output. A CI job builds the packs with `cargo xtask pack` from the pinned revision of the runtime and the kit with `cargo xtask kit`, makes a lock of them with `cargo xtask lock --from`, builds `runcil` with that lock, and lays the parts out as a full archive has them: `bin/runcil` and `lib/runcil/<digest>/`. No release is needed for this. With that layout the job does: `runcil fmt --check`, `runcil check`, `runcil run`, `runcil build`, `runcil build --target` for one other target, and runs both programs. `run` links with `objects` and `build` with `merged`. The job builds the example in both modes and compares what the two programs write on standard output and standard error, apart from times, and their exit status. The comparison of the event stream, `--events json`, comes with milestone 3. The program in the build cache after `runcil run` and the file that `runcil build --link objects` writes for the host must be the same bytes.

Add the size test of design/runtime.md, section 10: the program for one `message`, as `runcil build` writes it, is at most 1 MB on `linux/amd64`.

Acceptance criteria:

- The job passes on Linux and on macOS runners.
- A second `runcil run` of the unchanged scenario links nothing.
- The job needs no Rust toolchain in the step that runs `runcil`.
- The size of the built programs is printed in the job summary.

### Milestone 2: the language of values

Everything that needs no machine: the type system, expressions, functions, templates, and the syntax of the short forms. The cases of the stages `syntax`, `check` and `evaluate` are the measure. The evaluate cases are run as built programs.

#### 38. Conformance harness: the stages syntax, check and evaluate

Repository: `rnclang/runcil`. Labels: `milestone-2`, `conformance`.

Depends on: "End-to-end test of milestone 1".

Implement `rcl-conformance`: it reads the case files of `rnclang/conformance/`, a directory of the pinned files of the specification (`rcl_spec::dir()`), strictly (an unknown key is an error) and runs the stages `syntax`, `check` and `tool` by the README of that directory. The stage `tool` starts `runcil run` with the arguments of each case, on a scenario that prints its parameters as output. This builds a program, as every run does. The stage `evaluate` needs every expression as generated code; it comes with the issue "rcl-llvm, part 2: every expression; evaluate cases in built form". The harness prints one line for each failed case with the file, the name, and the expected and the actual result. A file `conformance/expected-failures.txt` in the runcil repository lists cases that are known to fail; the test fails for a case that fails and is not listed, and for a listed case that passes.

The harness builds with the link mode `objects`.

Acceptance criteria:

- `cargo test -p rcl-conformance` runs every case file of the stages `syntax`, `check` and `tool`.
- The list of expected failures is empty for slice 1.

#### 39. Port language.md: types, presence, parameters, expressions, pipelines, collections

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`.

Depends on: "Specify slice 1 of the language: language.md and grammar.ebnf".

Port gdx.md, sections 4 to 9 and 11, into `spec/language.md` with the renaming. Rewrite every example that uses an operation without a contract (finding C1 of design/spec-review.md). Extend `grammar.ebnf` to the productions of these sections. Unary minus arrives here, with the rest of arithmetic: slice 1 has none, because a negative literal needs constant folding or a function of the runtime, and both come in this milestone.

Add to CI: every `RCL` code in a document is in `diagnostics.yaml`, and every code of `diagnostics.yaml` is named by a document (finding C10).

Acceptance criteria:

- The two code checks pass.
- No example uses `systemd.service`, `h.file`, `h.list`, `ssh.exec` or a session type `http`.

#### 40. Port language.md: strings, block literals, conversion, templates, resources

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`.

Depends on: "Port language.md: types, presence, parameters, expressions, pipelines, collections".

Port gdx.md, sections 10, 17, 22 and 23. The extension of an external template is `.rclt`. The function `quote.gdx` becomes `quote.rcl`.

Acceptance criteria:

- The sections are complete and the grammar has their productions.
- The code checks of CI pass.

#### 41. Specify the short forms

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `sugar`.

Depends on: "Port language.md: types, presence, parameters, expressions, pipelines, collections".

Add a section "Short forms" to language.md with the five rules of design/sugar.md, section 1, and one subsection for each of S1, S2, S3, S6, S7, S8, S9 and S10: the short form, the canonical form, and the diagnostics. For S3, dotted keys with the same first part must stand next to each other (`RCL1201` otherwise), so that the canonical block keeps the order of evaluation; a syntax case shows the error. S4 and S5 belong to the issue about sessions.

Grammar: a caption; properties and fields on a line; dotted keys; `defaults` with `for`; `as` optional in `import`; an invocation after the patterns of a case. Contracts: the key `single` of an argument. Add the codes that the short forms use, with their positions.

Add cases: syntax cases for S1, S2, S3, S8 and S10 with `formatted`; check cases for S6, S7 and S9, each with an accepted source and with the errors of design/sugar.md.

Acceptance criteria:

- Each short form has at least five cases.
- For each short form, one evaluate or run case shows that the short and the canonical text give the same result.

#### 42. Write format.md: the canonical text

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `fmt`.

Depends on: "Specify the short forms"; "Port language.md: strings, block literals, conversion, templates, resources".

Write `spec/format.md` (finding K1). Rules: indentation of four spaces; spaces around operators, after commas and colons, none inside brackets; at most one empty line, none at the start and one line feed at the end of a file; one empty line between declarations of different kinds and between steps that are blocks; comments keep their line and are indented with their block; string literals, numbers and the order of everything are never changed; a list in brackets that had a line break after its opening bracket keeps one element on each line with a comma after the last.

Rules for the short forms, from the column "Formatter" of design/sugar.md: caption, line limit of 100 columns, at most three properties on a line, a nested block with one entry as a dotted key (not for a key in quotes), two or three fields of a nested block on a line, one to three entries of a `values` block on a line, a block with a comment line as a block, a default alias left out, `target.` removed.

Acceptance criteria:

- Every rule has at least one `formatted` case in `conformance/syntax/format.yaml`.
- The document states that a formatted text is not changed by formatting.

#### 43. Review the grammar for ambiguity

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`.

Depends on: "Specify the short forms"; "Port language.md: strings, block literals, conversion, templates, resources".

Repeat the review of gdx.md, section 34, for the Runcil grammar (finding C18). Add `tools/grammar_review.py`: a chart parser that reads `grammar.ebnf`, keeps every parse, and runs over the sources of all syntax and check cases and all fenced `rcl` blocks. Write the results into an appendix of language.md: the places where a contextual token class decides, one paragraph each, for the new forms too: a caption against a quoted key, fields on a line against an expression, a dotted key against a field read, a case on one line against a value.

Acceptance criteria:

- The tool reports no source with more than one parse.
- CI runs the tool.

#### 44. Port the syntax cases

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `conformance`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources"; "Specify the short forms".

Port `conformance/syntax/*.yaml` of godexer with `tools/port.py`. Drop the cases of `include`, `embed` with fills, `slot`, `trait`, `use` and of the YAML form. Change `formatted` where format.md prints a short form.

Acceptance criteria:

- A table in the pull request lists every dropped case with its reason.
- All files validate against the case schema.

#### 45. Port the check cases, part 1

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `conformance`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources".

Port `conformance/check/accepted.yaml`, `errors.yaml` and `templates.yaml` of godexer. Drop the cases of dropped constructs. Keep code and position as they are, unless a rule of Runcil changes them; list those cases in the pull request.

Acceptance criteria:

- All files validate against the case schema.
- No case uses an operation without a contract.

#### 46. Port the evaluate cases and contracts/functions.yaml

Repository: `rnclang/rnclang`. Labels: `milestone-2`, `spec`, `conformance`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources".

Port `conformance/evaluate/*.yaml` and `contracts/functions.yaml`. Add the functions `base64.encode`, `base64.decode`, `hex.encode`, `hex.decode`, `sha256` and `concat` to the contract and to values.md, with their exact results: base64 is the standard alphabet with padding; `base64.decode` and `hex.decode` give `bytes` and fail with `RCL4006` for text that does not fit; `hex.encode` writes lower case; `sha256` takes `bytes` or a `string` as UTF-8 and gives 64 hexadecimal digits; `concat` takes two or more lists of one element type.

Acceptance criteria:

- Each new function has at least four evaluate cases, with an error case where it has one.

#### 47. Values, part 2: float, duration, datetime, bytes, maps, any

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Values, part 1: the value type, strings, lists, records".

Complete the module `value` for the remaining kinds of design/architecture.md, section 5.2. Maps are arrays of key and value, sorted by key in the order of code points. A `datetime` keeps seconds in the payload and nanoseconds in the tag word. Add the text forms and the parsing of values.md, sections 3 to 10, and the typed notation for all kinds.

Acceptance criteria:

- Unit tests cover the tables of values.md, sections 3 to 10.
- The shortest text form of a float round-trips for one million random values.

#### 48. Standard functions: text and regular expressions

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Values, part 2: float, duration, datetime, bytes, maps, any".

Implement the functions of the groups "Strings" and "Regular expressions" of `functions.yaml` by values.md, sections 2 and 14. For regular expressions: validate the pattern against the subset of values.md with a parser of our own, then compile it with the crate `regex-lite`. Do not use the crate `regex`: it adds more than a megabyte to a program (design/runtime.md, section 10).

Acceptance criteria:

- The evaluate cases `text.yaml` and `regex.yaml` pass.
- A pattern outside the subset is rejected with `RCL4011`, also when `regex-lite` would accept it.

#### 49. Standard functions: collections, maps, order, numbers, versions, quoting, encoding

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Values, part 2: float, duration, datetime, bytes, maps, any".

Implement the remaining pure functions of `functions.yaml` except conversion and documents: `len` to `chunk`, `keys` to `emptyMap`, `sort`, `sortBy`, `min` to `round`, `version.*`, `quote.*`, `escape.*`, `default`, `expose`, and the new `base64.*`, `hex.*`, `sha256` and `concat`. `sha256` uses the crate `sha2`.

Acceptance criteria:

- The evaluate cases `collections.yaml` and `operators.yaml` pass, and the cases of the new functions.

#### 50. Standard functions: conversion, JSON and YAML

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Values, part 2: float, duration, datetime, bytes, maps, any".

Implement `parse`, `convert`, `bind`, `json`, `yaml`, `json.decode` and `yaml.decode` by values.md, sections 10 to 13. JSON: a parser of our own that rejects duplicate keys and keeps integers exact. YAML: the crate `saphyr-parser` for events (confirmed in design/runtime.md, section 2.1), and our own construction of values with the limits of values.md, section 18. Decoding against a type gives `RCL6103` with the path of the data.

Acceptance criteria:

- The evaluate cases `documents.yaml` pass.
- A program that calls no YAML function has no symbol of the YAML parser.

#### 51. Templates at run time

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Standard functions: text and regular expressions".

Implement the module `text`: the insertion of fragments with indentation and separators, sections, and the margin and chomping rules of block literals that are not done by the lexer, as language.md defines them.

Acceptance criteria:

- Unit tests cover fragments, indentation, separators and empty collections with the examples of language.md. The evaluate cases `templates.yaml` are run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).

#### 52. Split the value library into the crate rcl-value

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`.

Depends on: "Standard functions: text and regular expressions"; "Standard functions: collections, maps, order, numbers, versions, quoting, encoding"; "Standard functions: conversion, JSON and YAML"; "Templates at run time".

Move the modules `value`, `ops`, `func` and `text` out of `rcl-rt` into a new crate of the workspace, `rcl-value`. `rcl-rt` depends on it. `rcl-value` depends on nothing else of the workspace and uses no process, no file, no socket and no clock.

`runcil` links this crate, and only this crate, to fold constant expressions in the checker (design/architecture.md, section 3.5). Its functions are therefore the ones that a built program runs, from the same revision.

Acceptance criteria:

- `cargo tree -p rcl-value` lists no other crate of the workspace. A test fails if the crate names `std::process`, `std::fs`, `std::net` or `std::time::SystemTime`.
- The packs are built from the same sources as before: the size of `rt.bc` changes by less than one percent.
- One tag of the repository is the revision of the packs and of `rcl-value`.

#### 53. C interface: every operator, function, collection and template service

Repository: `rnclang/runtime`. Labels: `milestone-2`, `runtime`, `abi`.

Depends on: "Standard functions: text and regular expressions"; "Standard functions: collections, maps, order, numbers, versions, quoting, encoding"; "Standard functions: conversion, JSON and YAML"; "Templates at run time".

Export the rest of the value library. One function for each operator and operand type. One symbol `rcl_fn_<name>` for each standard function, all with the signature `i32 (ptr ctx, i32 pos, ptr types, ptr args, i64 count, ptr out)`. Constructors for maps and records, field and index reads, the presence tests, `rcl_collect` and `rcl_match`, which call functions of the module for each element or case, and the template services.

The interface number stays 1 until the first release.

Give `rcl_param` a pointer to a type description in the place of a type as text that the runtime parses: the kind of the type and the descriptions of its parts, for lists, maps, optional types and records. The text of the type stays, as a field for the help text (design/architecture.md, section 5.6). The module `cli` decodes an option and an argument file by the description.

Acceptance criteria:

- `docs/abi.md` is complete for expressions.
- The pack test calls each new function once.
- A parameter of a record type that the scenario declares is bound from an argument file, in a test of the pack.

#### 54. Lexer and parser, part 2: the whole expression and declaration grammar

Repository: `rnclang/runcil`. Labels: `milestone-2`, `syntax`.

Depends on: "Conformance harness: the stages syntax, check and evaluate"; "Port language.md: strings, block literals, conversion, templates, resources".

Add block literals with margins and chomping, `$[…]`, types with arguments and `?`, `type` declarations with `embed`, `params` blocks, `primary`, lists and blocks of fields, typed records, `collect`, `match` as a value, pipelines, calls with type arguments and named arguments, `template` with sections and `test`, `resources`, and `import`.

Acceptance criteria:

- The ported syntax cases for these constructs pass.
- The fuzz target of the lexer and one for the parser run ten minutes without a panic.

#### 55. Parser: the short forms

Repository: `rnclang/runcil`. Labels: `milestone-2`, `syntax`, `sugar`.

Depends on: "Lexer and parser, part 2: the whole expression and declaration grammar"; "Specify the short forms".

Add the forms S2 for blocks of fields, S3, S8 and S10 of design/sugar.md, and the `defaults` block. Each short form has a node or a flag of its own, so that the formatter can print what the author wrote. One level of fields on a line; a second level is an error with a hint to use a dotted key.

Acceptance criteria:

- The syntax cases of the short forms pass.

#### 56. Formatter, part 2: the whole grammar and format.md

Repository: `rnclang/runcil`. Labels: `milestone-2`, `fmt`.

Depends on: "Parser: the short forms"; "Write format.md: the canonical text"; "Port the syntax cases".

Extend the formatter to every construct and to every rule of format.md, with the choices between short and canonical forms. Add a fuzz test: for a random accepted source, the formatted text parses to a tree that equals the tree of the source apart from the short-form flags, and formatting twice gives the same text.

Acceptance criteria:

- All `formatted` cases pass.
- The fuzz test runs ten minutes without a finding.

#### 57. Checker, part 2: types, assignability, expected and common types

Repository: `rnclang/runcil`. Labels: `milestone-2`, `check`.

Depends on: "Lexer and parser, part 2: the whole expression and declaration grammar"; "Port the check cases, part 1".

Implement gdx.md, sections 4.1 to 4.11, as ported: composite and record types, embedding, generic types, `partial`, constraints, assignability, expected types and common types with the rule for integer literals, and the diagnostics of these sections.

Acceptance criteria:

- The check cases of these sections pass, or are on the list of expected failures with the issue that will remove them.

#### 58. Checker, part 3: presence, nullability and narrowing

Repository: `rnclang/runcil`. Labels: `milestone-2`, `check`.

Depends on: "Checker, part 2: types, assignability, expected and common types".

Implement language.md, sections on presence and on flow-sensitive checking: the presence of every expression, the places that accept a possibly missing or a nullable value, the tests and where their result holds, and the codes 2303 and 2304.

Acceptance criteria:

- The check cases of these sections pass.

#### 59. Checker, part 4: calls, overloads, pipelines, constants

Repository: `rnclang/runcil`. Labels: `milestone-2`, `check`.

Depends on: "Checker, part 3: presence, nullability and narrowing"; "Port the evaluate cases and contracts/functions.yaml"; "Split the value library into the crate rcl-value".

Implement the nine steps of a call, overloads, pipelines, `match` and `collect` as values, typed records with `forward`, and constant expressions. Add the crate `rcl-fold` (design/architecture.md, section 3.5). It evaluates a constant expression, as language.md defines one, with the functions of the crate `rcl-value` of the runtime repository, at the tag of the packs. The checker reports an evaluation error of a constant with its own code. It writes the value of every other constant into the plan as a literal, so that a program never evaluates the expression again. A switch for tests, the variable `RUNCIL_FOLD=off`, keeps the reports and leaves the expressions in the plan. `rcl-fold` handles constants and nothing else: `runcil` has no evaluator for other expressions.

Acceptance criteria:

- The check cases of these sections pass.
- A fuzz test generates well-typed constant expressions and asserts that `rcl-fold` never meets a value whose kind differs from the checked type.
- The plan of `values:` with `a: 1 + 2` holds the literal 3, and with `RUNCIL_FOLD=off` it holds the addition.

#### 60. Checker, part 5: templates, tests, resources; `runcil test`

Repository: `rnclang/runcil`. Labels: `milestone-2`, `check`.

Depends on: "Checker, part 4: calls, overloads, pipelines, constants".

Implement templates with parameters, values, sections, the three kinds of body and external files, the rules for names inside a template, `render`, template tests, and `resources`. Add the project loader for files that a template or a resource names, with the path rules of language.md. The plan names a resource by its path, its size and its SHA-256 digest and holds no bytes. `rcl-plan` gets a resource store, a map from a digest to bytes that the loader fills; `rcl-llvm` takes the bytes from it. The command `runcil test` needs generated code for templates; the issue "`runcil test`: build and run the template tests" adds it.

Acceptance criteria:

- The check cases `templates.yaml` pass.
- The tests of a module are checked and not run: a test with a wrong type of `expect` is an error of the check.

#### 61. rcl-eval, part 2: every expression

Repository: `rnclang/runcil`. Labels: `milestone-2`, `run`, `obsolete`.

Depends on: nothing.

Obsolete. `runcil` has no evaluator for the expressions of a plan. Expressions are executed by generated code only; the issue "rcl-llvm, part 2: every expression; evaluate cases in built form" covers them. The plan types are extended by the checker issues that produce each node.

Acceptance criteria:

- None. Close this issue.

#### 62. rcl-llvm, part 2: every expression; evaluate cases in built form

Repository: `rnclang/runcil`. Labels: `milestone-2`, `build`.

Depends on: "Checker, part 5: templates, tests, resources; `runcil test`"; "C interface: every operator, function, collection and template service".

Extend the generator to every expression node. Loops stay in the runtime: `collect`, sections and `match` values call `rcl_collect`, `rcl_match` and the template services with functions of the module.

Extend the harness: for the stage `evaluate`, compile all cases of a file into one program, one scenario function for each case, and run the program once for each case with the case index and the arguments in the typed notation on standard input. The harness links with `objects`; the issue "Link modes merged and objects; measure the link of the full runtime" adds the runs with `merged`. Run the evaluate cases a second time with `RUNCIL_FOLD=off`: the outputs must equal those with folding (design/architecture.md, section 3.5). Extend the plan types where a node is still missing, with their documentation in the crate `rcl-plan`.

Acceptance criteria:

- All evaluate cases pass in built form, on `linux/amd64` in CI.
- One case file costs one link.
- The evaluate cases give the same outputs with folding turned off.
- A nightly job compiles 1,000 random well-typed expressions into one program and compares the kind of each result with its checked type.

#### 63. `runcil test`: build and run the template tests

Repository: `rnclang/runcil`. Labels: `milestone-2`, `tool`.

Depends on: "rcl-llvm, part 2: every expression; evaluate cases in built form".

Implement `runcil test` by tool.md and design/architecture.md, section 10.1. For the given files, `rcl-llvm` writes one test program: one function for each `test`, which renders the template with the input, compares the result with the expected value by the rule of `==`, and reports the file, the position and the name of a test that failed. `runcil` builds the program through the build cache, with the link mode `objects` unless `--link` says otherwise, and executes it. The exit status is 0 if all tests passed, 1 if one failed, 2 for an invalid command line, and 3 if a file has errors. The tests of imported modules are not run.

Acceptance criteria:

- `runcil test` ends with 1 for a test whose result differs, and names the file, the position and the test.
- A test whose template cannot be evaluated counts as failed.
- A second `runcil test` of unchanged files links nothing.

### Milestone 3: execution

The rules around a step, and modules. From here on the run cases are the measure. They are run as built programs, through the world protocol.

#### 64. Port execution.md and the language text on steps and control

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources".

Port execution.md, and gdx.md, sections 14 to 16, 21 and 27, into `spec/execution.md` and language.md. Change: a group accepts `policy` with `timeout` and `allowFail`, with the meaning that they have for a module invocation; another policy on a group is `RCL2105` at its name (finding C13). Keep one table of the policies, in execution.md (finding C16). The common result fields are a closed set (finding X5).

Change the policies (design/spec-review.md, section 5.7). There are six: `timeout`, `attempts`, `delay`, `allowFail`, `changedWhen` and `failedWhen`. Leave out `backoff`, `maxDelay`, `retryOn` and `recovery`, the categories of failures, and the table of waits: the wait between two tries is `delay`. Section 3.2 says what is tried again. A try with the outcome `notStarted` or `completed` is. A try with the outcome `unknown` is only for an operation that is safe to repeat: one whose contract has the capability `reconciliation`, one with `readOnly`, a `probe`, or one with `creates` or `removes`. The failures that the design lists are never tried again.

The policy `timeout` is a `duration`, and a scenario cannot write "no deadline". Without the policy, an operation has the default deadline of its contract. Add the key `timeout` to the schema of contracts: a duration, or `none`. A contract without the key means 10 minutes. `none` means that the operation has no default deadline; the policy `timeout` of a step still gives it one. Three contracts say `none`, and execution.md names them as the only operations without a default deadline: `sleep`, which ends by itself, and `prompt` and `prompt.secret`, which wait for a person. The issues that write these contracts set the value. A group and a module invocation have no deadline without `timeout`.

Handlers keep the rule of gdx.md, section 27.2. Add two things. A handler that was notified and did not run, because a step of its scope failed or the run was canceled, is reported in an event `handler` with the state `pending` and its machine. And a tool has the option `--run-handlers`: with it, every handler of the run counts as notified.

Acceptance criteria:

- A run case shows a group with `allowFail` whose failure lets the run go on, and one with `timeout`.
- language.md has no second table of policy defaults.
- Run cases: a try with an unknown outcome is tried again for `file` and not for `exec`; an `exec` with `creates` is tried again; an operation without `timeout` fails with `RCL5003` at its default deadline, on the clock of the case.
- A run case shows a pending handler in the events of a run that failed, and one shows `--run-handlers`.

#### 65. operations.md: sleep, fail, sh, probe, creates and removes

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Contracts and operations of slice 1: message and exec"; "Port execution.md and the language text on steps and control".

Port operations.md of godexer, sections 3.6, 3.7, 5, 6 and 7, and gdx.md, section 12.11, on scripts. Add `stdin` to the contract of `exec`, with its rules of section 3.2: a `string` or `bytes`; a stream comes with network.md. Slice 1 left `stdin`, `creates` and `removes` out, and all three come back here. The variables of a script are `rcl_1`, `rcl_2`. The contract of `sleep` says `timeout: none`: it ends by itself and has no default deadline (design/spec-review.md, section 5.7).

Add `probe` (design/sugar.md, section 4): it has the arguments of `exec` without `okCodes` and `readOnly`; it is performed as an `exec` with `readOnly: true` that accepts every exit code; its result has the fields of `exec` and `ok`, a `bool` that is true for the exit code 0. A dry run performs it. Add the contract key that marks an operation as another form of `exec`.

Two things are needed in phase 1 that the issue "Write runtime-contract.md, first version" was to do, and they are done here (constraint B5). Add the contract key `changed`, the value of `changed` after a success: `false`, `null` or `computed`. State the closed list of capabilities in operations.md, with what each means for a dry run and for a new try (finding X4 of design/spec-review.md).

Acceptance criteria:

- Contracts of `sleep`, `fail`, `sh` and `probe` are in `core.yaml`.
- Run cases for `sleep`, on the clock of the case: one of 20 minutes without `timeout` succeeds, and one with a shorter `timeout` fails with `RCL5003`.
- Run cases for `probe`: exit code 0, another code, a program that is not found.
- Run cases for `stdin`, `creates` and `removes` of `exec`.
- For each operation of `core.yaml`, the contract answers: what does a dry run do, what is `changed` after a success, is it safe to perform again.

#### 66. Port the language text on modules; one import statement

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Port language.md: strings, block literals, conversion, templates, resources".

Port gdx.md, sections 13 and 18. Changes: `import` is the only statement that brings names in; a path that starts with `./` or `../` names a module file, every other path names a package; the direct form is the only form of a module invocation; `include`, `slot`, `fill`, `trait` and `use` are reserved words without a meaning. `embed` keeps its meaning in a `type` declaration and in a `params` block: record embedding stays. At the start of a statement `embed` is reserved, because scenario embedding is not part of Runcil. Remove the rule that a file name selects a YAML form.

Acceptance criteria:

- The reserved words are in the token classes of the grammar.
- A syntax case shows that `include x:` is an error with the code for a reserved name.
- A syntax case shows the same error for `embed "./x.rcl":` as a statement, and another one accepts `embed` in a `type` declaration and in a `params` block.

#### 67. Port events.md; add the event output

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`.

Depends on: "Port values.md, diagnostics.yaml and the conformance README".

Port events.md. Add the event `output`: it has the common fields, `stream` with `stdout` or `stderr`, and `text`. A piece does not split a character. No such event is reported for a result field that is sensitive. A tool reports these events only when it is asked to (finding C4).

Acceptance criteria:

- The example of the document has an `output` event.
- README.md no longer says that the format is not fixed.

#### 68. Specify the world protocol for built programs

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`, `conformance`.

Depends on: "Port events.md; add the event output".

Extend `conformance/README.md` with the protocol of design/backends.md, section 4.1: the variable `RUNCIL_WORLD=fd:R,W`, one JSON object on each line, the messages `open`, `call`, `close`, `sleep` and `secret` with their answers, the clock of a case, and cancellation at a time of the case. Say how a harness passes the case index and the arguments, and how it reads events, output and status.

Acceptance criteria:

- The document has one complete exchange for a run case with two calls and a wait.
- It names no implementation language.

#### 69. Port the run and check cases of execution, processes and modules

Repository: `rnclang/rnclang`. Labels: `milestone-3`, `spec`, `conformance`.

Depends on: "Port execution.md and the language text on steps and control"; "operations.md: sleep, fail, sh, probe, creates and removes"; "Port the language text on modules; one import statement".

Port `conformance/run/execution.yaml`, `processes.yaml`, `modules.yaml`, `handlers.yaml`, `recovery.yaml`, `skip.yaml` and `conformance/check/execution.yaml`, `processes.yaml`, `modules.yaml`, `handlers.yaml`. Rewrite cases that use `include` to the direct form. Drop the recovery cases that need a session type other than `local`; the session milestone ports them.

Drop the cases of `backoff`, `maxDelay`, `retryOn` and `recovery`, or rewrite them to the rule of execution.md that the outcome of a try decides. The pull request lists them.

Acceptance criteria:

- All files validate against the case schema.
- The pull request lists every case that was changed by hand, with the reason.

#### 70. Engine, part 2: policies, tries, deadline, conditions, output

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `engine`.

Depends on: "Engine, part 1: a sequence of steps".

Implement execution.md, section 3: the evaluation of policies, tries with `attempts` and `delay`, the rule that the outcome of a try decides whether it is tried again, `failedWhen`, `changedWhen`, `allowFail`, and the deadline of `timeout`. Every operation has a deadline: that of its step, or the default of its contract, which is 10 minutes when the contract names none. The one exception is a contract with `timeout: none`, which `sleep` and the two prompts have: such an operation has a deadline only when its step gives one. The clock is the one that the engine was given, so a test does not wait.

The step table gets its optional parts as a list of properties, each with a key from `abi.json`, a position and a function, in the place of one word for each part: guard, description, output and the policies now, `each` later (design/architecture.md, section 5.6).

Acceptance criteria:

- The run cases of policies pass with a scripted clock.
- The wait between two tries is `delay`, on the scripted clock.
- An operation without `timeout` that never ends fails with `RCL5003` after its default deadline.
- An operation whose contract says `timeout: none` runs past 10 minutes of the scripted clock. With `timeout` on its step it fails with `RCL5003`.
- `abi.json` lists the property keys, and the pack test builds a step with a policy.

#### 71. Engine, part 3: hooks, groups, selection, handlers, modules

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `engine`.

Depends on: "Engine, part 2: policies, tries, deadline, conditions, output".

Implement `on failure` and `always`, groups with values, outputs and the policies `timeout` and `allowFail`, `match` steps, handlers with notification, deduplication and the order of execution.md, and module invocations: a frame of its own, defaults, the output, the result of language.md.

After a failure or a cancellation, report each handler that was notified and did not run in an event `handler` with the state `pending` and its machine. With the option `--run-handlers` of the module `cli`, every handler of the run counts as notified (design/spec-review.md, section 5.7).

Acceptance criteria:

- The run cases `handlers.yaml`, `modules.yaml` and `skip.yaml` pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).
- A test shows the pending event after a step that fails, and no such event when the handler ran.

#### 72. Engine, part 4: repetition, concurrency, failure limits

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `engine`.

Depends on: "Engine, part 3: hooks, groups, selection, handlers, modules".

Implement execution.md, sections 5 and 6.1, with threads as design/runtime.md, section 7, describes: worker threads up to `concurrency`, iterations that start in the order of the collection, `maxFailures`, the aggregate result with `items` and `iterations`, batches of a group between value blocks. Events pass through one lock and keep the order of each frame.

Acceptance criteria:

- The run cases with `interleaved` pass.
- A test runs 200 iterations with `concurrency: 16` under the thread sanitizer of the nightly toolchain, in a CI job that may fail without blocking.

#### 73. Engine, part 5: cancellation and signals

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `engine`.

Depends on: "Engine, part 4: repetition, concurrency, failure limits".

Implement execution.md, section 8, and the signals of tool.md: a cancellation flag that every wait and every blocking call observes, the ending of running processes with `SIGTERM`, five seconds, then `SIGKILL` to the process group, hooks that still run within the cleanup limit of 30 seconds, a second signal that ends the cleanup, and `SIGHUP`.

Acceptance criteria:

- The run cases with `cancelAt` pass.
- A test sends `SIGINT` to a program that runs `sleep 60` in a child and finds no process left after one second.

#### 74. Processes complete: environment, working directory, input, creates and removes

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `host`.

Depends on: "The machine interface, `local`, and the operations message and exec".

Complete `exec` on `local`. `env` and `workdir` work since milestone 1. This issue adds `stdin` from a string or from bytes with a writer thread, `creates` and `removes` with the check by `stat`, and the `output` events when the sink asks for them.

Acceptance criteria:

- The run cases `processes.yaml` pass.
- A process that does not read its input does not block the engine.

#### 75. The JSON event sink

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `events`.

Depends on: "Events and the text sink"; "Engine, part 3: hooks, groups, selection, handlers, modules".

Implement the second sink of the module `event`: the stream of events.md, one JSON object on each line, with redaction by the marks of the step tables. The option `--events json` of the module `cli` selects it; `--verbose` asks the text sink for process output, and for one line for each step that its guard skipped: `skipped`, the name of the operation and the position. Add to the text sink (design/runtime.md, section 9): the machine, the command as a list with redacted parts and the exit code in the block of a failure; one line each minute for a step that still runs, when there is no terminal; and, after a failure, the list of pending handlers with their machines.

Acceptance criteria:

- A golden test compares the stream of a run with a group, a repeated step, a retry and a failure, with a fixed clock.
- Without a terminal, a step of three minutes on the scripted clock prints three lines.

#### 76. The scripted host and the world protocol

Repository: `rnclang/runtime`. Labels: `milestone-3`, `runtime`, `conformance`.

Depends on: "Engine, part 5: cancellation and signals"; "Specify the world protocol for built programs".

Implement the module `world`, behind the cargo feature `world`: a machine provider that speaks the protocol of `conformance/README.md` over the file descriptors that `RUNCIL_WORLD` names, a clock that the harness moves, and secrets from the harness. `xtask pack --variant test` builds a pack with the feature. A pack without it has no code of this module.

Acceptance criteria:

- A test program built with the test pack passes five run cases that a Rust test drives over pipes.
- The symbols of the module are absent from the normal pack.

#### 77. Parser and checker: steps, results, policies, hooks, groups, repetition, selection, handlers

Repository: `rnclang/runcil`. Labels: `milestone-3`, `check`.

Depends on: "Checker, part 5: templates, tests, resources; `runcil test`"; "Port the run and check cases of execution, processes and modules".

Parse and check: `each` with one or two names, `concurrency`, `maxFailures`, `policy`, `notify`, `sensitive`, `on failure`, `always`, `group` with its parts and its policies, `match` steps, `handler`. Implement what the checker knows about results (language.md and execution.md, section 9), the rule for steps of one batch, and the diagnostics of execution.md, section 10. Turn `sh` and `probe` into `exec` by the contract key `form`. Extend the plan types, with their documentation in the crate `rcl-plan`.

Acceptance criteria:

- The check cases `execution.yaml`, `processes.yaml` and `handlers.yaml` pass.

#### 78. Checker: modules, imports, forwarding, the project loader

Repository: `rnclang/runcil`. Labels: `milestone-3`, `check`.

Depends on: "Parser and checker: steps, results, policies, hooks, groups, repetition, selection, handlers".

Implement `rcl-project`: the project root, path rules, symbolic links, size limits. Implement imports with the default alias (S8), cycles, what a module exports, the generated types `Args`, `Params` and `Output`, direct invocation, `forward` with `only` and `except`, binding precedence, and the result of an invocation.

Acceptance criteria:

- The check cases `modules.yaml` pass.
- A path that leaves the project root is `RCL2106`.

#### 79. Checker: defaults, one item for a list, output fields through the result

Repository: `rnclang/runcil`. Labels: `milestone-3`, `check`, `sugar`.

Depends on: "Checker: modules, imports, forwarding, the project loader"; "Specify the short forms".

Implement S6, S7 and S9 of design/sugar.md. `defaults` copies its entries into each matching invocation of its scope that does not give them; the expression is checked at the `defaults` block. An argument whose contract has `single: true` accepts one element. A field read on a result that names no result field is rewritten to a read of the output. The plan holds the canonical form only (constraint B6).

Acceptance criteria:

- The check cases of S6, S7 and S9 pass.
- The plans of a short source and of its canonical source are equal apart from positions.

#### 80. rcl-interp and rcl-llvm, part 3: every kind of step, and modules

Repository: `rnclang/runcil`. Labels: `milestone-3`, `run`, `build`.

Depends on: "Checker: defaults, one item for a list, output fields through the result"; "Engine, part 5: cancellation and signals"; "Processes complete: environment, working directory, input, creates and removes".

Extend the LLVM backend to the whole plan: policies, hooks, groups, repeated steps, `match` steps, handlers, module invocations. It writes each sequence as a table and each module once. Export the needed table types from the runtime in the same change of `docs/abi.md`.

The crate `rcl-interp` of the first design does not exist. `runcil run` executes a built program, so this backend is the only reader of the plan that runs a scenario.

Acceptance criteria:

- `examples/` gets a scenario with a module, a repeated group and a handler. CI runs it with `runcil run` and compares its event stream and its output with golden files, apart from times.

#### 81. Conformance harness: the run stage, in the process and with built programs

Repository: `rnclang/runcil`. Labels: `milestone-3`, `conformance`.

Depends on: "rcl-interp and rcl-llvm, part 3: every kind of step, and modules"; "The scripted host and the world protocol"; "The JSON event sink".

Extend `rcl-conformance` to the stage `run`. The harness compiles all cases of a file into one program with the `test` variant of the pack and drives each case through the world protocol (constraint B9). It compares `calls` with the events of the run, and `status`, `output` and `error`.

A case is not run in the process of the harness. `runcil` does not load the runtime, and a case is run as a user runs a scenario: as a built program.

The harness links with `objects`. The issue "Link modes merged and objects; measure the link of the full runtime" adds the runs with `merged`.

Acceptance criteria:

- All ported run cases pass on `linux/amd64`, on every pull request.
- One case file costs one link.
- The job reports its elapsed time. Above ten minutes, the case files are built in parallel.

#### 82. `--events json`, `--verbose` and progress on a terminal

Repository: `rnclang/runcil`. Labels: `milestone-3`, `tool`.

Depends on: "Conformance harness: the run stage, in the process and with built programs".

`runcil run` passes `--events text|json` and `--verbose` on to the program, which has them through the module `cli` of the runtime. Add the size test for the local sample of design/runtime.md, section 10.

Acceptance criteria:

- An integration test compares the JSON stream of `runcil run` for one scenario with a golden file, apart from times.

#### 83. Link modes merged and objects; measure the link of the full runtime

Repository: `rnclang/runcil`. Labels: `milestone-3`, `build`.

Depends on: "Packs: the runtime also as native objects"; "Conformance harness: the run stage, in the process and with built programs".

The option `--link` and its defaults exist since milestone 1: `objects` for `run`, `test` and the harness, `merged` for `build`. This issue holds the two modes to the same behavior and measures them with the full runtime (design/architecture.md, section 4.3).

Add a CI job that runs the conformance cases of `evaluate` and `run` with `RUNCIL_LINK=merged`: all of them every night and on a release tag, and a sample of 40 run cases on every pull request.

Add a second job on a Linux runner. It builds the three sample programs of design/runtime.md, section 10, in both modes with an empty cache. It writes into the job summary and into `docs/measurements.md`: the elapsed time and the processor time of each link, and the size of each program.

Acceptance criteria:

- The nightly job passes with all cases in `merged`.
- A case that passes in one mode and fails in the other fails CI, and the report names the mode.
- The numbers of both modes are in `docs/measurements.md`.

### Milestone 4: the local machine

Files, secrets and the first state operations. The composed operations are written in Runcil and live in the specification repository.

#### 84. operations.md: file, directory, link and the fs operations

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`.

Depends on: "operations.md: sleep, fail, sh, probe, creates and removes".

Port operations.md of godexer, section 4, with the names of design/spec-review.md, section 5.2: `file` (was `writefile`), `fs.read` (was `readfile`), `fs.stat`, `fs.list`, and `mode` (was `permissions`).

Replace one rule of GDX. There, a new file has its final permissions before it has its content. With an owner or a group to set, that mode could let a group read the content that the scenario did not name. In Runcil a new file is created so that only the user of the session can read it; it gets its content, then its owner and its group, then its mode, and only then takes the place of the target. `content` is a `string` or `bytes` in this issue; the type `stream` arrives with the network milestone. Add to `file`: `owner` and `group`, each a name or a number; `state` with `"present"` (the default) and `"absent"`; without `content`, the operation sets owner, group and mode of a file that exists and fails with `RCL5201` otherwise. Add `fs.bytes`: a path and `limit` (default 1048576), output `bytes`, failure `RCL5008` above the limit. Make `directory` a primitive operation with `owner`, `group`, `mode` and `state`; `"absent"` removes an empty directory and fails with `RCL5204` for one that is not empty. Add `link` with `to`: it makes a symbolic link, replaces a link that points elsewhere, and fails with `RCL5203` if the path is something else. State for each what it compares in a dry run.

Add three rules for `file` (design/spec-review.md, section 5.7). `validate` is a command, written like `cmd` of `exec`. It runs on the machine of the file, with the path of the new file as its last argument, after the file has its content, owner and mode and before it takes the place of the target. If the command fails, the operation fails with the new code `RCL5206 ValidationFailed`, with the end of its standard error, and the target is as it was. A dry run does not run it. A file that replaces another keeps the SELinux label of that file, and a new file gets the label that the policy has for its path: say this in the place of the sentence of GDX that extended attributes are not kept. The new file is flushed to permanent storage before it replaces the target. A session type that reaches its machine through a shell does this with `sync`, and promises it as far as the `sync` of that machine does: on macOS, a loss of power soon after a write can lose it. A failure of `file` always comes before the new file takes the place of the target, so after a failure the target is as it was. A problem after that point, such as a directory that cannot be flushed, does not fail the operation: `changed` is `true`, and a tool reports the problem on standard error.

Acceptance criteria:

- Each operation has its contract in `core.yaml` and a table of results and failures.
- The section on `file` gives the order for a new file: private, content, owner and group, mode, replace.
- Run cases cover every row of those tables.
- Run cases for `validate`: a command that accepts, one that fails with the target unchanged, and a dry run without a call.

#### 85. Port secrets.md; add prompt, prompt.secret, random.string and the record run

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`.

Depends on: "Port execution.md and the language text on steps and control".

Port secrets.md and gdx.md, section 24. The environment variable of a secret is `RUNCIL_SECRET_` and the name. Add one source for a program, next to `--secret-env` and `--secret-file`: `--secret-fd name=N` reads the value from the open file descriptor `N` to its end. State that the variables `RUNCIL_SECRET_…` are not passed on to the processes of a scenario. In the part of section 24.4 about files, replace "final permissions from the moment it holds the content" by the rule of operations.md: a new file is readable by the user of the session only, until it has its owner, its group and its mode.

Add to operations.md: `prompt` with the primary argument `text`, `default` and `allowEmpty`, output `string`; `prompt.secret` with `text`, `confirm` and `default`, output sensitive. Both read a line from the terminal of the program; without a terminal they give the default or fail with the new code `RCL5009 NoTerminal`. A dry run performs both. Both contracts say `timeout: none`: a prompt waits for a person and has no default deadline (design/spec-review.md, section 5.7). `random.string` with `length` (1 to 4096) and `alphabet` (default: letters and digits), output sensitive; a dry run gives an unknown output. Add its argument `path`, by design/spec-review.md, section 5.4, for a value that must be the same in every run: with `path` the operation works on the target; if the file exists, its content without the line feed at its end is the value and `changed` is `false`; if not, the value is made and written with one line feed, and `changed` is `true`. The file is written whole: the value goes into a temporary file in the same directory, which is then linked to the path with `link`, and `link` fails if the path exists. So no run leaves an empty file, and two runs agree on one value. An empty file is an error that names the path. The file is made with the mode `0o600` for the user of the session, and `owner`, `group` and `mode` change that by the rules of `file`. It is created in one step and never replaced. A dry run reads a file that exists; for one that does not, it writes nothing, the step is planned, and the output is unknown.

Add the predeclared record `run` to language.md: `started`, a `datetime`, and `id`, a `string`.

Change one default of section 2 (design/spec-review.md, section 5.7): `stdout`, `stderr` and `text` of a process are not public if the process got a value that is not public, in `env`, in `stdin` or in its command through `expose`. With `sensitive: false` on the step, its output is public again. A failure of such a step still reports its code, its position, its machine and the exit code.

Acceptance criteria:

- Contracts and cases for the three operations.
- A check case shows that the output of `prompt.secret` is rejected in `message`.
- Run cases for `random.string` with `path`: a file that exists, one that does not, and a dry run of each.
- Check cases: the output of an `exec` with a secret in `env` is rejected in `message`, and accepted with `sensitive: false`.

#### 86. How a module is an operation; the layout of std/

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`, `std`.

Depends on: "Port the language text on modules; one import statement".

Add to language.md the rules of design/extensions.md, section 3.1: a manifest maps an operation name to a module; the parameters, the primary parameter and the output of the module are the contract; the operation is one step in the events; a failure inside is reported at the invocation with the inner position as a detail; its calls of `host` are not listed in `calls` of a run case.

Define the layout `std/prelude/` for the composed operations of the prelude, with one manifest, and `std/<name>/` for each standard package.

An operation that is a module is listed in a profile only if every operation that its module can reach is in that profile. A check of the specification repository holds this for each profile, so that `RCL2104` is always reported at the invocation in the scenario.

The manifest has two more keys for an operation. `timeout` is its default deadline, always a duration and never `none`; it holds for the invocation, and the inner steps then have no deadline of their own. `once: session` is for an operation without arguments whose result is the same for a whole session: the engine performs it once for each session and gives that result to every later invocation.

Acceptance criteria:

- `std/prelude/package.yaml` exists and validates against a schema that this issue adds.
- The check fails for a profile that lists `package` and not `exec`.

#### 87. operations.md: facts, package, service, user

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`, `std`.

Depends on: "operations.md: file, directory, link and the fs operations"; "How a module is an operation; the layout of std/".

Port operations.md of godexer, sections 8 and 9, and write the modules in `std/prelude/`.

Changes: `facts` also gives `os.family` (by the table of section 9.2), `os.major` (an `int`, or missing) and `arch` (`amd64` for `x86_64`, `arm64` for `aarch64`, otherwise the machine type). `package` gets `version` (allowed with exactly one name; passed as `name=version` to `apt` and `apk`, and as `name-version` to `dnf`, `yum` and `zypper`) and the state `"latest"`. `service` keeps the states `started` and `stopped`; `service.restart` and `service.reload` are operations of their own with the calls that the old states had. New: `facts.user` (calls `id -u`, `id -un` and reads `HOME` with `sh`); `user` with `uid`, `group`, `groups` (marked `single`), `append`, `shell`, `home`, `system`, `state` (probe `getent passwd`, then `useradd`, `usermod` or `userdel`); `user.group` with `gid`, `system`, `state` (probe `getent group`, then `groupadd` or `groupdel`).

For each operation, list its calls of `host` in order, as the existing sections do.

Three rules (design/spec-review.md, section 5.7). Every call of `apt-get` has the option `-o DPkg::Lock::Timeout=300`, so that it waits for the lock of the package manager, and no call has an option that overrides a held package. The system of a machine is read once for each session: `package`, `service` and `user` call `facts` in the place of their own read of `/etc/os-release`, and the manifest marks `facts` with `once: session`. The manifest gives `package` the default deadline `timeout: 30m`.

Acceptance criteria:

- The run cases `state.yaml` and `facts.yaml` are ported and extended: each new argument and each new operation has cases for 'nothing to do', 'changes' and one failure.
- Each module in `std/prelude/` is at most 120 lines.
- A run case with two `package` steps on one machine has one read of `/etc/os-release` in its `calls`.

#### 88. operations.md: file.line and file.block

Repository: `rnclang/rnclang`. Labels: `milestone-4`, `spec`, `std`.

Depends on: "operations.md: facts, package, service, user".

Define and write as modules in `std/prelude/`:

`file.line path`: `line` (required), `pattern` (a regular expression), `state`, `create` (default false), and `owner`, `group`, `mode` and `validate`, which are passed on to `file`. The argument is not called `match`: that word cannot name a parameter of a module (language.md, section 3.3). Present without `pattern`: if no line equals `line`, append it. Present with `pattern`: `pattern` must find `line` itself. Otherwise the operation fails with `RCL4005` before it reads the file; the checker tests no values of a module operation (language.md, section 13.16). If exactly one line matches, it is replaced. If none matches, the line is appended. If more than one line matches, the operation fails with `RCL5006`, names the numbers of the lines, and writes nothing (design/spec-review.md, section 5.7). Absent: remove every line that equals `line`, or that matches. The file must exist (`RCL5201`), unless `create` is true: then a file that does not exist counts as empty, and the present state creates it. A final line feed is kept or added.

`file.block path`: `content` (required), `marker` (default `# {mark} MANAGED BLOCK`, where `{mark}` becomes `BEGIN` and `END`), `state`, and `create`, `owner`, `group`, `mode` and `validate` as for `file.line`; the last four are passed on to `file`. It replaces the lines between the two markers, or appends markers and content.

Both read with `fs.read`, compute the new text with pure functions, and write with `file`, so a dry run shows a diff.

Acceptance criteria:

- Run cases: the line is there, is not there, replaces a match, does not match its own pattern, and meets two lines that match; the block is new, is changed, is equal; a file that does not exist, without `create` (a failure) and with it (the file is made with the given owner, group and mode).
- Run cases for `validate`, of `file.line` and of `file.block`: a command that accepts, and one that fails with `RCL5206` and leaves the file as it was.

#### 89. local: stat, list, read, write, remove, link, owners and groups

Repository: `rnclang/runtime`. Labels: `milestone-4`, `runtime`, `host`.

Depends on: "The machine interface, `local`, and the operations message and exec".

Implement the file calls of the machine interface for `local` by design/runtime.md, section 6: describing a path without following a link, listing in the order of names, reading through a reader, and writing by its ten steps: compare; a new file with the mode `0o600`; content; owner and group; the final mode; the SELinux label, which is the extended attribute `security.selinux` of the file that is replaced, where `/sys/fs/selinux` exists, or `restorecon` for a path that had no file; the validation command; a flush of the file; rename; a flush of the directory. A flush is `fsync`. On macOS it is `fcntl` with `F_FULLFSYNC`, which `File::sync_all` calls there, and `fsync` on a file system that does not have that call. The rename is the point of success: if `restorecon` or the flush of the directory fails after it, the call succeeds, says that the file changed, and returns a warning with the path and the reason. A file system that cannot flush a directory gives no warning. Before it has its final owner, group and mode, the new file is readable by the user of the session only. Resolve an owner or group name through the files of the system, then through `getent`.

Acceptance criteria:

- Tests with a temporary directory cover every rule of operations.md for files: links, a missing directory, wrong kinds, a file that is not text, an owner that cannot be kept.
- After every failure the target is unchanged and no temporary file is left.
- A flush of the file that fails is a failure, with the target unchanged. A flush of the directory that fails after the rename is a success that says `changed` and returns one warning.
- A test writes a file with a group and the mode `0o640` into a directory with the set-group-ID bit and another group. A hook between the steps asserts that the new file has no permission bit for group or others until it has the requested group.
- A validation command that fails leaves the target unchanged and no temporary file.
- A test with a machine that records its calls covers the label step. `docs/testing.md` says how to test it on a host with SELinux before a release.

#### 90. Operations: file, fs.read, fs.bytes, fs.stat, fs.list, directory, link

Repository: `rnclang/runtime`. Labels: `milestone-4`, `runtime`.

Depends on: "local: stat, list, read, write, remove, link, owners and groups"; "operations.md: file, directory, link and the fs operations".

Implement the operations against the machine interface, each with its compare function for a dry run. Generate the constant facts of each operation (sinks, capabilities, `changed`) from `core.yaml` in a build script; the engine reads these and has no list of operation names (constraint B5).

`file` passes `validate` on to `write` of the machine. A failure of the command is `RCL5206`. A warning that `write` returns does not change the result of the step: the run prints it on standard error, with the path and the position of the step.

Acceptance criteria:

- The run cases of these operations pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).
- A search of the engine module finds no operation name in a string.

#### 91. Secrets: wiped memory, sources, redaction marks

Repository: `rnclang/runtime`. Labels: `milestone-4`, `runtime`, `secrets`.

Depends on: "Engine, part 3: hooks, groups, selection, handlers, modules"; "Port secrets.md; add prompt, prompt.secret, random.string and the record run".

Implement design/runtime.md, section 8, and secrets.md, section 8, for a program: the flag that makes allocations wiped on free while a sensitive expression is evaluated; the sources `--secret-env`, `--secret-file`, `--secret-fd`, the variable `RUNCIL_SECRET_name` and the prompt; removing the variables `RUNCIL_SECRET_…` from the environment that processes inherit; turning off core dumps when the first secret is loaded; redaction in both sinks by the marks of the tables.

Acceptance criteria:

- A test runs a scenario with a secret in `env` and in `stdin` and finds the secret in no argument of any process and in no event.
- All secrets that cannot be obtained are reported together, and the program ends with 2.
- A secret that is given with `--secret-fd` reaches the program. A process of the scenario sees no variable whose name starts with `RUNCIL_SECRET_`.

#### 92. Operations: prompt, prompt.secret, random.string; the record run

Repository: `rnclang/runtime`. Labels: `milestone-4`, `runtime`.

Depends on: "Secrets: wiped memory, sources, redaction marks".

Implement the three operations. Reading from the terminal opens `/dev/tty`; a secret is read without echo. `random.string` reads the random source of the system. With `path` it reads the file through the machine of its target, or makes the value and creates the file with exclusive creation; if the file appeared in between, it reads that value. The engine provides `run.started` and `run.id`; the id is the start time in UTC as `YYYYMMDDTHHMMSSZ`, a hyphen, and eight hexadecimal digits.

Acceptance criteria:

- Tests drive the prompts through a pseudo terminal.
- Without a terminal and without a default, `prompt` fails with `RCL5009`.
- Two runs of a scenario with `random.string` and `path` give the same value, and the second reports no change.

#### 93. Checker: secrets, levels, sinks, expose, sensitive

Repository: `rnclang/runcil`. Labels: `milestone-4`, `check`.

Depends on: "Checker: defaults, one item for a list, output fields through the result"; "Port secrets.md; add prompt, prompt.secret, random.string and the record run".

Implement secrets.md, sections 1 to 6 and 9: `secret` declarations, the three levels of every expression, the levels of result fields, the class of every sink from the contracts, `expose`, the property `sensitive`, with its value `false` for the output of a process that got a secret, secrets of a module through `using`, and the positions of `RCL2401`. Write the marks into the plan: which arguments and result fields are redacted, which expressions are not public.

Acceptance criteria:

- The check cases of secrets pass.
- The plan holds no value of a secret.

#### 94. Operations that are modules: std/prelude compiled into runcil

Repository: `rnclang/runcil`. Labels: `milestone-4`, `check`, `std`.

Depends on: "Checker: secrets, levels, sinks, expose, sensitive"; "How a module is an operation; the layout of std/"; "operations.md: facts, package, service, user".

Read `std/prelude/package.yaml` and its modules from the pinned files of the specification (`rnclang/std/prelude/`) at build time and compile them into the binary. The checker binds an invocation of such an operation against the parameters of its module. The engine gets a flag on the invocation that makes it one step in the events. The LLVM backend treats it as a module invocation (constraint B7).

The plan marks the invocation of an operation whose manifest says `once: session`, and gives an operation that is a module the default deadline of its manifest.

Acceptance criteria:

- The run cases `state.yaml` and `facts.yaml` pass.
- A built program that uses `package` only has no code of the module of `user`.

#### 95. Secrets and the project manifest in `runcil run`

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

#### 96. Port dry-run.md and its cases

Repository: `rnclang/rnclang`. Labels: `milestone-5`, `spec`.

Depends on: "operations.md: file.line and file.block"; "Port secrets.md; add prompt, prompt.secret, random.string and the record run".

Port dry-run.md and `conformance/run/dry-run.yaml`. Remove the stale points of section 11 (findings C5 and C6). Add rows for the new operations: `probe`, `prompt` and `prompt.secret` are performed; `random.string` is left out; `file`, `directory` and `link` compare; `file.line` and `file.block` follow from their steps. Port the options `--dry-run` and `--exit-code` and the report into tool.md.

Acceptance criteria:

- Each operation of the prelude has a row in the table of section 2.
- New cases: a `file.line` that would change a file shows a diff; a `prompt` answers in a dry run.

#### 97. The dry-run mode: unknown values, states of a step, handlers

Repository: `rnclang/runtime`. Labels: `milestone-5`, `runtime`, `engine`.

Depends on: "Operations: file, fs.read, fs.bytes, fs.stat, fs.list, directory, link"; "Engine, part 5: cancellation and signals".

Implement the mode "dry run" behind the mode interface of design/runtime.md, section 3.2, without a new branch in the execution path: perform, compare or leave out by the capabilities of the contract; the result of a left-out operation; the five states of a step; steps that follow left-out work; the prediction of handlers; sessions that are not opened for left-out operations. Expression functions return the status 2 for unknown, and the engine applies the table of dry-run.md, section 3.3.

Acceptance criteria:

- The dry-run cases pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).
- The execution function of the engine has no test for the mode outside the calls of the mode interface.

#### 98. The report of a dry run, with diffs

Repository: `rnclang/runtime`. Labels: `milestone-5`, `runtime`, `events`.

Depends on: "The dry-run mode: unknown values, states of a step, handlers".

Add to the events the fields `state`, `diff` and `failure` of dry-run.md, section 9. Add the report for a person to the text sink: every planned or unknown step with its position, operation, description and `changed`; the diff of each file in the unified format, never for content that is not public; handlers that would run and that may run; a last line with counts, among them the number of steps that the dry run could not judge. For content that is not text, or that is larger than 1 MiB, the report gives the size and the SHA-256 in the place of a diff. Implement `--exit-code` with the status 4.

Acceptance criteria:

- A golden test compares the report for a scenario with a changed file, an unknown guard and a handler.

#### 99. Unknown values in rcl-eval and rcl-llvm; `--dry-run`

Repository: `rnclang/runcil`. Labels: `milestone-5`, `run`, `build`.

Depends on: "The report of a dry run, with diffs"; "Operations that are modules: std/prelude compiled into runcil"; "Port dry-run.md and its cases".

The generated functions return the status of the runtime function that met an unknown value, and the engine applies dry-run.md, section 3.3. Add the tests for every kind of expression. `runcil run --dry-run` and `--exit-code` pass the options on to the program, which has the mode.

`runcil` has no evaluator of its own, so the crate `rcl-eval` of the title does not exist and nothing else changes in `runcil`.

Acceptance criteria:

- The dry-run cases pass.
- `runcil run --dry-run --exit-code` ends with 4 when a file would change and with 0 on a second run after a real run.

### Milestone 6: advice and the first standard packages

The linter, and the packages that the real tasks need most.

#### 100. Advice codes RCL7001 to RCL7014

Repository: `rnclang/rnclang`. Labels: `milestone-6`, `spec`, `lint`.

Depends on: "Port values.md, diagnostics.yaml and the conformance README".

Add the codes of design/architecture.md, section 9, to `diagnostics.yaml`, with name, title and position. Add a stage `lint` to the conformance suite: a case has `source` or `files`, and `advice`, the list of codes and positions that a linter reports, in order. A case can set rules to `off`. State in README.md that a tool need not report advice.

Add `RCL7015` from the same table: a process that can change a machine has no `creates`, `removes`, `when` or `changedWhen`, so every run performs it and reports a change. `changedWhen` alone is enough for the rule, although the process still runs every time: with it the author says when the process changed something.

Acceptance criteria:

- Each code has at least one case that reports it and one that does not.
- For `RCL7015`, a process with `changedWhen` and nothing else gets no advice.

#### 101. rcl-lint: the framework and the rules that need the tree

Repository: `rnclang/runcil`. Labels: `milestone-6`, `lint`.

Depends on: "Formatter, part 2: the whole grammar and format.md"; "Advice codes RCL7001 to RCL7014".

Implement `runcil lint` by design/architecture.md, section 9: advice on standard error, `--deny`, the section `lint` of `runcil.yaml` with `off`, `advice` and `error`, and the comment `# lint: allow CODE` before a step. Implement the rules 7002, 7003, 7004, 7011 and 7013. Rule 7004 has a table from program names and first arguments to the operation that it suggests.

Acceptance criteria:

- The lint cases of these rules pass.
- `runcil lint` on a file that does not pass the check reports the errors and the advice of these rules.

#### 102. rcl-lint: the rules that need the check

Repository: `rnclang/runcil`. Labels: `milestone-6`, `lint`.

Depends on: "rcl-lint: the framework and the rules that need the tree"; "Checker: secrets, levels, sinks, expose, sensitive".

Implement the rules 7001, 7005, 7006, 7007, 7008, 7009, 7010, 7012, 7014 and 7015. The checker exposes what they need: uses of every variable and import, the contract of every invocation, constant guards, and the places where a short form applies.

Acceptance criteria:

- The lint cases of these rules pass.

#### 103. std/apt and std/yum: repositories and keys

Repository: `rnclang/rnclang`. Labels: `milestone-6`, `spec`, `std`.

Depends on: "operations.md: file.line and file.block".

Write the standard packages as Runcil modules, each with a section in a new document `spec/std.md` that gives arguments, calls of `host` and results.

`apt.repository url`: `name` (default: derived from the host of the URL), `suite`, `components` (default `["main"]`), `key` (bytes or text of the key), `arch`. It writes the key to `/etc/apt/keyrings/<name>.asc` and a deb822 file `/etc/apt/sources.list.d/<name>.sources`, both with `file`. `apt.key name`: only the key. `yum.repository name`: `baseurl`, `description`, `gpgkey`, `gpgcheck` (default true), `enabled`. It writes `/etc/yum.repos.d/<name>.repo`. `changed` is the aggregate. Neither refreshes the index; `package` with `refresh: true` does.

Acceptance criteria:

- Run cases for both packages: new, equal, changed.
- The modules use `file` only, so a dry run shows diffs.

#### 104. std/systemd and std/openssh: unit files and authorized keys

Repository: `rnclang/rnclang`. Labels: `milestone-6`, `spec`, `std`.

Depends on: "operations.md: file.line and file.block".

`systemd.unit name`: `content` (required), `state` (`present`, `absent`). It writes `/etc/systemd/system/<name>` with mode `0o644` and runs `systemctl daemon-reload` when the file changed. `systemd.reload`: runs `systemctl daemon-reload`.

`openssh.authorizedKey user`: `key` (one public key line), `state`. It finds the home directory with `getent passwd`, makes `.ssh` with mode `0o700` and the owner of the user, and keeps one line in `authorized_keys` with `file.line` and `create: true`, with the user as the owner, the primary group of the user as the group, and the mode `0o600`. A file that does not exist is created with that one line. A file that exists keeps its other lines.

Acceptance criteria:

- Run cases for each operation: nothing to do, changes, and a user that does not exist.
- A run case adds the first key of a user who has no `authorized_keys` file, and one adds a second key and keeps the first.

#### 105. Standard packages: imports that start with std/

Repository: `rnclang/runcil`. Labels: `milestone-6`, `check`, `std`.

Depends on: "Operations that are modules: std/prelude compiled into runcil"; "std/apt and std/yum: repositories and keys"; "std/systemd and std/openssh: unit files and authorized keys".

Resolve an import path that starts with `std/` to a package that is compiled into the binary from `std/<name>/` of the pinned files of the specification. Its operations stand behind the alias. `defaults for apt.repository:` works. Rule 7014 of the linter applies. An import of `std/<name>` that names no standard package is `RCL2102 PackageNotAvailable`, at the path.

Acceptance criteria:

- `examples/` gets a scenario that adds a repository, installs a package and writes a unit; its run cases pass.
- A built program holds only the modules that the scenario uses.

### Milestone 7: other machines

Sessions, the target, inventories, and the first release. The MVP ends with this milestone.

#### 106. sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh

Repository: `rnclang/rnclang`. Labels: `milestone-7`, `spec`.

Depends on: "Port execution.md and the language text on steps and control"; "Specify the short forms".

Port sessions.md, gdx.md, sections 25 and 26, and `contracts/ssh.yaml`. `ssh` is a session type of the prelude.

Add the target by design/spec-review.md, section 5.2, and design/sugar.md, S4 and S5: every execution has a target; the property `on` of a group; a session before the head of a module invocation; a module invocation without one has the target of its caller; the predeclared name `target` of the type `session[host]`; `via` of `sudo` defaults to `target`; a session type whose settings all have defaults stands for a session of the sequence that uses it; a declared name cannot be the name of a session type of the prelude. Handlers and hooks have the target of the scope that declares them.

Port `conformance/check/sessions.yaml`, `run/sessions.yaml` and the recovery cases that were left out. Add cases for each new rule.

Change two things in the port of sessions.md (design/spec-review.md, section 5.7). The setting `reconnect` of `ssh` goes: a connection is opened with up to three tries, with waits of one and three seconds, and only `RCL5301` leads to a further try. `connectTimeout` limits each try, and it also limits the test of `sudo` when its session opens. Take `recovery` out of section 6.2: after a lost connection, an operation is tried again by the rule of execution.md.

Change section 5 for the end of a process and for the tools (design/runtime.md, sections 4.3 and 6). At a deadline or a cancellation, `ssh` and `sudo` end the process together with what it started, if the shell of the call leads a process group: the machine has `setsid`, or its SSH server starts the command that way. On another machine they end the process alone, and the failure says so. Add to the table of section 5.3: `sleep` and `sync`; `chcon` and `restorecon` on a machine with SELinux; and `setsid`, as the one tool that a machine can lack.

Add the operation `reboot` to operations.md and to `core.yaml`. It has no argument, the default deadline `15m`, and `changed` is `true`. It reads the boot id of the target, a value that is new after every start of the system; starts the reboot; expects the loss of the connection; opens the session again; and succeeds when the boot id is another one. The sessions that work through the session of the target are opened again with it. If the target is the machine of the program, it fails with `RCL5006` before it starts. At the deadline it fails with `RCL5003` and the outcome `unknown`. A dry run leaves it out.

Acceptance criteria:

- A run case shows one module that runs on `local`, through `sudo` and through `ssh`, with equal `calls` apart from the machine.
- A check case shows `RCL2006` for a value named `sudo`.
- Run cases for `reboot`: the machine comes back with a new boot id; it comes back with the old one; it does not come back.

#### 107. inventory.md: types, file, selection, the wrapper

Repository: `rnclang/rnclang`. Labels: `milestone-7`, `spec`.

Depends on: "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh".

Write `spec/inventory.md`. The types `Host` and `Inventory` of design/spec-review.md, section 5.4, go into `core.yaml`. The file is YAML or JSON with `hosts` (a map from name to `address`, `port`, `user`, `groups`, `vars`), `groups` (a map from name to `vars`) and `defaults` (`port`, `user`). Decoding gives the hosts in the order of their names; `vars` of the groups of a host, in the order of the group names, are merged under its own.

`--inventory file` (or `-` for standard input) and `--limit a,b,!c`: a name of a host or of a group selects, `!` excludes, and without a positive entry all hosts are selected.

A parameter of the type `Inventory` is bound to the selection (a second such parameter is the new error `RCL2211 AmbiguousInventory`, at that parameter), in `runcil run` and in a built program. Without such a parameter, `runcil run` runs the wrapper scenario that this document writes out: a first part that binds the parameters of every selected host and then opens and closes the session of every host, with `sudo` if the run uses it, so that a host that cannot be reached, or a value that does not fit, is found before any host changes; then a group over the hosts with `concurrency` from `--forks` (default 5) and `maxFailures` from `--max-failures` (default 1, the default of the language; a host that failed in the first part counts), an `ssh` session from the host record and the options `--user`, `--identity-file`, `--ask-password`, `--verify`, a `sudo` session with `--become`, `--become-user` and `--ask-become-password`, and the entry scenario as a module with the target bound. A parameter of the type `Host` receives the host; a parameter whose name is a key of `vars` receives that value unless an option gives it. The output is a map from host name to output. A built program has no wrapper.

The run ends with the hosts by outcome: changed, unchanged, failed, not reached, not started. For the hosts that failed or did not start, a tool prints the value for `--limit`. Decoding is strict, as values.md has it for YAML: a number where a string is expected is `RCL6103`, with the advice to put it in quotes (design/spec-review.md, section 5.7).

Acceptance criteria:

- The wrapper is given as Runcil source in the document.
- Run cases: three hosts with one unreachable, where no host is changed; the same with `--max-failures 2`, where the two others run; `--limit` with a group and an exclusion; a parameter from `vars`; a value of `vars` that does not fit its parameter, found before the first step.

#### 108. host::posix: the scripts and the framing

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `host`.

Depends on: "local: stat, list, read, write, remove, link, owners and groups".

Implement design/runtime.md, section 4.3: the bootstrap, one script for each call of the machine interface, the random mark, the failure records, the search in `PATH`, GNU and BSD `stat`, and writing through a new file: it is created under `umask 077`, gets its content, then its owner and group, then its mode, and then replaces the target with `mv`. No value is part of a command line; `env`, the script and the input travel on standard input. The transport is an interface: start a command, write its input, read its two outputs, end it.

Tests run every script through a local transport with `dash`, `bash` and the shell of BusyBox.

Two more rules of design/runtime.md, sections 4.3 and 6.

The end of a process. The shell of the script must lead a process group, and job control does not give one: without a terminal, `dash` and the shell of BusyBox turn `set -m` off. Before it reads the script, the bootstrap tests with `kill -0 -$$` whether its shell leads a group. If it does not and the machine has `setsid`, the bootstrap replaces itself by `setsid sh` with the same fixed text. The process id stays, so the transport still reports the exit code or the signal of the program. A shell that already leads a group does not call `setsid`, which would start a child and end. The shell then reports its process id, and whether it leads a group, before the script runs. At a deadline or a cancellation, one more `sh` through the transport sends `TERM`, waits five seconds with `sleep`, and sends `KILL`: to the group, as `kill -TERM -N` with the negative number of the group, which is the one form that the three shells accept; or to the process alone, if the shell leads no group. The call fails at once. It waits for the start of that script and not for its end. Without a group, the message of the failure says that what the process started can be left.

Writing a file also sets the SELinux label (`chcon --reference` of the file that is replaced, or `restorecon` for a path that had no file, where `/sys/fs/selinux` exists), runs the validation command, and calls `sync` with the path of the new file before `mv` and with the directory after it. Nothing after `mv` fails the call: if `restorecon` or the `sync` of the directory fails, the script reports a warning, and the call succeeds and returns the warning. The scripts use only the programs of sessions.md, section 5.3.

Acceptance criteria:

- The machine tests of the file and process calls pass against the three shells.
- A test asserts that the command line of every call is one fixed text.
- A script that starts a child and then never ends is ended at its deadline, and neither process is left. The test runs without a terminal in each of the three shells, in two arrangements: the transport starts the shell as the leader of a group; and it does not, and `setsid` is in `PATH`.
- With `dash`, no terminal, no `setsid` in `PATH` and a shell that leads no group, the script itself is ended at its deadline, and the failure says that its child can be left.
- In both arrangements, a program that a signal ends is reported with `RCL5104`, and one that ends with the code 143 is reported with that code.
- A test reads every script and fails for a program that sessions.md, section 5.3, does not list.

#### 109. host::sudo

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `host`.

Depends on: "host::posix: the scripts and the framing".

Implement design/runtime.md, section 4.5: a transport that wraps another transport with `sudo -n`, or `sudo -S` with an empty prompt and the password as the first line of the input, and `-u user`. Test the password once when the session opens, within `connectTimeout`. Map a refusal to `RCL5305`. `sudo` over `local` uses a local transport that starts processes.

Acceptance criteria:

- Tests in a container with a real `sudo`: without a password, with a password, a wrong password, a user that may not use `sudo`.
- The same tests pass in a container with `sudo-rs`.

#### 110. host::ssh with russh

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `host`.

Depends on: "host::posix: the scripts and the framing".

Implement design/runtime.md, section 4.4. Use `russh` 0.66 or later with `default-features = false` and the features `ring`, `cipher-aes-ctr`, `kex-ecdh`, `key-ecdsa`, `key-rsa`, `key-encryption` and `hash-sha1`. Run one single-thread `tokio` runtime on a background thread that starts with the first session; a call of the machine interface sends a task and waits.

Settings by `contracts/ssh.yaml`: `identity` with `passphrase`, `agent`, `password`, tried in that order; `verify` and `knownHosts` with our own reader and writer of the OpenSSH format, hashed names and revoked keys included; `hostKey`; `via` through a channel of the other session; `connectTimeout` for each try; `keepAlive` with three unanswered checks. A connection is opened with up to three tries, with waits of one and three seconds, and only a machine that cannot be reached leads to a further try; there is no setting `reconnect`. Writes to the file of known hosts are done one after the other in the program, and under a lock on the file. Map failures to `RCL5301` to `RCL5304` by the kind of the error, not by its text, and say the kind in the message: the name does not resolve, the machine refuses, it does not answer, the login is refused, the key differs. For a key that differs, show both fingerprints and the line of the file.

Extend `xtask pack`: compile the C and assembly of `ring` for each target with the C compiler of the runner and put the objects into `rt-native.a`.

Acceptance criteria:

- Tests against an OpenSSH server in a container: each login method, an unknown and a changed key of the machine, a jump host, a connection that is cut during a command.
- A program without an `ssh` session has no symbol of `russh`, `tokio` or `ring`.
- The size test: the sample with `ssh` and `sudo` is at most 3.5 MB.
- A server that starts to listen two seconds after the first try is reached by the third try. The second try comes one second after the first and is refused, and the third comes three seconds after the second.
- Twenty first contacts at the same time leave a file of known hosts with twenty whole lines.

#### 111. Sessions in the engine: targets, opening, sharing, closing, lost connections

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `engine`.

Depends on: "host::sudo"; "host::ssh with russh"; "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh".

Implement sessions.md, sections 2, 3 and 6: settings evaluated when a scope is entered; opening at the first use, shared by waiting operations; closing in reverse order when the scope ends; `concurrentOperations`; a lost connection with `RCL5304` and the outcome unknown; opening again; and a new try by the rule of execution.md. Keep the result of an invocation that the plan marks `once: session` for the time of its session, and drop it when the session is opened again. Each execution has a target; `on`, a session prefix and a module invocation set it.

Acceptance criteria:

- The run cases `sessions.yaml` and the remaining recovery cases pass, run by the harness of `rnclang/runcil` against this branch (rule 8 of design/plan.md).

#### 112. The machine test matrix

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `ci`.

Depends on: "Sessions in the engine: targets, opening, sharing, closing, lost connections".

Collect the machine tests into one set that takes a machine as its parameter (design/runtime.md, section 4.7). Run it in CI against `local`, `sudo` over `local`, `ssh` to a container, and `sudo` over `ssh`.

Acceptance criteria:

- One test function for each rule of operations.md about processes and files, run four times.
- A difference between two machines fails CI with the name of the rule.
- Every state operation is performed twice on each machine, and the second time reports `changed` as false.
- A process that starts a child and never ends is ended at its deadline on each of the four machines, and neither process is left. The container has `dash` as `sh`.

#### 113. The operation reboot

Repository: `rnclang/runtime`. Labels: `milestone-7`, `runtime`, `host`.

Depends on: "Sessions in the engine: targets, opening, sharing, closing, lost connections"; "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh".

Implement `reboot` by operations.md (design/spec-review.md, section 5.7). Read the boot id of the target: `/proc/sys/kernel/random/boot_id` on Linux, `sysctl -n kern.boottime` on macOS. Start the reboot with a script that returns before the machine goes down: `systemctl reboot`, or `shutdown -r now` where there is no `systemctl`. Expect the loss of the connection, and do not report it as a failure. Open the session again, with a new try every five seconds until the deadline, and read the boot id again. Succeed when it differs, and go on waiting when it is the same. Open the sessions that work through this one again. On a target that is the machine of the program, fail with `RCL5006` before anything starts.

Acceptance criteria:

- A test with a machine that restarts its system: the run goes on after the reboot, and the next step runs on the new system.
- A machine that does not come back fails the step with `RCL5003` at the deadline.
- A dry run starts no process.

#### 114. Checker and backends: sessions and targets

Repository: `rnclang/runcil`. Labels: `milestone-7`, `check`, `run`, `build`.

Depends on: "Unknown values in rcl-eval and rcl-llvm; `--dry-run`"; "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh"; "Sessions in the engine: targets, opening, sharing, closing, lost connections".

Parse and check `sessions` blocks, `session` declarations, `using`, `on`, a session before a head, `target`, and session types without a declaration (S4 and S5), with the diagnostics of sessions.md, section 8. The plan gives every execution its target explicitly. The formatter removes the prefix `target.`. Extend the LLVM backend.

Acceptance criteria:

- The check cases `sessions.yaml` pass.
- The run cases of sessions pass.

#### 115. Inventory in `runcil run`: selection, the wrapper, connection options

Repository: `rnclang/runcil`. Labels: `milestone-7`, `tool`.

Depends on: "Checker and backends: sessions and targets"; "inventory.md: types, file, selection, the wrapper".

Implement inventory.md. Decoding and `--limit` live in the module `cli` of the runtime, so a built program with an `Inventory` parameter has them too; this issue adds them there. `runcil run` builds the wrapper as a plan around the entry scenario when `--inventory` is given and the scenario has no such parameter. The program that it builds and executes then holds the wrapper. The connection options of inventory.md are parameters and secrets of the wrapper scenario, so they are options of that program. A run without `--inventory` builds the plain scenario, which is another entry of the build cache.

The wrapper has the first part of inventory.md, which binds every host and opens every session before the first step, and the option `--max-failures` (default 1). At the end, the program prints the hosts by outcome, and the value for `--limit` that covers the hosts that failed or did not start. With `--verbose`, the first part says for each parameter where its value came from: an option, the host, a group or the default.

Acceptance criteria:

- The run cases of inventory.md pass.
- An integration test runs one scenario against two containers with `--become`.
- An integration test with three containers, one of them stopped: no file is changed on the two others, and the output names the stopped one and the value for `--limit`.

#### 116. toolchain.lock from the first published packs and kits

Repository: `rnclang/runcil`. Labels: `milestone-7`, `build`, `release`.

Depends on: "rcl-toolchain: find, verify and fetch kits and packs"; "xtask kit: the kit of a host from the Rust distribution"; "Packs: bitcode and native parts for the four targets"; "Packs: the runtime also as native objects".

This issue needs two releases, and making them is the owner's decision: a tag `v*` of `rnclang/runtime`, which attaches the four packs and `SHA256SUMS`, and the kits of the pinned Rust release under the tag `kit-<rust version>` of this repository (design/architecture.md, section 7.4).

Add the workflow that builds the four kits with `cargo xtask kit` on such a tag, builds each a second time and compares the bytes, and attaches them with `SHA256SUMS`. Implement `cargo xtask lock --runtime <tag> --kits <tag>`: it reads `SHA256SUMS` of both releases, downloads the archives and checks them, compares the LLVM version of every kit with that of every pack, compares the contract files that the packs record with `rnclang/spec/contracts/`, and writes `toolchain.lock`. Commit the file.

Acceptance criteria:

- With the committed `toolchain.lock`, a `runcil` without `RUNCIL_TOOLCHAIN` fetches the kit and the pack of the host and builds `examples/hello.rcl`.
- `cargo xtask lock` refuses a kit whose LLVM version differs from that of the packs.

#### 117. Release 0.1: binaries, kits, full archives, signatures

Repository: `rnclang/runcil`. Labels: `milestone-7`, `ci`, `release`.

Depends on: "Inventory in `runcil run`: selection, the wrapper, connection options"; "rcl-lint: the rules that need the check"; "Standard packages: imports that start with std/"; "toolchain.lock from the first published packs and kits".

Add the release job. On a tag it builds `runcil` for the four hosts (the Linux binaries statically, with musl), the full archive of each host, with `bin/runcil` and, unpacked under their digests in `lib/runcil/`, the kit of the host and the four packs that `toolchain.lock` names, a file of SHA-256 digests, a signature of that file, and a provenance attestation of the forge. Add `runcil licenses --target os/arch`, which prints the notices from the license files of the pack. `runcil version` prints the commit of `spec.lock` and the tag of the runtime. `xtask` refuses a release when `RUNCIL_SPEC_DIR` is set, and when a contract file under `rnclang/spec/contracts/` differs from the digest that a pack of `toolchain.lock` records for it. Write `docs/install.md`: the full archive is the way to install for everyone who runs or builds scenarios, because `run` builds a program and needs the kit and the pack of the host. The bare binary serves `check`, `fmt` and `lint`, and it fetches the rest on its first `run` or `build`.

Acceptance criteria:

- From a full archive on a machine without Rust and without a network: `runcil run` works, and `runcil build` works for all four targets.
- From the bare binary: `check` and `fmt` work without a network, and the first `run` fetches the kit and the pack of the host and verifies both.
- Every part in a full archive is unpacked from an archive whose digest is in `toolchain.lock` of the tag.

#### 118. Check every example of the specification with a released runcil

Repository: `rnclang/rnclang`. Labels: `milestone-7`, `spec`, `ci`.

Depends on: "Release 0.1: binaries, kits, full archives, signatures".

Add a CI job that downloads a pinned release of `runcil`, extracts every fenced `rcl` block of `spec/` and `examples/`, runs `runcil fmt --check` on each, and runs `runcil check` on the blocks that are marked as whole files with the info string `rcl file`. Run the conformance cases of all stages with the same binary and fail for a case that is not on its list of expected failures (finding C1 of design/spec-review.md).

Acceptance criteria:

- A pull request that adds an example with an unknown operation fails CI.
- The pinned version is one line in the workflow file.

### Milestone 8: network operations and streams

After the MVP. The HTTPS client is part of the program.

#### 119. Port network.md with the new names

Repository: `rnclang/rnclang`. Labels: `milestone-8`, `spec`.

Depends on: "sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh".

Port network.md, `contracts/http.yaml` as `contracts/net.yaml`, and the cases of `http` and of streams. `http.download` and `http.upload` become `net.download` and `net.upload` (finding C9). `read` goes; `fs.bytes` reads a file of a machine. Keep `fs.stream` and the type `stream`.

Rewrite section 3, "Where an operation runs", by design/runtime.md, section 6. The rule stays: the connection starts from the machine of the session, names are resolved there, and `localhost` is that machine. What changes:

- A machine needs no program for a network operation. The table of programs and the failure `RCL5103` for a missing one go. Say what a runtime must provide, and name no client.
- Without `ca`, a server is trusted if its certificate leads to a root that the runtime carries or to a root of the certificate store of the machine. With `ca`, only to the certificates of `ca`.
- The proxy is the one that the environment of the machine names: `https_proxy`, `http_proxy`, `all_proxy` and `no_proxy`, with the rules of design/runtime.md, section 6. A proxy that the runtime cannot use fails the operation with `RCL5501`.
- The data of a transfer can pass through the program. Take out the sentence that it does not.
- Through `ssh`, the machine must allow forwarded connections. Add this to the list of sessions.md, section 5.3, and add the code `RCL5306 ForwardingRefused`, "The machine does not allow a connection through its session", at the operation, with the outcome `notStarted`. It is never tried again.
- `net.download` and `net.upload` speak `http` and `https` only. `ftp`, `ftps` and `sftp` go, and with them `RCL5504`, the rule about known hosts for `sftp`, and their cases. Another scheme is `RCL4005`, at the URL, as before.
- After a redirection, `user`, `password` and the headers `Authorization` and `Cookie` are sent only to the scheme, host and port of the first URL.
- Take the categories and `recovery` out of section 9. `http.get`, `http.put`, `http.delete`, `http.check` and `net.download` have the capability `reconciliation` and are tried again after an unknown outcome; `http.post`, `http.patch` and `net.upload` are not. Their default deadline is 10 minutes, and 30 minutes for the two transfers.

A run case scripts a network operation by its name, as before. The cases do not change with the place of the client.

Acceptance criteria:

- All ported cases validate, and the cases of `read` are rewritten to `fs.bytes`.
- No text names a program that a machine must have for a network operation.
- `RCL5306` is in `diagnostics.yaml` with a run case, and `RCL5504` is not ported.

#### 120. http and net operations through curl on the machine

Repository: `rnclang/runtime`. Labels: `milestone-8`, `runtime`, `obsolete`.

Depends on: nothing.

Obsolete. The owner decided that the runtime has its own HTTPS client, so that a built program sends requests from a host without `curl` (design/runtime.md, section 6). Three issues replace this one: "Machines open connections: `connect` on local, ssh and sudo", "The HTTPS client of the runtime: rustls, trust, proxies" and "Operations http.get to http.check, net.download and net.upload on the client of the runtime".

Acceptance criteria:

- None. Close this issue.

#### 121. Machines open connections: `connect` on local, ssh and sudo

Repository: `rnclang/runtime`. Labels: `milestone-8`, `runtime`, `host`.

Depends on: "The machine test matrix".

Add two calls to the machine interface (design/runtime.md, sections 4.1 and 6).

`connect(host, port, limit)` opens a TCP connection from the machine and gives a channel of bytes that can be read, written and closed, and that a cancellation ends.

- `local`: resolve the name and try each address in turn, IPv6 and IPv4 by turns. Each try gets `limit` divided by the number of addresses, and at least one second, within `limit`.
- `ssh`: a `direct-tcpip` channel of `russh`, with a blocking reader and writer over the background thread. An open that the server refuses as forbidden, or as a channel type that it does not know, is `RCL5306`. An open that failed to connect is `RCL5501`.
- `sudo`: the call of the machine that it wraps.

`settings()` gives, once for each session: the values of `https_proxy`, `HTTPS_PROXY`, `http_proxy`, `all_proxy`, `ALL_PROXY`, `no_proxy`, `NO_PROXY` and `SSL_CERT_FILE` in the environment of the machine, and the content of its certificate store, which is the first file that exists of the list of design/runtime.md, section 6, up to 4 MiB. `local` reads its own environment and files. A `posix` machine answers with one script.

Acceptance criteria:

- The machine matrix has tests for `connect`: a server on the machine itself reached as `localhost`, a port that refuses, a name that does not resolve, a cancellation during a read.
- A name with one address without a route and one address that answers connects within the limit.
- Against an OpenSSH server with `AllowTcpForwarding no`, `connect` fails with `RCL5306`.
- `settings()` through `sudo` over `ssh` gives the certificate store of the remote machine.

#### 122. The HTTPS client of the runtime: rustls, trust, proxies

Repository: `rnclang/runtime`. Labels: `milestone-8`, `runtime`.

Depends on: "Machines open connections: `connect` on local, ssh and sudo".

Add the module `net` by design/runtime.md, section 6: a client for HTTP/1.1 over a channel that `connect` of a machine gives.

Crates: `rustls` 0.23 with `default-features = false` and the features `ring`, `std` and `tls12`; `webpki-roots` 1; `httparse` 1 without its default features. Build the configuration with `ClientConfig::builder_with_provider` and the provider of `ring`, and install no default provider for the process. `rustls` marks that provider as deprecated, because it has no post-quantum key exchange; allow the warning at that one place, with a comment that says so. Add an exception for the crate `webpki-roots` to `deny.toml`, with the license `CDLA-Permissive-2.0`: it is the license of the certificate data, and the list of allowed licenses stays as it is. `xtask pack` compiles the C parts of `ring` for the system version of the pack (`MACOSX_DEPLOYMENT_TARGET=11.0` for `darwin`).

The client: one request on each connection, with `Connection: close` and `Accept-Encoding: identity`. A body from bytes has `Content-Length`; a body from a reader of unknown length is sent in chunks. The head of an answer is read with `httparse`, up to 64 KiB and 100 headers, and an answer with a status below 200 is passed over. The body is read by `Content-Length`, in chunks, or to the end of the connection, and is given as a reader.

Trust: the roots of `webpki-roots` joined with the certificates of `settings()`, read as PEM, where a certificate that cannot be read is passed over; or only the certificates of `ca`. Verification cannot be turned off. A certificate that is not trusted is `RCL5502`.

Proxy: by the variables of `settings()` and the rules of design/runtime.md, section 6: the order of the variables, and `no_proxy` with `*`, names with their subdomains, addresses, CIDR blocks and optional ports. Proxies with the scheme `http` only: a tunnel with `CONNECT` for `https`, the absolute form of the request for `http`, and Basic authentication from the address of the proxy. Another scheme is `RCL5501`.

`connectTimeout` limits `connect` and, with a proxy, the answer to `CONNECT`. The deadline of the operation and a cancellation end the channel.

Acceptance criteria:

- Tests against servers in containers: HTTPS with the authority of the test in the store of the machine; HTTPS with `ca`; a certificate that is not trusted; a body in chunks in each direction; a proxy with and without a password; `no_proxy`.
- The same tests pass over the channel of an `ssh` machine.
- A sample program without a network step has no symbol whose name holds `rustls`, `webpki` or `ring`, in both link modes, and its size differs from the size before this change by less than one percent.
- The size test: the local sample of design/runtime.md, section 10, with `http.get` and `net.download` is at most 2.7 MB.
- No URL, header, body or password is in an argument or in the environment of any process.

#### 123. Operations http.get to http.check, net.download and net.upload on the client of the runtime

Repository: `rnclang/runtime`. Labels: `milestone-8`, `runtime`.

Depends on: "The HTTPS client of the runtime: rustls, trust, proxies"; "Port network.md with the new names".

Implement the requests, `http.check`, `net.download` and `net.upload` by network.md and `contracts/net.yaml`, on the module `net`.

- The requests: `headers`, `expect`, `user` and `password` as Basic authentication, `ca`, `connectTimeout`, `redirects`, `maxBody` with `RCL5008`, the result fields, and the failures `RCL5501` to `RCL5503` and `RCL5505` by the kind of the error, not by its text.
- Redirections: as network.md says for each operation. `user`, `password` and the headers `Authorization` and `Cookie` go only to the scheme, host and port of the first URL.
- `net.download`: the content goes through `write` of the machine from a reader, so the replacement in one step, the owner, the mode and `changed` are those of `file`. Extend `write` to take a reader if it takes only bytes so far. The digest for `sha256` is computed in the program while the content passes. For a target that exists, `local` hashes the file itself; another machine is asked for `sha256sum`, `shasum` or `openssl`, and if it has none the file is read through the session.
- `net.upload`: the file is read through `read` of the machine and sent as the body.
- In the `test` variant of a pack, a network operation is answered by the script of the case, by its name, through the world protocol.

Acceptance criteria:

- The run cases of `http` pass.
- Tests against a local HTTP server on `local`, through `ssh`, and through `sudo` over `ssh`: a download with a digest, an upload, and a redirection to another host, which must not see the password.
- A download of 1 GiB through `ssh` runs with a memory limit of 64 MiB.

#### 124. Streams: fs.stream, readers, copies between machines

Repository: `rnclang/runtime`. Labels: `milestone-8`, `runtime`.

Depends on: "Operations http.get to http.check, net.download and net.upload on the client of the runtime".

Implement the stream value, `fs.stream`, the reader call of each machine, and the copy loop with pieces of 64 KiB and a test for cancellation. A stream whose file is on the machine of its reader is handed over as a path.

Acceptance criteria:

- The run cases of streams pass.
- A test copies a file of 1 GiB between two machines with a memory limit of 64 MiB.

#### 125. Checker and backends: the type stream

Repository: `rnclang/runcil`. Labels: `milestone-8`, `check`.

Depends on: "Streams: fs.stream, readers, copies between machines".

Implement the rules of network.md, section 10.3, with `RCL2402`, and the marker `$stream` in events. Extend the LLVM backend.

Acceptance criteria:

- The check cases of streams pass.

### Milestone 9: packages

Packages of other people, pinned by content.

#### 126. project.md: runcil.yaml, runcil.lock and packages

Repository: `rnclang/rnclang`. Labels: `milestone-9`, `spec`.

Depends on: "How a module is an operation; the layout of std/".

Write `spec/project.md` (finding C11) from design/extensions.md, sections 3 and 5: every key of `runcil.yaml` (`language`, `packages`, `allow`, `secrets`, `limits`, `lint`), `package.yaml`, `runcil.lock`, the digest of a package (SHA-256 over the sorted list of relative paths, each with the SHA-256 of its bytes), the directory `.runcil/packages/`, and the rule that a check, a run and a build never fetch a package: they read that directory and the lock file, and nothing else. The rule is about packages. Whether a tool fetches a part of its own toolchain for a build is its own business and is not a matter of this document. Define the error `RCL2102` for a package that is missing or does not have its digest, and the new error `RCL2109 PackageNotAllowed`, at the `import`, for a package with an LLVM extension that `allow.native` does not name.

Acceptance criteria:

- A schema for each of the three files.
- The digest of an example package is given, so that an implementation can test its own.

#### 127. Packages from a directory and from git: `runcil pkg`

Repository: `rnclang/runcil`. Labels: `milestone-9`, `tool`.

Depends on: "project.md: runcil.yaml, runcil.lock and packages"; "Standard packages: imports that start with std/".

Implement `runcil pkg add`, `fetch`, `update` and `verify`. A git source is fetched with the program `git` of the machine at a tag; the commit and the digest go into the lock file. This is the only place where `runcil` needs `git`, and only for these commands.

Acceptance criteria:

- Tests with a local git repository: add, fetch into an empty project, a changed file that `verify` finds.
- `runcil check` with a network that is off works for a fetched project.

#### 128. Operations of packages in the checker and in build

Repository: `rnclang/runcil`. Labels: `milestone-9`, `check`.

Depends on: "Packages from a directory and from git: `runcil pkg`".

Resolve an import of a package through the lock file and `.runcil/packages/`. Check the digest when the package is loaded. Bind its operations as for standard packages. Imports between packages follow their manifests.

Acceptance criteria:

- A project with two packages, one of which imports the other, runs and builds.
- A package with a changed file is `RCL2102` at the `import`.

### Milestone 10: the history of runs

A record of every run, as an audit log. The three issues about resumed runs are obsolete.

#### 129. Port resume.md and the history of runs

Repository: `rnclang/rnclang`. Labels: `milestone-10`, `spec`, `obsolete`.

Depends on: nothing.

Obsolete. The owner dropped resumed runs: operations describe a state, so a run that failed is run again (design/architecture.md, section 10.2). resume.md and its cases are not ported. The history of runs stays, as a record of every run; the issue "tool.md: the record of a run and the command history" specifies it.

Acceptance criteria:

- None. Close this issue.

#### 130. The record of a run and the resumed mode

Repository: `rnclang/runtime`. Labels: `milestone-10`, `runtime`, `engine`, `obsolete`.

Depends on: nothing.

Obsolete. The owner dropped resumed runs (design/architecture.md, section 10.2). The engine has no resumed mode, no marks `repeatable`, `taken` and `done`, and no option `--resume`. The record of a run stays, as an audit log; the issue "The record of a run: an audit log at a default place" implements it.

Acceptance criteria:

- None. Close this issue.

#### 131. `--history`, `--resume` and `runcil history`

Repository: `rnclang/runcil`. Labels: `milestone-10`, `tool`, `obsolete`.

Depends on: nothing.

Obsolete. The owner dropped resumed runs (design/architecture.md, section 10.2). The issue "`runcil history`, and the history options of `run`" has the command `history` and the history options.

Acceptance criteria:

- None. Close this issue.

#### 132. tool.md: the record of a run and the command history

Repository: `rnclang/rnclang`. Labels: `milestone-10`, `spec`.

Depends on: "tool.md, part 1: run, build, check, fmt, and the command line of a scenario"; "Port events.md; add the event output".

Add the history of runs to `spec/tool.md`, from design/runtime.md, section 3.4. command-line.md of godexer has a section "History"; take the idea and not the text. The record of Runcil is an audit log, and nothing continues from it. resume.md is not ported.

Define: every run writes a record, without an option. The directory: `--history`, then `RUNCIL_HISTORY`, then `$XDG_STATE_HOME/runcil/history`; then, for root, `/var/lib/runcil/history` on Linux and `/var/db/runcil/history` on macOS, and for every other user `~/.local/state/runcil/history`. `--no-history` and `RUNCIL_HISTORY=off` turn the record off. Define the name of a file, and the record as JSON lines that are appended while the run goes on, with a JSON Schema for each kind of line: the first line, with the id, the program with the digests of its sources, the arguments as events show them, the user, the machine and the start time; a line for each step that changed something or failed; a line for each handler that was notified and did not run; a line for the outcome of each host of an inventory; and the last line, with the status, the exit status, the end time and the count of steps by status. A record without a last line belongs to a run that still goes on or that was killed. Define the modes `0o700` and `0o600`; redaction as in events; the removal of records older than 90 days when a run ends, with `RUNCIL_HISTORY_DAYS`; that a dry run writes no record; and that a failure to write is a warning that never changes the exit status.

Define the command `history [--history=dir] [--last | id]`: without `--history` it reads the default place.

Acceptance criteria:

- The schemas accept the lines of the example record of the document.
- `conformance/tool/` has cases for `--history` and `--no-history` as options of a tool.
- The document says nothing about continuing a run.

#### 133. The record of a run: an audit log at a default place

Repository: `rnclang/runtime`. Labels: `milestone-10`, `runtime`, `events`.

Depends on: "tool.md: the record of a run and the command history"; "The JSON event sink".

Implement the record of tool.md in the module `event` (design/runtime.md, section 3.4): the directory by the rules of the document, made with the mode `0o700` if it is missing; the file made when the run starts, with the mode `0o600`; each line appended with one write as soon as it is known, which is the first line, a line for each step that changed something or failed, for each pending handler and for each host, and the last line; one flush to the disk, at the end; redaction by the marks of the tables; the removal of old records after the run. `--history` and `--no-history` belong to the module `cli`, so every program has them. A dry run writes nothing. Every failure of this code is a warning on standard error.

Acceptance criteria:

- A test runs a scenario with two steps that change a file and one that does not, and compares the record with a golden file, with a fixed clock.
- A run with a directory that cannot be written ends with its own exit status and one warning.
- A run that is killed after its second changed step leaves a record with the first line and two step lines, and no last line.
- No secret of the test scenario is in the record.

#### 134. `runcil history`, and the history options of `run`

Repository: `rnclang/runcil`. Labels: `milestone-10`, `tool`.

Depends on: "The record of a run: an audit log at a default place".

`runcil run` passes `--history` and `--no-history` on to the program (design/architecture.md, section 10.3). `rcl-llvm` writes the names and the SHA-256 digests of the source files of the scenario into the generated module, for the field `program` of a record. Implement `runcil history [--history=dir] [--last | id]` by tool.md: without `--history` it reads the default place. It lists the runs with their time, program, status and number of changed steps, oldest first, and shows one record in full. A record without a last line is shown as `running`, with the steps that it has.

Acceptance criteria:

- Integration tests: two runs and a dry run give two records; `runcil history` lists them, and `--last` shows the second.
- With `--no-history` no file is written.

### Milestone 11: the debugger

Not built. Both issues are obsolete ([architecture.md](architecture.md), section 10.2).

#### 135. The debug hook, the debug protocol and the debug variant of a pack

Repository: `rnclang/runtime`. Labels: `milestone-11`, `runtime`, `obsolete`.

Depends on: nothing.

Obsolete. A debugger is not built (design/architecture.md, section 10.2). It needed a debug variant of every pack, a protocol between the program and the adapter, and helper programs for expressions. A dry run, `--verbose` and the event stream show what a run does.

Acceptance criteria:

- None. Close this issue.

#### 136. `runcil debug`: the debug adapter

Repository: `rnclang/runcil`. Labels: `milestone-11`, `tool`, `obsolete`.

Depends on: nothing.

Obsolete. A debugger is not built (design/architecture.md, section 10.2).

Acceptance criteria:

- None. Close this issue.

### Milestone 12: programs as extensions

Not built. Its three issues are obsolete. An extension that needs code is an LLVM module that is linked into the program, and that is a proposal for later ([extensions.md](extensions.md), section 4).

#### 137. extension-protocol.md, version 1

Repository: `rnclang/rnclang`. Labels: `milestone-12`, `spec`, `obsolete`.

Depends on: nothing.

Obsolete. Operations as separate programs with a protocol are not built. The owner replaced them with LLVM extensions: code that is linked into the program, for each target (design/extensions.md, section 4). The three issues that start with "LLVM extensions: the manifest, the contract and the extension interface" hold that proposal, without a milestone.

Acceptance criteria:

- None. Close this issue.

#### 138. Operations that are programs

Repository: `rnclang/runtime`. Labels: `milestone-12`, `runtime`, `obsolete`.

Depends on: nothing.

Obsolete. Operations as separate programs with a protocol are not built. The owner replaced them with LLVM extensions: code that is linked into the program, for each target (design/extensions.md, section 4). The three issues that start with "LLVM extensions: the manifest, the contract and the extension interface" hold that proposal, without a milestone.

Acceptance criteria:

- None. Close this issue.

#### 139. Packages with programs: contracts and the allow list

Repository: `rnclang/runcil`. Labels: `milestone-12`, `check`, `obsolete`.

Depends on: nothing.

Obsolete. Operations as separate programs with a protocol are not built. The owner replaced them with LLVM extensions: code that is linked into the program, for each target (design/extensions.md, section 4). The three issues that start with "LLVM extensions: the manifest, the contract and the extension interface" hold that proposal, without a milestone.

Acceptance criteria:

- None. Close this issue.

### Migration from Ansible

After the MVP, and below the core milestones in priority. [ansible.md](ansible.md) is the design: a converter for the basic subset of Ansible. The four issues that ran modules of Ansible are obsolete, because Runcil runs no Python. These issues carry the label `migration`.

#### 140. Modules of Ansible collections as operations: the text of the extension and its cases

Repository: `rnclang/rnclang`. Labels: `migration`, `spec`, `obsolete`.

Depends on: nothing.

Obsolete. The owner decided that Runcil runs no Python, on no machine (design/ansible.md, section 1). A module of an Ansible collection is Python, so it is never run. The most common tasks of Ansible have operations of Runcil, and `runcil convert` covers that basic subset.

Acceptance criteria:

- None. Close this issue.

#### 141. `runcil pkg`: Ansible collections from Galaxy

Repository: `rnclang/runcil`. Labels: `migration`, `tool`, `obsolete`.

Depends on: nothing.

Obsolete. The owner decided that Runcil runs no Python, on no machine (design/ansible.md, section 1). A module of an Ansible collection is Python, so it is never run. The most common tasks of Ansible have operations of Runcil, and `runcil convert` covers that basic subset. No collection is fetched.

Acceptance criteria:

- None. Close this issue.

#### 142. Ansible modules in the checker: contracts from documentation, and the module archive

Repository: `rnclang/runcil`. Labels: `migration`, `check`, `build`, `obsolete`.

Depends on: nothing.

Obsolete. The owner decided that Runcil runs no Python, on no machine (design/ansible.md, section 1). A module of an Ansible collection is Python, so it is never run. The most common tasks of Ansible have operations of Runcil, and `runcil convert` covers that basic subset.

Acceptance criteria:

- None. Close this issue.

#### 143. The operation ansible.module: run a module on a machine

Repository: `rnclang/runtime`. Labels: `migration`, `runtime`, `obsolete`.

Depends on: nothing.

Obsolete. The owner decided that Runcil runs no Python, on no machine (design/ansible.md, section 1). A module of an Ansible collection is Python, so it is never run. The most common tasks of Ansible have operations of Runcil, and `runcil convert` covers that basic subset.

Acceptance criteria:

- None. Close this issue.

#### 144. `runcil convert`, part 1: tasks, handlers and variables

Repository: `rnclang/runcil`. Labels: `migration`, `tool`.

Depends on: "Release 0.1: binaries, kits, full archives, signatures".

Add `runcil convert <playbook or role directory> -o <directory>` (design/ansible.md, section 3). It reads YAML and writes `.rcl` text. It runs nothing and evaluates nothing, and it uses no code of Ansible.

A play becomes a scenario file, and a task becomes a step, in the order of the source. The table of design/ansible.md, section 2, is the basic subset. It gives the Runcil operation for each module that the converter knows, and this issue writes the mapping of their options down in `docs/convert.md`. A module that the table does not have, of Ansible itself or of a collection, or an option that the Runcil operation does not have, makes the task not converted. No module of Ansible is ever called: Runcil runs no Python.

Keywords: `name` as the caption; `when`; `loop` and `with_items` as `each`; `register` as `as`; `notify` and `handlers`; `block`, `rescue` and `always` as a group with hooks; `become` and `become_user` as a `sudo` session; `ignore_errors`, `failed_when`, `changed_when`, `retries`, `delay` and `until` as policies; `tags` as a `bool` parameter for each tag, with `when` on the tasks; `vars` as `values`; `environment` as `env` of the steps that take it.

A task that is not converted is written as `fail "Not converted: <reason> (<file>:<line>)"`, with its YAML as a comment above. The command prints one line for each of them, with the file, the line and the reason, and ends with the status 1 if there is one. The output is formatted.

Expressions are the next issue. In this one, a value or a condition that is not a literal or a single variable name makes its task not converted.

Acceptance criteria:

- Golden tests: twelve playbooks with their expected `.rcl` files and reports.
- Every keyword outside the list is reported, and none is passed over in silence.
- The converted text of each golden test passes `runcil check`.

#### 145. `runcil convert`, part 2: Jinja2 expressions and templates

Repository: `rnclang/runcil`. Labels: `migration`, `tool`.

Depends on: "`runcil convert`, part 1: tasks, handlers and variables".

Translate the Jinja2 expressions of a playbook into Runcil expressions (design/ansible.md, section 3). Parse them with a parser of our own for the subset below. The converter evaluates nothing.

Translated: names and attribute access; literals; `==`, `!=`, `<`, `>`, `<=`, `>=`, `and`, `or`, `not`, `in`, `+`, `-`, `*`, `/`, `~`; `x if c else y`; a string with `{{ }}` parts as a string with insertions; the tests `defined`, `undefined`, `none`, `changed`, `failed`, `succeeded` and `skipped`; and the filters `default`, `lower`, `upper`, `trim`, `replace`, `join`, `split`, `length`, `first`, `last`, `int`, `string`, `bool`, `to_json`, `from_json`, `to_yaml`, `from_yaml`, `b64encode`, `b64decode`, `basename`, `dirname`, `unique`, `sort`, `regex_replace` and `regex_search`, each to the function of `contracts/functions.yaml` that `docs/convert.md` names. Everything else is reported: other filters and tests, lookups, calls of Python methods, loops and macros.

A variable becomes a parameter of the scenario if no play, role or task of the input defines it, and the report lists these. Its type is `string` unless a default or a use shows another one. A fact, `ansible_facts.x` or `ansible_x`, becomes a field of the result of `facts` where `docs/convert.md` has one, and is reported otherwise.

A template file becomes an `.rclt` template if it uses only `{{ }}` with expressions that translate, `{% if %}` and `{% for %}`. Any other template makes its task not converted.

Acceptance criteria:

- A table test for every filter and test of the list, with the Runcil expression.
- Golden tests for templates: five that convert, and five that are reported with the reason.
- For three playbooks, the converted scenario gives the files that the test expects, in a container. The expected files are written by hand, and the job runs no Ansible.

#### 146. `runcil convert`, part 3: roles and inventories

Repository: `rnclang/runcil`. Labels: `migration`, `tool`.

Depends on: "`runcil convert`, part 2: Jinja2 expressions and templates".

Convert a role directory into a directory of Runcil modules: `tasks/main.yml` as the module that the name of the role gives, the other task files as modules that it imports, `defaults/main.yml` as parameters with defaults, `vars/main.yml` as `values`, `handlers/`, `templates/` and `files/` as handlers, templates and resources, and the dependencies of `meta/main.yml` as imports of roles that are converted too. `roles:`, `import_role`, `include_role`, `import_tasks` and `include_tasks` with a literal name become invocations; with a computed name they are reported.

Convert an inventory in the INI or the YAML form of Ansible into the inventory file of inventory.md: hosts, groups, the variables of hosts and groups, and the connection variables `ansible_host`, `ansible_port`, `ansible_user` and `ansible_ssh_private_key_file` as fields of a host. `group_vars/` and `host_vars/` are merged into it. A value under `!vault` is reported and left out; the person gives it as a secret.

Not converted, and reported at their place: `async` and `poll`, `delegate_to` another host than `localhost`, `run_once`, `serial`, strategies, `add_host` and `group_by`, plugins of every kind, and variable precedence beyond role defaults, role and play variables and inventory variables. Complete `docs/convert.md` with the lists of what is converted and what is not.

Acceptance criteria:

- Three public roles of different authors convert; the job downloads them. The report of each is a golden file.
- `docs/convert.md` lists every keyword of a playbook as converted, converted in part, or reported.
- The pull request counts the modules of twenty public roles by their use, and lists those that the table of design/ansible.md, section 2, lacks.

### Later, not scheduled

Each of these has a measured or estimated gain, and none is needed for a release.

#### 147. A kit of our own: one static program for assembling and linking

Repository: `rnclang/runcil`. Labels: `later`, `build`.

Depends on: "Release 0.1: binaries, kits, full archives, signatures".

Build one program that holds the IR assembler and `lld` with the code generators for x86-64, AArch64 and WebAssembly, from the LLVM source of the pinned Rust release, statically linked, for each host, also for hosts with musl. The kit manifest names it. `runcil` does not change. `run` needs a kit, so a host with musl, such as Alpine, cannot run scenarios before this kit exists; it can run every built program.

Acceptance criteria:

- The kit archive of each host is at most 15 MB.
- All build tests pass with it.

#### 148. A standard library built for size

Repository: `rnclang/runtime`. Labels: `later`, `runtime`, `build`.

Depends on: "Packs: bitcode and native parts for the four targets".

Build the packs with a pinned nightly toolchain and a standard library that is compiled for size with immediate abort on panic. Measure the programs of design/runtime.md, section 10, before and after. Keep the change only if the base program shrinks by at least 100 KB.

Acceptance criteria:

- The measurements are in the pull request.

#### 149. Position-independent static programs for Linux

Repository: `rnclang/runtime`. Labels: `later`, `runtime`, `build`.

Depends on: "Packs: bitcode and native parts for the four targets".

Link Linux programs as static position-independent executables with `rcrt1.o`. Measure the size difference.

Acceptance criteria:

- The built programs are reported as static-pie by the tool `file`, and all build tests pass.

#### 150. Further standard packages

Repository: `rnclang/rnclang`. Labels: `later`, `spec`, `std`.

Depends on: "std/apt and std/yum: repositories and keys".

One pull request for each: `std/archive` (`archive.extract`), `std/cron` (`cron.job`), `std/iptables` (`iptables.rules`), `std/mount` (`mount.point`), `std/sysctl` (`sysctl.value`), `std/git` (`git.checkout`), `std/system` (host name, time zone), `std/machine` (`machine.reboot`), and `net.check` for a TCP port. Each follows the form of std.md: arguments, calls of `host`, results, cases.

Acceptance criteria:

- Each package has run cases for 'nothing to do', 'changes' and one failure.

#### 151. Embed large resources through the linker

Repository: `rnclang/runcil`. Labels: `later`, `build`.

Depends on: "rcl-llvm, part 2: every expression; evaluate cases in built form".

A static resource is a constant in the IR text. For a large file that text is three to four times the size of the file, and the assembler holds it in memory. Give a resource above 1 MiB to `lld` as a file instead: `--format=binary` for ELF, `-sectcreate` for Mach-O. The generated module refers to the start and the end of the data. The key of the build cache then uses the digest of the resource in the place of its bytes.

Acceptance criteria:

- A scenario with a resource of 500 MiB builds with less than 1 GiB of memory.
- A program reads a resource below the limit and one above it in the same way.

#### 152. A lock on the target for the time of a session

Repository: `rnclang/runtime`. Labels: `later`, `runtime`.

Depends on: "Sessions in the engine: targets, opening, sharing, closing, lost connections".

Hold a lock on each target while its session is open (design/runtime.md, section 4.6): one more channel that runs `flock` on a file under `/run`, or under the temporary directory for a user who cannot write there, and keeps it until the channel closes. A crash or a lost connection then releases the lock. The first run writes its id and its user into the file. A second run fails at once, before its first step on that machine, and names both. If the machine has no `flock`, the run warns once and goes on. A dry run takes no lock.

Acceptance criteria:

- Two runs against one container: the second fails and names the id of the first.
- After the first run is killed, a third run gets the lock.

#### 153. std/systemd: a restart that the state of the machine decides

Repository: `rnclang/rnclang`. Labels: `later`, `spec`, `std`.

Depends on: "std/systemd and std/openssh: unit files and authorized keys".

Add `systemd.restart name` with the argument `ifNewer`, a list of paths (design/spec-review.md, section 5.7, on handlers after a failure). The operation restarts the unit if it became active before one of the paths was last changed, and does nothing otherwise. It reads `systemctl show --property=ActiveEnterTimestamp` and `fs.stat` of each path. A directory counts with its own time of change, so a file that is added to it counts. A unit that is not active is started.

Such a step needs no handler and no notification. A run that failed earlier cannot lose the restart, and a second run does it.

Acceptance criteria:

- Run cases: the unit is older than a file; it is newer than all; it is not active; a path does not exist, which is a failure.
- The document of the package shows one task twice: with a handler, and with `ifNewer`.

#### 154. LLVM extensions: the manifest, the contract and the extension interface

Repository: `rnclang/rnclang`. Labels: `later`, `spec`.

Depends on: "project.md: runcil.yaml, runcil.lock and packages".

A proposal for later, from design/extensions.md, section 4. It takes the place of the extension protocol for separate programs, which is not built. It starts when the first operation that needs code is wanted, and it belongs to no milestone.

Write the text for a package whose operations are LLVM modules: the keys `native` and `operations.<name>.native` of `package.yaml`, with the pack of each target and its SHA-256; the files of an extension pack, `ext.bc`, `ext.a` and `ext.json`; the contract of such an operation, in the format of `spec/contracts/`; `allow.native` of `runcil.yaml`, and `RCL2109` without it; and `RCL2104` for a target that the package has no pack for.

Describe the extension interface in terms of the language, without a symbol of one runtime: an operation performs with its bound arguments, gives its result fields or a failure with an outcome, can compare for a dry run, and works on its target only through the calls of a machine.

Acceptance criteria:

- A schema for the new keys of `package.yaml`.
- One example package, with its contract and with what its operation does, in words.

#### 155. The extension interface: operations and machine functions with C linkage

Repository: `rnclang/runtime`. Labels: `later`, `runtime`, `abi`.

Depends on: "LLVM extensions: the manifest, the contract and the extension interface"; "Sessions in the engine: targets, opening, sharing, closing, lost connections".

Export the extension interface of design/extensions.md, section 4.3, next to interface 1 and with a number of its own, `rcl_ext_abi_1`: the layout of an operation symbol with its two function pointers; perform as `i32 (ptr ctx, ptr args, ptr result)`; the machine functions for a process, a file, a path and a connection, over the machine interface, so that an extension works through `local`, `ssh` and `sudo` alike; and the function that stores a failure with a code of the package, a text and an outcome. The engine wraps such a symbol as an operation. Guards, tries, deadlines, hooks, redaction and events stay its own. Write `docs/ext-abi.md`, and add the functions to `abi.json`.

Acceptance criteria:

- A sample extension in C and one in Rust, each with one operation that writes a file on its target, link into a program and pass the same test on `local` and through `ssh`.
- A program that uses no extension has no symbol of the extension interface.
- An extension that was built for another interface number does not link.

#### 156. LLVM extensions in runcil: fetch, verify, check and link

Repository: `rnclang/runcil`. Labels: `later`, `build`.

Depends on: "The extension interface: operations and machine functions with C linkage"; "Operations of packages in the checker and in build".

Implement design/extensions.md, sections 4.1 and 4.4. `runcil pkg` fetches the extension packs of a package for the targets that the project builds for, checks each against its SHA-256, and unpacks it under its digest. The checker binds an operation of an extension against its contract file. It reports `RCL2109` unless `allow.native` names the package, and `RCL2104` for a target without a pack. `rcl-llvm` names the operation by its symbol from `ext.json`, and the build gives `ext.bc` or `ext.a` to the linker next to the runtime. `runcil` refuses a pack whose LLVM is newer than that of the kit, and one with another interface number. The digest of the pack is part of the key of the build cache.

Acceptance criteria:

- A project with the sample extension of the runtime runs and builds for two targets.
- A scenario that imports the package and uses none of its operations gives a program without a symbol of the extension.
- A pack with one changed byte is refused.

### Phase 2: other target languages

Not part of the MVP. [backends.md](backends.md) is the design. These issues carry the label `phase-2` and are filed when phase 2 starts, or now as a backlog. The first two were issues of milestones 1 and 3: the plan and the list of what a runtime provides, as documents of the specification. They moved here, and phase 1 keeps the plan in the crate `rcl-plan`.

#### 157. plan.md: the provisional format of the plan, for slice 1

Repository: `rnclang/rnclang`. Labels: `phase-2`, `spec`, `plan`.

Depends on: "Specify slice 1 of the language: language.md and grammar.ebnf"; "Contracts and operations of slice 1: message and exec".

Phase 2. In phase 1 the plan is defined and documented by the crate `rcl-plan` of `rnclang/runcil`, without a promise of compatibility (design/backends.md, section 3.4). No issue of phase 1 depends on this one.

When a backend for another language is planned, write `spec/plan.md` from that crate. It defines the JSON form of the checked plan: files, variables with identifier, type, presence and level, scenarios with parameters, sequences, value blocks, operations with their contract names and their expressions by role, expression nodes with type and position, the command-line table, and every other node that the crate has by then. A static resource is named by its path, its size and its SHA-256 digest. Its bytes are never in the plan: a backend receives them next to the plan, from a resource store that maps a digest to bytes.

State what must not be in a plan, by design/backends.md, section 3.2, without naming an implementation: nothing of a code generator or of a runtime (no type, instruction, symbol, layout, pointer, offset or size of one), no path of the build machine, no value of a secret, no bytes of a resource, no source text apart from positions.

Acceptance criteria:

- A JSON Schema `spec/plan.schema.json` accepts the example plans of the document, and the plans that `runcil build --emit=plan` writes for the examples of the specification.
- The document says for every node kind which fields it has and what their order means.

#### 158. Write runtime-contract.md, first version

Repository: `rnclang/rnclang`. Labels: `phase-2`, `spec`.

Depends on: "Port execution.md and the language text on steps and control"; "operations.md: sleep, fail, sh, probe, creates and removes".

Phase 2. In phase 1, design/backends.md, section 4, is the list of what a runtime provides, and the facts about each operation are in the contract files. No issue of phase 1 depends on this one.

When a runtime in another language is planned, write `spec/runtime-contract.md` by that section: the table of services with the document that defines each, and the levels 1 to 3 with the optional parts.

Acceptance criteria:

- Every service of the table names the document and the section that define it.
- The document names no symbol of an implementation (constraint B10).

#### 159. Freeze the plan format as version 1

Repository: `rnclang/rnclang`. Labels: `phase-2`, `plan`.

Depends on: "plan.md: the provisional format of the plan, for slice 1".

Review `spec/plan.md` against the needs of the first source backend. Remove what only one reader uses. Set the format version to 1 and state the compatibility rule: a reader of version 1 reads every later 1.x plan and ignores fields that it does not know.

Acceptance criteria:

- The review is a document in `design/` that lists every change with its reason.

#### 160. Review runtime-contract.md against a second runtime

Repository: `rnclang/rnclang`. Labels: `phase-2`.

Depends on: "Write runtime-contract.md, first version".

Write the test list of a runtime in another language from `runtime-contract.md` and the documents that it names, without reading the Rust runtime. Every question that the documents do not answer is a finding and is fixed in the specification.

Acceptance criteria:

- The list of findings, each with the pull request that closed it.

#### 161. Conformance harness for a program of any language

Repository: `rnclang/runcil`. Labels: `phase-2`, `conformance`.

Depends on: "Conformance harness: the run stage, in the process and with built programs".

Let the harness run a command that the user gives in the place of `runcil build`: the command gets the plan of a case file on standard input and must write a program. The harness then drives the program through the world protocol.

Acceptance criteria:

- The Rust target passes through this path with `runcil build` as the command.

#### 162. Backends as separate programs

Repository: `rnclang/runcil`. Labels: `phase-2`, `build`.

Depends on: "Freeze the plan format as version 1".

`runcil build --lang name` starts the program `runcil-backend-<name>` from the path, writes the plan to its standard input, and passes `-o`, the options after `--`, and `--resources dir`. That directory holds every static resource that the plan names, each in a file whose name is its SHA-256 digest in hexadecimal. Document the contract of such a program in `docs/backends.md` of the runcil repository.

Acceptance criteria:

- A sample backend that prints the number of steps of the plan, and the size of each resource from the directory, works through `--lang`.

#### 163. Go backend: the runtime library

Repository: `rnclang/runtime`. Labels: `phase-2`.

Depends on: "Review runtime-contract.md against a second runtime".

Create a repository for the Go runtime. Implement level 1 of the runtime contract, then level 2, each against the conformance cases. This issue tracks the work; it is split when phase 2 starts.

Acceptance criteria:

- The evaluate cases pass for level 1, and the local run cases for level 2.

#### 164. Go backend: the generator

Repository: `rnclang/runcil`. Labels: `phase-2`, `build`.

Depends on: "Backends as separate programs"; "Go backend: the runtime library".

Write `runcil-backend-go`: Go source from the plan, with a typed record for parameters and output, one function for a scenario, and an option for a program with the command line of the scenario.

Acceptance criteria:

- Every evaluate and local run case passes through the harness for any language.
- The generated code is formatted and builds without a warning of `go vet`.

#### 165. Further target languages

Repository: `rnclang/rnclang`. Labels: `phase-2`.

Depends on: "Go backend: the generator".

Decide the order of TypeScript and Rust source as targets, and open the three issues for each: runtime, generator, conformance run.

Acceptance criteria:

- A decision document in `design/`.

#### 166. A shell backend: scenarios as scripts that run on the target

Repository: `rnclang/rnclang`. Labels: `phase-2`.

Depends on: "Backends as separate programs".

Phase 2, later. The owner asked for it; it is hard and specific, but not impossible.

A program that `runcil build` makes runs on the machine of the operator and reaches a target through `ssh`. A shell backend makes a script instead, which runs on the target itself, so nothing binary runs there: no program is copied, and nothing is downloaded or executed on the target apart from its own shell and tools. With it, a scenario can run on a machine that refuses to run a foreign binary, and with a server that forbids forwarded connections.

Write a design document for a backend `runcil build --lang bash`, by design/backends.md. It decides:

- The shell: bash with a minimum version, or POSIX `sh` (dash, BusyBox). The script cannot rely on tools beyond those of sessions.md, section 5.3, plus a list that the document names.
- How the script reaches the target and runs there, for example `ssh host sh -s`. Where its resources and its arguments come from. That secrets are never in the text of the script.
- The values of the language in a shell: strings, numbers, lists, maps and records, and the exact rules of values.md that a shell can and cannot keep. The subset of the language that the backend accepts. A scenario outside the subset fails at build time with a diagnostic at the construct, and `runcil check --lang bash` reports the same.
- The operations: the POSIX scripts of `host::posix` (design/runtime.md) already perform `exec`, the file operations, `package`, `service` and `user` through a shell. The backend reuses them where it can.
- Scenarios with several machines: what a step `on` another machine does, or that the backend rejects it.
- What comes back to the operator: the output, the exit status, the events of events.md as JSON lines, and the record of the run.
- Deadlines, retries, handlers, `maxFailures` and dry run in a shell.

Acceptance criteria:

- A decision document in `design/`, with the subset written as a list of constructs and functions.
- The issues of the backend are filed with the label `phase-2`: the runtime library in shell, the generator, and the conformance run. The conformance run uses the harness for any language, against dash, bash and BusyBox in containers.

## 7. The issues by repository

The same issues, in their order, for each repository. The number is that of section 6.

### `rnclang/rnclang`

| # | Milestone | Title |
|---|---|---|
| 1 | 1 | Set up the specification repository |
| 2 | 1 | Port values.md, diagnostics.yaml and the conformance README |
| 3 | 1 | Specify slice 1 of the language: language.md and grammar.ebnf |
| 4 | 1 | Contracts and operations of slice 1: message and exec |
| 5 | 1 | Slice 1, corrections: `output` on a line, comments after a caption, one-entry `values`, RCL2102 |
| 6 | 1 | Keys of a map are expressions: language.md, the grammar, format.md and the cases |
| 7 | 1 | tool.md, part 1: run, build, check, fmt, and the command line of a scenario |
| 39 | 2 | Port language.md: types, presence, parameters, expressions, pipelines, collections |
| 40 | 2 | Port language.md: strings, block literals, conversion, templates, resources |
| 41 | 2 | Specify the short forms |
| 42 | 2 | Write format.md: the canonical text |
| 43 | 2 | Review the grammar for ambiguity |
| 44 | 2 | Port the syntax cases |
| 45 | 2 | Port the check cases, part 1 |
| 46 | 2 | Port the evaluate cases and contracts/functions.yaml |
| 64 | 3 | Port execution.md and the language text on steps and control |
| 65 | 3 | operations.md: sleep, fail, sh, probe, creates and removes |
| 66 | 3 | Port the language text on modules; one import statement |
| 67 | 3 | Port events.md; add the event output |
| 68 | 3 | Specify the world protocol for built programs |
| 69 | 3 | Port the run and check cases of execution, processes and modules |
| 84 | 4 | operations.md: file, directory, link and the fs operations |
| 85 | 4 | Port secrets.md; add prompt, prompt.secret, random.string and the record run |
| 86 | 4 | How a module is an operation; the layout of std/ |
| 87 | 4 | operations.md: facts, package, service, user |
| 88 | 4 | operations.md: file.line and file.block |
| 96 | 5 | Port dry-run.md and its cases |
| 100 | 6 | Advice codes RCL7001 to RCL7014 |
| 103 | 6 | std/apt and std/yum: repositories and keys |
| 104 | 6 | std/systemd and std/openssh: unit files and authorized keys |
| 106 | 7 | sessions.md: the target, `on`, sessions without a declaration; local, sudo, ssh |
| 107 | 7 | inventory.md: types, file, selection, the wrapper |
| 118 | 7 | Check every example of the specification with a released runcil |
| 119 | 8 | Port network.md with the new names |
| 126 | 9 | project.md: runcil.yaml, runcil.lock and packages |
| 129 | 10 | Port resume.md and the history of runs (obsolete) |
| 132 | 10 | tool.md: the record of a run and the command history |
| 137 | 12 | extension-protocol.md, version 1 (obsolete) |
| 140 | migration | Modules of Ansible collections as operations: the text of the extension and its cases (obsolete) |
| 150 | later | Further standard packages |
| 153 | later | std/systemd: a restart that the state of the machine decides |
| 154 | later | LLVM extensions: the manifest, the contract and the extension interface |
| 157 | phase-2 | plan.md: the provisional format of the plan, for slice 1 |
| 158 | phase-2 | Write runtime-contract.md, first version |
| 159 | phase-2 | Freeze the plan format as version 1 |
| 160 | phase-2 | Review runtime-contract.md against a second runtime |
| 165 | phase-2 | Further target languages |
| 166 | phase-2 | A shell backend: scenarios as scripts that run on the target |

### `rnclang/runcil`

| # | Milestone | Title |
|---|---|---|
| 21 | 1 | Set up the runcil repository |
| 22 | 1 | rcl-diag: codes, positions and rendering |
| 23 | 1 | Lexer: indentation, comments, numbers, durations, strings with insertions |
| 24 | 1 | Parser, part 1: slice 1 with captions and line properties |
| 25 | 1 | Formatter, part 1: slice 1 |
| 26 | 1 | rcl-plan: the plan types and their JSON form, for slice 1 |
| 27 | 1 | Checker, part 1: names and types of slice 1, message and exec |
| 28 | 1 | rcl-eval and rcl-interp: `runcil run` for slice 1 (obsolete) |
| 29 | 1 | The commands check, fmt, run and version |
| 30 | 1 | rcl-llvm, part 1: IR text for slice 1 |
| 31 | 1 | Keys of a map are expressions: parser, checker, formatter and plan |
| 32 | 1 | rcl-llvm, slice 1, part 2: maps, lists that spread, fields of a result value |
| 33 | 1 | rcl-toolchain: find, verify and fetch kits and packs |
| 34 | 1 | xtask kit: the kit of a host from the Rust distribution |
| 35 | 1 | `runcil build` for the host and for another target |
| 36 | 1 | `runcil run`: build into the cache and execute |
| 37 | 1 | End-to-end test of milestone 1 |
| 38 | 2 | Conformance harness: the stages syntax, check and evaluate |
| 54 | 2 | Lexer and parser, part 2: the whole expression and declaration grammar |
| 55 | 2 | Parser: the short forms |
| 56 | 2 | Formatter, part 2: the whole grammar and format.md |
| 57 | 2 | Checker, part 2: types, assignability, expected and common types |
| 58 | 2 | Checker, part 3: presence, nullability and narrowing |
| 59 | 2 | Checker, part 4: calls, overloads, pipelines, constants |
| 60 | 2 | Checker, part 5: templates, tests, resources; `runcil test` |
| 61 | 2 | rcl-eval, part 2: every expression (obsolete) |
| 62 | 2 | rcl-llvm, part 2: every expression; evaluate cases in built form |
| 63 | 2 | `runcil test`: build and run the template tests |
| 77 | 3 | Parser and checker: steps, results, policies, hooks, groups, repetition, selection, handlers |
| 78 | 3 | Checker: modules, imports, forwarding, the project loader |
| 79 | 3 | Checker: defaults, one item for a list, output fields through the result |
| 80 | 3 | rcl-interp and rcl-llvm, part 3: every kind of step, and modules |
| 81 | 3 | Conformance harness: the run stage, in the process and with built programs |
| 82 | 3 | `--events json`, `--verbose` and progress on a terminal |
| 83 | 3 | Link modes merged and objects; measure the link of the full runtime |
| 93 | 4 | Checker: secrets, levels, sinks, expose, sensitive |
| 94 | 4 | Operations that are modules: std/prelude compiled into runcil |
| 95 | 4 | Secrets and the project manifest in `runcil run` |
| 99 | 5 | Unknown values in rcl-eval and rcl-llvm; `--dry-run` |
| 101 | 6 | rcl-lint: the framework and the rules that need the tree |
| 102 | 6 | rcl-lint: the rules that need the check |
| 105 | 6 | Standard packages: imports that start with std/ |
| 114 | 7 | Checker and backends: sessions and targets |
| 115 | 7 | Inventory in `runcil run`: selection, the wrapper, connection options |
| 116 | 7 | toolchain.lock from the first published packs and kits |
| 117 | 7 | Release 0.1: binaries, kits, full archives, signatures |
| 125 | 8 | Checker and backends: the type stream |
| 127 | 9 | Packages from a directory and from git: `runcil pkg` |
| 128 | 9 | Operations of packages in the checker and in build |
| 131 | 10 | `--history`, `--resume` and `runcil history` (obsolete) |
| 134 | 10 | `runcil history`, and the history options of `run` |
| 136 | 11 | `runcil debug`: the debug adapter (obsolete) |
| 139 | 12 | Packages with programs: contracts and the allow list (obsolete) |
| 141 | migration | `runcil pkg`: Ansible collections from Galaxy (obsolete) |
| 142 | migration | Ansible modules in the checker: contracts from documentation, and the module archive (obsolete) |
| 144 | migration | `runcil convert`, part 1: tasks, handlers and variables |
| 145 | migration | `runcil convert`, part 2: Jinja2 expressions and templates |
| 146 | migration | `runcil convert`, part 3: roles and inventories |
| 147 | later | A kit of our own: one static program for assembling and linking |
| 151 | later | Embed large resources through the linker |
| 156 | later | LLVM extensions in runcil: fetch, verify, check and link |
| 161 | phase-2 | Conformance harness for a program of any language |
| 162 | phase-2 | Backends as separate programs |
| 164 | phase-2 | Go backend: the generator |

### `rnclang/runtime`

| # | Milestone | Title |
|---|---|---|
| 8 | 1 | Set up the runtime repository |
| 9 | 1 | Replace the specification submodule with a pinned download |
| 10 | 1 | Values, part 1: the value type, strings, lists, records |
| 11 | 1 | Operators and text forms for bool, int and string |
| 12 | 1 | Engine, part 1: a sequence of steps |
| 13 | 1 | The machine interface, `local`, and the operations message and exec |
| 14 | 1 | Events and the text sink |
| 15 | 1 | The command line of a scenario |
| 16 | 1 | The C interface, version 1, for slice 1 |
| 17 | 1 | Packs: bitcode and native parts for the four targets |
| 18 | 1 | Packs: the runtime also as native objects |
| 19 | 1 | abi.json: tables, operations and data symbols |
| 20 | 1 | The C interface for slice 1, part 2: maps, joined lists, one layout of a result |
| 47 | 2 | Values, part 2: float, duration, datetime, bytes, maps, any |
| 48 | 2 | Standard functions: text and regular expressions |
| 49 | 2 | Standard functions: collections, maps, order, numbers, versions, quoting, encoding |
| 50 | 2 | Standard functions: conversion, JSON and YAML |
| 51 | 2 | Templates at run time |
| 52 | 2 | Split the value library into the crate rcl-value |
| 53 | 2 | C interface: every operator, function, collection and template service |
| 70 | 3 | Engine, part 2: policies, tries, deadline, conditions, output |
| 71 | 3 | Engine, part 3: hooks, groups, selection, handlers, modules |
| 72 | 3 | Engine, part 4: repetition, concurrency, failure limits |
| 73 | 3 | Engine, part 5: cancellation and signals |
| 74 | 3 | Processes complete: environment, working directory, input, creates and removes |
| 75 | 3 | The JSON event sink |
| 76 | 3 | The scripted host and the world protocol |
| 89 | 4 | local: stat, list, read, write, remove, link, owners and groups |
| 90 | 4 | Operations: file, fs.read, fs.bytes, fs.stat, fs.list, directory, link |
| 91 | 4 | Secrets: wiped memory, sources, redaction marks |
| 92 | 4 | Operations: prompt, prompt.secret, random.string; the record run |
| 97 | 5 | The dry-run mode: unknown values, states of a step, handlers |
| 98 | 5 | The report of a dry run, with diffs |
| 108 | 7 | host::posix: the scripts and the framing |
| 109 | 7 | host::sudo |
| 110 | 7 | host::ssh with russh |
| 111 | 7 | Sessions in the engine: targets, opening, sharing, closing, lost connections |
| 112 | 7 | The machine test matrix |
| 113 | 7 | The operation reboot |
| 120 | 8 | http and net operations through curl on the machine (obsolete) |
| 121 | 8 | Machines open connections: `connect` on local, ssh and sudo |
| 122 | 8 | The HTTPS client of the runtime: rustls, trust, proxies |
| 123 | 8 | Operations http.get to http.check, net.download and net.upload on the client of the runtime |
| 124 | 8 | Streams: fs.stream, readers, copies between machines |
| 130 | 10 | The record of a run and the resumed mode (obsolete) |
| 133 | 10 | The record of a run: an audit log at a default place |
| 135 | 11 | The debug hook, the debug protocol and the debug variant of a pack (obsolete) |
| 138 | 12 | Operations that are programs (obsolete) |
| 143 | migration | The operation ansible.module: run a module on a machine (obsolete) |
| 148 | later | A standard library built for size |
| 149 | later | Position-independent static programs for Linux |
| 152 | later | A lock on the target for the time of a session |
| 155 | later | The extension interface: operations and machine functions with C linkage |
| 163 | phase-2 | Go backend: the runtime library |
