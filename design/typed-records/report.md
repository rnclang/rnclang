# Typed records without a word: measurements

`tools/grammar_study.py --study design/typed-records --measure --write` writes this file from [study.yaml](study.yaml) and [results.json](results.json). [The study](../typed-records.md) explains it. `⏎` stands for a line break in a source.

## Candidates

### typed-forms

The forms of issue 282. A typed record literal is a type and braces, `Server {host: "a"}`, where an expression stands. A typed block is a type, a colon and a block below it, of fields or of elements, after a key and not after a list dash. `new` is a name again. `when`, `for`, `each` and `collect` are reserved words, and the token `BAREWHEN` of the scanner goes. A lint directive stands before the output of a file and of a case, and before an element of a list. Advice: adopt.

```diff
--- before
+++ after
@@ -6,3 +6,3 @@
 
-(* scanner: NL IN OUT DASH BLOCK BAREWHEN EOF NonNewline StringCharacter RawCharacter *)
+(* scanner: NL IN OUT DASH BLOCK EOF NonNewline StringCharacter RawCharacter *)
 
@@ -14,3 +14,3 @@
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 
@@ -129,5 +129,8 @@
 Value
+    = Element
+    | TypedBlock
+
+Element
     = Fields
     | Elements
-    | Construct
     | Collect
@@ -171,6 +174,6 @@
 Elements
-    = NL IN (DASH Value)+ OUT
-
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+    = NL IN (NoLint* DASH Element)+ OUT
+
+TypedBlock
+    = Type ":" (NL IN (Forward | Field)+ OUT | Elements)
 
@@ -268,3 +271,3 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head Expr? Alias? HeaderGuard?
 
@@ -489,3 +492,3 @@
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
 
@@ -496,2 +499,5 @@
     = "title" ":" Expr NL
+
+OwnOutput
+    = NoLint* Output
 
@@ -558,10 +564,9 @@
     = Atom ("." ID | "[" Expr "]")*
-    | New
-
-(* A construction in an expression: language.md, section 4.4. A dot and a
-   bracket after the type belong to the type, and no access follows the
-   construction. *)
-
-New
-    = "new" Type RecordLiteral?
+    | TypedRecord
+
+(* A typed record literal: language.md, section 4.4. A dot and a bracket
+   before the brace belong to the type, and no access follows the braces. *)
+
+TypedRecord
+    = Type RecordLiteral
 
@@ -698,3 +703,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match" | "new"
+    | "match" | "when" | "for" | "each" | "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 181 | 495 | 135 | 33 | 4631 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 967, rejected 179.
  - rejected: `'x new x\n'`
  - rejected: `'x new x [ x ]\n'`
  - rejected: `'x new x [ x , x ]\n'`
- Corpus of the grammar after: valid 1043, generator 148, negative 755.
- Sources of the cases and documents, read with both grammars: same 1712, other tree 33, rejected 89, accepted 6, still rejected 189.
  - rejected: conformance/syntax/comprehensions.yaml: for and when remain available as names; conformance/syntax/comprehensions.yaml: for and when remain available as names (formatted); conformance/syntax/construction.yaml: a construction with a block of fields
  - other tree: conformance/syntax/construction.yaml: a field named new after a dash; conformance/syntax/construction.yaml: a word after new is its type; conformance/syntax/format.yaml: compact mapping in a list
  - accepted: conformance/syntax/construction.yaml:new is no head of an invocation (rejected); conformance/syntax/construction.yaml:new is no name in a test (rejected); conformance/syntax/construction.yaml:new is no name of a type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `values:⏎    web: Server` | File | 1 | 1 | The value of the name `Server`, as today |
| `values:⏎    web: Server {}` | File | 0 | 1 |  |
| `values:⏎    web: Server {host: "localhost", port: 8080}` | File | 0 | 1 |  |
| `values:⏎    web: Server {⏎        host: "localhost"⏎        port: 8080⏎    }` | File | 0 | 1 | Braces on several lines: a line break ends a field (rule 5 of the scanner) |
| `values:⏎    web: Server:⏎        host: "localhost"⏎        port: 8080` | File | 0 | 1 |  |
| `values:⏎    servers: list[Server]:⏎        - host: "db"⏎        - host: "web"` | File | 0 | 1 |  |
| `values:⏎    env: map[string]:⏎        A: "1"` | File | 0 | 1 |  |
| `values:⏎    servers:⏎        - Server {host: "db"}` | File | 0 | 1 | A typed element of a list |
| `values:⏎    servers:⏎        - Server:⏎            host: "db"` | File | 1 | 1 | The field `Server`, as today: rule 12 of the scanner reads a key and a colon after a dash |
| `values:⏎    servers:⏎        - map[int]:⏎            http: 80` | File | 0 | 0 | No typed block stands after a dash, also where rule 12 reads no key |
| `values:⏎    servers:⏎        - web: Server:⏎              host: "db"` | File | 0 | 1 | After the key of an element a typed block stands as after any key |
| `values:⏎    web: Server: 80` | File | 1 | 1 | A record with the field `Server`, as today |
| `values:⏎    web: Server: host: "localhost"` | File | 0 | 0 | A typed record on one line has braces |
| `values:⏎    web: new Server {host: "a"}` | File | 1 | 0 | The form with the word |
| `deploy "x", server: Server {host: "a", port: 80}, force: true` | File | 0 | 1 |  |
| `Server {host: "a"}.host` | Expr | 0 | 0 | No access follows the braces |
| `(Server {host: "a"}).host` | Expr | 0 | 1 |  |
| `Server.host {a: 1}` | Expr | 0 | 1 | A dot before the brace belongs to the type |
| `x is Server {a: 1}` | Expr | 0 | 0 | The type of a test takes no braces |
| `output: Server =⏎    host: "a"` | File | 1 | 1 | The typed output with a block, as today |
| `output: Server:⏎    host: "a"` | File | 0 | 1 |  |
| `Server {host: "a"}` | File | 1 | 1 | A statement is an invocation, as today: the operation `Server` with a record |
| `deploy when {a: 1}` | File | 1 | 1 | The guard with a record, as today |
| `deploy when (x)` | File | 1 | 1 | Another reading than today: the guard `(x)`, not the call `when(x)` |
| `deploy when - 1` | File | 1 | 1 | Another reading than today: the guard `- 1`, not a subtraction from `when` |
| `deploy when [x]` | File | 1 | 1 | Another reading than today: the guard `[x]`, not an index of `when` |
| `deploy when when ready` | File | 1 | 0 | Today the argument `when` with a guard |
| `when + 1` | Expr | 1 | 0 | No value has the name `when` |
| `[for for for in for when when]` | Expr | 1 | 0 | Today a comprehension over names that are words |
| `values:⏎    hosts: collect` | File | 1 | 0 | Today the value of the name `collect` |
| `{when: 1, for: 2, each: 3, collect: 4}.when` | Expr | 1 | 1 | A key and a field keep the words |
| `new.changed` | Expr | 0 | 1 | `new` is a name again |
| `deploy new when - 1` | File | 1 | 1 | Another reading than with the word: the value `new` with a guard, as before the word |
| `@nolint(misleading-type-reference): "The key comes from the report"⏎output:⏎    - Server: "db"` | File | 0 | 1 | A lint directive before the output of a file |
| `@build(os): "linux"⏎output: x` | File | 0 | 0 | No build directive before an output |
| `values:⏎    servers:⏎        @nolint(misleading-type-reference): "External schema"⏎        - Server: "foo"⏎        - Server:⏎            host: "db"` | File | 0 | 1 | A lint directive before one element of a list |
| `values:⏎    servers:⏎        @build(os): "linux"⏎        - Server: "foo"` | File | 0 | 0 | No build directive before an element |
| `deploy "x":⏎    @nolint(unused): "Reason"⏎    output: x` | File | 0 | 0 | The output of an invocation is a property: the directive stands before the invocation |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 14255 inputs; generator 39, valid 14216.
- candidate: 13713 inputs; generator 3, valid 13710.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Postfix` with at most 6 tokens, read as `Expr`:

- master: 22591 inputs; valid 22591.
- candidate: 22049 inputs; valid 22049.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `TypedBlock` with at most 10 tokens, read as `File` with the tokens `"output"` `":"` before it and the tokens `EOF` after it:

- candidate: 1301 inputs; generator 24, valid 1277.
- Master has no production with this name, so it has no search to compare.

Bounded search of every derivation of `Elements` with at most 9 tokens, read as `File` with the tokens `"output"` `":"` before it and the tokens `EOF` after it:

- master: 5492 inputs; generator 81, valid 5411.
- candidate: 5233 inputs; generator 78, valid 5155.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Output` with at most 8 tokens, read as `File` with the tokens `EOF` after it:

- master: 127081 inputs; valid 127081.
- candidate: 125910 inputs; valid 125910.
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Invoke` with at most 7 tokens, read as `File` with the tokens `EOF` after it:

- master: 156312 inputs; generator 1264, valid 155048.
- candidate: 154675 inputs; valid 154675.
- The valid inputs of the two grammars are not the same.

### braces-as-atom

As `typed-forms`, with the typed record literal as an atom, so that a field read and an index follow its braces as they follow the braces of a record literal. Advice: defer.

```diff
--- before
+++ after
@@ -6,3 +6,3 @@
 
-(* scanner: NL IN OUT DASH BLOCK BAREWHEN EOF NonNewline StringCharacter RawCharacter *)
+(* scanner: NL IN OUT DASH BLOCK EOF NonNewline StringCharacter RawCharacter *)
 
@@ -14,3 +14,3 @@
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 
@@ -129,5 +129,8 @@
 Value
+    = Element
+    | TypedBlock
+
+Element
     = Fields
     | Elements
-    | Construct
     | Collect
@@ -171,6 +174,6 @@
 Elements
-    = NL IN (DASH Value)+ OUT
-
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+    = NL IN (NoLint* DASH Element)+ OUT
+
+TypedBlock
+    = Type ":" (NL IN (Forward | Field)+ OUT | Elements)
 
@@ -268,3 +271,3 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head Expr? Alias? HeaderGuard?
 
@@ -489,3 +492,3 @@
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
 
@@ -496,2 +499,5 @@
     = "title" ":" Expr NL
+
+OwnOutput
+    = NoLint* Output
 
@@ -558,10 +564,2 @@
     = Atom ("." ID | "[" Expr "]")*
-    | New
-
-(* A construction in an expression: language.md, section 4.4. A dot and a
-   bracket after the type belong to the type, and no access follows the
-   construction. *)
-
-New
-    = "new" Type RecordLiteral?
 
@@ -574,2 +572,6 @@
     | RecordLiteral
+    | TypedRecord
+
+TypedRecord
+    = Type RecordLiteral
 
@@ -698,3 +700,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match" | "new"
+    | "match" | "when" | "for" | "each" | "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 181 | 495 | 137 | 33 | 4631 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 967, rejected 179.
  - rejected: `'x new x\n'`
  - rejected: `'x new x [ x ]\n'`
  - rejected: `'x new x [ x , x ]\n'`
- Corpus of the grammar after: valid 1043, generator 148, negative 745.
- Sources of the cases and documents, read with both grammars: same 1712, other tree 33, rejected 89, accepted 6, still rejected 189.
  - rejected: conformance/syntax/comprehensions.yaml: for and when remain available as names; conformance/syntax/comprehensions.yaml: for and when remain available as names (formatted); conformance/syntax/construction.yaml: a construction with a block of fields
  - other tree: conformance/syntax/construction.yaml: a field named new after a dash; conformance/syntax/construction.yaml: a word after new is its type; conformance/syntax/format.yaml: compact mapping in a list
  - accepted: conformance/syntax/construction.yaml:new is no head of an invocation (rejected); conformance/syntax/construction.yaml:new is no name in a test (rejected); conformance/syntax/construction.yaml:new is no name of a type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `Server {host: "a"}.host` | Expr | 0 | 1 | One reading: the braces end the type |
| `Server {host: "a"}["host"]` | Expr | 0 | 1 |  |
| `{host: "a"}.host` | Expr | 1 | 1 | The record literal without a type takes the field read today |
| `Server.host {a: 1}.b` | Expr | 0 | 1 | A dot before the brace belongs to the type, a dot after it reads a field |
| `Box[T] {a: 1}[0]` | Expr | 0 | 1 |  |
| `deploy when Server {tls: true}.tls` | File | 0 | 1 |  |

Bounded search of every derivation of `Postfix` with at most 6 tokens, read as `Expr`:

- master: 22591 inputs; valid 22591.
- candidate: 22060 inputs; valid 22060.
- The valid inputs of the two grammars are not the same.

### when-a-name

As `typed-forms`, and `when` stays a name: it is no reserved word, and `BAREWHEN` stays. Advice: reject.

```diff
--- before
+++ after
@@ -14,3 +14,3 @@
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 
@@ -129,5 +129,8 @@
 Value
+    = Element
+    | TypedBlock
+
+Element
     = Fields
     | Elements
-    | Construct
     | Collect
@@ -171,6 +174,6 @@
 Elements
-    = NL IN (DASH Value)+ OUT
-
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+    = NL IN (NoLint* DASH Element)+ OUT
+
+TypedBlock
+    = Type ":" (NL IN (Forward | Field)+ OUT | Elements)
 
@@ -489,3 +492,3 @@
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
 
@@ -496,2 +499,5 @@
     = "title" ":" Expr NL
+
+OwnOutput
+    = NoLint* Output
 
@@ -558,10 +564,9 @@
     = Atom ("." ID | "[" Expr "]")*
-    | New
-
-(* A construction in an expression: language.md, section 4.4. A dot and a
-   bracket after the type belong to the type, and no access follows the
-   construction. *)
-
-New
-    = "new" Type RecordLiteral?
+    | TypedRecord
+
+(* A typed record literal: language.md, section 4.4. A dot and a bracket
+   before the brace belong to the type, and no access follows the braces. *)
+
+TypedRecord
+    = Type RecordLiteral
 
@@ -698,3 +703,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match" | "new"
+    | "match" | "for" | "each" | "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 181 | 500 | 135 | 34 | 4709 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 972, rejected 174.
  - rejected: `'x new x\n'`
  - rejected: `'x new x [ x ]\n'`
  - rejected: `'x new x [ x , x ]\n'`
- Corpus of the grammar after: valid 1054, generator 148, negative 750.
- Sources of the cases and documents, read with both grammars: same 1718, other tree 29, rejected 87, accepted 6, still rejected 189.
  - rejected: conformance/syntax/comprehensions.yaml: for and when remain available as names; conformance/syntax/comprehensions.yaml: for and when remain available as names (formatted); conformance/syntax/construction.yaml: a construction with a block of fields
  - other tree: conformance/syntax/construction.yaml: a field named new after a dash; conformance/syntax/construction.yaml: a word after new is its type; conformance/syntax/format.yaml: compact mapping in a list
  - accepted: conformance/syntax/construction.yaml:new is no head of an invocation (rejected); conformance/syntax/construction.yaml:new is no name in a test (rejected); conformance/syntax/construction.yaml:new is no name of a type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy when {a: 1}` | File | 1 | 2 | The guard with a record, or the argument that is a record of the type `when` |
| `deploy when {a: true}.a` | File | 1 | 1 | One reading, because no access follows typed braces |
| `deploy when {a: true} == x` | File | 1 | 2 | A guard that is valid today |
| `deploy when when {a: 1}` | File | 1 | 2 |  |
| `deploy x when {a: 1}` | File | 1 | 1 | After an argument the guard has one reading |
| `[a for x in xs when {a: 1}]` | Expr | 1 | 1 | The filter of a comprehension has one reading |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 14255 inputs; generator 39, valid 14216.
- candidate: 13713 inputs; ambiguous 2, generator 38, valid 13673.
  - fails: `'x when { }\n'`
  - fails: `'x when { x }\n'`
- The valid inputs of the two grammars are not the same.

Bounded search of every derivation of `Invoke` with at most 7 tokens, read as `File` with the tokens `EOF` after it:

- master: 156312 inputs; generator 1264, valid 155048.
- candidate: 154675 inputs; ambiguous 130, generator 1260, valid 153285.
  - fails: `'x when { }\n'`
  - fails: `'x when { x }\n'`
  - fails: `'x . x when { }\n'`
  - fails: `'x when { x , }\n'`
  - fails: `'x when { } % 1\n'`
- The valid inputs of the two grammars are not the same.

### when-no-type

As `when-a-name`, and `when` is no name of a type: the first form of issue 282. `when` stays the name of a value, and `BAREWHEN` stays with its exception. Advice: reject.

```diff
--- before
+++ after
@@ -14,3 +14,3 @@
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 
@@ -129,5 +129,8 @@
 Value
+    = Element
+    | TypedBlock
+
+Element
     = Fields
     | Elements
-    | Construct
     | Collect
@@ -171,6 +174,6 @@
 Elements
-    = NL IN (DASH Value)+ OUT
-
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+    = NL IN (NoLint* DASH Element)+ OUT
+
+TypedBlock
+    = Type ":" (NL IN (Forward | Field)+ OUT | Elements)
 
@@ -489,3 +492,3 @@
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
 
@@ -496,2 +499,5 @@
     = "title" ":" Expr NL
+
+OwnOutput
+    = NoLint* Output
 
@@ -558,10 +564,9 @@
     = Atom ("." ID | "[" Expr "]")*
-    | New
-
-(* A construction in an expression: language.md, section 4.4. A dot and a
-   bracket after the type belong to the type, and no access follows the
-   construction. *)
-
-New
-    = "new" Type RecordLiteral?
+    | TypedRecord
+
+(* A typed record literal: language.md, section 4.4. A dot and a bracket
+   before the brace belong to the type, and no access follows the braces. *)
+
+TypedRecord
+    = Type RecordLiteral
 
@@ -690,3 +695,3 @@
 TID
-    = ID - VarWord
+    = ID - (VarWord | TypeWord)
 
@@ -698,3 +703,6 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match" | "new"
+    | "match" | "for" | "each" | "collect"
+
+TypeWord
+    = "when"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 182 | 500 | 135 | 35 | 4793 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 972, rejected 174.
  - rejected: `'x new x\n'`
  - rejected: `'x new x [ x ]\n'`
  - rejected: `'x new x [ x , x ]\n'`
- Corpus of the grammar after: valid 1052, generator 148, negative 752.
- Sources of the cases and documents, read with both grammars: same 1718, other tree 29, rejected 87, accepted 6, still rejected 189.
  - rejected: conformance/syntax/comprehensions.yaml: for and when remain available as names; conformance/syntax/comprehensions.yaml: for and when remain available as names (formatted); conformance/syntax/construction.yaml: a construction with a block of fields
  - other tree: conformance/syntax/construction.yaml: a field named new after a dash; conformance/syntax/construction.yaml: a word after new is its type; conformance/syntax/format.yaml: compact mapping in a list
  - accepted: conformance/syntax/construction.yaml:new is no head of an invocation (rejected); conformance/syntax/construction.yaml:new is no name in a test (rejected); conformance/syntax/construction.yaml:new is no name of a type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy when {a: 1}` | File | 1 | 1 | The guard with a record |
| `deploy when (x)` | File | 1 | 1 | The call `when(x)` as the argument: the exception of `BAREWHEN` stays |
| `deploy when - 1` | File | 1 | 1 | A subtraction from the value `when` |
| `when + 1` | Expr | 1 | 1 | The name of a value |
| `x is when` | Expr | 1 | 0 | No name of a type |

### block-after-dash

As `typed-forms`, and a typed block stands after a list dash too, as every other value does. Advice: reject.

```diff
--- before
+++ after
@@ -6,3 +6,3 @@
 
-(* scanner: NL IN OUT DASH BLOCK BAREWHEN EOF NonNewline StringCharacter RawCharacter *)
+(* scanner: NL IN OUT DASH BLOCK EOF NonNewline StringCharacter RawCharacter *)
 
@@ -14,3 +14,3 @@
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 
@@ -131,3 +131,3 @@
     | Elements
-    | Construct
+    | TypedBlock
     | Collect
@@ -171,6 +171,6 @@
 Elements
-    = NL IN (DASH Value)+ OUT
-
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+    = NL IN (NoLint* DASH Value)+ OUT
+
+TypedBlock
+    = Type ":" (NL IN (Forward | Field)+ OUT | Elements)
 
@@ -268,3 +268,3 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head Expr? Alias? HeaderGuard?
 
@@ -489,3 +489,3 @@
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
 
@@ -496,2 +496,5 @@
     = "title" ":" Expr NL
+
+OwnOutput
+    = NoLint* Output
 
@@ -558,10 +561,9 @@
     = Atom ("." ID | "[" Expr "]")*
-    | New
-
-(* A construction in an expression: language.md, section 4.4. A dot and a
-   bracket after the type belong to the type, and no access follows the
-   construction. *)
-
-New
-    = "new" Type RecordLiteral?
+    | TypedRecord
+
+(* A typed record literal: language.md, section 4.4. A dot and a bracket
+   before the brace belong to the type, and no access follows the braces. *)
+
+TypedRecord
+    = Type RecordLiteral
 
@@ -698,3 +700,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match" | "new"
+    | "match" | "when" | "for" | "each" | "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 180 | 494 | 136 | 33 | 4629 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 967, rejected 179.
  - rejected: `'x new x\n'`
  - rejected: `'x new x [ x ]\n'`
  - rejected: `'x new x [ x , x ]\n'`
- Corpus of the grammar after: valid 1117, generator 150, negative 755.
- Sources of the cases and documents, read with both grammars: same 1740, other tree 5, rejected 89, accepted 6, still rejected 189.
  - rejected: conformance/syntax/comprehensions.yaml: for and when remain available as names; conformance/syntax/comprehensions.yaml: for and when remain available as names (formatted); conformance/syntax/construction.yaml: a construction with a block of fields
  - other tree: conformance/syntax/construction.yaml: a word after new is its type; conformance/syntax/header-guards.yaml: no primary argument before the guard; conformance/syntax/header-guards.yaml: no primary argument before the guard (formatted)
  - accepted: conformance/syntax/construction.yaml:new is no head of an invocation (rejected); conformance/syntax/construction.yaml:new is no name in a test (rejected); conformance/syntax/construction.yaml:new is no name of a type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `values:⏎    servers:⏎        - Server:⏎            host: "db"` | File | 1 | 1 | The field `Server`: rule 12 of the scanner reads a key and a colon |
| `values:⏎    servers:⏎        - map[int]:⏎            http: 80` | File | 0 | 1 | A typed block: `map[int]` is no key, so rule 12 does not read it. The two lines differ only in the form of the type |
| `values:⏎    servers:⏎        - Box[Server]:⏎            value: 1` | File | 0 | 1 | A typed block of a generic type, next to the field `Server` above |
| `values:⏎    servers:⏎        - list[int]:⏎            - 1` | File | 0 | 1 | A typed list |
| `values:⏎    servers:⏎        - m.Server:⏎            host: "db"` | File | 1 | 1 | The dotted key `m.Server`, not a qualified type |

### fields-on-the-line

As `typed-forms`, with the fields of a typed block on the line of its type too: `web: Server: host: "a"`. Advice: reject.

```diff
--- before
+++ after
@@ -6,3 +6,3 @@
 
-(* scanner: NL IN OUT DASH BLOCK BAREWHEN EOF NonNewline StringCharacter RawCharacter *)
+(* scanner: NL IN OUT DASH BLOCK EOF NonNewline StringCharacter RawCharacter *)
 
@@ -14,3 +14,3 @@
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 
@@ -129,5 +129,8 @@
 Value
+    = Element
+    | TypedBlock
+
+Element
     = Fields
     | Elements
-    | Construct
     | Collect
@@ -171,6 +174,6 @@
 Elements
-    = NL IN (DASH Value)+ OUT
-
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+    = NL IN (NoLint* DASH Element)+ OUT
+
+TypedBlock
+    = Type ":" (NL IN (Forward | Field)+ OUT | Elements | LineFields)
 
@@ -268,3 +271,3 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head Expr? Alias? HeaderGuard?
 
@@ -489,3 +492,3 @@
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
 
@@ -496,2 +499,5 @@
     = "title" ":" Expr NL
+
+OwnOutput
+    = NoLint* Output
 
@@ -558,10 +564,9 @@
     = Atom ("." ID | "[" Expr "]")*
-    | New
-
-(* A construction in an expression: language.md, section 4.4. A dot and a
-   bracket after the type belong to the type, and no access follows the
-   construction. *)
-
-New
-    = "new" Type RecordLiteral?
+    | TypedRecord
+
+(* A typed record literal: language.md, section 4.4. A dot and a bracket
+   before the brace belong to the type, and no access follows the braces. *)
+
+TypedRecord
+    = Type RecordLiteral
 
@@ -698,3 +703,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match" | "new"
+    | "match" | "when" | "for" | "each" | "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 181 | 496 | 135 | 33 | 4631 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 967, rejected 179.
  - rejected: `'x new x\n'`
  - rejected: `'x new x [ x ]\n'`
  - rejected: `'x new x [ x , x ]\n'`
- Corpus of the grammar after: valid 1044, generator 148, negative 755.
- Sources of the cases and documents, read with both grammars: same 1712, other tree 33, rejected 89, accepted 6, still rejected 189.
  - rejected: conformance/syntax/comprehensions.yaml: for and when remain available as names; conformance/syntax/comprehensions.yaml: for and when remain available as names (formatted); conformance/syntax/construction.yaml: a construction with a block of fields
  - other tree: conformance/syntax/construction.yaml: a field named new after a dash; conformance/syntax/construction.yaml: a word after new is its type; conformance/syntax/format.yaml: compact mapping in a list
  - accepted: conformance/syntax/construction.yaml:new is no head of an invocation (rejected); conformance/syntax/construction.yaml:new is no name in a test (rejected); conformance/syntax/construction.yaml:new is no name of a type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `values:⏎    web: Server: 80` | File | 1 | 1 | A record with the field `Server` |
| `values:⏎    web: Server: host: 80` | File | 0 | 1 | A typed record with the field `host`. The fourth token after the key decides between this line and the line above |
| `values:⏎    web: Server: host` | File | 1 | 1 | A record with the field `Server`, whose value is the name `host` |
| `values:⏎    servers:⏎        - Server: host: "db"` | File | 1 | 1 | After a dash the same tokens are the field `Server` with the field `host`, as today, so the form would not hold for a list |
| `deploy "x", server: Server: host: "a", force: true` | File | 0 | 0 | Inside a line the fields would need braces all the same |

### block-with-equals

As `typed-forms`, with `=` in the place of the colon of a typed block, as a typed output has it. The block then stands after a dash too. Advice: reject.

```diff
--- before
+++ after
@@ -6,3 +6,3 @@
 
-(* scanner: NL IN OUT DASH BLOCK BAREWHEN EOF NonNewline StringCharacter RawCharacter *)
+(* scanner: NL IN OUT DASH BLOCK EOF NonNewline StringCharacter RawCharacter *)
 
@@ -14,3 +14,3 @@
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 
@@ -131,3 +131,3 @@
     | Elements
-    | Construct
+    | TypedBlock
     | Collect
@@ -171,6 +171,6 @@
 Elements
-    = NL IN (DASH Value)+ OUT
-
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+    = NL IN (NoLint* DASH Value)+ OUT
+
+TypedBlock
+    = Type "=" (NL IN (Forward | Field)+ OUT | Elements)
 
@@ -268,3 +268,3 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head Expr? Alias? HeaderGuard?
 
@@ -489,3 +489,3 @@
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
 
@@ -496,2 +496,5 @@
     = "title" ":" Expr NL
+
+OwnOutput
+    = NoLint* Output
 
@@ -558,10 +561,9 @@
     = Atom ("." ID | "[" Expr "]")*
-    | New
-
-(* A construction in an expression: language.md, section 4.4. A dot and a
-   bracket after the type belong to the type, and no access follows the
-   construction. *)
-
-New
-    = "new" Type RecordLiteral?
+    | TypedRecord
+
+(* A typed record literal: language.md, section 4.4. A dot and a bracket
+   before the brace belong to the type, and no access follows the braces. *)
+
+TypedRecord
+    = Type RecordLiteral
 
@@ -698,3 +700,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match" | "new"
+    | "match" | "when" | "for" | "each" | "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 180 | 494 | 136 | 32 | 4628 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 967, rejected 179.
  - rejected: `'x new x\n'`
  - rejected: `'x new x [ x ]\n'`
  - rejected: `'x new x [ x , x ]\n'`
- Corpus of the grammar after: valid 1114, ambiguous 5, generator 148, negative 755.
  - fails: `'output : x =\n    - |\n        text\n'`
  - fails: `'output : x =\n    x\n'`
  - fails: `'output : x =\n    x : |\n        text\n'`
- Sources of the cases and documents, read with both grammars: same 1732, other tree 5, rejected 89, ambiguous 8, accepted 6, still rejected 189.
  - rejected: conformance/syntax/comprehensions.yaml: for and when remain available as names; conformance/syntax/comprehensions.yaml: for and when remain available as names (formatted); conformance/syntax/construction.yaml: a construction with a block of fields
  - other tree: conformance/syntax/construction.yaml: a word after new is its type; conformance/syntax/header-guards.yaml: no primary argument before the guard; conformance/syntax/header-guards.yaml: no primary argument before the guard (formatted)
  - ambiguous: conformance/syntax/indentation-value-blocks.yaml: typed output map continues after equals; conformance/check/errors.yaml: required field not given, no type name; conformance/check/errors.yaml: unknown and missing field at one position
  - accepted: conformance/syntax/construction.yaml:new is no head of an invocation (rejected); conformance/syntax/construction.yaml:new is no name in a test (rejected); conformance/syntax/construction.yaml:new is no name of a type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `output: Server =⏎    host: "a"` | File | 1 | 2 | A typed output with a block of fields, or an output whose value is a typed block |
| `output: list[Server] =⏎    - host: "a"` | File | 1 | 2 | The same for a list |
| `values:⏎    servers:⏎        - Server =⏎            host: "db"` | File | 0 | 1 | After a dash the form would have one reading, because `=` follows no key |
| `values:⏎    web: Server =⏎        host: "a"` | File | 0 | 1 |  |

### optional-comma

As `typed-forms`, with an optional comma between two fields of braces in the grammar, in the place of the rule of the scanner for a line break. Advice: reject.

```diff
--- before
+++ after
@@ -6,3 +6,3 @@
 
-(* scanner: NL IN OUT DASH BLOCK BAREWHEN EOF NonNewline StringCharacter RawCharacter *)
+(* scanner: NL IN OUT DASH BLOCK EOF NonNewline StringCharacter RawCharacter *)
 
@@ -14,3 +14,3 @@
 File
-    = UnitDirective* Import* Decl* Item* Output? EOF
+    = UnitDirective* Import* Decl* Item* OwnOutput? EOF
 
@@ -129,5 +129,8 @@
 Value
+    = Element
+    | TypedBlock
+
+Element
     = Fields
     | Elements
-    | Construct
     | Collect
@@ -171,6 +174,6 @@
 Elements
-    = NL IN (DASH Value)+ OUT
-
-Construct
-    = "new" Type ":" (NL IN (Forward | Field)+ OUT | LineFields)
+    = NL IN (NoLint* DASH Element)+ OUT
+
+TypedBlock
+    = Type ":" (NL IN (Forward | Field)+ OUT | Elements)
 
@@ -268,3 +271,3 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head Expr? Alias? HeaderGuard?
 
@@ -489,3 +492,3 @@
 CaseBody
-    = NL IN (Item+ Output? | Output) OUT
+    = NL IN (Item+ OwnOutput? | OwnOutput) OUT
 
@@ -496,2 +499,5 @@
     = "title" ":" Expr NL
+
+OwnOutput
+    = NoLint* Output
 
@@ -558,10 +564,9 @@
     = Atom ("." ID | "[" Expr "]")*
-    | New
-
-(* A construction in an expression: language.md, section 4.4. A dot and a
-   bracket after the type belong to the type, and no access follows the
-   construction. *)
-
-New
-    = "new" Type RecordLiteral?
+    | TypedRecord
+
+(* A typed record literal: language.md, section 4.4. A dot and a bracket
+   before the brace belong to the type, and no access follows the braces. *)
+
+TypedRecord
+    = Type RecordLiteral
 
@@ -576,3 +581,3 @@
 RecordLiteral
-    = "{" (RecordEntry ("," RecordEntry)* ","?)? "}"
+    = "{" (RecordEntry (","? RecordEntry)* ","?)? "}"
 
@@ -698,3 +703,3 @@
     | "if" | "else" | "is" | "has" | "in" | "missing" | "present"
-    | "match" | "new"
+    | "match" | "when" | "for" | "each" | "collect"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 181 | 495 | 137 | 40 | 4645 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 967, rejected 179.
  - rejected: `'x new x\n'`
  - rejected: `'x new x [ x ]\n'`
  - rejected: `'x new x [ x , x ]\n'`
- Corpus of the grammar after: valid 1045, generator 148, negative 749.
- Sources of the cases and documents, read with both grammars: same 1712, other tree 33, rejected 89, accepted 6, still rejected 189.
  - rejected: conformance/syntax/comprehensions.yaml: for and when remain available as names; conformance/syntax/comprehensions.yaml: for and when remain available as names (formatted); conformance/syntax/construction.yaml: a construction with a block of fields
  - other tree: conformance/syntax/construction.yaml: a field named new after a dash; conformance/syntax/construction.yaml: a word after new is its type; conformance/syntax/format.yaml: compact mapping in a list
  - accepted: conformance/syntax/construction.yaml:new is no head of an invocation (rejected); conformance/syntax/construction.yaml:new is no name in a test (rejected); conformance/syntax/construction.yaml:new is no name of a type (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `{host: "a" port: 80}` | Expr | 0 | 1 | Fields on one line without a comma |
| `{a: x and: y}` | Expr | 0 | 1 | Two fields: `and` is a key, because a colon follows it |
| `{a: x and y}` | Expr | 1 | 1 | One field: `and` is the operator |
| `{ports: - 80 - 443}` | Expr | 1 | 1 | The tokens of `ports:` and the lines `- 80` and `- 443` between braces, when a line break means nothing there: one field, `-80 - 443` |
| `{a b}` | Expr | 0 | 1 | Two shorthand fields |
| `{a: T {b: 1} c}` | Expr | 0 | 1 | A typed record, and a shorthand field |

Bounded search of every derivation of `Postfix` with at most 6 tokens, read as `Expr`:

- master: 22591 inputs; valid 22591.
- candidate: 22111 inputs; valid 22111.
- The valid inputs of the two grammars are not the same.

## Candidates by extension

Each cell says what a probe does to the grammar of its column: the grammar of master, or master with one candidate. `local` means that no source and no input of the corpus changes its reading and that no input has two readings. `not applicable` means that the probe was not measured with that candidate.

| Probe | master | typed-forms |
|---|---|---|
| structural-workdir | 45 sources read in another way; 16 sources rejected; 1 rejected sources accepted | 45 sources read in another way; 16 sources rejected; 1 rejected sources accepted |
| header-modifier | two readings | two readings |
| generic-head | two readings | two readings |
| call-of-value | two readings | two readings |
| word-operator | local | local |
| case-guard | local | local |
| build-pair | 1 rejected sources accepted | 1 rejected sources accepted |
| declaration-directive | local | local |
| file-directive | local | local |
| quoted-selector | 22 sources read in another way | 22 sources read in another way |
| hook-word | two readings | two readings |
| hook-on-event | local | local |
| typed-literal | two readings | not applicable |

## Probes

### structural-workdir

A new structural property `workdir`, with the spelling of an argument that `exec` has.

#### On master

```diff
--- before
+++ after
@@ -308,3 +308,3 @@
     = ( "when" | "title" | "output" | "concurrency" | "maxFailures"
-        | "sensitive" | ArgKey | PartKey
+        | "sensitive" | "workdir" | ArgKey | PartKey
       ) ":" Expr
@@ -324,3 +324,3 @@
 Limit
-    = ("concurrency" | "maxFailures") ":" Expr NL
+    = ("concurrency" | "maxFailures" | "workdir") ":" Expr NL
 
@@ -453,3 +453,3 @@
 GroupPrefix
-    = "@" "[" ("when" | "title" | "concurrency" | "maxFailures") "]" ":" Expr NL
+    = "@" "[" ("when" | "title" | "concurrency" | "maxFailures" | "workdir") "]" ":" Expr NL
     | "@" "[" "each" "]" ":" Iteration NL
@@ -710,3 +710,3 @@
     | "sensitive" | "using" | "always" | "policy" | "notify" | "args"
-    | "output" | "outputs"
+    | "output" | "outputs" | "workdir"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 501 | 132 | 32 | 5115 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1156, generator 148, negative 743.
- Sources of the cases and documents, read with both grammars: same 1773, other tree 45, rejected 16, accepted 1, still rejected 194.
  - rejected: conformance/syntax/directives.yaml: directives before every owner that takes them; conformance/syntax/format.yaml: words of import and defaults; conformance/syntax/format.yaml: words of import and defaults (formatted)
  - other tree: conformance/syntax/format.yaml: steps that are blocks; conformance/syntax/format.yaml: steps that are blocks (formatted); conformance/syntax/format.yaml: four spaces for each level
  - accepted: conformance/syntax/prefix-properties.yaml:an argument before a group (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    workdir: "/opt"` | File | 1 | 1 | One reading, but another one: the argument became the structural property |
| `exec "make", args.workdir: "/opt"` | File | 1 | 1 | The escape `args` still names the argument |
| `defaults for exec:⏎    workdir: "/opt"` | File | 1 | 0 | `defaults` has no escape: the default of the argument has no spelling left |

#### On master with typed-forms

45 sources read in another way; 16 sources rejected; 1 rejected sources accepted. The difference is that of the probe on master.

### header-modifier

A new modifier `unless` in the header of an invocation.

#### On master

```diff
--- before
+++ after
@@ -268,6 +268,6 @@
 Header
-    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr)?
+    = Head (Expr Alias? HeaderGuard? | Alias HeaderGuard? | BAREWHEN Expr | "unless" Expr)?
 
 HeaderGuard
-    = "when" Expr
+    = ("when" | "unless") Expr
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 501 | 133 | 43 | 5259 | 2 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1158, generator 148, negative 743.
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy server unless ready` | File | 0 | 1 | After an argument the modifier is local |
| `deploy server, unless: ready` | File | 1 | 1 | The argument `unless` keeps its reading |
| `deploy unless (x)` | File | 1 | 2 | Directly after the head: the argument `unless(x)`, or the modifier. It needs the exception of BAREWHEN again, or a reserved word |

#### On master with typed-forms

Two readings. The difference:

```diff
--- before
+++ after
@@ -274,3 +274,3 @@
 HeaderGuard
-    = "when" Expr
+    = ("when" | "unless") Expr
 
```

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `deploy server unless ready` | File |  | 1 | After an argument the modifier is local |
| `deploy server, unless: ready` | File |  | 1 | The argument `unless` keeps its reading |
| `deploy unless (x)` | File |  | 2 | As on master: the argument `unless(x)`, or the modifier |
| `deploy unless {a: 1}` | File |  | 2 | The modifier with a record, or the argument that is a record of the type `unless`. On master with the probe it has one reading |
| `deploy x unless {a: 1}` | File |  | 1 | After an argument the braces belong to the modifier |

### generic-head

Type arguments on the head of an invocation.

#### On master

```diff
--- before
+++ after
@@ -274,3 +274,3 @@
 Head
-    = ROOT ("." ID)*
+    = ROOT ("." ID)* TypeArgs?
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 498 | 133 | 33 | 5043 | 1 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1141, ambiguous 5.
  - ambiguous: `'x [ x ]\n'`
  - ambiguous: `'x [ x , x ]\n'`
  - ambiguous: `'x [ x , x , x ]\n'`
- Corpus of the grammar after: valid 1136, ambiguous 6, generator 148, negative 739.
  - fails: `'x [ x ]\n'`
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `decode [Config]` | File | 1 | 2 | A list as the argument, or type arguments: only a rule about the space, as rule 6, can decide |
| `decode[Config] text` | File | 0 | 1 |  |

#### On master with typed-forms

Two readings. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `decode [Config]` | File |  | 2 | As on master: a list as the argument, or type arguments |
| `decode[Config] text` | File |  | 1 |  |
| `decode[Config] {a: 1}` | File |  | 1 | The braces are the argument: rule 6 asks for a space after the head |

### call-of-value

A call of a value, such as an element of a list.

#### On master

```diff
--- before
+++ after
@@ -557,3 +557,3 @@
 Postfix
-    = Atom ("." ID | "[" Expr "]")*
+    = Atom ("." ID | "[" Expr "]" | CallArgs)*
     | New
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 499 | 132 | 32 | 5102 | 5 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 976, ambiguous 170.
  - ambiguous: `'x x ( )\n'`
  - ambiguous: `'x x ( x )\n'`
  - ambiguous: `'x x ( x , x )\n'`
- Corpus of the grammar after: valid 976, ambiguous 170, generator 148, negative 743.
  - fails: `'$(x ( ))\n'`
  - fails: `'$(x ( collect : x ))\n'`
  - fails: `'$(x ( command : x ))\n'`
  - fails: `'$(x ( concurrency : x ))\n'`
  - fails: `'$(x ( data : x ))\n'`
- Sources of the cases and documents, read with both grammars: same 1646, ambiguous 188, still rejected 195.
  - ambiguous: conformance/syntax/accepted.yaml: generic call and index; conformance/syntax/accepted.yaml: match as the name of a field and of a function; conformance/syntax/comprehensions.yaml: the item can be conditional and nested in a call

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `f[T](x)` | Expr | 1 | 2 | A generic call, or an index and a call |
| `handlers[0](x)` | Expr | 0 | 1 |  |

#### On master with typed-forms

Two readings. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `f[T](x)` | Expr |  | 2 | As on master: a generic call, or an index and a call |
| `handlers[0](x)` | Expr |  | 1 |  |
| `f[T] {a: 1}` | Expr |  | 1 | A typed record of the generic type `f[T]` |
| `f(x) {a: 1}` | Expr |  | 0 |  |

### word-operator

A new operator that is a word, `matches`, without a reserved word.

#### On master

```diff
--- before
+++ after
@@ -545,2 +545,3 @@
     | "not" "in"
+    | "matches"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 499 | 132 | 33 | 5117 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1156, generator 148, negative 743.
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `name matches pattern` | Expr | 0 | 1 |  |
| `matches matches matches` | Expr | 0 | 1 | The word stays a name |
| `f(a, matches: b)` | Expr | 1 | 1 |  |
| `deploy host: a matches: b` | File | 1 | 1 | Two properties, as today. The token after `matches` decides |

#### On master with typed-forms

Local. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `name matches pattern` | Expr |  | 1 |  |
| `matches matches matches` | Expr |  | 1 | The word stays a name |
| `f(a, matches: b)` | Expr |  | 1 |  |
| `deploy host: a matches: b` | File |  | 1 | Two properties, as today |
| `name matches {a: 1}` | Expr |  | 1 | The operator with a record. An operator stands between two expressions, so the braces start no typed record of the type `matches` |
| `matches {a: 1}` | Expr |  | 1 | A typed record of the type `matches` |
| `deploy x matches {a: 1}` | File |  | 1 |  |

### case-guard

A guard after the patterns of a case.

#### On master

```diff
--- before
+++ after
@@ -198,3 +198,3 @@
 Arm
-    = Patterns ":" Value
+    = Patterns ("when" Expr)? ":" Value
 
@@ -483,3 +483,3 @@
 Case
-    = Patterns ":" (CaseBody | Header LineTail)
+    = Patterns ("when" Expr)? ":" (CaseBody | Header LineTail)
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 498 | 132 | 32 | 5243 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1148, generator 148, negative 747.
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `match os:⏎    "linux" when ready: deploy when ready⏎    else:⏎        message "Other"` | File | 0 | 1 |  |
| `values:⏎    tool: match family⏎        "debian" when modern: "apt"⏎        else: "dnf"` | File | 0 | 1 |  |

#### On master with typed-forms

Local. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `match os:⏎    "linux" when ready: deploy when ready⏎    else:⏎        message "Other"` | File |  | 1 |  |
| `values:⏎    tool: match family⏎        "debian" when modern: "apt"⏎        else: "dnf"` | File |  | 1 |  |
| `values:⏎    tool: match family⏎        "debian" when {a: true}.a: Tool {name: "apt"}⏎        else: Tool:⏎            name: "dnf"` | File |  | 1 | A guard with a record, and typed values |

### build-pair

Two selectors of a build condition.

#### On master

```diff
--- before
+++ after
@@ -395,3 +395,3 @@
 Selector
-    = "(" ID ")"
+    = "(" ID ("," ID)* ")"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 498 | 132 | 32 | 5041 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1147, generator 148, negative 745.
- Sources of the cases and documents, read with both grammars: same 1834, accepted 1, still rejected 194.
  - accepted: conformance/syntax/directives.yaml:two selectors (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@build(os, arch): ["linux", "arm64"]⏎exec "make"` | File | 0 | 1 |  |

#### On master with typed-forms

1 rejected sources accepted. The difference is that of the probe on master.

### declaration-directive

A new directive of a declaration, `@deprecated`.

#### On master

```diff
--- before
+++ after
@@ -382,2 +382,6 @@
     | NoLint
+    | Deprecated
+
+Deprecated
+    = "@" "deprecated" ":" (STR | RAW) NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 180 | 502 | 134 | 32 | 5115 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1156, generator 148, negative 749.
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@deprecated: "Use install"⏎param old: string` | File | 0 | 1 |  |

#### On master with typed-forms

Local. The difference is that of the probe on master.

### file-directive

A new directive of the file, `@unit.requires`.

#### On master

```diff
--- before
+++ after
@@ -377,3 +377,3 @@
 UnitDirective
-    = "@" "unit" "." "build" BuildCondition NL
+    = "@" "unit" "." ("build" BuildCondition | "requires" ":" (STR | RAW)) NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 502 | 132 | 32 | 5115 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1156, generator 148, negative 748.
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@unit.requires: ">= 0.2"⏎exec "make"` | File | 0 | 1 |  |

#### On master with typed-forms

Local. The difference is that of the probe on master.

### quoted-selector

A richer static selector, with a part in quotes.

#### On master

```diff
--- before
+++ after
@@ -431,3 +431,3 @@
 LintSelector
-    = "[" QName "]"
+    = "[" ID ("." (ID | STR | RAW))* "]"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 503 | 133 | 32 | 5041 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1150, generator 148, negative 748.
- Sources of the cases and documents, read with both grammars: same 1812, other tree 22, still rejected 195.
  - other tree: conformance/syntax/directives.yaml: a selector with two dots; conformance/syntax/nolint.yaml: a selector after the rules; conformance/syntax/nolint.yaml: spaces of a selector are removed

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@nolint(hardcoded-path)[env."a.b"]: "Vendor path"⏎exec "make"` | File | 0 | 1 |  |

#### On master with typed-forms

22 sources read in another way. The difference is that of the probe on master.

### hook-word

A new hook with one word, `rescue`, that is not reserved.

#### On master

```diff
--- before
+++ after
@@ -342,3 +342,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" "failure" | "always" | "rescue") ":" Suite
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 501 | 132 | 33 | 5116 | 1 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1155, generator 148, negative 745.
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    rescue:⏎        cleanup:⏎            force: true` | File | 1 | 2 | The argument `rescue` with a block of fields, or the steps of the hook |

#### On master with typed-forms

Two readings. The difference is that of the probe on master.

### hook-on-event

A new hook with two words, `on success`.

#### On master

```diff
--- before
+++ after
@@ -342,3 +342,3 @@
 Hook
-    = ("on" "failure" | "always") ":" Suite
+    = ("on" ("failure" | "success") | "always") ":" Suite
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 502 | 132 | 32 | 5115 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1155, generator 148, negative 745.
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `exec "make":⏎    on success:⏎        message "Done"⏎    on: host` | File | 0 | 1 | The second word decides, so the argument `on` keeps its reading and no word is reserved |

#### On master with typed-forms

Local. The difference is that of the probe on master.

### typed-literal

A typed record on one line, `Server {host: "db"}`, as the grammar study added it: a type and braces as an atom, and `when` a name. The candidates of this study take its place.

#### On master

```diff
--- before
+++ after
@@ -574,2 +574,3 @@
     | RecordLiteral
+    | Type RecordLiteral
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 179 | 498 | 132 | 32 | 5041 | 0 |
| After | 179 | 499 | 136 | 34 | 5043 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1146.
- Corpus of the grammar after: valid 1148, generator 148, negative 743.
- Sources of the cases and documents, read with both grammars: same 1834, still rejected 195.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `Server {host: "db"}` | Expr | 0 | 1 |  |
| `list[Server] {host: "db"}` | Expr | 0 | 1 |  |
| `deploy Server {host: "db"}, release: tag` | File | 0 | 1 |  |
| `deploy when {host: "db"}` | File | 1 | 2 | The guard with a record, or the argument `when {...}`. BAREWHEN would have to look for a brace too |

