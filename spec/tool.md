# The commands of a tool and the command line of a scenario

This document is normative for tools. It belongs to [language.md](language.md), language version 1.

A tool checks, formats, tests and runs scenarios. This document defines the commands that every tool has, and the command line that a scenario has by its parameters.

A scenario declares its parameters with a name, a written or inferred type, an optional default and a documentation comment. Use the same type for argument validation, help and documentation in both forms ([language.md](language.md#61-parameter-declarations), section 6.1). That is all a command line needs. The options of the command line follow from these declarations, so that `run` and a program that a tool builds from the scenario accept the same arguments and print the same help, with no extra work by the author.

## Scope of this part

The text is written in parts. This part has the commands `run`, `check`, `test`, `doc`, `fmt` and `version`, the project, the command line of a scenario, what a tool writes, dry runs, the exit statuses, cancellation and the handlers that a run left. [secrets.md](secrets.md), section 8, says where a tool and a program get the values of secrets, and [inventory.md](inventory.md) defines runs over the hosts of an inventory. Later parts add the record of runs and further commands. The table of the options of a program (section "Options of a program") already lists their options, because a parameter cannot take them.

## Commands

In the forms below, `tool` stands for the name of the command of a tool, `scenario.rcl` for the path of a scenario, and `path...` for one or more paths.

```text
tool run [options of run] scenario.rcl [arguments of the scenario]
tool check [--target=os/arch] path...
tool test [--target=os/arch] [path...]
tool doc [--format md|json|html] [--show-defaults] [-o path] [--target=os/arch] [project options] [path...]
tool fmt path...
tool fmt --check path...
tool fmt --diff path...
tool fmt -
tool version
```

A command line that names no command, a command that the tool does not have, or an option that the tool does not know, is an error of the command line, with the status 2 (section "Exit status"). `--help` without a command prints the help of the tool, and `--help` after the name of a command prints the help of the command. `--version` without a command prints what `version` prints. Both options print to standard output, end with the status 0, and do nothing else.

A tool can have more commands and more options. This document does not define them, and they do not change the meaning of the commands that it defines.

### run

`run` checks the scenario, builds it into a program for the machine that runs the tool, and executes the program with the arguments after the path. The build target is that machine (section "The build target"), and the check uses its profile ([profiles/README.md](profiles/README.md)). The program runs on that machine, and its exit status is the exit status of `run`.

- A scenario with an error of syntax or of the check is not built. The tool reports the errors and ends with the status 3.
- Everything after the path belongs to the scenario: the options of its parameters, the positional arguments and the options of a program (section "The command line of a scenario").
- The options of `run` itself stand before the path: `--project-root`, `--max-file-size` and `--max-project-size` (section "The project"), the options of a run over an inventory ([inventory.md](inventory.md), section 6), and options of the tool that this document does not define.
- With `--inventory`, and without a parameter of the type `Inventory`, `run` runs the scenario once for each selected host, through the wrapper of [inventory.md](inventory.md), section 5.
- The options of a program can also stand before the path, except `--help` and `--version`, which belong to the tool there. Before the path they mean the same as after it.

A program that a tool builds from a scenario accepts the arguments that `run` accepts after the path.

### check

`check` checks each file that a path names, as the entry file of a scenario, with the files that it imports. A path is a file or a directory. A directory means every file with the extension `.rcl` below it. A path that does not exist is an error of the command line.

- It reports the diagnostics of syntax and of the check on standard error, each with its code and its position as `file:line:column`. It writes nothing to standard output.
- It uses a build target and its profile (section "The build target").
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

List each selected file once. Include its description, its parameters and their options as in [help](#help), its direct imports and the type of its output if present. A file with parameters, scenario items or an output has a usage line. A library of declarations alone has none. List each template declared by a selected file and each template it refers to through a direct import. Use references in the scenario and its declarations, including local template bodies. Exclude references found only in tests. Deduplicate templates by defining file and name. An import alone does not publish the other declarations of that file.

Use the comments of [language.md](language.md#34-comments), section 3.4. Include checked signatures even without a comment. A parameter with no default is required, even if its type admits null. Show the marker of a parameter of a scenario ([language.md](language.md), section 6.7): it says which forms an invocation of the module can write. A template parameter has no command-line option. Show types in source notation. Describe an anonymous record by its fields in order. Never expose an internal type name.

Show that a default exists and hide its source. With `--show-defaults` the author permits publication of single-line scalar literals on parameters of the selected scenarios. Show their source spelling, including any string delimiters. Keep expressions, interpolated strings, template defaults and sensitive values hidden. Omit local values, bodies, tests, resource contents, environment data and physical paths. Authors should review their prose and any literal values before publication.

#### Document data

Use UTF-8 with LF and one final line break. The same inputs and options produce the same bytes across checkout directories and argument orders. Sort entries by path in UTF-8 byte order. Sort templates by defining path, then declaration order. Keep parameters and imports in declaration order. Order the references of each import by declaration in the defining file. Use no timestamps or machine information.

An ID starts with `d-` and the encoded path. Append `--template--` and the encoded name for a template. Append `--param--` and the encoded name to the owner's ID for a parameter. Copy ASCII letters and digits. Encode each other UTF-8 byte as `_` followed by two uppercase hexadecimal digits. Thus `a-b.rcl` and `a_b.rcl` have distinct IDs, `d-a_2Db_2Ercl` and `d-a_5Fb_2Ercl`. Aliases and positions play no part.

The JSON object has `version` equal to 1 and two arrays, `entries` and `templates`. Include empty arrays. Omit absent optional properties. Readers may ignore new optional properties. A change to the meaning or kind of an existing property requires a new version.

| Object | Properties |
|---|---|
| Entry | `id`, `path`, optional `doc` and `usage` strings, arrays `params` and `imports`, optional `output` |
| Import | `alias`, resolved `path`, array `refs` of template IDs |
| Template | `id`, `path`, `name`, optional `doc`, array `params` and `output` |
| Parameter | `id`, `name`, `type`, boolean `required`, optional `doc`. Scenario parameters also have the option string `option` and boolean `positional`, and a parameter with a marker has the string `marker`: `single`, `command` or `utf8`. A parameter with a default has either `defaultRedacted` equal to true or a `defaultSource` string |
| Output | The checked `type` as a string |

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
- With several files, the exit status is the greatest status that one of them gives.

### version

`version` prints the version of the tool and the language version that it implements to standard output, and ends with the status 0. The form of the text is the choice of the tool.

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

A program is built for one build target: an operating system and an architecture ([language.md](language.md#403-the-build-target), section 40.3). The target selects the source through `@build` and `@unit.build`, and the check uses the profile of its operating system ([profiles/README.md](profiles/README.md)).

- `run` builds a program for the machine that runs the tool. Its target is the operating system and the architecture of that machine, and `run` has no option for another one.
- `check`, `test` and `doc` take the same target, unless `--target=os/arch` names another, as in `--target=linux/arm64`. A value of another form, or with an operating system or an architecture that section 40.3 does not list, is an error of the command line.
- On a machine that section 40.3 does not list, `check`, `test` and `doc` need `--target`, and `run` is an error of the command line.
- `fmt` needs no target. It formats every branch.

The target is decided before the first file is read, and every stage of a command uses it. Selection happens before the check, as language.md, section 40.5, says. Apart from its syntax and its conditions, a removed owner plays no part in a diagnostic, a test, a document or a program: `doc` lists no parameter that the target removes, and `test` runs no test that it removes.

A file that a directory selects and that the target excludes by `@unit.build` is left out, as if it were not there. A file that a path names directly and that the target excludes is the error `RCL2108`, as an excluded entry file of `run` is. A selection of `doc` whose files are all left out is empty.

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
| `--args-file` | Reads arguments from a file | Section "Argument file" |
| `--events` | `text` or `json`: what the run reports on standard error | Section "What a tool writes" |
| `--verbose` | Shows the output of processes | Section "What a tool writes" |
| `--secret-env`, `--secret-file`, `--secret-fd` | Give the value of a secret | [secrets.md](secrets.md), section 8 |
| `--dry-run`, `--exit-code` | Make a dry run, and let its exit status say if work is left | Section "Dry run" |
| `--inventory`, `--limit` | Name the hosts of a run | [inventory.md](inventory.md), section 3 |
| `--forks` | How many hosts of an inventory run at the same time | [inventory.md](inventory.md), section 6 |
| `--max-failures` | After how many failed hosts of an inventory no new host starts | [inventory.md](inventory.md), section 6 |
| `--run-handlers` | Makes every handler of the run count as notified | Section "Handlers that did not run" |
| `--history`, `--no-history` | Choose where the record of a run goes, or turn it off | A later part |

`--help` and `--version` print to standard output, end with the status 0 and run nothing. With one of them, the arguments are not bound, so a required parameter that is missing is no error.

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

After that, the parameters are bound (language.md, chapter 6): a parameter that got no argument takes its default, and a required parameter without an argument is an error. A session that the entry scenario requires is an error too, because nothing binds it ([sessions.md](sessions.md), section 3). All errors of the arguments are reported together, and nothing runs.

### Help

`--help` prints what the declarations of the scenario say, and adds nothing to them that the author did not write:

- For every parameter: its option, its type, whether it is required, its default as the source writes it, and its documentation comment.
- The primary parameter, marked as the positional argument.

It also lists the options of a program.

The layout of the help text is the choice of the tool.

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
| The output of processes | Nowhere, unless `--verbose` is given |

- After a run that succeeded, the output of the scenario is written as the text of `json(output)` ([values.md](values.md), section 12.1) and a line feed. Nothing else is ever written to standard output during a run, so the output can be piped into another program. A scenario without an output writes nothing there.
- The text of `message` is written with a line feed after it, in the order of the run.
- The error of a failed run names its code and its position as `file:line:column`. The rest of that line, and the form of the progress, are the choice of the tool.
- `--verbose` also shows the standard output and the standard error of every process on standard error. It shows nothing of a result that is sensitive. With `--events json`, the output is in the stream instead, as `output` events ([events.md](events.md), section 3).
- `--events json` writes the events of the run to standard error as a stream, in place of the progress. The text of `message` is then in the stream, and the error of a failed run is its last event; no text follows it. [events.md](events.md) defines the events. An error before the run, such as an invalid argument, is text as without the option. `--events text`, the default, is the progress for a person.

## Dry run

`--dry-run` makes a dry run ([dry-run.md](dry-run.md)): the program goes through the scenario, performs what only reads, and leaves out everything that would change a machine. It is an option of a program (section "Options of a program") if the tool that built the program has dry runs ([dry-run.md](dry-run.md), section 1).

- The rest of the command line is that of a run: the arguments, the argument file and the secrets. The check, the binding of the arguments and their errors are the same.
- A session is opened when an operation that the dry run performs needs it ([dry-run.md](dry-run.md), section 8).

| What | Where |
|---|---|
| The report of the dry run ([dry-run.md](dry-run.md), section 9.3) | Standard output |
| The text of `message`, and progress | Standard error |
| The error of a dry run that failed | Standard error |

- The report names every step that a run would perform and the dry run left out, every step that depends on a value that is not known before the run, the diffs of the files that would change, and the handlers.
- The output of the scenario is not written as in a run. The report can show it.
- No part of the report shows a value that is not public. A file with sensitive content has no diff.

`--exit-code` takes no value and makes the exit status say whether work is left. It is valid only together with `--dry-run`; without it, it is an error of the command line (status 2).

A dry run without `--exit-code` ends with 0 also when work is left. With the option, 0 means that a run would change nothing: the machines have the state that the scenario describes.

A diff during a run, without `--dry-run`, is left out for now.

## Handlers that did not run

A run that fails or is canceled can leave handlers that were notified and did not run ([language.md](language.md), section 27.7). At the end of such a run, the progress lists each of them with its name, its position and its machine. With `--events json`, each of them is an event `handler` with the state `pending` instead.

`--run-handlers` takes no value. With it, every handler of the run counts as notified when its scope starts, so it runs at the end of its scope if the steps of the scope succeed. A second run with the option performs the handlers that the first run left, together with every other handler of the scenario.

## Exit status

| Status | Meaning |
|---|---|
| 0 | The run succeeded, the check found no error, all tests passed, the reference was written, or the formatter is done. Help or a version was printed. A dry run came to its end |
| 1 | The scenario ran and failed, the run was canceled, or a test failed. `fmt --check` found a file that would change. A dry run failed or was canceled |
| 2 | The command line or the arguments are not valid, a file that the command needs cannot be read, or the tool cannot write the documentation. Nothing ran |
| 3 | A scenario has errors of syntax or of the check. Nothing ran |
| 4 | A dry run with `--exit-code` came to its end, and work is left: at least one step is planned or unknown ([dry-run.md](dry-run.md), section 4) |

A program never ends with 3: its scenario passed the check before it was built.

## Cancellation

The first interrupt or termination signal (`SIGINT`, `SIGTERM`) cancels the run. So does a hang-up signal (`SIGHUP`), unless the program was started with this signal ignored: a run whose terminal went away ends in order. Hooks then have a limited time to clean up ([execution.md](execution.md), section 8). A second signal ends the cleanup at once. A time limit that the tool puts on the whole run cancels it in the same way.

A canceled run ends with the status 1.
