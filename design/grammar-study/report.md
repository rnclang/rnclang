# Grammar study: measurements

`tools/grammar_study.py --measure --write` writes this file from [study.yaml](study.yaml) and [results.json](results.json). [The study](../grammar-study.md) explains it. `⏎` stands for a line break in a source.

## Candidates

### value-forms

Name each value form of a property once. Question 1. Advice: adopt.

```diff
--- before
+++ after
@@ -185,3 +185,6 @@
 Each
-    = "each" ":" ID ("," ID)? "in" Expr NL
+    = "each" ":" Iteration NL
+
+Iteration
+    = ID ("," ID)? "in" Expr
 
@@ -302,4 +305,4 @@
       ) ":" Expr
-    | "each" ":" ID ("," ID)? "in" Expr
-    | "notify" ":" (ID | "[" Names "]")
+    | "each" ":" Iteration
+    | "notify" ":" Handlers
 
@@ -322,3 +325,7 @@
 Notify
-    = "notify" ":" (ID | "[" Names "]") NL
+    = "notify" ":" Handlers NL
+
+Handlers
+    = ID
+    | "[" Names "]"
 
@@ -423,3 +430,3 @@
 LintSelector
-    = "[" ID ("." ID)* "]"
+    = "[" QName "]"
 
@@ -440,3 +447,3 @@
     | "@" "[" ("args" | "using") "]" ":" Fields
-    | "@" "[" "notify" "]" ":" (ID | "[" Names "]") NL
+    | "@" "[" "notify" "]" ":" Handlers NL
     | "@" "[" "sensitive" "]" ":" Expr NL
@@ -446,6 +453,6 @@
     = "@" "[" ("when" | "title" | "concurrency" | "maxFailures") "]" ":" Expr NL
-    | "@" "[" "each" "]" ":" ID ("," ID)? "in" Expr NL
+    | "@" "[" "each" "]" ":" Iteration NL
     | "@" "[" ("policy" | "outputs") "]" ":" Fields
     | "@" "[" "policy" ("." ID)+ "]" ":" Value
-    | "@" "[" "output" "]" ":" (Type "=")? Value
+    | "@" "[" "output" "]" ":" TypedValue
     | "@" "[" ("on" "failure" | "always") "]" ":" Suite
@@ -489,4 +496,7 @@
 Output
-    = "output" ":" (Type "=")? Value
+    = "output" ":" TypedValue
     | "outputs" ":" Fields
+
+TypedValue
+    = (Type "=")? Value
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 180 | 494 | 133 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1197, generator 144, negative 732.
- Sources of the cases and documents, read with both grammars: same 1707, other tree 22, still rejected 166.
  - other tree: conformance/syntax/directives.yaml: a selector with two dots; conformance/syntax/nolint.yaml: a selector after the rules; conformance/syntax/nolint.yaml: spaces of a selector are removed

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "echo $name", each: j, other in others, notify: [restart, reload], when: j > 0` | File | 1 | 1 |  |
| `@nolint(hardcoded-path)[env.PATH]: "Vendor path"⏎@[each]: i, name in names⏎@[notify]: [restart, reload]⏎@[output]: string = result.text⏎exec "echo $name", notify: restart` | File | 1 | 1 | Every changed production, with the same reading |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 13693 inputs; generator 38, valid 13655.
- candidate: 13693 inputs; generator 38, valid 13655.
- The valid inputs of the two grammars are the same.

Bounded search of every derivation of `Prefix` with at most 10 tokens, read as `File` with the tokens `ID` `NL` `EOF` after it:

- master: 35888 inputs; valid 35888.
- candidate: 35888 inputs; valid 35888.
- The valid inputs of the two grammars are the same.

### static-string

One production for a string literal that inserts no value. Question 2. Advice: adopt.

```diff
--- before
+++ after
@@ -20,3 +20,3 @@
 Import
-    = Directive* "import" Path ("as" ID)? NL
+    = Directive* "import" StaticString ("as" ID)? NL
 
@@ -201,4 +201,3 @@
     = "-"? NUM
-    | STR
-    | RAW
+    | StaticString
     | "true"
@@ -215,5 +214,5 @@
 Asset
-    = ID ":" ("text" | "bytes") Path NL
-
-Path
+    = ID ":" ("text" | "bytes") StaticString NL
+
+StaticString
     = STR
@@ -235,3 +234,3 @@
 Body
-    = "source" ":" Path NL
+    = "source" ":" StaticString NL
     | ("text" | "data") ":" Value
@@ -247,3 +246,3 @@
 TestDecl
-    = "test" (STR | RAW) ":" NL IN
+    = "test" StaticString ":" NL IN
       ("template" ":" QName NL)*
@@ -386,3 +385,3 @@
 BuildValues
-    = BuildString
+    = StaticString
     | BuildList
@@ -390,7 +389,3 @@
 BuildList
-    = "[" BuildString ("," BuildString)* ","? "]"
-
-BuildString
-    = STR
-    | RAW
+    = "[" StaticString ("," StaticString)* ","? "]"
 
@@ -411,3 +406,3 @@
     = "build" "." ID
-    | BuildString
+    | StaticString
     | "true"
@@ -420,3 +415,3 @@
 NoLint
-    = "@" "nolint" "(" Symbols ")" LintSelector? ":" (STR | RAW) NL
+    = "@" "nolint" "(" Symbols ")" LintSelector? ":" StaticString NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 176 | 487 | 133 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1206, generator 145, negative 742.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@build(os): ["linux", 'darwin']⏎@nolint(hardcoded-path): 'Vendor path'⏎import "./a.rcl" as a⏎⏎match os:⏎    "linux", 'darwin': message "Unix"` | File | 1 | 1 | Every changed production, with the same reading |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 13693 inputs; generator 38, valid 13655.
- candidate: 13693 inputs; generator 38, valid 13655.
- The valid inputs of the two grammars are the same.

Bounded search of every derivation of `Directive` with at most 9 tokens, read as `File` with the tokens `ID` `NL` `EOF` after it:

- master: 1346 inputs; valid 1346.
- candidate: 1346 inputs; valid 1346.
- The valid inputs of the two grammars are the same.

### uniform-property

One form `key ":" value` for every property, and the form of the value checked after the parse. Question 1. Advice: reject.

```diff
--- before
+++ after
@@ -294,3 +294,3 @@
     | "using" ":" Fields
-    | (ArgKey | PartKey) ":" Value
+    | (ArgKey | PartKey) ":" (Value | Suite)
 
@@ -330,3 +330,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" "failure" | "always") ":" (Suite | Value)
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 496 | 135 | 35 | 5051 | 2 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1202, ambiguous 5.
  - ambiguous: `'group :\n    always :\n        x\n'`
  - ambiguous: `'x :\n    always :\n        x\n'`
  - ambiguous: `'group :\n    output : |\n        text\n    always :\n        x\n'`
- Corpus of the grammar after: valid 1212, ambiguous 2, generator 145, negative 745.
  - fails: `'group :\n    always :\n        x\n'`
  - fails: `'x :\n    x :\n        x\n'`
- Sources of the cases and documents, read with both grammars: same 1728, ambiguous 1, still rejected 166.
  - ambiguous: conformance/syntax/format.yaml: chain of blocks with one entry

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    always:⏎        cleanup:⏎            force: true` | File | 1 | 2 | The steps of a hook, or a block of fields with the key `cleanup` |
| `exec "make":⏎    env:⏎        PATH:⏎            prefix: "/opt"` | File | 1 | 2 | A block of fields, or an invocation of `PATH` |
| `exec "make":⏎    env: i, name in names` | File | 0 | 0 | The names of `each` are no value, so `each` keeps a form of its own |

### one-part-list

One list of parts for the block of an invocation and the block of a group, and the owner checked after the parse. Question 1. Advice: reject.

```diff
--- before
+++ after
@@ -294,2 +294,4 @@
     | "using" ":" Fields
+    | "on" ":" Expr NL
+    | "steps" ":" Suite
     | (ArgKey | PartKey) ":" Value
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 494 | 136 | 34 | 4971 | 2 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1207, ambiguous 4, generator 147, negative 749.
  - fails: `'x :\n    on : x\n'`
  - fails: `'x :\n    steps :\n        x\n'`
- Sources of the cases and documents, read with both grammars: same 1727, ambiguous 2, still rejected 166.
  - ambiguous: conformance/syntax/accepted.yaml: structural words as arguments; conformance/syntax/execution.yaml: on as the name of an argument

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy:⏎    on: host` | File | 1 | 2 | The argument `on`, or the session of a group |
| `deploy:⏎    steps:⏎        build:⏎            fast: true` | File | 1 | 2 | The argument `steps` with a block of fields, or the steps of a group |

### defaults-as-fields

The entries of `defaults` are a block of fields. Question 1. Advice: reject.

```diff
--- before
+++ after
@@ -457,10 +457,3 @@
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

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 175 | 483 | 131 | 32 | 4966 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1206, rejected 1.
  - rejected: `'defaults : policy . x : x\n'`
- Corpus of the grammar after: valid 1189, generator 138, negative 715.
- Sources of the cases and documents, read with both grammars: same 1710, other tree 18, rejected 1, still rejected 166.
  - other tree: conformance/syntax/directives.yaml: directives before every owner that takes them; conformance/syntax/format.yaml: words of import and defaults; conformance/syntax/format.yaml: words of import and defaults (formatted)
  - rejected: conformance/lint/rules.yaml: tries with a delay of the step and of defaults

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `defaults: policy.timeout: 30m` | File | 1 | 0 | A block of fields on a line takes no dotted key (section 39.3) |
| `defaults for exec:⏎    when: ready` | File | 0 | 1 | A structural property that is no default is an error after the parse |
| `defaults for exec:⏎    "workdir": "/opt"⏎    env` | File | 0 | 1 | A key in quotes and a field without a value are errors after the parse |

### named-comma

An optional comma before a named argument of a function call. Question 2. Advice: reject.

```diff
--- before
+++ after
@@ -584,6 +584,10 @@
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

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 178 | 494 | 135 | 37 | 697 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1211, generator 145, negative 743.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `f(a b: c)` | Expr | 0 | 1 | The same tree as `f(a, b: c)`: a second spelling |
| `f(a, b: c)` | Expr | 1 | 1 |  |
| `f(a in: b)` | Expr | 0 | 1 | Two arguments. One colon less, `f(a in b)`, is one argument |
| `f(a in b)` | Expr | 1 | 1 |  |
| `f(a - b)` | Expr | 1 | 1 | Positional boundaries stay explicit |
| `f(a b)` | Expr | 0 | 0 |  |
| `f(x: a y: b if c else d z: e)` | Expr | 0 | 1 |  |

Bounded search of every derivation of `Call` with at most 8 tokens, read as `Expr`:

- master: 144000 inputs; valid 144000.
- candidate: 144416 inputs; valid 144416.
- The valid inputs of the two grammars are not the same.

### any-comma

An optional comma between all arguments of a function call. Question 2. Advice: reject.

```diff
--- before
+++ after
@@ -584,3 +584,3 @@
 Args
-    = Arg ("," Arg)* ","?
+    = Arg (","? Arg)* ","?
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 139 | 47 | 5001 | 8 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1210, generator 145, negative 736.
- Sources of the cases and documents, read with both grammars: same 1721, ambiguous 8, still rejected 166.
  - ambiguous: conformance/syntax/optional-inline-commas.yaml: subtraction remains one function argument; conformance/syntax/optional-inline-commas.yaml: indexing remains one function argument; conformance/check/errors.yaml: type before presence

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `f(a - b)` | Expr | 1 | 2 | A subtraction, or two arguments |
| `f(a [i])` | Expr | 1 | 2 | An index, or two arguments |
| `f(a (b))` | Expr | 1 | 2 | A call, or two arguments |

### key-comma

An optional comma before every entry with a key and a colon. Question 2. Advice: reject.

```diff
--- before
+++ after
@@ -120,3 +120,3 @@
     = NL IN Binding+ OUT
-    | LineBinding ("," LineBinding)* NL
+    | LineBinding (","? LineBinding)* NL
 
@@ -145,3 +145,3 @@
     = NL IN Field+ OUT
-    | LineField ("," LineField)* NL
+    | LineField (","? LineField)* NL
 
@@ -461,3 +461,3 @@
     = NL IN (EntryKey ":" Value)+ OUT
-    | EntryKey ":" Expr ("," EntryKey ":" Expr)* NL
+    | EntryKey ":" Expr (","? EntryKey ":" Expr)* NL
 
@@ -556,3 +556,3 @@
 RecordLiteral
-    = "{" (RecordEntry ("," RecordEntry)* ","?)? "}"
+    = "{" (RecordEntry ("," RecordEntry | Key ":" Expr)* ","?)? "}"
 
@@ -584,6 +584,10 @@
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

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 178 | 496 | 135 | 37 | 740 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1221, generator 145, negative 736.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `values: a: 1 b: 2` | File | 0 | 1 |  |
| `exec "make":⏎    env: A: "1" "B": "2"` | File | 0 | 1 |  |
| `{a: 1 b: 2}` | Expr | 0 | 1 |  |
| `{a b: 2}` | Expr | 0 | 1 | A field without a value still needs its comma after it: `{a, b}` |
| `{a b}` | Expr | 0 | 0 |  |
| `{a: x and: y}` | Expr | 0 | 1 | Two fields. `{a: x and y}` is one |
| `deploy each: i item in items` | File | 0 | 0 | The names of `each` keep their comma |

Bounded search of every derivation of `Call` with at most 8 tokens, `RecordLiteral` with at most 8 tokens, read as `Expr`:

- master: 162562 inputs; valid 162562.
- candidate: 166944 inputs; valid 166944.
- The valid inputs of the two grammars are not the same.

### colon-before-body

A colon before every indented body of a value. Question 2. Advice: reject.

```diff
--- before
+++ after
@@ -170,3 +170,3 @@
 Construct
-    = Type NL IN (Forward | Field)+ OUT
+    = Type ":" NL IN (Forward | Field)+ OUT
 
@@ -176,3 +176,3 @@
 Collect
-    = "collect" NL IN CollectPart+ OUT
+    = "collect" ":" NL IN CollectPart+ OUT
 
@@ -188,3 +188,3 @@
 MatchValue
-    = "match" Expr NL IN Arm+ ElseArm? OUT
+    = "match" Expr ":" NL IN Arm+ ElseArm? OUT
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 133 | 33 | 5168 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1125, rejected 82.
  - rejected: `'output : x\n    x\n'`
  - rejected: `'output : collect\n    item : |\n        text\n'`
  - rejected: `'output : match x\n    1 : |\n        text\n'`
- Corpus of the grammar after: valid 1201, generator 149, negative 750.
- Sources of the cases and documents, read with both grammars: same 1669, rejected 60, accepted 2, still rejected 164.
  - rejected: conformance/syntax/accepted.yaml: patterns of several types; conformance/syntax/canonical.yaml: match as a value; conformance/syntax/canonical.yaml: match as a value (formatted)
  - accepted: conformance/syntax/errors.yaml:match value with a colon (rejected); conformance/syntax/indentation-value-blocks.yaml:a colon after a value match subject is invalid syntax (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `output:⏎    - Server⏎        host: "db"` | File | 1 | 0 | The typed element of today |
| `output:⏎    - Server:⏎        host: "db"` | File | 1 | 1 | Still the field `Server`, by rule 12 of the scanner: the typed element has no spelling left |
| `output:⏎    - collect:⏎        each: server in servers⏎        item: server.host` | File | 1 | 1 | A field `collect` today and after: `collect` in a list has no spelling left |
| `values:⏎    web: Server:⏎        host: "web01"` | File | 0 | 1 |  |

### one-match

One production for the cases of a `match` step and of a `match` value. Question 3. Advice: reject.

```diff
--- before
+++ after
@@ -474,3 +474,3 @@
 Case
-    = Patterns ":" (CaseBody | Header LineTail)
+    = Patterns ":" (CaseBody | Header LineTail | Value)
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 493 | 135 | 41 | 5039 | 16 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1184, ambiguous 23.
  - ambiguous: `'match x :\n    1 : x\n'`
  - ambiguous: `'match x :\n    1 , 1 : x\n'`
  - ambiguous: `'match x :\n    -1 : x\n'`
- Corpus of the grammar after: valid 1207, ambiguous 6, generator 145, negative 743.
  - fails: `'match x :\n    1 :\n        output : |\n            text\n'`
  - fails: `'match x :\n    1 :\n        x\n'`
  - fails: `'match x :\n    1 : x\n'`
- Sources of the cases and documents, read with both grammars: same 1725, ambiguous 4, still rejected 166.
  - ambiguous: conformance/syntax/accepted.yaml: match step with several patterns; conformance/syntax/canonical.yaml: match; conformance/syntax/canonical.yaml: match (formatted)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `match os:⏎    "linux": deploy` | File | 1 | 2 | An invocation of `deploy`, or the value of the name `deploy` |
| `match os:⏎    "linux":⏎        deploy:⏎            host: "web"` | File | 1 | 2 | A step with a block, or a block of fields |

### match-value-colon

The `match` value takes the colon of the `match` step. Question 3. Advice: reject.

```diff
--- before
+++ after
@@ -188,3 +188,3 @@
 MatchValue
-    = "match" Expr NL IN Arm+ ElseArm? OUT
+    = "match" Expr ":" NL IN Arm+ ElseArm? OUT
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 133 | 32 | 5168 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1175, rejected 32.
  - rejected: `'output : match x\n    1 : |\n        text\n'`
  - rejected: `'output : match x\n    1 : |\n        text\n    1 : |\n        text\n'`
  - rejected: `'output : match x\n    1 : |\n        text\n    else : |\n        text\n'`
- Corpus of the grammar after: valid 1207, generator 145, negative 744.
- Sources of the cases and documents, read with both grammars: same 1715, rejected 14, accepted 2, still rejected 164.
  - rejected: conformance/syntax/accepted.yaml: patterns of several types; conformance/syntax/canonical.yaml: match as a value; conformance/syntax/canonical.yaml: match as a value (formatted)
  - accepted: conformance/syntax/errors.yaml:match value with a colon (rejected); conformance/syntax/indentation-value-blocks.yaml:a colon after a value match subject is invalid syntax (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `values:⏎    tool: match family⏎        "debian": "apt-get"⏎        else: "dnf"` | File | 1 | 0 |  |
| `values:⏎    tool: match family:⏎        "debian": "apt-get"⏎        else: "dnf"` | File | 0 | 1 |  |
| `output:⏎    - match family:⏎        "debian": "apt-get"⏎        else: "dnf"` | File | 0 | 1 | No field starts with two words, so rule 12 of the scanner does not take the line |

### case-invoke

A case on a line holds any invocation, also one with a block. Question 3. Advice: reject.

```diff
--- before
+++ after
@@ -474,3 +474,3 @@
 Case
-    = Patterns ":" (CaseBody | Header LineTail)
+    = Patterns ":" (CaseBody | Invoke)
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 133 | 32 | 4901 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1207, generator 144, negative 749.
- Sources of the cases and documents, read with both grammars: same 1718, other tree 11, still rejected 166.
  - other tree: conformance/syntax/directives.yaml: directives before every owner that takes them; conformance/syntax/directives.yaml: several directives before a parameter and a match step; conformance/syntax/format.yaml: canonical text stays as it is

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `match os:⏎    "linux": deploy:⏎        host: "web"` | File | 0 | 1 | A second spelling of the case below |
| `match os:⏎    "linux":⏎        deploy:⏎            host: "web"` | File | 1 | 1 |  |

### no-barewhen

The word `when` in the place of the token BAREWHEN. Question 4. Advice: reject.

```diff
--- before
+++ after
@@ -6,3 +6,3 @@
 
-(* scanner: NL IN OUT DASH BLOCK BAREWHEN EOF NonNewline StringCharacter RawCharacter *)
+(* scanner: NL IN OUT DASH BLOCK EOF NonNewline StringCharacter RawCharacter *)
 
@@ -260,3 +260,3 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | "when" Expr)?
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 134 | 41 | 5105 | 2 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1205, generator 145, negative 743.
- Sources of the cases and documents, read with both grammars: same 1728, ambiguous 1, still rejected 166.
  - ambiguous: conformance/syntax/header-guards.yaml: the name when stays an argument

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy when (x)` | File | 1 | 2 | The argument `when(x)`, or the guard `(x)` |
| `deploy when [0]` | File | 1 | 2 |  |
| `deploy when - 1` | File | 1 | 2 |  |
| `deploy when when (x)` | File | 1 | 2 |  |
| `deploy when ready` | File | 1 | 1 |  |

### call-postfix

A call as a postfix form, without the productions `Call` and `FName`. Question 4. Advice: reject.

```diff
--- before
+++ after
@@ -545,3 +545,3 @@
 Postfix
-    = Atom ("." ID | "[" Expr "]")*
+    = Atom ("." ID | "[" Expr "]" | CallArgs)*
 
@@ -549,3 +549,2 @@
     = Literal
-    | Call
     | VAR
@@ -573,8 +572,2 @@
     | "null"
-
-Call
-    = FName TypeArgs? CallArgs
-
-FName
-    = VAR ("." ID)*
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 175 | 490 | 131 | 30 | 4848 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1200, rejected 7.
  - rejected: `'x x [ x , x ] ( )\n'`
  - rejected: `'x x [ x , x , x ] ( )\n'`
  - rejected: `'x x [ x , ] ( )\n'`
- Corpus of the grammar after: valid 1204, generator 145, negative 744.
- Sources of the cases and documents, read with both grammars: same 1546, other tree 180, rejected 3, still rejected 166.
  - other tree: conformance/syntax/accepted.yaml: generic call and index; conformance/syntax/accepted.yaml: match as the name of a field and of a function; conformance/syntax/comprehensions.yaml: the item can be conditional and nested in a call
  - rejected: conformance/check/accepted.yaml: all type arguments; conformance/check/decode.yaml: a second decoder type is still an error; conformance/check/errors.yaml: too many type arguments

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `json.decode[list[User]](body)` | Expr | 1 | 1 | After: an index by the value `list[User]`, then a call |
| `json.decode[map[string, int]](body)` | Expr | 1 | 0 | Two type arguments are no index |
| `decode[User?](body)` | Expr | 1 | 0 | A nullable type is no expression |
| `names[0](x)` | Expr | 0 | 1 | A call of an element, which the language does not have |

### word-lists

A word that `VarWord` excludes stands in no second list, so `RootWord` loses `match` and `TypeWord` three words. Question 4. Advice: adopt.

```diff
--- before
+++ after
@@ -686,3 +686,3 @@
     | "type" | "values" | "resources" | "sessions" | "defaults"
-    | "handler" | "template" | "test" | "group" | "embed" | "match"
+    | "handler" | "template" | "test" | "group" | "embed"
     | "output" | "outputs" | "include" | "slot" | "fill" | "trait"
@@ -691,3 +691,3 @@
 TypeWord
-    = "collect" | "missing" | "present" | "null"
+    = "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 133 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1207, generator 145, negative 743.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `values:⏎    direct: proxy is null⏎    known: proxy is present⏎    unset: proxy is missing⏎    typed: proxy is Server` | File | 1 | 1 | The three predicates and a test of a type, with the same reading |
| `match os:⏎    "linux": deploy` | File | 1 | 1 |  |
| `match (x)` | File | 0 | 0 | `match` starts no invocation, before and after |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 13693 inputs; generator 38, valid 13655.
- candidate: 13693 inputs; generator 38, valid 13655.
- The valid inputs of the two grammars are the same.

### prefix-key

The key of a prefix property is an `ArgKey`, without the class `PrefixKey`. Question 4. Advice: adopt.

```diff
--- before
+++ after
@@ -442,3 +442,3 @@
     | "@" "[" "sensitive" "]" ":" Expr NL
-    | "@" "[" (PrefixKey ("." ID)* | ("outputs" | "args" | "using") ("." ID)+) "]" ":" Value
+    | "@" "[" (ArgKey ("." ID)* | ("outputs" | "args" | "using") ("." ID)+) "]" ":" Value
 
@@ -675,4 +675,3 @@
 
-PrefixKey
-    = ID - (PropertyWord | "as")
+
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 176 | 492 | 133 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1146, generator 145, negative 732.
- Sources of the cases and documents, read with both grammars: same 1729, accepted 1, still rejected 165.
  - accepted: conformance/syntax/prefix-properties.yaml:the name of the result is no property (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@[as]: job⏎exec "make"` | File | 0 | 1 | The argument `as`, as in the block and on the line. No operation has it, so the check reports it |
| `exec "make":⏎    as: job` | File | 1 | 1 |  |
| `@[when]: ready⏎@[env.PATH]: "/bin"⏎exec "make"` | File | 1 | 1 |  |

Bounded search of every derivation of `Prefix` with at most 10 tokens, read as `File` with the tokens `ID` `NL` `EOF` after it:

- master: 35888 inputs; valid 35888.
- candidate: 35888 inputs; valid 35888.
- The valid inputs of the two grammars are the same.

### generic-directive

One production for every directive, and its name, arguments, payload and owner checked after the parse. Question 5. Advice: defer.

```diff
--- before
+++ after
@@ -23,4 +23,3 @@
 Decl
-    = Directive* (Input | Secret)
-    | Build* (Params | Record | Resources | Template | TestDecl | Defaults | Handler)
+    = Directive* (Input | Secret | Params | Record | Resources | Template | TestDecl | Defaults | Handler)
     | Session
@@ -34,3 +33,3 @@
     = Directive* (Prefix* Invoke | GroupPrefix* Group)
-    | Build* MatchStep
+    | Directive* MatchStep
 
@@ -365,10 +364,9 @@
 UnitDirective
-    = "@" "unit" "." "build" BuildCondition NL
+    = "@" "unit" "." ID DirectiveTail
 
 Directive
-    = Build
-    | NoLint
-
-Build
-    = "@" "build" BuildCondition NL
+    = "@" DirectiveName DirectiveTail
+
+DirectiveTail
+    = ("(" Symbols ")")? LintSelector? ":" (BuildOr | BuildList) NL
 
@@ -377,13 +375,2 @@
    a file that declares the name build. *)
-
-BuildCondition
-    = Selector ":" BuildValues
-    | ":" BuildOr
-
-Selector
-    = "(" ID ")"
-
-BuildValues
-    = BuildString
-    | BuildList
 
@@ -418,5 +405,2 @@
    by its path: language.md, section 40.6. *)
-
-NoLint
-    = "@" "nolint" "(" Symbols ")" LintSelector? ":" (STR | RAW) NL
 
@@ -678,2 +662,8 @@
 
+DirectiveName
+    = ID - UnitWord
+
+UnitWord
+    = "unit"
+
 VarWord
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 175 | 486 | 130 | 31 | 4881 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1264, generator 145, negative 730.
- Sources of the cases and documents, read with both grammars: same 1624, other tree 105, accepted 7, still rejected 159.
  - other tree: conformance/syntax/build.yaml: raw string literals in a condition; conformance/syntax/build.yaml: a list of a selector on several lines; conformance/syntax/build.yaml: a list of a selector on one line loses its last comma
  - accepted: conformance/syntax/directives.yaml:a description is no directive (rejected); conformance/syntax/directives.yaml:a lint directive before a match step (rejected); conformance/syntax/directives.yaml:a lint directive before a record type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@deprecated: "Use install"⏎exec "make"` | File | 0 | 1 | An unknown name is an error after the parse |
| `@build(os, arch): ["linux", "arm64"]⏎exec "make"` | File | 0 | 1 | The arguments of a directive are checked after the parse |
| `@nolint(hardcoded-path): "Vendor path"⏎match os:⏎    "linux": deploy` | File | 0 | 1 | The owners of a directive are checked after the parse |
| `@build: package == "demo"⏎exec "make"` | File | 0 | 0 | The payload stays static |
| `@unit.build(os): "linux"⏎@build(os): "linux"⏎import "./a.rcl"` | File | 1 | 1 |  |

### defaults-args

An entry of `defaults` can be `args`, as a property of an invocation can. Question 5. Advice: adopt.

```diff
--- before
+++ after
@@ -464,3 +464,3 @@
 EntryKey
-    = ("policy" | ArgKey) ("." ID)*
+    = ("policy" | "args" | ArgKey) ("." ID)*
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 493 | 133 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1208, generator 145, negative 743.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `defaults for report:⏎    args:⏎        title: "Weekly"` | File | 0 | 1 |  |
| `defaults for report: args.title: "Weekly", policy.timeout: 30s` | File | 0 | 1 |  |
| `defaults for report:⏎    title: "Weekly"` | File | 0 | 0 | A structural property is still no entry |

Bounded search of every derivation of `Defaults` with at most 9 tokens, read as `File` with the tokens `EOF` after it:

- master: 10180 inputs; valid 10180.
- candidate: 15270 inputs; valid 15270.
- The valid inputs of the two grammars are not the same.

## Candidates by extension

Each cell says what a probe does to the grammar of its column: the grammar of master, the grammar before the revision, or master with one candidate. `local` means that no source and no input of the corpus changes its reading and that no input has two readings. `not applicable` means that the grammar before the revision does not have the construct.

| Probe | master | before | value-forms | static-string | word-lists | prefix-key | generic-directive | defaults-args |
|---|---|---|---|---|---|---|---|---|
| structural-workdir | 45 sources read in another way; 14 sources rejected; 1 rejected sources accepted | 36 sources read in another way; 12 sources rejected | 45 sources read in another way; 14 sources rejected; 1 rejected sources accepted | 45 sources read in another way; 14 sources rejected; 1 rejected sources accepted | 45 sources read in another way; 14 sources rejected; 1 rejected sources accepted | 45 sources read in another way; 14 sources rejected; 1 rejected sources accepted | 45 sources read in another way; 14 sources rejected; 1 rejected sources accepted | 45 sources read in another way; 14 sources rejected; 1 rejected sources accepted |
| header-modifier | two readings | two readings | two readings | two readings | two readings | two readings | two readings | two readings |
| generic-head | two readings | two readings | two readings | two readings | two readings | two readings | two readings | two readings |
| call-of-value | two readings | two readings | two readings | two readings | two readings | two readings | two readings | two readings |
| word-operator | local | local | local | local | local | local | local | local |
| case-guard | local | local | local | local | local | local | local | local |
| build-pair | 1 rejected sources accepted | not applicable | 1 rejected sources accepted | 1 rejected sources accepted | 1 rejected sources accepted | 1 rejected sources accepted | no change of the grammar | 1 rejected sources accepted |
| declaration-directive | local | not applicable | local | local | local | local | no change of the grammar | local |
| file-directive | local | not applicable | local | local | local | local | no change of the grammar | local |
| quoted-selector | local | not applicable | 22 sources read in another way | local | local | local | local | local |
| hook-word | two readings | two readings | two readings | two readings | two readings | two readings | two readings | two readings |
| hook-on-event | local | local | local | local | local | local | local | local |
| typed-literal | two readings | two readings | two readings | two readings | two readings | two readings | two readings | two readings |

## Probes

### structural-workdir

A new structural property `workdir`, with the spelling of an argument that `exec` has.

#### On master

```diff
--- before
+++ after
@@ -300,3 +300,3 @@
     = ( "when" | "title" | "output" | "concurrency" | "maxFailures"
-        | "sensitive" | ArgKey | PartKey
+        | "sensitive" | "workdir" | ArgKey | PartKey
       ) ":" Expr
@@ -316,3 +316,3 @@
 Limit
-    = ("concurrency" | "maxFailures") ":" Expr NL
+    = ("concurrency" | "maxFailures" | "workdir") ":" Expr NL
 
@@ -445,3 +445,3 @@
 GroupPrefix
-    = "@" "[" ("when" | "title" | "concurrency" | "maxFailures") "]" ":" Expr NL
+    = "@" "[" ("when" | "title" | "concurrency" | "maxFailures" | "workdir") "]" ":" Expr NL
     | "@" "[" "each" "]" ":" ID ("," ID)? "in" Expr NL
@@ -696,3 +696,3 @@
     | "sensitive" | "using" | "always" | "policy" | "notify" | "args"
-    | "output" | "outputs"
+    | "output" | "outputs" | "workdir"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 495 | 133 | 32 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1217, generator 145, negative 744.
- Sources of the cases and documents, read with both grammars: same 1670, other tree 45, rejected 14, accepted 1, still rejected 165.
  - rejected: conformance/syntax/directives.yaml: directives before every owner that takes them; conformance/syntax/format.yaml: words of import and defaults; conformance/syntax/format.yaml: words of import and defaults (formatted)
  - other tree: conformance/syntax/format.yaml: steps that are blocks; conformance/syntax/format.yaml: steps that are blocks (formatted); conformance/syntax/format.yaml: four spaces for each level
  - accepted: conformance/syntax/prefix-properties.yaml:an argument before a group (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    workdir: "/opt"` | File | 1 | 1 | One reading, but another one: the argument became the structural property |
| `exec "make", args.workdir: "/opt"` | File | 1 | 1 | The escape `args` still names the argument |
| `defaults for exec:⏎    workdir: "/opt"` | File | 1 | 0 | `defaults` has no escape: the default of the argument has no spelling left |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -274,3 +274,3 @@
     = ( "when" | "description" | "output" | "concurrency" | "maxFailures"
-        | ArgKey | PartKey
+        | "workdir" | ArgKey | PartKey
       ) ":" Expr
@@ -290,3 +290,3 @@
 Limit
-    = ("concurrency" | "maxFailures") ":" Expr NL
+    = ("concurrency" | "maxFailures" | "workdir") ":" Expr NL
 
@@ -565,3 +565,3 @@
     | "sensitive" | "using" | "always" | "policy" | "notify" | "args"
-    | "output" | "outputs"
+    | "output" | "outputs" | "workdir"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 385 | 83 | 9 | 4318 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 965.
- Corpus of the grammar after: valid 974, generator 126, negative 562.
- Sources of the cases and documents, read with both grammars: same 1193, other tree 36, rejected 12, still rejected 654.
  - other tree: conformance/syntax/format.yaml: steps that are blocks; conformance/syntax/format.yaml: steps that are blocks (formatted); conformance/syntax/format.yaml: four spaces for each level
  - rejected: conformance/syntax/format.yaml: words of import and defaults; conformance/syntax/format.yaml: words of import and defaults (formatted); conformance/syntax/format.yaml: defaults and the forms of S7 and S9 stay as written

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    workdir: "/opt"` | File | 1 | 1 |  |
| `defaults for exec:⏎    workdir: "/opt"` | File | 1 | 0 |  |

#### On master with value-forms

45 sources read in another way; 14 sources rejected; 1 rejected sources accepted. The difference is that of the probe on master.

#### On master with static-string

45 sources read in another way; 14 sources rejected; 1 rejected sources accepted. The difference is that of the probe on master.

#### On master with word-lists

45 sources read in another way; 14 sources rejected; 1 rejected sources accepted. The difference is that of the probe on master.

#### On master with prefix-key

45 sources read in another way; 14 sources rejected; 1 rejected sources accepted. The difference is that of the probe on master.

#### On master with generic-directive

45 sources read in another way; 14 sources rejected; 1 rejected sources accepted. The difference is that of the probe on master.

#### On master with defaults-args

45 sources read in another way; 14 sources rejected; 1 rejected sources accepted. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `defaults for exec: args.workdir: "/opt"` | File |  | 1 | With the candidate, the default of the argument keeps a spelling |

### header-modifier

A new modifier `unless` in the header of an invocation.

#### On master

```diff
--- before
+++ after
@@ -260,6 +260,6 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr | "unless" Expr)?
 
 HeaderGuard
-    = "when" Expr
+    = ("when" | "unless") Expr
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 495 | 134 | 42 | 5185 | 2 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1219, generator 145, negative 743.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy server unless ready` | File | 0 | 1 | After an argument the modifier is local |
| `deploy server, unless: ready` | File | 1 | 1 | The argument `unless` keeps its reading |
| `deploy unless (x)` | File | 1 | 2 | Directly after the head: the argument `unless(x)`, or the modifier. It needs the exception of BAREWHEN again, or a reserved word |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -240,6 +240,6 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr | "unless" Expr)?
 
 HeaderGuard
-    = "when" Expr
+    = ("when" | "unless") Expr
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 386 | 84 | 14 | 4325 | 2 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 965.
- Corpus of the grammar after: valid 976, generator 126, negative 562.
- Sources of the cases and documents, read with both grammars: same 1241, still rejected 654.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy server unless ready` | File | 0 | 1 |  |
| `deploy server: unless: ready` | File | 1 | 1 |  |
| `deploy unless (x)` | File | 1 | 2 |  |

#### On master with value-forms

Two readings. The difference is that of the probe on master.

#### On master with static-string

Two readings. The difference is that of the probe on master.

#### On master with word-lists

Two readings. The difference is that of the probe on master.

#### On master with prefix-key

Two readings. The difference is that of the probe on master.

#### On master with generic-directive

Two readings. The difference is that of the probe on master.

#### On master with defaults-args

Two readings. The difference is that of the probe on master.

### generic-head

Type arguments on the head of an invocation.

#### On master

```diff
--- before
+++ after
@@ -266,3 +266,3 @@
 Head
-    = ROOT ("." ID)*
+    = ROOT ("." ID)* TypeArgs?
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 134 | 33 | 4971 | 1 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1202, ambiguous 5.
  - ambiguous: `'x [ x ]\n'`
  - ambiguous: `'x [ x , x ]\n'`
  - ambiguous: `'x [ x , x , x ]\n'`
- Corpus of the grammar after: valid 1196, ambiguous 6, generator 145, negative 739.
  - fails: `'x [ x ]\n'`
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `decode [Config]` | File | 1 | 2 | A list as the argument, or type arguments: only a rule about the space, as rule 6, can decide |
| `decode[Config] text` | File | 0 | 1 |  |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -246,3 +246,3 @@
 Head
-    = ROOT ("." ID)*
+    = ROOT ("." ID)* TypeArgs?
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 383 | 84 | 10 | 4249 | 2 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 960, ambiguous 5.
  - ambiguous: `'x [ x ]\n'`
  - ambiguous: `'x [ x , x ]\n'`
  - ambiguous: `'x [ x , x , x ]\n'`
- Corpus of the grammar after: valid 902, ambiguous 61, generator 126, negative 553.
  - fails: `'x [ always ]\n'`
  - fails: `'x [ args ]\n'`
  - fails: `'x [ bytes ]\n'`
  - fails: `'x [ concurrency ]\n'`
  - fails: `'x [ data ]\n'`
- Sources of the cases and documents, read with both grammars: same 1241, still rejected 654.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `decode [Config]` | File | 1 | 2 | A list as the argument, or type arguments: only a rule about the space, as rule 6, can decide |
| `decode[Config] text` | File | 0 | 1 |  |

#### On master with value-forms

Two readings. The difference is that of the probe on master.

#### On master with static-string

Two readings. The difference is that of the probe on master.

#### On master with word-lists

Two readings. The difference is that of the probe on master.

#### On master with prefix-key

Two readings. The difference is that of the probe on master.

#### On master with generic-directive

Two readings. The difference is that of the probe on master.

#### On master with defaults-args

Two readings. The difference is that of the probe on master.

### call-of-value

A call of a value, such as an element of a list.

#### On master

```diff
--- before
+++ after
@@ -545,3 +545,3 @@
 Postfix
-    = Atom ("." ID | "[" Expr "]")*
+    = Atom ("." ID | "[" Expr "]" | CallArgs)*
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 493 | 133 | 32 | 5030 | 6 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1035, ambiguous 172.
  - ambiguous: `'x x ( )\n'`
  - ambiguous: `'x x [ x ] ( )\n'`
  - ambiguous: `'x x ( x )\n'`
- Corpus of the grammar after: valid 1035, ambiguous 172, generator 145, negative 743.
  - fails: `'$(x ( ))\n'`
  - fails: `'$(x ( build : x ))\n'`
  - fails: `'$(x ( bytes : x ))\n'`
  - fails: `'$(x ( collect : x ))\n'`
  - fails: `'$(x ( command : x ))\n'`
- Sources of the cases and documents, read with both grammars: same 1548, ambiguous 181, still rejected 166.
  - ambiguous: conformance/syntax/accepted.yaml: generic call and index; conformance/syntax/accepted.yaml: match as the name of a field and of a function; conformance/syntax/comprehensions.yaml: the item can be conditional and nested in a call

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `f[T](x)` | Expr | 1 | 2 | A generic call, or an index and a call |
| `handlers[0](x)` | Expr | 0 | 1 |  |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -417,3 +417,3 @@
 Postfix
-    = Atom ("." ID | "[" Expr "]")*
+    = Atom ("." ID | "[" Expr "]" | CallArgs)*
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 384 | 83 | 9 | 4307 | 5 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 805, ambiguous 160.
  - ambiguous: `'x x ( )\n'`
  - ambiguous: `'x x [ x ] ( )\n'`
  - ambiguous: `'x x ( x )\n'`
- Corpus of the grammar after: valid 805, ambiguous 160, generator 126, negative 562.
  - fails: `'$(x ( ))\n'`
  - fails: `'$(x ( each : x ))\n'`
  - fails: `'$(x ( else : x ))\n'`
  - fails: `'$(x ( embed : x ))\n'`
  - fails: `'$(x ( except : x ))\n'`
- Sources of the cases and documents, read with both grammars: same 1084, ambiguous 157, still rejected 654.
  - ambiguous: conformance/syntax/accepted.yaml: generic call and index; conformance/syntax/accepted.yaml: match as the name of a field and of a function; conformance/syntax/comprehensions.yaml: the item can be conditional and nested in a call

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `f[T](x)` | Expr | 1 | 2 | A generic call, or an index and a call |
| `handlers[0](x)` | Expr | 0 | 1 |  |

#### On master with value-forms

Two readings. The difference is that of the probe on master.

#### On master with static-string

Two readings. The difference is that of the probe on master.

#### On master with word-lists

Two readings. The difference is that of the probe on master.

#### On master with prefix-key

Two readings. The difference is that of the probe on master.

#### On master with generic-directive

Two readings. The difference is that of the probe on master.

#### On master with defaults-args

Two readings. The difference is that of the probe on master.

### word-operator

A new operator that is a word, `matches`, without a reserved word.

#### On master

```diff
--- before
+++ after
@@ -533,2 +533,3 @@
     | "not" "in"
+    | "matches"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 493 | 133 | 33 | 5045 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1218, generator 145, negative 743.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `name matches pattern` | Expr | 0 | 1 |  |
| `matches matches matches` | Expr | 0 | 1 | The word stays a name |
| `f(a, matches: b)` | Expr | 1 | 1 |  |
| `deploy host: a matches: b` | File | 1 | 1 | Two properties, as today. The token after `matches` decides |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -405,2 +405,3 @@
     | "not" "in"
+    | "matches"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 384 | 83 | 9 | 4318 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 965.
- Corpus of the grammar after: valid 975, generator 126, negative 562.
- Sources of the cases and documents, read with both grammars: same 1241, still rejected 654.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `name matches pattern` | Expr | 0 | 1 |  |
| `f(a, matches: b)` | Expr | 1 | 1 |  |

#### On master with value-forms

Local. The difference is that of the probe on master.

#### On master with static-string

Local. The difference is that of the probe on master.

#### On master with word-lists

Local. The difference is that of the probe on master.

#### On master with prefix-key

Local. The difference is that of the probe on master.

#### On master with generic-directive

Local. The difference is that of the probe on master.

#### On master with defaults-args

Local. The difference is that of the probe on master.

### case-guard

A guard after the patterns of a case.

#### On master

```diff
--- before
+++ after
@@ -191,3 +191,3 @@
 Arm
-    = Patterns ":" Value
+    = Patterns ("when" Expr)? ":" Value
 
@@ -474,3 +474,3 @@
 Case
-    = Patterns ":" (CaseBody | Header LineTail)
+    = Patterns ("when" Expr)? ":" (CaseBody | Header LineTail)
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 133 | 32 | 5168 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1209, generator 145, negative 747.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `match os:⏎    "linux" when ready: deploy when ready⏎    else:⏎        message "Other"` | File | 0 | 1 |  |
| `values:⏎    tool: match family⏎        "debian" when modern: "apt"⏎        else: "dnf"` | File | 0 | 1 |  |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -176,3 +176,3 @@
 Arm
-    = Patterns ":" Value
+    = Patterns ("when" Expr)? ":" Value
 
@@ -346,3 +346,3 @@
 Case
-    = Patterns ":" (CaseBody | Header LineTail)
+    = Patterns ("when" Expr)? ":" (CaseBody | Header LineTail)
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 383 | 83 | 9 | 4429 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 965.
- Corpus of the grammar after: valid 967, generator 126, negative 566.
- Sources of the cases and documents, read with both grammars: same 1241, still rejected 654.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `match os:⏎    "linux" when ready: deploy when ready⏎    else:⏎        message "Other"` | File | 0 | 1 |  |
| `values:⏎    tool: match family⏎        "debian" when modern: "apt"⏎        else: "dnf"` | File | 0 | 1 |  |

#### On master with value-forms

Local. The difference is that of the probe on master.

#### On master with static-string

Local. The difference is that of the probe on master.

#### On master with word-lists

Local. The difference is that of the probe on master.

#### On master with prefix-key

Local. The difference is that of the probe on master.

#### On master with generic-directive

Local. The difference is that of the probe on master.

#### On master with defaults-args

Local. The difference is that of the probe on master.

### build-pair

Two selectors of a build condition.

#### On master

```diff
--- before
+++ after
@@ -383,3 +383,3 @@
 Selector
-    = "(" ID ")"
+    = "(" ID ("," ID)* ")"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 492 | 133 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1208, generator 145, negative 745.
- Sources of the cases and documents, read with both grammars: same 1729, accepted 1, still rejected 165.
  - accepted: conformance/syntax/directives.yaml:two selectors (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@build(os, arch): ["linux", "arm64"]⏎exec "make"` | File | 0 | 1 |  |

#### On master with value-forms

1 rejected sources accepted. The difference is that of the probe on master.

#### On master with static-string

1 rejected sources accepted. The difference is that of the probe on master.

#### On master with word-lists

1 rejected sources accepted. The difference is that of the probe on master.

#### On master with prefix-key

1 rejected sources accepted. The difference is that of the probe on master.

#### On master with defaults-args

1 rejected sources accepted. The difference is that of the probe on master.

#### On master with generic-directive

```diff

```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 175 | 486 | 130 | 31 | 4881 | 0 |
| After | 175 | 486 | 130 | 31 | 4881 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1264.
- Corpus of the grammar after: valid 1264, generator 145, negative 730.
- Sources of the cases and documents, read with both grammars: same 1736, still rejected 159.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@build(os, arch): ["linux", "arm64"]⏎exec "make"` | File |  | 1 |  |

### declaration-directive

A new directive of a declaration, `@deprecated`.

#### On master

```diff
--- before
+++ after
@@ -370,2 +370,6 @@
     | NoLint
+    | Deprecated
+
+Deprecated
+    = "@" "deprecated" ":" (STR | RAW) NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 178 | 494 | 135 | 32 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1218, generator 145, negative 748.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@deprecated: "Use install"⏎param old: string` | File | 0 | 1 |  |

#### On master with value-forms

Local. The difference is that of the probe on master.

#### On master with static-string

Local. The difference is that of the probe on master.

#### On master with word-lists

Local. The difference is that of the probe on master.

#### On master with prefix-key

Local. The difference is that of the probe on master.

#### On master with defaults-args

Local. The difference is that of the probe on master.

#### On master with generic-directive

```diff

```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 175 | 486 | 130 | 31 | 4881 | 0 |
| After | 175 | 486 | 130 | 31 | 4881 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1264.
- Corpus of the grammar after: valid 1264, generator 145, negative 730.
- Sources of the cases and documents, read with both grammars: same 1736, still rejected 159.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@deprecated: "Use install"⏎param old: string` | File |  | 1 |  |

### file-directive

A new directive of the file, `@unit.requires`.

#### On master

```diff
--- before
+++ after
@@ -365,3 +365,3 @@
 UnitDirective
-    = "@" "unit" "." "build" BuildCondition NL
+    = "@" "unit" "." ("build" BuildCondition | "requires" ":" (STR | RAW)) NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 494 | 133 | 32 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1218, generator 145, negative 748.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@unit.requires: ">= 0.2"⏎exec "make"` | File | 0 | 1 |  |

#### On master with value-forms

Local. The difference is that of the probe on master.

#### On master with static-string

Local. The difference is that of the probe on master.

#### On master with word-lists

Local. The difference is that of the probe on master.

#### On master with prefix-key

Local. The difference is that of the probe on master.

#### On master with defaults-args

Local. The difference is that of the probe on master.

#### On master with generic-directive

```diff

```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 175 | 486 | 130 | 31 | 4881 | 0 |
| After | 175 | 486 | 130 | 31 | 4881 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1264.
- Corpus of the grammar after: valid 1264, generator 145, negative 730.
- Sources of the cases and documents, read with both grammars: same 1736, still rejected 159.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@unit.requires: ">= 0.2"⏎exec "make"` | File |  | 1 |  |

### quoted-selector

A richer static selector, with a part in quotes.

#### On master

```diff
--- before
+++ after
@@ -423,3 +423,3 @@
 LintSelector
-    = "[" ID ("." ID)* "]"
+    = "[" ID ("." (ID | STR | RAW))* "]"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 497 | 134 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1210, generator 145, negative 746.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@nolint(hardcoded-path)[env."a.b"]: "Vendor path"⏎exec "make"` | File | 0 | 1 |  |

#### On master with value-forms

22 sources read in another way. The difference:

```diff
--- before
+++ after
@@ -430,3 +430,3 @@
 LintSelector
-    = "[" QName "]"
+    = "[" ID ("." (ID | STR | RAW))* "]"
 
```

#### On master with static-string

Local. The difference is that of the probe on master.

#### On master with word-lists

Local. The difference is that of the probe on master.

#### On master with prefix-key

Local. The difference is that of the probe on master.

#### On master with defaults-args

Local. The difference is that of the probe on master.

#### On master with generic-directive

Local. The difference is that of the probe on master.

### hook-word

A new hook with one word, `rescue`, that is not reserved.

#### On master

```diff
--- before
+++ after
@@ -330,3 +330,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" "failure" | "always" | "rescue") ":" Suite
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 495 | 133 | 33 | 5044 | 1 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1217, generator 145, negative 745.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    rescue:⏎        cleanup:⏎            force: true` | File | 1 | 2 | The argument `rescue` with a block of fields, or the steps of the hook |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -299,3 +299,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" "failure" | "always" | "rescue") ":" Suite
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 384 | 83 | 10 | 4319 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 965.
- Corpus of the grammar after: valid 974, generator 126, negative 562.
- Sources of the cases and documents, read with both grammars: same 1241, still rejected 654.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    rescue:⏎        cleanup:⏎            force: true` | File | 1 | 2 | The argument `rescue` with a block of fields, or the steps of the hook |

#### On master with value-forms

Two readings. The difference is that of the probe on master.

#### On master with static-string

Two readings. The difference is that of the probe on master.

#### On master with word-lists

Two readings. The difference is that of the probe on master.

#### On master with prefix-key

Two readings. The difference is that of the probe on master.

#### On master with generic-directive

Two readings. The difference is that of the probe on master.

#### On master with defaults-args

Two readings. The difference is that of the probe on master.

### hook-on-event

A new hook with two words, `on success`.

#### On master

```diff
--- before
+++ after
@@ -330,3 +330,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" ("failure" | "success") | "always") ":" Suite
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 496 | 133 | 32 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1217, generator 145, negative 745.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    on success:⏎        message "Done"⏎    on: host` | File | 0 | 1 | The second word decides, so the argument `on` keeps its reading and no word is reserved |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -299,3 +299,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" ("failure" | "success") | "always") ":" Suite
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 385 | 83 | 9 | 4318 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 965.
- Corpus of the grammar after: valid 974, generator 126, negative 562.
- Sources of the cases and documents, read with both grammars: same 1241, still rejected 654.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    on success:⏎        message "Done"⏎    on: host` | File | 0 | 1 | The second word decides, so the argument `on` keeps its reading and no word is reserved |

#### On master with value-forms

Local. The difference is that of the probe on master.

#### On master with static-string

Local. The difference is that of the probe on master.

#### On master with word-lists

Local. The difference is that of the probe on master.

#### On master with prefix-key

Local. The difference is that of the probe on master.

#### On master with generic-directive

Local. The difference is that of the probe on master.

#### On master with defaults-args

Local. The difference is that of the probe on master.

### typed-literal

A typed record on one line, `Server {host: "db"}`.

#### On master

```diff
--- before
+++ after
@@ -554,2 +554,3 @@
     | RecordLiteral
+    | Type RecordLiteral
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 177 | 492 | 133 | 32 | 4969 | 0 |
| After | 177 | 493 | 137 | 34 | 5059 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1207.
- Corpus of the grammar after: valid 1210, generator 145, negative 745.
- Sources of the cases and documents, read with both grammars: same 1729, still rejected 166.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `Server {host: "db"}` | Expr | 0 | 1 |  |
| `list[Server] {host: "db"}` | Expr | 0 | 1 |  |
| `deploy Server {host: "db"}, release: tag` | File | 0 | 1 |  |
| `deploy when {host: "db"}` | File | 1 | 2 | The guard with a record, or the argument `when {...}`. BAREWHEN would have to look for a brace too |

#### On the grammar before the revision

```diff
--- before
+++ after
@@ -426,2 +426,3 @@
     | RecordLiteral
+    | Type RecordLiteral
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 151 | 383 | 83 | 9 | 4248 | 0 |
| After | 151 | 384 | 87 | 10 | 4338 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 965.
- Corpus of the grammar after: valid 969, generator 126, ambiguous 1, negative 563.
  - fails: `'x when { }\n'`
- Sources of the cases and documents, read with both grammars: same 1241, still rejected 654.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `Server {host: "db"}` | Expr | 0 | 1 |  |
| `deploy when {host: "db"}` | File | 1 | 2 |  |
| `deploy Server {host: "db"}: release: tag` | File | 0 | 1 |  |

#### On master with value-forms

Two readings. The difference is that of the probe on master.

#### On master with static-string

Two readings. The difference is that of the probe on master.

#### On master with word-lists

Two readings. The difference is that of the probe on master.

#### On master with prefix-key

Two readings. The difference is that of the probe on master.

#### On master with generic-directive

Two readings. The difference is that of the probe on master.

#### On master with defaults-args

Two readings. The difference is that of the probe on master.

## Words of the contextual classes

Each row drops one word from a class, as `grammar_mutation.py` does, and runs its checks.

| Mutant | Outcome | First finding |
|---|---|---|
| `ShellCharacter/0:drop-word` | detected | grammar root CommandLine: 'a\|b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/1:drop-word` | detected | grammar root CommandLine: 'a&b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/2:drop-word` | detected | grammar root CommandLine: 'a;b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/3:drop-word` | detected | grammar root CommandLine: 'a<b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/4:drop-word` | detected | grammar root CommandLine: 'a>b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/5:drop-word` | detected | grammar root CommandLine: 'a(b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/6:drop-word` | detected | grammar root CommandLine: 'a)b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/7:drop-word` | detected | grammar root CommandLine: '$$' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/8:drop-word` | detected | grammar root CommandLine: 'a`b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `ShellCharacter/9:drop-word` | detected | grammar root CommandLine: 'a\\b' has 1 readings, expected 0: ['empty Word(Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline))) Piece(Plain(TextCharacter(NonNewline)))) empty empty'] |
| `VarWord/0:drop-word` | detected | File 'x true\n': two readings, not {'result': 'accept', 'shape': []} |
| `VarWord/1:drop-word` | detected | File 'x false\n': two readings, not {'result': 'accept', 'shape': []} |
| `VarWord/2:drop-word` | detected | File 'x null\n': two readings, not {'result': 'accept', 'shape': []} |
| `VarWord/3:drop-word` | detected | File 'session x : as\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/4:drop-word` | detected | File 'session x : not\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/5:drop-word` | detected | File 'session x : and\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/6:drop-word` | detected | File 'session x : or\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/7:drop-word` | detected | File 'session x : if\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/8:drop-word` | detected | File 'session x : else\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/9:drop-word` | detected | File 'session x : is\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/10:drop-word` | detected | File 'session x : has\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/11:drop-word` | detected | File 'session x : in\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `VarWord/12:drop-word` | detected | File 'x missing\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:10'}} |
| `VarWord/13:drop-word` | detected | File 'x present\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:10'}} |
| `VarWord/14:drop-word` | detected | File 'session x : match\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:13'}} |
| `RootWord/0:drop-word` | detected | File 'import "s"\n': two readings, not {'result': 'accept', 'shape': []} |
| `RootWord/1:drop-word` | detected | File 'primary param x : x\n': two readings, not {'result': 'accept', 'shape': [[8, 18], [16, 18]]} |
| `RootWord/2:drop-word` | detected | File 'param x : x\n': two readings, not {'result': 'accept', 'shape': [[8, 10]]} |
| `RootWord/3:drop-word` | detected | File 'params :\n    x : x\n': two readings, not {'result': 'accept', 'shape': [[13, 17], [15, 17]]} |
| `RootWord/4:drop-word` | detected | File 'secret x : x\n': two readings, not {'result': 'accept', 'shape': []} |
| `RootWord/5:drop-word` | detected | File 'session x : x\n': two readings, not {'result': 'accept', 'shape': []} |
| `RootWord/6:drop-word` | detected | File 'type x :\n    x : x\n': two readings, not {'result': 'accept', 'shape': [[13, 17]]} |
| `RootWord/7:drop-word` | detected | File 'values :\n    x : \|\n        text\n': two readings, not {'result': 'accept', 'shape': [[13, 17]]} |
| `RootWord/8:drop-word` | detected | File 'resources\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:10'}} |
| `RootWord/9:drop-word` | detected | File 'sessions :\n    x : x\n': two readings, not {'result': 'accept', 'shape': [[15, 19]]} |
| `RootWord/10:drop-word` | detected | File 'defaults :\n    policy : x : x\n': two readings, not {'result': 'accept', 'shape': [[15, 28], [24, 28]]} |
| `RootWord/11:drop-word` | detected | File 'handler x :\n    values : x : x\n': two readings, not {'result': 'accept', 'shape': [[16, 29], [25, 29]]} |
| `RootWord/12:drop-word` | detected | File 'template x :\n    text : \|\n        text\n': two readings, not {'result': 'accept', 'shape': [[17, 24]]} |
| `RootWord/13:drop-word` | detected | File 'test "s" :\n    template : x\n': two readings, not {'result': 'accept', 'shape': []} |
| `RootWord/14:drop-word` | detected | File 'group :\n    when : x\n': two readings, not {'result': 'accept', 'shape': [[12, 19]]} |
| `RootWord/15:drop-word` | detected | File 'embed\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:1'}} |
| `RootWord/16:drop-word` | surviving |  |
| `RootWord/17:drop-word` | detected | File 'output\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:7'}} |
| `RootWord/18:drop-word` | detected | File 'outputs :\n    x : \|\n        text\n': two readings, not {'result': 'accept', 'shape': [[14, 18]]} |
| `RootWord/19:drop-word` | detected | File 'include\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:1'}} |
| `RootWord/20:drop-word` | detected | File 'slot\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:1'}} |
| `RootWord/21:drop-word` | detected | File 'fill\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:1'}} |
| `RootWord/22:drop-word` | detected | File 'trait\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:1'}} |
| `RootWord/23:drop-word` | detected | File 'use\n': {'result': 'accept', 'shape': []}, not {'result': 'reject', 'error': {'code': 'RCL1101', 'at': '1:1'}} |
| `TypeWord/0:drop-word` | detected | File 'output : collect\n    item : \|\n        text\n': two readings, not {'result': 'accept', 'shape': [[9, 28], [21, 28]]} |
| `TypeWord/1:drop-word` | surviving |  |
| `TypeWord/2:drop-word` | surviving |  |
| `TypeWord/3:drop-word` | surviving |  |
| `PropertyWord/0:drop-word` | detected | File 'x each : x in x\n': two readings, not {'result': 'accept', 'shape': [[2, 14]]} |
| `PropertyWord/1:drop-word` | detected | File 'x concurrency : x\n': two readings, not {'result': 'accept', 'shape': [[2, 16]]} |
| `PropertyWord/2:drop-word` | detected | File 'x maxFailures : x\n': two readings, not {'result': 'accept', 'shape': [[2, 16]]} |
| `PropertyWord/3:drop-word` | detected | File 'x when : x\n': two readings, not {'result': 'accept', 'shape': [[2, 9]]} |
| `PropertyWord/4:drop-word` | detected | File 'x title : x\n': two readings, not {'result': 'accept', 'shape': [[2, 10]]} |
| `PropertyWord/5:drop-word` | detected | File 'x sensitive : x\n': two readings, not {'result': 'accept', 'shape': [[2, 14]]} |
| `PropertyWord/6:drop-word` | detected | File 'x using . x : x\n': two readings, not {'result': 'accept', 'shape': [[2, 10], [2, 14]]} |
| `PropertyWord/7:drop-word` | detected | File '@[ always ] :\n    x\nx\n': two readings, not {'result': 'accept', 'shape': [[0, 18]]} |
| `PropertyWord/8:drop-word` | detected | File 'x policy . x : x\n': two readings, not {'result': 'accept', 'shape': [[2, 11], [2, 15]]} |
| `PropertyWord/9:drop-word` | detected | File 'x notify : x\n': two readings, not {'result': 'accept', 'shape': [[2, 11]]} |
| `PropertyWord/10:drop-word` | detected | File 'x args . x : x\n': two readings, not {'result': 'accept', 'shape': [[2, 9], [2, 13]]} |
| `PropertyWord/11:drop-word` | detected | File 'x output : x\n': two readings, not {'result': 'accept', 'shape': [[2, 11]]} |
| `PropertyWord/12:drop-word` | detected | File 'x outputs . x : x\n': two readings, not {'result': 'accept', 'shape': [[2, 12], [2, 16]]} |

## The facts in a compiler

`runcil 0.0.0 language 1 specification 8e0080b452b5a6f5c2e4d33a661e54608fdc877b`, `fmt -` twice. The reference counts the readings of the grammar. A compiler also applies the rules after the grammar.

| Fact | Readings of the reference | Compiler accepts | Second pass equal | First diagnostic |
|---|---|---|---|---|
| line-properties-without-commas | 1 | yes | yes |  |
| line-properties-with-commas | 1 | yes | yes |  |
| line-colon-after-head | 0 | no |  | <stdin>:1:12: error RCL1101: a colon after the head opens a block and ends the line; write the properties on the line of the head without it |
| line-two-commas | 0 | no |  | <stdin>:1:21: error RCL1101: the name of a property is expected here, not "," |
| line-each-names-need-comma | 0 | no |  | <stdin>:1:16: error RCL1101: "in" after the names is expected here, not "item" |
| line-fields-need-comma | 0 | no |  | <stdin>:1:14: error RCL1101: "," or the end of the line is expected here, not "b" |
| typed-element | 1 | yes | yes |  |
| field-named-as-type | 1 | yes | yes |  |
| typed-construction-without-colon | 1 | yes | yes |  |
| typed-construction-with-colon | 0 | no |  | <stdin>:2:17: error RCL1101: a value is expected here, not the end of the line |
| collect-without-colon | 1 | yes | yes |  |
| value-match-without-colon | 1 | yes | yes |  |
| value-match-with-colon | 0 | no |  | <stdin>:2:23: error RCL1101: a line break before the first match arm is expected here, not ":" |
| step-match-with-colon | 1 | yes | yes |  |
| step-match-without-colon | 0 | no |  | <stdin>:1:13: error RCL1101: a colon after the match subject is expected here, not the end of the line |
| case-line-is-an-invocation | 1 | yes | yes |  |
| case-line-takes-no-block | 0 | no |  | <stdin>:2:20: error RCL1101: ",", a property or the end of the line is expected here, not ":" |
| directive-then-prefix | 1 | yes | yes |  |
| prefix-then-directive | 0 | no |  | <stdin>:2:2: error RCL1101: a prefix property or its owner is expected here, not "build" |
| prefix-before-match | 0 | no |  | <stdin>:2:1: error RCL1101: a construct that takes the prefixes before it is expected here, not "match" |
| prefix-as | 0 | no |  | <stdin>:1:3: error RCL1101: the key of a property is expected here, not "as" |
| block-as-is-an-argument | 1 | yes | yes |  |
| prefix-key-in-quotes | 0 | no |  | <stdin>:1:7: error RCL1101: a key after the dot is expected here, not a string |
| group-title-in-head | 1 | yes | yes |  |
| title-property | 1 | yes | yes |  |
| args-on-line | 1 | yes | yes |  |
| args-in-block | 1 | yes | yes |  |
| args-before-owner | 1 | yes | yes |  |
| args-in-defaults-block | 0 | no |  | <stdin>:2:5: error RCL1101: an argument name or policy is expected here, not "args" |
| args-in-defaults-line | 0 | no |  | <stdin>:1:22: error RCL1101: an argument name or policy is expected here, not "args" |
| value-named-as-property | 1 | yes | yes |  |
| computed-key | 1 | yes | yes |  |
| key-in-parentheses | 0 | no |  | <stdin>:3:9: error RCL1101: a key is expected here, not "(" |
| quoted-key-with-punctuation | 1 | yes | yes |  |
| quoted-key-after-dash | 1 | yes | yes |  |
| nested-string-key-after-dash | 1 | yes | yes |  |
| qualified-head | 1 | yes | yes |  |
| build-expression | 1 | yes | yes |  |
| build-reads-no-name | 0 | no |  | <stdin>:1:9: error RCL1101: a condition of the build target: build.os, build.arch, a string literal, true, false or "(" is expected here, not "package" |
| build-two-selectors | 0 | no |  | <stdin>:1:10: error RCL1101: ")" is expected here, not "," |
| unit-build-first | 1 | yes | yes |  |
| unit-build-after-import | 0 | no |  | <stdin>:2:2: error RCL1101: the name of a directive is expected here, not "unit" |
| unknown-directive | 0 | no |  | <stdin>:1:2: error RCL1101: the name of a directive is expected here, not "deprecated" |
| nolint-selector | 1 | yes | yes |  |
| nolint-before-match | 0 | no |  | <stdin>:2:1: error RCL1101: a construct that takes the prefixes before it is expected here, not "match" |
| bare-guard | 1 | yes | yes |  |
| when-call-is-the-argument | 1 | yes | yes |  |
| when-index-is-the-argument | 1 | yes | yes |  |
| when-minus-is-the-argument | 1 | yes | yes |  |
| when-name-then-guard | 1 | yes | yes |  |
| argument-named-in | 1 | yes | yes |  |
| argument-named-as | 1 | yes | yes |  |
| hook-two-words | 1 | yes | yes |  |
| pipeline-continues | 1 | yes | yes |  |
| block-literal-is-opaque | 1 | yes | yes |  |
| dash-alone | 1 | yes | yes |  |

