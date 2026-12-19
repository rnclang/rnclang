# The architecture of `runcil`

This document describes the implementation: the command `runcil`, its crates, the way from a source file to a program, and the toolchain that a build needs. It is not normative for the language. The language is defined in `spec/`, without a word about Rust or LLVM.

Related documents: [runtime.md](runtime.md) (the runtime crate), [backends.md](backends.md) (other target languages), [extensions.md](extensions.md), [plan.md](plan.md).

Facts that were measured are marked **Measured**. They come from throwaway prototypes on macOS arm64 with Rust 1.96.0 (LLVM 22.1.2) and in a Linux x86-64 container with Rust 1.96.1. Section 12 lists them in one place. Everything else that is a number is an estimate and says so.

## 1. Decisions

| # | Decision |
|---|---|
| 1 | `runcil run` works like `go run`. It builds the program exactly as `runcil build` does, keeps it in a build cache, and replaces itself with it. `runcil` has no interpreter of the plan. This is the owner's decision |
| 2 | `runcil build` turns the plan into LLVM IR, merges it with the bitcode of the runtime, and lets `lld` optimize and link the whole program |
| 3 | One piece of code executes a scenario: the generated module with the runtime, in a built program. The checker folds constant expressions with the value library of the runtime and writes the result into the plan, so no expression is evaluated by two pieces of code |
| 4 | `runcil` has no LLVM library inside. It writes IR as text. Two programs do the rest: `llvm-as` and `lld` |
| 5 | These two programs come from the Rust distribution that built the runtime, so their LLVM is exactly the LLVM that wrote the bitcode. `runcil` ships them as a "kit" for each host |
| 6 | The runtime ships as a "pack" for each target: bitcode, a few native objects, the C library and the start files. A user needs no Rust, no system linker, no system LLVM and no SDK |
| 7 | `run` needs the kit and the pack of the host. The full archive, which holds them, is the normal way to install. The bare binary still checks, formats and lints alone, and fetches the rest on its first `run` or `build` |
| 8 | Targets of the MVP: `linux/amd64`, `linux/arm64` (static, musl), `darwin/arm64`, `darwin/amd64`. Every host builds for every target |
| 9 | The build cache is addressed by content: the digest of the generated IR, of the pack and of the kit, and the link mode. Runs at the same time share it through a lock and a rename |
| 10 | A debug session runs a built program with a debug variant of the runtime. An expression that a person types is compiled into a small helper program. No second evaluator exists for it |

## 2. The pipeline

```text
source files (.rcl, .rclt, resources)
    |  rcl-syntax      tokens, tree, comments          RCL1xxx
    v
tree ------------------------------> rcl-fmt  (canonical text)
    |  rcl-check       names, types, presence, levels, short forms -> canonical form
    |  rcl-fold        constant expressions, with the value library   RCL2xxx, RCL4xxx for constants
    v
plan  (target-independent; `--emit=plan` writes it as JSON) ---> rcl-lint (advice)
    |  rcl-llvm        scenario.ll: constants, step tables, one function per expression
    |  llvm-as
    v
scenario.bc  +  pack of the target (rt.bc, native objects, libc, start files)
    |  lld, with link-time optimization
    v
one program  ------>  the build cache
    |                      |
    `runcil build -o`      `runcil run`, `test`, `debug`: execute it
```

There is one way from a plan to behavior. Every command that executes a scenario executes a built program.

### 2.1. Crates of `rnclang/runcil`

| Crate | Job | Depends on |
|---|---|---|
| `rcl-diag` | Codes, positions, spans, rendering of diagnostics. The table of codes is generated from `diagnostics.yaml` of the specification | |
| `rcl-syntax` | Lexer, parser, tree, comments, positions | `rcl-diag` |
| `rcl-fmt` | The formatter. Works on the tokens and the tree | `rcl-syntax` |
| `rcl-contract` | Loads contract files and package manifests | `rcl-syntax` (types) |
| `rcl-plan` | The plan: data types, JSON form, a stable dump for tests | `rcl-diag` |
| `rcl-fold` | Folds constant expressions for the checker: literals, operators, standard functions, lists and records of constants | `rcl-plan`, `rcl-value` |
| `rcl-check` | Names, types, presence, sensitivity, command lines and scripts, short forms. Produces the plan | `rcl-syntax`, `rcl-contract`, `rcl-plan`, `rcl-fold` |
| `rcl-lint` | Advice | `rcl-syntax`, `rcl-check` |
| `rcl-project` | The project root, the manifest, the lock file, size limits, packages | `rcl-check` |
| `rcl-llvm` | Writes IR for a plan. Runs the kit. One function goes from a plan and a target to a program | `rcl-plan` |
| `rcl-cache` | The build cache | |
| `rcl-toolchain` | Finds, fetches and verifies kits and packs | |
| `rcl-debug` | The debug adapter (milestone 11) | `rcl-check`, `rcl-llvm`, `rcl-cache` |
| `rcl-conformance` | The harness for the cases of `rnclang/rnclang` | all |
| `runcil` | The command | all |
| `xtask` | Builds kits and release archives | |

The runtime lives in `rnclang/runtime` ([runtime.md](runtime.md)). `runcil` does not load it. It links one crate of that repository, `rcl-value`: the values, the operators and the standard functions, without the engine, the machines, the operations, the sessions and the events. Section 3.5 says why.

Rules for the crates:

- `rcl-plan` names nothing of LLVM and nothing of the runtime. [backends.md](backends.md) says why.
- No crate of the workspace depends on `rcl-rt`. `rcl-llvm` learns the functions of the runtime from the file `abi.json` of the pack.
- `rcl-value` is pinned to the same tag of the runtime as the packs. `xtask` refuses a release in which they differ.
- The specification repository is a git submodule at `rnclang/`, pinned to a tag. It has `spec/`, `std/` and `conformance/` at its root, so its files are `rnclang/spec/diagnostics.yaml`, `rnclang/std/prelude/` and `rnclang/conformance/` in this repository. Contracts, `std/` modules and the table of codes are compiled into `runcil` from there. The runtime repository mounts it at the same place, for the contract files.

### 2.2. The parser, shared

One parser serves the compiler, the formatter, the linter and the debugger.

- Hand-written recursive descent, as in the Go implementation, where this shape needed no bug fix for formatting.
- The lexer keeps comments and blank lines in a side table, by token.
- Every node has a span. Text that comes out of an escape or a block literal keeps the position of its source byte.
- Short forms are parsed into nodes of their own. The checker makes the canonical form. The formatter therefore sees what the author wrote, and the plan sees one form.
- The parser recovers after an error and goes on, so that a file gives all its syntax errors at once. Only the first is normative.

## 3. `runcil run`

Decision, by the owner: `runcil run` works like `go run`. It builds the program in the way `runcil build` does, and then executes it. `runcil` has no interpreter of the plan.

The first version of this design interpreted the plan in the process of `runcil`. Expressions then had two executors, an evaluator in `runcil` and generated code, and a scenario that passed `run` could behave differently as a built program. The owner chose one executor over a start without a link.

### 3.1. What happens

1. Load the project, parse and check, with the profile of the host target. An error ends here, with the exit status 3. This happens on every run and takes milliseconds.
2. Write the IR of the scenario for the host target, in memory, and compute the cache key (section 3.2).
3. If the cache holds the program for the key, go to step 5.
4. Build: `llvm-as`, then `lld`, with the function that `runcil build` calls. Put the program into the cache.
5. Replace the process of `runcil` with the program (section 3.3).

The program that `run` executes and the program that `runcil build` writes for the host are the same bytes. `build` uses the same cache: after a `run`, `runcil build -o file` copies the program and links nothing.

`runcil test` and `runcil debug` follow the same steps with another program (sections 10.1 and 10.2).

### 3.2. The build cache

**The key** is the SHA-256 digest of these, in this order:

| Part | Covers |
|---|---|
| The text `runcil cache 1` | The layout of the cache |
| The SHA-256 of `scenario.ll` | The plan, the generator, the target (the IR holds the triple), every literal and position, and the bytes of the resources |
| The digest of the pack | The runtime, the C library, the start files, the arguments for the linker, the interface |
| The digest of the kit | `llvm-as` and `lld` |
| The link mode and the variant of the pack | `merged` or `objects` (section 4.3); normal, `test` or `debug` |

The digest of the IR is used in the place of a digest of the plan, because it also changes when the generator changes. Writing the IR costs milliseconds. An option that does not change the program, such as `-o`, is not part of the key.

**The place** is `build/` in the cache directory of `runcil`: the directory that `RUNCIL_CACHE` names, or `$XDG_CACHE_HOME/runcil`, or the place that the system has for caches. The directory and everything in it can be read by its owner only. `runcil` refuses a cache directory that another user can write.

```text
build/
    ab/abcdef…/program     The program. Read and execute, for the owner
    ab/abcdef…/used        An empty file. Its time is the time of the last use
    work/<random>/         One build: scenario.ll, scenario.bc, the program before it is published
    lock/abcdef…           One lock file for each key that is being built
```

**Runs at the same time.**

- A build happens under an exclusive lock on the lock file of its key. A second process that needs the same key waits, then finds the program and builds nothing.
- A finished build is published by renaming its directory from `work/` to its place. A reader therefore never sees half a program. If the place is taken, the builder removes its own copy and uses the one that is there: the bytes are equal.
- Where the file system has no locks, two processes can build the same program at the same time. The rename settles it, and both run.
- Runs of different scenarios do not wait for each other.

**Eviction.** After a build that added an entry, and at most once a day, `runcil` trims the cache:

1. Work directories older than one day are removed. They belong to builds that were killed, and to runs with `--no-cache`.
2. Entries that were not used for 30 days are removed.
3. If the entries together are larger than 1 GiB, the least recently used ones are removed until they fit. `RUNCIL_CACHE_SIZE` sets another limit.

An entry that was used in the last hour is never removed. A program that is removed while it runs keeps running; the system keeps its file until it ends. If `runcil` finds an entry gone between the lookup and the start, it builds once more.

```text
runcil cache dir       Print the directory
runcil cache trim      Trim now
runcil cache clean     Remove every entry
```

`--no-cache` builds into a work directory and executes from there. The next trim removes the program.

A program in the cache holds the literals of a scenario, as every built program does. It holds no secret: a scenario has none.

### 3.3. Executing the program

`runcil` does not start the program as a child. It replaces itself with it (`execve`). From that moment there is one process, the program, and nothing has to be passed through.

| What | How it reaches the program |
|---|---|
| The arguments of the scenario | They are the arguments of the program. A built program has the command line that the parameters of its scenario declare (`spec/tool.md`) |
| Options of the tool that a program also has: `--dry-run`, `--exit-code`, `--events`, `--verbose`, `--args-file`, `--secret-env`, `--secret-file`, `--inventory`, `--limit`, `--history`, `--resume` | `runcil` puts them before the arguments of the scenario |
| Options that only `runcil` has: `--project-root`, the size limits, `--no-cache`, `--offline`, `--link` | `runcil` uses them and does not pass them on |
| The name in the help text | The first element of the arguments is `runcil run <path>`. The program prints it in its usage line |
| Standard input, output and error, the terminal, the working directory, the environment | Inherited. The process is the same |
| Signals | The program has the process id that `runcil` had. `SIGINT`, `SIGTERM` and `SIGHUP` reach it and cancel the run by the rules of `spec/tool.md` |
| The exit status | That of the program |
| The event stream and the progress | The program writes them itself |
| Secrets from `runcil.yaml` | A built program reads no manifest. `runcil` turns each source into an option of the program: `env` into `--secret-env`, `file` into `--secret-file`, and `command` into `--secret-fd name=N`, after it ran the command and wrote the output into a pipe that the program inherits. A value from a command can have at most 16 KiB |

What `runcil` itself prints before the start:

- The diagnostics of the check.
- If a build is needed and takes more than half a second, one line on standard error, on a terminal only: `Building <path>`. It is removed when the build ends. With `--events json` nothing is printed.
- An error of the build. This is a bug of `runcil` or a broken toolchain, never an error of the scenario, and it says so.

The temporary files of a build are in its work directory. The program stays in the cache until a trim removes it.

### 3.4. What `run` needs

`run` needs the kit of the host and the pack of the host target. Section 7.3 says where they come from.

The cost of this model is the first run of a new or changed scenario, which waits for a link. Later runs of the same scenario start the cached program.

| Step | Time |
|---|---|
| Parse, check, write the IR, hash | Milliseconds (estimate) |
| A link that merges the bitcode of the probe runtime, at optimization level 2 | 2.0 to 3.3 seconds of processor time (**measured**) |
| The same at level 1 or 0 | About 1.05 seconds (**measured**). The program has the same size, because the bitcode of the pack is already optimized |
| A link of the scenario against the same runtime as native objects | 0.01 seconds (**measured**). The program has the same size |
| A merged link of the full runtime | 5 to 15 seconds (estimate: the runtime will be several times larger than the probe) |

Decisions that follow:

- The arguments for the linker ask for optimization level 1. Level 2 doubles the time and gains nothing.
- A pack also holds the runtime as native objects, and `--link objects` uses them (section 4.3). The default stays `merged`, because the owner's requirement is that the LLVM of the scenario and of the runtime are merged. Milestone 3 measures both modes with the full runtime and reports the numbers. Which mode is the default is the owner's choice then.
- The link-time cache of `lld` did not help. **Measured**: with a summary added to the bitcode, the cache directory stayed empty and the time did not change.

### 3.5. Constants, and what `runcil` still evaluates

The language requires that the checker evaluates every constant expression and reports its error before the run: `1 / 0`, a pattern that is not valid, an argument outside a limit. So `runcil` must compute values in one place.

- `rcl-fold` does it, and only for constant expressions as `language.md` defines them: literals, and operators, standard functions, lists and records applied to constants.
- It calls the crate `rcl-value` of the runtime repository. These are the same functions, from the same revision, that a built program runs.
- The result replaces the expression in the plan, as a literal. A built program never evaluates that expression. So each expression is evaluated by exactly one piece of code: a constant by the checker, everything else by generated code.
- What exists twice is small: how to walk `and`, `or`, `??`, `if … else` and a call. A test guards it. With folding turned off by a switch that only tests have, the checker still reports the errors of constants but leaves the expressions in the plan. All evaluate cases must then give the same outputs as with folding.

`runcil` links nothing else of the runtime. It has no engine, no machines, no operations and no SSH inside.

Rejected:

| Option | Reason |
|---|---|
| An interpreter of the plan in `runcil`, for `run` | The first design. Two executors of expressions, which the owner rejected |
| The value functions written a second time in `runcil` | Certain to drift |
| Constants evaluated by building and running a program during the check | A link for every check |
| `runcil` stays the parent of the program and forwards input, output and signals | Code for forwarding, a second process, and a terminal that belongs to the wrong one |
| A JIT | It needs LLVM as a library inside `runcil`. Section 6 rejects that |

## 4. `runcil build`

```text
runcil build [-o file] [--target os/arch] [--emit kind] [--link mode] [--lang name] scenario.rcl
```

| Option | Meaning |
|---|---|
| `-o file` | The output. Without it, the name of the scenario without `.rcl`, in the working directory |
| `--target os/arch` | The target. Without it, the host |
| `--emit kind` | Stop early and write an intermediate: `plan` (JSON), `llvm-ir` (text), `llvm-bc`. The default is `bin` |
| `--link mode` | `merged` (default) or `objects`: section 4.3 |
| `--lang name` | Reserved for other target languages. `native` is the default and the only value in phase 1 ([backends.md](backends.md)) |
| `--offline` | Never fetch a kit or a pack |
| `--no-cache` | Do not use the build cache |

The steps:

1. Load the project, parse and check. The profile of the target is an input of the check, so a scenario that uses something the target lacks fails here with `RCL2104`.
2. `rcl-llvm` writes `scenario.ll`. It starts with the triple and the data layout of the target, which the pack gives, and with the declarations of the runtime functions, which the pack gives as `abi.ll`.
3. `llvm-as` turns the text into bitcode.
4. `lld` links `scenario.bc`, `rt.bc` and the native parts of the pack, with link-time optimization. Everything that the scenario does not reach is removed.
5. The program is written without debug sections, into the build cache (section 3.2), and copied to the place that `-o` names.

Steps 2 to 5 are one function of `rcl-llvm`. `run`, `test`, `debug` and the conformance harness call the same function.

A build does not read the network, apart from fetching a missing part of the toolchain (section 7).

The same source, the same `runcil` and the same target give the same bytes. Nothing in the output depends on the time, on a path of the build machine or on the order of a hash map. A test in CI builds twice and compares.

### 4.1. Targets

| Target | Form of the program | C library | Start files |
|---|---|---|---|
| `linux/amd64`, `linux/arm64` | ELF, statically linked, no interpreter | musl, from the Rust distribution (`self-contained/libc.a`) | `crt1.o`, `crti.o`, `crtn.o` from the same place |
| `darwin/arm64`, `darwin/amd64` | Mach-O, linked against `libSystem` only, for macOS 11 or later, with the ad-hoc signature that `lld` adds | The system | A stub file `libSystem.tbd` in the pack |

- A Linux program runs on every distribution and in an empty container. This is the form for a program that is copied to a host.
- macOS has no static programs. The stub is a text file with the names of the symbols that the runtime imports. It holds nothing of an SDK.
- **Measured**: all four were built on one macOS arm64 host with `rust-lld` and the files above. The `darwin` programs and the `linux/amd64` program ran. The `linux/arm64` program was built and not run.
- **Measured**: `rust-lld` of Rust 1.96 could not read `libSystem.tbd` of the newest Xcode SDK ("unknown architecture"). The stub avoids the SDK, and with it this kind of break.

Later targets, each a pack and a profile: `linux/riscv64`, a position-independent static program for Linux, WebAssembly (a module cannot start a process, so its profile lacks `exec`), Windows (the interface `host` assumes POSIX; Windows needs its own review).

### 4.2. What the generated module holds

`scenario.ll` holds real code and tables. It holds no interpreter and no copy of the plan.

| Part | Form |
|---|---|
| Text, positions, names, types of records | Constants |
| Static resources | Constants. The runtime reads them in place. The plan names a resource by its digest; the generator takes the bytes from the resource store ([backends.md](backends.md), section 3.3) |
| Each expression: a guard, an argument, a description, a policy, an output, a default, a value | One function. It calls runtime functions and branches for `and`, `or`, `??` and `if … else` |
| Each step | A row of a table: the operation, its position, and pointers to the functions of its expressions |
| Each sequence: the steps of a scenario, a group, a case, a hook, a handler, a module | A table of steps |
| The command line of the scenario | A table of parameters and secrets |
| `main` | Calls `rcl_run` with the root table |

A step names its operation by the symbol of the runtime: `@rcl_op_exec`, `@rcl_op_file`. A call of a standard function names `@rcl_fn_trim`. A session names `@rcl_session_ssh`. A program therefore refers only to what its scenario uses, and the link removes the rest. **Measured**: an operation that the probe scenario did not use was absent from every linked program.

The runtime has no table that maps a name to an operation. Such a table would keep everything alive, and nothing needs one: `runcil` does not load the runtime.

Repetition, `collect` and templates do not become loops in IR. The runtime walks the collection and calls a function of the module for each element. The generated code is therefore straight lines with a few branches, and its text is easy to write and to read.

### 4.3. Link modes

| Mode | Inputs of `lld` | Use |
|---|---|---|
| `merged`, the default | `scenario.bc` and `rt.bc`: the bitcode of the scenario and of the runtime become one module | The owner's requirement. Code of the runtime can be inlined into the scenario |
| `objects` | `scenario.bc` and `rt.a`: the same runtime, compiled to native objects when the pack was built, one section for each function | A link in a fraction of a second. The linker still removes every function that the scenario does not reach |

- Both modes give the same behavior: the runtime is the same source, built by the same compiler.
- **Measured** on the probe: 303,600 bytes merged, 303,696 bytes with objects. The operation that the scenario did not use was absent in both.
- `run` and `build` use the same mode unless told otherwise, so they stay the same bytes. `RUNCIL_LINK` sets the mode for both.
- The helper programs of the debugger are linked with `objects` (section 10.2).

## 5. The interface between generated code and the runtime

This is the binary interface of the LLVM target. It belongs to the implementation. The language-neutral description of what a runtime provides is another document ([backends.md](backends.md)).

### 5.1. Rules

- Every function has C linkage and a name that starts with `rcl_`.
- A parameter is a pointer, a 32-bit integer, a 64-bit integer or a double. No structure is passed by value. The signatures are therefore the same on every target.
- The interface has a number. The runtime defines the symbol `rcl_abi_N`, and every generated module refers to it. A module for another number does not link.
- `rcl-llvm` never hard-codes a signature. The pack holds `abi.ll`, the declarations, and `abi.json`, the same as data. Both are extracted from `rt.bc` when the pack is built, so they cannot disagree with the runtime. A call with wrong types fails in `llvm-as`.
- Tables have fields of pointer size only. A layout is then a count of words, and it holds on 32-bit targets too.

### 5.2. Values

A value is 16 bytes: a tag word and a payload word. Generated code treats it as opaque, except that it may write the immediate kinds itself.

| Tag | Kind | Payload |
|---|---|---|
| 0 | Missing | |
| 1 | Null | |
| 2 | `bool` | 0 or 1 |
| 3 | `int` | The integer |
| 4 | `float` | The bits of the double |
| 5 | `duration` | Nanoseconds |
| 6 | `datetime` | Seconds since 1970; the nanoseconds stand in the tag word |
| 7 | `string` | A pointer |
| 8 | `bytes` | A pointer |
| 9 | List | A pointer |
| 10 | Map | A pointer |
| 11 | Record, also a result | A pointer |
| 12 | Stream | A pointer |
| 13 | Unknown, in a dry run | |
| 14 | Not kept, in a resumed run | |

- A value behind a pointer is immutable and counted. Copying a value is `rcl_v_copy`, dropping it is `rcl_v_drop`. Values can be shared between threads.
- **Strings** are UTF-8 with a length. A literal of the scenario is a constant of the module; `rcl_v_str` makes a value that points to it and copies nothing.
- **Lists** are arrays of values.
- **Maps** are arrays of key and value, sorted by key. This is the order of the language, and maps of scenarios are small.
- **Records** hold their fields by index, in the order of their type, with the tag Missing for a field that is absent. A record points to a description of its type, which is a constant of the module: the field names, for JSON and for events. The checker turns every field name into an index.
- Sensitivity is not in a value. It is a fact of the source. A step table says which of its arguments and result fields are redacted.

### 5.3. Functions of expressions

```text
i32 thunk(ptr ctx, ptr frame, ptr out)
```

- `frame` holds the variables that are visible: parameters, values, results, the names of `each`. The runtime owns frames. The checker gave every variable a depth and a slot, and `rcl_frame_get(frame, depth, slot)` returns a pointer to it.
- `out` receives the result.
- The return value is a status: 0 for a value, 1 for an error, 2 for unknown.

Runtime functions that can fail have the same shape of result. They take the context and the index of a position:

```text
i32 rcl_int_add(ptr ctx, i32 pos, ptr a, ptr b, ptr out)
i32 rcl_fn_trim(ptr ctx, i32 pos, ptr types, ptr args, i64 count, ptr out)
```

The checker knows the type of every operand, so the generated code calls the function for that type: `rcl_int_add`, `rcl_float_add`, `rcl_str_concat`. All standard functions have one signature.

### 5.4. Errors and outcomes

- There is no unwinding. The runtime is built with `panic = abort`. A panic is a bug of the runtime and ends the program with a message.
- An error of evaluation is a status of 1. The runtime function that failed stored the code, the position and the details in the context. The generated function returns the status at once. The engine reads the error and makes it the failure of the step, by the rules of `execution.md`.
- Unknown is a status of 2. The first read of an unknown value ends the function, which is what `dry-run.md` requires of an expression.
- The result of an operation is a record that the engine builds. Generated code only reads it.

### 5.5. Cleanup

- A function of the module keeps its temporary values in slots on its stack, which start as Missing. It has one exit block. That block calls `rcl_v_drop` on all slots. Every early return jumps there.
- Generated code never writes to a frame. It returns a value to the engine, and the engine stores it.
- Sessions, processes, files and threads belong to the engine. No generated code opens or closes anything.

The order of evaluation, the failure paths and the cleanup are therefore explicit and small. This was a stated requirement for a target without a garbage collector.

## 6. Where the LLVM toolchain comes from

### 6.1. What a build needs

**Measured**: with the runtime as bitcode, two programs are enough.

| Program | Job | Why it cannot be left out |
|---|---|---|
| `llvm-as` | IR text to bitcode | `lld` does not read IR text (**measured**: "unhandled file type") |
| `lld` | Merge, optimize, generate code, link. One binary serves ELF, Mach-O and WebAssembly | |

`llvm-link`, `opt` and `llc` are not needed. The earlier probe used them; `lld` does their work in one step, with the same size of the result (**measured**: 394,592 bytes against 396,960).

### 6.2. Decision: a kit for each host, taken from the Rust distribution

The kit of a host holds `rust-lld` and `llvm-as` from the Rust release that built the runtime, with the LLVM shared library where these programs need it, and the license texts.

Reasons:

- **Version skew is impossible.** The LLVM that reads the bitcode is the LLVM that wrote it, to the patch. The rule "the reader must not be older than the writer" is met by construction.
- **No LLVM build in our CI.** The Rust project builds these programs for every host that we support.
- **Every target from every host.** `rust-lld` is a cross linker and holds the code generators of all targets.
- **`runcil` itself has no LLVM dependency.** It builds with plain `cargo` in a minute, and its release does not wait for LLVM.

Sizes:

| Part | Size | Compressed |
|---|---|---|
| `rust-lld`, macOS arm64, LLVM linked in | 131 MB (**measured**) | 27.7 MB with zstd (**measured**) |
| `llvm-as`, macOS arm64 | 4.6 MB (**measured**) | About 1.5 MB (estimate) |
| `rust-lld`, Linux x86-64 | 11.6 MB (**measured**) | |
| `libLLVM.so`, Linux x86-64, which `rust-lld` loads | 199.5 MB (**measured**) | About 45 MB (estimate) |

So a kit is a download of about 30 MB on macOS and about 45 MB on Linux.

A later issue, not part of the MVP, builds a kit of our own: one static program that is `llvm-as` and `lld` with three code generators, from the LLVM source of the pinned Rust. The estimate is 10 MB compressed. The manifest of a kit names its programs, so `runcil` does not change when the kit does.

### 6.3. Rejected

| Option | Reason |
|---|---|
| LLVM inside `runcil`, through `inkwell` or `llvm-sys`, with `lld` as a library | A static LLVM must be built for every host in CI. The binary grows by the size of LLVM: the whole shared library is 136 MB for LLVM 22 (**measured**). Each of these crates supports a fixed list of LLVM versions, so every Rust release that moves LLVM would wait for the crate. `lld` as a library has no maintained Rust binding. And `check`, `fmt` and `lint` would carry all of it for nothing |
| The LLVM of the system | A user would have to install it, and its version can be older than the bitcode |
| Another code generator for some modes | It is not LLVM, and it could not merge with the bitcode of the runtime |
| Writing bitcode from `runcil`, to drop `llvm-as` | A bitcode writer is a risk with no user-visible gain while `llvm-as` is 1.5 MB. It stays possible |
| `llvm-link`, `opt`, `llc` and a linker | Four programs for the work of one. `llc` and `opt` are 125 MB each in the Rust distribution (**measured**) |

### 6.4. Licenses

| Part | License | Where it ends up |
|---|---|---|
| `rust-lld`, `llvm-as`, `libLLVM` | Apache 2.0 with LLVM exceptions; the Rust build of them under MIT or Apache 2.0 | The kit. The kit carries the license texts |
| Rust std in `rt.bc`, `compiler_builtins`, `libunwind` | MIT or Apache 2.0; Apache 2.0 with LLVM exceptions | The pack, and every built program |
| musl | MIT | The pack, and every built Linux program |
| Crates of the runtime, `ring` among them | MIT, Apache 2.0, ISC, and the license of `ring` | The pack, and built programs that use them |

All of them allow redistribution. `runcil licenses --target os/arch` prints the notices for a built program, so that a product can ship them. A check in CI (`cargo deny`) keeps a license that does not allow this out of the runtime.

## 7. The prepared runtime

The owner's requirement: a user of `runcil` needs no Rust. Rust builds `runcil` and the runtime in the CI of the project, and nowhere else.

### 7.1. How a pack is produced

In the CI of `rnclang/runtime`, for each target, with the Rust version that `rust-toolchain.toml` pins:

```text
cargo rustc --release --target <triple> -p rcl-rt-pack --crate-type staticlib -- --emit=llvm-bc
```

with the profile `opt-level = "z"`, `lto = "fat"`, `codegen-units = 1`, `panic = "abort"`.

- **Measured**: this writes one bitcode file that holds the runtime, its crates, and every part of Rust std that they reach. No Rust library is needed at the link. The standard library ships with bitcode, so stable Rust is enough.
- The C library and the start files are copied from the same Rust release: `lib/rustlib/<triple>/lib/self-contained/` holds `crt1.o`, `crti.o`, `crtn.o`, `libc.a` and `libunwind.a` for the musl targets (**measured**).
- `libcompiler_builtins` is copied from the same place. It is native code; Rust keeps it out of link-time optimization.
- The same build also writes a static library with the runtime as native objects. It goes into the pack as `rt.a`, for the link mode `objects` (section 4.3).
- Code that is not Rust, which today is the C and assembly of `ring` for SSH, is compiled by the C cross compiler of the CI and collected in `rt-native.a`. `lld` takes from it only what a program refers to.
- `abi.ll` and `abi.json` are extracted from `rt.bc`.
- For `darwin`, `libSystem.tbd` is written from the list of symbols that a link of the whole runtime imports.

| File of a pack | Linux | macOS |
|---|---|---|
| `rt.bc` | Yes | Yes |
| `rt.a`: the runtime as native objects, for the link mode `objects` | Yes | Yes |
| `rt-native.a`, `libcompiler_builtins.a` | Yes | Yes |
| `crt1.o`, `crti.o`, `crtn.o`, `libc.a`, `libunwind.a` | Yes | |
| `libSystem.tbd` | | Yes |
| `abi.ll`, `abi.json` | Yes | Yes |
| `pack.json`: triple, data layout, the arguments for `lld`, the versions of Rust and LLVM, the number of the interface, digests | Yes | Yes |
| License texts | Yes | Yes |

The arguments for `lld` are data in `pack.json`. A new target is a new pack, and `runcil` does not change.

Each pack has two more variants. `test` also holds the scripted machines of the conformance harness ([backends.md](backends.md), section 4). `debug` also holds the debug hook (section 10.2). Neither is used for a program that a user builds or runs.

### 7.2. Size of a pack

| Part | Probe runtime | Full runtime |
|---|---|---|
| `rt.bc` | 3.3 MB; 1.1 MB with zstd (**measured**) | 12 to 20 MB; 4 to 6 MB compressed (estimate) |
| `libc.a` (musl) | 6.4 MB (**measured**) | The same; about 1.5 MB compressed (estimate) |
| `libcompiler_builtins.a` | 4.6 MB (**measured**) | The same; about 1 MB compressed (estimate) |
| `libunwind.a`, start files | 0.2 MB (**measured**) | The same |
| `rt.a` | 6.0 MB (**measured**) | 20 to 30 MB; 5 to 8 MB compressed (estimate) |
| `rt-native.a` | None | About 1.5 MB (estimate) |
| A pack as a download | | 12 to 17 MB for Linux, 10 to 15 MB for macOS (estimate) |

The CI of the runtime reports the real numbers with every build and fails above a limit ([runtime.md](runtime.md), section 9).

### 7.3. What `runcil` carries

Decision: the binary `runcil` carries no kit and no pack inside itself. A release has two forms.

| Form | Holds | For | Size |
|---|---|---|---|
| Full archive, `runcil-<version>-<host>.tar.zst` | `bin/runcil`, the kit of the host, the packs of all four targets | The normal way to install. `run` and `build` work offline from the first minute | 85 to 110 MB (estimate) |
| Bare binary | `runcil` | `check`, `fmt` and `lint` in an editor, a hook or a CI job; a start for `toolchain fetch` | 5 to 10 MB (estimate) |

`run` builds a program, so it needs the kit and the pack of the host, as `build` does. With the bare binary, the first `run`, `build`, `test` or `debug` fetches them: downloads of 40 to 60 MB together (estimate). With `--offline` that command fails and names the archives to install.

The bare binary is still worth having. A check, a format and a lint need nothing but it, and these are the commands that an editor and a commit hook call. `docs/install.md` recommends the full archive to everyone who runs scenarios.

A host needs a kit to run a scenario. In the MVP that means Linux with glibc, on `amd64` and `arm64`, and macOS. A host with another C library, such as Alpine, can check and format, and it can run every built program, which is static. It cannot `run` or `build` until the kit is a static program of our own (a later issue).

Rejected: to put the archives into the executable. Every user would carry them, and the first build would have to unpack them all the same.

`runcil` looks for a part in this order:

1. The directory that `RUNCIL_TOOLCHAIN` names.
2. `../lib/runcil/` next to the binary. This is the full archive.
3. The cache of the user: `toolchain/<version>/` in the cache directory of section 3.2.
4. The release of this `runcil` version, on the network, into the cache. Not with `--offline` or `RUNCIL_OFFLINE=1`.

```text
runcil toolchain list                  What is present, for which targets
runcil toolchain fetch [--target t]    Fetch into the cache; --all for every target
runcil toolchain install file...       Install archives that were copied by hand
runcil toolchain verify                Check every present part against its digest
```

### 7.4. Pinning and verification

- A `runcil` binary is built for one revision of the runtime. The file `toolchain.lock` of the repository lists, for that revision, the SHA-256 digest of the kit archive of every host and of the pack archive of every target. The table is compiled into the binary.
- `runcil` accepts a part only if its digest is in the table. This holds for every source: the directory next to the binary, the cache, a file given to `install`, and the network. A part of another `runcil` version is refused, even if it would work.
- The digest is checked when a part is installed, and again by `toolchain verify`. An installed part is stored under its digest and is read-only.
- Trust therefore rests on the `runcil` binary alone. A release signs the binaries and the archives (a signature and a provenance attestation of the forge), and a user verifies the binary with the usual tools. `runcil` needs no key and no signature code.
- At the link, the number of the interface is checked a second time: the symbol `rcl_abi_N` must resolve.
- The pack records the Rust and LLVM versions that built it, and the kit records its LLVM version. `xtask` refuses to make a release in which they differ.

### 7.5. No external tool

| Command | Needs on the machine of the user |
|---|---|
| `check`, `fmt`, `lint` | The `runcil` binary |
| `run`, `test`, `debug`, `build`, with the full archive | The archive. No network |
| The same, with the bare binary | The network once for the kit and once for each target, or archives installed by hand |
| A built program | Nothing on Linux. `libSystem` on macOS, which every Mac has |

No mode needs Rust, a C compiler, a system linker, a system LLVM or an SDK.

Two things do need an external program, and both are at run time, not at build time:

- The network operations run `curl` on the machine of their session ([runtime.md](runtime.md), section 6). A machine without `curl` fails such a step with `RCL5103`. This keeps a TLS library out of every program.
- The operations on another machine need `sh` and a few POSIX tools there, as `sessions.md` lists.

Rust is needed by one more group of people: authors of a native extension ([extensions.md](extensions.md)). A user of such an extension gets it as a pack.

After the MVP, `runcil pkg` fetches a package from a git repository with the program `git`. Only that command needs it. A project that keeps its packages in its own repository never does.

## 8. The formatter

```text
runcil fmt [path...]          Rewrite the files; print the names of those that changed
runcil fmt --check [path...]  Change nothing; exit 1 if a file would change
runcil fmt --diff [path...]   Change nothing; print the differences
runcil fmt -                  Read standard input, write standard output
```

- A path is a file or a directory. A directory means every `.rcl` file below it.
- There is one style and no option. `spec/format.md` defines it, and the conformance cases of the stage `syntax` test it.
- The formatter needs the tree only. It runs on a file that does not pass the check.
- It works on tokens: it never changes a literal, a comment or the order of anything. It sets indentation, spaces, blank lines, and the choice between a short form and its canonical form where `format.md` gives a rule ([sugar.md](sugar.md)).
- Formatting a formatted text changes nothing. A fuzz test holds this.

## 9. The linter

```text
runcil lint [path...] [--deny]
```

- Advice goes to standard error, with a code, a position and a text. The exit status is 0, or 1 with `--deny` if there was advice.
- `lint` runs the check first. If the check fails, it reports the errors and the advice of the rules that need the tree only.
- `runcil check` reports errors only. `runcil run` and `runcil build` report no advice.

Configuration, in `runcil.yaml`:

```yaml
lint:
  RCL7001: off
  RCL7006: error
```

A rule can be `off`, `advice` (the default) or `error`. A comment `# lint: allow RCL7004` before a step silences one rule for that step.

The first rules:

| Code | Advice | Needs |
|---|---|---|
| `RCL7001` | A step that can change a machine has no description | Check |
| `RCL7002` | `exec` runs `sh -c` or `bash -c`: use `sh` | Tree |
| `RCL7003` | A script of `sh` uses nothing of a shell: use `exec` | Tree |
| `RCL7004` | A process does what an operation does: `systemctl`, a package manager, `mkdir`, `chown`, `chmod`, `ln`, `rm`, `useradd`, `usermod`, `curl -o`, `sed -i`, `echo … >>` | Tree |
| `RCL7005` | A value, a result or an import is never used | Check |
| `RCL7006` | A step tolerates failure, and nothing reads its result | Check |
| `RCL7007` | `expose` puts a secret into the arguments of a process | Check |
| `RCL7008` | `stdout` is compared without `trim`: use `text` | Check |
| `RCL7009` | A short form is available where the formatter cannot choose it (S6, S7, S9) | Check |
| `RCL7010` | A guard is a constant | Check |
| `RCL7011` | `attempts` above 1 without `delay` | Tree |
| `RCL7012` | `local.` in a group that has `on` | Check |
| `RCL7013` | A name is not in camel case | Tree |
| `RCL7014` | An operation or an argument that its contract marks as deprecated | Check |

The codes and their meanings are data in `spec/diagnostics.yaml`. A tool need not report them.

## 10. The other commands

```text
runcil run [options] scenario.rcl [arguments]     Build into the cache and execute
runcil check [path...]                            Syntax and check; exit 3 on an error
runcil test [path...]                             The template tests of the files
runcil debug                                      The debug adapter
runcil cache dir | trim | clean                   The build cache
runcil version                                    Versions of runcil, the language, the runtime, LLVM
runcil licenses [--target os/arch]                Notices for a built program
```

`spec/tool.md` defines `run`, `check`, `test` and `fmt`, and the command line that a scenario has by its parameters. A built program accepts the same arguments as `runcil run` after the path. `build`, `toolchain`, `cache` and `licenses` belong to this implementation. They are documented in the repository of `runcil`, not in the specification.

### 10.1. `runcil test`

A template test renders a template and compares the result with an expected value. Both are expressions, so generated code must evaluate them.

- `runcil test` checks the given files and writes one test program: one function for each test, which renders, compares with the rule of `==`, and reports.
- It builds the program through the cache and executes it. The program prints the file, the position and the name of every test that failed, and ends with 0 or 1.
- A file whose tests did not change is not built again.

### 10.2. `runcil debug`

A debug session runs a built program. `runcil` is the debug adapter between the editor and that program.

**The program.** It is built from the same plan, with two differences. It is linked with the `debug` variant of the pack, and the generated module also holds the names and types of the variables of every frame. The debug variant has one more module: before every step, the engine calls a hook. When the program is started with `RUNCIL_DEBUG=fd:R,W`, the hook serves a protocol of JSON lines over these two descriptors. A normal program has neither the module nor the tables.

**The protocol** between the adapter and the program:

| The adapter asks | The program answers |
|---|---|
| Set these breakpoints (positions of steps) | Which of them are steps |
| Continue; step over, into or out | `paused`, with the position and the reason, when it next stops; or `ended`, with the status |
| The frames | The logical frames of `language.md`: scenario, invocation, group, iteration, case, handler, hook, each with the step where it is |
| The variables of a frame | Names, types and values in the typed notation of `values.md`. A value that is not public is redacted by the program |
| The values of these variables, for a helper | The values as they are, written to a pipe that the adapter names. They never reach the editor |
| Terminate | The run is canceled, and the hooks run |

The program pauses before a step only, as `spec/tool.md` says for a debugger. Positions come from the tables that every program has for its errors.

**Evaluating an expression.** A person types an expression in the editor, or sets a condition on a breakpoint. No interpreter exists for it, and none is added.

1. The adapter checks the expression with `rcl-check`, in the scope of the paused step. The plan of the session gives it every variable that is visible there, with its type and its level.
2. If the expression is not public, the answer is `[redacted]`, and nothing is evaluated.
3. Otherwise the adapter writes a helper program: one generated function for the expression, and a `main` that reads the values of the variables it uses, calls the function and prints the result in the typed notation.
4. The helper is built with the link mode `objects`, through the build cache. The same expression in the same scope is built once.
5. The adapter asks the program for the values, starts the helper with them on its input, and shows the result.

A condition of a breakpoint is evaluated the same way each time the step is reached. A condition that is not public is still evaluated: the helper gets the values over the pipe, and only "true" or "false" comes back.

The expression is executed by generated code and by the runtime functions, like every expression of the scenario. With the native-object link, a helper costs tens of milliseconds to build (estimate, from the measured link time).

What a debug session cannot do: change a value, and evaluate an expression that calls an operation. The language has neither.

Rejected:

| Option | Reason |
|---|---|
| An expression interpreter in the debug variant of the runtime | A second executor of expressions, for the one use where a person checks what the first one does |
| A machine-level debugger with debug information for `.rcl` lines | It steps through instructions, not through steps of a scenario, and it cannot show the logical frames |
| Compiling every condition into the program before the start | A condition that is added while the program runs would need another way all the same |

### 10.3. Dry runs, history and resumed runs

These are modes of the engine, and the engine is in the program.

- `runcil run --dry-run` passes the option on. The program goes through the scenario in the dry-run mode and prints the report.
- `runcil run --history dir` and `--resume id` are passed on as well. The program writes the record, tests an earlier record before it starts, and continues from it.
- The record names the program by the names and SHA-256 digests of its source files. `rcl-llvm` writes these into the generated module, so the program knows them without the sources.
- `runcil history dir` only reads records. `runcil` does that itself.

A built program that is started without `runcil` has the same three options.

### 10.4. The conformance harness

| Stage | How the harness runs it |
|---|---|
| `syntax`, `check`, `lint` | In the process of the harness: they need the parser, the checker and the linter only |
| `evaluate` | All cases of a file become one program, one scenario function for each case. The harness runs the program once for each case, with the case index and the arguments |
| `run` | The same, with the `test` variant of the pack. The program talks to the harness over the world protocol ([backends.md](backends.md), section 4.1), which stands for the machines |
| `tool` | `runcil run` with the arguments of the case, on a scenario that prints its parameters |

- A case file costs one link. All files together cost about 30 links.
- There is no second way to run a case. What the harness tests is what a user runs.
- The evaluate cases are run a second time with constant folding turned off (section 3.5).
- The runtime repository has no parser and no checker. It tests itself with unit tests and with step tables that a test builds by hand. Its issues are verified against the conformance cases by running this harness with packs that are built from a branch of the runtime.

## 11. What is carried over from godexer, and when

| Feature | Decision | When |
|---|---|---|
| Progress for a person, on standard error | Carried over. Every step shows its description and its status | Milestone 1 |
| The event stream, `--events json` | Carried over, with the event `output` | Milestone 3 |
| Dry runs, `--dry-run`, `--exit-code` | Carried over. They are a mode of the engine, so every program has them | Milestone 5 |
| The history of runs and resumed runs | Carried over, after the MVP. The engine is built so that a mode can be added: the mode object of [runtime.md](runtime.md), section 3 | Milestone 10 |
| The debug adapter | Carried over, after the MVP. It drives a built program through a debug variant of the runtime (section 10.2) | Milestone 11 |
| The YAML form | Not carried over ([spec-review.md](spec-review.md), section 5.3) | |
| The Go API and `compile` to Go | Not carried over. Other languages are phase 2 ([backends.md](backends.md)) | |

## 12. Measurements

All on 2026-12-19. Sizes are in bytes of 1,000 for KB and 1,000,000 for MB.

| # | What | Result |
|---|---|---|
| 1 | The bitcode of a probe runtime (a message, a process, one operation that the scenario does not use), by `--emit=llvm-bc` with fat LTO, for four targets | One file of 3.3 MB each. It holds the parts of std that the runtime uses |
| 2 | `ld64.lld` and `rust-lld` with IR text as input | Refused: "unhandled file type" |
| 3 | Bitcode without a data layout | Refused by `lld`: "input module has no datalayout" |
| 4 | Program for `darwin/arm64`, from `rt.bc` and a scenario of two steps, with `lld` only | 394,592 bytes; 303,600 stripped. It ran |
| 5 | The same through `llvm-link`, `opt`, `llc` and a linker | 396,960 bytes; 303,608 stripped |
| 6 | The same runtime as a static library with a C linker | 303,376 bytes stripped. For a runtime this small, merging bitcode gives no smaller program; its value is that one tool does the build |
| 7 | Program for `darwin/amd64`, built on arm64 with `rust-lld` and a stub `libSystem.tbd` of 98 names | 394,040 bytes. It ran under translation |
| 8 | Program for `linux/amd64`, built on macOS with `rust-lld`, musl and the start files of the Rust release | 411,336 bytes stripped, static. It ran in a container |
| 9 | Program for `linux/arm64`, the same way | 373,576 bytes stripped, static. Not run |
| 10 | The unused operation | In none of the programs |
| 11 | Processor time of one link with optimization | About 3 seconds. The machine was under load, so the elapsed time is not reported |
| 12 | `rust-lld` and the SDK of Xcode 27 | It could not read `libSystem.tbd` of the SDK. `lld` of LLVM 22.1.8 could |
| 13 | Tools in the component `llvm-tools` of Rust 1.96.0 for macOS arm64 | `llvm-as` 4.6 MB, `llvm-link` 5.2 MB, `llc` 125 MB, `opt` 125 MB, and others. The download is 47 MB |
| 14 | `rust-lld` | macOS arm64: 131 MB, 27.7 MB with zstd. Linux x86-64: 11.6 MB, and it loads a `libLLVM.so` of 199.5 MB |
| 15 | The whole LLVM as a shared library | 136 MB for LLVM 22, 169 MB for LLVM 23 |

| 16 | Processor time of a merged link of the probe runtime with `rust-lld`, by optimization level | Level 2: 2.0 to 3.3 seconds. Levels 1 and 0: about 1.05 seconds. The stripped program has 303,616 bytes at every level |
| 17 | A link of the scenario bitcode against the probe runtime as a native static library | 0.01 seconds of processor time, 0.03 seconds elapsed. 303,696 bytes stripped. The unused operation is absent |
| 18 | The link-time cache of `lld`, with a summary added to the bitcode of the runtime by `opt` | No entry was written, and the time did not change. The bitcode that the Rust compiler writes for a merged build is not of the kind that this cache serves |

[runtime.md](runtime.md), section 9, has the measurements of program sizes with regular expressions, threads, an async runtime and SSH.
