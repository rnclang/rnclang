# Values in text templates

This document answers [#445](https://github.com/rnclang/rnclang/issues/445): whether a text template should escape the values that it inserts. It is a decision with its measurements. The rules come into `spec/` with the issues of section 1.

## 1. Result

- **No escaping by format or by context.** A template inserts a value as it is, also in HTML.
- **A line feed in a value is an error where other text stands on the line** of the insertion: [#484](https://github.com/rnclang/rnclang/issues/484). It needs no knowledge of a format, and it would have stopped 1 of 912 measured templates.
- **A lint rule for text templates that write JSON or YAML** points to `json`, `yaml` and structured templates: [#485](https://github.com/rnclang/rnclang/issues/485).
- The functions `escape.html` and `quote.sh` stay, and an author calls them where they are needed.

## 2. What was measured

The sample is that of [jinja2.md](jinja2.md), section 2: 2112 templates of 19 projects.

### Formats

| Format, by the name of the file | Files | Insertions |
|---|---|---|
| `.conf`, `.cfg`, `.cnf`, `.ini`, `.local`, or no extension | 982 | 9002 |
| YAML | 343 | 4330 |
| Units of systemd | 194 | 2690 |
| JSON | 192 | 1198 |
| Shell | 50 | 264 |
| HTML and XML | 12 | 57 |
| Others | 339 | 2313 |

HTML alone has 4 files.

### Places

| Place of the insertion | Share of 19 854 |
|---|---|
| Bare in a line, such as `User={{ user }}` | 53.8 % |
| In double quotes | 17.3 % |
| Through a filter for JSON or YAML | 10.6 % |
| Alone on its line | 9.3 % |
| A comment | 4.5 % |
| In single quotes | 4.0 % |
| Through `quote` | 0.4 % |

### Values

The 912 templates that Ansible could render were rendered again with a filter that records each value. The variables are the defaults of the roles and made-up facts, so these are the values that authors expect, and no attacks.

| Place | Values | With a line feed | With the quote around it |
|---|---|---|---|
| Bare in a line | 2340 | 2, both in one template | |
| In double quotes | 553 | 0 | 0 |
| In single quotes | 63 | 0 | 0 |
| Alone on its line | 430 | 18, in 8 templates | |

No value had a carriage return or another control character except the tab.

So authors do not expect a line feed inside of a line, and they do use it where the insertion stands alone. The one template that breaks the rule inserts a piece of PHP code.

## 3. Answers to the questions of the issue

1. **Who is the attacker?** Usually nobody. Values come from parameters, the inventory and the output of commands, and the usual problem is a character that the author did not think of. The most frequent one is the line feed at the end of `result.stdout`. An attack needs a value from outside, such as an HTTP answer or the name of a user from a form. The check of line feeds stops the part of both that adds a directive.
2. **Which formats are worth it?** Files with one directive in each line, by far. HTML and XML are 12 of 2112 files.
3. **What can be guaranteed?** That a value stays in its line. Nothing else: a value with a space, `#`, `;` or a quote can still change the meaning of the line. The specification says so where it describes the check.
4. **Is a check of the value enough?** For the line, yes, and it hardly costs anything: 2 of 2956 values. A check of quotes was measured too and would have stopped nothing, but it needs a format: in a shell script `"$(cat "file")"` is right.
5. **How does a template name its format?** It does not. Only the lint rule reads the name of the file, such as `config.json.rclt`.
6. **Sections and `render`.** `$[...]` stands alone on its line and takes texts with several lines, so nothing has to be told apart. The text of a section is checked when it is made.
7. **How is a text inserted on purpose as it is?** On a line of its own, with `$name` or `$[...]`. For the middle of a line the author builds the line in `values`, where interpolation does not change, and inserts it alone.
8. **What can `check` decide?** Whether other text stands on the line, because the text of the template is known. The value is known at run time, except for a literal.
9. **JSON and YAML.** The lint rule is enough. 25 % of the public templates write one of the two, because Ansible has no better way for a large document. Runcil has `json(value)`, `yaml(value)` and structured templates.
10. **Converted templates.** They get no escaping. The check holds for them too if #484 decides so. It gives an error and never other bytes.

## 4. The alternatives

| | Finds | Costs | Taken |
|---|---|---|---|
| Documentation only | Nothing by itself | Nothing | No |
| Lint rules only | Places, not values. Most insertions are bare in a line and would all be reported | Noise | Only for JSON and YAML |
| **A check of the values without formats** | A value that leaves its line | One rule | **Yes** |
| One function for each format | A part of the characters | A key for the format, a list of formats, and no answer for most configuration files, which have no escape for a line feed | No |
| By context, as `html/template` of Go | All of HTML | Parsers for HTML, CSS, JavaScript and URLs, and types such as `SafeHTML` | No: 4 files of 2112 |

If Runcil gets users who write HTML, escaping by context can still come, with a format that a template names. Nothing here stands in its way: a template without a format would stay as it is.
