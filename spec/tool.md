# The commands of a tool and the command line of a scenario

This document is normative for tools. It belongs to [language.md](language.md), language version 1.

A tool checks, formats, tests and runs scenarios. This document defines the commands that every tool has, and the command line that a scenario has by its parameters.

A scenario declares its parameters with a name, a written or inferred type, an optional default and a documentation comment. Use the same type for argument validation, help and documentation in both forms ([language.md](language.md#61-parameter-declarations), section 6.1). That is all a command line needs. The options of the command line follow from these declarations, so that `run` and a program that a tool builds from the scenario accept the same arguments and print the same help, with no extra work by the author.

## Scope of this part

The text is written in parts. This part has the commands `run`, `check`, `test`, `doc`, `fmt`, `version` and `history`, the optional command `convert`, the project, the command line of a scenario, what a tool writes, dry runs, tags, the record of a run, the exit statuses, cancellation, the handlers that a run left, and as an optional part runs on a remote machine. [secrets.md](secrets.md), section 8, says where a tool and a program get the values of secrets, and [inventory.md](inventory.md) defines runs over the hosts of an inventory. Later parts can add further commands.

## Commands

In the forms below, `tool` stands for the name of the command of a tool, `scenario.rcl` for the path of a scenario, and `path...` for one or more paths.

```text
tool run [options of run] scenario.rcl [arguments of the scenario]
tool run [options of run] program [arguments of the program]
tool check [--target=os/arch] [--os=name] path...
tool test [--target=os/arch] [--os=name] [path...]
tool doc [--format md|json|html] [--show-defaults] [-o path] [--target=os/arch] [--os=name] [project options] [path...]
tool fmt path...
tool fmt --check path...
tool fmt --diff path...
tool fmt -
tool version
tool history [--history=dir] [--last | id]
```

A command line that names no command, a command that the tool does not have, or an option that the tool does not know, is an error of the command line, with the status 2 (section "Exit status"). `--help` without a command prints the help of the tool, and `--help` after the name of a command prints the help of the command. `--version` without a command prints what `version` prints. Both options print to standard output, end with the status 0, and do nothing else.

A tool can have more commands and more options. This document does not define them, and they do not change the meaning of the commands that it defines. If a tool can build a scenario as a library for other programs, [library.md](library.md) defines the library.

### run

`run` checks the scenario, builds it into a program for the machine that runs the tool, and executes the program with the arguments after the path. The build target is that machine (section "The build target"). The check uses its profile for the program and the profile of each session for the steps on that session ([profiles/README.md](profiles/README.md)). The program runs on that machine, and its exit status is the exit status of `run`.

- A scenario with an error of syntax or of the check is not built. The tool reports the errors and ends with the status 3.
- Everything after the path belongs to the scenario: the options of its parameters, the positional arguments and the options of a program (section "The command line of a scenario").
- The options of `run` itself stand before the path: `--role-dir` (section "Directories for roles"), `--collection` (section "Collections of the project"), `--project-root`, `--max-file-size` and `--max-project-size` (section "The project"), the options of a run over an inventory ([inventory.md](inventory.md), section 6), and options of the tool that this document does not define.
- With `--inventory`, without `--allow-local-inventory` and without a parameter of the type `Inventory`, `run` runs the scenario once for each selected host, through the wrapper of [inventory.md](inventory.md), section 5.
- `--connect eager` and `--connect lazy` select when this wrapper opens
  SSH sessions ([inventory.md](inventory.md), section 5.6). They stand
  before the path.
- The options of a program can also stand before the path, except `--help` and `--version`, which belong to the tool there. Before the path they mean the same as after it.

A program that a tool builds from a scenario accepts the arguments that `run` accepts after the path.

#### Permissions for a source

These two options of `run` stand before the path. Each can stand there only once. Neither is an option of a built program. A scenario, an inventory and a manifest cannot give either permission. Giving one does not give the other. The tool refuses an option that it cannot honor, before any task starts.

- `--allow-local-inventory` lets the caller select the machine that runs the tool for one play in a playbook of Ansible. It needs `--inventory` before the playbook and the conditions of "Where a play runs" below. It takes no value.
- `--sops-file path` lets the tool call SOPS for this file on the machine of the caller. It takes a path to an encrypted YAML file. The tool can bind a protected string at the root by its name. For a mapping of records, it binds each protected string by its group, record key and field. The names must be distinct and match the declarations of secrets. It takes no field name or command from a comment. A second source for a field is an error.

The SOPS option takes a regular UTF-8 file with a `.yml` or `.yaml` suffix, no symbolic link at the final path and at most 1 MiB. The file supplies all secrets of the scenario. It must supply at least one. Each secret is a string without a prompt. A byte value, a competing source for a secret or a single-use argument stream is an error. Both permissions require source and exclude a remote destination for the program.

The tool checks the arguments and bindings before calling SOPS. It sends the same encrypted bytes it checked to the standard input of `sops decrypt --input-type yaml --output-type json`. Before starting a task, it requires a successful exit and one JSON object of at most 64 KiB with exactly the requested fields. The leaves must be strings. Missing, extra or duplicate keys and empty objects are errors. An error must not show any of the reply or the diagnostics of the command.

The tool encodes the bound strings as one JSON object of at most 16 KiB. It delivers that object through a pipe as for `--secrets-fd` ([secrets.md](secrets.md), section 8). If the pipe cannot hold it, the tool refuses the run. The values stay out of arguments, generated files and the record of a run.

The tool never calls SOPS for conversion, a check, a build or a request for help or a description. A dry run can need a secret too. Without the option, `run` does not call SOPS on the strength of the playbook or its bindings. The ordinary sources of secrets still work.

#### A program that was built before

The path can name a built program. The tool tells it from a source by its first bytes, which are those of ELF or Mach-O, so the name of the file plays no role. A job of CI can build the program, and a machine without the sources, a kit or a pack starts it.

```text
tool run [options of run] program [arguments of the program]
```

`run` checks and builds nothing then. It gives the program the secrets of a manifest and executes it.

- The tool learns the parameters and the secrets of the program from `--describe` (section "Description"). A file that does not answer with a description of a `version` that the tool knows is an error, with the status 2.
- The manifest is the `runcil.yaml` in the directory that `--project-root` names, or else the nearest one from the directory of the program upward. The program can lie outside of the directory of `--project-root`. Only the key `secrets` counts. An entry for a name that the program does not have is no error, so several programs can share a manifest.
- The secrets come from the sources of [secrets.md](secrets.md), section 8, by the same rules: an option of the command line wins over the manifest, and a command line that is not valid asks for no secret. Without a `runcil.yaml`, the program gets what its command line and its environment give.
- The options of the program can stand before the path here too, except `--help` and `--version`. An option of `run` that says how a scenario is checked or built, and an option for the login of a run over an inventory are errors of the command line (status 2). So is `--remote` with another machine than `local`: the program has to describe itself here, and it can be one for another system.

### check

`check` checks each file that a path names, as the entry file of a scenario, with the files that it imports. A path is a file or a directory. A directory means every file with the extension `.rcl` below it. A path that does not exist is an error of the command line.

- It reports the diagnostics of syntax and of the check on standard error, each with its code and its position as `file:line:column`. It writes nothing to standard output.
- It uses a build target, its profile for the program, and the profile of each session for the steps on that session (section "The build target").
- It reports errors only. Advice, the codes `RCL7xxx`, is for a linter.

The exit status is 0 if no file has an error, and 3 if one has. With several files, the exit status is the greatest status that one of them gives.

### test

`test` is a built-in command. It runs the `test` declarations of [language.md](language.md#228-template-tests), section 22.8. For example, `tool test` runs the tests below the working directory. `tool test web.rcl db.rcl` selects just those two files.

- A path names a file or directory as for `check`. With no path, the path is `.`. A file selected by several paths contributes its tests only once.
- The tool checks all selected files and their imports before it runs a test. It reports errors as `check` does. A file that is only imported contributes no tests. If the command line is invalid or a file cannot be read, the status is 2. A syntax or check error gives status 3. In either case no test runs.
- The command runs each selected test once. It needs no arguments of the scenario and runs no step of the scenario. It does not evaluate the output of the scenario.
- A comparison that is false or an error evaluating the input, the template or the expected value fails that test. The tool continues with the remaining tests. It reports every failure on standard error with the file, the position of the `test` keyword as `file:line:column`, and the test name. For an evaluation error it also reports the diagnostic with its own code and position.
- The status is 1 if any test failed and 0 otherwise, including when there are no tests.

### doc

`doc` writes a reference for the selected files. For example, `tool doc --format json main.rcl` describes one entry and the public templates it uses. The command needs only the sources and the static check.

- Select files as for `test`, including the default path `.`. A directory selects regular `.rcl` files below it. Do not descend through directory links. Use the root, size limits and path rules of [the project](#the-project). All entries must have one project root. Identify a file by its path from that root with `/` as the separator.
- Load and check every selected file and its imports before writing a document. Report errors as for `check`, including errors of constants. Do not bind arguments, evaluate defaults for display, render a template, run a test or run a step. Do not fetch a missing dependency.
- Write Markdown by default (`--format md`). `--format json` writes the data below. A tool that offers `--format html` writes a single offline page. All views use the same facts. Treat names and documentation comments as plain text. They cannot introduce markup, links or resource loads. A link made by the tool can refer only to an ID in the document.
- Write to standard output by default or with `-o -`. For `-o path`, publish a complete file at an unused path. Do not replace any existing file, directory or link, including a dangling link. Remove temporary files on failure.
- Success gives status 0. An invalid command line, an empty selection, different roots, an unreadable entry or a write error gives status 2. A syntax or check error, including a missing import, gives status 3. Report failures on standard error. An input error leaves no document.

#### Public information

List each selected file once. Include its description, its parameters and their options as in [help](#help), its direct imports, the tags that its annotations write and the type of its output if present. A file with parameters, scenario items or an output has a usage line. A library of declarations alone has none. List the operations that the file declares ([language.md](language.md), section 13.17), each with its description, its parameters and the type of its output if present. List each template declared by a selected file and each template it refers to through a direct import. Use references in the scenario and its declarations, including local template bodies. Exclude references found only in tests. Deduplicate templates by defining file and name. An import alone does not publish the other declarations of that file.

Use the comments of [language.md](language.md#34-comments), section 3.4. Include checked signatures even without a comment. A parameter with no default is required, even if its type admits null. Show the marker of a parameter of a scenario ([language.md](language.md), section 6.7): it says which forms an invocation of the module can write. A parameter of a template or of a declared operation has no command-line option. Show types in source notation. Describe an anonymous record by its fields in order. Never expose an internal type name. Show a record type of the prelude by its plain name, such as `Host`, where that name means the type in the file of the entry or of the template. Otherwise show it with the name of its package, whatever alias the file gives the import: `std/prelude.Host` in a file that declares a type `Host`, and `std/prelude.FileInfo` for a type that has no plain name ([language.md](language.md), section 28.8). So a reader of the document knows which type a signature means.

Show that a default exists and hide its source. With `--show-defaults` the author permits publication of single-line scalar literals on parameters of the selected scenarios and of the operations that the selected files declare. Show their source spelling, including any string delimiters. Keep expressions, interpolated strings, template defaults and sensitive values hidden. Omit local values, bodies, tests, resource contents, environment data and physical paths. Authors should review their prose and any literal values before publication.

#### Document data

Use UTF-8 with LF and one final line break. The same inputs and options produce the same bytes across checkout directories and argument orders. Sort entries by path in UTF-8 byte order. Sort templates by defining path, then declaration order. Keep parameters and imports in declaration order. Order the references of each import by declaration in the defining file. Use no timestamps or machine information.

An ID starts with `d-` and the encoded path. Append `--template--` and the encoded name for a template, and `--operation--` and the encoded name for a declared operation. Append `--param--` and the encoded name to the owner's ID for a parameter. Copy ASCII letters and digits. Encode each other UTF-8 byte as `_` followed by two uppercase hexadecimal digits. Thus `a-b.rcl` and `a_b.rcl` have distinct IDs, `d-a_2Db_2Ercl` and `d-a_5Fb_2Ercl`. Aliases and positions play no part.

The JSON object has `version` equal to 1 and two arrays, `entries` and `templates`. Include empty arrays. Omit absent optional properties. Readers may ignore new optional properties. A change to the meaning or kind of an existing property requires a new version.

| Object | Properties |
|---|---|
| Entry | `id`, `path`, optional `doc` and `usage` strings, arrays `params` and `imports`, optional arrays `secrets`, `sessions`, `tags`, `operations` and `handlers`, optional `output` |
| Operation | `id`, `name`, optional `doc`, array `params`, optional arrays `secrets`, `sessions` and `handlers`, optional `output` |
| Secret or required session | `name`, declared `type` and optional `doc` |
| Handler | Defining `path`, `name` and optional `doc` |
| Import | `alias`, resolved `path`, array `refs` of template IDs |
| Template | `id`, `path`, `name`, optional `doc`, array `params` and `output` |
| Parameter | `id`, `name`, `type`, boolean `required`, optional `doc`. Scenario parameters also have the option string `option`. Parameters of a scenario and of a declared operation have the boolean `positional`, and one with a marker has the string `marker`: `single`, `command` or `utf8`. A parameter with a default has either `defaultRedacted` equal to true or a `defaultSource` string |
| Output | The checked `type` as a string |

`operations` of an entry holds the operations that the file declares, in declaration order. A file without one has no `operations`.

`secrets` and `sessions` list the bindings that a caller must supply in `using` when invoking the entry as a module or calling the declared operation. List the `secret` and required `session` declarations of that entry or operation only, in declaration order within each array. Give each name, its type as written and its documentation comment if present. Omit an empty array. A target, a session configured in a `sessions` block and a requirement of another file or operation do not add a binding. Never include secret values or session settings, even with `--show-defaults`.

`handlers` lists the declarations whose handlers can run at the end of the entry or declared operation, or pass to its caller ([language.md](language.md), sections 27.2 and 27.8). Omit the property for an empty list. Give the path of the file that declares each handler, its name and its documentation comment if present.

1. Visit steps in source order. Visit all cases of a `match` and its `else` in that order. For a group, module invocation or call of a declared operation with `deferHandlers: true`, include its list here by the same rule. Other groups and calls keep their handlers. Skip hooks and handler bodies.
2. Append the handlers declared in this scope in declaration order.

List each declaration once per list, at its first occurrence. Keep distinct declarations with the same name. The reference shows possible handlers. A run can skip a call or a notification, and repeated calls and iterations can run a handler more than once.

`tags` of an entry holds the symbols of the annotations `@tags` and `@unit.tags` of that file ([language.md](language.md), section 40.8), each once, in ascending order of the bytes of the names. A file without such an annotation has no `tags`. The tags of the files that it imports are not listed.

The form of usage text and the layout of a page are the choice of the tool.

### fmt

`fmt` writes the canonical text of a file ([format.md](format.md)). It needs the syntax only, so it also formats a file that does not pass the check. A path is a file or a directory, as for `check`, and a path that does not exist is an error of the command line.

| Form | What it does |
|---|---|
| `fmt path...` | Rewrites every file whose text is not canonical, and prints the path of each such file on standard output, one on each line |
| `fmt --check path...` | Changes nothing. Prints the path of every file that would change, one on each line, and ends with 1 if there is one |
| `fmt --diff path...` | Changes nothing. Prints the differences between each file and its canonical text on standard output, and ends with 0. The form of the differences is the choice of the tool |
| `fmt -` | Reads one source from standard input and writes its canonical text to standard output. `-` is the only argument |

- A file with an error of syntax is not changed. Its error goes to standard error, and the status is 3. The other files are formatted. With `-`, nothing is written to standard output.
- A file that cannot be written keeps its text. The error goes to standard error, and the status is 2. The other files are formatted.
- With several files, the exit status is the greatest status that one of them gives.

### version

`version` prints the version of the tool and the language version that it implements to standard output, and ends with the status 0. A project can name the versions that it accepts ([project.md](project.md), section 2.6). The form of the text is the choice of the tool.

### history

`history` shows the records of runs (section "The record of a run"). `--history` names the directory of the records, with the two forms that the option has in a run: `--history=dir` and `--history dir`. Without it, `history` reads the directory where a run without `--history` writes: the list of section "The directory" from its second entry, where `RUNCIL_HISTORY=off` names no directory. A positional argument is always the id of a run, also when a directory with that name exists.

- Without `--last` and without an id, it lists the records, the oldest first: for each its id, its start time, the user, the machine, the entry file, its status, and the number of steps that changed something.
- With an id, it shows the record of that run: the facts of its first line, its lines of steps, handlers and hosts in their order, and its end. `--last` shows the newest record.
- A record without a last line has the status `running`, and shows the lines that it has.
- If the directory holds no record, or if it does not exist and `--history` does not name it, the list and `--last` show nothing, say so on standard error, and end with the status 0.
- It writes to standard output. The layout is the choice of the tool.
- A file of the directory whose name does not have the form of a record is passed over. A record whose first line cannot be read is passed over with a warning on standard error.

The command line is not valid if it gives an option twice, gives `--history` no value or an empty value, gives `--last` a value, gives `--last` together with an id, or gives more than one id.

The exit status is 0, or 2 if the command line is not valid, the directory that `--history` names does not exist, the directory cannot be read, or no record has the id.

### convert

```text
tool convert path... -o dir
```

`convert` turns Ansible playbooks, roles, files of tasks and inventories into source of this language. A person runs it once and then owns the result. A tool need not have the command. A tool that has it follows this section, and documents which modules and keywords of Ansible it converts.

- A path names a playbook, the directory of a role, a file with a list of tasks or an inventory. A role and a file of tasks become a module, and the variables that the module reads and does not set become its parameters. It reads the input as data. It evaluates no expression of the input, runs no program and connects to no machine.
- It writes the files of the result below `dir`, and creates `dir` if it does not exist. It replaces no file: a file of the result that exists already is an error of the command line.
- For a playbook that uses the inventory wrapper, it includes the
  connection setting of [inventory.md](inventory.md), section 8.
  When the output includes `runcil.yaml`, the tool creates files with at
  most `0644` and directories with at most `0755`, subject to the file
  creation mask. It leaves the permissions of existing directories alone.
- Every source file that it writes has its canonical text ([format.md](format.md)) and passes `check --os=linux` together with the files that it imports. An inventory that it writes is valid by [inventory.md](inventory.md), section 2.
- What it does not convert is reported, never left out in silence. A step that it cannot convert becomes the step `fail "Not converted: reason (file:line)"`, with the text of the input as comments above it. So the scenario runs up to that place and stops there.
- If an ordinary argument of a module carries a value that a task reads or sets under `no_log`, mark the call `sensitive: true`. This also applies to arguments passed through enclosing modules. When the converter adds this protection, a note explains that it covers all arguments and the result of that call. The note can identify names but must show no values. A secret passed through `using` already has its own protection.
- Apply the rules of [secrets.md](secrets.md) to uses of that result. A protected use can keep the value. Report a use that would expose it, at that use. Never insert `expose` to make a use pass. A protected call with an unused result needs no such report.
- A tag of a task, of a block, of a role or of a play becomes a tag of its step or of its file ([language.md](language.md), section 40.8). It writes no parameter and no condition for a tag. A tag whose text is no symbol gets a name that is one, and a note names the old and the new text. A list with `never` is a gate that only its own tags open ([execution.md](execution.md), section 11.3), and Ansible has no such gate. So a task that has `never`, of its own or from a block around it, gets every tag that Ansible gives it in its own list, and the group of that block gets no `never`. Then the same tags select the task as before.
- It reports a tag that an expression gives, a tag on a dynamic include, which Ansible does not pass down, a tag inside `rescue` or `always` of a block, and a task that has `always` and `never` together. It also reports `never` on a role, on an import or on a play if a task below it has a tag of its own: the module or the file is one text for every place that uses it, so its steps cannot carry the tags of one of them.
- It reports at least `async` and `poll`, `delegate_to` another host than `localhost`, `strategy`, `add_host`, `group_by`, a lookup and a value under the tag `!vault`. It reports `serial` and `run_once` except in the cases below.
- It writes one line on standard error for each place that it did not convert: `file:line: not converted: reason`, with the path of the input file, which starts with the path of the command line. The line is the first line of a task that became a `fail` step, and else the line of the key of the construct. A note about the result, such as a variable that became a parameter, has the form `file:line: note: text`. The text of the reason and of a note is the choice of the tool.
- An input that cannot be read, that is not valid YAML, or that is neither a playbook, nor a role, nor a list of tasks, nor an inventory, is an error of the command line. So is a file that holds plays and tasks. The tool reports it with its place and writes nothing.

The exit status is 0 if everything was converted, 1 if a line reports something that was not converted, and 2 for an error of the command line. It is also 2 if the result cannot be written, whatever the lines report.

### One host per batch

The order of a rolling update decides which machine changes first and which machines stay untouched after a failure. A converter can express a complete play for one host as a module and invoke it in a sequential group. The following rules apply to `convert` and to a playbook used as the entry.

- Support literal `serial: 1` (also the string `"1"`) for a single remote play with the default schedule and one static inventory of Ansible. The basic case selects a literal group with direct members and no children. Each member has an explicit SSH login in the inventory and uses the agent and known host keys. The play gets its inputs from the inventory and defaults.
- Take each host at its first appearance **in the selected group**. Membership in another group does not decide the position. The selection `all` or `*` also has a known order when one flat group lists all hosts and no other group lists any host. Preserve the order when `--limit` removes hosts. The order of the limit itself has no effect.
- Keep that order in the exported source. A note tells the caller to use the paired inventory and convert again after a change of membership or order. A selected host without a known position or login must prevent work on every host.
- Run all parts of one play, including its handlers, before starting the next host. Stop at the first unhandled failure, also in a preview. Neither a worker limit alone nor a check of every host before starting the play gives this behavior.
- A literal `run_once: true` then runs on each host, once per batch. It also needs no extra scheduling when the play names a single loopback host and runs once without an inventory. Literal `false` keeps the ordinary per-host behavior. Report a request to share one result across several hosts when the converter cannot reproduce it.
- For a remote play with `serial: 1`, report the limitation at `serial` and stop before the first task if the inventory is absent, its order is unavailable, or the converter cannot establish the selection, schedule, connection or failure behavior. A native inventory alone cannot supply the source order.

### Directories for roles

The caller can give `--role-dir dir` more than once to `convert` and to commands that read files of Ansible as entries or imports. Each directory holds roles, one subdirectory per name. The option belongs to the tool. For `run` it stands before the entry path. It adds no option to a program.

```text
tool convert --project-root . --role-dir services --role-dir common plays/site.yml -o out
tool check --project-root . --role-dir services --role-dir common plays/site.yml
```

- A directory is relative to the project root. An absolute path must start at that root. Every component below the root names a directory, without parent components or symbolic links. The package store under `.runcil` is outside the search. Validate all the directories before converting any role, even those after a match. An invalid or missing directory is an error of the command line.
- The section "The project" gives the root. When `convert` gets this option and no `--project-root`, it takes the project root of the first input. All inputs and all files read for them must stay inside that root. The paths of the inputs and of the output keep their usual meaning.
- A playbook looks up a role by name in `roles/` beside the playbook, then in the given directories in order, then beside the playbook. For an entry without a playbook, start with the local `roles/` of the entry.
- Choosing the project root sets a boundary for paths. It adds no directory to this search. For a playbook below that root, give `--role-dir roles` to include the top-level `roles/` in the search. If the search fails in a nested playbook, suggest `--role-dir roles` as a way to include that location. The working directory of the process is never an extra location. A playbook at the root still has its own `roles/` beside it.
- A dependency in `meta/main.yml` also looks beside the role that declares it, after the given directories and before the directory of the playbook. A task in a role or a handler uses the search of its calling playbook. Neither `include_role` nor `import_role` adds the directory beside the calling role. If that is the only location of the requested role, report the call and suggest an explicit `--role-dir`.
- A match is a directory with the requested name. A missing candidate lets the search continue. Report an ordinary file at the candidate path instead of selecting a later copy. With `--role-dir`, a symbolic link in the candidate path also stops the search. An error in the selected role never selects a later copy. Explicit paths beginning with `../` keep their own rules.
- The tool reads neither `ansible.cfg` nor the environment of Ansible. It installs no role.

### Collections of the project

A playbook can name a role by its collection: `fresh.site.paint` is the role `paint` of the collection `fresh.site`. The caller names each collection that belongs to the project with `--collection dir`, more than once if there are several. `convert` and the commands that read files of Ansible as entries or imports have the option. It belongs to the tool, as `--role-dir` does, and stands before the entry path of `run`.

```text
tool convert --project-root . --collection . playbooks/site.yml -o out
tool check --project-root . --collection . --collection vendor/base playbooks/site.yml
```

- The rules of the section "Directories for roles" for a directory, for the project root and for the inputs hold here too. The directory can be the project root itself: `--collection .`.
- The directory holds a file `galaxy.yml`, and no symbolic link has this name. Its keys `namespace` and `name` give the name of the collection. Each is a string of lowercase letters, digits and underscores that starts with a letter. A plain word such as `yes` or `null` is none. A missing file, another content and two directories with the same name are errors of the command line, found before anything is converted. The other keys are not read, and neither are the dependencies of the collection.
- A name is a full name if it has three parts or more, with a dot between them, and each part has only letters, digits and underscores. If its first two parts are the name of a given collection, it names a role of this collection. The other parts are directories below `roles/`: `fresh.site.web.paint` is `roles/web/paint`. This role comes before a directory for roles that has the whole name. If the collection has no such role, the search goes on as for every name.
- Every other name is a short name. It is looked up in the collection whose `roles/` holds the calling role, if there is one, then in the collection whose directory holds the playbook, or the entry if there is no playbook. Then the usual search follows. In a collection a dot in the name separates directories too. If the directories of two collections contain each other, the inner one counts. If a directory in the path of a role below `roles/` has a dot in its name, the role belongs to no collection, because no full name can mean it.
- Ansible searches in another way in these cases, so a tool that does not follow it reports them: a role whose metadata names another given collection in `collections`; a playbook that is imported and is not in the same collection as the importing one, because its collection also holds for the plays after it; and a role of a given collection that a playbook outside of this collection finds by a path or by the usual search, because it has no collection in Ansible then.
- `role_name` in a role of a collection is the last part of a full name, and a short name as the caller wrote it. `ansible_role_name` is the name of the collection, a dot and `role_name`.
- A symbolic link in the path of the role, or an error in the role, never selects another one.
- Only the roles of the collection are used. Its modules and plugins are not converted. Ansible takes a module of the collection of the caller before its own one of the same short name. So a task is reported if it uses a short name, and `plugins/modules/` or `plugins/action/` of one of these two collections has a file with this name before the extension, or `plugin_routing` in its `meta/runtime.yml` has the name under `modules` or `action`. The keyword `collections` of a play is reported.
- Without `--collection`, nothing changes. The tool does not search for collections, reads no configuration of Ansible and downloads nothing.

### Files of Ansible in an import

A tool that has `convert` can also take files of Ansible in an `import`, so that a scenario uses a role as it is:

```rcl
import "./roles/web" as web

web:
    web_port: 8080
```

A tool need not have this. Without it, the path follows the rules of [language.md](language.md), section 13.2, like every other. A tool that has it follows this section.

- A path names a role if it is a directory that holds `tasks/main.yml`, `tasks/main.yaml` or `tasks/main`. It names a file of tasks if it ends with `.yml` or `.yaml`. That file is a list of tasks, and not a playbook, which has hosts of its own.
- The module is the one that `convert` writes for the role or for the file, with the modules, templates and other files that belong to it. The tool writes none of them to the disk. Everything that this specification says about a module holds: its parameters, its handlers, its tags, and the session that an invocation gives it.
- The rules for local paths hold for the path, and for every file that the role or the file of tasks names. Every file that the tool reads counts toward the limits of size.
- A place that `convert` reports as not converted is the error `RCL2110`, at its line. The tool reports all such places of all imported files together. `ansible.accept` of `runcil.yaml` accepts the places of a file ([project.md](project.md), section 2.5): there the step `fail` stays, and a run that reaches it stops with the reason.
- A file that is not valid YAML is `RCL2110` at the line of the error. A YAML file that is not a list of tasks is `RCL2110` at the path of the import.
- The notes of `convert` are no errors. A linter reports them as `convert` does. `run` and `check` report their number, if there are any.
- A diagnostic, an event, a frame and the record name the file of Ansible and its line, never a line of the module. The column is 1. `program.files` of the record has the files of Ansible and not the modules.
- A value under the tag `!vault` is no such place. It is a secret of the module, which the invocation binds like every other secret. A note says so.
- `fmt` does not read these files, and `test` does not select them. A selected file that imports one is checked with it, as with every import.

### Files of Ansible as the entry

A tool that takes files of Ansible in an `import` can also take them as the path of `run`, `check` and `doc`, and of the commands of its own that build or lint a scenario:

```text
tool run site.yml --web-port 8080
tool run --inventory hosts.ini --limit web site.yml
tool doc roles/web
```

The entry scenario is the module that `convert` writes for the path. What section "Files of Ansible in an import" says about such a module holds here too. Its parameters have options, and its secrets have sources, as in every scenario.

- The path names a role or a file of tasks, as in an import, or a playbook: a file that ends with `.yml` or `.yaml` and holds a list of plays.
- A directory that is a role is one entry. Every other directory means the files with the extension `.rcl` below it, as before. A directory never selects a playbook or a file of tasks.
- A YAML file of another kind is an error of the command line (status 2). A file that is not valid YAML is `RCL2110` at the line of the error.
- A play without `hosts` is `RCL2110` at its line, and `ansible.accept` does not accept it.
- In the record, `program.entry` is the path of the role or of the file.
- The tool reads no `ansible.cfg` and no environment variable of Ansible.

**Where a play runs.** `hosts` of the play, its `connection` and the option `--inventory` decide it. A play is local if `hosts` names only `localhost`, `127.0.0.1` or `::1`, or if its `connection` is `local`.

The table gives the rules without `--allow-local-inventory`.

| Play | `run` without `--inventory` | `run` with `--inventory` |
|---|---|---|
| Local | Works on the machine that runs the tool | An error of the command line (status 2) |
| For other hosts | An error of the command line (status 2): a playbook for servers must not change the machine of the person who tries it | Runs over the hosts of the inventory that `hosts` and `--limit` select ([inventory.md](inventory.md), section 8) |

- A role and a file of tasks name no hosts. They run like every scenario, with or without `--inventory`.
- Only `run` uses `hosts`. A program that a tool builds from a playbook works on the machine where it runs.
- Of several plays, each has a row of its own in the table. With `--inventory`, at least one play has to be for other hosts, and then a local play is no error: it works on the machine that runs the tool.

**One local host in an inventory.** With `--allow-local-inventory`, the inventory must have exactly one host, with an explicit `ansible_connection: local` after the groups and the values of the host have been read. The play must select that host by name, by a group that contains it or by `all`. A connection of the play must also be local. The tool passes the public values that the play uses as arguments, with their types, and runs once on the machine of the caller. It makes no SSH connection to the name in the inventory. It refuses a remote destination, a second host, a second argument file or an option that changes the selection of hosts. Without this permission, an inventory cannot turn a run for other hosts into a run on this machine.

**Several plays.** The entry scenario of a playbook with more than one play runs the plays in their order. A play starts when the one before it has ended on all its hosts, and only if no host failed there. Each play is the module that `convert` writes for it, so its handlers run at its end, and it does not see the variables of another play.

- An `import_playbook` stands for the plays of the playbook that it names. Its path is literal, and it is relative to the playbook that has the `import_playbook`. A computed path, a path that names no playbook, a playbook that imports itself, and another key on the entry, such as `when` or `vars`, are `RCL2110` at its line. `ansible.accept` does not accept them.
- The options of the scenario are the parameters of all plays. An option gives its value to every play that has the parameter. Without the option, each of these plays takes its own default. The option is required if one of the plays has no default. With `--inventory` it is not: the host of such a play can have the value ([inventory.md](inventory.md), section 8.4).
- A secret with one name in several plays is one secret.
- A variable has one type in all plays. A play that only inserts it into a text takes the type of the others. Two plays can also need two types for it, such as `int` and `list[string]`. This is `RCL2110` at the line of the later play.
- In Ansible a value that a task sets with `set_fact`, `register` or `include_vars` stays with the host for all later plays. It wins over the `vars` of the play and of a role, and over the inventory. A play that reads such a variable of an earlier play is therefore `RCL2110` at the line of the later play, also if the play or an inventory has a value for it. Here the variable would become an option that nobody expects, or it would have another value.
- That is no error if the play has set the variable itself before the read, by a `set_fact` without a condition or by a `register`. A `register` counts with a condition too, because a skipped task also registers a result. An own `include_vars` without a condition counts only if the earlier value comes from `include_vars` as well. The order of the tasks decides: a read before the own task is an error.
- A play without a task that does something, such as one that only gathers facts, is no part of the scenario. Its hosts are no hosts of the run.
- An imported playbook in another directory is `RCL2110` at the line of the `import_playbook` if `group_vars` or `host_vars` stand next to it or next to the entry: in Ansible each play reads those of its own playbook.
- `--tags` and `--skip-tags` select steps in every play.

**Variables.** A parameter of a local play that the command line does not give gets the value of the variable with its name from the files `host_vars/localhost` and `group_vars/all` next to the playbook, in this order, and else its default. Only `run` reads these files. The other commands say in a note that they do not.

- If `hosts` names this machine `127.0.0.1` or `::1`, that name takes the place of `localhost` in the name of the file, as with Ansible.
- A play with `connection: local` can name other hosts. It then gets `group_vars/all` only, and a file of `group_vars/` or `host_vars/` for a name in its `hosts` is an error of the command line (status 2), because Ansible reads it.

## The project

The root of the project limits what a scenario can import and read (language.md, section 13.2). A tool finds it by the first rule that applies:

1. `--project-root=dir` names it.
2. It is the nearest directory, from the directory of the entry file upward, that holds a file with the name `runcil.yaml`.
3. It is the directory of the entry file.

The entry file must lie inside the root.

A scenario that imports files from a directory above its own therefore needs a `runcil.yaml` in a directory that contains them all, or the option. The working directory plays no part: the same command line finds the same root from every directory.

[project.md](project.md) defines `runcil.yaml`, `runcil.lock` and the packages of a project. A directory that a command selects files from never selects a file below a directory named `.runcil`, where the packages of a project are stored.

The name of a file is its path from the root. Conformance cases and events use the name. In a diagnostic for a person, a tool can show the path as it is seen from the working directory instead, so that an editor can open it.

### Limits of size

A project has limits for the size of one file and for the size of all its files together ([values.md](values.md), section 18). A file above a limit is the error `RCL2107`, at its path, and the exit status is 3. An entry file above the limit cannot be read, like a missing one, and the exit status is 2. A tool finds each limit by the first rule that applies:

1. `--max-file-size=size` and `--max-project-size=size` on the command line.
2. The limits that `runcil.yaml` at the root of the project sets ([project.md](project.md), section 2.3).
3. The default of values.md, section 18: 256 MiB for one file and 1 GiB for the project.

A size is digits with an optional unit: `B`, `KiB` (1024 bytes), `MiB`, `GiB` or `TiB`, as in `512MiB`, `2GiB` or `1000000`. The units are binary and case-sensitive, and there is no space before the unit. A size is greater than zero. Any other value is an error of the command line: the exit status is 2, and nothing is checked.

The options belong to every command that loads a scenario: `run` and `check`.

## The build target

A program is built for one build target: an operating system and an architecture ([language.md](language.md#403-the-build-target), section 40.3). The target selects the source through `@build` and `@unit.build`, and the program has the profile of its operating system ([profiles/README.md](profiles/README.md)).

- `run` builds a program for the machine that runs the tool. Its target is the operating system and the architecture of that machine, and `run` has no option for another one.
- `check`, `test` and `doc` take the same target, unless `--target=os/arch` names another, as in `--target=linux/arm64`. A value of another form, or with an operating system or an architecture that section 40.3 does not list, is an error of the command line.
- On a machine that section 40.3 does not list, `check`, `test` and `doc` need `--target`, and `run` is an error of the command line.
- `fmt` needs no target. It formats every branch.

The target is decided before the first file is read, and every stage of a command uses it. Selection happens before the check, as language.md, section 40.5, says. Apart from its syntax and its conditions, a removed owner plays no part in a diagnostic, a test, a document or a program: `doc` lists no parameter that the target removes, and `test` runs no test that it removes.

A file that a directory selects and that the target excludes by `@unit.build` is left out, as if it were not there. A file that a path names directly and that the target excludes is the error `RCL2108`, as an excluded entry file of `run` is. A selection of `doc` whose files are all left out is empty.

### The profile of a session

The build target is the system of the program. It is not the system of the machines that the scenario works on: every session has a profile of its own, and the check uses it for the steps on that session ([sessions.md](sessions.md), section 1.3). A session of the type `local` has the profile of the program, an `ssh` session has `linux` unless its setting `os` names another profile, and a `sudo` session has the profile of the session that it works through.

- The target of an entry file is a session of the type `local`. A step of an entry file that names no session works on that target, so `run`, `check`, `test` and `doc` check it with the profile of the program.
- A run over an inventory through the wrapper gives the entry scenario the session of a host as its target. `run` then checks those steps with the profile of the hosts: `linux`, or the one that `--os` of [inventory.md](inventory.md), section 6, names.
- `check`, `test` and `doc` take `--os=name` to make the same check without a run. The target of each entry file is then no `local` session. It is a session that a tool binds, as the wrapper binds the session of a host: its type implements `host`, and its profile is `name`, `linux` or `darwin`. No profile has to provide a session type for it. A required session of the entry file has the same profile. So `tool check --os=linux site.rcl` on a Mac checks `site.rcl` as a run over an inventory of Linux hosts does.
- `--os` changes neither the build target nor the selection of source. `--target` changes the profile of the program and of its `local` sessions only: an `ssh` session keeps `linux`, or the profile that its setting `os` names. A value of `--os` that names no profile is an error of the command line.

## The command line of a scenario

The arguments after the path of `run`, and the arguments of a program, form the command line of the scenario. They are options of the parameters, positional arguments, and the options of a program.

### Options

Every parameter of the entry scenario has an option: `--` and the name of the parameter in lower case with hyphens. The name becomes the option by three rules:

1. A hyphen goes before every upper-case letter that follows a lower-case letter or a digit.
2. An underscore becomes a hyphen.
3. All letters become lower case.

| Parameter | Option |
|---|---|
| `dir` | `--dir` |
| `configDir` | `--config-dir` |
| `config_dir` | `--config-dir` |
| `ipv6Only` | `--ipv6-only` |
| `HTTPPort` | `--httpport` |
| `httpPort` | `--http-port` |

No other spelling is accepted: the parameter `configDir` has no option `--configDir`.

Only the parameters of the entry scenario become options, so the check applies these rules to them only:

- Two parameters with the same option are the error `RCL2210`, at the name of the second parameter in the source.
- A parameter whose option is one of the options of a program (section "Options of a program") is the error `RCL2210`, at the name of the parameter.
- A parameter whose name starts or ends with `_`, or holds `__`, gives no valid option: `_dir` would give `---dir`. It is the error `RCL2210`, at the name of the parameter.

| Form | Meaning |
|---|---|
| `--name=value` | The value |
| `--name value` | The same. Not for a `bool` parameter |
| `--name` | `true`, for a `bool` parameter |
| `--name=true`, `--name=false` | A `bool` value |
| `--` | Ends the options. What follows is positional |

The primary parameter can also be given as the positional argument. It can be given by its option instead, but not both ways. A scenario without a primary parameter accepts no positional argument.

Before `--`, an argument that starts with a hyphen is an option, unless it is the value of the option before it. An option that needs a value takes the next argument as its value, whatever it looks like: `--keep -3` gives -3. A positional argument that starts with a hyphen must stand after `--`. A single `-` is an ordinary value.

A parameter of the type `Inventory` has no option: `--inventory` and `--limit` bind it ([inventory.md](inventory.md), section 4).

There are no short options for parameters. An option that neither a parameter nor a program has is an error of the command line, with the status 2.

### Options of a program

A program has these options next to the options of its parameters. An option of this table that takes a value takes it in the same two forms as the option of a parameter: `--args-file=path` and `--args-file path`.

| Option | Meaning | Defined |
|---|---|---|
| `--help` | Prints the help of the scenario | Section "Help" |
| `--version` | Prints the version of the program. The form of the text is the choice of the tool that built it | This section |
| `--describe` | Prints the parameters, the secrets, the tags and the options of the program as data | Section "Description" |
| `--args-file` | Reads arguments from a file | Section "Argument file" |
| `--events` | `text` or `json`: what the run reports on standard error | Section "What a tool writes" |
| `--progress` | `auto`, `terminal` or `lines`: the form of the progress for a person | Section "What a tool writes" |
| `--verbose` | Shows the output of processes | Section "What a tool writes" |
| `--otlp` | Sends the run to a collector of OpenTelemetry | [otlp.md](otlp.md) |
| `--secret-env`, `--secret-file`, `--secret-fd` | Give the value of a secret. The processes of the scenario do not get the variable that `--secret-env` names | [secrets.md](secrets.md), section 8 |
| `--secrets-fd` | Gives the values of several secrets at once | [secrets.md](secrets.md), section 8 |
| `--dry-run`, `--exit-code` | Make a dry run, and let its exit status say what it found | Section "Dry run" |
| `--inventory`, `--limit` | Name the hosts of a run | [inventory.md](inventory.md), section 3 |
| `--forks` | How many hosts of an inventory run at the same time | [inventory.md](inventory.md), section 6 |
| `--max-failures` | After how many failed hosts of an inventory no new host starts | [inventory.md](inventory.md), section 6 |
| `--reconnect-timeout` | How long the run waits for a machine whose connection was lost: a duration such as `15m`, not negative. It takes the place of the setting `reconnectTimeout` in every `ssh` session of the run | [sessions.md](sessions.md), section 6.3 |
| `--run-handlers` | Makes the handlers that it names, or all of them, count as notified | Section "Handlers that did not run" |
| `--tags`, `--skip-tags`, `--list-tags` | Select the steps of a run by their tags, and print the tags | Section "Tags" |
| `--history`, `--no-history` | Choose where the record of a run goes, or turn it off | Section "The record of a run" |
| `--run-label` | Puts a value of the caller into the record of the run | Section "Labels" |

`--help`, `--version` and `--describe` print to standard output, end with the status 0 and run nothing. With one of them, the arguments are not bound, so a required parameter that is missing is no error.

### Values

The text of a value is read with the rules of `parse[T]` ([values.md](values.md), section 10.1). No other text forms exist.

| Type of the parameter | On the command line |
|---|---|
| `string` | The text as it is |
| `int`, `float`, `bool`, `duration`, `datetime` | The text that `parse[T]` accepts |
| `T?` | As for `T`. Null cannot be given as an option |
| `list[T]` for one of the types above | The option once for every element, in order. As the primary parameter: every positional argument is one element |
| `map[T]` for one of the types above | The option once for every entry, as `--name key=value`. The text is split at the first `=` |
| Every other type | Not on the command line. It goes through the argument file |

An empty list, an empty map, null, a record, a nested list and a value of the type `any` are given through the argument file.

A marker of a parameter ([language.md](language.md), section 6.7) changes nothing on the command line and in the argument file. Both read a value by the type of the parameter: a parameter with `single` or `command` takes its option once for every element, and a parameter with `utf8` takes its bytes through the argument file. The help does not show a marker.

An option that is given twice is an error, except for a list or a map. A key that the option of a map gives twice is an error, also with the same value: `--label env=prod --label env=test`. The error names the option and the key, and the status is 2.

### Argument file

`--args-file=path` names a file with arguments. It is YAML, or JSON if its name ends in `.json`, and it is read by the rules of [values.md](values.md), section 13.2 or 12.2. The file holds a mapping from the names of parameters, as the scenario declares them, to their values. Each value is converted to the type of its parameter by values.md, section 12.3, with the differences for YAML of section 13.2. A key that is not the name of a parameter is an error. An error names the place in the file.

The option can be given once. A file that is empty gives no arguments.

An option or a positional argument wins over the file for the same parameter. It replaces the value as a whole: a list or a map from the command line is not merged with the one in the file.

After that, the parameters are bound (language.md, chapter 6): a parameter that got no argument takes its default, and a required parameter without an argument is an error. A session that the entry scenario requires is an error too, because nothing binds it ([sessions.md](sessions.md), section 3). All errors of the arguments are reported together, and nothing runs. A parameter whose argument has an error has an argument, so it is not reported as missing. If the file as a whole cannot be read, its parameters are not known, and only the other errors are reported with it.

### Help

`--help` prints what the declarations of the scenario say, and adds nothing to them that the author did not write:

- For every parameter: its option, its type, whether it is required, its default as the source writes it, and its documentation comment.
- The primary parameter, marked as the positional argument.

It also lists the options of a program.

The layout of the help text is the choice of the tool.

### Description

A program that starts another one has to know which arguments and secrets it takes. The help is text for a person. `--describe` prints the same facts as data: one JSON object in UTF-8 and a line break, on standard output.

`program --describe` for this scenario:

```rcl
## The release to install.
primary param release: string
param port: int = 8080

## The token of the registry.
secret token: string

@tags(config)
file "/etc/app/app.conf":
    content: "release = $release\nport = $port\n"
    mode: 0o600

sh "app-fetch $release":
    env: {TOKEN: token}
```

```json
{
  "version": 1,
  "program": {"entry": "deploy.rcl", "tool": "runcil 0.3.1", "files": {"deploy.rcl": "10b18226ecb678ab3719ddbe9fa62092c3266d06d3a71443dd5d7c27d4cf98be"}},
  "language": 1,
  "target": "linux/amd64",
  "params": [
    {"name": "release", "option": "--release", "positional": true, "type": "string", "required": true, "doc": "The release to install."},
    {"name": "port", "option": "--port", "positional": false, "type": "int", "required": false, "defaultSource": "8080"}
  ],
  "secrets": [
    {"name": "token", "type": "string", "doc": "The token of the registry."}
  ],
  "tags": ["config"],
  "options": ["--args-file", "--describe", "--dry-run", "--events", "--exit-code", "--help", "--history", "--list-tags", "--no-history", "--otlp", "--progress", "--reconnect-timeout", "--run-handlers", "--run-label", "--secret-env", "--secret-fd", "--secret-file", "--secrets-fd", "--skip-tags", "--tags", "--verbose", "--version"]
}
```

The line breaks inside the object are the choice of the tool. [description.schema.json](program/description.schema.json) holds the form. A reader ignores a property that it does not know. A change of the meaning or of the kind of a property takes a new `version`.

| Property | Content |
|---|---|
| `version` | 1, the version of this format |
| `program` | The entry file, the tool, and the SHA-256 of every file of the project, as in the record of a run (section "The lines") |
| `language` | The language version of the project |
| `target` | The build target, as in `linux/amd64` ([language.md](language.md), section 40.3) |
| `params` | The parameters, in the order of their declarations |
| `secrets` | The secrets, in the order of their declarations: `name`, `type`, and `doc` if there is a comment |
| `tags` | The tags of the program, as `--list-tags` prints them |
| `options` | The options of a program that this program has, each once, in ascending order of the bytes. They are those that its help lists |

A parameter has these properties:

| Property | Content |
|---|---|
| `name`, `type` | The name, and the type in source notation |
| `required` | Whether it has no default |
| `positional` | Whether the command line takes it without its option too, as the primary parameter |
| `option` | The option with its hyphens. For the parameter of the type `Inventory` it is `--inventory`. Absent for a parameter that only the argument file gives |
| `doc` | The documentation comment. Absent without one |
| `defaultSource` | The default as the source writes it, as in the help. Absent without a default |

- An array without an element stands there as `[]`.
- `options` tells a caller what it can use. A program without secrets has no `--secret-env` there, a tool without dry runs builds programs without `--dry-run`, and an older program lacks the options that came later.
- No value of an argument or of a secret stands in the object. The source of a default does, and everybody who can start the program can read it. A default must not hold a secret ([secrets.md](secrets.md)).
- `--describe` takes no value and stands once. It binds no arguments and runs nothing, as `--list-tags` does. `--help` and `--version` come first, and `--list-tags` comes after it.
- With `run`, the object describes the scenario, also in a run over an inventory.

## What a tool writes

A tool keeps the result of a scenario apart from what it tells a person.

| What | Where |
|---|---|
| The `output` of the entry scenario | Standard output |
| The help and the version | Standard output |
| The reference from `doc` | Standard output, unless `-o` names a file |
| The text of `message` | Standard error |
| Progress: the steps with a title and their status, the handlers that did not run, the hosts of an inventory by outcome ([inventory.md](inventory.md), section 7), and a summary at the end | Standard error |
| The error of a run that failed, and every error of the command line, of the arguments and of the check | Standard error |
| Warnings, such as a record of the run that cannot be written | Standard error |
| The output of processes | Nowhere, unless `--verbose` is given |
| The record of a run | A file in the directory of the records (section "The record of a run") |

- After a run that succeeded, the output of the scenario is written as the text of `json(output)` ([values.md](values.md), section 12.1) and a line feed. Nothing else is ever written to standard output during a run, so the output can be piped into another program. A scenario without an output writes nothing there.
- The text of `message` is written with a line feed after it, in the order of the run.
- The error of a failed run names its code and its position as `file:line:column`. The rest of that line, and the form of the progress, are the choice of the tool. A summary that counts the steps counts them as the record of the run does (`steps`, section "The lines"): a step that succeeded without `changed: false` may have changed something and counts as changed.
- An output that cannot be written, as on a full disk, is an error of the program and not of the run. The tool writes the output after the last step, so the hooks have run. It says on standard error that the output is lost, and ends with the status 1, also after a run that succeeded. With `--events json` the text is an event `warning` before the event `end`, whose `status` is that of the run. This holds for the report of a dry run, the help, the version, the description and the tags of `--list-tags` too. An output that nobody reads any more is no error (section "Cancellation").
- `--verbose` also shows the standard output and the standard error of every process on standard error. It shows nothing of a result that is sensitive. With `--events json`, the output is in the stream instead, as `output` events ([events.md](events.md), section 3).
- `--events json` writes the events of the run to standard error as a stream, in place of the progress. The text of `message` is then in the stream, every warning that the tool writes during the run is an event `warning` ([events.md](events.md), section 7), and the error of a failed run is its last event; no text follows it. [events.md](events.md) defines the events. An error before the run, such as an invalid argument, is text as without the option. `--events text`, the default, is the progress for a person.
- `--progress` says whether the progress is written for a terminal, which can show the step that runs and rewrite its line, or as finished lines without an escape sequence. `auto`, the default, decides by standard error. `terminal` and `lines` do not look at it, for a program whose report goes through a file to a terminal somewhere else. The option can be given once. With `--events json` it changes nothing.

## Dry run

`--dry-run` makes a dry run ([dry-run.md](dry-run.md)): the program goes through the scenario, performs what only reads, and leaves out everything that would change a machine. It is an option of a program (section "Options of a program") if the tool that built the program has dry runs ([dry-run.md](dry-run.md), section 1).

- The rest of the command line is that of a run: the arguments, the argument file, the secrets, and `--tags` and `--skip-tags`. The check, the binding of the arguments and their errors are the same.
- A session is opened when an operation that the dry run performs needs it ([dry-run.md](dry-run.md), section 8).

| What | Where |
|---|---|
| The report of the dry run ([dry-run.md](dry-run.md), section 9.3) | Standard output |
| The text of `message`, and progress | Standard error |
| The error of a dry run that failed | Standard error |

- The report names every step that a run would perform and the dry run left out, every step that depends on a value that is not known before the run, the diffs of the files that would change, and the handlers.
- The output of the scenario is not written as in a run. The report can show it.
- No part of the report shows a value that is not public. A file with sensitive content has no diff.

`--exit-code` takes no value and makes the exit status say what the dry run found. It is valid only together with `--dry-run`; without it, it is an error of the command line (status 2).

| Status | The dry run ([dry-run.md](dry-run.md), section 4) |
|---|---|
| 0 | Found nothing to do. A run would change nothing: the machines have the state that the scenario describes |
| 4 | Found a difference |
| 5 | Cannot say. Work is left, and no planned operation has `changed: true` |

A dry run without `--exit-code` ends with 0 in all three cases. The event `end` has the counts behind the status ([events.md](events.md), section 6), with the option and without it.

A diff during a run, without `--dry-run`, is left out for now.

## A run on a remote machine

A tool can run a scenario on another machine and show here what it does. The run then belongs to that machine: a lost connection, a closed terminal or a computer that sleeps does not end it. This part is optional. A tool that has `--remote` has `attach` and `cancel` too, and all three do what this section says.

```text
tool run --remote=host [--remote-dir=dir] [options of run] scenario.rcl [arguments of the scenario]
tool attach [--remote-dir=dir] host [id]
tool cancel [--remote-dir=dir] host id
```

`run --remote` builds the scenario for the machine `host`, copies the program there, starts it, and shows its report until the run ends. `attach` shows a run that was started before, from its beginning, on this computer or on another one. `cancel` asks a run to end.

With `local` as `host`, all three commands are about the machine of the tool (section "The machine of the tool").

It is one run on one machine. In the scenario, `local` is the machine `host`, and the sessions of the scenario start there. So a scenario can reach further machines from there, also with `--inventory`. Such a session finds the keys and the known hosts of that machine, and not those of this computer.

### The connection

The tool calls the program `ssh` of this computer. `host` is a destination as `ssh` takes it, such as `app1`, `deploy@app1` or `ssh://deploy@app1:2222`. The configuration of the user, the keys, the agent and the known hosts work as in a call by hand. A `host` that is empty or starts with a hyphen is an error of the command line.

- Every call makes a connection of its own, also if the configuration shares one (`ControlPath`): the loss of a shared connection shows late or never.
- The machine needs a POSIX shell with the name `sh` and the tools `cat`, `chmod`, `cksum`, `dd`, `find`, `id`, `ls`, `mkdir`, `mv`, `rm`, `sleep`, `uname` and `wc`, and on macOS `ps`. It needs no tool of Runcil.
- Until the start, a connection that fails ends the command. Only the copy of the program is continued a few times.
- After that, the tool connects again as often as it is needed, without a limit, and waits at most ten seconds between two tries. It says on standard error that the connection is lost, and when the last part of the report came. It says nothing if the report is a stream of events (`--events json`), which has no place for such a line.

### The machine of the tool

A run without `--remote` belongs to the terminal and to the program that started it: a hang-up cancels it (section "Cancellation"), and its report goes to one place. `--remote=local` starts a run that belongs to the machine. A lost login, a closed terminal and the end of the program that called the tool do not end it, and `attach local` shows it again.

The rules are those of a remote machine, with these differences:

- The tool calls the shell `sh` of this machine in the place of `ssh`, in a session of its own (`setsid`). So no signal of the terminal reaches the run, and there is no connection to lose. A machine that `ssh` knows as `local` is `ssh://local`.
- The working directory of the program is that of the tool. A path in the arguments means the same as without `--remote`. The program inherits the environment of the tool except for `VAULT_TOKEN`, `VAULT_SECRET_ID`, the variables `RUNCIL_SECRET_…` and any variable that supplied a secret.
- The tool can run a program that was built before (section "A program that was built before").
- A service manager can end the processes of a unit when the unit stops. With systemd, this concerns a service whose `KillMode` is neither `process` nor `none`, and the units of a user without lingering, which stop with the last login (`loginctl enable-linger` changes that). A run that starts in such a place would end with it, so the tool says so and starts nothing. `systemd-run --scope` starts the tool in a unit of its own.

The directory of the runs is the same as for a run that another computer starts here, so `attach local` and `cancel local` know those runs too.

### The start

The build target is the system and the processor of the machine (section "The build target"). A machine for which the tool cannot build is an error before anything is copied.

1. The tool chooses the id of the run ([language.md](language.md), section 6.4). The record of the run on the machine has this id too.
2. It copies the program, unless the machine has it already. A copy that a lost connection cut off is continued. The program gets its name only when it is complete.
3. It lets the program check its command line there, and run nothing. So an invalid argument, a directory whose programs may not run, and a program that does not fit the machine are errors before the start.
4. It obtains the values of the secrets and sends them in one line. For a program without secrets the line is empty, and the machine waits for it too. A line that is not complete starts nothing.
5. The machine makes the file `report` of the run and starts the program.

The machine makes this file only if it is not there (`set -C` of the shell), and only one call can do that. So the program starts at most once, also if a connection is lost during the start and the tool has to ask again.

- The program has no terminal, and it ignores `SIGHUP`. Its standard input is empty, and its working directory is the home directory of the user. So it cannot ask a person: a `prompt` in the scenario fails there.
- The options of the program and the arguments after the path go to the program as they are. A path in them is a path on the machine. There are two exceptions. The tool reads the files that `--args-file` and `--inventory` name on this computer, and copies them into the directory of the run. The options that name sources of secrets (`--secret-env`, `--secret-file`, `--secret-fd`, `--secrets-fd` and `--identity-file`) are for the tool, and the run on the machine does not get them.
- The tool obtains the values of the secrets on this computer, from the sources of [secrets.md](secrets.md), section 8, and gives them to the program with `--secrets-fd`. In a run over an inventory these are also the secrets of the wrapper ([inventory.md](inventory.md), section 5). So the tool asks here for the passwords of `--ask-password` and `--ask-become-password`. No value is in a file, in an argument or in a variable of the environment of the machine.
- Where the login manager of the machine ends the processes of a user with the login, as systemd does with `KillUserProcesses=yes`, a run would not outlive its connection. The tool says so and starts nothing.

### The directory of a run

The tool keeps its files on the machine below `runcil/remote`, next to the directory of the records that the user has there without an option (section "The directory", entries 3 to 5). `--remote-dir` names another directory. The directory has the mode `0o700` and every file `0o600`, and a program `0o700`. A directory that belongs to another user, or that others can enter, is an error.

| Path | Content |
|---|---|
| `programs/DIGEST` | A program. `DIGEST` is the SHA-256 of its bytes, in lower-case hexadecimal |
| `runs/ID/files/` | The files of `--args-file` and `--inventory` |
| `runs/ID/prints` | Nothing. The file is there if the program only prints a text, such as its help, and starts no run. `attach` without an id passes over it |
| `runs/ID/report` | What the program writes to standard error: the progress, or with `--events json` the events |
| `runs/ID/output` | What the program writes to standard output: the output of the scenario |
| `runs/ID/process` | The id of the process that runs the program, and what tells it from a later process with this id |
| `runs/ID/status` | The exit status of the program. The file appears when the run has ended |

From these files the tool knows the state of a run:

| The machine has | The state |
|---|---|
| No `report` | It did not start |
| `report`, and no `process` yet | It is starting |
| No `status`, and the process lives | It runs |
| `status` | It ended |
| No `status`, and no such process | Something ended the program, or the machine was restarted. Nobody knows how far it came |

- A start that finds `report` starts nothing and follows the run.
- `process` appears a moment after `report`, and `status` a moment after the end of the process. A tool waits for each of them for some seconds. If one does not appear, something ended the start or the program, and the run is in the last state of the table.

When a run starts, the machine removes the programs that no run used for 7 days, and the directories of runs that ended more than 30 days ago.

### What the tool shows

The tool writes the bytes of `report` to its standard error, in their order, each byte once. It counts them. After a lost connection it goes on behind the last one, so everything that happened in the meantime follows at once, and then the report is live again. `attach` starts with the first byte.

- If the standard error of the tool is a terminal, the program reports as on a terminal (`--progress=terminal`), unless the command line gives `--progress`. A tool whose standard error is no terminal leaves the escape sequences of such a report out.
- After the end of the run the tool writes `output` to its standard output, and ends with the exit status of the run.
- A run whose program a signal ended, or that is not there any more, has no exit status of its own. The tool says so and ends with the status 1.
- An error of the connection or of the machine before the start, and an id that the machine does not know, end the command with the status 2. A scenario that does not pass the check gives the status 3, as without `--remote`.
- `SIGINT`, `SIGTERM` and `SIGHUP` end the tool and not the run. The tool says that the run goes on, and names the commands that show it and that cancel it. It ends with the status 1.

`attach` without an id takes the run that started last. If the machine has no run, that is an error with the status 2.

`cancel` sends `SIGTERM` to the program, which cancels the run in order (section "Cancellation"). It does not wait for the end, which `attach` shows. A run that has ended already is no error.

## Handlers that did not run

A run can leave handlers that were notified and did not run, mostly one that fails or is canceled ([language.md](language.md), section 27.7). At its end, the progress lists each of them with its name, its position and its machine. With `--events json`, each of them is an event `handler` with the state `pending` instead. The record of the run has a line for each (section "The record of a run").

`--run-handlers` makes handlers count as notified when their scope starts, so they run at the end of the scope if its steps succeed. Over the tries of a step they run once. A second run with the option performs the handlers that the first run left. Its value says which:

| Value | The handlers |
|---|---|
| `all` | Every handler of the program |
| A name, as in `restart` | Every handler with this name, in every scope and in every module of the program |
| A position, as in `app.rcl:3:9` | The handler whose name stands there: the field `at` of the event `handler` and of the line in the record |

```text
program --run-handlers restart
program --run-handlers reload,modules/web.rcl:12:9
program --run-handlers all
```

- A list has a comma between two entries. Two scopes can declare handlers with one name, and a position tells them apart.
- A handler that the option does not name follows the usual rule: it runs if a step of this run notifies it.
- `all` stands alone. A handler with the name `all` is chosen by its position.
- The option names no machine. In a run over an inventory, `--limit` selects the hosts ([inventory.md](inventory.md), section 3).
- A program that was killed left no line of its handlers, and its record has no last line. Nobody knows which handlers were pending, so the next run takes `all`.

The command line is not valid, with the status 2, if the option stands twice, if its list is empty or has an empty place, if `all` stands beside another entry, or if the program has no handler with a name or at a position that the list gives. The message names the entry. Nothing runs.

## Tags

A scenario marks steps with tags ([language.md](language.md), section 40.8), and a run can perform the steps of some tags only. [execution.md](execution.md), section 11, defines which steps such a run performs.

| Option | Meaning |
|---|---|
| `--tags list` | The run performs the steps that have one of the tags of the list |
| `--skip-tags list` | The run leaves out the steps that have one of the tags of the list. It wins over `--tags` |
| `--list-tags` | Prints the tags of the program and runs nothing |

- A list is one tag, or several with a comma between two: `--tags patch,security`. A tag is a symbol (language.md, section 40.1), so a list needs no quotes in a shell. The option takes its value in the two forms of an option of a program: `--tags=patch` and `--tags patch`.
- `--tags` and `--skip-tags` can each be given several times. The lists of one option are joined, and a tag that is named twice counts once.
- The tags of a program are the symbols of the annotations `@tags` and `@unit.tags` of its files, for its build target.
- `--list-tags` takes no value. It prints every tag of the program on a line of its own, in ascending order of the bytes of the names, to standard output, and ends with the status 0. Like `--help`, it binds no arguments and runs nothing, so a required parameter that is missing is no error. A program without tags prints nothing. `--help` and `--version` come first: with one of them, `--list-tags` prints nothing.
- The command line is not valid, with the status 2, if a list is empty, if it has an empty place before, between or after its commas, if it holds a text that is no symbol, or if `--list-tags` has a value or is given twice.

Before its first step, a program checks the selection of its command line. Each of these ends it with the status 2:

| Situation | What the program reports |
|---|---|
| `--tags` or `--skip-tags` names a tag that the program does not have | The tag. `--skip-tags` is as strict as `--tags`: a misspelled tag would perform the step that it was meant to leave out |
| The command line has `--tags` or `--skip-tags`, and the selection holds no operation | That nothing is selected |
| A step of the run reads a step that the run leaves out (execution.md, section 11.5) | `RCL2012`, with the position of the read as `file:line:column`, and the position of the step that is left out in the same form |

These are errors of the command line. Nothing runs: no step, no session, and no record of a run.

A selection whose output reads a step that is left out writes no output (execution.md, section 11.5). The program says so in a warning.

The record of a run names its selection (section "The record of a run"), and so does the event `end` ([events.md](events.md), section 6). A dry run takes the same options ([dry-run.md](dry-run.md), section 1), and so does a run over an inventory ([inventory.md](inventory.md), section 7.4).

## The record of a run

Every run writes a record: who ran which program, on which machine, with which arguments, how the run ended, and what it changed. The record is an audit log. It holds no result of an operation.

A program writes the record on the machine that runs it, and `run` executes a program, so a run of `run` writes one too. A run starts when its arguments are bound and its secrets are loaded (section "Argument file"; [secrets.md](secrets.md), section 8). A command line that ends with the status 2 or 3 starts no run and writes no record. A dry run writes no record: it changes nothing, and it leaves nothing on the machine that runs it. A caller that keeps what its dry runs found keeps their events ([events.md](events.md)). `--help` and `--version` run nothing.

### The directory

The record goes into the first directory of this list:

1. The directory that `--history` names.
2. The directory that the environment variable `RUNCIL_HISTORY` names, if it is set, is not empty and is not `off`.
3. `runcil/history` in the directory that `XDG_STATE_HOME` names, if that is an absolute path.
4. For root, the user with the id 0: `/var/lib/runcil/history` on Linux and `/var/db/runcil/history` on macOS.
5. For every other user: `.local/state/runcil/history` in the directory that `HOME` names.

`--no-history`, or `RUNCIL_HISTORY=off`, turns the record off. `--no-history` wins over everything, and `--history` wins over `RUNCIL_HISTORY=off`. Root has a place of its own, so that a run under `sudo` leaves no file of root in the home directory of a user.

`--history` takes a path, in the two forms of the options of a program (section "Options of a program"). `--no-history` takes no value. Like every option of a program, both can stand before the path of `run`. The command line is not valid, with the status 2, if it gives both options, gives one of them twice, gives `--history` an empty value, or gives `--no-history` a value.

A directory that does not exist is created with its parents, with the mode `0o700`, so that only its owner can enter it. A file of a record has the mode `0o600` from the moment it is created.

### The file

Every run has a file of its own. Its name is the start time of the run in UTC as `YYYYMMDDTHHMMSSZ`, a hyphen, the id of the run, and `.jsonl`, for example `20261222T091403Z-63602871-b334-45a5-8984-62b452e2f92a.jsonl`. The names sort by the start time.

The id is `run.id` and the start time is `run.started` ([language.md](language.md), section 6.4). The id has 1 to 64 characters, each a lower-case ASCII letter, a digit or a hyphen, and does not start with a hyphen. The program chooses it so that no other run has it, for example as a random UUID in lower case. A run with `--no-history` has an id too.

- The file holds JSON lines: each line is one JSON object in UTF-8, followed by a line feed.
- The first line is written when the run starts. Every other line is appended as soon as it is known, with one write.
- The file is flushed to permanent storage once, after the last line. A line that was written survives the end of the program without that; only a loss of power can lose the last lines.
- A line without a line feed at the end of the file is not part of the record: the program ended while it wrote that line.
- A record without a last line belongs to a run that still goes on, or to a program that was killed before its end.
- A value is written in the notation of data files ([values.md](values.md), section 16) and redacted as in events ([events.md](events.md), section 1): a value that is not public is `{"$redacted": true}`, in the arguments, in the key of an iteration and in the message of a failure ([secrets.md](secrets.md), section 7).

### The lines

Every line has the field `record`, which names its kind. The directory [history/](history/) holds a JSON Schema for each kind. A reader ignores a field that it does not know.

| `record` | Written | Fields |
|---|---|---|
| `start` | First, when the run starts | `version`, the version of this format, `1`; `id`; `started`; `program`; `args`; `tags`; `skipTags`; `labels`; `user`; `machine` |
| `step` | When a step ends that failed, or whose result has `changed` other than `false` | `time`; `at`; `path`; `depth`; `operation`; `title`; `module`, `group`, `index`, `key` and `machine` as in events; `status`; `changed`; `error` |
| `handler` | When the scope of a handler that was notified and did not run ends | `time`; `at`, the position of the name of the handler in its declaration; `name`; `machine`, the machine of the target of its scope |
| `host` | In a run over an inventory, when the outcome of a host is known. For a host that did not start, this is the end of the run | `time`; `name`, the name of the host; `outcome`; `error` |
| `end` | Last, when the run ends | `ended`; `status`; `exitStatus`; `steps`; `error` |

- `started`, `ended` and `time` are times in RFC 3339 with the fraction of the second, in UTC, as `time` of an event. `time` is when the line was known.
- `program` has `entry`, the path of the entry file; `tool`, the name and the version of the tool that built the program, as in `runcil 0.3.1`; and `files`, which maps the path of every file of the project that the program was built from to the SHA-256 of its bytes, in lower-case hexadecimal. These files are the entry file, every module that it imports directly or through another module, every external template and every file of `@embed` that they name, and the files of the packages below `.runcil/packages/` that they import ([project.md](project.md)). A path is relative to the root of the project. The prelude and the standard packages come with the tool and are not listed: `tool` stands for them.
- `args` holds the values that the command line and the argument file gave, by the names of the parameters. A parameter that took its default is not listed.
- `tags` and `skipTags` hold the tags that `--tags` and `--skip-tags` gave, each tag once, in ascending order of the bytes of the names (section "Tags"). A run without the option has no such field.
- `labels` maps the keys of the labels to their values, as strings (section "Labels"). A run without a label has no such field.
- `user` is the name of the user that runs the program, or its id as a string if the user has no name. `machine` is the host name of the machine that runs the program.
- A step is a step of [events.md](events.md), section 3: an operation, a module invocation, a group, or an iteration of a repeated step. A step that was skipped, or that succeeded with `changed: false`, has no line. `status` is `"success"` or `"failed"`, and `changed` is that of the result. A failed step has `error`, with the `code` and the `message` of its failure, and with `inside` as in the event `finished` ([events.md](events.md), section 3), also when `allowFail` let the run go on.
- `outcome` is `"changed"`, `"unchanged"`, `"failed"`, `"notReached"` or `"notStarted"` ([inventory.md](inventory.md), section 7.1). A host that failed or was not reached has `error`, with the `code` of its failure. The steps of the wrapper itself have no line ([inventory.md](inventory.md), section 5). The steps of the entry scenario on each host have lines as in every run.
- `status` is that of the event `end`, `"success"` or `"failed"`; a canceled run has failed. `exitStatus` is the exit status of the program (section "Exit status"). A failed run has `error`, with `code`, `message`, `at`, `frames` and `inside` as in the event `end` ([events.md](events.md), section 6).
- `steps` counts the steps of the run that ended or were skipped, each iteration on its own, by four keys: `ok`, succeeded with `changed: false`; `changed`, succeeded with `changed` other than `false`; `failed`; and `skipped`. In a run over an inventory it counts the steps of the entry scenario on all hosts.

### Labels

A caller that starts a run for a reason can write the reason into the record: the commit that the program was built from, the job, the ticket, or what triggered the run.

```text
program --run-label revision=3f1c0a7 --run-label trigger=schedule
```

`--run-label` takes a key and a value with an equals sign between them, and stands once for each label. The key ends at the first equals sign.

- A key has 1 to 63 characters: lower-case ASCII letters, digits, `.`, `_`, `-` and `/`. It starts with a letter.
- A value has 1 to 256 characters and no control character.
- A run has at most 32 labels.

The command line is not valid, with the status 2, if a label does not have this form, if a key stands twice, or if there are more labels.

- A label is public. It stands on the command line, where every user of the machine can read it, and no part of a run redacts it. A label must not hold a secret.
- With `--otlp`, the root span has the labels too ([otlp.md](otlp.md)).
- A scenario cannot read a label. What changes the work of a run is a parameter, which the check sees.
- A dry run takes the option. It writes no record, so its labels reach only `--otlp`.

### Old records

When a run ends, after its last line, the program removes the files of records in its directory that started more than 90 days before. It reads the start time from the name of a file, and passes over a file whose name does not have the form of section "The file". The environment variable `RUNCIL_HISTORY_DAYS` sets another number of days, a whole number from 0. `0` keeps every record. A value of another form is a warning, and no record is removed.

### A failure to write

If the directory cannot be created, or a line cannot be written, the program writes one warning on standard error, with the path and the reason, and goes on without the record. A file that cannot be removed is a warning too. A warning never changes the exit status. With `--events json` the warning is an event `warning` ([events.md](events.md), section 7).

### Example

The scenario `app.rcl`:

```rcl
param release: string

handler restart:
    exec "systemctl restart app"

file "/etc/app/app.conf":
    content: "release = $release\n"
    notify: restart
    title: "Writing the configuration"

exec "app migrate":
    title: "Migrating the database"
```

`tool run app.rcl --release=2.4.1` writes the file, and the migration ends with the exit code 1. The handler `restart` was notified and does not run. The run writes this record:

```json
{"record":"start","version":1,"id":"63602871-b334-45a5-8984-62b452e2f92a","started":"2026-12-22T09:14:03.218044Z","program":{"entry":"app.rcl","tool":"runcil 0.3.1","files":{"app.rcl":"1ff419a7c424917975fa7661c652fe31f4310492aca877684a1719adeca5309b"}},"args":{"release":"2.4.1"},"user":"deploy","machine":"build01"}
{"record":"step","time":"2026-12-22T09:14:03.402117Z","at":"app.rcl:6:1","depth":0,"operation":"file","title":"Writing the configuration","machine":"local","status":"success","changed":true}
{"record":"step","time":"2026-12-22T09:14:05.911630Z","at":"app.rcl:11:1","depth":0,"operation":"exec","title":"Migrating the database","machine":"local","status":"failed","changed":null,"error":{"code":"RCL5101","message":"app migrate ended with the exit code 1"}}
{"record":"handler","time":"2026-12-22T09:14:05.911702Z","at":"app.rcl:3:9","name":"restart","machine":"local"}
{"record":"end","ended":"2026-12-22T09:14:05.912390Z","status":"failed","exitStatus":1,"error":{"code":"RCL5101","message":"app migrate ended with the exit code 1","at":"app.rcl:11:1"},"steps":{"ok":0,"changed":1,"failed":1,"skipped":0}}
```

In a run over an inventory, where the session of `db01` could not be opened and `web01` changed:

```json
{"record":"host","time":"2026-12-22T10:02:41.530117Z","name":"db01","outcome":"notReached","error":{"code":"RCL5301"}}
{"record":"host","time":"2026-12-22T10:02:57.004311Z","name":"web01","outcome":"changed"}
```

## Exit status

| Status | Meaning |
|---|---|
| 0 | The run succeeded, the check found no error, all tests passed, the reference was written, or the formatter is done. Help, a version or the history was printed. A dry run came to its end |
| 1 | The scenario ran and failed, the run was canceled, or a test failed. `fmt --check` found a file that would change. A dry run failed or was canceled. The output of a program, or the report of a dry run, could not be written. `convert` did not convert something |
| 2 | The command line or the arguments are not valid, the selection of `--tags` and `--skip-tags` cannot run (section "Tags"), or a file that the command needs cannot be read. A command that runs no scenario and no test cannot write its result, such as the documentation, a formatted or converted file, or a text on standard output. Nothing ran |
| 3 | A scenario has errors of syntax or of the check. Nothing ran |
| 4 | A dry run with `--exit-code` came to its end and found a difference: a planned operation has `changed: true` (section "Dry run") |
| 5 | A dry run with `--exit-code` came to its end and cannot say if a machine differs: work is left, and no planned operation has `changed: true` |
| 6 | The scenario asks for a restart of the machine that ran it: the error of the run is `RCL5010` ([operations.md](operations.md), section 5.3). Restart this machine and run the scenario again |

A program never ends with 3: its scenario passed the check before it was built.

A caller that restarts the machine after the status 6 needs a limit. A scenario whose `reboot` has no guard asks for a restart in every run.

The files that a tool keeps for itself, such as a cache, are not the result of a command. The status for an error in them is the choice of the tool.

## Cancellation

The first interrupt or termination signal (`SIGINT`, `SIGTERM`) cancels the run. So does a hang-up signal (`SIGHUP`), unless the program was started with this signal ignored: a run whose terminal went away ends in order. Hooks then have a limited time to clean up ([execution.md](execution.md), section 8). A second signal ends the cleanup at once. A time limit that the tool puts on the whole run cancels it in the same way.

A canceled run ends with the status 1.

A standard output or a standard error that nobody reads any more, such as a pipe whose reader has ended, is no cancellation. The run goes on to its end, its hooks run, and its record is written. What it writes to that output is lost, and the exit status is the same as with a reader.
