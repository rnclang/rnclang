# Jinja2 of playbooks and roles

This document answers [#446](https://github.com/rnclang/rnclang/issues/446): how the Jinja2 of real playbooks and roles gets into a Runcil program. It is a decision with its measurements. The rules for the converter are in the documentation of rnclang/runcil.

## 1. Result

- Runcil translates Jinja2 at build time, as before. A program has no engine for Jinja2.
- The translation gets the forms that real templates use most: `set`, the options of the line `#jinja2:`, loops over the keys and values of a mapping, `to_nice_json` and `to_nice_yaml`, and macros and included files with a fixed name. They are in rnclang/runcil [#684](https://github.com/rnclang/runcil/issues/684), [#685](https://github.com/rnclang/runcil/issues/685), [#686](https://github.com/rnclang/runcil/issues/686) and [#687](https://github.com/rnclang/runcil/issues/687).
- A form that is not translated is reported with its line and the reason, as today.
- An engine stays possible for what is left. Section 6 says when the question comes up again.

The reason in one sentence: only 1 of 669 public roles is held back by its templates alone, so an engine for templates would make almost no further role work.

## 2. What was measured

20 public projects, cloned on 2026-12-25 without their history:

| Project | Commit | | Project | Commit |
|---|---|---|---|---|
| ceph/ceph-ansible | c1d682b | | nginxinc/ansible-role-nginx | 157e0e9 |
| confluentinc/cp-ansible | 99cd02c | | Oefenweb/ansible-postfix | cb0c7ac |
| debops/debops | 7077064 | | openstack/kolla-ansible | cbaea7c |
| dev-sec/ansible-collection-hardening | 184fb41 | | prometheus-community/ansible | c4fee76 |
| elastic/ansible-elasticsearch | af05c64 | | roots/trellis | d9b5cff |
| grafana/grafana-ansible-collection | e312340 | | spantaleev/matrix-docker-ansible-deploy | 530b653 |
| k3s-io/k3s-ansible | 35b8e14 | | splunk/splunk-ansible | f9b06ab |
| kubernetes-sigs/kubespray | e74e4b5 | | trailofbits/algo | eac969f |
| linux-system-roles/network | 0ecc450 | | vitabaks/autobase | 39e5680 |
| netbox-community/ansible_modules | d6c7b35 | | willshersystems/ansible-sshd | 8606929 |

They have 2112 files `*.j2` and 669 roles with a `tasks/main.yml`. 2004 of the files belong to the `templates` of 492 roles, 5 of them without that file. Four projects have 82 % of these files: debops, kolla-ansible, kubespray and matrix-docker-ansible-deploy. So a form that one of them likes looks more frequent than it is, and the tables name the number of projects too.

The converter was that of rnclang/runcil at `3b2f323`, the engine MiniJinja 3.1.0, and Ansible was ansible-core 2.22.0 with Jinja2 3.1.6.

### Forms

| Form | Files | Projects |
|---|---|---|
| `if` | 1132 | 17 |
| `for` | 721 | 17 |
| `set` | 414 | 11 |
| `x if c else y` | 327 | 13 |
| `for` with two names | 222 | 13 |
| `macro` | 72 | 6 |
| `import`, `from … import` | 16 | 1 |
| `extends`, `block` | 14 | 2 |
| `namespace` | 9 | 3 |
| `include` | 6 | 2 |
| `lookup`, `query` | 53 | 5 |
| `append`, `update`, `extend`, `pop` | 191 | 5 |

The sample of the issue had no macro, no `set` and no `include`. In larger projects they exist.

### The translation

Each template was converted alone, with the variables of its role. 818 of 2004 are translated (41 %). The converter gives one reason for each template that it does not translate. The first reasons of the other 1186:

| First reason | Files |
|---|---|
| `set` | 323 |
| A fact that the converter does not know | 170 |
| The options of the line `#jinja2:` | 142 |
| `for` with several names | 111 |
| A value whose type the converter does not know | 74 |
| `item`, which only the task has. This is an artifact of the measurement | 70 |
| `macro`, `call`, `import` | 65 |
| A filter | 65 |
| A filter of a collection or of the project itself | 43 |
| `groups`, `hostvars` and other hosts | 31 |
| Everything else | 92 |

A template can have further reasons behind the first one. So all forms were also counted in the syntax trees. By syntax alone 1093 of 2004 need nothing that the converter lacks (55 %). With the forms of the four issues it would be 73 %. The distance between 55 % and 41 % is facts, types and undefined values, which no syntax tree shows.

### The engine

By syntax MiniJinja takes 1196 of 2004 templates (60 %) without additions, and 1574 (79 %) with a layer of 20 filters and 4 tests of Ansible. The rest needs YAML in the layout of Ansible, lists that change, lookups, and filters that the projects have written in Python.

To compare the bytes, Ansible itself rendered the templates, with the variables of the role and of the project, and the facts of a Debian server. Lookups were off, and no plugin of a project was loaded. Ansible rendered 912. For the others a variable was missing (543), a filter or a test of a project (428), a lookup (58), or something else (63).

| MiniJinja for these 912 | Same bytes | Other line feeds or spaces | Error |
|---|---|---|---|
| Without additions | 763 | 47 | 102 |
| With the layer | 824 (90 %) | 17 | 71 |

62 of the 71 errors are undefined values. Ansible accepts `item.name is defined` if `item` itself is undefined, and MiniJinja does not in its strict mode. In its lenient mode 874 are the same, but an undefined value then prints nothing, where Ansible stops.

The converter translates 599 of the same 912. 592 are in both groups, 232 only in that of the engine, 7 only in that of the converter, and 81 in neither.

One limit of this comparison: the variables are the defaults of the roles. Many of them are empty lists, so branches of the templates were not reached.

### The roles

| Roles | With templates | Without |
|---|---|---|
| All | 487 | 182 |
| Everything is converted | 4 | 6 |
| Only templates are reported | 1 | 0 |
| Templates and other things are reported | 208 | 2 |
| Only other things are reported | 274 | 174 |

The other things are, by the number of roles: a module that the converter does not have (353), a filter in the value of a variable (214), a fact in one (188), a default that is an empty mapping (153), `+` between values of unknown types (146), and `include_tasks` with a computed name (144). An engine for template files changes none of them.

## 3. The three ways

| | Translate | An engine | Both |
|---|---|---|---|
| Templates of the sample today | 41 % | At most 79 % by syntax, 90 % of the 912 | More than each alone |
| Roles that work in addition | Those whose other reasons are solved too | 1 | 1 |
| Expressions of tasks | The same translation | Still need the translation | Still need the translation |
| Types, `check`, positions | As in every scenario | None inside the template | None in some templates |
| Dry run with a value that is not known yet | The text is unknown if it inserts that value | The text is unknown if the template could read that value | Depends on the template |
| Secrets | The text is a secret if a value in it is one | The text is a secret if any value that the template could read is one | Depends on the template |
| Work | Each form | The layer, undefined values, YAML, values without types | All of it |

The engine needs the same values as the translation: facts, variables of the role, results of tasks. The converter knows them only after it has translated the expressions that make them. That is where most roles stop, and there an engine for files does not help.

**Taken: translate.** An engine is not taken now, for a small gain in roles and a second way of evaluation in every tool that reads a scenario.

## 4. Answers to the questions of the issue

1. **A larger sample.** Section 2.
2. **How far can the translation go?** `set`, macros, imports and includes with a fixed name, options and loops over mappings can all be translated, because the converter knows the text at build time. By syntax they are the larger part of what is missing.
3. **What stays out of reach?** Names of templates that are computed (3 files), lists that change with `append` (191 files, 5 projects), a name that a loop sets and that is read later, `namespace` (9 files), filters that a project has written in Python (154 files in debops and kolla-ansible), and `lookup` (44 files in roles). For these a person writes a parameter or a value.
4. **Does an engine solve these cases?** Partly. MiniJinja has `namespace` and computed names. It has no `append`, no lookups and no filters in Python.
5. **What does an engine need from Ansible?** The 20 filters and 4 tests of the layer, `to_yaml` and `to_nice_yaml`, undefined values that can be asked for their fields, the options of `#jinja2:`, the search path, and one rule about the end of the file: Ansible drops the last line feed and then adds as many as the source has at its end.
6. **What gets lost?** The rows about types, the dry run and secrets in section 3.
7. **Limits.** MiniJinja has a limit for the steps of a template and one for the depth of calls. A translated template has only loops over lists that exist.
8. **How does it get into a program?** Not tried, because no engine is taken. It would be an optional part of the runtime.
9. **Is Jinja2 a feature for people without Ansible?** No. A second template language has to be learned and documented, and the measurement shows no need for it.
10. **Escaping.** A template of Ansible gives the same bytes as in Ansible. Values with line feeds are in [template-values.md](template-values.md).

## 5. What works, what differs, what does not

The table for users is in `docs/convert.md` of rnclang/runcil and changes with the converter. No claim of full compatibility is made there.

## 6. When the question comes up again

After the four issues of section 1, and after the most frequent other reasons of section 2, the roles are measured again. If templates alone then hold back more than one role in twenty, an engine for the rest is worth its cost. It would be used only where a person allows it for a template, as `ansible.accept` does for a task.

## 7. Not taken

- **An engine for every template.** The checks and positions of the 818 templates that are translated today would be lost.
- **The engine as a silent fallback.** Two templates of one role would behave in two ways in a dry run and with secrets, and nobody would see which one is which.
