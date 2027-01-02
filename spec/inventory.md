# Inventories in Runcil

This document is normative. It belongs to [language.md](language.md), language version 1.

An inventory is a list of hosts in a file. A tool reads the file, selects some of its hosts, and runs a scenario against them in one of two ways:

- The entry scenario has a parameter of the type `Inventory`. It receives the selected hosts and loops over them itself (section 4). This is the form for a rolling update, a probe of all nodes, and every task where hosts depend on each other.
- It has none. `runcil run` then runs the scenario once for each host, with the target bound to that host. This document defines that run as the run of a wrapper scenario that it writes out (section 5), so the tool adds no rules of execution of its own.

A program that a tool builds has the first form only. It has no wrapper.

[contracts/core.yaml](contracts/core.yaml) holds the types. [sessions.md](sessions.md) defines the sessions that the wrapper opens, and [tool.md](tool.md) the rest of the command line. The codes are defined in [diagnostics.yaml](diagnostics.yaml).

---

# 1. The types

`Host` and `Inventory` are record types of the prelude. A scenario uses them without an import. A file can declare a type of its own with one of these names ([language.md](language.md), section 28.8). In that file the name means its own type, and the types of the prelude are `p.Host` and `p.Inventory` after `import "std/prelude" as p`. This document speaks of the types of the prelude.

```rcl
type Host:
    name: string
    address?: string
    port: int = 22
    user?: string
    groups: list[string] = []
    vars: map[any] = {}

type Inventory:
    hosts: list[Host]
```

| Field | Meaning |
|---|---|
| `name` | The name of the host in the file |
| `address` | The name or the address to connect to. Without it, the wrapper connects to `name` |
| `port` | The port of the SSH server, from 1 to 65535. Another number does not fit the type: in the inventory file (section 2), and in data that a scenario decodes or binds to a `Host` ([values.md](values.md), section 12.3) |
| `user` | The user to log in as |
| `groups` | The names of the groups of the host |
| `vars` | Values for the host: its own, and those of its groups (section 2.3) |

---

# 2. The inventory file

## 2.1. Form

The file is YAML, or JSON if its name ends in `.json`. It is read by the rules of [values.md](values.md), section 13.2 or 12.2, with the one difference of section 2.4.

```yaml
defaults:
  user: deploy

hosts:
  db01: {address: 10.0.0.21, groups: [db], vars: {role: primary}}
  web01: {address: 10.0.0.11, groups: [web]}
  web02: {address: 10.0.0.12, groups: [web], vars: {workers: 8}}

groups:
  web: {vars: {workers: 4}}
```

The document is a mapping with these keys:

| Key | Required | Value |
|---|:---:|---|
| `hosts` | Yes | A mapping from the name of a host to a mapping with the keys `address`, `port`, `user`, `groups` and `vars`, each of which can be left out |
| `groups` | No | A mapping from the name of a group to a mapping with the key `vars`, which can be left out |
| `defaults` | No | A mapping with the keys `port` and `user`, each of which can be left out |

| Key of a host | Type | Without it |
|---|---|---|
| `address` | `string` | Missing |
| `port` | `int`, from 1 to 65535 | `port` of `defaults`, else 22 |
| `user` | `string` | `user` of `defaults`, else missing |
| `groups` | `list[string]` | No groups |
| `vars` | `map[any]` | No values of its own |

`vars` of a group is a `map[any]` too.

## 2.2. Names

- The name of a host or of a group is not empty and holds only ASCII letters, digits, `.`, `-` and `_`. So a name never starts with `!` and never holds `,`, which `--limit` uses (section 3).
- A name is the name of a host or of a group, not of both.
- A host can name a group that `groups` does not list. Such a group has no `vars`. A group that `groups` lists and no host names has no hosts.
- A host names a group at most once.

## 2.3. Decoding

The file is decoded into a value of the type `Inventory`:

- `hosts` holds one `Host` for each host of the file, in ascending order of the names ([values.md](values.md), section 8.5).
- `name` is the key of the host. `groups` holds its groups in ascending order.
- `vars` starts empty. The `vars` of the groups of the host are merged into it, in ascending order of the group names, and then the `vars` of the host itself. A later key replaces an earlier one with the same name; the merge is not deep. So a value of a host wins over a value of its groups, and of two groups the one whose name comes last wins.

With the file above, `web02` gets `vars: {workers: 8}`, `web01` gets `vars: {workers: 4}`, and both have the user `deploy` and the port 22.

## 2.4. Strict values

The file is decoded as strictly as the language. A plain scalar of YAML that resolves to a `bool`, an `int` or a `float` where a `string` is expected is the error `RCL6103`, and the message says to put the value in quotes: `user: 1234` is an error, `user: "1234"` is the user `1234`. This is the one difference from values.md, section 13.2, which takes such a scalar as its text. Inside `vars` every value has the type that its scalar resolves to, as for the target `any`.

## 2.5. Errors of the file

A file that cannot be read, that is not valid JSON or YAML, that has a key twice, a key that this section does not define, a value of the wrong type, or a name that breaks section 2.2, is an error of the command line. The tool reports every such error with its place in the file, as `file:line:column`, and with its code where values.md gives one (`RCL6101`, `RCL6102`, `RCL6103`, `RCL6105`). It runs nothing and ends with the status 2.

---

# 3. Selection

| Option | Meaning |
|---|---|
| `--inventory path` | The inventory file. `-` reads it from standard input, as YAML |
| `--limit list` | The hosts to select, as a list of entries that commas separate |

- An entry is the name of a host or of a group. It selects that host, or every host of the group.
- An entry that starts with `!` excludes the host, or every host of the group, that the rest of the entry names. An exclusion wins over a selection, whatever the order of the entries.
- Without an entry that selects, every host of the file is selected, and the exclusions apply to all of them. Without `--limit`, every host is selected.
- An entry that names neither a host nor a group of the file, and an empty entry, are errors of the command line (status 2).
- The selected hosts keep the order of section 2.3. The selection can be empty.

`--limit 'web,!web02'` selects `web01` in the example of section 2.1, and `--limit '!db'` selects `web01` and `web02`. A shell reads `!` itself, so the value is quoted.

Each option can be given once. `--limit` without `--inventory` is an error of the command line (status 2).

---

# 4. A parameter of the type Inventory

A parameter of the entry scenario whose type is `Inventory` receives the selected hosts.

```rcl
import "./update.rcl"

param inventory: Inventory
secret deployKey: string

values:
    web: collect
        each: h in inventory.hosts
        when: "web" in h.groups
        item: h

group "Rolling update":
    each: batch in chunk(web, 2)

    steps:
        group "Batch":
            each: h in batch
            concurrency: 2

            sessions:
                remote: ssh:
                    host: h.address ?? h.name
                    port: h.port
                    user: h.user ?? "deploy"
                    identity: deployKey
                root: sudo via: remote

            on: root

            steps:
                update
```

- The parameter has no option of its own: `--inventory` and `--limit` bind it, and the rules of tool.md, section "Options", for the option of a parameter (`RCL2210`) do not apply to it. The argument file cannot give it.
- It is required like every parameter without a default: without `--inventory` the command line is not valid, and nothing runs (status 2).
- The entry scenario can have one such parameter. A second one is the error `RCL2211`, at the name of the second parameter in the source. A module can have any number of them, because its caller binds them.
- `runcil run` and a program that a tool builds bind the parameter in the same way. Neither runs the wrapper for such a scenario.
- An inventory names no profile. The profile of a session is known to the check ([sessions.md](sessions.md), section 1.3), and a program reads the inventory when it runs. The `ssh` sessions above have the profile `linux`. A scenario for hosts of another system selects them itself, by a group or by a value of `vars`, and gives their sessions the setting `os`. Each session verifies the system of its host when it opens (sessions.md, section 4.2).
- The options of section 6 belong to the wrapper. For such a scenario each of them is an error of the command line (status 2).

A program without such a parameter has no `--inventory` and no `--limit`: it rejects them as options that it does not know (status 2).

---

# 5. The wrapper

## 5.1. When it runs

`runcil run` runs the wrapper when the command line has `--inventory` and the entry scenario has no parameter of the type `Inventory`. A tool writes the wrapper for the run, builds it with the entry scenario as a module, and runs it in the place of the entry scenario. The wrapper is no file of the project.

```text
runcil run --inventory hosts.yaml --limit web --become --forks 10 site.rcl --domain example.com
```

## 5.2. The source

This is the wrapper for an entry scenario `site.rcl` that has one secret, `registryToken`, and an output, for an eager run with every option of section 6 but `--os`. Sections 5.4 and 5.6 say which lines depend on the entry scenario and on the options.

```rcl
import "./site.rcl" as entry

param inventory: Inventory
param given: map[any]
param names: list[string]
param hostParams: list[string]
param parallel: int = 5
param failureLimit: int = 1
param user: string? = null
param localUser: string
param verify: string = "known"
param becomeUser: string = "root"

secret identity: string
secret password: string
secret becomePassword: string
secret registryToken: string

group "Check the hosts" as checked:
    each: h in inventory.hosts
    concurrency: parallel
    policy.allowFail: true

    values:
        hostEntries: collect
            each: p in hostParams
            key: p
            item: h
        hostArgs: bind[entry.Args](merge(pick(h.vars, names), given, hostEntries))

    sessions:
        remote: ssh:
            host: h.address ?? h.name
            port: h.port
            user: user ?? h.user ?? localUser
            identity: identity
            password: password
            agent: true
            verify: verify
        root: sudo:
            via: remote
            user: becomeUser
            password: becomePassword

    on: root

    steps:
        fs.stat "/"

    outputs:
        host: h
        args: hostArgs

values:
    failed: len(inventory.hosts) - len(checked.items)
    ready: checked.items if failed < failureLimit else []

group "Run on the hosts" as ran:
    each: c in ready
    concurrency: parallel
    maxFailures: max(1, failureLimit - failed)

    sessions:
        remote: ssh:
            host: c.host.address ?? c.host.name
            port: c.host.port
            user: user ?? c.host.user ?? localUser
            identity: identity
            password: password
            agent: true
            verify: verify
        root: sudo:
            via: remote
            user: becomeUser
            password: becomePassword

    on: root

    steps:
        entry as done:
            forward c.args
            using:
                registryToken: registryToken

    outputs:
        name: c.host.name
        output: done.output

fail "Hosts failed the check":
    when: failed > 0

values:
    outputs: collect
        each: r in ran.items
        key: r.name
        item: r.output

output: outputs
```

What it does with eager connections:

1. **The check.** For every selected host, `--forks` at a time, it binds the parameters of the entry scenario for that host, and then opens and closes the session of the host, with `sudo` when the run uses it. `fs.stat "/"` is the operation that opens the session: it changes nothing and needs no program beyond those of sessions.md, section 5.3. `allowFail` lets every host be tried, so a host that cannot be reached, that refuses the login or `sudo`, whose system is not that of the profile of the hosts (section 5.5), or that has a value that does not fit, is found before any host changes.
2. **The limit.** A host that failed the check counts for `--max-failures`. If as many hosts failed as the limit allows, no host starts. Otherwise the second group gets what is left of the limit.
3. **The run.** For every host that passed the check, `--forks` at a time, it opens the sessions again and invokes the entry scenario on them, with the parameters of the check. After the first failure that reaches the limit no new host starts, and the hosts that run go on to their end ([language.md](language.md), section 15.5).
4. **The end.** If a host failed the check, the run fails. Otherwise its output is a map from the name of each host to the output of the entry scenario there.

## 5.3. The names of the wrapper

The tool binds the parameters and the secrets of the wrapper. None of them is an option of the command line.

| Name | Value |
|---|---|
| `inventory` | The selected hosts (section 3) |
| `given` | The values that the options, the positional arguments and the argument file give to the parameters of the entry scenario ([tool.md](tool.md), section "The command line of a scenario"), converted to their types, by the names of the parameters |
| `names` | The names of the parameters of the entry scenario |
| `hostParams` | The names of the parameters of the entry scenario whose type is `Host` |
| `parallel` | `--forks`, else 5 |
| `failureLimit` | `--max-failures`, else 1, the default of the language |
| `user` | `--user`, else null |
| `localUser` | The name of the user that runs the tool |
| `verify` | `--verify`, else `"known"` |
| `becomeUser` | `--become-user`, else `"root"` |
| `identity` | The content of the file that `--identity-file` names, read as a file source of [secrets.md](secrets.md), section 8 |
| `password` | The answer to a prompt, for `--ask-password` |
| `becomePassword` | The answer to a prompt, for `--ask-become-password` |
| A secret of the entry scenario | From the sources of secrets.md, section 8, as in every run |

The names of the wrapper are not visible to the entry scenario. A tool gives the parameters, the secrets and the alias of the wrapper names that the entry scenario does not use; the names of this section stand for them.

So a parameter of the entry scenario gets, for each host, the first of these that exists:

1. The host itself, if the type of the parameter is `Host`.
2. The value that the command line gives.
3. The entry of `vars` of the host whose key is the name of the parameter.
4. The default of the parameter.

A parameter without any of them, and a value of `vars` that does not fit the type of its parameter, fail the check of that host with `RCL6103`. `bind` converts the values of `vars` as values.md, section 12.3, converts data: a number is no `string`, so `release: 1.20` in `vars` does not fit a parameter `release: string`, and the message says to quote the value. A key of `vars` that names no parameter is not used.

## 5.4. Lines that depend on the entry scenario and on the options

| Lines | When the wrapper has them |
|---|---|
| `import "./site.rcl" as entry` | Always, with the path of the entry scenario |
| `secret registryToken: string` and `registryToken: registryToken` in `using` | One pair for each secret of the entry scenario. Without a secret there is no `using` block |
| `output: done.output` in `outputs`, and the last `values` block and `output` | Only if the entry scenario has an output. Without it, the outputs of the second group hold `name` only, and the wrapper has no output |
| `secret identity: string`, and `identity: identity` in both sessions | Only with `--identity-file` |
| `secret password: string`, and `password: password` in both `ssh` sessions | Only with `--ask-password` |
| `os: "darwin"` in both `ssh` sessions, with the value of the option as a string literal | Only with `--os` |
| The session `root`, with its settings | Only with `--become`. Without it, both groups have `on: remote` |
| `secret becomePassword: string`, and `password: becomePassword` in both `sudo` sessions | Only with `--ask-become-password` |

`agent: true` is always there. The `ssh` session tries the given ways to log in in the order of sessions.md, section 4.2: the key, the agent, the password.

A required session of the entry scenario cannot be bound by the wrapper. Such a scenario is refused before the run, as sessions.md, section 3, says for every entry scenario.

## 5.5. The system of the hosts

Every host of a run through the wrapper has one profile: `linux`, or the profile that `--os` names. It is the profile of the `ssh` session of the wrapper, and with `--become` of its `sudo` session ([sessions.md](sessions.md), section 1.3).

- The entry scenario is a module of the wrapper, and its target is the session of a host. So its steps are checked with the profile of the hosts, not with that of the machine that runs the tool: on a Mac, `package "nginx"` is valid in a run over an inventory of Linux hosts, and an error in a run without an inventory.
- An `ssh` session verifies the system of its machine when it opens (sessions.md, section 4.2). A mismatch fails with `RCL5307`. With eager connections this happens during the check, before the entry scenario can make changes. With lazy connections this happens when an operation first needs the session (section 5.6).
- A host that `--limit` does not select is not contacted, so its system plays no part. Hosts of two systems need two runs, each with a `--limit` that selects the hosts of one system.
- The inventory file has no key for the system of a host. The profile of a session cannot come from data of the run.

## 5.6. When to connect

A program can prepare a machine through a local service before its SSH
server exists. For example, this run can wait on the controller before
its first remote step.

```text
runcil run --inventory hosts.yaml --connect lazy site.rcl
```

The option `--connect` wins over `inventory.connect` of the project
([project.md](project.md), section 2.7). Without either, the wrapper
uses `eager` for a native scenario. Section 8 describes the choice for
a playbook of Ansible.

- **`eager`** tries every selected host before invoking the entry scenario
  (section 5.2). A failure can keep the run from making any changes.
- **`lazy`** keeps the check of the arguments of every selected host,
  including the bindings of later plays, and the same failure limit.
  In the first group of section 5.2, move the `values` block into `steps`
  in place of `fs.stat "/"`. Omit the sessions and `on` of this group.
  Its outputs and the second group stay the same.

With `lazy`, declaring a session, binding arguments, a step on `local`
and a skipped remote step open no connection to the host. A host whose
steps need no remote access can finish without SSH. The first operation
that needs the session opens it. This includes a remote probe, gathering
facts and a use through `sudo`. It also applies to the reads of a dry run.
A session stays open for reuse in its scope. Closing and reopening after
a loss follow [sessions.md](sessions.md), sections 2 and 6. A later play
has its own scope.

A failure to open belongs to the operation that needed the session.
Its error and policies apply there. A failed host counts toward
`--max-failures` as in section 5.2. Local steps and work on other hosts
may already have made changes. The time of opening changes neither the
login and host key checks nor the permissions of a session. The tool still
reads the requested credentials before the run.

The choice applies only to the wrapper. A scenario that takes `Inventory`
binds and opens its own sessions under the usual rules.

---

# 6. Options of a run over an inventory

These options belong to a run through the wrapper. They stand before the path of the scenario, among the options of `run` ([tool.md](tool.md), section "run"). After the path every option belongs to the scenario, so a parameter `user` of the entry scenario keeps its option `--user`.

| Option | Value | Without it |
|---|---|---|
| `--forks n` | How many hosts are checked, and run, at the same time. An integer of at least 1 | 5 |
| `--connect eager` or `--connect lazy` | When the wrapper opens the session of a host (section 5.6) | The project setting, else `lazy` for a playbook of Ansible and `eager` otherwise |
| `--max-failures n` | After how many failed hosts no new host starts. An integer of at least 1. A host that failed the check counts | 1 |
| `--user name` | The user to log in as on every host. It wins over `user` of the file | `user` of the host, else the user that runs the tool |
| `--identity-file path` | A file with the private key for the login, as the setting `identity` of `ssh` takes it. A relative path is relative to the working directory | No key |
| `--ask-password` | Asks on the terminal for the password of the login | No password |
| `--verify known` or `--verify new` | The setting `verify` of `ssh` | `known` |
| `--os name` | The profile of every host, `linux` or `darwin`: the setting `os` of `ssh` (section 5.5) | `linux` |
| `--become` | Works on every host through `sudo`, over its `ssh` session | The `ssh` session |
| `--become-user name` | The user that `sudo` changes to | `root` |
| `--ask-become-password` | Asks on the terminal for the password that `sudo` asks for | No password |

- `--forks` and `--max-failures` are also in the table of the options of a program in tool.md, so that no parameter of a scenario takes them. They can stand after the path too, and mean the same there.
- A host whose connection was lost keeps its place among the `--forks` hosts while the run waits for it ([sessions.md](sessions.md), section 6.3).
- `--become-user` and `--ask-become-password` without `--become` are an error of the command line (status 2). So is a value of `--forks`, `--max-failures`, `--connect`, `--verify` or `--os` outside the column "Value".
- A prompt needs a terminal. Without one, `--ask-password` and `--ask-become-password` leave a secret that cannot be obtained, and nothing runs (secrets.md, section 8).
- Each option can be given once.
- In a run without the wrapper, each option of this section is an error of the command line (status 2).

---

# 7. What a run over an inventory reports

## 7.1. The hosts

At its end, a run through the wrapper lists the selected hosts by outcome, on standard error with the progress ([tool.md](tool.md), section "What a tool writes"):

| Outcome | The host |
|---|---|
| changed | Ran the entry scenario, which succeeded with `changed` other than `false` |
| unchanged | Ran the entry scenario, which succeeded with `changed: false` |
| failed | Failed the check with a value that does not fit, or because its system is not that of the profile of the hosts (`RCL5307`, section 5.5), or failed in the entry scenario. That is so with `RCL5004` if the run is canceled while the entry scenario runs on the host, after an operation of it started. A host on which the entry scenario had ended keeps its outcome |
| not reached | Failed the check because its session could not be opened: `RCL5301`, `RCL5302`, `RCL5303` or `RCL5305` |
| not started | No operation of the entry scenario started there, because of `--max-failures`, because the entry scenario on another host asked for a restart of the machine of the program (`RCL5010`), or because the run was canceled. The cancellation can come before the check of the host, during it or after it, and also before the first operation of the entry scenario on the host |

A failed or unreached host is listed with the code of its failure. For the hosts that failed, were not reached or did not start, the run prints the value for `--limit` that selects exactly them: their names in the order of section 2.3, separated by commas. A second run with it works on these hosts only. The layout of the list is the choice of the tool.

The record of the run has a line for the outcome of each host ([tool.md](tool.md), section "The record of a run"), and `--events json` reports it as an event ([events.md](events.md), section 8).

## 7.2. The error of the run

A run through the wrapper succeeds only if every selected host succeeded. Its exit status is that of every run ([tool.md](tool.md), section "Exit status").

The error of a run that failed is the error of the first host that failed, in the order of section 2.3, with its own code. A host whose error is `RCL5010` comes after every other host that failed ([execution.md](execution.md), section 8.1):

- A failure in the entry scenario has its position there, as in a run of the entry scenario alone. The invocation by the wrapper is not one of its frames.
- A failure of the check has its position in the inventory file: a value of `vars` that does not fit, at that value, where the file writes it, in the host or in a group; every other failure of the check, at the name of the host under `hosts`.

If the run was canceled and no host failed, the error is `RCL5004`. Its position is the step that [execution.md](execution.md), section 8, names, if this is a step of the entry scenario. Otherwise it is the name of the first host that did not start, or of the first selected host if every host had come to its end.

The wrapper itself has no positions. The error of its `fail` step is never reported: that step only makes the run fail when a host failed the check.

## 7.3. A dry run

`--dry-run` makes a dry run of the wrapper ([dry-run.md](dry-run.md)).
The check binds the parameters as in a run. With `eager` it still opens
each session and verifies the system, because `fs.stat` only reads.
With `lazy` it opens none. The entry scenario then runs as a dry run
on every host that passed. A remote read in that scenario still needs
a connection, even if the local step that would prepare the host is
only planned.

## 7.4. Tags

`--tags` and `--skip-tags` select steps of the entry scenario ([execution.md](execution.md), section 11). They are options of a program, so they stand before or after the path ([tool.md](tool.md), section "Tags").
- The steps of the wrapper are outside the selection. The check of the hosts is always performed, and so is the step that fails the run for a host that failed the check.
- The selection starts in the entry scenario and is the same on every host. The tags of the run are those of the entry scenario and of the modules that it invokes.
- A selection that cannot run ends the run before the check: no host is contacted (execution.md, section 11.6).
- `--list-tags` prints the tags of the entry scenario. It reads no inventory and contacts no host.
- If the output of the entry scenario reads a step that the selection leaves out, the entry scenario has no output, and neither has the run (execution.md, section 11.5).

---

# 8. Files of Ansible

A tool can take a playbook, a role or a file of tasks of Ansible as the entry ([tool.md](tool.md#files-of-ansible-as-the-entry)). This section says what is different in a run of such an entry over an inventory. A tool that takes no such entry does not need it.

A playbook run through the wrapper defaults to `lazy` (section 5.6).
The command line and the project can override the default in the
same order as for a native scenario. The rule applies with either
kind of inventory. It grants no permission to run a host locally.

- A remote play with work gathers facts at its start unless the play
  turns gathering off. The conversion includes a `facts` step even
  if no task reads its result. One read serves both purposes. A
  failure to connect here precedes even a delegated task. This rule
  does not add a play that has no work ([tool.md](tool.md#files-of-ansible-as-the-entry)).
- With `gather_facts: false`, the play has no implicit remote step.
  A task delegated to the controller can prepare the target before the
  first SSH operation. A play with only such tasks can complete without
  contacting the target. A value of `gather_facts` that cannot be
  determined at conversion is reported and the play cannot run as is.
- When `convert` writes a playbook for this wrapper, it writes
  `inventory.connect: lazy` in the project manifest of the output.
  Keep the manifest with the converted files. The setting is the
  default for the whole output project. A role on its own does not
  select the connection mode of its caller. A one-host batch with
  an explicit `Inventory` parameter still manages its own sessions.

## 8.1. An inventory of Ansible

`--inventory` then also takes an inventory of Ansible. The run is the one with the inventory file that `convert` writes for it, together with the files of `group_vars/` and `host_vars/` next to the inventory and next to the playbook. The tool writes no file.

- A file is an inventory of Ansible if its name does not end with `.yml`, `.yaml` or `.json`, or if it is a mapping of groups: a mapping without the key `hosts` in which a value has one of the keys `hosts`, `children` and `vars`. Every other file, and standard input, is an inventory file of section 2.
- The variables of the hosts decide the types of the parameters, as in `convert`.
- A place that `convert` reports as not converted is an error of the command line (status 2) with its line, and nothing runs. `ansible.accept` ([project.md](project.md), section 2.5) accepts the places of a file of the project.
- A value under the tag `!vault` is a secret of the entry scenario. It has one value for all hosts, from the sources of [secrets.md](secrets.md), section 8.
- A program that writes an inventory, and a directory of inventories, are errors of the command line (status 2).
- Where section 7.2 gives an error the position of a value or of a host in the inventory file, it is the line of the value or of the host in the file of Ansible. The column is 1.

An inventory file of section 2 has no `group_vars/` and no `host_vars/`. If one of these directories stands next to the playbook, such a run is an error of the command line (status 2), because it would leave out their values.

## 8.2. The hosts of a play

`hosts` of the play selects from the inventory before `--limit`, and `--limit` selects from these hosts. It is a list of entries that `,` or `:` separate:

| Entry | Meaning |
|---|---|
| The name of a host or of a group | Selects that host, or every host of the group |
| `all`, `*` | Selects every host |
| `!name` | Excludes the host, or every host of the group |
| `&name` | Keeps only hosts that are also this host, or in this group |

- The order of the entries plays no part: the selected hosts are those of the entries that select, without those that an `&` does not keep and an `!` excludes. Without an entry that selects, the others apply to every host.
- An entry whose name the inventory does not have selects, keeps or excludes no host. The tool says so on standard error, and the run goes on, as with Ansible.
- An address with a port, a pattern with a wildcard in it, a regular expression, an index such as `web[0]` and an expression are errors of the command line of `run` (status 2), with the line of `hosts`.
- A host that `hosts` does not select is not a host of the run. `--limit` can name it, and selects nothing with it.

For [one host per batch](tool.md#one-host-per-batch), the entry takes the selected inventory of section 4. The generated group visits the surviving hosts in the original order of the play. The ordinary order of `Inventory.hosts` stays ascending by name. As for any entry with a parameter of type `Inventory`, the options that configure the wrapper do not apply. This group opens sessions as it reaches the hosts, without the wrapper's separate pass over them.

## 8.3. become

A task with `become: true`, its own or that of its play, works through `sudo` over the session of its host. The options of section 6 mean this for such an entry. A rule about a play holds for every play of the playbook:

- `--ask-become-password` needs no `--become` if the play or one of its tasks has `become: true`. The run then has the `sudo` session of the wrapper as with `--become`, and it takes the password. The `sudo` of a task works through it, as root, and needs none. Without `--become`, a task without `become: true` would then work as root too, which is an error of the command line (status 2), with the line of the task.
- With `--become`, a task with `become: false` would work as root. This is an error of the command line (status 2), with the line of the task.
- `--become-user` with a playbook in which a play or a task has `become: true` is an error of the command line (status 2), because the `sudo` of the task would start from another user than root.
- In an inventory of Ansible, `ansible_become`, `ansible_become_user` and a password win over the playbook, for one host. The run has one answer for all hosts, so such a variable is an error of the command line (status 2) with its line, except where the options of the run say the same: `ansible_become` with a true value and `--become`, `ansible_become_user` with the user of `--become-user`, or `root` without that option, and a password with `--ask-password` or `--ask-become-password`. So `ansible_become` with a false value is always an error.

## 8.4. Several plays

The entry scenario of a playbook with several plays runs the plays in their order ([tool.md](tool.md#files-of-ansible-as-the-entry)). Its run over an inventory is one run, with one record and one list of the hosts. The hosts of the run are those of all plays together, and `--limit` selects from them.

- **A local play** works on the machine that runs the tool, once for each of its hosts, and opens no session. A play with `hosts: localhost` has the host `localhost`. If the inventory does not name it, the host has the variables that Ansible gives it, those of the group `all`, of `group_vars/all` and of `host_vars/localhost`, and an entry `all` or `*` of another play does not select it. With an inventory file of Runcil, which has all variables in itself, it has no variables and no groups. As with Ansible, `--limit` has to select it, or the play does not run. If `hosts` has the name `127.0.0.1` or `::1`, that is the name of the host.
- **The check** comes once, before the first play, for all hosts. It binds the parameters of every play that has the host. With eager connections it also opens the session of each host that has a play which is not local. So a value that is missing for the last play is found before the first play changes a host in either mode. A host needs the parameters of its own plays only.
- **The plays.** Each play runs on those of its hosts that passed the check and did not fail in an earlier play, `--forks` at a time.
- **Failures.** `--max-failures` holds for the whole run: the hosts that failed the check and those that failed in a play count together. While fewer hosts have failed, a host that failed is left out of the later plays, and the others go on. When the limit is reached, no further host starts, and no later play runs. So with the default, 1, a play on which a host failed is the last one, and with a number above that of the hosts the run goes on with every host that did not fail, as with Ansible. A run in which a host failed fails at its end.
- **become.** The `sudo` session of `--become` and `--ask-become-password` is one of the hosts. The password is for the hosts too, and `sudo` on the machine that runs the tool does not get it. A task of a local play with `become: true` needs a `sudo` there that asks for no password. Otherwise the task fails with `RCL5305`, and the check does not find this before the first play. With `--become`, a task of a local play that has no `become`, its own or that of the play, is therefore an error of the command line (status 2), with the line of the task.

The wrapper of section 5.2 has these lines for a playbook with the plays `site-1`, for hosts, and `site-2`, which is local:

```rcl
import "./site-1.rcl" as play1
import "./site-2.rcl" as play2

param plays: list[list[string]]
param names1: list[string]
param names2: list[string]

group "Check the hosts" as checked:
    each: h in inventory.hosts
    concurrency: parallel
    policy.allowFail: true

    values:
        args1: bind[play1.Args](merge(pick(h.vars, names1), pick(given, names1))) if h.name in plays[0] else null
        args2: bind[play2.Args](merge(pick(h.vars, names2), pick(given, names2))) if h.name in plays[1] else null

    sessions:
        remote: ssh:
            host: h.address ?? h.name

    on: remote

    steps:
        fs.stat "/":
            when: args1 != null

    outputs:
        host: h
        args1: args1
        args2: args2

group "Run on the hosts" as ran1:
    each: c in ready
    when: c.args1 != null
    concurrency: parallel
    maxFailures: max(1, failureLimit - failed)
    policy.allowFail: true

    sessions:
        remote: ssh:
            host: c.host.address ?? c.host.name

    on: remote

    steps:
        play1:
            forward c.args1

values:
    ready1: collect
        each: i, c in ready
        when: not ran1.iterations[i].failed
        item: c
    failed1: failed + len(ready) - len(ready1)

group "Run on the hosts" as ran2:
    each: c in ready1
    when: c.args2 != null
    concurrency: parallel
    maxFailures: max(1, failureLimit - failed1)
    policy.allowFail: true

    steps:
        play2:
            forward c.args2

values:
    ready2: collect
        each: i, c in ready1
        when: not ran2.iterations[i].failed
        item: c
    failed2: failed1 + len(ready1) - len(ready2)

fail "Hosts failed":
    when: failed2 > 0
```

The other settings of the sessions, `sudo` and the secrets are those of section 5. So with the session `root` the check and every group of a play for hosts have `on: root`, and the check finds a host whose `sudo` refuses. The group of a local play has no session and no `on`. `plays` has the names of the hosts of each play, and `names1` the names of the parameters of the first play. A group whose hosts are not all in its play skips the others, and a skipped iteration is no part of the play.

Section 7 reads like this for several plays:

- An outcome belongs to a host and not to a play. The first of these rules that fits decides.
- A host is failed if one of its plays failed there, whatever the earlier ones did.
- A host is not started if one of its plays did not start there, although an earlier one can have changed it.
- A host is changed if one of its plays changed it, and else unchanged.
- The value for `--limit` has every host that is not done. A second run begins with the first play again.

---

# 9. Diagnostics

| Situation | Code | Position |
|---|---|---|
| A second parameter of the type `Inventory` in the entry scenario | `RCL2211` | The name of the second parameter |
| A value of the inventory file that does not fit, a number where a string is expected | `RCL6103` | The value in the file |
| A value of `vars` that does not fit its parameter, a parameter that gets no value | `RCL6103` | Section 7.2 |
| A host whose system is not that of the profile of the hosts (section 5.5) | `RCL5307` | Section 7.2: the name of the host |

An error of the file or of the selection ends the tool with the status 2 before anything runs (sections 2.5 and 3).

---

# 10. Conformance cases

A run case and a tool case can have the key `inventory`:

| Key | Meaning |
|---|---|
| `inventory` | The inventory file: `name`, the name of the file, and `text`, its content. The file is in the working directory of the run, and `options` of a run case, or `argv` of a tool case, names it with `--inventory=name` |

- A tool case with `inventory` tests the selection: `args` holds the value that the parameter of the type `Inventory` receives.
- A run case whose entry scenario has a parameter of the type `Inventory` runs as every run case does, with the options of the case.
- A run case whose entry scenario has no such parameter runs through the wrapper, as `runcil run` does with the options of the case. The options of sections 3 and 6 stand before the path of the scenario, and the others after it. Its `machines` are the hosts of the file. In `calls`, the invocation of the entry scenario is an entry with `module: main.rcl`, and the steps of `main.rcl` have no `file`. The `fail` step of the wrapper has no entry. The error of a failed case has the position of section 7.2, with `file` set to the name of the inventory file for a failure of the check.
