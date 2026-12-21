# The canonical text

The formatter prints a Runcil source in one canonical text. This document defines that text. `runcil fmt` writes it ([tool.md](tool.md)), and the cases of the stage `syntax` with the key `formatted` test it. [conformance/syntax/format.yaml](../conformance/syntax/format.yaml) has at least one case for each rule.

The canonical text is normative: two conforming formatters print the same text for the same source.

# 1. Principles

1. The canonical text depends on the source alone. No setting, no file and no width of a terminal changes it.
2. The formatter needs the syntax only. It formats a file that does not pass the check. A file with a syntax error has no canonical text: the formatter reports the error and prints nothing for that file.
3. Formatting changes no meaning. The canonical text has the same syntax tree as the source once the short forms are turned into their canonical forms ([language.md](language.md), section 39.1). It has the same comments, in the same order.
4. A formatted text is not changed by formatting. Formatting the canonical text gives the same text, byte for byte.
5. The formatter changes white space, and it chooses between a short form and its canonical form where section 9 says so. It changes nothing else: no literal, no name, no key, and not the order of declarations, steps, properties, entries, elements and comments. A key keeps its quotes and its parentheses.

The rules below hold for a `.rcl` file. The formatter does not change a template file (`.rclt`): it is text with insertions ([language.md](language.md), section 22.6).

# 2. Lines and empty lines

- A line break is a line feed. A carriage return before a line feed is removed.
- A line has no spaces at its end. The text of a block literal is the exception (section 7).
- The file ends with one line feed. A file without code and without comments is empty.
- Empty lines at the start and at the end of the file are removed. Several empty lines in a row become one.
- One empty line stands between two declarations of different kinds. The kinds are: an import, a parameter, a record type, `resources`, a template, a test, `defaults` and a handler.
- One empty line stands between two steps that are both written as blocks in the canonical text. A step is written as a block when its head line opens a block: an invocation in the block form, a group and a `match` step. A caption is part of its step.
- Section 5 separates documentation blocks that a change in indentation would join to another block or to code.
- Everywhere else an empty line stays where the source has one, and the formatter adds none.

# 3. Indentation

- A block is indented by four spaces more than the line that opens it.
- An element of a list block is a `-`, one space and the element. A record element has its first field on the line of the `-`, and its other fields in the column of its first key ([language.md](language.md), section 11.3). A block that a field of the element opens is indented by four spaces more than the key of that field.
- A line that continues an expression, inside brackets or before a stage of a pipeline, is indented by the rules of sections 6 and 8.

# 4. Spaces within a line

- One space separates a word, a name or a literal from the next word, name or literal on the line: `exec "make" as build`, `import "std/apt" as apt`, `defaults for exec`, `type Server`, `match family as f`.
- One space follows a colon and a comma that do not end the line. No space stands before a colon or a comma.
- One space stands on each side of a binary operator: `=`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `+`, `-`, `*`, `/`, `%`, `??`, `|>`, `and`, `or`, `in`, `not in`, `is`, `has value`, and `if` and `else` of a conditional expression.
- One space follows `not`. No space follows a unary `-`: `-1`.
- No space stands after an opening bracket, before a closing bracket, before the opening bracket of a call, of an index, of type parameters and of type arguments, and on either side of a `.`. A list after a word, such as the primary argument in `exec ["ls"]`, follows the first rule.
- Keep the spelling of a map read. Both `labels.region` and `labels["region"]` keep their form.
- No space stands before the `?` of a nullable type or of an optional field: `a?: string?`.
- Inside a string literal nothing changes, also not in an insertion.

# 5. Comments

- A comment on its own line keeps its line. It is indented like the lines of its block.
- Its block is the innermost block that is open before the next line of code, or that this line opens, and whose column in the source is not greater than the column of the comment. A comment does not leave a block that the next line of code is in. After the last line of code, the next line is the end of the file, at column 1.
- A comment after code on the same line stays on that line. Four spaces stand between the code and the `#`.
- The text of a comment does not change, except the spaces at its end.
- Keep the attachment of documentation comments ([language.md](language.md#34-comments), section 3.4). Before the first line of code, leave a top-level `##` line at column 1 and give an indented `##` line exactly one space of indentation. An indented block there cannot become the file description or the help of the first declaration.
- After the first line of code, if a whole `##` line is immediately followed by code or another whole `##` line at a different indentation in the source, put an empty line between them. The usual rule for the block determines the indentation of the comment. A comment after code on the same line never starts a documentation block.

# 6. Brackets on several lines

A list in square brackets, and the arguments of a call in parentheses, take one of two forms. The source decides which.

- If a line break follows the opening bracket in the source, or the list holds a comment, the list is written on several lines. Each element stands on its own line, indented by four spaces more than the line of the opening bracket, with a comma after it, also after the last one. The closing bracket stands on its own line, in the column of the line of the opening bracket. A comment line between the elements keeps its place. A comment at the end of a line follows the element that stands before it. An empty line between two elements stays, as in section 2.
- Otherwise the list is written on one line. Line breaks between the brackets are removed, and so is a comma after the last element.
- Other brackets, such as parentheses around an expression, an index, type parameters and type arguments, are always written on one line.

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

The formatter first reads the source as its canonical form ([language.md](language.md), section 39.1). It then prints each construct by the rules below. These rules look at the syntax only, so a formatted text gives the same choices again (rule 4 of section 1).

A part of a block can stand on a line when it holds no comment, and its value is an expression that stands on one line in the canonical text: no block, no block literal, no list on several lines (section 6), and no pipeline on several lines (section 8). The length of a line counts its columns ([values.md](values.md), section 17), from column 1, with the comment at its end.

## 9.1. S1: Caption

A description that is a string literal in double or in single quotes is printed as a caption, on its own line before the head of the invocation, with the indentation of the head. A description that is another expression stays a property. A comment line between a caption and its invocation stays where it is.

## 9.2. S2: Properties on the line of the head

An invocation is printed on one line when all of these hold:

- It has at most three properties. `output` without a type counts. A description that is printed as a caption does not.
- Each property can stand on a line. `output` with a type cannot.
- The line is at most 100 columns long.

Otherwise the invocation is printed as a block, with one property on each line. The formatter never changes the order of properties, because arguments are evaluated in the order of the source.

## 9.3. Blocks of fields and `values` on a line

- A `values` block is printed on the line of `values` when it has one to three entries, each can stand on a line, and the line is at most 100 columns long.
- A nested block of fields, which is the value of a key in a block or of an argument, is printed on the line of its key when it has two or three entries, each can stand on a line, and the line is at most 100 columns long.
- A nested block of fields with one entry is printed as a dotted key where section 9.4 allows it.
- A nested block of fields with one entry whose key is in quotes or in parentheses has no dotted form. It is printed on the line of its key when the entry can stand on a line and the line is at most 100 columns long: `env: "PREFIX": "/opt/app"`.
- Any other block of fields with one entry is a block.
- A block that holds a comment line is printed as a block. So is every block that the rules above do not put on a line.

## 9.4. S3: Dotted keys

A key whose value is a block of fields with exactly one entry is printed as a dotted key `a.b` when all of these hold:

- Both keys are identifiers. A key in quotes or in parentheses, such as `"my.var"` or `(dir + "/bin")`, has no dotted form.
- A dotted key can stand at that place ([language.md](language.md), section 39.4): in a block of fields, among the properties of an invocation, or among the entries of `defaults`; not as a key of `values`.
- The block holds no comment.

The rule needs no types: a dotted key is nesting and nothing else, also in a map ([language.md](language.md), section 39.4). The rule applies again to the value of the entry, so a chain of such blocks is one key: `config.server.port: 22`. A typed construction and an element of a list are not such blocks. Several dotted keys with the same first part in the source become one block, which is printed by section 9.3.

## 9.5. S4: The prefix `target.`

`target.` is removed from the head of an invocation: `target.exec "uptime"` is printed `exec "uptime"`. `target` is the predeclared name of the current target, which a later part on sessions defines. The prefix changes nothing, so the canonical form has none.

## 9.6. S6, S7 and S9

`defaults`, one item where a list is expected, and the fields of an output read through the result are printed as they are written: the formatter does not move the entries of `defaults` into the invocations or back, and does not add or remove a list or `output`. The choice of S7 and S9 needs types, so the linter advises the short form, not the formatter.

The entries of `defaults` are printed by the rule of the properties of an invocation (section 9.2): on the line of `defaults` when there are at most three, each can stand on a line, and the line is at most 100 columns long. An entry whose value is a block of fields follows sections 9.3 and 9.4.

## 9.7. S8: The alias of an import

An alias that equals the default alias of the path ([language.md](language.md), section 39.7) is left out. Another alias stays.

## 9.8. S10: A case on one line

A case of a `match` step is printed on the line of its patterns when its body is one invocation that is printed on one line without a caption, the case holds no comment, and the line is at most 100 columns long. `else` keeps its block.

## 9.9. S11. A decoder without a type argument

For `json.decode` and `yaml.decode`, leave an omitted type argument out. Keep every written type argument, including `[any]`. The same rule applies in a pipeline.

## 9.10. S12. A read-only process

Keep `exec.read` as written. Keep an explicit `readOnly: true` on `exec` in the properties. Both forms follow the ordinary rules for an invocation, including the removal of the `target.` prefix.

## 9.11. A guard on the header

Keep the author's choice of a header guard or a `when:` property. A header guard follows the argument and binding, each if present. Put one space on each side of its `when`. The colon of any properties immediately follows the condition. Count the whole header when measuring a line. Keep its comments with it.
