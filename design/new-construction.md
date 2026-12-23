# Typed construction with `new`

This document answers [rnclang/rnclang#262](https://github.com/rnclang/rnclang/issues/262): how a scenario builds a value of a named type. It measures the proposed forms against the grammar, in the way of [the grammar study](grammar-study.md). The measurements were made before the specification took the form, at the revision of section 2.1. #262 adopted the candidate `new-reserved`, and section 8 lists what that change needed.

**This form is no longer a part of the language.** [rnclang/rnclang#282](https://github.com/rnclang/rnclang/issues/282) replaced it before a release had it: a typed record is a type and braces, or a type, a colon and a block, without a word, and `new` is an ordinary name again. [typed-records.md](typed-records.md) measures the forms that replaced it, and its section 6 says why the word was dropped. This document stays as the record of the measurement of #262. Its facts have the readings of the grammar of today, so most of the forms below have none.

The data is in [new-construction/study.yaml](new-construction/study.yaml), the measurements in [new-construction/results.json](new-construction/results.json) and [new-construction/report.md](new-construction/report.md), and `tools/grammar_study.py --study design/new-construction` repeats them.

## 1. Result

Today a typed construction is a type on the line of its key and a block of fields below it. `web: Server` reads like a declaration with a type, the form has no spelling on one line, and an expression has no typed record. The proposal puts the word `new` before the type and a colon before the fields.

| Form | Source | Where it stands |
|---|---|---|
| Fields in a block | `web: new Server:` and an indented `host: "localhost"` | Where a value stands: after the key of a block, after a list dash, after the patterns of a `match` value, after the `=` of a typed output |
| Fields on the line | `web: new Server: host: "localhost", port: 8080` | As the form with a block. The fields go on to the end of the line |
| Fields between braces | `deploy "x", server: new Server {host: "a", port: 80}, force: true` | Where an expression stands |
| No fields | `web: new Server` | Where an expression stands |

Five variants of the grammar were measured. One is worth adopting.

| Candidate | What it does | Advice |
|---|---|---|
| [new-reserved](#41-new-reserved) | The four forms. `new` is no name | Adopt |
| [new-contextual](#42-new-contextual) | The four forms. `new` stays a name | Reject: two readings |
| [new-contextual-when](#43-new-contextual-when) | As `new-contextual`, and `when` is no name of a type | Reject: every later word after an expression brings the two readings back |
| [new-atom](#44-new-atom) | A field read and an index can follow a construction | Reject: two readings |
| [new-line-anywhere](#45-new-line-anywhere) | The fields on a line of `new T:` inside another line | Reject: two readings |

The decisions of the owner hold, with one exception that the issue foresees:

- `new T` replaces the form of today. A type without `new` builds nothing, and a block below it is `RCL1002`.
- Commas between the fields of a line are required.
- The fields on the line of `new T:` stand only where a value stands. Inside a line the construction has braces.
- `new T {...}` stands where an expression stands. A record in braces without a type keeps its expected type.
- `new` cannot stay a name. `deploy new when - 1` has two readings with a contextual `new`, so the word is reserved, as the issue says for this case. Section 4 has the evidence, and section 9 has the question that is left for the owner.

## 2. Method

### 2.1. Baseline

| Name | Commit | SHA-256 of `spec/grammar.ebnf` |
|---|---|---|
| master | `222375b6c9bb42e4ec9b04c2495714f4a3401e37` | `1ed0a0f1e394f247ed3898b49e3a22337aa8c3224b4a43a9eec8ff41a229212e` |

A candidate and a probe are lists of replacements in the text of the grammar, as in the grammar study. The kinds of evidence and what each shows are those of [grammar-study.md](grammar-study.md), section 2.2.

### 2.2. Commands

```sh
python3 -m pip install --requirement tools/requirements.txt
python3 tools/grammar_study.py --study design/new-construction                  # facts and witnesses
python3 tools/grammar_study.py --study design/new-construction --measure        # compare with results.json
python3 tools/grammar_study.py --study design/new-construction --measure --exhaustive
python3 tools/grammar_study.py --study design/new-construction --measure --only "candidate new-reserved"
```

`--measure --write` stores new results and writes the report. The measurements count the sources of the baseline, so `--measure` needs its tree: check out the commit above, and take `tools/grammar_study.py` and `design/new-construction` from the commit that added this document. Since #262 `spec/grammar.ebnf` is no longer the pinned grammar, so the script checks only the facts, which have the readings of the grammar after the change.

The stored results were measured with the functions `measure` and `exhaustive` of the script, one change in each process, and joined. The script has no random part, so a run of the commands above gives the same numbers. The run with `--exhaustive --only "candidate new-atom"` was repeated through the script, and it agrees with the stored results.

### 2.3. Bounds

- Sources: 1923 different sources of the cases and documents that the scanner accepts. The grammar of master reads 1756 of them once and rejects 167.
- Corpus: the fast profile of `grammar_corpus.py`. For master it has 1136 valid inputs.
- Conflicts: `grammar_conflicts.py`. Master has 133 predictive conflicts and 32 groups of LR(1) conflicts, none of them an ambiguity.
- Bounded searches of every derivation, with the alphabet of `grammar_exhaustive.py`: `File` to 7 tokens with `Expr` to 4, the bounds of the grammar study; `Postfix` to 6 tokens, which holds every atom and the construction; and, as the value of `output`, `Construct` to 10 tokens, `Elements` to 9 and `Output` to 8; and `Invoke` to 7 tokens.
- Words after `new`: section 2.4.

The search of `File` to 9 tokens and `Expr` to 6, and the mutation run, are the labeled jobs of CI. They run on the pull request that changes the grammar.

### 2.4. A search with words

The bounded search writes one spelling for an identifier, `x`, so it never puts the word `new` or `when` in the place of a name. An ambiguity between a word and a name stays hidden there, as the grammar study found for `typed-literal`. A second search covers that case. It reads every string of `new` and up to five more words of this alphabet, with balanced brackets, as an expression and after the head `deploy`:

```
new when x - [ ] { } : , ( ) . 1 for in as ?
```

That is 327,094 strings in each of the two places, read with `readings` of `tools/grammar_study.py`. The script is short:

```python
import itertools
import sys
import threading
from pathlib import Path

sys.path.insert(0, "tools")
import grammar_study as gs
from check_yaml import load

WORDS = ["new", "when", "x", "-", "[", "]", "{", "}", ":", ",", "(", ")", ".", "1", "for", "in", "as", "?"]
PAIRS = {")": "(", "]": "[", "}": "{"}


def balanced(words):
    stack = []
    for word in words:
        if word in "([{":
            stack.append(word)
        elif word in PAIRS and (not stack or stack.pop() != PAIRS[word]):
            return False
    return not stack


def main():
    study = load(Path("design/new-construction/study.yaml"))[0]
    edits = {c["id"]: c["edits"] for c in study["candidates"]}.get(sys.argv[1], [])
    text = Path("spec/grammar.ebnf").read_text(encoding="utf-8")
    grammar = gs.lower(gs.apply(text, edits, sys.argv[1]), sys.argv[1])
    for root, form in (("Expr", "{}"), ("File", "deploy {}\n")):
        counts = [0, 0, 0]
        for length in range(int(sys.argv[2]) + 1):
            for rest in itertools.product(WORDS, repeat=length):
                if balanced(rest):
                    counts[gs.readings(grammar, form.format(" ".join(("new",) + rest)), root)] += 1
        print(sys.argv[1], root, counts)


sys.setrecursionlimit(100000)
threading.stack_size(256 * 1024 * 1024)
thread = threading.Thread(target=main)
thread.start()
thread.join()
```

Run it from the root of the repository with the name of a candidate, or `master`, and the bound: `python3 words.py new-reserved 5`.

### 2.5. What was not done

- No source was run, and no candidate is implemented in a compiler.
- The sources of the stages `run`, `evaluate` and `tool` are not among the 1923 sources: `grammar_review.py` reads the stages `syntax`, `check`, `test`, `doc` and `lint` and the documents. A separate reading of every string of every case file and of every `.rcl` file found the uses of section 7.

## 3. The grammar

The difference of `new-reserved` to master:

```diff
 Fields
     = NL IN Field+ OUT
-    | LineField ("," LineField)* NL
+    | LineFields
+
+LineFields
+    = LineField ("," LineField)* NL
 Construct
-    = Type NL IN (Forward | Field)+ OUT
+    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
 Postfix
     = Atom ("." ID | "[" Expr "]")*
+    | New
+
+New
+    = "new" Type RecordLiteral?
 TID
-    = ID - (VarWord | TypeWord)
+    = ID - VarWord
 VarWord
-    | "match"
+    | "match" | "new"
-TypeWord
-    = "collect"
```

- `Construct` is a form of `Value`, as today. Its colon opens the fields, as the colon of a key opens a block of fields. The fields on the line are the production of a block of fields on a line, with its required comma.
- `New` is a form of an expression, next to `Postfix`. It holds the construction with braces and the one without fields. `web: new Server` is the `Value` that is an expression.
- The scanner does not change. After a dash, rule 12 of section 33.14 of the language reads a key and a colon as the first field of a block. `- new Server:` has two words before its colon, so it is no such field, and the scanner needs no name of a type. This was what made the grammar study reject a colon before the body of a typed construction ([grammar-study.md](grammar-study.md), section 4.9).
- `TypeWord` goes. It kept `collect` out of the types, so that the block below `hosts: collect` was no construction of a type `collect`. A construction now starts with `new`.

## 4. Candidates

"Sources" are the 1756 sources that master reads. Each candidate has its full difference, its measurements and its witnesses in [the report](new-construction/report.md).

### 4.1. new-reserved

The four forms, and `new` is a word of `VarWord`. **Adopt.** Adopted with #262.

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | Confirmed ambiguities |
|---|---|---|---|---|---|
| master | 178 | 490 | 133 | 32 | 0 |
| `new-reserved` | 179 | 497 | 133 | 32 | 0 |

| Evidence | Result |
|---|---|
| The 1136 valid inputs of the corpus of master | 1113 stay valid. 23 are rejected: the typed constructions of today |
| The corpus of the candidate | 1145 valid inputs and 741 negative ones. None has two readings, and none is rejected against its expectation |
| The 1756 sources that master reads | 1729 keep their named nodes. 27 are rejected: the sources with a typed construction of today or with the name `new` |
| `File` to 7 tokens with `Expr` to 4 | 14,216 valid inputs, one reading each. Master has 13,663 |
| `Postfix` to 6 tokens, as an expression | 22,591. Master has 21,994 |
| `Construct` to 10 tokens, as the value of `output` | 19,305. Master has 3,563 |
| `Elements` to 9 tokens, as the value of `output` | 5,411. Master has 5,150 |
| `Output` to 8 tokens | 127,081. Master has 125,641 |
| `Invoke` to 7 tokens | 155,048. Master has 153,123 |
| `new` and up to five words, as an expression and after a head | 1,005 and 2,814 strings with one reading. None has two. Master: 1,443 and 4,861 |

- Source: section 1. `rename old: "a", new: "b"`, `{new: 1}`, `replace(text, old: "a", new: "b")` and `change.new` keep their reading, because a key and the name of a field are no `VAR`. `new.changed`, `new in old` and `x is new` have no reading. `file "/etc/app.conf" as new` and `values:` with `new: 1` keep one reading and are `RCL1205`, by the rule for a declared name with a word of `VarWord`.
- Scanner: no change.
- Parsed structure: one token decides. A value or an expression that starts with `new` is a construction, and the token after its type decides the form: a colon, a brace, or neither.
- Silent change: one. `deploy new when - 1` is the value `new` with a guard today and a construction of a type `when` after. Section 2.4 found no other string that both grammars read and that is no key `new`. A source of this kind declares the name `new`, which is `RCL1205` after the change, so it does not pass the check.
- Cost: every typed construction of the repository gets the word and the colon, and the name `new` leaves two modules of `std/prelude` and two run cases (section 7).

Why: the word marks the construction for the reader and for the parser, and it removes three special rules: a value that continues after a type without a colon, the exclusion of `collect` from the types, and the pair `- Server` and `- Server:` that differ by a colon only. The number of predictive conflicts and of groups of LR(1) conflicts is that of master.

### 4.2. new-contextual

The same forms, and `new` stays a name. **Reject.**

- Witnesses: `deploy new when - 1`, `deploy new when {a: 1}` and `deploy new when [T]` each have two readings: the value `new` with a guard, or a construction of the type `when`. `[a for x in new when - 1]` has two as well, with the filter of a comprehension.
- Measured: 135 predictive conflicts and 34 groups of LR(1) conflicts, none confirmed as an ambiguity. Its corpus has no input with two readings, and neither have the searches of `File` to 7 tokens with `Expr` to 4 (14,216 valid inputs), of `Postfix` to 6 (22,591) and of `Invoke` to 7 (155,048). They cannot have one, because they write every name as `x` (section 2.4). The witnesses and the search with words do.
- The search with words finds 30 strings with two readings after a head to four words after `new`, and 194 to five. All hold `new when` before `-`, `[` or `{`. None is found in an expression to five words: the comprehension needs more.

Why: `when` can follow a complete expression, as a guard and as the filter of a comprehension, and it can be the name of a type. The owner decided for this case that `new` becomes a reserved word.

### 4.3. new-contextual-when

As `new-contextual`, and `when` joins `TypeWord`, so no type has this name. **Reject.**

- Evidence: no input with two readings. Measured: 135 predictive conflicts and 34 groups of LR(1) conflicts, none of them an ambiguity, a corpus without a failure, and the three searches of `new-contextual` with the same counts. The search with words has no string with two readings to five words after `new`, and every string that master reads keeps a reading but `new[when]()`, a generic call with a type argument of this name.
- Later words bring the two readings back. With the probe `word-operator`, `new matches - 1` is the test of the value `new` or a construction of the type `matches`. With `header-modifier`, `deploy new unless - 1` has two readings. Each word that can follow an expression would have to join `TypeWord`, and the grammar study found that such a word needs no reservation today.
- The same tokens mean two things. After a key, `web: new Server: host: 1` is a construction. In a head, `deploy new Server: host` is the value `new` and the property `Server`, with no error of the syntax, so a line form that is written in a head by mistake is reported late and at another place.
- A parser cannot decide at `new`. `deploy new a.b.c: 1` is the value `new` and a dotted key, and `deploy new a.b.c {d: 1}` is a construction: the token after the whole type decides, and a type can be long.

Why: it keeps a name that is common in scenarios, `old` and `new`, at the price of a second reserved place and of a rule that every later word has to respect. Reserving `new` first is the order that can be undone. A later change from the reserved word to this variant makes the sources with a name `new` valid, and it breaks only a source that has a type with the name `when`: `deploy new when {a: 1}` is a construction of that type with the reserved word, and the value `new` with a guard after. The reverse change breaks every source with a name `new`.

### 4.4. new-atom

As `new-reserved`, with the construction as an atom, so that a field read and an index can follow it. **Reject.**

- Witnesses: `new Server.host` is the type `Server.host` or the field `host` of a new `Server`. `new Box[T]` has type arguments or an index.
- Measured: 135 predictive conflicts and 36 groups of LR(1) conflicts, 4 of them confirmed as ambiguities. 6 inputs of its corpus and 11 inputs of the search of `Postfix` to 6 tokens have two readings.

Why: a type ends with a dotted name and brackets, which are the two forms of access. In `new-reserved` a dot and a bracket after the type belong to the type, and an access needs parentheses: `(new Server).host`. An access after the braces alone would have one reading, `new Server {host: "a"}.host`. It is left out, because `new T {}` and `new T` would then differ before a dot.

### 4.5. new-line-anywhere

As `new-reserved`, with the fields on the line of `new T:` as a part of an expression. **Reject.**

- Witnesses: in `deploy "x", server: new Server: host: "a", force: true`, `force` is a field of the server or a property of the invocation. In `env: A: new T: x: 1, y: 2`, `y` is a field of `T` or a key of `env`.
- Measured: 139 predictive conflicts and 68 groups of LR(1) conflicts, 44 of them confirmed as ambiguities.

Why: a line of fields has no end but the end of its line. This is the decision of the owner, with its measurement.

## 5. Interactions

Each row is a fact of [study.yaml](new-construction/study.yaml), with its readings by master and by `new-reserved`.

| Place | Source | Master | `new-reserved` |
|---|---|---|---|
| Line without commas | `web: new Server: host: "localhost" port: 8080` | 0 | 0 |
| List dash, fields on the line | `- new Server: host: "db", port: 5432` | 0 | 1 |
| List dash, block | `- new Server:` and an indented `host: "db"` | 0 | 1 |
| List dash, the form of today | `- Server` and an indented `host: "db"` | 1 | 0 |
| List dash, a field | `- Server:` and an indented `host: "db"`; `- new: 1` | 1 | 1 |
| `match` value | `"db": new Server: host: "db"`, `else: new Server` | 0 | 1 |
| `collect` | `item: new Server:` and a block; `item: new Server: host: name` | 0 | 1 |
| Typed output | `output: Server = new Server: host: "a"`, and with a block | 0 | 1 |
| `BAREWHEN` | `deploy when new Server {host: "a"} == server` | 0 | 1 |
| Header guard | `deploy new Server when ready` | 0 | 1 |
| Insertion | `message "host $((new Server {host: "a"}).host)"` | 0 | 1 |
| Template | `param server: Server = new Server {host: "a"}` in a template | 0 | 1 |
| Line of properties | `deploy "x", server: new Server {host: "a", port: 80}, force: true` | 0 | 1 |
| Line of properties, line form | `deploy "x", server: new Server: host: "a", force: true` | 0 | 0 |
| Line of fields | `web: new Server: host: "a", limits: new Limits {max: 1}` | 0 | 1 |
| Line of fields, line form inside | `web: new Server: host: "a", limits: new Limits: max: 1` | 0 | 0 |
| `defaults` | block: `server: new Server: host: "a"`; line: `server: new Server {host: "a"}` | 0 | 1 |
| `defaults`, line form on the line | `defaults for deploy: server: new Server: host: "a"` | 0 | 0 |
| Prefix property | `@[server]: new Server: host: "a"`, and with a block | 0 | 1 |
| Map type | `ports: new map[int]: http: 80, https: 443`, and with a block | 0 | 1 |
| Qualified and generic types | `new m.Server {host: "a"}`, `new Pair[string, int] {first: "a", second: 1}`, `new Box[T]` | 0 | 1 |
| A dot after the type | `new Server.host` | 0 | 1, the type `Server.host` |
| Access | `(new Server).host`, `(new Server {host: "a"}).host` | 0 | 1 |
| Access without parentheses | `new Server {host: "a"}.host`, `new Server {host: "a"}["host"]` | 0 | 0 |
| `forward` | a line of the block: 1. On the line of `new T:`: 0 | 0 | 1 and 0 |
| Field shorthand | in the block and in braces: 1. On the line of `new T:`: 0 | 0 | 1 and 0 |

The extension probes of the grammar study, on master and on master with `new-reserved`:

| Probe | master | `new-reserved` | `new-contextual-when` |
|---|---|---|---|
| structural-workdir | 45 sources read in another way, 16 rejected | The same | |
| header-modifier | Two readings: `deploy unless (x)` | The same. `deploy new unless - 1` has one | `deploy new unless - 1` has two |
| generic-head | Two readings | The same | |
| call-of-value | Two readings | The same | |
| word-operator | Local | Local. `new matches - 1` has one reading | `new matches - 1` has two |
| case-guard | Local | Local | |
| build-pair | 1 rejected case becomes valid | The same | |
| declaration-directive | Local | Local | |
| file-directive | Local | Local | |
| quoted-selector | 22 sources read in another way | The same | |
| hook-word | Two readings | The same | |
| hook-on-event | Local | Local | |
| typed-literal | Two readings: `deploy when {host: "db"}` | The same | |

Every probe has the same outcome with `new-reserved` as on master. `typed-literal`, a typed record without a word, keeps its two readings of `deploy when {host: "db"}`. The construction with `new` has one reading there, `deploy when new Server {host: "db"}`, so the language does not need that probe.

## 6. What is settled, and why

- **One text for no fields.** `new T {}` and `new T` are the same construction, and the canonical text is `new T`. The grammar reads both, as it reads a line of properties with and without commas, and the formatter prints one.
- **The author chooses between the block, the line and the braces.** The formatter keeps a block and keeps braces. It keeps the fields on a line while they are at most three and the line has at most 100 columns, and prints a block otherwise: the rule that a block of fields on the line of its key has today ([format.md](../spec/format.md), section 9.3). It never turns a line or a block into braces or back, because only braces are a part of an expression.
- **Commas and spaces.** A comma between two fields of a line and of braces is required. One space follows `new`, one space stands between the type and its brace, and none before the colon.
- **Access.** No field read and no index follows a construction. `(new Server).host` has parentheses, and a dot or a bracket after the type belongs to the type: `new m.Server`, `new Page[Server]` (section 4.4).
- **Map types.** `new map[int]:` takes its entries in a block or on the line. Braces hold a record and never a map, and the empty map stays the call `emptyMap()`, so `new map[int] {a: 1}` and `new map[int]` are `RCL2301`, at the type. This keeps one spelling for the empty map.
- **Positions.** `RCL2301` for a type that is no record and no map stands at the type, as today. `RCL2203` for a required field that is not given stands at the type in each of the four forms. A construction that does not fit its place is `RCL2301` at the word `new`, where the expression starts.
- **Shorthand and `forward`.** A field without a value stands in a block and between braces, as today, and not on the line of `new T:`, where every field has a key and a colon. `forward` stays a line of the block.
- **The dash.** A typed element is `- new T:` with its fields on that line or in a block that is indented further than the dash, or `- new T {...}`. Its fields do not go on in the column of the first field: that rule is for a line that starts with a key and a colon.
- **The form of today.** `web: Server` is the value of a name, so the block below it is `RCL1002` at its first character, by the rule of section 3.2 of the language for a line that opens no block. The change needs no new code. A compiler can say in its message that a construction starts with `new`.
- **`collect`.** The word leaves the exclusions of `TID`, and `TID` excludes the words of `VarWord` only.

## 7. What changes in the repository

A reading of every string of every case file and of every `.rcl` and Markdown file with the grammar of master finds 74 typed constructions: 35 in the conformance cases that `tools/port.py` writes, 32 in other cases, 4 in `spec/language.md` and 3 in `std/prelude`. One more stands in a rejected syntax case. Three diagnostics of check cases stand at the type of a construction and move four columns to the right.

The name `new` is declared in four places: `std/prelude/file-block.rcl` and `std/prelude/file-line.rcl` each have a value `new`, and one case of `conformance/run/files.yaml` and of `conformance/run/dry-run.yaml` binds a result `as new`. `replace(text, old, new)` of `spec/contracts/functions.yaml` keeps its parameter: a named argument is a key.

## 8. What the change of the specification needed

- `spec/grammar.ebnf` changes as section 3 shows.
- `spec/language.md`: section 4.4 with the four forms; section 3.2 without the type among the lines that continue without a colon; section 3.3 and appendix A.3 for the word; sections 11.2 and 11.3 for braces and for a typed element; section 33.12 without `TypeWord`; appendix A.15 for `- new Server:` against `- Server:`.
- `spec/format.md`: the canonical text of section 6.
- Syntax cases, each with its canonical text: the four forms; the spaces; `new T {}`; a line with four fields and a line that is too long; typed elements of a list; each place of the first table of section 5. Rejected: the form of today after a key, after a dash and after `=`; a block without the colon; a colon without fields; a line without commas; the line form inside a line of properties, of fields, of values and of defaults; an access without parentheses; `forward` and a shorthand field on the line; `new` as a name in an expression (`RCL1101`) and as a declared name (`RCL1205`).
- Check cases: the four forms with a record type; a map type on a line and in a block; a generic type; each position of section 6.
- Evaluate cases: the forms build the same value, with the defaults of the type; a construction without fields; typed elements; the order of the fields.
- The facts of [study.yaml](new-construction/study.yaml) change to the readings of the column `new-reserved`, and the facts `typed-element` and `typed-construction-without-colon` of the grammar study change to no reading.
- The mutation run of the changed grammar detects every control mutant, and the mutant that drops `new` from `VarWord`.

## 9. Open questions

- **`new` as a name.** The owner preferred a contextual word and decided that it becomes reserved if the tools find an ambiguity. They do (section 4.2). `new-contextual-when` is the one variant that keeps the name with one reading for every measured input, and section 4.3 says why it is not advised. If the name `new` matters more than those costs, the later change from the reserved word to that variant breaks only a source with a type that has the name `when`.
- **Sessions.** An entry of `sessions` is still a type with its settings below it or on its line, without a colon: `storage: ssh` and a block, `root: sudo via: remote`. The issue does not name it, and this study did not measure a change of it.
