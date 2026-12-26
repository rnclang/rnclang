# Annotations that a scenario declares

This document answers [#513](https://github.com/rnclang/rnclang/issues/513): whether a scenario should be able to declare annotations of its own, and in which form. It is research with a recommendation. The owner of the language decides, and nothing in `spec/` changes before that. The terms are those of [language.md](../spec/language.md), chapter 40.

## 1. Result

| Level | Recommendation | Reason |
|---|---|---|
| 1. Metadata, which tools read | Not now. Section 6 has a form for the day when a tool needs it | In 20 public projects almost nobody writes such data in comments, and no tool of ours would read it |
| 2. A name for other annotations | Leave it out | A definition cannot hold `@build` (section 5). Then it is a name for tags and for reasons of `@nolint`, and that would shorten about 1 % of the tasks |
| 3. A value | Leave it out as an annotation | It is a function that runs during the check. What a scenario lacks is a constant that every part of a file sees and a module exports. That is a question of its own |

Nothing has to be prepared. The grammar reads any name with symbols and string literals already, and the definitions are a table.

## 2. What was measured

The sample is that of [jinja2.md](jinja2.md), section 2: 20 public Ansible projects. `tasks/` and `handlers/` have 3109 files with 17 316 tasks and 1051 blocks, so 18 367 places for an owner annotation. A comment or a list of tags in Ansible is what an annotation would be here.

This shows what people repeat. It cannot show what a library of somebody else would do with a mechanism that does not exist, so section 3 looks at other languages.

**Metadata.** What stands in comments:

| In a comment | Count | Projects or remarks |
|---|---|---|
| The address of an issue or a change | 73 | 11 projects |
| The number of a ticket, such as `INFRA-123` | 20 | |
| `TODO`, `FIXME` | 61 | |
| "deprecated" | 10 | |
| An owner, a reviewer | 1 | |

They are written for the reader of the code. No tool of these projects reads one.

**Lists of tags.** 2352 places have tags, and 851 have more than one. 476 places have a list of several tags that stands again in the same file. 269 of them are neighbors, so one `@tags` before a group holds them. For the other 207, 1.1 % of all places, a name would be shorter than the list.

**Lint rules.** 400 comments silence a rule of `ansible-lint`. The most frequent one, `no-handler`, has 157. A name for `@nolint(rule): "reason"` would hide the reason, which is the point of the annotation. A rule that a project does not want is switched off in `runcil.yaml`.

**Policies.** `retries` and `delay` stand together in 694 tasks. In 575 of them the same two values stand at least three times in the project. 248 of these belong to one module, which is `defaults for` an operation. The other 327 stand at several modules. `defaults` without a name covers a file or a group, and its values can read a parameter.

So the largest repetition is one of properties and not of annotations, and the language has a construct for it.

## 3. Other languages

| Language | Declares | Says where it stands | Who reads it | Combines others |
|---|---|---|---|---|
| [Pkl](https://pkl-lang.org/main/current/language-reference/index.html#annotations) | A class that extends `Annotation` | The page names no way to | Pkldoc, code generators, reflection | No |
| [Smithy](https://smithy.io/2.0/spec/model.html#defining-traits) | A shape with `@trait` | Yes, with a selector, and `conflicts` names traits that exclude each other | Validators and code generators | No. A second value of a list trait is added to the first |
| [CUE](https://cue.googlesource.com/cue/+show/master/doc/ref/spec.md) | Nothing: any `@name(...)` is an attribute | No | The tool that knows the name | No |
| [Spring](https://github.com/spring-projects/spring-framework/wiki/spring-annotation-programming-model) | A Java annotation | Yes, `@Target` of Java | The framework, during the run | Yes, and `@AliasFor` maps the arguments |
| [Bazel](https://bazel.build/extending/legacy-macros) | A macro, which is a function | - | Nobody: only the result is left | Yes |

- **Every language with declared metadata has a reader for it.** Pkl has a tool for documentation, and Smithy is a source for code generators. Runcil has `doc`, the manifest of a build and the events of a run. None of them asks for data of the author today beyond the documentation comment, the tags and the labels of a run.
- **Combining is where it gets hard.** Spring needed rules for arguments that override each other. The documentation of Bazel tells how to print what a macro became, and says that the output does not show a `select`, which is what `@build` is here.
- **A path has to belong to the definition.** A label in an old macro of Bazel is read relative to the file that uses the macro, and the documentation tells authors to wrap it to avoid that.

## 4. The levels against what the language has

| Wish | Today |
|---|---|
| Who owns a step | A documentation comment, or a tag such as `team_platform`, which `--list-tags` and `--tags` read |
| A ticket | The reason of `@nolint`, or a comment |
| What a step manages | The key `manages` of a contract, in the event `started` |
| Data for the monitoring of one run | Labels of the run, which go to the collector |
| The same tags for several steps | `@tags` before a group, `@unit.tags` for a file |
| The same policies | `defaults` for a file, a group or an operation |
| The same steps with other arguments | A declared operation |
| A text from several places | A template |

## 5. The questions of the issue

1. **Need.** Sections 2 and 3.
2. **`@build`.** A definition cannot hold it. Selection comes before the imports are loaded and before names are resolved (section 40.5). For an imported annotation a tool would have to load a module to know which modules to load. For one of the same file it would work, but then the same definition would be valid in a file and not in a module that others import.
3. **Syntax or check.** With declared annotations an unknown name is an error of the check, where names are resolved. `RCL1206` stays for the annotations of the language: their place, their owners and their arguments need no names. `fmt` needs no name in any case.
4. **Names.** Annotations need a name space of their own, as handlers have. An imported one has the alias of its module, `@infra.owner`. If a later version of the language adds a name that a file declares, the declaration of the file wins, as for operations of the prelude (section 28.8), and `lint` says so.
5. **Joining.** `@tags` from a definition is added to the `@tags` of the owner. For `@nolint` each reason stays with its rule. One rule twice with the same selector is `RCL1201` as today, and with different selectors both entries hold.
6. **Paths.** Relative to the file of the definition, as every other path (section 13.2). An inserted argument would make the set of files depend on the uses, and an error would need both positions.
7. **Constants.** `@version()` without arguments is a constant. With arguments it is a function. The language has functions, templates and `values`, but no constant that a template, a declared operation and the default of a parameter can see, and none that a module exports.
8. **Readers.** An annotation that hides `@tags` hides why a step does not run. `--list-tags`, the plan and the messages would have to show the tags that it stands for. This is one more reason against level 2.

## 6. A form for metadata

If a tool needs data of the author, this form fits the language. It is written down here so that a later design does not start from nothing.

```rcl
## The team that gets an alert about the step.
annotation owner:
    owners: [step, group]
    primary param team: string

@owner("platform")
group "Database":
    steps:
        ...
```

- The block has the parameters of an operation, but their types are `string` and `bool`, and the arguments are static. `owners` names what it stands before.
- It has no effect on a check, a plan or a program. A step has it, and the steps below a group have it too, as tags do.
- The reader decides what exists: a field of the event `started`, or of `doc --format json` and its pages. Without one of them the declaration is a comment with a grammar.

The first reader could be an alert that names the team of the step that failed. That would be an attribute of the span in [otlp.md](../spec/otlp.md).

## 7. What this leaves open

- **Constants of a file**, which a template, a declared operation, a default and another module can read. `@embed` made the question smaller, because a text file needs no name any more. Numbers and names still stand twice, or go through parameters. This needs its own measurement.
- **Level 1**, when a tool asks for it.
