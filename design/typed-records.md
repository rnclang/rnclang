# Typed records without a word

This document answers [rnclang/rnclang#282](https://github.com/rnclang/rnclang/issues/282): how a scenario writes a value with its type, without the word `new` of [#262](https://github.com/rnclang/rnclang/issues/262). It measures the forms of the owner against the grammar, in the way of [the grammar study](grammar-study.md) and of [new-construction.md](new-construction.md), and it records why the word was dropped. The measurements were made before the specification took the forms, at the revision of section 2.1. #282 adopted the candidate `typed-forms`, and section 8 lists what that change needed.

The data is in [typed-records/study.yaml](typed-records/study.yaml), the measurements in [typed-records/results.json](typed-records/results.json) and [typed-records/report.md](typed-records/report.md), and `tools/grammar_study.py --study design/typed-records` repeats them.

## 1. Result

| Source | Meaning |
|---|---|
| `web: Server` | The value of the name `Server` |
| `web: Server {}` | A typed record literal without fields |
| `web: Server {host: "a", port: 80}` | A typed record literal. On one line a comma separates two fields |
| `web: Server {`, `host: "a"`, `port: 80`, `}` on four lines | The same literal over several lines. A line break ends a field, and the canonical text has no comma |
| `web: Server:` and a block of fields | A typed block, after a key |
| `servers: list[Server]:` and elements, `env: map[string]:` and entries | A typed block of a list and of a map |
| `- Server {host: "db"}` | A typed element of a list |
| `- host: "db"` | A plain element. In a list with a type it has the type of the elements |
| `web: Server: 80`, `- Server: "foo"`, `- Server:` and a block | A record with the field `Server`, with every set of declared types |

Eight variants of the grammar were measured. One is adopted.

| Candidate | What it does | Advice |
|---|---|---|
| [typed-forms](#41-typed-forms) | The forms above. `when`, `for`, `each` and `collect` are reserved words, `new` is a name, and a lint directive stands before an output and before an element | Adopt |
| [braces-as-atom](#42-braces-as-atom) | A field read and an index follow typed braces | Defer: one reading, section 9 |
| [when-a-name](#43-when-a-name) | `when` stays a name | Reject: two readings |
| [when-no-type](#44-when-no-type) | `when` is no name of a type and stays the name of a value | Reject: the exception of `BAREWHEN` stays |
| [block-after-dash](#45-block-after-dash) | A typed block after a list dash | Reject: it holds only for a type that is no key |
| [fields-on-the-line](#46-fields-on-the-line) | `web: Server: host: "a"` | Reject: next to the field `Server` of `web: Server: 80` |
| [block-with-equals](#47-block-with-equals) | `web: Server =` and a block | Reject: two readings |
| [optional-comma](#48-optional-comma) | An optional comma between the fields of braces, in the grammar | Reject: fields on one line without a comma |

The measurement contradicts no decision of the owner. Three points are worth knowing, and section 6 weighs them:

- No input has two readings with `typed-forms`: not in its corpus, not in the bounded searches, and not in the searches that write every word of the grammar in the place of a name.
- The token `BAREWHEN` goes, with its exception. With `when` reserved, `deploy when (x)` has one reading, the guard `(x)`.
- The grammar and the scanner read no names of types. A name and a colon after a dash are a key with every set of declarations, so a declaration of a type never makes a valid source invalid, and never changes its reading.

## 2. Method

### 2.1. Baseline

| Name | Commit | SHA-256 of `spec/grammar.ebnf` |
|---|---|---|
| master | `439cf3adc72567c9751671eaac580d9e9003dbc9` | `61eb32c7228c5f19e5a5636093c287c902538c4f11b5d21c8f24c849ba1b2b4c` |

The baseline is the grammar with the word `new` (#262) and with the colon before the settings of a session (#279). A candidate and a probe are lists of replacements in the text of the grammar, as in the grammar study. The kinds of evidence and what each shows are those of [grammar-study.md](grammar-study.md), section 2.2.

The rule for a line break between braces is a rule of the scanner (section 3.2), and no replacement of the grammar. The scanner of `tools/grammar_review.py` has it, so every measurement of this study reads its sources with that rule, the grammar of master too. Section 2.5 measures the rule itself, against the scanner of master.

### 2.2. Commands

```sh
python3 -m pip install --requirement tools/requirements.txt
python3 tools/grammar_study.py --study design/typed-records                  # facts and witnesses
python3 tools/grammar_study.py --study design/typed-records --measure        # compare with results.json
python3 tools/grammar_study.py --study design/typed-records --measure --exhaustive
python3 tools/grammar_study.py --study design/typed-records --measure --only "candidate typed-forms"
python3 design/typed-records/words.py strings typed-forms                    # section 2.4
```

`--measure --write` stores new results and writes the report. The measurements need the tree of the baseline: check out the commit above, and take `tools/grammar_study.py`, `tools/grammar_review.py` and `design/typed-records` from the commit that added this document. A fact of this study has two reading counts: `readings` by the grammar after #282, and `before` by the pinned grammar where the two differ. The script checks `before` at the pinned grammar. Since #282 `spec/grammar.ebnf` is no longer the pinned grammar, so on master the script checks `readings` only.

The stored results were measured with the functions `measure` and `searched` of the script, one change in each process, and joined. The script has no random part.

### 2.3. Bounds

- Sources: 2029 different sources of the cases and documents that the scanner accepts. The grammar of master reads 1834 of them once and rejects 195.
- Corpus: the fast profile of `grammar_corpus.py`. For master it has 1146 valid inputs.
- Conflicts: `grammar_conflicts.py`. Master has 132 predictive conflicts and 32 groups of LR(1) conflicts, none of them an ambiguity.
- Bounded searches of every derivation, with the alphabet of `grammar_exhaustive.py` and the roots of new-construction.md: `File` to 7 tokens with `Expr` to 4; `Postfix` to 6 tokens; and, as the value of `output`, `TypedBlock` to 10 tokens and `Elements` to 9; `Output` to 8 tokens; and `Invoke` to 7 tokens. Master has no production `TypedBlock`, so that search has no counterpart there.
- Words in the place of names: section 2.4.

The search of `File` to 9 tokens and `Expr` to 6, and the mutation run, are the labeled jobs of CI. They ran on the pull request that changed the grammar.

### 2.4. Searches with words

The corpus and the bounded searches write one spelling for an identifier, `x`. They never put a word such as `when` in the place of a name, so an ambiguity between a word and a name stays hidden there, as the grammar study found for its probe `typed-literal`. [typed-records/words.py](typed-records/words.py) makes three searches that do, and each counts the inputs that a candidate reads twice:

- `strings`: every string of up to five words of the first alphabet below, and of up to four words of the second, with balanced brackets, in eight places: as an expression, after a head, after a key, after a dash, and before a block of fields or of elements after a key, after a dash and after the type of an output. A place that takes a line holds only strings with braces, and a place before a block only strings that end with a colon, because only those can hold a typed record or a typed block.

  ```
  when x - [ ] {a: 1} : , ( ) . 1 for in as is
  when x - [ ] {a: 1} : , ( ) . 1 for in as is new ? = if else not collect each match {} |>
  ```

- `names`: every valid input of the corpus of the candidate, with each of the 91 words of the grammar in the place of each `x`, one at a time.
- `slots`: 57 forms with one or two free places around braces and around a typed block, in the places of section 5, with every pair of words of the grammar.

| Search | `typed-forms` | `when-a-name`, the control |
|---|---|---|
| `strings` | 882,068 inputs: 6,935 with one reading, 0 with two | 185,185 inputs after a head: 3,804 with one reading, 140 with two, such as `deploy when {a: 1}` |
| `names` | 163,436 inputs: 128,421 with one reading, 0 with two | 164,892 inputs: 130,852 with one reading, 1 with two, such as `x when { }` |
| `slots` | 398,728 inputs: 260,576 with one reading, 0 with two | 398,728 inputs: 264,716 with one reading, 88 with two |

The control shows that the searches find the known double reading. No input has two readings with `typed-forms`.

### 2.5. The rule of the scanner

The rule for braces is measured against the scanner of master. Every string of every case file, every `.rcl` file and every fenced block of the repository at the baseline was scanned with both scanners: 7,510 strings, of which 7,253 scan with both.

- 5 of them hold braces over several lines. 3 get other tokens: a comma before a closing brace that stands on its own line, which the grammar accepts as the comma after the last field. One of the three is a JSON text of a case and no source.
- No source loses its reading, and none gets another one.

So every source of the repository with commas and line breaks between braces stays valid. The facts of the group "Braces on several lines" of [study.yaml](typed-records/study.yaml) hold the cases that the repository did not have: comments, braces in braces, brackets in braces, a line that ends after an operator, a field with the name of an operator, a conditional in parentheses over lines, and the errors.

### 2.6. What was not done

- No source was run, and no candidate is implemented in a compiler.
- The formatter of section 9.13 of [format.md](../spec/format.md) is specified with cases, and no tool of this repository prints a canonical text. `grammar_review.py` reads every canonical text of the cases once.
- The sources of the stages `run`, `evaluate` and `tool` are not among the sources of section 2.3. Section 2.5 reads their strings with both scanners, and `grammar_review.py` and `check_cases.py` read every case after the change.

## 3. The change

### 3.1. The grammar

The difference of `typed-forms` to master:

```diff
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 Value
+    = Element
+    | TypedBlock
+
+Element
     = Fields
     | Elements
-    | Construct
     | Collect
 Elements
-    = NL IN (DASH Value)+ OUT
+    = NL IN (NoLint* DASH Element)+ OUT
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+TypedBlock
+    = Type ":" (NL IN (Forward | Field)+ OUT | Elements)
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head Expr? Alias? HeaderGuard?
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
+OwnOutput
+    = NoLint* Output
 Postfix
     = Atom ("." ID | "[" Expr "]")*
-    | New
+    | TypedRecord
-New
-    = "new" Type RecordLiteral?
+TypedRecord
+    = Type RecordLiteral
 VarWord
-    | "match" | "new"
+    | "match" | "when" | "for" | "each" | "collect"
```

- `TypedRecord` is a form of an expression, next to `Postfix`, so no access follows its braces. Its type is the production `Type`, and a dot and a bracket before the brace belong to the type.
- `TypedBlock` is a form of `Value`. It holds a block of fields, for a record and for a map, or the elements of a list. The check says which block fits the type.
- `Element` is a value that is no typed block. A list dash takes an `Element`, so no typed block stands after a dash, also not one whose type is no key for rule 12 of the scanner (section 4.5).
- `Header` has its three parts in a row, each of them optional. A guard directly after the head is the production `HeaderGuard`, and the scanner makes no token of its own for it.
- `OwnOutput` is the output of a file and of a case with its lint directives. An element of a list block takes lint directives too.
- The comma of `RecordLiteral` stays required. The line break between braces is a rule of the scanner.

### 3.2. The scanner

Rule 5 of section 33.14 of the language changes, and rule 12 does not.

- Inside parentheses and square brackets a line break still means nothing.
- Where braces are the innermost open bracket, a line break ends a field. The scanner reads a comma there, at the position that an `NL` would have. It reads none after the opening brace, after a comma, and after an operator that needs a right operand: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `??`, `|>`, and the words `and`, `or`, `not`, `in`, `is`, `if`, `else` and `has` where no dot stands before the word.
- The grammar needs no change for it: the comma that the scanner reads is the comma between two fields, and before the closing brace it is the comma after the last field.

The rule is one-sided on purpose. It looks at the last token of a line and never at the first token of the next one. A rule that also asked whether the next line can start a field would read `ports:`, `- 80` and `- 443` between braces as the one field `ports: -80 - 443`, because `-` starts no field. With the rule above, the line break after `ports:` ends the field, and the source is the error `RCL1101` at the end of that line: a value starts on the line of its key.

A word operator at the end of a line is told from a field with the same name by the token before it: `step.in` ends its line, and `a in` does not. A value, a type and a shorthand field never have such a name, because the words are words of `VarWord`.

## 4. Candidates

"Sources" are the 1834 sources that master reads. Each candidate has its full difference, its measurements and its witnesses in [the report](typed-records/report.md).

### 4.1. typed-forms

The forms of section 1. **Adopt.** Adopted with #282.

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | Confirmed ambiguities |
|---|---|---|---|---|---|
| master | 179 | 498 | 132 | 32 | 0 |
| `typed-forms` | 181 | 495 | 135 | 33 | 0 |

| Evidence | Result |
|---|---|
| The 1146 valid inputs of the corpus of master | 967 stay valid. 179 are rejected: the forms with `new`, and the inputs with `when`, `for`, `each` or `collect` as a name |
| The corpus of the candidate | 1043 valid inputs and 755 negative ones. None has two readings, and none is rejected against its expectation |
| The 1834 sources that master reads | 1712 keep their named nodes. 33 are read with other nodes: 32 differ only in the node of a list element and of a guard after a head, and one is `new` before a type. 89 are rejected: 85 with a form of `new`, and 4 that use `when` or `for` as a name. None has two readings |
| The sources that master rejects | 6 are accepted: the rejected cases of the name `new` |
| `File` to 7 tokens with `Expr` to 4 | 13,710 valid inputs, one reading each. Master has 14,216 |
| `Postfix` to 6 tokens, as an expression | 22,049 valid inputs, one reading each. Master has 22,591 |
| `TypedBlock` to 10 tokens, as the value of `output` | 1,277 valid inputs, one reading each. Master has no such production |
| `Elements` to 9 tokens, as the value of `output` | 5,155 valid inputs, one reading each. Master has 5,411 |
| `Output` to 8 tokens | 125,910 valid inputs, one reading each. Master has 127,081 |
| `Invoke` to 7 tokens | 154,675 valid inputs, one reading each. Master has 155,048 |
| Words in the place of names (section 2.4) | No input with two readings |

- Scanner: rule 5 changes (section 3.2). The token `BAREWHEN` goes.
- Parsed structure: after a key, a name decides nothing, and the token after the type does: a brace gives a typed record literal, a colon at the end of the line a typed block, and everything else an expression. A parser reads a type first and looks at one token, as it does for a call with type arguments, `f[T](x)`. The three new predictive conflicts and the new group of LR(1) conflicts are this choice, and none is an ambiguity.
- Silent change: none in a source of the repository. Four readings change for sources that no case had. `deploy when (x)`, `deploy when [x]` and `deploy when - 1` were the argument that starts with the name `when`, and are the guard now. Such a source used a value or a function with the name `when`, which no longer exists (`RCL1205` at its declaration), so it does not pass the check. `deploy new when - 1` was a construction of a type `when` since #262 and is the value `new` with a guard again, as before #262.
- Cost: every use of `new` in the repository takes the new form (section 7), three cases that kept `when` and `for` as names change, and a parser needs the lookahead above.

### 4.2. braces-as-atom

As `typed-forms`, with the typed record literal as an atom, so that `Server {host: "a"}.host` reads the field. **Defer.**

- Measured: 137 predictive conflicts and 33 groups of LR(1) conflicts, none of them an ambiguity. Its corpus has no input with two readings, and neither has the search of `Postfix` to 6 tokens (22,060 valid inputs).
- The form has one reading, because the braces end the type: a dot before the brace belongs to the type, and a dot after it reads a field. A record literal without a type takes the access today: `{host: "a"}.host`.

Why it is not adopted: the owner listed the access after typed braces among the errors, and parentheses are a spelling that always works. The form can be added later without a break, because every source that it would accept is an error today. Section 9 has the question.

### 4.3. when-a-name

As `typed-forms`, and `when` stays a name with the token `BAREWHEN`. **Reject.**

- Witnesses: `deploy when {a: 1}` and `deploy when {a: true} == x` each have two readings: the guard with a record, or the argument that is a typed record of a type `when`.
- Measured: 2 inputs of the search of `File` to 7 tokens with `Expr` to 4, and 130 of the search of `Invoke` to 7 tokens, have two readings. The shortest is `x when { }`. These searches find it because their alphabet has the token `BAREWHEN`. The corpus of the candidate has no such input, and the searches with words find it again (section 2.4).

Why: a type before braces needs no word, so every word that can stand directly after a head, before an expression, could be that type. This is the double reading that made the grammar study reject its probe `typed-literal`.

### 4.4. when-no-type

As `when-a-name`, and `when` is no name of a type. This was the first form of #282. **Reject.**

- Evidence: one reading for every measured input.
- `when` stays the name of a value, so `BAREWHEN` stays, with its exception for `(`, `[` and `-`: `deploy when (x)` is the call `when(x)`.

Why: it keeps a second list of words and a token of the scanner for one name. The owner reserved the word. Then `TID` needs no list of its own, the header is three optional parts, and a `when` after a head always starts the guard.

### 4.5. block-after-dash

As `typed-forms`, and a typed block stands after a list dash, as every other value does. **Reject.**

- Witnesses: `- Server:` with a block is the field `Server`, and `- map[int]:` with a block is a typed block. Rule 12 of the scanner reads a key and a colon after a dash, and `map[int]` is no key. `- m.Server:` is the dotted key `m.Server`, not a qualified type.

Why: the two lines differ only in the form of the type, and a reader cannot predict which is which. The owner decided that the block form does not stand after a dash. `Element` makes this a rule of the grammar for every type, and `- map[int]:` is the error `RCL1101`, at the colon.

### 4.6. fields-on-the-line

As `typed-forms`, with the fields of a typed block on the line of its type. **Reject.**

- Witnesses: `web: Server: 80` is a record with the field `Server`, and `web: Server: host: 80` would be a typed record with the field `host`. Each has one reading. After a dash, `- Server: host: "db"` is the field `Server` with the field `host`, as today.

Why: the fourth token after the key would decide between a field and a type, and the form would not hold after a dash or inside a line. One line has braces, which stand everywhere. This is the decision of the owner, with its measurement.

### 4.7. block-with-equals

As `typed-forms`, with `=` in the place of the colon of a typed block. **Reject.**

- Witnesses: `output: Server =` with a block has two readings: a typed output with a block of fields, or an output whose value is a typed block. So has `output: list[Server] =` with elements.
- Measured: 5 inputs of its corpus and 8 sources have two readings.
- After a dash the form would have one reading, `- Server =` with a block, because `=` follows no key.

Why: the two readings. It is recorded because it is the one measured spelling of a typed block that would stand after a dash.

### 4.8. optional-comma

As `typed-forms`, with an optional comma between two fields of braces in the grammar, in the place of the rule of the scanner. **Reject.**

- Witnesses: `{host: "a" port: 80}` on one line has one reading. `{a: x and: y}` is two fields, and `{a: x and y}` is one.
- Measured: 40 groups of LR(1) conflicts in the place of 33, none of them an ambiguity.

Why: the owner wants a comma between fields on one line, and the grammar study rejected an optional comma between keyed entries ([grammar-study.md](grammar-study.md), section 4.8). A grammar that ignores line breaks between braces also reads the lines `ports:`, `- 80`, `- 443` as one field (section 3.2). The same change for square brackets has two readings: `[a` and `-b]` on two lines.

## 5. Interactions

Each row is one or more facts of [study.yaml](typed-records/study.yaml), with the readings by master and by `typed-forms`. Master is read with the scanner of section 3.2.

| Place | Source | Master | `typed-forms` |
|---|---|---|---|
| A name alone | `web: Server` | 1 | 1 |
| One line | `web: Server {host: "a", port: 80}`, `web: Server {}`, `web: Server{host: "a"}` | 0 | 1 |
| Several lines | `web: Server {`, `host: "a"`, `port: 80`, `}` | 0 | 1 |
| A typed block | `web: Server:` and fields; `servers: list[Server]:` and elements; `env: map[string]:` and entries | 0 | 1 |
| A key on the line of a key | `web: Server: 80` | 1 | 1, the field `Server` |
| Fields after the type | `web: Server: host: "a"` | 0 | 0 |
| A block without the colon | `web: Server` and a block | 0 | 0 |
| List dash, braces | `- Server {host: "db"}`, also over several lines | 0 | 1 |
| List dash, a key | `- Server:` and a block; `- Server: "foo"`; `- Server: {host: "db"}`; `- "Server":` and a block; `- m.Server:` and a block | 1 | 1, a field |
| List dash, a typed block | `- map[int]:` and a block; `- list[int]:` and elements | 0 | 0 |
| List dash, a key and a typed block | `- web: Server:` and a block | 0 | 1 |
| `match` value | `"db": Server {host: "db"}`; `"db": Server:` and a block; a typed record as the subject | 0 | 1 |
| `collect` | `item: Server:` and a block; `item: Server {host: name}` | 0 | 1 |
| Typed output | `output: Server = Server {host: "a"}`; `output: Server = Server:` and a block; `output: Server:` and a block | 0 | 1 |
| Typed output with a block | `output: Server =` and a block of fields | 1 | 1 |
| Guard directly after the head | `deploy when {a: 1}`, `deploy when (x)`, `deploy when - 1`, `deploy when [x]` | 1 | 1, the guard |
| Guard with a typed record | `deploy when Server {host: "a"} == server` | 0 | 1 |
| Guard after an argument | `deploy Server {host: "a"} when ready`; `deploy x when {a: 1}` | 0; 1 | 1 |
| `when` of a comprehension | `[a for x in xs when {a: 1}]`; `[a for x in xs when Server {a: true} == y]` | 1; 0 | 1 |
| Insertion | `"host $((Server {host: "a"}).host)"`; `"$Server {host}"`, a name and text | 0; 1 | 1 |
| Template | A default of a parameter, a value, and `data: Server:` with a block | 0 | 1 |
| Line of properties, optional comma | `deploy "x", server: Server {host: "a"}, force: true`; `deploy Server {host: "a"} force: true` | 0 | 1 |
| A name and braces after a head | `deploy x {host: "a"}`, the argument is a record of the type `x` | 0 | 1 |
| A statement of a name and braces | `Server {host: "a"}`, an invocation of `Server` | 1 | 1 |
| Line of properties, a typed block | `deploy "x", server: Server:` and a block | 0 | 0 |
| `defaults` | In a block: `server: Server:` and fields. On the line: `server: Server {host: "a"}` | 0 | 1 |
| Prefix property | `@[server]: Server:` and a block; `@[server]: Server {host: "a"}` | 0 | 1 |
| Map, qualified and generic types | `map[int] {http: 80}`, `m.Server {host: "a"}`, `Pair[string, int] {first: "a", second: 1}`, `Box[T] {}` | 0 | 1 |
| A nullable type | `Server? {host: "a"}`. The check rejects it | 0 | 1 |
| Conditional | `Server {a: 1} if c else Server {a: 2}` | 0 | 1 |
| Test of a type | `x is Server`; `x is Server {a: 1}` | 1; 0 | 1; 0 |
| Access | `(Server {host: "a"}).host`; `Server {host: "a"}.host`; `Server.host {a: 1}`, the type `Server.host` | 0 | 1; 0; 1 |
| `forward` and shorthand | In a typed block: 1. `Server {forward base}`: 0. `Server {host, port: 80}`: 1 | 0 | 1, 0 and 1 |
| The reserved words as names | `when + 1`, `x is when`, `[for for for in for when when]`, `each + collect`, `hosts: collect` without a block | 1 | 0 |
| The reserved words as keys | `{when: 1, for: 2, each: 3, collect: 4}`, `x.when`, `f(x, when: 1)` | 1 | 1 |
| `new` | `new.changed`, `x is new`, `{new}`; `web: new Server {host: "a"}` | 0; 1 | 1; 0 |
| Lint directive | Before the output of a file and of a case, and before an element of a list | 0 | 1 |
| Build directive | Before an output and before an element | 0 | 0 |

The extension probes of the grammar study, on master and on master with `typed-forms`:

| Probe | master | `typed-forms` |
|---|---|---|
| structural-workdir | 45 sources read in another way; 16 sources rejected; 1 rejected sources accepted | 45 sources read in another way; 16 sources rejected; 1 rejected sources accepted |
| header-modifier | Two readings | Two readings |
| generic-head | Two readings | Two readings |
| call-of-value | Two readings | Two readings |
| word-operator | Local | Local |
| case-guard | Local | Local |
| build-pair | 1 rejected sources accepted | 1 rejected sources accepted |
| declaration-directive | Local | Local |
| file-directive | Local | Local |
| quoted-selector | 22 sources read in another way | 22 sources read in another way |
| hook-word | Two readings | Two readings |
| hook-on-event | Local | Local |
| typed-literal | Two readings | Not measured |

Every probe has its outcome of master but one. `header-modifier`, a new word `unless` directly after a head, has two more readings: `deploy unless {a: 1}` is the modifier with a record, or the argument that is a record of a type `unless`. On master the probe already has the two readings of `deploy unless (x)`, and the grammar study says that such a word needs the exception of `BAREWHEN` again or a reserved word. With `typed-forms` it needs the reserved word. `word-operator`, a new operator `matches`, stays local: an operator stands between two expressions, so `a matches {b: 1}` has no place for a typed record. `typed-literal` is the form of this study with `when` as a name, and was not measured with the candidate.

## 6. Why the word was dropped, and what it costs

#262 put the word `new` before the type: `new Server {host: "a"}`, `new Server:`. The word made a type and braces safe after a guard, and it let a typed block stand after a dash, because `- new Server:` has two words before its colon. It was adopted with #273 and dropped with #282, before a release had it.

Why it was dropped:

- It reserved `new`, a name that scenarios use next to `old`. A contextual word had two readings ([new-construction.md](new-construction.md), section 4.2).
- The forms without it read as what they are: a literal with its type before it, as in other languages, and a block with its type on the line of its key. A reader needs no word that says that a value is built.
- With `when` reserved the forms have one reading. This also removes a token of the scanner and its exception.

What the forms without the word cost, weighed against each other:

1. **A later word directly after a head is a reserved word.** A type before braces is any name, so a word that can stand after a head, before an expression, could be that type (section 4.3). `when` is such a word today, and the probe `header-modifier` shows it for a later `unless`. A word between two expressions is free, and so is a word that is followed by a colon. The cost falls on a scenario that has a value or a type with the later word as its name. With `new` the same later word broke nothing for a typed record, and needed the exception of `BAREWHEN` for `(`, `[` and `-` all the same.
2. **A name and a colon are a key after a dash, and a type after a key.** `- Server:` with a block is a record with the field `Server`, and `web: Server:` with a block is a typed block. Rule 12 of the scanner makes the first reading, and it knows no names of types. The alternative, a typed block after a dash where the name is a type, would let a declaration of a type change the meaning of a valid source. So the reading never depends on the declarations, a typed element has braces, and a list with a type has plain elements.
3. **`web: Server: 80` is a record with the field `Server`.** The line is a block of fields on the line of its key, as before #262. A typed record on one line has braces.

What protects a reader:

- The check. A key with the name of a type is a field, so with an expected record type an unknown field is `RCL2002`, at the key, and a read of a field of the record that was meant is `RCL2002` too. A name alone is a value, so without a value of that name it is `RCL2001`. The check never rejects the four spellings themselves: they are valid with every set of declared types.
- The lint rule `misleading-type-reference` (`RCL7018`). It reports a name alone that reads a value with the name of a type, and a key with the name of a type directly after a dash or first on the line of another key. Quotes around the key say that a field is meant, and silence it. So does `@nolint`, before the binding, the property or the output, or before one element of a list.
- The grammar. A typed block after a dash is an error for every type, and so are fields on the line after a type.

## 7. What is settled, and why

- **The names.** The braces with a type are a typed record literal, the name of the owner. The form with a colon and a block is a typed block: it has the type of the block below, which is a record, a map or a list.
- **One space before the brace.** `Server {host: "a"}` in the canonical text, also `Limits {}`. The source can leave the space out.
- **No fields.** `Server {}`. A typed block has at least one line, and a name alone is a value, so the empty record has one spelling.
- **Braces and maps.** #282 let braces hold a record and never a map: `map[int] {a: 1}` was `RCL2301`, at the type, and the empty map was the call `emptyMap()`. [rnclang/rnclang#290](https://github.com/rnclang/rnclang/issues/290) changed this. Braces hold the entries of a map where a map type is written or expected, so braces and a block of fields mean the same in every place where a value stands: `map[int] {a: 1}` is a typed map literal, `{}` is the empty map where a map is expected, and `emptyMap` is gone ([language.md](../spec/language.md), sections 4.4 and 11.2). No production of the grammar changed for it, and no reading of this study: the grammar already read braces after every type, and every form of a key between them. [#370](https://github.com/rnclang/rnclang/issues/370) completed the rule: `policy`, `args`, `using` and `outputs`, which hold fields and are no values, take braces without a type too, and the other operand of `==` and `!=` gives braces and lists their type (sections 11.2 and 8.8 of the language).
- **Access.** No field read and no index follows typed braces: the decision of the owner. Parentheses always work (section 4.2).
- **Positions.** `RCL2301` stands at the type: for a type that the form does not take, and for a typed record that does not fit its place. `RCL2203` for a required field that is not given stands at the type in both forms. A plain element of a typed list is a block of fields with an expected type, so there it stands at the first key.
- **A name of a type where a value stands.** `web: Server` reads a value. A type is no value, so without a value of that name it is `RCL2001`, with no new code. A compiler can say in its message that a typed record without fields is `Server {}`.
- **A block without the colon** is `RCL1002` at the first character of the block, and a colon without a block is `RCL1002` at the end of the line, by the rules of section 3.2 of the language for a line that opens no block and for a block that is missing.
- **`forward`, dotted keys and blocks** stand in a typed block. Between braces the value of a field is an expression, so a record with a block literal or a list block in a field is written as a block. `typed-forms` kept `forward` out of the braces, and section 5 has its readings. Since [#332](https://github.com/rnclang/rnclang/issues/332) a `forward` stands between the braces of a typed record too: `Server {forward base}` has one reading.
- **Operators at the end of a line.** A line break between braces ends no field after an operator, also after a word operator (section 3.2). A line that starts with an operator is an error, and parentheses make every expression go on over lines.
- **The formatter.** Over several lines no commas, and on one line commas. Where a block can stand, braces over several lines become the block, from the outside in ([format.md](../spec/format.md), section 9.13): braces after a type become the typed block, and braces without a type a block of fields. #282 kept the braces without a type and the braces after a map type, because a block in their place was a map where the braces were an error. Since #290 the two forms mean the same, and the formatter still reads no types. Section 9.13 lists the places where the braces stay, such as after a prefix property when the block would end with a comment line.
- **Lint directives.** `@nolint` stands before the output of a file and of a case, and before an element of a list block. Since [#370](https://github.com/rnclang/rnclang/issues/370) it also stands before a record type and before a session. The output of an invocation and of a group is a property, which a directive before its owner names with a selector. `@build` takes neither.
- **`collect` and a `match` value** keep their bodies without a colon. `hosts: collect:` is an error of the syntax, because `collect` is no name of a type.

## 8. What changes in the repository

- 85 sources of the cases and documents use a form of `new`. A block after a key loses the word, and the other forms become braces. `tools/port.py` writes a typed block with a colon and no word, so the diagnostics at a type keep their columns of the source.
- The case files `construction.yaml` of the stages `syntax`, `check`, `evaluate` and `run` become `typed-records.yaml`.
- Three cases that keep `when` and `for` as names change: two of `conformance/syntax` and one of `conformance/check`.
- One position changes. `config: server.port: 22` in a block of arguments is `RCL1101` at the value and no longer at the second colon, because a name with dots and a colon start a typed block there.
- The facts of [new-construction/study.yaml](new-construction/study.yaml) and four facts of [grammar-study/study.yaml](grammar-study/study.yaml) have the readings of the new grammar.
- `spec/grammar.ebnf`, `spec/language.md` (sections 3.2, 3.3, 3.5, 4.4, 11.2, 11.3, 14.1, 18.5, 33.12 to 33.15, 39.3, 40.2, 40.6, 40.7 and appendix A), `spec/format.md` (sections 1, 4, 6, 9.3, 9.13 and 10), `spec/diagnostics.yaml` (`RCL7018`), `design/sugar.md`, `std/prelude` and the tools change with it.
- The mutation run of the changed grammar detects every control mutant.

## 9. Open questions

- **A field read after typed braces.** `Server {host: "a"}.host` has one reading (section 4.2), and `{host: "a"}.host` is valid today. The owner listed the access among the errors. If the two literals should behave alike, the change is one line of the grammar and breaks no source.
- **Braces and maps.** Answered by [rnclang/rnclang#290](https://github.com/rnclang/rnclang/issues/290): braces hold a map where a map type is written or expected, braces and blocks mean the same where a value stands, and the rule of the formatter needs no exception for the types. `{}` is the empty map there, and `emptyMap()` is removed (section 7).
- **An output with a type on both sides.** `output: Server = Server:` with a block is valid, and so is `output: Server:` with a block. Both give the output the type `Server`. The first form exists since the typed output, and this study did not change it.
