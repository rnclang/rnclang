# The directive tags: measurements

`tools/grammar_study.py --study design/tags --measure --write` writes this file from [study.yaml](study.yaml) and [results.json](results.json). [The study](../tags.md) explains it. `⏎` stands for a line break in a source.

## Candidates

### tags-directive

The directive `@tags` with its symbols and without a payload, before an invocation, a group and a `match` step, and `@unit.tags` for a file. Advice: adopt.

```diff
--- before
+++ after
@@ -33,4 +33,4 @@
 Step
-    = Directive* (Prefix* Invoke | GroupPrefix* Group)
-    | Build* MatchStep
+    = StepDirective* (Prefix* Invoke | GroupPrefix* Group)
+    | (Build | Tags)* MatchStep
 
@@ -384,2 +384,3 @@
     = "@" "unit" "." "build" BuildCondition NL
+    | "@" "unit" "." "tags" "(" Symbols ")" NL
 
@@ -388,2 +389,9 @@
     | NoLint
+
+StepDirective
+    = Directive
+    | Tags
+
+Tags
+    = "@" "tags" "(" Symbols ")" NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 181 | 495 | 135 | 33 | 4631 | 0 |
| After | 183 | 505 | 140 | 33 | 4705 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1043.
- Corpus of the grammar after: valid 1059, generator 151, negative 764.
- Sources of the cases and documents, read with both grammars: same 1947, still rejected 217.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@tags(patch, security)⏎package.upgrade` | File | 0 | 1 |  |
| `@tags(patch)⏎package.upgrade` | File | 0 | 1 |  |
| `@tags(db-migrate, phase_2,)⏎exec "migrate"` | File | 0 | 1 | A hyphen, an underscore, and a comma after the last symbol, as in `@nolint` |
| `@tags(⏎    patch,⏎    security,⏎)⏎exec "apt-get upgrade --yes"` | File | 0 | 1 | A line break means nothing between the parentheses |
| `@tags(when, match, each, always, never)⏎exec "x"` | File | 0 | 1 | The grammar knows no names of tags: a word of the language and `always` are symbols |
| `## Upgrades every package.⏎@build(os): "linux"⏎@tags(patch)⏎@nolint(exec-prefer-native): "Vendor script"⏎@[title]: "Upgrade"⏎exec "vendor-upgrade"` | File | 0 | 1 | Documentation, directives in any order, prefix properties, the owner |
| `@nolint(exec-prefer-native): "Vendor script"⏎@tags(patch)⏎@build(os): "linux"⏎exec "vendor-upgrade"` | File | 0 | 1 |  |
| `@tags(patch)⏎group "Patch the system":⏎    steps:⏎        package.upgrade⏎⏎        @tags(reboot)⏎        reboot` | File | 0 | 1 |  |
| `@tags(web)⏎@[when]: enabled⏎group "Web":⏎    steps:⏎        exec "x"` | File | 0 | 1 |  |
| `@tags(install)⏎match family as install:⏎    "debian":⏎        exec "apt-get install --yes nginx"⏎    else:⏎        exec "dnf install --assumeyes nginx"` | File | 0 | 1 |  |
| `@build(os): "linux"⏎@tags(install)⏎match family:⏎    "debian":⏎        exec "a"` | File | 0 | 1 |  |
| `match family:⏎    "debian":⏎        @tags(debian)⏎        exec "a"` | File | 0 | 1 | A step of a case |
| `@tags(deploy)⏎sudo.app.deploy "web", release: release` | File | 0 | 1 | A module invocation on a session |
| `@tags(a)⏎exec.read "uname" as u when ready` | File | 0 | 1 |  |
| `@unit.tags(patch)⏎⏎import "./a.rcl"⏎⏎exec "x"` | File | 0 | 1 |  |
| `@unit.build(os): "linux"⏎@unit.tags(patch, security)⏎exec "x"` | File | 0 | 1 |  |
| `@unit.tags(patch)` | File | 0 | 1 | A file of declarations only, as with `@unit.build` |
| `@tags(patch) package.upgrade` | File | 0 | 0 | The directive has a line of its own |
| `@tags("patch", "security")⏎package.upgrade` | File | 0 | 0 | A tag is a symbol, never a string |
| `@tags(patch): "Monthly"⏎package.upgrade` | File | 0 | 0 | No payload |
| `@tags: ["patch"]⏎package.upgrade` | File | 0 | 0 |  |
| `@tags()⏎package.upgrade` | File | 0 | 0 |  |
| `@tags⏎package.upgrade` | File | 0 | 0 |  |
| `@tags(patch security)⏎package.upgrade` | File | 0 | 0 |  |
| `@tags(patch - security)⏎package.upgrade` | File | 0 | 0 | Rule 15 of the scanner: the parts of a symbol touch |
| `@tags(phase-2)⏎package.upgrade` | File | 0 | 0 | A part of a symbol is an identifier: `phase2` and `phase_2` are symbols |
| `@tags(web.config)⏎package.upgrade` | File | 0 | 0 |  |
| `@tags(patch)[cmd]⏎exec "x"` | File | 0 | 0 | No selector: a tag is about the step, not about a property |
| `@[title]: "Upgrade"⏎@tags(patch)⏎exec "vendor-upgrade"` | File | 0 | 0 | Directives stand before the prefix properties (section 3.6) |
| `@tags(patch)⏎import "./patch.rcl" as patch` | File | 0 | 0 |  |
| `@tags(patch)⏎param release: string` | File | 0 | 0 |  |
| `values:⏎    @tags(patch)⏎    root: "/opt"` | File | 0 | 0 |  |
| `@tags(patch)⏎values:⏎    root: "/opt"` | File | 0 | 0 |  |
| `@tags(reload)⏎handler reload:⏎    exec "systemctl reload nginx"` | File | 0 | 0 |  |
| `match family:⏎    @tags(debian)⏎    "debian":⏎        exec "a"` | File | 0 | 0 | A case is no step |
| `exec "x"⏎⏎@tags(patch)⏎output: 1` | File | 0 | 0 |  |
| `values:⏎    items:⏎        @tags(patch)⏎        - 1` | File | 0 | 0 |  |
| `exec "x":⏎    @tags(patch)⏎    workdir: "/"` | File | 0 | 0 |  |
| `exec "x"⏎@tags(patch)` | File | 0 | 0 | A directive needs its owner |
| `import "./a.rcl"⏎⏎@unit.tags(patch)⏎exec "x"` | File | 0 | 0 | A directive of the file stands before the first import |
| `@unit.tags(patch): "x"⏎exec "x"` | File | 0 | 0 |  |
| `@tags(patch)⏎@tags(security)⏎exec "x"` | File | 0 | 1 | Two directives `@tags` before one owner: a constraint after the grammar |
| `@tags(a, a)⏎exec "x"` | File | 0 | 1 | A tag twice: a constraint after the grammar, as for `@nolint(a, a)` |
| `exec "make" as built:⏎    on failure:⏎        @tags(cleanup)⏎        exec "make clean"` | File | 0 | 1 | A step of a hook: the check rejects the directive there |
| `handler reload:⏎    @tags(reload)⏎    exec "systemctl reload nginx"` | File | 0 | 1 | A step of a handler: the check rejects the directive there |
| `values:⏎    tags: ["a", "b"]⏎⏎exec ["echo", tags[0]]` | File | 1 | 1 |  |
| `tags.apply "x", tags: tags` | File | 1 | 1 |  |
| `@[tags]: ["a"]⏎deploy "x"` | File | 1 | 1 | The argument `tags` of a module, as a prefix property |

Bounded search of every derivation of `File` with at most 7 tokens, `Expr` with at most 4 tokens:

- master: 13713 inputs; generator 3, valid 13710.
- candidate: 13713 inputs; generator 3, valid 13710.
- The valid inputs of the two grammars are the same.

Bounded search of every derivation of `Tags` with at most 10 tokens, read as `File` with the tokens `ID` `NL` `EOF` after it:

- candidate: 10 inputs; generator 5, valid 5.
- Master has no production with this name, so it has no search to compare.

Bounded search of every derivation of `UnitDirective` with at most 9 tokens, read as `File` with the tokens `ID` `NL` `EOF` after it:

- master: 81 inputs; valid 81.
- candidate: 83 inputs; valid 83.
- The valid inputs of the two grammars are not the same.

### tags-every-owner

As `tags-directive` for the form, but `@tags` is one more alternative of `Directive`: it stands wherever `@build` and `@nolint` both stand, and not before a `match` step. Advice: reject.

```diff
--- before
+++ after
@@ -388,2 +388,6 @@
     | NoLint
+    | Tags
+
+Tags
+    = "@" "tags" "(" Symbols ")" NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 181 | 495 | 135 | 33 | 4631 | 0 |
| After | 182 | 497 | 137 | 33 | 4705 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1043.
- Corpus of the grammar after: valid 1053, generator 149, negative 759.
- Sources of the cases and documents, read with both grammars: same 1947, still rejected 217.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@tags(patch, security)⏎package.upgrade` | File | 0 | 1 |  |
| `@tags(patch)⏎import "./patch.rcl" as patch` | File | 0 | 1 | A tag before an import: no step |
| `@tags(patch)⏎param release: string` | File | 0 | 1 | A tag before a parameter: no step |
| `values:⏎    @tags(patch)⏎    root: "/opt"` | File | 0 | 1 | A tag before a binding: no step |
| `@tags(install)⏎match family:⏎    "debian":⏎        exec "a"` | File | 0 | 0 | A `match` step takes only `@build` today |

## Candidates by extension

Each cell says what a probe does to the grammar of its column: the grammar of master, or master with one candidate. `local` means that no source and no input of the corpus changes its reading and that no input has two readings. `not applicable` means that the probe was not measured with that candidate.

| Probe | master | tags-directive |
|---|---|---|
| bare-directive | local | local |
| payload-after-tags | local | not applicable |
| build-pair | 1 rejected sources accepted | 1 rejected sources accepted |
| declaration-directive | local | local |
| file-directive | local | local |

## Probes

### bare-directive

A later directive without arguments and without a payload, such as `@manual`.

#### On master

```diff
--- before
+++ after
@@ -388,2 +388,6 @@
     | NoLint
+    | Manual
+
+Manual
+    = "@" "manual" NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 181 | 495 | 135 | 33 | 4631 | 0 |
| After | 182 | 497 | 137 | 33 | 4705 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1043.
- Corpus of the grammar after: valid 1053, generator 149, negative 757.
- Sources of the cases and documents, read with both grammars: same 1947, still rejected 217.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@manual⏎exec "app rollback"` | File | 0 | 1 |  |
| `@manual exec "app rollback"` | File | 0 | 0 |  |

#### On master with tags-directive

Local. The difference is that of the probe on master.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@tags(rollback)⏎@manual⏎exec "app rollback"` | File |  | 1 |  |

### payload-after-tags

A later payload of `@tags`, a reason as in `@nolint`.

#### On master

```diff
--- before
+++ after
@@ -388,2 +388,6 @@
     | NoLint
+    | Reason
+
+Reason
+    = "@" "reason" "(" Symbols ")" (":" StaticString)? NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 181 | 495 | 135 | 33 | 4631 | 0 |
| After | 182 | 499 | 137 | 33 | 4705 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1043.
- Corpus of the grammar after: valid 1055, generator 149, negative 762.
- Sources of the cases and documents, read with both grammars: same 1947, still rejected 217.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@reason(patch): "Monthly"⏎package.upgrade` | File | 0 | 1 |  |
| `@reason(patch)⏎package.upgrade` | File | 0 | 1 | An optional payload has one reading: the colon decides |

### build-pair

Two selectors of a build condition.

#### On master

```diff
--- before
+++ after
@@ -401,3 +401,3 @@
 Selector
-    = "(" ID ")"
+    = "(" ID ("," ID)* ")"
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 181 | 495 | 135 | 33 | 4631 | 0 |
| After | 181 | 495 | 135 | 33 | 4631 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1043.
- Corpus of the grammar after: valid 1044, generator 148, negative 757.
- Sources of the cases and documents, read with both grammars: same 1947, accepted 1, still rejected 216.
  - accepted: conformance/syntax/directives.yaml:two selectors (rejected)

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@build(os, arch): ["linux", "arm64"]⏎exec "make"` | File | 0 | 1 |  |

#### On master with tags-directive

1 rejected sources accepted. The difference is that of the probe on master.

### declaration-directive

A new directive of a declaration, `@deprecated`.

#### On master

```diff
--- before
+++ after
@@ -388,2 +388,6 @@
     | NoLint
+    | Deprecated
+
+Deprecated
+    = "@" "deprecated" ":" (STR | RAW) NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 181 | 495 | 135 | 33 | 4631 | 0 |
| After | 182 | 499 | 137 | 33 | 4705 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1043.
- Corpus of the grammar after: valid 1053, generator 148, negative 761.
- Sources of the cases and documents, read with both grammars: same 1947, still rejected 217.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@deprecated: "Use install"⏎param old: string` | File | 0 | 1 |  |

#### On master with tags-directive

Local. The difference is that of the probe on master.

### file-directive

A new directive of the file, `@unit.requires`.

#### On master

```diff
--- before
+++ after
@@ -383,3 +383,3 @@
 UnitDirective
-    = "@" "unit" "." "build" BuildCondition NL
+    = "@" "unit" "." ("build" BuildCondition | "requires" ":" (STR | RAW)) NL
 
```

| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | Confirmed ambiguities |
|---|---|---|---|---|---|---|
| Before | 181 | 495 | 135 | 33 | 4631 | 0 |
| After | 181 | 499 | 135 | 33 | 4705 | 0 |

- Valid inputs of the corpus of the grammar before, read with the grammar after: valid 1043.
- Corpus of the grammar after: valid 1053, generator 148, negative 760.
- Sources of the cases and documents, read with both grammars: same 1947, still rejected 217.

| Source | Root | Readings before | Readings after | Note |
|---|---|---|---|---|
| `@unit.requires: ">= 0.2"⏎exec "make"` | File | 0 | 1 |  |

#### On master with tags-directive

Local. The difference is that of the probe on master.

