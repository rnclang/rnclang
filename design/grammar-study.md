# Grammar study: what can become simpler

This document answers [rnclang/rnclang#142](https://github.com/rnclang/rnclang/issues/142): which parts of Runcil can become easier to learn, parse, diagnose and extend without weakening the language or blocking later syntax. It is a study. It changes no rule of the language. Each change that it advises is a proposal for the owner (section 9).

The data is in [grammar-study/study.yaml](grammar-study/study.yaml), the measurements in [grammar-study/results.json](grammar-study/results.json) and [grammar-study/report.md](grammar-study/report.md), and `tools/grammar_study.py` repeats them.

## 1. Result

Eighteen candidates were tested against the grammar. Thirteen later constructs were added to the grammar of master, to the grammar before the revision, and to master with each of the six candidates that are advised or deferred. Five candidates are worth adopting, one waits for a decision, and twelve are rejected. Keeping a rule is the result for most of the grammar: the rules that look like special cases each decide a place where the same tokens have two readings.

| Rank | Candidate | Question | What it does | Advice |
|---|---|---|---|---|
| 1 | [value-forms](#41-value-forms) | 1 | Names each value form of a property once | Adopt |
| 2 | [static-string](#42-static-string) | 2 | One production for a string literal that inserts no value | Adopt |
| 3 | [word-lists](#418-word-lists) | 4 | A word that `VarWord` excludes leaves `TypeWord` and `RootWord`: four words | Adopt |
| 4 | [defaults-args](#417-defaults-args) | 5 | `defaults` takes `args`, so the escape for an argument is complete | Adopt |
| 5 | [prefix-key](#415-prefix-key) | 4 | The key of a prefix property is an `ArgKey`; the class `PrefixKey` goes | Adopt |
| | [generic-directive](#416-generic-directive) | 5 | One production for every directive | Defer |
| | [uniform-property](#43-uniform-property) | 1 | One form `key: value` for every property | Reject |
| | [one-part-list](#44-one-part-list) | 1 | One list of parts for invocations and groups | Reject |
| | [defaults-as-fields](#45-defaults-as-fields) | 1 | The entries of `defaults` are a block of fields | Reject |
| | [named-comma](#46-named-comma) | 2 | Optional comma before a named argument of a call | Reject |
| | [any-comma](#47-any-comma) | 2 | Optional comma between all arguments of a call | Reject |
| | [key-comma](#48-key-comma) | 2 | Optional comma before every entry with a key | Reject |
| | [colon-before-body](#49-colon-before-body) | 2 | A colon before every indented body of a value | Reject |
| | [one-match](#410-one-match) | 3 | One production for the cases of both `match` forms | Reject |
| | [match-value-colon](#411-match-value-colon) | 3 | The `match` value takes a colon | Reject |
| | [case-invoke](#412-case-invoke) | 3 | A case on a line holds any invocation | Reject |
| | [no-barewhen](#413-no-barewhen) | 4 | The word `when` in the place of the token `BAREWHEN` | Reject |
| | [call-postfix](#414-call-postfix) | 4 | A call as a postfix form | Reject |

The first three ranks change the text of the grammar and not the language. Ranks 4 and 5 each accept forms that are errors today. All five leave the outcome of every later construct of section 5 as it is on master. One probe, a selector with a part in quotes, writes a production of `value-forms` out again.

Three findings are not candidates:

- A new hook should have two words, as `on failure` has. A hook with one word needs a reserved word, or it has two readings (section 5, `hook-word` and `hook-on-event`).
- Every new structural property with one word silently changes the reading of sources that use the word as an argument (section 5, `structural-workdir`). The escape `args` is what keeps such a change possible, so it must work everywhere, which is rank 4.
- The reference scanner rejected a valid list element whose first key holds a nested string. A compiler accepts it. #237 corrected the scanner (section 7).

## 2. Method

### 2.1. Baselines

| Name | Commit | SHA-256 of `spec/grammar.ebnf` | Use |
|---|---|---|---|
| master | `54750f223d79f31b3393fd762e15d7a0956a8551` | `8d392e34d39a982ba3ffe6ba07360bc21a49cb1dc7f7a6d3ed0cf05f3f2deb37` | The main baseline. The syntax revision of #123 is applied |
| before | `d0beee54f4acf00edbf3125ebf816c79354bbd9a` | `dee1abc0e83f7fd5e48a72be98b3bafa22a5379daf959d766c7152fb466c68bc` | The grammar before the revision, where a probe touches a construct that the revision changed |

The study began at `b566a2a`. The grammar of `54750f2` has the same productions: one comment differs. [grammar-study/grammar-before.ebnf](grammar-study/grammar-before.ebnf) is the grammar of `before`: `git show d0beee54:spec/grammar.ebnf`. It is read with the scanner of master, which also makes the tokens that the older grammar needs.

A candidate and a probe are lists of replacements in the text of the grammar. The script applies them in memory. Each old text must stand exactly once, so a change that no longer fits fails loudly.

### 2.2. What each kind of evidence shows

| Evidence | Tool | What it shows | What it does not show |
|---|---|---|---|
| Two readings of a source | `grammar_review.py`, a chart parser that keeps every reading | Two complete derivations: the grammar is ambiguous | |
| One reading of a source, with another tree than before | `grammar_study.py`, which compares the named nodes of both readings | A silent change of the reading | That the meaning changed: a later stage could give both trees one meaning |
| A FIRST/FOLLOW overlap, an LR(1) conflict | `grammar_conflicts.py` | A choice that one token of lookahead cannot make | An ambiguity. No conflict of master or of an adopted candidate is one |
| A clean corpus | `grammar_corpus.py`: every rule, every pair of rules, every word of a class | No derived input has two readings or is rejected | Anything about longer inputs |
| A clean bounded search | `grammar_exhaustive.py`: every derivation up to a number of tokens | One reading for every input within the bound | Anything beyond the bound |
| A surviving mutant | `grammar_mutation.py` | No check of the repository sees the change | That the change is harmless |

A shorter grammar is no evidence either. The count of productions is reported, and it decides nothing.

### 2.3. Commands

```sh
python3 -m pip install --requirement tools/requirements.txt
python3 tools/grammar_study.py                 # facts and witnesses, about 5 s
python3 tools/grammar_study.py --measure       # compare with results.json, about 25 min
python3 tools/grammar_study.py --measure --only "candidate named-comma"   # one change
python3 tools/grammar_study.py --measure --exhaustive --words --compiler path/to/runcil
```

`--measure --write` stores new results and writes the report.

The measurements count the sources of the baseline, so `--measure` needs its tree. After the grammar, the cases or the tools changed, make that tree again:

```sh
study=$(git log --diff-filter=A --format=%H -- design/grammar-study.md)
git worktree add ../grammar-study 54750f223d79f31b3393fd762e15d7a0956a8551
cd ../grammar-study
git checkout "$study" -- tools/grammar_study.py design/grammar-study
python3 tools/grammar_study.py --measure
```

The grammar of master is no longer the pinned grammar since #241, so on master `grammar_study.py` checks only the facts. A candidate that master adopts leaves `study.yaml`, and so do the runs of the probes on it. `results.json` and `report.md` stay the record of the measurement, and the commands above repeat it with the files of the study commit.

Since #262 a typed construction starts with the word `new` and has a colon before its fields ([new-construction.md](new-construction.md)). Three statements of this study describe the grammar before that change. Rule 2 of section 3.2 then names two places, after `collect` and after the subject of a `match` value. The witness of section 4.9 for a typed element no longer holds, because the word marks the construction and the scanner needs no name of a type. The list `TypeWord` of section 6 is gone: `TID` excludes the words of `VarWord` only. The facts `typed-element` and `typed-construction-without-colon` have no reading since.

Since #282 the word is gone again ([typed-records.md](typed-records.md)): a typed record literal is a type and braces, and a typed block is a type, a colon and a block. Four statements of this study describe the grammar before that change. Section 4.9 rejected a colon before the body of a typed construction because `- Server:` after a dash is a field: #282 keeps that line a field and has no typed block after a dash. Section 4.13 rejected `no-barewhen` because `when` was a name: #282 reserves `when`, `for`, `each` and `collect`, which is the first of the two other ways of that section, and the token `BAREWHEN` is gone. The probe `typed-literal` of section 5 is a part of the language now, and its two readings of `deploy when {host: "db"}` are gone with the name `when`. In section 4.8, a line break between braces now ends a field by a rule of the scanner, and the comma of the grammar stays required. The facts `typed-construction-with-colon`, `value-named-as-property` and `when-name-then-guard` have the readings of the grammar after #282.

The script has no random part: the corpus, the search and the order of the mutants are fixed, so there is no seed.

### 2.4. Bounds

- Sources: 1895 different sources of the cases and documents that the scanner accepts, the rejected syntax cases among them. The grammar of master reads 1729 of them once and rejects 166. Each is read with the grammar before and after a change, and the nodes of the two readings that have a name in both grammars are compared. This comparison uses the grammar alone. A case that only a rule after the grammar rejects, such as a source-space rule, counts as read. The expressions that the strings of a source insert are not compared: the corpus and the searches of `Expr` and `Call` cover expressions.
- Corpus: the fast profile of `grammar_corpus.py`, at most 40 tokens an input and 6000 inputs a root. For master it has 2095 inputs: 1207 valid ones, 743 negative ones that the grammar has to reject, and 145 that are output of the generator and no evidence.
- Bounded search: per candidate, as section 4 says. A search of a part of the grammar, such as `Call` or `Prefix`, derives every input of that production up to the bound and reads it in a context. The search of the whole `File` to 9 tokens and `Expr` to 6 is the nightly job of master and was not repeated for the candidates.
- Words: the 56 mutants of master that drop one word from `RootWord`, `VarWord`, `TypeWord` or `PropertyWord`. The run also has the 10 mutants of the characters of a command line, which are in the report and are all detected.
- Compiler: `runcil` at commit `95104e4` of rnclang/runcil, whose pinned specification `8e0080b` has the grammar of master. Each fact with the root `File` goes through `runcil fmt -` twice.

### 2.5. What was not done

- No source was run. Evaluation order, scope and the plan were not observed. For the three candidates that keep the language, every source has the same named nodes before and after, but for one more node around the selector of `@nolint` in 22 sources with `value-forms`. A later stage sees the same tree. For `defaults-args` and `prefix-key`, section 9 names the cases that have to show order and scope.
- The compiler was compared on the facts only, through its formatter. A candidate is not implemented in a compiler.
- The bounded searches of the candidates use smaller bounds than the nightly search, and the full mutation run was not repeated for a candidate.

## 3. The five questions

### 3.1. Can the property forms reuse productions?

Yes, for the form of a value. No, for a uniform property and for one list of parts.

The same value forms are written up to three times today: in the block of the owner, on the line of the head and before the owner. `value-forms` names the iteration of `each`, the handlers of `notify` and the typed value of `output` once. The language stays the same.

The key has to decide the form of the value in the grammar. A hook holds steps and an argument holds fields, and a block of one nested key is both: `uniform-property` gives such a block two readings. The owner has to decide the list of parts too. `on` and `steps` are parts of a group and can be arguments of an invocation: `one-part-list` gives `on: host` two readings, or it has to reserve the words for every operation. `defaults-as-fields` would move three checks behind the parse and lose the dotted key on a line.

Validation that would move to a later stage:

| Candidate | Checks that leave the grammar |
|---|---|
| value-forms, static-string | None |
| uniform-property | The form of the value of `each`, `notify`, `output`, the hooks and every property with a block of fields: five rules, and the ambiguity stays |
| one-part-list | The owner of six parts of a group (`on`, `steps`, `values`, `defaults`, `handler`, `sessions`) and of five parts of an invocation (`notify`, `sensitive`, `forward`, `args`, `using`). Six words are reserved for every operation |
| defaults-as-fields | A structural word as an entry, a key in quotes, a field without a value |
| generic-directive | The name, the arguments, the selector, the payload and the owner of a directive: five rules |

### 3.2. Can one small set of rules explain the separators?

Yes. Eight rules describe what the scanner and the grammar accept today, and each has at most one exception.

1. A colon binds a key, a head or a declaration to what follows it. A line that ends with that colon opens a block.
2. A value can continue without a colon in three places: after a type, after `collect` and after the subject of a `match` value. A colon there would bind a key.
3. A comma separates the entries of one line and of a pair of brackets. It is required, with one exception: before a property on the line of an invocation it is optional.
4. A space separates a head from its primary argument, and a property from the token before it where no comma stands. The parts of a symbol touch, and so do `@` and what follows it.
5. Inside parentheses, square brackets and braces, line breaks and indentation do not count. No block starts there.
6. A dot joins the parts of a static name. Before a colon it nests keys, and in an expression it reads a field.
7. A value without a name is positional. An invocation has at most one, first. A call has its positional arguments before its named ones.
8. A string literal in a static place inserts no value: a path, the name of a test, a pattern, a string of a build condition, the reason of `@nolint`.

The grammar and the formatter agree with the rules. The grammar accepts a comma or none before each property of a line, and the formatter prints one text: `deploy host: server release: tag` becomes `deploy host: server, release: tag`, and `deploy, host: server` becomes `deploy host: server` ([format.md](../spec/format.md), section 9.2). `runcil fmt -` at the commit of section 2.4 prints these texts.

The variant of the issue, an optional comma only before a named argument of a call, has one reading for every input of the search (`named-comma`). It is rejected for another reason: it is a second spelling with no gain, and one colon is then the only difference between two arguments, `f(a in: b)`, and one test, `f(a in b)`. `any-comma` reproduces the two readings that #139 found. `colon-before-body` reproduces the finding of #141.

### 3.3. Can the two `match` forms and the value constructors share syntax?

They share what they can: `Patterns`, `Each` and `Guard`. The rest has to stay apart.

- A case line `"linux": deploy` is an invocation in a step and a value in a `match` value. One production for both has two readings (`one-match`). The place decides, so two productions are needed.
- The colon after the subject is not needed to tell the two forms apart. The place already does. A colon on the `match` value is possible and has one reading in every test (`match-value-colon`). It breaks every `match` value in use and splits rule 2 of section 3.2, so it is rejected.
- A typed construction and `collect` cannot take a colon at all: after a dash, `- Server:` is a field (`colon-before-body`).
- A case on a line holds an invocation without a block. Reusing `Invoke` there has one reading (`case-invoke`), and adds a second spelling of a case with one step.
- A typed `output` and a typed construction differ on purpose: `output: string = result.text` gives a type to any value, and a typed construction builds a record from fields. `value-forms` gives the typed value one name.

No candidate of this question changes a parsed value, an order of evaluation or a scope, because none is advised.

### 3.4. Which contextual classes and scanner exceptions are needed?

All but one. Section 6 lists each with its evidence. `PrefixKey` is the one class that no reading needs (`prefix-key`).

Three places need more than one token of lookahead in a parser that predicts, and none is an ambiguity:

- a name before `(`: a dotted name is a function only when a parenthesis follows it, after optional type arguments. `call-postfix` removes the choice and loses the type arguments, because a type is no expression;
- `when` after a head: the token `BAREWHEN` looks at up to two tokens after it;
- a word after a complete expression on the line of a head: `deploy x in: y` is an argument `in`, and `deploy x in y` is a test.

### 3.5. Can `@name` and `@[path]` share more?

They share the token rule for `@`, the rule that the owner stands on the next line, and their order: directives, then prefix properties. They should not share a value. The payload of a directive is static, and its grammar reads no name of the scenario: `@build: package == "demo"` has no reading. A prefix property holds a value of the run.

One production for every directive is possible (`generic-directive`). It would let a tool read a directive that it does not know. It also moves five checks behind the parse, and section 40.1 of the language says on purpose that the grammar lists the directives. It waits for a decision.

A structural name and an argument collide in every place where both are keys: the block, the line and the prefix of an invocation, and `defaults`. The word wins, and the argument is written through `args`. That escape works in three of the four places:

| Place | Source | Readings |
|---|---|---|
| Block | `args:` and an indented `title: "Weekly"` | 1 |
| Line | `report "weekly", args.title: "Weekly"` | 1 |
| Before the owner | `@[args.title]: "Weekly"` | 1 |
| `defaults` | `defaults for report: args.title: "Weekly"` | 0 |

`defaults-args` closes the gap.

## 4. Candidates

Each candidate has its full difference, its measurements and its witnesses in [the report](grammar-study/report.md). The difference below is shortened where the report has more lines. "Sources" are the 1729 sources of section 2.4 that master reads, and "corpus" is the 1207 valid inputs of the corpus of master. The conflicts of master are 133 predictive conflicts and 32 groups of LR(1) conflicts.

### 4.1. value-forms

Name each value form of a property once. **Adopt.** Adopted with #241.

```diff
 Each
-    = "each" ":" ID ("," ID)? "in" Expr NL
+    = "each" ":" Iteration NL
+
+Iteration
+    = ID ("," ID)? "in" Expr
 Notify
-    = "notify" ":" (ID | "[" Names "]") NL
+    = "notify" ":" Handlers NL
+
+Handlers
+    = ID
+    | "[" Names "]"
 Output
-    = "output" ":" (Type "=")? Value
+    = "output" ":" TypedValue
     | "outputs" ":" Fields
+
+TypedValue
+    = (Type "=")? Value
 LintSelector
-    = "[" ID ("." ID)* "]"
+    = "[" QName "]"
```

`LinePart`, `Prefix` and `GroupPrefix` use the three new names in the place of their copies.

- Source: `exec "echo $name", each: j, other in others, notify: [restart, reload]`, and the same properties before the owner. Every source keeps its text.
- Scanner: no change.
- Parsed structure: the same tokens under the same productions. Three new nodes stand around the forms that were written out.
- Formatter: no change.
- Cost: the grammar only. No section of the language, no case and no parser changes. The corpus of `grammar_corpus.py` gets other identifiers, because it is derived from the rules.
- Evidence: a name stands for its definition, so the language is the same by construction. Measured: 180 productions in the place of 177, and the same conflicts. The corpus stays valid. 1707 sources keep their named nodes, and 22 get one more, the `QName` of a selector. The searches of `File` to 7 tokens with `Expr` to 4 (13,655 valid inputs) and of `Prefix` to 10 tokens (35,888) have the same valid inputs in both grammars.

Why: the form of an iteration, of the handlers and of a typed value is defined in one place. A change of a form, such as a third name of `each`, is one edit and cannot miss a copy.

### 4.2. static-string

One production for a string literal that inserts no value. **Adopt.** Adopted with #242.

```diff
-Path
+StaticString
     = STR
     | RAW
-BuildString
-    = STR
-    | RAW
 Pattern
     = "-"? NUM
-    | STR
-    | RAW
+    | StaticString
     | "true"
```

`Import`, `Asset`, `Body`, `TestDecl`, `BuildValues`, `BuildList`, `BuildAtom` and `NoLint` use `StaticString` in the place of `Path`, `BuildString` and `(STR | RAW)`.

- Source: `import "./a.rcl"`, `@build(os): ["linux", 'darwin']`, `"linux", 'darwin': message "Unix"`. Every source keeps its text.
- Scanner: no change.
- Parsed structure: the same tokens. One name for the node of the literal.
- Formatter: no change.
- Cost: the grammar, and section 33.15 of the language, where three rows say "a string literal has no insertion of a value" for three lists of places. One row for `StaticString` replaces them. The row of the reason of `@nolint` keeps its rule that the string is not blank. The code `RCL1204` and its position stay.
- Evidence: the same language by construction. Measured: 176 productions in the place of 177, and the same conflicts. The corpus stays valid, and every source keeps its named nodes. The searches of `File` to 7 tokens with `Expr` to 4 (13,655 valid inputs) and of `Directive` to 9 tokens (1,346) have the same valid inputs in both grammars.

Why: rule 8 of section 3.2 becomes one production and one row. A key is not a `StaticString`: a key in double quotes can insert a value.

### 4.3. uniform-property

One form `key ":" value` for every property, and the form of the value checked after the parse. **Reject.**

```diff
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" "failure" | "always") ":" (Suite | Value)
 Part
-    | (ArgKey | PartKey) ":" Value
+    | (ArgKey | PartKey) ":" (Value | Suite)
```

The difference is the smallest model of the idea: a key no longer decides whether its block holds steps or fields.

- Witness: `always:` over `cleanup:` over `force: true` has two readings, the steps of a hook or a block of fields. So has `env:` over `PATH:` over `prefix: "/opt"`.
- Scanner: no change. Structure: two trees. Formatter: cannot choose one.
- Cost: not applicable. Measured: 5 inputs of the corpus and 1 source get two readings, and the conflict report confirms 2 of its LR(1) conflicts as ambiguities.

Why: an invocation with a block and a field with a block of fields are the same tokens. Only the key says which one a block holds, so the grammar has to know the keys that take steps.

### 4.4. one-part-list

One list of parts for the block of an invocation and of a group. **Reject.**

```diff
 Part
     | "using" ":" Fields
+    | "on" ":" Expr NL
+    | "steps" ":" Suite
     | (ArgKey | PartKey) ":" Value
```

- Witness: `deploy:` over `on: host` has two readings, the argument `on` or the session of a group. `deploy:` over `steps:` with a nested block has two as well.
- To have one reading, `on`, `steps`, `values`, `defaults`, `handler` and `sessions` would join `PropertyWord`. No operation could then have an argument with one of these names, and appendix A.13 of the language keeps `on` as an argument on purpose.
- Measured: 2 sources get two readings, and 4 inputs of the corpus of the candidate. The conflict report confirms 2 ambiguities.

Why: the parts of a group are words that an operation may use as arguments. Two lists keep those words free.

### 4.5. defaults-as-fields

The entries of `defaults` are a block of fields. **Reject.**

```diff
 Defaults
-    = "defaults" ("for" QName ("," QName)*)? ":" Entries
-
-Entries
-    = NL IN (EntryKey ":" Value)+ OUT
-    | EntryKey ":" Expr ("," EntryKey ":" Expr)* NL
-
-EntryKey
-    = ("policy" | ArgKey) ("." ID)*
+    = "defaults" ("for" QName ("," QName)*)? ":" Fields
```

- Witness: `defaults: policy.timeout: 30m` has one reading today and none after, because a block of fields on a line takes no dotted key. `when: ready`, a key in quotes and a field without a value are accepted after, and a later stage has to reject them.
- Measured: 1 source and 1 input of the corpus are rejected. 18 sources read their entries as fields.

Why: it removes two productions and adds three checks after the parse, with other codes than `RCL1101`. The form that section 39.5 of the language shows for one policy is lost.

### 4.6. named-comma

An optional comma before a named argument of a function call. **Reject.**

```diff
 Args
-    = Arg ("," Arg)* ","?
+    = Arg ("," Arg | Named)* ","?
 
 Arg
-    = (ID ":")? Expr
+    = Named
+    | Expr
+
+Named
+    = ID ":" Expr
```

- Source: `f(a b: c)` would be `f(a, b: c)`. A positional argument keeps its comma: `f(a b)` has no reading.
- Scanner: a space would be required where the comma is left out, as rule 14 requires on a line. Structure: the tree of the form with commas. Formatter: it would print the comma, as on the line of a head.
- Evidence: no input with two readings. Measured: 135 predictive conflicts and 37 groups of LR(1) conflicts, none of them an ambiguity. No source changes. The search of every `Call` to 8 tokens has 144,416 inputs with one reading each; master has 144,000.
- Witness pair: `f(a in: b)` is two arguments, and `f(a in b)` is one test. After a positional argument, each word operator needs the token after it to be read: `in`, `and`, `or`, `if`, `is`, `has` and `not`.

Why: the form saves one character and adds a second spelling, against rule 5 of section 39.1 of the language. On the line of a head the missing comma pays, because steps are short and many. Inside brackets rule 3 of section 3.2 has no exception today, and that is worth more than the character.

### 4.7. any-comma

An optional comma between all arguments of a function call. **Reject.**

```diff
 Args
-    = Arg ("," Arg)* ","?
+    = Arg (","? Arg)* ","?
```

- Witnesses: `f(a - b)`, `f(a [i])` and `f(a (b))` each have two readings: one argument, or two.
- Measured: 8 sources get two readings. 139 predictive conflicts and 47 groups of LR(1) conflicts, 8 of them confirmed as ambiguities.

Why: this reproduces #139. Two expressions side by side are often one expression.

### 4.8. key-comma

An optional comma before every entry with a key and a colon: named arguments, fields of a record in braces, fields and bindings on a line, entries of `defaults`. **Reject.**

```diff
 Bindings
-    | LineBinding ("," LineBinding)* NL
+    | LineBinding (","? LineBinding)* NL
 Fields
-    | LineField ("," LineField)* NL
+    | LineField (","? LineField)* NL
 RecordLiteral
-    = "{" (RecordEntry ("," RecordEntry)* ","?)? "}"
+    = "{" (RecordEntry ("," RecordEntry | Key ":" Expr)* ","?)? "}"
```

`Entries` takes the same optional comma, and `Args` changes as in `named-comma`.

- Source: `values: a: 1 b: 2`, `{a: 1 b: 2}`, `env: A: "1" "B": "2"`.
- Evidence: no input with two readings. Measured: 135 predictive conflicts and 37 groups of LR(1) conflicts, none of them an ambiguity. No source changes. The search of every `Call` and `RecordLiteral` to 8 tokens has 166,944 inputs with one reading each; master has 162,562.
- The rule would not be "a comma is optional". A field without a value keeps its comma (`{a, b}`), and so do the names of `each`, the names of a list and the patterns. `{a: x and: y}` is two fields and `{a: x and y}` is one.

Why: as `named-comma`, in five places. Rule 3 of section 3.2 would get five exceptions with exceptions of their own.

### 4.9. colon-before-body

A colon before every indented body of a value. **Reject.**

```diff
 Construct
-    = Type NL IN (Forward | Field)+ OUT
+    = Type ":" NL IN (Forward | Field)+ OUT
 Collect
-    = "collect" NL IN CollectPart+ OUT
+    = "collect" ":" NL IN CollectPart+ OUT
 MatchValue
-    = "match" Expr NL IN Arm+ ElseArm? OUT
+    = "match" Expr ":" NL IN Arm+ ElseArm? OUT
```

- Witness: `- Server` with an indented `host: "db"` is a typed element today and has no reading after. `- Server:` with the same line is the field `Server` today and after, because rule 12 of the scanner reads a key and a colon after a dash as the first field. The typed element has no spelling left. The same holds for `- collect:`.
- Scanner: rule 12 of section 33.14 would need to know that `Server` is a type, which is a resolution of names in the scanner.
- Measured: 60 sources and 82 inputs of the corpus are rejected.

Why: this reproduces #141. Rule 2 of section 3.2 exists because a colon after a name binds a key.

### 4.10. one-match

One production for the cases of a `match` step and of a `match` value. **Reject.**

```diff
 Case
-    = Patterns ":" (CaseBody | Header LineTail)
+    = Patterns ":" (CaseBody | Header LineTail | Value)
```

- Witness: `"linux": deploy` in a `match` step has two readings: an invocation of `deploy`, or the value of the name `deploy`. A case with a block that holds `deploy:` and a field has two as well.
- Measured: 4 sources and 23 inputs of the corpus get two readings. The conflict report confirms 16 ambiguities.

Why: a name alone is a step in one place and a value in the other. The place decides, and the two productions are how the grammar says so.

### 4.11. match-value-colon

The `match` value takes the colon of the `match` step. **Reject.**

```diff
 MatchValue
-    = "match" Expr NL IN Arm+ ElseArm? OUT
+    = "match" Expr ":" NL IN Arm+ ElseArm? OUT
```

- Source: `tool: match family:` in the place of `tool: match family`.
- Scanner: no change. Rule 12 does not take `- match family:`, because no field starts with two words.
- Structure: the same tree with one more token. Formatter: it would print the colon.
- Evidence: no input with two readings. Measured: 14 sources and 32 inputs of the corpus are rejected, which are the `match` values of today. The conflicts stay the same.

Why: it is a rewrite of every `match` value for no new meaning. The two forms of `match` would look alike, and `match` would differ from `collect` and from a typed construction, which cannot follow (4.9). One rule for the three value forms is the simpler state.

### 4.12. case-invoke

A case on a line holds any invocation, also one with a block. **Reject.**

```diff
 Case
-    = Patterns ":" (CaseBody | Header LineTail)
+    = Patterns ":" (CaseBody | Invoke)
```

- Source: `"linux": deploy:` with an indented `host: "web"`.
- Scanner: no change. Structure: an `Invoke` in the place of `Header LineTail`. Formatter: it would need a rule for which of the two spellings to keep.
- Evidence: no input with two readings. Measured: no source is rejected, and the conflicts stay the same. 11 sources get the node `Invoke` in a case.

Why: the grammar loses one special form and the language gains a second spelling of a case with one step: two colons on one line, or the case with a block. S10 is for a case that fits on a line.

### 4.13. no-barewhen

The word `when` in the place of the token `BAREWHEN`. **Reject.**

```diff
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | "when" Expr)?
```

- Witnesses: `deploy when (x)`, `deploy when [0]`, `deploy when - 1` and `deploy when when (x)` each have two readings: the argument named `when`, or the guard.
- Two other ways to drop the exception were considered. Reserving `when` makes one reading and breaks every value named `when`. Reading `when` after a head always as the guard makes one reading and silently changes `deploy when (x)` from the argument `when(x)` to the guard `(x)`. The facts `when-call-is-the-argument`, `when-index-is-the-argument` and `when-minus-is-the-argument` hold the reading of today.
- Measured: 1 source gets two readings. 41 groups of LR(1) conflicts in the place of 32, 2 of them confirmed as ambiguities.

Why: `when` is both a name and the word of a guard, by a decision of #117. One place has to decide, and the lookahead of `BAREWHEN` is the smallest rule that keeps both.

### 4.14. call-postfix

A call as a postfix form, without the productions `Call` and `FName`. **Reject.**

```diff
 Postfix
-    = Atom ("." ID | "[" Expr "]")*
+    = Atom ("." ID | "[" Expr "]" | CallArgs)*
 Atom
     = Literal
-    | Call
     | VAR
-Call
-    = FName TypeArgs? CallArgs
-
-FName
-    = VAR ("." ID)*
```

- Source: `json.decode[list[User]](body)` keeps one reading, as an index by the value `list[User]` and a call. `json.decode[map[string, int]](body)` and `decode[User?](body)` have no reading: two type arguments are no index, and a nullable type is no expression.
- Scanner: no change. Structure: a chain of postfix forms, and a later stage that turns an index into type arguments.
- Measured: 175 productions, 131 predictive conflicts and 30 groups of LR(1) conflicts. 3 sources and 7 inputs of the corpus are rejected, and 180 sources read their calls in another way.

Why: the candidate removes two groups of LR(1) conflicts, among them the choice between a function name and a value. It pays with the type arguments of a generic call, or with a second grammar that reads types as expressions. It also accepts `names[0](x)`, a call of an element, which the language does not have.

### 4.15. prefix-key

The key of a prefix property is an `ArgKey`, without the class `PrefixKey`. **Adopt.** Adopted with #245, which reverses the choice of #124 that `@[as]` is a syntax error.

```diff
 Prefix
-    | "@" "[" (PrefixKey ("." ID)* | ("outputs" | "args" | "using") ("." ID)+) "]" ":" Value
+    | "@" "[" (ArgKey ("." ID)* | ("outputs" | "args" | "using") ("." ID)+) "]" ":" Value
-PrefixKey
-    = ID - (PropertyWord | "as")
```

- Source: `@[as]: job` before `exec "make"`. Today it has no reading: `RCL1101` at `as`. After, it is the argument `as`, as `as: job` is in a block and on a line today.
- Scanner: no change.
- Parsed structure: every prefix property of today keeps its reading. The new ones are an argument with the name `as`, and a dotted key that starts with it, `@[as.name]`.
- Formatter: no change. It keeps a prefix property as written.
- Cost: one production and one row of section 33.12 less. Sections 39.12 and A.17 lose the sentence about `as`. One syntax case changes its stage: the error of `@[as]` comes from the check, as an argument that the operation does not have (`RCL2202`), at the same position. A parser drops one class.
- Evidence: no source changes its reading. Measured: 176 productions, and the same conflicts. One rejected syntax case gets a reading, the case of `@[as]`. The search of `Prefix` to 10 tokens has 35,888 inputs with one reading each.

Why: section 39.12 says that the key of a prefix property is a key of the block of the owner. With the candidate that is exact, and the same mistake has the same code in the three places. No operation can have a parameter `as` (section 33.15, `RCL1205`), so the check always reports it. This was a decision of #124, so it is a proposal and not a correction.

### 4.16. generic-directive

One production for every directive, and its name, arguments, payload and owner checked after the parse. **Defer.**

```diff
 UnitDirective
-    = "@" "unit" "." "build" BuildCondition NL
+    = "@" "unit" "." ID DirectiveTail
 
 Directive
-    = Build
-    | NoLint
+    = "@" DirectiveName DirectiveTail
+
+DirectiveTail
+    = ("(" Symbols ")")? LintSelector? ":" (BuildOr | BuildList) NL
+DirectiveName
+    = ID - UnitWord
```

`Build`, `BuildCondition`, `Selector`, `BuildValues` and `NoLint` go, and a declaration and a `match` step take `Directive*`.

- Source: every directive of today keeps its text. `@deprecated: "Use install"`, `@build(os, arch): [...]` and `@nolint` before a `match` step get a reading, and a later stage rejects them.
- Scanner: no change. The name `unit` still marks a directive of the file, because a directive before the first import would otherwise belong to the file or to the import.
- Parsed structure: one node for a directive, with a name, symbols, a selector and a static payload. The payload stays static: `@build: package == "demo"` has no reading.
- Formatter: it could keep a directive that it does not know.
- Cost: five productions go and three come, and section 33.15 gets five rows more: the name is known, the arguments fit the name, the selector stands only on `@nolint`, the payload fits the name, the owner takes the directive. Each needs a code and a position. Section 40.1 changes its statement that the grammar lists the directives. Seven rejected syntax cases get a reading and need another code.
- Evidence: no input with two readings. Measured: 175 productions, 130 predictive conflicts and 31 groups of LR(1) conflicts. No source is rejected. The 105 sources with a directive read it with other nodes.

Missing for a decision: whether a tool of one version of the language must read a source with a directive of a later version, and which codes the five checks get. Without that need, the grammar of today is the more exact one.

### 4.17. defaults-args

An entry of `defaults` can be `args`, as a property of an invocation can. **Adopt.** Adopted with #244.

```diff
 EntryKey
-    = ("policy" | ArgKey) ("." ID)*
+    = ("policy" | "args" | ArgKey) ("." ID)*
```

- Source: `defaults for report: args.title: "Weekly"`, or `args:` with a block of fields under `defaults for report:`.
- Scanner: no change.
- Parsed structure: an entry with the key `args`, in the forms that `args` has among the properties of an invocation.
- Formatter: no new rule. Section 9.6 of the format applies section 9.2 to the entries.
- Cost: one word in one production. Section 39.5 of the language says that `args` holds arguments by name, as in section 12.9. The check gives an entry of `args` the rules of the argument that it names. A compiler reads one more key and merges it as it merges `args` of an invocation.
- Evidence: no source changes its reading. Measured: the same conflicts. The search of `Defaults` to 9 tokens has 15,270 inputs with one reading each; master has 10,180.

Why: an argument with the name of a structural word is written through `args`. In `defaults` it has no spelling, so it cannot have a default. The probe `structural-workdir` shows the same for every later structural word: the default of the argument is then lost with no way to write it.

### 4.18. word-lists

A word that `VarWord` excludes stands in no second list. **Adopt.** Adopted with #243.

```diff
 RootWord
-    | "handler" | "template" | "test" | "group" | "embed" | "match"
+    | "handler" | "template" | "test" | "group" | "embed"
 TypeWord
-    = "collect" | "missing" | "present" | "null"
+    = "collect"
```

- Source: `proxy is null`, `proxy is present`, `proxy is missing`, `proxy is Server` and a `match` step keep their one reading. `match (x)` as a step has no reading before and after.
- Scanner: no change. Parsed structure: no change. Formatter: no change.
- Cost: two lines of the grammar. Appendix A.1 of the language names `match` among the words that `ROOT` excludes, and A.4 names `null`, `missing` and `present` for `TID`. Both stay true through `VarWord`, and the two sentences would name that list.
- Evidence: `ROOT` is `ID - (VarWord | RootWord)` and `TID` is `ID - (VarWord | TypeWord)`. `VarWord` holds the four words, and no other production uses the two lists, so both classes are the same sets. Measured: the same 492 lowered rules, the same conflicts, corpus and sources, and the same valid inputs in the search of `File` to 7 tokens with `Expr` to 4. The four mutants that drop one of these words from its second list survive every check, because they change nothing.

Why: a word that two lists exclude from one class has two places to change. The mutation run found the four.

## 5. Extension probes

A probe adds one later construct to the grammar. It is an example and not a part of the language. Every probe gives a reading to its own new form, which is an error today. The fifth column lists what else changes: the reading or the rejection of a source that the repository has today. The table of [the report](grammar-study/report.md#candidates-by-extension) has the outcome of every probe on master, on the grammar before the revision and on master with each candidate that is adopted or deferred.

| Probe | Added locally | Consumes a spelling | Reserves a name | Changes a reading or a diagnostic of a source of today | Needs a rewrite |
|---|---|---|---|---|---|
| structural-workdir: a structural property with the name of an argument | No | `workdir:` as an argument | `workdir`, for every operation | 45 sources keep one reading and change it without an error. 14 are rejected, among them `workdir` as an entry of `defaults`. 1 rejected case becomes valid | Every use of the argument, to `args.workdir` |
| header-modifier: `unless` in a header | After an argument or `as` | `x unless y` | None after an argument. Directly after the head: the word, or a second exception as `BAREWHEN` | `deploy unless (x)` gets two readings | No |
| generic-head: type arguments on a head | No | `name[...]` at the start of a step | None | `decode [Config]` gets two readings | A rule about the space, as rule 6 |
| call-of-value: `handlers[0](x)` | No | `value[...](...)` | None | `f[T](x)` gets two readings | Another spelling of a generic call |
| word-operator: `matches` | Yes | `a matches b` | None | None. The token after the word decides | No |
| case-guard: `"a" when c:` | Yes | `when` after patterns | None | None | No |
| build-pair: `@build(os, arch)` | Yes | None | None | 1 rejected case becomes valid, the case of two selectors | No |
| declaration-directive: `@deprecated` | Yes | The name of the directive | None | None | No |
| file-directive: `@unit.requires` | Yes | The name of the directive | None | None | No |
| quoted-selector: `[env."a.b"]` | Yes | None | None | None | No |
| hook-word: `rescue:` | No | `rescue:` as an argument | `rescue`, for every operation | A block under `rescue:` gets two readings | Every use of the argument |
| hook-on-event: `on success:` | Yes | The second word after `on` | None | None | No |
| typed-literal: `Server {host: "db"}` | In an expression and after an argument | A name before a brace | None | `deploy when {host: "db"}` gets two readings | `BAREWHEN` has to look for a brace too |

What the probes show:

- A construct that starts with a word of its own place is local: a second word after `on`, `when` after patterns, a name after `@`.
- A construct that is one new word in a place of names is not local. A structural property and a hook with one word reserve the word for every operation and change the reading of sources without an error. The form with two words costs nothing.
- A suffix of a head or of a value collides with the argument that follows it. A head and a value take what stands behind them today: a list after a head is the primary argument, and brackets with parentheses after a name are a generic call.
- The outcome is the same on master and before the revision for every probe that both grammars can take. The revision caused none of the conflicts. `structural-workdir` changes 45 sources on master and 36 before, because the older grammar reads fewer of today's sources.
- A clean corpus was no proof for `typed-literal`. The corpus of master with the probe has no input with two readings. The corpus of the grammar before the revision derives `x when { }`, which has two, and the same input has two on master. The witness is now part of the probe.
- Neither an adopted candidate nor the deferred one changes an outcome, with one exception of nodes. With `generic-directive`, three directive probes need no change of the grammar. With `value-forms`, `quoted-selector` writes the selector out again, so the 22 sources with a selector lose the node `QName`: the one place where a shared name is undone. With `defaults-args`, the default of the argument `workdir` keeps a spelling.

Three probes of the issue are facts, not changes of the grammar:

- An argument with the name of an operator or of a header word has one reading today: `deploy x in: y`, `deploy as: x`, `f(a, in: b)` (facts `argument-named-in`, `argument-named-as`, `call-argument-named-in`).
- Punctuation inside a nested string or a key does not reach the outer scanner: facts `quoted-key-with-punctuation`, `quoted-key-after-dash` and `nested-string-with-punctuation`. One case failed in the reference until #237 (section 7).
- An embedded language stays opaque in a block literal: fact `block-literal-is-opaque`. A marker with a tag, such as `sql|`, would be a local change of rule 10 of section 33.14: a name before `|` at the end of a line is `RCL1101` today, so the spelling is free.

## 6. Contextual classes and scanner exceptions

A rule with a number in this table is a rule of the scanner in section 33.14 of the language.

| Mechanism | What it decides | Evidence that it is needed | Advice |
|---|---|---|---|
| `ROOT` without `RootWord` | A declaration or a block against an invocation (A.1) | 23 of its 24 words: without one of them a check fails. `match` survives, which is in `VarWord` too | Keep the class. One word less in the list (`word-lists`) |
| `VAR` without `VarWord` | A literal, an operator and `as` against a name (A.2, A.6) | All 15 words | Keep |
| `TID` without `TypeWord` | `collect` and a presence predicate against a type (A.3, A.4) | `collect`. The other three words are in `VarWord` too | Keep the class. One word in the list (`word-lists`) |
| `ArgKey` without `PropertyWord` | A structural property against an argument (A.5) | All 13 words | Keep |
| `PrefixKey` | That `@[as]` is no property | None: no source has two readings without it | Remove (`prefix-key`) |
| `BAREWHEN` | A bare guard against an argument named `when` | Four witnesses with two readings (`no-barewhen`) | Keep |
| Operators that are words | `in`, `is`, `has`, `and`, `or`, `not`, `if`, `else` never start a name | Members of `VarWord`. A new infix word needs no reservation (`word-operator`) | Keep |
| Dotted names | A head, a type, a function, a dotted key and a field read by their place (A.8) | The place is given by the token before and the colon after | Keep |
| A generic call against an index | `f[T](x)` against `xs[i]` (A.11) | One reading only because a value cannot be called (`call-of-value`) | Keep |
| Brackets (rule 5) | A line break inside brackets is no end of a line | Lists and calls over several lines in the sources | Keep |
| Insertions (rule 7) | The text of `$(…)` is scanned as an expression, with nested strings | Fact `nested-string-with-punctuation` | Keep |
| Block literals (rule 10) | The text below a marker is one token | Fact `block-literal-is-opaque`, and A.12 | Keep |
| Continued pipelines (rule 11) | A line that starts with `\|>` continues the line before | Fact `pipeline-continues` | Keep |
| A field after a dash (rule 12) | `- name: x` starts a block of fields on the line of the dash | 15 of the 39 dashes of the sources start a block of fields. It is what blocks `colon-before-body` | Keep |
| Rules 6, 14 and 15 | A space after a head and before a property; no space in a symbol | Checked after a unique reading. `generic-head` would need one more such rule | Keep |

A shorter grammar forces one of four things in these places. `no-barewhen` and `any-comma` give two readings. `call-postfix` needs a second pass that reads types as expressions. `colon-before-body` needs names of types in the scanner. `one-part-list` needs words reserved for every operation.

Of the 56 mutants, 52 are detected: a source gets two readings, or a negative input of the corpus or a rejected case is accepted. The four that survive are the four words of `word-lists`, which `VarWord` excludes from the same class a second time. So every word of a list is needed in one list, and four are not needed in a second one.

When the study began, at `b566a2a`, 16 of these mutants survived, among them the infix words `and`, `or`, `is`, `has` and `in`. The negative inputs of #240 detect them now. A surviving mutant showed only that no check saw the change.

## 7. Other findings

### 7.1. The reference scanner misses a field after a dash

```rcl
output:
    - "$(names["a"])": 1
      other: 2
```

Rule 12 of section 33.14 reads the key and the colon after the dash as the first field of a block. The reference scanner of the measured revision found the key with a pattern that ends a string at the first `"`, so it did not see this key, made no block and rejected the indentation of the second line. The compiler accepts the source and prints it unchanged. The same source with one field had one reading in both. [rnclang/rnclang#237](https://github.com/rnclang/rnclang/issues/237) corrected the scanner: it ends a key in double quotes where it ends a string, after the insertions. The fact `nested-string-key-after-dash` has one reading since, and a syntax case keeps the source.

### 7.2. The reference and the compiler

56 facts have the root `File`. The reference and the compiler agree on all of them. For 36 the grammar has one reading, the compiler accepts the source, and its second formatting pass changes nothing. For 20 the grammar has no reading and the compiler rejects the source. Before the correction of section 7.1, its fact was the one difference. The formatter prints the separators as section 3.2 says: `deploy host: server release: tag` becomes `deploy host: server, release: tag`.

## 8. Ranking

Only the candidates that keep every probe of section 5 as it is on master are ranked.

1. `value-forms`: no change of the language, the most copies removed, nothing to implement.
2. `static-string`: no change of the language, one rule in the place of four rows.
3. `word-lists`: no change of the language, two lines.
4. `defaults-args`: one word in the grammar. It keeps later structural properties possible.
5. `prefix-key`: one class less. One error changes its stage.

`generic-directive` is not ranked: it waits for the decision that section 4.16 names.

## 9. Proposals and their conformance requirements

Each proposal becomes an issue of its own with the labels `spec` and `design`, for the owner to accept or reject. Nothing of this section is part of the language until then.

### 9.1. value-forms, static-string and word-lists

Three issues with the same requirements, because none changes the language.

- `spec/grammar.ebnf` changes as sections 4.1, 4.2 and 4.18 show. Section 33.15 of the language gets one row for `StaticString` in the place of the three rows that only say that a string literal has no insertion.
- No syntax case, no check case and no canonical text changes.
- `python3 tools/grammar_review.py` reports the same counts of sources and of rejected cases as before the change.
- `python3 tools/grammar_study.py --measure` at the pinned revision shows for each: every valid input of the corpus of master stays valid, every source keeps its named nodes, and the bounded searches have the same valid inputs. With `value-forms`, the sources with a selector of `@nolint` get the node `QName` around it, and nothing else differs.
- The mutation run of the changed grammar detects every control mutant.

### 9.2. defaults-args

- Syntax cases: `args` with a block and `args.name` on a line and in a block of `defaults for`, each accepted, with its canonical text. `args` as an entry of `defaults` without `for` is accepted by the syntax.
- Check cases: an entry of `args` names an argument that every operation of the list has, or `RCL2202` at the name. A default through `args` and a default by the plain name for the same argument are `RCL2204` at the second. An invocation that gives the argument, by its name or through `args`, takes no default for it.
- Run cases: the default through `args` is evaluated for each execution that takes it, after the properties that the invocation gives, in the order of the entries.
- Formatter cases: the entry stays as written, on a line or in a block, and a second pass changes nothing.
- The facts `args-in-defaults-block` and `args-in-defaults-line` change to one reading.

### 9.3. prefix-key

- The syntax case of `@[as]` moves to the check: `RCL2202` at `as`, for an operation and for a module. The position does not change.
- `@[as]: job` and `as: job` in a block and on a line report the same code at the key.
- `@[as.name]: v` is the argument `as` with a block of fields: `RCL2202` at `as` too.
- A dot after the guard, `@[when.ready]`, and a key in quotes keep `RCL1101`, and `@[$key]` keeps `RCL1007`.
- Formatter case: `@[as]: job` stays as written.
- The fact `prefix-as` changes to one reading.
