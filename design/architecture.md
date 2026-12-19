# The architecture of `runcil`

This document describes the implementation: the command `runcil`, its crates, the way from a source file to a program, and the toolchain that a build needs. It is not normative for the language. The language is defined in `spec/`, without a word about Rust or LLVM.

Related documents: [runtime.md](runtime.md) (the runtime crate), [backends.md](backends.md) (other target languages), [extensions.md](extensions.md), [plan.md](plan.md).

Facts that were measured are marked **Measured**. They come from throwaway prototypes on macOS arm64 with Rust 1.96.0 (LLVM 22.1.2) and in a Linux x86-64 container with Rust 1.96.1. Section 12 lists them in one place. Everything else that is a number is an estimate and says so.

## 1. Decisions

| # | Decision |
|---|---|
| 1 | `runcil run` interprets the checked plan in its own process, with the runtime linked in as an ordinary Rust library. It needs no LLVM |
| 2 | `runcil build` turns the same plan into LLVM IR, merges it with the bitcode of the runtime, and lets `lld` optimize and link the whole program |
| 3 | The engine that performs steps is the same code in both. Only the evaluation of expressions exists twice: once as an evaluator in `runcil`, once as generated IR. Both call the same runtime functions |
| 4 | `runcil` has no LLVM library inside. It writes IR as text. Two programs do the rest: `llvm-as` and `lld` |
| 5 | These two programs come from the Rust distribution that built the runtime, so their LLVM is exactly the LLVM that wrote the bitcode. `runcil` ships them as a "kit" for each host |
| 6 | The runtime ships as a "pack" for each target: bitcode, a few native objects, the C library and the start files. A user needs no Rust, no system linker, no system LLVM and no SDK |
| 7 | A release has two forms: a full archive with the kit and all packs, which works offline, and the bare binary, which fetches a part on its first use and checks it against a digest that is compiled into the binary |
| 8 | Targets of the MVP: `linux/amd64`, `linux/arm64` (static, musl), `darwin/arm64`, `darwin/amd64`. Every host builds for every target |

## 2. The pipeline

```text
source files (.rcl, .rclt, resources)
    |  rcl-syntax      tokens, tree, comments          RCL1xxx
    v
tree ------------------------------> rcl-fmt  (canonical text)
    |  rcl-check       names, types, presence, levels, short forms -> canonical form
    |                  constant folding with rcl-eval   RCL2xxx, RCL4xxx for constants
    v
plan  (target-independent; `--emit=plan` writes it as JSON) ---> rcl-lint (advice)
    |
    +--> rcl-interp    builds the step tables of the engine in memory
    |        |         expressions are closures over rcl-eval
    |        v
    |    rcl-rt engine, linked into runcil            `runcil run`, `test`, `debug`
    |
    +--> rcl-llvm      writes scenario.ll: constants, step tables, one function per expression
             |  llvm-as
             v
         scenario.bc  +  pack of the target (rt.bc, native objects, libc, start files)
             |  lld, with link-time optimization
             v
         one program                                  `runcil build`
```

### 2.1. Crates of `rnclang/runcil`

| Crate | Job | Depends on |
|---|---|---|
| `rcl-diag` | Codes, positions, spans, rendering of diagnostics. The table of codes is generated from `diagnostics.yaml` of the specification | |
| `rcl-syntax` | Lexer, parser, tree, comments, positions | `rcl-diag` |
| `rcl-fmt` | The formatter. Works on the tokens and the tree | `rcl-syntax` |
| `rcl-contract` | Loads contract files and package manifests | `rcl-syntax` (types) |
| `rcl-plan` | The plan: data types, JSON form, a stable dump for tests | `rcl-diag` |
| `rcl-eval` | Evaluates an expression of the plan. Used for constants, for `run`, for `test` and by the debugger | `rcl-plan`, `rcl-rt` |
| `rcl-check` | Names, types, presence, sensitivity, command lines and scripts, short forms. Produces the plan | `rcl-syntax`, `rcl-contract`, `rcl-plan`, `rcl-eval` |
| `rcl-lint` | Advice | `rcl-syntax`, `rcl-check` |
| `rcl-project` | The project root, the manifest, the lock file, size limits, packages | `rcl-check` |
| `rcl-interp` | Loads a plan into the engine | `rcl-plan`, `rcl-eval`, `rcl-rt` |
| `rcl-llvm` | Writes IR for a plan. Runs the kit | `rcl-plan` |
| `rcl-toolchain` | Finds, fetches and verifies kits and packs | |
| `rcl-conformance` | The harness for the cases of `rnclang/rnclang` | all |
| `runcil` | The command | all |
| `xtask` | Builds kits and release archives | |

`rcl-rt` is the runtime. It lives in `rnclang/runtime` ([runtime.md](runtime.md)). `runcil` uses it as a library, pinned to a tag.

Rules for the crates:

- `rcl-plan` names nothing of LLVM and nothing of `rcl-rt`. [backends.md](backends.md) says why.
- `rcl-llvm` does not depend on `rcl-rt`. It learns the functions of the runtime from the file `abi.json` of the pack.
- The specification repository is a git submodule at `rnclang/`, pinned to a tag. It has `spec/`, `std/` and `conformance/` at its root, so its files are `rnclang/spec/diagnostics.yaml`, `rnclang/std/prelude/` and `rnclang/conformance/` in this repository. Contracts, `std/` modules and the table of codes are compiled into `runcil` from there. The runtime repository mounts it at the same place, for the contract files.

### 2.2. The parser, shared

One parser serves the compiler, the formatter, the linter and the debugger.

- Hand-written recursive descent, as in the Go implementation, where this shape needed no bug fix for formatting.
- The lexer keeps comments and blank lines in a side table, by token.
- Every node has a span. Text that comes out of an escape or a block literal keeps the position of its source byte.
- Short forms are parsed into nodes of their own. The checker makes the canonical form. The formatter therefore sees what the author wrote, and the plan sees one form.
- The parser recovers after an error and goes on, so that a file gives all its syntax errors at once. Only the first is normative.

## 3. `runcil run`

Decision: interpret the plan in the process of `runcil`.

`rcl-interp` builds the same step tables that a compiled program holds as constants. Where a compiled program has a pointer to a generated function, the interpreter has a closure that calls `rcl-eval` on a node of the plan. The engine does not know the difference.

Reasons:

- The executor needs nothing but one binary. It starts at once and works offline.
- The checker needs an evaluator anyway, for constant expressions. So does the debugger, for expressions that a person types.
- Stepping through a scenario, breakpoints and the inspection of values are simple in an interpreter.

What it costs: expressions are executed by two pieces of code. The limit on that cost:

- Both call the same runtime functions for every operator and every standard function. The two pieces differ only in how they walk the tree.
- Guards, tries, hooks, handlers, repetition, dry runs and events are in the engine, once.
- The conformance cases of the stages `evaluate` and `run` are run in both ways. For the built way, all cases of a file are compiled into one program, so a file costs one link.

Rejected:

- Compile, then execute, for every run: the executor would need the kit, a changed scenario would wait for a link of several seconds, and a debugger would have to map machine code back.
- A JIT: it needs LLVM as a library inside `runcil`. Section 6 rejects that.

## 4. `runcil build`

```text
runcil build [-o file] [--target os/arch] [--emit kind] [--lang name] scenario.rcl
```

| Option | Meaning |
|---|---|
| `-o file` | The output. Without it, the name of the scenario without `.rcl`, in the working directory |
| `--target os/arch` | The target. Without it, the host |
| `--emit kind` | Stop early and write an intermediate: `plan` (JSON), `llvm-ir` (text), `llvm-bc`. The default is `bin` |
| `--lang name` | Reserved for other target languages. `native` is the default and the only value in phase 1 ([backends.md](backends.md)) |
| `--offline` | Never fetch a kit or a pack |

The steps:

1. Load the project, parse and check. The profile of the target is an input of the check, so a scenario that uses something the target lacks fails here with `RCL2104`.
2. `rcl-llvm` writes `scenario.ll`. It starts with the triple and the data layout of the target, which the pack gives, and with the declarations of the runtime functions, which the pack gives as `abi.ll`.
3. `llvm-as` turns the text into bitcode.
4. `lld` links `scenario.bc`, `rt.bc` and the native parts of the pack, with link-time optimization. Everything that the scenario does not reach is removed.
5. The program is written without debug sections.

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

The runtime has no table that maps a name to an operation in a pack. Such a table would keep everything alive. The table exists only in the build of the runtime that `runcil` links for `run`.

Repetition, `collect` and templates do not become loops in IR. The runtime walks the collection and calls a function of the module for each element. The generated code is therefore straight lines with a few branches, and its text is easy to write and to read.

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
| LLVM inside `runcil`, through `inkwell` or `llvm-sys`, with `lld` as a library | A static LLVM must be built for every host in CI. The binary grows by the size of LLVM: the whole shared library is 136 MB for LLVM 22 (**measured**). Each of these crates supports a fixed list of LLVM versions, so every Rust release that moves LLVM would wait for the crate. `lld` as a library has no maintained Rust binding. And `run`, `check`, `fmt` and `lint` would carry all of it for nothing |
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
- Code that is not Rust, which today is the C and assembly of `ring` for SSH, is compiled by the C cross compiler of the CI and collected in `rt-native.a`. `lld` takes from it only what a program refers to.
- `abi.ll` and `abi.json` are extracted from `rt.bc`.
- For `darwin`, `libSystem.tbd` is written from the list of symbols that a link of the whole runtime imports.

| File of a pack | Linux | macOS |
|---|---|---|
| `rt.bc` | Yes | Yes |
| `rt-native.a`, `libcompiler_builtins.a` | Yes | Yes |
| `crt1.o`, `crti.o`, `crtn.o`, `libc.a`, `libunwind.a` | Yes | |
| `libSystem.tbd` | | Yes |
| `abi.ll`, `abi.json` | Yes | Yes |
| `pack.json`: triple, data layout, the arguments for `lld`, the versions of Rust and LLVM, the number of the interface, digests | Yes | Yes |
| License texts | Yes | Yes |

The arguments for `lld` are data in `pack.json`. A new target is a new pack, and `runcil` does not change.

A second variant of each pack, `test`, also holds the scripted machines of the conformance harness ([backends.md](backends.md), section 4). It is never used for a program that a user builds.

### 7.2. Size of a pack

| Part | Probe runtime | Full runtime |
|---|---|---|
| `rt.bc` | 3.3 MB; 1.1 MB with zstd (**measured**) | 12 to 20 MB; 4 to 6 MB compressed (estimate) |
| `libc.a` (musl) | 6.4 MB (**measured**) | The same; about 1.5 MB compressed (estimate) |
| `libcompiler_builtins.a` | 4.6 MB (**measured**) | The same; about 1 MB compressed (estimate) |
| `libunwind.a`, start files | 0.2 MB (**measured**) | The same |
| `rt-native.a` | None | About 1.5 MB (estimate) |
| A pack as a download | | 7 to 9 MB for Linux, 5 to 7 MB for macOS (estimate) |

The CI of the runtime reports the real numbers with every build and fails above a limit ([runtime.md](runtime.md), section 9).

### 7.3. What `runcil` carries

Decision: the binary `runcil` carries no kit and no pack inside itself. A release has two forms.

| Form | Holds | For | Size |
|---|---|---|---|
| Full archive, `runcil-<version>-<host>.tar.zst` | `bin/runcil`, the kit of the host, the packs of all four targets | The default. Builds offline from the first minute | 65 to 85 MB (estimate) |
| Bare binary | `runcil` | A user who only runs, checks and formats; a container image | 8 to 15 MB (estimate) |

The bare binary fetches a kit or a pack when a build first needs it.

Rejected: to put the archives into the executable. Every user would carry them, and the first build would have to unpack them all the same.

`runcil` looks for a part in this order:

1. The directory that `RUNCIL_TOOLCHAIN` names.
2. `../lib/runcil/` next to the binary. This is the full archive.
3. The cache of the user: `$XDG_CACHE_HOME/runcil/<version>/`, or the place that the system has for caches.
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
| `run`, `check`, `fmt`, `lint`, `test` | The `runcil` binary |
| `build`, with the full archive | The archive. No network |
| `build`, with the bare binary | The network once for each target, or archives installed by hand |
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
runcil run [options] scenario.rcl [arguments]     Run; --dry-run, --inventory, --limit, --events
runcil check [path...]                            Syntax and check; exit 3 on an error
runcil test [path...]                             The template tests of the files
runcil version                                    Versions of runcil, the language, the runtime, LLVM
runcil licenses [--target os/arch]                Notices for a built program
```

`spec/tool.md` defines `run`, `check`, `test` and `fmt`, and the command line that a scenario has by its parameters. A built program accepts the same arguments as `runcil run` after the path. `build`, `toolchain` and `licenses` belong to this implementation. They are documented in the repository of `runcil`, not in the specification.

## 11. What is carried over from godexer, and when

| Feature | Decision | When |
|---|---|---|
| Progress for a person, on standard error | Carried over. Every step shows its description and its status | Milestone 1 |
| The event stream, `--events json` | Carried over, with the event `output` | Milestone 3 |
| Dry runs, `--dry-run`, `--exit-code` | Carried over. A built program has them too | Milestone 5 |
| The history of runs and resumed runs | Carried over, after the MVP. The engine is built so that a mode can be added: the mode object of [runtime.md](runtime.md), section 3 | Milestone 10 |
| The debug adapter | Carried over, after the MVP, on the interpreter. A built program is not debugged; its errors name positions in `.rcl` files | Milestone 11 |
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

[runtime.md](runtime.md), section 9, has the measurements of program sizes with regular expressions, threads, an async runtime and SSH.
