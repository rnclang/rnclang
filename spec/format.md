# The canonical text

The formatter prints a Runcil source in one canonical text. This document defines that text. `runcil fmt` writes it ([tool.md](tool.md)), and the cases of the stage `syntax` with the key `formatted` test it. [conformance/syntax/format.yaml](../conformance/syntax/format.yaml) has at least one case for each rule.

The canonical text is normative: two conforming formatters print the same text for the same source.

# 1. Principles

1. The canonical text depends on the source alone. No setting, no file and no width of a terminal changes it.
2. The formatter needs the syntax only. It formats a file that does not pass the check. A file with a syntax error has no canonical text: the formatter reports the error and prints nothing for that file.
3. Formatting changes no meaning. The canonical text has the same syntax tree as the source once the short forms are turned into their canonical forms ([language.md](language.md), section 39.1), and once braces are written as the block that section 9.13 gives them, which builds the same value. It has the same comments, in the same order.
4. A formatted text is not changed by formatting. Formatting the canonical text gives the same text, byte for byte.
5. The formatter changes white space, expands short forms where section 9 requires it, writes or removes the commas between the fields of braces (section 6), and writes braces as a block where section 9.13 requires it. It changes nothing else: no literal, no name, no key, and not the order of declarations, steps, properties, entries, elements and comments. A key keeps its quoted or bare spelling. The formatter never adds interpolation to a key.

The rules below hold for a `.rcl` file. The formatter does not change a template file (`.rclt`): it is text with insertions ([language.md](language.md), section 22.6).

# 2. Lines and empty lines

- A line break is a line feed. A carriage return before a line feed is removed.
- A line has no spaces at its end. The text of a block literal is the exception (section 7).
- The file ends with one line feed. A file without code and without comments is empty.
- Empty lines at the start and at the end of the file are removed. Several empty lines in a row become one.
- One empty line stands between two declarations of different kinds. The kinds are: an import, a parameter, a record type, a template, a test, `defaults`, a handler, an operation, and a session, which is `session` or `sessions`. In the block of an operation the same rules hold for its declarations and its steps.
- One empty line stands between two steps that are both written as blocks in the canonical text. A step is written as a block when its head line opens a block: an invocation in the block form, a group and a `match` step. A step whose prefix property has a block below its line is written as a block too.
- The annotations and the prefix properties of an owner are part of it ([language.md](language.md), section 3.6). An empty line that this section puts before a declaration or a step stands before the first of them. No empty line stands between them, or between the last of them and the owner.
- Section 5 separates documentation blocks that a change in indentation would join to another block or to code.
- Everywhere else an empty line stays where the source has one, and the formatter adds none.

# 3. Indentation

- A block is indented by four spaces more than the line that opens it.
- An element of a list block is a `-`, one space and the element. Unless the first key uses shorthand (section 9.3), a record element has its first field on the line of the `-`, and its other fields in the column of its first key ([language.md](language.md), section 11.3). A block that a field of the element opens is indented by four spaces more than the key of that field.
- A line that continues an expression, inside brackets or before a stage of a pipeline, is indented by the rules of sections 6 and 8.

# 4. Spaces within a line

- One space separates a word, a name or a literal from the next word, name or literal on the line: `exec "make" as build`, `import "std/apt" as apt`, `defaults for exec`, `type Server`, `match family as f`.
- One space follows a colon and a comma that do not end the line. No space stands before a colon or a comma.
- One space stands on each side of a binary operator: `=`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `+`, `-`, `*`, `/`, `%`, `??`, `|>`, `and`, `or`, `in`, `not in`, `is`, `has value`, and `if` and `else` of a conditional expression.
- One space follows `not`. No space follows a unary `-`: `-1`.
- No space stands after an opening bracket, before a closing bracket, before the opening bracket of a call, of an index, of type parameters and of type arguments, and on either side of a `.`. A list after a word, such as the primary argument in `exec ["ls"]`, follows the first rule.
- Keep a parameter type only where the author wrote it. Write `param port = 8080` with one space on each side of `=`.
- Keep the marker of a parameter where the author wrote it ([language.md](language.md), section 6.7). One space separates it from the word before it and from the name: `primary param single names: list[string]`. The formatter never adds, removes or moves a marker.
- Keep the spelling of a map read. Both `labels.region` and `labels["region"]` keep their form.
- No space stands before the `?` of a nullable type or of an optional field: `a?: string?`.
- One space stands between a type and the opening brace that follows it: `Server {host: "a"}`, `Limits {}`, `map[int] {http: 80}`. No space stands before the colon of a typed block: `web: Server:`.
- Inside a string literal nothing changes, also not in an insertion.

# 5. Comments

- A comment on its own line keeps its line. It is indented like the lines of its block.
- Its block is the innermost block that is open before the next line of code, or that this line opens, and whose column in the source is not greater than the column of the comment. A comment does not leave a block that the next line of code is in. After the last line of code, the next line is the end of the file, at column 1.
- A comment after code on the same line stays on that line. Four spaces stand between the code and the `#`.
- A comment between the dash of a list element and the first field of its block keeps its place: on the line of the dash, or on a line of its own below it. The first field then stands on a line of its own, four spaces to the right of the dash. Above the dash, the comment could separate an annotation of the element from its owner ([language.md](language.md), section 3.6).
- The text of a comment does not change, except the spaces at its end.
- Keep the attachment of documentation comments ([language.md](language.md#34-comments), section 3.4). Before the first line of code, leave a top-level `##` line at column 1 and give an indented `##` line exactly one space of indentation. An indented block there cannot become the file description or the help of the first declaration.
- After the first line of code, if a whole `##` line is immediately followed by code or another whole `##` line at a different indentation in the source or in the canonical text, put an empty line between them. A closing bracket or brace is code too, and section 6 can move it to another column. The usual rule for the block determines the indentation of the comment. A comment after code on the same line never starts a documentation block.

# 6. Brackets on several lines

A list in square brackets, the fields of braces, the arguments of a call in parentheses and the arguments of an annotation take one of two forms. The source decides which. Here and in section 9, braces are of every kind: for a record and for a map, with a type before them and without one. A `forward` between the braces of a typed record counts as a field ([language.md](language.md), section 18.5).

Braces without a field and without a comment are written `{}`, for every layout of the source and on a line of every length. The rules below are for the others.

- If a line break follows the opening bracket in the source, or the list holds a comment, the list is written on several lines. Each element stands on its own line, indented by four spaces more than the line of the opening bracket, with a comma after it, also after the last one. The closing bracket stands on its own line, in the column of the line of the opening bracket. A comment line between the elements keeps its place. A comment at the end of a line follows the element that stands before it. If a comment stands behind that element already, as when one comment stands before the comma and one after it, the next comment gets a line of its own below, indented like the elements. An empty line between two elements stays, as in section 2.
- Otherwise the list is written on one line. Line breaks between the brackets are removed, and so is a comma after the last element.
- Keep a list comprehension as a comprehension. Put a space on each side of `for`, `in` and `when` and omit commas between clauses. A line break after `[` puts the projection, `for name in source` and optional `when condition` on separate lines, indented by four spaces, with `]` on its own line. Keep internal comments with their clauses. A comprehension with no such break and no internal comment stays on one line when its parts fit on one line.
- Other brackets, such as parentheses around an expression, an index, type parameters and type arguments, are always written on one line.
- Braces differ from the other brackets in two points. Over several lines no comma is written after a field: the line break ends it ([language.md](language.md), section 11.2). On one line a comma and a space stand between two fields, also where the source has a line break in their place. Where the value of a field goes on after an operator at the end of a line in the source, that line break is removed. If a comment follows the operator, the comment keeps its place and the line break stays: the rest of the value stands below, indented by four spaces more than the field, and so does a comment line in between. Brackets inside the value keep their own form.
- Braces on one line stay on one line while that line of the canonical text is at most 100 columns long, with its indentation and its comment. On a longer line, all braces that no other braces of the line hold are written over several lines. The lines of their fields are measured again in the same way. Square brackets and parentheses keep the form of the source at every length.
- Braces over several lines become a block where section 9.13 says so.

```rcl
deploy "x", server: Server {
    host: "10.0.0.11"    # The address of the service.
    port: 8080
}, force: true
```

```rcl
exec [
    "rsync",
    "-a",
    src,    # The source has a slash at its end.
    dst,
]
```

# 7. Literals

- A literal keeps its text. A string keeps its quotes, its escapes and its insertions. A number keeps its form: `0o755` and `1.50` stay as they are. A duration keeps its units: `90s` stays `90s`.
- The text of a block literal never changes. Its lines move with its margin, which is four spaces more than the column of its key ([language.md](language.md), section 10.7). Spaces at the end of a line of a block literal are text and stay. Empty lines at the end of a block literal without `+` are empty lines of the source; with `+`, they are text.
- A comment after the marker of a block literal stays on the line of the marker, after four spaces (section 5).

# 8. Pipelines on several lines

- A stage of a pipeline that starts a line in the source starts a line in the canonical text. A stage that does not start a line in the source does not start one.
- Such a line is indented by four spaces more than the first column of the line where the expression starts. In an element of a list block whose first field stands on the line of the `-`, the column of that field counts instead.
- A comment line between two stages is indented like the stages. An empty line between two stages stays, as in section 2.

```rcl
values:
    users: text
        |> trim
        |> lines
```

# 9. Short forms

Keep the choice of a short form or a long form made in the source ([language.md](language.md), section 39.1). A compact form can expand to meet the rules below. A block never becomes compact just because it would fit. This choice is local to each construct. No flag selects a style. `fmt --check` compares the source with its own canonical text ([tool.md](tool.md#fmt)).

A compact form has its entries on the line of its head. A part can stand on that line if it has no internal comment and its value is, on one line after formatting, an expression or the braces of a property that holds fields. A block, a block literal, a list in square brackets on several lines (section 6) and a pipeline on several lines (section 8) need a block. Braces over several lines are the exception: a part whose value holds them can stand on the line, also with comments between the braces, and the limit of 100 columns then holds for each line of the text. The rules of this section decide first whether a line stays a line, and the rules of section 6 for the length of a line with braces and of section 9.13 follow. Measure the final line from column 1 ([values.md](values.md), section 17), including indentation, spaces and any trailing comment. Exactly 100 columns fit. When the line expands, keep a trailing comment on its last entry and every comment line with the entry it belongs to.

## 9.1. S1: The title of a group

Keep the title of a group where the author wrote it: in the head, as `@[title]` before the group, or as `title` in its block ([language.md](language.md), section 39.2). Never move it between these places, also not when it is a string literal. One space stands between `group` and the title in the head, and between the title and `as`. With no title in the head, one space stands between `group` and `as`, and none between `group` and the colon.

## 9.2. S2: Properties on the line of the head

Keep an invocation on one line when its properties are on the line of the head in the source and all of these conditions hold.

- It has at most three properties. Count each written dotted key separately. A `title` property, an untyped `output` and a `forward` count. `policy`, `args`, `using` and `outputs` with braces count as one property each, however many entries the braces hold. A header guard and the prefix properties do not.
- Each property can stand on that line. A typed `output` needs a block, and so does a `forward` whose filter is a list over several lines (section 6).
- The line is at most 100 columns long.

Otherwise print a block with one property on each line. Keep the order of the properties, which determines the order in which the arguments are evaluated. A `forward` becomes a line of the block at its place in this order. The following two sources are both canonical.

In a compact invocation, print one space after a bare operation name before its first property. Print comma-space before the first property after a primary argument, alias or header guard, and between properties. Remove an optional comma written immediately after a bare operation name. A `forward` is separated as a property, and one space stands between its words, as in a block: `deploy "web01", forward params only [release], host: server`. Never print a trailing comma. Apply the line-length and property-count rules to this canonical spacing, and keep an explicit block expanded.

```rcl
exec "git status", readOnly: true
```

```rcl
exec "git status":
    readOnly: true
```

## 9.3. Blocks of fields and `values` on a line

- Keep a compact `values` or nested field block on the line of its head if it has one to three entries, each can stand on the line and the line is at most 100 columns long. Otherwise use one entry per line.
- Keep a block that starts on the next line, including a block with one entry. Apply the rule independently inside it. In particular, keep the quoted or bare spelling of keys wherever they occur.
- Only use a compact form where the grammar permits it. A compact block of fields cannot contain another one. The rules for an argument also apply to a field block in a session or a `collect` item. Keep the field block of an output separate from its head.
- Keep a typed block as a block ([language.md](language.md), section 4.4). Its fields never move to the line of its type, where they would be the value of a field with the name of the type, and it never becomes braces. Section 9.13 says when braces become a block.

Keep braces on one line as braces, with a type and without one. Write `{name, port: servicePort}` with no space just inside either brace. Preserve shorthand in braces, including `{name}`, and in a block with several fields. Keep explicit values explicit.

A block with just one shorthand field and no `forward` is the exception. Print the key and its value on the indented line, even when they would fit on the head. For example, this source

```rcl
output:
    name
```

becomes

```rcl
output:
    name: name
```

A trailing comment stays on that line. A scalar such as `output: name` stays a scalar.

The exception holds for every block of fields, because the formatter needs the syntax only (section 1). Where a map is expected, such as below `env:`, the shorthand is an error of the check ([language.md](language.md), section 11.2), and `name: name` is a valid entry. So the canonical text of a file that the check rejects can pass the check.

When a record in a list block starts with a shorthand field and has other fields, keep the dash on its own line. Indent all the fields by four spaces from the dash. Putting the first name after the dash would turn it into a scalar.

Keep an element of a list block that is written with braces as braces, with a type and without one: `- Server {host: "db"}` and `- {host: "db"}`, on one line or over several by section 6. `- Server:` followed by an indented `host: "db"` is a record element with a field named `Server` ([language.md](language.md), section 11.3), and it stays one. Keep the quotes of a key such as `- "Server": "foo"`.

## 9.4. S3: Dotted keys

Keep a written dotted key, including every part of a path such as `config.server.port`. When several keys share a prefix, keep each path in its original position. They still form a single block for checking and evaluation ([language.md](language.md), section 39.4). Never turn an explicit nested block or an entry on the line of its key into a dotted key. The grammar still excludes dotted keys in `values` and in a compact block of fields.

## 9.5. S4 and S5: The target and sessions without a declaration

Keep a written `target.` on an invocation head. Leave it out where the source omits it.

A session before the head, such as `sudo.` or `local.`, is part of the head and stays as written. So does the name of a session after `on`, in `using` and in `via`: the formatter never adds or removes a declaration of a session (S5, [language.md](language.md), section 39.15).

The settings of an entry of `sessions` follow section 9.3: they stay on the line of the type or in a block, as written. A block stands after a colon, as in `storage: ssh:`. Settings on the line have no colon after the type: `root: sudo via: remote`. When a line expands, print the colon after the type and one setting on each line of a block, indented by four spaces more than the name of the session.

## 9.6. S6, S7 and S9

Keep `defaults`, one item where a list is expected and the fields of an output read through the result as written. The formatter does not move entries between `defaults` and individual invocations or add or remove a list or `output`.

Apply section 9.2 to the entries of `defaults` and sections 9.3 and 9.4 to their fields.

## 9.7. S8: The alias of an import

Keep an explicit alias, even when it equals the default alias of the path ([language.md](language.md), section 39.7). Leave an omitted alias out.

## 9.8. S10: A case on one line

Keep a case on the line of its patterns when written there if the invocation fits on that line under section 9.2, including the patterns and any trailing comment. Otherwise give the case a block. Keep a case that already has a block, including `else`.

## 9.9. S11. A decoder without a type argument

For `json.decode` and `yaml.decode`, leave an omitted type argument out. Keep every written type argument, including `[any]`. The same rule applies in a pipeline.

## 9.10. S12. A read-only process

Keep `exec.read` as written. Keep an explicit `readOnly: true` on `exec` in the properties. Both forms follow the ordinary rules for an invocation, including the treatment of the `target.` prefix in section 9.5.

## 9.11. A guard on the header

Keep the author's choice of a header guard or a `when:` property. A header guard follows the argument and binding, each if present. Put one space on each side of its `when`. Print comma-space before the first inline property after the condition. Count the whole header when measuring a line. Keep its comments with it.

## 9.12. S13: Properties before the owner

Keep each prefix property before its owner, in its place and order, at the indentation of the owner ([language.md](language.md), section 39.12). Never move a property between the prefixes and the line or the block of the owner.

- Write `@[`, the key and `]` with no space between them. A dotted key has no space around its dots. `on failure` has one space between its words. One space follows the colon.
- The value takes the form that the same property has in the block, by the rules of sections 6 to 8 and 9.3. A compact block of fields such as `@[policy]: timeout: 30s, attempts: 3` stays on the line under section 9.3, and a block below the line stays a block. Braces that would become a block with a comment line at its end stay braces (section 9.13).

```rcl
@[policy]: timeout: 30s, attempts: 3
@[on failure]:
    message "The build failed"
exec "make"
```

## 9.13. Braces and a block

Braces and a block of fields build the same value in every place where a value stands, and so do braces after a type and the typed block of that type ([language.md](language.md), sections 4.4 and 11.2). Where a block can stand, the canonical text has one form for fields over several lines: the block.

```rcl
values:
    web: Server {
        host: "localhost"
        port: 8080
    }
    labels: {
        tier: "web"
    }
    ports: map[int] {
        http: 80
    }
```

becomes

```rcl
values:
    web: Server:
        host: "localhost"
        port: 8080
    labels:
        tier: "web"
    ports: map[int]:
        http: 80
```

- The rule holds for braces with a field that section 6 writes over several lines: a line break follows the opening brace in the source, the braces hold a comment, or their line would be longer than 100 columns.
- Braces after a type become the typed block of that type: the type and a colon stay on the line of the key. Braces without a type become a block of fields: nothing follows the colon of the key on its line. The fields stand below the key as section 3 indents a block of fields: four spaces more than the line of the key, or than the key itself on the line of a dash. The braces and the commas go. A `forward` between the braces becomes a line of the block and does not change. The rules of section 9.3 for a block hold for the new block, so one shorthand field without a `forward` gets its value.
- A block can stand where the braces are the whole value after the colon of a key in a block, after `output:`, or after the `=` of a typed output: the places where the grammar has `Value`, also after a prefix property and after the patterns of a `match` value. It can also stand after `policy`, `args`, `using` and `outputs`, in a block, at the top of a file and as a prefix property: the places where the grammar has `FieldSet`. A key that takes an expression only, such as `title`, `when`, `key` and `sensitive`, keeps the braces.
- Everywhere else the braces stay, in the form of section 6: after a list dash; inside a line of properties, of fields, of bindings and of entries; inside another expression; as the primary argument; and as a default of a parameter or of a field.
- After a list dash the braces stay with a type and without one. No typed block stands there, because `- Server:` is a field. A block of fields could stand in the place of braces without a type, but the first key of an element never moves to the line of its dash: one rule holds for all braces, and a key behind a dash can look like a type ([language.md](language.md), section 11.3).
- Braces on one line stay on their line while it is at most 100 columns long (section 6).
- Braces without a field stay: a block has at least one field. Section 6 writes them as `{}`, or over several lines with their comment.
- Braces stay when a comment stands inside the value of a field and in no other brackets of that field, as after the `+` of `port: 1 +    # why`. The value goes on below the comment (section 6), and it can do so only between braces: in a block the line break would end the field. Each pair of braces is looked at by itself, so braces around these braces can still become a block.
- Braces that end a prefix property stay when the block in their place would end with a comment line. The next prefix or the owner stands on the line after the last line of a prefix property, and a comment line between them is an error ([language.md](language.md), section 3.6). Braces end a prefix property when their closing brace is its last token: they are its whole value, or they end a block below it, at any depth. The block would end with a comment line in three cases: a comment stands after the closing brace, a comment line is the last line between the braces, or the value of the last field is braces that would become such a block by the other rules of this section. In the last case the outer braces stay too, and with them all braces that they hold.
- The rule reads no types and needs no check. It looks only at whether a type stands before the braces. Braces after every written type become the typed block of that type, also after `map[...]`, and also after a type that takes no braces, such as `list[int]`, which the check rejects in both forms.
- The rule applies from the outside in, in one pass. Sections 9.2 and 9.3 decide first whether a line of properties, of fields or of bindings stays a line (section 9). When such a line becomes a block, its values stand in a block. When braces become a block, each of their fields is a field of a block, so braces that are the whole value of a field follow the same rule. A second pass changes nothing.
- A comment after the opening brace stays on its line, which is the line of the key. A comment line and a comment after a field keep their place. A comment after the closing brace becomes a line of its own after the last field, indented as the fields. If it starts with `##`, the empty line of section 5 follows it at once. The empty line also follows a `##` line that is the last line between the braces: the closing brace after it goes, and the next line of code stands at another indentation. So a second pass changes nothing.
- A block never becomes braces.

```rcl
values:
    web: Server {    # The public server.
        disk: Disk {
            size: 1
        }
        limits: Limits {max: 1}
    }    # Checked every night.
    servers:
        - Server {
            host: "db"
        }
        - {
            host: "cache"
        }
```

becomes

```rcl
values:
    web: Server:    # The public server.
        disk: Disk:
            size: 1
        limits: Limits {max: 1}
        # Checked every night.
    servers:
        - Server {
            host: "db"
        }
        - {
            host: "cache"
        }
```

The braces of `policy`, `args`, `using` and `outputs` follow the same rule. In the block of an invocation they become a block of fields, and on the line of its head they stay:

```rcl
exec "make test" as tests:
    policy: {
        attempts: 3
        delay: 5s
    }
    outputs: {report: result.text}
exec "make install", policy: {
    timeout: 5m
}
```

becomes

```rcl
exec "make test" as tests:
    policy:
        attempts: 3
        delay: 5s
    outputs: {report: result.text}
exec "make install", policy: {
    timeout: 5m
}
```

After a prefix property, the braces of the first two steps stay, and those of the third become a block:

```rcl
@[env]: {
    MODE: "test"
}    # Only for the tests.
exec "make test"

@[options]: {
    cache: {
        size: 10
        # In megabytes.
    }
}
deploy "web"

@[env]: {
    # Only for the build.
    MODE: "release"    # The default is "debug".
}
exec "make"
```

The third step becomes

```rcl
@[env]:
    # Only for the build.
    MODE: "release"    # The default is "debug".
exec "make"
```

# 10. Annotations

Keep every annotation in its place and order: before its owner at the indentation of the owner, at the start of the file for an annotation of the whole file, or in the place of its value ([language.md](language.md), chapter 40). An annotation of an element of a list block stands on a line of its own before the element, in the column of its dash.

The formatter needs no build target. It formats the owners that a target removes and the files that it excludes like every other source, and it keeps them ([language.md](language.md), section 40.5).

- Write `@`, the name and `(` with no space between them. The arguments take one of the two forms of section 6: on one line with a comma and a space between two arguments and no comma after the last, or one argument on each line with a comma after each, when a line break follows `(` in the source or the list holds a comment. No space stands inside a symbol.
- The selector of `@nolint` touches the `)` before it, and no space stands inside its brackets or around a `.`: `@nolint(hardcoded-path)[env.PATH]`.
- No space stands before the colon, and one space follows it. The payload follows the rules of expressions. A string literal keeps its text, also as an argument (section 7).
- An annotation without a payload, such as `@tags` and `@embed`, ends with its `)`. Keep its symbols in the order of the source.

```rcl
@build(os): ["linux", "darwin"]
@tags(install, upgrade)
@nolint(
    exec-prefer-native,
    hardcoded-path,
): "Upstream compatibility requirement"
exec "make install"
```
