# The Runcil language

This document is normative. It defines Runcil, language version 1.

[grammar.ebnf](grammar.ebnf) holds the grammar. [values.md](values.md) fixes the details of values that implementations could otherwise decide differently. [diagnostics.yaml](diagnostics.yaml) defines the codes of diagnostics and their positions. The cases in [conformance](../conformance/README.md) test all of them.

## Scope of this part

The text is written in parts. This part has scenarios with local imports, module invocations and forwarding, parameters with their markers and record types, `values` blocks, the types and expressions of the language, pipelines, function calls, collections, strings with insertions, block literals, conversion and external data, templates with their files, files of the project, invocations of operations with a result and an output, command lines, shell scripts, guards, repetition, groups, `match` steps, policies, secrets and sensitive values, sessions, the target and lost connections, network operations and streams, hooks and handlers, operations that a file declares, the short forms of chapter 39, and the annotations of chapter 40. [operations.md](operations.md) defines the operations of this part, and [contracts/core.yaml](contracts/core.yaml) holds their contracts. [contracts/functions.yaml](contracts/functions.yaml) holds the contracts of the standard functions. [sessions.md](sessions.md) defines sessions and [contracts/ssh.yaml](contracts/ssh.yaml) the session type `ssh`. [network.md](network.md) defines the network operations and streams, and [contracts/net.yaml](contracts/net.yaml) holds the contracts of the network operations. [execution.md](execution.md) defines how the steps run.

It has these chapters and sections: 3; 4 to 11; 12.1 to 12.6, 12.8 to 12.12; 13 to 18; 21; 22; 23; 24; 25; 26; 27; 28.8; 33; 39; 40; and appendix A.

The numbers of chapters and sections follow the GDX specification that Runcil comes from, so that a reference stays valid while the text grows. A number that is missing belongs to a later part. The numbers 19, 20, 32 and 34 to 38 stay free. New chapters start at 39.

A construct of a later part is not in the grammar of this part, and an implementation of this part rejects it: with `RCL1101` where the grammar of this part does not have it, and with `RCL2104` where this text says so. The conformance cases of this part assert only results that stay true when later parts are added. A case that needs a later part says so in a comment of its file.

Some rules of this part name constructs of later parts, because they hold for them too: packages, and operations such as `package`. A section number in such a rule points to the later part, and an example that uses such a construct shows a scenario of the whole language.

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
- A block is indented further than the logical line that opens it. The grammar decides whether that line admits or requires a block: look for `NL IN` after the construct in [grammar.ebnf](grammar.ebnf). A colon opens declaration, invocation and field blocks, a typed block after its type (section 4.4), and the settings of a session after its type (section 25.2). `collect` and a value `match` continue after their head, and a typed output can continue after `=`. These lines need no final colon. A list dash can introduce a value block; its first field may stand on the dash line (section 11.3).
- A line that is indented further than the line before it, where no block can start, is the error `RCL1002`, at its first character.
- A line that is indented less returns to the indentation of an enclosing block. A line that returns to no such indentation is the error `RCL1002`, at its first character.
- A required block has at least one line. If the required `IN` is missing, report `RCL1002` at the end of the opening logical line, after its last token and before any comment. This is the position after a final colon when the line ends in one.
- Empty lines and lines that hold only a comment do not open, continue or close a block.

A line inside parentheses, brackets or braces opens no block (section 3.5). A more deeply indented `|>` joins the expression on the preceding logical line (section 9.1). The text of a block literal follows its own margin rule (section 10.7); its indentation does not create source blocks.

Read the complete head before deciding whether an invocation has a body. Its primary argument, `as` binding and header `when` stay on that head; a final colon introduces its property block (section 12.5). A named value after a colon or a default after `=` can be an expression that ends on the line. Their separators do not by themselves promise an indented body.

An invocation can instead put properties on the head line, with or without a comma before each property (section 39.3). A colon after the head starts a block only when `NL IN` follows it; `exec "ls": readOnly: true` is invalid. The same optional-comma rule applies to one invocation on a `match` pattern line, not to the comma-separated elements of a function call, list, map, record, pattern or `each` binder.

The canonical text uses four spaces for each level ([format.md](format.md)).

## 3.3. Identifiers

An identifier starts with an ASCII letter or `_`, and goes on with ASCII letters, digits and `_`. Case matters: `name` and `Name` are two identifiers. A hyphen is not part of an identifier.

```rcl
values:
    application: "shop"
    applicationName: "Shop"
    server_01: "web01"
```

Some words have a meaning of their own in some places of the grammar. Section 33.12 lists them. A name that a scenario declares, as a parameter, a value or the result of an operation, is not one of the words that an expression root excludes (section 33.12). Such a name is the error `RCL1205`, at the word. `when`, `for`, `each` and `collect` are four of these words: no parameter, value, result, alias or type has such a name. Every such word stays a key and the name of a field: `{when: 1}`, `labels: each: 2` and `step.when` are valid.

The words `include`, `slot`, `fill`, `trait` and `use` are reserved for later use and have no meaning. A statement that starts with one of them, such as `include deploy:`, is the error `RCL1205`, at the word, and not `RCL1101`. A declaration with such a name is `RCL1205` too.

`embed` takes the fields of a record type into a `type` declaration and into a `params` block (sections 4.5 and 6.2). At the start of a statement it is reserved in the same way: `embed "./deploy.rcl":` is the error `RCL1205`, at the word. A module is invoked by its alias (section 13.3).

## 3.4. Comments

A comment starts with `#` outside a string, and ends at the end of the line.

```rcl
# Install the application.

exec "make install"    # needs root
```

A whole line that starts with `##` after indentation is a documentation comment. Consecutive such lines at the same indentation form one block. The block belongs to the declaration on the very next line at the same indentation. A group header takes its own block. When annotations or prefix properties stand before a declaration or a group (section 3.6), the block stands before the first of them and belongs to their owner. Each member, including a field or a template parameter, takes only its own block. A parameter introduced by an embed keeps the block of its field.

A blank line, an ordinary comment or a change of indentation breaks the attachment. Ignore unattached blocks and comments after code. For each line remove the indentation, the first two hashes, at most one following space and any trailing whitespace. Keep the rest, including any third hash. The same text survives removal of trailing spaces by the formatter. Join the lines with LF. A bare `##` inside the block gives an empty line. A description with only whitespace is absent. Program help and source documentation use this same text.

```rcl
## The directory that holds the releases.
param dir: string
```

The first block at the top level, before any declaration or step, describes the file if a blank line or the end of the file immediately follows it. A blank line contains only whitespace. Ordinary comments and blank lines can precede this block.

## 3.5. Line continuation

A line break ends a declaration, a property or an invocation. Inside parentheses and square brackets, line breaks and indentation have no meaning. Inside braces a line break ends a field, and indentation has no meaning (section 11.2).

```rcl
exec [
    "useradd",
    "--system",
    name,
]
```

There is no continuation with a backslash.

## 3.6. Annotations and prefix properties

A line that starts with `@` is a prefix of the construct after it, its owner. It is an annotation or a prefix property. An annotation, such as `@build(os): "linux"` or `@tags(install)`, is static: it selects source, controls tooling, or marks a step for the selection of a run. A prefix property, such as `@[policy.timeout]: 30s`, gives a property of its owner (section 39.12).

Not every annotation has an owner. The value annotation `@embed("./motd.txt")` stands in the place of a value and gives it. The definition of an annotation says where it stands (chapter 40). The rest of this section is about lines that start with `@`.

```rcl
param enabled: bool

@build(os): "linux"
@tags(install)
@nolint(exec-prefer-native): "Legacy installation procedure"
@[policy.timeout]: 30s
@[policy.attempts]: 3
@[env.LANG]: "C"
exec "make install" as installation when enabled
```

- An owner has, in this order: its documentation where it takes one (section 3.4), zero or more annotations, zero or more prefix properties, and then the owner itself. An annotation after a prefix property is the error `RCL1101`, at the name of the annotation, also between two prefix properties.
- Each prefix starts a logical line of its own, at the indentation of its owner. Its value can continue inside parentheses, square brackets and braces, and a property whose value is a block has that block below its line, indented further. Both belong to the prefix.
- The next prefix or the owner starts on the line after the last line of the prefix: the line of its key, or the last line of its value or of its block. An empty line or a line that holds only a comment between them is the error `RCL1202`, at the `@` of the prefix before it. A comment at the end of a line of a prefix stays with that line.
- A prefix needs its owner directly after it. A prefix at the end of a block or of the file, a prefix before a construct that does not take it, and a prefix on the line of another construct do not match the grammar: `RCL1101` at the first token that cannot continue the source, or `RCL1002` for a line that is indented further than the prefix (section 33.13). Nothing attaches a prefix to a later construct.
- Chapter 40 says which owners each annotation takes, and section 39.12 which owners take prefix properties.

An annotation of the whole file, such as `@unit.build(os): ["linux", "darwin"]`, has no owner. It stands at the start of the file, before the first import and the first declaration (section 40.1). Comments and empty lines can stand around it.

---

# 4. Types

Runcil is statically typed. The checker gives every expression a type. A source writes a type only where the grammar has one: in a declaration, in a typed record (section 4.4), in a test with `is`, and in the type arguments of a call.

## 4.1. Primitive types

| Type | Values | Literals |
|---|---|---|
| `string` | A sequence of Unicode scalar values | `"text"`, `'text'` |
| `bytes` | A sequence of octets | None |
| `int` | A signed whole number of 64 bits | `42`, `0o644` |
| `float` | An IEEE 754 binary64 number that is finite | `3.14`, `0.5` |
| `bool` | `true` or `false` | `true`, `false` |
| `duration` | A signed interval, to the nanosecond | `500ms`, `5s`, `2m`, `1h30m` |
| `datetime` | An instant. It keeps no offset and no time zone | None |
| `null` | The value `null` | `null` |
| `any` | Data whose type is known only during the run, such as a decoded document | None |

- A negative number is a literal with a unary minus: `-1` (section 8.5).
- A `string` counts code points. Its length, its order and its text functions never count bytes or UTF-16 units.
- A `float` is never infinite and never NaN.
- An overflow, a conversion that is not valid and a division by zero are errors.
- A `datetime` is compared by its instant. Functions parse it from text and format it as text.
- `null` is the type of the literal `null` only. It cannot be written as a type: a nullable type `T?` is written instead (section 4.2).

[values.md](values.md), sections 2 to 7, defines the ranges, the arithmetic and the text form of every type. An integer literal outside the range of `int` is the error `RCL2308`.

## 4.2. Composite types

```rcl
param names: list[string]
param ports: list[int]
param labels: map[string]
param groups: map[list[string]]
param hosts: list[map[string]]
param proxy: string?
param mirrors: list[string]?
param aliases: list[string?]
```

A list holds values of one type in an order. A map holds values of one type under keys, and the keys are strings. `T?` is the nullable form of `T`: a value of the type `T`, or `null`.

| Type | Meaning |
|---|---|
| `list[string]` | A list of strings |
| `list[string]?` | A list of strings, or `null` |
| `list[string?]` | A list whose elements are strings or `null` |
| `list[string?]?` | A list whose elements are strings or `null`, or `null` |

`list` and `map` take exactly one type argument. Without one, or with more, they are the error `RCL2305` (section 4.6).

## 4.3. Record types

A record type declares named fields.

```rcl
type Server:
    name: string
    host: string
    port: int = 22
    enabled: bool = true
    region?: string
    description?: string?
```

- A field is a name, a colon and a type. `?` after the name makes the field optional: it can be missing (section 5.1).
- A field can have a default after `=`. The default is a constant expression (section 8.10). A field with a default is not optional, so `?` and a default exclude each other: `RCL1203`, at the name of the field.
- A field is declared once in its type (`RCL2006`).

Records are closed. A typed record or a decoding that gives a field that the type does not declare is an error. Two record types are compatible by their structure, not by their names (section 4.10). A value with more fields than a type is not a value of that type; an explicit projection, such as `collect` with a block as its `item`, drops the fields that are not wanted (section 11.5).

A record type is declared at the top of a file, before the steps (section 6.1). Its name is a name of the type name space (section 28.8).

## 4.4. Typed records

A type before braces, or before a colon and a block, builds a value of that type.

```rcl
type Server:
    host: string
    port: int = 22

type Limits:
    connections: int = 100

values:
    loopback: Server {host: "127.0.0.1"}
    web: Server {
        host: "10.0.0.11"
        port: 8080
    }
    db: Server:
        host: "10.0.0.12"
        port: 5432
    limits: Limits {}
    servers: list[Server]:
        - host: "10.0.0.13"
        - host: "10.0.0.14"
          port: 2222
    env: map[string]:
        STAGE: "production"
    ports: map[int] {http: 80, https: 443}
```

| Form | Source | Where it stands |
|---|---|---|
| A typed record literal | A record type and braces: `Server {host: "a", port: 80}`, `Limits {}` | Where an expression stands |
| A typed map literal | A map type and braces: `map[int] {http: 80, https: 443}`, `map[string] {}` | Where an expression stands |
| A typed block | A type, a colon and a block below it: `db: Server:` and fields, `servers: list[Server]:` and elements, `env: map[string]:` and entries | Where the grammar has a value after a key. Not after a list dash, and not inside a line |

A typed record literal and a typed map literal:

- Each is a type and braces, with the rules of section 11.2 for what stands between them. On one line a comma separates two fields. Over several lines a line break does, and the canonical text has no comma there ([format.md](format.md), section 6).
- After a record type the braces hold the fields of a record, and a `forward` can stand among them: `Server {forward source, port: 443}` (section 18.5). `Limits {}` has no fields.
- After `map[E]` the braces hold the entries of a map. The keys are the keys of a map (section 11.2), and every value has the expected type `E`. `map[E] {}` is the empty map.
- A type that is neither a record type nor a map type, also a list type and a nullable type such as `Server?` or `map[int]?`, is the error `RCL2301`, at the type.
- The literal is a value of its type in every place, also where another type is expected. A literal that does not fit its place is the error `RCL2301`, at the type.
- A dot and a bracket before the brace belong to the type: `types.Server {host: "a"}`, `Page[Server] {items: servers}`. No field read and no index follows the braces. Write parentheses: `(Server {host: "a"}).host`. Without them the dot or the bracket is the error `RCL1101`.
- No word marks the literal, and the grammar knows no names of types. `x {a: 1}` is a typed record literal of a type `x`, and the check says whether such a type exists.

A typed block:

- The colon after the type ends the line, and the block below it has at least one line. The type says what the block is.
- Below a record type the block holds the fields of a record, with the field shorthand of section 11.2, dotted keys (section 39.4) and `forward` (section 18.5).
- Below `map[E]` the block holds the entries of a map. A bare key supplies its literal spelling, and a quoted key is a string that may insert values (section 11.2). Every value has the expected type `E`.
- Below `list[E]` the block holds the elements of a list, each after a dash (section 11.1). Every element has the expected type `E`, so an element of a list of records is a plain block of fields (section 11.3).
- Another type, also a nullable type, is the error `RCL2301`, at the type. So are fields below a list type, and elements below a record type or a map type.
- It stands after the colon of a key where the grammar has a value: a binding of `values`, a field of a block, an argument and a property in the block of an invocation, an entry of `defaults` in a block, a prefix property, `output`, also after the `=` of a typed output, a case of a `match` value, `item` of `collect`, and `text`, `data`, `input` and `expect` of a template and a test.
- It does not stand after a list dash, and not inside a line of fields, of bindings, of entries or of properties. There a typed record has braces.

A typed record literal and a typed block of a record type build the same value:

- Every key names a field of the type, by the rules of a record in section 11.2. Another key is the error `RCL2002`, at the key.
- A key that occurs twice is the error `RCL2204`, at the second key.
- The value of a field has the type of the field as its expected type (section 4.11).
- A field that is not given takes its default. Without a default, an optional field stays missing, and a required field is the error `RCL2203`, at the type, in both forms.
- `forward` gives the fields that have no key in the block or between the braces and that its source has (section 18.7).

The defaults of the fields are applied when the value is built.

A typed map literal and a typed block of the same map type build the same map: `map[int] {http: 80}` is `map[int]:` with the entry `http: 80` below it.

### Names that are no types here

Four spellings look like a typed form and are none. Each has one reading, and the check accepts it.

```rcl
type Server:
    host: string

param Server: string

values:
    copy: Server
    record: Server: 80
    names:
        - Server: "foo"
    hosts:
        - Server:
            host: "db"
```

| Source | Meaning |
|---|---|
| `copy: Server` | The value of the name `Server`. A type and a value can have the same name (section 28.8), and a name alone is always a value. Without such a value it is the error `RCL2001` |
| `record: Server: 80` | A record with the field `Server`: a block of fields on the line of its key (section 39.3). A typed record on one line has braces |
| `- Server: "foo"` | An element that is a record with the field `Server` |
| `- Server:` and a block | The same. The block is the value of the field `Server` |

- After a list dash, an identifier and a colon are always a key (section 33.14, rule 12), whatever types exist. The scanner and the grammar know no names of types, so the reading of a source and the validity of a key never depend on the declarations: the declaration of a type does not make a valid source invalid.
- A typed element of a list is written with braces, `- Server {host: "db"}`, also over several lines. When the list has a type, `servers: list[Server]:`, a plain element is enough: `- host: "db"` (section 11.3).
- `runcil lint` gives the advice `RCL7018` of the rule `misleading-type-reference` for each of the four spellings when a type with that name is in scope (section 40.7). A key in quotes, `- "Server": "foo"`, gets no advice.

These are errors:

| Source | Error |
|---|---|
| `web: Server` and a block below it, without the colon | `RCL1002`, at the first character of the block (section 3.2) |
| `web: Server:` and no block below it | `RCL1002`, at the end of the line |
| `web: Server: host: "a"`, fields on the line after the type | `RCL1101`, at the colon after `host`: the line is the field `Server` with the value `host` |
| `- map[int]:` and a block, a typed block after a dash | `RCL1101`, at the colon |
| `Server {host: "a"}.host`, an access after the braces | `RCL1101`, at the dot |
| `Server {host: "a" port: 80}`, fields on one line without a comma | `RCL1101`, at the second key |

## 4.5. Structural embedding

```rcl
type NetworkTarget:
    host: string
    port: int = 22

type ApplicationServer:
    embed NetworkTarget

    application: string
    environment: string
```

`embed` takes the fields of a record type into the record that declares it. They become fields of that record, with their types, their limits, their defaults and their presence, at the place of `embed`. Only a field of a record type of the prelude has limits ([values.md](values.md), section 12.3): the `port` of a type that embeds `Host` is from 1 to 65535 too. Nothing else is taken over: a record has no methods, and embedding is no inheritance. The types `Args` and `Params` have no defaults, so a record type that embeds one of them gets none for its fields (section 6.5).

The type after `embed` is a record type. Another type is the error `RCL2301`, at the type.

Two fields with the same name are the error `RCL2006`, whether they come from two embedded records or from an embedded record and the record itself. The position is the second of the two in the source: the name of the field, or the type after `embed`.

A record type cannot contain itself, neither through `embed` nor through the type of a field, also not inside a list, a map or a nullable type. Such a cycle is the error `RCL2008`, at the name of the first type declaration in the source that is part of the cycle.

## 4.6. Generic types

A record type can have type parameters in square brackets.

```rcl
type Response[T]:
    success: bool
    data: T
    requestId: string

type Page[T]:
    items: list[T]
    total: int
    next?: string?
```

A use of the type gives a type argument for every type parameter:

```rcl
param first: Response[Server]
param all: Response[list[Server]]
param page: Page[Server]
param nested: Response[Page[Server]]
```

The checker replaces the type parameters by the type arguments. Nothing about a type argument is left to the run.

A generic type is written with all its type arguments. Too few, also none, is the error `RCL2305`, at the name of the type. Too many, or any for a type that has no type parameters, is `RCL2305` at the first one that is too many. A generic type cannot contain itself, as no record type can (section 4.5).

Generic types that use each other more than once can make a very large number of record types. A check can stop with `RCL4012` above the limit of [values.md](values.md), section 18.

## 4.7. Partial records

`partial[T]` is the record type `T` with every field optional.

```rcl
type Settings:
    host: string
    port: int
    description: string?
```

`partial[Settings]` is the same type as this one:

```rcl
type PartialSettings:
    host?: string
    port?: int
    description?: string?
```

- A field keeps its type, and a nullable field stays nullable.
- A field loses its default. A field that a value of `partial[T]` does not have is missing.
- A field keeps its limits (section 4.5).
- Only the fields of `T` itself become optional. The fields of a record inside `T` keep their presence.
- The type argument is a record type. Another type is the error `RCL2305`, at the type argument.

## 4.8. Generic constraints

A generic function of a contract can require that the type of a type parameter has a property. The constraints are:

| Constraint | Types that satisfy it |
|---|---|
| `any` | Every data type |
| `scalar` | `string`, `int`, `float`, `bool`, `duration` and `datetime` |
| `numeric` | `int` and `float` |
| `comparable` | Every data type for which `==` is defined (section 8.8) |
| `ordered` | `int`, `float`, `string`, `duration` and `datetime` |
| `record` | Record types |
| `serializable` | Every data type that `json` can write ([values.md](values.md), section 12) |

A data type is a primitive type, a list, a map, a record, the nullable form of one of them, or `any`. Resource types (section 4.9) are not data types and satisfy no constraint.

A nullable type satisfies `comparable` and `serializable` if its base type does. It never satisfies `scalar`, `numeric` or `ordered`.

For example, `reverse` accepts a list of any element type, and `sort` requires an element type that is `ordered`. A type that does not satisfy its constraint is the error `RCL2305` (section 8.6).

## 4.9. Resource types

A resource is something that the scenario uses but does not hold as data: a secret, a session, a stream. Their types are:

```rcl
secret[string]
secret[bytes]
session[ssh]
session[host]
stream
```

- `secret[T]` holds a value of the type `T` that must not be shown (section 24).
- `session[T]` is a connection to a machine of the session type `T`, or of a session type that implements the interface `T`, such as `host` (section 25).
- `stream` is a reference to bytes outside the scenario, such as a file on a machine. Only an operation reads it. [network.md](network.md), section 10, defines it.

Resource types have rules of their own for where a value can go, who can see it, and how long it lives. A session cannot be a value of a `values` block. A stream can: it can be a value of a `values` block and a choice of `if`, `??` and `match`, as [network.md](network.md), section 10.3, says.

A place for data does not take a resource type (section 4.10).

## 4.10. Assignability

A place that requires the type `T` accepts an expression of the type `S` when `S` is assignable to `T`.

| `S` | `T` | Condition |
|---|---|---|
| Any type | The same type | |
| A data type | `any` | |
| `null` | `U?` | |
| `V` or `V?` | `U?` | `V` is assignable to `U` |
| `list[A]` | `list[B]` | `A` is assignable to `B` |
| `map[A]` | `map[B]` | `A` is assignable to `B` |
| A record type | A record type | See below |
| `session[A]` | `session[B]` | `A` is `B`, or `A` implements the interface `B` (section 25.8) |
| `stream`, `string` or `bytes` | `stream` | |

No other pair is assignable. An `int` is not assignable to a `float`. A value of the type `any` is assignable only to `any`. A record is not assignable to a map.

Record types are compared by their structure. Their names do not matter, and an instance of a generic type is the record that results from it. A record type `S` is assignable to a record type `T` when:

- Every field of `S` is a field of `T`.
- Every field of `T` that is not optional is a field of `S` that is not optional.
- The type of every field of `S` is assignable to the type of that field in `T`.

An assignment applies no defaults. A field with a default is not optional: every value of the type has it.

An expression that does not fit its place has one of three errors, at the expression, or at its innermost part that does not fit (section 4.11):

1. `RCL2301` if its type is not assignable to the required type when `?` is ignored on both sides.
2. Otherwise `RCL2303` if it can be missing and the place does not accept a missing value (section 5.7).
3. Otherwise `RCL2304` if it can be null and the required type is neither nullable nor `any`.

The literal `null` in a place that is not nullable is always `RCL2304`, at the literal: as a default, as an argument and as the operand of an operator.

A place for data does not accept a resource type. A parameter, a value, a field, an element or an output with a type such as `session[ssh]` is the error `RCL2402`, at the type or at the expression.

## 4.11. Expected types and common types

Many places know the type that they need: the default of a parameter with a written type, the default of a field, an argument of a contract, an `output` with a type, the guard and the title of an operation and of a group, an operand of `and`, `or` and `not`, and a typed record. This type is the expected type of the expression that stands there.

The expected type passes down into an expression.

| Expression | Expected type of its parts |
|---|---|
| `(x)` | `x` gets the expected type |
| `x if c else y` | `x` and `y` get the expected type. `c` gets `bool` |
| `x ?? y` | `y` gets the expected type, `x` its nullable form |
| A list, in brackets or as a block | For an expected `list[E]`, every element gets `E`. For an expected `any`, every element gets `any` |
| A block of fields, braces | Section 11.2 |
| `match` | The value of every case gets the expected type |
| `collect` | `item` gets the element type of the expected list or map |
| List comprehension | The projection gets the element type of the expected list |

Nothing else passes it on. An operator does not, with two exceptions. A call gives its arguments the types of its contract (section 8.6).

- For `a == b` and `a != b`, an operand whose own type is unknown, such as `[]` or `{}`, has the type of the other operand as its expected type. `servers == []` and `labels == {}` are valid. The literal `null` gives no type (see below). If both types are unknown, the error is `RCL2307`, at the first. Braces with fields and a list in square brackets get the type of the other operand too, if the comparison is not valid without it: `labels == {tier: "web"}` for a `map[string]` `labels` (section 8.8).
- For `x in c` and `x not in c`, the element type of a list `c` is the expected type of `x`, and the type of `x` is the expected type of the elements of a list that is written in brackets. An integer literal on the left of a `list[float]` is therefore a `float`.

With an expected type, every part is checked against that type alone. The error of section 4.10 is reported at the innermost part that received an expected type and does not fit it. For a parameter of the type `list[int]` with the default `[80, "x"]`, the position is `"x"`.

Without an expected type, parts that must agree get a common type. These are the elements of a list, the values of the cases of a `match`, the two branches of `if ... else`, the operands of `??`, several arguments that determine one type parameter, and the values of braces that are an argument for `map[T]` with a type parameter `T` (section 8.6).

Without an expected type, the elements that a `collect` or a list comprehension gives have the type of `item` or of the projection. This type can be nullable, as that of an element of a list can: for `servers` of the type `list[string?]`, `[s for s in servers]` has the type `list[string?]`.

The common type of the types `T` and `U`, in this order, is found by the first rule that applies:

1. If `U` is assignable to `T`, it is `T`.
2. If `T` is assignable to `U`, it is `U`.
3. If one of them is `null`, it is the nullable form of the other.
4. If one of them is nullable, it is the nullable form of the common type of the two types without `?`.
5. For `list[A]` and `list[B]` it is `list[C]`, where `C` is the common type of `A` and `B`. The same holds for two maps.
6. For two record types with the same field names, it is the record with the fields of `T` in their order. Each field has the common type of the two field types. It is optional if it is optional in `T` or in `U`.
7. Otherwise there is no common type.

For more than two parts the common type is formed from left to right: of the first two, then of the result and the third, and so on. A part that has no common type with the parts before it is the error `RCL2301`, at that part. A part that is a block has the position of its first key, or of its first `-`.

For `x ?? y`, the first type is the type of `x` without `?`.

An empty list `[]` and empty braces `{}` have no type of their own, so among parts that must agree they give none. The common type of the other parts is their expected type: `labels ?? {}` and `[labels, {}]` are valid for a map `labels`, and `[[80], []]` is a `list[list[int]]`. Inside a part, such as in the value of a field or in an element, the same place of the other parts gives the type: in `[{labels: labels}, {labels: {}}]` the empty braces are a map of the type of `labels`. The literal `null` gives them no type: `[null, {}]` and `{} == null` are the error `RCL2307`, at the opening brace. So is `x in {}`, because the key `x` says nothing about the values of the map.

An `int` and a `float` have no common type. Integer literals are the exception, as in section 8.5. If the other parts have a common type that is `float` or `float?`, every part that is an integer literal is a `float`. The literal must itself be the element, the case value, the branch, the argument or the value between the braces. Parentheses around it do not matter.

| Expression | Type |
|---|---|
| `[1, 2.5]` | `list[float]` |
| `1 if c else 2.5` | `float` |
| `max(1, ratio)` for a float `ratio` | `float` |
| `[1, 2]` | `list[int]` |
| `[1, null]` | `list[int?]` |
| `[[1], [2.5]]` | None: `RCL2301` at `[2.5]` |
| `[1, "a"]` | None: `RCL2301` at `"a"` |

A type that is still unknown in the end is the error `RCL2307`. This holds for the empty list `[]` and for empty braces `{}` without an expected type, and for a call whose type parameter nothing determines. The position is the innermost expression whose own type is unknown: `[]` in `len([])` and in `first([])`, and the opening brace in `len({})`.

---

# 5. Presence

Presence and nullability are two separate properties of a value. A value can be missing: it is not there at all. A value can be null: it is there, and it is `null`.

## 5.1. Record field declarations

```rcl
type Example:
    a: string
    b: string?
    c?: string
    d?: string?
```

| Declaration | Missing | Null | A string |
|---|:---:|:---:|:---:|
| `a: string` | No | No | Yes |
| `b: string?` | No | Yes | Yes |
| `c?: string` | Yes | No | Yes |
| `d?: string?` | Yes | Yes | Yes |

## 5.2. Missing

Missing is the absence of a value. It has no literal.

A value is missing in these cases:

- An argument that the caller did not give, read through `args`.
- An optional field of a record that a value does not have.
- A key that a map does not have.
- The output of an operation that did not run, or did not succeed.

A missing value cannot be an element of a list, cannot be inserted into a string and cannot be written as a value of its own.

## 5.3. Null

`null` is a value. It is written explicitly.

- A `null` that the caller gives is an argument: the default does not apply.
- `null` in a place whose type is not nullable is an error (section 4.10).

## 5.4. Presence predicates

```rcl
param description: string? = null

message "No description", when: args.description is missing
message "A description was given", when: args.description is present
message "The description is null", when: description is null
message "Description: $description", when: description has value
```

| Value | `is missing` | `is present` | `is null` | `has value` |
|---|:---:|:---:|:---:|:---:|
| Missing | true | false | false | false |
| `null` | false | true | true | false |
| `""` | false | true | false | true |
| `false` | false | true | false | true |
| `0` | false | true | false | true |
| `[]` | false | true | false | true |

## 5.5. Defaulting

`default(value, fallback)` gives the fallback when the value is missing. `value ?? fallback` gives the fallback when the value is missing or null.

| Input | `default(x, "D")` | `x ?? "D"` |
|---|---|---|
| Missing | `"D"` | `"D"` |
| `null` | `null` | `"D"` |
| `""` | `""` | `""` |
| `"value"` | `"value"` | `"value"` |

Both evaluate the fallback only when they use it. Neither turns an error into a fallback: `parse[int]("x") ?? 0` fails ([values.md](values.md), section 11.1).

## 5.6. Propagation

A missing value that is assigned to an optional field leaves the field out.

```rcl
type User:
    name: string
    description?: string

param user: User

values:
    patch:
        description: user.description
```

`patch` has no field `description` when `user` has none. A `null` stays a `null`.

A value that can be missing is handled before it is used where a present value is required (section 5.7).

A name that is not declared, and a field that a record type does not declare, are errors also inside a presence test and a fallback: `undeclared ?? ""` is `RCL2001`.

## 5.7. Presence in the checker

The checker gives every expression a type and a presence. The presence is either present or possibly missing.

These expressions are possibly missing:

- A read of an optional field of a record, including a field of `args`.
- A map lookup `m[key]`.
- A call of a function whose contract says that it can return a missing value, such as `at`, `first` and `regex.find`.
- A result field that its contract marks as optional, and `output`, unless the checker knows that the operation ran and succeeded (section 16.9).
- A field read or an index on a value of the type `any` ([values.md](values.md), section 11.2).
- `x ?? y` and `default(x, y)` when `y` is possibly missing; `a if c else b` when `a` or `b` is.
- A name that `values` binds to such an expression.

A possibly missing expression is accepted in these places only:

- As the left operand of `??`, the first argument of `default`, and the operand of `is missing`, `is present`, `is null`, `has value` and `is T`.
- As the value of an optional field in a record or in a typed record. A missing value leaves the field out.
- As the value of a field with a default in a typed record, and of an argument with a default in an invocation. A missing value leaves it unbound, and the default applies (section 18.7).
- As the value of an argument of an operation that is neither required nor has a default, such as `owner` of `file`. A missing value leaves it unbound, as if the invocation did not give it. A module passes on an argument of its caller so: `owner: args.owner`.
- As an argument of a function whose contract accepts a missing value.
- As the value of a `values` entry, or of an entry of `outputs`. The field of the output record is then optional.
- As the value of the type `any` that a field read or an index is applied to.

Every other place requires a present value: for example a required field or argument without a default, an operand of another operator, an insertion, an element of a list, the guard, the title, and `output: x`. A possibly missing value there is the error `RCL2303`, at the expression. An operation that succeeded therefore always has its output.

In the same way an expression of a nullable type `T?` is accepted where `T?` or `any` is expected, where an expression without an expected type gives its own type to an element (section 4.11), as an operand of `??`, `==`, `!=`, `is` and `has value`, and nowhere else. Every other use is the error `RCL2304`, at the expression. A field of a result whose contract makes it nullable, such as `exitCode` of a process, is such an expression.

A test narrows both. After `x is present` the expression `x` is present. After `x has value` it is present and has the type `T`. Section 8.7 lists the tests and the places where their result holds.

---

# 6. Parameters

## 6.1. Parameter declarations

```rcl
param application: string
param release: string
param servers: list[string]

param environment: string = "production"
param timeout: duration = 30s
param proxy: string? = null
```

A scenario accepts only the inputs that it declares.

- A parameter without a default is required.
- A parameter with a default can be left out. Its value is then the default.
- The type of a parameter is a data type (section 4.8). A resource type is the error `RCL2402`, at the type: a secret or a session is declared as such (sections 24 and 25).

| Declaration | Required | Accepts null |
|---|:---:|:---:|
| `param x: string` | Yes | No |
| `param x: string?` | Yes | Yes |
| `param x: string = "abc"` | No | No |
| `param x: string? = null` | No | Yes |

A default can supply the type. This applies to a single declaration, a named entry in a `params` block, a primary parameter and a template parameter.

```rcl
param port = 8080
param next = port + 1
param hosts = ["web", "db"]
param app = "web"
param root = "/opt/$app"
```

Check the default without an expected type (section 4.11). It must produce a present value with a unique data type. The declaration then means exactly the same as if it named that type. For example, `port` and `next` above have type `int`, and `hosts` has type `list[string]`. The type comes from the declaration alone. Calls, command-line options and the environment never supply a missing type.

- Without a default, write the type. Otherwise the error is `RCL1101` at the token after the name.
- A written type supplies the expected type as usual. It can select a wider type, as in `param ratio: float = 1`, or a nullable one, as in `param proxy: string? = null`.
- A default such as `null`, `[]` or `{}` alone leaves the type unknown. Report `RCL2307` at the unresolved expression (section 4.11) and suggest a type after the name, as in `param hosts: list[string] = []`. A list of only nulls also needs a type. With enough context, `[null, "web"]` has type `list[string?]`.
- Braces with fields are an anonymous record, as a block is (section 11.2): `param limits = {connections: 100}` has a record type. A map needs its type: `param env: map[string] = {MODE: "test"}`, or `param env = map[string] {MODE: "test"}`.

A parameter cannot be optional without a default: `param x?: string` is the error `RCL1101`, at the `?`. A record field can be optional (section 4.3).

The declarations of a file come before its first `values` block and its first step: parameters, parameter blocks and record types, in any order among each other.

Every parameter of the entry scenario is an option of its command line, such as `--config-dir` for `configDir` ([tool.md](tool.md), section "Options"). Two parameters with the same option are the error `RCL2210`, at the name of the second. So is a parameter whose option is an option of a program, such as `param verbose: bool`, and a parameter whose name starts or ends with `_` or holds `__`, which gives no valid option.

## 6.2. Parameter blocks

These two declarations are the same:

```rcl
param host: string
param port: int = 22
```

```rcl
params:
    host: string
    port: int = 22
```

A block can also embed a record type with `embed`. Each field of the type becomes a parameter, with the name, the type and the default of the field. An optional field cannot become a parameter (section 6.1): a type that has one is the error `RCL2301`, at the type after `embed`.

```rcl
type Connection:
    host: string
    port: int = 22

params:
    embed Connection
    user: string
```

The type `Params` of a module has no optional field. The type holds no defaults (section 6.5), but a parameter block that embeds it takes the defaults of the parameters of the module. Its type `Args` has optional fields and cannot be embedded.

A name that the block declares twice, directly or through `embed`, is the error `RCL2006`, at the second.

## 6.3. Computed defaults

```rcl
param application: string
param root: string = "/opt/$application"
param configDir: string = "$root/config"
param configFile: string = "$configDir/app.yaml"
```

A default can read other parameters. The order of the declarations does not matter. A default is evaluated only for a parameter that the caller did not give.

A default can read parameters, `args` and files of the project (chapter 23).

- `params.host` in a default means the parameter `host`.
- `params` as a whole depends on every parameter, also on the one that is being declared. It is always a cycle.
- `args` holds what the caller gave, and it depends on no default. A field of `args` is possibly missing.
- A value of a `values` block, a result, a secret or a session in a default is the error `RCL2009`, at the name.

Defaults that depend on each other in a cycle are the error `RCL2008`, at the name of the first parameter in the source that is part of the cycle. This applies even when types are omitted.

Resolve written types first. Infer the other types in dependency order. A read of `args.host` needs the type of `host` even though it never evaluates its default. Reading the whole `args` record needs all the types. If only the types form a cycle, report `RCL2307` at the first parameter name in that cycle and suggest an annotation. For example, `param port: int = args.port ?? 80` needs the written type. An annotation breaks a type dependency and leaves the order of evaluation unchanged.

## 6.4. Arguments and parameters

Every scenario has three predeclared records.

| Name | Holds |
|---|---|
| `args` | The arguments that the caller gave, before defaults. A field of a parameter with a default can be missing |
| `params` | The values of all parameters, after defaults |
| `run` | `started`, the `datetime` at which the run began, `id`, a `string` that identifies the run, and `dryRun`, a `bool` that is `true` in a dry run and `false` in an ordinary run. A module sees the values of the run that invokes it |

All three are immutable. `run` is the same everywhere in one run. The record of an ordinary run holds the start time and the id. A [dry run](dry-run.md) writes no such record.

Given these parameters:

```rcl
param application: string
param environment: string = "production"
param proxy: string? = null
```

and the argument `application` with the value `"myapp"`, `args` holds the field `application` with `"myapp"`, and nothing more. `params` holds `application` with `"myapp"`, `environment` with `"production"` and `proxy` with `null`.

The name of a parameter stands for its field in `params`. These two lines say the same:

```rcl
message application
message params.application
```

## 6.5. Generated invocation types

Every scenario has three generated types:

| Type | Holds |
|---|---|
| `Args` | The input that the scenario accepts, before defaults |
| `Params` | The input after defaults |
| `Output` | The output that the scenario publishes (section 13.8) |

A module that imports the scenario reads them as `alias.Args`, `alias.Params` and `alias.Output`. For this scenario:

```rcl
primary param dir: string
param keep: int = 5
```

`Args` is the same type as:

```rcl
type Args:
    dir: string
    keep?: int
```

and `Params` the same as:

```rcl
type Params:
    dir: string
    keep: int
```

Neither type has a default: a default belongs to the parameter. So a value of the type `alias.Params` needs every field, also in a typed record and in a record type that embeds `Params` (section 4.5). Only a parameter block that embeds `Params` takes the defaults over (section 6.2). A field has the type of its parameter, also a type that is inferred (section 6.3).

The primary parameter (chapter 7) is a property of the invocation. It does not change the types, and neither does a marker (section 6.7). The secrets and the sessions that a scenario requires are not part of these types (sections 24 and 25).

## 6.6. Invocation validation

Before an invocation of a scenario starts, the engine:

1. Resolves the scenario that it invokes.
2. Binds the primary and the named arguments.
3. Applies `forward` (section 18).
4. Rejects an argument that the scenario does not declare.
5. Checks that every required argument is bound.
6. Evaluates the defaults that apply.
7. Checks the types of the arguments.
8. Checks that every secret and session that the scenario requires is bound.
9. Creates the scope of the invocation.

The checker reports every error of the input that it can find on its own, together (section 29.7). No step of the invocation starts before its input is valid.

## 6.7. Markers

A marker lets a parameter accept one more form of its argument. It is one of the words `single`, `command` and `utf8`, between the word `param` and the name of the parameter.

```rcl
## The names of the packages.
primary param single packages: list[string]

## The content of the configuration file, as text or as bytes.
param utf8 config: bytes

## A command that checks the new file.
param command validate: list[string] = []
```

The same in a block, where the marker stands before the name, after `primary`:

```rcl
params:
    primary single packages: list[string]
    utf8 config: bytes
    command validate: list[string] = []
```

| Marker | Type of the parameter | The parameter also accepts | Rules |
|---|---|---|---|
| `single` | `list[T]` | An expression of the type `T`. It means the list with that one element | Section 39.6 |
| `command` | `list[string]` | A string literal. It is a command line, and its words are the elements of the list | Section 12.10 |
| `utf8` | `bytes` | An expression of the type `string`. It means the UTF-8 bytes of the string | Section 12.9 |

A marker gives a parameter what the key with the same meaning gives an argument of a contract: `single: true`, `literal: command` and `utf8: true` ([contracts/README.md](contracts/README.md)). With the parameters above in `site.rcl`, a caller can write:

```rcl
import "./site.rcl" as site

site "nginx":
    config: "listen 80;\n"
    validate: "nginx -t -c"
```

In the module, `packages` is `["nginx"]`, `config` holds the bytes of the text, and `validate` is `["nginx", "-t", "-c"]`.

- A marker holds for the value that an invocation writes for the parameter: the primary argument, or the value after the name of the argument, in the block, on the line, before the invocation, in the property `args` and in `defaults` (sections 12.5, 12.9 and 39.5). It holds in every module, also in one that is no operation of a package (section 13.16).
- A marker does not change the type of the parameter. In the module, the parameter and its fields in `args` and `params` hold the list, the words or the bytes. The types `Args` and `Params` are the same with and without it (section 6.5).
- A marker holds nowhere else. The default of the parameter is an expression of its type (section 6.1). `forward` gives the parameter a field by its type (section 18.7). The command line and the argument file of the entry scenario read a value by the type of the parameter ([tool.md](tool.md), section "Values"), and so do the `vars` of an inventory ([inventory.md](inventory.md), section 5.3).
- A marker does not change the sink. A parameter of a module is a public sink (section 24.4), also for the words of a command line and for text that becomes bytes: a sensitive value there is the error `RCL2401`, with and without `expose`.
- `embed` of the type `Params` of a module takes no marker over, as it takes no primary designation over (section 7.6). A scenario that wraps another one writes the markers of its own parameters.
- The parameter has the type of the table, or its nullable form, such as `bytes?`. The type can come from the default (section 6.1). A value that is assignable to the type of the parameter is taken as it is, also `null`. A marker before a parameter of another type is the error `RCL2301`, at the marker.
- A parameter has at most one marker. No two of them fit one parameter: `single` and `command` would give a string literal two meanings, and `utf8` needs another type. A second marker does not match the grammar: `RCL1101`, at the word after it.
- A parameter of a template takes no marker, because a call of `render` binds it and no invocation does (chapter 22): `RCL1101`, at the word after the marker.
- The three words are ordinary names everywhere else, also as the name of a parameter: `param single: bool` declares the parameter `single` (appendix A.19).

A marker is part of the interface of a scenario, as the primary designation is (section 7.8). Adding one breaks no caller. Removing one breaks the callers that write the form that it accepted.

---

# 7. Primary parameters

A primary parameter is the principal input of a scenario. A caller can give it without its name, after the head of the invocation, and a command line as the positional argument ([tool.md](tool.md)).

## 7.1. Declaration

```rcl
primary param dir: string
param keep: int = 5
```

The same in a block:

```rcl
params:
    primary dir: string
    keep: int = 5
```

A scenario has at most one primary parameter. A second is the error `RCL1201`, at the word `primary` of the second. The word `primary` marks it; the order of the declarations never does.

## 7.2. Invocation

Given:

```rcl
import "./retention.rcl" as retention
```

these two invocations are the same:

```rcl
retention "/opt/releases":
    keep: 10
```

```rcl
retention:
    dir: "/opt/releases"
    keep: 10
```

The value after the head binds the primary parameter, as the primary argument of an operation does (section 12.4).

## 7.3. Optional primary parameter

A primary parameter can have a default.

```rcl
primary param environment: string = "production"
```

Both invocations are then valid:

```rcl
deploy
```

```rcl
deploy "staging"
```

Without the primary argument, the parameter is bound by the usual rules: by its name, or by its default.

## 7.4. Nullable primary parameter

```rcl
primary param proxy: string? = null
```

```rcl
configureProxy null
```

`args.proxy` tells an explicit `null` from a parameter that the caller left out (section 6.4).

## 7.5. Primary parameters of any data type

A primary parameter can have any data type.

```rcl
primary param servers: list[Server]
```

```rcl
deploy inventory.output.servers
```

The primary argument can be computed:

```rcl
retention (root + "/releases"):
    keep: 10
```

## 7.6. Restrictions

The primary parameter is a parameter that the scenario declares itself, with `primary param` or with `primary` in a parameter block. These are errors:

```rcl
primary param dir: string
primary param keep: int
```

```rcl
primary session remote: ssh
```

```rcl
primary secret token: string
```

The first is `RCL1201`. In the two others `primary` cannot stand: `RCL1101`, at the word after it.

`embed` in a parameter block does not take over the primary designation of a module whose `Params` it embeds. A scenario that wraps another one declares its own primary parameter:

```rcl
import "./retention.rcl" as retention

primary param releases: string
param count: int = 5

retention releases:
    keep: count
```

## 7.7. Duplicate bindings

The primary argument and the named arguments of an invocation form one set of bindings. A parameter that both bind is the error `RCL2204`, at the second binding:

```rcl
retention "/opt/releases":
    dir: "/tmp/releases"
```

This holds also when the two values are equal:

```rcl
retention "/opt/releases":
    dir: "/opt/releases"
```

An explicit binding wins over a binding that `forward` gives (section 18.7).

## 7.8. Compatibility

The primary parameter is part of the interface of a scenario. These changes can break a caller:

- Removing the primary designation.
- Moving it to another parameter.
- Changing its type in a way that an argument of the old type is not assignable to.
- Removing its default when callers leave it out.

Making an existing parameter primary breaks no caller that binds it by its name.

---

# 8. Values and expressions

## 8.1. Computed values

A `values` block binds names to values.

```rcl
param application: string
param release: string

values:
    root: "/opt/$application"
    image: "registry.example.com/$application:$release"
    config: "$root/config.yaml"
```

- Every value is immutable.
- A key of the block is an identifier, the name that it declares. A key in quotes is the error `RCL1101`, at the opening quote.
- A value of a block can use the other values of the same block, in any order of the source. A cycle is the error `RCL2008`, at the name of the first value in the source that is part of the cycle.
- A name is declared once. A second declaration of a name of the scenario is the error `RCL2006`, at the second name.
- A value is an expression, or a block: a list (section 11.1), a block of fields (section 11.2), a typed block (section 4.4), `collect` (section 11.5) or `match` (section 8.9).

The short form `values: root: "/opt/app", config: "/etc/app"` holds the same block on one line (section 39.3).

## 8.2. Values between operations

A `values` block can stand at any place of the sequence of steps.

```rcl
exec "git rev-parse HEAD" as git

values:
    revision: git.text
    image: "registry.example.com/application:$revision"

exec ["docker", "pull", image]
```

A value can use:

- Parameters, `args` and `params`.
- Values of earlier blocks, and values of its own block.
- The results of operations that stand before the block.
- Files of the project (chapter 23).
- The variables of the iterations that it stands in (section 14.6).

A name that is bound after the block, such as the result of a later operation, is the error `RCL2009`, at the name. This source is not valid:

```rcl
values:
    revision: git.text

exec "git rev-parse HEAD" as git
```

A block is evaluated when the run reaches it. Its values are published together.

## 8.3. Operator precedence

From the highest to the lowest:

| Operators | Meaning |
|---|---|
| `()` `[]` `.` | Call, index and field access |
| Unary `-` | Negation |
| `*` `/` `%` | Multiplication, division and remainder |
| `+` `-` | Addition and subtraction |
| `==` `!=` `<` `<=` `>` `>=` `in` `not in` `is` `has value` | Comparison, membership, and tests of type and presence |
| `not` | Logical negation |
| `and` | Logical conjunction |
| `or` | Logical disjunction |
| `??` | Fallback for a missing value or null |
| `if ... else` | Conditional expression |
| `\|>` | Pipeline |

```rcl
values:
    enabled: environment == "production"
    replicas: 5 if enabled else 1
    region: override ?? "eu-west-1"
    permitted: role in ["admin", "operator"]
```

- The operators of one level associate to the left: `a - b - c` is `(a - b) - c`.
- Comparisons, membership and the tests share one level and do not associate. `a == b == c` and `0 < port < 65536` are the error `RCL1101`, at the second operator. The author writes `port > 0 and port < 65536`.
- `??` associates to the right: `a ?? b ?? c` is `a ?? (b ?? c)`.
- `x if c else y` takes another conditional expression after `else`: `a if p else b if q else c`.

## 8.4. Boolean semantics

A condition has the type `bool`. There is no conversion of other types to truth values. An operand of `and`, `or` and `not`, a guard, or another condition of another type, including `any`, is the error `RCL2301`, at the expression.

```rcl
message "Deploying", when: len(servers) > 0
```

`and` and `or` evaluate their right operand only if the left one does not decide the result. `??` evaluates its right operand only for a missing value or null, and `x if c else y` evaluates `c` first, then one of the two branches.

Operands and arguments are evaluated from left to right, each of them once. The first error ends the evaluation of the expression ([values.md](values.md), section 11.1).

## 8.5. Arithmetic

The operators are defined for these operand types and for no others.

| Expression | Left | Right | Result |
|---|---|---|---|
| `a + b` `a - b` `a * b` `a / b` `a % b` | `int` | `int` | `int` |
| `a + b` `a - b` `a * b` `a / b` | `float` | `float` | `float` |
| `a + b` | `string` | `string` | `string`, `b` appended to `a` |
| `a + b` `a - b` | `duration` | `duration` | `duration` |
| `a * b` | `duration` | `int` | `duration` |
| `a * b` | `int` | `duration` | `duration` |
| `a / b` | `duration` | `int` | `duration` |
| `a / b` | `duration` | `duration` | `int` |
| `a + b` | `datetime` | `duration` | `datetime` |
| `a + b` | `duration` | `datetime` | `datetime` |
| `a - b` | `datetime` | `duration` | `datetime` |
| `a - b` | `datetime` | `datetime` | `duration` |
| `-a` | `int`, `float` or `duration` | | The type of `a` |

- The division of integers rounds toward zero. `%` gives the remainder of that division, with the sign of `a`.
- A `float` and an `int` are not mixed. A conversion from one to the other is written.

```rcl
values:
    share: convert[float](done) / convert[float](total)
```

The only exception is an integer literal. Where the other operand, or the expected type, is `float`, a decimal integer literal such as `2` is a `float`. The same holds for a literal with a minus sign, for a comparison such as `ratio > 0`, and wherever a common type is formed (section 4.11). Parentheses do not matter: `(2)`, `(-2)` and `-(2)` are such literals too. An octal literal, and a literal inside another expression such as `1 + 1`, stays an `int`.

```rcl
values:
    doubled: ratio * 2
    half: 1 / 2.0
```

An operand of any other type, including `any`, is the error `RCL2306`. A value of the type `any` is converted first (section 17).

An operator has at most one diagnostic of its own, by the first rule that applies:

1. `RCL2306`, at the operator, if the types of the operands are not a row of the table when `?` is ignored. The literal `null` fits every row.
2. `RCL2303`, at the first operand that is possibly missing.
3. `RCL2304`, at the first operand that can be null. `null + 1` has this error at `null`.

An overflow is the error `RCL4001`, a division by zero `RCL4002`, and a float result that is not a finite number `RCL4003`, each at the operator. [values.md](values.md), sections 3 to 6, defines them exactly.

A negative number is written with a unary minus before its literal. The checker evaluates it as a constant expression (section 8.10). `-9223372036854775808`, the smallest `int`, is the one literal that is valid only after a minus sign ([values.md](values.md), section 3).

## 8.6. Function calls

```rcl
values:
    count: len(servers)
    name: trim(result.stdout)
    joined: join(servers, ", ")
    old: version.lt(current, required)
```

A call names a function, then its arguments in parentheses. An argument is positional, or named with its name and a colon:

```rcl
values:
    server: json.decode[Server](body, at: "/data")
```

Positional arguments come before named arguments. A positional argument after a named one is the error `RCL1203`, at the argument.

A function has no effect: it computes a value from its arguments and nothing else. [contracts/functions.yaml](contracts/functions.yaml) holds the contracts of the standard functions, and [values.md](values.md) defines their results.

Before the checks below, the checker expands `json.decode` and `yaml.decode` without type arguments to calls with the explicit type `any` (section 39.10). Other functions, including `parse`, `bind` and `convert`, keep their own rules for type arguments.

A call is checked against the contract of the function in the steps below. The first step that finds an error gives the one diagnostic of the call, and the later steps do not run. Within a step, the first error in the order of the source counts.

1. The name. A name that is no function is `RCL2003`, at the name. The arguments are still checked as in step 2.
2. The arguments, from left to right, as far as this does not need their expected type. If an argument has an error inside it, the call has no type and reports nothing more.
3. The number of type arguments. The brackets hold either the explicit type parameters of the contract, in their order, or all its type parameters. Too few, also none where an explicit one is required, is `RCL2305` at the name of the function. Too many, or any for a function without type parameters, is `RCL2305` at the first one that is too many.
4. Positional arguments bind to the arguments of the contract in their order. If there are more, they bind to the variadic argument. An argument that cannot be bound, also one that the contract marks as named, is `RCL2201` at that argument.
5. A named argument binds to the argument of that name. An unknown name is `RCL2202`, at the name. An argument that is bound twice is `RCL2204`, at the second binding.
6. An argument that is not bound and has no default is `RCL2203`, at the name of the function.
7. Type parameters that are not written are inferred. Each argument whose contract type contains the parameter gives a type for it, and several of them give their common type (section 4.11). A parameter that no argument determines is taken from the expected type of the call. A parameter that is still unknown is `RCL2307`. A type that does not satisfy its constraint is `RCL2305`: at the type argument if it is written, and at the name of the function if it is inferred, as in `sort([true])`.
8. Every argument must fit the type that the contract requires, which is its expected type (section 4.10). A possibly missing value fits only an argument that the contract marks with `missing`. A default does not help here: `json(x, indent: n)` with a possibly missing `n` is `RCL2303`, and the author writes `n ?? 0`.
9. A constant argument is checked against `minimum`, `maximum` and `format` of the contract. A value outside them is `RCL4005`, at the name of the function, as it would be during the run. A constant pattern that is not valid is `RCL2310`, at the pattern.

The type that the contract requires also says what braces without a type are, with fields and without (section 11.2):

- For a map type they are a map. This holds for `map[T]` with a type parameter `T` too, before `T` is known. In step 7 the values between the braces then stand as the elements of a list do for `list[T]`: without an expected type, and with a common type (section 4.11). That is the type that this argument gives for `T`. `{}` gives none.
- For a type parameter alone, such as `T` of `json`, nothing is expected in step 7. Braces with a field are an anonymous record. `{}` gives no type for the parameter: it takes the type that the other arguments give, and is `RCL2307` if the parameter stays unknown.

A type parameter that the call writes is known from the start: `json[map[string]]({MODE: "test"})` encodes a map.

In a pipeline the value on the left is the first positional argument. If it does not fit in step 8, the error is `RCL2302`, at the name of the function of the stage.

If a function has several signatures, the checker takes the first one that fits, in the order of the contract. A signature fits when steps 3 to 6 pass for it, and every argument can have the type that the signature requires for some choice of its type parameters. `?` and presence are ignored in this test, an empty list fits every list type, and braces without a type, with fields and without, fit every map type and every record type. Steps 7 to 9 then run for that signature alone and report their errors as usual.

If no signature fits, the error is `RCL2301` at the name of the function, or `RCL2302` for a pipeline stage.

| Call | Result |
|---|---|
| `len(1)` | No signature fits: `RCL2301` at `len` |
| `len([])` | The signature for a list fits. Its type parameter stays unknown: `RCL2307` at `[]` |
| `len({})` | The signature for a map fits. Its type parameter stays unknown: `RCL2307` at `{` |
| `len({a: 1})` | The signature for a map fits. The braces are a `map[int]`, and the result is `1` |
| `len({a: 1, b: "x"})` | The signature for a map fits. The values have no common type: `RCL2301` at `"x"` |
| `keys({a: 1})` | The parameter is a `map[T]`. The braces are a `map[int]`, and the result is `["a"]` |
| `merge(labels, {tier: "web"})` for a `map[string]` `labels` | Both arguments are a `map[string]`, and so is the result. In `merge(labels, {})` the braces are the empty map |
| `merge(labels, {tier: 1})` for the same `labels` | The arguments have no common type: `RCL2301` at `{` |
| `json({a: 1})` | The parameter is `T`. The braces are an anonymous record |
| `json({})` | The type parameter stays unknown: `RCL2307` at `{` |
| `len(note)` for a possibly missing string `note` | The signature for a string fits: `RCL2303` at `note` |
| `max(1, "a")` | The signature for single values fits. Its arguments have no common type: `RCL2301` at `"a"` |

## 8.7. Flow-sensitive type checking

A condition tells the checker something about the values that it tests.

```rcl
param description: string? = null

message "Description: $description":
    when: description has value
```

In the arguments of the operation, `description` is a string that is not null.

A test tells the checker something about its operand. The operand must be a reference: a name, or a chain of field reads and constant indexes that starts at a name, such as `server.region`, `labels["region"]` or `reply.items[0]`. A test of another expression, such as a call, tells nothing.

On a map, `labels.region` and `labels["region"]` are the same reference (section 11.4). A test in either form, such as `labels.region has value` or `labels["region"] is int`, tells the checker the same thing about both forms.

| Test | If it is true | If it is false |
|---|---|---|
| `r is present` | `r` is present | |
| `r is missing` | | `r` is present |
| `r has value` | `r` is present and not null | |
| `r is null` | `r` is present | `r` is not null |
| `r == null` | | `r` is not null |
| `r != null` | `r` is not null | |
| `r is T` | `r` is present and has the type `T` | |
| `x.succeeded`, for a result `x` | The optional fields of `x` are present (section 16.9) | |
| `x.failed`, for a result `x` | `x.error` is not null | |
| `not t` | What `t` tells if it is false | What `t` tells if it is true |
| `a and b` | What `a` and `b` tell if they are true | |
| `a or b` | | What `a` and `b` tell if they are false |
| `(t)` | As `t` | As `t` |

Every other expression tells nothing. A comparison with a literal other than `null` does not narrow.

"Not null" changes the type of `r` from `T?` to `T`. It says nothing about presence: when `r is null` is false, a possibly missing `r` is still possibly missing.

The result of a test holds in these places.

| Test | Holds in |
|---|---|
| `a` of `a and b` | `b`, as true |
| `a` of `a or b` | `b`, as false |
| `c` of `x if c else y` | `x` as true, `y` as false |
| `when` of an operation or a group | The whole operation or group, as true: its title, arguments, policies, outputs, hooks and steps |
| `when` of `collect` and of a section | `key`, `item` and `text`, as true |
| `when` of a list comprehension | The projection, as true |

A binding never changes. What is known about a reference stays true everywhere inside that place.

## 8.8. Equality, ordering and membership

`a == b` and `a != b` have the type `bool`. Both operands have the same type, or one of them has the nullable form of the type of the other, such as `int?` and `int`. The literal `null` can be compared with a value of any nullable type. Other combinations, such as an `int` with a `string` or with a `float`, are the error `RCL2306`, at the operator.

| Type | Two values are equal when |
|---|---|
| `int`, `float`, `bool`, `duration` | They are the same number or truth value |
| `string` | They have the same code points. No normalization takes place |
| `datetime` | They are the same instant |
| `bytes` | They have the same octets |
| `null` | Always |
| `T?` | Both are null, or neither is and the values are equal |
| `list[T]` | They have the same length and equal elements at every index |
| `map[T]` | They have the same keys and equal values for every key |
| A record | Every field is missing in both, or present in both with equal values |
| `any` | They have the same dynamic type and are equal by the rule of that type |

Under `any`, the integer `1` and the float `1.0` are different values. A value of the type `any` can be compared with a value of any data type.

A possibly missing operand is the error `RCL2303` (section 5.7). Inside a record a missing field equals a missing field and nothing else.

An operand whose own type is unknown, such as `[]` or `{}`, always takes the type of the other operand (section 4.11), and the rules below are not for it. Another operand that is written as braces without a type, or as a list or a list comprehension in square brackets, can take it too. Parentheses around the operand do not matter. The first rule that applies decides:

1. If the comparison is valid with the own type of the operand, the operand keeps this type.
2. If the other operand is written as braces without a type or in square brackets too, neither of them gives the other a type.
3. Braces take a record type, a map type and `any`, and a list takes a list type and `any`. `?` is ignored. This type is the expected type of the operand, so the operand follows the rules of a place with this type and has its errors (sections 4.10 and 11.2).
4. Another type gives nothing.

Where nothing gives the operand a type, the comparison has the error that it has with the own types: an error inside the operand, or else `RCL2306`, at the operator.

The examples have these names:

```rcl
type Server:
    host: string
    port: int = 22

param labels: map[string]
param ratios: list[float]
param server: Server
param data: any
```

| Comparison | Result |
|---|---|
| `labels == {tier: "web"}` | Compares two maps |
| `labels == {tier: 1}` | `RCL2301`, at `1` |
| `ratios != [1, 2]` | Compares two lists of the type `list[float]` |
| `server == {host: "db"}` | Compares two records of the type `Server`. The field `port` is not given, so it is `22` |
| `server == {port: 80}` | `RCL2203`, at `port`: the field `host` is not given |
| `data == [1, 2.5]` | Valid without the type `any`, so the operand is a `list[float]` with the elements `1.0` and `2.5` |
| `data == [1, "a"]` | The elements have no common type. With `any` the operand is a list with an `int` and a `string` |
| `{a: 1} == {a: 2.5}` | `RCL2306`: both operands are written as braces |
| `labels == ["web"]` | `RCL2306`: a map type is no type of a list |
| `labels == [1, "a"]` | `RCL2301`, at `"a"`: the elements have no common type |

`<`, `<=`, `>` and `>=` take two operands of the same ordered type (section 4.8). Strings are ordered by code point. Lists, maps, records and `bool` have no order. Other operands are the error `RCL2306`, at the operator.

`x in c` and `x not in c` take:

| Right operand | Left operand | True when |
|---|---|---|
| `list[T]` | `T` | An element equals `x` |
| `map[T]` | `string` | `x` is a key |

Other operands are the error `RCL2306`, at the operator. A test for a part of a string is the function `contains`. For a list that is written in brackets, the type of `x` is the expected type of its elements (section 4.11).

`x is T` is true when `x` has the type `T`. It serves a value of the type `any` or of a nullable type, and it narrows the type of `x` (section 8.7). For `any` the test is dynamic and complete: `x is list[string]` checks every element.

`T` is a data type that the value could have: any data type if `x` has the type `any`, and otherwise a type that is assignable to the type of `x`. Another type is the error `RCL2306`, at the word `is`.

The test is false for a missing `x`. For a value of the type `any`:

| `T` | The test is true when the value |
|---|---|
| A scalar type or `bytes` | Has this type |
| `U?` | Is null, or `is U` |
| `list[E]` | Is a list and every element `is E` |
| `map[E]` | Is a map and every entry `is E` |
| A record type | Is a map, every key is a field of the type, every field that is not optional is a key, and every entry `is` the type of its field. A default does not stand in for a key |
| `any` | Always |

## 8.9. Choosing a value with match

`match` chooses one of several values by comparing a subject with constant patterns.

```rcl
param system: string

values:
    family: match system
        "debian", "ubuntu": "debian"
        "rhel", "rocky", "almalinux": "redhat"

    packages: match family
        "debian": ["apache2", "ca-certificates"]
        "redhat": ["httpd", "mod_ssl", "ca-certificates"]

    unit: match family
        "debian": "apache2.service"
        else: "httpd.service"
```

- The subject has the type `string`, `int` or `bool`. It is evaluated once. A subject of another type is the error `RCL2301`, at the subject.
- A pattern is a literal of the type of the subject: a string without insertions, an integer with an optional minus sign, `true` or `false`. A pattern of another type is the error `RCL2301`, at the pattern. A string with an insertion is the error `RCL1204`, at its opening quote.
- A case can list several patterns. A pattern occurs only once in a `match`: a second one is the error `RCL2309`, at the second.
- The value of the `match` is the value of the case that has a pattern equal to the subject. Only that value is evaluated.
- `else` is the last case. It is chosen when no pattern is equal.
- Without `else`, a subject that equals no pattern is the error `RCL4010` of the evaluation, at the subject. The error names the subject and its value.
- The values of all cases have a common type, as the elements of a list do (section 4.11). It is the type of the `match`.

A case can hold any value, including a block and another `match`.

```rcl
values:
    modules: match family
        "debian": "/usr/lib/apache2/modules"
        "redhat": match machine
            "x86_64", "aarch64": "/usr/lib64/httpd/modules"
            else: "/usr/lib/httpd/modules"
```

The subject can be a number or a truth value.

```rcl
exec ["systemctl", "is-active", "--quiet", unit] as active:
    readOnly: true
    okCodes: [0, 3, 4]

values:
    state: match active.exitCode ?? -1
        0: "running"
        3: "stopped"
        4: "unknown"
        -1: "not started"

    action: match enabled
        true: 'enable'
        false: 'disable'
```

`match` is written on its own lines, like `collect`. A choice inside a line uses `if ... else`.

A `match` step chooses steps in the same way (section 14.9).

## 8.10. Constant expressions

A constant expression is a literal, a package constant (section 13.2), or an operator, a standard function, a list, a record or a map applied to constant expressions only. It contains no name of a parameter, value, result or resource, and no call of `render`.

The checker evaluates every constant expression that is not an operand or an argument of a larger constant expression. If the evaluation fails, the checker reports the error of the evaluation with its own code, for example `RCL4002` for `1 / 0`, or `RCL4001` for a sum outside the range of `int`.

It does so wherever the expression stands, also in a branch or a case that no run may ever take. In a constant expression the rules of evaluation hold: `false and 1 / 0 == 0` is `false` and has no error.

The values that a check computes so have a limit of size ([values.md](values.md), section 18). Above it, the check can stop with `RCL4012`.

The checker also checks a constant argument of a call that is not constant as a whole against the limits of its contract (section 8.6, step 9). `take(items, -1)` is the error `RCL4005` before the program runs.

The default of a record field must be a constant expression. Another expression is the error `RCL2208`, at the first name or call in it that is not constant.

---

# 9. Pipelines

## 9.1. Basic syntax

A pipeline applies functions to a value, from left to right.

```rcl
values:
    old: ls.stdout
        |> trim
        |> lines
        |> sort
        |> reverse
        |> drop(keep)
```

This expression is the same as:

```rcl
values:
    old: drop(reverse(sort(lines(trim(ls.stdout)))), keep)
```

A stage continues the line before it when it starts with `|>` and is indented further than the property or the statement that it continues. Empty lines and comment lines can stand between stages. A line that starts with `|>` in another place is the error `RCL1101`, at the `|>`.

## 9.2. Argument insertion

The value on the left becomes the first positional argument of the function of the stage.

| Pipeline | Equivalent expression |
|---|---|
| `x \|> trim` | `trim(x)` |
| `x \|> trim()` | `trim(x)` |
| `x \|> drop(5)` | `drop(x, 5)` |
| `x \|> join(", ")` | `join(x, ", ")` |
| `x \|> json.decode[Server]` | `json.decode[Server](x)` |
| `x \|> json.decode[Server](at: "/data")` | `json.decode[Server](x, at: "/data")` |

Each stage is evaluated once.

## 9.3. Generic functions

```rcl
exec ["list-servers", "--json"] as listing

values:
    servers: listing.stdout
        |> json.decode[list[Server]]
        |> sortBy("name")
        |> take(10)
```

The checker gives the type of the result of each stage to the next stage as the type of its first argument:

| Stage | Input | Output |
|---|---|---|
| `listing.stdout` | | `string` |
| `json.decode[list[Server]]` | `string` | `list[Server]` |
| `sortBy("name")` | `list[Server]` | `list[Server]` |
| `take(10)` | `list[Server]` | `list[Server]` |

## 9.4. Pipeline precedence

The pipeline has the lowest precedence of all operators and associates to the left.

```rcl
values:
    title: primaryTitle ?? fallbackTitle |> trim
```

is the same as:

```rcl
values:
    title: trim(primaryTitle ?? fallbackTitle)
```

Parentheses apply another operator to the result of a pipeline.

```rcl
exec ["systemctl", "start", "app"], when: (status.stdout |> trim) == "inactive"
```

```rcl
values:
    first: (servers |> sortBy("name"))[0]
```

## 9.5. Restrictions

A stage of a pipeline names a function. A name that is no function is the error `RCL2003`, at the name. An operation or a module is no function: this is not valid.

```rcl
values:
    data: endpoint
        |> http.get
        |> json.decode[Inventory]
```

A pipeline runs no operation and no scenario, and it has no effect on a machine.

---

# 10. Strings

## 10.1. String forms

| Form | Insertions | Escapes | Lines |
|---|---|---|---|
| `"..."` | Yes | Yes | One |
| `'...'` | No | A doubled apostrophe | One |
| `\|` | No | No | Several |
| `f\|` | Yes | `$$` only | Several |
| `>` | No | No | Several, folded |
| `f>` | Yes | `$$` only | Several, folded |

A string in quotes stands on one line. The last four forms are block literals: a marker at the end of a line, and the lines of text below it (section 10.5).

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

A string in double quotes, and a block literal whose marker starts with `f`, can insert values.

| Form | Inserts |
|---|---|
| `$name` | The value of the name. The name is one identifier |
| `$(expression)` | The value of the expression |
| `$[expression]` | Fragments: the texts of a list, each on lines of its own. Only in a block literal (section 22.2) |
| `$$` | A dollar sign, and nothing is inserted |

```rcl
message "Configuration: $name.conf"
message "Version: $(check.stdout)"
message "Found $(len(servers)) servers"
message "Region: $(region ?? 'default')"
```

`$name.conf` inserts `name` and keeps `.conf` as text. A field is inserted with `$(...)`.

| Source | Result for `name` = `"web01"` |
|---|---|
| `"$name"` | `web01` |
| `"$$name"` | `$name` |
| `"$$(name)"` | `$(name)` |
| `"$$$name"` | `$web01` |
| `'$name'` | `$name` |

- A `$` that is not followed by a letter, `_`, `(` or `$` is the error `RCL1005`, at the dollar sign. In a block literal, `[` can follow it too. `$[` in a string in quotes is therefore `RCL1005`.
- `$(` must be closed on the line where it starts. In a string in quotes, the string is then not closed: `RCL1004`, at its opening quote. In a block literal it is `RCL1005`, at the dollar sign.
- The inserted value has a scalar type: `string`, `int`, `float`, `bool`, `duration` or `datetime` (section 4.8). A value of another type is the error `RCL2301`, at the expression: for `$name`, at the name. A list, a map, a record, `bytes` and a value of the type `any` are such values; they are converted or joined first. A value that can be missing is `RCL2303`, and one that can be null is `RCL2304`, at the same position.
- The text of an inserted value is the text that `convert[string]` gives for it ([values.md](values.md), section 9).
- Every insertion is evaluated once, in the order of the source. The text that it inserts is never read again for insertions.

| Type | Text | Example |
|---|---|---|
| `string` | The string itself | `web01` |
| `int` | Decimal digits, with `-` for a negative number | `8080` |
| `float` | The shortest decimal number that gives the same float, always with a `.` or an exponent | `0.75`, `2.0`, `1e+21` |
| `bool` | `true` or `false` | `true` |
| `duration` | Whole numbers and units from `h` down to `ns`, without zero parts | `1h30m`, `1s500ms`, `0s` |
| `datetime` | RFC 3339 in UTC with `Z` | `2026-03-01T12:00:00Z` |

In a command line the value of an insertion is not part of a text. It becomes a word of the command (section 12.10).

## 10.5. Block literals

A block literal is a string of several lines. Its marker ends the line of its key, and its text is the lines below, indented further.

```rcl
file "/usr/local/bin/hello":
    mode: 0o755

    content: |
        #!/bin/sh

        echo "Hello, $USER"
        echo "Directory: $(pwd)"
```

The text of a block literal without `f` is opaque to the language. Comments, keywords, dollar signs, quotes, backslashes and pipeline operators are text.

- The marker is `|`, `f|`, `>` or `f>`, optionally followed by `+` or `-` (section 10.7). It is the last token of its line: only spaces and a comment can follow it. Such a comment belongs to the source, not to the text.
- A marker stands where the grammar takes a value that can be a block, the production `Value` of [grammar.ebnf](grammar.ebnf): a field, a value of `values`, an argument in the block of an invocation, `output`, `item` of `collect`, a case of `match`, an element of a list block, the body of a template and its sections (section 22), and the input and the expected value of a test. After `output` with a type, it follows the `=`.
- In every other place, such as after `when:`, on the line of a head (section 39.3) and as the default of a parameter, a marker is the error `RCL1101`, at the marker. Inside parentheses, square brackets and braces `|` and `>` are never a marker.
- A block literal is the whole value. A pipeline cannot continue it (section 33.14).

## 10.6. Runcil inside Runcil

```rcl
file "generated.rcl":
    content: |
        param name: string = "world"

        file "greeting.txt":
            content: f|-
                Hello, $name!
                Price: $$5
```

The outer scenario does not evaluate the expressions of the generated scenario. Only the indentation ends a block literal, so its text can hold further block literals without new delimiters.

`quote.rcl` writes a value as a string literal of Runcil, for a scenario that a text with insertions generates ([values.md](values.md), section 15.2).

## 10.7. Indentation and chomping

The text of a block literal is indented by four spaces more than the key that introduces it. This indentation is its margin. The key is the first token of the line of the marker. On the line of a `-`, it is the key of the block of fields that starts there (section 11.3), or the `-` itself.

- The margin is removed from every line of the text. Spaces after the margin, and spaces and tabs at the end of a line, are text.
- The text ends before the first line that holds a character other than a space or a tab and is indented less than the margin. That line continues the source. If no line of text comes before it and it is indented further than the key, it is the error `RCL1006`, at the start of the line.
- A line that holds only spaces and tabs keeps what stands after the margin. If nothing stands there, it is an empty line.
- Every line break of the text is one line feed, also where the source has a carriage return and a line feed.
- Empty lines before the first line of text and between lines of text belong to the text.

The marker decides what happens at the end of the text:

| Marker | The end of the text |
|---|---|
| `\|-` | No line feed |
| `\|` | One line feed, if the text has a line that is not empty |
| `\|+` | One line feed after the last line that is not empty, and one for each empty line after it |

The same modifiers apply to `f|`, `>` and `f>`. A block literal without a line that is not empty is the empty string, unless its marker has `+`.

Empty lines at the end of a block literal belong to its text only with `+`. Otherwise they are empty lines of the source.

## 10.8. Folded blocks

```rcl
message:
    text: f>-
        Version $release of $application has been
        deployed to $(len(servers)) servers
        in the $environment environment.
```

A folded block joins lines into paragraphs. An ordinary line is not empty, starts with neither a space nor a tab, and is not the line of a fragment insertion (section 22.2).

- One line break between two ordinary lines becomes a space.
- Between two ordinary lines, each empty line gives one line feed. An empty line separates paragraphs.
- Every other line break stays: around a line that is indented further than the margin, around the line of a fragment insertion, and at the start of the text.

Folding works on the lines of the source. A line feed that an insertion brings is never folded.

## 10.9. Exact long strings

```rcl
values:
    endpoint: (
        "https://$host/api/v2"
        + "/applications/$application"
        + "/releases/$release"
    )
```

A long string of one line is written as strings in quotes joined with `+`, inside parentheses (section 3.5). Two string literals next to each other are never joined: `"a" "b"` is the error `RCL1101`, at the second.

## 10.10. Processing order

1. The scanner finds the lines of the text and removes the margin.
2. Every line break becomes a line feed.
3. Folding joins lines, for `>` and `f>`.
4. The marker decides the end of the text.
5. Insertions and fragments are evaluated, in the order of the source.

An inserted value is never evaluated again.

---

# 11. Collections

## 11.1. Lists

A list is written in square brackets, or as a block of elements that each start with `-`. A list comprehension (section 11.5) also uses square brackets.

```rcl
values:
    ports: [80, 443, 8080]

    servers:
        - "web01"
        - "web02"
        - "web03"
```

- A comma after the last element in brackets is allowed.
- A list keeps the order of its elements. They are evaluated from left to right, and from the top down.
- The elements have a common type, or get the expected type (section 4.11).
- An empty list has no type of its own. Its place gives it one (section 4.11), as in `param servers: list[string] = []`. Where nothing gives a type, `[]` is the error `RCL2307`, at the `[`.
- A `-` starts an element when a space or the end of the line follows it. The element is an expression on the line of the `-`, or a block of fields that starts there (section 11.3).

## 11.2. Maps and records

A block of fields usually has a key, a colon and a value on each line. A record field can also use the shorthand below. Braces hold the same fields as an expression, on one line or over several: `{name: "web01", port: 80}`.

```rcl
param stage: string
param dir: string

values:
    server:
        name: "web01"
        "max-connections": 100

exec "make install":
    env:
        "PREFIX": "/opt/app"
        "APP_$stage": "1"
        PATH: "/usr/bin"
        "$(upper(stage))_DIR": dir
```

`server` has no expected type, so its block is a record with the fields `name` and `max-connections`. `env` of `exec` has the type `map[string]`, so its block is a map. Its keys are the literal strings `PREFIX` and `PATH`, and two strings with insertions.

A block of fields and braces mean the same in every place that takes both. Where a value stands, the expected type decides what they are. After `policy`, `args`, `using` and `outputs` no value stands: the block or the braces hold the fields of the property (see "Properties that hold fields" below).

| Expected type | The block or the braces are | Rules |
|---|---|---|
| A record type | A record of that type | The rules of section 4.4. A required field that is not given is `RCL2203`, at the first key, or at the opening brace of `{}` |
| `map[E]` | A map | Every value has the expected type `E`. `{}` is the empty map |
| `map[T]` of a function, with a type parameter `T` | A map | The values and the other arguments give `T` (section 8.6). `{}` is the empty map |
| `T?` | As for `T` | |
| `any` | An anonymous record that is assigned to `any` | Every value has the expected type `any`. The record becomes a map ([values.md](values.md), section 11.2), and `{}` an empty map |
| None | An anonymous record | The fields have the types of their values, in the order of the source. A possibly missing value makes its field optional. `{}` alone has no type (see "Empty braces" below) |
| Another type | | `RCL2301`, at the first key of the block, or at the opening brace |

Braces after a type have that type in every place, whatever is expected there (section 4.4): `map[int] {http: 80}` is a map also where nothing is expected.

The check decides this once, where the block or the braces stand, and no later use changes it. Without an expected type and without a written type they are an anonymous record, and a record is not assignable to a map (section 4.10):

```rcl
values:
    settings: {MODE: "test"}
    variables: map[string] {MODE: "test"}

exec "make", env: {MODE: "test"}
exec "make", env: variables
```

`settings` is a record with the field `MODE`, and `variables` is a map. `exec "make", env: settings` is the error `RCL2301`, at `settings`. In a comparison the other operand can give the braces their type: `variables == {MODE: "test"}` compares two maps (section 8.8).

A key of a map is a string:

- A bare identifier supplies its spelling as a literal string. `PATH: "/bin"` uses the key `PATH` even if a parameter named `PATH` exists. A dotted key such as `web.http` supplies a literal key at each level (section 39.4).
- A key in single quotes is a literal string. A key in double quotes can insert values: `"APP_$stage"`, `"$(upper(stage))"` or `"$(server.name)"`. Write `"$name"` to use a binding as a key. The value in the insertion follows the usual conversion rules. `'$name'` and `"$$name"` spell a literal dollar sign. A dot produced by an insertion never splits a key.
- A key cannot be a parenthesized expression, `$name` or `[name]`. A record key cannot contain an insertion (section 33.15).
- Between braces the keys of a map have the same forms and the same rules: `{PATH: "/usr/bin", "APP_$stage": "1"}`. A dotted key stands in a block only.
- An inserted value must be present and public, because keys show in events. A missing value is `RCL2303` (section 5.7). A value that is not public, also one that `expose` marks, is `RCL2401` (section 24.4), at the inserted expression.
- For each entry, evaluate the key and then the value, in source order. A bare key needs no variable read. Build the map after evaluating its entries.
- Normalize bare, single-quoted and double-quoted static keys before duplicate checking. `key` and `"key"` are the same constant key; report `RCL2204` at the second. Keys that become equal only when the scenario runs give `RCL4007` at the second key. No entry replaces another.

A key of a record, of a typed record and of an anonymous record is the name of a field:

- A key is an identifier, or a string literal in double or in single quotes for a name that is no identifier, such as `"max-connections"`. An identifier and a string literal with the same text are the same name: `port` and `"port"`.
- Such a string literal inserts no value: `$name` and `$(…)` in the key are the error `RCL1204`, at the opening quote. `$$` is a dollar sign, as in every quoted string.
- The check reports `RCL1204` for an interpolated record key, because only the expected type says whether a block or braces are a map (section 33.15). The syntax rejects a parenthesized key in every block and between braces.
- A key that occurs twice in one block is the error `RCL2204`, at the second key.
- The values are evaluated in the order of the source.

The keys of a `values` block and the properties of an invocation are names as well. Their grammar has no other form (sections 8.1 and 12.5).

### Field shorthand and record literals

A name on its own in an indented record block stands for a field with that name and a read of the value with the same name. The read uses the scope of the expression. Fields of the record being built do not declare variables.

```rcl
param name: string
param port = 80
output:
    name
    port
    tls: port == 443
```

Braces hold the fields as an expression. The output above can also be written as follows.

```rcl
param name: string
param port = 80
output: {name, port, tls: port == 443}
```

- A shorthand field `name` means `name: name` at the position of that name. Apply the same name resolution, field order, duplicate, optional, null, default and unknown-field rules. For example, an unbound name is `RCL2001` at the name. A field in quotes always needs a value.
- Shorthand is available in an indented record block, including a typed block of a record type, and between braces, also after a type. A line of fields has no shorthand. An unbraced name on the same line as the head is still an ordinary value. Thus `output: name` returns the value, and `output: {name}` returns a record. The same distinction applies after a list dash.
- Braces can stand anywhere an expression can stand. On one line a comma separates two fields, and a final comma is optional. Over several lines a line break separates them (see below). Each explicit value is an expression. The keys follow the rules above for the keys of a map or of a record, by what the braces are. Only a block admits a dotted key. A `forward` stands between braces after a type (section 18.5). Braces without a type take none, as a block of fields without a type takes none: `{forward base}` is the error `RCL1101`, at `base`.
- The expected type decides what the braces are, by the table above, as it does for a block. Braces after a type are a typed record literal or a typed map literal, which has its type with every expected type (section 4.4).
- A map has no shorthand. A shorthand field in a map, in a block or between braces, gives `RCL2301` at its name. Shorthand never declares a binding in `values`, an operation property or a field of a type. An entry of `policy`, `args`, `using` and `outputs` can be a shorthand field (see "Properties that hold fields" below).

### Empty braces

A block has at least one field. So the record without given fields and the empty map are written with braces: `{}`.

| Place | `{}` is |
|---|---|
| After a type | A value of that type: `Limits {}`, `map[int] {}` (section 4.4) |
| A record type is expected | A record of that type. Its fields take their defaults, and a required field is `RCL2203`, at the opening brace |
| `map[E]` is expected, also as a parameter `map[T]` of a function | The empty map |
| `any` is expected | An empty map |
| Nothing is expected | See below |

Without an expected type, `{}` does not say whether it is a map or a record. It has no type of its own, as the empty list `[]` has none. Section 4.11 says which places give it one: the other operand of `==` and `!=`, as in `labels == {}`, and the other parts where parts must agree, as in `labels ?? {}`, `[labels, {}]` and `labels if known else {}`. That type is then its expected type, and the table says what `{}` is.

Where nothing gives a type, `{}` is the error `RCL2307`, at the opening brace: `param labels = {}`, a binding `labels: {}` of `values`, `[null, {}]` and `{} == null`. The author writes the type: `param labels: map[string] = {}`, or `map[string] {}`.

Braces with at least one field take a type in this way only from the other operand of `==` and `!=`: `labels == {tier: "web"}` compares two maps (section 8.8). Where parts must agree they are an anonymous record. So `known ?? {tier: "web"}` for a `known` of the type `map[string]?` is the error `RCL2301`, at the opening brace, and the author writes `known ?? map[string] {tier: "web"}`.

A function with a map as a parameter expects a map (section 8.6). `merge(labels, {})` and `merge(labels, {tier: "web"})` each have two maps as arguments, and `keys({a: 1})` has one. In `len({})` the braces are a map too, but nothing gives the type of its values: `RCL2307`, at the opening brace. A parameter whose type is a type parameter alone, such as that of `json`, expects nothing.

### Properties that hold fields

The properties `policy`, `args` and `using` of an invocation, `policy` of a group, `outputs` of an invocation, a group, a case and a file, and the entries `policy` and `args` of `defaults` hold fields. They take a block of fields or braces, and both mean the same. These four invocations are equal:

```rcl
exec "make", policy: {attempts: 3, delay: 5s}

exec "make":
    policy: {attempts: 3, delay: 5s}

@[policy]: {attempts: 3, delay: 5s}
exec "make"

exec "make":
    policy:
        attempts: 3
        delay: 5s
```

- An entry between the braces is the entry of the block with the same key: a policy, an argument, a binding of a secret or of a session, or a field of the output. The rules, the expected type of its value and the positions of its errors are the same. A policy that does not exist is `RCL2202` at its name in both forms.
- The keys are the names of fields, as the keys of a record are. A shorthand field stands in both forms: `outputs: {revision, code: result.exitCode}`. Between braces no dotted key stands, and no `forward`.
- `{}` gives no entry. `policy: {}`, `args: {}` and `using: {}` give nothing, and `outputs: {}` gives an output that is a record without fields.
- The braces are the whole value and have no type before them. Another value, such as `policy: strict`, `policy: Policy {attempts: 3}` or `policy: ({attempts: 3})`, is the error `RCL1101`. In `defaults` it is `RCL1202`, at the value (section 39.5).
- On the line of the head only the braces stand (section 39.3).

### Braces on several lines

```rcl
values:
    web: Server {
        # The address of the service.
        host: "10.0.0.11"
        port: 8080
        url: "https://" +
            host
        tags: [
            "web",
            "public",
        ]
    }
```

Between braces a line break ends a field, as a comma does (section 33.14, rule 5). The rule is the same for braces with a type and without one, and for a record and a map.

- The value of a field starts on the line of its key. A key with its value on the next line is the error `RCL1101`, at the end of the line of the key.
- A line break ends no field inside parentheses and square brackets, where line breaks have no meaning (section 3.5): a list, a call and an expression in parentheses go on over lines. Braces inside braces follow this rule on their own.
- A line break ends no field after an operator that needs a right operand: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `??`, `|>`, `and`, `or`, `not`, `in`, `is`, `if`, `else` and `has`. The next line goes on with the value. A word after a dot is the name of a field, as in `step.in`, and ends its line.
- A line that starts with an operator does not go on with the line before it. It is the error `RCL1101`: at the operator, or at the end of the line before it where the expression there is not complete, as before `else`. A stage of a pipeline does not start a line between braces either: rule 11 of section 33.14 joins such a line only outside brackets. Write the operator at the end of the line, or parentheses around the expression.
- A line break after the opening brace and after a comma separates nothing, and a line break before the closing brace ends the last field. So the fields can also end with commas, and a source with commas and line breaks stays valid. The canonical text over several lines has no commas ([format.md](format.md), section 6).
- A comment and an empty line between two fields separate nothing more.
- A `forward` between the braces of a typed record ends as a field does. Its source stands on the line of the word: `forward` alone on a line is the shorthand field `forward`.
- The value of a field between braces is an expression. A block of elements with dashes, a block of fields below a key and a block literal are the error `RCL1101` there. A record or a map with such a value is written as a block, or as a typed block (section 4.4).
- On one line two fields need their comma: `{name: "a" port: 80}` is the error `RCL1101`, at the second key.
- Square brackets and parentheses keep their commas. A line break separates nothing there, because an element can start with `-`, `(` or `[`, which would also go on with the element before it.

For every block of fields:

- A map has no order of its own: its entries are traversed in the order of their keys ([values.md](values.md), section 8.2).
- A block of fields can also stand on the line of its key: `env: "PREFIX": "/opt/app", "JOBS": "4"` (section 39.3). It cannot stand on the line of the head of an invocation. Braces can: `exec "make", env: {PREFIX: "/opt/app"}`.
- A key `a.b` is the key `a` with a block of fields that holds the key `b` (section 39.4). In a map, both segments are literal strings.

The values of a map have one type. The fields of a record can have different types.

## 11.3. Lists of records

An element of a list can be a block of fields. Its first field stands on the line of the `-`, and the other fields stand in the column of the first key.

```rcl
values:
    servers:
        - name: "web01"
          address: "10.0.0.11"

        - name: "web02"
          address: "10.0.0.12"
```

This is the same list as:

```rcl
values:
    servers:
        -
            name: "web01"
            address: "10.0.0.11"
        -
            name: "web02"
            address: "10.0.0.12"
```

A list with a type has plain elements. The type of the list gives each element its expected type (section 4.4):

```rcl
values:
    servers: list[Server]:
        - name: "web01"
          address: "10.0.0.11"
        - name: "web02"
          address: "10.0.0.12"
```

Without a type of the list, a typed element is a typed record literal, on one line or over several:

```rcl
values:
    servers:
        - Server {name: "web01", address: "10.0.0.11"}
        - Server {
            name: "web02"
            address: "10.0.0.12"
        }
```

| Source | Meaning |
|---|---|
| `- Server {name: "web01"}` | A typed element: a record of the type `Server` |
| `- name: "web01"` | A plain element. Below `servers: list[Server]:` it is a record of the type `Server`. Without an expected type it is an anonymous record |
| `- Server:` and a block, `- Server: "foo"` | A record with the field `Server`. No typed block stands after a dash |

The third row is never a typed element. After a dash, an identifier and a colon start a block of fields (section 33.14, rule 12), and the scanner does not know which names are types. If such a line were a typed block whenever `Server` is a type, the declaration of a type could change the meaning of a valid source. So the line has the same reading with every set of declarations. `runcil lint` points at the name when a type `Server` is in scope (rule `misleading-type-reference`, section 40.7). A typed block that starts with no key, such as `- map[int]:` and a block, is the error `RCL1101`, at the colon.

## 11.4. Indexing

```rcl
values:
    first: servers[0]
    region: labels["region"]
```

| Value | Index | Result |
|---|---|---|
| `list[T]` | `int` | The element. An index outside the list is the error `RCL4004`, at the opening bracket |
| `map[T]` | `string` | The entry, or a missing value |
| A record | A constant string | The field with this name, as `r.name` gives it. An unknown name is `RCL2002` |
| `any` | `int` or `string` | [values.md](values.md), section 11.2 |

An index of another type is `RCL2301`, at the index. An index on a record that is not constant is `RCL2208`. A value of another type cannot be indexed: `RCL2306`, at the opening bracket.

A field read `x.name` applies to a record, a result, an alias, a map and a value of the type `any`. A read on another value or of an unknown field of a record, result or alias is the error `RCL2002`, at the name.

On a map of type `map[T]`, `labels.region` means exactly `labels["region"]`. The identifier after the dot gives the literal key even if a variable has the same name. The result has type `T` and may be missing. Both forms have the same rules for presence, null and diagnostics (sections 5 and 8.7).

Use brackets to compute a key (`labels[region]`) or to read a key with punctuation (`labels["app.name"]`). To construct a computed key, use an interpolated string such as `"$region": value`. In `labels.app.name` there are two reads. The first must give a value on which the second read is allowed. A dot does not skip a missing or null map.

The function `at` reads an element that may not be there, and gives a missing value instead of an error:

```rcl
values:
    first: at(servers, 0) ?? "localhost"
```

## 11.5. Building a list with collect

`collect` builds a list from another collection.

```rcl
values:
    endpoints: collect
        each: server in servers
        item: "https://$server:8080"
```

`when` keeps only some elements:

```rcl
values:
    activeServers: collect
        each: server in servers
        when: server.enabled
        item: server.host
```

`item` can be a block, which builds a record for each element:

```rcl
values:
    targets: collect
        each: server in servers
        when: server.enabled

        item:
            name: server.name
            address: "$(server.host):$(server.port)"
```

- `each` names the variable of an element. A second variable before it gets the index of a list or the key of a map: `each: i, server in servers` (section 14.6).
- `collect` has exactly one `each` and one `item`, and at most one `when` and one `key`. A part that is missing is the error `RCL1202`, at the word `collect`. A part that occurs twice is `RCL1201`, at the second.
- The variables are visible in `when`, `key` and `item`.

### List comprehensions

An expression can build a list with `[projection for name in source when condition]`. The filter `when condition` is optional.

```rcl
param servers: list[string?]
output:
    available: [upper(s) for s in servers when s has value]
    summary: join([s ?? "offline" for s in servers], ", ")
```

The first field above has the same value as this block.

```rcl
param servers: list[string?]
output:
    available: collect
        each: s in servers
        when: s has value
        item: upper(s)
```

- A `for` after the first complete expression, without a comma, starts a comprehension. Keep `for` and `when` available as names. Each of the projection, source and filter is an expression, including a conditional or another comprehension. There is one name and no trailing comma. Use a `collect` block for two names, a block item or a map result.
- Evaluate the source once. It must be a present list or map. Use the same values and order as a single name in `each` (section 11.7). A value of another type gives `RCL2301` at the source. An empty list literal still needs its own element type.
- The name is local to the filter and projection. It is invisible in the source and after the closing bracket. A binding that hides a visible name is `RCL2007` at the binding. An unknown name is `RCL2001` at its use.
- Evaluate the filter before the projection for each element. A filter must be a present `bool` (`RCL2301` for another type, at the condition). Check the projection with the filter assumed true. Evaluate it exactly once for each accepted element and never for a rejected element.
- The projection follows the rules for the `item` of a list-producing `collect`, including presence, nullability and the expected element type. Diagnose an invalid projection at its expression. The result is a list of the projected type, empty if the source is empty or the filter rejects every element.

## 11.6. Building a map with collect

```rcl
values:
    addresses: collect
        each: server in servers
        key: server.name
        item: server.host
```

With `key`, the result is a map. A key has the type `string`. Two elements that give the same key are the error `RCL4007` ([values.md](values.md), section 11.3).

## 11.7. Evaluation order

`collect`:

1. Evaluates its source once.
2. Binds an element, and its index or key.
3. Evaluates `when`.
4. Evaluates `key` and `item` for an element whose `when` is true, or for every element without `when`.
5. Publishes the collection when every element is done.

A list is traversed in its order. A map is traversed in the ascending order of its keys by code point ([values.md](values.md), section 8.2).

---

# 12. Operations

## 12.1. General form

```rcl
exec "make install" as build:
    workdir: "/opt/app"
```

An invocation is a head, an optional primary argument, an optional name after `as`, an optional guard (section 14.1) and optional properties. The head names an operation, or the scenario of an imported module (section 13.3). The contract of the operation, or the parameters of the module, decide which arguments it takes and which of them are required.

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

The block of an invocation holds arguments and structural properties. A structural property belongs to the language, not to the contract of the operation. This part has these:

| Property | Meaning |
|---|---|
| `when` | The guard: the operation runs only if it is true (section 14.1) |
| `title` | What the operation does, in words (section 12.8) |
| `each` | Runs the operation once for every element of a collection (section 14.2) |
| `concurrency`, `maxFailures` | How many iterations run at the same time, and after how many failures no further one starts (sections 15.4 and 15.5) |
| `sharedLimit` | How many executions of this step run at the same time in the whole run (section 15.10) |
| `policy` | The policies (chapter 21) |
| `notify` | The handlers that a change notifies (section 27.1) |
| `deferHandlers` | With `true`, the caller of a module runs the handlers of the module at its own end (section 27.8). An operation of the library does not take it |
| `on failure`, `always` | The hooks (section 27.3) |
| `output`, `outputs` | The published output of the operation (sections 16.5 and 16.6) |
| `args` | Arguments by their names, also an argument whose name is a structural property (section 12.9) |
| `sensitive` | The fields of the result that are sensitive (section 24.3) |
| `using` | The secrets of a module invocation (section 24.4) |

The words of the table are never names of arguments in the block, on the line, before the invocation or in `defaults` (section 33.12). An argument with such a name is given in `args`.

Each structural property occurs at most once: in the block, on the line and before the owner together. A second one is the error `RCL1201`, at the second. `output` and `outputs` exclude each other (section 16.6).

All properties of the table but the hooks can also stand on the line of the head (section 39.3). On the line, `output` has no type, and `policy`, `args`, `using` and `outputs` have braces: `exec "make", policy: {attempts: 3, delay: 5s}` (section 11.2).

Every structural property and every argument can also stand before the invocation as a prefix property, with the value that it takes in the block: `@[when]: ready` or `@[policy.timeout]: 30s` (section 39.12).

The guard is evaluated first. If it is false, the operation is skipped: it does not run, and its other properties are not evaluated.

## 12.6. Environment variables

`env` of `exec` is a map of the type `map[string]`. Its entries are added to the environment of the process, and an entry replaces a variable with the same name (operations.md, section 3.2). A bare key is its literal spelling. Use an interpolated string to compute a variable name (section 11.2).

```rcl
param environment: string

exec ["deploy", "--all"]:
    env:
        "APP_ENV": environment
        "LOG_LEVEL": "info"
```

On the line of the head the map is written with braces (section 11.2):

```rcl
exec "make", env: {MODE: "test"}
```

## 12.8. Titles

An operation can say what it does, for the person who watches the run.

```rcl
param name: string

exec ["apt-get", "install", "--yes", name]:
    title: "Installing $name"
```

The title can also stand on the line of the head and before the invocation (sections 39.3 and 39.12):

```rcl
param name: string
param enabled: bool

exec ["apt-get", "install", "--yes", name], title: "Installing $name"

@[title]: "Installing $name"
exec ["apt-get", "install", "--yes", name] when enabled
```

- The value is an expression of the type `string`. Another type is the error `RCL2301`, at the value. The check applies also when the guard is false.
- It can use what the arguments of the operation can use, also the names of `each`. It cannot use the `result` of the operation (`RCL2009`). A result of an earlier step follows the usual rules: a value that can be missing is `RCL2303` (section 5.7).
- It is evaluated once for every execution: after the guard was found true, and before the policies and the arguments. If the guard is false, it is not evaluated. Another try uses the same title.
- If its evaluation fails, the execution fails with that error, and the operation does not start: it has no try, and its hooks run ([execution.md](execution.md), section 2). Nothing stands in the place of a title that could not be evaluated.
- A title in single quotes is literal: `'Costs $5'` holds a dollar sign.
- A title creates no scope, and it binds no name.

The engine reports the title in the events of the operation ([events.md](events.md)). How a tool shows an operation without a title is not defined by the language.

`description` is no structural property. It is an ordinary name of an argument, a parameter or a field. A documentation comment (section 3.4) is not a title either.

A group has a title too, and it must have one (section 15.1).

## 12.9. Binding and checking an invocation

The checker expands `exec.read` (section 39.11) before it applies defaults. An invocation is bound to the contract of its operation, and a module invocation to the parameters of the module in the same way. Every argument is checked on its own, so one invocation can have several diagnostics.

| Situation | Code | Position |
|---|---|---|
| The head names no operation and no module | `RCL2004` | See below |
| The invocation has a primary argument, and the operation or the module has no primary parameter | `RCL2201` | The primary argument |
| A name is no argument of the operation | `RCL2202` | The name |
| A required argument is not bound | `RCL2203` | The first name of the head |
| An argument is bound twice: by two properties, by a property and in `args`, or by the primary argument and by its name | `RCL2204` | The second binding |
| A value does not fit the type of its argument | `RCL2301` | The value, or its innermost part that does not fit |
| A value can be missing, where section 5.7 does not accept it | `RCL2303` | The value |
| A constant value is outside the limits of the contract | `RCL4005` | The value |

The rows do not exclude each other. An invocation with a primary argument that its operation cannot take, and with a required argument that is not bound, has both `RCL2201` and `RCL2203`. The second stands at the head and is therefore the first.

`args` holds arguments in the same way as the block itself, by their names, in a block or between braces. Inside `args`, the name of a structural property is the name of an argument:

```rcl
import "./publish.rcl"

publish:
    title: "Publishing the document"
    args:
        title: "Annual report"
```

The first `title` is the title of the step. The second is the argument `title` of the module. `args.title: "Annual report"` and `@[args.title]: "Annual report"` give the same argument (sections 39.4 and 39.12). An argument that `args` and another property both bind, or that the primary argument and `args` both bind, is bound twice: `RCL2204`, at the second binding. `args` is a property of an invocation, and the predeclared name `args` in an expression keeps its meaning (section 6.4).

A contract can limit an argument with `enum`, `minimum`, `maximum` and `minItems`. The checker tests a constant value against them. A computed value is tested when the operation is about to start. The operation then fails with the same code at the same position, and does not start.

An argument of type `bytes` with `utf8: true` also accepts a `string`, and so does a parameter of a module with the marker `utf8` (section 6.7). Its value becomes the UTF-8 bytes of the string, without an added line feed. A string that can be missing or null follows the rules of every argument (sections 4.10 and 5.7). Other arguments of type `bytes` still require bytes.

The position of `RCL2004` is the first part of the head that cannot be resolved:

- If the first name is the alias of a module, the alias of the prelude or a session, the parts after it name an operation behind it (sections 13.13, 25.8 and 28.8). The position is the first part after that name with which the rest of the head is no longer the beginning of such a name. A module exports the operations that it declares (section 13.17), so this is `run` in `lib.run "a"`, where `lib` is the alias of a module without an operation `run`.
- Otherwise the position is the first part with which the head is no longer the beginning of the name of an operation: `foo` in `foo.bar`, in `fs.foo` and in `exec.foo`.
- A head that is only the beginning of the name of an operation has the position of the first part of that name: `fs` in `fs` alone, in `sudo.fs` and in `p.fs`.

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

A command line is a string literal in the place of an argument whose contract allows one: the key `literal` with the value `command` ([contracts/README.md](contracts/README.md)). `cmd` of `exec` is such an argument, and so is a parameter of a module with the marker `command` (section 6.7). The checker splits the literal into words, and the words are the elements of the list. No shell reads the line, neither during the check nor during the run.

The literal can have every form of section 10.1. It is the whole value of the argument: the primary argument, or the value after the name of the argument. Every other expression of the type `string` is an ordinary value in this place, and it does not fit the type of the argument (`RCL2301`). That holds for a name, for a string in parentheses and for two strings that are joined with `+`.

```rcl
exec as build:
    cmd: "make --jobs 4 install"
    workdir: "/opt/app"

exec as backup:
    cmd: f>
        docker run --rm
        --volume $dataDir:/data
        $image backup
```

### Words

The rules work on the text of the literal after its escapes (section 10.2), or after the steps 1 to 4 of section 10.10 for a block literal, with its insertions. In a string in double quotes, `\"` is a quote of the command line, and `$$` is a dollar sign. In a string in single quotes, `''` is a quote of the command line. In a block literal every character is itself, and `$$` of `f|` and `f>` is a dollar sign. A line feed of a block literal is white space.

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
- `$[...]` has no meaning in a command line. In a block literal with `f` it is the error `RCL2503`, at its dollar sign.
- A dollar sign that the literal holds as a character, `$$` in double quotes and in a block literal with `f`, or `$` in single quotes and in a block literal without `f`, is no insertion. It is a character of the command line, and the next table decides if it may stand where it stands.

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

A pipeline, a redirection or a variable of the environment needs a shell (section 12.11). To give one of these characters to the program, write it between `'`.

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
| A list that is not a word by itself; `$[...]` | `RCL2503` | The dollar sign of the insertion |
| An insertion whose type is neither a scalar type nor `list[string]`, or whose value can be null or missing | As in every string (section 10.4) | The expression |
| No word at all, or a first word that is empty, where the argument needs a program | `RCL4005` | The literal |

A character that an escape gives has the position of the first character of the escape: `\"` at its backslash, `$$` at its first dollar sign, `''` at its first apostrophe. The position of a literal is its opening quote, or its marker.

The words follow the rules of the argument. For `cmd` there is at least one word, and the first word is not empty (operations.md, section 3.1). The checker tests the words that have no insertion. A word with an insertion is tested when the operation is about to start, like every computed value (section 12.9). A parameter of a module gives its words no rule: a literal without a word is the empty list, and the module tests the words when it runs (section 13.16).

The plan holds the words, not the literal: each word as the sequence of its pieces of text and its insertions. An implementation never splits a line while a scenario runs.

### Grammar

[grammar.ebnf](grammar.ebnf) gives the form of the text of a command line, from the production `CommandLine` on. The productions read the text of the literal after its escapes, or of a block literal after its folding and chomping. An insertion of the literal is one item of that text, `LineInsertion`, and not its characters.

A command line with only white space has one grammar reading and no words. Leading, repeated and trailing white space around words does not create an extra reading.

| Production | Holds |
|---|---|
| `Blank` | A character of white space |
| `Plain` | A character that is not white space, not a quote, and none of the ten characters of a shell (`ShellCharacter`) |
| `InSingle` | A character other than `'` |
| `InDouble` | A character other than `"`, `$`, `` ` `` and `\` |

A text that does not match `CommandLine` has an error of the table above: a quote that is not closed, or a character of a shell.

## 12.11. Scripts

The operation `sh` runs a shell script. A script can use pipelines, redirections or several commands.

```rcl
sh "pg_dump $database | gzip > $file"
```

A script is a string literal in the place of an argument whose contract allows one (`literal: script` in [contracts/README.md](contracts/README.md)). `script` of `sh` is such an argument. The checker prepares the script text and the variables for the shell.

- The text of the script is the text of the literal after its escapes, with a reference to a variable in the place of every insertion.
- Every insertion is a variable. The insertions of a literal are counted from 1 in the order of the source. Insertion `n` has the name `rcl_n`, and its value is the text of the inserted value (section 10.4).

The script above has two variables, `rcl_1` with the value of `database` and `rcl_2` with the value of `file`, and this text:

```text
pg_dump "${rcl_1}" | gzip > "${rcl_2}"
```

Three things follow.

- The text of the script is known before the run, and it is the same in every run. It is part of the plan. No value is ever a part of it.
- The shell receives each value in a variable. During normal expansion a semicolon, a quote or `$(...)` in a value stays data. Some places of a script are an exception: a shell evaluates the text of a value there, and can run a command in it. Only an `int` can be inserted in such a place (section "Values that a shell evaluates").
- The operation receives the variables in its argument `env`, after the entries that the invocation gives. A variable replaces an entry with the same name. The names `rcl_` with digits behind them belong to scripts.

[operations.md](operations.md), section 3.7, defines the operation `sh` and its shell. `sh` has the arguments `env`, `stdin`, `workdir`, `readOnly` and `okCodes` of `exec`, and its result.

### The reference

A shell splits the content of a variable into words, unless quotes around it forbid that. The checker therefore writes the reference to fit the quotes of the shell around the insertion.

It reads the text of the literal from its start and keeps a list of open contexts. The last one is the current context. At the start the list holds one context, `plain`.

| Current context | In the text | Effect |
|---|---|---|
| `plain` | `\` and the character after it | Both are passed over |
| `plain` | `'` | Opens `single` |
| `plain` | `"` | Opens `double` |
| `plain` or `double` | `${` | Opens a parameter expansion with the current quoting context |
| `plain` | `#` at the start of a word outside a parameter expansion | Opens `comment` |
| `plain`, `double` or `arithmetic` | `$((` | Opens `plain`, and `arithmetic` in it |
| `plain` | `((`, but not between `[[` and `]]` | The same |
| `plain`, `double` or `arithmetic` | `$[` | Opens `arithmetic`, up to its `]` |
| `plain` | `(` | Opens `plain` |
| `plain` | `)` | Closes the current context, unless it is the only one or this ends a pattern in `case` |
| `plain` | `<<` | A here-document follows: see below |
| `single` | `'` | Closes `single` |
| `double` | `\` and the character after it | Both are passed over |
| `double` | `"` | Closes `double` |
| `double` or `arithmetic` | `$(` | Opens `plain` |
| `arithmetic` | `\` and the character after it | Both are passed over |
| `arithmetic` | `${` | Opens a parameter expansion as in `double` |
| `arithmetic` | `(`, and `[` in `$[...]` | Opens `arithmetic` |
| `arithmetic` | `)`, or `]` in `$[...]` | Closes the current context |
| `comment` | A line feed | Closes `comment` |

The quotes `'` and `"`, `#` and `<<` have no effect in `arithmetic`, as a shell gives them none there. `$[...]` is an old form of `$((...))` that `bash` and `zsh` still read. The literal has it as `$$[...]`.

Two parentheses side by side are arithmetic for the rule, whatever stands behind them. A subshell at the start of another subshell or of a command substitution has a space between the two, as POSIX asks for: `$( (cd /tmp && ls) | wc -l)`.

For a parameter expansion, the checker follows the matching `}`, including nested expansions, quotes and escapes. In the word of an expansion such as `${name:-word}`, a `#` after a space is data. An insertion in that word follows the surrounding quotes. A command substitution inside the word starts a new `plain` context with its own words and comments.

Inside a command substitution, the checker recognizes the shell reserved words `case`, `in` and `esac` in their grammatical positions. The `)` after a pattern starts the body of that arm, even if the pattern has no opening `(`. An optional opening `(` of a pattern belongs to the pattern as well. Each nested `case` has its own patterns. For example, in `$(case x in x) echo word;; esac)` only the last `)` closes the substitution. For shells that count parentheses before they parse a substitution, write the optional `(` as in `case x in (x) echo word;; esac`.

Every other character changes nothing. `#` is at the start of a word when it is the first character of the text, or when the character before it is white space or one of `;`, `&`, `|`, `(`, `)`, `<` and `>`.

A character that is passed over has no effect of this table. It is not the `$` of `$(`, not a `<` of `<<`, and not the character before a `#`.

| Context of the insertion | Reference | The shell |
|---|---|---|
| `plain` | `"${rcl_n}"` | Takes the value as one word, or as a part of the word that the text around it forms |
| `double` | `${rcl_n}` | Takes the value as a part of the quoted text |
| `single` | `'"${rcl_n}"'` | The same: the quotes end before the value and begin again after it |
| `arithmetic` | `(${rcl_n})` | Computes with the number |
| The offset, the length or the index in a parameter expansion | `${rcl_n}`; between quotes, as those quotes say | The same |
| `comment` | `${rcl_n}` | Reads nothing |

The parentheses of `arithmetic` are needed for a negative number. `$((5-$n))` with the value `-3` would read `5--3`, and `--` is an operator that `ksh` and `zsh` do not accept there.

In the first three contexts the result is one and the same. The value becomes a part of the word of the shell in which the insertion stands, exactly as it is. The shell does not split it and expands no pattern in it.

```rcl
sh "tar -czf $archive --directory=$root 'data files' \"logs of $name\""
```

```text
tar -czf "${rcl_1}" --directory="${rcl_2}" 'data files' "logs of ${rcl_3}"
```

A dollar sign that the shell should read is written `$$`, as in every literal with insertions.

```rcl
sh "echo \"$$(date +%F): backup of $database done\" >> $$HOME/backup.log"
```

```text
echo "$(date +%F): backup of ${rcl_1} done" >> $HOME/backup.log
```

### Values that a shell evaluates

In some places `bash`, `zsh` and most versions of `ksh` read the text of a value as an expression after they expanded it. An expression can hold the index of an array, and an index can hold a command substitution. So `$((n + 1))` runs `id` if the value of `n` is `a[$(id)]`. Quotes do not help. `bash` is `/bin/sh` on macOS and on the Red Hat family. `dash` and BusyBox do not evaluate a value like this, but a script does not know which shell a machine has.

An insertion in one of these places has the type `int`: its text is a decimal number and nothing else. An insertion of another type is the error `RCL2503`.

| Place | Examples, with `$n` as the insertion |
|---|---|
| The context `arithmetic` | `$((n + $n))`, `((i = $n))`, `for ((i = 0; i < $n; i++))`, `$[1 + $n]` |
| The offset and the length of an expansion: after a `:` behind the name or the index that no `-`, `=`, `?` or `+` follows | `${v:$n}`, `${v:0:$n}` |
| The index of an array: in an expansion, in the name of an assignment, and before the `=` of an element in `name=(...)` | `${v[$n]}`, `v[$n]=x`, `v=([$n]=x)` |
| An operand of `-eq`, `-ne`, `-lt`, `-le`, `-gt` or `-ge` between `[[` and `]]` | `[[ $n -gt 3 ]]` |
| An argument of `let` | `let i=$n`, `let "i = $n + 1"` |
| An argument of `declare`, `typeset` or `local` after an option with `i`, `a`, `A` or `n`. For the elements of `name=(...)` only `i` counts | `declare -i i=$n` |
| The name of a variable: every argument of `read` or `unset`, also that of an option; the text before the `=` in an argument of `declare`, `typeset` or `local`; the word after `-v` in `printf`, `test`, `[` and `[[` | `read $n`, `unset "v[$n]"`, `declare "$n=x"`, `printf -v $n x` |
| The word after `>&` or `<&`, which `bash` up to 5.2 expands twice | `echo x >&$n` |

The insertion can stand between quotes, or in the word of an expansion such as `${v:-$n}`, in such a place. A command substitution there has its own words, and an insertion in it is judged by them: the argument of `wc` in `$(($(wc -l < $file) + 1))` takes every text.

The rule finds a command by its name, a word that starts a command, also after assignments and after `command` or `builtin`. It knows such a name, an option and an operator only without quotes. The target of a redirection belongs to no command: `read line < $file` is accepted. In `name[...]=` at the start of a command, white space does not end the word.

A string that holds a number is converted first. `parse[int]` fails if the text is anything else, and then the script does not start:

```rcl
param count: string

sh "echo $$(($(parse[int](count)) + 1))"
```

```text
echo $(((${rcl_1}) + 1))
```

The shell computes with integers of its own. `mksh` has 32 bits, and `dash` and `zsh` do not read the smallest `int`.

The check looks only at the place of the insertion. It does not follow a value, and it does not know every place of every shell. The shell evaluates a text also in these cases, and the author answers for them:

- The value comes through `env`, a variable of the script or the output of a command: `$((COUNT + 1))` with `COUNT` from `env`, `i=$text; echo $((i + 1))`, `$(($(cat $file) + 1))`. Give the variable a number: `i=$(parse[int](text))`.
- The variable is an integer or a reference, because of an earlier `declare -i` or `declare -n`, in `zsh` also because of an earlier `let` or `((...))`, or by itself, such as `OPTIND`. `${!name}` evaluates the content of `name` as the name of a variable.
- `ksh` and `zsh` evaluate more arguments, which depends on the version: the operands of `-eq` in `test` and `[`, the argument of `%d` in `printf`, those of `shift`, `exit` and `return`, and the names in `export`. A script with such a `shell` inserts an `int` there.

### The forms of the literal

| Literal | Insertions | Use |
|---|---|---|
| `"..."` | Yes | A script of one line |
| `f\|` | Yes | A script of several lines |
| `'...'`, `\|` | No | A script with many variables of its own. Values reach it through `env`, under names that the author chooses |
| `>`, `f>` | As `\|` and `f\|` | The lines are joined with spaces first (section 10.8). A script rarely wants that |

```rcl
sh as dump:
    script: f|
        cd $backupDir
        pg_dump $database | gzip > $database.sql.gz
        ls -l $database.sql.gz

    env:
        "PGPASSWORD": databasePassword
```

```rcl
sh:
    script: |
        for f in "$DIR"/*.log; do
            gzip "$f"
        done

    env:
        "DIR": logDir
```

The script is a string literal, or another constant expression (section 8.10). The value of a constant expression is the text of the script, and it has no variables. Every other expression is the error `RCL2208`: a script that is computed from values cannot be protected. A scenario that needs one writes the list, `exec ["sh", "-c", text]`, and answers for the text itself.

### What the rule does not follow

The rule knows the quotes, the backslash, comments, parameter expansions, `case` patterns and the command substitution `$(...)` of a POSIX shell. It does not check the syntax of a whole script.

- **Fragments.** `$[...]` has no meaning in a script. On a line of a block literal it is the error `RCL2503`. In a string in quotes it is an error of syntax, as in every such string (`RCL1005`).
- **Here-documents.** After the two characters `<<` in the context `plain`, the rule cannot tell the script from the text of the document. An insertion after them is the error `RCL2503`. A script with a here-document gets its values through `env`.
- **A backslash before an insertion.** In the contexts `plain`, `double` and `arithmetic` a backslash would take the first character of the reference. An insertion directly after a backslash is the error `RCL2503`.
- **Backticks.** A command substitution in backticks is not followed. An insertion inside it has the context around the backticks, and a command inside it, such as `let`, is not found.
- **Other languages.** Text that the script hands to another interpreter is a script of that interpreter: an `awk` program, the argument of `eval` or `trap`, the text after `sh -c`, the value of `PS4`, a command for `ssh`. A value that is inserted there is one word for the shell and still text of the other language.

The checker fixes the text of the outer script. A command in that script can still interpret its arguments as source code.

### Sensitive values

An insertion of a script is an exposing sink (section 24.4): a sensitive value needs `expose`. The value reaches the shell privately, as a variable. But a script usually passes an inserted value on as an argument of a program, and there other users of the machine can see it.

An author can pass a sensitive value directly through `env` or `stdin`, which needs no mark (section 24.4).

### Diagnostics of a script

| Situation | Code | Position |
|---|---|---|
| An insertion directly after a backslash, in the contexts `plain`, `double` and `arithmetic` | `RCL2503` | The dollar sign of the insertion |
| An insertion after a here-document operator | `RCL2503` | The dollar sign of the insertion |
| An insertion that is not an `int`, in a place that a shell evaluates | `RCL2503` | The dollar sign of the insertion |
| `$[...]` | `RCL2503` | The dollar sign of the insertion |
| An insertion whose type is not a scalar, or whose value can be null or missing | As in every string (section 10.4) | The expression |
| A sensitive insertion without `expose` | `RCL2401` | The expression of the insertion |
| A script that is neither a string literal nor a constant expression | `RCL2208` | The first name or call that is not constant |

## 12.12. The target

Every execution has a target: a session whose type implements the interface `host`. An operation of `host`, such as `exec`, that is written without a session works on the target. `message` belongs to no interface and needs no session.

The target of the entry scenario is the machine that runs the program, a session of the type `local`, the default of the interface `host` ([contracts/core.yaml](contracts/core.yaml)). A session before the head of an invocation and `on` of a group choose another target, and a module invocation passes the target of its caller on (section 25.10).

The check takes profiles as an input ([profiles/README.md](profiles/README.md)). A profile says what a system provides. The program has the profile of the operating system of its build target (section 40.3), and every session has the profile of the system of its machine (section 25.13). The target of the entry scenario is a session of the type `local`, which has the profile of the program.

An invocation of an operation that the profile of its target does not provide is the error `RCL2104`, at the name of the operation: the first word of the head, or the first word after the session and after the alias of the prelude if the head starts with them (section 13.10). So is an invocation of an operation of `host` on the target of the entry scenario when the profile of the program does not provide the session type `local`. An operation that needs no session, such as `message`, is performed by the program and is checked with the profile of the program. An operation needs a session if it belongs to an interface or has one as its receiver, as the network operations have `host`. A step that the build target removes is not checked (section 40.5).

---

# 13. Scenarios

## 13.1. Modules

Every source file is a module. A module can hold record types (chapter 4), templates and their tests (chapter 22), handlers (chapter 27), operations of its own (section 13.17), and a scenario: its parameters, its steps and its output.

A module with at least one step or an output has a scenario, and another module can invoke it (section 13.3). A module without steps and without an output holds declarations only. It can be imported, and it cannot be invoked (section 13.9).

## 13.2. Imports

An `import` makes the declarations of another file available under a module alias. It runs no part of the imported scenario. `import` is the only statement that brings the names of another file in.

```rcl
import "./lib/greeting.rcl" as greetings

output: render(greetings.hello, name: "Ada")
```

The place of an alias decides what it means:

| Place | Example | Meaning |
|---|---|---|
| The first part of a qualified name | `retention.Args`, `greetings.hello` | A declaration of the module (section 13.13) |
| The head of an invocation | `retention "/opt/releases"` | The scenario of the module (section 13.3) |

A path that starts with `./` or `../` names a module file of the project. Every other path names a package: a standard package if it starts with `std/` ([std.md](std.md)), or a package that the project names ([project.md](project.md), section 7). The path `std/prelude` names the prelude. A scenario uses the prelude without an import, and an import of it gives the alias for the qualified name of a type or of an operation, such as `p.Host` and `p.fs.read` (section 28.8). A source file always has the syntax of this language, whatever its name. The one exception is for a tool that takes files of Ansible: there a path can name a role, or a YAML file with a list of tasks, and the module is the one that `convert` writes for it ([tool.md](tool.md#files-of-ansible-in-an-import)). Such a file, and a playbook, can also be the entry ([tool.md](tool.md#files-of-ansible-as-the-entry)).

A package can also export named string constants through its manifest ([project.md](project.md), section 3). The expression `apt.manager` reads the constant `manager` after `import "std/apt"`. With `import "std/apt" as deb`, write `deb.manager`. A constant has the type `string`, is public, and has the value of its literal at check time. Reading it invokes no operation. It can stand wherever the string literal can stand in an expression, including a field default.

Only the qualified name gives access to a package constant. The alias alone is no value and cannot be indexed. An unknown constant is `RCL2001` at the member name. Using an operation as a value is `RCL2009` at the member. Using a constant as an operation is `RCL2004` at the member. These rules do not export a module's scenario values.

The alias is local to the importing file. Without `as` it follows section 39.7. Two imports cannot declare the same alias (`RCL2006`, at the second alias, or at the second path for an implicit alias). Several aliases can name one module.

A template of the imported file is available as `alias.name` in a call of `render` or in the `template` field of a test. It sees the declarations of its own file (section 22.7). An alias of that file is not exported through it. Section 22.1 gives the position of an unknown name. A further part after a template name is `RCL2001` at that part.

### Local paths

The same rules apply to local imports, the files of `@embed` (chapter 23) and external templates (section 22.6). [tool.md](tool.md#the-project) defines the root of the project and the size limits.

- A file path starts with `./` or `../`. It is relative to the directory of the file that contains the reference. The separator is `/` on every system.
- Resolve `.` and `..` from left to right. A path without the required prefix, with an empty part, or with a step above the project root is `RCL2106` at the path.
- The resulting name is relative to the root, with `/` between its parts. Comparison is exact and case-sensitive. Load a module once per name, even if several imports reach it.
- A local path cannot cross the boundary of a registered package ([project.md](project.md), section 3). This applies to the normalized name and to the file after following symbolic links. A crossing is `RCL2106` at the path.
- Follow symbolic links. The opened file must be inside the root after following the links in both paths. A link outside the root is `RCL2106` at the path. Two different names that reach the same file through a link are still different modules.
- A file that cannot be found or read is `RCL2101` at the path. A file that exceeds a size limit is `RCL2107` at the path. Count a file only once toward the total, even if several names reach it.

### Checking a project

The project of an entry file contains that file and the files reachable from it through imports, `@embed` and template sources that the build target keeps (section 40.5). A file outside that set plays no part in the check.

A cycle of kept imports is `RCL2008` at the path of every import in the cycle. So a module never invokes itself, also not through other modules. Check syntax across the project before checking names and types. If any file has a syntax error, report no diagnostics of the check.

Check the tests in each module. Only the files selected by the [test command](tool.md#test) contribute tests to the run. A module imported by a selected file can itself be selected.

## 13.3. Direct invocation

```rcl
import "./retention.rcl" as retention

retention "/opt/releases":
    keep: 5
```

An invocation whose head is the alias of an import runs the scenario of that module. This is the only form of a module invocation: `include` and `embed` do not start one (section 3.3).

The invocation is valid when:

1. The head is the alias of an imported module, alone or after a session that becomes the target of the module (section 25.10). A head that names no operation and no module is `RCL2004` (section 12.9).
2. The module has a scenario. Otherwise the invocation is `RCL2103`, at the head (section 13.9).
3. Every required parameter of the module is bound: by the primary argument, by its name, by `forward` or by its default. Otherwise the invocation is `RCL2203`, at the head.
4. Every session that the module requires is bound in `using` (section 25.1). The target of the module needs no binding.

The parameters of the module are the arguments of the invocation. Sections 6.6, 6.7, 7 and 12.9 bind and check them as the arguments of an operation.

## 13.4. The primary argument

The value after the head binds the primary parameter of the module (section 7.2). These two invocations are one invocation:

```rcl
import "./retention.rcl" as retention

retention "/opt/releases" as cleanup:
    keep: 5
```

```rcl
import "./retention.rcl" as retention

retention as cleanup:
    dir: "/opt/releases"
    keep: 5
```

They have the same arguments, defaults, sessions, scope, failures, output, events and handlers.

## 13.5. A module without a primary parameter

```rcl
import "./migrate.rcl" as migrate

param release: string

migrate:
    database: "application"
    version: release
```

A module without a primary parameter takes its arguments by their names. A primary argument is the error `RCL2201`, at the argument.

## 13.6. An invocation without arguments

```rcl
import "./health-check.rcl" as healthCheck

healthCheck
```

An invocation can leave out all arguments if every parameter of the module has a default and the module requires no session. A required parameter that nothing binds is `RCL2203`, at the head.

## 13.7. The output of a scenario

A scenario can declare an output, after all its steps.

```rcl
exec "git rev-parse HEAD" as git

output: git.stdout
```

The output is a value of any data type (section 4.8). An optional type stands before it: `output: string = git.stdout`. The value must be present (`RCL2303`).

A tool prints the output when the run succeeds ([tool.md](tool.md)). A scenario without an output has none.

The result of a module invocation holds the output of the module in its field `output` (section 13.14). The results of the steps inside the module stay private: the caller cannot read them.

`version.rcl`:

```rcl
exec.read "git rev-parse HEAD" as git

output: git.text
```

`main.rcl`:

```rcl
import "./version.rcl" as version

version as current

message "Revision: $(current.output)"
```

## 13.8. Named output records

`outputs` gives a scenario an output that is a record (section 16.6). Its type is the type `Output` of the module (section 6.5).

`inspect.rcl`:

```rcl
primary param path: string

exec.read ["ls", path] as listing

outputs:
    files: split(listing.text, "\n")
    count: len(split(listing.text, "\n"))
```

`main.rcl`:

```rcl
import "./inspect.rcl" as inspect

inspect "/opt/releases" as snapshot

message "Found $(snapshot.output.count) files"
```

`snapshot.count` is the same read (section 39.8).

## 13.9. Modules with declarations only

`types.rcl`:

```rcl
type Server:
    name: string
    port: int = 22
```

`main.rcl`:

```rcl
import "./types.rcl" as types

param server: types.Server

message server.name
```

`types.rcl` has no steps and no output, so it has no scenario. It can be imported for its types and its templates. A file that only declares operations is such a file too (section 13.17). An invocation of it, such as `types` alone on a line, is the error `RCL2103`, at the head.

## 13.10. Name resolution

The parser reads the head of an invocation before it knows what the head names. The check resolves the head by its first name:

| Head | Names |
|---|---|
| `exec` | An operation (section 12.1) |
| `retention` | The scenario of an imported module (section 13.3) |
| `unpack` | An operation that the file declares (section 13.17) |
| `tools.unpack` | An operation that an imported module declares (section 13.17) |
| `remote.exec` | An operation that works through a session (chapter 25) |
| `sudo.webserver`, `sudo.unpack` | The scenario of an imported module, or an operation that the file declares, with the session as its target (section 25.10) |
| `apt.repository` | An operation or a module that an imported package provides |
| `p.fs.read` | An operation of the prelude, after the alias of an import of `std/prelude` (section 28.8) |

If the first name is a session, the rest of the head names an operation of the type of the session, of an interface that the type implements, a command whose receiver is that type or interface (section 25.8), or an imported module (section 25.10). `target`, `local` and `sudo` are sessions without a declaration (sections 25.10 and 25.12).

The check looks the first name of a head up among the names that the file declares before the names that the prelude gives:

1. An alias of an import, an operation that the file declares (section 13.17), or a session that a `session` declaration or a `sessions` block declares and that is visible at the step.
2. `target`, `local`, and a session without a declaration of the prelude, such as `sudo`, unless a name that the file declares hides it (section 25.12).
3. An operation of the prelude.

The rest of a head after a session is resolved in the same way, without the sessions: `sudo.exec` is the module of an alias `exec` through `sudo` if the file declares that alias, and the operation `exec` otherwise.

So what a file declares comes first, as it does for a type (section 28.8). An alias, a declared operation or a session with the first name of an operation of the prelude is no error:

- In its file, such a name hides every operation of the prelude that starts with it. With `import "./fs.rcl"`, the head `fs` invokes the module, and neither `fs.read` nor `fs.stat` names an operation: `fs.read "/etc/hosts"` is the error `RCL2004`, at `read`, if the module declares no operation `read` (section 12.9). With a session `fs`, `fs.read` asks that session for an operation `read`, which no session type has, and the operation through it is `fs.fs.read`. The message of the error says that a name of the file hides the operations of the prelude that start with `fs`, and how the operation is written.
- A hidden operation is written after the alias of an import of `std/prelude`: `p.fs.read "/etc/hosts"`. The alias follows a session, `remote.p.fs.read "/etc/hosts"`, and stands after `defaults for` (section 39.5).
- Only an alias, a declared operation and a session start a head, so no other name hides an operation: with `param exec: string`, the head `exec` is still the operation, because names of different name spaces do not collide (section 28.8).
- Every file resolves its names by its own declarations. A module that a file imports, the module of an operation of a package and a module of `std/` see no alias and no session of a file that invokes them. In `std/prelude/package.rcl`, `exec` and `facts` are the operations of the prelude, whatever a scenario declares.
- A later version of the prelude can add an operation. That never makes a valid scenario invalid and never changes what it means: a head that names an alias, a declared operation or a session keeps naming it. `runcil lint` reports a declaration that hides an operation (rule `hides-prelude-name`, section 40.7).

One name of a file has one of these meanings. An alias and a declared operation belong to the value name space (section 28.8): one of them and a parameter, a value or a session with the same name are the error `RCL2006`, at the second declaration. A word of `RootWord` is never the first name of a head (section 33.12).

Resolution never depends on the order of the declarations, on the number of arguments or on their types.

## 13.11. Invocations and function calls

An invocation and a function call have different syntax. A module is invoked as a step, and a function is called in an expression:

```rcl
import "./retention.rcl" as retention

param releases: string

retention releases

message trim(releases)
```

- The head of an invocation is separated from its primary argument by at least one space (section 33.14, rule 6). `retention(releases)` as a step is the error `RCL1101`, at the parenthesis. `retention (releases)` is an invocation whose primary argument stands in parentheses.
- A module cannot be invoked in an expression. `retention(releases)` in an expression is a call of a function with that name: `RCL2003`, at the name (section 8.6).

## 13.12. Policies of a module invocation

```rcl
import "./retention.rcl" as retention

param releases: string

retention releases:
    policy:
        timeout: 5m
        allowFail: true
```

A module invocation can have the policies `timeout`, `allowFail`, `attempts` and `delay` ([execution.md](execution.md), section 3.1). They hold for the invocation as a whole: `timeout` gives all steps of the module one deadline, `allowFail` lets the caller go on after a failure inside the module, and `attempts` runs the module again from its start after a failure. They do not change the policies of the steps inside. Another policy is the error `RCL2105`, at the name of the policy.

[execution.md](execution.md), section 3.2, says after which failures the module runs again, and what is new in each try.

## 13.13. What a module exports

Through its alias, an importing file can use these parts of a module.

| Export | Written as | Used |
|---|---|---|
| A declared type | `x.Server`, `x.Page[int]` | Where a type stands |
| A generated type | `x.Args`, `x.Params`, `x.Output` | Where a type stands |
| A template | `render(x.greeting, name: "Ada")` | As the first argument of `render`, and in the `template` field of a test |
| The scenario | `x "/opt/releases"` | As an invocation |
| A declared operation | `x.unpack "app.tar.gz"` | As an invocation (section 13.17) |

Nothing else is exported: no parameter, value, result, resource, handler, session or secret, and no alias that the module declares. `a.b.Server` does not reach a module `b` that `a` imports. It is the error `RCL2005`, at `b`.

Every declaration of these kinds at the top of a file is exported to a module that can import that file. There are no private declarations within a file. Across a package boundary, the manifest determines the exports ([project.md](project.md), section 3).

A module can be imported for its declarations alone. An import runs nothing, and an alias that is never used is not an error.

Inside a module, its generated types `Args` and `Params` have these names. A module cannot declare a type with the name `Args`, `Params` or `Output` (`RCL2006`).

- `Args` and `Params` can be used inside their module like other types. A use that makes a type contain itself, such as `param a: Args`, is the cycle of section 4.5: `RCL2008`, at the name of the first declaration in the source that is part of the cycle.
- `Output` cannot be used inside its own module, because its type is known only after the last step. The name there is the error `RCL2009`. Other modules write `x.Output`.
- `Output` exists only if the module declares an output. Without one, `x.Output` is the error `RCL2005`.

The alias of a module is not a value. An alias where a value is needed, as in `message retention`, is the error `RCL2009`, at the alias.

The fields of `Args` and `Params` have the order in which the parameters are declared. A parameter with a default is an optional field of `Args`.

## 13.14. The result of a module invocation

The result of a module invocation is a record with the common fields of [operations.md](operations.md), section 1.1, and no others.

| Field | Value |
|---|---|
| `status` | `"success"` if every step of the module succeeded or was skipped, and its output could be evaluated. `"skipped"` if the guard of the invocation was false. `"failed"` otherwise |
| `outcome` | `"completed"` after a success. After a failure: `"notStarted"` if no operation in the module has another outcome than `"notStarted"`, `"unknown"` if an operation that failed, and whose failure was not tolerated, has this outcome, `"completed"` otherwise |
| `changed` | The aggregate of section 16.3 over all operations that ran in the module, also in the modules that it invokes, and over all tries |
| `attempts` | The number of tries, 0 if the module was not entered |
| `error` | The error of the step that failed, unchanged; null otherwise |
| `output` | The output of the module. The field exists only if the module declares an output, or the invocation does |

A module whose only step is an `exec` of a program that is not found therefore has the outcome `"notStarted"`: nothing happened on any machine. A module that fails before its first operation, or whose arguments cannot be bound, has it too.

More than one operation can fail before a module ends: iterations or steps that run at the same time, an iteration within `maxFailures`, and a step of a hook. `error` is one of these failures. The outcome covers all of them, because a process that may still run makes the module unsafe to repeat, also if another failure is its error.

A module is entered when the guard of the invocation is true and its arguments are bound. The steps of an invocation happen in this order:

1. The guard, the title and the policies are evaluated, in the scope of the caller.
2. The arguments are evaluated in the order of the source, then the source of `forward`, in the scope of the caller.
3. The defaults of the parameters that are not bound are evaluated in the scope of the module: in the order of their declaration, each after the parameters that it reads.
4. The steps of the module run. The first failure ends the module, or this try of it if the invocation has `attempts`.
5. The output of the module is evaluated, in the scope of the module.
6. `output` or `outputs` of the invocation is evaluated, in the scope of the caller.

| What fails | Result | Position of the error |
|---|---|---|
| The guard, the title, a policy or an argument | `failed`, `notStarted`, 0 attempts | The expression, in the file of the caller |
| A default | `failed`, `notStarted`, 0 attempts | The expression of the default, in the file of the module |
| A step of the module | `failed`, with the outcome of the table above | The place of that failure, in the file of the module |
| The output of the module, or of the invocation | `failed`, `completed` | The expression, in the file where it stands |

A failure inside a module is a failure of the invocation. Without a policy that says otherwise, it ends the run of the caller too. `fail` in a module fails the invocation with `RCL5001` and its text. In a module of `std/`, `fail` can give another code ([operations.md](operations.md), section 5).

The error of a run names the file and the position where the failure happened. It also lists the invocations that led there, from the innermost to the entry file ([events.md](events.md), section 6). The position of an invocation is its first word.

## 13.15. Properties of a module invocation

| Property | Meaning on a module invocation |
|---|---|
| `when` | Evaluated first. If it is false, the invocation is skipped: nothing of the module is evaluated, also no default |
| `title` | Says what the invocation does as a whole (section 12.8). The steps inside the module have their own titles |
| `as` | Binds the result of section 13.14 in the scope of the caller |
| `each`, `concurrency`, `maxFailures` | Invoke the module once for every element (chapter 14) |
| `sharedLimit` | Limits the invocations at this place that run at the same time (section 15.10) |
| `policy` | `timeout`, `allowFail`, `attempts` and `delay` (section 13.12) |
| `notify` | Notifies handlers of the caller (section 27.1) |
| `deferHandlers` | With `true`, the scope of the caller runs the handlers of the module (section 27.8) |
| `on failure`, `always` | The hooks of the invocation (chapter 27) |
| `output`, `outputs` | Evaluated after the module succeeded. `result` is the result of the invocation, and `result.output` is the output of the module. They replace the output of the result |
| Arguments, `args`, `forward` | Bound by the rules of sections 12.9 and 18.7. `forward` stands in the block or on the line of the invocation (section 18.5) |

A module invocation is a frame of its own in the events of a run. It has a start and an end, and the frames of its steps lie inside it.

## 13.16. Operations that are modules

An operation can be a module. A manifest maps the name of the operation to the module, and the scenario invokes the operation like any other:

```yaml
operations:
  facts:
    module: ./facts.rcl
    once: session
  package:
    module: ./package.rcl
    timeout: 30m
```

The composed operations of the prelude are modules of this kind. Their manifest is `std/prelude/package.yaml` in the repository of this specification, and the standard package `std/<name>` has its manifest in `std/<name>/` ([std/README.md](../std/README.md)). [std.md](std.md) specifies the operations of the standard packages. A package has a manifest of the same form, `package.yaml` ([project.md](project.md), section 3), and its operations stand behind the alias of its import (section 13.2).

The module is the contract of the operation. No contract file is written:

| Part of the contract | Comes from |
|---|---|
| The arguments, their types and their defaults | The parameters of the module |
| The primary argument | The primary parameter of the module (chapter 7) |
| The keys `single`, `literal: command` and `utf8` of an argument | The marker of the parameter (section 6.7) |
| The output | `output` or `outputs` of the module (sections 13.7 and 13.8) |
| The documentation | The documentation comments of the module (section 3.4) |
| The sinks | A parameter is a public sink, and a secret of the module is a protected one (section 24.4) |

The checker binds and checks an invocation against the parameters of the module, with the same diagnostics as for an operation of a contract. A parameter with a marker accepts the form that an argument of a contract with that key accepts: `validate` of `file.line` takes a command line, as `validate` of `file` does. It stays a public sink. The checker checks nothing else about the values of the arguments: the limits of an argument of a contract, such as `enum` and `minItems`, have no counterpart in a module. The module tests what its operation does not accept when it runs, and fails with `fail` and the code that the specification of the operation names ([operations.md](operations.md), section 5).

To the scenario it is one operation:

- It is one step in the progress and in the events. The steps inside it are not reported as steps of their own.
- Its result is that of a module invocation (section 13.14). `changed` is the aggregate over the operations that ran inside it.
- A failure inside it is reported at the invocation, in the file of the caller. The position inside the module is a detail of the error, which the events have in the field `inside` ([events.md](events.md), section 3), and the invocation is not a frame.
- It takes the properties and the policies of an operation, and `defaults` names it like an operation (section 39.5). It does not take `deferHandlers` (section 27.8).
- A dry run goes through the module. The operation is planned if one of its steps is. Its end reports the diffs of the `file` operations inside it ([dry-run.md](dry-run.md), section 9.1).

A manifest has three more keys for an operation:

- `timeout` is the default deadline of an invocation: a duration such as `30m`, never `none`. Without it, the default is 10 minutes, as for a contract without `timeout`. The policy `timeout` of the step replaces it ([execution.md](execution.md), section 3.5). The steps inside the module then have no default deadline of their own; only a `policy.timeout` that the module writes gives one of them a deadline.
- `once: session` is for an operation without parameters whose result is the same for a whole session, such as the facts of a machine. The engine performs it once for each session and gives that result to every later invocation on the same session. An invocation that fails keeps no result, so the next one performs the operation again. A session that is opened again performs it again.
- `manages` names the thing on a machine that the operation manages, such as the file of `file.line`. The events of a run show it ([events.md](events.md), section 3), and it changes nothing else.

The operations that a module can reach are those that it invokes, also through the modules that it imports and the operations of the prelude that it invokes. A profile lists an operation of the prelude that is a module only if it lists all of these ([profiles/README.md](profiles/README.md)). So `RCL2104` is reported at the invocation in the scenario, never inside a module of the prelude. The invocation is checked as one operation, with the profile of its target (section 25.13): `package` on a session whose profile does not list it is this error, and the operations inside its module are not checked again. The module of an operation of a package is checked like every module, with the profiles that its invocations give it.

An operation that a scenario declares itself, without a manifest, is a module that its caller enters (section 13.17). It is not one operation in this sense.

In a run case of the conformance suite, an operation that is a module has one entry in `calls`. The calls of `host` that its module makes are answered by entries of `world` and are not listed in `calls` ([conformance/README.md](../conformance/README.md)).

## 13.17. Operations declared in a file

```rcl
param release: string

operation unpack:
    primary param archive: string
    param folder: string

    directory folder

    exec ["tar", "-xzf", archive, "-C", folder]:
        creates: "$folder/bin"

unpack "app-$release.tar.gz", folder: "/opt/app"
unpack "tools-$release.tar.gz", folder: "/opt/tools"
```

`operation`, a name and a block declare an operation in the file that uses it. The declaration means a module whose file is the block. An invocation of it is a module invocation: sections 13.3 to 13.8, 13.12, 13.14 and 13.15 hold for its arguments, its scope, its policies, its result and its properties, and a run reports it as the invocation of a module, with the file of the declaration as the file of the module ([events.md](events.md), section 3). If the block moves to a file of its own, and an import with the name of the operation takes its place, no invocation changes.

The block holds what the scenario of a file holds: parameters, secrets, sessions, `defaults` and handlers, then `values` blocks and steps, then `output` or `outputs`. It has at least one step or an output. Types, templates, tests, imports and other operations stand at the top of the file, where the block can use them. In the block they are the error `RCL1101`, at their first word.

An operation is closed, as a template is (section 22.7). Everything that it depends on is an argument or a declaration that a file can export:

| Name inside the block | Meaning |
|---|---|
| A parameter, a secret, a session, a value or a result of the operation | Visible |
| `args`, `params`; the types `Args` and `Params` | Those of the operation. `Output` is the error `RCL2009`, as in every file (section 6.5) |
| The alias of an import, an operation of the file, a type, a template, a function | As everywhere in the file |
| A parameter, a secret, a session, a value or a result of the file | The error `RCL2009`, at the name |
| A handler of the file, after `notify` | The error `RCL2001`, at the name, as in every module (section 27.1) |

`defaults` of the file do not reach into the block. `@unit.tags` does, because the steps stand in the file (section 40.8).

- The name of the operation belongs to the value name space, as the alias of an import does (section 28.8). A parameter, a value, an alias or another operation of the file with this name is the error `RCL2006`, at the second declaration, and a declaration with this name in the block of an operation is `RCL2007`. The name where a value is needed is the error `RCL2009`, at the name.
- An operation can be invoked before its declaration, and an operation that nothing invokes is no error. It is checked like a module, with the profiles that its invocations give it (section 25.13).
- An operation that depends on itself, also through other operations of the file, is the error `RCL2008`, at the name of the first operation in the source that is part of the cycle. An operation depends on those that it invokes and on those whose types it names.
- `unpack.Args`, `unpack.Params` and `unpack.Output` are the types of section 6.5 of the operation. The scenario and the other operations of the file can name them. Another name after `unpack` is the error `RCL2005` in a type and `RCL2004` in a head.
- The types, the templates and the tests of a file come before its operations, which use them. The type of an operation of the same file in one of them is the error `RCL2009`, at the name of the type.

Every operation at the top of a file is exported, as types and templates are (section 13.13):

```rcl
import "./tools.rcl" as tools

tools.unpack "app.tar.gz", folder: "/opt/app"
```

`tools.unpack` can follow a session, as in `web.tools.unpack`, and stands before the name of a type, as in `tools.unpack.Args`. A file can hold several operations and no steps of its own. It is then a library: it can be imported, and it has no scenario (section 13.9). The operations of the entry file are no options of its program and no commands of a tool.

---

# 14. Guards and repetition

## 14.1. Guards

```rcl
exec "id app" as account:
    okCodes: [0, 1]

exec "useradd --system app":
    when: account.exitCode == 1
```

A guard can also stand at the end of the invocation header: before the colon of a block, or before the first property or `forward` on the line.

```rcl
message "Ready" when enabled

exec "make install" as install when build.succeeded:
    workdir: "/opt/app"
```

- The header form `when condition` means the property `when: condition`. Both require a Boolean (`RCL2301` at a condition of the wrong type). A second guard in any form, also a prefix property `@[when]` (section 39.12), is `RCL1201` at the second `when`. A prefix property stands before the header, so with `@[when]` the header guard is the second.
- Every invocation admits the header form, including a qualified operation, a user operation and a single invocation on a case line. It has the same scope as the property. A guard can use the variable of `each` even though the header comes first in the text. Its true branch narrows the arguments in either form (section 8.7).
- The primary argument and the condition are each a complete expression. For example, in `message a if p else b when q if r else s`, the argument is `a if p else b` and the guard is `q if r else s`. The guard ends before the colon of a block, before the first property or `forward` on the line, with or without a comma before it (section 39.3), or at the end of the logical line. In `deploy when enabled host: server` the guard is `enabled`, and `host` is an argument. A second header guard starts a new binding, never part of the first condition.
- `when` is a reserved word (section 3.3): no value has this name, and after the head of an invocation it always starts the guard. In `message when (ready)` and `exec when -1 < level, cmd: ["check"]` the guard is the expression after the word. With no primary argument and no alias, the guard starts immediately after the head.

The guard `when` is evaluated first, before the title, the policies and the arguments. If it is false:

- The operation does not run, and it is not tried.
- Its title, policies and arguments are not evaluated.
- A name after `as` gets a skipped result ([operations.md](operations.md), section 1.3).
- The operation notifies no handler, and its hooks do not run.

The guard is checked like every expression, also when a run never evaluates it. [execution.md](execution.md), section 2, gives the steps of one execution.

A guard decides during the run. An annotation `@build` decides before the check, by the build target, and a step that it removes has no result and no event (section 40.5). An annotation `@tags` decides when a run starts, by the options `--tags` and `--skip-tags`: a step that the selection leaves out evaluates no guard, and has no result and no event either (section 40.8).

## 14.2. Repeated operations

An operation, a module invocation and a group can have `each`. The step then runs once for every element of a collection.

```rcl
param servers: list[string]

message "Deploying to $server":
    each: server in servers
```

The name of `each` is visible in the whole step, also in its primary argument and in properties that stand before `each`. Where `each` stands in the block does not matter.

## 14.3. Repeated modules

```rcl
import "./retention.rcl"

param directories: list[string]

retention directory:
    each: directory in directories
    keep: 10
```

Every iteration is an invocation of its own, with its own arguments and its own result.

## 14.4. Filtering

```rcl
type Entry:
    path: string
    kind: string

param entries: list[Entry]

file entry.path:
    each: entry in entries
    when: entry.kind == "file"
    state: "absent"
```

The guard is evaluated for every element and can read the name of `each`. An element whose guard is false is skipped. The others run.

## 14.5. Iteration over pipelines

```rcl
param releases: list[string]
param keep: int = 5

exec ["rm", "-r", "--", "/opt/app/releases/$release"]:
    each: release in releases
        |> sort
        |> reverse
        |> drop(keep)
```

The collection is evaluated once, before the first iteration.

## 14.6. Index and key bindings

```rcl
param servers: list[string]
param labels: map[string]

message "$(index + 1): $server":
    each: index, server in servers

message "$key = $value":
    each: key, value in labels
```

| Collection | One name | Two names |
|---|---|---|
| `list[T]` | The element | The index, an `int` that starts at 0, and the element |
| `map[T]` | The value | The key, a `string`, and the value |

A list is gone through in its order, a map in ascending order of its keys.

## 14.7. Execution order

A repeated step runs in this order:

1. The collection is evaluated once, in the scope around the step. Then `concurrency`, `maxFailures` and `sharedLimit`.
2. For every element, a scope of its own binds the names of `each`.
3. In that scope, the guard is evaluated, and the step runs as one execution.
4. The results of the iterations make the result of the step.

[execution.md](execution.md), section 5, defines repetition exactly: the order of work, the scheduling, and every field of the result.

## 14.8. Repeated operation results

```rcl
param obsolete: list[string]

file path as removed:
    each: path in obsolete
    state: "absent"

    outputs:
        path: path
        changed: result.changed

message "Processed $(len(removed.items)) files"
```

The name after `as` is bound to the result of the whole step. It is visible after the step. The output of each iteration is evaluated on its own.

| Field | Value |
|---|---|
| `items` | The outputs of the iterations that succeeded, in the order of the collection |
| `iterations` | The result of every iteration that was reached, in the order of the collection |
| `changed` | The aggregate of the iterations (section 16.3) |
| `failed` | Whether an iteration failed without being tolerated |
| `skipped` | Whether every iteration was skipped |
| `duration` | The time of the whole step |

The result of a repeated step has `items` and `iterations` in the place of `output` and of the result fields of the contract. An iteration that was skipped or failed adds nothing to `items`, so the number of items says nothing about the number of changes. An empty collection gives a success with two empty lists.

## 14.9. Choosing steps with match

A `match` step runs the steps of one case. The cases follow the rules of section 8.9.

```rcl
import "./install-debian.rcl" as installDebian
import "./install-redhat.rcl" as installRedhat

param family: string
param release: string

match family as install:
    "debian", "ubuntu":
        installDebian release as done
        output: done.output

    "rhel", "rocky", "almalinux":
        installRedhat release as done
        output: done.output

message "Installed $(install.output)"
```

Every module is imported with a path that is known before the run, and every case is checked, whichever case a run takes.

- The subject is evaluated once, when the run reaches the step.
- The steps of the chosen case run in their order. The other cases do not run and publish nothing.
- Without `else`, a subject that equals no pattern fails the step with the error `RCL4010`, at the subject. Its outcome is `notStarted`.
- Every case has its own scope. The names that it binds are private, and two cases can bind the same name.
- A case can end with `output` or `outputs`. The outputs of all cases must have a common type (`RCL2301`).
- The result of the step has the common result fields. `changed` and `failed` follow the rules of a group. `output` is the output of the chosen case. It is possibly missing if a case has no output.
- A `match` step has no guard, no `each`, no policy and no hooks. A group around it gives it a guard, repetition and hooks.

When no case should apply for some values, write a guard instead:

```rcl
param family: string

exec "setenforce 0":
    when: family == "redhat"
    title: "Switching SELinux to permissive mode"
```

[execution.md](execution.md), section 7, defines the run of a `match` step.

---

# 15. Groups and concurrency

## 15.1. Groups

A group runs its steps as one step.

```rcl
param installed: bool
param release: string

group "Install the application":
    when: not installed

    steps:
        exec ["install-app", release]
        exec "systemctl enable app"
        exec "systemctl start app"
```

- A group has exactly one title, which says what the group does: an expression after `group` in its head (S1, section 39.2), a prefix property `@[title]` (section 39.12), or a property `title` in its block. A group without a title is the error `RCL1202`, at the word `group`. A second title is the error `RCL1201`, at the second, also when both have the same value. The title in the head counts as the first.
- The title follows the rules of section 12.8. It is evaluated after the guard and before the policies, once for every iteration that runs. It can use the names of `each`. It cannot use the names that the `values` blocks of the group bind, because they are evaluated after it (`RCL2009`).
- `steps` holds the steps. A group has exactly one `steps` block.
- A group can also have `when`, `each`, `concurrency`, `maxFailures`, `sharedLimit`, `policy`, `values`, `defaults`, `sessions`, `on`, handlers, `deferHandlers` (section 27.8), `on failure`, `always`, and `output` or `outputs`. `sessions` declares the sessions of the group, and `on` names the target of its steps (sections 25.2 and 25.11).
- The properties of a group that are not sections can stand before it as prefix properties: `@[when]: not installed` (section 39.12). `steps`, `values`, `defaults`, `sessions`, `on` and handlers stay in the block.
- A group is a scope. The names that its steps bind are private to it.

Groups can be nested. An inner group is a step of the outer one.

## 15.2. Repeated groups

```rcl
import "./deploy.rcl"

param servers: list[string]
param release: string

group "Deploy the servers":
    each: server in servers

    steps:
        message "Deploying to $server"
        deploy host: server, release: release
```

Every iteration has its own names.

## 15.3. Group-local values

```rcl
param servers: list[string]

group "Check the servers":
    each: server in servers

    values:
        endpoint: "https://$server/health"

    steps:
        http.check endpoint as health

        values:
            status: health.statusCode

        message "Received $status"
```

The `values` blocks of a group are evaluated after the names of `each` are bound and the guard was found true. A `values` block among the steps can read the results of the steps before it.

## 15.4. Concurrency

```rcl
import "./deploy.rcl"

param servers: list[string]

group "Deploy":
    each: server in servers
    concurrency: 5

    steps:
        deploy host: server
```

`concurrency` is the largest number of iterations that run at the same time. It is an `int` of at least 1, and 1 without it. An iteration counts until all its work has ended, with its hooks and its handlers.

A repeated operation is scheduled in the same way:

```rcl
param obsolete: list[string]

file path:
    each: path in obsolete
    concurrency: 5
    state: "absent"
```

An operation and a module invocation can have `concurrency` and `maxFailures` only together with `each`.

In a group without `each`, `concurrency` above 1 lets the steps of the group run at the same time. The `values` blocks among the steps divide them into batches, and a step cannot read the result of another step of its own batch. [execution.md](execution.md), section 6, defines groups exactly, with these batches.

## 15.5. Failure limits

```rcl
import "./deploy.rcl"

param servers: list[string]

group "Rolling deployment":
    each: server in servers
    concurrency: 3
    maxFailures: 1

    steps:
        deploy host: server
```

When as many iterations have failed as `maxFailures` says:

- No further iteration starts.
- The iterations that run go on to their end, unless the run is canceled.
- The step fails.
- The results of the iterations that ended stay in `iterations`.

`maxFailures` is 1 without it. It decides what is scheduled. It does not turn a failure into a success: with a higher limit the step still fails if one iteration failed.

`policy.allowFail: true` tolerates the failures of iterations. Alone it tolerates all of them. Together with `maxFailures` it tolerates fewer than the limit:

```rcl
param hosts: list[string]

group "Update the hosts" as updated:
    each: host in hosts
    concurrency: 10
    maxFailures: 3
    policy.allowFail: true

    steps:
        exec ["update-host", host]

    output: host

message "Updated: $(join(updated.items, ", "))"
```

Two hosts can fail, and the scenario goes on with the others. When a third one fails, no further host starts and the step fails.

## 15.6. Group outputs

```rcl
param servers: list[string]

group "Check the servers" as checks:
    each: server in servers
    concurrency: 10

    steps:
        http.check "https://$server/health" as health:
            policy.allowFail: true

    outputs:
        host: server
        healthy: health.succeeded
```

A repeated group publishes the outputs of the iterations that succeeded in the order of the collection: `checks.items`. The names inside the iterations stay private.

## 15.7. Semantic equivalence

The operation

```rcl
param obsolete: list[string]

file path:
    each: path in obsolete
    concurrency: 3
    state: "absent"
```

means the same as a group with that iteration and scheduling, with the operation as its only step. Both have the same result.

## 15.8. Batches

`concurrency` is a sliding window: a new iteration starts as soon as one has ended. Work in batches, with a check after every batch, goes over the batches that `chunk` makes.

```rcl
import "./update.rcl"

param servers: list[string]

group "Rolling update":
    each: batch in chunk(servers, 2)

    steps:
        group "Batch":
            each: server in batch
            concurrency: 2

            steps:
                update host: server

        http.check "https://$(batch[0])/health"
```

The outer group has the concurrency 1, so the batches run one after the other. A batch that fails ends the run before the next batch starts.

## 15.9. Policies of a group

A group can have the policies `timeout`, `allowFail`, `attempts` and `delay`. They mean what they mean for a module invocation ([execution.md](execution.md), section 6).

```rcl
param previous: string

group "Upgrade":
    policy:
        timeout: 30m
        allowFail: true

    steps:
        exec "app-upgrade --latest"
        exec "systemctl restart app"

    on failure:
        exec ["app-upgrade", "--version", previous]
        exec "systemctl restart app"

message "The run goes on"
```

- With `allowFail: true`, a failure inside the group ends the group, its hooks run, and the run goes on with the next step. This is how several steps are rescued together.
- With `timeout`, all steps of the group share one deadline. When it passes, the step that runs is ended, and the group fails with `RCL5003`.
- With `attempts`, the group starts again after a failure, after a wait of `delay`. A `fail` in it ends the tries at once ([execution.md](execution.md), section 3.2).
- Another policy on a group is the error `RCL2105`, at the name of the policy.

## 15.10. A limit for the whole run

`concurrency` counts the iterations of one repeated step. `sharedLimit` counts all executions of the step in the run:

```rcl
param devices: list[string]

group "Collect from $(device)":
    each: device in devices
    concurrency: 20

    steps:
        exec ["archive", device]

        exec ["fetch", device]:
            sharedLimit: 1

        exec ["verify", device]
```

Twenty devices prepare their archives at the same time, and one after the other sends it. A device that has sent its archive goes on to `verify` and does not wait for the others.

- An operation, a module invocation and a group can have `sharedLimit`, with or without `each`. Its value is an `int` of at least 1 (`RCL4005`). A `match` step has none.
- Every execution of the step counts, whichever iteration, host or invocation of a module leads to it.
- A group with `sharedLimit` protects a sequence. The next one starts when all steps of the group have ended:

```rcl
param nodes: list[string]

group "Update $(node)":
    each: node in nodes
    concurrency: 5

    steps:
        exec ["download", node]

        group "Restart $(node)":
            sharedLimit: 1

            steps:
                exec ["restart", node]

                exec ["ready", node]:
                    policy: {attempts: 30, delay: 2s}
```

[execution.md](execution.md), section 5.4, defines when an execution waits, and what it holds.

---

# 16. Results

## 16.1. Common result fields

The result of an operation is a record. Every result has the common fields:

| Field | Type | Meaning |
|---|---|---|
| `status` | `string` | `"success"`, `"failed"` or `"skipped"` |
| `outcome` | `string` | `"notStarted"`, `"completed"` or `"unknown"` |
| `succeeded`, `failed`, `skipped` | `bool` | One of them is true, by `status` |
| `changed` | `bool?` | Whether the operation changed something; null if it cannot tell |
| `attempts` | `int` | How many tries were made |
| `duration` | `duration` | The time that the operation took |
| `error` | `Error?` | The failure |
| `output` | The type of the output | The published output, possibly missing |

[operations.md](operations.md), section 1, defines the result exactly: the order of the fields, their values, and the type `Error` with `code`, `name` and `message`.

The common fields are a closed set for a language version. A later version of the language can add one; a package or a contract cannot. So a field of an output that is read through the result (section 39.8) keeps its meaning.

## 16.2. Results of an operation

A contract adds the fields of its operation after the common fields. `exec` and `sh` add `stdout`, `stderr`, `exitCode` and `text`. A `probe` also adds `ok`. They are optional: a process that never started has none of them.

| Field | Type |
|---|---|
| `stdout` | `string` |
| `stderr` | `string` |
| `exitCode` | `int?` |
| `text` | `string` |

The result of a module invocation has the common fields and the output that the module declares. The results of the steps inside the module stay private.

## 16.3. The values of a result

| Situation | `status` | `outcome` | `exitCode` | `changed` |
|---|---|---|---|---|
| A process ended with an accepted code | `success` | `completed` | The code | As the operation says |
| A process ended with another code | `failed` | `completed` | The code | As the operation says |
| A process could not start | `failed` | `notStarted` | null | `false` |
| The connection was lost after the process was started, and the process could not be picked up again (section 26.3) | `failed` | `unknown` | null | null, unless something else tells |
| The guard is false | `skipped` | `notStarted` | Missing | `false` |
| The output cannot be evaluated | `failed` | `completed` | As the process gave it | As the operation gave it |

`changed` of a process is null, because the engine cannot know what a program did, unless `readOnly: true` or `changedWhen` says it. An operation that only reads has `changed: false`.

Several results, of tries, of iterations or of the steps of a group, make one value of `changed`:

1. `true` if one of them changed something for certain.
2. Otherwise null, if one of them is null.
3. Otherwise `false`.

In a dry run, `changed` has one more state: the value that only a run can give (dry-run.md, section 5).

## 16.4. Accepted exit codes

```rcl
exec ["test", "-x", "/usr/sbin/nginx"] as check:
    okCodes: [0, 1]

exec "apt-get install --yes nginx":
    when: check.exitCode == 1
```

`okCodes` applies only to a process that ended with an exit code.

## 16.5. Single output

```rcl
exec "nproc" as cpus:
    output: result.stdout
```

An optional type stands before the value: `output: string = result.stdout`. The value must be present (`RCL2303`).

`output` without a type can also stand on the line of the head: `exec "nproc" as cpus, output: result.text` (section 39.3).

## 16.6. Multiple outputs

```rcl
exec "git rev-parse HEAD" as git:
    outputs:
        revision: result.text
        code: result.exitCode
```

`outputs` is a short way to write an output that is a record. Each entry is a field of the record.

- `output` and `outputs` exclude each other, also when one of them is a prefix property (section 39.12). The second of them is the error `RCL1203`.
- An entry of `outputs` can be possibly missing. Its field is then optional in the output record.
- The entries can stand between braces: `exec "git rev-parse HEAD" as git, outputs: {revision: result.text, code: result.exitCode}` (section 11.2).

## 16.7. The result binding

`result` is the result of the operation itself. It can be used in these places of the operation only:

- `output` and `outputs`;
- the policies `changedWhen` and `failedWhen`;
- the steps of its hooks, `on failure` and `always`.

Anywhere else it is the error `RCL2009`, at the name.

```rcl
exec "app-status --json" as status:
    output: json.decode[map[string]](result.stdout)

message status.stdout
```

The field `output` of a result holds the output of the operation, if it has one. The other fields of the result stay readable next to it.

## 16.8. Publication rules

The output is published after it has been evaluated. A failed or a skipped operation has no output. The other fields of its result, such as `stderr` of a process that failed, stay readable.

A step that reads an optional field needs a test of its presence, a fallback such as `??`, or a place where the checker knows that the field is present (section 16.9).

## 16.9. Result fields in the checker

`output`, and the result fields that the contract marks as optional, are optional fields of the result. All other fields are always present.

The checker treats the optional fields of a result `x` as present in these places:

| Place | Present |
|---|---|
| A step that follows the operation in the same sequence, if the operation has no guard and does not allow failure, and the output of the scenario | The optional fields of `x` |
| `output` and `outputs` of the operation itself | The optional fields of `result` |
| Where `x.succeeded` is known to be true (section 8.7) | The optional fields of `x` |

For this rule, `creates` or `removes` on `exec` or `probe` counts as a guard ([operations.md](operations.md), section 3.6).

Everywhere else they can be missing. This holds after an operation with a guard because it may have been skipped. It also holds after an operation with `allowFail`: it may have failed. A `values` block between two steps changes nothing: a step after it still follows the operation.

The types do not change with the presence. `exitCode` of a process stays an `int?`.

Where `x.failed` is known to be true, `x.error` is not null. No other test of a result narrows: `not x.failed`, `not x.skipped` and a comparison of `x.status` with a string tell nothing.

These two tests work on the name that `as` binds, and on `result`. A value that holds a copy of a result, as `y` after `values:` with `y: x`, is an ordinary record: `y.succeeded` narrows nothing, and `y.stdout is present` works as for every optional field.

A result has the field `output` only if its operation has an output. Reading `output` of another result is the error `RCL2002`, at the name of the field.

[execution.md](execution.md), section 9, extends these rules to groups, module invocations, `match` steps, repeated steps and hooks.

---

# 17. Conversion and external data

## 17.1. Conversion functions

| Function | Purpose |
|---|---|
| `parse[T](text)` | Reads a value from its text |
| `convert[T](value)` | Converts a typed value to another type |
| `bind[T](value)` | Checks decoded data and builds a value of a record type from it |
| `json.decode[T](text)` | Decodes JSON. Omit `[T]` for `any`. |
| `yaml.decode[T](text)` | Decodes YAML. Omit `[T]` for `any`. |
| `json(value)` | Writes JSON |
| `yaml(value)` | Writes YAML |

[values.md](values.md), sections 10, 12 and 13, defines them exactly.

## 17.2. Text parsing

```rcl
values:
    port: parse[int]("8080")
    interval: parse[duration]("30s")
    enabled: parse[bool]("true")
    ratio: parse[float]("0.75")
```

Parsing is strict.

| Target | Accepted text | Examples |
|---|---|---|
| `int` | Decimal digits with an optional `-` | `8080`, `-1`, `007` |
| `float` | A decimal number with an optional `-`, fraction and exponent | `0.75`, `3`, `1e-3` |
| `bool` | `true` or `false` | `true` |
| `duration` | The form of a duration literal with an optional `-` | `30s`, `1h30m`, `-1.5s` |
| `datetime` | RFC 3339 with `T`, and with `Z` or a numeric offset | `2026-03-01T12:00:00+01:00` |
| `string` | Any text | |

Nothing else is accepted: no white space around the value, no `+`, no digit separators, no other spelling of a truth value. Text that does not fit is the error `RCL4006`, at the name of the function. [values.md](values.md), section 10.1, gives the exact grammar for each type.

White space is removed explicitly:

```rcl
exec ["appctl", "port"] as appctl

values:
    port: appctl.stdout
        |> trim
        |> parse[int]
```

## 17.3. Typed conversion

```rcl
values:
    a: convert[float](42)
    b: convert[string](8080)
    c: convert[int](42.0)
```

A conversion never loses information. `convert[int](42.7)` is the error `RCL4006`.

`convert` never reads text as a number; that is the task of `parse`. These conversions exist:

| From | To | Condition |
|---|---|---|
| `int` | `float` | The float has exactly the value of the integer |
| `float` | `int` | The float has no fraction and is in the range of `int` |
| A scalar type | `string` | Always; the text form of section 10.4 |
| `string` | `bytes` | Always; the UTF-8 encoding |
| `bytes` | `string` | The bytes are valid UTF-8 |
| `T?` | `T` | The value is not null |
| `any` | `T` | The value has the type `T`, or converts to it by a rule of this table |
| `list[A]`, `map[A]` | `list[B]`, `map[B]` | Every element converts from `A` to `B` |
| `T` | `T`, `T?` or `any` | Always |

A pair that is not in the table is the error `RCL2301`. A value that does not meet the condition is the error `RCL4006`.

`bind[T]` builds a value of a record type, or of a type that contains records, from data that is already decoded: a value of the type `any`, a map, or another record. It follows the rules of `json.decode[T]`: it applies the defaults of missing fields, and it rejects unknown fields, missing required fields and values of a wrong type with the error `RCL6103`.

## 17.4. Decoding a document

```rcl
type Server:
    name: string
    address: string
    enabled: bool = true

exec "inventory --format json" as inventory:
    output: json.decode[list[Server]](result.stdout, at: "/data/servers")
```

The optional argument `at` selects a part of the document with a JSON Pointer (RFC 6901). The decoder checks that part against the type, and only that part.

With no type argument, both decoders return `any` (section 39.10). A field or index of that value can be missing. To return JSON null for an absent release, write `output: json.decode(raw).releases[0].name ?? null`. Without the fallback, the output gives `RCL2303`. An inferred record can instead omit the field. A fallback does not handle a malformed document, an absent path selected by `at` or a lookup on the wrong kind of value.

For the YAML document `version: 1.20`, `yaml.decode(config, at: "/version")` gives the number `1.2`. The call `yaml.decode[string](config, at: "/version")` gives the string `"1.20"`.

## 17.5. External data for the contract of a scenario

```rcl
import "./deploy.rcl" as deploy

exec "config-tool --json" as config:
    output: json.decode[deploy.Args](result.stdout)

deploy:
    forward config.output
```

The input contract of a scenario is also the schema of a decoded document (section 6.5).

## 17.6. Partial configuration

```rcl
exec "config-tool --json" as config:
    output: json.decode[partial[deploy.Args]](result.stdout)

deploy:
    forward config.output

    servers: servers
    release: release
```

The whole contract of the invoked scenario is checked before the invocation. If a required field can be missing from the document, the caller gives it, or builds and checks a complete record before the invocation.

## 17.7. Conversion errors

Data that is not well formed, a field of the wrong type and a conversion that is not valid are errors with a code and a position.

```rcl
values:
    port: parse[int]("invalid") ?? 8080
```

This value fails with `RCL4006`. `??` replaces a missing value or null, never an error (section 5.5).

## 17.8. Extracting values from text

The output of a program is text. Regular expressions extract values from it.

```rcl
exec ["nginx", "-v"] as nginx:
    readOnly: true

    policy:
        allowFail: true

values:
    found: regex.find(nginx.stderr ?? "", 'nginx/([0-9]+\.[0-9]+\.[0-9]+)')
    installed: found[1] if found is present else ""
    outdated: installed == "" or version.lt(installed, "1.26.0")
```

| Function | Result |
|---|---|
| `regex.matches(text, pattern)` | Whether the pattern matches somewhere in the text |
| `regex.find(text, pattern)` | The first match as a list: the whole match, then one element for every group. Missing if there is no match |
| `regex.findAll(text, pattern)` | All matches, each as for `regex.find` |
| `regex.replace(text, pattern, replacement)` | The text with every match replaced; `$1` in the replacement inserts a group |
| `regex.split(text, pattern)` | The parts of the text between the matches |
| `regex.escape(text)` | A pattern that matches the text literally |

The syntax is a fixed subset of the RE2 syntax, with the same meaning in every implementation. It has no backreferences and no lookaround. `\d`, `\w`, `\s` and `\b` cover ASCII only. [values.md](values.md), section 14, defines the syntax and the matching rules.

A pattern is best written as a literal string in single quotes, where a backslash has no other meaning. The checker validates a pattern that is a constant (`RCL2310`, at the pattern). A pattern that is computed is validated when it is used (`RCL4011`, at the name of the function).

A document in JSON or YAML is decoded, not matched (section 17.4).

---

# 18. Forwarding

## 18.1. An isolated invocation

```rcl
import "./deploy.rcl" as deploy

param release: string

deploy:
    host: "web01"
    release: release
```

A module gets the arguments that its invocation binds, and nothing else. It does not see the parameters, values and results of its caller.

## 18.2. Forwarding the parameters

```rcl
import "./deploy.rcl" as deploy

param release: string
param environment: string = "production"

deploy:
    forward params
    host: "web01"
```

`forward params` gives each parameter of the module the parameter of the caller with the same name, after the defaults of the caller. A parameter of the caller that the module does not declare is left out.

## 18.3. Forwarding the arguments

```rcl
import "./deploy.rcl" as deploy

param release: string
param environment: string = "production"

deploy:
    forward args
    host: "web01"
```

`forward args` gives only the arguments that the caller got. A parameter that the caller left out is not forwarded, so the module applies its own default.

## 18.4. Selective forwarding

```rcl
import "./deploy.rcl" as deploy

param release: string
param environment: string
param timeout: duration = 2m
param server: string

deploy:
    forward params only [
        release,
        environment,
        timeout,
    ]
    host: server
```

`only` forwards just the named fields. `except` leaves the named fields out:

```rcl
import "./deploy.rcl" as deploy

param release: string
param timeout: duration = 2m
param server: string

deploy:
    forward params except [timeout]
    host: server
```

Section 18.7 checks the names of both lists.

## 18.5. Forwarding a record

`forward` takes fields from another record: in a typed record for the fields of its type (section 4.4), in the invocation of a module for the parameters of the module, and in the invocation of an operation for its arguments. The `forward` entry has the same words in each of its places:

| Place | Example |
|---|---|
| A line of a typed block | `forward source only [host, port]` |
| An entry between the braces of a typed record literal | `Server {forward source only [host, port], port: 443}` |
| A line of the block of an invocation | `forward params` |
| A part of the line of an invocation (section 39.3), also of a case on one line (section 39.9) | `deploy "web01", forward params except [timeout], host: server` |

- It stands nowhere else: not between braces without a type, in a block of fields without a type, in `defaults`, in `values`, in a list or in a call. There it is the error `RCL1101`, at the source.
- The source is a name or a sequence of names separated by dots. Its first name is no word of `VarWord` (section 33.12). With such a word as a source, `deploy forward when only [a]` would have two readings: the argument `forward` with the guard `only[a]`, or the source `when`.
- The entry is the word `forward` and a name after it. In every other use `forward` is an ordinary name: `deploy forward` has the primary argument `forward`, `deploy forward: x` and `{forward: 1}` name an argument and a field, `{forward}` is a shorthand field, and `deploy forward {a: 1}` has a typed record of a type `forward` (appendix A.22).
- In a typed record the receiver is the type of the block or the type before the braces. A map has no declared fields and cannot receive a `forward` (`RCL2301`, at the type).

```rcl
type Input:
    host: string
    port?: int
    owner: string

type Server:
    host: string
    port: int = 80

param source: Input

values:
    web: Server:
        forward source only [host, port]
    admin: Server:
        forward source except [owner]
        port: 443

output: [web, admin]
```

With only `host` and `owner` in the input, `web.port` is 80. The explicit binding gives `admin.port` the value 443 for any input. `Server {forward source except [owner], port: 443}` builds the same value as the block of `admin`.

In a module invocation the source is often a field of a record:

```rcl
import "./database.rcl" as database

type Settings:
    database: database.Params

param configuration: Settings

database:
    forward configuration.database
```

On one line the invocation is `database forward configuration.database`.

In the invocation of an operation the fields give arguments by their names, as the entries of `args` do (section 12.9). They never give a structural property of the invocation, such as `when` or `policy`.

```rcl
type Command:
    cmd: list[string]
    workdir?: string

param test: Command

exec forward test, title: "Run the tests"
```

- An argument that only a module of `std/` can bind is no argument of the receiver elsewhere: `code` of `fail` ([operations.md](operations.md), section 5).
- An argument whose value has to be constant gets none from a `forward`: `script` of `sh` (section 12.11), and `code` of `fail` in a module of `std/`. If the entry selects a field for it and no other binding gives it, that is the error `RCL2208`, at the source.

The source must be a present record of a known type. Another type, including `any`, is the error `RCL2205` at the source. A record that can be missing or null gives `RCL2303` or `RCL2304` there (section 4.10).

- Without a filter, select fields with the same name in both records. Ignore other fields.
- `only [a, b]` selects just the named fields.
- `except [a, b]` removes the named fields from the selection.

Check the names of either filter in order. For each name, check the source first. A name missing from the source gives `RCL2205`, even when the receiver also lacks it. For `only`, a name present in the source but missing from the receiver gives `RCL2202`. Both errors point at the name in the filter.

## 18.6. A context as one argument

```rcl
import "./audit.rcl" as audit

param release: string
param environment: string

audit:
    deployment: params
    event: "started"
```

`audit.rcl` declares:

```rcl
type Deployment:
    release: string
    environment: string

param deployment: Deployment
param event: string
```

`params` is a record of the type `Params` of the caller (section 6.5). As the value of one argument, it is assigned to the type of the parameter by its structure (section 4.10).

## 18.7. Binding precedence

The order of the entry and the explicit fields or arguments has no effect on selection. A second `forward` in one typed record or in one invocation is the error `RCL1201`, at the second entry.

The source of a `forward` has one of these types.

| Source | Type |
|---|---|
| `args` | The type `Args` of the forwarding scenario. A parameter with a default is an optional field, so it can be missing |
| `params` | The type `Params` of the forwarding scenario. Every field is present |
| A result field such as `x.output`, or another name | Its record type |

For each field of the receiver, each parameter of the module or each argument of the operation:

1. Use the explicit binding if there is one, even if its value is missing. In an invocation, the primary argument binds the primary parameter, or the primary argument of an operation.
2. Otherwise, use the selected field of the source. Forward the whole value. Do not combine the fields of nested records. The forwarded type must fit the receiving field, parameter or argument (section 4.10). Report an incompatible type at the source of `forward`.
3. If there is no binding or the selected value is missing, apply the receiving default. An explicit null is a value and blocks the default.
4. Without a default, an optional field can stay missing. For a required field, no binding gives `RCL2203` at the type, and for a required parameter or argument at the head of the invocation. A binding that can be missing gives `RCL2303` at the explicit value or at the source of `forward`.

Types are compared by their structure (section 4.10), also between modules. A field is forwarded to a parameter when its type is assignable to the type of the parameter, wherever the two types are declared.

## 18.8. Example

The caller:

```rcl
param release: string
param timeout: duration = 2m
```

The module `deploy`:

```rcl
primary param release: string
param timeout: duration = 30s
```

When the caller gets only `release`:

| Invocation in the caller | `timeout` in the module |
|---|---|
| `deploy release` | `30s` |
| `deploy` with `forward args` | `30s` |
| `deploy` with `forward params` | `2m` |
| `deploy` with `forward params` and `timeout: 5m` | `5m` |
| `deploy release` with `timeout: args.timeout` | `30s` |

In the last row `args.timeout` is missing, so the explicit binding is missing, and the module applies its default.

## 18.9. Embedding the parameters of a module

```rcl
import "./database.rcl" as database

params:
    embed database.Params
    application: string

database:
    forward args
```

A parameter block that embeds the type `Params` of a module declares the parameters of that module, with their types, their defaults and their documentation (section 6.2). `forward args` then gives the module what the caller got, and the module applies its own defaults. A value of the type `database.Params`, in contrast, is a record whose defaults were applied already.

---

# 21. Policies

```rcl
exec "make test" as tests:
    title: "Running the tests"

    policy:
        timeout: 5m
        attempts: 3
        delay: 5s
```

`policy` says how long a step may take, how often it is tried, whether its failure ends the run, and when it counts as changed or failed. Its entries can stand between braces too, also on the line of the head: `exec "make test", policy: {timeout: 5m, attempts: 3}` (section 11.2).

## 21.1. The policies

There are six policies: `timeout`, `attempts`, `delay`, `allowFail`, `changedWhen` and `failedWhen`. [execution.md](execution.md), section 3.1, defines them in one table: their types, their values without the policy, their limits, and which steps can have them. An operation can have all six. A group and a module invocation can have all but `changedWhen` and `failedWhen`.

`attempts` counts the first try. The title of an operation is not a policy. It is a property of the operation (section 12.8).

`defaults` gives policies to the operations of a scope: `defaults: policy.timeout: 30m` (section 39.5).

## 21.2. Timeout

Every operation has a deadline. Without the policy `timeout`, its contract gives the default, which is 10 minutes unless the contract says otherwise. The policy is a duration: a scenario cannot write "no deadline", and a long job gets a long deadline. A group and a module invocation have a deadline only with the policy.

An operation has the earliest of its own deadline and the deadlines of the groups and invocations around it. The deadline covers all tries, the waits between them and the evaluation of the output ([execution.md](execution.md), section 3.5).

## 21.3. Tries

The author gives the number of tries and the wait between them. The engine decides whether a try that failed is made again:

- A try whose outcome is `notStarted` or `completed` is made again.
- A try whose outcome is `unknown` is made again only if the operation is safe to repeat: its contract says so, it only reads (`readOnly: true`, `probe`), or it has `creates` or `removes`. The engine cannot tell how far such a try got, and a process with an effect must not run twice unless the author says that this is safe.
- An error of the scenario, such as an argument outside its limits or an output that cannot be evaluated, is never tried again. Neither is `fail`, a deadline that passed, or a cancellation.

The tries belong to one execution. A try never changes the program. [execution.md](execution.md), section 3.2, gives the rule exactly.

## 21.4. Tolerated failure

```rcl
exec "app-selftest" as check:
    policy.allowFail: true

message "The self test failed":
    when: check.failed
```

A failure that `allowFail` tolerates does not end the run. The result keeps its status `failed` and its error.

## 21.5. Conditions after a try

```rcl
exec "appctl update" as update:
    policy:
        changedWhen: result.stdout == "updated"
        failedWhen: result.exitCode == 2
```

`changedWhen` and `failedWhen` can read `result`. They cannot turn a try without evidence, such as a program that was not found or an outcome that is unknown, into a success ([execution.md](execution.md), section 3.3).

---

# 22. Templates

A template is a pure function, declared in a scenario, that gives a text or typed data.

## 22.1. Text templates

```rcl
template greeting:
    param name: string

    text: f|
        Hello, $name!
        Welcome to the application.
```

```rcl
message render(greeting, "John")
```

Arguments can be named:

```rcl
message render(greeting, name: "John")
```

The first argument of `render` is the name of a template, not a value: a name, or `alias.name` for a template of an imported file or package (section 13.2). It is looked up among the templates (section 28.8), so a value with the same name is not found there.

| Error | Code | Position |
|---|---|---|
| The call has no argument, or its first argument is a named one | `RCL2203` | The name `render` |
| The first argument is no name: a string, a call or another expression | `RCL2001` | The argument |
| The name cannot be resolved | `RCL2001` | The first part that cannot be resolved: the name if the file has no such template, the alias if it is not the alias of an import, the name after the dot if the import has no such template |
| `render` is a stage of a pipeline | `RCL2302` | The name `render` |
| `render` has type arguments | `RCL2305` | The first type argument |

The other arguments bind to the parameters of the template, by position in the order of their declaration, or by name. The errors are those of every call: `RCL2201`, `RCL2202`, `RCL2203` and `RCL2204` (section 8.6). The result has the type of the template (section 22.5).

### Line breaks in a value

A value cannot add a line where the author of the template wrote one line. If `$name` or `$(expression)` has other text on its line, a value with a line feed or a carriage return is the error `RCL4014`, at the dollar sign, when the template is evaluated:

```rcl
template unit:
    param user: string

    text: f|
        [Service]
        User=$user
```

`render(unit, "app\nExecStartPre=/bin/evil")` fails, and so does `render(unit, result.stdout)` where a program printed a line feed at the end. `trim` removes that one.

- An insertion that is alone on its line takes every text. Only spaces can stand before it and after it, as for `$[...]` (section 22.2). Another insertion is other text, also if its value is empty.
- A line is a line of the text that the literal gives, after its escapes, its margin and its folding.
- The rule holds for the body of a template and for the `text` of a section, where it is a literal, a file (section 22.6), or a literal in parentheses, in a branch of a conditional or in a case of a `match`.
- A literal at such a place inside of `$(...)` is text of the template too, with the lines around it. Its own line feeds are no error, and its insertions follow this rule: `$("\n    port $port" if port has value else "")`.
- So is a literal that an operator or `join` puts together with others: an operand of `+` or `??`, the separator of `join`, and an element of the list display or of the comprehension that `join` takes, as in `$(join(["name $n\n" for n in names], ""))`. Any other operand or element is a value and follows the rule. It has other text on its line if a literal beside it has some there. Beside an element of `join` stand the separator, or another element if the separator has nothing but spaces, and the text around the insertion.
- A call of `json` takes every place. It writes a line break of the data as an escape, so its text has more than one line only where the template asks for that with `indent`: `config = $(json(config, indent: 2))`.
- Everywhere else, interpolation takes every text. To put a text of several lines behind other text on purpose, build it in `values` and insert it alone.

The message names the insertion, not the value. The checker reports the error for a constant expression (section 8.10) at such a place.

## 22.2. Fragment insertion

```rcl
template backend:
    param name: string
    param nodes: list[Node]

    values:
        members: collect
            each: node in nodes
            when: node.enabled
            item: "server $(node.name) $(node.address) check"

    text: f|
        backend $name
            balance roundrobin
            $[members]
```

`$[expression]` inserts a list of texts as lines, in a block literal with `f` and in a template file (section 22.6).

- The expression has the type `list[string]`, or it is the name of a section (section 22.3). Another type is the error `RCL2301`, at the expression.
- The insertion is the only thing on its line. Only spaces can stand before it, and they are its indentation. Spaces after it are allowed and give nothing. Other text on the line is the error `RCL1005`: at the dollar sign if the text stands before the insertion, and at the first character after the insertion that is not a space otherwise.
- The texts are never read again for insertions.

The insertion is made in these steps:

1. One line feed at the end of every text is removed.
2. The texts are joined with the separator. It is one line feed, or the separator of a section (section 22.4).
3. The result is split into lines, and every line that is not empty gets the indentation of the insertion.
4. The lines take the place of the insertion. The line feed after the insertion stays.

An empty text in the list is a text: it gives an empty line. If the list is empty, the insertion disappears together with the line feed after it, or with the line feed before it if it is the last line of the text.

In a folded literal (`f>`) the line of an insertion is never joined with the line before it or after it.

## 22.3. Sections

```rcl
template backend:
    param name: string
    param nodes: list[Node]

    section members:
        each: node in nodes
        when: node.enabled
        text: "server $(node.name) $(node.address) check"

    text: f|
        backend $name
            balance roundrobin
            $[members]
```

A section builds a list of texts, like `collect` with `item`. A section without `each` gives zero texts or one.

```rcl
section proxyConfig:
    when: proxy has value

    text: f|
        proxy.enabled=true
        proxy.url=$proxy
```

- `when` of a section sees the names of its `each`, and it narrows for `text` as a guard does (section 8.7).
- The name of a section is a value of the type `list[string]` in the values, the other sections and the body of the template: `len(members)` is the number of its texts.
- A parameter, a value and a section of one template cannot have the same name (`RCL2006`, at the second).

The separator of a section is used only where `$[...]` holds nothing but the name of the section. Parentheses around the name change nothing. `$[sort(members)]` joins with a line feed.

## 22.4. Separators

```rcl
section hosts:
    each: server in servers
    separator: "\n\n"

    text: f|-
        Host $(server.name)
            HostName $(server.address)
            User deploy
```

`separator` is a `string`. It can read what the template can read, but not the names of `each`. It is evaluated once each time that its section is evaluated, after the texts, also if no insertion uses it.

## 22.5. Structured templates

```rcl
type Target:
    host: string
    port: int
    enabled: bool = true

type InventoryServer:
    ip: string
    port: string
    active: bool

template normalizeServer returns Target:
    param source: InventoryServer

    data:
        host: source.ip
        port: parse[int](source.port)
        enabled: source.active

values:
    targets: collect
        each: server in inventory
        item: render(normalizeServer, server)
```

A template has exactly one body: `text`, `data` or `source`.

| Body | `returns` | Type of the result |
|---|---|---|
| `text`, `source` | None, or `string` | `string`. Another type after `returns` is the error `RCL2301`, at that type |
| `data` | A type | That type. The data has it as its expected type (section 4.11) and must fit it (`RCL2301`) |
| `data` | None | The type of the data. The data must have a type of its own (`RCL2307`) and must be present (`RCL2303`) |

A structured template keeps the presence and the nullability of its values.

## 22.6. Template files

```rcl
template upstream:
    param name: string
    param servers: list[Server]

    section members:
        each: server in servers
        when: server.enabled
        text: "server $(server.address);"

    source: "./upstream.conf.rclt"
```

The file `upstream.conf.rclt`:

```text
upstream $name {
    least_conn;

    $[members]

    keepalive 32;
}
```

The name of a template file ends in `.rclt`. The file is read and checked with the scenario that names it.

The whole file is the text of the template, with the insertions of an `f|` literal: `$$` is a dollar sign, and a backslash has no special meaning. An error in the file is reported at its place in the file.

- The path follows the rules of section 13.2. A file that cannot be read is the error `RCL2101`, at the path.
- The file must be valid text, as a scenario must (`RCL1001`). A byte order mark at its start is the error `RCL1007`.
- Every line break becomes one line feed.
- No margin is removed, and nothing is added or removed at the end. A file that ends with a line feed gives a text that ends with one. A file that does not gives a text that does not.
- A file is read only if a template names it.

## 22.7. Restrictions

A template can use functions, files of the project (chapter 23), collections and other templates. It cannot run an operation, invoke a scenario, open a session, obtain a secret, or evaluate source that it builds.

A template that depends on itself, through other templates too, is the error `RCL2008`, at the name of the first template in the source that is part of the cycle.

A template is closed: its result depends on its arguments and on files of the project only. This is why a template of an imported file can be rendered without an invocation of that file, and why a test needs nothing but an input.

| Name inside a template | Meaning |
|---|---|
| A parameter, a value or a section of the template | Visible |
| A parameter, a value, a result, a secret or a session of the scenario; `args`, `params`, `result`, `run` | The error `RCL2009`, at the name |
| A type, a function, a template; the alias of an import before one of them | As everywhere in the file |

So a template can give a parameter the name that a parameter of the scenario has.

Template parameters follow the inference rules of section 6.1, and they take no marker (section 6.7). A call to `render` checks its arguments against the resulting signature. The default of a parameter of a template sees the other parameters of the template. A value or a section of the template in a default is the error `RCL2009`, as in a scenario (section 6.3). Defaults that read each other in a cycle are the error `RCL2008`.

The values and the sections of a template can use each other in any order, but not in a cycle (`RCL2008`).

A template is evaluated each time that `render` is evaluated, in these steps:

1. The arguments, in the order of the source, in the scope of the caller.
2. The defaults of the parameters that were not given: in the order of their declaration, each after the parameters that it reads.
3. The values and the sections: in the order of the source, each after those that it reads. All of them are evaluated, also one that nothing reads. A section gives its texts and then its separator.
4. The body.

An error inside a template has its position in the template. The call of `render` is listed among the invocations that led there (section 13.14), with the position of the name `render`.

A call of `render` is not a constant expression (section 8.10). Its result has the highest level of its arguments (secrets.md, section 2).

## 22.8. Template tests

```rcl
template greeting:
    param name: string
    text: "Hello, $name!"

test "Basic greeting":
    template: greeting

    input:
        name: "Ada"

    expect: "Hello, Ada!"
```

A test compares the result of a template with an expected text or expected data.

- `input` is a block of fields or braces, without a type before them, and gives the parameters of the template by name. Another value is the error `RCL2301`, at the value. The parameters are the expected record: the type of a parameter is the expected type of its value, and `input: {}` is the record without given fields. A name that is no parameter of the template is the error `RCL2202`, at the name. A parameter with a default can be left out, and so can `input` if every parameter has a default. A required parameter that is not given is the error `RCL2203`, at the name of the template, also for `input: {}`.
- `expect` has the type of the result as its expected type.
- Both can use `@embed` (chapter 23), and like a template they do not see the names of the scenario.
- The result and the expected value are compared as `==` compares them. A test whose template or expected value cannot be evaluated has failed.
- Two tests of one file cannot have the same name (`RCL2006`, at the second name).

The check of a scenario checks its tests, but does not run them. A run of the scenario does not run them either, and a program that a tool builds does not contain them. The built-in [test command](tool.md#test) runs the tests of the selected files.

---

# 23. Files of the project

```rcl
file "/usr/local/bin/start":
    content: @embed("./scripts/start.sh")
    mode: 0o755

file "/opt/app/logo.png":
    content: @embed.bytes("./images/logo.png")
```

`@embed` is a value annotation (chapter 40). It gives the content of a file of the project: `@embed` as a `string`, and `@embed.bytes` as `bytes`. It can stand wherever an expression can, such as in the default of a parameter, in a template and in the argument of a function: `sha256(@embed("./app.conf"))`.

- The path is a string literal without insertions (section 33.15). It follows the rules of section 13.2, and is relative to the directory of the file that holds the annotation. A file that cannot be read is the error `RCL2101`, at the path.
- A tool reads the file when it checks the scenario, not during the run. `fs.read` reads a file of a machine during the run.
- The file of `@embed` is UTF-8. The text is the content of the file with nothing changed: it keeps its line breaks as they are, and a byte order mark if the file has one. A file that is not valid UTF-8 is the error `RCL1001`, at the path.
- `@embed.bytes` keeps the bytes of the file as they are.
- The annotation stands for the value, and not for a piece of source. Nothing in the file is an insertion, a quote or an escape.
- The value is not a constant expression, so nothing that depends on it is evaluated by the check (section 8.10).
- Two annotations with the same name and the same file give the same value. A tool reads the file once, also for `@embed` and `@embed.bytes` together.

A program that a tool builds from a scenario contains these files. A tool never puts the value of a secret into a program in this way.

---

# 24. Secrets

## 24.1. Declarations

```rcl
secret registryToken: string
secret deployKey: bytes
```

A secret is a value that the scenario needs and that must not become visible. The scenario never holds the value. A tool or a program gets it before the run starts, and a module gets it from its caller.

[secrets.md](secrets.md) defines sensitive values exactly: the type of a secret, the level of every expression, the class of every sink, the position of `RCL2401`, redaction, and the sources from which a tool gets the value of a secret.

## 24.2. Sensitivity propagation

```rcl
secret registryToken: string

exec "registry-cli push":
    env:
        REGISTRY_AUTH: "Bearer $registryToken"
```

The value of `REGISTRY_AUTH` stays sensitive, because it is computed from a secret.

```rcl
message "Token: $registryToken"
```

This operation is the error `RCL2401`, because `message` shows its text.

Sensitivity propagates through expressions, pipeline stages, collections, templates and outputs.

It does not propagate through an operation. The result of an operation is public unless its contract or the property `sensitive` says otherwise. One default differs: the output of a process that got a value that is not public is sensitive (secrets.md, section 3).

## 24.3. Sensitive results

```rcl
exec "generate-token" as generated:
    sensitive: ["stdout", "text"]

    output: result.text
```

The output stays sensitive, because it reads a sensitive field.

An entire operation may be marked sensitive.

```rcl
exec "generate-credentials" as credentials:
    sensitive: true

    output: json.decode[DatabaseCredentials](result.stdout)
```

`sensitive` is a structural property of an invocation of an operation or of a module (section 12.5). It is not an argument of the operation.

- The value is `true`, `false`, or a list of strings that name fields of the result. It must be a constant (`RCL2208`). A value of another type is the error `RCL2301`.
- `true` marks every field of the result, including `output`. It also hides the arguments: no event, report or record shows their values, and none shows the key of an iteration of the step ([secrets.md](secrets.md), section 7.1).
- `false` marks nothing. On a process it says that the output holds no secret, so `stdout`, `stderr` and `text` are public even if the process got a secret.
- A name in the list that is not a field of the result is the error `RCL2002`, at the name.
- A marked field is sensitive wherever it is read, also through `result`.

`true` suits a step whose arguments hold a private value that is not a secret of the scenario, such as the password in a record of a list:

```rcl file
type Account:
    name: string
    password: string

param accounts: list[Account]

exec ["add-account", account.name]:
    title: "Creating an account"
    each: account in accounts
    env:
        ACCOUNT_PASSWORD: account.password
    sensitive: true
```

A `secret` is the better form where it is possible: the checker follows it through the whole scenario. `sensitive: true` hides the arguments of this one step. It does not change what an argument accepts, and it does not make the values sensitive in another step. To hide the output and to show the command, name the fields: `sensitive: ["stdout", "stderr", "text"]`.

```rcl
secret token: string

exec "registry-cli whoami" as account:
    env:
        REGISTRY_TOKEN: token
    sensitive: false

message "Logged in as $(account.text)"
```

Without `sensitive: false`, the `message` would be the error `RCL2401`: the process got the token, so its output is sensitive.

An argument of an operation that is named `sensitive` is given in `args` (section 12.9).

## 24.4. Protected sinks

```rcl
secret registryToken: string

exec "registry-cli login --username deploy --password-stdin":
    stdin: registryToken
```

A contract says which arguments accept a sensitive value. The arguments of a process and the text of `message` reject one by default.

Every place that receives a value is a sink of one of three classes.

| Class | A sensitive value is | Examples |
|---|---|---|
| Protected | Accepted. The engine uses the value and never shows it | `stdin`, the values of `env`, the `content` of a file, a secret of a module |
| Exposing | Accepted only when the author marked it with `expose` | The arguments of a process, the insertions of a script |
| Public | Rejected | `message`, `title`, a path, a parameter of a module |

The contract of an operation gives the class of each argument ([contracts/README.md](contracts/README.md)). An argument without a class is public. A sensitive value in the wrong sink is the error `RCL2401`.

### Secrets in process arguments

Some programs accept a password only as an argument. Other users of the same machine can then read it in the process list. The author accepts this explicitly:

```rcl
secret registryToken: string

exec "registry-cli login --username deploy --password $(expose(registryToken))":
    title: "Logging in to the registry"
```

`expose(value)` returns its argument. It adds a mark for the checker and changes nothing else:

- The value stays sensitive. The engine redacts it in every output, and a public sink rejects it.
- An exposing sink accepts a sensitive value only if it has the mark.
- A value that is computed from marked values and public values has the mark: `expose("--password=$registryToken")` and `"--password=$(expose(registryToken))"` are both accepted.
- A value that is computed from any sensitive value without the mark does not have it.
- The mark does not pass through `using`, a parameter or an output. A module that receives a secret calls `expose` itself.

Where a program can read the secret from its standard input, from the environment or from a file, that way is safer and needs no mark.

A word of a command line is an argument of a process, and the same rules hold for it (section 12.10). The words of a command line for a parameter of a module are a public sink, as the parameter is (section 6.7). An insertion of a script is an exposing sink too (section 12.11): the value reaches the shell privately, but the script usually passes it on to a program as an argument.

### Environment variables and files

The values of `env` are a protected sink. The names of the variables are public.

A session type passes a sensitive value of `env` privately. It never puts the value into a process argument or into the text of a command line, also not on a remote machine. If it cannot do so, the operation fails before it starts.

The `content` of a file is a protected sink:

- The engine does not show sensitive content in a diff, a plan or an event. It reports only that the content changes.
- A new file is readable by the user of the session only, until it has its owner, its group and its mode ([operations.md](operations.md), section 4.2).
- If the content is sensitive and no `mode` is given, a new file gets the mode `0o600`.

### Module boundaries

A parameter of a module is a public sink. A sensitive value reaches a module through a `secret` declaration of the module and `using`:

```rcl
login:
    using:
        token: "Bearer $registryToken"
```

The output of a module can be sensitive. The caller then holds a sensitive value without a mark.

## 24.5. Lifecycle

All secrets of the entry scenario are obtained before the first step (secrets.md, section 8). If one cannot be obtained, nothing runs. A secret of a module is bound by its caller (`RCL2206`).

A secret that cannot be obtained never becomes a missing value.

## 24.6. Redaction

Sensitive values stay protected in events, errors, the output of processes, the record of runs, dry runs, diffs of files and reports.

A value that is not public is never written in public form.

A sensitive value is redacted as a whole. No part of it is shown, also not the public text around an inserted secret. Each element of a list is redacted on its own, so the other arguments of a process stay readable:

```text
registry-cli login --username deploy --password [redacted]
```

The text that stands for a redacted value in a message is not defined. In events and plans a redacted value has a form of its own ([values.md](values.md), section 16).

---

# 25. Sessions and the target

A session is a way to work on a machine. [sessions.md](sessions.md) defines sessions exactly: the target, when a session is opened and closed, the session types of the prelude, the operations of `host` on another machine, and lost connections. Chapter 26 sums up what happens when a connection is lost.

## 25.1. Required sessions

```rcl
primary param path: string

session backup: host

backup.exec ["tar", "-czf", "/srv/backup/app.tar.gz", path]
```

A module works on its target and needs no declaration for that (section 25.10). A required session is for a second machine, and for a session type that is not a host. It is a declaration at the top of a file: `session`, its name, a colon and its type, a session type or an interface. [sessions.md](sessions.md), section 8, lists the errors.

The caller binds a required session in `using`, with the name of a session:

```rcl
import "./archive.rcl"

sessions:
    storage: ssh:
        host: "backup01"
        user: "backup"
        agent: true

archive "/var/lib/app":
    using:
        backup: storage
```

A required session that the caller does not bind is the error `RCL2206`, at the head of the invocation. Nothing binds a required session of the entry scenario, so a tool refuses to run such a scenario (sessions.md, section 3).

## 25.2. Managed sessions

```rcl
param server: string

secret deployKey: string

sessions:
    remote: ssh:
        host: server
        user: "deploy"
        identity: deployKey
    root: sudo via: remote

root.exec "systemctl restart app"
```

A `sessions` block declares the sessions that its scope owns. It stands among the declarations at the top of a file, or in a group. A scope can have several. Each entry has the name of the session, a colon, the session type, and the settings of the session: in a block after a second colon, as `remote` above, or on the line of the type without that colon, separated by commas, as `root` above. A session type whose settings all have defaults needs none: `here: local`.

The colon after the type opens a block, as the colon after the head of an invocation does (section 3.2). A block of settings without the colon is the error `RCL1002`, at the first character of the block. A colon without a block is the error `RCL1002`, after the colon. Settings on the line after the colon, as in `root: sudo: via: remote`, are the error `RCL1101`, at the first setting.

The settings are the arguments of the contract of the session type. They are bound and checked like the arguments of an operation (section 12.9), and evaluated when the run enters the scope. A setting can name a session that is declared before it, `local`, `sudo` and `target`. A setting that cannot be evaluated, or that is outside its limits, fails the run before its first step, and a group or a module invocation as a failure of its binding ([sessions.md](sessions.md), section 2.1).

The scope opens a session when an operation first needs it, and closes it when the scope ends. A session that no operation uses is never opened.

## 25.3. Shared sessions

Every invocation that receives a session through `using`, or that has it as its target, uses the same session. The module borrows it: it cannot close it, and it learns neither its settings nor its credentials. Passing a session gives access to its operations.

## 25.4. Resources and forwarding

Resources pass through `using`, and a session also through the target of an invocation. `forward` passes data only (chapter 18). It never passes a secret or a session.

## 25.5. Ownership

| A session | Opened and closed by |
|---|---|
| Managed | The scope that declares it |
| Without a declaration (section 25.12) | The sequence of steps that uses it. For a use in the `sessions` block or in `on` of a group, the sequence that holds the group |
| Borrowed | Its owner |

A session cannot outlive its owner. It is not data: a value, a field, an element, an output or an argument of a function cannot hold it (`RCL2402`).

## 25.6. Lifetime

A managed session is closed after the steps, the handlers, the output and the hooks of its scope, also after a failure and after a cancellation. If the scope around runs the handlers (section 27.8), it closes the session at its own end. A group with `each` has its own sessions for every iteration.

## 25.7. Concurrent use

Steps that run at the same time can use one session at the same time if its type has the capability `concurrentOperations` ([operations.md](operations.md), section 2.1). Otherwise the engine lets them wait for each other, whatever `concurrency` says.

## 25.8. Session interfaces

A session interface names operations with fixed contracts. Several session types can implement it. The interface `host` is a machine that runs processes and holds files ([contracts/core.yaml](contracts/core.yaml)).

| Session type | The machine is | Contract |
|---|---|---|
| `local` | The machine that runs the program | [contracts/core.yaml](contracts/core.yaml) |
| `sudo` | The machine of another session, as another user | [contracts/core.yaml](contracts/core.yaml) |
| `ssh` | A machine that is reached over SSH | [contracts/ssh.yaml](contracts/ssh.yaml) |

These are the session types of the prelude. A scenario uses them without an import. Section 25.13 says which profile a session of each type has.

- A session of the type `S` is accepted where `session[I]` is required if `S` implements the interface `I`. A session of the type `I` is not accepted where `S` is required.
- Through a name of the type `session[I]`, only the operations of `I` and the commands whose receiver is `I` are available.
- An operation of an interface has one contract. A session type cannot change its arguments or its result.

## 25.9. Sessions that use another session

```rcl
param server: string

secret deployKey: string

sessions:
    remote: ssh:
        host: server
        user: "deploy"
        identity: deployKey

    admin: sudo:
        via: remote

remote.exec "id -un"
admin.exec "systemctl restart nginx.service"
```

A setting of a session can be a session, such as `via`. The new session then works through it. An operation chooses its privileges by the session that it works on, and a module gets the privileges of the target that its caller gives it. A setting can name only a session that is declared before it, so no cycle can form (`RCL2009`). A session without a declaration counts as declared just before the first session that names it (section 25.12).

## 25.10. The target

Every execution has a target: a session whose type implements `host`. An operation of `host`, or a command whose receiver is `host`, that is written without a session works on the target.

```rcl
import "./webserver.rcl"

param domain: string

exec "nginx -t"
sudo.webserver domain: domain
```

The first step runs `nginx -t` on the machine of the program. The second runs the module `webserver` through `sudo`, and every operation without a session in that module works through `sudo`.

| Execution | Its target |
|---|---|
| The entry scenario | The machine that runs the program, a session of the type `local`, unless a tool binds another one |
| A step of a group with `on` | The session that `on` names (section 25.11) |
| An invocation whose head starts with a session | That session, for an operation and for a module |
| A module invocation without a session | The target of its caller |
| A hook or a handler | The target of the scope that declares it |
| Every other step | The target of the scope that holds it |

- `target` is a predeclared name of the type `session[host]` (section 28.8). It stands where a session stands: `via: target`, or a binding in `using`. It names the target of the scope where it stands. In the properties of an invocation, that is the target of the scope that holds the invocation, also when a session stands before the head. In a `sessions` block and in `on` of a group, it is the target of the scope around the group.
- `exec "uname"` and `target.exec "uname"` are the same operation.
- One module file runs on the machine of the program, through `sudo` and over `ssh`, as its caller decides. It needs no `session` declaration and no `using` for that.
- `local.exec` works on the machine of the program, whatever the target is.

## 25.11. on

```rcl
group "Restart the web server":
    sessions:
        root: sudo

    on: root

    steps:
        exec "nginx -t"
        exec "systemctl restart nginx"
```

- `on` names the target of the steps of the group, of its hooks and of its handlers. Its value is the name of a session: a managed session of the group or of a scope around it, a required session, `target`, `local` or `sudo`. Another value is the error `RCL2301`, at the value. So is a session whose type does not implement `host`.
- A group has at most one `on` (section 33.15). It stands in the block of the group, not before it.
- In the `sessions` block of the group, and in `on` itself, the target is still that of the scope around the group. So `root` above works through the target of that scope. For the same reason, `sudo` there is the session of the sequence that holds the group, and `on: sudo` works through the target around the group (section 25.12). A group that declares a session with the name `sudo` hides that session: there `on: sudo` names the session of the group.
- If a policy or a setting of the group fails, the hooks of the group still run, but `root` above has no settings. An operation in a hook that needs it fails before it starts, with `RCL5006` and the outcome `notStarted`, and nothing runs on any machine ([sessions.md](sessions.md), section 2.2).
- A group without `on` has the target of the scope that holds it.

## 25.12. Sessions without a declaration

The name of a session type of the prelude whose settings all have defaults stands for a session of that type with those defaults. `local` has no settings. The settings of `sudo` all have defaults: `via` is the target, and `user` is `root`.

- The name stands wherever a session stands: before the head of an invocation, as the value of `on`, in `using` and in `via`.
- In one sequence of steps it is one session for every use. The steps of a scenario, of a group, of an iteration of a group, of a hook and of a handler are such a sequence. The session is opened at its first use and closed when the sequence ends. It counts as declared after the sessions that the scope declares, so it is closed before them.
- A session that a setting names, as in `via: sudo`, counts as declared just before the first session that names it instead, so it is closed after the sessions that work through it.
- A use in the `sessions` block or in `on` of a group belongs to the sequence that holds the group (section 25.11).
- `ssh` has settings without a default, so its name alone is no session: `ssh.exec "uname"` is the error `RCL2203`, at `ssh`.
- A `sudo` with a password, with another user or through another session than the target needs a declaration.
- `sudo` and `ssh` are names that the prelude gives, and so is the name of a session type that a later version of the prelude adds. A name that a file declares comes first (section 28.8): every declaration of the value name space can have such a name, such as a parameter, a secret, a value, a result, a session, an alias and a name of `each`.
- The declared name hides the session without a declaration in the whole scope that declares it and in the scopes inside it, also before the step that binds it, because resolution never depends on the order of the declarations (section 13.10). There the name means what the file declares. With a value or a result `sudo`, the head `sudo.exec` is the error `RCL2004`, at `sudo`, and `on: sudo` is `RCL2301`, at the value. With an alias `sudo`, the head `sudo.exec` names an operation behind a module, which is `RCL2004` at `exec` (section 12.9). With a declared session `sudo`, the name is that session.
- The session type keeps its name where the type of a session stands (section 28.8), so `root: sudo` in a `sessions` block declares a session of the type `sudo` in every file. That is how a file that hides `sudo` gets the session.
- `local` and `target` are names of the language: `local` is the machine of the program in every scenario and in the notation of values ([values.md](values.md), section 16). A value, a session or an alias with one of these names is the error `RCL2006`, at the name, and `RCL2007` in an inner scope (section 28.8).

Section 39.15 gives the canonical form.

## 25.13. The profile of a session

```rcl
sessions:
    web: ssh:
        host: "web01"
        user: "deploy"
        agent: true
    root: sudo via: web
    mac: ssh:
        host: "mini01"
        user: "admin"
        agent: true
        os: "darwin"

exec "uptime"
root.package "nginx"
root.service "nginx"
mac.exec "sw_vers"
```

A profile says what a system provides ([profiles/README.md](profiles/README.md)). The program has the profile of its build target (section 40.3). Every session has a profile too: that of the system of its machine. The two are independent. The scenario above passes the check for every build target, also in a program for macOS: `package` and `service` are checked with the profile `linux`, which `root` has from `web`, and `mac.exec` with `darwin`. Only the first step works on the machine of the program.

| Session | Its profile |
|---|---|
| A session of the type `local` | The profile of the program |
| A session of the type `ssh` | The profile that its setting `os` names: `linux` without the setting |
| A session of the type `sudo` | The profile of the session of `via`. A `sudo` without `via` works through the target and has its profile |
| A required session | The profile of the session that the caller binds |
| `target` | The profile of the session that it names |

- The check knows the profile of every session. The setting `os` is therefore a constant expression (section 8.10). Another expression is the error `RCL2208`, at the first name or call that is not constant, and a value that names no profile is the error `RCL4005`, at the value.
- A step is checked with the profile of its target (section 25.10). An operation that the profile lacks is the error `RCL2104`, at the name of the operation (section 12.12): `mac.package "nginx"` above would be this error, at `package`. `on` of a group and a session before the head of an invocation set the target, and with it the profile.
- A module is checked once for each set of profiles that its invocations give to its target and to its required sessions. An operation that one of these profiles lacks is the error `RCL2104` in the file of the module, at the name of the operation. One module file can therefore be valid for a Linux machine and an error for a Mac. It is an error only if an invocation gives it a profile that lacks one of its operations.
- The target of an entry file has the profile of the program, unless a tool gives it another profile ([tool.md](tool.md), section "The build target"). A required session of an entry file, which nothing binds, has the profile of that target.
- `@build` and `@unit.build` do not look at a session (section 40.3). They select the source of the program, which runs on one machine. No annotation selects source by the profile of a session: a step for one system stands in a module of its own, or on a session of its own.
- The run verifies the profile of an `ssh` session when it opens the session. A machine of another system fails the operation that needed the session with `RCL5307`, before any operation runs there ([sessions.md](sessions.md), section 4.2).

A session type of a later part or of a package names its profile in its contract, as these three do ([contracts/README.md](contracts/README.md)).

---

# 26. Lost connections

## 26.1. Opening a connection

`ssh` opens a connection with up to three tries, one second and then three seconds apart. Only a machine that cannot be reached, `RCL5301`, leads to a further try: a failure before the login changed nothing. A key or a login that the machine refuses is not tried again. Neither is a machine whose system is not that of the profile of the session, `RCL5307` (section 25.13). `connectTimeout` limits each try, and for `sudo` the test of `sudo` when its session opens. Operations that wait for the same session share one opening.

After a connection was lost, `ssh` goes on for longer, every ten seconds, until `reconnectTimeout` is over: five minutes, unless the session says otherwise. An operation that was running then, and that is safe to repeat, gets up to three further tries, which `attempts` does not count. With `reconnectTimeout: 0s` there are only the three tries to connect, and only the tries of `attempts`.

```rcl
sessions:
    web: ssh:
        host: "web01"
        user: "deploy"
        agent: true
        reconnectTimeout: 15m

web.file "/etc/motd", content: "Welcome\n"
```

The tries to open a connection are separate from the tries of an operation (section 21.3). [sessions.md](sessions.md), section 6, defines the failures and their codes.

A deadline or a cancellation that ends the opening, before the operation was sent, gives the outcome `notStarted`, as every failure of an opening does. Once the operation may have been sent, the outcome is `unknown`. `notStarted` does not mean that opening the session had no side effects ([sessions.md](sessions.md), section 6.4).

## 26.2. Session states

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Opening: an operation needs the session
    Opening --> Ready
    Opening --> Idle: the tries failed
    Ready --> Lost: the connection ended
    Lost --> Opening: an operation needs the session
    Ready --> Closed: the scope ended
    Idle --> [*]: the scope ended
    Lost --> [*]: the scope ended
    Closed --> [*]
```

A session that was never opened, or whose connection was lost and not opened again, is not closed.

## 26.3. Operations after a lost connection

An operation that runs when the connection is lost fails with `RCL5304` and the outcome `unknown`: the engine cannot tell how far it got. It is tried again only if it is safe to repeat, and if tries are left or the loss gives a further one ([execution.md](execution.md), section 3.2). An operation is safe to repeat if its contract has the capability `reconciliation`, it has `readOnly: true`, it is a `probe`, or it has `creates` or `removes`. Before the next try the session is opened again. An unknown outcome is never reported as a success.

A process of `exec` or `sh` is different. The machine keeps it: the program runs on, and what it prints and its exit code wait on the machine. When the session is open again, the operation goes on where it was, as one try, and its result has no gap. So a long migration that runs from a laptop survives a change of the network:

```rcl
sessions:
    web: ssh:
        host: "web01"
        user: "deploy"
        agent: true

web.exec ["/opt/app/bin/migrate"]:
    policy:
        timeout: 2h
```

The timeout goes on while the machine is away. A process with `stdin` is not kept, and one with `readOnly: true` simply runs again. If the machine does not come back within `reconnectTimeout`, the operation fails with `RCL5304` and the outcome `unknown`, and the program can go on. [sessions.md](sessions.md), section 5.4, has the exact rules and what the machine needs.

---

# 27. Handlers and failures

## 27.1. Handlers

```rcl
param mainConfig: string
param appConfig: string

handler reloadNginx:
    exec "nginx -t"
    exec "systemctl reload nginx"

file "/etc/nginx/nginx.conf":
    content: mainConfig
    notify: reloadNginx

file "/etc/nginx/conf.d/app.conf":
    content: appConfig
    notify: reloadNginx
```

A handler is declared among the declarations at the top of a file, or in a group. Its name is unique among the handlers of that scope (`RCL2006`, at the second name). Handlers have a name space of their own (section 28.8).

`notify` stands in an operation or a module invocation. It names one handler, or a list of them in brackets. A name is looked up among the handlers of the scope of the step and of the scopes around it in the same file. Another name is the error `RCL2001`, at the name. A module does not see the handlers of its caller, and the caller does not see those of the module.

A handler is notified when an execution of the notifying step succeeds and its `changed` is `true`. A step with `each` notifies for every iteration that changed something. `changed: false`, an unknown `changed` and a tolerated failure notify nothing.

A handler runs at most once for one execution of the scope that declares it, also if another scope runs it (section 27.8). A group with `each` executes its scope once for every iteration, and a module once for every invocation.

A dry run predicts the handlers: one that a certain change notifies would run, and one whose notifying step has an unknown `changed` may run (dry-run.md, section 7).

## 27.2. Handler ordering

Three things decide about a handler, and each decides one question:

- `notify` decides what runs.
- The order of the declarations decides in which order.
- The scope decides when.

The handlers that were notified run at the end of their scope: after its last step, before its output is evaluated. With `deferHandlers: true`, the scope around it runs them (section 27.8). They run only if the steps of the scope succeeded. A failure or a cancellation before the end leaves them out, and they are pending (section 27.7).

They run one after the other, in this order:

1. The handlers that the scope got from modules and groups, in the order of the steps that gave them. Those of one module or group stay together, in the order that they have there.
2. The handlers that the scope declares, in the order of their declarations.

The order is that of the text, so it is known before the run. The order of the names after `notify` changes nothing, and neither does it matter which step changed something first or which of two steps at the same time was faster.

```rcl
param backend: string
param site: string

handler reloadBackend:
    exec "systemctl reload backend"

handler reloadNginx:
    exec "systemctl reload nginx"

handler verify:
    exec "curl -fsS http://localhost/health"

file "/etc/backend.conf":
    content: backend
    notify: [reloadBackend, verify]

file "/etc/nginx/nginx.conf":
    content: site
    notify: [reloadNginx, verify]
```

`verify` runs last, whichever files changed.

A handler can notify another one. After each handler, the next one is the first in the order that was notified and did not run. A handler notifies only handlers that are declared after it in its scope, and handlers of the scopes around that. A handler runs once, so a notification of one that has run would be lost. A name of the handler itself or of one before it is the error `RCL2013`, at the name in `notify`. This holds for every `notify` in the body of the handler: also in a nested group, in a handler of such a group, in a hook and in a case of a `match`.

The steps of a handler see what the last step of its scope sees: the results of the steps are published, and a result that can be skipped can be missing. A result inside a handler is not visible outside it.

A failure of a step of a handler is the failure of the scope, with the position of that step. The changes of the handlers count for the result of the scope.

## 27.3. Failure handling

```rcl
param release: string

exec ["deploy", release] as deployment:
    policy.attempts: 3

    on failure:
        message "The deployment failed"

        exec "rollback":
            when: result.outcome == "completed"

    always:
        exec "cleanup"
```

- `on failure` runs after all tries are over.
- `result` is the result of the failed operation or group.
- A recovery that succeeds does not undo the failure.

The hooks are the means of recovery. There are no separate rescue blocks and no checkpoints:

| Need | In Runcil |
|---|---|
| Rescue and cleanup for several steps | A group with `on failure` and `always` |
| Rescue after which the run goes on | A group with `allowFail` and `on failure` (section 15.9) |
| The old version of a file for a rollback | `file` with `backup`; the hook puts the copy back |
| Rollback in phases | One group or module for each phase, each with its own `on failure` |

```rcl
param config: string

fs.stat "/etc/nginx/nginx.conf" as before

file "/etc/nginx/nginx.conf" as conf:
    content: config
    backup: "/etc/nginx/nginx.conf.bak"

exec "systemctl restart nginx":
    on failure:
        exec "mv /etc/nginx/nginx.conf.bak /etc/nginx/nginx.conf":
            when: conf.changed == true and before.output != null

        exec "rm /etc/nginx/nginx.conf":
            when: conf.changed == true and before.output == null

        exec "systemctl restart nginx"
```

A backup is made only when a file that exists changes. The hook therefore puts the copy back only if the file was there before the run; a file that the run created is removed. The copy has the owner, the group and the mode of the old file, with the exceptions of [operations.md](operations.md), section 4.2, so `mv` restores them too.

[execution.md](execution.md), section 4, defines when the hooks run, what `result` is in them, and what a failure inside a hook means for the run.

## 27.4. Lifecycle

```mermaid
flowchart TD
    Start["Evaluate the guard"] --> Applicable{"True?"}
    Applicable -->|No| Skip["Publish a skipped result"]
    Applicable -->|Yes| Bind["Evaluate the title, the policies and the arguments"]
    Bind --> Execute["Try the operation"]
    Execute --> Result{"Outcome"}
    Result -->|Failed| Again{"Try again?"}
    Again -->|Yes| Execute
    Again -->|No| Failure["Run on failure"]
    Result -->|Succeeded| Transform["Evaluate changedWhen and the output"]
    Transform --> Valid{"Evaluated?"}
    Valid -->|No| Failure
    Valid -->|Yes| Notify["Notify the handlers"]
    Notify --> Cleanup["Run always"]
    Failure --> Cleanup
    Cleanup --> Publish["Publish the result"]
```

A failure of the binding runs the hooks without a try of the operation.

## 27.5. Cancellation

A cancellation starts no further step, ends the operations that run, and lets the hooks clean up for a limited time. The errors that were reported before stay. A skipped operation runs no hook.

[execution.md](execution.md), section 8, defines cancellation: which operations get `RCL5004`, which hooks still run and for how long, and where the error of the run points.

## 27.6. The first failure

The first step that fails ends the run, unless `allowFail` tolerates its failure. No later step runs, and the error of the run is the error of that step. [operations.md](operations.md), section 6, gives the code and the position for every kind of failure. A hook does not let the run go on; it only runs before the end.

## 27.7. Handlers that did not run

A step with the policy `attempts` can hold the scope of a handler: a group, a module invocation, or an operation that is a module. If a try of the step fails and another one follows, a handler inside is not lost:

- A handler that was notified in the failed try, and that did not run or failed, counts as notified in the next one when its scope starts. The steps find their work done there and notify nothing, and the service still needs its restart.
- It is the same scope if it stands at the same place in the text, in the same invocations and in the same iterations: the frames are equal without `attempt` ([events.md](events.md), section 2). The keys of a map are compared as they are, also where the events do not show them. It runs the handler where a notified handler of that scope runs, once, with the names and the values of the new try.
- A handler whose scope does not start in the next try waits for the try after it.
- A handler that ran and succeeded is not notified again by this rule, and neither by the option `--run-handlers`: the option counts once for all tries.

A handler of a scope around the step is notified as always. The tries inside do not change that.

A handler that was notified and did not run, because a step of its scope failed or the run was canceled, is pending. So is one that still waits for its scope after the last try, also if this try succeeded. The run reports a pending handler when its scope ends, and inside a step with several tries after the last one, each handler once. The event `handler` has these fields ([events.md](events.md), section 5):

| Field | Value |
|---|---|
| `at` | The position of the name of the handler in its declaration |
| `name` | The name of the handler |
| `state` | `"pending"` |
| `machine` | The machine of the target of the scope of the handler |

A tool also lists the pending handlers, each with its machine, at the end of the run ([tool.md](tool.md)).

A pending handler is not lost when the run is repeated, but it is not notified again either: the step that changed something finds nothing to change in the next run. The option `--run-handlers` of a program performs it ([tool.md](tool.md)). It names handlers by their names or positions, or takes all of them. Each of these handlers counts as notified when its scope starts. It then runs at the end of each execution of its scope by the rules of section 27.2, and once over the tries of a step, whether a step changed something or not.

Handlers do not run after a failure, also not with the option: a restart in the middle of a change that failed can stop a service that ran.

## 27.8. Handlers that the caller runs

A module runs its handlers at its own end. With `deferHandlers: true` on its invocation, the scope around the invocation runs them at its end:

```rcl
import "./nginx.rcl" as nginx
import "./certs.rcl" as certs

nginx:
    port: 443
    deferHandlers: true

certs:
    deferHandlers: true
```

`nginx` writes its configuration and notifies a restart, and `certs` writes the certificate that the configuration names. The restart runs after both.

- `deferHandlers` is a property of the invocation of a module and of a group. Its value is the word `true` or `false`, and no other expression (`RCL1101`). `false` means the same as no property. An operation of the library does not take it, also one that is a module (section 13.16): the property is then the error `RCL2202`, at the word. An operation that a file declares takes it (section 13.17).
- The scope around an invocation or a group is the group, the file, the hook or the handler whose steps hold it. For a step in a case of a `match`, it is the scope around the `match` step.
- A scope with the property gives its handlers away when it ends: those that it declares and that were notified, and those that it got from its own steps. The scope around it runs them before its own handlers, in the order of the steps that gave them (section 27.2). A group without the property runs the handlers that it got, and then its own.
- If a scope with the property fails, the handlers that it declares are pending (section 27.7), also if the failure is tolerated: they can read results that are missing then. It still gives away those that it got from steps that succeeded. So a restart that a module needs is not lost when a later step of the group around it fails and `allowFail` tolerates that.
- An invocation with `each` gives the handlers of each iteration that succeeded, with the values of that iteration, in the order of the collection. Steps of a group that run at the same time give them in the order of the source.
- Such a handler sees what it sees at the end of its own scope: the names, the parameters and the results there, and the same target and sessions. A session that its scope uses stays open until the scope that runs the handlers ends.
- The result of the module or of the group is published before its handlers run. `changed` does not count them, `output` is evaluated, and the hooks of the invocation run. A hook that fails changes nothing about the handlers that were given. A deadline of the invocation ends there too.
- For everything else the handler belongs to the scope that runs it. Its changes count for the result of that scope. A failure of it is a failure of that scope, under the deadlines and with the hooks of that scope. If that scope fails before, the handler is pending.
- `--run-handlers` names the handler as before. It counts as notified when its own scope starts, and runs where a notified handler of that scope runs.

A handler of the caller runs after those of its modules. So a check of the whole service stands there, and both calls notify it:

```rcl
import "./nginx.rcl" as nginx
import "./certs.rcl" as certs

handler verify:
    exec "curl -fsS https://localhost/health"

nginx:
    port: 443
    deferHandlers: true
    notify: verify

certs:
    deferHandlers: true
    notify: verify
```

What has to happen *before* the handler of a module cannot be a handler of the caller. It stands in the handler itself, such as `systemd.reload` before `service.restart`. Then a failure, a repair with `--run-handlers` and another caller cannot separate the two. A step of the caller runs before all handlers too, but in a repair a step with `when: nginx.changed == true` does not run.

---

# 28. Names

## 28.8. Name spaces

A name is looked up in the name space that its place selects.

| Name space | Holds | Used |
|---|---|---|
| Values | Parameters, secrets, sessions, values, results, the names of `each`, the variables of `collect` and of a section, the parameters, values and sections of a template, the aliases of imports, the declared operations (section 13.17), the predeclared `args`, `params`, `result`, `run` and `target`, and the session types of the prelude `local`, `sudo` and `ssh` | In expressions. An alias and a declared operation stand as the head of an invocation and as the first part of a qualified name (sections 13.10, 13.13 and 13.17). A session stands where section 25.10 says |
| Types | Declared record types, type parameters, the built-in types `string`, `bytes`, `int`, `float`, `bool`, `duration`, `datetime`, `any`, `list`, `map`, `partial`, `secret`, `session` and `stream`, and the record types `Host`, `Inventory`, `HostFacts` and `OsRelease` of the prelude | Where the grammar has `Type`, except as the type of a session |
| Session types | The session types `local`, `sudo` and `ssh` of the prelude, and the interface `host` | As the type of a session: after the colon of a `session` declaration and of an entry of `sessions` (sections 25.1 and 25.2), and as the type argument of `session` |
| Functions | The standard functions | Before the parenthesis of a call, and as a stage of a pipeline |
| Operations | The operations of the contracts and of the prelude | As the head of an invocation |
| Templates | Declared templates | As the first argument of `render`, and after `template:` in a test |
| Handlers | Declared handlers | After `notify:` (section 27.1) |

Names in different name spaces do not collide. A value can be called `len`.

Within one name space:

- A name that is declared twice in one scope is the error `RCL2006`, at the second declaration.
- A name that is declared in an inner scope and is visible from an outer scope is the error `RCL2007`, at the inner declaration. In this part a `collect`, a list comprehension, a section of a template, a repeated step, a group, a case of a `match` step, a hook and a handler are such inner scopes. A template is a scope in which the values of the scenario are not visible (section 22.7), and so is a declared operation, which sees only the aliases and the operations of its file (section 13.17).
- Two scopes that do not contain each other, such as two cases of a `match`, can declare the same name.

The predeclared names and the built-in types belong to the scope of the scenario. `param args: string`, `type list:` and `values: local: 1` are `RCL2006`. A variable of `collect` with the name `result` is `RCL2007`. The generated types `Args`, `Params` and `Output` belong to the scope of the scenario as well (section 6.5).

A type parameter belongs to the scope of its type declaration. `type Page[string]:` is `RCL2007`, and so is `type Page[Server]:` if a type `Server` is declared. `type Page[T, T]:` is `RCL2006`.

A name that is not declared is the error `RCL2001`, at the name. A type that is not declared is `RCL2005`, and a function that is not declared is `RCL2003`.

### The names of the prelude

The prelude gives every file names without an import: record types, operations, and the names `sudo` and `ssh` of its session types. They belong to the standard library and not to the language, so they do not belong to the scope of the scenario. One rule holds for all of them: what a file declares comes first. An import of `std/prelude` reaches a type and an operation that the file hides, and a declared session reaches a hidden `sudo`. This section has the rule for types and the import. Section 13.10 has the rule for operations, and section 25.12 the one for the names of session types.

`Host` and `Inventory` ([inventory.md](inventory.md), section 1), and `HostFacts` and `OsRelease` ([operations.md](operations.md), section 8.1), are record types of the prelude. Every file can name them without an import, and a type that a file declares comes first.

```rcl
import "std/prelude" as p

type Host:
    rack: int

param inventory: Inventory
param racks: list[Host]
param spare: p.Host

values:
    gateway: p.Host {name: "gw01"}

message "$(len(inventory.hosts)) hosts, $(len(racks)) racks, $(spare.name) and $(gateway.name)"
```

`Host` is here the type of the file, with the field `rack`. `p.Host` is the type of the prelude, and so is the type of the elements of `inventory.hosts`.

- A file can declare a record type or a type parameter with the name of a type of the prelude: `type Host:` is no error. The name then means the declared type everywhere in that file, or the type parameter in its type declaration. The declared type hides the type of the prelude there.
- The name keeps its meaning in every other file and in the contracts. In the example, `Inventory` still has hosts of the type `Host` of the prelude, and a module that the file imports sees no type of the file.
- A type of an imported module has the alias of its import before it, `lib.Host` (section 13.13). Such a name always means the type of that module, in a file with a type `Host` of its own and in one without.
- The built-in types belong to the language, and the generated types `Args`, `Params` and `Output` to the scope of the scenario. The rule does not hold for them: no file declares such a name, and nothing hides it.

A type and an operation of the prelude also have a qualified name. An import of the path `std/prelude` gives the prelude an alias, and the name follows the alias and a dot:

- `p.Host` is the type of the prelude in every file, whether the file hides `Host` or not. It stands where a type stands: in a declaration, before the braces of a typed record literal and before the colon of a typed block (section 4.4), after `is`, and as a type argument.
- The file chooses the alias, as for every import (section 13.2). No name is reserved for it, so the qualified name takes no name that a scenario can use. Without `as` the alias is `prelude` (section 39.7).
- Through the alias a file names every record type of the contracts of the prelude. `Error`, the type of the field `error` of a result ([operations.md](operations.md), section 1.2), and `FileInfo`, the type of an entry of the file system (section 4.3 there), have no plain name: they are `p.Error` and `p.FileInfo`. Another name after the alias is the error `RCL2005`, at that name.
- After the alias a head names an operation of the prelude: `p.exec "make"`, `p.fs.read "/etc/hosts"`, `p.facts`. It is the operation that the plain name gives a file that hides nothing, with the same contract, defaults, policies and result, also for a short form such as `p.exec.read`. A session stands before the alias, `sudo.p.exec "make"`, and no session stands behind it. A name after the alias that starts no operation is the error `RCL2004`, at that name (section 12.9).
- The import gives types and operations and nothing else. The prelude has no scenario, no generated types and no templates: `p` alone as the head of an invocation is the error `RCL2103`, and `p.Args` is `RCL2005`, at `Args`.

A session type and an interface are no names of this name space. They stand only as the type of a session, where no record type stands, so a declared type with the name `ssh` or `host` neither hides the session type nor is hidden by it: `type ssh:` is no error, and `remote: ssh:` in the same file is still a session of the type `ssh`.

A later version of the prelude can add a type. That never makes a valid scenario invalid and never changes what it means: a file that declares the name keeps its own type, and a file that does not declare it could not name it before. The same holds for a new operation (section 13.10) and for a new session type (section 25.12). `runcil lint` reports a declaration that hides a name of the prelude (rule `hides-prelude-name`, section 40.7).

A tool names a type so that a reader knows which one is meant. The text of a message is no part of the language, but where a file hides a type of the prelude, a message about one of the two says which: `Host` of the file, or `Host` of the prelude. A document of `runcil doc` writes the hidden type as `std/prelude.Host` ([tool.md](tool.md), section "Public information").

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
| `VAR` | The first word of a name in an expression, and of the source of a `forward` (section 18.5) | The words of `VarWord` |
| `TID` | A type | The words of `VarWord` |
| `ArgKey` | The name of an argument in the block or on the line of an invocation, in a prefix property (section 39.12), and in `defaults` | The words of `PropertyWord` |

The grammar lists the words. The lists hold the words of the whole language, also those whose constructs belong to a later part, so that a scenario of this part keeps its meaning when the parts are added.

Outside these places the words are ordinary identifiers: `title` is a valid name of a value, and `stdout` a field of a result. A key and the name of a field are no such place, so `{when: 1}` and `step.for` are valid.

The markers `single`, `command` and `utf8` of a parameter (section 6.7) need no class and exclude nothing. The token after the word decides, as it does for `primary` in a `params` block (appendix A.19).

## 33.13. Tokens that the scanner makes

| Token | Definition |
|---|---|
| `NL` | The end of a logical line |
| `IN` | The start of a block: a line indented further than the line before |
| `OUT` | The end of a block: a line indented less, or the end of the file |
| `DASH` | A `-` that starts an element of a list block (section 11.1) |
| `BLOCK` | A block literal: its marker, the rest of the line of the marker, and the lines of its text (sections 10.5 and 10.7). It ends with its last line, and no `NL` follows it |
| `EOF` | The end of the file |
| `NonNewline` | A Unicode scalar value other than a carriage return and a line feed |
| `StringCharacter` | A `NonNewline` other than `"`, `\` and `$` |
| `RawCharacter` | A `NonNewline` other than `'` |

The position of a token is the position of its first character. The position of a `BLOCK` is its marker. `NL` stands at the end of its line: the position after the last character of the line that is neither a space nor part of a comment. `OUT` stands at the first character of the line that is indented less, or at `EOF`. `EOF` stands at column 1 of the line after the last one.

`RCL1101` stands at the first token that cannot continue the source. Two cases are `RCL1002` instead, because the indentation is wrong rather than a token: an `IN` that the grammar does not accept (section 3.2: at the first character of its line), and a missing `IN` where the grammar requires one (at the `NL` position after the last token of the opening logical line). The latter position does not require a colon: a value `match` requires `IN` after its subject. `collect` requires `IN` after its line. A typed block requires `IN` after the colon of its type. A name without that colon opens no block: a line that is indented further below `web: Server` is an `IN` that the grammar does not accept. A session is the same: the colon after its type requires `IN` (section 25.2), and the type without the colon opens no block. When the grammar rejects a separator before indentation, report `RCL1101` at the first token that cannot continue the source, such as the colon after a value `match` subject.

An error of the scanner, such as `RCL1003`, stands where the scanner cannot make the next token. If the tokens before that place already cannot continue the source, the error at that earlier token comes first. Otherwise the error of the scanner does: `a:` followed by a line that is indented with a tab is `RCL1002` at the tab, not a block without lines.

## 33.14. Lexical processing requirements

The scanner:

1. Recognizes `==`, `!=`, `<=`, `>=`, `??`, `|>` and `$$` before their prefixes.
2. Recognizes a duration before a number.
3. Rejects a number that is directly followed by a letter, a digit or `_` that is not part of it: `RCL1003`, at the start of the number. So are `5min`, `1h30` and `0o78`.
4. Rejects a decimal integer with a leading zero, such as `0644`: `RCL1003`, at the start of the number. It means 420 in some languages and 644 in others. The octal form is `0o644`.
5. Ignores line breaks and indentation inside parentheses and square brackets, and indentation inside braces. Where braces are the innermost open bracket, a line break ends a field (section 11.2): the scanner reads a comma there, at the position that an `NL` would have. It reads none when the last token of the line is the opening brace, a comma, or an operator that needs a right operand: `+`, `-`, `*`, `/`, `%`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `??`, `|>`, and the words `and`, `or`, `not`, `in`, `is`, `if`, `else` and `has` where no dot stands before the word. An empty line and a line with only a comment add no comma. Each closing delimiter must match the most recent opening delimiter. An unmatched or mismatched closing delimiter gives `RCL1008` at that delimiter. An opening delimiter left over at the end of the file gives `RCL1008` at the opening delimiter.
6. Requires at least one space between the head of an invocation and its primary argument.
7. Reads an insertion `$(…)` with the ordinary rules of expressions, including nested strings. An insertion is closed on its line, also in a block literal.
8. Emits a final `NL` if the file does not end with a line break, and the remaining `OUT` tokens before `EOF`.
9. Reads a sign as the operator of a unary minus. A number never has a sign: `-1` is two tokens.
10. Makes a `BLOCK` of a marker `|`, `f|`, `>` or `f>`, with an optional `+` or `-`, that follows a colon, an `=` or a `DASH`, stands outside parentheses, square brackets and braces, and ends its line, before an optional comment (section 10.5). The token takes the lines of the text by the rules of section 10.7, and reads the insertions of a marker with `f` by rule 7. A `|` in another place is a token that the grammar does not accept: `RCL1101`.
11. Joins a line that starts with `|>` to the line before it, if it is indented further than the property or the statement that it continues (section 9.1). A `BLOCK` is never continued. Empty lines and comment lines between the stages of a pipeline make no `NL`. A line that starts with `|>` in another place is the error `RCL1101`, at the `|>`.
12. Makes a `DASH` of a `-` that stands first on a line of a list block and that a space or the end of the line follows (section 11.1). A block of fields that starts on the line of a `DASH` is read as if it started on the next line, indented further than the `DASH` (section 11.3).
13. Rejects a character that starts no token: `RCL1007`, at the character. A tab outside the indentation, a string and a comment is such a character. So is `$` outside a string, a block literal and a comment. `@` starts a token only when a letter, `_` or `[` follows it directly: the name of an annotation (chapter 40) or the bracket of a prefix property (section 39.12). Another `@`, such as `@` before a space, starts no token.
14. Requires at least one source space before every inline property and every inline `forward` of an invocation whose preceding separator is not a comma, including the first one. This is checked after a unique grammar reading because token kinds alone admit glued properties. Report `RCL1101` at the property key, or at the word `forward`. A line break in a continued expression also separates the tokens.
15. Requires the parts of a `Symbol` in the arguments of an annotation to touch: no space and no line break stands before or after a hyphen (section 40.1). This is checked after a unique grammar reading, as rule 14 is. Report `RCL1101` at the first token after such a space: `foo - bar` at the hyphen, `foo- bar` at `bar`.

The scanner emits `IN` for a deeper indentation between logical lines and the matching `OUT` on dedent. The grammar decides whether the `IN` is legal at that point. Rule 12 creates the field-block reading of a list element without requiring the first field to start on a later physical line. Rules 5, 10 and 11 keep bracket continuations, block-literal text and continued pipelines out of this indentation comparison.

A comment on its own line belongs to the innermost block that it is indented for.

## 33.15. Constraints beyond the grammar

The syntax stage checks these constraints after the grammar.

| Construct | Constraint | Code and position |
|---|---|---|
| Invocation | `when`, `title`, `each`, `concurrency`, `maxFailures`, `sharedLimit`, `policy`, `notify`, `deferHandlers`, `on failure`, `always`, `output`, `outputs` and `args` at most once each, before the owner, in the header, on the line and in the block together, in the order of section 39.12 | `RCL1201`, at the second |
| Invocation, group, case | `output` and `outputs` exclude each other, also as prefix properties and dotted keys | `RCL1203`, at the second |
| Invocation | `concurrency` and `maxFailures` only with `each` | `RCL1202`, at the value of the limit |
| Group | Exactly one title, in the head, before the group or in its block (section 15.1) | `RCL1202`, at the word `group`, if the title is missing; `RCL1201`, at the second title, where the title in the head is the first |
| Group | Exactly one `steps`; at most one `each`, `when`, `concurrency`, `maxFailures`, `sharedLimit`, `policy`, `on`, `deferHandlers`, `on failure`, `always`, `output` and `outputs`, before the group and in its block together | `RCL1202`, at the title in the head, or at the word `group` without one, if `steps` is missing; `RCL1201`, at the second, for a part that occurs twice |
| `defaults` | The value of the entry `policy` and of the entry `args` is a block of fields or braces without a type, as in an invocation; a dotted key, such as `policy.timeout`, gives one field of it (section 39.5) | `RCL1202`, at the value |
| Annotation, prefix property | The next prefix or the owner starts on the line after the last line of the prefix (section 3.6) | `RCL1202`, at the `@` of the prefix |
| `StaticString`: the path of an import, of `@embed` or of a template file; the name of a test; a pattern of a `match`; a string of a condition of `@build` and `@unit.build` (section 40.4); the reason of `@nolint` (section 40.6) | A string literal has no insertion of a value | `RCL1204`, at the opening quote |
| Annotation | It stands in a place, and before an owner, that its definition names, and has the arguments, the selector and the payload of its definition (section 40.2) | `RCL1206`: at the first word of its name for an unknown name, for a wrong place or owner, and if something is missing; at the first token of an argument, a selector or a payload that the definition does not have |
| Annotation `@nolint` | No two entries of one owner have the same rule and the same selector (section 40.6) | `RCL1201`, at the second symbol |
| Annotation `@tags`, `@unit.tags` | At most one `@tags` before an owner and one `@unit.tags` in a file, and no symbol twice in one list (section 40.8) | `RCL1201`, at the `@` of the second annotation, and at the second symbol |
| Reason of `@nolint` | The string is not blank (section 40.6) | `RCL1202`, at the string |
| Declared name | Not a word of `VarWord`, nor a reserved word of section 3.3 | `RCL1205`, at the name |
| Declared operation | At least one step or an output (section 13.17) | `RCL1202`, at the name of the operation |
| Parameters of a file and of a declared operation | At most one primary parameter in each | `RCL1201`, at the word `primary` of the second |
| Field of a record type | `?` and a default exclude each other | `RCL1203`, at the name of the field |
| Call | Positional arguments come before named arguments | `RCL1203`, at the first positional argument after a named one |
| Typed block, braces after a type, invocation | At most one `forward`, in the block, between the braces or on the line (section 18.5) | `RCL1201`, at the second |
| `collect` | Exactly one `each` and one `item`; at most one `when` and one `key` | `RCL1202`, at the word `collect`, for a part that is missing; `RCL1201`, at the second, for a part that occurs twice |
| Template | Exactly one body: `text`, `data` or `source` | `RCL1202`, at the name of the template, if it has none; `RCL1203`, at the name of the template, if it has more |
| Section | Exactly one `text`; at most one `each`, `when` and `separator` | `RCL1202`, at the name of the section, if `text` is missing; `RCL1201`, at the second, for a part that occurs twice |
| Test | Exactly one `template` and one `expect`; at most one `input` | `RCL1202`, at the name of the test, for a part that is missing; `RCL1201`, at the second, for a part that occurs twice |
| Dotted keys of one block, and of the prefix properties and the properties of one owner (section 39.12) | Keys with the same first part stand next to each other, and the first part is not also a key of the block that is written as an identifier | `RCL1201`: at the first part of a dotted key that another entry separates from the earlier ones; at the second of a key and a dotted key with the same first part |
| `import` without `as` | The last part of the path, without `.rcl`, is an identifier and a name that a declaration can have | `RCL1202`, at the path |

A word that the grammar reads as a structural property never falls back to the name of an argument.

A key of a block of fields and a key between braces can be a string literal with insertions. The check decides if the block or the braces accept such a key, because only the expected type says whether they are a map (section 11.2). An interpolated key of a record is therefore `RCL1204` of the check. Parenthesized expression keys are syntax errors in every block and between braces.

---

# 39. Short forms

## 39.1. Rules for a short form

1. A short form has one canonical form, and this chapter gives it. The checker turns the short form into the canonical form before anything else looks at it. The plan, a dry run, the events and the record of a run hold the canonical form only.
2. [format.md](format.md) says for every short form which of the two forms the formatter prints, and when. The answer depends on the text alone, never on a setting.
3. The linter can advise the short form where the formatter cannot choose it, because the choice needs types.
4. A short form adds no meaning. If the canonical form is an error, the short form is the same error, at the position of the short form.
5. A short form must pay for itself on the real tasks. A form that saves two characters, or that serves a rare case, is not part of the language.

The short forms of this part are S1 to S13. S4 and S5 come after section 39.13, because their numbers came later.

## 39.2. S1: The title of a group in its head

```rcl
param app: string

# Canonical
group as job:
    title: "Deploying $app"
    steps:
        exec "make install"

# Short
group "Deploying $app" as job:
    steps:
        exec "make install"
```

- The expression after `group` and before `as` or the colon is the title of the group. It is any expression: a string literal, also in single quotes, a name such as `group heading:`, or a call. `as` never starts it, so `group as job:` has no title in its head (appendix A.6).
- A group has exactly one title (section 15.1): in its head, as `@[title]` before it, or as `title` in its block. With the title in its head, another title is the error `RCL1201`, at the word `title` of the other.
- An invocation has no title in its head. Its head holds the primary argument.

Canonical form: the property `title` with the expression as its value, as the first property of the group, also before the properties that stood before the group (section 39.12).

Formatter: [format.md](format.md), section 9.1.

## 39.3. S2: Properties on the line of the head

```rcl
# Canonical
exec "systemctl daemon-reload":
    when: changed
    workdir: "/"

# Short
exec "systemctl daemon-reload", when: changed, workdir: "/"
```

- After a head, zero or more properties can follow on the same line. A comma before each property is optional; when it is absent, at least one space must separate the property from the preceding token (section 33.14, rule 14). A property still requires its own colon. The line ends the invocation: a line indented further after it is the error `RCL1002`. A colon between the head and the first inline property is not accepted.
- A property on the line is an argument, `when`, `title`, `each`, `concurrency`, `maxFailures`, `sharedLimit`, `notify`, `deferHandlers`, `sensitive`, `output` without a type, `policy`, `args`, `using` or `outputs` with braces, or a dotted key (section 39.4). The value of another property is an expression: `exec "nproc" as cpus, output: result.text`.
- `forward` stands on the line among the properties, with the words of its line in a block and without a colon (section 18.5): `deploy "web01", forward params except [timeout], host: server`. A comma before it is optional, as before a property. A guard of the header stands before it, `deploy when ready, forward params`, or the guard is the property, `deploy forward params, when: ready`. `deploy forward params when ready` is the error `RCL1101`, at `ready`.
- `output` with a type, `output: string = result.text`, is written in a block. On the line it is the error `RCL1101`, at the `=`.
- A block of fields cannot stand on the line, and neither can a block literal. An argument that is a map or a record is written with braces there, `env: {MODE: "test"}`, or with a dotted key, `env.MODE: "test"`. So are `policy`, `args`, `using` and `outputs`: `policy: {attempts: 3, delay: 5s}` or `policy.allowFail: true`. `policy: attempts: 3` on the line of the head is the error `RCL1101`, at `attempts`. A hook has no form for the line, so an invocation with a hook is written as a block or has the hook before it (section 39.12).
- A block of fields takes the same form on the line of its name: `values: a: 1, b: 2`, `env: "A": "1", "B": "2"` in the block of an invocation (section 11.2), and `policy: attempts: 3, delay: 5s`. A block of fields on a line cannot hold another one, also not through a dotted key: `RCL1101`.
- A typed record on one line has braces: `web: Server {host: "a", port: 80}` (section 4.4). The fields of a typed block do not stand on the line of its type: `web: Server: 80` is a block of fields on the line of the key `web`, with the field `Server`.

In `values: greeting: "Hello"` and `env: "A": "1", "B": "2"`, the colon before each value separates a key from that value. These compact logical lines do not open an indented continuation. The optional-comma rule does not apply to them. Section 3.2 uses the grammar's `NL IN` to decide whether a later line can be deeper.

Canonical form: one property on each line, and `forward` on a line of its own, in the order of the source.

Formatter: [format.md](format.md), sections 9.2 and 9.3.

## 39.4. S3: Dotted keys

```rcl
# Canonical
package "nginx":
    policy:
        allowFail: true

# Short
package "nginx", policy.allowFail: true
```

- A key `a.b` in a block of fields, or among the properties of an invocation, is the key `a` with a block of fields that holds the key `b`. A dotted key can have more parts: `a.b.c` is `a` with a block that holds `b.c`. Every part is an identifier.
- Several dotted keys with the same first part form one block, with their entries in the order of the source. The block stands where the first of them stands.
- Dotted keys with the same first part stand next to each other. One that another entry separates from the earlier ones is the error `RCL1201`, at its first part. Arguments are evaluated in the order of the source, and the first error counts, so one block cannot keep the order of `env.A`, `workdir`, `env.B`.
- A block that has the identifier `a` both as a key and as the first part of a dotted key is the error `RCL1201`, at the second of the two. The syntax does not compare a quoted key with a name: in a record or map, `"a"` and `a.b` bind the first key `a` twice, which is `RCL2204` of the check (section 11.2).
- The block that dotted keys form follows the rules of its place. A key that occurs twice in it is the error `RCL2204` of section 11.2, at the part that repeats it: `env.A` after `env.A` is the error at the second `A`.
- A key in quotes is never split: `"a.b": 1` is the key `a.b`.
- A dotted key is nesting and nothing else, also in a map: `a.b: v` is `a` with a block that holds `b: v`. In a map, both segments are literal keys (section 11.2). In the same way `env.PATH: "/bin"` uses the literal key `PATH` without reading a program variable. A dotted key is never a member access. Write `"$(server.name)": v` to compute a key from a field read.
- A quoted key containing a dot has no dotted form: `"web.http": 80` is one key. The short form for a read (section 11.4) does not change how a key is built.
- Among the properties of an invocation, the first part is an argument, or a structural property that holds fields: `policy`, `outputs`, `args` or `using`. After another structural property, such as `when`, the dot is the error `RCL1101`.
- A dotted key and braces with the same first part do not add up: `policy: {attempts: 3}, policy.delay: 5s` is the error `RCL1201`, at the second `policy`, as it is with a block.
- A prefix property can be a dotted key too: `@[policy.timeout]: 30s`. The prefix properties of an owner come before the properties of its line or block, and the rules above hold for all of them together (S13).
- A dotted key does not stand in a `values` block, whose keys are the names that it declares, nor in a block of fields on a line (section 39.3). In `values` the dot is the error `RCL1101`. In the block of an invocation, `config: server.port: 22` is the error `RCL1101` at the value: after the colon of a key, a name with dots and a colon start a typed block, which has no value on its line (section 4.4).

Canonical form: the nested blocks, in the order of the source.

Formatter: [format.md](format.md), section 9.4.

## 39.5. S6: Defaults

In the canonical form, each step gives its working directory and environment:

```rcl file
exec "make":
    workdir: "/opt/app"
    env: "LANG": "C"

exec "make install":
    workdir: "/opt/app"
    env: "LANG": "C"
```

The short form declares the shared defaults before the first step:

```rcl file
defaults for exec:
    workdir: "/opt/app"
    env: "LANG": "C"

exec "make"
exec "make install"
```

- `defaults for a, b:` stands among the declarations at the top of a scenario, or in a group (section 15.1). It names operations of the prelude or of a package. A name after `for` starts with an alias or with the first name of an operation of the prelude, and an alias that the file declares comes first (section 13.10): `defaults for p.exec` names an operation that an alias `exec` of the file hides. No session stands after `for`, so a session of the file hides nothing there. Its entries are arguments that every named operation has, and policies.
- `defaults:` without `for` holds policies only. It applies to every operation.
- The entries take the forms of the properties of an invocation: one on each line, or all on the line of `defaults`, with dotted keys for a block: `defaults: policy.timeout: 30m`.
- The entry `args` of `defaults for` holds arguments by name, in the forms that `args` has among the properties of an invocation: a block of fields, braces, or a dotted key (section 12.9). `policy` has the same forms: `defaults: policy: {attempts: 3, delay: 5s}`. `args` is the only spelling of a default for an argument whose name is a structural property: `defaults for report: args.title: "Weekly"`. Each argument in `args` is an entry of its own, with the rules of an argument by its name.
- An invocation of a named operation in the scope, at any depth, gets every entry that it does not give itself. An argument is the same entry by its name and through `args`, in the invocation and in `defaults`: an invocation that gives `workdir` or `args.workdir` takes no default for `workdir`. An inner `defaults` wins over an outer one, entry by entry. In one scope, `defaults for` wins over `defaults` without `for`.
- An argument is one entry, also when its value is a block of fields: an invocation that gives `env` gets no part of `env` from `defaults`. Every policy is an entry of its own: an invocation that gives `policy.attempts` still gets `policy.timeout` from `defaults`.
- `defaults` does not reach into an invoked module, and it does not apply to the invocation of a module that a file imports. An operation of a package counts as an operation, also when a module implements it.
- A default is an expression, or a block of fields. It is checked where it stands and can read the names that are visible there. It is evaluated for each execution that takes it, in the order of the entries, as if it were written in the invocation.

| Situation | Code | Position |
|---|---|---|
| `policy` or `args` with a value that is neither a block of fields nor braces without a type, such as `policy: strict` or `policy: Policy {attempts: 3}` (section 33.15) | `RCL1202` | The value |
| A name after `for` is no operation | `RCL2004` | The part that section 12.9 gives for a head with this name; for a name that is the alias of a module, the alias |
| An entry that an operation of the list does not have, or an entry of `defaults` without `for` that is no policy, such as `args` | `RCL2202` | The name of the entry; in `args` of `defaults for`, the name of the argument |
| An entry of the wrong type for an operation of the list | The error of the argument (section 12.9) | The value |
| One scope gives one entry to one operation twice: in one block, or in two blocks of the same kind, also once by its name and once through `args` | `RCL2204` | The second entry; through `args`, the name of the argument |

Canonical form: the entries, written in each invocation, after its own properties. An entry of `args` stands in `args` of the invocation, after its own arguments there.

Formatter: prints what is written ([format.md](format.md), section 9.6).

## 39.6. S7: One item where a list is expected

```rcl
# Canonical
package ["nginx"]

# Short
package "nginx"
```

- A contract can mark an argument of the type `list[T]` with `single: true` ([contracts/README.md](contracts/README.md)), and a module marks a parameter with the word `single` (section 6.7). Such an argument also accepts an expression of the type `T`. It means the list with that one element.
- A list that is written in place, in brackets or as a block, is the list, and its elements are checked against `T` (section 4.11). A value that is assignable to the type of the argument is taken as it is too: a list, or `null` for a parameter of the type `list[T]?`. Any other value is checked against `T`: a value that does not fit is the error `RCL2301`, and a value that can be missing or null follows the rules of every argument, at the value (sections 4.10 and 5.7).
- The rule holds for the marked argument only. It is no conversion of the language: a `string` is not assignable to a `list[string]` anywhere else (`RCL2301`).
- Marked in the prelude: `names` of `package`, `groups` of `user`, by the marker of their parameters.

Canonical form: a list literal with the value as its element.

Formatter: prints what is written ([format.md](format.md), section 9.6). The linter advises the short form for a list literal with one element.

## 39.7. S8: The alias of an import

```rcl
# Canonical
import "./lib/retention.rcl" as retention
import "std/apt" as apt

# Short
import "./lib/retention.rcl"
import "std/apt"
```

- Without `as`, the alias is the last part of the path, without `.rcl`. For a file of tasks of Ansible (section 13.2) it is the last part without `.yml` or `.yaml`.
- If that is not an identifier, or is a name that a declaration cannot have (section 33.15), the alias must be written: `RCL1202`, at the path.

Canonical form: the import with `as` and the alias.

Formatter: [format.md](format.md), section 9.7.

## 39.8. S9: The fields of an output, read through the result

```rcl
type Release:
    version: string

exec "app-release --json" as site:
    output: json.decode[Release](result.stdout)

# Canonical
message site.output.version

# Short
message site.version
```

- If `x` is a result and `name` is not a field of the result, `x.name` means `x.output.name`. The presence and the type are those of the canonical form.
- The fields of a result win. They are the common fields, which are a closed set (operations.md, section 1), and the result fields of the contract.
- If the output has a field with the name of a result field, the short form reads the result field, and the linter says so.
- A result without an output, and an output without a field `name`, make `x.name` the error `RCL2002`, at `name`.

Canonical form: the read through `output`.

Formatter: prints what is written ([format.md](format.md), section 9.6). The linter advises the short form.

## 39.9. S10: A case on one line

```rcl
param family: string

# Canonical
match family:
    "debian":
        message "Debian"
    "redhat":
        message "Red Hat"

# Short
match family:
    "debian": message "Debian"
    "redhat": message "Red Hat"
```

- A case of a `match` step whose body is one invocation can stand on the line of its patterns. The invocation can have properties and a `forward` on its line (section 39.3), and nothing below it: a line indented further after it is the error `RCL1002`.
- The case holds an invocation only. A `values` block, a `match` step or a group on the line of the patterns is the error `RCL1101`, at its first token. `else` keeps its block.
- An annotation or a prefix property on the line of the patterns is the error `RCL1101`, at its `@`. A case whose invocation has one is written as a block (S13).

Canonical form: the case with the invocation as the only step of its block.

Formatter: [format.md](format.md), section 9.8.

## 39.10. S11. Decode a document as `any`

If a call to the standard function `json.decode` or `yaml.decode` has no type argument, the checker supplies `[any]`. This applies also to a stage of a pipeline, with or without parentheses. The checker uses the original positions of the function and its arguments for every diagnostic.

| Source | Canonical call |
| --- | --- |
| `json.decode(raw)` | `json.decode[any](raw)` |
| `yaml.decode(text: config, at: "/version")` | `yaml.decode[any](text: config, at: "/version")` |
| `raw \|> json.decode` | `json.decode[any](raw)` |
| `config \|> yaml.decode(at: "/version")` | `yaml.decode[any](config, at: "/version")` |

An explicit type argument stays as written. The expected type never changes the expansion. For example, `output: string = json.decode(raw)` gives `RCL2301` at `json.decode`. To require a string, write `json.decode[string](raw)`.

Formatter: [format.md](format.md), section 9.9.

## 39.11. S12. A read-only process

```rcl
exec.read "git rev-parse HEAD" as rev
```

This invocation has the same meaning as:

```rcl
exec "git rev-parse HEAD" as rev:
    readOnly: true
```

- In an invocation of the built-in `exec`, the suffix `.read` supplies the explicit argument `readOnly: true`. The usual rules for a target prefix still apply. The suffix has no special meaning on another operation. An ordinary qualified operation keeps its meaning.
- The command line or list of arguments, the result binding, other properties and modifiers follow the rules of `exec`. The shorthand introduces no operation name for `defaults for`. A default for `exec` applies as usual (section 39.5). The supplied argument replaces any default for `readOnly`, including `false`.
- A written `readOnly` on the same invocation binds the argument twice, even if its value is `true`. That includes a prefix property `@[readOnly]` (S13). The error is `RCL2204` at that property (section 12.9).
- The author asserts that the program only reads. The assertion cannot prevent changes. [operations.md](operations.md), section 3, gives the result and the rules for failure, a dry run and another try.

Formatter: [format.md](format.md), section 9.10.

## 39.12. S13: Properties before the owner

```rcl
param enabled: bool

# Canonical
exec "make install" as installation:
    policy:
        timeout: 30s
        attempts: 3
    env:
        "LANG": "C"
    when: enabled

# Short
@[policy.timeout]: 30s
@[policy.attempts]: 3
@[env.LANG]: "C"
exec "make install" as installation when enabled
```

- A prefix property is `@[`, a key, `]`, a colon and a value, on a line of its own before its owner (section 3.6). The key is a key of the block of the owner: a structural property, an argument, a dotted key (S3), or `on failure`. Every part of the key is an identifier. The value has the form that the same key takes in the block: an expression, a block of fields on the line or below it, the braces of a property that holds fields (section 11.2), a block literal, the names of `each`, the handlers of `notify`, a typed `output`, or the steps of a hook.
- The key is static. `@[$key]` is the error `RCL1007`, at the `$` (section 33.14). A key in quotes, a part in quotes such as `@[env."PATH"]`, and a dot after a structural property that holds no fields such as `@[when.ready]` are the error `RCL1101`, at the token that does not fit. The name after `as` is bound in the header. `@[as]` is the argument `as`, as `as:` is in the block and on the line. An owner without that argument is the error `RCL2202` of the check, at `as` (section 12.9). A module cannot declare it (section 33.15, `RCL1205`).
- An invocation takes prefix properties: of an operation, of a qualified operation, of a user operation and of a module. A group takes the properties of a group that are not sections: `title`, `when`, `each`, `concurrency`, `maxFailures`, `sharedLimit`, `policy` with its dotted keys, `deferHandlers`, `output`, `outputs`, `on failure` and `always`. `steps`, `values`, `defaults` and handlers stay in its block. A `match` step, an import, a parameter and a binding of `values` take no prefix property. A prefix property before them does not match the grammar (section 3.6).
- A case on one line (S10) has no room for a prefix. To give its invocation a prefix property, write the case as a block.

The properties of an owner form one sequence: its prefix properties in the order of the source, then the properties on its line or in its block in the order of the source. The header guard counts as a `when` between the two parts. The `readOnly` that `exec.read` supplies (S12) is not in the sequence. The rules about repeated properties hold for the whole sequence:

- A structural property occurs at most once (`RCL1201`, section 12.5). With `@[when]` and a header guard, the error stands at the `when` of the header.
- `output` and `outputs` exclude each other (`RCL1203`, section 16.6).
- Dotted keys with the same first part stand next to each other (S3). The header guard does not separate them: `@[policy.timeout]: 30s` before `exec "make" when ready, policy.attempts: 3` is valid. `@[policy.timeout]`, then a property `workdir`, then `policy.attempts` is `RCL1201`, at the second `policy`. `@[policy]` with a block and `@[policy.delay]` are `RCL1201`, at the second `policy`.
- The primary argument comes before every property. `@[cmd]` on an invocation with a primary argument binds `cmd` twice: `RCL2204`, at `cmd` (section 12.9). A key that a block repeats, such as `@[policy.timeout]` twice, is `RCL2204` at the second `timeout`. A written `readOnly` on `exec.read`, also `@[readOnly]`, is `RCL2204` at that property (S12).

A prefix property is a property of its owner, with the contract, the scope, the defaults, the checks and the evaluation of that property. It is evaluated where the canonical form puts it: the guard first (section 14.1), then the title, the policies and the arguments, each in the order of the sequence. The names of `each` are visible in it (section 14.2), and `result` only where the property can read it (section 16.7). `@[env.A]: a` before `exec "x", workdir: w` evaluates `a` before `w`.

Canonical form: the owner with a block. The prefix properties become its first properties, in their order. The `readOnly` of `exec.read` and the header guard follow them, and then the properties of the line or of the block. Dotted keys with the same first part form one block where the first of them stands (S3). The primary argument and the name after `as` stay in the header. Each value keeps its syntax tree and its position, and the move inserts and evaluates nothing.

Formatter: [format.md](format.md), section 9.12.

## 39.13. The canonical text

[format.md](format.md) defines the canonical text that the formatter prints, with the rules of the short forms.

## 39.14. S4: The target without a prefix

```rcl
# Canonical
target.exec "nginx -t"

# Short
exec "nginx -t"
```

An operation of `host`, or a command whose receiver is `host`, that is written without a session works on the target (section 25.10). The two forms are one operation. The plan names the machine of the target, not the word.

## 39.15. S5: `local` and `sudo` without a declaration

```rcl
# Canonical
sessions:
    admin: sudo via: target

admin.exec "systemctl restart app"

# Short
sudo.exec "systemctl restart app"
```

The name of a session type of the prelude whose settings all have defaults stands for a session of that type with those defaults (section 25.12). The canonical form is a session that the sequence of steps owns: it has a name that no other name of the scope has, it is opened at its first use, and it is closed when the sequence ends, before the sessions that the scope declares unless a setting of one of them names it (section 25.12).

---

# 40. Annotations

An annotation is `@` and a name, with arguments that are fixed in the source. It holds no expression of the scenario and reads no name of it. A run never evaluates it, and it has no contract and no default: `defaults` and `forward` do not give it.

The language defines every annotation, and a scenario declares none. These terms hold in the whole specification:

| Term | Meaning | Example |
|---|---|---|
| Annotation | `@` and a name, in any place | All below but the last |
| Owner annotation | An annotation on a line before a construct. It says something about this construct | `@tags(db)`, `@build(os): "linux"` |
| Owner | The construct that an owner annotation or a prefix property stands before | A step, an import, a parameter |
| File annotation | An annotation on a line at the start of a file. It says something about the whole file, and has no owner | `@unit.tags(db)` |
| Value annotation | An annotation in the place of a value. It gives the value, and has no owner | `@embed("./motd.txt")` |
| Place | Where an annotation stands: before an owner, at the start of a file, or in the place of a value | |
| Arguments, selector, payload | What stands in the parentheses, in the square brackets after them, and after the colon | `rule`, `output` and `"why"` in `@nolint(rule)[output]: "why"` |
| Definition | What the language says about one annotation: its place, its owners, its arguments, its selector, its payload, and what it does (section 40.2) | |
| Prefix property | A property of an owner on a line before it. It is not an annotation (section 39.12) | `@[title]: "Install"` |

An annotation acts at one of these times:

| Annotations | Acts | Reaches |
|---|---|---|
| `@build`, `@unit.build`, `@nolint` | Before the check, and in the linter | Nothing after the check: neither the plan nor the program, neither the events nor a result nor the help of a program |
| `@embed`, `@embed.bytes` | During the check | The plan and the program, as the value |
| `@tags`, `@unit.tags` | When a run starts | The plan and the program: the tags decide which steps a run performs (section 40.8). No result holds a tag |

An annotation is not a prefix property, the other construct that starts with `@` (section 3.6). `@name(...)` is fixed in the source and has no counterpart in the block of its owner. `@[key]: value` is a property: the run evaluates its value, and the same key stands in the block (section 39.12).

```rcl
@unit.build(os): ["linux", "darwin"]

@build(os): "linux"
import "./linux/install.rcl" as install

@build(os): "darwin"
import "./darwin/install.rcl" as install

param package: string

@nolint(
    exec-prefer-native,
    hardcoded-path,
): "Upstream compatibility requirement"
exec "make install"

@tags(install)
install package
```

## 40.1. Form

- An annotation is `@`, its name, and a list of arguments in parentheses. The name is an identifier, or identifiers joined by dots. It touches the `@` (section 33.14, rule 13).
- The arguments are static, separated by commas, with an optional comma after the last. An argument is a symbol or a string literal without insertions, never an expression. A symbol is an identifier, or identifiers joined by single hyphens with no space: `os`, `exec-prefer-native` (section 33.14, rule 15).
- An owner annotation and a file annotation stand on a line of their own. Without arguments they have no parentheses. After them can stand a selector, the path of a property in square brackets, such as `[env.PATH]` (section 40.6), and then a colon and a payload. A payload is a string literal, a list of string literals, or the condition of a build target (section 40.4).
- A value annotation always has its parentheses, and neither a selector nor a payload. What follows belongs to the construct around it.
- The grammar gives this form, and the definition of an annotation the rest (section 40.2). A name that the language does not define, a place, an owner, an argument, a selector and a payload that the definition does not name, and one that is missing are the error `RCL1206` (section 33.15). `@requires`, `@cfg`, `@when`, `@desc` and `@unit.nolint` are not annotations of the language.
- The name of a file annotation starts with `unit.`. It stands at the start of the file, before the first import and the first declaration. After them it is the error `RCL1101`, at `unit`.
- Several annotations can stand before one owner. Their order has no effect, and the formatter keeps it. The examples put `@build` first, then `@tags`, then `@nolint`.

## 40.2. The definitions

| Annotation | Arguments | Payload | Place and owners |
|---|---|---|---|
| `@build` | None, or one identifier | An expression: the condition | An import; a declaration: a parameter, a `params` block, a secret, a record type, a template, a test, `defaults`, a handler and an operation; a parameter of a `params` block; a binding of a `values` block; an invocation; a group; a `match` step |
| `@unit.build` | As for `@build` | As for `@build` | The whole file |
| `@nolint` | One or more symbols: the names of lint rules; then an optional selector | A string literal: the reason | An import; a parameter, also of a `params` block; a secret; a record type; a template; a declared operation; a required session and an entry of a `sessions` block; a binding of a `values` block; an invocation; a group; the `output` and the `outputs` of a file and of a case of a `match` step; an element of a list block |
| `@tags` | One or more symbols: the tags | None | An invocation; a group; a `match` step |
| `@unit.tags` | As for `@tags` | None | The whole file |
| `@embed` | One string literal: the path of a file | None | The place of a value. It gives a `string` (chapter 23) |
| `@embed.bytes` | As for `@embed` | None | The place of a value. It gives `bytes` (chapter 23) |

- `@build` keeps its owner only in a program for a build target that its condition selects, and `@unit.build` does the same for the whole file (sections 40.3 to 40.5).
- `@nolint` keeps the named lint rules from reporting advice about its owner, and the string says why (section 40.6).
- `@tags` gives its owner tags, and `@unit.tags` gives them to every step of the file. The options `--tags` and `--skip-tags` of a program select the steps of a run by them (section 40.8).
- An annotation in another place or before another owner is the error `RCL1206`, at the first word of its name. For example, `@nolint` before a `match` step and before a `sessions` block, whose entries take it, is the error at `nolint`. So is `@build` before an `output`, `@tags` before an import, `content: @tags(a)` in the place of a value, and `@embed("./x")` on a line of its own.
- A missing part is `RCL1206` at the same place: `@nolint(unused)` without a reason, `@build(os)` without a value, `@embed()` without a path. A part too much is the error at its first token: `@tags(patch): "x"` at `"x"`, `@build("os"): "linux"` at `"os"`, `@build(os, arch): "linux"` at `arch`, and `@embed("./a", "./b")` at `"./b"`.
- The `output` and the `outputs` of an invocation and of a group are properties of their owner, and an annotation before the owner names them with a selector: `@nolint(rule)[output]`. An annotation on a line of its own inside the block of an invocation or of a group does not match the grammar.
- An annotation before an element of a list block stands on a line of its own, in the column of the dash. It does not stand after the dash, and an element follows it. A list in square brackets has no place for an annotation.

## 40.3. The build target

A program is built for one build target: an operating system and an architecture. `@build` and `@unit.build` select the source of the program by its build target.

| Field | Values |
|---|---|
| `os` | `"linux"`, `"darwin"` |
| `arch` | `"amd64"`, `"arm64"` |

- The build target is the system that the program runs on, not the target of a step (section 25.10). A program that is built on macOS for Linux selects the source for Linux. A session, a remote host, an environment variable, an argument and a parameter do not change the build target. A condition that depends on the run is a guard (section 14.1).
- The build target is not the system of a session either. A session has a profile of its own (section 25.13), which decides what its steps can use and selects no source. `@build(os): "linux"` before a step on an `ssh` session removes that step from a program for macOS, whatever system the machine of the session has.
- The tool decides the build target before it reads the source ([tool.md](tool.md), section "The build target"). Every stage of one program uses the same build target: the check, advice, documentation, tests, the plan and the program.

## 40.4. Conditions

```rcl
@build(os): ["linux", "darwin"]
@build(arch): "arm64"
@[title]: "Check architecture"
exec.read "uname -m"
```

The step above has the same conditions as this one:

```rcl
@build: (build.os == "linux" or build.os == "darwin") and build.arch == "arm64"
exec ["uname", "-m"]:
    title: "Check architecture"
    readOnly: true
```

A condition has one of two forms ([grammar.ebnf](grammar.ebnf), `AnnotationPayload`). The argument of `@build` is its selector:

- With a selector, the payload is a string literal or a nonempty list of string literals. `@build(os): "linux"` means `@build: build.os == "linux"`. A list is a choice: `@build(os): ["linux", "darwin"]` means `@build: build.os in ["linux", "darwin"]`.
- Without a selector, the payload is an expression of a small static form. It holds `build.os` and `build.arch`, string literals, `true` and `false`, the operators `==`, `!=`, `in`, `not in`, `not`, `and` and `or`, and parentheses. The right operand of `in` and `not in` is a list of string literals. The operators have their meaning and their precedence of chapter 8.
- Another construct does not match the grammar: `RCL1101`, at its first token. So a name of the scenario, a call, an index, another operator and an empty list are errors: `@build: package == "demo"` is `RCL1101` at `package`, `@build(os): []` is `RCL1101` at `]`. A selector in quotes and two selectors are the error `RCL1206`, at `"os"` in `@build("os"): "linux"` and at `arch` in `@build(os, arch): ["linux", "arm64"]`. So is an expression after a selector, and a list without one, at the first token of the payload. A comma can follow the selector, as it can follow the last argument of every annotation (section 40.1): `@build(os,): "linux"` is valid, and so is a selector on a line of its own with a comma after it.
- A string literal of a condition has no insertion: `@build(os): "$targetOS"` is the error `RCL1204`, at the opening quote (section 33.15). In a raw string literal `$` is a character.

The check takes a condition as an expression of chapter 8 in a static context of its own. Its only name is `build`, a record with the fields `os` and `arch` of the type `string`. In a condition `build` is always the target: `exec "make" as build` is a valid step, and its result is not visible in a condition.

- The selector is `os` or `arch`. Another identifier is the error `RCL2002`, at the selector. After `build.` the same holds: `build.cpu` is `RCL2002` at `cpu`.
- A condition without a selector has the type `bool`. Another type is the error `RCL2301`, at the payload: `@build: "linux"` is such an error.
- A string literal that a condition compares with `build.os` or `build.arch`, by `==` or `!=` or as an element of the list of `in` or `not in`, is a value of that field (section 40.3). Another value is the error `RCL2308`, at the literal. Case matters: `"Linux"` is not a value of `os`.
- The check checks every condition of a file that it reads, also the conditions of an owner that a condition before it removes. So the errors of a condition do not depend on the target.

The conditions of an owner all hold or the owner is removed: the annotations `@build` before it, the annotations `@unit.build` of its file, and the conditions of the groups around it.

## 40.5. Selection

Selection happens between the syntax and the check of a file:

1. The syntax of the file is checked, in all its branches. A syntax error in a branch that the target does not select is still an error.
2. The conditions of the file are checked by section 40.4 and evaluated for the target.
3. A file whose `@unit.build` conditions do not all hold is excluded. In a file that is kept, an owner whose conditions do not all hold is removed, with all that it holds: its documentation, its annotations, its prefix properties, its properties, its body and its name after `as`.
4. The kept imports are loaded, each file by the same steps. Then the check declares and resolves names, checks types and contracts, and the program is built, on the source that remains.

A removed owner is absent. It declares no name, and it is no step and no binding: it has no result, no event and no entry in the plan. A step whose guard is false is different: it exists, and it has a skipped result and an event `finished` (section 14.1). No condition reaches the plan or the program.

| Owner | What its removal means |
|---|---|
| An import | The file is not loaded, and it need not exist. The alias is not declared |
| A parameter, also of a `params` block | The parameter is not declared. The program has no option for it, and `args` and `params` have no field for it |
| A `params` block, a record type, a template, a test, `defaults`, a handler, an operation | The declaration is not made: its names are not declared, its test does not run, its defaults do not apply |
| A binding of a `values` block | The name is not declared |
| An invocation, a group, a `match` step | The step is not part of the program |

So:

- A name that only a removed owner declares is unknown, and a reference to it is the error `RCL2001`. With `@build(os): "linux"` before `exec.read "uname" as info`, an `output: info.status` without a condition fails the check for Darwin.
- Two declarations of one name conflict only when both are kept (`RCL2006`, at the second). Two imports with the alias `install` for disjoint targets are valid, and so are two bindings of one name in a `values` block.
- An import that the target does not select plays no part: neither its file, nor its syntax, nor its operations, nor its own imports, also in a cycle.
- An operation that the profile of its target does not provide is the error `RCL2104` only in a step that is kept (section 12.12).
- The tags of a removed owner are no tags of the program (section 40.8).
- The formatter keeps every branch ([format.md](format.md), section 10).

| Situation | Code | Position |
|---|---|---|
| The entry file is excluded | `RCL2108` | The `@` of the first annotation `@unit.build` of the file whose condition is false |
| A kept import names a file that is excluded | `RCL2108` | The path of the import |
| A block that needs an entry has none left: a `params` or `values` block, the `steps` of a group, a hook, the body of a handler, a case of a `match` step; or a declared operation has no step and no output left | `RCL1202` | The first token of the line that opens the block |

A file can be empty after selection, as a file without steps can: it does nothing, or it is a library of declarations.

## 40.6. Lint annotations

```rcl
@build(os): "linux"
@nolint(hardcoded-path)[env.PATH]: "Vendor tool uses an absolute search path"
@[title]: "Run the vendor tool"
@[env.PATH]: "/opt/vendor/bin"
@[env.HOME]: "/home/service"
exec "vendor-tool"

values:
    items:
        @nolint(misleading-type-reference): "The keys come from the report format"
        - Server: "foo"
        - Server: "bar"

@nolint(misleading-type-reference): "The key comes from the report format"
output:
    - Server: items
```

The annotation inside `values` silences the advice in its element only: the second element is still reported. The annotation before `output` silences every advice of its rule in the output.

A linter reports advice, the codes `RCL7xxx` of [diagnostics.yaml](diagnostics.yaml). Each piece of advice comes from one lint rule and is about one owner: about the owner as a whole, or about one of its properties. `@nolint` keeps the advice of the rules that it names from being reported, and its reason says why. The rule names of the examples in this section stand for registered rules. Section 40.7 lists the rules of this part.

A lint rule has a name and a code, and diagnostics.yaml registers both: an advice code has the key `rule` with the name of its rule. A name is a symbol whose identifiers hold only lowercase letters and digits, such as `exec-prefer-native`, and it is unique. `all` is no name, and neither is a code: `@nolint(RCL7016)` names no rule. A rule needs either the syntax or the check, and a rule that needs the check runs only when the check passes. A tool can give a rule a level: `off`, `advice` or `error`. The default is `advice`, or the key `level` of the code in diagnostics.yaml: a rule about something that is right in many scenarios is `off` until a project asks for it. A level changes how advice is reported, and not what an annotation matches.

Each symbol of an annotation is an entry of its owner, with the selector of the annotation if it has one. `@nolint(a, b)[env.PATH]: "Reason"` gives two entries, `a` and `b`, both for `env.PATH`. Several annotations can stand before one owner, each with its own reason.

The check validates every annotation of a kept owner before any rule runs:

| Problem | Code | Position |
|---|---|---|
| A symbol names no registered rule, or names `unused-nolint` | `RCL2010` | The symbol |
| The selector names a property that the owner does not have | `RCL2010` | The first part of the path that the owner does not have |
| Two entries of one owner have the same rule and the same selector, also in two annotations | `RCL1201` | The second symbol |
| The reason is empty, or holds only spaces, tabs and line breaks | `RCL1202` | The string |
| The reason has an insertion | `RCL1204` | The opening quote |

The last three are errors of the syntax (section 33.15). `@nolint()`, `*`, a pattern, a symbol with spaces around a hyphen and a call as the reason do not match the grammar (`RCL1101`). A name in quotes, and a reason that is a list or a condition, match it and do not fit the definition (`RCL1206`, section 40.2). An annotation with an error suppresses nothing, also for its symbols that name a rule. The errors of annotations are errors: `check` reports them, and no level of a rule hides them or turns them into advice.

An entry matches advice of its rule about its owner:

- An entry without a selector matches the advice about its owner as a whole and about each of its properties.
- An entry with a selector matches only the advice about that one property. `[env.PATH]` matches neither advice about `env.HOME`, nor about the owner as a whole.
- If an entry with a selector and an entry without one both match a piece of advice, the entry with the selector matches it.
- An entry never matches advice about another owner: a sibling, a step of a group, a step of a hook, the body of a handler, the block of a declared operation, a step of a module that an invocation enters, or a declaration of a file that an import loads. Each takes annotations of its own.
- An import, a parameter, a secret, a record type, a template, a declared operation, a session, a binding, an output and an element have no properties. Advice about them is about them as a whole, and a selector on them is the error `RCL2010`, at its first part. The fields of a record type and the settings of a session are no properties either.
- An entry before an element of a list block matches the advice at a position inside that element, of every rule that it names, and no advice inside another element. The owner of the advice does not change: the advice is still about the binding, the property or the output that holds the list, and an entry there matches it too. If an entry of an element and an entry of that owner both match a piece of advice, the entry of the element matches it, and of two nested elements the inner one. The other entry then matches nothing there.

Advice that an entry matches is not reported, at every level of its rule.

The path of a property is its key in the canonical text (chapter 39), with the parts of a dotted key joined by `.`. The layout and the place of a property do not change its path:

- `@[policy.timeout]: 30s`, `policy.timeout: 30s` on the line or in the block, and `timeout: 30s` in a block `policy:` or between its braces all have the path `policy.timeout`.
- A short form gives its property the path of its expanded form. The primary argument has the name of the parameter that it binds: `cmd` for `exec`. The guard in the header is `when` (section 14.1), `exec.read` gives `readOnly` (S12), the title in the head of a group is `title` (S1), and `@[args.title]` is `args.title` (section 12.9).
- A selector names a property that the source of the owner gives, also through a short form.
- A path is static. It is written in the annotation and never computed, and the nearest line plays no part. Moving the properties of an owner does not change which advice an entry matches.

After the rules have run, an entry that matched no advice is reported as the advice `RCL7016` of the rule `unused-nolint`, at its symbol. It is reported only if its rule ran on its owner: the level of the rule is not `off`, the rule does not need a check that failed, and the owner is kept for the build target. The annotations of a removed owner are removed with it (section 40.5). An entry of an annotation with an error is not reported again.

A comment never suppresses advice. `#@no-lint rule`, `#@no-lint-next-line rule`, a pair of comments around a block and `# lint: allow RCL7016` are ordinary comments (section 3.4), and a comment that starts with `##` stays documentation. No annotation suppresses advice for a line, a range of lines or a file: an annotation belongs to an owner, and the smallest owner is an element of a list block.

The reason is for the readers of the source. It is in neither the help of a program, the progress, the events nor the plan.

## 40.7. The lint rules

Each rule of this part gives the advice of one code of [diagnostics.yaml](diagnostics.yaml), at the position that the file gives. The last column says what the advice is about: the owner as a whole, or one of its properties, by its path (section 40.6). A rule that needs the syntax reads the tree alone. A rule that needs the check also uses the names, types and contracts that the check resolved. No rule changes what the check accepts or what a run does.

| Code | Rule | Needs | Advice | About |
|---|---|---|---|---|
| `RCL7001` | `missing-title` | Check | An invocation of an operation that can change a machine has no `title`. An operation can change a machine if its contract gives `changed` other than `false`, unless it is a process with `readOnly: true`, also through `exec.read` or as `probe`. An operation that is a module (section 13.16) can change a machine if a step of its module can, at any depth | The invocation |
| `RCL7002` | `shell-in-exec` | Syntax | The command of `exec` is a list literal or a command line whose first word is `sh` or `bash`, or a path that ends in `/sh` or `/bash`, and whose second word is `-c`. `sh` runs a script (section 12.11) | The invocation |
| `RCL7003` | `needless-shell` | Syntax | The script of `sh` is a literal that uses nothing of a shell. After its escapes, outside quotes it holds only letters, digits, spaces, insertions and the characters `-` `_` `.` `/` `:` `,` `+` `@` `%` `=`; between `"` it holds no `$`, `` ` `` or `\`; its quotes are closed; and its first word has no `=` and is no reserved word, special built-in or intrinsic utility of the POSIX shell, such as `cd`, `export` or `if`. `exec` runs the same program with the same text as a command line | The invocation |
| `RCL7004` | `process-for-operation` | Syntax | The first word of the command of `exec`, or of the script of `sh`, names a program that does the work of an operation: `systemctl`, `apt`, `apt-get`, `dnf`, `yum`, `apk`, `zypper`, `pacman`, `mkdir`, `chown`, `chmod`, `ln`, `rm`, `useradd` or `usermod`, also as the last part of a path; `curl` with a word `-o` or `--output`; `sed` with a word that starts with `-i` or is `--in-place`; or, in a script, `echo` or `printf` with `>>` outside quotes | The invocation |
| `RCL7005` | `unused` | Check | Nothing in its file uses a binding of a `values` block, the name that `as` gives a result, or the alias of an import: no expression reads it, no type names it, and no head and no name after `defaults for` holds it | The binding, the invocation or the import |
| `RCL7006` | `ignored-failure` | Check | An operation, a module invocation or a group has the policy `allowFail` with a value other than the constant `false`, and it has no name after `as`, or nothing reads that name | `policy.allowFail` |
| `RCL7007` | `exposed-secret` | Check | A call of `expose` gives a sensitive value to an exposing sink: an argument of a process or an insertion of a script (section 24.4). `stdin`, `env` or a file keep the value out of the list of processes | The property whose value holds the call |
| `RCL7008` | `untrimmed-stdout` | Check | An operand of `==` or `!=` reads the field `stdout` of the result of a process. The field `text` is `stdout` without white space at its end | The property whose value holds the comparison, or the owner |
| `RCL7009` | `short-form` | Check | A short form fits that the formatter cannot choose (sections 39.5, 39.6 and 39.8). S6: three or more steps in a row of one block invoke the same operation and give one argument equal constant values, which `defaults` can give. S7: the value of an argument with `single: true`, or of a parameter with the marker `single`, is a list literal with one element, unless that element alone would be taken as the list (section 39.6). S9: `x.output.name` reads a field `name` that is not a field of the result `x` | S6: the argument of the first of the steps. S7: the argument. S9: the property whose value holds the read, or the owner |
| `RCL7010` | `constant-guard` | Check | The guard of a step is a constant expression (section 8.10) | `when` |
| `RCL7011` | `attempts-without-delay` | Syntax | The policy `attempts` of an operation, a group or a module invocation is an integer literal above 1, and the step has no `delay`: it gives none, and no `defaults` of its scope gives one | `policy.attempts` |
| `RCL7012` | `local-in-group` | Check | The head of an invocation starts with `local`, the machine of the program, and the invocation is a step of a group that has `on` (chapter 25), at any depth | The invocation |
| `RCL7013` | `camel-case` | Syntax | The name of a parameter, a value, a result, an import, a variable of `each`, a template, a handler or a declared operation has a `_` or starts with an uppercase letter, or the name of a type has a `_` or starts with a lowercase letter. The fields of a record type are left out, because they often follow the keys of a document | The declaration, or the step whose `as` or `each` gives the name |
| `RCL7014` | `deprecated` | Check | An invocation names an operation, or binds an argument, that its contract marks with `deprecated: true` ([contracts/README.md](contracts/README.md)) | The invocation, or the argument |
| `RCL7015` | `unconditional-process` | Check | A process that can change a machine, as for `RCL7001`, has no `creates`, no `removes`, no guard and no policy `changedWhen`, also not from `defaults`. Every run performs it and reports a change | The invocation |
| `RCL7017` | `suspicious-read-only` | Syntax | A process that is declared read-only runs an action of the table below: the command of `exec` with `readOnly: true`, also through `exec.read` or from `defaults`, or the command of `probe` | `readOnly`, where the invocation gives it; otherwise the invocation |
| `RCL7018` | `misleading-type-reference` | Check | A name that a person can take for a reference to a type in scope, in the value of a binding of `values`, of a property of an invocation or of a group, or of an output. The source is not ambiguous: it has one reading, which is another one. Two spellings get the advice. A reference: the whole value after a key is one name, as in `web: Server`, and a type has the same name as the value that the name reads. A key: a key that is an identifier, directly after a list dash, or first on the line after another key, as in `- Server: "foo"`, `- Server:` with a block and `web: Server: 80`, has the name of a type, whatever its value is. A key in quotes gets no advice (section 4.4) | The binding, the property or the output whose value holds the name |
| `RCL7019` | `hides-prelude-name` | Check | A declaration of the file hides a name that the prelude gives (section 28.8). Three kinds get the advice. A record type or a type parameter with the plain name of a record type of the prelude, such as `type Host:`; `Error` and `FileInfo` have no plain name and do not count. An alias of an import, a declared operation or a session with the first name of an operation of the prelude, such as `import "./fs.rcl"` (section 13.10). A parameter, a secret, a value, a result, a session, an alias, or a name of `each` of a step or of a group, with the name `sudo` or `ssh` (section 25.12) | The declaration: the type declaration, the import, the operation, the session, the parameter, the secret, the binding, or the step or the group whose `as` or `each` gives the name |
| `RCL7020` | `unencoded-insertion` | Check | A template takes its text from a file whose name ends with `.json.rclt`, `.yaml.rclt` or `.yml.rclt` (section 22.6), and it inserts a `string` that no call of `json` or `yaml` gives | The template |
| `RCL7021` | `prompt-without-default` | Check | An invocation of `prompt` or `prompt.secret` gives no `default`, also not from `defaults`. Without a terminal it fails with `RCL5009`. An invocation with `forward` gets no advice, because its source can have the field. The level of the rule is `off` by default | The invocation |
| `RCL7022` | `unguarded-reboot` | Check | An invocation of `reboot` has no guard, and nothing around it in the file can leave it out: no step or group with a guard, no case of a `match`, no handler and no `on failure` | The invocation |
| `RCL7023` | `notify-order` | Check | A list after `notify` names two handlers in another order than the one in which they run (section 27.2). Handlers of an inner scope run before those of the scopes around it, and in one scope the order of the declarations decides. The advice stands at the first name that runs before one in front of it | `notify` |
| `RCL7024` | `octal-file-mode` | Check | A decimal integer literal gives the permission bits of a file or directory | The argument, at the literal |

A rule about an operation of the prelude, such as `exec`, `sh` and `probe`, means that operation: under its plain name in a file that does not hide it, and after the alias of an import of `std/prelude`. An invocation of a module or through a session that hides the name is no invocation of the operation. A rule that needs the syntax finds this in the tree, which has the imports and the sessions of the file.

`RCL7015` is about a step that says nothing about a second run. `creates`, `removes` and a guard can leave the process out. `changedWhen` cannot: the process runs every time, and with it the author says when the process changed something. The rule accepts it all the same, because many programs find out by themselves whether there is work. Whether another try is safe is a different question, and there `changedWhen` does not count ([execution.md](execution.md), section 3.2).

`RCL7017` tests the assertion of `readOnly` (section 39.11) against the command. The program is the first word of the command, or its last part if the word is a path. The action is the first word after the program that does not start with `-`, so an option with a separate value, as in `git -C /srv/app commit`, hides the action, and the rule reports nothing. The rule reads only words without an insertion: a program or an action with an insertion gets no advice. A command with a word `--dry-run` or `--simulate`, or a word that starts with `--dry-run=`, gets none either. A script of `sh` is left out, because a rule that reads the tree cannot tell its commands apart.

| Program | Actions that change a machine |
|---|---|
| `git` | `add`, `am`, `apply`, `checkout`, `cherry-pick`, `clean`, `clone`, `commit`, `fetch`, `init`, `merge`, `mv`, `pull`, `push`, `rebase`, `reset`, `restore`, `revert`, `rm`, `switch` |
| `systemctl` | `daemon-reload`, `disable`, `enable`, `isolate`, `kill`, `mask`, `poweroff`, `reboot`, `reenable`, `reload`, `reload-or-restart`, `restart`, `set-property`, `start`, `stop`, `try-restart`, `unmask` |
| `apt`, `apt-get` | `autoremove`, `dist-upgrade`, `full-upgrade`, `install`, `purge`, `reinstall`, `remove`, `update`, `upgrade` |
| `dnf`, `yum` | `autoremove`, `downgrade`, `erase`, `install`, `reinstall`, `remove`, `update`, `upgrade` |
| `apk` | `add`, `del`, `fix`, `update`, `upgrade` |
| `kubectl` | `annotate`, `apply`, `cordon`, `create`, `delete`, `drain`, `edit`, `label`, `patch`, `replace`, `scale`, `taint`, `uncordon` |
| `docker` | `build`, `create`, `kill`, `pull`, `push`, `restart`, `rm`, `rmi`, `run`, `start`, `stop`, `tag` |
| `chgrp`, `chmod`, `chown`, `cp`, `groupadd`, `groupdel`, `kill`, `ln`, `mkdir`, `mv`, `reboot`, `rm`, `rmdir`, `shutdown`, `touch`, `useradd`, `userdel`, `usermod` | Every action, also none |
| `sed` | Every action, if a word starts with `-i` or is `--in-place` |
| `curl` | Every action, if a word is `-o`, `-O`, `--output`, `-T` or `--upload-file`, or if `-X` or `--request` is followed by `POST`, `PUT`, `PATCH` or `DELETE` |

The rule is a heuristic. Its advice does not make a command read-only or prove that it changes something, and it never runs the command. The advice names the program and the action, and no other word of the command, which can hold a sensitive value.

`RCL7018` is about a reader, not about the grammar. Every source that it reports has one reading, which section 4.4 gives: a name alone reads a value, and an identifier before a colon is a key. The check accepts these sources with every set of declared types, because a declaration must not make a valid source invalid. The rule only points at a name that also names a type, where a person can expect a typed record. A type in scope is here a record type that the file declares: the types of the prelude, such as `Host`, and the other names of section 28.8, such as `host`, do not count, because a key with such a name is ordinary in data. The name of an imported type starts with an alias, as in `lib.Server`, so a name alone is never one. The advice stands at the name. For a reference it says that the name reads a value, and that a typed record is written with braces, `Server {}`. For a key it says that the name is a field here, and that quotes around the key make this explicit: `- "Server": "foo"` gets no advice, and the formatter keeps the quotes ([format.md](format.md), section 1). `@nolint(misleading-type-reference)` before the binding, before the invocation with the path of the property, before the output or before one element of a list silences it (section 40.6).

`RCL7019` is about a reader as well. A declaration that hides a name of the prelude is valid, and it stays valid when a later version of the prelude adds its name (section 28.8). The rule points at the declaration, so that the author knows about the other meaning: a reader of `param host: Host` can take it for the host of an inventory, and a reader of `user "deploy"` for the operation `user`. The advice stands at the declared name: the name of the record type or the type parameter, the alias or the path of an import without `as`, and the name of the operation, the session, the parameter, the secret, the value, the result or the name of `each`. A variable of `collect`, of a list comprehension and of a section gets no advice: no session is named in its scope. The advice names what the declaration hides, and says how that is written: `p.Host` and `p.fs.read` after `import "std/prelude" as p`, and a declared session for `sudo`. `@nolint(hides-prelude-name)` before the import, the record type, the operation, the session, the parameter, the secret, the binding, the step or the group silences it. The advice about a type parameter is about its record type, so an annotation before the type silences it too. A project that hides such names on purpose in many files can give the rule the level `off` ([project.md](project.md), section 2.4).

`RCL7020` is about a value that changes the document around it. A template has a text, and nothing in the language knows that the text is JSON or YAML. A string with `"`, `: ` or `#` breaks such a document or gives it another meaning. There are two ways without this risk. `$(json(name))`, without quotes around it, writes the value as a string of JSON, and YAML reads the same string. Or the scenario builds the data, and `json` or `yaml` writes the whole document (sections 17.1 and 22.5).

The rule reads the insertions of the file and of the text of the sections of the template. As in section 22.1, a literal in an insertion is text of the template, also in a branch of a conditional and in a case of a `match`, and its own insertions count. A name of a value of the template stands for the expression of the value. An expression of the type `string` is encoded if it is a call of `json` or `yaml`, or if it only puts encoded strings and literals together: with `+`, `??` or `default`, with `trim`, or with `join` of a list display or a comprehension. Every other expression of the type `string` gets the advice. So does `json(first) + second`, because `second` is not encoded, and `upper(json(name))`, because `upper` changes what `json` wrote. A number, a boolean, an insertion of fragments and a call of `render`, whose text belongs to another template, get none. Neither does a template with `text` in the scenario: it has no name of a file. A template gets the advice once, for all its insertions.

`RCL7021`, `RCL7022` and `RCL7015` are about a scenario that no person watches, and that runs again and again: from a service, from cron or from CI. A `prompt` without `default` ends such a run, sometimes after its first changes. A `reboot` without a guard restarts the machine in every run, or asks for a restart in every run ([operations.md](operations.md), section 5.3). A process that says nothing about a second run reports a change in every run, so a dry run with `--exit-code` never says that there is nothing to do. A project with such scenarios raises the rules to errors in `runcil.yaml` ([project.md](project.md), section 2.4):

```yaml
lint:
  prompt-without-default: error
  unconditional-process: error
  unguarded-reboot: error
```

- The rules read one file at a time. A guard at the invocation of a module does not count for a `reboot` in the module, and the author can say so with `@nolint`. The files of a package are the matter of its author.
- No rule is about the secrets of a scenario. Their sources belong to a run and not to the source, and a run without one of them ends before its first step ([secrets.md](secrets.md), section 8).

`RCL7024` helps a reader see which permissions a number gives to the owner, group and others. It applies to these arguments after the check resolves the operation, including an alias or a session before the operation.

| Operation | Arguments |
|---|---|
| `file`, `file.line`, `file.block`, `random.string`, `net.download` | `mode` |
| `directory` | `mode` and `fullMode` |
| `option` and `section` of `std/ini` | `mode` |
| `privateKey`, `request` and `selfSigned` of `std/tls` | `mode` |

The rule reads an argument written directly, through `args` or as a prefix property. It also reads an entry of `defaults for` once, where written, if the argument gives permissions for every operation named there. It follows the written path for a selector of `@nolint`, such as `[args.mode]` on an invocation. A default is separate from the invocations that use it.

The value itself must be a decimal integer literal, possibly inside parentheses. The rule skips an octal literal, a variable, a calculation and an argument of a local operation or module that happens to have the same name. The rule has the usual level `advice`.

An automatic fix preserves the value and writes `0o` and three octal digits. For example, `mode: 493` becomes `mode: 0o755` and `mode: 0` becomes `mode: 0o000`. A value above `0o777` needs a decision. Decimal `755` means `0o1363`, including the sticky bit. The rule reports it without a fix. It never interprets the decimal digits as octal or chooses other permission bits.

## 40.8. Tags

```rcl
@unit.tags(web)

param release: string

@tags(always)
facts as system

@tags(install, upgrade)
package "nginx"

@tags(deploy)
group "Deploy the site":
    steps:
        exec ["site", "install", release]

        @tags(never, rollback)
        exec "site rollback"
```

A tag marks steps, and a run can perform the steps of some tags only. `@tags` gives its owner the tags of its list, and `@unit.tags` gives its tags to every step of its file. [execution.md](execution.md), section 11, defines the selection: which steps a run performs, what `always` and `never` mean, and what happens when a step of the run reads a step that is left out. [tool.md](tool.md), section "Tags", defines the options `--tags`, `--skip-tags` and `--list-tags`.

- A tag is a symbol (section 40.1): `patch`, `db-migrate`, `phase_2`. It is never a string and never an expression, and no expression reads the tags of a step or the selection of a run. Two tags are the same if their texts are the same: `Patch` is not `patch`, and `db_migrate` is not `db-migrate`.
- `@tags` stands before an invocation, a group and a `match` step. Its tags pass to every step below its owner, at any depth: the steps of a group, the steps of every case, and the steps of the module that an invocation enters. No tag passes upward.
- `@unit.tags` stands at the start of a file, in any order with `@unit.build`. Its tags pass to every step of the file, wherever the file is invoked.
- The tags of a program are one set, also across its modules: `--tags configure` selects the steps with that tag in every file. The tags of an owner that the build target removes are not among them (section 40.5).
- `always` and `never` are tags with a meaning of their own (execution.md, section 11.3). `all`, `tagged` and `untagged` are reserved and have no meaning: a list that holds one of them is the error `RCL2011`, at the symbol.
- An owner has at most one `@tags`, and a file at most one `@unit.tags`. A second one is the error `RCL1201`, at its `@`. A list names a tag once, and a second occurrence is `RCL1201` at that symbol. Both are errors of the syntax (section 33.15).
- A handler and a hook follow the step that notified them or that owns them, and a selection does not reach into them (execution.md, section 11.4). So `@tags` before a step of a hook or of a handler, at any depth, is the error `RCL2011`, at the word `tags`. Before a handler, a declared operation, an import, a parameter, a binding of `values`, an output and an element of a list, it is the error `RCL1206`, at the word `tags` (section 40.2). Before a case of a `match` step it does not match the grammar.
- A step that a run without options performs cannot read a step that such a run leaves out: `RCL2012`, at the name (execution.md, section 11.5).

| Situation | Code | Position |
|---|---|---|
| A second `@tags` before one owner, or a second `@unit.tags` in a file | `RCL1201` | The `@` of the second annotation |
| A tag twice in one list | `RCL1201` | The second symbol |
| `all`, `tagged` or `untagged` in a list | `RCL2011` | The symbol |
| `@tags` before a step of a hook or of a handler | `RCL2011` | The word `tags` |
| A step of a run without options reads a step that the run leaves out | `RCL2012` | The name that is read |

Formatter: [format.md](format.md), section 10.

---

# Appendix A. Review of the grammar for ambiguity

This appendix explains the grammar and adds no rule: [grammar.ebnf](grammar.ebnf) and chapter 33 decide.

The structural check in `tools/ebnf_check.py` requires every reachable production to derive finite input. For example, `A = "x" A` fails with the chain `A -> A`; the rule can continue forever but has no base case. Optional terms can make their owner productive while the named rule inside remains unproductive. The check supports exact finite exclusions, repetition-derived infinite languages minus finite sets, and the documented broad character classes with at most 4,096 removed strings in total. It reports other exclusions, including recursion-derived infinite languages, as unsupported without claiming that their owners are unproductive.

The same check rejects `*` or `+` when its operand can derive empty input, including through another named production. For example, `("x"?)*` is invalid because the optional operand can consume no input; `("x"? "y")*` is valid because every iteration consumes `"y"`. The check reports the source line of the repetition operator and a short empty-derivation explanation. The reference review checks this before expanding EBNF into chart rules.

It also rejects recursion that can return to a named production without consuming input. In `A = B | "x"` and `B = A`, the path `A -> B -> A` is invalid even though `A` can derive `"x"`. A recursive branch such as `A = A "x" | "y"` is valid because the surrounding `"x"` consumes input. The diagnostic names one cycle, the source line of each reference, and which surrounding terms can derive empty input. Nullable repetitions keep their own diagnostic instead of a duplicate recursion error.

The grammar is checked with a chart parser that keeps every parse, `tools/grammar_review.py` in the repository of this specification. It makes the tokens of sections 33.13 and 33.14 and parses the sources of the syntax cases without an error, their canonical texts, the scenario and template files of the check, test, doc and lint cases, the fenced `rcl` blocks of the documents, and the expression of every insertion in them. No source has two parses, and every valid case source of this part has one. Every syntax case with an error has a rejection stage recorded in `tools/negative_syntax_stages.json`. The review checks rejection by the scanner, grammar, or source-space rule and the position of every such rejection; for the grammar it also checks the code `RCL1101` or `RCL1002` of section 33.14. A position that the reference cannot compute is listed with a reason, and the review fails a case with a wrong position. It checks the code and position of implemented postparse diagnostics, while reporting checks deferred for later implementation with a reason for each. The marked roots `File`, `CommandLine`, `TemplateFile`, `BlockMarker`, `Comment`, `Space`, `Newline`, `ID`, `NUM`, `DUR`, `STR` and `RAW` are also exercised using `tools/grammar_root_cases.json`, which also gives the number of words of some command lines. `File` consumes scanner tokens; the other roots consume characters. The expression of an insertion is one unit that uses the token chart. The command-line regression keeps the previous ambiguous rule as a witness, and the character evaluator tests range endpoints and a deliberately ambiguous grammar. CI reports case counts and gaps for each root. The review also checks the source positions of invocation heads and primary arguments after a unique grammar reading; it exercises the negative case `argument without a space` as well as paired accepted sources. This source rule is reported separately from a missing or ambiguous grammar reading. `tools/grammar_corpus.py` derives short inputs from the grammar for `File` and `Expr`, every rule in its shortest context and every rule in each place of another, renders them as text and reviews them in the same way: each has one parse. Its negative inputs leave out one symbol of a rule or use an excluded word, and `conformance/grammar/corpus.json` keeps the result of every input. A fenced block can be a part of a file or use a construct of a later part, so it can have no parse. The review does not replace the scanner's validation of token characters or the production formatter.

In each place below, the same tokens could be read in two ways without a restriction, and the restriction decides. For the classes of section 33.12 the tool shows that the restriction is needed: without the words of `RootWord` in `ROOT`, of `VarWord` in `VAR`, or of `PropertyWord` in `ArgKey`, case sources have two parses.

## A.1. A declaration or a block against an invocation

```rcl
values:
    old: "a"
```

Without a restriction, `values` could be the head of an invocation, and `old` one of its arguments. `ROOT` excludes the words of `RootWord` and `VarWord`, so the first word of the head of an invocation is never `values`, `param`, `type`, `template`, `operation`, `defaults`, `output`, `match` or another word that starts a declaration, a block or a step. `match` is a word of `VarWord`. The list also holds the words of later parts and the reserved words of section 3.3.

## A.2. Literals and operators against names

```rcl
values:
    ready: not (count == -1)
    known: true
```

Without a restriction, `not (count == -1)` could call a function `not`, and `true` could be the name of a value. `VAR` excludes the words of `VarWord`, so `true`, `false` and `null` are always literals, and `not`, `and`, `or`, `if`, `else`, `is`, `has` and `in` are always operators.

## A.3. A guard against a typed record literal

```rcl
deploy when {enabled: true} == flags
```

A type before braces is a typed record literal (section 4.4), and no word marks it. If `when` could name a type, the line above could be the guard `{enabled: true} == flags`, or the argument that compares a record of the type `when` with `flags`. `when` is a word of `VarWord`, so it names no value and no type, and after a head it always starts the guard (section 14.1). The scanner needs no token of its own for it. `for`, `each` and `collect` are words of `VarWord` too: `hosts: collect` always starts a `collect` (section 11.5), and a comprehension has one `for`.

A later word that can stand directly after a head, before an expression, has to join `VarWord` in the same way. A word that stands between two expressions, such as an operator, does not: `a op {b: 1}` has no place for a typed record after `a`.

## A.4. A presence predicate against a test of a type

```rcl
values:
    direct: proxy is null
```

Without a restriction, `null` after `is` could be the name of a type. `TID` excludes the words of `VarWord`, among them `null`, `missing` and `present`, so `proxy is null`, `proxy is missing` and `proxy is present` are the predicates of section 5.4, and `x is T` with another word is a test of a type (section 8.8).

## A.5. A structural property against an argument

```rcl
exec "make install":
    when: ready
    title: "Installing"
```

Without a restriction, `when` and `title` could be arguments of the operation. `ArgKey` excludes the words of `PropertyWord`, so in the block of an invocation, on its line and in `defaults`, such a word is the structural property of section 12.5, also when the contract of the operation has an argument with the same name (section 33.15). Such an argument is given in `args`, whose keys are the names of arguments (section 12.9).

The same words keep the braces of a property that holds fields apart from a value. In `deploy policy: {attempts: 3} host: server`, `policy` is no argument, so its value is no expression: the braces end it, and `host` starts the next property. `args`, `using` and `outputs` are the same (section 11.2).

## A.6. The title of a group against its alias

```rcl
param heading: string

group heading as job:
    steps:
        exec "make install"

group as checks:
    title: "Checking"
    steps:
        exec "make check"
```

The head of a group holds an optional expression, then an optional alias. `as` is a word of `VarWord`, so it never starts an expression: in `group as checks:` it starts the alias, and the group has no title in its head. In `group heading as job:` the expression `heading` ends before `as`, because no expression continues with `as`.

## A.7. Fields on a line against an expression

```rcl
exec "make":
    env: A: "1", B: "2"
    workdir: dir
```

After the colon of a key, a block of fields on the line and an expression can both follow. An expression has no colon outside parentheses, where a named argument of a call has one, so an identifier or a string literal and a colon decide: `A: "1", B: "2"` is a block of fields, and `dir` is an expression. On the line of a `-`, a key and a colon start a block of fields too, which the scanner reads as if it started on the next line (section 33.14, rule 12). `- "web01"` is an element of the list. A type and a colon at the end of the line start a typed block: `web: Server:` (section 4.4). The token after that colon decides: a line break gives the typed block, and a value gives the field `Server` of `web: Server: 80`.

## A.8. A dotted key against a field read

```rcl
exec "make install":
    env.PREFIX: prefix.text
```

A dotted key stands first in an entry, and a colon follows it: `env.PREFIX` is the key `env` with a block of fields that holds the key `PREFIX` (section 39.4). A field read stands in an expression, after the colon: `prefix.text` reads the field `text`. At the start of a statement, a name with dots is the head of an invocation, such as `apt.install`, and a colon after it opens the block of the invocation.

## A.9. A case on one line against a value

```rcl
match family:
    "debian": message "Debian"
    else:
        message "Other"

values:
    tool: match family
        "debian": "apt-get"
        else: "dnf"
```

A `match` step stands where a step stands, and a colon ends its first line. A `match` value stands after the colon of a key, and no colon ends its first line. The cases of a step hold steps, and on the line of the patterns one invocation (section 39.9). The cases of a value hold values. So `"debian": message "Debian"` in the step invokes `message`, and `"debian": "apt-get"` in the value is a string. A string literal on the line of a case of a step starts no invocation: `RCL1101`, at the literal.

## A.10. An invocation against a function call

```rcl
retention (dir)
```

At the start of a statement, a name is the head of an invocation, and at least one space separates it from its primary argument (section 33.14, rule 6). `retention (dir)` invokes `retention` with the argument `(dir)`. `retention(dir)` there is `RCL1101`, at the parenthesis. In an expression, a name directly before a parenthesis calls a function (section 8.6).

## A.11. A generic call against an index

```rcl
values:
    first: names[0]
    users: json.decode[list[User]](body)
```

Square brackets that arguments in parentheses follow hold the type arguments of a call: `json.decode[list[User]](body)`. Square brackets without them are an index: `names[0]`. The grammar has no call of a value, so `names[index](argument)` is a call of a function `names` with the type argument `index`, never a call of an element. A stage of a pipeline can leave out empty parentheses, because the pipeline gives the first argument: `body |> json.decode[list[User]]` (section 9.3).

## A.12. A stage of a pipeline against the text of a block literal

```rcl
values:
    items: listing.stdout
        |> trim
        |> lines
    text: |
        |> trim
        |> lines
```

The first value is a pipeline. The second is a block literal with two lines of text. A marker that ends its line makes a `BLOCK`, which takes the lines of its text, and a `BLOCK` is never continued (section 33.14, rules 10 and 11).

## A.13. A hook against an argument

```rcl
exec "make install":
    on failure:
        message "The installation failed"
```

`on` is not a word of `PropertyWord`, so it can be the name of an argument. As an argument, a colon follows it: `on: value`. In a hook, the word `failure` follows it. The second token decides, and `on failure:` is always the hook.

## A.14. The names of `each` on a line against the next property

```rcl
param labels: map[string]

message "$key = $value", each: key, value in labels, when: key != "internal"
```

On the line of the head, a comma can separate properties, and it also separates the two names of `each`. After `each:` and a name, a comma that a name and `in` follow belongs to `each`. A comma that a key and a colon follow starts the next property, and one that `forward` and a name follow starts a `forward` entry (A.22). A property always has a colon after its key, and the names of `each` never have one. Without the separating comma, at least one source space precedes the next property.

## A.15. A typed list element against a field after a dash

```rcl
type Server:
    host: string

output:
    - Server {host: "db"}
    - Server:
        host: "db"
```

The first element is a typed record literal. The second is a record with the field `Server`, whose value is a block with the field `host`. After a dash, a key and a colon start a block of fields (section 33.14, rule 12), and the scanner knows no names of types. The grammar has no typed block after a dash, also not for a type that is no key: `- map[int]:` with a block below it is the error `RCL1101`, at the colon. So a name and a colon after a dash have one reading with every set of declared types (section 11.3).

## A.16. An optional property comma against an expression

```rcl
deploy host: server release: tag
deploy server, release: tag
```

The colon after `host` makes it a named property. The primary argument `server` in the second invocation has no colon. A comma can precede each `LinePart` but is not required; the source-space rule separates an omitted comma from a preceding complete token. The expression cannot end with a dot before a static dotted property key. A function's positional arguments keep their required commas: making those separators optional would make `f(a - b)` and `f(a [i])` ambiguous between an expression and two arguments. This change applies only to invocation properties.

## A.17. A prefix property against a step and a block of fields

```rcl
@[on failure]:
    message "The build failed"
@[policy]:
    timeout: 30s
exec "make"
```

A line that starts with `@` is an annotation or a prefix property, and no step. A step and a field start with a name. In the place of a value `@` starts a value annotation, and never a bracket: `content: @[env]` is the error `RCL1101`, at the bracket. Between the brackets of a prefix property, the key decides the form of the value, as the key of a property in a block does: `on failure` and `always` take steps, `policy`, `args`, `using` and `outputs` take a block of fields or braces, `each` takes its names, `notify` takes handlers, and the other keys take a value. The indented lines belong to the prefix, and the owner stands at the indentation of the prefix. The key is an `ArgKey`, which excludes the words of `PropertyWord`, so `@[when]` is always the guard.

## A.18. The arguments of an annotation against an expression

```rcl
@nolint(exec-prefer-native): "Legacy installation procedure"
exec "make install"
```

The parentheses of an annotation hold symbols and string literals, never an expression, so `exec-prefer-native` is one name and not a subtraction. The same holds in the place of a value: `@embed(path)` has a symbol as its argument and reads no name. Rule 15 of section 33.14 requires its parts to touch.

An annotation without a payload, such as `@tags(db-migrate)`, ends at the end of its line. Nothing can follow its closing parenthesis there, so the owner on the next line is never read as a part of the annotation, and a colon after the parenthesis is an error and no payload.

## A.19. A marker against the name of a parameter

```rcl
param single: bool
param single names: list[string]

params:
    command = "make"
    primary command words: list[string]
```

The name of a parameter is the identifier that a colon or `=` follows. A word `single`, `command` or `utf8` that another identifier follows is a marker (section 6.7), so the first line declares the parameter `single`, and the second marks the parameter `names`. The same token decides in a `params` block whether `primary` is the designation or a name. No word is reserved for a marker, and a scenario can keep a name such as `command`.

The marker stands after `param`, not before it. Before `param`, as in `single param names: list[string]`, the line would also be an invocation of `single` with the primary argument `param` and the property `names`, and only a reserved word could decide.

## A.20. A typed record literal against an index and a field read

```rcl
values:
    first: names[0]
    page: Page[Server] {items: servers}
    host: (Server {host: "db"}).host
```

Square brackets that braces follow hold the type arguments of a typed record literal, as square brackets before the parentheses of a call hold those of the call (A.11). Without the braces they are an index. A dot before the brace belongs to the type: `types.Server {host: "db"}`. No field read and no index follows the braces, so every dot and every bracket of `a.b[c] {d: 1}` belongs to the type, and an access to the record needs parentheses.

At the start of a statement, a name before braces is the head of an invocation with a record as its argument, as `retention (dir)` is an invocation in A.10: `Server {host: "db"}` there invokes an operation `Server`.

## A.21. A line break between braces against an expression that goes on

```rcl
values:
    web: Server {
        host: "10.0.0.11"
        port: 8080
    }
```

Inside parentheses and square brackets a line break means nothing. If that held between braces too, with a comma that could be left out, the lines `ports:`, `- 80` and `- 443` between braces would be the one field `ports: -80 - 443`: one reading, and a wrong one. So between braces a line break ends a field (section 33.14, rule 5): the scanner reads it as the comma of the grammar, a value starts on the line of its key, and a line that starts with an operator is an error. The grammar itself keeps its required comma, so fields on one line without a comma are an error too. A list in square brackets keeps its commas, because `[a` and `-b]` on two lines could be two elements or a subtraction.

## A.22. A forward against an argument, a guard and a shorthand field

```rcl
deploy forward
deploy forward params, when: ready
deploy forward when only [a]

values:
    web: Server {forward, port: 443}
    admin: Server {forward source, port: 443}
```

`forward` is an identifier that no class excludes, and the token after it decides. Two names next to each other are no expression and no field, so a name after `forward` makes the entry (section 18.5), as in the second invocation and in `admin`. Without a name after it, `forward` is a name itself: the primary argument of the first invocation, and a shorthand field of `web`. A colon after it makes it the name of an argument or of a field, a brace makes it a type, and a parenthesis a function. After the source, `only` and `except` start a filter when a bracket follows, and an argument when a colon follows: `deploy forward params only: [a]`.

The source is a `VAR`, which excludes the words of `VarWord`. Without this restriction the third invocation would have two readings: the argument `forward` with the guard `only[a]`, or the source `when` with the filter `only [a]`. It is the argument with the guard. The word `forward` itself does not have to join `VarWord` (A.3), because a source follows it and no expression: no brace and no parenthesis goes on after the source, so `deploy forward x.y {a: 1}` is the error `RCL1101`, at the brace.
