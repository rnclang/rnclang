# Review of GDX Draft 3, and what changes for Runcil

This document reviews the GDX specification (Version 2, Draft 3, with its companion documents, contracts and conformance cases) on three points: consistency, completeness for the goals of Runcil, and room for extension. It then states what Runcil takes over, what it changes and what it drops.

Runcil starts from a clean slate. It keeps no syntax, name, code or behavior of GDX for continuity. It keeps what the work on GDX showed to be right.

Related documents: [sugar.md](sugar.md) (short forms), [architecture.md](architecture.md), [backends.md](backends.md), [runtime.md](runtime.md), [ansible-coverage.md](ansible-coverage.md), [extensions.md](extensions.md), [plan.md](plan.md).

## 1. What was reviewed, and against what

| Input | Size |
|---|---|
| `gdx.md`, the language | 7,844 lines, 38 sections, 2 appendixes |
| Companions: operations, execution, sessions, dry-run, secrets, network, resume, events, portability, command-line, yaml, roadmap, README | 6,500 lines |
| Contracts: `core.yaml`, `functions.yaml`, `ssh.yaml`, `http.yaml`; `diagnostics.yaml` | 108 codes, 59 functions |
| Conformance cases | 1,351: syntax 118, check 519, evaluate 307, run 304, yaml 103 |
| The Go implementation | 33,800 lines without tests. Used as evidence of what works and of what was hard |

The measure is a set of real tasks: about 2,400 steps that install, upgrade and remove a product on one host, prepare hosts over SSH, and manage the nodes of a cluster on about 11 operating system releases. Their shape:

- The most common commands control services, install packages, set up repositories and keys, create directories with owners and modes, change users, and write configuration files.
- About a quarter of the commands go through a shell, most of them for a redirection, a pipe or `&&`.
- Every step has a description for the person who watches.
- About 16% of the steps have a condition. There is no "else", so authors write pairs of opposite conditions.
- About 13% of the commands tolerate failure, and about 7% are retried. The usual retry is three tries, five seconds apart, around a package manager.
- About 6% of the commands capture their output into a variable. The parsing is done with `grep`, `awk` and `sed` in the shell.
- Loops over hosts, parallel probes, the choice of a node, facts about the system and the choice of a file by system and version are all in the host program, because the old format could not say them.

Known defects of the old scenarios also count as evidence: steps that run on the controller inside a scenario for a remote host, duplicate step names, misspelled keys, references to files that do not exist, a mode `0644` that YAML read as 420, and secrets in process arguments.

## 2. The verdict in short

GDX Draft 3 is a sound base. Its type system, its expression language, the execution rules, dry runs, sensitive values and the split into primitive and composed operations are specified precisely and tested by 1,248 cases that do not depend on Go. Runcil takes these parts over.

Four things change at the root:

1. **One implicit machine, the target.** A scenario describes work on one machine unless it says otherwise. GDX makes every step name its session. Section 5.2.
2. **Short forms.** A typical step takes three to five lines in GDX and one or two in Runcil. [sugar.md](sugar.md).
3. **A fixed prelude and packages.** The names that need no import are a closed set for a language version. Everything else is a package, the standard ones included. Section 5.5.
4. **A smaller language.** The YAML form, traits, slots and scenario embedding, `include`, and everything that served Version 1 or Go are not taken over. Section 5.3.

## 3. Findings

Each finding has a place, a problem and a decision. "Port" means the move of a text or a case into `rnclang/rnclang`.

### 3.1. Consistency

| # | Place | Problem | Decision |
|---|---|---|---|
| C1 | gdx.md 1.1, 2.1, 2.2, 14.2 to 14.5, 20.2, 25.1, 25.2, 26.3, 30.5, appendix A | Examples use operations and session types that no contract defines: `systemd.service`, `h.file`, `h.list`, `ssh.exec`, `ssh.writefile`, a session type `http` with `baseUrl` and `bearer`, `package` with `version`. README says that a contract decides over a table, but an example is what a reader copies | Every example of the Runcil specification uses only names that a contract defines. A check in CI parses every fenced `rcl` block and runs the checker on the blocks that are whole files |
| C2 | gdx.md 31.3; contracts/core.yaml | `password` is listed as a core operation that obtains interactive input. Its contract is marked "proposed", operations.md does not define it, and the engine reports it as not supported | Replaced by the operations `prompt` and `prompt.secret`, which are defined (section 5.4) |
| C3 | contracts/core.yaml | The file is "normative in part". `facts` is marked "proposed, the module is not part of this draft", while operations.md, section 8, defines it and run cases test it | A file has one status. Nothing that is proposed stands in a normative file |
| C4 | README "Events"; events.md 3 | README requires that the output of a process can be reported in pieces. events.md says that Version 1 has none | The event format gets the event `output` (section 5.4) |
| C5 | dry-run.md 11; gdx.md 38; README "Files" | Two places say that the event format is not fixed, and events.md fixes it. The file table lists network.md and http.yaml twice | Removed at the port |
| C6 | gdx.md 12.7; dry-run.md 11 | One text lets an engine distrust `readOnly: true` through a setting. The other lists that setting as left out | Left out of Draft 1. The sentence in the language text goes |
| C7 | gdx.md 12.6 | "Environment replacement requires an explicit command option." No contract has such an argument | The sentence goes. An argument can be added when a task needs it |
| C8 | contracts/core.yaml | Three naming schemes in one interface: `readfile` and `writefile`, `fs.stat` and `fs.list`, and `read`, which takes a stream and stands next to `readfile`, which takes a path | One scheme: `fs.read`, `fs.bytes`, `fs.stat`, `fs.list`, `fs.stream`, and the state operation `file` (section 5.2) |
| C9 | network.md 4.1, 12 | `http.download` and `http.upload` also speak `ftp` and `sftp`. The document names this as an open point | The transfers become `net.download` and `net.upload`. The requests and `http.check` keep the name `http` |
| C10 | diagnostics.yaml | `GDX2102`, `GDX2207` and `GDX2209` are defined, and no text and no case refers to them. `GDX2308` (a literal outside the range of its type) and `GDX4005` (a constant outside a limit) overlap. Number 4008 is not used | A code is ported only if a rule of the text names it and a case tests it. A check in CI enforces both |
| C11 | gdx.md 30.3; secrets.md 8; command-line.md "Limits of size" | The project manifest is defined in three places, each with one key, and nowhere as a whole | One document, `project.md`, defines `runcil.yaml` and `runcil.lock` |
| C12 | command-line.md | The command `validate` is named in a list of options and never defined. The formatter has no command in the document at all | `tool.md` defines the commands that every tool shares: `run`, `check`, `fmt`, `test`. `build` belongs to one implementation and is documented there |
| C13 | execution.md 6; gdx.md 27.3 | The result of a group has the fields of a module invocation, but a group has no policy. To rescue several steps and go on, an author must move them into a file of their own | A group accepts the policies `timeout` and `allowFail`, like a module invocation |
| C14 | gdx.md 25.8; sessions.md 1 and 3; operations.md | Two mechanisms answer one question, "which machine, if none is named": an operation without a session works on the machine of the engine, and a tool binds a required session of the entry scenario to that machine | One mechanism, the target (section 5.2) |
| C15 | gdx.md 16.1; operations.md 1.1 | `status` and `outcome` have the types `Status` and `Outcome` in one text and `string` in the other | `string`, with the allowed values in the contract of the common result |
| C16 | gdx.md 21.1; execution.md 3.1 | Two tables of the policies with different defaults ("inherited", "eligible failures" against exact values) | One table, in execution.md. The language text refers to it |
| C17 | gdx.md 33.1, 3.4 | The grammar has no rule for a documentation comment, though its place decides what it documents | The grammar gets the token `DOC` and its places |
| C18 | gdx.md 34, 38 | The ambiguity review covers the grammar of Draft 2 with the additions of Draft 3 | The review is repeated for the Runcil grammar, with the short forms. It is an issue of its own |

### 3.2. Completeness for the goals

| # | Place | Problem | Decision |
|---|---|---|---|
| K1 | README "What is normative"; conformance/syntax/format.yaml | The canonical text of the formatter is normative, but no document defines it. Eighteen cases are all there is, and a case never decides | A new document, `format.md`, defines the canonical form, with the rule for each short form |
| K2 | README "The plan", "Contracts and profiles", "Extensions in a separate process" | The format of the plan, of a profile and of the extension protocol are "not written yet" | The plan gets a provisional format now, because it is the boundary for every backend ([backends.md](backends.md)). Profiles are data files. The protocol is specified with the extension work ([extensions.md](extensions.md)) |
| K3 | gdx.md 19, 20, 30.2, 30.3 | Slots, traits, defaults and extension declarations exist as prose only: no companion document, no case, no code in use. The engine reports all of them as not supported | Slots, scenario embedding and traits are not taken over. `defaults` is specified exactly, as a short form ([sugar.md](sugar.md), S6). Packages replace extension declarations |
| K4 | roadmap.md "Inventory" | An inventory is "typed data" and a sketch. There is no standard type, no file format and no way for a tool to select hosts | The types `Host` and `Inventory`, a file format, and two ways to run against an inventory (section 5.4, [ansible-coverage.md](ansible-coverage.md)) |
| K5 | operations.md 8 | `facts` gives the system id, version, kernel, machine type and host name. The tasks also need the family, the major version, a normal form of the architecture, the user, memory and processors | `facts` gets `os.family`, `os.major` and `arch` from the two calls that it makes today. `facts.user` and `facts.hardware` are operations of their own, so that the cost stays visible |
| K6 | operations.md 9.6 | The state operations cover a directory without an owner, packages without versions, and services. The tasks need owners and modes, removal, links, single lines of a file, users and groups, repositories and keys | Section 5.4 lists the prelude. [ansible-coverage.md](ansible-coverage.md) gives the spelling of each |
| K7 | roadmap.md "Open points" | No source for the time, no functions on `bytes`, nothing random | The predeclared record `run`, the functions `base64.*`, `hex.*` and `sha256`, and the operation `random.string` |
| K8 | (not present) | An installer asks questions. A parameter cannot depend on an answer | `prompt` and `prompt.secret` |
| K9 | (not present) | Nothing defines advice. A tool has no codes for it | Advice has codes of its own, `RCL7xxx`, in `diagnostics.yaml`. A tool need not report them |
| K10 | README "Conformance" | A compilation target passes the run cases when "each case is compiled and the program is run". Nothing says how a compiled program meets the scripted machines of a case | The world protocol: a compiled program of any target language talks to the harness over a pipe ([backends.md](backends.md)) |
| K11 | README "Compilation targets" | The services of a runtime library are a list of four lines | A new document, `runtime-contract.md`, is the index of everything that a runtime provides ([backends.md](backends.md)). It is written when phase 2 starts |
| K12 | network.md 12 | A check of a port that speaks no HTTP, and a wait for a machine that restarts, are open | Standard package operations after the MVP: `net.check` and `machine.reboot` |
| K13 | dry-run.md 11 | A diff during a run, without a dry run | After the MVP: the option `--diff` of a tool |

### 3.3. Room for extension

| # | Place | Problem | Decision |
|---|---|---|---|
| X1 | gdx.md 13.10, 28.8 | Every core operation is a name at the top level, and an alias or a session cannot have such a name. Every operation that is added later can break a scenario that is valid today | The prelude is closed for a language version. New operations arrive in packages, under an alias that the author chooses (section 5.5) |
| X2 | gdx.md 30.2; sessions.md 1 | Three ways to bring names in: `import`, `extension`, and names that a profile binds without a declaration (`ssh`, `http`) | One statement, `import`. A path that starts with `./` or `../` names a module file. Any other path names a package |
| X3 | contracts/*.yaml | A contract carries `language: 2` and no version of the contract format | A contract file carries `contract: 1`, the version of the format. A package carries its own version |
| X4 | gdx.md 30.8 | The capabilities are an open map. `planning` has three values, and nothing lists the set | The set is closed and listed in `operations.md`: `planning`, `application`, `reconciliation`, `cancellation`, `diff`, `concurrentOperations`, `reconnect` |
| X5 | operations.md 1.1 | With the short form S9, a field that is added to every result later could hide a field of an output | The common result fields are closed for a language version |
| X6 | diagnostics.yaml | The ranges of codes are not reserved for later kinds | Ranges: 1xxx syntax, 2xxx check, 4xxx evaluation, 5xxx execution, 6xxx external data, 7xxx advice. 3xxx, 8xxx and 9xxx stay free. An extension never reports an `RCL` code |
| X7 | README "Compilation targets" | "A target turns a plan into a program" is the whole design for other languages | [backends.md](backends.md): the plan as the boundary, the runtime contract, the selection of a backend, and what phase 1 must respect |

## 4. What the Go implementation showed

These points come from the code and its history. They shape the Runcil design more than any single finding.

| Observation | Consequence for Runcil |
|---|---|
| Values are untyped at run time, with sentinel objects for missing, unknown and "not kept". Operations read arguments with unchecked casts | A tagged value type in the runtime, with one tag for each state ([architecture.md](architecture.md), "ABI") |
| Variables are found through maps keyed by pointers | The checker gives every variable a slot in a frame |
| The logic of dry runs and of resumed runs is spread over about 22 branches of one state machine | The engine has one execution path and a mode object that decides what "perform" means ([runtime.md](runtime.md)) |
| Rules of operations are hard-coded in the engine: which operations give `changed: null`, which are safe to repeat | These facts move into the contracts |
| `local` is written against the operating system, the remote types against a shell. Tests keep the two in line | Kept, with one shared test matrix that every session type must pass |
| The composed operations are written in Go, not as modules | In Runcil they are Runcil modules in `std/`, compiled like every module. The run cases already fix their calls |
| The YAML form costs 2,300 lines and rewrites positions with reflection | Not taken over (section 5.3) |
| The recurring bugs: positions of diagnostics, the order of evaluation, the life of processes after a cancellation, secrets in side channels, drift between contract, checker and engine | Each of them gets a test gate in [plan.md](plan.md): positions in every case, a fuzz test for the soundness of the checker, a test that no secret reaches a process argument |
| Formatting never needed a fix. Quoting for the shell never needed a fix | The token-based formatter, and the rule that a value is never part of a script, are taken over as they are |

## 5. From GDX to Runcil

### 5.1. Names

| | GDX | Runcil |
|---|---|---|
| Language | Godexer Scenario Language, Version 2 | Runcil, language version 1 |
| Source file | `.gdx` | `.rcl` |
| External template | `.gdxt` | `.rclt` |
| Manifest and lock file | `godexer.yaml` | `runcil.yaml`, `runcil.lock` |
| Diagnostic codes | `GDX` and four digits | `RCL` and four digits |
| Environment variables | `GDX_SECRET_name` | `RUNCIL_SECRET_name` |
| Variables of a script | `gdx_1`, `gdx_2` | `rcl_1`, `rcl_2` |
| Quoting function | `quote.gdx` | `quote.rcl` |
| Command | `godexer` | `runcil` |

The numbers of the codes that survive stay as they are. This is not continuity for users. It lets the conformance cases move with one substitution, and a new numbering would bring nothing. The codes of things that are dropped are not ported, and their numbers stay free: `1301` to `1307` (YAML), `2207` (slots), `2209` (traits).

The language version restarts at 1. Nothing selects a version inside a source file; the manifest names it.

### 5.2. What changes

**The target.** Every execution has a target: a session of the interface `host`.

- An operation of `host`, or a command whose receiver is `host`, that is written without a session works on the target.
- The target of the entry scenario is the machine that runs the program, unless a tool binds another one (section 5.4, inventory).
- A group sets the target of its steps with the property `on`.
- A session before the head of an invocation sets the target of that invocation. This holds for an operation and for a module: `root.package "nginx"` and `root.webserver: domain: name`.
- A module invocation without a session has the target of its caller.
- `target` is a predeclared name for the current target. It stands where a session stands: `via: target`.
- `local` and `sudo` can be used as sessions without a declaration ([sugar.md](sugar.md), S5).

Reasons:

- The real scenarios are written for one machine. In GDX each of their steps would carry a prefix.
- In GDX a step without a prefix runs on the controller. A forgotten prefix in a module for a remote host is the defect that the old scenarios already had.
- One module file serves both ways of use: an executor runs it against hosts, and a compiled program runs it on the host where it is started. Neither needs a `session` declaration or `using`.

A required session (`session name: T` with `using`) stays for the module that needs a second machine, and for session types that are not hosts.

Rejected:

- A `become` property on a step: a second way to say what a session says.
- Keeping sessions explicit everywhere: the cost falls on every step of every scenario.

**Names of operations.**

| GDX | Runcil | Reason |
|---|---|---|
| `writefile` | `file` | It describes a state, like `directory` and `package`. It also gets an owner, a group and `state: "absent"` |
| `readfile` | `fs.read` | One scheme for reading (C8) |
| `fs.stream` with `read` | `fs.bytes` | `read` always read a file. One operation, with a path and a limit |
| `permissions` | `mode` | The word of `chmod`, and shorter |
| `service` with `state: "restarted"` or `"reloaded"` | `service.restart`, `service.reload` | These are actions, not states. `service` keeps `started` and `stopped` |
| `http.download`, `http.upload` | `net.download`, `net.upload` | C9 |
| `password` | `prompt`, `prompt.secret` | C2 |

**Statements.**

| GDX | Runcil | Reason |
|---|---|---|
| `import "./x.gdx" as x` and `extension "vendor/name" as x` | `import` for both. The alias can be left out | X2; [sugar.md](sugar.md), S8 |
| `x arg:`, `include x:` and `include "./x.gdx":` | The direct form only | Three spellings of one invocation |
| `embed` as a statement, `slot`, `fill` | None | K3. A module with a parameter and `match` covers the cases that the tasks have. `embed` inside a `type` declaration and a `params` block stays: record embedding is tested and in use |
| `trait`, `use` | None. `defaults` covers shared arguments and policies | K3 |
| A group without a policy | `policy` with `timeout` and `allowFail` | C13 |

The words `include`, `slot`, `fill`, `trait` and `use` stay reserved, so that they can come back without breaking a scenario. `embed` stays a word of the language for records, and it is reserved at the start of a statement.

**Network operations.** The rule of `network.md` stays: a network operation runs on the machine of its session. How it is met changes. GDX runs `curl` on that machine. A Runcil program has the client inside and opens the connection from the machine of the session, through the session ([runtime.md](runtime.md), section 6). So a machine needs no program for a network operation, and the table of programs in `network.md` goes. `net.download` and `net.upload` speak `http` and `https` only: `ftp`, `ftps` and `sftp` came with `curl`. The data of a transfer can pass through the program. A server is trusted by the roots that a runtime carries, joined with the store of the machine.

**Keys of a map.** Decision, by the owner: a key of a map follows the general rules of the language. A name without quotes is a name of the program and not a string. A string is written in quotes. Insertions and expressions are allowed. The fields of a record keep their rules.

```rcl
exec "make install":
    env:
        "PREFIX": "/opt/app"          # a string
        "APP_$stage": level           # a string with an insertion
        variable: "1"                 # the value of the name `variable` is the key
        (host.name + "_DIR"): dir     # any expression, in parentheses
```

| Point | Rule |
|---|---|
| What a block is | The expected type decides, as before: a map for `map[E]`, also under `?`; a record for a record type; an anonymous record for `any` and without an expected type |
| A key of a map | A string literal, with insertions; or a name; or any expression in parentheses. Nothing else: an operator, a call or a member access stands in parentheses |
| The type of a key | `string`. There is no conversion: an `int` is written `"$n"`. The value is present (`RCL2303`) and public (`RCL2401`): keys show in events |
| Order | For each entry the key is evaluated, and then the value, in the order of the source |
| `a.b: v` | Always the dotted key of [sugar.md](sugar.md), S3: `a` with a block that holds `b: v`. It is never a member access. In a map, `a` and `b` are then names, each a key. A member access as a key is `(a.b): v` |
| A field of a record | An identifier or a string literal without an insertion. An insertion or parentheses there are `RCL1204` |
| A binding of `values` or a property of a step | An identifier. Quoting it is `RCL1101`. A dotted property has an identifier in each part |
| Two equal keys | Two keys that the checker knows to be equal, which are equal constants or the same name, are `RCL2204` at the second, as before. Two keys that are equal only at run time are `RCL4007` at the second of them. No entry wins in silence |
| On a line | `env: "PREFIX": "/opt/app", "JOBS": "4"` |
| The formatter | It never changes a key. A nested block with one entry is printed as a dotted key only if both keys are identifiers, as before; this needs no types, because a dotted key is nesting and nothing else |
| `collect` with `key` | No change: `key` was an expression already |
| Contracts, YAML and JSON | No change. `env` of `exec` and `headers` are maps, and a scenario writes their keys in quotes. A map that is read from YAML or JSON has the keys of the data |

- The parser accepts the three forms of a key in every block of fields. The checker knows from the expected type whether the block is a map, and applies the rules of that kind. So `RCL1204` for a key becomes a diagnostic of the check.
- A name without quotes where a string was meant is the mistake that this rule will cause: `PATH: "/bin"`. It is an error and not a wrong program, because `PATH` is then a name that is not declared (`RCL2001`).
- Rejected: any expression without parentheses. `a.b: v` would have two meanings, the formatter would need types to tell them apart, and a key such as `a if c else b: v` would be hard to read.
- Rejected: a defined winner for two equal keys. A map that loses an entry without a word is the kind of result that the rules of section 5.7 are there to prevent.

**Short forms.** [sugar.md](sugar.md) defines them: a caption line as the description, properties on the line of the step, dotted keys, `defaults`, one item where a list is expected, the fields of an output read through the result, and cases on one line.

**The command line of a scenario.** The option of a parameter is its name in lower case with hyphens: `configDir` is `--config-dir`. GDX uses the name as it is declared, `--configDir`, so that no option of the tool can hide a parameter. In Runcil the end user of an installer types these options, and they should look like every other command. Two parameters that give the same option are an error of the check. So is a parameter whose option is an option of the tool. `tool.md` lists those.

**Results.** A process result gets the field `text`: its standard output without white space at the end. The operation `probe` runs a program that only reads, accepts every exit code and gives `ok` ([sugar.md](sugar.md), section 3).

### 5.3. What is dropped

| Dropped | It was there for | Reason to drop |
|---|---|---|
| The YAML form: `yaml.md`, the stage `yaml`, 103 cases, the codes 1301 to 1307, gdx.md section 32 | Continuity with Version 1, whose scenarios are YAML | Judged on its own merits, it does not earn its place. It is a second front end with its own mapping of positions and a rule for every construct of the language. Each new construct, each short form, the formatter and the linter would be specified twice. A program that generates scenarios can write `.rcl` text or pass data as arguments |
| Version 1: gdx.md 36.1, the key `version`, the rule that a file name selects a form | Version 1 | Runcil has no earlier version |
| The Go target and the Go API: `godexer compile`, the embedded use, "Go comes first" | Programs written in Go | Runcil has no Go. Other languages are phase 2 ([backends.md](backends.md)) |
| `include`, scenario embedding, slots, traits | Section 5.2 | |
| `extension` declarations, names bound by a profile | Section 5.2 | |
| `read` | Section 5.2 | |
| The policies `backoff`, `maxDelay`, `retryOn` and `recovery`, and the setting `reconnect` of `ssh` | Fine control of tries | Section 5.7: the engine decides what is safe to try again |
| The schemes `ftp`, `ftps` and `sftp` of the transfers, and `RCL5504` | A client on the machine that speaks them | Section 5.2, network operations |
| Resumed runs: resume.md, `--resume`, `--resume-unknown`, the marks `repeatable`, `taken` and `done` of a record, the cases with `earlier` | A run that failed and should not start from the beginning | The owner's decision. Operations describe a state, so a second run skips what is done. The rules are about 500 lines, and they refuse a record when the scenario was fixed, which is the common case |
| The debug adapter | Stepping through a scenario in an editor | A high cost for a list of steps. A dry run, `--verbose` and the event stream show what a run does |
| The roadmap | A plan for godexer | Replaced by the documents in `design/` |

Not dropped, but later than the MVP: the history of runs, network operations and streams between machines, and extensions in a separate process. [plan.md](plan.md) gives the order.

No converter from GDX or from Version 1 is planned, and no guide for a move.

### 5.4. What is added

**Inventory.** Two record types of the prelude, and a file format that a tool decodes into them.

```rcl
type Host:
    name: string
    address?: string
    port: int = 22
    user?: string
    groups: list[string] = []
    vars: map[any] = emptyMap()

type Inventory:
    hosts: list[Host]
```

A tool takes an inventory from `--inventory file` and narrows it with `--limit`. Then one of two things happens:

- The entry scenario has a parameter of the type `Inventory`. It receives the inventory, and the scenario loops over the hosts itself. This is the form for a rolling update, for a probe of all nodes, and for every task where hosts depend on each other.
- It has none. `runcil run` runs the scenario once for each host, with the target bound to that host. The specification defines this as the run of a wrapper scenario that it writes out, so the tool adds no semantics of its own.

A built program has the first form only. A program that works on its own machine then carries no SSH code.

`inventory.md` defines the file, the selection, the options for the connection and for privileges, and the wrapper.

**The prelude.** The names that need no import. The set is closed for language version 1.

| Kind | Names |
|---|---|
| Flow of a run | `message`, `sleep`, `fail`, `prompt`, `prompt.secret`, `random.string`, `reboot` |
| Processes | `exec`, `sh`, `probe` |
| Files | `file`, `file.line`, `file.block`, `directory`, `link`, `fs.read`, `fs.bytes`, `fs.stat`, `fs.list`, `fs.stream` |
| State of a system | `package`, `service`, `service.restart`, `service.reload`, `user`, `user.group`, `facts`, `facts.user`, `facts.hardware` |
| Network | `http.get`, `http.post`, `http.put`, `http.patch`, `http.delete`, `http.check`, `net.download`, `net.upload` |
| Session types | `local`, `sudo`, `ssh` |
| Types | `Host`, `Inventory`, `FileInfo`, `HostFacts`, `Error` |
| Values | `args`, `params`, `resources`, `result`, `target`, `run` |

Everything else is a package. The standard packages have names that start with `std/`: repositories and keys, units of the service manager, firewall rules, scheduled jobs, mounts, kernel settings, archives, version control. [ansible-coverage.md](ansible-coverage.md) lists them.

**Functions.** `base64.encode`, `base64.decode`, `hex.encode`, `hex.decode`, `sha256`, and `concat` for lists. All are pure and have a fixed result.

**The record `run`.** `run.started` is the time at which the run began, and `run.id` is its identifier. Both are fixed for a run and stand in its record.

**The history of runs.** Every run writes a record to a default place, without an option: who ran what, where, with which arguments, how it ended and what it changed. `tool.md` defines the file, the place, `--history`, `--no-history` and the command `history` ([runtime.md](runtime.md), section 3.4). Nothing continues from a record.

**Interactive input.** `prompt` asks a question on the terminal of the program and gives the answer as a `string`. `prompt.secret` gives a sensitive value and can ask twice. Without a terminal, each fails unless it has a default.

**Random text.** `random.string` gives a sensitive string of a given length from a given alphabet. It is an operation, not a function: its result differs from run to run, and a function is pure.

A value that must be the same in every run is kept on the machine, with the argument `path`:

```rcl
random.string 32 as dbPassword: path: "/etc/app/db.password"
```

- With `path` the operation works on the target. If the file exists, its content is the value, and `changed` is `false`. If not, the value is made and written, and `changed` is `true`.
- The file holds the value and one line feed. The file is written whole: the value goes into a temporary file in the same directory, which is then linked to the path with `link`, and `link` fails if the path exists. So no run leaves an empty file, and two runs agree on one value. An empty file is an error that names the path. Length and alphabet are used only when the value is made.
- The file is made with the mode `0o600` and belongs to the user of the session. `owner`, `group` and `mode` change that, with the rules of `file`. It is created in one step and never replaced: if another run made it first, that value is read.
- A dry run reads the file if it exists. If it does not, nothing is written, the step is planned, and its value is unknown.
- `local.random.string` keeps the file on the machine that runs the program.

This replaces the resumed run for the one thing that a second run cannot do again.

**Events.** The event `output` carries a piece of the output of a process, with the stream that it belongs to. A tool reports it only when it is asked to.

**Advice.** The codes `RCL7xxx`. [architecture.md](architecture.md), "The linter", lists the first rules.

**Codes.** `RCL2210 OptionCollision` for two parameters with one option, `RCL2211 AmbiguousInventory` for a second parameter of the type `Inventory`, `RCL5009 NoTerminal` for a prompt without a terminal and without a default, and `RCL2108 PackageNotAllowed` for a package with code that the project does not allow.

**Documents.** `format.md`, `inventory.md`, `project.md`, `tool.md`, `std.md` for the standard packages, and later the text for LLVM extensions ([extensions.md](extensions.md), section 4). `plan.md` and `runtime-contract.md` are written when phase 2 starts ([backends.md](backends.md), sections 3.4 and 4).

### 5.5. Packages and the closed prelude

A package is a directory with a manifest. It provides operations, types, templates and session types under one alias. [extensions.md](extensions.md) defines it.

```rcl
import "std/apt"
import "acme/postgres" as pg

apt.repository "https://packages.example.com/apt":
    suite: "stable"
    key: resources.repoKey

pg.database "app": owner: "app"
```

The rule that keeps scenarios valid: a new name at the top level arrives only with a new language version. Within a version, the standard library grows by new packages and by new operations in a package. Both stand behind an alias, so they cannot collide with a name of a scenario.

### 5.6. Points that the first implementation raised

| Point | Decision |
|---|---|
| Slice 1 has no unary minus, so a negative integer cannot be written | It stays out of slice 1. It arrives in milestone 2 with the rest of arithmetic. A negative literal needs constant folding or a function of the runtime, and both come then |
| A `values` block with one entry: a block, or one line | One line. The formatter prints a `values` block on one line when it has one to three entries ([sugar.md](sugar.md), S2) |
| A comment line between a caption and its step | Allowed. It does not separate them; an empty line does ([sugar.md](sugar.md), S1) |
| `output` on the line of a step | Allowed without a type. With a type it is written in a block ([sugar.md](sugar.md), S2) |
| `RCL2102 ExtensionNotAvailable` still describes the `extension` declaration of GDX | Redefined, with its number: `RCL2102 PackageNotAvailable`, "A package is not available", at the path of the `import`. It is reported for a package that the project does not name, that was not fetched, or whose files do not have the digest of the lock file. `RCL2101` stays the code for a file |
| Keys of `env`: identifiers only, or also strings in quotes | Decided again by the owner: a key of a map is an expression (section 5.2, keys of a map). A string key is written in quotes, and a name without quotes is a variable |
| `stdin`, `creates` and `removes` of `exec` | They come back in milestone 3: the text and the contract with the issue "operations.md: sleep, fail, sh, probe, creates and removes", the code with "Processes complete: environment, working directory, input, creates and removes" |
| Can a profile list a part of the operations of an interface | Yes. An interface is not a unit of a profile, and a later target can lack `exec`. An operation that is a module is in a profile only if every operation that its module can reach is, so that `RCL2104` is reported at the invocation in the scenario |
| `--help`, and an option that a tool does not know | `--help` and `--version` print to standard output, end with 0 and run nothing. An unknown option is an error of the command line, with the status 2. `tool.md` says both |

### 5.7. Rules for reliable runs

A study of the problems of Ansible, with its sources, was the input for these rules. Each one names the failure that it answers. The implementation is in [runtime.md](runtime.md).

**Deadlines.** Nothing waits forever.

| What | Default | To change it |
|---|---|---|
| An operation | 10 minutes | `policy.timeout` on the step, or `defaults: policy.timeout: 30m` for a scope |
| `package`, `net.download`, `net.upload` | 30 minutes | The same |
| `reboot` | 15 minutes | The same |
| `sleep`, `prompt`, `prompt.secret` | None: `sleep` ends by itself, and a prompt waits for a person | `policy.timeout` gives them one, as for every operation |
| Opening a session: reach, login, the test of `sudo` | 30 seconds for each of three tries | `connectTimeout` of the session |
| A connection that goes quiet | Lost after three checks, 30 seconds apart | `keepAlive` of the session |
| A group, a module invocation | None | `policy.timeout` |
| A run | None | |

- The default of an operation is a key of its contract, `timeout`: a duration, or `none`. A contract without the key means 10 minutes. `none` means that the operation has no default deadline. Three contracts say it, and no other: `sleep`, `prompt` and `prompt.secret`. None of them waits for a machine: `sleep` ends by itself, and a prompt without a terminal gives its default or fails at once.
- An operation that is a module has the key in its manifest, where it is always a duration. Its inner steps have no deadline of their own.
- The policy `timeout` of a step is a `duration`. A scenario cannot write "no deadline": a long job gets a long deadline. The policy also gives `sleep` or a prompt a deadline.
- Reason: a run that hangs without a word is one of the most discussed failures of Ansible (ansible/ansible#30411, #18305). Puppet gives `exec` 300 seconds.

**Tries.** A step has three policies for them: `attempts`, `delay` and `failedWhen`. The wait is `delay`, always the same. The engine decides what is tried again:

- A try that failed with the outcome `notStarted` or `completed` is tried again.
- A try with the outcome `unknown` is tried again only if the operation is safe to repeat: its contract has the capability `reconciliation`, or it is `readOnly` or a `probe`, or it has `creates` or `removes`.
- Never tried again: a failure of the guard or of the binding, `fail`, a deadline of a policy, a cancellation, a system that an operation does not support, a login or a key that a machine refuses, and a condition or an output that cannot be evaluated.
- `backoff`, `maxDelay`, `retryOn` and `recovery` of GDX are gone, and with them the categories of failures. The policies are now six: `timeout`, `attempts`, `delay`, `allowFail`, `changedWhen`, `failedWhen`.
- Reason: users of Ansible ask for less here, not for more (ansible/ansible#20802). A process with an effect is not safe to repeat unless something says so, and the author already says so with `creates`, `removes` or `readOnly`.

**Handlers after a failure.** The rule of GDX stays: handlers run only if the steps of their scope succeeded. What is new: a handler that was notified and did not run is reported as pending, with its machine, in the summary of the run, in an event and in the record. The option `--run-handlers` makes every handler of a run count as notified.

- Without a resume, a second run finds the file unchanged and does not notify the handler again. The service would keep its old configuration, and nothing would say so. This is the hole of Ansible and of Puppet.
- Handlers do not run after a failure. A restart in the middle of a change that failed can turn a failed run into a service that is down (chef/chef#2084).
- A later issue adds a restart that the state of the machine decides: restart a unit that started before one of its files changed. Such a step needs no notification, so no failure can lose it.

**Runs over an inventory.**

- Before the first step, the tool binds the parameters of every selected host, and opens and closes the session of every selected host, with `sudo` if the run uses it, `--forks` at a time. All hosts are tried, and all failures are reported together. Secrets are loaded before that, as in every run.
- The wrapper has the default of the language for `maxFailures`, which is 1: after the first host that failed, no new host starts, and those that run go on to their end. `--max-failures n` raises the limit for work that is independent on each host. A host that fails before the first step counts.
- At its end the run lists the hosts by outcome, and prints the value for `--limit` that covers the hosts that failed or did not start.
- The inventory file is decoded as strictly as the language: a number where a string is expected is an error that says to quote it.
- Reason: errors that show late are the most expensive ones, and Ansible goes on with the other hosts by default, with rules for stopping that had several bugs (ansible/ansible#22924, #31543, #32255).

**Operations.**

| Operation | Rule | Reason |
|---|---|---|
| `package` | Every call of `apt-get` has `-o DPkg::Lock::Timeout=300`. A held package is never overridden | `apt-get` fails at once while a timer of the system holds the lock (ansible/ansible#51663, open since 2019) |
| `facts`, and the operations that need the system of a machine | The system is read once for each session. The manifest of the prelude marks `facts` with `once: session`, and `package`, `service` and `user` call `facts` | One read for each call is a round trip for nothing |
| `file`, `file.line`, `file.block` | The argument `validate`: a command that gets the path of the new file as its last argument, before the file takes the place of the target. If it fails, the operation fails with the new code `RCL5206 ValidationFailed`, and the target is as it was. A dry run does not validate | A wrong `sudoers` or `sshd_config` locks the operator out |
| `file` | A file that replaces another keeps its SELinux label. The new file is flushed to the disk before it takes the place, and the directory after it. Every failure comes before the file takes the place, so the target is then as it was; a problem after that is a warning, and the step reports its change. On a Mac that is reached through `ssh` or `sudo` the flush is `sync`, which does not promise that the data is on the disk | [runtime.md](runtime.md), section 6 |
| `file.line` | `line` must match `match`: the checker reports it for constants (`RCL4005`), and otherwise the operation fails before it writes. If `match` matches more than one line, the operation fails and names the lines. With one match the line is replaced; with none it is added | `lineinfile` adds the line again on every run when the pattern does not match its own line, and it replaces the last match where a program such as `sshd` reads the first. To remove the other matches would delete lines that a wide pattern hits by mistake |
| `exec`, `sh`, `probe` | `stdout`, `stderr` and `text` are not public if the process got a value that is not public, in `env`, in `stdin` or through `expose`. `sensitive: false` on the step says that the output holds no secret | `no_log` of Ansible leaked through loops, verbose output and failures (CVE-2019-14846, CVE-2024-0690) |
| `reboot` | New, in the prelude. It reads the boot id of the target, starts the reboot, expects the loss of the connection, opens the session again within its deadline, and succeeds when the boot id is another one. On the machine that runs the program it fails before it starts. A dry run leaves it out | The one planned loss of a connection. Versions written by hand end with a lost connection or go on too early (ansible/ansible#10616, #16186) |
| `ssh` | A connection is opened with up to three tries. The setting `reconnect` is gone | A failure before the login changed nothing, so a try is always safe |

**Not now.** A lock on the target, so that two runs on one machine cannot work at the same time, is a later issue ([runtime.md](runtime.md), section 4.6).

## 6. The layout of `rnclang/rnclang`

```text
README.md                 What is normative, the stages, versions
spec/
    language.md           The language
    grammar.ebnf          The grammar, as a file that tools read
    values.md             Text forms, ranges, ordering, JSON and YAML, regular expressions
    operations.md         The prelude operations
    execution.md          Repetition, groups, selection, policies, hooks, deadlines
    sessions.md           The target, sessions, local, sudo, ssh
    dry-run.md
    secrets.md
    network.md
    events.md
    format.md             The canonical text
    inventory.md
    project.md            runcil.yaml, runcil.lock, packages
    tool.md               The commands that every tool shares, the command line of a scenario
    std.md                The standard packages
    diagnostics.yaml
    contracts/            core.yaml, functions.yaml, ssh.yaml, net.yaml
    profiles/             What each kind of target provides
std/                      The composed operations and the standard packages, written in Runcil
conformance/              syntax, check, evaluate, run, tool, lint
design/                   These documents
examples/
```

Nothing in `spec/`, `std/` and `conformance/` names Rust, LLVM or a crate. The directory `design/` is the only place where the implementation is discussed, and it is not normative.

`std/` holds source that every implementation compiles or interprets. The contract and the calls of `host` that the specification lists are the law; the module is how the reference implementation meets them.

### 6.1. What moves, and how

"Renamed" means: `GDX` becomes `RCL`, `.gdx` becomes `.rcl`, the names of section 5.1 and of the operations of section 5.2 are replaced, and references to dropped documents go. Nothing else changes.

| From godexer `spec/` | To | Change |
|---|---|---|
| portability.md | values.md | Renamed. Section 13 keeps YAML as a data format |
| execution.md | execution.md | Renamed. Plus the policies of a group (C13) |
| dry-run.md | dry-run.md | Renamed. Section 11 loses the stale points (C5, C6) |
| secrets.md | secrets.md | Renamed |
| resume.md | | Not moved (section 5.3) |
| events.md | events.md | Renamed. Plus the event `output` |
| contracts/functions.yaml | contracts/functions.yaml | Renamed. Plus the new functions |
| contracts/ssh.yaml | contracts/ssh.yaml | Renamed. `ssh` is a session type of the prelude |
| diagnostics.yaml | diagnostics.yaml | Renamed. Minus the codes of dropped things, plus the advice range and the codes of the short forms |
| gdx.md 3 to 11, 16 to 18, 21 to 24, 27 to 29 | language.md | Renamed. Examples are rewritten to contracted operations (C1) |
| gdx.md 12 to 15, 25, 26, 30, 31, 33 | language.md | Revised: the target, the short forms, `import`, packages, the prelude, the grammar |
| gdx.md 19, 20, 32, 34 to 38, appendixes | | Not moved. The appendixes are rewritten as `examples/` |
| operations.md | operations.md | Revised: new names, `file` with owner and state, the new operations |
| sessions.md | sessions.md | Revised: the target, `on`, sessions without a declaration |
| network.md, contracts/http.yaml | network.md, contracts/net.yaml | Revised: names, `fs.bytes` in the place of `read`, section 3 without a program on the machine, `http` and `https` only |
| contracts/core.yaml | contracts/core.yaml | Revised |
| command-line.md | tool.md | Revised: every command, options with hyphens, the inventory options. The parts about Go go |
| README.md | README.md | Revised: two ways of use, the plan as the boundary of backends |
| yaml.md, roadmap.md, embed.go | | Not moved |

### 6.2. The conformance cases

| Stage | Cases | What moves |
|---|---|---|
| syntax | 118 | All that do not test `include`, slots, traits or embedding. Cases for each short form and for the canonical text are new |
| check | 519 | All but those of dropped constructs. Cases with sessions are reviewed: most stay valid, because a prefix and a required session keep their meaning |
| evaluate | 307 | All. They test values, functions and templates, which do not change |
| run | 304 | All but the 15 cases of resumed runs. The scripts of the machines keep their calls; the names of the operations in `calls` change |
| yaml | 103 | None |

The move is mechanical for most files. One issue per stage does it, with a script that is kept in the repository so that the move can be repeated while GDX cases still change.

A case that contradicts the Runcil text is not carried along. The text decides.

## 7. Open points

These are left open on purpose. None blocks the MVP.

- A script of `sh` from a text resource, and insertions in a here-document (roadmap.md, open points).
- Case mapping outside ASCII in `lower` and `upper`.
- A setting that does not trust `readOnly: true`.
- A dynamic inventory. Until then a program writes the inventory file, or the scenario calls an operation that returns the hosts.
- Whether a tool should ask for a required parameter on a terminal when it is missing. `prompt` covers the need today.
