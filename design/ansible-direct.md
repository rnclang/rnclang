# Playbooks and roles without conversion

This document answers [rnclang/rnclang#411](https://github.com/rnclang/rnclang/issues/411): how a person runs a playbook as it is, and imports a role into a scenario, without `runcil convert` and without generated files in the project. The rules are in [spec/tool.md](../spec/tool.md#files-of-ansible-in-an-import), for an import and for the entry of a command, and in [spec/inventory.md](../spec/inventory.md), section 8.

Decision 1 of [ansible.md](ansible.md) stays: no Python on any machine, and no module of Ansible is run.

## 1. Result

```rcl
import "./roles/web" as web

param port: int = 8080

web:
    web_port: port
```

```sh
runcil run --inventory hosts site.yml --domain example.com
```

The compiler reads the YAML files with the converter, in memory, and then checks and builds the result like any other source. One rule holds for all that follows:

> A YAML file means exactly the source that `runcil convert` writes for it.

So there is one translation and not two. `runcil convert` takes a role, a file of tasks and a playbook, the same paths as here. `runcil convert` shows what a role means, the tests of the converter are the tests of this feature, and a person who outgrows it converts the role, changes one path, and goes on.

The program has no Jinja2 engine, no YAML of the playbook and no precedence rules of Ansible. `--dry-run`, the events, the record and `--tags` work as in every scenario.

## 2. What a path names

| Path | Meaning |
|---|---|
| A directory with `tasks/main.yml` (or `main.yaml`, `main`) | A role |
| A file with the extension `.yml` or `.yaml` that holds a list of tasks | A file of tasks |
| A file with one of these extensions that holds a list of plays | A playbook |

- `import` takes a role and a file of tasks. A playbook has hosts of its own, so it is only the entry of `run`, `build` and `check`. An import of a playbook is an error at the path.
- No new word is needed. Today an `import` of a directory is an error, and an `import` of a `.yml` file is read as source of the language. The second rule changes: "a source file always has the syntax of this language, whatever its name" gets this one exception.
- Without `as`, the alias is the last part of the path without its extension. `geerlingguy.docker` is no identifier, so its alias must be written, as section 39.7 of the language says for every import.
- The rules for local paths hold: the path starts with `./` or `../`, and every file that the role reads lies inside the root of the project. A role of a collection or of Galaxy is not fetched. A person puts it into the project.

## 3. Tasks outside the subset

`runcil convert` writes a step `fail` in the place of a task that it cannot convert, and a person reads the report. Here nobody reads the generated source, so the default is strict:

- Each such task is an error of the build, with the file, the line and the reason of the report. All of them are reported at once. No step runs.
- The same holds for a value that is reported.

Many gaps stand in files for another system: `setup-RedHat.yml` in a role that a person runs on Debian. The project can accept the gaps of a file by its name:

```yaml
ansible:
  accept:
    - roles/redis/tasks/setup-Archlinux.yml
```

A gap in an accepted file stays the step `fail`. A run that reaches it stops there with the reason. A name that has no gap is an error of the project, so the list cannot get old in silence.

The list names files and not lines, because the line numbers of a role change with each new version. It has no wildcard, and there is no option that accepts everything: a playbook that stops in the middle leaves a machine half configured, and that must be a choice for a place that a person looked at.

## 4. Notes

The converter also writes notes: places that are converted, and where the result differs from Ansible in a detail. They are advice, so `runcil lint` reports them, with the position in the YAML file. `run`, `build` and `check` print one line with their number if there are any.

A difference that changes what happens on a machine is not a note. It is a gap, or a defect of the converter.

## 5. Variables

| Ansible | Here |
|---|---|
| `defaults/main.yml` of a role | Parameters with defaults. Their types come from the values |
| `vars/main.yml` of a role | Values. The caller cannot set them, as in the converted module |
| A variable that the role reads and does not define | A required parameter. Its type comes from its use, as in the converter |
| `vars` of a play | Values of the scenario |
| `group_vars`, `host_vars` and variables of the inventory | Only for a playbook, through the inventory (section 6) |
| Extra variables, `-e` | The arguments of the scenario: `--web-port 9090`, `--args-file` |
| `set_fact` and `register` inside a role | Not visible to the caller |

A module keeps its names. A role that reads a fact which another role sets has it as a required parameter here, and the caller has to give it.

## 6. A playbook as the entry

- One play is one module. The hosts of the play select from the inventory, and `--limit` selects from these.
- Without `--inventory`, `run` performs only a play for `localhost` or with `connection: local`. A playbook for servers must not change the machine of a person who only forgot the option.
- `--inventory` takes a Runcil inventory. If the entry is a playbook, it also takes an inventory of Ansible in the INI or YAML form, with the `group_vars` and `host_vars` next to it and next to the playbook. A program that writes an inventory is not run.
- `become: true` of a play is part of the playbook, so `--become` is not needed. The steps keep their `sudo`. `--ask-become-password` works for such a play too: the wrapper opens a session through `sudo` with the password, and the `sudo` of a step starts from root and needs none. The price is a second `sudo` for each session. The other way, a play that is converted for a target that is root already, gives two translations of one playbook. Two forms would work as another user than in Ansible, so they are errors: `--become` with a task that has `become: false`, and `--become-user` for a playbook that has `become`. The connection takes the options of a run over an inventory.
- A value under `!vault` is a secret without a value. The run takes it from the sources of secrets like every other secret. Runcil does not decrypt a vault in the first version. The converter declares the secret already, and reports the value because it is lost. Here the value has another source, so this line is a note and not a gap, and the run fails before its first step if no source has the secret. The same holds for an imported role: the invocation binds the secret.
- A local play has no inventory, and Ansible still gives it `group_vars/all` and `host_vars/localhost` (or the file with the name that `hosts` has for this machine). A play with `connection: local` for hosts of other names gets `group_vars/all` only, and a file for one of these names is an error ([spec/tool.md](../spec/tool.md)). `run` reads them. `build` cannot: a program on another machine would have the values of this one.
- Several plays run in their order, each over its own hosts ([spec/inventory.md](../spec/inventory.md), section 8.4). The wrapper imports every play and has a group for each. The check of the hosts comes once, before the first play, and binds the parameters of all plays, so a value that the last play misses is found before anything changes.
- **A failed host ends the run after its play.** Ansible goes on with the hosts that are left. Without an option it makes no difference to a run of one play: the first failure already stops new hosts here. For several plays the later ones often need the earlier ones, such as a web server that needs its database. The list at the end has the value for `--limit`. Going on would need a loop that tolerates failures and still stops at a limit, and the language has none.
- **What a play sets is not visible in the next one.** Ansible keeps the facts and the registered results of a host for the whole run. A module has its own values, and the converter would have to pass such a value from play to play for each host. A later play that reads one before a task of its own has set it is an error at its line. It must not become an option, because nobody would know why the run asks for it.
- **A local play among the others** works on the machine of the tool, for each of its hosts. With `hosts: localhost` this is a host of the run with that name. A play with `connection: local` for other hosts keeps their names. Playbooks have such plays before or after the work on the servers, so a stage without them would refuse many.

## 7. The edge of an imported role

| | Rule |
|---|---|
| Session | The invocation decides where the role runs, as for every module: `web`, or `remote.web` |
| `become` | As in the converted module: a task with `become: true` uses `sudo` over that session. A role that expects `become` from its play is invoked through one: `sudo.web` |
| Tags | The tags of the invocation pass down to the tasks. Tags of the tasks work with `--tags` |
| Handlers | The handlers of a role belong to it and run at its end. A `notify` of a handler that the role does not have is an error |
| Dependencies in `meta/main.yml` | Roles next to this one, imported in the same way. A role that is not in the project is an error at its line |
| Files and templates | Resources of the generated module, with the search order of Ansible |

In Ansible the handlers of all roles run once, after the last role. Here the handlers of each role run at the end of the role. Two roles that restart the same service restart it twice.

## 8. Positions, commands and versions

- **Positions.** The converter keeps the YAML file and line of each step, value and condition. Errors, events, frames and the record name these and never a generated line. An error of the check in generated source has the YAML line too, and the message says that it is about the source of `runcil convert`. If no person could have caused it, it is a defect of the converter.
- **The record.** `program.files` has the digests of the YAML files, because they are what the program was built from.
- **Commands.** `run`, `build`, `check`, `lint` and `doc` accept a role, a file of tasks or a playbook. `doc` shows the parameters of a role. `fmt` and `test` do not read YAML. A directory given to `check` still means the `.rcl` files below it, unless it is a role. One rule for all commands is simpler than a table of commands and inputs, and a role alone is a scenario like every other.
- **Versions.** A newer `runcil` can translate a role in another way. The project does not pin a version of the converter: that would keep old translations in the tool for ever. The release notes list each change of a translation, and a person who needs a fixed text converts the role.

## 9. Coverage and stages

The measurement in the issue decides the order. The converter was run on 33 public roles. 279 tasks became a step `fail`, and a run on Debian 12 can reach about 236 of them. One role had none. With the strict rule of section 3, almost no public role would build today.

23 of the 33 roles have one to six such steps, and the same reasons come back in many of them. So the coverage grows first, and it helps `runcil convert` at the same time:

| Stage | Content |
|---|---|
| 1 | The most common gaps: fields of a result, a `src` that is not literal, `enablerepo`, `ansible_check_mode`, `ansible_service_mgr`, the test `version`, `no_log`. Measure again |
| 2 | `runcil convert` of a file of tasks. `import` of a role and of a file of tasks, with positions, the strict rule and `ansible.accept` |
| 3 | A playbook with one play, a role and a file of tasks as the path of `run`, `build`, `check`, `lint` and `doc`, with an inventory of Ansible |
| 4 | Several plays in one run, with `import_playbook` |

Modules outside the subset (`pip`, `sysctl`, `cron`, `mount`, `timezone`, `ini_file`, `unarchive`) need an operation or a package of Runcil. They follow the plan of [ansible-coverage.md](ansible-coverage.md), and this design does not wait for them.

Stage 2 starts when a third of the measured roles builds on one system, with `ansible.accept` for the files of the others.

An error of the converter that changes the meaning of a task weighs more here than in `runcil convert`. So stage 2 has two more conditions: no such error is known and open, and the comparison of converted playbooks with Ansible, which people run by hand today, is a script in the repository of the tool.

## 10. What was considered

- **An interpreter for playbooks in the program.** It needs a Jinja2 engine, the precedence of Ansible and values without types. No check before the run would be left. [jinja2.md](jinja2.md) has the measurements for an engine.
- **Running `ansible-playbook` as an operation.** It needs Python, which decision 1 excludes. A person can still write `local.exec "ansible-playbook site.yml"`. For Runcil this is one step without a dry run.
- **`runcil convert --update`, with generated files in the project.** It shows every change in a review. The owner asked for a way without generated files. `runcil convert` stays for those who want them.
- **A word in the import, such as `import ansible "./roles/web"`.** It says nothing that the path does not say.
- **Gaps as warnings.** The run would stop in the middle, on a machine that is half configured.

## 11. What changes in the other documents

- [ansible.md](ansible.md), decisions 3 and 4, and [ansible-coverage.md](ansible-coverage.md), section 17: with this document.
- [spec/language.md](../spec/language.md), section 13.2, [spec/tool.md](../spec/tool.md), [spec/project.md](../spec/project.md) with the key `ansible`, and [spec/inventory.md](../spec/inventory.md): with the stage that needs them, together with conformance cases. Like `convert`, the feature is optional for a tool.
