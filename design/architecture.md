# The architecture of `runcil`

This document describes the implementation: the command `runcil`, its crates, the way from a source file to a program, and the toolchain that a build needs. It is not normative for the language. The language is defined in `spec/`, without a word about Rust or LLVM.

Related documents: [runtime.md](runtime.md) (the runtime crate), [backends.md](backends.md) (other target languages), [extensions.md](extensions.md), [plan.md](plan.md).

Facts that were measured are marked **Measured**. They come from throwaway prototypes on macOS arm64 with Rust 1.96.0 (LLVM 22.1.2) and in a Linux x86-64 container with Rust 1.96.1. Section 12 lists them in one place. The runtime repository now pins Rust 1.100.1 (LLVM 23.1.5); rows 19 to 29 of section 12 were measured with that release and repeat what the design depends on. Everything else that is a number is an estimate and says so.

## 1. Decisions

| # | Decision |
|---|---|
| 1 | `runcil run` works like `go run`. It builds the program with the function that `runcil build` uses, keeps it in a build cache, and replaces itself with it. `runcil` has no interpreter of the plan. This is the owner's decision |
| 2 | `runcil build` turns the plan into LLVM IR, merges it with the bitcode of the runtime, and lets `lld` optimize and link the whole program. `runcil run` links the same IR against the same runtime as native objects, which takes hundredths of a second. Each command has the other mode as an option. This is the owner's decision |
| 3 | One piece of code executes a scenario: the generated module with the runtime, in a built program. The checker folds constant expressions with the value library of the runtime and writes the result into the plan, so no expression is evaluated by two pieces of code |
| 4 | `runcil` has no LLVM library inside. It writes IR as text. Two programs do the rest: `llvm-as` and `lld` |
| 5 | These two programs come from the Rust distribution that built the runtime, so their LLVM is exactly the LLVM that wrote the bitcode. `runcil` ships them as a "kit" for each host |
| 6 | The runtime ships as a "pack" for each target: bitcode, a few native objects, the C library and the start files. A user needs no Rust, no system linker, no system LLVM and no SDK |
| 7 | `run` needs the kit and the pack of the host. The full archive, which holds them, is the normal way to install. The bare binary still checks, formats and lints alone, and fetches the rest on its first `run` or `build` |
| 8 | Targets of the MVP: `linux/amd64`, `linux/arm64` (static, musl), `darwin/arm64`, `darwin/amd64`. Every host builds for every target |
| 9 | The build cache is addressed by content: the digest of the generated IR, of the pack and of the kit, and the link mode. Runs at the same time share it through a lock and a rename |
| 10 | A run that failed is run again: operations describe a state, so what is done is skipped. There is no resumed run, by the owner's decision, and no debugger (section 10.2). Every run writes a record of what it did to a default place |
| 11 | No repository has a git submodule or a copy of the specification in git. A lock file pins a commit of the specification, and a tool downloads the pinned files and verifies each of them. This is the owner's decision |
| 12 | `rcl-llvm` holds no signature, no table layout and no name of an operation. It reads all three from the pack |
| 13 | A compiled program must omit every runtime component that it provably cannot use (section 4.4) |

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
scenario.bc  +  pack of the target (rt.bc and rt.a, native parts, libc, start files)
    |  lld: against rt.a for `run`, merged with rt.bc for `build`
    v
one program  ------>  the build cache
    |                      |
    `runcil build -o`      `runcil run`, `test`: execute it
```

There is one way from a plan to behavior. Every command that executes a scenario executes a built program.

### 2.1. Crates of `rnclang/runcil`

| Crate | Job | Depends on |
|---|---|---|
| `rcl-diag` | Codes, positions, spans, rendering of diagnostics. The table of codes is generated from `diagnostics.yaml` of the specification | |
| `rcl-syntax` | Lexer, parser, tree, comments, positions | `rcl-diag` |
| `rcl-fmt` | The formatter. Works on the tokens and the tree | `rcl-syntax` |
| `rcl-contract` | Loads contract files and package manifests | `rcl-syntax` (types) |
| `rcl-plan` | The plan: data types with their documentation, a JSON form, a stable dump for tests. It is the definition of the plan in phase 1 ([backends.md](backends.md), section 3.4) | `rcl-diag` |
| `rcl-fold` | Folds constant expressions for the checker: literals, operators, standard functions, lists and records of constants | `rcl-plan`, `rcl-value` |
| `rcl-check` | Names, types, presence, sensitivity, command lines and scripts, short forms. Produces the plan | `rcl-syntax`, `rcl-contract`, `rcl-plan`, `rcl-fold` |
| `rcl-lint` | Advice | `rcl-syntax`, `rcl-check` |
| `rcl-project` | The project root, the manifest, the lock file, size limits, packages | `rcl-check` |
| `rcl-llvm` | Writes IR for a plan. Runs the kit. One function goes from a plan and a target to a program | `rcl-plan` |
| `rcl-cache` | The build cache | |
| `rcl-toolchain` | Finds, fetches and verifies kits and packs | |
| `rcl-conformance` | The harness for the cases of `rnclang/rnclang` | all |
| `runcil` | The command | all |
| `xtask` | Builds kits and release archives | |

The runtime lives in `rnclang/runtime` ([runtime.md](runtime.md)). `runcil` does not load it. It takes two crates of that repository as git dependencies. `rcl-value` holds the values, the operators and the standard functions, without the engine, the machines, the operations, the sessions and the events; section 3.5 says why `runcil` links it. `rcl-spec` is a build tool: it fetches the pinned data of the specification (section 2.3).

Rules for the crates:

- `rcl-plan` names nothing of LLVM and nothing of the runtime. [backends.md](backends.md) says why.
- No crate of the workspace depends on `rcl-rt`. `rcl-llvm` learns the functions of the runtime from the file `abi.json` of the pack.
- `rcl-value` is pinned to the same tag of the runtime as the packs. `xtask` refuses a release in which they differ.
- The files of the specification are in the directory `rnclang/`, which is downloaded and not in git (section 2.3). The specification has `spec/`, `std/` and `conformance/` at its root, so its files are `rnclang/spec/diagnostics.yaml`, `rnclang/std/prelude/` and `rnclang/conformance/` in this repository. Contracts, profiles, `std/` modules and the table of codes are compiled into `runcil` from there. The runtime repository has the same directory, for the contract files.
- YAML is read with the crate `saphyr-parser`, as in the runtime, so that one text means the same in both.
- `runcil` downloads its own parts, which are kits, packs and later packages, with the crate `ureq` on `rustls`. It reads the proxy variables of the environment.

### 2.2. The parser, shared

One parser serves the compiler, the formatter and the linter.

- Hand-written recursive descent, as in the Go implementation, where this shape needed no bug fix for formatting.
- The lexer keeps comments and blank lines in a side table, by token.
- Every node has a span. Text that comes out of an escape or a block literal keeps the position of its source byte.
- Short forms are parsed into nodes of their own. The checker makes the canonical form. The formatter therefore sees what the author wrote, and the plan sees one form.
- The parser recovers after an error and goes on, so that a file gives all its syntax errors at once. Only the first is normative.

### 2.3. The data of the specification

Decision, by the owner: no repository has a git submodule, and no repository keeps a copy of the specification in git. `rnclang/runtime` and `rnclang/runcil` each pin a commit of `rnclang/rnclang` in a lock file. A tool downloads the pinned files into a directory that git ignores.

| Part | Decision |
|---|---|
| The lock file | `spec.lock`, at the root of the repository. It is the only part in git |
| The files | The directory `rnclang/` at the root of the repository, with every file at its path in the specification repository. `.gitignore` names it |
| What is taken | `spec/`, `std/`, `conformance/` and `examples/`. Not `design/`: a design document is read in the specification repository, at its newest commit |
| The source | One archive of the pinned commit: `<repository>/archive/<commit>.tar.gz` |
| The check | The SHA-256 of every file, against `spec.lock`. The digest of the archive is not pinned: a forge does not promise the same bytes for an archive that it generates, and a build reads the files |
| The tool | The library crate `rcl-spec`, in `rnclang/runtime`. `rnclang/runcil` uses it as a git dependency. The command `cargo xtask spec` of each repository calls it |
| The cache | Archives, by commit, in the directory that `RUNCIL_SPEC_CACHE` names, or `$XDG_CACHE_HOME/rnclang/spec/`, or `~/.cache/rnclang/spec/`. Clones, worktrees and both repositories share it |

`spec.lock` is text with one entry on each line, so that a pull request shows which files of the specification changed:

```text
# The pinned data of the specification. Written by `cargo xtask spec update`.
repository https://github.com/rnclang/rnclang
commit 088e930a45ba2cd81c56b01cab358940509dabd5
take spec std conformance examples
file 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08 conformance/README.md
file 2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae spec/diagnostics.yaml
```

The `file` lines are sorted by path. A path has no space and no `..`.

**Getting the files.** The function `rcl_spec::ensure` does this, and no other code does:

1. If `RUNCIL_SPEC_DIR` is set, use that directory as it is. This is for work on the specification and on an implementation side by side. Nothing is verified, a warning says so, and `xtask` refuses to build a release.
2. Hash the files of `rnclang/`. If every file of the lock is there with its digest, and no other file is (`.pin` aside), the work is done. No network is used.
3. Otherwise take the archive of the commit from the cache. If the cache does not have it, download it with `curl` into the cache.
4. Unpack it with `tar` into `rnclang.new/` next to `rnclang/`, keep the files that the lock lists, and verify each. Write `.pin` into it. A file that is missing or differs is an error that names it, and the archive is removed from the cache.
5. Rename `rnclang/`, if it exists, to `rnclang.old/`, rename `rnclang.new/` to `rnclang/`, and remove `rnclang.old/`. One rename cannot replace a directory that has files.

- Steps 2 to 5 hold an exclusive lock on the file `rnclang.lock` next to `rnclang/` (`std::fs::File::lock`). A second process waits, then finds the directory complete in step 2.
- A process that dies can leave `rnclang.new/`, `rnclang.old/` or both. The next call cleans up under the lock, at the start of step 2. If `rnclang/` is missing and `rnclang.old/` exists, the process died between the two renames, and the call renames `rnclang.old/` back. Then it removes `rnclang.new/` and `rnclang.old/`, whichever exist. A first extraction that was interrupted has left only `rnclang.new/`: it is removed, and steps 2 to 5 fetch the files again.
- `.gitignore` lists `/rnclang/`, `/rnclang.new/`, `/rnclang.old/` and `/rnclang.lock`.
- With `RUNCIL_OFFLINE=1` or `CARGO_NET_OFFLINE=true`, step 3 does not download. It fails and names the commit, the address and `RUNCIL_SPEC_DIR`. A machine without a network therefore builds if `rnclang/` is complete or the cache has the archive.
- `curl` and `tar` are on every developer machine and CI runner. A user of `runcil` never needs them: a released `runcil` has the data inside.

**How code finds the files.**

| Who | How |
|---|---|
| A build script | `rcl_spec::for_build()`. It finds the root of the repository from `CARGO_MANIFEST_DIR`, calls `ensure`, tells cargo to run the script again when `spec.lock` or `rnclang/.pin` changes, when a file below `rnclang/` changes, so that the next build restores it, or, with `RUNCIL_SPEC_DIR`, when the variable or any file below its directory changes, and returns the directory. So `cargo build` in a new clone downloads the files by itself |
| A test, the conformance harness | `rcl_spec::dir()`, the same at run time |
| A person, an editor, an agent | The directory `rnclang/` in the working tree, after the first build or after `cargo xtask spec` |
| CI | `cargo xtask spec` as a step of its own, before the build, so that a failed download is a clear failure. The checkout has no submodules |

`rnclang/.pin` holds the commit of the files. It is written last, and nothing trusts it.

**Changing the pin.** `cargo xtask spec update <commit, tag or branch>` resolves the name to a commit (with `git ls-remote`, unless it is a full commit id), downloads the archive, writes `spec.lock` and fills `rnclang/`. It prints the old and the new commit, the address that compares the two, and the files that were added, changed and removed. The pull request holds `spec.lock` and the code that the new files need, and nothing else.

`cargo xtask spec check` runs in CI. It builds the lock again from the archive of the pinned commit and fails if it differs from the file in git. A lock that was edited by hand, or that leaves a file out, does not pass.

**What a release holds.** `runcil` is compiled with the contracts, the profiles, the `std/` modules and the table of codes of `rnclang/`. `runcil version` prints the commit of `spec.lock`. A pack records the commit of the `spec.lock` of the runtime and the digest of every contract file that the runtime was built from. `xtask` refuses to make a release of `runcil` if a contract file of its own pin differs from that of a pack.

Rejected:

| Option | Reason |
|---|---|
| A git submodule | The owner's decision. A clone needs an extra step, and every CI checkout an option |
| A copy of the files in git | The owner's decision. Every change of the pin would repeat the change of the specification in a second repository |
| One request for each file | About 150 requests for one build, the limits of the forge, and no single state |
| A pinned digest of the archive | The bytes of a generated archive are not promised. A line for each file also shows in review what changed |
| A package file of cargo in the specification repository, fetched by cargo | The specification would hold a build file of one implementation. Nothing outside `design/` names one |
| An HTTP client as a build dependency | About 35 more crates in every build. This is a tool for developers, and their machines have `curl` |
| The same code in the `xtask` of each repository | Two readers of one lock format drift |

## 3. `runcil run`

Decision, by the owner: `runcil run` works like `go run`. It builds the program with the function that `runcil build` uses, and then executes it. `runcil` has no interpreter of the plan.

The first version of this design interpreted the plan in the process of `runcil`. Expressions then had two executors, an evaluator in `runcil` and generated code, and a scenario that passed `run` could behave differently as a built program. The owner chose one executor over a start without a link.

### 3.1. What happens

1. Load the project, parse and check, with the profile of the host target for the program and the profile of each session for its steps ([profiles/README.md](../spec/profiles/README.md)). An error ends here, with the exit status 3. This happens on every run and takes milliseconds.
2. Write the IR of the scenario for the host target, in memory, and compute the cache key (section 3.2).
3. If the cache holds the program for the key, go to step 5.
4. Build: `llvm-as`, then `lld`, with the function that `runcil build` calls, in the link mode `objects` (section 4.3). Put the program into the cache.
5. Obtain the secrets that a command of the manifest gives, and replace the process of `runcil` with the program (section 3.3).

`run` and `build` differ in one thing, the default of the link mode. `build` uses the same cache: after a `run`, `runcil build --link objects -o file` copies the program and links nothing, and the two are the same bytes. `runcil build -o file` links the merged program, which is another entry of the cache.

`runcil test` follows the same steps with another program (section 10.1).

### 3.2. The build cache

**The key** is the SHA-256 digest of these, in this order:

| Part | Covers |
|---|---|
| The text `runcil cache 1` | The layout of the cache |
| The SHA-256 of `scenario.ll` | The plan, the generator, the target (the IR holds the triple), every literal and position, the bytes of the resources, and the SHA-256 of each file of the project that the program is built from |
| The digest of the pack | The runtime, the C library, the start files, the arguments for the linker, the interface. It is the SHA-256 of the pack archive. For a pack from `RUNCIL_TOOLCHAIN` it is the SHA-256 of its `pack.json`, which holds the digest of every file |
| The digest of the kit | `llvm-as` and `lld`. The SHA-256 of the kit archive, or of `kit.json` for a kit from `RUNCIL_TOOLCHAIN` |
| The link mode and the variant of the pack | `merged` or `objects` (section 4.3); normal or `test`. `run` and `build` have different default modes, so one scenario has an entry for each |

The digest of the IR is used in the place of a digest of the plan, because it also changes when the generator changes. Writing the IR costs milliseconds. An option that does not change the program, such as `-o`, is not part of the key.

The record of a run names the source files with their digests ([tool.md](../spec/tool.md), section "The lines"), so the program holds them. Every edit of a source, also one inside a comment, therefore gives another key and one more build, which takes about a tenth of a second in the mode `objects`. With a key without the digests, a cached program would record the digest of a text that the file no longer has.

**The place** is `build/` in the cache directory of `runcil`: the directory that `RUNCIL_CACHE` names, or `$XDG_CACHE_HOME/runcil`, or the place that the system has for caches. The directory and everything in it can be read by its owner only. `runcil` refuses a cache directory that another user can write.

```text
build/
    ab/abcdef…/program     The program. Read and execute, for the owner
    ab/abcdef…/used        The size of the program. The time of this file is the time of the last use
    work/<random>/         One build: scenario.ll, scenario.bc, the program before it is published
    lock/abcdef…           One lock file for each key that is being built
    trimmed                An empty file. Its time is the time of the last trim
```

**Runs at the same time.**

- A build happens under an exclusive lock on the lock file of its key. A second process that needs the same key waits, then finds the program and builds nothing.
- A finished build is published by renaming its directory from `work/` to its place. A reader therefore never sees half a program. If the place is taken, the builder removes its own copy and uses the one that is there: the bytes are equal.
- A process holds a shared lock on `used` while it starts or copies the program, and an entry is removed under the exclusive lock. macOS kills a program, or never starts it, if its file goes away while it starts.
- The program is on the disk before the rename. A program with another size than the one in `used` is built again.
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
| Options of the tool that a program also has: `--dry-run`, `--exit-code`, `--events`, `--verbose`, `--args-file`, `--secret-env`, `--secret-file`, `--inventory`, `--limit`, `--forks`, `--max-failures`, `--run-handlers`, `--history`, `--no-history` | `runcil` puts them before the arguments of the scenario |
| Options that only `runcil` has: `--project-root`, the size limits, `--no-cache`, `--offline`, `--link` | `runcil` uses them and does not pass them on |
| The name in the help text | The first element of the arguments is `runcil run <path>`. The program prints it in its usage line |
| Standard input, output and error, the terminal, the working directory, the environment | Inherited. The process is the same |
| Signals | The program has the process id that `runcil` had. `SIGINT`, `SIGTERM` and `SIGHUP` reach it and cancel the run by the rules of `spec/tool.md` |
| The exit status | That of the program |
| The event stream and the progress | The program writes them itself |
| Secrets from `runcil.yaml` | A built program reads no manifest. `runcil` turns each source into an option of the program: `env` into `--secret-env`, `file` into `--secret-file`, and `command` into `--secret-fd name=N`, after it ran the command and wrote the output into a pipe that the program inherits. A value from a command can have at most 16 KiB. For a program that was built before, `runcil run` does the same: the names of the secrets come from `--describe` |

The arguments come before the secrets ([secrets.md](../spec/secrets.md), section 8), and only the program knows how to bind them. So if a `command` gives a secret, `runcil` first starts the program as a child with the option `--runcil:check` and the same arguments. With this option the program binds its arguments, checks the selection of the tags, reports the errors and ends. It obtains no secret, opens no session, performs no step and writes no record. `runcil` runs the commands only after the status 0. With `--help`, `--version` and `--list-tags` it runs neither the check nor a command. The option is internal: it is in no help text, and its name cannot come from a parameter. A program without it reports an unknown option and runs nothing. A pipe can be read only once, so `runcil` leaves the check out if the argument file or the inventory is not a regular file.

A playbook of Ansible names its hosts itself, and its inventory can be one of Ansible (`spec/inventory.md`, section 8). `runcil` then reads and converts the inventory, and gives it to the program with the internal option `--runcil:inventory=N` in the place of `--inventory`. `N` is the descriptor of a file without a name in the file system, so that the check and the run can both read it. It holds one JSON object: `path`, the path that a person gave; `text`, an inventory file of `spec/inventory.md`; `places`, the ranges of lines of `text` with the file and the line that they come from; and `hosts`, the names that the play selects. The program reports the errors of a host at these places. The layout belongs to the pack like that of the module, so both sides change together.

What `runcil` itself prints before the start:

- The diagnostics of the check.
- If a build is needed and takes more than half a second, one line on standard error, on a terminal only: `Building <path>`. It is removed when the build ends. With `--events json` nothing is printed.
- An error of the build. This is a bug of `runcil` or a broken toolchain, never an error of the scenario, and it says so.

The temporary files of a build are in its work directory. The program stays in the cache until a trim removes it.

### 3.4. What `run` needs, and how long a build takes

`run` needs the kit of the host and the pack of the host target. Section 7.3 says where they come from.

Decision, by the owner: `run` links the scenario against the runtime as native objects, and `build` merges the bitcode (section 4.3). A changed scenario then starts after a link of a few hundredths of a second, and the program that is shipped is optimized as a whole.

| Step | Time |
|---|---|
| Parse, check, write the IR, hash | Milliseconds (estimate) |
| A link against the probe runtime as native objects, the mode `objects` | 0.01 to 0.02 seconds (**measured**) |
| A link that merges the bitcode of the probe runtime, the mode `merged`, at optimization level 1 | About 1.0 second (**measured**) |
| The same at level 2 | 1.5 to 3.3 seconds (**measured**). The program is not smaller |
| Both modes with a probe runtime that also holds a TLS client, for a scenario that uses it | 0.02 seconds for `objects`, 2.2 seconds for `merged` (**measured**) |
| A merged link of the full runtime | 5 to 15 seconds (estimate) |

- The arguments for the linker ask for optimization level 1 in both modes. Level 2 takes longer and gains nothing.
- The link-time cache of `lld` did not help. **Measured**: with a summary added to the bitcode, the cache directory stayed empty and the time did not change.
- Milestone 3 measures both modes with the full runtime and writes the numbers down.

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
| `--link mode` | `merged`, the default of `build`, or `objects`: section 4.3 |
| `--lang name` | Reserved for other target languages. `native` is the default and the only value in phase 1 ([backends.md](backends.md)) |
| `--offline` | Never fetch a kit or a pack |
| `--no-cache` | Do not use the build cache |

The steps:

1. Load the project, parse, select the source for the target and check. Selection removes what `@build` and `@unit.build` exclude before names are resolved ([language.md](../spec/language.md), chapter 40), so neither the plan nor the program holds a condition. The profile of the target is an input of the check, so a scenario that uses something the target lacks fails here with `RCL2104`. The target is the system of the program only: a session has a profile of its own, `linux` for `ssh` unless the session names another, and its steps are checked with that one ([sessions.md](../spec/sessions.md), section 1.3).
2. `rcl-llvm` writes `scenario.ll`. It starts with the triple and the data layout of the target, which the pack gives, and with the declarations of the runtime functions, which the pack gives as `abi.ll`.
3. `llvm-as` turns the text into bitcode.
4. `lld` links `scenario.bc`, the runtime and the native parts of the pack. In the mode `merged` the runtime is `rt.bc`, and the link optimizes the two as one module. In the mode `objects` it is `rt.a`. Everything that the scenario does not reach is removed in both.
5. The program is written without debug sections, into the build cache (section 3.2), and copied to the place that `-o` names.

Steps 2 to 5 are one function of `rcl-llvm`. `run`, `test` and the conformance harness call the same function.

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
| Each expression: a guard, an argument, a title, a policy, an output, a default, a value | One function. It calls runtime functions and branches for `and`, `or`, `??` and `if … else` |
| Each step | A row of a table: the operation, its position, and pointers to the functions of its expressions |
| Each sequence: the steps of a scenario, a group, a case, a hook, a handler, a module | A table of steps |
| The command line of the scenario | A table of parameters and secrets |
| `main` | Calls `rcl_run` with the root table |

A step refers to its operation by a symbol such as `@rcl_op_exec` or `@rcl_op_file`. A call of a standard function names `@rcl_fn_trim`. A session names `@rcl_session_ssh`. This lets the linker remove operations, functions and session types that nothing references. **Measured** in the probe, the unused operation was absent from every linked program.

The runtime has no table that maps a name to an operation. Such a table would keep everything alive, and nothing needs one: `runcil` does not load the runtime.

Repetition, `collect` and templates do not become loops in IR. The runtime walks the collection and calls a function of the module for each element. The generated code is therefore straight lines with a few branches, and its text is easy to write and to read.

### 4.3. Link modes

Decision, by the owner: the default depends on the command.

| Mode | Inputs of `lld` | Default of |
|---|---|---|
| `objects` | `scenario.bc` and `rt.a`: the runtime as native objects, compiled when the pack was built, with one section for each function and each data item | `run`, `test`, the conformance harness |
| `merged` | `scenario.bc` and `rt.bc`: the bitcode of the scenario and of the runtime become one module, with link-time optimization over both | `build` |

- Every one of these commands has the option `--link merged|objects`. The variable `RUNCIL_LINK` sets the mode of every command that is not given the option.
- Both modes read the same pack. `rt.bc` and `rt.a` come from one compilation of the same source.
- **Measured** in the early probe, before `--otlp`, a stripped program without a network step took 285,168 bytes merged and 285,248 with objects. One with a network step took 967,728 and 967,792 bytes. The first had no symbol of the TLS library in either mode. Section 4.4 explains why a program built today can need TLS even without a network step.
- The mode is part of the key of the build cache.

What differs: in `merged`, the optimizer sees the scenario and the runtime together and can inline across the boundary. The code of the runtime is the same in both. A program must behave the same in both modes, and tests hold this:

| Test | Mode |
|---|---|
| The cases of `evaluate` and `run`, on every pull request | `objects` |
| The same cases every night and before a release, and a sample of 40 run cases on every pull request | `merged` |
| The end-to-end test: one scenario built in both modes, with equal events and equal output | Both |

Rejected: one mode for all commands. `merged` everywhere makes every changed scenario wait for seconds. `objects` everywhere gives up the optimization over the whole program for the form that is shipped.

### 4.4. What belongs in a compiled program

**A compiled Runcil program must omit every runtime component that it provably cannot use.** This applies to code and data in every subsystem, including the engine, machine operations, session management, input readers, reporting and their dependencies. A pack can supply all of them. The rule applies to the artifact that reaches the user.

Start with each entry point the artifact exposes and every way the caller may use it. Follow the generated plan, including imported operations, defaults, hooks, handlers and branches that an input can select. Keep a shared dependency as long as any of those paths needs it. In a bundle, decide for each entry and keep the union for the link. A library has its own entry points and options. A feature that one test run skips can still be required.

For example, a program with one `message` needs no SSH transport. It does need the HTTPS client while `--otlp` can turn on export at launch. A program with no tags can omit the pass that selects steps by tag, even though its command line can list an empty set of tags.

Make the dependencies visible to the linker in both modes. A branch in common code that tests a flag at run time can keep both implementations alive. Prefer references from the generated tables to optional code. Preserve the same semantics in both modes, including diagnostics, dry runs and cancellation.

For each optional component, test two small programs built with the same pack and target.

1. Exercise the component in one program. Verify that the check can see its code or data in that link.
2. Show that the other program can do its job without it. Check that the component is absent from that link. Check shared dependencies separately.
3. Repeat in `merged` and `objects`. Inspect the generated references and the linked result. If stripping removes the evidence, inspect a link map or an equivalent link that retains symbols. Record the stripped sizes separately.

A passing size check cannot establish absence. [The runtime design](runtime.md), section 10, records which parts of the engine still need this work.

## 5. The interface between generated code and the runtime

This is the binary interface of the LLVM target. It belongs to the implementation. The language-neutral description of what a runtime provides is another document ([backends.md](backends.md)).

### 5.1. Rules

- Every function has C linkage and a name that starts with `rcl_`.
- A parameter is a pointer, a 32-bit integer, a 64-bit integer or a double. No structure is passed by value. The signatures are therefore the same on every target.
- The interface has a number. The runtime defines the symbol `rcl_abi_N`, and every generated module refers to it. A module for another number does not link.
- The layout has a symbol too, because an added field or operation keeps the number. The pack defines `rcl_layout_<digest>`, with the SHA-256 of `abi.json`, and `abi.ll` refers to it. A module that was made for a pack with other functions, tables or operations does not link, in either link mode. Without this check such a program can start and read wrong offsets.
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
| 6 | `datetime` | Seconds since 1970; the nanoseconds stand in bits 32 to 63 of the tag word |
| 7 | `string` | A pointer |
| 8 | `bytes` | A pointer |
| 9 | List | A pointer |
| 10 | Map | A pointer |
| 11 | Record, also a result | A pointer |
| 12 | Stream | A pointer |
| 13 | Unknown, in a dry run | |

- A value behind a pointer is immutable and counted. Copying a value is `rcl_v_copy`, dropping it is `rcl_v_drop`. Values can be shared between threads.
- **Strings** are UTF-8 with a length. A literal of the scenario is a constant of the module; `rcl_v_str` makes a value that points to it and copies nothing.
- **Lists** are arrays of values.
- **Maps** are arrays of key and value, sorted by key. This is the order of the language, and maps of scenarios are small.
- **Records** hold their fields by index, in the order of their type, with the tag Missing for a field that is absent. A record points to a description of its type, which is a constant of the module: the field names, for JSON and for events. The checker turns every field name into an index. The result of an operation is such a record, and all results of one operation have one layout (section 5.7).
- Sensitivity is not in a value. It is a fact of the source. A step table says which of its arguments and result fields are redacted.

### 5.3. Functions of expressions

```text
i32 thunk(ptr ctx, ptr frame, ptr out)
```

- `frame` holds the variables that are visible: parameters, values, results, the names of `each`. The runtime owns frames. The generator gives every variable a depth and a slot, and `rcl_frame_get(frame, depth, slot)` returns a pointer to it. The depth counts outward from the frame that the function received: 0 is that frame, 1 is the frame around it. The frame of a module invocation has no frame around it. Section 5.8 says which frames there are.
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

### 5.6. Tables, and what `abi.json` holds

The first tables were written for slice 1, in `docs/abi.md` of the runtime: `rcl_position`, `rcl_arg`, `rcl_step` with 9 words, `rcl_param` with 13 words, and `rcl_program`. A review of them for the generator gave these rules.

| Rule | Reason |
|---|---|
| `abi.json` describes every table: its name, and the names of its fields in their order, each marked as required or optional. A field is optional when all bits zero is a valid value for it, meaning none or absent; `table!` marks it so. It gives the numbers of the step kinds. `rcl-llvm` builds a table by the names of its fields. A field that it does not know is an error of the build | A call with wrong types fails in `llvm-as`. A table is an array of words, and nothing checks it. Without this rule a changed layout is a crash in a program |
| `abi.json` lists every operation: its symbol, its name as a plan has it (`core/exec`), its argument names, and the fields of its result in their order. `abi.ll` declares the data symbols, such as `rcl_op_exec`, with the types that they have in the bitcode | The generator names arguments by contract and reads result fields by index. Both now come from the pack, so they cannot disagree with the runtime |
| `rcl-llvm` compares the operations, arguments and result fields of the plan with those of `abi.json`. A name that the pack does not know is an error of the build | `runcil` and the runtime pin the specification separately (section 2.3). A difference must stop a build, not a program when it starts |
| An operation is a data symbol. Generated code takes its address and never reads it | What the symbol holds is the business of the runtime |
| An argument of a step is named by its contract name, not by an index | An index would bind the generator to the order of one runtime |
| A table holds no text that the runtime has to parse as source. The type of a parameter is a pointer to a type description: its kind and the descriptions of its parts. The text of the type is a second field, for the help text only. From milestone 2 | A type can be a name that the scenario declares, such as a record. The runtime has no declarations, and a parser of types in it would be a second reader of the language |
| The optional parts of a step are a list of properties, each with a key, a position, and a function, a sequence, both, or a session: guard, title, output, the policies, `each`, the steps of a group, the hooks, the cases of a `match` step, `notify`, and the sessions of `on`, of a head and of `using` (section 5.8). `abi.json` gives the keys. From milestone 3 | A row with one word for every optional part grows with every milestone, and most steps have one or two parts |
| The runtime can turn the tables into structures of its own when the program starts. It does this once for each sequence, by its address, and it evaluates nothing while it does | A module that is invoked in ten places is one table |
| The first element of the arguments reaches the usage line as it is | Section 3.3: `runcil run` passes `runcil run <path>` there |

- A change of a layout changes the number of the interface. Until the first release the number stays 1, because `runcil` and the packs are pinned to each other.
- None of this reaches the plan or the specification, so it does not bind another backend ([backends.md](backends.md), constraint B4). Two rules are the form that constraint B5 takes here: operations and arguments are named by contract, and a type is structure, not text.

### 5.7. Maps, command lines and results

The first generator for slice 1 found three things that interface 1 could not express. These are the answers. Each is an added function or a change of data in `abi.json`, so the number of the interface stays 1.

| Need | Decision |
|---|---|
| A map from a block of fields, such as `env` of `exec` | `i32 rcl_map_new(ptr ctx, ptr positions, ptr entries, i64 count, ptr out)`. `entries` points to `count` pairs of values: a string key and its value. `positions` points to `count` position indexes of 32 bits, one for each key. Bare names become literal keys; interpolated strings can compute keys ([spec-review.md](spec-review.md), section 5.2), so two keys can become equal at run time. The function then fails with `RCL4007` at the later key. Statically equal keys are `RCL2204` before the run |
| A command line in which a `list[string]` spreads into words | `void rcl_list_concat(ptr lists, i64 count, ptr out)` writes one list with the elements of `count` lists, in their order. The generator makes a list of each run of plain words with `rcl_list_new`, and joins these lists and the spread values. A command line without such a value needs `rcl_list_new` alone |
| A field of a result that is a value and not a variable | Every result of one operation has one layout, whether its step has an output or not: the common fields, then `output`, then the fields of the contract. Without an output, `output` is Missing. `abi.json` gives one list for an operation, `result`, and the generator reads a field of any result value by its index in that list |
| The name of an operation | `abi.json` gives it as a plan has it: the contract and the operation, such as `core/exec`. Two contracts can each have an operation with the same short name |

- The split of the work on a command line: the checker cuts it into words, the runtime does the spreading, and the generator only calls. Only the runtime knows the length of a list.
- Why one layout. With `output: result`, a step gives its own result as its output. The type of that value is the result without `output`, but the runtime made the record for a step that has one. With two layouts, the index of `stdout` in such a value depends on where the value came from, and no type says that.
- `exec` accepts `env` from milestone 1 on. A run case of slice 1 binds it.

Rejected:

| Option | Reason |
|---|---|
| A function that finds a field by its name at run time | A comparison of text for every read, and names in every program. The checker already turns names into indexes |
| Two lists in `abi.json`, with and without `output` | The first form. It is right for a variable and wrong for a value |
| One more result type in the plan | With `output: result`, the type of the output would name itself |
| Spreading in generated code | A loop in IR for the one place that needs it. Loops over collections are in the runtime (section 4.2) |
| A map constructor with keys as text constants | A key is an expression, so it is a value |
| A map constructor that cannot fail, with a winner among equal keys | An entry would be lost without a word |

### 5.8. Sequences inside a step

A group, a hook, a case of a `match` step, a handler and a module hold sequences of steps. [runtime.md](runtime.md), section 13, is the design: the declarations of the tables, what the generator writes for each construct, and the options that were rejected. Its sections 13.14 to 13.24 add sessions and the target. For the interface it decides this:

| Part | Decision |
|---|---|
| A sequence | A table, `rcl_seq`: the slots of its frame, its steps, its handlers and its output |
| Where a step names a sequence | In its list of properties. A row of `rcl_prop` holds a function, a sequence, or both |
| A handler | A row of its sequence. `notify` names it by the address of the sequence table of the handler |
| A module | A table, `rcl_module`. A step of the kind `invocation` names it in the place of an operation |
| Parameters | The rows of `rcl_param` stand in the order of the declarations, and a row names the parameters that its default reads. The engine evaluates a default after those of them that are not bound |
| Frames | One for each run of a sequence, with the names that the sequence binds. One of three slots for each execution of a step, with the names of `each` and with `result`. Every expression of a step receives the frame of the step |
| A session | A row of `rcl_session` in the table of the sequence that holds it: a managed session, a required one, and one without a declaration. A step names a session by the address of its row, in a property: `on` of a group, the session before a head, a binding of `using` |
| The settings of a session | A row of the step table, of the kind `session`, where the declaration stands among the `values` of its scope |
| The target | A field of the control that the engine passes down, not a part of a table. `on` and the session before the head of a module invocation set it |
| A session type | A data symbol, `rcl_session_…`, as an operation is. The row of a session holds the name of the kernel that its profile expects |
| `once: session` | One word of `rcl_module` |
| `abi.json` | The new tables, kinds and keys. `results`, the layouts of the results that belong to no operation. `step_frame`, the slots of the frame of a step. `session_kinds`, and `sessions`, the session types with their settings |
| Functions | None is added |

- The rule for frames changes what a function of a step receives, so a generator for the interface before it does not fit. Every other change adds a table, a kind, a key or an optional field. Sessions change nothing for a generator that builds its tables by the names of `abi.json`.
- The number of the interface stays 1, by the rule of section 5.6.
- None of this reaches the plan. A slot and a frame are details of this backend ([backends.md](backends.md)).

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
| `rust-lld` and `llvm-as` of Rust 1.100.1, macOS arm64 | 5.7 MB and 61 KB (**measured**) | |
| `libLLVM.dylib` of Rust 1.100.1, macOS arm64, which both load | 143.7 MB (**measured**) | 30.8 MB with zstd (**measured**) |

So a kit is a download of about 33 MB on macOS and about 45 MB on Linux. Since Rust 1.100 the tools for macOS load a shared LLVM, as those for Linux do. The size of the download did not change. The kit keeps the directories `bin/` and `lib/`: the tools look for the library in `../lib` (**measured**).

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
- The task names the file with `--emit=llvm-bc=<path>`. **Measured**: the place of the file in the target directory of cargo changed between Rust 1.96 and 1.100.
- The C library and the start files are copied from the same Rust release: `lib/rustlib/<triple>/lib/self-contained/` holds `crt1.o`, `crti.o`, `crtn.o`, `libc.a` and `libunwind.a` for the musl targets (**measured**).
- `libcompiler_builtins` is copied from the same place. It is native code; Rust keeps it out of link-time optimization.
- The same build also writes a static library with the runtime as native objects. It goes into the pack as `rt.a`, for the link mode `objects`, which `run` uses (section 4.3).
- Code that is not Rust, which is the C and assembly of `ring` for SSH and for TLS, is compiled by the C cross compiler of the CI and collected in `rt-native.a`. `lld` takes from it only what a program refers to. For `darwin` it is compiled for the system version of the pack (`MACOSX_DEPLOYMENT_TARGET=11.0`). **Measured**: without that, `lld` warns that the objects are newer than the target.
- `abi.ll` and `abi.json` are extracted from `rt.bc`. The symbol of the layout (section 5.1) is not in `rt.bc`, because its name is known only after `abi.json` is written. The task then adds an object that defines it to `rt-native.a`, and the reference to it to the end of `abi.ll`.
- For `darwin`, `libSystem.tbd` is written from the list of symbols that a link of the whole runtime imports. The list is made at every build and is never a file in git. **Measured**: a stub that was written for Rust 1.96 did not link with 1.100.1, whose standard library imports `readdir`.

| File of a pack | Linux | macOS |
|---|---|---|
| `rt.bc` | Yes | Yes |
| `rt.a`: the runtime as native objects, for the link mode `objects`, the default of `run` | Yes | Yes |
| `rt-native.a`, `libcompiler_builtins.a` | Yes | Yes |
| `crt1.o`, `crti.o`, `crtn.o`, `libc.a`, `libunwind.a` | Yes | |
| `libSystem.tbd` | | Yes |
| `abi.ll`, `abi.json` (sections 5.1 and 5.6) | Yes | Yes |
| `pack.json`: triple, data layout, the arguments for `lld` in each link mode, the versions of Rust and LLVM, the number of the interface, the commit of `spec.lock` and the digests of the contract files, the digests of the files of the pack | Yes | Yes |
| License texts | Yes | Yes |

The arguments for `lld` are data in `pack.json`. A new target is a new pack, and `runcil` does not change.

Each pack has one more variant, `test`. It also holds the scripted machines of the conformance harness ([backends.md](backends.md), section 4), and it is never used for a program that a user builds or runs.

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
| Full archive, `runcil-<version>-<host>.tar.zst` | `bin/runcil`, and in `lib/runcil/` the kit of the host and the packs of all four targets, unpacked | The normal way to install. `run` and `build` work offline from the first minute | 85 to 110 MB (estimate) |
| Bare binary | `runcil` | `check`, `fmt` and `lint` in an editor, a hook or a CI job; a start for `toolchain fetch` | 5 to 10 MB (estimate) |

`run` builds a program, so it needs the kit and the pack of the host, as `build` does. With the bare binary, the first `run`, `build` or `test` fetches them: downloads of 40 to 60 MB together (estimate). With `--offline` that command fails and names the archives to install.

The bare binary is still worth having. A check, a format and a lint need nothing but it, and these are the commands that an editor and a commit hook call. `docs/install.md` recommends the full archive to everyone who runs scenarios.

A host needs a kit to run a scenario. In the MVP that means Linux with glibc, on `amd64` and `arm64`, and macOS. A host with another C library, such as Alpine, can check and format, and it can run every built program, which is static. It cannot `run` or `build` until the kit is a static program of our own (a later issue).

Rejected: to put the archives into the executable. Every user would carry them, and the first build would have to unpack them all the same.

A part is a pack or a kit. `toolchain.lock` names each part by the SHA-256 of its archive (section 7.4), and `runcil` looks for it in this order:

1. `../lib/runcil/<digest>/` next to the binary. This is the full archive, which holds its parts unpacked.
2. `toolchain/<digest>/` in the cache directory of section 3.2.
3. The address that `toolchain.lock` gives, on the network. The archive is checked against its digest and unpacked into the cache. Not with `--offline` or `RUNCIL_OFFLINE=1`.

`runcil toolchain install` does the check and the unpacking for archives that were copied by hand.

**For development**, `RUNCIL_TOOLCHAIN` names one or more directories, separated by `:`. A part is taken from them first. A pack is a directory below one of them that has a `pack.json` for the target, and a kit is one that has a `kit.json` for the host. This is what `cargo xtask pack` of the runtime writes to `target/packs/`, and `cargo xtask kit` to `target/kits/`.

- Nothing in these directories is verified. A pack that was built from a branch of the runtime has no digest in any lock file. `runcil` prints a warning when it builds a program with such a part.
- A `runcil` that was built for a release fails with a message if the variable is set.
- A part that the directories do not have comes from the three places above.
- The LLVM versions of the kit and of the pack must be equal, whatever their sources. `runcil` compares `kit.json` with `pack.json` before a build.
- This is the rule of `RUNCIL_SPEC_DIR` (section 2.3): a way to work on two repositories side by side, with a warning, and never in a release.

```text
runcil toolchain list                  What is present, for which targets
runcil toolchain fetch [--target t]    Fetch into the cache; --all for every target
runcil toolchain install file...       Install archives that were copied by hand
runcil toolchain verify                Check every present part against its digest
```

### 7.4. Pinning and verification

A `runcil` binary is built for one revision of the runtime and one Rust release. `toolchain.lock`, at the root of the repository, names their archives. It is text in the form of `spec.lock`:

```text
# The packs and kits of this runcil. Written by `cargo xtask lock`.
runtime v0.1.0
packs https://github.com/rnclang/runtime/releases/download/v0.1.0
pack 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08 pack-linux-amd64.tar.zst
pack 2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae pack-darwin-arm64.tar.zst
rust 1.100.1
kits https://github.com/rnclang/runcil/releases/download/kit-1.100.1
kit fcde2b2edba56bf408601fb721fe9b5c338d10ee429ea04fae5511b68fbf8fb9 kit-aarch64-apple-darwin.tar.zst
```

- A pack archive is `pack-<os>-<arch>.tar.zst`. The runtime attaches the four of them, with a file `SHA256SUMS`, to the release of a tag `v*`.
- A kit archive is `kit-<host>.tar.zst`. A kit belongs to a Rust release and not to a release of `runcil`. It is published once, under the tag `kit-<rust version>` of `rnclang/runcil`, and every `runcil` that pins that Rust release uses it.
- Before the first release the file has its comment line only. `runcil` then has no part that it can verify. It says so, and it works with `RUNCIL_TOOLCHAIN`.
- `cargo xtask lock --from <directory>` writes the file from archives on the disk, with a `file:` address. CI uses it to test the verified way without a release. `cargo xtask lock --runtime <tag> --kits <tag>` writes it from two releases.
- The table is compiled into the binary. `runcil` accepts an archive only if its digest is in the table: from the network, and from a file given to `install`. An archive of another `runcil` version is refused, even if it would work.
- The digest is checked once, when the archive is unpacked. The unpacked part is in a directory that is named by that digest and is read-only. A download and an unpacking happen in `toolchain/tmp/`, and a rename puts the directory in its place.

```text
<cache>/toolchain/
    <digest>/       One unpacked pack or kit, with its pack.json or kit.json
    tmp/<random>/   A download or an unpacking that is going on
```

- `toolchain verify` checks the files of every unpacked part against the digests in its `pack.json` or `kit.json`.
- Trust therefore rests on the `runcil` binary alone. A release signs the binaries and the archives (a signature and a provenance attestation of the forge), and a user verifies the binary with the usual tools. `runcil` needs no key and no signature code.
- At the link, the number of the interface is checked a second time: the symbol `rcl_abi_N` must resolve. So must the symbol of the layout, `rcl_layout_<digest>`.
- The pack records the Rust and LLVM versions that built it, and the kit records its LLVM version. `xtask` refuses to make a release in which they differ.
- The pack records the contract files that the runtime was built from. `xtask` refuses to make a release in which they differ from the contract files that `runcil` has (section 2.3).

### 7.5. No external tool

| Command | Needs on the machine of the user |
|---|---|
| `check`, `fmt`, `lint` | The `runcil` binary |
| `run`, `test`, `build`, with the full archive | The archive. No network |
| The same, with the bare binary | The network once for the kit and once for each target, or archives installed by hand |
| A built program | Nothing on Linux. `libSystem` on macOS, which every Mac has |

No mode needs Rust, a C compiler, a system linker, a system LLVM or an SDK.

What a run needs on a machine:

- The network operations need no program. The client is part of the built program ([runtime.md](runtime.md), section 6). Through an `ssh` session they need a server that allows forwarded connections.
- The operations on another machine need `sh` and a few POSIX tools there, as `sessions.md` lists.

A compiler is needed by one more group of people, later: authors of an LLVM extension ([extensions.md](extensions.md), section 4). A user of such an extension gets it as bitcode for each target.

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
runcil lint [--fix] [--deny] [path...]
```

- Advice goes to standard error, with a code, a position and a text. The exit status is 0, or 1 with `--deny` if there was advice.
- `lint` runs the check first. If the check fails, it reports the errors and the advice of the rules that need the tree only.
- `runcil check` reports errors only. `runcil run` and `runcil build` report no advice.

By default `lint` reads the selected files and leaves them alone. With `--fix` it can apply a rule's safe corrections. `runcil lint --fix a.rcl b.rcl` selects just those two files, even if they import others. A directory selects its source files recursively. Without paths the command starts in the current directory. Exclusions still apply. The command never writes generated text from a conversion or a file whose check failed.

The first correction is `octal-file-mode` (`RCL7024`). A project can turn it off or require it with `error`. A suppressed finding has no correction. Only the decimal literal changes. For example, `493` becomes `0o755`. A number above `0o777` gets advice only. After a change the tool checks the file again and reports the remaining findings. These decide the exit status, also with `--deny`.

Configuration, in `runcil.yaml`:

```yaml
lint:
  unused-nolint: error
```

A rule can be `off`, `advice` (the default) or `error`. The configuration names a rule as `@nolint` does: by the name that `spec/diagnostics.yaml` gives its code. [language.md](../spec/language.md), section 40.7, names and defines the rules of the table below.

`@nolint(rule): "reason"` before an owner keeps one rule from reporting advice about that owner, and `@nolint(rule)[path]` about one of its properties ([language.md](../spec/language.md), section 40.6). The reason is required. A comment never silences a rule, and nothing silences a rule for a line, a range or a file.

The first rules:

| Code | Advice | Needs |
|---|---|---|
| `RCL7001` | A step that can change a machine has no title | Check |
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
| `RCL7015` | A process that can change a machine has no `creates`, `removes`, `when` or `changedWhen`: every run performs it and reports a change | Check |
| `RCL7016` | An entry of `@nolint` matches no advice of its rule (`unused-nolint`) | What its rule needs |
| `RCL7017` | A process that is declared read-only runs a known action that changes a machine (`suspicious-read-only`) | Tree |

`RCL7015` is about a step that says nothing about a second run. `creates`, `removes` and `when` can leave the process out. `changedWhen` cannot: the process runs every time, and with it the author says when the process changed something. The rule accepts it all the same. A program that finds out by itself whether there is work is common, and without `changedWhen` in the list each such step would need a `@nolint`. The rule `no-changed-when` of ansible-lint accepts `changed_when` for the same reason. Whether an operation is safe to try again is another question, and there `changedWhen` does not count ([spec-review.md](spec-review.md), section 5.7).

The codes and their meanings are data in `spec/diagnostics.yaml`. A tool need not report them.

## 10. The other commands

```text
runcil run [options] scenario.rcl [arguments]     Build into the cache and execute
runcil check [--target=os/arch] [path...]         Syntax and check; exit 3 on an error
runcil test [--target=os/arch] [path...]          The template tests of the files
runcil history [--history=dir] [--last | id]      The records of runs
runcil cache dir | trim | clean                   The build cache
runcil version                                    Versions of runcil, the language, the runtime, LLVM
runcil licenses [--target os/arch]                Notices for a built program
```

`spec/tool.md` defines `run`, `check`, `test` and `fmt`, and the command line that a scenario has by its parameters. A built program accepts the same arguments as `runcil run` after the path. `history` is defined there too. `build`, `toolchain`, `cache` and `licenses` belong to this implementation. They are documented in the repository of `runcil`, not in the specification.

### 10.1. `runcil test`

A template test renders a template and compares the result with an expected value. Both are expressions, so generated code must evaluate them.

- `runcil test` checks the given files and writes one test program: one function for each test, which renders, compares with the rule of `==`, and reports.
- It builds the program through the cache and executes it. The program prints the file, the position and the name of every test that failed, and ends with 0 or 1.
- A file whose tests did not change is not built again.

### 10.2. What is not built: resumed runs and a debugger

| Not built | Reason |
|---|---|
| A resumed run: `--resume`, a journal of steps, the rules for continuing a run with a scenario that changed | The owner's decision. Operations describe a state, so a second run skips what the first one did. A resume needs digests of the program, rules for a step with an unknown outcome and for two resumes at once, about 500 lines of specification in GDX, and it refuses in the most common case: a scenario that was fixed after it failed |
| A debugger: a debug adapter, a debug variant of every pack, a protocol between the two, and helper programs for expressions | A high cost for a tool whose scenarios are lists of steps. A dry run shows what a run would do, `--verbose` and the event stream show what it does, and `message` prints a value |

Both were in the first plan. A value that must be the same in every run, such as a generated password, is kept on the machine by `random.string` with `path` ([spec-review.md](spec-review.md), section 5.4). A handler that a failed run left pending is reported, and `--run-handlers` performs it in the next run ([spec-review.md](spec-review.md), section 5.7).

### 10.3. Dry runs and the history of runs

Both are done by the engine, and the engine is in the program.

- `runcil run --dry-run` passes the option on. The program goes through the scenario in the dry-run mode and prints the report.
- Every run writes a record: who ran what, where, with which arguments, how it ended, and what it changed ([runtime.md](runtime.md), section 3.4). It needs no option. The record is written line by line while the run goes on, so a run that was killed leaves what it did. The program writes it, so a built program that is started without `runcil` writes it too. `--history dir` names another directory, and `--no-history` turns the record off. `runcil run` passes both on.
- The record names the program by the names and SHA-256 digests of its source files. `rcl-llvm` writes these into the generated module, so the program knows them without the sources.
- `runcil history` reads the records of the default place, or of the directory that `--history` names. A positional argument is the id of a run. `runcil` does that itself.

### 10.4. The conformance harness

| Stage | How the harness runs it |
|---|---|
| `syntax`, `check`, `lint` | In the process of the harness: they need the parser, the checker and the linter only |
| `evaluate` | All cases of a file become one program, one scenario function for each case. The harness runs the program once for each case, with the case index and the arguments |
| `run` | The same, with the `test` variant of the pack. The program talks to the harness over the world protocol ([backends.md](backends.md), section 4.1), which stands for the machines |
| `tool` | `runcil run` with the arguments of the case, on a scenario that prints its parameters |

- A case file costs one link. All files together cost about 30 links. The harness links with `objects`, so a link takes hundredths of a second. A second job runs the cases with `merged` (section 4.3).
- There is no second way to run a case. What the harness tests is what a user runs.
- The evaluate cases are run a second time with constant folding turned off (section 3.5).
- The runtime repository has no parser and no checker. It tests itself with unit tests and with step tables that a test builds by hand. Its issues are verified against the conformance cases by running this harness with packs that are built from a branch of the runtime.

## 11. What is carried over from godexer, and when

| Feature | Decision | When |
|---|---|---|
| Progress for a person, on standard error | Carried over. Every step shows its title and its status | Milestone 1 |
| The event stream, `--events json` | Carried over, with the event `output` | Milestone 3 |
| Dry runs, `--dry-run`, `--exit-code` | Carried over. They are a mode of the engine, so every program has them | Milestone 5 |
| The history of runs | Carried over as a record of every run, written to a default place (section 10.3) | Milestone 10 |
| Resumed runs | Not carried over (section 10.2) | |
| The debug adapter | Not carried over (section 10.2) | |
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

| 19 | The probe of rows 1 and 4 with Rust 1.100.1 (LLVM 23.1.5), for `darwin/arm64` | `rt.bc` has 3,456,656 bytes. The program has 303,592 bytes stripped, runs, and has the ad-hoc signature. The unused operation is absent |
| 20 | The stub `libSystem.tbd` of row 7 with Rust 1.100.1 | The link failed: `undefined symbol: _readdir`. With the name added to the stub, it linked |
| 21 | Processor time of the merged link of row 19 | 0.98 seconds at level 1, 1.53 at level 2. Level 2 gave the larger program: 416,352 against 401,088 bytes before stripping |
| 22 | The LLVM tools of Rust 1.100.1 for macOS arm64 | `rust-lld` 5.7 MB, `llvm-as` 61 KB. Both load `libLLVM.dylib`: 143.7 MB, 30.8 MB with zstd at level 19. Their search path holds `../lib` |
| 23 | The target directory of cargo 1.100.1 | The bitcode was in `release/build/<crate>/<hash>/out/`, not in `release/deps/` |
| 24 | Static programs for `x86_64` with musl, Rust 1.100.1, the profile of the packs, stripped | A TCP connection and a request written by hand: 418,480 bytes. The same over `rustls` 0.23.49 with `ring` 0.17.14, `webpki-roots` 1.0.12 and `httparse` 1.10.1: 1,417,968. Without the compiled-in roots: 1,352,432. With `ureq` 3.6.0 on the same TLS: 1,684,352. The YAML event parser `saphyr-parser` 0.4.1 alone: 451,256. All ran |
| 25 | A pack probe with one plain operation and one that uses TLS, for `darwin/arm64`, linked in both modes | A scenario without the TLS operation: 285,168 bytes merged, 285,248 with objects, and no symbol of `rustls`, `webpki` or `ring`. With it: 967,728 and 967,792. All four ran, and the two with TLS got an answer over HTTPS |
| 26 | Link time of row 25 | Merged: 1.0 seconds without the TLS operation, 2.2 with it. Objects: 0.02 seconds in both cases |
| 27 | The C objects of `ring` in row 25, built without a deployment target | `lld` warned that they were built for macOS 27.2, newer than the target minimum 11.0 |
| 28 | A connection to a name with IPv6 and IPv4 addresses, on a machine without an IPv6 route | A plain connection to the name waited on the first IPv6 address for more than 90 seconds. With a limit for each address it connected over IPv4 at once |
| 29 | TLS verification with the certificate file of macOS alone, `/etc/ssl/cert.pem`, 123 certificates | One public site failed with an unknown issuer, and another passed. With the compiled-in roots both passed. In a Debian container the store of the system alone was enough |

[runtime.md](runtime.md), section 10, has the measurements of program sizes with regular expressions, threads, an async runtime and SSH.
