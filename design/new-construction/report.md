# Typed construction with new: measurements

`tools/grammar_study.py --study design/new-construction --measure --write` writes this file from [study.yaml](study.yaml) and [results.json](results.json). [The study](../new-construction.md) explains it. `⏎` stands for a line break in a source.

## Candidates

### new-reserved

A construction starts with the word `new`, which is no name: `new T`, `new T {...}`, and `new T:` with the fields on the line or in a block. A type without `new` builds nothing, and `collect` is no longer kept out of the types. Advice: adopt.

```diff
--- before
+++ after
@@ -145,3 +145,6 @@
     = NL IN Field+ OUT
-    | LineField ("," LineField)* NL
+    | LineFields
+
+LineFields
+    = LineField ("," LineField)* NL
 
@@ -170,3 +173,3 @@
 Construct
-    = Type NL IN (Forward | Field)+ OUT
+    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
 
@@ -554,2 +557,6 @@
     = Atom ("." ID | "[" Expr "]")*
+    | New
+
+New
+    = "new" Type RecordLiteral?
 
@@ -678,3 +685,3 @@
 TID
-    = ID - (VarWord | TypeWord)
+    = ID - VarWord
 
@@ -686,3 +693,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match"
+    | "match" | "new"
 
@@ -694,5 +701,2 @@
     | "use"
-
-TypeWord
-    = "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 179 | 497 | 133 | 32 | 5041 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1113, rejected 23.
  - rejected: `'output : x\n    x\n'`
  - rejected: `'output : x\n    x\n    x\n'`
  - rejected: `'output : x\n    forward x\n'`
- Corpus of the grammar after: valid 1145, generator 145, negative 741.
- Sources of the cases and documents, read with both grammars: same 1729, rejected 27, still rejected 167.
  - rejected: conformance/syntax/indentation-value-blocks.yaml: typed construction continues after its type; conformance/syntax/indentation-value-blocks.yaml: typed list element keeps its missing colon; conformance/syntax/short-forms.yaml: dotted key in a block of a map is printed as it is written

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `values:⏎    web: new Server` | File | 0 | 1 |  |
| `values:⏎    web: new Server: host: "localhost", port: 8080` | File | 0 | 1 |  |
| `values:⏎    web: new Server:⏎        host: "localhost"⏎        port: 8080` | File | 0 | 1 |  |
| `deploy "x", server: new Server {host: "a", port: 80}, force: true` | File | 0 | 1 |  |
| `deploy "x", server: new Server: host: "a", force: true` | File | 0 | 0 | A line of fields after `new` ends its line, so it has no place inside a line |
| `values:⏎    web: Server⏎        host: "web01"` | File | 1 | 0 | The form of today |
| `output:⏎    - Server⏎        host: "db"` | File | 1 | 0 | The typed element of today |
| `output:⏎    - new Server:⏎        host: "db"` | File | 0 | 1 | Rule 12 of the scanner reads no field: no colon follows the first word |
| `output:⏎    - Server:⏎        host: "db"` | File | 1 | 1 | The field `Server`, as today |
| `new Server.host` | Expr | 0 | 1 | A dot after the type belongs to the type |
| `new Server {host: "a"}.host` | Expr | 0 | 0 | A construction takes no access: write parentheses |
| `deploy when new Server {host: "a"} == server` | File | 0 | 1 | The guard of `BAREWHEN` |
| `new.changed` | Expr | 1 | 0 | The word is no name |
| `rename old: "a", new: "b"` | File | 1 | 1 | The word stays a key, as `in` and `as` do |
| `deploy new when - 1` | File | 1 | 1 | Another reading than today: a construction of the type `when`, not the value `new` with a guard |
| `deploy new Server: host` | File | 1 | 0 | Today the value `new` and the property `Server`. After, `RCL1101` at the colon |
| `values:⏎    hosts: collect⏎        each: server in servers⏎        item: server.host` | File | 1 | 1 | `collect` needs no exclusion from the types: its block has no `new` |
| `x is collect` | Expr | 0 | 1 | `collect` can name a type |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 13701 inputs; generator 38, valid 13663.
- candidate: 14255 inputs; generator 39, valid 14216.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Postfix` with at most 6 tokens, read as `Expr`:

- master: 21994 inputs; valid 21994.
- candidate: 22591 inputs; valid 22591.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Construct` with at most 10 tokens, read as `File` with the tokens `"output"` `":"` before it and the tokens `EOF` after it:

- master: 3563 inputs; valid 3563.
- candidate: 19305 inputs; valid 19305.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Elements` with at most 9 tokens, read as `File` with the tokens `"output"` `":"` before it and the tokens `EOF` after it:

- master: 5228 inputs; generator 78, valid 5150.
- candidate: 5492 inputs; generator 81, valid 5411.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Output` with at most 8 tokens, read as `File` with the tokens `EOF` after it:

- master: 125641 inputs; valid 125641.
- candidate: 127081 inputs; valid 127081.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Invoke` with at most 7 tokens, read as `File` with the tokens `EOF` after it:

- master: 154382 inputs; generator 1259, valid 153123.
- candidate: 156312 inputs; generator 1264, valid 155048.
- The valid inputs of the two grammars are not the same.

### new-contextual

The same forms, and `new` stays a name: the grammar reads it as a construction where a type can follow it. Advice: reject.

```diff
--- before
+++ after
@@ -145,3 +145,6 @@
     = NL IN Field+ OUT
-    | LineField ("," LineField)* NL
+    | LineFields
+
+LineFields
+    = LineField ("," LineField)* NL
 
@@ -170,3 +173,3 @@
 Construct
-    = Type NL IN (Forward | Field)+ OUT
+    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
 
@@ -554,2 +557,6 @@
     = Atom ("." ID | "[" Expr "]")*
+    | New
+
+New
+    = "new" Type RecordLiteral?
 
@@ -678,3 +685,3 @@
 TID
-    = ID - (VarWord | TypeWord)
+    = ID - VarWord
 
@@ -694,5 +701,2 @@
     | "use"
-
-TypeWord
-    = "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 179 | 497 | 135 | 34 | 5419 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1113, rejected 23.
  - rejected: `'output : x\n    x\n'`
  - rejected: `'output : x\n    x\n    x\n'`
  - rejected: `'output : x\n    forward x\n'`
- Corpus of the grammar after: valid 1152, generator 145, negative 734.
- Sources of the cases and documents, read with both grammars: same 1729, rejected 27, still rejected 167.
  - rejected: conformance/syntax/indentation-value-blocks.yaml: typed construction continues after its type; conformance/syntax/indentation-value-blocks.yaml: typed list element keeps its missing colon; conformance/syntax/short-forms.yaml: dotted key in a block of a map is printed as it is written

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy new when - 1` | File | 1 | 2 | The value `new` with the guard `- 1`, or a construction of the type `when` minus one |
| `deploy new when {a: 1}` | File | 1 | 2 | The guard with a record, or a typed record |
| `deploy new when [T]` | File | 1 | 2 | The guard with a list, or type arguments |
| `[a for x in new when - 1]` | Expr | 1 | 2 | The filter of a comprehension, or a subtraction |
| `new.changed` | Expr | 1 | 1 | The name keeps its reading |
| `file "/etc/app.conf" as new:⏎    content: "x"` | File | 1 | 1 |  |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 13701 inputs; generator 38, valid 13663.
- candidate: 14255 inputs; generator 39, valid 14216.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Postfix` with at most 6 tokens, read as `Expr`:

- master: 21994 inputs; valid 21994.
- candidate: 22591 inputs; valid 22591.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Invoke` with at most 7 tokens, read as `File` with the tokens `EOF` after it:

- master: 154382 inputs; generator 1259, valid 153123.
- candidate: 156312 inputs; generator 1264, valid 155048.
- The valid inputs of the two grammars are not the same.

### new-contextual-when

As `new-contextual`, and `when` is no name of a type, so that the word after `new` decides. Advice: reject.

```diff
--- before
+++ after
@@ -145,3 +145,6 @@
     = NL IN Field+ OUT
-    | LineField ("," LineField)* NL
+    | LineFields
+
+LineFields
+    = LineField ("," LineField)* NL
 
@@ -170,3 +173,3 @@
 Construct
-    = Type NL IN (Forward | Field)+ OUT
+    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
 
@@ -554,2 +557,6 @@
     = Atom ("." ID | "[" Expr "]")*
+    | New
+
+New
+    = "new" Type RecordLiteral?
 
@@ -696,3 +703,3 @@
 TypeWord
-    = "collect"
+    = "when"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 180 | 497 | 135 | 34 | 5405 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1111, rejected 25.
  - rejected: `'output : x\n    x\n'`
  - rejected: `'output : x\n    x\n    x\n'`
  - rejected: `'output : x\n    forward x\n'`
- Corpus of the grammar after: valid 1150, generator 145, negative 736.
- Sources of the cases and documents, read with both grammars: same 1729, rejected 27, still rejected 167.
  - rejected: conformance/syntax/indentation-value-blocks.yaml: typed construction continues after its type; conformance/syntax/indentation-value-blocks.yaml: typed list element keeps its missing colon; conformance/syntax/short-forms.yaml: dotted key in a block of a map is printed as it is written

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy new when - 1` | File | 1 | 1 | The value `new` with a guard, as today |
| `deploy new when {a: 1}` | File | 1 | 1 |  |
| `[a for x in new when - 1]` | Expr | 1 | 1 |  |
| `deploy new Server: host` | File | 1 | 1 | The line form written in a head is no construction and no error of the syntax: it stays the value `new` and the property `Server` |
| `deploy new a.b.c: 1` | File | 1 | 1 | The value `new` and a dotted key |
| `deploy new a.b.c {d: 1}` | File | 0 | 1 | A construction. The token after the whole type decides between the two |
| `values:⏎    web: new Server: host: 1` | File | 0 | 1 | After a key, the three tokens `new Server:` of the head above start a construction |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 13701 inputs; generator 38, valid 13663.
- candidate: 14255 inputs; generator 39, valid 14216.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Postfix` with at most 6 tokens, read as `Expr`:

- master: 21994 inputs; valid 21994.
- candidate: 22591 inputs; valid 22591.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Invoke` with at most 7 tokens, read as `File` with the tokens `EOF` after it:

- master: 154382 inputs; generator 1259, valid 153123.
- candidate: 156312 inputs; generator 1264, valid 155048.
- The valid inputs of the two grammars are not the same.

### new-atom

As `new-reserved`, with the construction as an atom, so that a field read and an index can follow it. Advice: reject.

```diff
--- before
+++ after
@@ -145,3 +145,6 @@
     = NL IN Field+ OUT
-    | LineField ("," LineField)* NL
+    | LineFields
+
+LineFields
+    = LineField ("," LineField)* NL
 
@@ -170,3 +173,3 @@
 Construct
-    = Type NL IN (Forward | Field)+ OUT
+    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
 
@@ -562,2 +565,3 @@
     | RecordLiteral
+    | "new" Type RecordLiteral?
 
@@ -678,3 +682,3 @@
 TID
-    = ID - (VarWord | TypeWord)
+    = ID - VarWord
 
@@ -686,3 +690,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match"
+    | "match" | "new"
 
@@ -694,5 +698,2 @@
     | "use"
-
-TypeWord
-    = "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 496 | 135 | 36 | 5131 | 4 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1113, rejected 23.
  - rejected: `'output : x\n    x\n'`
  - rejected: `'output : x\n    x\n    x\n'`
  - rejected: `'output : x\n    forward x\n'`
- Corpus of the grammar after: valid 1139, ambiguous 6, generator 145, negative 730.
  - fails: `'$(new x . x)\n'`
  - fails: `'$(new x [ x ])\n'`
  - fails: `'x new x . x\n'`
  - fails: `'x new x [ x ]\n'`
- Sources of the cases and documents, read with both grammars: same 1729, rejected 27, still rejected 167.
  - rejected: conformance/syntax/indentation-value-blocks.yaml: typed construction continues after its type; conformance/syntax/indentation-value-blocks.yaml: typed list element keeps its missing colon; conformance/syntax/short-forms.yaml: dotted key in a block of a map is printed as it is written

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `new Server.host` | Expr | 0 | 2 | The type `Server.host`, or the field `host` of a new `Server` |
| `new Box[T]` | Expr | 0 | 2 | Type arguments, or an index |
| `new Server {host: "a"}.host` | Expr | 0 | 1 | Braces end the type, so this form alone has one reading |

Bounded search of every derivation of `Postfix` with at most 6 tokens, read as `Expr`:

- master: 21994 inputs; valid 21994.
- candidate: 22633 inputs; ambiguous 11, valid 22622.
  - fails: `'$(new x . x)\n'`
  - fails: `'$(new x [ x ])\n'`
  - fails: `'$(( new x . x ))\n'`
  - fails: `'$([ new x . x ])\n'`
  - fails: `'$(new x . x . x)\n'`
- The valid inputs of the two grammars are not the same.

### new-line-anywhere

As `new-reserved`, with the line of fields after `new` as a part of an expression, so that it can stand inside a line. Advice: reject.

```diff
--- before
+++ after
@@ -170,3 +170,3 @@
 Construct
-    = Type NL IN (Forward | Field)+ OUT
+    = "new" Type ":" NL IN (Forward | Field)+ OUT
 
@@ -554,2 +554,6 @@
     = Atom ("." ID | "[" Expr "]")*
+    | New
+
+New
+    = "new" Type (RecordLiteral | ":" LineField ("," LineField)*)?
 
@@ -678,3 +682,3 @@
 TID
-    = ID - (VarWord | TypeWord)
+    = ID - VarWord
 
@@ -686,3 +690,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match"
+    | "match" | "new"
 
@@ -694,5 +698,2 @@
     | "use"
-
-TypeWord
-    = "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 496 | 139 | 68 | 8923 | 44 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1113, rejected 23.
  - rejected: `'output : x\n    x\n'`
  - rejected: `'output : x\n    x\n    x\n'`
  - rejected: `'output : x\n    forward x\n'`
- Corpus of the grammar after: valid 1152, ambiguous 1, generator 144, negative 752.
  - fails: `'x new x : x : x , x : x\n'`
- Sources of the cases and documents, read with both grammars: same 1729, rejected 27, still rejected 167.
  - rejected: conformance/syntax/indentation-value-blocks.yaml: typed construction continues after its type; conformance/syntax/indentation-value-blocks.yaml: typed list element keeps its missing colon; conformance/syntax/short-forms.yaml: dotted key in a block of a map is printed as it is written

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy "x", server: new Server: host: "a", force: true` | File | 0 | 2 | `force` is a field of the server, or a property of the invocation |
| `exec "make":⏎    env: A: new T: x: 1, y: 2` | File | 0 | 2 | `y` is a field of `T`, or a key of `env` |
| `values:⏎    web: new Server: host: "a", port: 1` | File | 0 | 1 |  |

## Candidates by extension

Each cell says what a probe does to the grammar of its column: the grammar of master, or master with one candidate. `local` means that no source and no input of the corpus changes its reading and that no input has two readings. `not applicable` means that the probe was not measured with that candidate.

| Probe | master | new-reserved | new-contextual-when |
|---|---|---|---|
| structural-workdir | 45 sources read in another way; 16 sources rejected; 1 rejected sources accepted | 45 sources read in another way; 16 sources rejected; 1 rejected sources accepted | not applicable |
| header-modifier | two readings | two readings | two readings |
| generic-head | two readings | two readings | not applicable |
| call-of-value | two readings | two readings | not applicable |
| word-operator | local | local | two readings |
| case-guard | local | local | not applicable |
| build-pair | 1 rejected sources accepted | 1 rejected sources accepted | not applicable |
| declaration-directive | local | local | not applicable |
| file-directive | local | local | not applicable |
| quoted-selector | 22 sources read in another way | 22 sources read in another way | not applicable |
| hook-word | two readings | two readings | not applicable |
| hook-on-event | local | local | not applicable |
| typed-literal | two readings | two readings | not applicable |

## Probes

### structural-workdir

A new structural property `workdir`, with the spelling of an argument that `exec` has.

#### On master

```diff
--- before
+++ after
@@ -304,3 +304,3 @@
     = ( "when" | "title" | "output" | "concurrency" | "maxFailures"
-        | "sensitive" | ArgKey | PartKey
+        | "sensitive" | "workdir" | ArgKey | PartKey
       ) ":" Expr
@@ -320,3 +320,3 @@
 Limit
-    = ("concurrency" | "maxFailures") ":" Expr NL
+    = ("concurrency" | "maxFailures" | "workdir") ":" Expr NL
 
@@ -449,3 +449,3 @@
 GroupPrefix
-    = "@" "[" ("when" | "title" | "concurrency" | "maxFailures") "]" ":" Expr NL
+    = "@" "[" ("when" | "title" | "concurrency" | "maxFailures" | "workdir") "]" ":" Expr NL
     | "@" "[" "each" "]" ":" Iteration NL
@@ -701,3 +701,3 @@
     | "sensitive" | "using" | "always" | "policy" | "notify" | "args"
-    | "output" | "outputs"
+    | "output" | "outputs" | "workdir"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 493 | 133 | 32 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1146, generator 144, negative 720.
- Sources of the cases and documents, read with both grammars: same 1695, other tree 45, rejected 16, accepted 1, still rejected 166.
  - rejected: conformance/syntax/directives.yaml: directives before every owner that takes them; conformance/syntax/format.yaml: words of import and defaults; conformance/syntax/format.yaml: words of import and defaults (formatted)
  - other tree: conformance/syntax/format.yaml: steps that are blocks; conformance/syntax/format.yaml: steps that are blocks (formatted); conformance/syntax/format.yaml: four spaces for each level
  - accepted: conformance/syntax/prefix-properties.yaml:an argument before a group (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    workdir: "/opt"` | File | 1 | 1 | One reading, but another one: the argument became the structural property |
| `exec "make", args.workdir: "/opt"` | File | 1 | 1 | The escape `args` still names the argument |
| `defaults for exec:⏎    workdir: "/opt"` | File | 1 | 0 | `defaults` has no escape: the default of the argument has no spelling left |

#### On master with new-reserved

45 sources read in another way; 16 sources rejected; 1 rejected sources accepted. The difference is that of the probe on master.

### header-modifier

A new modifier `unless` in the header of an invocation.

#### On master

```diff
--- before
+++ after
@@ -264,6 +264,6 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr | "unless" Expr)?
 
 HeaderGuard
-    = "when" Expr
+    = ("when" | "unless") Expr
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 493 | 134 | 42 | 5185 | 2 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1147, generator 144, negative 720.
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy server unless ready` | File | 0 | 1 | After an argument the modifier is local |
| `deploy server, unless: ready` | File | 1 | 1 | The argument `unless` keeps its reading |
| `deploy unless (x)` | File | 1 | 2 | Directly after the head: the argument `unless(x)`, or the modifier. It needs the exception of BAREWHEN again, or a reserved word |

#### On master with new-reserved

Two readings. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy server unless ready` | File |  | 1 | After an argument the modifier is local |
| `deploy server, unless: ready` | File |  | 1 | The argument `unless` keeps its reading |
| `deploy unless (x)` | File |  | 2 | Directly after the head: the argument `unless(x)`, or the modifier. It needs the exception of BAREWHEN again, or a reserved word |
| `deploy new unless - 1` | File |  | 1 | A construction of the type `unless` |

#### On master with new-contextual-when

Two readings. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy server unless ready` | File |  | 1 | After an argument the modifier is local |
| `deploy server, unless: ready` | File |  | 1 | The argument `unless` keeps its reading |
| `deploy unless (x)` | File |  | 2 | Directly after the head: the argument `unless(x)`, or the modifier. It needs the exception of BAREWHEN again, or a reserved word |
| `deploy new unless - 1` | File |  | 2 | The value `new` with the modifier, or a construction of the type `unless` |

### generic-head

Type arguments on the head of an invocation.

#### On master

```diff
--- before
+++ after
@@ -270,3 +270,3 @@
 Head
-    = ROOT ("." ID)*
+    = ROOT ("." ID)* TypeArgs?
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 490 | 134 | 33 | 4971 | 1 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1131, ambiguous 5.
  - ambiguous: `'x [ x ]\n'`
  - ambiguous: `'x [ x , x ]\n'`
  - ambiguous: `'x [ x , x , x ]\n'`
- Corpus of the grammar after: valid 1125, ambiguous 6, generator 144, negative 716.
  - fails: `'x [ x ]\n'`
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `decode [Config]` | File | 1 | 2 | A list as the argument, or type arguments: only a rule about the space, as rule 6, can decide |
| `decode[Config] text` | File | 0 | 1 |  |

#### On master with new-reserved

Two readings. The difference is that of the probe on master.

### call-of-value

A call of a value, such as an element of a list.

#### On master

```diff
--- before
+++ after
@@ -553,3 +553,3 @@
 Postfix
-    = Atom ("." ID | "[" Expr "]")*
+    = Atom ("." ID | "[" Expr "]" | CallArgs)*
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 491 | 133 | 32 | 5030 | 6 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 964, ambiguous 172.
  - ambiguous: `'x x ( )\n'`
  - ambiguous: `'x x [ x ] ( )\n'`
  - ambiguous: `'x x ( x )\n'`
- Corpus of the grammar after: valid 964, ambiguous 172, generator 144, negative 720.
  - fails: `'$(x ( ))\n'`
  - fails: `'$(x ( build : x ))\n'`
  - fails: `'$(x ( bytes : x ))\n'`
  - fails: `'$(x ( collect : x ))\n'`
  - fails: `'$(x ( command : x ))\n'`
- Sources of the cases and documents, read with both grammars: same 1575, ambiguous 181, still rejected 167.
  - ambiguous: conformance/syntax/accepted.yaml: generic call and index; conformance/syntax/accepted.yaml: match as the name of a field and of a function; conformance/syntax/comprehensions.yaml: the item can be conditional and nested in a call

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `f[T](x)` | Expr | 1 | 2 | A generic call, or an index and a call |
| `handlers[0](x)` | Expr | 0 | 1 |  |

#### On master with new-reserved

Two readings. The difference is that of the probe on master.

### word-operator

A new operator that is a word, `matches`, without a reserved word.

#### On master

```diff
--- before
+++ after
@@ -541,2 +541,3 @@
     | "not" "in"
+    | "matches"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 491 | 133 | 33 | 5045 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1146, generator 144, negative 720.
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `name matches pattern` | Expr | 0 | 1 |  |
| `matches matches matches` | Expr | 0 | 1 | The word stays a name |
| `f(a, matches: b)` | Expr | 1 | 1 |  |
| `deploy host: a matches: b` | File | 1 | 1 | Two properties, as today. The token after `matches` decides |

#### On master with new-reserved

Local. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `name matches pattern` | Expr |  | 1 |  |
| `matches matches matches` | Expr |  | 1 | The word stays a name |
| `f(a, matches: b)` | Expr |  | 1 |  |
| `deploy host: a matches: b` | File |  | 1 | Two properties, as today. The token after `matches` decides |
| `new matches - 1` | Expr |  | 1 | A construction of the type `matches` |

#### On master with new-contextual-when

Two readings. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `name matches pattern` | Expr |  | 1 |  |
| `matches matches matches` | Expr |  | 1 | The word stays a name |
| `f(a, matches: b)` | Expr |  | 1 |  |
| `deploy host: a matches: b` | File |  | 1 | Two properties, as today. The token after `matches` decides |
| `new matches - 1` | Expr |  | 2 | The test of the value `new`, or a construction of the type `matches` |

### case-guard

A guard after the patterns of a case.

#### On master

```diff
--- before
+++ after
@@ -194,3 +194,3 @@
 Arm
-    = Patterns ":" Value
+    = Patterns ("when" Expr)? ":" Value
 
@@ -479,3 +479,3 @@
 Case
-    = Patterns ":" (CaseBody | Header LineTail)
+    = Patterns ("when" Expr)? ":" (CaseBody | Header LineTail)
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 490 | 133 | 32 | 5168 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1138, generator 144, negative 724.
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `match os:⏎    "linux" when ready: deploy when ready⏎    else:⏎        message "Other"` | File | 0 | 1 |  |
| `values:⏎    tool: match family⏎        "debian" when modern: "apt"⏎        else: "dnf"` | File | 0 | 1 |  |

#### On master with new-reserved

Local. The difference is that of the probe on master.

### build-pair

Two selectors of a build condition.

#### On master

```diff
--- before
+++ after
@@ -391,3 +391,3 @@
 Selector
-    = "(" ID ")"
+    = "(" ID ("," ID)* ")"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 490 | 133 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1137, generator 144, negative 722.
- Sources of the cases and documents, read with both grammars: same 1756, accepted 1, still rejected 166.
  - accepted: conformance/syntax/directives.yaml:two selectors (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@build(os, arch): ["linux", "arm64"]⏎exec "make"` | File | 0 | 1 |  |

#### On master with new-reserved

1 rejected sources accepted. The difference is that of the probe on master.

### declaration-directive

A new directive of a declaration, `@deprecated`.

#### On master

```diff
--- before
+++ after
@@ -378,2 +378,6 @@
     | NoLint
+    | Deprecated
+
+Deprecated
+    = "@" "deprecated" ":" (STR | RAW) NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 179 | 494 | 135 | 32 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1146, generator 144, negative 726.
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@deprecated: "Use install"⏎param old: string` | File | 0 | 1 |  |

#### On master with new-reserved

Local. The difference is that of the probe on master.

### file-directive

A new directive of the file, `@unit.requires`.

#### On master

```diff
--- before
+++ after
@@ -373,3 +373,3 @@
 UnitDirective
-    = "@" "unit" "." "build" BuildCondition NL
+    = "@" "unit" "." ("build" BuildCondition | "requires" ":" (STR | RAW)) NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 494 | 133 | 32 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1146, generator 144, negative 725.
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@unit.requires: ">= 0.2"⏎exec "make"` | File | 0 | 1 |  |

#### On master with new-reserved

Local. The difference is that of the probe on master.

### quoted-selector

A richer static selector, with a part in quotes.

#### On master

```diff
--- before
+++ after
@@ -427,3 +427,3 @@
 LintSelector
-    = "[" QName "]"
+    = "[" ID ("." (ID | STR | RAW))* "]"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 495 | 134 | 32 | 4969 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1140, generator 144, negative 725.
- Sources of the cases and documents, read with both grammars: same 1734, other tree 22, still rejected 167.
  - other tree: conformance/syntax/directives.yaml: a selector with two dots; conformance/syntax/nolint.yaml: a selector after the rules; conformance/syntax/nolint.yaml: spaces of a selector are removed

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@nolint(hardcoded-path)[env."a.b"]: "Vendor path"⏎exec "make"` | File | 0 | 1 |  |

#### On master with new-reserved

22 sources read in another way. The difference is that of the probe on master.

### hook-word

A new hook with one word, `rescue`, that is not reserved.

#### On master

```diff
--- before
+++ after
@@ -338,3 +338,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" "failure" | "always" | "rescue") ":" Suite
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 493 | 133 | 33 | 5044 | 1 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1145, generator 144, negative 722.
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    rescue:⏎        cleanup:⏎            force: true` | File | 1 | 2 | The argument `rescue` with a block of fields, or the steps of the hook |

#### On master with new-reserved

Two readings. The difference is that of the probe on master.

### hook-on-event

A new hook with two words, `on success`.

#### On master

```diff
--- before
+++ after
@@ -338,3 +338,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" ("failure" | "success") | "always") ":" Suite
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 494 | 133 | 32 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1145, generator 144, negative 722.
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    on success:⏎        message "Done"⏎    on: host` | File | 0 | 1 | The second word decides, so the argument `on` keeps its reading and no word is reserved |

#### On master with new-reserved

Local. The difference is that of the probe on master.

### typed-literal

A typed record on one line, `Server {host: "db"}`.

#### On master

```diff
--- before
+++ after
@@ -562,2 +562,3 @@
     | RecordLiteral
+    | Type RecordLiteral
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 178 | 490 | 133 | 32 | 4969 | 0 |
| After | 178 | 491 | 137 | 34 | 5059 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1136.
- Corpus of the grammar after: valid 1139, generator 144, negative 722.
- Sources of the cases and documents, read with both grammars: same 1756, still rejected 167.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `Server {host: "db"}` | Expr | 0 | 1 |  |
| `list[Server] {host: "db"}` | Expr | 0 | 1 |  |
| `deploy Server {host: "db"}, release: tag` | File | 0 | 1 |  |
| `deploy when {host: "db"}` | File | 1 | 2 | The guard with a record, or the argument `when {...}`. BAREWHEN would have to look for a brace too |

#### On master with new-reserved

Two readings. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `Server {host: "db"}` | Expr |  | 1 |  |
| `list[Server] {host: "db"}` | Expr |  | 1 |  |
| `deploy Server {host: "db"}, release: tag` | File |  | 1 |  |
| `deploy when {host: "db"}` | File |  | 2 | The guard with a record, or the argument `when {...}`. BAREWHEN would have to look for a brace too |
| `deploy when new Server {host: "db"}` | File |  | 1 | With `new` the typed record after a bare guard has one reading |

