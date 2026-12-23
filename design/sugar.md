# Short forms in Runcil

This document belongs to [spec-review.md](spec-review.md). It measures where a GDX scenario says more than it needs to, and decides which short forms Runcil has.

## 1. Rules for a short form

1. A short form has one canonical form, and the specification gives it. The checker turns the short form into the canonical form before anything else looks at it. The plan, a dry run, the events and the record of a run hold the canonical form only.
2. `format.md` says for every short form which of the two the formatter prints, and when. The answer depends on the text alone, never on a setting.
3. The linter can advise the short form where the formatter cannot choose it, because the choice needs types.
4. A short form adds no meaning. If the canonical form is an error, the short form is the same error, at the position of the short form.
5. A short form must pay for itself on the real tasks. A form that saves two characters, or that serves a rare case, is rejected.

## 2. Where GDX is long

Measured on the shape of the real tasks ([spec-review.md](spec-review.md), section 1):

| Cause | How often | Cost in GDX |
|---|---|---|
| Every step has a description | Every step | A property line, and a block for a step that would fit on one line |
| A step has one or two arguments | Most steps | One line for each, under the head |
| The step names its session | Every step of a scenario for another machine | A prefix on each head |
| A policy | About one step in five | A nested block: two lines for one setting |
| An owner, a group and a mode | Every file and directory | A second and third step with `chown` and `chmod`, because the operations take no owner |
| A probe, then a guarded action | About one step in eight | Two steps, `readOnly`, `allowFail`, and `trim` around the output |
| A shell for `>>` or `sed -i` | About 9% of the commands | A script in the place of an operation |
| Service actions | About one step in eight | `state: "restarted"` in a block |

## 3. The short forms

Each part gives the need, the two forms, the rule and what the formatter prints. The examples are typical steps of the real tasks, written with invented names.

### S1. The title of a group in its head

Need: every group says what it does, and most steps do too.

```rcl
# Canonical
group as restart:
    title: "Restarting the web server"
    steps:
        service.restart "nginx"

# Short
group "Restarting the web server" as restart:
    steps:
        service.restart "nginx"
```

- A step has an optional `title`, and a group exactly one. The title of a group can stand in its head, before the group as `@[title]` (S13), or in its block. The head keeps the look of the group name of earlier drafts.
- An invocation has no title in its head, because its head holds the primary argument. Its title stands in its block, on its line, or before it as `@[title]`.
- Canonical form: the property `title`, as the first property of the group.

Formatter: keeps the title where the author wrote it.

Rejected: a caption line before a step, which earlier drafts had. It was a second syntax for one property, it could not stand before a group, a `match` step or a `values` block, and it needed rules of its own for comments and empty lines. `@[title]` before a step does the same work with the rules of every prefix. The property was called `description` before; `title` names what a person sees in the progress of a run, and leaves `description` free for arguments and data.

### S2. Properties on the line of the step

Need: most steps have one to three short properties.

```rcl
# Canonical
directory "/var/lib/app":
    owner: "app"
    mode: 0o750

exec "systemctl daemon-reload":
    when: unit.changed

# Short
directory "/var/lib/app", owner: "app", mode: 0o750

exec "systemctl daemon-reload", when: unit.changed
```

- After a head, properties can follow on the same line. A comma before each property is optional; without it, a space separates the property from the token before it. Each property keeps its own colon. A colon after the head starts a block only when an indented line follows, so `exec "ls": readOnly: true` is an error. The line ends the step.
- A property on the line is an argument, `when`, `title`, `each`, `concurrency`, `maxFailures`, `notify`, `output` without a type, `policy`, `args`, `using` or `outputs` with braces, or a dotted key (S3). The value of another property is an expression. A later part adds `sensitive`. `forward` can stand on the line too, with the same words as in a block and without a colon: `deploy "web01", forward params` ([#332](https://github.com/rnclang/rnclang/issues/332)). The word stays a name: only a name after it makes the directive, and `deploy forward: x` is the argument `forward`.
- `output` with a type, `output: string = x`, is written in a block. On the line it is a syntax error (`RCL1101`), at the `=`.
- A property whose value is a block (a hook, a block literal) does not fit on the line. A step that has one is written as a block. The parts of a block can still be short themselves. An argument that is a map or a record, such as `env`, fits on the line with braces: `exec "make", env: {MODE: "test"}` ([language.md](../spec/language.md), section 11.2). `policy`, `using`, `args` and `outputs` fit there with braces too: `exec "make", policy: {attempts: 3, delay: 5s}` ([#370](https://github.com/rnclang/rnclang/issues/370)). They hold the fields of a block, so braces and a block mean the same after them.
- A block of fields under a key can stand on the line of the key, with the colon of the key and a comma between its entries: `policy: attempts: 3, delay: 5s`, `values: revision: git.text`, `using: source: backup`. The comma is not optional there. One level only: a block of fields on a line cannot hold another one.
- A session definition takes the same form: `root: sudo via: remote`. A block of settings stands after a colon, as a block of properties does: `root: sudo:`.
- A typed record has no form of its own on a line of fields. On one line it is a typed record literal with braces, `web: Server {host: "a", port: 80}`, which is an expression and stands inside a line too. `web: Server: 80` is a block of fields on the line of the key `web`, with the field `Server` ([typed-records.md](typed-records.md)).
- Canonical form: one property on each line, in the order of the source.

Formatter: keeps the layout of an invocation, a `values` block and each nested block independently. A compact form expands when it has more than three entries, an entry needs its own block or the printed line would exceed 100 columns including comments and indentation. It never collapses a block to save space. On the line it prints a comma and a space before each property, and only a space after a bare operation name ([format.md](../spec/format.md), section 9.2).

A guard can follow the argument and optional result binding, before the colon of a block or the first property on the line. This lets a reader see the condition in the same place for a single line and for a step with many properties. Both spellings bind the same guard ([language.md](../spec/language.md), section 14.1). The formatter keeps the choice. `when` is a reserved word, so after a head it always starts the guard ([typed-records.md](typed-records.md), section 4).

### S3. Dotted keys

Need: a policy with one setting.

```rcl
# Canonical
package "nginx":
    policy:
        allowFail: true

# Short
package "nginx", policy.allowFail: true
```

- A key `a.b` in a block of fields, or among the properties of a step, is the key `a` with a block that holds `b`. Several dotted keys with the same first part form one block, in their order. The block stands where the first of them stands.
- Dotted keys with the same first part must stand next to each other. One that another entry separates from the earlier ones is an error (`RCL1201`), at its first part. Arguments are evaluated in the order of the source, and the first error counts. One block cannot keep the order of `env.A`, `workdir`, `env.B`.
- A block that has `a` both as a key and as the first part of a dotted key is an error (`RCL1201`).
- A key in quotes is never split: `"a.b": 1` is the key `a.b`.
- A dotted key is nesting and nothing else, also in a map: `env.PATH: "/bin"` is `env` with a block that holds the literal key `PATH` ([spec-review.md](spec-review.md), section 5.2). A quoted key such as `"web.http"` is one key. To compute a key from a field read, write `"$(server.name)": value`.

Formatter: keeps each written dotted key, including repeated prefixes. An explicit nested block keeps its form even with one field.

### S4. The target

Need: a scenario works on one machine. [spec-review.md](spec-review.md), section 5.2, defines the target. It is a change of the language, and it is also the largest saving.

```rcl
# GDX
session target: host

target.package ["nginx"]
target.service "nginx":
    state: "started"

# Runcil
package "nginx"
service "nginx", state: "started"
```

The caller chooses the machine:

```rcl
group "Web servers":
    each: h in inventory.hosts
    concurrency: 5

    sessions:
        remote: ssh:
            host: h.address ?? h.name
            user: "deploy"
            identity: deployKey
        root: sudo via: remote

    on: root

    steps:
        webserver domain: h.name
```

There is no canonical form with a prefix. An operation without a session is an operation on the target, in the plan too.

Formatter: keeps an explicit `target.` prefix and leaves out an omitted one.

### S5. `local` and `sudo` without a declaration

Need: one step as root, one step on the controller.

```rcl
# Canonical
sessions:
    admin: sudo:
        via: target

admin.exec "systemctl restart app"

# Short
sudo.exec "systemctl restart app"
```

- The name of a session type whose settings all have defaults stands for a session of that type with those defaults. The prelude has two: `local`, and `sudo`, whose `via` is the target and whose user is `root`.
- It is the same session for every use in one sequence. It is opened at the first use and closed when the sequence ends, like a declared session.
- It stands wherever a session stands: before a head, after `on`, in `using`, in `via`.
- `local.exec` always works on the machine that runs the program, whatever the target is.
- A name that a file declares comes before the name of a session type of the prelude ([language.md](../spec/language.md), section 25.12). Before rnclang/rnclang#331 such a declaration was the error `RCL2006`.
- Canonical form: a session that the sequence declares before its first step.

Formatter: prints what is written. A `sudo` with a password or another user needs a declaration.

### S6. `defaults`: arguments and policies for a scope

Need: steps that share an owner, a mode, a working directory or a retry policy.

```rcl
# Canonical
file "/etc/app/a.conf":
    content: a
    owner: "app"
    group: "app"
    mode: 0o640

file "/etc/app/b.conf":
    content: b
    owner: "app"
    group: "app"
    mode: 0o640

# Short
defaults for file:
    owner: "app"
    group: "app"
    mode: 0o640

file "/etc/app/a.conf", content: a
file "/etc/app/b.conf", content: b
```

- `defaults for a, b:` stands at the top of a scenario or in a group. It names operations of the prelude or of a package. Its entries are arguments that every named operation has, and policies.
- `defaults:` without `for` holds policies only. It applies to every operation.
- An argument whose name is a structural property is given through `args`, as in a step: `defaults for report: args.title: "Weekly"`.
- An invocation in the scope, or in a group inside it, gets every entry that it does not give itself. An inner `defaults` wins over an outer one, entry by entry.
- `defaults` does not reach into an invoked module, and it does not apply to the invocation of a module that a file imports. An operation of a package counts as an operation, also when a module implements it.
- A default is an expression. It is checked where it stands and can read the names that are visible there. It is evaluated for each execution that takes it, as if it were written in the step.
- An entry that an operation of the list does not have is `RCL2202`, at the name. An entry of the wrong type is the error of the argument, at the value. `policy` and `args` hold a block of fields or braces, as in a step; another value, such as `policy: strict`, is `RCL1202`, at the value.
- Canonical form: the entries, written in each step, after its own.

Formatter: prints what is written.

Rejected: traits (`trait`, `use`). They add parameters, composition and conflict rules for the same need.

### S7. One item where a list is expected

Need: `package "nginx"`. People write it this way.

```rcl
# Canonical
package ["nginx"]

# Short
package "nginx"
```

- A contract can mark an argument of the type `list[T]` with `single: true`. A module marks a parameter with the word `single` before its name, as in `primary param single names: list[string]` (see "The marker of a parameter" below). Such an argument accepts an expression of the type `T`. It means the list with that one element.
- The rule holds for the marked argument only. It is no conversion of the language: a `string` is not assignable to a `list[string]` anywhere else.
- Marked in the prelude: `names` of `package`, `groups` of `user`.

Formatter: prints what is written. The linter advises the short form for a list literal with one element.

### S8. The alias of an import

```rcl
# Canonical
import "./lib/retention.rcl" as retention
import "std/apt" as apt

# Short
import "./lib/retention.rcl"
import "std/apt"
```

- Without `as`, the alias is the last part of the path, without `.rcl`. If that is not an identifier, or is a reserved word, the alias must be written (`RCL1202`).

Formatter: keeps an explicit alias even when it equals the default.

### S9. The fields of an output, read through the result

Need: `machine.output.os.id`, `site.output.version`. The step `.output` carries nothing.

```rcl
facts as machine

# Canonical
fail "Not supported", when: machine.output.os.family not in ["debian", "redhat"]

# Short
fail "Not supported", when: machine.os.family not in ["debian", "redhat"]
```

- If `x` is a result and `name` is not a field of the result, `x.name` means `x.output.name`. The presence and the type are those of the canonical form.
- The fields of a result win. They are the common fields, which are a closed set, and the result fields of the contract.
- If the output has a field with the name of a result field, the short form reads the result field, and the linter says so.

Formatter: prints what is written, because the choice needs types. The linter advises the short form.

### S10. A case on one line

Need: the choice of a module by the system. The old scenarios did it with one small file for every system and version.

```rcl
# Canonical
match machine.os.family:
    "debian":
        debian release
    "redhat":
        redhat release

# Short
match machine.os.family:
    "debian": debian release
    "redhat": redhat release
```

- A case whose body is one invocation can stand on the line of its patterns.
- `forward` can stand on the line of the invocation ([language.md](../spec/language.md), sections 18.5 and 39.3), so a case whose invocation forwards the parameters can take the short form too: `"debian": debian forward params`.

Formatter: keeps a case on the line of its patterns if written there and the whole line still fits in 100 columns. A block stays a block.

### S11. Decode a document as `any`

A report reads an optional field from command output. A configuration check reads a YAML value before it knows the type. Both tasks can start with ordinary calls. Each drops five characters and the need to choose a type before reading a field.

| Task | Short | Canonical |
| --- | --- | --- |
| Report a release | `json.decode(raw).releases[0].name ?? null` | `json.decode[any](raw).releases[0].name ?? null` |
| Read a setting | `yaml.decode(config, at: "/version")` | `yaml.decode[any](config, at: "/version")` |

The cost is that the reader must know what the decoder returns. Keep `[any]` available and preserve it in the formatter. Use one fixed expansion so moving the call to a typed output cannot change the value. In particular, YAML `1.20` gives a number by default. Write `[string]` to preserve the trailing zero.

The contracts still take an explicit type. A second signature would affect which error wins for a bad call. Inference from a string argument cannot determine the type of the decoded document. The checker expands S11 before checking the contract ([language.md](../spec/language.md), section 39.10).

### S12. A read-only process

```rcl
exec.read ["git", "rev-parse", "HEAD"] as rev
```

The author can put the assertion next to the command. The checker supplies `readOnly: true` on the built-in `exec` before applying defaults ([language.md](../spec/language.md), section 39.11). This keeps the result, failure policy, dry run and retry rules in one place. A `probe` would change the exit codes the command accepts and the fields of the result.

### S13. Properties before the owner

```rcl
@[policy.timeout]: 30s
@[env.LANG]: "C"
exec "make install" when enabled
```

A one-line step keeps its line when it needs a policy or an argument that does not fit there. The key between the brackets is a key of the owner's block, so the prefix adds no property and no meaning: the checker reads the prefixes as the first properties of the block ([language.md](../spec/language.md), section 39.12). The `@` also introduces directives such as `@build` and `@nolint` (chapter 40), which are not properties. The brackets keep the two apart.

### The marker of a parameter

Need: the composed operations are modules, and a module has no contract file. Without a contract, `package "nginx"` (S7), `validate: "visudo -cf"` of `file.line` and a text key of `apt.key` have nothing that allows them.

```rcl
primary param single names: list[string]
param command validate: list[string] = []
param utf8 key: bytes

params:
    primary single names: list[string]
    command validate: list[string] = []
    utf8 key: bytes
```

- A marker is one of the words `single`, `command` and `utf8` before the name of a parameter. It gives the parameter what the contract key `single: true`, `literal: command` or `utf8: true` gives an argument ([language.md](../spec/language.md), section 6.7).
- It is a property of the invocation, as `primary` is: it changes what a caller can write, and not the type of the parameter, `Args` or `Params`.
- `primary` in a `params` block already works this way: it is a word before the name, and the token after it tells it from a name. The marker adds no token and no reserved word, and `param single: bool` still declares a parameter `single`.
- Each marker needs its type, so a parameter has at most one, and the grammar says so.
- It holds for every module, not only for the operations of a package. A key in the manifest of a package would reach only those.

Formatter: keeps the marker, with one space between it and its neighbors on the line.

Rejected spellings:

| Form | Reason |
|---|---|
| A directive: `@single`, or `@accept(single)`, before the parameter | A directive controls tooling or the selection of source, and it is no property of its owner (chapter 40). A marker changes which invocations the check accepts and what the module gets, and `doc` shows it. The form `@name: payload` would also need a payload that is always `true`. This is the kind of directive that the design of `@build` and `@nolint` left out |
| A prefix property: `@[single]: true` | A prefix property is the short form of a property in the block of its owner (S13). A parameter has no block, so the form would bring a block for parameters with it, and a second line for each parameter |
| A word before `param`, where `primary` stands: `single param names: list[string]` | The line is also an invocation of `single` with the primary argument `param` and the property `names`. Three new reserved words would have to decide, and `command` is a likely name of a module |
| A word in the type: `names: single list[string]` | It reads as a type, and it is none: a field, a value and an output cannot have it, and `Args` does not change. A parameter whose default gives the type would have no place for it |
| A word after the type: `names: list[string] single` | The same, and `primary` gives the place before the name |

## 4. Shorter through operations, not through syntax

These are operations of the prelude. They remove text that no syntax can remove.

| Need | GDX | Runcil |
|---|---|---|
| A file with an owner and a mode | `writefile`, then `exec "chown …"` | `file path, content: c, owner: "app", mode: 0o640` |
| A directory with an owner | `directory`, then `exec "chown …"` | `directory path, owner: "app"` |
| Remove a file | `exec "rm -f …"` | `file path, state: "absent"` |
| A line in a file, once | `sh "grep -q … \|\| echo … >> file"` | `file.line path, line: text` |
| Replace a line | `sh "sed -i …"` | `file.line path, match: pattern, line: text` |
| Restart or reload a service | `service name:` with `state: "restarted"` | `service.restart name` |
| A user in a group | A probe with `id`, then `usermod` with a guard | `user name, groups: "docker"` |
| A probe | `exec` with `readOnly: true` and `policy.allowFail: true`, then `x.exitCode ?? -1` | `probe "id -u app" as account`, then `account.ok` |
| The output of a command as a value | `trim(x.stdout)` | `x.text` |

`probe` is `exec` in another form, as `sh` is. It is performed as an `exec` with `readOnly: true` that accepts every exit code. Its result has the fields of `exec` and `ok`, which is true for the exit code 0. A dry run performs it. A program that is not found still fails it.

```rcl
# GDX
target.exec "rpm --query --quiet agent" as installed:
    description: "Looking for the agent"
    readOnly: true

    policy:
        allowFail: true

target.exec "rpm --install /tmp/agent.rpm":
    description: "Installing the agent"
    when: installed.failed

# Runcil
probe "rpm --query --quiet agent" as installed

@[title]: "Installing the agent"
exec "rpm --install /tmp/agent.rpm" when not installed.ok
```

## 5. One scenario in both forms

A module that sets up a service: packages with retries, a user, a directory, a configuration file with an owner, a line in another file, and the service.

GDX Draft 3, in the form that its formatter prints:

```text
param packages: list[string]
param domain: string

session target: host

handler restart:
    target.service "app":
        state: "restarted"

target.package packages:
    description: "Installing packages"
    refresh: true

    policy:
        attempts: 3
        delay: 5s

target.exec "id --user app" as account:
    description: "Looking for the user app"
    readOnly: true

    policy:
        allowFail: true

target.exec "useradd --system --shell /usr/sbin/nologin app":
    description: "Creating the user app"
    when: account.failed

target.directory "/etc/app":
    description: "Creating /etc/app"
    permissions: 0o750

target.exec "chown app:app /etc/app":
    description: "Setting the owner of /etc/app"

target.writefile "/etc/app/app.conf":
    description: "Writing the configuration"
    permissions: 0o640
    notify: restart

    content: f|
        domain = $domain
        workers = 4

target.exec "chown app:app /etc/app/app.conf":
    description: "Setting the owner of the configuration"

target.sh "grep -qxF 'include /etc/app/*.conf' /etc/main.conf || echo 'include /etc/app/*.conf' >> /etc/main.conf":
    description: "Including the configuration"

target.service "app":
    description: "Enabling and starting the service"
    state: "started"
    enabled: true
```

Runcil:

```rcl
param packages: list[string]
param domain: string

defaults for file, directory:
    owner: "app"
    group: "app"

handler restart:
    service.restart "app"

@[title]: "Installing packages"
package packages:
    refresh: true
    policy: attempts: 3, delay: 5s

@[title]: "Creating the user app"
user "app", system: true, shell: "/usr/sbin/nologin"

@[title]: "Creating /etc/app"
directory "/etc/app", mode: 0o750

@[title]: "Writing the configuration"
file "/etc/app/app.conf":
    mode: 0o640
    notify: restart
    content: f|
        domain = $domain
        workers = 4

@[title]: "Including the configuration"
file.line "/etc/main.conf", line: "include /etc/app/*.conf"

@[title]: "Enabling and starting the service"
service "app", state: "started", enabled: true
```

Measured on these two texts and on a third one, which uses the short forms S1 to S4 with the operations of GDX:

| Form | Lines that are not empty | Characters |
|---|---|---|
| GDX Draft 3 | 40 | 1,299 |
| Runcil syntax, GDX operations | 29 | 994 |
| Runcil | 26 | 713 |

The measures were taken when a caption line gave the title of a step. `@[title]: ` adds ten characters to each title and no line. The short forms alone save 28% of the lines. With the operations of section 4 the scenario has 35% fewer lines and 45% fewer characters, and it has no shell and no probe.

The measurement is one example. It is not a measurement of the 2,400 steps.

## 6. Considered and rejected

| Candidate | Reason |
|---|---|
| A bare name for `true`: `service "app", enabled` | Saves six characters and adds a second spelling of every flag |
| An implicit loop variable: `directory it, each: dirs` | A hidden name. `each: d in dirs` on the line is short enough |
| A group without `steps:` | The properties of a group and its steps would share one block, and `values` already means two things there |
| `if` and `else` as statements | `when` covers one branch. `match` on a condition covers two, with every case checked |
| `let x = e` | A second way to bind a value. `values: x: e` fits on one line with S2 |
| `${…}` for an insertion | It collides with the shell as `$(…)` does. Nothing is gained |
| A path with dots in `$name` | `"$name.conf"` would change its meaning |
| `owner: "app:app"` for owner and group | Two spellings. `defaults` removes the repetition |
| A `become` property | [spec-review.md](spec-review.md), section 5.2 |
| A word before a typed record: `new Server {host: "a"}`, `new Server:` | The word was adopted with #262 and dropped with #282 before a release had it. It reserved a common name, and without it the forms read as a literal with its type: `Server {host: "a"}`, and `web: Server:` with a block ([typed-records.md](typed-records.md), section 6) |
| A typed block after a list dash: `- Server:` and a block | After a dash a name and a colon are a field, and the scanner knows no names of types. A typed element has braces, or the list has a type: `servers: list[Server]:` ([typed-records.md](typed-records.md), section 5) |
| The fields of a typed block on the line of its type: `web: Server: host: "a"` | `web: Server: 80` is a record with the field `Server`, and the fourth token would decide between the two. One line has braces |
| An optional comma between the fields of braces | Fields on one line without a comma, `{a: x and: y}` against `{a: x and y}` ([grammar-study.md](grammar-study.md), section 4.8). A line break ends a field, by a rule of the scanner |
| `when` that stays a name | `deploy when {a: 1}` would be a guard or a typed record of a type `when`. `when`, `for`, `each` and `collect` are reserved words, and the token `BAREWHEN` is gone ([typed-records.md](typed-records.md), section 4) |

## 7. What each short form needs from the tools

| | Grammar | Checker | Formatter | Linter |
|---|---|---|---|---|
| S1 | A title after `group` | Sets `title` of the group | Keeps the title where it is | Advice for a step that changes a machine and has no title |
| S2 | Properties and fields on a line | None: the tree is the same | Chooses by the number of parts and the length of the line | |
| S3 | Dotted keys | Builds the nested block | Chooses for a block with one entry | |
| S4 | A session before a module invocation; `on` in a group | Gives every execution its target | Removes `target.` | Advice for `local.` in a group that has `on` |
| S5 | None | Declares the session | | |
| S6 | `defaults` | Copies the entries | | Advice when three steps in a row repeat the same arguments |
| S7 | A marker before the name of a parameter | Wraps the value; reads `single` of the contract, or the marker of the parameter | Keeps the marker | Advice for a list with one element |
| S8 | `as` is optional | Derives the alias | Leaves out a default alias | |
| S9 | None | Rewrites the field read | | Advice for `.output.` that can go |
| S10 | An invocation after the patterns | None | Chooses by the length of the line | |
| S11 | None | Supplies `[any]` for the two document decoders | Keeps either spelling | |
| S12 | None | Supplies `readOnly: true` on `exec` before defaults | Keeps either spelling | |
| S13 | `@[key]: value` before an owner | Reads the prefixes as the first properties | Keeps either spelling | |

The grammar changes are S1, S2, S3, S8, S10 and S13, the property `on` and the marker of a parameter. They are all additions to the grammar of GDX at places that are errors there, so they cannot change the meaning of a text that both grammars accept. The ambiguity review of the new grammar ([spec-review.md](spec-review.md), C18) covers them.
