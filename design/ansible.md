# Ansible as a way into Runcil

People who come to Runcil have playbooks and roles. This document says what Runcil does for them. It is short on purpose: Ansible is a path for migration, not a goal of the language, and nothing in `spec/` depends on what is described here.

Runcil does not use Ansible, and it runs no Python: not on the machine of the operator, and not on a target. This is the owner's decision. Runcil reads the playbook format by itself, and it covers the most common tasks of Ansible with its own operations.

## 1. Decisions

| # | Decision |
|---|---|
| 1 | No Python, on no machine. A module of Ansible is never run, also not one of a collection |
| 2 | The most common scenarios of Ansible are covered by operations of Runcil. Section 2 lists this basic subset. It was chosen by how common a task is, not to be complete |
| 3 | `runcil convert` turns playbooks and roles of that subset into `.rcl` files. What is outside the subset is reported with its place. It is never run |
| 4 | There is no playbook runtime: no Jinja2 engine in a program ([jinja2.md](jinja2.md) has the reasons and the measurements), and no variable precedence of Ansible. A playbook is converted once, and the result is a Runcil scenario that a person owns. A later way reads playbooks and roles at build time, with the same converter and without files in the project ([ansible-direct.md](ansible-direct.md)) |
| 5 | What the subset does not cover is a package: Runcil modules around the programs of a machine today, and an LLVM extension later ([extensions.md](extensions.md)) |
| 6 | The converter comes after the MVP, as three issues with the label `migration`. The operations of section 2 are part of the core plan |

## 2. The basic subset

| Task in Ansible | Runcil | When |
|---|---|---|
| `apt`, `dnf`, `yum`, `package` | `package`, `package.upgrade` | MVP |
| `service`, `systemd` | `service`, `service.restart`, `service.reload`, `systemd.reload` | MVP |
| `copy`, `template` | `file`, with a value, a resource or a template as its content | MVP |
| `file` | `file`, `directory`, `link` | MVP |
| `lineinfile`, `blockinfile` | `file.line`, `file.block` | MVP |
| `command`, `shell` | `exec`, `sh`, `probe` | MVP |
| `user`, `group`, `authorized_key` | `user`, `user.group`, `openssh.authorizedKey` | MVP |
| `stat`, `slurp` | `fs.stat`, `fs.read` for text or `fs.bytes` for binary data | MVP |
| `debug`, `fail`, `pause`, `set_fact` | `message`, `fail`, `sleep`, `values` | MVP |
| `apt_repository`, `apt_key`, `yum_repository` | `apt.repository`, `apt.key`, `yum.repository` | MVP |
| `setup`, `reboot` | `facts`, `reboot` | MVP |
| `get_url`, `uri` | `net.download`, `http.*` | Milestone 8 |
| `when`, `loop`, `register`, `notify` and handlers, `block` with `rescue` and `always`, `become`, `ignore_errors`, `failed_when`, `changed_when`, `retries` | The language: `when`, `each`, `as`, `notify`, groups with hooks, `sudo` sessions, policies | MVP |
| Inventories, groups, `--limit`, `--check`, `--diff` | The tool ([ansible-coverage.md](ansible-coverage.md)) | MVP |

- The list is a judgment: the modules that public roles and the real tasks behind [ansible-coverage.md](ansible-coverage.md) use most. It was not measured. The last converter issue counts the modules of a set of public roles and reports what the list misses.
- Not in the subset: archives, `git`, scheduled jobs, mounts, kernel settings, firewalls, `pip`, `synchronize`, clouds, containers, databases, Windows and network devices. [ansible-coverage.md](ansible-coverage.md) says for each whether a standard package is planned.

## 3. `runcil convert`

```text
runcil convert site.yml -o site/
runcil convert roles/webserver -o modules/webserver/
```

[spec/tool.md](../spec/tool.md#convert), section "convert", fixes the command line, the report and the exit status, and `conformance/convert/` holds its cases. It reads playbooks, roles and inventories as YAML and writes `.rcl` files, formatted. It runs nothing and evaluates nothing. It prints one line for everything that it could not convert, with the file, the line and the reason, and ends with the status 1 if there is such a line.

| Ansible | Runcil |
|---|---|
| A play, a task list | A scenario file with steps in the same order |
| A role | A directory of modules: `defaults` are parameters with defaults, `vars` are `values`, templates and files are resources |
| `name` | The title of the step |
| A task with a module of section 2 | The operation of the table, with a fixed mapping of its options |
| A task with another module, or with an option that the operation does not have | Reported |
| `tags` | `@tags` before the step, the group or the module invocation, and `@unit.tags` for a play ([tags.md](tags.md), section 7). No parameter and no `when` is written for a tag |
| An inventory in the INI or YAML form | The inventory file of `inventory.md` |

**Expressions.** A Jinja2 expression is translated when it uses only names, literals, comparison and boolean operators, `+`, `-`, `*`, `/`, `~`, `x if c else y`, the tests `defined`, `none`, `changed`, `failed` and `succeeded`, and a fixed list of filters that have a Runcil function: `default`, `lower`, `upper`, `trim`, `replace`, `join`, `split`, `length`, `first`, `last`, `int`, `string`, `bool`, `to_json`, `from_json`, `to_yaml`, `from_yaml`, `b64encode`, `b64decode`, `basename`, `dirname`, `unique`, `sort`, `regex_replace`, `regex_search`. A template file is converted if it has only such expressions, `if` and `for`. Everything else is reported.

**A task that is not converted** becomes the step `fail "Not converted: <reason> (<file>:<line>)"`, with its YAML as a comment above it. So the result passes `runcil check`, runs up to that place, and cannot pass over a step in silence.

**Variables.** A variable that no play, role or task of the input defines becomes a parameter of the scenario. The converter does not copy the precedence rules of Ansible: role defaults, role and play variables and inventory variables are converted, and a playbook that depends on more than these is reported.

Not converted, and reported: `async` and `poll`, `delegate_to` another host, `run_once`, `serial`, strategies, `add_host` and `group_by`, lookups, plugins of every kind, includes with a computed name, and values under `!vault`.

## 4. Beyond the subset

A task that has no operation is not a reason to run Python. There are two ways, and both are packages:

- Runcil modules around the programs of the machine: `psql`, `docker`, `kubectl`, `git`. This works today, and it is how the standard packages are written.
- An LLVM extension, for an operation that needs a library: code that is linked into the program, for each target. It is a proposal for later ([extensions.md](extensions.md), section 4).
