# Tags: a selected part of a scenario

This document answers [rnclang/rnclang#334](https://github.com/rnclang/rnclang/issues/334): how a run performs a selected part of a scenario. A step carries tags, and the command line selects by them. It measures the form of the owner against the grammar, in the way of [typed-records.md](typed-records.md), and it settles what a selection means for every construct of the language.

The data is in [tags/study.yaml](tags/study.yaml), the measurements in [tags/results.json](tags/results.json) and [tags/report.md](tags/report.md), and `tools/grammar_study.py --study design/tags` repeats them. [runtime.md](runtime.md), section 13.25, has the tables of the runtime.

The owner decided these points in the issue, on 2026-12-23:

- Tags are a feature of the language in its own right. A tag is metadata of an operation, and the filter is a part of the execution in the runtime. No parameter and no `when` is generated for a tag.
- The form is `@tags(patch, security)`: a directive on a line before its owner, with static symbols as in `@nolint`, and without a payload.
- A selected step that reads a step that is not selected is an error before the run starts (rule A of section 5). Two modes that add the missing steps follow later, and the plan and the tables are laid out for them. A result never counts as skipped without a word.
- `always` and `never` are special tags of the language. A list with `never` is a gate of its own: only a tag of that list opens it, an inherited tag does not, and `never` wins over `always` (section 4.4).
- Tags are a part of release 0.1.

## 1. Result

```rcl
@tags(always)
facts as f

@tags(config)
file "/etc/app.conf" as conf:
    content: "family=$(f.output.os.family)\n"

@tags(patch, security)
package.upgrade

@tags(never, rollback)
exec "app rollback"
```

| Command line | Performs |
|---|---|
| `runcil run site.rcl` | Every step but the rollback |
| `runcil run site.rcl --tags patch` | `facts` and `package.upgrade` |
| `runcil run site.rcl --tags config,patch` | `facts`, `file` and `package.upgrade`. Several tags select with OR |
| `runcil run site.rcl --skip-tags security` | `facts` and `file`. `--skip-tags` wins over `--tags` |
| `runcil run site.rcl --tags rollback` | `facts` and the rollback |
| `runcil run site.rcl --tags pach` | Nothing: no step has the tag, and the status is 2 |
| `runcil run site.rcl --list-tags` | Nothing: it prints `always`, `config`, `never`, `patch`, `rollback` and `security` |

| Part | Result |
|---|---|
| The form | `@tags(a, b)` before an invocation, a group and a `match` step, and `@unit.tags(a, b)` for a file. One candidate of the grammar is adopted and one is rejected (section 3) |
| A tag | A static symbol: identifiers that single hyphens join. It is never a string and never computed |
| Chapter 40 | Two kinds of directives: a directive of the source acts before the check and reaches no program, and a directive of the run marks steps for the program (section 2.4) |
| The selection | It chooses operations. Tags pass down through groups, `match` steps, module invocations and files. A group that holds a selected step is entered and works as in a run (section 4) |
| Dependencies | Rule A: the program refuses before its first step and names both steps (section 5) |
| `always`, `never` | Special tags. A list with `never` is a gate of its own (section 4.4) |
| Cost | No table in a program without tags. About nine pull requests (section 8) |

## 2. The directive

### 2.1. The form

```rcl
@build(os): "linux"
@tags(patch, security)
@nolint(exec-prefer-native): "Vendor script"
@[title]: "Upgrade the system"
exec "vendor-upgrade"
```

A directive `@tags` is `@`, the name, and a list of symbols in parentheses, on a line of its own. It has no colon and no payload. The list has at least one symbol, a comma between two, and an optional comma after the last. Inside the parentheses a line break means nothing, as in `@nolint`.

The difference to the grammar of master:

```diff
 Step
-    = Directive* (Prefix* Invoke | GroupPrefix* Group)
-    | Build* MatchStep
+    = StepDirective* (Prefix* Invoke | GroupPrefix* Group)
+    | (Build | Tags)* MatchStep
 UnitDirective
     = "@" "unit" "." "build" BuildCondition NL
+    | "@" "unit" "." "tags" "(" Symbols ")" NL
 Directive
     = Build
     | NoLint
+
+StepDirective
+    = Directive
+    | Tags
+
+Tags
+    = "@" "tags" "(" Symbols ")" NL
```

- `Symbols` and `Symbol` are the productions of `@nolint`, and rule 15 of the scanner holds: the parts of a symbol touch.
- `tags` is no reserved word. `@` and the name make the directive, so a value, a parameter, an argument and a module with the name `tags` stay valid. `@[tags]: [...]` is still the argument `tags` of a module, as a prefix property.
- Section 40.1 of the language says today that every directive has a payload after a colon. It gets the form of a directive without one: the directive decides whether it has a payload, as it decides its arguments. `@nolint(rule)` without a reason and `@tags(a): "x"` stay errors of the syntax.

### 2.2. A tag

A tag is a symbol: an identifier, or identifiers that single hyphens join, such as `patch`, `db-migrate` and `phase_2`. This is the decision of the owner, and these are its reasons and consequences:

- **Static.** A tag is written in the source. No expression gives a tag, and no expression reads the tags of a step or of a run. So the tags of a program are known when it is built: `--list-tags` needs no run, a misspelled tag is found before the first step, and a scenario cannot behave in another way because of a selection.
- **No quotes on the command line.** A symbol has no space, no comma and no character of a shell, so `--tags patch,db-migrate` needs no quoting, and the comma always separates.
- **Exact.** Two tags are the same if their texts are the same. Case counts, and `db-migrate` and `db_migrate` are two tags.
- **Every part is an identifier.** `phase2` and `phase_2` are tags. `phase-2`, `2fa`, `web.config` and `stage:prod` are not. The converter renames such a tag of Ansible and reports it (section 7).
- **No name space.** The tags of a program are one set, also across its modules. A module that tags its steps `configure` is selected by `--tags configure` wherever it is invoked. This is what makes a tag useful for a module that works like a role, and it is the same in Ansible. A package cannot add a meaning to a tag: the grammar knows no names of tags, and the check knows the five reserved ones.
- **Reserved.** `always` and `never` have a meaning (section 4.4). `all`, `tagged` and `untagged` are reserved without one: Ansible has them as words of `--tags`, and a step that carried one would block them later. A list that holds one of the three is the error `RCL2011`, at the symbol.

### 2.3. Where it stands

| Place | `@tags` | Reason |
|---|---|---|
| An invocation: of an operation, of a user operation, of a module | Yes | The step that a run performs |
| A group | Yes | Its steps inherit the tags |
| A `match` step | Yes | The steps of every case inherit the tags. The step takes `@build` today, and `@tags` joins it |
| A file | `@unit.tags(...)`, at the start of the file, with `@unit.build` | Every step of the file inherits the tags, wherever the file is invoked |
| A case of a `match` step | No: the grammar | A case is no step. Its steps take tags |
| A handler, and a step of a handler | No: the grammar before `handler`, the check (`RCL2011`) before a step inside | A handler follows the step that notified it (section 6) |
| A step of a hook | No: the check (`RCL2011`) | A hook follows its execution (section 6) |
| An import, a parameter, a binding of `values`, a declaration, an output, an element of a list | No: the grammar | They are no steps. A binding is evaluated when a step needs it (section 5) |

- An owner has at most one `@tags`, and a list names a tag once: `RCL1201` at the second `@`, and at the second symbol (section 2.5). Two lists before one owner would be a second way to write one list, and with `never` they would be two gates.
- The directives of an owner stand in any order. The examples put `@build` first, then `@tags`, then `@nolint`.
- The grammar cannot keep `@tags` out of a hook and a handler: their steps are steps, and a group inside a hook holds steps again. So the check reports it, also for a step at any depth inside them.

### 2.4. Two kinds of directives

Chapter 40 says today that a directive reaches neither the plan nor the events nor a result. A tag reaches the program. The owner chose the form of a directive for it all the same, so the chapter needs a definition that holds for both. This is the one that the specification takes:

> A directive is a static statement about its owner or about its file. Its content is fixed in the source: it holds no expression of the scenario, it reads no name, and no expression reads it. It is not a property: it has no contract and no default, `defaults` and `forward` do not give it, and it is never evaluated.

| Kind | Directives | Acts | Reaches |
|---|---|---|---|
| A directive of the source | `@build`, `@unit.build`, `@nolint` | Before the check and in the linter | Nothing after the check: neither the plan nor the program |
| A directive of the run | `@tags`, `@unit.tags` | When a run starts: the selection | The plan and the program. `--list-tags` and `doc` show the tags, and the events and the record name the selection of a run. No result holds a tag |

What a reader has to tell apart is not the two kinds of directives, but a directive and a prefix property, the two meanings of `@`:

| | `@name(...)` | `@[key]: value` |
|---|---|---|
| What it is | A statement about the step, fixed in the source | A property of the step, the same as in its block |
| Its content | Symbols and literals | An expression that the run evaluates |
| A counterpart in the block | None | Always: `@[title]: x` is `title: x` |

`@tags` fits the left column in every row: it is static, it is no key of a block, and it decides whether a step runs and not how. It is closest to `@build`, which also decides whether a step is part of a program. The difference is the moment: `@build` decides when the program is built, and `@tags` when it starts.

What the form costs: the sentence "a directive never reaches the runtime" is no longer true, and a reader of chapter 40 has to know the table above. A prefix property `@[tags]: [...]` would have kept the sentence, at the price of a property that is never evaluated and has no place in a block, which is worse.

### 2.5. Constraints after the grammar

| Situation | Code | Position | Stage |
|---|---|---|---|
| A second `@tags` before one owner, or a second `@unit.tags` in one file | `RCL1201` | The `@` of the second | Syntax (section 33.15) |
| A tag twice in one list | `RCL1201` | The second symbol | Syntax, as for `@nolint` |
| `all`, `tagged` or `untagged` in a list | `RCL2011`, new | The symbol | Check |
| `@tags` before a step of a hook or of a handler, at any depth | `RCL2011` | The name `tags` | Check |
| A step that a run without options performs reads a step that it leaves out | `RCL2012`, new | The name that is read | Check (section 5) |

The grammar gives the rest: `RCL1101` for quotes, a payload, an empty list, a selector, and an owner that takes no tags.

## 3. Measurements

### 3.1. Method

| Name | Commit | SHA-256 of `spec/grammar.ebnf` |
|---|---|---|
| master | `e435dce21d6eff4ee893a1d930fcae720f98f96a` | `1f356e9988f6fe0d2fe80df715119694f743d7c2a8014fa4b3dbcf61d8869df2` |

A candidate and a probe are lists of replacements in the text of the grammar. The kinds of evidence and what each shows are those of [grammar-study.md](grammar-study.md), section 2.2.

The measurements were made before the specification took the form. #334 adopted `tags-directive`, together with a comma after the selector of `@build` ([#342](https://github.com/rnclang/rnclang/issues/342)). Since then `spec/grammar.ebnf` is no longer the pinned grammar, so on master the script checks the facts only: `readings` by the grammar after the change, and `before` by the pinned grammar where the two differ. The experiments need the tree of the baseline.

```sh
python3 -m pip install --requirement tools/requirements.txt
python3 tools/grammar_study.py --study design/tags                        # facts and witnesses
python3 tools/grammar_study.py --study design/tags --measure              # compare with results.json
python3 tools/grammar_study.py --study design/tags --measure --exhaustive
```

Bounds:

- Sources: the 2,164 different sources of the cases and documents that the scanner accepts. The grammar of master reads 1,947 of them once and rejects 217.
- Corpus: the fast profile of `grammar_corpus.py`. For master it has 1,043 valid inputs.
- Conflicts: `grammar_conflicts.py`. Master has 135 predictive conflicts and 33 groups of LR(1) conflicts, none of them an ambiguity.
- Bounded searches of every derivation, with the alphabet of `grammar_exhaustive.py`: `File` to 7 tokens with `Expr` to 4; `Tags` to 10 tokens before a step `x`; and `UnitDirective` to 9 tokens before the same step. A step with tags has at least 8 tokens, so the first search shows only that the rest of the language keeps its readings, and the other two search the new forms.

What was not done: no source was run, and no candidate is implemented in a compiler. The owner chose the form, so no other form of a tag was measured. The search of `File` to 9 tokens and `Expr` to 6, and the mutation run, are the labeled jobs of CI and run on the pull request that changes the grammar.

### 3.2. Candidates

| Candidate | What it does | Advice |
|---|---|---|
| `tags-directive` | The change of section 2.1 | Adopt |
| `tags-every-owner` | `@tags` is one more alternative of `Directive` | Reject |

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | Confirmed ambiguities |
|---|---|---|---|---|---|
| master | 181 | 495 | 135 | 33 | 0 |
| `tags-directive` | 183 | 505 | 140 | 33 | 0 |
| `tags-every-owner` | 182 | 497 | 137 | 33 | 0 |

The evidence for `tags-directive`:

| Evidence | Result |
|---|---|
| The 1,043 valid inputs of the corpus of master | All stay valid |
| The corpus of the candidate | 1,059 valid inputs and 764 negative ones. None has two readings, and none is rejected against its expectation |
| The 1,947 sources that master reads | All keep their named nodes. None is rejected, and none has two readings |
| The 217 sources that master rejects | All are still rejected |
| `File` to 7 tokens with `Expr` to 4 | 13,710 valid inputs, one reading each, the same inputs as master |
| `Tags` to 10 tokens, before a step | 5 valid inputs, one reading each. Master has no such production |
| `UnitDirective` to 9 tokens, before a step | 83 valid inputs, one reading each. Master has 81: the two new ones are `@unit.tags(x)` with and without a last comma |

- Scanner: no change. `@` starts a token before a letter today, and the parts of a symbol touch by rule 15.
- Parsed structure: after `@`, the name decides, as it does today between `build` and `nolint`. The five new predictive conflicts are this choice at the start of a step and of a file, and none is an ambiguity.
- Silent change: none. The forms have no reading today, so no valid source gets another meaning.

`tags-every-owner` is the smallest change of the grammar, one line. It is rejected because it puts a tag where no step is: before an import, a parameter and a binding of `values` each has one reading. And it leaves out the `match` step, which takes only `@build`. The witnesses are in [the report](tags/report.md).

What the grammar of `tags-directive` accepts and a later stage rejects is in section 2.5.

### 3.3. Probes

A probe is a later construct, added to the grammar of master and to master with `tags-directive`. `Local` means that no source and no input of the corpus changes its reading, and that no input has two readings.

| Probe | master | `tags-directive` |
|---|---|---|
| `bare-directive`: a later directive without arguments and without a payload, such as `@manual` | Local | Local |
| `payload-after-tags`: a later directive with a list of symbols and an optional payload | Local | Not measured |
| `build-pair`: two selectors of a build condition | 1 rejected source accepted | 1 rejected source accepted |
| `declaration-directive`: a new directive of a declaration, `@deprecated` | Local | Local |
| `file-directive`: a new directive of the file, `@unit.requires` | Local | Local |

So a directive without a payload blocks nothing that the grammar study looked at ([grammar-study.md](grammar-study.md)). `payload-after-tags` shows that a payload could be added to such a directive later: with and without it the line has one reading, because the colon decides. The last three probes are those of the grammar study and have their outcome of master.

## 4. The selection

### 4.1. The tags of a step

The tags of a step are the symbols of its own `@tags`, and the tags of everything around it:

- the groups and the `match` steps that hold it;
- `@unit.tags` of its file;
- for a step of a module, the tags of the invocation that entered the module, with all that this invocation inherits.

So a tag on a group, on a file or on a module invocation marks every operation below it, at any depth. Nothing passes upward: a tag of a step does not mark its group.

### 4.2. The options

| Option | Meaning |
|---|---|
| `--tags a,b` | Perform the steps that have one of these tags |
| `--skip-tags a,b` | Leave out the steps that have one of these tags |
| `--list-tags` | Print the tags of the program, one on a line, in ascending order by bytes. Run nothing |

- They are options of a program ([tool.md](../spec/tool.md)), so a built installer takes them as `runcil run` does, and they can stand before the path of `run`.
- The value is one symbol or several with commas between them, in the two forms of an option: `--tags=a,b` and `--tags a,b`. An option can be given several times, and the lists are joined. An empty value, an empty place between two commas and a text that is no symbol are errors of the command line.
- A parameter of an entry scenario cannot take one of the three options: `tags`, `skipTags` and `listTags` are `RCL2210`.
- `--list-tags` binds no argument and needs no value of a required parameter, as `--help`.

### 4.3. Which steps a run performs

The selection chooses operations: an invocation of an operation is selected or it is not. A step that holds steps follows from that:

| Step | In a run with a selection |
|---|---|
| An invocation of an operation, also of an operation that is a module ([language.md](../spec/language.md), section 13.16) | Selected by the rule below, as a whole. The tags inside the module of such an operation play no part |
| A group, a `match` step, an invocation of a module, with an operation in it at any depth | Entered if it holds a selected step. Otherwise it is left out as a whole |
| The same without an operation in it, such as a module that only computes its output | Selected by the rule below, as an operation is. A selected one is entered |

With `T` the tags of `--tags` and `S` those of `--skip-tags`, an operation, or a step without an operation, is selected if all of this holds:

1. None of its tags is in `S`.
2. No gate around it is closed (section 4.4).
3. There is no `--tags`, or one of its tags is in `T`, or it has the tag `always`.

An entered step works as in a run in everything that is its own: its guard, its title and its policies, `each` with `concurrency` and `maxFailures`, the subject of a `match` step, the arguments and the defaults of a module, its `values` and its sessions, its handlers, its output and its hooks. Only its steps are selected.

A step that is left out is no part of the run. Nothing of it is evaluated, also not its guard. It opens no session, it notifies no handler, its hooks do not run, and it has no result and no event. It differs from a step with a false guard, which exists and has a skipped result, and from a step that `@build` removes, which is no part of the program.

Why a step without an operation is selected by its own tags: no operation can decide for it. The first version of this rule left such a step out of every run with a selection, and one list with `never` is enough for a selection. So an unrelated step on request made the check refuse a scenario that reads the output of a module of `values`, and it stopped the hook of a group without an operation ([rnclang/runcil#503](https://github.com/rnclang/runcil/issues/503)). Now such a step behaves as if it held one operation without a tag of its own.

Why operations and not steps from the top down: with a selection from the top, `--tags patch` would never reach a step with the tag `patch` in a group without it. The owner asked for tags that nested operations inherit, which is the other direction, and it is the rule of Ansible.

### 4.4. `always` and `never`

- **`always`.** A step with the tag `always` is selected with every `--tags`. `--skip-tags` still leaves it out: by `always` itself or by another of its tags. It is for what every partial run needs: `facts`, a probe that many steps read, and a check such as `fail "Unsupported system" when f.output.os.family != "debian"`.
- **`never`.** A list with `never` makes its owner a step on request. It is left out unless `--tags` names a tag of that list: `@tags(never, rollback)` runs with `--tags rollback` and with `--tags never`. A run without `--tags` leaves it out. It is for what must not run in a plain run: a rollback, a cleanup, a dump for debugging.

A list with `never` is a gate. The gate is closed when `--tags` names no symbol of that list, and then the owner and everything below it is left out, whatever tags the steps below have and inherit:

```rcl
@tags(deploy)
group "Deploy":
    steps:
        exec ["app", "install", release]

        @tags(never, rollback)
        exec "app rollback"
```

`--tags deploy` performs the installation and not the rollback. The rollback inherits `deploy`, but only `rollback` and `never` open its gate. So the tag of a group never turns on a step that runs on request, and the reader sees the whole rule on the line of the step. `never` wins over `always`: an `always` in such a list, or below a closed gate, does not open it.

This is the decision of the owner, and it differs from Ansible in this one corner. There the tags of a task are one flat set, `--tags deploy` runs the rollback above, and `always` wins over `never`. Section 7 says what the converter does.

`@unit.tags` with `never` is a gate for the whole file.

### 4.5. A selection that cannot run

| Situation | What happens |
|---|---|
| `--tags` or `--skip-tags` names a tag that no step of the program has | An error of the command line: the status 2. The message names the tag and lists the tags of the program |
| The command line has `--tags` or `--skip-tags`, and the selection holds no operation | The same status. A run without the two options never fails for this: a scenario whose steps are all on request does nothing |
| A performed step reads a step that is left out | `RCL2012`, the status 2 (section 5) |

All three are found before the first step, the first session and the record. `--skip-tags` is as strict as `--tags`: a misspelled `--skip-tags rebot` would otherwise perform the reboot that it was meant to leave out.

What this costs: one command line with `--skip-tags reboot` cannot be given to several scenarios if one of them has no such tag. A script asks `--list-tags` first.

## 5. Dependencies

A step can read the result of another step, directly or through a binding of `values`. With a selection the other step can be left out, and then it has no result.

```rcl
@tags(config)
file "/etc/app.conf" as conf:
    content: config

values:
    restart: conf.changed == true

@tags(restart)
service.restart "app" when restart
```

```text
$ runcil run site.rcl --tags restart
site.rcl:9:27: RCL2012: this step reads `restart`, which reads the result `conf` of the step at site.rcl:2:1. `--tags restart` leaves that step out.
```

The owner chose rule A of the three that were compared:

| Rule | A selected step reads a step that is left out | Decision |
|---|---|---|
| A | The program refuses before its first step, and names both steps | The rule of the language |
| B | As A, and the steps that are read are added: with one mode those that only read, with another all of them | Later, as two options of the command line. The plan and the tables carry what the modes need (section 8) |
| C | The result counts as skipped, as in Ansible. The restart above is not performed, and the run succeeds | Rejected: a partial run does less than its author thinks, without a word |

Rule A in full:

- **What reads.** Every expression of a performed operation and of an entered step: the guard, the title, the policies, the arguments, `each` and its limits, the subject of a `match` step, and `output` or `outputs` of an invocation. The steps of the hooks of such a step read too, and the steps of every handler that it can notify. With `--run-handlers` every handler of an entered scope counts.
- **What is read.** The name that `as` gives a step, and the name of a binding of `values`. A binding passes its reads on. A session that a step uses passes on what its settings read. A parameter, a name of `each`, `result`, a secret and a static resource are bound by no step.
- **A result exists** for a selected operation and for an entered step. Its common fields are those of what ran. A read of the output of a group, a `match` step or a module invocation also reads what that output reads.
- **The refusal.** A read that ends at a step that is left out is `RCL2012`, at the name where the chain of reads starts: in an expression of the performed step, of a step of its hooks or handlers, or of a setting of a session that it uses. The diagnostic names the position of the step that is left out. The program reports the read with the first position, by the path of the file, then the line, then the column, and ends with the status 2.
- **What is left alone.** A binding of `values`, a setting of a session and an output of a group, of a case, of a module and of the scenario that read a step that is left out are not evaluated. No performed step reads them, or the program has refused. So a partial run of a scenario whose output reads a step that is left out writes no output.
- **Without options.** A run without `--tags` leaves out the steps on request. The check knows this selection, and reports `RCL2012` for it: a step that reads the result of a step on request is an error of the source, unless the same gate holds both.
- **Static.** The reads are those that the source writes, whichever branch of an expression a run takes. `a.text if ready else ""` reads `a`.

What the check knows about the presence of a result ([language.md](../spec/language.md), section 16.9) does not change, and no source changes its meaning: where a step runs, the steps that it reads have run.

For the user this is one sentence: a partial run performs exactly the selected steps, or nothing. What it costs: a probe that steps with several tags read needs `@tags(always)`, or the tags of its readers. `--dry-run --tags restart` tests a selection without a change.

## 6. Interplay

| Construct | With a selection |
|---|---|
| `when` | The selection comes first. A selected step evaluates its guard as always, and a step that is left out evaluates none. No expression reads the tags of a step or the selection of a run |
| `each` | A repeated operation is selected or left out as a whole: a tag is static and cannot depend on the element. An entered group evaluates its collection and enters every iteration with the same selection |
| `match` | An entered `match` step evaluates its subject and runs the selected steps of the chosen case, which can be none. A subject that fits no case fails the step as in a run |
| A module invocation | Its tags pass to the steps of the module. An entered invocation binds its arguments and its defaults |
| An operation that is a module | One operation: selected as a whole by the tags of its invocation |
| `values` | No tags. A binding is evaluated unless it reads a step that is left out (section 5) |
| Sessions | A session is opened when a performed operation first needs it, as always, so a session that only left-out steps use is never opened. The settings of a session that read a step that is left out are not evaluated |
| `notify` and handlers | A handler is not selected: it runs at the end of its scope when a performed step notified it, with all its steps. Only a performed step notifies. `--run-handlers` counts the handlers of the scopes that the run enters. Pending handlers are reported as always |
| `on failure`, `always` | A hook is not selected: it runs for a performed operation and for an entered step by the rules of a run, with all its steps. A rollback must not depend on the tags of a command line |
| `concurrency` | Unchanged. A batch holds the steps that the selection kept |
| `--dry-run` | The selection and its errors are those of a run. The dry run goes through the steps that the selection kept, and its report names the selection. A step that is left out has no state and no line |
| An inventory | The steps of the wrapper are outside the selection: the check of the hosts always runs. The selection starts in the entry scenario, on every host. Its errors end the run before a host is contacted. `--list-tags` contacts no host |
| Events | A step that is left out has no event. The event `end` has `tags` and `skipTags`: the tags that the option gave, each once, in ascending order of the bytes |
| The record | Its `start` line has `tags` and `skipTags`, in the same form. `runcil history` shows them |
| The output of the scenario | Written unless it reads a step that is left out (section 5). The program then reports a warning |
| The exit status | 2 for a selection that cannot run. Otherwise that of the run |
| `@build` | It selects the source first. The tags of a step that it removes are no tags of the program |
| `doc` | An entry lists the tags that its file writes |
| The formatter | Keeps the directive, the order of its symbols and the form of its list ([format.md](../spec/format.md), section 10) |

## 7. Ansible

| Ansible | Runcil |
|---|---|
| `tags: [patch, security]` on a task | `@tags(patch, security)` before the step |
| Tags on a block, on a role in `roles`, on `import_tasks`, `import_role` and `import_playbook` | `@tags` before the group or the module invocation: inherited as in Ansible |
| Tags on a play | `@unit.tags` of the file of the play |
| Tags on `include_tasks` and `include_role`, which Ansible does not pass down | The converter reports it: `@tags` on an invocation always passes down. `apply: tags:` passes down in Ansible too and converts |
| `always`, `never` | The same tags. A task that has `never`, of its own or from a block, gets every tag that Ansible gives it in its own list, and the group of the block gets no `never`, so that the gate opens as in Ansible (section 4.4). `never` on a role, an import or a play is a gate on the invocation or on the file; the converter reports it if a task below has a tag of its own, because a module is one text for all its invocations. It also reports a task that has `always` and `never` together, where Ansible lets `always` win |
| Fact gathering, which Ansible tags `always` | `@tags(always)` before the `facts` step that the converter writes |
| `--tags all`, `--tags tagged`, `--tags untagged` | Not in the first version. The three names are reserved (section 2.2) |
| `--tags`, `--skip-tags` with several tags, and skip before tags | The same |
| `--list-tags` | The same. Ansible cannot list the tags of dynamic includes, and a program has none |
| `--list-tasks` | `--dry-run` with the selection |
| A tag that no task has | Ansible runs nothing and succeeds. A program ends with the status 2 |
| A registered result of a task that was skipped by a tag | Ansible gives a skipped result. A program refuses (section 5) |
| Handlers ignore tags | The same (section 6) |
| Tags decide over `rescue` and `always` of a block | Hooks follow their owner (section 6). The converter reports a tag inside `rescue` and `always` |
| A tag with characters that a symbol does not have, such as `stage:prod` or `2fa` | The converter writes a symbol, with `_` in the place of each such character and before a digit at the start, and reports the new name |

What stays outside of the core: the three words of `--tags`, tags that a variable gives (`tags: "{{ x }}"`, reported), and `ansible_run_tags` and `ansible_skip_tags`, because no expression reads a selection.

The converter no longer writes a parameter for a tag, and no `when` ([ansible.md](ansible.md), [ansible-coverage.md](ansible-coverage.md)).

## 8. Cost

**The plan** gets the tags of the program; the symbols of each `@tags` and `@unit.tags` with their positions; and for every step, binding of `values`, managed session and output the names of steps and bindings that its expressions read, each with its position and with a mark if the read needs the output. An invocation says if its `readOnly` is the constant `true`.

**The tables** are in [runtime.md](runtime.md), section 13.25: four new tables beside the steps, and optional fields in `rcl_seq` and `rcl_program`. The interface gets no function and keeps its number.

**The other modes.** `--with-read-deps` and `--with-deps`, whose names are provisional, need nothing more from the checker and the generator: the pass of the engine already follows every read to its step. What only reads is known in two grades, as the owner asked: an operation whose contract only reads (`fs.stat`, `fs.read`, `facts`), and a process with `readOnly: true`, which is the word of its author. A mode adds a step in the place of the refusal, never one that `--skip-tags` names, and its event says which read added it. None of this is in the first version.

**Size.** A program without `@tags` has no table of the selection: one zero word for each sequence and five for the program. It does not hold the pass either. A program with tags names the pass by a symbol, as it names its operations, and only then the pass is linked: measured, about 24 KB for `linux/amd64` (rnclang/runtime#254). Every program has the three options and their errors.

**Work**, as pull requests:

| Repository | Work |
|---|---|
| rnclang/rnclang | This note with the tables. Then the specification with the cases of every stage |
| rnclang/runcil | The parser and the formatter. The checker with the plan. The generator. `--list-tags`, `doc` and the wrapper |
| rnclang/runtime | The tables and the options. The pass and the filter, with the events and the record |
| rnclang/runcil | The converter: tags in the place of parameters |

**Risk: medium.** The hard part is not the filter but the reads. They pass through bindings, sessions and the outputs of modules, and a module is one table for all its invocations, so the pass has to walk the invocations with the state that each one inherits. The pass and the run cannot disagree on a step: the pass makes the program of the run, a copy without the steps that are left out, and the engine runs that copy. The cases have to cover every row of section 6.

## 9. Rejected

- **A prefix property `@[tags]: [...]`.** It keeps chapter 40 as it is. But a property is a key of the block and is evaluated, and tags are neither (section 2.4).
- **Strings as tags.** They allow every character of Ansible, and they need quotes in the source and sometimes on the command line. The owner chose symbols.
- **Tags on handlers and inside hooks.** A handler that a selection leaves out loses a restart that a change asked for, and a hook that it leaves out loses a rollback. Both are worse than a step that runs without having been selected.
- **A step that is left out with a skipped result.** Rule C of section 5.
- **One flat set of tags for `never`**, as in Ansible. A tag on a group would turn on a rollback inside it (section 4.4).
- **A warning for a tag that no step has.** A warning scrolls away, and the run goes on with another selection than the one that was meant.
- **A selection from the top down**, where a group without the tag hides its steps (section 4.3).
- **A way for a scenario to read the selection.** A scenario that asks could do less without a word, which is what rule A prevents. A dry run has the same rule ([dry-run.md](../spec/dry-run.md), section 1).

## 10. Open questions

- **A selection for many scenarios.** A tag that no step has is an error (section 4.5). If one command line has to serve scenarios with different tags, an option that tolerates an unknown tag can follow. The first version has none.
- **The other modes** (section 8) need names for their options, and the form in which a dry run shows the steps that were added.
- **The words `all`, `tagged` and `untagged`** of `--tags` are reserved and have no meaning yet.
