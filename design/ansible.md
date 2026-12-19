# Ansible as a way into Runcil

People who come to Runcil have playbooks, roles and collections. This document says how they bring them along. It is short on purpose: Ansible is a path for migration, not a goal of the language, and nothing in `spec/` depends on what is described here.

Runcil does not use Ansible. It reads the formats of Ansible and speaks the protocol of its modules by itself. The modules of `ansible.builtin` are part of Ansible, so Runcil does not call them: its own operations take their place.

## 1. Decisions

| # | Decision |
|---|---|
| 1 | Two parts, both after the MVP and below the core milestones in priority. A: a scenario calls modules of Ansible collections. B: `runcil convert` turns playbooks and roles into `.rcl` files |
| 2 | A module runs unchanged: its own Python source, in a process of its own on the target, with JSON in and JSON out. Runcil never translates or rewrites a module |
| 3 | A collection is a package ([extensions.md](extensions.md)). It is fetched by `runcil pkg`, pinned in `runcil.lock`, and not kept in git |
| 4 | There is no playbook runtime: no Jinja2 engine in a program and no variable precedence of Ansible. A playbook is converted once, and the result is a Runcil scenario that a person owns |
| 5 | A module of `ansible.builtin` is converted to a Runcil operation, or reported as not convertible. It is never called |
| 6 | A built program holds the module files that its scenario uses. The target needs Python, and the part of Ansible that every module imports |

## 2. Part A: modules of a collection as operations

```rcl
import "ansible/community.postgresql" as pg

pg.postgresql_db "app": owner: "app"
```

### 2.1. The package

- The name is `ansible/<namespace>.<collection>`. Its source is Galaxy by default; a git repository and a directory work as for every package.
- `runcil pkg add` downloads the collection, checks it against the digest that the server gives, and writes the version and the digests into `runcil.lock`. The files go into `.runcil/packages/`, and a check, a run and a build read only that directory.
- The modules are code, so `allow.ansible` of `runcil.yaml` must name the package (`RCL2108` otherwise).

### 2.2. The contract of a module

The checker makes the contract from the documentation block of the module file, when a scenario uses the module. It reads the block as text; it runs no Python.

| Documentation | Contract |
|---|---|
| An option | An argument with the same name. An alias is not a name |
| `type`: `str`, `path` | `string` |
| `int`, `float`, `bool` | `int`, `float`, `bool` |
| `list` with `elements` | `list[T]`; without `elements`, `list[any]` |
| `dict` with `suboptions` | A record; without them, `map[any]` |
| `raw`, `json` | `any` |
| No type | `string`, as the module itself treats it |
| `required`, `choices` | A required argument; the limit `enum` |
| `default` | For the help text only. Runcil sends no default; the module applies its own |
| The option `name`, else `path` | The primary argument |
| The return values | Optional fields of the result, next to `changed` and `msg`. `raw` holds the whole answer as `map[any]` |
| `check_mode` and `diff_mode` of `attributes` | What a dry run does (section 2.4) |

- An option that the documentation does not show can still be given, in the argument `extra`, a `map[any]` that is passed as it is. Documentation fragments of Ansible itself are not available, so the options that they would add go this way.
- Every argument accepts a secret. If a value of an invocation is not public, the module is told not to log, and the result of the step is not public.
- No contract can be made for a module that is not Python, that has an action plugin, or whose documentation cannot be read. Its invocation is an error of the check, `RCL2109 NoContract`.

### 2.3. A run

1. At build time `runcil` collects the module files that the scenario uses and the files of collections that they import, into one archive. It is a resource of the program, like a text resource.
2. At the first Ansible step of a session, the runtime finds Python on the machine (`python3`, then `/usr/libexec/platform-python`), makes a directory that only the user of the session can enter, and writes the archive there. The directory is removed when the session closes.
3. For each step it starts the module with Python, with the archive on the module path. The arguments go to the input of the process as JSON, in the form that a module reads when it is started alone. They are never in a file or on a command line.
4. It reads the JSON object that the module prints. `failed` is the failure `RCL5601 ModuleFailed`, with `msg`. No object is `RCL5602 ModuleBroken`, with the end of standard error. `changed`, `msg` and the return values become the result.

- The step works on its target like every operation of `host`: `local`, through `ssh`, and through `sudo`, where the module runs as the user of the session.
- A module imports `ansible.module_utils`, which belongs to Ansible. Runcil does not provide it: the Python of the machine must have it. A machine without Python, or without that package, fails the step with `RCL5103` and a message that says which of the two is missing.
- The program embeds the module files and does not look for them on the target. It then runs without a network, and it runs the versions that the lock file pins. The archive is small: the files of a few modules, compressed (estimate: 20 to 200 KB).

### 2.4. A dry run

| The documentation says | A dry run |
|---|---|
| `check_mode: full` or `partial` | Starts the module in check mode, with diff if it has `diff_mode`, and reports what it would change |
| Anything else, or nothing | Leaves the module out. Its result is unknown |

A dry run of a scenario with such steps writes the archive into the temporary directory and removes it. Nothing else is written.

## 3. Part B: `runcil convert`

```text
runcil convert site.yml -o site/
runcil convert roles/webserver -o modules/webserver/
```

It reads playbooks, roles and inventories as YAML and writes `.rcl` files, formatted. It runs nothing and evaluates nothing. It prints one line for everything that it could not convert, with the file, the line and the reason, and ends with the status 1 if there is such a line.

| Ansible | Runcil |
|---|---|
| A play, a task list | A scenario file with steps in the same order |
| A role | A directory of modules: `defaults` are parameters with defaults, `vars` are `values`, templates and files are resources |
| `name` | The caption of the step |
| `when`, `loop` and `with_items`, `register` | `when`, `each`, `as` |
| `notify` and handlers | `notify` and `handler` |
| `block`, `rescue`, `always` | A group with hooks |
| `become`, `become_user` | A `sudo` session |
| `ignore_errors`, `failed_when`, `changed_when`, `retries`, `delay`, `until` | Policies |
| `tags` | A `bool` parameter for each tag |
| `apt`, `dnf`, `yum`, `package` | `package` |
| `service`, `systemd` | `service`, `service.restart`, `service.reload` |
| `copy`, `template`, `file`, `lineinfile`, `blockinfile` | `file`, `directory`, `link`, `file.line`, `file.block` |
| `command`, `shell`, `stat`, `debug`, `fail`, `pause`, `set_fact` | `exec`, `sh`, `fs.stat`, `message`, `fail`, `sleep`, `values` |
| `user`, `group`, `get_url`, `uri` | `user`, `user.group`, `net.download`, `http.*` |
| Another module of `ansible.builtin`, or an option that the Runcil operation does not have | Reported |
| A module of another collection | A call through part A |
| An inventory in the INI or YAML form | The inventory file of `inventory.md` |

**Expressions.** A Jinja2 expression is translated when it uses only names, literals, comparison and boolean operators, `+`, `-`, `*`, `/`, `~`, `x if c else y`, the tests `defined`, `none`, `changed`, `failed` and `succeeded`, and a fixed list of filters that have a Runcil function: `default`, `lower`, `upper`, `trim`, `replace`, `join`, `split`, `length`, `first`, `last`, `int`, `string`, `bool`, `to_json`, `from_json`, `to_yaml`, `from_yaml`, `b64encode`, `b64decode`, `basename`, `dirname`, `unique`, `sort`, `regex_replace`, `regex_search`. A template file is converted if it has only such expressions, `if` and `for`. Everything else is reported.

**A task that is not converted** becomes the step `fail "Not converted: <reason> (<file>:<line>)"`, with its YAML as a comment above it. So the result passes `runcil check`, runs up to that place, and cannot pass over a step in silence.

**Variables.** A variable that no play, role or task of the input defines becomes a parameter of the scenario. The converter does not copy the precedence rules of Ansible: role defaults, role and play variables and inventory variables are converted, and a playbook that depends on more than these is reported.

Not converted, and reported: `async` and `poll`, `delegate_to` another host, `run_once`, `serial`, strategies, `add_host` and `group_by`, lookups, plugins of every kind, includes with a computed name, and values under `!vault`.

## 4. Order of work

Seven issues with the label `migration`, after the MVP ([plan.md](plan.md)). Part A needs packages (milestone 9) and sessions (milestone 7). Part B needs part A only for tasks of other collections.
