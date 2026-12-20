# The Runcil language

This document is normative. It defines Runcil, language version 1.

[grammar.ebnf](grammar.ebnf) holds the grammar. [values.md](values.md) fixes the details of values that implementations could otherwise decide differently. [diagnostics.yaml](diagnostics.yaml) defines the codes of diagnostics and their positions. The cases in [conformance](../conformance/README.md) test all of them.

## Scope of this part

The text is written in parts. This part is slice 1: one file, parameters of the types `string`, `int` and `bool`, `values` blocks, a few operators, strings with insertions, invocations of operations with a result and an output, command lines, maps as arguments, and the short forms S1 and S2. [operations.md](operations.md) defines the operations of this part, and [contracts/core.yaml](contracts/core.yaml) holds their contracts.

It has these chapters and sections: 3; 4.1, 4.10 and 4.11; 5.7; 6.1 and 6.4; 8.1 to 8.5, 8.8 and 8.10; 10.1 to 10.4; 11.1 and 11.2; 12.1 to 12.6, 12.8 to 12.10, and 12.12; 13.7; 16.1, 16.5 and 16.7 to 16.9; 28.8; 33; 39.

The numbers of chapters and sections follow the GDX specification that Runcil comes from, so that a reference stays valid while the text grows. A number that is missing belongs to a later part. The numbers 19, 20, 32 and 34 to 38 stay free. New chapters start at 39.

A construct of a later part is not in the grammar of this part. An implementation of this part rejects it: with `RCL1101` where the grammar of this part does not have it, and with `RCL2104` where this text says so. The conformance cases of this part assert only results that stay true when later parts are added.

---

# 3. Source files and lexical conventions

## 3.1. Encoding

A source file is UTF-8 text. The name of a scenario file ends in `.rcl`.

A line ends with a line feed, or with a carriage return and a line feed. A carriage return without a line feed after it, a byte that is not valid UTF-8, and U+0000 are the error `RCL1001`. A byte order mark at the start of a file is the error `RCL1007`. [values.md](values.md), section 17, defines lines, columns and positions.

## 3.2. Indentation

Indentation defines blocks.

```rcl
exec "make install":
    workdir: "/opt/app"
    when: enabled
```

- Indentation is made of spaces. A tab in the indentation is the error `RCL1002`, at the tab.
- A block is indented further than the line that opens it. Only a line that ends with a colon opens a block.
- A line that is indented further than the line before it, where no block can start, is the error `RCL1002`, at its first character.
- A line that is indented less returns to the indentation of an enclosing block. A line that returns to no such indentation is the error `RCL1002`, at its first character.
- A block has at least one line. A line that opens a block and is not followed by a line that is indented further is the error `RCL1002`, at the position after its colon.
- Empty lines and lines that hold only a comment do not open, continue or close a block.

The canonical text uses four spaces for each level (section 39.4).

## 3.3. Identifiers

An identifier starts with an ASCII letter or `_`, and goes on with ASCII letters, digits and `_`. Case matters: `name` and `Name` are two identifiers. A hyphen is not part of an identifier.

```rcl
values:
    application: "shop"
    applicationName: "Shop"
    server_01: "web01"
```

Some words have a meaning of their own in some places of the grammar. Section 33.12 lists them. A name that a scenario declares, as a parameter, a value or the result of an operation, is not one of the words that an expression root excludes (section 33.12). Such a name is the error `RCL1205`, at the word.

The words `include`, `slot`, `fill`, `trait` and `use` are reserved for later use. They cannot start a statement, and they cannot be the name of a declaration (`RCL1205`).

## 3.4. Comments

A comment starts with `#` outside a string, and ends at the end of the line.

```rcl
# Install the application.

exec "make install"    # needs root
```

A comment that starts with `##` is a documentation comment. It belongs to the declaration on the next line. Several `##` lines in a row form one comment. A tool can show it, for example as the help text of a parameter.

```rcl
## The directory that holds the releases.
param dir: string
```

The first documentation comment of a file documents the scenario if an empty line follows it.

## 3.5. Line continuation

A line break ends a declaration, a property or an invocation. Inside parentheses and square brackets, line breaks and indentation have no meaning.

```rcl
exec [
    "useradd",
    "--system",
    name,
]
```

There is no continuation with a backslash.

---

# 4. Types

## 4.1. Types of this part

| Type | Values | Literals |
|---|---|---|
| `string` | A sequence of Unicode scalar values | `"text"`, `'text'` |
| `int` | A whole number of 64 bits | `42`, `0o644` |
| `bool` | `true` or `false` | `true`, `false` |
| `list[T]` | A list of values of the type `T` | `["a", "b"]` (section 11.1) |
| `map[T]` | A map from strings to values of the type `T` | A block of fields (section 11.2) |

The result of an operation is a record (section 16.1). Some of its fields can be null, such as `exitCode`: their type is the nullable form `T?` of a type `T`. This part cannot write a nullable type; a contract can. A field of a type of a later part, such as `duration`, is the error `RCL2104` where it is read, at the name of the field.

A parameter has the type `string`, `int` or `bool`. Another name of a type is the error `RCL2005`, at the name, and `list` or `map` without a type argument is `RCL2305`, at the name. A list comes from a list display and from the result of an operation. A map is written only as an argument (section 11.2). A contract can declare an argument of the type `list[string]`, `list[int]` or `map[string]`.

The grammar also reads a float such as `1.5`, a duration such as `30s`, and `null`. Their types belong to a later part. In this part such a literal is the error `RCL2104`, at the literal.

[values.md](values.md), sections 2, 3 and 7, defines the values of these types exactly. A string counts code points. An integer literal outside the range of `int` is the error `RCL2308`.

## 4.10. Assignability

A value of the type `T` can stand where the type `U` is expected if `T` and `U` are the same type. In this part there is no other case. A value that cannot stand where it stands is the error `RCL2301`, at the value, or at its innermost part that does not fit.

## 4.11. Expected types and common types

A place that knows the type it needs gives this expected type to its expression: the default of a parameter, an argument of an operation, the guard, the description, an `output` with a type, and an operand of `and`, `or` and `not`.

The expected type passes into parentheses and into a list display: for an expected `list[E]`, every element gets the expected type `E`. An operator passes it on to no operand, with one exception: for `a == b` and `a != b`, an operand whose own type is unknown, such as `[]`, gets the type of the other operand.

Without an expected type, the elements of a list display must have a common type. In this part the common type of two types is the type itself if they are the same, and there is none otherwise. An element that has no common type with the elements before it is the error `RCL2301`, at the element.

`[]` without an expected type is the error `RCL2307`, at the `[`.

---

# 5. Presence

## 5.7. Presence in the checker

A field of a record can be optional: it can be missing. In this part the optional fields are the fields of the result of an operation that section 16.9 names.

A value that can be missing, used where a value is required, is the error `RCL2303`, at the expression that can be missing. Every place of this part requires a present value: an operand, an insertion, an element of a list, an argument, a property, a value of a `values` block and an output.

A value that can be null, used where a value is required, is the error `RCL2304`, at the expression. In this part a value can be null if it is a field of a result whose contract says so, such as `exitCode` of a process. `==` and `!=` accept such a value (section 8.8).

---

# 6. Parameters

## 6.1. Parameter declarations

```rcl
param application: string
param port: int = 8080
param restart: bool = false
```

A scenario accepts only the inputs that it declares. Parameters come before every other statement of the file.

- A parameter without a default is required.
- A parameter with a default can be left out. Its value is then the default.
- The default is a constant expression (section 8.10) of the type of the parameter.

A default that names a parameter is a computed default, which belongs to a later part. An implementation of this part reports it as `RCL2104`, at the name. A default that names a value or a result is the error `RCL2009`, at the name.

A parameter cannot be optional without a default: `param x?: string` is the error `RCL1101`, at the `?`.

Every parameter of the entry scenario is an option of its command line, such as `--config-dir` for `configDir` ([tool.md](tool.md), section "Options"). Two parameters with the same option are the error `RCL2210`, at the name of the second. So is a parameter whose option is an option of a program, such as `param verbose: bool`, and a parameter whose name starts or ends with `_` or holds `__`, which gives no valid option.

## 6.4. Arguments and parameters

Two records are predeclared in every scenario.

| Name | Holds |
|---|---|
| `args` | The arguments that the caller supplied, before defaults. A field of a parameter with a default can be missing |
| `params` | The values of all parameters, after defaults |

The name of a parameter stands for its field in `params`. These two lines say the same:

```rcl
message application
message params.application
```

---

# 8. Values and expressions

## 8.1. Computed values

A `values` block binds names to values.

```rcl
param application: string

values:
    root: "/opt/$application"
    config: "$root/config.yaml"
```

- Every value is immutable.
- A key of the block is an identifier, the name that it declares. A key in quotes is the error `RCL1101`, at the opening quote.
- A value of a block can use the other values of the same block, in any order of the source. A cycle is the error `RCL2008`, at the name of the first value in the source that is part of the cycle.
- A name is declared once. A second declaration of a name of the scenario is the error `RCL2006`, at the second name.

The short form `values: root: "/opt/app", config: "/etc/app"` holds the same block on one line (section 39.3).

## 8.2. Values between operations

A `values` block can stand at any place of the sequence of steps.

```rcl
exec "git rev-parse HEAD" as git

values:
    revision: git.stdout

message "Revision: $revision"
```

A value can use parameters, `args`, `params`, values of earlier blocks, values of its own block, and the results of operations that stand before the block. A name that is bound after the block, such as the result of a later operation, is the error `RCL2009`, at the name.

A block is evaluated when the run reaches it. Its values are published together.

## 8.3. Operator precedence

From the highest to the lowest:

| Operators | Meaning |
|---|---|
| `()` `.` | Grouping and field access |
| `+` | Addition and concatenation |
| `==` `!=` | Comparison |
| `not` | Logical negation |
| `and` | Logical conjunction |
| `or` | Logical disjunction |

`+`, `and` and `or` associate to the left. `==` and `!=` share one level and do not associate: `a == b == c` is the error `RCL1101`, at the second operator.

## 8.4. Boolean semantics

A condition has the type `bool`. There is no conversion of other types to truth values. An operand of `and`, `or` and `not`, a guard, or another condition of another type is the error `RCL2301`, at the expression.

`and` and `or` evaluate their right operand only if the left one does not decide the result.

Operands are evaluated from left to right, each of them once. The first error ends the evaluation of the expression.

## 8.5. Arithmetic

| Expression | Left | Right | Result |
|---|---|---|---|
| `a + b` | `int` | `int` | `int`, the sum |
| `a + b` | `string` | `string` | `string`, `b` appended to `a` |

Other operand types are the error `RCL2306`, at the operator. A sum outside the range of `int` is the error `RCL4001` ([values.md](values.md), section 3).

## 8.8. Equality

`a == b` and `a != b` have the type `bool`. Both operands have the same type, or one of them has the nullable form of the type of the other, such as `int?` and `int`. Other combinations, such as an `int` with a `string`, are the error `RCL2306`, at the operator.

| Type | Two values are equal when |
|---|---|
| `int`, `bool` | They are the same number or truth value |
| `string` | They have the same code points. No normalization takes place |
| `list[T]` | They have the same length and equal elements at every index |
| `T?` | Both are null, or neither is and the values are equal |

## 8.10. Constant expressions

A constant expression is a literal, or an operator or a list display applied to constant expressions only. It contains no name.

The checker evaluates every constant expression that is not part of a larger one. If the evaluation fails, the checker reports the error of the evaluation with its own code, such as `RCL4001`. In a constant expression the rules of evaluation hold: `false and x` does not evaluate `x`.

---

# 10. Strings

## 10.1. String forms

| Form | Insertions | Escapes |
|---|---|---|
| `"..."` | Yes | Yes |
| `'...'` | No | A doubled apostrophe |

A string literal stands on one line.

## 10.2. Quoted strings

```rcl
message "Hello, $name!"
message "Line one\nLine two"
message "Price: 5 $$"
```

| Sequence | Meaning |
|---|---|
| `\\` | Backslash |
| `\"` | Double quote |
| `\n` | Line feed |
| `\r` | Carriage return |
| `\t` | Tab |
| `\uXXXX` | A UTF-16 code unit, with four hexadecimal digits |
| `$$` | Dollar sign |

Another character after a backslash is the error `RCL1004`, at the backslash. Two `\u` escapes that form a surrogate pair give one character. Half of a pair is the error `RCL1004`, at its backslash.

A string without its closing quote on the same line is the error `RCL1004`, at the opening quote.

## 10.3. Literal strings

```rcl
message 'Hello, $name'
message 'C:\Users\admin'
message 'It''s a literal string'
```

Backslashes and dollar signs have no special meaning. Two apostrophes stand for one.

## 10.4. Insertions

A quoted string can insert values.

| Form | Inserts |
|---|---|
| `$name` | The value of the name. The name is one identifier |
| `$(expression)` | The value of the expression |
| `$$` | A dollar sign, and nothing is inserted |

```rcl
message "Configuration: $name.conf"
message "Version: $(check.stdout)"
```

`$name.conf` inserts `name` and keeps `.conf` as text. A field is inserted with `$(...)`.

| Source | Result for `name` = `"web01"` |
|---|---|
| `"$name"` | `web01` |
| `"$$name"` | `$name` |
| `"$$$name"` | `$web01` |
| `'$name'` | `$name` |

- A `$` that is not followed by a letter, `_`, `(` or `$` is the error `RCL1005`, at the dollar sign.
- `$(` must be closed on the line where it starts. Otherwise the string is not closed: `RCL1004`, at its opening quote.
- The inserted value is a `string`, an `int` or a `bool`. A value of another type is the error `RCL2301`, at the expression: for `$name`, at the name. A value that can be missing is `RCL2303`, and one that can be null is `RCL2304`, at the same position.
- The text of an inserted value is the text that [values.md](values.md), section 9, gives: a string itself, an integer in decimal digits with `-` for a negative number, and `true` or `false`.
- Every insertion is evaluated once, from left to right.

In a command line the value of an insertion is not part of a text. It becomes a word of the command (section 12.10).

---

# 11. Collections

## 11.1. Lists

A list display writes a list in square brackets. A comma after the last element is allowed.

```rcl
exec ["systemctl", "restart", unit]
```

The elements have a common type, or get the expected type (section 4.11). Elements are evaluated from left to right.

## 11.2. Maps

A map has keys that are strings, and values of one type. In this part a map is written only as the value of an argument whose type is a map: a block of fields under the name of the argument.

```rcl
exec "make install":
    env:
        PREFIX: "/opt/app"
        JOBS: "4"
        "app.mode": "production"
```

- A field is a key, a colon and a value. The key is an identifier, or a string literal in double or in single quotes. An identifier is the key of the entry as a string. A string literal is the key as its value, so a key can hold characters that an identifier cannot, such as a dot or a hyphen: `"my.var": "1"`.
- A key in double quotes inserts no value: `$name` and `$(…)` in a key are the error `RCL1204`, at the opening quote. `$$` is a dollar sign, as in every quoted string.
- For an argument of the type `map[E]`, every value has the expected type `E`.
- The values are evaluated in the order of the source. The order of the entries of the map is the order of its keys ([values.md](values.md), section 8.2).
- A key that occurs twice in one block is the error `RCL2204`, at the second key. An identifier and a string literal with the same text are the same key: `JOBS` and `"JOBS"`.
- A block of fields in the place of an argument whose type is not a map is the error `RCL2301`, at its first key.
- A block of fields can also stand on the line of its name: `env: PREFIX: "/opt/app", JOBS: "4"` (section 39.3). It cannot stand on the line of the head of the invocation.

A block has at least one field, so an empty map has no literal in this part. An argument that is not bound has its default.

---

# 12. Operations

## 12.1. General form

```rcl
exec "make install" as build:
    workdir: "/opt/app"
```

An invocation is a head, an optional primary argument, an optional name after `as`, and optional properties. The head names an operation. The contract of the operation decides which arguments it takes and which of them are required.

The primary argument is separated from the head by at least one space.

## 12.2. Anonymous invocations

```rcl
message "Hello"

exec ["uname", "-a"]
```

## 12.3. Named invocations

```rcl
exec ["uname", "-r"] as kernel

message kernel.stdout
```

`as` binds the result of the operation to a name (section 16). The name is declared in the scope of the scenario.

## 12.4. Named and primary arguments

An operation can have a primary argument. The value after the head binds it.

```rcl
exec ["make", "install"]:
    workdir: "/opt/app"
```

The primary argument of `exec` is `cmd`. The same invocation with a named argument:

```rcl
exec:
    cmd: ["make", "install"]
    workdir: "/opt/app"
```

## 12.5. Structural properties

The block of an invocation holds arguments and structural properties. A structural property belongs to the language, not to the contract of the operation. This part has three:

| Property | Meaning |
|---|---|
| `when` | The guard: the operation runs only if it is true |
| `description` | What the operation does, in words (section 12.8) |
| `output` | The published output of the operation (section 16.5) |

A later part adds `each`, `concurrency`, `maxFailures`, `sensitive`, `using`, `always`, `policy`, `notify`, `args` and `outputs`. These words are never names of arguments in the block (section 33.12).

Each structural property occurs at most once. A second one is the error `RCL1201`, at the second.

`when`, `description` and `output` can also stand on the line of the head (section 39.3). On the line, `output` has no type.

The guard is evaluated first. If it is false, the operation is skipped: it does not run, and its other properties are not evaluated.

## 12.6. Environment variables

`env` of `exec` is a map of the type `map[string]`. Its entries are added to the environment of the process, and an entry replaces a variable with the same name (operations.md, section 3.2).

```rcl
param environment: string

exec ["deploy", "--all"]:
    env:
        APP_ENV: environment
        LOG_LEVEL: "info"
```

## 12.8. Descriptions

An operation can say what it does, for the person who watches the run.

```rcl
exec ["apt-get", "install", "--yes", name]:
    description: "Installing $name"
```

The short form with a caption says the same (section 39.2):

```rcl
"Installing $name"
exec ["apt-get", "install", "--yes", name]
```

- The value is an expression of the type `string`.
- It can use what the arguments of the operation can use. It cannot use `result` (`RCL2009`).
- It is evaluated once, after the guard was found true and before the arguments. If the guard is false, it is not evaluated.
- If its evaluation fails, the operation fails and does not start.

The engine reports the description in the events of the operation. How a tool shows an operation without a description is not defined by the language.

## 12.9. Binding and checking an invocation

An invocation is bound to the contract of its operation. Every argument is checked on its own, so one invocation can have several diagnostics.

| Situation | Code | Position |
|---|---|---|
| The head names no operation | `RCL2004` | See below |
| The invocation has a primary argument, and the operation has no primary parameter | `RCL2201` | The primary argument |
| A name is no argument of the operation | `RCL2202` | The name |
| A required argument is not bound | `RCL2203` | The first name of the head |
| An argument is bound twice: by two properties, or by the primary argument and by its name | `RCL2204` | The second binding |
| A value does not fit the type of its argument | `RCL2301` | The value, or its innermost part that does not fit |
| A value can be missing | `RCL2303` | The value |
| A constant value is outside the limits of the contract | `RCL4005` | The value |

The rows do not exclude each other. An invocation with a primary argument that its operation cannot take, and with a required argument that is not bound, has both `RCL2201` and `RCL2203`. The second stands at the head and is therefore the first.

A contract can limit an argument with `enum`, `minimum`, `maximum` and `minItems`. The checker tests a constant value against them. A computed value is tested when the operation is about to start. The operation then fails with the same code at the same position, and does not start.

The position of `RCL2004` is the first part of the head with which the head is no longer the beginning of the name of an operation: `foo` in `foo.bar`, in `fs.foo` and in `exec.foo`. A head that is only the beginning of a name, such as `fs` alone, has the position of its first part.

## 12.10. Command lines

A program and its arguments can be written as one line of text.

```rcl
param archive: string

exec "curl -sS -T $archive ftp://backup.example.com/incoming/"
```

This is the same operation as the list:

```rcl
param archive: string

exec ["curl", "-sS", "-T", archive, "ftp://backup.example.com/incoming/"]
```

A command line is a string literal in the place of an argument whose contract allows one: the key `literal` with the value `command` ([contracts/README.md](contracts/README.md)). `cmd` of `exec` is such an argument. The checker splits the literal into words, and the words are the elements of the list. No shell reads the line, neither during the check nor during the run.

The literal can be in double or in single quotes (section 10.1). It is the whole value of the argument: the primary argument, or the value after the name of the argument. Every other expression of the type `string` is an ordinary value in this place, and it does not fit the type of the argument (`RCL2301`). That holds for a name, for a string in parentheses and for two strings that are joined with `+`.

```rcl
exec as build:
    cmd: "make --jobs 4 install"
    workdir: "/opt/app"
```

### Words

The rules work on the text of the literal after its escapes (section 10.2), with its insertions. In a string in double quotes, `\"` is a quote of the command line, and `$$` is a dollar sign. In a string in single quotes, `''` is a quote of the command line.

| In the text | Meaning |
|---|---|
| White space outside quotes ([values.md](values.md), section 2.3) | Ends a word. White space at the start, at the end, or after other white space gives no word |
| `'` or `"` outside quotes | Opens quotes. The next character of the same kind closes them. The text between them belongs to the word as it is, with its white space and with quotes of the other kind. The two quotes themselves do not belong to the word |
| `$name` or `$(expression)` | An insertion. The text of its value (section 10.4) belongs to the word |
| Every other character | Belongs to the word |

A word holds everything between two ends: characters, quoted parts and insertions, in any mix. `--label='release candidate'` is one word, and so is `$dir/app.log`. A pair of quotes with nothing between them and nothing next to it is an empty word.

### Insertions

The value of an insertion is never searched for white space or quotes. A value with spaces, with quotes or with a `;` is one argument of the program, or a part of one.

```rcl
param note: string = "Fix the build; see 'notes'"

exec "git commit --message $note"
```

The program `git` gets three arguments: `commit`, `--message` and the note.

- An insertion that is a word by itself gives a word also when its value is empty.
- An insertion works between quotes as it works outside.
- An insertion of the type `list[string]` gives one word for every element, in their order, and no word for an empty list. It must be a word by itself: outside quotes, with white space or an end of the literal on each side (`RCL2503`).
- A dollar sign that the literal holds as a character, `$$` in double quotes or `$` in single quotes, is no insertion. It is a character of the command line, and the next table decides if it may stand where it stands.

```rcl
values:
    packages: ["nginx", "curl"]

exec "apt-get install --yes $packages"
```

### Characters of a shell

Some characters do something in a shell and nothing here. A line must not look as if it did more than it does, so these characters are errors in the places where a shell would act on them (`RCL2502`).

| Characters | Outside quotes | Between `"` | Between `'` |
|---|---|---|---|
| `\|` `&` `;` `<` `>` `(` `)` | Error | Plain | Plain |
| `$` `` ` `` `\` | Error | Error | Plain |

A pipeline, a redirection or a variable of the environment needs a shell, which a later part provides. To give one of these characters to the program, write it between `'`.

```rcl
exec "grep --count '^root:' /etc/passwd"

exec "find /var/log -name '*.log' -exec gzip {} ';'"
```

A pattern such as `*.log` and a `~` are plain characters everywhere. Nothing expands them (operations.md, section 2).

### Diagnostics of a command line

| Situation | Code | Position |
|---|---|---|
| A quote is not closed | `RCL2501` | The quote |
| A character of a shell where the table above has an error | `RCL2502` | The character |
| A list that is not a word by itself | `RCL2503` | The dollar sign of the insertion |
| An insertion whose type is neither `string`, `int`, `bool` nor `list[string]`, or whose value can be null or missing | As in every string (section 10.4) | The expression |
| No word at all, or a first word that is empty | `RCL4005` | The literal |

A character that an escape gives has the position of the first character of the escape: `\"` at its backslash, `$$` at its first dollar sign, `''` at its first apostrophe. The position of a literal is its opening quote.

The words follow the rules of the argument. For `cmd` there is at least one word, and the first word is not empty (operations.md, section 3.1). The checker tests the words that have no insertion. A word with an insertion is tested when the operation is about to start, like every computed value (section 12.9).

The plan holds the words, not the literal: each word as the sequence of its pieces of text and its insertions. An implementation never splits a line while a scenario runs.

### Grammar

[grammar.ebnf](grammar.ebnf) gives the form of the text of a command line, from the production `CommandLine` on. The productions read the text of the literal after its escapes. An insertion of the literal is one item of that text, `LineInsertion`, and not its characters.

| Production | Holds |
|---|---|
| `Blank` | A character of white space |
| `Plain` | A character that is not white space, not a quote, and none of the ten characters of a shell (`ShellCharacter`) |
| `InSingle` | A character other than `'` |
| `InDouble` | A character other than `"`, `$`, `` ` `` and `\` |

A text that does not match `CommandLine` has an error of the table above: a quote that is not closed, or a character of a shell.

## 12.12. The target

An operation without a session works on the target. The target of the entry scenario is the machine that runs the program. In this part no operation names a session, so every operation works on that machine.

In this part the target is a session of the type `local`, the default of the interface `host` ([contracts/core.yaml](contracts/core.yaml)). An operation of `host`, such as `exec`, works on it. `message` belongs to no interface and needs no session.

The check takes the profile of the target as an input ([profiles/README.md](profiles/README.md)). An invocation of an operation that the profile does not provide, or of an operation of `host` when the profile does not provide the session type `local`, is the error `RCL2104`, at the first word of the head.

---

# 13. Scenarios

## 13.7. The output of a scenario

A scenario can declare an output, after all its steps.

```rcl
exec "git rev-parse HEAD" as git

output: git.stdout
```

The output is a value of any type of section 4.1. An optional type stands before it: `output: string = git.stdout`. The value must be present (`RCL2303`).

A tool prints the output when the run succeeds ([tool.md](tool.md)). A scenario without an output has none.

---

# 16. Results

## 16.1. Common result fields

The result of an operation is a record. Every result has the common fields that operations.md, section 1, defines, such as `succeeded`, `failed`, `skipped` and `changed`. A contract adds the fields of its operation, such as `stdout`, `stderr` and `exitCode` of `exec`.

## 16.5. Single output

```rcl
exec "nproc" as cpus:
    output: result.stdout
```

An optional type stands before the value: `output: string = result.stdout`. The value must be present (`RCL2303`).

`output` without a type can also stand on the line of the head: `exec "nproc" as cpus: output: result.text` (section 39.3).

## 16.7. The result binding

`result` is the result of the operation itself. It can be used only in the `output` of the operation. Anywhere else it is the error `RCL2009`, at the name.

The field `output` of a result holds the output of the operation, if it has one.

## 16.8. Publication rules

The output is published after it has been evaluated. A failed or a skipped operation has no output.

## 16.9. Result fields in the checker

`output`, and the result fields that the contract marks as optional, are optional fields of the result. All other fields are always present.

The checker treats the optional fields of a result `x` as present in these places:

| Place | Present |
|---|---|
| A step that follows the operation in the same sequence, if the operation has no guard, and the output of the scenario | The optional fields of `x` |
| `output` of the operation itself | The optional fields of `result` |

Everywhere else they can be missing. This holds after an operation with a guard: it may have been skipped. A `values` block between two steps changes nothing: a step after it still follows the operation.

A result has the field `output` only if its operation has an output. Reading `output` of another result is the error `RCL2002`, at the name of the field.

---

# 28. Names

## 28.8. Name spaces

A name is looked up in the name space that its place selects.

| Name space | Holds | Used |
|---|---|---|
| Values | Parameters, values, results, and the predeclared `args`, `params` and `result` | In expressions |
| Types | `string`, `int`, `bool`, `list` and `map` | Where the grammar has `Type` |
| Operations | The operations of the contracts | As the head of an invocation |

Names in different name spaces do not collide.

- A name that is declared twice in the scenario is the error `RCL2006`, at the second declaration.
- The predeclared names belong to the scenario: `param args: string` is `RCL2006`.
- A name that is not declared is the error `RCL2001`, at the name. A type that is not declared is `RCL2005`.

---

# 33. Grammar

[grammar.ebnf](grammar.ebnf) is the grammar of this part. It decides where this text and the grammar differ on syntax. This chapter explains its notation and the rules that productions cannot express.

## 33.1. Notation

| Notation | Meaning |
|---|---|
| `A B` | Sequence |
| `A \| B` | Alternative |
| `A?` | Optional |
| `A*` | Zero or more |
| `A+` | One or more |
| `(A)` | Grouping |
| `A - B` | An `A` that is not a `B` |
| `"text"` | The characters, or a token with this text |
| `"a"…"z"` | A character in this range |
| `U+0022` | The character with this code point |
| `(* text *)` | A comment |

A production is a name, then `=` and its definition, indented on the following lines. Names that are written in upper case, such as `ID` and `STR`, are tokens. The productions from `ID` to the end define the characters of tokens. Between tokens stand spaces and comments, which the grammar does not show.

The grammar describes the syntax only. The check decides if a construct that the syntax accepts is valid.

## 33.12. Contextual token classes

Some identifiers have a meaning of their own in some places. `ROOT`, `VAR`, `TID` and `ArgKey` are the identifiers that may stand in such a place:

| Class | Place | Excludes |
|---|---|---|
| `ROOT` | The first word of the head of an invocation | The words of `VarWord` and `RootWord` |
| `VAR` | The first word of a name in an expression | The words of `VarWord` |
| `TID` | A type | The words of `VarWord` and `TypeWord` |
| `ArgKey` | The name of an argument in the block or on the line of an invocation | The words of `PropertyWord` |

The grammar lists the words. The lists hold the words of the whole language, also those whose constructs belong to a later part, so that a scenario of this part keeps its meaning when the parts are added.

Outside these places the words are ordinary identifiers: `when` is a valid name of a value, and `stdout` a field of a result.

## 33.13. Tokens that the scanner makes

| Token | Definition |
|---|---|
| `NL` | The end of a logical line |
| `IN` | The start of a block: a line indented further than the line before |
| `OUT` | The end of a block: a line indented less, or the end of the file |
| `EOF` | The end of the file |
| `NonNewline` | A Unicode scalar value other than a carriage return and a line feed |
| `StringCharacter` | A `NonNewline` other than `"`, `\` and `$` |
| `RawCharacter` | A `NonNewline` other than `'` |

The position of a token is the position of its first character. `NL` stands at the end of its line: the position after the last character of the line that is neither a space nor part of a comment. `OUT` stands at the first character of the line that is indented less, or at `EOF`. `EOF` stands at column 1 of the line after the last one.

`RCL1101` stands at the first token that cannot continue the source. Two cases are `RCL1002` instead, because the indentation is wrong rather than a token: an `IN` that the grammar does not accept (section 3.2: at the first character of its line), and a missing `IN` where the grammar requires one (at the position after the colon that opens the block).

An error of the scanner, such as `RCL1003`, stands where the scanner cannot make the next token. If the tokens before that place already cannot continue the source, the error at that earlier token comes first. Otherwise the error of the scanner does: `a:` followed by a line that is indented with a tab is `RCL1002` at the tab, not a block without lines.

## 33.14. Lexical processing requirements

The scanner:

1. Recognizes `==`, `!=` and `$$` before their prefixes.
2. Recognizes a duration before a number.
3. Rejects a number that is directly followed by a letter, a digit or `_` that is not part of it: `RCL1003`, at the start of the number. So are `5min`, `1h30` and `0o78`.
4. Rejects a decimal integer with a leading zero, such as `0644`: `RCL1003`, at the start of the number. It means 420 in some languages and 644 in others. The octal form is `0o644`.
5. Ignores line breaks and indentation inside parentheses and square brackets. A bracket without a partner is the error `RCL1008`, at the bracket; a bracket that is not closed at the end of the file is such a bracket.
6. Requires at least one space between the head of an invocation and its primary argument.
7. Reads an insertion `$(…)` with the ordinary rules of expressions, including nested strings. An insertion is closed on its line.
8. Emits a final `NL` if the file does not end with a line break, and the remaining `OUT` tokens before `EOF`.
9. Reads the operators of later parts as tokens: `-`, `*`, `/`, `%`, `<`, `<=`, `>`, `>=`, `?`, `??`, `|` and `|>`. The grammar of this part uses none of them, so each is `RCL1101` where it stands.
10. Rejects a character that starts no token, such as `{`: `RCL1007`, at the character. A tab outside the indentation, a string and a comment is such a character.

A comment on its own line belongs to the innermost block that it is indented for.

## 33.15. Constraints beyond the grammar

The syntax stage checks these constraints after the grammar.

| Construct | Constraint | Code and position |
|---|---|---|
| Invocation | `when`, `description` and `output` at most once each, in the block and on the line together | `RCL1201`, at the second |
| Caption | The next line of the source that is not a comment line holds an invocation | `RCL1202`, at the opening quote of the caption |
| Caption | The invocation has no `description` | `RCL1203`, at the word `description` |
| Key of a block of fields | A string literal has no insertion of a value | `RCL1204`, at the opening quote |
| Declared name | Not a word of `VarWord`, nor a reserved word of section 3.3 | `RCL1205`, at the name |

A word that the grammar reads as a structural property never falls back to the name of an argument.

---

# 39. Short forms

## 39.1. Rules for a short form

1. A short form has one canonical form, and this chapter gives it. The checker turns the short form into the canonical form before anything else looks at it. The plan, a dry run, the events and the record of a run hold the canonical form only.
2. A short form adds no meaning. If the canonical form is an error, the short form is the same error, at the position of the short form.

Each short form says which of the two forms the formatter prints. The answer depends on the text alone, never on a setting. A later document, `format.md`, will hold these rules together with the rest of the canonical text.

## 39.2. S1: A caption is the description

```rcl
# Canonical
exec "systemctl restart nginx":
    description: "Restarting the web server"

# Short
"Restarting the web server"
exec "systemctl restart nginx"
```

- A caption is a line that holds one string literal, in double or in single quotes, in the place of a step. It can have insertions: `"Restarting $unit"`.
- The caption is the description of the invocation on the next line of the source that is not a comment line. Comment lines between a caption and its invocation do not separate the two. An empty line does.
- A caption without such an invocation is the error `RCL1202`, at its opening quote: a caption before a `values` block, before the output of the scenario, before another caption, at the end of the file, and a caption that an empty line separates from its invocation.
- An invocation with a caption and a `description` is the error `RCL1203`, at the word `description`.

Canonical form: the property `description` with the literal as its value, as the first property of the invocation.

Formatter: prints a caption when the description is a string literal. A description that is another expression stays a property. The caption has the indentation of the head. A comment line between a caption and its invocation stays where it is.

## 39.3. S2: Properties on the line of the head

```rcl
# Canonical
exec "systemctl daemon-reload":
    when: changed
    workdir: "/"

# Short
exec "systemctl daemon-reload": when: changed, workdir: "/"
```

- After the colon of a head, properties can follow on the same line, separated by commas. The line ends the invocation: a line indented further after it is the error `RCL1002`.
- A property on the line is an argument, `when`, `description`, or `output` without a type. Its value is an expression: `exec "nproc" as cpus: output: result.text`.
- `output` with a type, `output: string = result.text`, is written in a block. On the line it is the error `RCL1101`, at the `=`.
- An argument whose value is a block of fields, such as `env`, cannot stand on the line. An invocation with one is written as a block.
- A block of fields takes the same form on the line of its name: `values: a: 1, b: 2`, and `env: A: "1", B: "2"` in the block of an invocation (section 11.2). A block of fields on a line cannot hold another one.

Canonical form: one property on each line, in the order of the source.

Formatter:

- It prints an invocation on one line when it has at most three properties, each of them can stand on the line, and the line is at most 100 columns long. Otherwise it prints the block form. A description that the formatter prints as a caption is not a property here. `output` without a type counts as a property. An invocation whose `output` has a type is printed as a block.
- It prints a `values` block on one line when it has one to three entries, each of them can stand on the line, and the line is at most 100 columns long. Otherwise it prints the block form.
- It prints a block of fields of an argument on one line when it has two or three entries, each of them can stand on the line, and the line is at most 100 columns long. Otherwise it prints the block form, also for a block with one entry.
- A block that holds a comment line is always printed as a block: the comment keeps its line (section 39.4).
- A property or an entry can stand on the line if its value is an expression that stands on one line in the canonical text.
- It never changes the order of properties.

## 39.4. The canonical text

The formatter prints every source in one canonical text. Until `format.md` exists, these rules hold, and the cases of the stage `syntax` depend on no other rule:

- A block is indented by four spaces more than the line that opens it.
- One space separates the head of an invocation, its primary argument, `as` and the name after it. One space follows a colon and a comma. One space stands on each side of `=`, `==`, `!=`, `+`, `and` and `or`, and after `not`. No space stands inside parentheses and square brackets, before a colon, a comma or a `.`, or after a `.`.
- A line has no spaces at its end. A line break is a line feed. The file ends with one line feed.
- Empty lines at the start and at the end of the file are removed. Several empty lines in a row become one.
- A comment on its own line keeps its line, with the indentation of its block.
- Literals and the order of declarations, steps and properties never change.
