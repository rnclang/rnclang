# Files of the project in a program

This document answers [#468](https://github.com/rnclang/rnclang/issues/468): whether the language needs the block `resources`. It is an audit with a recommendation. The owner of the language chose another form than the one that the audit recommended: section 9.

## 1. Result

- **The function is needed.** A scenario has to carry files of its project, and `fs.read` reads the machine of the run.
- **The block is not.** No property of chapter 23 needs a declaration.
- **Recommendation: replace the block by two functions**, `project.text("./x")` and `project.bytes("./x")`. The path is a string literal. The grammar loses a rule and the word `resources`, and needs nothing new.
- **The names are open.** Section 6 has the candidates.

## 2. What uses the block now

| Place | Use |
|---|---|
| `language.md` | Chapter 23, and rules or mentions in chapters 6, 8, 13, 22, 28, 33 and 40 |
| The grammar | The rules `Resources` and `Asset`, and one of the words that start a declaration |
| `format.md`, `tool.md`, `secrets.md`, `execution.md`, `network.md` | One rule or one example each |
| The conformance suite | 9 blocks in 5 files |
| `std/`, `examples/`, the README | Nothing |
| `runcil convert` | The only large user: a task `copy` with a file of the role |

The word costs something in files that do not use the block too. `resources` is a predeclared name, so `param resources: map[string]` is the error `RCL2006` in every scenario.

## 3. What was measured

The sample is that of [jinja2.md](jinja2.md), section 2: 20 public projects with 24 535 tasks that a YAML reader finds in `tasks` and `handlers`.

| Files of a role in `copy` | Tasks |
|---|---|
| The path is a literal | 55 |
| The path is computed, in 80 tasks from the element of a loop | 188 |
| The text stands in the task, as `content` | 278 |

Of the 55 literal paths, 34 are text files, 20 are directories, and one file is not in the repository. No file is binary. The median size is 737 bytes and the largest file has 20 KB.

- **A file is used once.** 53 of the 54 different paths stand in one task of their role, and one stands in two.
- **A task file needs one.** 38 of the 45 task files with such a task have exactly one.
- **The converted scenarios show the same.** The converter writes 35 resources for these projects, in 31 of 886 scenarios. Each is used once, as `content:` of `file`.

So the common case is one small text, used in one place. It is the case where the block costs most: three lines and a name for a value that nobody names again.

A sample of roles says little about hand-written scenarios. It has no file for a template or for a default, because Ansible has other ways for both.

## 4. Which properties need a declaration

| Property of chapter 23 | Needs a declaration? |
|---|---|
| The path is a literal | No. The checker can demand it of an argument. `render` demands the name of a template as its first argument already |
| The check reads the file, and an error has the position of the path | No. The path has a position in a call too |
| Text is valid UTF-8 | No. It follows from the function |
| The value is no constant expression | No. Section 8.10 makes the same exception for `render` |
| The file belongs to the project, with its size limits and its digest | No. The files of a project are found through imports, templates and resources. A call is one more place to look, at the cost of a walk through the expressions |
| A module sees its own files only | No. A path in a call is relative to the file that holds the call |
| `@build` can leave it out | No. The step with the call has the directive. Today the directive covers the whole block, not one file of it |
| Templates, operations and defaults can use it | No. All of them can call functions, and none of them sees `values`. This is what a declaration under `values` could not do |
| One file has one name in several places | Only here. A value of the scenario covers steps. A template and a step that use one file both write its path |

A program holds a file once, also if two calls name it.

## 5. Other languages

| Language | Form | Path |
|---|---|---|
| Rust | `include_str!("x")`, `include_bytes!("x")` in an expression | A string literal, relative to the source file |
| Zig | `@embedFile("x")` in an expression | Known at compile time, relative to the source file |
| Jsonnet | `importstr "x"` in an expression | A string literal. A computed path is an error |
| Terraform | `file("x")` in an expression | Any expression. The file must exist before the run starts, and the documentation warns about files that a step creates |
| Go | `//go:embed x` before a variable of the package | Patterns, so one variable can hold a directory |

Four of the five read a file inside an expression, and three demand a path that the compiler knows. Go has a declaration because its files are a file system with patterns. Nobody in this list has a block that maps names to files.

Two problems come back. Users of [Rust](https://users.rust-lang.org/t/could-include-str-accept-a-static-str-instead-of-a-string-literal/19897) and of [Jsonnet](https://www.github.com/google/jsonnet/pull/805) ask for computed paths. [Terraform](https://developer.hashicorp.com/terraform/language/functions/file) has to warn that `file` does not read what a run writes. A literal path avoids the second problem, and the name of the function should say that the file is not on the machine.

## 6. The forms

The same scenario with a file for a default, for a template, for a step, and a binary:

```rcl
resources:
    tuningFile: text "./files/99-tuning.conf"
    logo: bytes "./files/logo.bin"

param tuning: string = resources.tuningFile

file "/etc/sysctl.d/99-tuning.conf":
    content: resources.tuningFile

file "/srv/logo.bin":
    content: resources.logo
```

```rcl
param tuning: string = project.text("./files/99-tuning.conf")

file "/etc/sysctl.d/99-tuning.conf":
    content: project.text("./files/99-tuning.conf")

file "/srv/logo.bin":
    content: project.bytes("./files/logo.bin")
```

| | The block | The block with another word | Two functions |
|---|---|---|---|
| Lines for one file | 3 and a name | 3 and a name | None |
| Words of the grammar | 1 | 1 | None |
| Names that a parameter cannot have | 1 | 1 | None: functions have a name space of their own |
| All files in one place | Yes | Yes | No. The record of a run lists the files of its program ([tool.md](../spec/tool.md)), and so does `build --manifest` of `runcil` |
| One file in a template and in a step | One path | One path | The path twice |
| New for a reader | A record and a form `text "x"` that nothing else has | The same | A call |

The present parser and formatter of `runcil` accept the second scenario as it is. Only the checker says that there is no such function (`RCL2003`).

Two more forms were looked at and left:

- **An argument `source` of `file`.** It covers `content:` only, not `stdin`, not the text of `iptables.rules` and not a default. In Ansible the same word can also mean a file of the machine.
- **`text "./x"` in an expression**, as in Jsonnet. It reads like the invocation of an operation.

### The name

- `project.text` says where the file is, and that it is no file of the machine. This is the recommendation.
- `embed.text` says what happens. `embed` puts the fields of a record type into another one, so the word would have two meanings.
- `file.text` is short. Next to the operation `file` and to `fs.read`, a reader would look for the file on the machine.
- `resource.text` keeps the word whose meaning is the first complaint of the issue.

## 7. What would change

1. **Specification.** Chapter 23 describes the two functions. The rules `Resources` and `Asset`, the word and the predeclared name go. `functions.yaml` gets two entries with a rule for the literal path, as `render` has one for its template. The mentions of section 2 follow.
2. **Compiler.** The loader looks for the calls in the expressions of a file, the checker demands the literal, and the formatter loses a kind of declaration. The plan, the store of the files and the generated program stay.
3. **`runcil convert`.** It writes the call in place, and no longer has to find a free name.
4. **Runtime.** Nothing.

A computed path stays an error. So the 188 tasks with a computed path stay without an answer, as they are with the block, because the check has to know every path. A function for all files of a directory would be a feature of its own, with a measurement of its own.

## 8. Found on the way

Section 13.9 said that a module can be imported for its resources. Section 13.13 says that a module exports none, and that is the rule.

## 9. The decision

The owner chose an annotation in the place of the value:

```rcl
file "/etc/sysctl.d/99-tuning.conf":
    content: @embed("./files/99-tuning.conf")

file "/srv/logo.bin":
    content: @embed.bytes("./files/logo.bin")
```

`@` already marked what is fixed before a run, so a reader sees at the place of use that the file is read by the check. The path needs no exception, because an annotation takes no expression as an argument.

`@embed` is no special case of the grammar. All annotations have one form now, and the definition of each one says where it stands, before which owners, and what it takes ([language.md](../spec/language.md), section 40.2). The grammar had the places of `@build`, `@nolint` and `@tags` in ten rules before.

Measured with `tools/grammar_conflicts.py` and `tools/grammar_corpus.py`, before and after the change:

| | Before | After |
|---|---|---|
| Productions | 188 | 185 |
| Rules without `?`, `*` and `+` | 533 | 517 |
| Conflicts of a parser with one token of lookahead | 154 | 141 |
| Groups of LR(1) conflicts | 35 | 33 |
| LR(1) states of a file, and of an expression | 4289, 1596 | 4345, 1722 |
| Inputs with two readings | 0 | 0, in 2139 inputs that the grammar gives and in the 2,058,160 inputs of `tools/grammar_exhaustive.py` |

So the grammar has fewer rules and fewer places where a parser has to look further. It has more states, because an annotation can stand in an expression.

An annotation is not confused with its neighbors for these reasons:

- `@[key]: value` has a bracket directly after the `@`, and an annotation has a name.
- An annotation before an owner stands on a line of its own. No step, no field and no element of a list starts with `@`.
- In the place of a value, an annotation always has its parentheses, and it has no payload. So a colon after it belongs to the construct around it.

Annotations that a scenario declares are a question of their own: [#513](https://github.com/rnclang/rnclang/issues/513).
