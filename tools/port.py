#!/usr/bin/env python3
"""Move text of the GDX specification of godexer into this repository.

Runcil takes some text and some conformance cases of GDX over, renamed by
design/spec-review.md, sections 5.1, 5.2 and 6.1. This script makes every
such move, so that it can be repeated and reviewed as a diff of this script
instead of a diff of the text.

The source is a checkout of godexer. The script reads the files of the
commit GODEXER_COMMIT with "git show", so the state of the working tree of
the checkout does not matter.

A moved file is generated: change this script, not the file. Each change of
a moved file is one of these:

- RENAMES, applied to every moved file: codes, file names, extensions,
  names of operations.
- An edit of one file, in the function for that file: an exact replacement
  that must match a given number of times, or the removal of a part. An edit
  that no longer matches stops the script, so a change of the source cannot
  go unnoticed.
- Links. A link to a file of GDX becomes a link to the file that Runcil has
  in its place. If Runcil has no such file yet, or drops it, the link becomes
  its plain text. Run the script again when such a file is added.
- Codes of diagnostics. spec/diagnostics.yaml keeps only the codes that a
  Markdown file of spec/, std/ or conformance/ names, the files of this
  script included (design/spec-review.md, finding C10). Run the script
  again when a document names a code for the first time or no longer names
  one.

Usage:
    port.py --godexer DIR           write the moved files
    port.py --godexer DIR --check   change nothing; exit 1 if a file differs
    port.py --commit                print the commit of godexer that is read
"""

import argparse
import difflib
import posixpath
import re
import subprocess
import sys
from pathlib import Path

GODEXER_COMMIT = "b657d6f48129d320e0f95a787c2867bca2132a22"

ROOT = Path(__file__).resolve().parent.parent

# Where each file of the GDX specification goes. None: Runcil drops it.
PATHS = {
    "spec/README.md": "README.md",
    "spec/gdx.md": "spec/language.md",
    "spec/portability.md": "spec/values.md",
    "spec/command-line.md": "spec/tool.md",
    "spec/operations.md": "spec/operations.md",
    "spec/execution.md": "spec/execution.md",
    "spec/dry-run.md": "spec/dry-run.md",
    "spec/resume.md": "spec/resume.md",
    "spec/secrets.md": "spec/secrets.md",
    "spec/sessions.md": "spec/sessions.md",
    "spec/otlp.md": "spec/otlp.md",
    "spec/events.md": "spec/events.md",
    "spec/network.md": "spec/network.md",
    "spec/diagnostics.yaml": "spec/diagnostics.yaml",
    "spec/contracts/": "spec/contracts/",
    "spec/contracts/core.yaml": "spec/contracts/core.yaml",
    "spec/contracts/functions.yaml": "spec/contracts/functions.yaml",
    "spec/contracts/ssh.yaml": "spec/contracts/ssh.yaml",
    "spec/contracts/http.yaml": "spec/contracts/net.yaml",
    "spec/conformance/": "conformance/",
    "spec/conformance/README.md": "conformance/README.md",
    "spec/yaml.md": None,
    "spec/roadmap.md": None,
}

# Renames of design/spec-review.md, sections 5.1 and 5.2, in this order.
RENAMES = [
    (r"\bGDX(\d{4})\b", r"RCL\1"),
    (r"\bGDX(\d)xxx\b", r"RCL\1xxx"),
    (r"\bGDX_SECRET_", "RUNCIL_SECRET_"),
    (r"\bgdx_(\d+)\b", r"rcl_\1"),
    (r"\bquote\.gdx\b", "quote.rcl"),
    (r"\bgodexer\.yaml\b", "runcil.yaml"),
    (r"\bgdx\.md\b", "language.md"),
    (r"\bportability\.md\b", "values.md"),
    (r"\bcommand-line\.md\b", "tool.md"),
    (r"\bhttp\.yaml\b", "net.yaml"),
    (r"\.gdxt\b", ".rclt"),
    (r"\.gdx\b", ".rcl"),
    (r"^```gdx$", "```rcl"),
    (r"\bGDX\b", "Runcil"),
    (r"\bgodexer\b", "runcil"),
    (r"\bwritefile\b", "file"),
    (r"\breadfile\b", "fs.read"),
    (r"\bhttp\.download\b", "net.download"),
    (r"\bhttp\.upload\b", "net.upload"),
    # A secret is a string or bytes (secrets.md, section 1), and the setting
    # identity of ssh takes a string (contracts/ssh.yaml).
    (r"\bssh\.identity\b", "string"),
]

# Nothing of these names may be left in a moved file.
LEFTOVER = re.compile(r"GDX|gdx|godexer")

# The documents whose codes spec/diagnostics.yaml keeps; check_diagnostics.py
# reads the same ones.
DOCUMENTS = ("spec", "std", "conformance")
CODE_USE = re.compile(r"\bRCL\d{4}\b")
CODE_ENTRY = re.compile(r"^(RCL\d{4}):$")

LINK = re.compile(r"\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)\s]+)\)")
FENCE = re.compile(r"^(```|~~~)")
CODE = re.compile(r"(`+)(?:(?!\1).)+?\1")


def outside_code(text, function):
    """Apply function to the parts of Markdown text that are not code."""
    out = []
    fence = False
    for line in text.splitlines(keepends=True):
        if FENCE.match(line):
            fence = not fence
            out.append(line)
        elif fence:
            out.append(line)
        else:
            parts = []
            last = 0
            for match in CODE.finditer(line):
                parts.append(function(line[last:match.start()]))
                parts.append(match.group(0))
                last = match.end()
            parts.append(function(line[last:]))
            out.append("".join(parts))
    return "".join(out)


class PortError(Exception):
    """An edit no longer matches its source."""


COLLECTOR_CASES = """\
A case with `collector` has `--otlp` in `options` ([otlp.md](../otlp.md)). The harness starts a \
collector on a free port of `127.0.0.1`, which takes OTLP over HTTP as JSON, and gives the \
program the variables `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_PROTOCOL` and no \
other one that OpenTelemetry defines. `collector` has these keys:

| Key | Meaning |
|---|---|
| `root` | The root span: all spans of the run as a tree |
| `logs` | The log records in the order of their times |
| `answer` | The HTTP status that the collector answers to every request. Without it, 200 |

A span has `name`, and can have `attributes`, `error`, `message`, `events` and `children`:

- `attributes` maps names to values: a string, an integer, a boolean, or a list of strings. One that is `null` must be absent. One that the case does not have is not compared.
- `error` is the code of the failure of a span with the status `Error`: its attribute `error.type`. A span without the key must have neither. `message` is the message of the status, if the case compares it.
- `events` lists all events of the span in their order, each with `name` and `attributes`.
- `children` lists all spans whose parent it is, in the order of their positions in the source, then of `runcil.index`, and then of their start. A span without the key must have none.

A log record has `severity`, the number, `body`, `span`, the name of its span, and can have `attributes`. The records with the attribute `log.iostream` are compared after their pieces are joined, as the events `output` are: the records of one stream of one span count as one, at the place of the first, whose `body` holds their texts in their order. If a span has records of both streams, that of `stdout` comes first.

A case with `collector` can leave out `calls`. They are then not compared.

The harness also checks that every id is valid, that all spans and log records have the trace of the root, that a span lies in the time of its parent, and that no request holds the value of a secret of the case.
"""


def replace(text, old, new, count=1):
    """Replace old with new; old must occur exactly count times."""
    found = text.count(old)
    if found != count:
        raise PortError(f"expected {count} of {old!r}, found {found}")
    return text.replace(old, new)


def cut(text, start, end):
    """Remove the text from start up to end; end stays."""
    i = text.find(start)
    if i < 0 or text.find(start, i + 1) >= 0:
        raise PortError(f"the start must occur once: {start!r}")
    j = text.find(end, i + len(start))
    if j < 0:
        raise PortError(f"no end after the start: {end!r}")
    return text[:i] + text[j:]


def between(text, start, end):
    """The text from start up to end, without end."""
    i = text.find(start)
    if i < 0 or text.find(start, i + 1) >= 0:
        raise PortError(f"the start must occur once: {start!r}")
    j = text.find(end, i + len(start))
    if j < 0:
        raise PortError(f"no end after the start: {end!r}")
    return text[i:j]


def runcil_path(gdx_path):
    """The path in this repository for a path of godexer, or None."""
    if gdx_path in PATHS:
        return PATHS[gdx_path]
    for prefix in ("spec/conformance/", "spec/contracts/"):
        if gdx_path.startswith(prefix):
            return PATHS[prefix] + gdx_path[len(prefix):]
    return None


def relink(text, source, destination):
    """Point the relative links of text from source in godexer to the
    files of Runcil, as seen from destination in this repository."""

    def one(match):
        label, target = match.group(1), match.group(2)
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
            return match.group(0)
        path, sep, anchor = target.partition("#")
        gdx = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
        if path.endswith("/"):
            gdx += "/"
        new = runcil_path(gdx)
        if new is None or anchor or not (new in WRITTEN or (ROOT / new).exists()):
            return label
        rel = posixpath.relpath(new, posixpath.dirname(destination) or ".")
        if new.endswith("/"):
            rel += "/"
        return f"[{label}]({rel})"

    return outside_code(text, lambda part: LINK.sub(one, part))


def rebase(text, source, other):
    """Point the relative links of text from source in godexer as if the
    text stood in the file other of godexer."""

    def one(match):
        label, target = match.group(1), match.group(2)
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("#"):
            return match.group(0)
        path, sep, anchor = target.partition("#")
        gdx = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
        rel = posixpath.relpath(gdx, posixpath.dirname(other))
        return f"[{label}]({rel}{sep}{anchor})"

    return outside_code(text, lambda part: LINK.sub(one, part))


def named_codes(written):
    """The codes that the documents name. A file that this script writes is
    read from written, every other one from the checkout."""
    texts = {}
    for top in DOCUMENTS:
        for path in (ROOT / top).rglob("*.md"):
            texts[path.relative_to(ROOT).as_posix()] = path.read_text(encoding="utf-8")
    for destination, text in written.items():
        if destination.endswith(".md") and destination.split("/")[0] in DOCUMENTS:
            texts[destination] = text
    return {match.group(0) for text in texts.values() for match in CODE_USE.finditer(text)}


def keep_named(text, named):
    """Remove from diagnostics.yaml every entry whose code is not in named.
    An entry runs from its code up to and including the empty line after it."""
    out = []
    skip = False
    for line in text.splitlines(keepends=True):
        entry = CODE_ENTRY.match(line.rstrip("\n"))
        if entry and entry.group(1) not in named:
            skip = True
        if not skip:
            out.append(line)
        elif not line.strip():
            skip = False
    return "".join(out)


def rename(text):
    for pattern, new in RENAMES:
        text = re.sub(pattern, new, text, flags=re.MULTILINE)
    return text


def header(destination):
    note = "Generated by tools/port.py. Change the script, not this file."
    if destination.endswith(".md"):
        return f"<!-- {note} -->\n\n"
    return f"# {note}\n\n"


# ---------------------------------------------------------------------------
# Edits of single files. Each gets the text of godexer and returns the text
# before the renames.

def edit_values(text, read):
    text = replace(text, "# GDX portability rules\n", "# Values\n")
    text = replace(text, "It belongs to [gdx.md](gdx.md), Version 2, Draft 3.",
                   "It belongs to [gdx.md](gdx.md), language version 1.")
    # Only design/ names an implementation language of Runcil.
    text = replace(text, "or as bytes (Go, Rust)", "or as bytes (Go, C)")
    # Nested counted repetitions are limited as in RE2.
    text = replace(
        text,
        "`n` and `m` are at most 1000, and `n` is not greater than `m` |\n",
        "`n` and `m` are at most 1000, and `n` is not greater than `m`. "
        "When counted repetitions are nested, the product of their counts is at most 1000, "
        "as in RE2: the count of `{n,m}` is `m`, and that of `{n}` and `{n,}` is `n` |\n",
    )
    # A year 0000 is accepted when the instant after the offset is in range.
    text = replace(
        text,
        "- The offset is 00:00 to 23:59. `-00:00` means the same as `+00:00`.\n",
        "- The offset is 00:00 to 23:59. `-00:00` means the same as `+00:00`.\n"
        "- The year is 0000 to 9999. The instant after the offset is applied must be in the range: "
        "`0000-12-31T23:00:00-02:00` is accepted and means `0001-01-01T01:00:00Z`; "
        "`0000-12-31T23:00:00Z` is not accepted.\n",
    )
    # Bytes have one base64 form.
    text = replace(
        text,
        "with padding and without line breaks.\n",
        "with padding and without line breaks. A base64 text whose padding bits are not zero "
        "is not accepted (RFC 4648, section 3.5), so that bytes have one base64 form.\n",
    )
    # Functions that Runcil adds (design/spec-review.md, section 5.4).
    text = replace(
        text,
        "| `flatten` | Joins the lists of a list of lists. It removes one level |\n",
        "| `flatten` | Joins the lists of a list of lists. It removes one level |\n"
        "| `concat` | Joins two or more lists of one element type: the elements of each list, "
        "in the order of the arguments |\n",
    )
    text = replace(text, "---\n\n# 16. Typed values in data files\n",
                   ENCODINGS + "\n---\n\n# 16. Typed values in data files\n")
    # The record of a run holds no results, so it has no value that it does
    # not keep (tool.md, section "The record of a run").
    text = replace(text, "| A sensitive value; in the record of a run, also a value that the record does "
                   "not hold (command-line.md, \"History\") |", "| A sensitive value |")
    # The limits of a field, such as port of Host (rnclang/rnclang#371).
    text = replace(
        text,
        "- A `null` blocks the default. It is an error for a field that is not nullable.\n\n"
        "A value that does not fit is the error",
        "- A `null` blocks the default. It is an error for a field that is not nullable.\n"
        "- A field of a record type of the prelude can have limits in its contract "
        "([contracts/README.md](contracts/README.md), section \"Types\"), such as `port` of `Host`, "
        "from 1 to 65535. A value outside them does not fit.\n\n"
        "A value that does not fit is the error")
    # What a check computes from a small source has a limit (section 18).
    text = replace(
        text,
        "| Size of a string, a list or a map | What the memory allows | `GDX4012` |\n",
        "| Size of a string, a list or a map | What the memory allows | `GDX4012` |\n"
        "| Size of the values that a check computes in the constant expressions of a project, "
        "together | 16 MiB (16,777,216 bytes) | `GDX4012` |\n"
        "| Number of record types that a check makes from the generic types of a project | 1,000 "
        "| `GDX4012` |\n",
    )
    text = replace(
        text,
        "a file above a limit that a person set is `GDX2107` as well.\n",
        "a file above a limit that a person set is `GDX2107` as well.\n"
        "\n"
        "A check runs nothing, so tools use it on sources of others. Its two limits keep a small "
        "source from taking the time and the memory of a machine. The size of a value is the "
        "number of bytes of its text or its bytes. A list, a map and a record have 32 bytes for "
        "each element and the sizes of the elements. A literal is not computed and does not "
        "count. The limits hold only for a check: a program computes a value of any size that "
        "the memory allows.\n",
    )
    return text


ENCODINGS = """\
## 15.3. Encodings and digests

| Function | Result |
|---|---|
| `base64.encode(data)` | The base64 form of section 7: the alphabet of RFC 4648, section 4, with padding and without line breaks |
| `base64.decode(text)` | The bytes whose base64 form is the text |
| `hex.encode(data)` | Two hexadecimal digits for each byte, in lower case |
| `hex.decode(text)` | The bytes that the text gives, read as two hexadecimal digits for each byte. Digits in upper and in lower case are accepted |
| `sha256(data)` | The SHA-256 digest of FIPS 180-4, as `hex.encode` writes it: 64 hexadecimal digits in lower case. For a `string`, the digest of its UTF-8 encoding |

`base64.decode` accepts only the form that `base64.encode` writes. Every other text is the error `RCL4006`, for example a text with white space or a line break, with a character of the alphabet for URLs (RFC 4648, section 5), without its padding, or with padding bits that are not zero.

`hex.decode` of a text with an odd number of characters, or with a character that is not a hexadecimal digit, is the error `RCL4006`. White space and a prefix `0x` are such characters.

Empty bytes give the empty text, and the empty text gives empty bytes.

| Expression | Result |
|---|---|
| `base64.encode(convert[bytes]("fo"))` | `"Zm8="` |
| `hex.encode(convert[bytes]("é"))` | `"c3a9"` |
| `convert[string](hex.decode("C3A9"))` | `"é"` |
| `sha256("abc")` | `"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"` |
"""


def edit_diagnostics(text, read):
    # A value cannot add a line to a template (language.md, section 22.1).
    text = replace(
        text,
        "# ---------------------------------------------------------------------------\n"
        "# Execution of operations\n",
        "GDX4014:\n"
        "  name: LineBreakInValue\n"
        "  title: >-\n"
        "    A value with a line break is inserted into a line of a template that has\n"
        "    other text\n"
        "  at: the dollar sign of the insertion\n"
        "\n"
        "# ---------------------------------------------------------------------------\n"
        "# Execution of operations\n",
    )
    # A value constructor can require indentation without a final colon.
    text = replace(
        text,
        "    unexpected indentation; or the end of the line that should open a block\n",
        "    unexpected indentation; or the end of a logical line that requires a block\n",
    )
    # A default can now supply a parameter type (language.md, section 6.1).
    text = replace(
        text,
        "    the innermost expression whose own type is unknown: the empty list, or\n"
        "    the name of the function whose type parameter nothing determines\n",
        "    the innermost unresolved expression, such as an empty list, empty\n"
        "    braces, a null default or the name of a function with an unknown type\n"
        "    argument. For a cycle of inferred types, the first parameter name in\n"
        "    the cycle\n",
    )
    # A prefix line without its owner has no name and no word (language.md,
    # section 3.6). A block that the build target leaves empty has no part
    # to point at (language.md, section 40.5).
    text = replace(
        text,
        '    the name of the construct, or its first word if it has no name; for a limit\n'
        '    without "each", the value of the limit\n',
        '    the name of the construct, or its first word if it has no name; for a\n'
        '    annotation or a prefix property that its owner does not follow directly,\n'
        '    its "@"; for a limit without "each", the value of the limit; for a block\n'
        '    that the build target leaves empty, the first token of the line that\n'
        '    opens it; for a blank reason of @nolint, the string\n',
    )
    # A check limits the instances of generic types (values.md, section 18).
    text = replace(
        text,
        "  title: A value or a computation exceeds a limit of the implementation\n"
        "  at: the operator or the name of the function\n",
        "  title: A value or a computation exceeds a limit of the implementation\n"
        "  at: >-\n"
        "    the operator or the name of the function; for too many record types from\n"
        "    generic types, the name of the generic type in the reference that the\n"
        "    check cannot expand. A reference inside a generic type belongs to the one\n"
        "    that expands this type\n",
    )
    # The definition of an annotation says where it stands and what it takes
    # (language.md, section 40.2; rnclang/rnclang#468).
    text = replace(
        text,
        "  title: A reserved word is used as a name\n"
        "  at: the word\n",
        "  title: A reserved word is used as a name\n"
        "  at: the word\n"
        "\n"
        "GDX1206:\n"
        "  name: WrongAnnotation\n"
        "  title: >-\n"
        "    An annotation is unknown, stands in a place or before an owner that its\n"
        "    definition does not name, or has other parts than its definition\n"
        "  at: >-\n"
        "    the first word of its name; for an argument, a selector or a payload\n"
        "    that the definition does not have, the first token of it\n",
    )
    # Target selection (language.md, chapter 40) excludes files and checks
    # the values of a condition. A package with code that is not Runcil needs
    # allow.native (project.md, section 2.2): RCL2108 was taken, so it is 2109.
    text = replace(
        text,
        "    limit of the implementation\n"
        "  at: the path\n",
        "    limit of the implementation\n"
        "  at: the path\n"
        "\n"
        "GDX2108:\n"
        "  name: ExcludedFile\n"
        "  title: >-\n"
        "    The annotations @unit.build of the entry file, or of a file that a kept\n"
        "    import names, exclude it from the build target\n"
        "  at: >-\n"
        "    the path of the import; for the entry file, the \"@\" of its first\n"
        "    annotation @unit.build whose condition is false\n"
        "\n"
        "GDX2109:\n"
        "  name: PackageNotAllowed\n"
        "  title: >-\n"
        "    A package has code that is not Runcil, and allow.native of runcil.yaml\n"
        "    does not name it\n"
        "  at: the path of the import\n"
        "\n"
        "GDX2110:\n"
        "  name: NotConverted\n"
        "  title: >-\n"
        "    A file of Ansible that an import or a command names, or a place of it,\n"
        "    has no form in this language\n"
        "  at: >-\n"
        "    the first column of the line in the file of Ansible; for a YAML file\n"
        "    that is not a list of tasks, the path of the import\n"
        "\n"
        "GDX2111:\n"
        "  name: ToolVersion\n"
        "  title: The project does not accept the version of the tool\n"
        "  at: the value of the key tool in runcil.yaml\n",
    )
    text = replace(
        text,
        "  title: A literal is outside the range of its type\n",
        "  title: >-\n"
        "    A literal is outside the range of its type, or a string that a condition\n"
        "    of a build target compares with a field of the target is not a value of\n"
        "    the field\n",
    )
    text = replace(
        text,
        "# GDX6xxx  external data\n",
        "# GDX6xxx  external data\n"
        "# GDX7xxx  advice: reported by a linter, never an error\n"
        "#\n"
        "# The ranges 3xxx, 8xxx and 9xxx are not used.\n"
        "#\n"
        "# The check, not the parser, reports GDX1204 for an interpolated key of\n"
        "# a record block, because only the expected type says whether the block\n"
        "# is a map (language.md, section 11.2).\n"
        "#\n"
        "# A block below a type without a colon is GDX1002, at the first character\n"
        "# of the block: below the type of a typed block (language.md, section 4.4)\n"
        "# and below the type of a session (section 25.2). A message can name the\n"
        "# colon.\n",
    )
    # An argument that only a module of std/ can bind, such as code of fail,
    # is unknown elsewhere (operations.md, section 5).
    text = replace(
        text,
        "    A contract has no argument, property or policy with this name; also a\n"
        "    name in \"only\" of a forward that the receiver does not declare\n",
        "    A contract has no argument, property or policy with this name; also a\n"
        "    name in \"only\" of a forward that the receiver does not declare, and an\n"
        "    argument that only a module of std/ can bind, outside such a module\n",
    )
    # A bare map key is literal (design/spec-review.md, section 5.2).
    # An interpolated key can still equal another key at run time.
    text = replace(
        text,
        "  title: >-\n"
        "    A string that must be known before execution contains an interpolation: a\n"
        "    path, a key, the name of a test or a pattern of a match\n"
        "  at: the string\n",
        "  title: >-\n"
        "    A string that must be known before execution contains an interpolation:\n"
        "    a path, a key that names a field, the name of a test, a pattern of a\n"
        "    match, a string of a condition of a build target or the reason of a lint\n"
        "    annotation\n"
        "  at: the string\n",
    )
    # A lint annotation names registered rules and properties of its owner
    # (language.md, section 40.6).
    text = replace(
        text,
        "    where a value is needed, or it is the type \"Output\" inside its own module\n"
        "  at: the name\n",
        "    where a value is needed, or it is the type \"Output\" inside its own module\n"
        "  at: the name\n"
        "\n"
        "GDX2010:\n"
        "  name: InvalidSuppression\n"
        "  title: >-\n"
        "    An annotation @nolint names a lint rule that is not registered, or the rule\n"
        "    unused-nolint, or selects a property that its owner does not have\n"
        "  at: >-\n"
        "    the symbol of the rule; for a selector, the first part of the path that\n"
        "    the owner does not have\n"
        "\n"
        # Tags (language.md, section 40.8; execution.md, section 11.5).
        "GDX2011:\n"
        "  name: InvalidTag\n"
        "  title: >-\n"
        "    An annotation @tags or @unit.tags holds a reserved name, or @tags stands\n"
        "    before a step of a hook or of a handler\n"
        "  at: >-\n"
        "    the symbol; for a step of a hook or of a handler, the word \"tags\"\n"
        "\n"
        "GDX2012:\n"
        "  name: UnselectedRead\n"
        "  title: >-\n"
        "    A step that a run performs reads a step that the selection of the run\n"
        "    leaves out\n"
        "  at: >-\n"
        "    the name where the chain of reads starts: in an expression of the step\n"
        "    that the run performs, of a step of its hooks or handlers, or of a\n"
        "    setting of a session that it uses\n"
        "\n"
        "GDX2013:\n"
        "  name: LateNotification\n"
        "  title: >-\n"
        "    A handler notifies itself, or a handler of its scope that is declared\n"
        "    before it and has run by then\n"
        "  at: the name of the handler in notify\n",
    )
    text = replace(
        text,
        "  title: A computed map has two entries with the same key\n"
        "  at: the word \"collect\"\n",
        "  title: A computed map has two entries with the same key\n"
        "  at: the word \"collect\", or the second of two equal keys of a block\n",
    )
    text = replace(
        text,
        "# structured error of the operation, not with a GDX code.\n",
        "# structured error of the operation, not with a GDX code.\n"
        "#\n"
        "# A code is listed only if a document of spec/, std/ or conformance/ names\n"
        "# it. The codes that the source of this file defines and no document names\n"
        "# yet are left out until one does, and their numbers keep their meaning.\n",
    )
    # The YAML form, slots and traits are not part of Runcil
    # (design/spec-review.md, section 5.3). Their numbers stay free.
    text = cut(text, "# ---------------------------------------------------------------------------\n"
                     "# The YAML form", "# ---------------------------------------------------------------------------\n"
                                         "# Checking: names")
    text = cut(text, "GDX2207:\n", "GDX2208:\n")
    text = cut(text, "GDX2209:\n", "# ---------------------------------------------------------------------------\n"
                                   "# Checking: types")
    # Runcil has packages and no extension declaration
    # (design/spec-review.md, section 5.6). The number stays.
    text = replace(
        text,
        "  name: ExtensionNotAvailable\n"
        "  title: An extension is not available\n"
        "  at: the name of the extension in its declaration\n",
        "  name: PackageNotAvailable\n"
        "  title: A package is not available\n"
        "  at: the path of the import\n",
    )
    # No policy needs a capability any more (design/spec-review.md, section
    # 5.7), and a group has policies (finding C13).
    text = replace(
        text,
        "  title: >-\n"
        "    An operation does not have the capability that a policy needs, or a\n"
        "    module invocation has a policy that only an operation can have\n",
        "  title: >-\n"
        "    A group or a module invocation has a policy that only an operation can\n"
        "    have\n",
    )
    text = replace(text, "parameters, record types, traits, templates, handlers or modules",
                   "parameters, record types, templates, operations of a file or modules")
    # An operation that a file declares is closed (language.md, section 13.17).
    text = replace(
        text,
        "    a template or its test, it is a value or a section of a template in the\n"
        "    default of a parameter of that template, it is the alias of a module\n"
        "    where a value is needed, or it is the type \"Output\" inside its own module\n",
        "    a template, its test or an operation that the file declares, it is a\n"
        "    value or a section of a template in the default of a parameter of that\n"
        "    template, it is the alias of a module or a declared operation where a\n"
        "    value is needed, or it is the type \"Output\" inside its own module\n",
    )
    text = replace(text, "at: the head of the invocation, or the target of the include",
                   "at: the head of the invocation")
    text = replace(text, "title: An argument, a field of a block or a slot is bound twice",
                   "title: An argument or a field of a block is bound twice")
    # A marker needs a parameter of its type (language.md, section 6.7).
    text = replace(
        text,
        "    An expression does not have the type that its place requires, or parts\n"
        "    that must agree have no common type\n",
        "    An expression does not have the type that its place requires, parts that\n"
        "    must agree have no common type, or a parameter does not have the type\n"
        "    that its marker needs\n",
    )
    text = replace(
        text,
        "    template with a text whose declared result is not a string, the type\n"
        "    after \"returns\"\n",
        "    template with a text whose declared result is not a string, the type\n"
        "    after \"returns\"; for a marker of a parameter of another type, the\n"
        "    marker; for braces after a type that is neither a record type nor a\n"
        "    map type, and for a typed block of a type that its block does not fit,\n"
        "    the type\n",
    )
    # A value with its type is a typed record (language.md, section 4.4). Empty
    # braces have no key (section 11.2), and a test names its template (section
    # 22.8).
    text = replace(
        text,
        "    the name of the function; the head of the invocation; the type of a typed\n"
        "    construction; or the first key of a block of fields without a type\n",
        "    the name of the function; the head of the invocation; the name of the\n"
        "    template of a test; the type of a typed record; the first key of a block\n"
        "    of fields or of braces without a type; or the opening brace of empty\n"
        "    braces without a type\n",
    )
    # Options with hyphens can collide (tool.md, section "Options").
    text = replace(
        text,
        "  at: the first name or call that is not constant\n",
        "  at: the first name or call that is not constant\n"
        "\n"
        "GDX2210:\n"
        "  name: OptionCollision\n"
        "  title: >-\n"
        "    Two parameters of the entry scenario have the same option, the option of\n"
        "    a parameter is an option of a program, or the name of a parameter gives\n"
        "    no valid option: it starts or ends with \"_\", or holds \"__\"\n"
        "  at: >-\n"
        "    the name of the second parameter; for the other causes, the name of the\n"
        "    parameter\n"
        "\n"
        "GDX2211:\n"
        "  name: AmbiguousInventory\n"
        "  title: The entry scenario has a second parameter of the type Inventory\n"
        "  at: the name of the second parameter\n",
    )
    # A session has the profile of the system of its machine (sessions.md,
    # section 1.3).
    text = replace(
        text,
        "    The engine or the compilation target does not provide an operation, a\n"
        "    session type or a feature that the scenario uses\n",
        "    The engine, the compilation target or the system of a session does not\n"
        "    provide an operation, a session type or a feature that the scenario uses\n",
    )
    # A machine that does not forward a connection (design/runtime.md,
    # section 4.4). A server has no key that is trusted: sftp is gone
    # (network.md, section 4.1). A machine whose system is not that of the
    # profile of its session (sessions.md, section 4.2).
    text = replace(text, "  title: The certificate or the key of a server is not trusted\n",
                   "  title: The certificate of a server is not trusted\n")
    text = replace(
        text,
        "  title: The machine refused to run the operation as another user\n"
        "  at: the operation\n",
        "  title: The machine refused to run the operation as another user\n"
        "  at: the operation\n"
        "\n"
        "RCL5306:\n"
        "  name: ForwardingRefused\n"
        "  title: The machine does not allow a connection through its session\n"
        "  at: the operation\n"
        "\n"
        "RCL5307:\n"
        "  name: SystemMismatch\n"
        "  title: >-\n"
        "    The operating system of the machine of a session is not that of the\n"
        "    profile of the session, or the machine does not name its system\n"
        "  at: the operation\n",
    )
    # validate of file (design/spec-review.md, section 5.7).
    text = replace(
        text,
        "  title: The content of a file, or a file name, is not valid UTF-8\n"
        "  at: the operation\n",
        "  title: The content of a file, or a file name, is not valid UTF-8\n"
        "  at: the operation\n"
        "\n"
        "GDX5206:\n"
        "  name: ValidationFailed\n"
        "  title: >-\n"
        "    The command of \"validate\" did not accept a new file, or could not be\n"
        "    run; the file did not take the place of the target\n"
        "  at: the operation\n",
    )
    # A prompt without a terminal (design/spec-review.md, section 5.4).
    text = replace(
        text,
        "    memory\n"
        "  at: the operation\n",
        "    memory\n"
        "  at: the operation\n"
        "\n"
        "GDX5009:\n"
        "  name: NoTerminal\n"
        "  title: >-\n"
        "    A prompt found no terminal to ask on, and has no default\n"
        "  at: the operation\n"
        "\n"
        "GDX5010:\n"
        "  name: RestartNeeded\n"
        "  title: >-\n"
        "    The machine of the program has to be restarted before the scenario\n"
        "    can go on\n"
        "  at: the operation\n",
    )
    text += (
        "\n"
        "# ---------------------------------------------------------------------------\n"
        "# Advice\n"
        "#\n"
        "# A linter reports advice with a code of the range GDX7xxx. Advice is not\n"
        "# an error: a source with advice is accepted, and a tool need not report\n"
        "# it. An advice code has the key rule, the name of its lint rule, which\n"
        "# @nolint names (language.md, section 40.6). language.md, section 40.7,\n"
        "# defines the rules and what their advice is about.\n"
        "\n"
        + ADVICE_CODES +
        "GDX7016:\n"
        "  name: UnusedSuppression\n"
        "  title: An entry of @nolint matches no advice of its rule about its owner\n"
        "  at: the symbol of the rule in the annotation\n"
        "  rule: unused-nolint\n"
        "\n"
        "GDX7017:\n"
        "  name: SuspiciousReadOnly\n"
        "  title: >-\n"
        "    A process that is declared read-only runs a known action that changes a\n"
        "    machine\n"
        "  at: >-\n"
        "    the value of readOnly, or the word read of exec.read; for probe and for\n"
        "    readOnly from defaults, the head of the invocation\n"
        "  rule: suspicious-read-only\n"
        "\n"
        "GDX7018:\n"
        "  name: MisleadingTypeReference\n"
        "  title: >-\n"
        "    A name that a person can take for a reference to a type in scope: a\n"
        "    name alone that reads a value with the name of a type, or a key with\n"
        "    the name of a type after a list dash or first on the line of another\n"
        "    key. The source has one reading, and the check accepts it\n"
        "  at: the name\n"
        "  rule: misleading-type-reference\n"
        "\n"
        "GDX7019:\n"
        "  name: HidesPreludeName\n"
        "  title: >-\n"
        "    A declaration of the file hides a name that the prelude gives: a\n"
        "    record type, the first name of an operation, or the name of a\n"
        "    session type. The declaration is valid, and the name means what the\n"
        "    file declares\n"
        "  at: the declared name, or the path of an import without an alias\n"
        "  rule: hides-prelude-name\n"
        "\n"
        "GDX7020:\n"
        "  name: UnencodedInsertion\n"
        "  title: >-\n"
        "    A template file of JSON or YAML inserts a string without json or\n"
        "    yaml. A quote, a colon or a number sign in the string changes the\n"
        "    document or breaks it\n"
        "  at: the path after source\n"
        "  rule: unencoded-insertion\n"
        "\n"
        "GDX7021:\n"
        "  name: PromptWithoutDefault\n"
        "  title: >-\n"
        "    A prompt has no default, so the scenario needs a person at a\n"
        "    terminal\n"
        "  at: the operation\n"
        "  rule: prompt-without-default\n"
        "  level: \"off\"\n"
        "\n"
        "GDX7022:\n"
        "  name: UnguardedReboot\n"
        "  title: >-\n"
        "    Nothing in the file keeps a reboot from every run\n"
        "  at: the operation\n"
        "  rule: unguarded-reboot\n"
        "\n"
        "GDX7023:\n"
        "  name: NotifyOrder\n"
        "  title: >-\n"
        "    A list after notify names handlers in another order than the one in\n"
        "    which they run\n"
        "  at: the first name that runs before one in front of it\n"
        "  rule: notify-order\n"
        "\n"
        "GDX7024:\n"
        "  name: OctalFileMode\n"
        "  title: The file permissions are a decimal integer literal\n"
        "  at: the first digit of the literal\n"
        "  rule: octal-file-mode\n"
    )
    # A shell can evaluate the text of a value, so only an int stands in such
    # a place (language.md, section 12.11).
    text = replace(
        text,
        "    list that is not a word by itself, an insertion directly after a\n"
        "    backslash or after a here-document operator of a script, or $[...]\n",
        "    list that is not a word by itself, an insertion directly after a\n"
        "    backslash or after a here-document operator of a script, an insertion\n"
        "    that is not an int in a place of a script whose text a shell\n"
        "    evaluates, such as $((...)), or $[...]\n",
    )
    return text


# The advice codes of design/architecture.md, section 9, with the names of
# their rules (language.md, section 40.7).
ADVICE_CODES = """\
GDX7001:
  name: MissingTitle
  title: A step that can change a machine has no title
  at: the head of the invocation
  rule: missing-title

GDX7002:
  name: ShellInExec
  title: exec runs a shell with -c; sh runs a script
  at: the head of the invocation
  rule: shell-in-exec

GDX7003:
  name: NeedlessShell
  title: A script of sh uses nothing of a shell; exec runs the program
  at: the head of the invocation
  rule: needless-shell

GDX7004:
  name: ProcessForOperation
  title: A process does the work of an operation
  at: the head of the invocation
  rule: process-for-operation

GDX7005:
  name: UnusedName
  title: A value, a result or an import is never used
  at: >-
    the name of the value or of the result, or the alias of the import; for
    an import without "as", its path
  rule: unused

GDX7006:
  name: IgnoredFailure
  title: A step tolerates failure, and nothing reads its result
  at: the value of allowFail
  rule: ignored-failure

GDX7007:
  name: ExposedSecret
  title: >-
    expose puts a sensitive value into the arguments of a process or into a
    script
  at: the name expose of the call
  rule: exposed-secret

GDX7008:
  name: UntrimmedOutput
  title: stdout is compared with == or !=; text has no white space at its end
  at: the first token of the operand that reads stdout
  rule: untrimmed-stdout

GDX7009:
  name: ShortFormAvailable
  title: >-
    A short form is available that the formatter cannot choose: defaults
    (S6), one item where a list is expected (S7), or a field of an output read
    through the result (S9)
  at: >-
    for S6, the value of the argument in the first of the steps; for S7, the
    opening bracket of the list; for S9, the word output
  rule: short-form

GDX7010:
  name: ConstantGuard
  title: A guard is a constant
  at: the value of the guard
  rule: constant-guard

GDX7011:
  name: TriesWithoutDelay
  title: attempts is above 1, and the operation has no delay
  at: the value of attempts
  rule: attempts-without-delay

GDX7012:
  name: LocalInTargetGroup
  title: An operation of local stands in a group that has on
  at: the head of the invocation
  rule: local-in-group

GDX7013:
  name: NotCamelCase
  title: A declared name is not in camel case
  at: the name where it is declared
  rule: camel-case

GDX7014:
  name: Deprecated
  title: An operation or an argument that its contract marks as deprecated
  at: the head of the invocation; for an argument, its value
  rule: deprecated

GDX7015:
  name: UnconditionalProcess
  title: >-
    A process that can change a machine has no creates, removes, when or
    changedWhen: every run performs it and reports a change
  at: the head of the invocation
  rule: unconditional-process

"""


CAPABILITIES = """\
## 2.1. Capabilities

The set of capabilities is closed. A capability left out of a contract is `false`. A capability only affects the decisions in its row. In particular, permission to plan an operation does not authorize another try.

| Of an operation | Dry run | Another try |
|---|---|---|
| `planning` | `true` performs the operation. `conditional` performs it only with `readOnly: true`. Otherwise the dry run leaves out the work. Section 3.6 still checks the paths | No effect |
| `application` | When planning is allowed, the operation reads the state and computes the change without applying it | No effect |
| `reconciliation` | No effect | `true` makes another try safe after an unknown outcome |
| `cancellation` | Work that runs can be stopped | A cancellation ends the run |
| `diff` | The operation can describe the difference between the current and desired states | No effect |

| Of a session | Dry run | Another try |
|---|---|---|
| `concurrentOperations` | The session can perform several operations at once | No effect |
| `reconnect` | The session can restore a lost connection | It can restore the connection before a try. It cannot authorize the try |

[execution.md](execution.md), section 3.2, decides whether another try is allowed. A `probe`, a process with `readOnly: true` and an operation with `creates` or `removes` are safe to repeat also after an unknown outcome. A failed `fail`, a cancellation and an expired deadline never lead to a new try.

The contract key `changed` gives the result after success, before policies. It is `false` for no change, `true` for an operation whose every success changes the machine, such as `reboot`, null for a change the operation cannot determine, or `computed` when the operation determines it for each invocation. A process with `readOnly: true` always gives `false`, including a `probe`.

---

"""

PROBE = """\
## 3.8. probe

`probe` runs a program that only reads. It takes the arguments of `exec` except for `readOnly` and `okCodes`. It performs an `exec` with `readOnly: true` and accepts every exit code. This also holds in a dry run. The same rules of `creates` and `removes` apply.

```gdx
probe "id -u app" as account

message "The account exists", when: account.ok
```

The result has the fields of `exec`, then `ok` of type `bool`. An exit code of 0 gives `ok: true`. Any other exit code gives `ok: false`. In either case the status is `success` and `changed` is `false`. A process that exits with a code has an `ok` field even if a policy later fails the step.

A missing program, a failure to start, a signal, a timeout and a cancellation are still failures of the process. A skipped probe has the result of section 3.6. A probe without an exit code has no `ok` field.

---

"""

# Files (operations.md, section 4), by design/spec-review.md, sections 5.2
# and 5.7: file has an owner, a group, a state and validate, and a new file
# is private until it has its owner, its group and its mode. directory and
# link are operations of host, and fs.bytes reads bytes.
FILES_INTRO = """\
# 4. Files

The operations of this chapter belong to the interface `host`, except `file.line` and `file.block`. They work on the files of the machine of their session. [contracts/core.yaml](contracts/core.yaml) holds their contracts. `file.line` and `file.block` are modules that use them (sections 4.9 and 4.10).

These rules hold for all of them:

- A path, or a directory on the way to it, that the system does not allow the operation on is the failure `GDX5202`.
- A failure of the file system that the table of an operation does not name is `GDX5204`.
- A failure has the outcome `completed`. `changed` is `false`, unless a change was made before the failure: then it is `true`.
- An owner or a group is a name, or an ID in decimal digits. A text of decimal digits is always an ID, also if a user or a group has it as its name. A name that the machine does not know is `GDX5204`, and nothing is changed.

"""

FS_READ_TABLE = """\
| The path | Result |
|---|---|
| A regular file with text, or a link to one | `success`, with the text as the output |
| Nothing, or a link to nothing | `GDX5201` |
| A directory or another kind of entry | `GDX5203` |
| A file whose content is not valid UTF-8 | `GDX5205` |

"""

FILE_RULES = """\
`file` makes a file have the given content, owner, group and mode, or makes it absent. It writes only if something differs.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The path of the file |
| `content` | `stream`: `bytes`, a `string` that is written as UTF-8, or a file of a machine ([network.md](network.md), section 10) | The content stays as it is | The content of the file |
| `owner` | `string` | Rule 5 | The user that owns the file |
| `group` | `string` | Rule 5 | The group of the file |
| `mode` | `int` | Rule 5 | The permission bits, from 0 to `0o7777` (`GDX4005`) |
| `state` | `string` | `"present"` | `"present"`: the file exists. `"absent"`: nothing has the path |
| `validate` | `list[string]` | No check | A command that checks the new file before it takes the place of the target. It is written like `cmd` of `exec` |
| `backup` | `string` | No copy | A path for a copy of the old content |

**A file that is present.** With `state: "present"` and `content`:

1. If the path is a symbolic link, the file that the link points to is the target, and the link stays. A link to nothing is treated as a new file at the place it points to.
2. The directory of the target must exist. `file` creates no directories (`GDX5201`).
3. If the target exists, it must be a regular file. A directory or another kind is `GDX5203`.
4. The content is `content`: a `string` encoded as UTF-8, `bytes` as they are, or a stream, which is read once in every try ([network.md](network.md), section 10.4). Nothing is added or changed, also no line end.
5. The owner, the group and the mode are those of the arguments. One that is not given is that of the existing file. A new file belongs to the user of the session and has the group that the system gives a new file in its directory. Its mode is `0o644`, or `0o600` if its content is sensitive (gdx.md, section 24.4). The mode does not depend on the file mode mask of the engine.
6. If the target exists with this content, owner, group and mode, nothing is written. `changed` is `false`.
7. If only the owner, the group or the mode differ, they are set on the target: the owner and the group first, then the mode. `changed` is `true`.
8. Otherwise the operation writes a new file, which takes the place of the target. `changed` is `true`.

The new file of rule 8 is made in this order:

1. It is created in the directory of the target, so that only the user of the session can read and write it.
2. It gets the content.
3. If it replaces a file, it gets the ACL and the extended attributes of that file. On Linux, the ACL gives no user a right until step 5.
4. It gets the owner and the group.
5. It gets the mode.
6. On a machine with SELinux, it gets the label of the file that it replaces, unless it has this label already.
7. `validate` checks it, if the argument is given.
8. It is flushed to permanent storage.
9. With `backup`, the old content is copied to `backup` (rule 4 of `backup`).
10. It takes the place of the target in one step. A reader sees the old file or the new one, never a part.

A new file gets its group from its directory or from the user. With its final mode from the first moment, such as `0o640`, that group could read the content before the requested group is set. So the mode comes after the owner and the group. It comes after them for a second reason too: a change of the owner clears the set-user-ID and set-group-ID bits.

**Without content.** With `state: "present"` and without `content`, the operation sets the owner, the group and the mode of a file that exists, as rule 7 says. Rules 1 and 3 hold. If nothing has the path, the operation fails with `GDX5201`. Without `owner`, `group` and `mode` it only checks that the file exists, and `changed` is `false`.

**A file that is absent.** With `state: "absent"`:

- A regular file or a symbolic link at the path is removed, and `changed` is `true`. A link is removed itself: the file that it points to stays.
- If nothing has the path, `changed` is `false`.
- A directory or another kind of entry is `GDX5203`.

These invocations fail with `GDX4005` before the operation starts, at the operation, as arguments that do not go together (section 1.3). The test is made when the operation is about to start; the checker does not report it:

- `state: "absent"` with another argument than `path`.
- `validate` or `backup` without `content`.

| The target | Result |
|---|---|
| Has the content, the owner, the group and the mode | `success`, `changed: false` |
| Differs only in the owner, the group or the mode | `success`, `changed: true` |
| Has other content, or does not exist and `content` is given | `success`, `changed: true` |
| Does not exist, and `content` is not given | `GDX5201` |
| Is in a directory that does not exist | `GDX5201` |
| Is a directory or another kind of entry | `GDX5203` |
| The command of `validate` fails | `GDX5206` |
| With `state: "absent"`: a file or a link | `success`, `changed: true` |
| With `state: "absent"`: nothing | `success`, `changed: false` |
| With `state: "absent"`: a directory or another kind of entry | `GDX5203` |

More rules:

- Without `owner` and `group`, a file that replaces another keeps its owner and its group. If the machine cannot give them to the new file, the operation fails with `GDX5202` and the old file stays.
- A file that replaces another has the ACL and the extended attributes of that file. If that file has no ACL, the new one has none either, also in a directory with a default ACL. On Linux, these are the POSIX ACL and the attributes whose names start with `user.`. The other attributes belong to the system or to the old content, as the capabilities of a program do, and are not kept. On macOS, these are the ACL and the attributes that the system keeps when a program saves a document. If the machine cannot give them to the new file, the operation fails with `GDX5202` and the old file stays.
- On Linux, the mode says how far an ACL reaches, as after `chmod`: the bits of the group are the mask of the ACL. `mode: 0o600` keeps the entries of the ACL and takes their rights away. Without the ACL, the same bits would give the group of the file what they gave to the users of the ACL.
- A new file gets the default ACL of its directory, if there is one, as from every program that creates a file there. The mode says how far it reaches.
- A session type that reaches its machine through a shell needs `getfacl` and `setfacl` for an ACL of Linux. If `ls` shows that the old file has an ACL and the machine does not have them, the operation fails with `GDX5202` and the old file stays. The `ls` of BusyBox shows no ACL: on such a machine without the two programs, the ACL is lost and nothing tells about it. The extended attributes are kept if the `cp` of the machine can copy them, as the one of GNU does. Those of macOS are not.
- A file that replaces another keeps the SELinux label of that file, and a new file gets the label that the policy has for its path. If the machine cannot give the new file the label of the old one, the operation fails with `GDX5202` and the old file stays: a service that may no longer read its file is worse than a step that fails. On a file system that gives all its files one label, such as vfat or a mount with the option `context`, the new file has the label already. Nothing is set there, and that is no problem.
- Hard links of the old file are not kept.
- A session type that reaches its machine through a shell flushes the new file with `sync`. It promises the flush as far as the `sync` of that machine does: on macOS, a loss of power soon after a write can lose the file.
- Every failure comes before the new file takes the place of the target. After a failure the target is as it was before, and no temporary file is left.
- After the new file took the place of the target, two things remain: a new path gets the SELinux label that the policy has for it, and the directory is flushed. A problem there does not fail the operation. `changed` is `true`, and a tool reports the problem as a warning ([command-line.md](command-line.md), section "What a tool writes"). A file system that cannot flush a directory is no problem.

**validate.** The command checks the new file before it can lock anyone out, as a wrong `sudoers` or `sshd_config` does:

```gdx
param rules: string

file "/etc/sudoers.d/app":
    content: rules
    mode: 0o440
    validate: "visudo -cf"
```

- The command runs at step 7, on the machine of the file, with the path of the new file as its last argument. It finds its program as `exec` does (section 3.1). It gets the environment that a process without `env` gets (section 3.2), the working directory of the engine, and no input.
- The command fails if it cannot be found or started, ends with an exit code other than 0, or is ended by a signal. The operation then fails with `GDX5206`, and the message of the error holds the end of the standard error of the command. The target is as it was.
- The message quotes nothing of the standard error if the value of `content` or a word of `validate` is not public, or if the operation has `sensitive: true`: a command can print what it got, and a checker often quotes the line that it refuses. The failure still reports the exit code and the machine. It names the program only if its first word is public and the step is outside the scope of `sensitive: true` ([secrets.md](secrets.md), section 7.1). `sensitive: true` of `file.line` and of `file.block` counts for the `file` inside them.
- Only a new file is checked. A file with the same content is not, and neither is one whose owner, group or mode alone change.
- A dry run does not run the command.

"""

FILE_DRY_RUN_TABLE = """\
The first row that fits decides.

| What the calls find | Result |
|---|---|
| `fs.stat` fails, or `fs.read` fails other than with `GDX5201` or `GDX5205` | That failure, as in a run |
| Nothing has the path; or the path is a link to nothing, so that `fs.read` fails with `GDX5201` | With `content`, a run creates the file: `changed` is `true`. Without it, the failure `GDX5201`, as in a run |
| A directory, or an entry of another kind | The failure `GDX5203`, as in a run |
| Content that differs from `content`, or that is not text, so that `fs.read` fails with `GDX5205` | `changed` is `true` |
| A link, and `mode`, `owner` or `group` is given | `changed` is unknown: `fs.stat` describes the link, not the file behind it |
| A file whose mode differs from `mode` | `changed` is `true` |
| A file, and `owner` or `group` is given | `changed` is unknown: `fs.stat` does not describe the owner and the group |
| Anything else | `changed` is `false` |

With `state: "absent"`, the dry run makes the first call only. Nothing at the path gives `changed: false`, a file or a link gives `changed: true`, and another kind of entry the failure `GDX5203`.
"""

FS_BYTES = """\
## 4.6. fs.bytes

`fs.bytes` returns the content of a file as `bytes`. It reads content that is not text, such as an archive or a key.

- `limit` is the largest size that the operation reads, in bytes, from 0. Without it, it is 1048576 (1 MiB).
- The rules of `fs.read` for links and for the kinds of entries hold.
- The content is returned as it is. Any bytes are valid.
- A file with more bytes than `limit` is the failure `GDX5008`. The operation reads at most one byte past `limit`, so the size of the file does not matter.
- `changed` is `false`.

| The path | Result |
|---|---|
| A regular file of at most `limit` bytes, or a link to one | `success`, with the content as the output |
| A regular file of more than `limit` bytes | `GDX5008` |
| Nothing, or a link to nothing | `GDX5201` |
| A directory or another kind of entry | `GDX5203` |

"""

DIRECTORY = """\
## 4.7. directory

`directory` makes a directory exist with the given owner, group and mode, or makes an empty directory absent.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The path of the directory |
| `owner` | `string` | The owner stays. A new directory belongs to the user of the session | The user that owns the directory |
| `group` | `string` | The group stays. A new directory has the group that the system gives it | The group of the directory |
| `mode` | `int` | The mode stays. A new directory gets `0o755` | The permission bits, from 0 to `0o777` (`GDX4005`) |
| `fullMode` | `int` | Use `mode` as above | All twelve permission bits, from 0 to `0o7777` (`GDX4005`) |
| `state` | `string` | `"present"` | `"present"`: the directory exists. `"absent"`: nothing has the path |

With `state: "present"`:

1. If nothing has the path, the directory is created. Directories on the way that do not exist are created too: they belong to the user of the session and get the mode that the machine gives a new directory. The directory of the path is created so that only the user of the session can use it. Then it gets its owner and its group, and then its mode. `changed` is `true`.
2. If the path is a directory, its owner, its group and the requested bits of its mode are compared with the arguments that are given. What differs is set: the owner and the group first, then the mode. `changed` is `true` if something was set, and `false` otherwise.
3. A link, also one to a directory, a file and another kind of entry are `GDX5203`. A link is not followed.

`mode` compares and sets only the lowest nine bits. It preserves any special bits, including the set-group-ID bit inherited from a parent directory. `fullMode` compares and sets all twelve bits, including set-user-ID, set-group-ID and the sticky bit. For example, `fullMode: 0o2770` requests set-group-ID, and `fullMode: 0o770` clears all special bits. Only the named directory gets this mode.

On a machine with SELinux, a new directory gets the label that the policy has for its path, and so do the new directories on the way. A problem there does not fail the operation: `changed` is `true`, and a tool reports the problem as a warning, as for `file` (section 4.2). A directory that exists keeps its label, and the label is not compared.

With `state: "absent"`:

- An empty directory is removed, and `changed` is `true`.
- If nothing has the path, `changed` is `false`.
- A directory that is not empty is `GDX5204`, and nothing is removed.
- A link, a file and another kind of entry are `GDX5203`.

Giving both `mode` and `fullMode`, or giving `state: "absent"` with `owner`, `group`, `mode` or `fullMode`, fails with `GDX4005` before the operation starts, at the operation, as arguments that do not go together (section 1.3). The checker does not report it.

| The path | Result |
|---|---|
| Nothing | `success`, `changed: true` |
| A directory with this owner, group and mode | `success`, `changed: false` |
| A directory that differs in its owner, its group or its mode | `success`, `changed: true` |
| A link, a file or another kind of entry | `GDX5203` |
| A file on the way, where a directory is needed | `GDX5203` |
| With `state: "absent"`: an empty directory | `success`, `changed: true` |
| With `state: "absent"`: nothing | `success`, `changed: false` |
| With `state: "absent"`: a directory that is not empty | `GDX5204` |
| With `state: "absent"`: a link, a file or another kind of entry | `GDX5203` |

After `directory` changes a directory with `fullMode`, it calls `fs.stat` on the path. A failure of this call is the failure of the operation. A missing path or one that no longer names a directory is `GDX5204`. If any of the twelve permission bits differs from `fullMode`, the operation fails with `GDX5202`. In all three cases the change already made counts as a change. An unchanged directory and a request without `fullMode` need no such check.

In a dry run `directory` makes one call of `host`, `fs.stat` of the path, and changes nothing.

The first row that fits decides.

| What `fs.stat` finds | Result |
|---|---|
| `fs.stat` fails | That failure, as in a run |
| Nothing | `changed` is `true`; with `state: "absent"`, `false` |
| A link or another kind of entry | The failure `GDX5203`, as in a run |
| A directory, with `state: "absent"` | `changed` is `true`. A run can still fail if the directory is not empty |
| A directory whose lowest nine bits differ from `mode` or whose twelve permission bits differ from `fullMode` | `changed` is `true` |
| A directory, and `owner` or `group` is given | `changed` is unknown: `fs.stat` does not describe the owner and the group |
| A directory otherwise | `changed` is `false` |

"""

LINK_OPERATION = """\
## 4.8. link

`link` makes a symbolic link.

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The path of the link |
| `to` | `string` | Required | What the link points to, as the link holds it. The system reads a relative path from the directory of the link |

- If nothing has the path, a link is made that points to `to`. `changed` is `true`.
- If the path is a link that points to `to`, nothing changes, and `changed` is `false`. The two texts are compared as they are: `../app` and `/opt/app` differ, also if they name the same file.
- If the path is a link that points elsewhere, a new link takes its place in one step. `changed` is `true`.
- Anything else at the path is `GDX5203`.
- The directory of the link must exist (`GDX5201`). What `to` names need not exist.
- `to` is not empty and contains no U+0000 (`GDX4005`).
- A new link belongs to the user of the session. On a machine with SELinux, a link that the operation makes gets the label that the policy has for its path. A problem there is a warning and no failure, as for a new directory (section 4.7).

| The path | Result |
|---|---|
| Nothing | `success`, `changed: true` |
| A link that points to `to` | `success`, `changed: false` |
| A link that points elsewhere | `success`, `changed: true` |
| A file, a directory or another kind of entry | `GDX5203` |
| In a directory that does not exist | `GDX5201` |

In a dry run `link` makes one call of `host`, `fs.stat` of the path, and changes nothing.

| What `fs.stat` finds | Result |
|---|---|
| Nothing | `changed` is `true` |
| A link | `changed` is unknown: `fs.stat` does not say where a link points |
| Another kind of entry | The failure `GDX5203`, as in a run |
| `fs.stat` fails | That failure, as in a run |

"""

FILE_LINES = """\
## 4.9. file.line

`file.line` keeps one line in a text file. It adds the line, replaces the line that a pattern finds, or removes lines. It is an operation of the prelude that is a module, `std/prelude/file-line.rcl` ([gdx.md](gdx.md), section 13.16).

```gdx
file.line "/etc/ssh/sshd_config":
    pattern: '^#?PermitRootLogin'
    line: "PermitRootLogin no"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The path of the file |
| `line` | `string` | Required | The line, without a line end |
| `pattern` | `string?` | No pattern | A regular expression ([portability.md](portability.md), section 14). It is searched in each line, and finds the line to replace or the lines to remove |
| `state` | `string` | `"present"` | `"present"`: the file has the line. `"absent"`: the file has no line that equals `line`, or that `pattern` finds |
| `create` | `bool` | `false` | `true`: a file that does not exist counts as empty |
| `owner`, `group`, `mode` | As for `file` | Not passed on | Passed on to `file` (section 4.2) |
| `validate` | `list[string]` | Not passed on | Passed on to `file`. It is written like `validate` of `file`: a list, or a string literal that is read as a command line. The parameter of the module has the marker `command` ([gdx.md](gdx.md), section 6.7) |

A line is the text before a line feed, or after the last line feed if text follows it. A carriage return is part of a line.

With `state: "present"` the first rule that fits decides:

1. Without `pattern`: if a line equals `line`, the lines stay as they are. Otherwise `line` is added after the last line.
2. With `pattern`, `pattern` must find `line` itself. Otherwise the operation fails with `GDX4005` before it reads the file. So a second run finds the line that the first one wrote, and does not add it again.
3. If `pattern` finds exactly one line, that line is replaced with `line`.
4. If it finds no line, `line` is added after the last line.
5. If it finds more than one, the operation fails with `GDX5006` and writes nothing. The message of the error names the numbers of the lines, counted from 1. A program such as `sshd` reads the first of two settings and another program the last, so the operation does not choose one.

With `state: "absent"` every line that equals `line`, or that `pattern` finds, is removed. `pattern` need not find `line`.

The new content is the lines, each followed by a line feed. A file without lines has the empty content. If the lines stay as they were, the content stays as it was, also without a line feed at its end.

- `line` holds no line feed, and `state` is `"present"` or `"absent"` (`GDX4005`).
- A pattern that is not valid is the error `GDX4011`.
- The file must exist (`GDX5201`), unless `create` is true. Then a file that does not exist counts as empty. With `state: "present"`, `file` creates it with the owner, the group and the mode that are given; with `"absent"` nothing is written.
- The checker binds the arguments by their types (gdx.md, section 13.16). The operation tests their values when it runs, before its first call of `host`. Such a failure has the position of the invocation, as every failure of the operation has.

The calls of `host`, in this order:

1. With `create: true`: `fs.stat` of the path.
2. `fs.read` of the path, unless the first call found nothing.
3. `file` of the path with the new content, and with `owner`, `group`, `mode` and `validate` where they are given. There is no such call if the file does not exist and `state` is `"absent"`.

`file` writes only what differs (section 4.2), so `changed` is the `changed` of `file`. A call that fails fails the operation with its code: `fs.read` of a directory is `GDX5203`, content that is not text `GDX5205`, and a command of `validate` that fails `GDX5206`, with the file as it was.

| The file | Result |
|---|---|
| Has the line; with `pattern`, has one line that `pattern` finds and it equals `line` | `success`, `changed: false`, unless the owner, the group or the mode differ |
| Has no line that equals `line`, or that `pattern` finds | `success`, `changed: true` |
| Has one line that `pattern` finds, and it differs from `line` | `success`, `changed: true` |
| Has more than one line that `pattern` finds | `GDX5006` |
| Any file, when `pattern` does not find `line` | `GDX4005` |
| Does not exist, without `create` | `GDX5201` |
| Does not exist, with `create` and `state: "present"` | `success`, `changed: true` |

In a dry run `fs.stat` and `fs.read` are performed, and `file` compares and writes nothing (section 4.5). The end of the operation reports the diff of its `file` ([dry-run.md](dry-run.md), section 9.1).

## 4.10. file.block

`file.block` keeps a block of lines between two marker lines in a text file. It is an operation of the prelude that is a module, `std/prelude/file-block.rcl`.

```gdx
file.block "/etc/hosts":
    content: "10.0.0.5 db\\n10.0.0.6 cache\\n"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `path` | `string` | Required. The primary argument | The path of the file |
| `content` | `string` | Required | The lines of the block, by the rule of `file.line` for a file |
| `marker` | `string` | `"# {mark} MANAGED BLOCK"` | The marker lines. `{mark}` becomes `BEGIN` in the first and `END` in the second |
| `state` | `string` | `"present"` | `"present"`: the file has the block. `"absent"`: the file has no block |
| `create` | `bool` | `false` | As for `file.line` |
| `owner`, `group`, `mode`, `validate` | As for `file.line` | Not passed on | Passed on to `file`, as for `file.line` |

A line is a line of `file.line`. A marker line equals the marker with `{mark}` replaced, white space included.

1. If the file has no marker line, `state: "present"` adds the begin marker, the lines of the block and the end marker after the last line. `"absent"` keeps the lines.
2. If the file has one begin marker and one end marker after it, `"present"` replaces the lines between them with the lines of the block. `"absent"` removes the two markers and the lines between them.
3. Every other set of marker lines, such as two begin markers, an end marker without a begin marker, or an end marker before the begin marker, fails the operation with `GDX5006`. It writes nothing.

- `marker` holds `{mark}` and no line feed, no line of `content` is a marker line, and `state` is `"present"` or `"absent"` (`GDX4005`).
- The new content, the file that does not exist, the calls of `host`, `changed` and a dry run are those of `file.line`.

| The file | Result |
|---|---|
| Has the block with these lines | `success`, `changed: false`, unless the owner, the group or the mode differ |
| Has no marker line | `success`, `changed: true` |
| Has the block with other lines | `success`, `changed: true` |
| Has another set of marker lines | `GDX5006` |
| Does not exist, without `create` | `GDX5201` |
| Does not exist, with `create` and `state: "present"` | `success`, `changed: true` |

"""


def files(text):
    """Section 4 of operations.md: the GDX text of section 4 with the
    changes of design/spec-review.md, sections 5.2 and 5.7."""
    old = between(text, "# 4. Files\n", "# 5. message, sleep and fail")
    read = between(old, "## 4.1. readfile", "## 4.2. writefile")
    read = replace(read, "- `changed` is `false`.\n\n", "- `changed` is `false`.\n\n" + FS_READ_TABLE)

    write = between(old, "## 4.2. writefile", "## 4.3. fs.stat")
    write = replace(write, between(write, "`writefile` makes a file have the given content.", "With `backup`,"),
                    FILE_RULES)

    stat = between(old, "## 4.3. fs.stat", "## 4.4. fs.list")
    # The field of FileInfo keeps its name; only the argument is mode.
    stat = replace(stat, "`changed` is `false`.\n\n",
                   "`changed` is `false`.\n\n"
                   "| The path | Result |\n"
                   "|---|---|\n"
                   "| Something | `success`, with its `FileInfo` |\n"
                   "| Nothing, or a path through something that is not a directory | `success`, with null |\n\n")
    listing = between(old, "## 4.4. fs.list", "## 4.5. writefile in a dry run")
    listing = replace(listing, "`changed` is `false`.\n\n",
                      "`changed` is `false`.\n\n"
                      "| The path | Result |\n"
                      "|---|---|\n"
                      "| A directory, or a link to one | `success`, with the entries |\n"
                      "| Nothing, or a link to nothing | `GDX5201` |\n"
                      "| A file or another kind of entry | `GDX5203` |\n"
                      "| A directory that holds a name that is not valid UTF-8 | `GDX5205` |\n\n")

    dry = between(old, "## 4.5. writefile in a dry run", "---\n")
    dry = replace(dry, "2. `readfile` of the path, if the first call found a file or a link.",
                  "2. `readfile` of the path, if `content` is given and the first call found a file or a link.")
    dry = replace(dry, "`readfile` follows a link.\n",
                  "`readfile` follows a link.\n\n"
                  "With a stream as `content` it makes no call: the stream is not read, `changed` is unknown, "
                  "and the operation is planned ([network.md](network.md), section 10.4).\n")
    dry = replace(dry, between(dry, "| What the calls find | Result |", "- Where the table gives"),
                  FILE_DRY_RUN_TABLE + "\n")
    dry = replace(dry, "at the directory of the path, at the owner, or at the right to write.",
                  "at the directory of the path or at the right to write.")
    dry = replace(dry, "- Only the permissions change.", "- Only the owner, the group or the mode change.\n"
                  "- The file is removed: `state: \"absent\"`.")
    return (FILES_INTRO + read + write + stat + listing + dry + FS_BYTES + DIRECTORY + LINK_OPERATION
            + FILE_LINES + "---\n\n")


# The operations for a person and for random values (design/spec-review.md,
# sections 5.4 and 5.7).
FAIL_CODE = """\
**The code of fail.** In a module of `std/` ([gdx.md](gdx.md), section 13.16), `fail` can fail with another code than `GDX5001`. Such a module uses it where the specification of its operation names the code of a failure:

```gdx
fail "Two lines match the pattern: 3 and 7":
    code: "GDX5006"
```

- `code` names a code of [diagnostics.yaml](diagnostics.yaml) in the range `GDX4xxx` or `GDX5xxx`. Another string is the error `GDX4005`, at the value.
- The value is a constant expression (gdx.md, section 8.10). Another expression is the error `GDX2208`, at the first name or call that is not constant. The checker reports both errors.
- Outside a module of `std/`, `fail` has no argument `code`: the name is the error `GDX2202`, also in `defaults for fail` and in `only` of a `forward`. A `forward` without `only` ignores a field `code` of its source (language.md, section 18.5). The contract marks the argument with `std: true`.
- The error has the code, its name from diagnostics.yaml, and the text as its message. Its outcome is `completed`, as without `code`. When the module is an operation, the invocation of the operation fails with this error, at the position of the invocation.

"""

PROMPTS = """\
## 5.1. prompt and prompt.secret

`prompt` asks a person a question on the terminal of the program and gives the answer as its output, a `string`. `prompt.secret` does the same for a value that must not be shown: what is typed is not shown, and the output is sensitive ([secrets.md](secrets.md), section 3).

```gdx
prompt "Name of the new site" as site, default: "www"

prompt.secret "Password of the administrator" as password, confirm: true
```

| Argument | Operation | Type | Without it | Meaning |
|---|---|---|---|---|
| `text` | Both | `string` | Required. The primary argument | The question |
| `default` | Both | `string` | No default | The answer to an empty line, and the output when the program has no terminal |
| `allowEmpty` | `prompt` | `bool` | `false` | `true`: an empty line is an answer, the empty string |
| `confirm` | `prompt.secret` | `bool` | `false` | `true`: the question is asked twice, and the two answers must be equal |

1. The terminal is the controlling terminal of the program, from which `sudo` and `ssh` read a password. The standard input and output of the program play no part. A program without one, such as a run from CI or from a service, has no terminal.
2. The operation writes `text` to the terminal and reads one line. The answer is the line without its line end: a line feed, or a carriage return and a line feed. Bytes that are not valid UTF-8 are replaced by U+FFFD by the rule of [portability.md](portability.md), section 2.6.
3. An empty line gives `default` if it is given. Otherwise `prompt` with `allowEmpty: true` gives the empty string, and in every other case the question is asked again.
4. With `confirm: true`, `prompt.secret` asks a second time. If the second answer differs from the first, it says so and asks both again.
5. Without a terminal, the output is `default`, and nothing is asked. Without a terminal and without `default`, the operation fails with `GDX5009` before it starts. The lint rule `prompt-without-default` finds such a step before a run ([language.md](language.md), section 40.7).
6. When steps run at the same time, their questions do not mix: the engine asks one after the other.
7. `changed` is `false`. A dry run performs both operations: it asks the question.
8. A prompt waits for a person, so it has no default deadline (`timeout: none`). Its step can give it one with the policy `timeout` ([execution.md](execution.md), section 3.5). A deadline that passes ends the wait with `GDX5003`, and a cancellation with `GDX5004`.

`default` of `prompt.secret` accepts a sensitive value. `text`, and `default` of `prompt`, are public.

| The program | Result |
|---|---|
| Has a terminal, and the person answers | `success`. The output is the answer |
| Has no terminal, and `default` is given | `success`. The output is `default` |
| Has no terminal, and `default` is not given | `failed`, `notStarted`, `GDX5009` |

## 5.2. random.string

`random.string` makes a string of random characters, such as a password. Its output is sensitive (secrets.md, section 3). It is an operation and not a function, because its result differs from run to run, and a function is pure.

```gdx
random.string 24 as token

random.string 32 as dbPassword, path: "/etc/app/db.password"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `length` | `int` | Required. The primary argument | The number of characters, from 1 to 4096 (`GDX4005`) |
| `alphabet` | `string` | The letters `A` to `Z` and `a` to `z`, and the digits `0` to `9` | The characters to choose from |
| `path` | `string` | The value is not kept | A file on the target that keeps the value from run to run |
| `owner`, `group`, `mode` | As for `file` | Rule 3 below | The owner, the group and the mode of a new file at `path` |

- Each character is chosen on its own, with the same chance for every character of `alphabet`, from a source of randomness that is fit for keys, such as that of the operating system. A character is a Unicode scalar value.
- `alphabet` holds at least one character, and no character twice (`GDX4005`).
- Without `path` the operation uses no machine, and `changed` is `false`. A dry run makes no value: the output is unknown.
- `owner`, `group` or `mode` without `path` is the error `GDX4005`, at the operation, before it starts, as arguments that do not go together (section 1.3).

**With path.** A value that must be the same in every run is kept in a file on the target:

1. If the path names a file, its content without one line feed at its end is the value, and `changed` is `false`. `length` and `alphabet` are not used. The file is not changed: its owner, group and mode stay as they are.
2. If nothing has the path, the operation makes a value and writes it with one line feed after it. `changed` is `true`.
3. A new file belongs to the user of the session, has the group that `file` gives a new file, and has the mode `0o600`. `owner`, `group` and `mode` change that by the rules of `file` (section 4.2).
4. The file is written whole. The value goes into a new file in the directory of the path, which only the user of the session can read and write. That file gets its owner, its group and its mode, is flushed to permanent storage, and is then linked to the path as a hard link. The system makes the link only if nothing has the path. Then the new file is removed under its own name.
5. So no run leaves an empty or a partial file, and two runs agree on one value: if the link fails because another run made the file first, the operation reads the value of that file as rule 1 says.
6. The file is created in one step and never replaced.

| The path | Result |
|---|---|
| Not given | `success`, `changed: false` |
| Names a file with a value | `success`, `changed: false` |
| Names nothing | `success`, `changed: true` |
| Names a file that is empty, or that holds only a line feed | `GDX5204`. The message names the path unless the step is under `sensitive: true` |
| Is in a directory that does not exist | `GDX5201` |
| Names a directory or another kind of entry | `GDX5203` |
| Names a file whose content is not valid UTF-8 | `GDX5205` |

Every failure comes before the link. After a failure the path is as it was, and no new file is left. After the link, on a machine with SELinux, the new file gets the label that the policy has for its path. A problem there is a warning and no failure, as for `file` (section 4.2).

A dry run reads a file that exists, and its output is the value. For a path where nothing is, it writes nothing: the step is planned, and the output is unknown.
"""

# reboot (design/spec-review.md, section 5.7).
REBOOT = """\
## 5.3. reboot

`reboot` restarts the system of the target and waits until the system is back. It has no arguments.

```gdx
sudo.reboot
```

1. If the target is the machine that runs the engine, `local` or a session that works through it, the operation restarts nothing and opens no session. It fails with `GDX5010`, and the run ends in order, so that its caller can restart the machine (below).
2. It reads the boot id of the target: a value that the system makes new at every start. On Linux it is the content of `/proc/sys/kernel/random/boot_id`. On macOS it is the time of the start of the system, `kern.boottime`.
3. It starts the reboot. The loss of the connection that follows is expected and is no failure.
4. Five seconds later, and then every five seconds, it tries to reach the system. If the session of the target is not open, it makes one try to open it, with the sessions that it works through. If the session is open, it reads the boot id.
5. When the boot id differs from the one of step 2, the operation succeeds, and `changed` is `true`. A session that works through the session of the target and was open is opened again before the operation ends.

- A try to open that fails with `GDX5301` leads to the next try. Another failure of the opening ends the operation with that failure.
- The same boot id means that the system has not restarted yet, and the tries go on.
- The default deadline is 15 minutes, the key `timeout` of its contract. At the deadline the operation fails with `GDX5003` and the outcome `unknown`, also when the system came back with its old boot id.
- The result has only the common fields.
- `reboot` is not safe to repeat after the outcome `unknown`: its contract has no capability `reconciliation` ([execution.md](execution.md), section 3.2).
- A dry run leaves it out. It reads no boot id, starts nothing and opens no session.

**The machine of the program.** The engine ends with its machine, so it cannot wait for the restart. The operation asks for it, with the failure `GDX5010` ([execution.md](execution.md), section 8.1). A program then ends with a status of its own ([tool.md](tool.md), section "Exit status"). Its caller is a person, a script or a service. It restarts the machine and runs the scenario again. Nothing is resumed: the second run finds done what the first run did, and goes on from there.

The second run comes to the same step. A guard has to say that the restart has happened, or every run asks for another one:

```gdx
package.upgrade as upgrade

reboot:
    when: upgrade.output.rebootRequired == true

exec "app migrate"
```

A guard that reads what the first run changed, such as `kernel.changed`, is false in the second run too. But it is also false if nobody restarted the machine. `rebootRequired` asks the machine.

"""

# A restart that the scenario asks for (rnclang/rnclang#469).
RESTART = """\
## 8.1. A request for a restart

`reboot` on the machine of the program asks its caller for a restart, with the failure `GDX5010` ([operations.md](operations.md), section 5.3). The run ends as after a failure, with the status `failed` and the error `GDX5010`. But nothing went wrong, so some rules differ:

- `GDX5010` is never tolerated and never tried again, as `GDX5004`.
- No further step or iteration starts, whatever `maxFailures` says. The iterations and the steps of a batch that are running go on to their end. The one that asked counts when it has ended, with its hooks, as a failed one does.
- Around the operation, `on failure` does not run. `always` runs.
- A handler that was notified and did not run is pending (language.md, section 27.7).

Another failure that ends the run comes first, wherever it stands: a failure of another iteration or of another step of the batch, a failure of a hook step, a deadline or a cancellation. The run then has this error, and it asks for no restart.

"""


# facts, facts.user and the state operations (design/spec-review.md, finding
# K5 and section 5.7): operations of the prelude that are modules of
# std/prelude, with the changes of design/plan.md for this part.
FACTS_INTRO = """\
# 8. facts and facts.user

`facts` describes the machine of its session, and `facts.user` the user of its session. They are operations of the prelude that are modules, `std/prelude/facts.rcl` and `std/prelude/facts-user.rcl` ([gdx.md](gdx.md), section 13.16). Neither has arguments. Each of their calls of `host` only reads, so `changed` is `false`, and a dry run performs them. A call that fails fails the operation with its code, at the invocation.

## 8.1. facts

"""

FACTS_EXAMPLE = """\

```gdx
facts as machine

fail "$(machine.os.id) $(machine.os.version) is not supported":
    when: machine.os.family not in ["debian", "redhat"]
```

`HostFacts` and `OsRelease`, the type of its field `os`, are record types of the prelude ([gdx.md](gdx.md), section 28.8). Every file can name them without an import. A file that declares a type with one of these names writes the type of the prelude with the alias of an import of `std/prelude`, such as `p.HostFacts`. A module that takes the facts from its caller has a parameter of this type:

```gdx
param machine: HostFacts

message "$(machine.hostname) runs $(machine.os.id) with $(machine.kernel) $(machine.kernelRelease)"
```

Use `kernelRelease` to select files for the running kernel, such as the directory under `/lib/modules` on Linux. A machine can run kernel `6.8.0-45-generic` on version `24.04` of its distribution. A scenario that constructs a `HostFacts` record must supply both `kernel` and `kernelRelease`.

The result is the same for a whole session, so the manifest of the prelude marks `facts` with `once: session` (gdx.md, section 13.16). The first invocation on a session makes the calls of `host`, and every later invocation on that session gets its result. The operations of section 9 invoke `facts`, so a run that installs packages and starts services reads the system of a machine once.

The calls of `host`, in this order:

1. `exec.read ["uname", "-s", "-n", "-r", "-m"]`. The output is four fields separated by white space: the name of the kernel, the name of the node, the release of the kernel and the type of the machine.
2. `fs.stat "/etc/os-release"`.
3. `fs.read "/etc/os-release"`, if the second call found something. A file that does not exist is no failure.
"""

FACTS_FIELDS = """\
| `arch` | `amd64` for the type `x86_64`, `arm64` for `aarch64`; otherwise the type of the machine |
"""

FACTS_OS_FIELDS = """\
| `os.family` | The family of the first identifier of the system that the table of section 9.2 has; `os.id` without one |
| `os.major` | The number that the decimal digits at the start of `os.version` form; missing if `os.version` does not start with a digit |
"""

FACTS_USER = """\
## 8.2. facts.user

`facts.user` describes the user of its session: the user as whom the calls of `host` run.

```gdx
facts.user as me

message "The steps run as root", when: me.uid == 0
```

| Field | Type | Value |
|---|---|---|
| `name` | `string` | The name of the user |
| `uid` | `int` | The user ID |
| `home` | `string` | The variable `HOME` of a process of the session, the home directory of the user; `""` if it is not set |

The calls of `host`, in this order:

1. `exec.read ["id", "-u"]`. Its `text` is `uid`.
2. `exec.read ["id", "-un"]`. Its `text` is `name`.
3. `sh 'printf "%s" "$HOME"'` with `readOnly: true`, the `exec` of `["sh", "-e", "-c", "printf \\"%s\\" \\"$HOME\\""]` (section 3.7). Its standard output is `home`.

A `text` of the first call that is not a decimal number is the error `GDX4006`.

---

"""

STATE_INTRO = """\
# 9. State operations

`package`, `package.upgrade`, `service`, `service.restart`, `service.reload`, `user` and `user.group` make a machine have a state: packages are installed, a service runs, a user exists. They are operations of the prelude that are modules in `std/prelude` (gdx.md, section 13.16). Each works through calls of `host`, on the machine of its session.

They work with the tools of Linux, so only the profile `linux` lists them (profiles/README.md). On a session with another profile, such as the target of the entry scenario in a program for macOS, the check reports `GDX2104` at the invocation ([sessions.md](sessions.md), section 1.3).

"""

STATE_CALLS = """\
**Calls.** The section of an operation lists its calls of `host`, with their arguments and their order. The operation makes these calls and no others. Its module makes them, and an implementation can replace the module with its own code if the calls and the result stay the same.

- An `exec` call has the `cmd` that the section gives, and an `env` only where the section gives one. It has no `stdin` and no `workdir`.
- A call is a probe if it only reads: `fs.read`, `fs.stat`, and an `exec` with `readOnly: true`, as `exec.read` and `probe` give it. The calls of `facts` are probes too. Every other call is a change.
- The operation is one operation in the events of a run. Its calls are not operations of their own: they have no events, and the `calls` of a conformance case do not list them.
"""

STATE_CHANGED = """\
A change that succeeded gives `changed: true`, with two exceptions: the refresh of `package` and of `package.upgrade` does not count, and an upgrade of `package` without a known plan gives null (section 9.3). `changed` is the aggregate over the calls (gdx.md, section 16.3), which gives this table.
"""

STATE_ARGUMENTS = """\
**Arguments.** The checker binds the arguments by the types of the parameters of the module (gdx.md, section 13.16). The operation tests their values when it runs, before its first call of `host`, and fails with `GDX4005` where its section says so. A name of a package, a service, a user or a group is not empty and does not start with `-`: a tool would read such a name as an option.

**Policies.** The policies hold for the operation as a whole, and a new try starts with the first call. A deadline or a cancellation ends the call that is running (section 3.5). An operation that is a module has no contract and so no capability `reconciliation`: a try with the outcome `unknown` is not made again ([execution.md](execution.md), section 3.2).
"""

STATE_DRY_RUN = """\
**In a dry run** ([dry-run.md](dry-run.md)) the operation goes through its module. It makes its probes and leaves out its changes. No probe of these operations depends on a change of the same operation, except the plan of `package` and of `package.upgrade`, which is as old as the index of the package manager (sections 9.3 and 9.8).

| Field | Value |
|---|---|
| `status` | `"success"`, with one try |
| `changed` | `true` if a change was left out; null if only an upgrade of `package` without a known plan was; `false` otherwise |
| `output` | What a run does: the value that a run publishes after it made the changes that were left out |
"""

SYSTEM = """\
## 9.2. The system of a machine

`package`, `package.upgrade` and `service` choose their tool by the system of the machine, unless the argument `manager` names the tool. Without `manager`, they invoke `facts` first (section 8.1) and take the family from its `os.family`. With `manager`, they do not invoke `facts`, and the tool is used whatever the system is.

"""

SYSTEM_RULES = """\
The major version is `os.major`. A system without it gives `dnf`.

| Situation | Failure |
|---|---|
| The family is not in the table, also on a machine without `/etc/os-release` | `GDX5007` |
| `facts` fails | That failure |

`user` and `user.group` work with the programs of the shadow suite, such as `useradd`, which Linux has. Only the profile `linux` lists them, and the machine of a session with that profile has Linux ([sessions.md](sessions.md), sections 1.3 and 4.2), so they do not invoke `facts`. On Alpine Linux the package `shadow` provides these programs; without it, `useradd` is not found (`GDX5102`).

`facts` reads the system once for each session (section 8.1), so two operations on one machine read it once.

"""

PACKAGE_INTRO = """\
## 9.3. package

**Before installing on Arch Linux.** Selecting individual packages after a
refresh can leave the machine with a partial upgrade. The operation
does not upgrade the whole system. For example, before installing
`jq`, preview the selection against the current local package databases
with [pacman](https://man.archlinux.org/man/pacman.8.en) on the target.

```sh
pacman --sync --needed --print jq
```

This prints the proposed targets without installing them. It cannot
predict the result after another refresh. If a full system upgrade is
due, plan it separately before running the scenario.

`package` installs, upgrades or removes packages with the package manager of the system.

```gdx
package ["nginx", "curl"], refresh: true

package "nginx", version: "1.26.0-1~noble"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `names` | `list[string]` | Required. The primary argument | The names of the packages; at least one. The parameter has the marker `single`, so one name can stand alone (gdx.md, section 6.7) |
| `state` | `string` | `"present"` | `"present"`: the packages are installed. `"latest"`: they are installed in the newest version that the package manager knows. `"absent"`: they are not installed |
| `version` | `string?` | Any version | The version of the one package of `names`, as the package manager writes it. Only with one name and `state: "present"` |
| `refresh` | `bool` | `false` | Refresh the index of the package manager before an installation or an upgrade |
| `manager` | `string?` | Chosen by section 9.2 | `"apt"`, `"dnf"`, `"yum"`, `"zypper"`, `"apk"` or `"pacman"` |
| `enableRepositories` | `list[string]` | `[]` | Repositories of `dnf` or `yum` that are switched off in their configuration and that this step uses too, such as `"epel"` |

The operation fails with `GDX4005` if a name breaks the rule of section 9.1, or if a value is not one that this table allows. A name in `enableRepositories` is not empty and has no comma and no white space. If the list is not empty and the tool is not `dnf` or `yum`, the operation fails with `GDX4005` before the first probe. The manifest of the prelude gives it the default deadline of 30 minutes, `timeout: 30m` (gdx.md, section 13.16): a package manager can take long.

"""

PACKAGE_CALLS = """\
The calls, in this order:

1. `facts`, if `manager` is not given (section 9.2).
2. One probe for each name, in the order of `names`.
3. With `refresh: true`, the refresh, if one of the next two steps has a call.
4. For `"latest"`: the plan of the upgrade of the names that are installed.
5. For `"present"` and `"latest"`: the names that are not installed are installed with one call.
6. For `"latest"`: the names that were installed are upgraded with one call, unless the plan is known and has no change.
7. For `"absent"`: the names that are installed are removed with one call. `refresh` plays no part.

A probe is an `exec` call with `readOnly: true` that accepts the exit codes 0 and 1.

| Tool | `cmd` of the probe | The package is installed if |
|---|---|---|
| `apt` | `dpkg-query` `--show` `--showformat=${db:Status-Status} ${Version}\\n` *name* | The exit code is 0, and a line of the standard output is `installed`, a space and the version; with `version`, that version |
| `dnf`, `yum`, `zypper` | `rpm` `--query` `--quiet` `--whatprovides` *name*; with `version`, `rpm` `--query` `--quiet` *name*`-`*version* | The exit code is 0 |
| `apk` | `apk` `info` `--installed` *name*; with `version`, *name*`=`*version* in the place of *name* | The exit code is 0 |
| `pacman` | `pacman` `--query` *name*; with `version`, *name*`=`*version* in the place of *name* | The exit code is 0; with `"absent"`, the standard output also starts with *name* and a space |

In the format of `dpkg-query`, `\\n` stands for two characters, a backslash and the letter `n`. It is not a line feed.

| Tool | Refresh | Install | Upgrade | Remove |
|---|---|---|---|---|
| `apt` | `apt-get` `update` `-o` `DPkg::Lock::Timeout=300` | `apt-get` `install` `--yes` `-o` `DPkg::Lock::Timeout=300` `-o` `Dpkg::Options::=--force-confdef` `-o` `Dpkg::Options::=--force-confold` *names* | `apt-get` `install` `--only-upgrade` `--yes`, then the options of the installation and *names* | `apt-get` `remove` `--yes` `-o` `DPkg::Lock::Timeout=300` *names* |
| `dnf`, `yum` | *tool* `makecache` | *tool* `install` `--assumeyes` *names* | *tool* `upgrade` `--assumeyes` *names* | *tool* `remove` `--assumeyes` *names* |
| `zypper` | `zypper` `--non-interactive` `refresh` | `zypper` `--non-interactive` `install` *names* | `zypper` `--non-interactive` `update` *names* | `zypper` `--non-interactive` `remove` *names* |
| `apk` | `apk` `update` | `apk` `add` *names* | `apk` `upgrade` *names* | `apk` `del` *names* |
| `pacman` | `pacman` `--sync` `--refresh` | `pacman` `--sync` `--noconfirm` `--needed` *names* | `pacman` `--sync` `--noconfirm` and the names from the plan | `pacman` `--remove` `--noconfirm` *names* |

The plan is an `exec` call with `readOnly: true` and the `env` entry `LC_ALL` with the value `C`.

| Tool | Plan |
|---|---|
| `apt` | The upgrade, with `--simulate` before *names* |
| `dnf`, `yum` | *tool* `upgrade` `--assumeno` *names* |
| `zypper` | `zypper` `--xmlout` `--non-interactive` `update` `--dry-run` *names* |
| `apk` | `apk` `upgrade` `--simulate` *names* |
| `pacman` | `pacman` `--query` `--upgrades` *names* |

Of the plan the operation reads only how many packages the tool changes, as the last column of the table of plans in section 9.8 says. The plan is known if the tool gives this number. `dnf` and `yum` end their plan with 0 or 1, as in section 9.8, and an error of theirs, which has the code 1 and no table, fails the operation with `GDX5101`.

- Every word of a cell is one element of `cmd`. *names* stands for the names that the call is for, in the order of `names`, each as one element. *tool* is `dnf` or `yum`.
- With `enableRepositories`, every call of `dnf` and `yum` in these two tables except the removal has the option `--enablerepo=`*repository* for each of its names, in their order, before *names*.
- With `version`, the name in the installation is *name*`=`*version* for `apt`, `apk` and `pacman`, and *name*`-`*version* for the others. Before it, the installation of `apt` has the option `--allow-downgrades`, and that of `zypper` the option `--oldpackage`, so that a version lower than the installed one is installed too, as in a rollback.
- Every call of `apt-get` has `-o DPkg::Lock::Timeout=300`: it waits up to 300 seconds for the lock of the package manager, which a timer of the system can hold, and does not fail at once. No call has an option that overrides a held package: such a package stays as it is, and a change that needs another version of it fails.
- The calls of `apt-get` that change something have the `env` entry `DEBIAN_FRONTEND` with the value `noninteractive`. No other call than these and the plan has an `env`.
- `pacman` has no plan that counts packages. Its call lists each of the names that has a newer version, as in `jq 1.8.1-1 -> 1.8.2-1`. The operation upgrades these packages, by the names in the list, so the plan is always known. A line that ends with `[ignored]` is a held package and does not count. The call ends with 1 if nothing is newer, and also after an error, which it writes as a line that starts with `error: `: the operation then fails with `GDX5101`. A call of `--sync` with all names would be no plan: it gives a package an older version if the index is older than the machine.
- `pacman --query` also finds a package that provides *name*, as `bash` provides `sh`. For `"absent"` only a package with this name counts, because `pacman` removes no other one. A group, such as `xorg-apps`, is no package: its name is never installed, so the operation changes something in every run.
- `pacman` keeps one version of a package in its index, so `version` can only name that one.
- `pacman` removes no package that another one needs, and the operation then fails with `GDX5101`. It also fails at once if another call of `pacman` holds the lock.
- Arch Linux supports an upgrade of the whole system only. After `refresh: true` an installed package can be older than the index, and a new package can need the newer one. `package.upgrade` with `refresh: true` before the installation avoids that.
- With these options `apt-get` keeps a configuration file that exists on the machine when a package brings its own.
- The refresh call is a change, but it does not count for `changed` (section 9.1). An installation, a removal and an upgrade with a known plan give `true`. Without a known plan the upgrade runs all the same and gives null, so it alone notifies no handler (gdx.md, section 27.1).
- An upgrade of the named packages can change packages that they need. The plan counts them, so `changed` is `true` also if only such a package gets another version.
- In a dry run the plan is made, because it only reads, and `changed` is known. The refresh is left out, so the plan is as old as the index of the package manager.

The operation trusts the exit code of the package manager. It does not probe again after a change.

| The packages | Result |
|---|---|
| Have the state, with `"present"` or `"absent"` | `success`, `changed: false`, without a change |
| Some are not installed, with `"present"` or `"latest"` | `success`, `changed: true`. `installed` names them |
| Are all installed, with `"latest"`, and the plan has a change | `success`, `changed: true`, after the upgrade |
| Are all installed, with `"latest"`, and the plan has no change | `success`, `changed: false`, without an upgrade |
| Are all installed, with `"latest"`, and the plan is unknown | `success`, `changed: null`, after the upgrade |
| Some are installed, with `"absent"` | `success`, `changed: true`. `removed` names them |
| A value is not valid | `GDX4005` |
| The system has no tool | `GDX5007` |
| The package manager cannot plan the upgrade | `GDX5101`, `changed: false` |
| A change ends with another code than 0 | `GDX5101`, `changed: null` |

"""

SERVICE_INTRO = """\
## 9.4. service

`service` starts or stops a service, and says whether the service starts when the machine starts.

```gdx
service "nginx", state: "started", enabled: true
```

"""

SERVICE_ACTIONS = """\
## 9.5. service.restart and service.reload

`service.restart` restarts a service. `service.reload` makes a service that runs read its configuration again, and starts a service that does not run. Both are actions, not states: they act every time, so a handler is their usual place.

```gdx
handler reloadNginx:
    service.reload "nginx"

file "/etc/nginx/conf.d/app.conf":
    content: "server { listen 8080; }\\n"
    notify: reloadNginx
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the service, as for `service` |
| `manager` | `string?` | Chosen by section 9.2 | As for `service` |

The rules of `service` for the name and for `manager` hold (`GDX4005`). Neither operation has an output.

The calls, in this order:

1. `facts`, if `manager` is not given (section 9.2).
2. For `service.restart`: `restart`, without a probe. For `service.reload`: the probe "active", then `reload` if the service is active, and `start` otherwise.

The commands are those of the table of section 9.4. `changed` is `true` whenever the operation succeeds. A change that ends with another code than 0 is `GDX5101`.

## 9.6. user

`user` makes a user account exist with the given properties, or not exist.

```gdx
user "app":
    description: "Report service"
    system: true
    shell: "/usr/sbin/nologin"
    groups: "docker"
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the user |
| `uid` | `int?` | The system chooses the ID of a new user, and an existing user keeps its own | The user ID |
| `group` | `string?` | As for `uid` | The primary group: a name, or a group ID in decimal digits |
| `groups` | `list[string]?` | A new user gets none, and an existing user keeps its own | The supplementary groups, by name. The parameter has the marker `single` (gdx.md, section 6.7) |
| `append` | `bool` | `false` | `true`: the user gets `groups` in addition to the groups that it has. `false`: the user has exactly `groups` |
| `description` | `string?` | As for `uid` | The complete account description. An empty string clears the field |
| `shell` | `string?` | As for `uid` | The login shell |
| `home` | `string?` | As for `uid` | The home directory. A change does not move the files of the old one |
| `system` | `bool` | `false` | `true`: a new user is a system account, and gets no home directory. It changes nothing for an existing user |
| `state` | `string` | `"present"` | `"present"`: the user exists. `"absent"`: it does not |

A description can contain spaces and commas. The operation compares the whole fifth field of the account entry. An omitted or null description leaves that field alone. Removing an account does not update its description.

The operation has no output. It fails with `GDX4005` before the first call if any of the following holds.

- `name`, `group` or an element of `groups` is empty, starts with `-`, or holds a colon, a comma or white space.
- `description` holds a colon, a carriage return, a line feed or a NUL.
- `shell` or `home` holds a colon or a line feed.
- `state` is neither `"present"` nor `"absent"`.

The calls, in this order:

1. The probe `getent` `passwd` *name*, an `exec` call with `readOnly: true` that accepts the exit codes 0 and 2. The user exists if the code is 0. Its entry is the `text` of the call: seven fields separated by `:`, the name, the password, the user ID, the group ID, a comment, the home directory and the shell. An entry of another form is `GDX5006`.
2. If the user exists, `state` is `"present"`, and `group` or `groups` is given: the probe `getent` `group`, which lists every group, one on each line. A line has four fields separated by `:`: the name, the password, the group ID and the members, separated by `,`. A line of three fields is a group without members: `getent` of Alpine Linux 3.20 leaves out the last colon.
3. For `"present"`, if the user does not exist: `useradd`, the options of the table for which the second column holds, and *name*.
4. For `"present"`, if the user exists and an option differs by the third column: `usermod`, the options that differ, and *name*.
5. For `"absent"`, if the user exists: `userdel` *name*. It removes neither the home directory nor the other files of the user.

| Option | `useradd` | `usermod` |
|---|---|---|
| `--uid` *uid* | `uid` is given | The user ID of the entry is not *uid* |
| `--gid` *group* | `group` is given | No line of step 2 with the name or the group ID `group` has the group ID of the entry |
| `--append` | Never | `append` is true and `--groups` differs |
| `--groups` and the elements of `groups`, separated by `,` | `groups` is given | With `append`, a group of `groups` does not list the user among its members. Without it, the groups that list the user are not exactly those of `groups` |
| `--comment` *description* | `description` is given | The whole fifth field differs from *description* |
| `--shell` *shell* | `shell` is given | The shell of the entry is not *shell* |
| `--home-dir` *home* for `useradd`, `--home` *home* for `usermod` | `home` is given | The home directory of the entry is not *home* |
| `--system` | `system` is true | Never |
| `--create-home` | `system` is false | Never |

- The options stand in the order of the table. An option and its value are two elements of `cmd`.
- A group does not list a user whose primary group it is, so `groups` names the supplementary groups only.
- A group of `--gid` or of `--groups` that does not exist makes `useradd` or `usermod` fail: `GDX5101`.

| The user | Result |
|---|---|
| Exists and differs in nothing; or does not exist, with `"absent"` | `success`, `changed: false` |
| Does not exist, with `"present"` | `success`, `changed: true` |
| Exists and differs; or exists, with `"absent"` | `success`, `changed: true` |
| A value is not valid | `GDX4005` |
| A change ends with another code than 0 | `GDX5101` |

## 9.7. user.group

`user.group` makes a group of users exist, or not exist. Its name is not `group`, which is the word for a group of steps.

```gdx
user.group "app", gid: 990
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `name` | `string` | Required. The primary argument | The name of the group |
| `gid` | `int?` | The system chooses the ID of a new group | The group ID |
| `system` | `bool` | `false` | `true`: a new group is a system group |
| `state` | `string` | `"present"` | `"present"`: the group exists. `"absent"`: it does not |

The operation fails with `GDX4005` if the name breaks the rule of `user` for a name, or if `state` is not one of its two values. It has no output.

The calls, in this order:

1. The probe `getent` `group` *name*, an `exec` call with `readOnly: true` that accepts the exit codes 0 and 2. The group exists if the code is 0. Its group ID is the third field of the `text`, separated by `:`.
2. For `"present"`, if the group does not exist: `groupadd`, then `--gid` *gid* if `gid` is given, then `--system` if `system` is true, then *name*.
3. For `"absent"`, if the group exists: `groupdel` *name*.

A group that exists with another group ID than `gid` fails the operation with `GDX5006`, and nothing changes. The files of the members would keep the old group ID, so the operation does not change it.

| The group | Result |
|---|---|
| Exists with the group ID, or without `gid`; or does not exist, with `"absent"` | `success`, `changed: false` |
| Does not exist, with `"present"` | `success`, `changed: true` |
| Exists, with `"absent"` | `success`, `changed: true` |
| Exists with another group ID | `GDX5006` |
| A value is not valid | `GDX4005` |

## 9.8. package.upgrade

`package.upgrade` upgrades every installed package with the package manager of the system. It asks the package manager for its plan first. The plan says what changes, also in a dry run, and an upgrade that would remove a package does not start.

```gdx
session root: sudo

root.package.upgrade as upgrade:
    refresh: true

root.reboot:
    when: upgrade.output.rebootRequired == true
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `refresh` | `bool` | `false` | Refresh the index of the package manager before the plan |
| `allowRemove` | `bool` | `false` | `true`: the upgrade may remove an installed package |
| `manager` | `string?` | Chosen by section 9.2 | As for `package` |

It has no primary argument. The operation fails with `GDX4005` if `manager` is not one of the values of `package`. The manifest of the prelude gives it the default deadline of one hour, `timeout: 1h`: the upgrade of a whole system takes longer than that of a package.

The output is a record.

| Field | Type | Value |
|---|---|---|
| `upgraded` | A list of records with `name`, `version` and `oldVersion` | The packages that get another version |
| `installed` | A list of records with `name` and `version` | The packages that are new: a new version of another package needs them |
| `removed` | A list of records with `name` and `version` | The packages that go. Without `allowRemove` it is empty |
| `rebootRequired` | `bool?` | Whether the machine needs a restart. Null if the machine does not say it |

The names and the versions are those of the package manager, such as `1.26.3-2` for `apt` and `1:1.26.3-1.el9` for `dnf`. A package that is installed for two architectures and changes in the same way for both has one element.

**The calls**, in this order:

1. `facts`, if `manager` is not given (section 9.2).
2. With `refresh: true`, the refresh of section 9.3.
3. The list of the installed packages. It gives the old versions.
4. The plan.
5. The upgrade, if the plan has a change.
6. The list again, only without a plan (see below).
7. The question whether the machine needs a restart.

Calls 3 and 4 are `exec` calls with `readOnly: true`. Call 7 has it if nothing was upgraded.

| Tool | List | Plan | Upgrade |
|---|---|---|---|
| `apt` | `dpkg-query` `--show` `--showformat=${db:Status-Status} ${Package} ${Version} ${Architecture}\\n` | The upgrade, then `--simulate` | `apt-get` `upgrade` `--with-new-pkgs` `--yes`, then the options of the installation of section 9.3 |
| `dnf` | `rpm` `--query` `--all` `--queryformat` `%{NAME} %\\|EPOCH?{%{EPOCH}:}\\|%{VERSION}-%{RELEASE} %{ARCH}\\n` | `dnf` `upgrade` `--assumeno` | `dnf` `upgrade` `--assumeyes` |
| `yum` | As for `dnf` | `yum` `upgrade` `--assumeno` | `yum` `upgrade` `--assumeyes` |
| `zypper` | As for `dnf` | `zypper` `--xmlout` `--non-interactive` `update` `--dry-run` | `zypper` `--non-interactive` `update` |
| `apk` | `apk` `info` `--verbose` | The upgrade, then `--simulate` | `apk` `upgrade` `--no-self-upgrade` |
| `pacman` | `pacman` `--query` | `pacman` `--sync` `--sysupgrade` `--print` `--print-format` `%n %v %a %R` | `pacman` `--sync` `--sysupgrade` `--noconfirm` |

- With `allowRemove: true`, the plan and the upgrade have `dist-upgrade` in the place of `upgrade` `--with-new-pkgs` for `apt`, and in addition `--allowerasing` for `dnf` and `--force-resolution` for `zypper`, as the last word. `yum`, `apk` and `pacman` have no such option: only the test of the plan is left out.
- In the format of a list, `\\n` stands for two characters, as in section 9.3.
- An upgrade can install new packages, also without `allowRemove`: a new kernel of Debian and Ubuntu is a package of its own.
- Without `--no-self-upgrade`, `apk` would upgrade itself first and then make another plan.
- The rules of section 9.3 for `apt-get`, its options, its `env` and a held package hold here too.
- The operation upgrades within the release of the system. It does not move a machine to the next release.

**The plan.** The plans are texts for people, so the call has the `env` entry `LC_ALL` with the value `C`, and what it prints is not trusted without a test.

| Tool | A change in the plan | The number of changes |
|---|---|---|
| `apt` | A line that starts with `Inst`, `Remv` or `Purg` | The line with `upgraded`, `newly installed` and `to remove` |
| `dnf`, `yum` | A row of the table below `Installing`, `Upgrading`, `Updating`, `Downgrading` or `Removing`, and a line with `replacing`, which names a package that goes | The lines after `Transaction Summary`. With the exit code 0, the line `Nothing to do.` or `No packages marked for update` stands for 0 |
| `zypper` | An element `solvable` of the type `package` in `to-install`, `to-upgrade`, `to-downgrade` or `to-remove` | `packages-to-change` of `install-summary` |
| `apk` | A line such as `(2/9) Upgrading musl (1.2.5-r0 -> 1.2.5-r4)`, also with `Installing`, `Purging`, `Downgrading` or `Replacing` | The number after the `/`; without such a line, 0 |
| `pacman` | A line with the name, the version, the architecture and the names that the package replaces. An installed package with such a name goes, unless the plan has a line for it too. A name can have a condition for the version, as in `aa<3`: see below | The number of the lines |

- The plan is known if it has as many changes as the tool says, and if every package that it upgrades is in the list of the installed packages. Otherwise the plan is unknown: a tool with another version can print something that these rules do not cover.
- `dnf` and `yum` end their plan with 1, because the question whether they go on gets the answer no. An error has the same code, but no table: the operation then fails with `GDX5101`, and its message has the standard error of the tool.
- A package can go on naming what it replaced long ago, with a condition such as `aa<3`. If an installed package has the name and no line of its own, the operation asks with an `exec` call of `pacman` `--deptest` and all these conditions, with `readOnly: true`, the `env` entry `LC_ALL` with the value `C` and the exit codes 0 and 127. It prints the conditions that are not met, and their packages stay.
- `yum` also saves its plan in a file in `/tmp`, for its command `load-transaction`. Nothing uses the file.

**What counts as a removal.** A package is removed if the plan takes it away and brings no package with the same name. So these are removals:

- A package that a package with another name replaces, as `Obsoletes` of an RPM does. Its files can come back under the new name, but a scenario or a person knows it by the old one.
- A dependency that `apk` purges because nothing needs it any more.
- A package that stands in the way of an upgrade. `pacman` does not name it in its plan and does not remove it: the upgrade fails with `GDX5101` and changes nothing.

An old kernel is no removal if `dnf` takes it away for a new one with the same name: it is an element of `upgraded`. If both packages have an architecture and it is another one, they are not the same package.

Without `allowRemove`, the operation fails with `GDX5006` before the upgrade if the plan removes a package, and the message names every such package. It fails with `GDX5006` too if the plan is unknown. `apt-get upgrade` never plans such a removal: it keeps the package back, and the operation does not name it.

With `allowRemove: true` and an unknown plan, the upgrade runs. `changed` and the output then come from the two lists.

**rebootRequired.**

| Tool | The question | `true` | `false` |
|---|---|---|---|
| `apt` | `sh` `-c` with the first script below: `/run/reboot-required` and the files of the programs that write it | The file exists | It does not exist, but a program that would write it does: `/usr/share/update-notifier/notify-reboot-required` of the package `update-notifier-common`, or `/etc/kernel/postinst.d/unattended-upgrades` of the package `unattended-upgrades`, which notices a new kernel only |
| `dnf` | `dnf` `needs-restarting` `-r` | Exit code 1, and `Reboot is required` in the standard output | Exit code 0 |
| `yum` | `needs-restarting` `-r`, of the package `yum-utils` | As for `dnf` | Exit code 0 |
| `zypper` | `zypper` `--non-interactive` `needs-rebooting` | Exit code 102 | Exit code 0 |
| `apk` | None | | |
| `pacman` | `sh` `-c` with the second script below: whether a package owns the kernel that runs | No package owns it, and one owns another kernel. An upgrade of the kernel removes the files of the old one | A package owns it |

```sh
if [ -e /run/reboot-required ]; then echo yes; elif [ -e /usr/share/update-notifier/notify-reboot-required ] || [ -e /etc/kernel/postinst.d/unattended-upgrades ]; then echo no; fi
```

```sh
if pacman -Qqo "/usr/lib/modules/$(uname -r)/vmlinuz" >/dev/null 2>&1; then echo no; elif [ -n "$(pacman -Qqo /usr/lib/modules/*/vmlinuz 2>/dev/null)" ]; then echo yes; fi
```

- Everything else is null, never `false`: a program that is not installed, or an answer that the table does not have. `dnf` without its plugin ends with 1 too, so the exit code alone does not count.
- The call has the `env` entry `LC_ALL` with the value `C`. If it fails, the operation does not.
- The value is about the machine, not about this upgrade. After a run that changed nothing it can be `true`, because the restart after an earlier upgrade is still pending.

**In a dry run** the plan is made, because it only reads. `changed`, `upgraded`, `installed` and `removed` are known, and an upgrade that would remove a package fails as in a run. The refresh is left out. So the plan is as old as the index of the package manager, although `dnf`, `yum` and `zypper` can fetch an index that expired. `rebootRequired` is unknown if the plan has a change, and known if it has none.

**Another process** that changes packages at the same time is not kept out between the plan and the upgrade. The upgrade can then do something else than the plan, and without a plan the change of the other process is in the lists. The lock of the package manager covers each call, not the operation.

| The machine | Result |
|---|---|
| Has the newest versions that the package manager knows | `success`, `changed: false`, and the three lists are empty |
| Has a package with a newer version | `success`, `changed: true` |
| Would lose a package, and `allowRemove` is `false` | `GDX5006`, `changed: false` |
| Has a package manager whose plan cannot be read, and `allowRemove` is `false` | `GDX5006`, `changed: false` |
| The manager is not valid | `GDX4005` |
| The system has no tool | `GDX5007` |
| A call before the upgrade, or the upgrade, ends with a code that is not accepted, as for a lock that is held too long or an installation that was interrupted | `GDX5101`. `changed` is null for the upgrade |

## 9.9. Left out

- Repositories and their keys. The standard packages `std/apt` and `std/yum` add them (std.md).
- A hold of a package, the removal of the configuration files of a package, and a version lower than the installed one with `yum`, which does not install it.
- Other package managers and service managers.
- Masked units, units of a user, and unit files. The standard package `std/systemd` keeps unit files and reloads the service manager.
- A password of a user, the removal of its home directory, and a change of the group ID of a group.
- Scheduled jobs.
- A check after a change that the machine has the wanted state.
"""


def state_operations(text):
    """Sections 8 and 9 of operations.md: facts, facts.user and the state
    operations, ported from the GDX text of the same sections."""
    facts = between(text, "# 8. facts\n", "---\n\n# 9. State operations").removeprefix("# 8. facts\n")
    facts = replace(facts, between(facts, "\n\nIt is a composed operation", "| Field | Value |"),
                    "\n" + FACTS_EXAMPLE + "\n")
    facts = replace(facts, "describes the machine of its session, or the machine that runs the engine. "
                    "It has no arguments and changes nothing: `changed` is `false`. ",
                    "describes the machine of its session. ")
    kernel = "| `kernel` | The name of the kernel, for example `Linux` |\n"
    facts = replace(facts, kernel,
                    kernel + "| `kernelRelease` | The third field of the same `uname` result, including any suffix. "
                    "For example, `6.8.0-45-generic` on Linux or `25.0.0` on Darwin |\n")
    facts = replace(facts, "Without the file, the release of the kernel |",
                    "Without the file, `kernelRelease` |")
    facts = replace(facts, "| `machine` | The type of the machine, for example `x86_64` |\n",
                    "| `machine` | The type of the machine, for example `x86_64` |\n" + FACTS_FIELDS)
    facts = replace(facts, "| `os.codename` | `VERSION_CODENAME` of the file; missing without it |\n",
                    "| `os.codename` | `VERSION_CODENAME` of the file; missing without it |\n" + FACTS_OS_FIELDS)
    facts = replace(facts, "escapes it.\n", "escapes it. If a key stands on several lines, the last one "
                    "counts, as when a shell reads the file.\n")
    facts = replace(facts, "| `readfile` fails other than with `GDX5201` | That of the failure |",
                    "| `fs.stat` or `fs.read` fails | That of the failure. A link to nothing at the path "
                    "is `GDX5201` |")

    old = between(text, "# 9. State operations", "\n## 9.6. Left out")
    rules = between(old, "## 9.1. Rules for all of them", "**Calls.**")
    rules += STATE_CALLS + "\n"
    rules += between(old, "**Probe, compare, change.**", "**changed.**")
    rules = replace(rules, "The states `restarted` and `reloaded` of `service` are the exception: they are "
                    "actions, and they act every time.",
                    "`service.restart` and `service.reload` are the exceptions: they act every time.")
    rules += "**changed.** " + STATE_CHANGED + "\n"
    rules += between(old, "| The operation | `changed` |", "**Failures.**")
    rules = replace(rules, "| Made at least one change, and no call failed | `true` |",
                    "| Made at least one change that counts, and no call failed | `true` |\n"
                    "| Made an upgrade of `package` without a known plan and no other change that counts, "
                    "and no call failed | Null |")
    failures = between(old, "**Failures.**", "**Arguments.**")
    failures = replace(failures, "Its position is the operation.", "Its position is the invocation.")
    rules += failures + STATE_ARGUMENTS + "\n"
    rules += between(old, "**Privileges.**", "**In a dry run**") + STATE_DRY_RUN + "\n"
    rules += between(old, "The operation is planned if a change was left out", "## 9.2.")

    system = between(old, "The identifiers of the system are", "The major version is")
    system = replace(system, "| `alpine` | `alpine` |\n",
                     "| `alpine` | `alpine` |\n| `arch` | `arch` |\n")
    system = replace(system, "| `alpine` | `apk` | `openrc` |\n",
                     "| `alpine` | `apk` | `openrc` |\n| `arch` | `pacman` | `systemd` |\n")
    package = between(old, "The output is a `PackageChanges` record.", "The calls, in this order:")
    package = replace(package, "The output is a `PackageChanges` record.", "The output is a record.")
    service = ("| Argument | Type | Without it | Meaning |\n|---|---|---|---|\n"
               + between(old, "| `name` | `string` | Required. The primary argument | The name of the service",
                         "The calls, in this order:"))
    service = replace(service, "| `state` | `string` | The service is left as it is | `\"started\"`, "
                      "`\"stopped\"`, `\"restarted\"` or `\"reloaded\"` |",
                      "| `state` | `string?` | The service is left as it is | `\"started\"` or `\"stopped\"` |")
    service = replace(service, "| `enabled` | `bool` |", "| `enabled` | `bool?` |")
    service = replace(service, "| `manager` | `string` |", "| `manager` | `string?` |")
    service = replace(service, "- At least one of `state` and `enabled` is given. Otherwise the operation fails "
                      "with `GDX4005` before it starts, at the operation. This is tested when the operation "
                      "is about to start; the checker does not report it.\n"
                      "- A name contains no `/` (`GDX4005`), in addition to the rule of section 9.1.\n",
                      "The operation fails with `GDX4005` if neither `state` nor `enabled` is given, if the "
                      "name breaks the rule of section 9.1 or contains a `/`, or if a value is not one that "
                      "this table allows.\n")
    service = replace(service, "The output is a `ServiceChanges` record.", "The output is a record.")
    service = replace(service, "`\"start\"`, `\"stop\"`, `\"restart\"`, `\"reload\"` |", "`\"start\"`, `\"stop\"` |")
    calls = between(old, "1. `readfile \"/etc/os-release\"`, if `manager` is not given (section 9.2).\n2. If "
                    "`enabled`", "`restarted` and `reloaded` are for handlers")
    calls = replace(calls, "1. `readfile \"/etc/os-release\"`, if `manager` is not given (section 9.2).",
                    "1. `facts`, if `manager` is not given (section 9.2).")
    calls = replace(calls, between(calls, "3. If `state` is given, by this table.", "| | `systemd` | `openrc` |"),
                    "3. If `state` is given: the probe \"active\". For `\"started\"`, if the service is not "
                    "active: `start`. For `\"stopped\"`, if the service is active: `stop`.\n\n")
    calls = replace(calls, "- A probe that is an `exec` call accepts every exit code.",
                    "- A probe that is an `exec` call is a `probe` (section 3.8): it accepts every exit code.")
    calls += ("A change gives `changed: true`.\n\n"
              "| The service | Result |\n"
              "|---|---|\n"
              "| Has the state and the setting | `success`, `changed: false`, and `actions` is empty |\n"
              "| Differs in its state or in its setting | `success`, `changed: true` |\n"
              "| A value is not valid | `GDX4005` |\n"
              "| The system has no tool | `GDX5007` |\n"
              "| A change ends with another code than 0, as for a service that the machine does not know "
              "| `GDX5101` |\n\n")
    return (FACTS_INTRO + facts.lstrip("\n") + FACTS_USER + STATE_INTRO + rules + SYSTEM + system + SYSTEM_RULES
            + PACKAGE_INTRO + package + PACKAGE_CALLS + SERVICE_INTRO + service + "The calls, in this order:\n\n"
            + calls + SERVICE_ACTIONS)


ARGUMENTS_TOGETHER = """\
**Arguments that do not go together.** The section of an operation can name arguments that the operation refuses together, such as `state: "absent"` with `content` for `file` (section 4.2). Each value is valid on its own, so the binding accepts it, and the checker does not report the combination. The operation tests it when its try starts, before its first call of `host`:

- The try fails with `GDX4005`, at the operation. The result is that of the row "The operation failed", with the outcome `notStarted`: `attempts` is 1, and `changed` is `false`.
- The operation has started: it has a `started` event and an entry in `calls` of a run case. It makes no call of a machine.
- It is not tried again, whatever `attempts` says: the failure is one of the binding (execution.md, section 3.2).
"""

BACKUP_RULES = """\
3. Otherwise the engine calls `fs.stat` on `backup`. If something is there that is not a regular file, a symbolic link included, the operation fails with `GDX5203`. A copy is never written through a link, because the link could lead to `path` itself, and then no old copy would remain.
4. Then the engine writes `path`. The write makes the copy at step 9 of the new file: the new file is compared with the target, and the old content is copied only if the two differ. The copy is written as `writefile` writes a file, with the owner, the group and the mode that the rules after this list give it. Only then does the new file take the place of the target. A value and a stream follow this order alike. Content that is the same (rules 6 and 7) gives no copy, and neither does a link to nothing.
5. A failure in rules 2 to 4 fails the operation before the new file takes the place of the target, and `changed` is `false`, whatever the failure is. A copy that cannot be written fails the operation with the code of that write. The new file is removed, and the target is as it was.

The owner, the group and the mode of the copy give no user a right that the old file did not give:

- It gets the ACL, the extended attributes, the owner and the group of the old file, and then its mode without the bits above `0o777`: the copy has no set-user-ID, set-group-ID or sticky bit. The content can come from a user who may write the old file, and a copy that belongs to `root` and keeps the set-user-ID bit would run it as `root`.
- If `path` is a symbolic link, or if the machine cannot give the copy this ACL, this owner or this group, the copy belongs to the user of the session and has the mode `0o600` and no ACL. This is no failure.
- A copy that is there already is replaced. The new one takes no owner, no group, no mode, no ACL and no attribute from it.

On a machine with SELinux, the copy gets its label as every file that `writefile` writes, for the path of `backup`: a copy that replaces an old copy keeps its label, and otherwise it gets the label that the policy has for its path. If the machine refuses the label of the old copy, the operation fails with `GDX5202`, as for the new file, and the target is as it was. A problem with the label is only a warning if no copy was there.

A hook that puts the copy back with `mv` restores the owner, the group and the mode with it, except in the second case. It sets a bit above `0o777` itself.

"""


def edit_operations(text, read):
    """The core operations on processes and the end of a run."""
    # A stream is read once, by the write, so the engine cannot compare it
    # before. The write makes the copy after the new file is compared with
    # the target and before the new file takes its place, for a value and a
    # stream alike (rnclang/rnclang#205). A copy that fails leaves the target
    # as it was. The machine copies the old file, so the engine no longer
    # reads it.
    text = replace(text, between(text, "3. Otherwise the engine calls `readfile` on `path`.",
                                 "The copy is replaced every time the content changes"), BACKUP_RULES)
    text = replace(text, "It belongs to [gdx.md](gdx.md), Version 2, Draft 3.",
                   "It belongs to [gdx.md](gdx.md), language version 1.")
    # Behind ssh a process has no terminal, and the rule is the same for
    # every machine (rnclang/rnclang#463).
    text = replace(text, "It never reads from the terminal of the engine.\n",
                   "It never reads from the terminal of the engine.\n"
                   "- The process has no terminal, on no machine. A program that wants to ask a question on `/dev/tty`, "
                   "such as `ssh` for a passphrase, cannot open it. What it does then is its own matter: most "
                   "programs fail with a message.\n"
                   "- On the machine of the engine, `SIGINT`, `SIGQUIT` and `SIGTERM` end the process unless it "
                   "handles them, also if the engine was started with one of them ignored. A shell without job "
                   "control does that behind `&`. `SIGHUP` stays as the engine has it, for `nohup`.\n")
    # Arguments that do not go together: when they fail, with which result,
    # and whether a call is listed (rnclang/rnclang#285).
    text = replace(text, "In the last row it keeps the value that the operation gave it.\n",
                   "In the last row it keeps the value that the operation gave it.\n\n"
                   + ARGUMENTS_TOGETHER)
    text = replace(text, "1. `backup` must not be `path` (`GDX4005`).",
                   "1. `backup` must not be `path` (`GDX4005`, as arguments that do not go "
                   "together, section 1.3).")
    # A step has a title, not a description (language.md, section 12.8).
    text = replace(text, "| The guard, the description or an argument cannot be evaluated,",
                   "| The guard, the title or an argument cannot be evaluated,")
    text = replace(text, "| The guard, the description, an argument, `output` or `outputs` of an operation;",
                   "| The guard, the title, an argument, `output` or `outputs` of an operation;")
    intro = between(text, "It defines what the primitive operations do", "\n\nThe rules for `host`")
    text = replace(text, intro,
                   "It defines what the operations do, what their results hold and how they fail. "
                   "This part covers `message`, `sleep`, `fail`, `prompt`, `prompt.secret`, "
                   "the operations `exec`, `sh`, `probe` and `random.string` of the interface "
                   "`host`, and its operations "
                   "on files: `fs.read`, `file`, `fs.stat`, `fs.list`, `fs.bytes`, "
                   "`directory` and `link`. "
                   "[contracts/core.yaml](contracts/core.yaml) holds their contracts. "
                   "`facts`, `facts.user`, `package`, `package.upgrade`, `service`, `service.restart`, `service.reload`, "
                   "`user`, `user.group`, `file.line` and `file.block` are operations of the prelude that "
                   "are modules in `std/prelude` ([gdx.md](gdx.md), section 13.16).")

    # 1. The result of an operation
    text = replace(text, "`Status` and `Outcome` in gdx.md, section 16.1, are names for the type "
                   "`string` with the values above.",
                   "`status` and `outcome` are strings with the values above.")
    text = replace(text, "The checker does not test the string on the other side.",
                   "The checker does not test the string on the other side.\n\n"
                   "The common fields, from `status` to `output`, are a closed set for a language "
                   "version. A contract cannot add one; only a later version of the language can "
                   "(gdx.md, section 16.1).")
    text = replace(text, "It can also be an argument of `json`, an element of a list or an argument of a module.",
                   "It can also be an element of a list.")
    text = replace(text, ". A failure of an extension has the code that the extension gives it |", " |")
    text = replace(text, "---\n\n# 3. exec", CAPABILITIES + "# 3. exec")

    # 3. Processes.
    text = replace(text, "No shell is involved.",
                   "No shell is involved.\n\n"
                   "`exec.read` is the short form of `exec` with `readOnly: true` "
                   "([gdx.md](gdx.md), section 39.11). This is an assertion by the author. "
                   "A program can still change state. The engine reports `changed: false`, "
                   "runs the program in a dry run and treats another try as safe after an "
                   "unknown outcome (section 2.1). All policies apply as for the long form.\n\n"
                   "The result and `okCodes` are those of `exec`. In particular, exit code 1 "
                   "fails with `GDX5101` unless the author accepts it. Only `probe` accepts "
                   "every exit code by default and supplies the field `ok` (section 3.8).")
    text = replace(text, "The process gets the environment of the engine, with the entries of `env` added.",
                   "The process inherits the environment of the engine except for `VAULT_TOKEN`, "
                   "`VAULT_SECRET_ID`, the variables `RUNCIL_SECRET_…` and any variable that supplied "
                   "a secret ([secrets.md](secrets.md), section 8). The engine then adds the "
                   "entries of `env`. "
                   "With `--otlp`, the variables with the headers for the collector are left out "
                   "too ([otlp.md](otlp.md), section 1).")
    text = replace(text, "as events (README.md)", "as `output` events, when the tool is asked for them "
                   "([events.md](events.md), section 3)")
    text = replace(text, "| The process | `status` | `outcome` | `exitCode` | `stdout`, `stderr` |",
                   "| The process | `status` | `outcome` | `exitCode` | `stdout`, `stderr`, `text` |")
    text = replace(text, "the author's `readOnly: true` makes it `false`.\n",
                   "the author's `readOnly: true` makes it `false`.\n\n"
                   "`text` is `stdout` without white space at its end: `trim` of "
                   "[portability.md](portability.md), section 2.3, applied to the end only. "
                   "It is present when `stdout` is. A program that prints one line gives that "
                   "line, without its line feed:\n\n"
                   "```gdx\n"
                   "exec \"hostname\" as host\n\n"
                   "message \"Host: $(host.text)\"\n"
                   "```\n")
    text = replace(text, "| `stdout`, `stderr` | Present, with what was read until the process ended |",
                   "| `stdout`, `stderr`, `text` | Present, with what was read until the process ended |")
    text = replace(text, "has no `stdout`, `stderr`, `exitCode` and no output",
                   "has no `stdout`, `stderr`, `text`, `exitCode`, `ok` or output")
    text = replace(text, "A skipped process gives the result of a step whose guard is false",
                   "A process skipped before the first try gives the result of a step whose guard is false")
    text = replace(text, "The check is made on every try. Policies such as `timeout` cover it.",
                   "The check is made before each try. Policies such as `timeout` cover it. "
                   "If the path prevents a retry after a failure, no new try starts. "
                   "The failure stands, including its error, outcome and process fields. "
                   "The number of tries and the aggregate of `changed` cover the tries made "
                   "so far. The time includes the wait and the check. Failure hooks and "
                   "`allowFail` apply as for any final failure.")
    text = replace(text, "an `exec` with either argument", "an `exec` or `probe` with either argument")
    text = replace(text, "a later read of `stdout`, `stderr`, `exitCode` or `output`",
                   "a later read of `stdout`, `stderr`, `text`, `exitCode`, `ok` or `output`")
    text = replace(text, "the rules of [dry-run.md](dry-run.md)", "the rules of section 2.1")
    text = replace(text, "In a dry run ([dry-run.md](dry-run.md)) a command line",
                   "In a dry run (section 2.1) a command line")
    text = replace(text, "the engine calls `fs.stat` on the path",
                   "the engine checks the path")
    text = replace(text, "A failure of the check is a failure of the operation, with its code",
                   "A failure of the check is a failure of the operation (`GDX5006` "
                   "if the machine has no more specific code)")
    text = replace(text, "| A command of the script was not found | `GDX5101`. The shell ends with the code 127 |",
                   "| A command was not found inside the script | That command gives 127. "
                   "Only the final exit code of the shell is compared with `okCodes` |")
    text = replace(text, "With `-e` the shell ends the script at the first command that fails, "
                   "with the exit code of that command.",
                   "The shell applies its rules for `-e`. A failing command normally ends the "
                   "script with its exit code. Exceptions include the condition of an `if`.")
    text = replace(text, "---\n\n" + between(text, "# 4. Files", "# 5. message, sleep and fail"),
                   PROBE + files(text))
    text = replace(text, "or the failure `GDX5004` if the run is canceled while it waits.",
                   "`GDX5004` on cancellation, or `GDX5003` on timeout.")
    text = replace(text, "| `failed`, `completed`, `GDX5001`. The message of the error is the text.",
                   "| `failed`, `completed`, `GDX5001` or the code of `code`. The message of the error "
                   "is the text.")
    text = replace(text, "None of them has an output.",
                   "None of them has an output. A `sleep` has no default deadline "
                   "(`timeout: none`). Its step can give it a deadline. In a dry run "
                   "`message` reports its text, `fail` fails and `sleep` succeeds without waiting.\n\n"
                   + FAIL_CODE + PROMPTS)
    text = replace(text, "# 5. message, sleep and fail\n",
                   "# 5. message, sleep, fail, prompt and random.string\n")

    # 8 and 9. facts and the state operations are modules of std/prelude.
    states = state_operations(text)
    text = text[:text.index("\n---\n\n# 8. facts")] + "\n"
    text = replace(text, "(section 9.2) | `completed` |\n",
                   "(section 9.2) | `completed` |\n"
                   "| `GDX5008` | DataTooLarge | `fs.bytes` found more bytes than its limit | `completed` |\n"
                   "| `GDX5009` | NoTerminal | A prompt has no terminal and no `default` (section 5.1) | `notStarted` |\n"
                   "| `GDX5010` | RestartNeeded | `reboot` ran on the machine of the program (section 5.3) | `notStarted` |\n")
    text = replace(text, "| `GDX5001` | ExplicitFailure | `fail` ran |",
                   "| `GDX5001` | ExplicitFailure | `fail` ran without `code` (section 5) |")
    text = replace(text, "| `GDX5204` | FileError | Any other failure of the file system | `completed` |",
                   "| `GDX5204` | FileError | Any other failure of the file system, and a file of "
                   "`random.string` without a value (section 5.2) | `completed` |")
    text = replace(text, "| `GDX5205` | NotText | The content of a file, or a file name, is not valid UTF-8 | `completed` |\n",
                   "| `GDX5205` | NotText | The content of a file, or a file name, is not valid UTF-8 | `completed` |\n"
                   "| `GDX5206` | ValidationFailed | The command of `validate` failed, and the target is as it was (section 4.2) | `completed` |\n")
    # reboot, and the operations of host on another machine (sessions.md).
    text = replace(text, "`probe` and `random.string` of the interface", "`probe`, `random.string` and `reboot` of the interface")
    text = replace(text, "# 5. message, sleep, fail, prompt and random.string\n",
                   "# 5. message, sleep, fail, prompt, random.string and reboot\n")
    text = replace(text, "\n\n---\n\n# 6. The end of a run\n", "\n" + REBOOT + "---\n\n# 6. The end of a run\n")
    text = replace(text, "another session type names its own.",
                   "another session type names its own. [sessions.md](sessions.md), section 5, says what "
                   "such a session type takes care of.")
    # An ssh session compares the kernel with its profile (sessions.md,
    # section 4.2).
    states = replace(states, "| `kernel` | The name of the kernel, for example `Linux` |",
                     "| `kernel` | The name of the kernel, for example `Linux`. An `ssh` session compares the "
                     "same name with its profile when it opens ([sessions.md](sessions.md), section 4.2) |")
    # What exec can rely on behind a shell (rnclang/rnclang#362).
    text = replace(text, "So is a working directory that does not exist or is not a directory.",
                   "So is a working directory that does not exist or is not a directory. A file that the "
                   "system refuses, such as a script without a line `#!`, cannot be started: no shell runs it "
                   "in the place of the system.")
    text = replace(text, "A name is not empty and contains no `=` (`GDX4005`).",
                   "A name is not empty and contains no `=` (`GDX4005`). A machine behind a shell takes "
                   "fewer names ([sessions.md](sessions.md), section 5.1).")
    # A stop while the session of the operation opens (rnclang/rnclang#269).
    text = replace(text, "A timeout and a cancellation leave the outcome unknown, because the engine cannot say how "
                   "far the operation got.",
                   "A timeout and a cancellation leave the outcome unknown, because the engine cannot say how "
                   "far the operation got. A stop while the session of the operation opens, before the operation "
                   "was sent, gives `notStarted` ([sessions.md](sessions.md), section 6.4).")
    # The record types of the contracts that have no plain name are named
    # through an import of the prelude (rnclang/rnclang#331).
    text = replace(text, "A scenario tells failures apart by `code` or by `name`, never by the message.\n",
                   "A scenario tells failures apart by `code` or by `name`, never by the message.\n\n"
                   "The type has no plain name in a source. A file writes it with the alias of an import of "
                   "`std/prelude`, as in `import \"std/prelude\" as p` and `param failure: p.Error` "
                   "([gdx.md](gdx.md), section 28.8).\n")
    text = replace(text, "| Something | `success`, with its `FileInfo` |\n"
                   "| Nothing, or a path through something that is not a directory | `success`, with null |\n",
                   "| Something | `success`, with its `FileInfo` |\n"
                   "| Nothing, or a path through something that is not a directory | `success`, with null |\n\n"
                   "`FileInfo` has no plain name in a source. A file writes the type with the alias of an import "
                   "of `std/prelude`, as in `import \"std/prelude\" as p` and `param entries: list[p.FileInfo]` "
                   "([gdx.md](gdx.md), section 28.8).\n")

    # The shell can evaluate a value that a script uses in arithmetic, also
    # one from env (language.md, section 12.11).
    text = replace(
        text,
        "- The script is an argument of the shell, not its input. `stdin` is the input of the script.\n",
        "- The script is an argument of the shell, not its input. `stdin` is the input of the script.\n"
        "- The shell receives an entry of `env` as data, but a script can make it evaluate the text: in "
        "`$((COUNT + 1))`, `bash` runs a command that stands in `COUNT`. The checker does not see this. "
        "Section 12.11 of language.md names the places. Such an entry holds the text of a number, as "
        "`\"$(parse[int](text))\"` does.\n",
    )
    return text.rstrip("\n") + "\n\n---\n\n" + states


POLICIES = """\
| Policy | Type | Without it | Limits |
|---|---|---|---|
| `timeout` | `duration` | For an operation, the default deadline of its contract or its manifest (section 3.5). For a group and a module invocation, no deadline | Above `0s` |
| `attempts` | `int` | 1 | At least 1 |
| `delay` | `duration` | `0s` | Not negative |
| `allowFail` | `bool` | `false` | |
| `changedWhen` | `bool` | The operation decides | |
| `failedWhen` | `bool` | The operation decides | |
"""

TRIES = """\
## 3.2. Tries

`attempts` is the largest number of tries. After a try that failed, the operation is tried again if all of this holds:

- Fewer than `attempts` tries were made.
- The failure is a failure of the operation, and not one of the failures below that are never tried again.
- The outcome of the try is `notStarted` or `completed`; or it is `unknown`, and the operation is safe to repeat.
- The deadline has not passed, and the run is not canceled.

An operation is safe to repeat if one of these holds:

- Its contract has the capability `reconciliation` ([contracts/README.md](contracts/README.md)).
- It has the argument `readOnly` with the value `true`.
- It is a `probe`.
- It has the argument `creates` or `removes`.

The outcome `unknown` means that the engine cannot tell how far the try got. A process that may have changed something is not safe to repeat unless the author says so, with `readOnly`, `creates` or `removes`.

These failures are never tried again:

- A failure of the guard or of the binding, also `GDX4005` for arguments that do not go together ([operations.md](operations.md), section 1.3).
- The failure of the operation `fail`: `GDX5001`, or the code that a module of `std/` gives it ([operations.md](operations.md), section 5). The same holds for an operation that is such a module and fails so.
- `GDX5003` when the deadline of the execution passed (section 3.5).
- `GDX5004`, a cancellation (section 8).
- `GDX5007`, a system that the operation does not support.
- `RCL5302`, `RCL5303` and `RCL5305`: a machine whose key is not the expected one, and a login or a change of the user that the machine refuses ([sessions.md](sessions.md), section 6.1).
- `RCL5306`, a machine that does not allow a connection through its session ([network.md](network.md), section 3).
- `RCL5307`, a machine whose system is not that of the profile of its session ([sessions.md](sessions.md), section 4.2).
- `GDX5502`, a server that is not trusted, and `GDX5506`, fetched content that does not have the digest of `sha256` ([network.md](network.md), section 9.2).
- `failedWhen`, `changedWhen`, `output` or `outputs` that cannot be evaluated.

**A lost connection.** A try that failed because an `ssh` session lost its connection says nothing about the operation: the network failed. So an operation gets a further try after such a try even if `attempts` tries were made, if the rest of the list above holds. The engine does not wait for `delay` before it, because the opening of the session waits for the machine ([sessions.md](sessions.md), section 6.3).

- The failure is `GDX5304`, for the session that the operation works on. The session is an `ssh` session, or works through one, and `reconnectTimeout` of that `ssh` session is above `0s`.
- An execution gets at most three such tries, so that a connection that breaks each time ends the operation. Then `GDX5304` is a failure as every other one.
- They do not count toward `attempts` of the policy. `attempts` of the result counts them.
- A check of `creates` or `removes` that the loss ended is made again by the same rule. It is no try ([operations.md](operations.md), section 3.6).
- A process that its machine kept ([sessions.md](sessions.md), section 5.4) gets such a try only if it did not start. After every other loss it can still run, so a second one beside it would be wrong, also with `creates` or `removes`. The wait for its machine counts as an opening.
- The loss of the session of a stream that the operation reads gives no such try ([network.md](network.md), section 10). Neither does an operation that is a module get one: the operations inside it do.

Before the next try the engine waits for `delay`. The wait is the same before every try, and nothing is random.

"""

DEADLINE = """\
## 3.5. Deadline

Every operation has a timeout: its policy `timeout`, or else the default deadline of its contract, the key `timeout` ([contracts/README.md](contracts/README.md)). A contract without the key gives 10 minutes. A contract with `timeout: none` gives no default: the operation has a deadline only if its step has the policy. The only such operations are `sleep`, which ends by itself, and `prompt` and `prompt.secret`, which wait for a person.

An operation that is a module takes its default deadline from the key `timeout` of its manifest, which is always a duration; without the key it is 10 minutes. The steps inside the module then have no default deadline of their own ([gdx.md](gdx.md), section 13.16).

The policy is always a duration. A scenario cannot write "no deadline": a long job gets a long deadline.

A group and a module invocation have a timeout only if they have the policy `timeout`.

The deadline of an execution is the moment when its guard was found true, plus its timeout. The deadline covers steps 2 to 6 of section 2, with all tries and waits. It does not cover the hooks.

One wait is not covered. While an operation waits for a machine whose connection was lost ([sessions.md](sessions.md), section 6.3), its own timeout stands still: the deadline moves by the time that this opening took. The deadline of a group or a module around it does not move. A process that its machine keeps goes on during the wait, and so does its timeout. When this timeout passes, the wait for the machine still goes on, because only the machine knows whether the process has ended ([sessions.md](sessions.md), section 5.4). If the machine says that the process did not start, the deadline moves by the time of the wait, as for every other operation.

"""

GROUP_POLICIES = """\
A group can have the policies `timeout` and `allowFail` (section 3.1), with the meaning that they have for a module invocation.

- With `allowFail: true`, a failure of the group is tolerated as a whole. The steps of the group end at the first failure, as in every sequence; the hooks of the group run; and the step after the group runs next (section 3.4).
- With `timeout`, the group has a deadline for all its steps (section 3.5).

A step inside the group can also allow its own failure; the group then goes on and can succeed.
"""


def edit_execution(text, read):
    """Groups with policies (design/spec-review.md, finding C13), the six
    policies and the default deadline of section 5.7, and no resumed run."""
    text = replace(text, "It belongs to [gdx.md](gdx.md), Version 2, Draft 3.",
                   "It belongs to [gdx.md](gdx.md), language version 1.")
    text = replace(text, "[resume.md](resume.md) says what is different in a run that continues an "
                   "earlier run from its record.\n", "")

    # 2. A step has a title, not a description (language.md, section 12.8).
    text = replace(text, "2. The description is evaluated.\n", "2. The title is evaluated.\n")
    text = replace(text, "A retry uses the same description, policies and arguments.",
                   "A retry uses the same title, policies and arguments.")
    text = replace(text, "| Of the binding | The description, a policy or an argument cannot be evaluated,",
                   "| Of the binding | The title, a policy or an argument cannot be evaluated,")

    # 2. A failure of a group.
    text = replace(text, "A failure of its own arguments or defaults is a failure of the binding.\n",
                   "A failure of its own arguments or defaults, or of a setting of a session that the "
                   "module declares at its top, is a failure of the binding ([sessions.md](sessions.md), "
                   "section 2.1).\n\n"
                   "For a group, a failure of its title, of a policy, of `concurrency` or "
                   "`maxFailures`, or of a setting of one of its sessions is a failure of the binding. "
                   "A failure of a `values` block, of "
                   "a step, of a handler or of the output of the group is a failure of the "
                   "operation (section 6).\n")

    # 3.2. An operation can fail before its first change (language.md, section
    # 16.3: "unless something else tells").
    text = replace(text, "a try with the outcome `unknown` counts as unknown. ",
                   "a try with the outcome `unknown` counts as unknown, unless the operation certainly "
                   "sent nothing that can change the machine: then it counts as `false`. A `file` whose "
                   "connection is lost while it reads the target is such a try. ")

    # 3.3. An operation that is a module.
    text = replace(text, "`failedWhen` is not evaluated and the failure stands. ",
                   "`failedWhen` is not evaluated and the failure stands. So it is with every failure "
                   "of a step inside an operation that is a module, whatever its code is: the steps "
                   "after it did not run. ")

    # 3.1. Six policies; a group has two of them.
    text = replace(text, between(text, "| Policy | Type | Without it | Limits |", "\nA value outside"),
                   POLICIES)
    text = replace(text, "`policy` is a property of an operation and of a module invocation. "
                   "A group and a `match` step have none.",
                   "`policy` is a property of an operation, of a module invocation and of a group. "
                   "A `match` step has none.")
    text = replace(text, "| Policy | Operation | Module invocation |",
                   "| Policy | Operation | Group, module invocation |")
    text = replace(text, "| All others | Yes | No: `GDX2105`, at the name of the policy |",
                   "| `attempts`, `delay`, `changedWhen`, `failedWhen` | Yes | No: `GDX2105`, "
                   "at the name of the policy |")
    text = replace(text, between(text, "A module is never run again by the engine", "With `each`, a policy"),
                   "A group and a module are never tried again by the engine, and nothing judges "
                   "their result from outside (gdx.md, section 13.12).\n\n")
    text = replace(text, "its own tries and its own tolerance.\n",
                   "its own tries and its own tolerance.\n\n"
                   "An operation that does not give a policy can take it from `defaults` "
                   "(gdx.md, section 39.5).\n")

    # 3.2. The outcome of a try decides. The categories, the backoff and
    # recovery are gone.
    text = replace(text, between(text, "## 3.2. Tries\n", "In the result, `attempts` is"), TRIES)

    # 3.3. failedWhen judges an answer of a network operation as it judges an
    # exit code (network.md, section 4.2).
    text = replace(text, "or it is an `exec` that failed with `GDX5101`, because its exit code is not accepted.",
                   "an `exec` that failed with `GDX5101`, because its exit code is not accepted, or a network "
                   "operation that failed with `GDX5503`, because the status of the answer is not accepted "
                   "([network.md](network.md), section 4.2).")

    # 3.4. No resumed runs.
    text = replace(text, " In a resumed run it does not cover `GDX4013` and `GDX5401` either, also not on "
                   "a module invocation around the step that failed (resume.md, sections 7.2 and 8.4).", "")

    # 1. The scope of a hook of a group (rnclang/rnclang#221).
    text = replace(text, "A use of such a name outside is the error `GDX2009`, at the name.\n",
                   "A use of such a name outside is the error `GDX2009`, at the name.\n"
                   "- A hook belongs to its step: its scope is the scope of the step, not that of the steps "
                   "of a group. A hook of a group reads `result` and the names that the group itself can "
                   "read. A name that a step of the group binds is private to the group, and a use in a "
                   "hook of the group is the error `GDX2009`, at the name. A handler that the group "
                   "declares is not in the scope of the hook either: `notify` of it in a hook of the "
                   "group is the error `GDX2001`, at the name (gdx.md, section 27.1).\n")

    # 3.5. A default deadline for every operation.
    text = replace(text, between(text, "## 3.5. Deadline\n", "When the deadline passes:"), DEADLINE)
    text = replace(text, "The deadline of a module invocation holds for everything inside the module.",
                   "The deadline of a group or of a module invocation holds for everything inside it.")
    text = replace(text, "Inside the module this failure is not tolerated",
                   "Inside the group or the module this failure is not tolerated")
    text = replace(text, "The invocation fails with that error, and its own `allowFail` can cover it.",
                   "The group or the invocation fails with that error, and its own `allowFail` "
                   "can cover it.\n\n"
                   "If the deadline passes while no operation inside runs, for example between two "
                   "steps, the error `GDX5003` has the position of the step that would have started "
                   "next, as for a cancellation (section 8). If no step would start, it has the "
                   "position of the head of the group or of the invocation.")
    text = replace(text, "Its outcome is `unknown` if a try was running, and the outcome of the last try otherwise.",
                   "Its outcome is `unknown` if a try was running, and the outcome of the last try "
                   "otherwise. If the try that was running had not sent its operation yet, because it was "
                   "still opening its session, the outcome is `notStarted` ([sessions.md](sessions.md), "
                   "section 6.4).")
    text = replace(text, "- A try that is running is ended (operations.md, section 3.5). A wait is cut short.\n",
                   "- A try that is running is ended (operations.md, section 3.5). A wait is cut short. The "
                   "wait for the machine of a kept process is cut short by the deadline of a group or of a "
                   "module around it, and not by that of the operation ([sessions.md](sessions.md), "
                   "section 5.4).\n")
    text = replace(text, "An operation has the earliest deadline of its own policy and of the invocations "
                   "around it.",
                   "An operation has the earliest of its own deadline and the deadlines of the groups "
                   "and module invocations around it.")

    # 6. Groups with policies.
    text = replace(text, "Then the name of the group is evaluated, and for a group without `each` "
                   "`concurrency` and `maxFailures`.",
                   "Then the title of the group and its policies are evaluated, and for a group "
                   "without `each` also `concurrency` and `maxFailures`.")
    text = replace(text, between(text, "A group has no policy.", "Groups can be nested."),
                   GROUP_POLICIES + "\n")
    # A limit for tolerated failures (rnclang/rnclang#523).
    text = replace(text, "- The failure does not count for `maxFailures`, and it does not make a repeated "
                   "operation fail (section 5).\n",
                   "- The failure does not make a repeated operation fail, unless the step has "
                   "`maxFailures` and as many iterations have failed (section 5.2).\n")
    text = replace(text, "- When `maxFailures` iterations have failed without being tolerated, no further "
                   "iteration starts. The iterations that are running go on to their end. Without "
                   "`maxFailures` the limit is 1.\n",
                   "- When as many iterations have failed as `maxFailures` says, no further iteration "
                   "starts. The iterations that are running go on to their end. Without `maxFailures` "
                   "the limit is 1.\n"
                   "- A tolerated failure counts for the limit only if the step has `maxFailures`. So "
                   "`allowFail: true` alone tolerates every failure, and with `maxFailures: 3` at most "
                   "two.\n"
                   "- When the limit is reached, no failure of an iteration counts as tolerated. The step "
                   "fails, and its error is that of the first iteration that failed. The result of an "
                   "iteration does not change.\n")
    text = replace(text, "3. The steps run.\n",
                   "3. The steps run, and then the handlers that they notified (gdx.md, section 27.2). "
                   "With `deferHandlers: true`, the handlers do not run here. The sequence around the "
                   "group gets them when the output of step 4 is evaluated or the group has failed "
                   "(gdx.md, section 27.8).\n")
    text = replace(text, "if the guard, a value, a step or the output failed",
                   "if the guard, a policy, a value, a step, a handler or the output failed")

    # 8. Cancellation: handlers, the deadline of a group, and a session that
    # opens (rnclang/rnclang#269, point 6).
    text = replace(text, "A wait between two tries ends with the same failure.\n",
                   "A wait between two tries ends with the same failure. An operation that was not sent "
                   "yet, because its session was still opening, has the outcome `notStarted`, as for a "
                   "deadline (section 3.5).\n")
    text = replace(text, "- The run ends with the status `failed` and the error `GDX5004`.\n",
                   "- The run ends with the status `failed` and the error `GDX5004`, unless a failure "
                   "came before the request (below).\n"
                   "- A handler that was notified and did not run is pending (gdx.md, section 27.7).\n")
    text = replace(text, "after the deadline of an invocation around them has passed.",
                   "after the deadline of a group or of a module invocation around them has passed.\n\n"
                   "A second stop can come during a cleanup: a cancellation while the hooks run after a "
                   "deadline, or a deadline of a group or of a module invocation around the hooks. It "
                   "ends the hook step that is running, with `GDX5004` for a cancellation and `GDX5003` "
                   "for a deadline, and that step ends its hook. A hook that starts after it runs until "
                   "the earlier of two moments: the end of the cleanup that was running, and the moment "
                   "of the second stop plus the time limit. A second stop never gives a cleanup more "
                   "time.")
    # The position of a deadline that passes while nothing runs (rnclang/rnclang#221).
    text = replace(text, "If none was running, it is the step that would have started next.",
                   "If none was running, it is the step that would have started next. A deadline that "
                   "passes while nothing runs has the same rule (section 3.5).")
    # A failure before the cancellation keeps its error (rnclang/rnclang#258).
    text = replace(text, "has the same rule (section 3.5).\n",
                   "has the same rule (section 3.5).\n\n"
                   "A failure that is not tolerated can come before the request, such as an iteration "
                   "that failed while another one still runs. A request that finds the run already "
                   "ending with such a failure changes nothing: the run ends with the error of the first "
                   "failure that ended it. `GDX5004` is the error of the run only when the request ended "
                   "work that was running or about to start, and no failure came before that work in the "
                   "order below.\n\n"
                   "- Of iterations and of the steps of a batch, the first failure is the first in the "
                   "order of section 5.3 or 6.1. An iteration or a step that the request ended fails "
                   "there with `GDX5004`. One that the request kept from starting was not reached, so "
                   "an earlier failure keeps its place.\n"
                   "- A hook step that runs when the request comes is work that was running. Its "
                   "`GDX5004` is the error of the run, also after the failure of its execution "
                   "(section 4).\n")

    # 9 and 10.
    text = replace(text, "if it has no guard and, for a module, does not allow failure.",
                   "if it has no guard and does not allow failure.")
    text = replace(text, "| A policy that a module invocation cannot have | `GDX2105` | The name of the policy |\n"
                   "| `recovery: \"reconcile\"` without the capability | `GDX2105` | The word `recovery` |\n",
                   "| A policy that a group or a module invocation cannot have | `GDX2105` | "
                   "The name of the policy |\n")
    text = replace(text, "`concurrency` and `maxFailures` on an operation without `each`, and a `policy` "
                   "in a group, are errors of syntax (gdx.md, section 33).",
                   "`concurrency` and `maxFailures` on an operation without `each` are errors of "
                   "syntax (gdx.md, section 33.15).")

    # 11. Tags (rnclang/rnclang#334).
    text = replace(text, "repetition, groups, selection, policies, hooks, deadlines and cancellation.",
                   "repetition, groups, selection, policies, hooks, deadlines, cancellation, and the "
                   "steps that a run with `--tags` or `--skip-tags` performs.")
    # A request for a restart (rnclang/rnclang#469).
    text = replace(text, "---\n\n# 9. What the checker knows about results\n",
                   RESTART + "---\n\n# 9. What the checker knows about results\n")
    text = replace(text, "| `on failure` | After an execution that failed, tolerated or not, when all tries are over |\n",
                   "| `on failure` | After an execution that failed, tolerated or not, when all tries are over. "
                   "Not after a request for a restart (section 8.1) |\n")
    return text.rstrip("\n") + "\n" + EXECUTION_TAGS


# The selection of a run by tags (design/tags.md; rnclang/rnclang#334).
EXECUTION_TAGS = """\

---

# 11. Tags

A run can perform a part of a scenario. A step carries tags, which the annotations `@tags` and `@unit.tags` write ([language.md](language.md), section 40.8), and the options `--tags` and `--skip-tags` of a program select by them ([tool.md](tool.md), section "Tags"). The selection is made once, before the first step, from the tags of the program and the two options. Nothing that a run computes changes it, and no expression reads it.

## 11.1. The tags of a step

The tags of a step are:

- the symbols of the `@tags` before it;
- the tags of every group and `match` step that holds it;
- the symbols of `@unit.tags` of its file;
- for a step of a module, the tags of the invocation that entered the module.

A tag passes down to every step below its owner, at any depth, and never upward. The tags of a program are the symbols of the annotations of its files, after the selection of source (language.md, section 40.5).

## 11.2. The selection

`--tags` gives a set of tags, and `--skip-tags` a second one. An invocation of an operation is selected if all of this holds:

1. None of its tags is a tag of `--skip-tags`.
2. No gate around it is closed (section 11.3).
3. The command line has no `--tags`; or one of the tags of the step is a tag of `--tags`; or the step has the tag `always`.

So several tags of `--tags` select with OR, and `--skip-tags` wins over `--tags` and over `always`.

- An operation that is a module (language.md, section 13.16) is one operation. It is selected as a whole by the tags of its invocation, and an annotation inside its module plays no part.
- A group, a `match` step and an invocation of a module hold steps. If such a step holds an operation, at any depth, the steps in it decide: it is entered if one of them is selected or entered, among its steps, in a case, or in the module.
- A step of these three kinds that holds no operation is selected by its own tags, with the same three conditions, and a selected one is entered. So is every step that holds it. For an invocation of a module, the symbols of `@unit.tags` of the module belong to these tags, as they do for an operation in the module.
- The steps of hooks and of handlers do not count. A group whose only operation stands in a hook holds none.
- A run performs the selected operations and enters the entered steps. Every other step is left out.

A module that only computes its output is a step without an operation:

```rcl
import "./release.rcl" as release

release "3.1.4" as r

@tags(web)
message "install $(r.output)"

@tags(never, wipe)
exec "app wipe"
```

A run without options enters `release`, because no tag keeps it out. With `--tags web`, `release` is left out, because it does not have the tag, and the message cannot read it (section 11.5). `@tags(always)` before `release` keeps it in a run with `--tags`.

In a run without `--tags` and `--skip-tags` of a program without a list with `never`, every step is selected, and nothing of this chapter applies.

## 11.3. always and never

`always` and `never` are tags with a meaning of their own.

- A step with the tag `always` is selected with every `--tags` (rule 3). `--skip-tags` leaves it out, by `always` or by another of its tags.
- A list of `@tags` or of `@unit.tags` that holds `never` is a gate. The gate is open if `--tags` names a symbol of that list, `never` included. Otherwise it is closed, also in a run without `--tags`. A closed gate leaves out its owner with everything below it; for `@unit.tags` that is every step of the file.

Only a symbol of its own list opens a gate. A tag that the owner inherits does not open it, and neither does `always`, in the list or below it.

```rcl
param release: string

@tags(deploy)
group "Deploy":
    steps:
        exec ["app", "install", release]

        @tags(never, rollback)
        exec "app rollback"
```

| Command line | The run performs |
|---|---|
| No option | The installation |
| `--tags deploy` | The installation. The rollback has the tag `deploy` too, which does not open its gate |
| `--tags rollback`, `--tags never` | The rollback |
| `--tags deploy,rollback` | Both |
| `--tags rollback --skip-tags deploy` | Nothing: both steps have the tag `deploy` |

## 11.4. A run with a selection

- **A step that is left out** is no part of the run. Nothing of it is evaluated, also not its guard. It opens no session and notifies no handler, its hooks do not run, and it has no result and no event. A step whose guard is false is different: it exists, and it has a skipped result (section 2).
- **A selected operation** is executed as section 2 says, starting with its guard. A repeated operation is selected or left out as a whole.
- **An entered step** runs as sections 2, 5, 6 and 7 say, with the steps that the selection kept. What is its own happens as always: the guard, the title and the policies, `each` with its limits, the subject of a `match` step, the arguments and the defaults of a module, the `values` blocks and the sessions, the handlers, the output and the hooks. A `match` step runs the selected steps of the chosen case, which can be none.
- **A handler** is not selected. A performed operation notifies as always, and a handler that was notified runs at the end of its scope with all its steps (language.md, section 27.2). With `--run-handlers`, the handlers that the option names count as notified, in the scopes that the run enters.
- **A hook** is not selected. The hooks of a selected operation and of an entered step run as section 4 says, with all their steps.
- Inside a hook, a handler and an operation that is a module, every step is performed.
- **The result** of an entered step follows the rules of its kind, computed from what ran. A group that performed one of its three steps has the `changed` of that one.

## 11.5. Reads

A step that a run performs can read the result of a step that the run leaves out, which has none. A run never starts with such a read.

A step of the run is a selected operation or an entered step. It reads a name if one of its expressions names it: its guard, its title, a policy, an argument, the collection of `each`, a limit, the subject of a `match` step, or `output` or `outputs` of an invocation. It also reads what the steps of its hooks read, and what the steps of every handler read that it names in `notify`. The handlers that `--run-handlers` names count as notified (section 11.4), so the steps of each of them in an entered scope read too.

A read is followed to what binds the name:

| The name | The read goes on to |
|---|---|
| The result of a step, bound with `as` | That step. If the expression reads the output of the result: also what `output` or `outputs` of a group, of every case of a `match` step, or of the module of an invocation reads |
| A binding of `values` | What the expression of the binding reads |
| A session that the step uses: before its head, in `on`, in `using`, or through a setting of such a session | What the settings of the session read |
| A parameter, a name of `each`, `result`, a secret, `@embed` | Nothing: no step binds it |

- An expression reads the output of a result unless it reads only common fields that are no output: `status`, `outcome`, `succeeded`, `failed`, `skipped`, `changed`, `attempts`, `duration` and `error`.
- The reads are those that the source writes, whichever operand a run evaluates: `a.text if ready else ""` reads `a`.

A read that ends at a step that the run leaves out is the error `RCL2012`. Its position is the name where the chain of reads starts: in an expression of the step of the run, of a step of its hooks or of its handlers, or of a setting of a session that it uses. The diagnostic also names the position of the step that is left out, as `file:line:column`. Of several such reads, the one with the first position is reported: by the bytes of the path of its file, then by the line, then by the column.

```rcl
param config: string

@tags(config)
file "/etc/app.conf" as conf:
    content: config

values:
    restart: conf.changed == true

@tags(restart)
service.restart "app" when restart
```

With `--tags restart`, the last step reads `restart`, which reads `conf`. The step that binds `conf` is left out, so the program reports `RCL2012` at `restart` in the last line, names the position of the `file` step, and performs nothing. With `--tags config,restart` both steps run.

- A program reports the error before its first step and ends with the status 2 (tool.md, section "Tags").
- The check reports it for the selection of a run without options. Only lists with `never` leave a step out there: one before the step or around it, or those that leave out everything that the step holds. So a step that reads the result of a step on request, from outside its gate, is an error of the source.

What no step of the run reads is left alone. A binding of `values`, a setting of a session, and the output of a group, of a case, of a module or of the scenario are not evaluated if they read a step that the run leaves out, directly or through one another. The result of the owner of such an output has no output, and the run of such a scenario writes none.

The rules of section 9 do not change with a selection: where a step runs, every step that it reads was performed or entered.

## 11.6. A selection that cannot run

| Situation | Reported by | Result |
|---|---|---|
| `--tags` or `--skip-tags` names a tag that the program does not have | The program, before its first step | An error of the command line, the status 2 |
| The command line has `--tags` or `--skip-tags`, and the selection holds no operation | The program, before its first step | An error of the command line, the status 2 |
| A step of the run reads a step that the run leaves out | The program, before its first step | `RCL2012`, the status 2 |
| The same, for the selection of a run without options | The check | `RCL2012` |

A selected step that holds no operation does not count here: a run with only such steps would perform nothing.

Nothing runs after one of these errors: no step, no session and no record of a run.

A run without the two options is never such an error. If every step of a scenario is a step on request, the run performs nothing and succeeds, as the run of a scenario without steps does.
"""


SENSITIVE_STEP = """\
## 7.1. A step with `sensitive: true`

An invocation with `sensitive: true` (language.md, section 24.3) shows nothing of what it got and of what it returned. The rows of the table hold for it as if no argument were public:

- Every argument in an event is redacted as a whole. The names of the arguments stay, also of those that have the default of the contract.
- The key of an iteration is redacted. The index is shown. The same holds for the key in the `path` of the events of the steps inside ([events.md](events.md), section 2).
- The message of a failure, and that of an error in the evaluation of an argument, quotes no value. It gives the reason without naming a file path, a program or an interpreter from the step, even when the argument is public. For example, it can say that the program is missing.
- There are no `output` events and there is no diff.

The title, the name of the operation, its position, its machine, its status and the code of a failure are shown. So the title must not hold the private value.

On an invocation of a module, the rules hold for every step inside the module too, at any depth, and for its hooks and handlers. The caller knows that a parameter is private, and the module does not. A title inside the module is shown.

A hook of the step itself is a separate step. To keep the account name out of the events of both commands, give each its own `sensitive: true` and use titles that say only what the commands do:

```rcl
param account: string

exec ["check-account", account]:
    title: "Checking the account"
    sensitive: true
    always:
        exec ["finish-check", account]:
            title: "Finishing the check"
            sensitive: true
```

Both titles are public. Without the second `sensitive: true`, the hook would show its arguments and could show its output with `--verbose`. Both programs still receive the account name. These rules do not hide command lines from the operating system.

`sensitive: true` changes nothing but what is shown. An argument is still public for the checker: a value that is not public in it is the same error `GDX2401`, and a new file does not get another mode (language.md, section 24.4). A list of fields and `false` leave the arguments visible.
"""


OUTPUT_RULES = """\
- A process of `exec`, `sh` or `probe` reports its output in `output` events only when the tool is asked for it, with `--verbose` ([command-line.md](command-line.md)). Without the option, a run has no `output` event.
- The `output` events of a try come after its `started`, and before the `waiting`, `started` or `finished` event that follows the try.
- `text` is a piece of the output, decoded as [operations.md](operations.md), section 3.3, says.
- The pieces of one stream of one try, in their order, join to the result field `stdout` or `stderr` of that try. The result in `finished` holds the complete text in any case.
- A stream whose result field is not public has no `output` event, and neither has a process inside a module that was invoked with `sensitive: true` (secrets.md, section 7.1).
"""

HANDLER_EVENT = """\
## 5. Handlers that did not run

A handler that was notified and did not run is pending ([gdx.md](gdx.md), section 27.7). When its scope ends, the run reports it in an event `handler`. Its `at` is the position of the name of the handler in its declaration. Its other fields are `name`, the name of the handler; `state`, with the value `"pending"`; and `machine`, the machine of the target of the scope of the handler.

"""

# A warning of the tool during a run is an event, so that every line of the
# stream is JSON (tool.md, section "What a tool writes"; rnclang/rnclang#206).
WARNING_EVENT = """\
## 7. Warnings

A tool writes a warning when something goes wrong that does not change the result of the run, such as a record of the run that cannot be written ([command-line.md](command-line.md), section "The record of a run"). With `--events json`, every warning that the tool writes during the run is an event `warning`.

| Field | Value |
|---|---|
| `message` | The text of the warning |
| `code` | The code of the warning, if it has one. Absent otherwise |

- A warning belongs to no step. It has no `at` and none of the fields of section 3.
- A warning comes before the event `end`, which stays the last event. A warning that comes up when the run ends, such as an old record that cannot be removed, comes before it.
- A warning never changes the status of the run.

"""

HOST_EVENT = """\
## 8. The hosts of an inventory

A run over an inventory through the wrapper ([inventory.md](inventory.md), section 5) reports the outcome of every selected host in an event `host`. The record of the run has the same facts in a line ([command-line.md](command-line.md), section "The record of a run").

| Field | Value |
|---|---|
| `name` | The name of the host |
| `outcome` | `"changed"`, `"unchanged"`, `"failed"`, `"notReached"` or `"notStarted"` (inventory.md, section 7.1) |
| `error` | The failure of a host that failed or was not reached, with its `code`. Absent otherwise |

- Each selected host has one event `host`, as soon as its outcome is known: after the events of its check if that failed, and otherwise after the events of the entry scenario on it. The events of the hosts that did not start come at the end of the run, in the order of inventory.md, section 2.3, and before the event `end`.
- An event `host` belongs to no step. It has no `at` and none of the fields of section 3.
- A scenario with a parameter of the type `Inventory` goes over the hosts in steps of its own, and its run has no event `host`.

"""

PATH_FIELD = """\
| `path` | The groups, module invocations and hooks around the step, from the outermost to the innermost. See below. Absent if there are none, and in an event without `at` |

An entry of `path` is an object with `at`: the position of the head of the group or of the module invocation, and for a hook that of the step that the hook belongs to. If that step is an iteration, the entry also has its `index` and `key`, as in section 3.

- An event of a step has as many entries as its `depth` says. In a run over an inventory through the wrapper (inventory.md, section 5), the entries of the wrapper come first, and `depth` does not count them. So the steps of two hosts can be told apart.
- `path`, `at`, `index` and `key` together name the frame of a step. Two events of steps belong to the same execution of the same step if these four are equal, and to different ones otherwise. So a reader can pair the events of steps that run at the same time.
- The `path` of an event `opening` is that of the step that needs the session. The `path` of an event `handler` is that of the steps of the scope that declares the handler. The steps of a handler have the `path` of that scope too, also if another scope runs them (gdx.md, section 27.8).
"""


EVENTS_EXAMPLE = """\
## 9. Example

The scenario `site.gdx`:

```gdx
group "Prepare the server":
    steps:
        exec ["make", "install"]:
            title: "Installing the application"
```

A run with `--events json` and `--verbose` reports these events:

```json
{"version":1,"event":"started","time":"2026-12-19T11:28:58.304532Z","at":"site.gdx:1:1","depth":0,"operation":"group","group":true,"title":"Prepare the server","attempt":1}
{"version":1,"event":"started","time":"2026-12-19T11:28:58.304769Z","at":"site.gdx:3:9","path":[{"at":"site.gdx:1:1"}],"depth":1,"operation":"exec","title":"Installing the application","attempt":1,"machine":"local","args":{"cmd":["make","install"],"okCodes":[0],"readOnly":false}}
{"version":1,"event":"output","time":"2026-12-19T11:28:58.309458Z","at":"site.gdx:3:9","path":[{"at":"site.gdx:1:1"}],"depth":1,"operation":"exec","title":"Installing the application","attempt":1,"machine":"local","stream":"stdout","text":"install -m 0755 app /usr/local/bin\\n"}
{"version":1,"event":"finished","time":"2026-12-19T11:28:58.311137Z","at":"site.gdx:3:9","path":[{"at":"site.gdx:1:1"}],"depth":1,"operation":"exec","title":"Installing the application","attempt":1,"machine":"local","result":{"status":"success","outcome":"completed","succeeded":true,"failed":false,"skipped":false,"changed":null,"attempts":1,"duration":{"$duration":"6ms"},"error":null,"stdout":"install -m 0755 app /usr/local/bin\\n","stderr":"","exitCode":0,"text":"install -m 0755 app /usr/local/bin"}}
{"version":1,"event":"finished","time":"2026-12-19T11:28:58.311170Z","at":"site.gdx:1:1","depth":0,"operation":"group","group":true,"title":"Prepare the server","attempt":1,"result":{"status":"success","outcome":"completed","succeeded":true,"failed":false,"skipped":false,"changed":null,"attempts":1,"duration":{"$duration":"6ms"},"error":null}}
{"version":1,"event":"end","time":"2026-12-19T11:28:58.311202Z","status":"success","duration":"7ms"}
```
"""


def edit_events(text, read):
    """The event output (design/spec-review.md, finding C4), the event
    handler (language.md, section 27.7), and no resumed run. The README of
    Runcil has no section on events, so its requirements move here."""
    # The key of an iteration has the level of the collection
    # (rnclang/rnclang#323).
    text = replace(text, "from 0, and its key if the collection is a map |",
                   "from 0, and its key if the collection is a map. See below for a collection that "
                   "is not public |")
    # The wait for a machine whose connection was lost (sessions.md, section
    # 6.3; rnclang/rnclang#442).
    text = replace(text, "`session` if it is a session that failed |",
                   "`session` if it is a session that failed; `remaining`, a duration literal, if that session "
                   "lost its connection and `reconnectTimeout` leaves more time: how long the engine still waits "
                   "for the machine |")
    # A step that the build target removes does not exist in the program
    # (language.md, section 40.5).
    text = replace(
        text,
        "- A step whose guard is false has only the event `finished`, with the status `skipped`.\n",
        "- The key of an iteration has the level of the collection of `each` ([secrets.md](secrets.md), "
        "section 2). If that is not public, or if the step has `sensitive: true`, `key` is "
        "`{\"$redacted\": true}`. It is not left out, so that a reader can tell such an iteration from one over a list.\n"
        "- `manages` lists what the operation manages, by the key `manages` of its contract or of its entry in "
        "`package.yaml` ([contracts/README.md](contracts/README.md), section \"The thing that an operation "
        "manages\"). An object has `kind`, `key` with the values of the arguments, and `part: true` if other steps "
        "can manage the rest of the thing. An argument that is a list gives one object for each element, or a single "
        "object if `args` does not show its elements. The values have the form of those in `args`: one that is not public is redacted, and one that a dry run does not know "
        "is `{\"$unknown\": true}`. The machine is that of the field `machine`. The field is absent if the operation "
        "manages nothing.\n"
        "- An operation that is a module has the things of its own entry. The operations inside it have no events, so "
        "what they manage is in no event.\n"
        "- A step whose guard is false has only the event `finished`, with the status `skipped`.\n"
        "- A step that the build target removes has no event ([language.md](language.md), section 40.5).\n"
        "- A step that the selection of a run leaves out has no event either "
        "([execution.md](execution.md), section 11.4).\n",
    )
    readme = read("spec/README.md")
    requirements = between(readme, "A run reports events.", "\n## Extensions in a separate process")
    requirements = replace(
        requirements,
        "A run reports events. [events.md](events.md) gives them a format: JSON, one object for "
        "each event. These requirements hold for every report of events:",
        "A run reports events. These requirements hold for every report of events:")
    requirements = replace(requirements, "names its position in the source.",
                           "names its position in the source and the steps around it.")
    requirements = replace(requirements, "An operation that is marked as sensitive reports no pieces.",
                           "A result field that is not public is reported in no piece.")
    requirements = cut(requirements, "- In a resumed run,", "\n")
    requirements = requirements.rstrip("\n") + "\n"
    requirements = rebase(requirements, "spec/README.md", "spec/events.md")

    text = replace(
        text,
        "It belongs to [gdx.md](gdx.md), Version 2, Draft 3. [README.md](README.md), section "
        "\"Events\", lists the requirements that every report of events meets; this document "
        "gives them a format.\n",
        "It belongs to [gdx.md](gdx.md), language version 1. A tool writes the stream with "
        "`--events json` ([command-line.md](command-line.md)).\n\n" + requirements + "\n"
        "This document gives them a format: JSON, one object for each event.\n")
    text = replace(text, "`\"started\"`, `\"waiting\"`, `\"finished\"`, `\"opening\"`, `\"closed\"` or `\"end\"`",
                   "`\"started\"`, `\"waiting\"`, `\"output\"`, `\"finished\"`, `\"opening\"`, `\"closed\"`, "
                   "`\"handler\"`, `\"warning\"`, `\"host\"` or `\"end\"`")
    # A warning belongs to no step (rnclang/rnclang#206).
    # The steps around a step name its frame (rnclang/rnclang#328).
    text = replace(text, "Absent in `closed` and `end` |\n",
                   "Absent in `closed`, `warning`, `host` and `end` |\n" + PATH_FIELD)

    # 3. A step has a title, and a group always has one (language.md,
    # sections 12.8 and 15.1).
    text = replace(text, "| `description` | The description of the step, if it has one |",
                   "| `title` | The title of the step, if it has one. A group always has one |")
    text = replace(text, "- The start of an operation carries its description (gdx.md, section 12.8)",
                   "- The start of an operation carries its title (gdx.md, section 12.8)")
    text = replace(text, "`args`: the arguments, or the parameters of a module |",
                   "`args`: the arguments, or the parameters of a module; `manages`, for an operation that "
                   "manages a thing on a machine. See below |")
    text = replace(
        text,
        "| `finished` |",
        "| `output` | A process of the try wrote to its standard output or standard error, and the tool "
        "was asked for the output. See below | `stream`: `\"stdout\"` or `\"stderr\"`; `text`: a piece "
        "of the output |\n| `finished` |")
    text = replace(text, "`diff` has `before` (null for a new file) and `after`.",
                   "`diff` has `before` (null for a new file) and `after`. `diffs`, of an operation "
                   "that is a module, lists the diffs of the `writefile` operations inside it, each with "
                   "`path`, `before` and `after`.")
    text = replace(text, "of a failure that the dry run let pass.",
                   "of a failure that the dry run let pass, and `inside` as above.")
    # The place of a failure inside an operation of std/ (rnclang/rnclang#382).
    text = replace(text, "- The fields of a dry run (", INSIDE_FIELD + "- The fields of a dry run (")
    text = replace(text, " In a dry run also `state`, `diff`, `failure` and `handler`. In a resumed run "
                   "`taken` is `true` for a step whose result comes from the earlier run |",
                   " In a dry run also `state`, `diff`, `diffs`, `failure` and `handler` |")
    text = replace(text, "- Version 1 has no pieces of the output of a process. The result holds the "
                   "complete text.\n", OUTPUT_RULES)

    # 5. Pending handlers; 6. the end; 7. an example with the event output.
    text = replace(text, "## 5. The end\n", HANDLER_EVENT + "## 6. The end\n")
    # The harness reads the error of a run from this event (conformance/README.md).
    text = replace(text, "and for a failed run `error` with `code`, `message` and `at`.",
                   "and for a failed run `error` with `code`, `message` and `at`. For a failure inside a "
                   "module, `error` also has `frames`: the module invocations that led to the failure, from "
                   "the innermost to the one in the entry file, each as `file:line:column`. For a failure "
                   "inside an operation that is a module, `error` has `inside` (section 3). "
                   "A run with `--tags` has `tags`, and a run with `--skip-tags` has `skipTags`: the tags "
                   "that the option gave, each once, in ascending order of the bytes of the names "
                   "([command-line.md](command-line.md), section \"Tags\").")
    text = text[:text.index("## 6. Example\n")] + WARNING_EVENT + HOST_EVENT + EVENTS_EXAMPLE

    # 4. Every try to open a session reports its machine (sessions.md,
    # section 6.3), so that a test can tell the machines apart.
    text = replace(text, "| `opening` | `session`, and `at` of the step that needs it |",
                   "| `opening` | `session`, `machine`, and `at` of the step that needs it |")
    # The names of a machine and of a session without a declaration
    # (rnclang/rnclang#269, points 4 and 5).
    text = replace(text, "## 5. Handlers that did not run\n",
                   "A session reports `opening` for every try to open it ([sessions.md](sessions.md), section "
                   "6.3). `machine` is the machine that the session reaches, as for an operation of `host`: the "
                   "setting `host` of an `ssh` session, and for a `sudo` session its user, `@` and the machine "
                   "of the session that it works through, such as `root@web01` (sessions.md, sections 4.2 and "
                   "4.3). `local` is never opened or closed and has neither event.\n\n"
                   "`session`, in these events and in `waiting`, is the name of the session in the scenario. "
                   "For a session without a declaration it is the name of its type, `sudo`, which is what the "
                   "scenario writes, as in the marker `$stream` ([network.md](network.md), section 10.5).\n\n"
                   "## 5. Handlers that did not run\n")
    text = replace(text, "A value that is not public is `{\"$redacted\": true}` ([secrets.md](secrets.md), "
                   "section 7).",
                   "A value that is not public is `{\"$redacted\": true}`, and so is each argument of a "
                   "step with `sensitive: true` ([secrets.md](secrets.md), section 7).")

    # What a dry run left (rnclang/rnclang#471).
    text = replace(text, "\n## 7. Warnings\n",
                   "\nThe event `end` of a dry run has `left`, an object with three counts "
                   "([dry-run.md](dry-run.md), section 4). An event of a run has no such field.\n\n"
                   "| Field | Value |\n|---|---|\n"
                   "| `planned` | The operations in the state planned, each iteration on its own. An operation that "
                   "was left out and then failed at its `output` counts too: its work is left |\n"
                   "| `changed` | Those of them whose result has `changed: true` |\n"
                   "| `unknown` | The steps in the state unknown, and the handlers in this state |\n\n"
                   "- A group, a module invocation or a `match` step that is planned is not counted: "
                   "the steps inside it are.\n"
                   "- An operation that is a module counts once.\n"
                   "- A dry run that failed has the counts of the steps that it reached.\n"
                   "\n## 7. Warnings\n")
    return text


INSIDE_FIELD = """\
- An operation that is a module fails at its invocation ([gdx.md](gdx.md), section 13.16). If the failure happened inside the module, `error` in the `result` of the operation also has `inside`: the position where it happened, as `file:line:column`, such as `std/prelude/file-line.rcl:24:1`. If a step of the module is such an operation too, `inside` is the position in the innermost one. Every other failure has no such field, and neither have the steps around the operation that fail with it. `inside` belongs to the event: a scenario that reads `result.error` does not see it.
- If an `exec`, `exec.read`, `sh` or `probe` failed there, `error` also has `process`, because the steps inside an operation have no events. It has `machine`, `cmd` with the words of the command, and `exitCode`, `stdout` and `stderr` of the result of the last try, as far as this result has them. No other event has `process`, and neither has the `failure` of a dry run. Values that are not public are redacted in it ([secrets.md](secrets.md), section 7).
"""


def drop_cases(text, names):
    """Remove the cases with the given names from the text of a case file.
    A case runs from its line "  - name: ..." up to the next line that is
    indented by less than four spaces. Empty lines at its end stay."""
    lines = text.splitlines(keepends=True)
    out = []
    found = set()
    i = 0
    while i < len(lines):
        match = re.match(r"^  - name: (.*)$", lines[i].rstrip("\n"))
        if match and match.group(1) in names:
            found.add(match.group(1))
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or lines[j].startswith("    ")):
                j += 1
            while j > i + 1 and not lines[j - 1].strip():
                j -= 1
            i = j
            continue
        out.append(lines[i])
        i += 1
    if found != set(names):
        raise PortError(f"no cases named {sorted(set(names) - found)}")
    return "".join(out)


# The syntax cases of GDX that Runcil does not take over, by file, with the
# reason. The pull request that ports them lists the same.
SAME_IN_SLICE1 = "slice1.yaml has the same source and result"
SAME_IN_FORMAT = "format.yaml has the same source and canonical text"
HEAD_IN_SLICE1 = "slice1.yaml has the same case with another head"
HEAD_IN_FORMAT = "format.yaml has the same case with another head"
DROPPED_SYNTAX = {
    "accepted.yaml": {
        "empty file": SAME_IN_SLICE1,
        "description as an argument of a slot": "slots are not part of Runcil",
    },
    "errors.yaml": {
        "carriage return without a line feed": SAME_IN_SLICE1,
        "NUL character": SAME_IN_SLICE1,
        "tab as indentation": SAME_IN_SLICE1,
        "dedent to an unknown column": SAME_IN_SLICE1,
        "indented line without a block": SAME_IN_SLICE1,
        "block without lines": SAME_IN_SLICE1,
        "octal number with the digit 8": SAME_IN_SLICE1,
        "string that is not closed": SAME_IN_SLICE1,
        "unknown escape": SAME_IN_SLICE1,
        "half of a surrogate pair": SAME_IN_SLICE1,
        "dollar sign without a name": SAME_IN_SLICE1,
        "interpolation that is not closed before the end of the string": SAME_IN_SLICE1,
        "fragment in a string in quotes": SAME_IN_SLICE1,
        "expression in a string": SAME_IN_SLICE1,
        "braces": SAME_IN_SLICE1,
        "bracket that is not closed": SAME_IN_SLICE1,
        "bracket without a partner": SAME_IN_SLICE1,
        "assignment": SAME_IN_SLICE1,
        "two arguments": SAME_IN_SLICE1,
        "argument without a space": SAME_IN_SLICE1,
        "reserved word as a value": SAME_IN_SLICE1,
        "reserved word as a command": SAME_IN_SLICE1,
        "quoted name of an argument": SAME_IN_SLICE1,
        "optional parameter": SAME_IN_SLICE1,
        "unknown duration unit": HEAD_IN_SLICE1,
        "duration that ends with a number": HEAD_IN_SLICE1,
        "parameter after values": SAME_IN_SLICE1,
        "step after the output": SAME_IN_SLICE1,
        "property given twice": SAME_IN_SLICE1,
        "reserved word as a name": SAME_IN_SLICE1,
        "description given twice": SAME_IN_SLICE1,
        "result named match": SAME_IN_SLICE1,
        "embed without a fill": "scenario embedding is not part of Runcil",
        "fill in an include": "include and fills are not part of Runcil",
        "path with an interpolation": "include is not part of Runcil",
        "key with an interpolation":
            "the check, not the syntax, decides the form of a key (language.md, section 11.2); "
            "check/keys.yaml has the case",
    },
    "format.yaml": {
        "types": SAME_IN_FORMAT,
        "optional field": SAME_IN_FORMAT,
        "comments": SAME_IN_FORMAT,
        "compact mapping in a list": SAME_IN_FORMAT,
        "block literal in a list": SAME_IN_FORMAT,
        "text of a block literal": SAME_IN_FORMAT,
        "kept line breaks": SAME_IN_FORMAT,
        "windows line endings": SAME_IN_FORMAT,
        "no final line break": SAME_IN_FORMAT,
        "pipeline on several lines": SAME_IN_FORMAT,
        "pipeline in a compact mapping": SAME_IN_FORMAT,
        "pipeline in a command": SAME_IN_FORMAT,
        "empty lines": HEAD_IN_SLICE1,
        "pipeline on one line": HEAD_IN_FORMAT,
        "spaces": "format.yaml covers the same spacing and keeps the property block",
        "comments in brackets": "format.yaml has the same source; format.md puts each element on its own line (section 6)",
    },
}


def note_cases(text, notes):
    """Put a comment line before each named case."""
    for name, note in notes.items():
        text = replace(text, f"  - name: {name}\n", f"  # {note}\n  - name: {name}\n")
    return text


SYNTAX_HEADER = "# The heads of operations are not checked in this stage.\n"


def edit_syntax_accepted(text, read):
    text = drop_cases(text, DROPPED_SYNTAX["accepted.yaml"])
    text = replace(text, "# Sources that an implementation must accept.\n",
                   "# Sources that an implementation must accept.\n" + SYNTAX_HEADER)
    # A value named match is RCL1205 (language.md, section 33.15). The case
    # keeps match as the name of a field.
    text = replace(text, "      values:\n          match: 1\n          b: x.match\n",
                   "      values:\n          a:\n              match: 1\n          b: x.match\n")
    # Include, embedding and slots are not part of Runcil (design/spec-review.md,
    # section 5.3). The cases keep their other invocations.
    text = cut(text, "\n      include \"./b.gdx\":\n", "  - name: sensitive results\n")
    text = cut(text, "\n      include \"c.gdx\":\n", "  - name: sensitive as an ordinary argument\n")
    # A step has a title, not a description (language.md, section 12.8).
    text = replace(text, "  - name: description of an operation\n    source: |\n      a:\n"
                   "          description: \"x $y\"\n",
                   "  - name: title of an operation\n    source: |\n      a:\n"
                   "          title: \"x $y\"\n")
    text = cut(text, "      slot s:\n", "      a:\n          args:\n")
    return text


def edit_syntax_errors(text, read):
    text = drop_cases(text, DROPPED_SYNTAX["errors.yaml"])
    text = replace(
        text, "cases:\n  # Text\n\n",
        "# Sources that an implementation must reject, with the code and the position\n"
        "# of the first error.\n" + SYNTAX_HEADER + "cases:\n")
    text = replace(text, "\n  # Characters and brackets\n", "")
    text = replace(text, "  # Selection, descriptions and sessions (draft 3)\n",
                   "  # Selection, descriptions and sessions\n")
    text = replace(text, "  # Sensitive results (gdx.md, section 34.16)\n", "  # Sensitive results\n")
    # A line that starts with |> and does not continue a pipeline is RCL1101
    # (language.md, section 9.1, and section 33.14, rule 11).
    text = replace(text, "          |> trim\n    error: {code: GDX1002, at: \"3:5\"}\n",
                   "          |> trim\n    error: {code: GDX1101, at: \"3:5\"}\n")
    text = replace(text, "          |> trim\n    error: {code: GDX1002, at: \"5:5\"}\n",
                   "          |> trim\n    error: {code: GDX1101, at: \"5:5\"}\n")
    return text


def edit_syntax_format(text, read):
    text = drop_cases(text, DROPPED_SYNTAX["format.yaml"])
    # A step has a title, not a description (language.md, section 12.8).
    text = replace(text, "            description :  \"c\"\n", "            title :  \"c\"\n")
    text = replace(text, "                  description: \"c\"\n", "                  title: \"c\"\n")
    text = replace(text, "# Sources and their canonical text.\n",
                   "# Sources and their canonical text. format.yaml has a case for each rule\n"
                   "# of format.md.\n")
    return text


def edit_check_accepted(text, read):
    # outputs is not in the grammar of this part. A block of fields as the
    # output is an anonymous record, and a possibly missing value makes its
    # field optional (language.md, section 11.2), which is what outputs means
    # in GDX (gdx.md, section 16.6). The case keeps its result.
    text = replace(text, "      outputs:\n          d: t.d\n", "      output:\n          d: t.d\n")
    # The empty map is written with braces (language.md, section 11.2).
    return replace(text, "          b: emptyMap[string]()\n", "          b: map[string] {}\n")


# A key of a map is a string in quotes; a name without quotes is a name of
# the program (design/spec-review.md, section 5.2, keys of a map). These are
# the blocks of the check cases of GDX that build a map. The quotes move the
# error of each case by two columns.
MAP_KEYS_CHECK_ERRORS = [
    ("          a: map[int]\n"
     "              x: \"s\"\n"
     "    error: {code: GDX2301, at: \"3:12\"}\n",
     "          a: map[int]\n"
     "              \"x\": \"s\"\n"
     "    error: {code: GDX2301, at: \"3:14\"}\n"),
    ("      output: map[list[int]] =\n"
     "          a: [1]\n"
     "          b: [2, \"x\"]\n"
     "    error: {code: GDX2301, at: \"23:12\"}\n",
     "      output: map[list[int]] =\n"
     "          \"a\": [1]\n"
     "          \"b\": [2, \"x\"]\n"
     "    error: {code: GDX2301, at: \"23:14\"}\n"),
]


def edit_check_errors(text, read):
    # A map accepts an identifier as a literal key in a read (section 11.4).
    text = drop_cases(text, {"field read on a map"})
    for old, new in MAP_KEYS_CHECK_ERRORS:
        text = replace(text, old, new)
    # Empty braces have no type of their own, as the empty list has none
    # (language.md, section 11.2).
    text = replace(
        text,
        "  - name: emptyMap without a type\n"
        "    source: |\n"
        "      values:\n"
        "          m: emptyMap()\n",
        "  - name: empty braces without a type\n"
        "    source: |\n"
        "      values:\n"
        "          m: {}\n",
    )
    return text


def unchanged(text, read):
    return text


TEST_STAGE = """\
## Cases of the `test` stage

A case runs the built-in `test` command in a new project with the files of
the case. Compare all reported failures, including their number, in any order.

| Key | Meaning |
|---|---|
| `name` | Unique within the file |
| `files` | A mapping from paths relative to the project root to their texts |
| `paths` | The paths after the command name. An empty list selects the working directory |
| `status` | The exit status, from 0 to 3 |
| `failed` | One entry for each failed test, with its `file`, the position `at` of the keyword as `line:column`, and its `name`. Empty unless the status is 1 |
| `error` | For status 3, the first diagnostic of the check, as in a check case |

The files and the paths use `/` as a separator. The project root is the
working directory. No path in the case can leave it.
"""


LINT_STAGE = """\
## Cases of the `lint` stage

A case runs a linter on the entry file of the case, with the rules that
it names. A rule is a registered rule of language.md, section 40.7, or a
rule of the case. A rule of the case stands for a registered rule and finds
advice at the positions that the case gives, so that a case can test the
lint annotations of section 40.6 apart from the registered rules.

| Key | Meaning |
|---|---|
| `name` | Unique within the file |
| `source`, `files`, `target`, `contracts` | As for the check stage |
| `rules` | The rules that run, by name. Each has `level`, `off`, `advice` or `error`, by default `advice`. A rule of the case also has `reports`, the positions where it finds something, each `line:column` in `main.rcl`, and `needs`, `syntax` or `check`, by default `syntax` |
| `advice` | The advice that the linter reports, in the order of positions: `rule` and `at` |
| `error` | The first error of the syntax or of the check, as in a check case |

A registered rule that a case does not name has the level `off`, so a case
keeps its result when more rules are registered. The rule `unused-nolint`
is the exception: it runs in every case with its default level, unless the
case names it.

The rules of a case are registered next to the rules of
[diagnostics.yaml](../spec/diagnostics.yaml), and their names differ from
theirs. The advice of a rule of the case is about the construct that
starts at its position:

- At the first token of an owner, after its annotations and prefix
  properties: the owner as a whole.
- At the first token of the value of a property: that property. The
  primary argument, the guard in the header and the title in the head of a
  group have their value there too.
- At the word `read` of `exec.read`: the property `readOnly` that it gives.

A rule with the level `off` reports nothing, and a rule that needs the
check reports nothing when the check fails. `advice` lists the advice of
every level.
"""


# The command convert is new in Runcil (spec/tool.md, section "convert").
CONVERT_STAGE = """\
## Cases of the `convert` stage

A case runs `convert` ([tool.md](../spec/tool.md), section "convert") in a
new working directory with the files of the case, as
`convert paths... -o out`.

| Key | Meaning |
|---|---|
| `name` | Unique within the file |
| `files` | A mapping from paths relative to the working directory to their texts: playbooks, the files of roles, and inventories |
| `roleDirs` | Optional nonempty list of project directories. Both commands take `--project-root .` and one `--role-dir` per element, in order, before the entry paths. A missing directory can test a command error. |
| `collections` | Optional nonempty list of project directories, each with a collection. Both commands take `--project-root .` once and one `--collection` per element, in order, after the options of `roleDirs`. A wrong directory can test a command error. |
| `paths` | The paths after the command name. Each names a file of `files`, a directory that holds some of them, or nothing that exists |
| `status` | The exit status: 0, 1 or 2 |
| `reported` | For the status 0 or 1, the places of the lines that report something not converted, each `file:line`, in any order. Empty for the status 0 |

- With the status 0 or 1, every `.rcl` file below `out` passes
  `check --os=linux` and is in its canonical text. Compare the places of
  `reported`, with their number, and not the reasons. Lines that are notes
  are not compared.
- With the status 2, `out` holds no file.

A case with the key `check` is for a tool that takes files of Ansible in an
`import` or as the entry (tool.md, sections "Files of Ansible in an import" and
"Files of Ansible as the entry"). It has no `paths` and no `reported`, and runs
`check --os=linux` with the path that `check` names. The root of the project is
the working directory.

| Key | Meaning |
|---|---|
| `check` | The entry: a file of `files`, or a directory that holds some of them |
| `status` | The exit status: 0, 2 or 3 |
| `errors` | For the status 3, every error, each `CODE file:line:column`, in any order |

The files and the paths use `/` as a separator. No path in the case can
leave the working directory.
"""


# The records of runs are new in Runcil (spec/tool.md, section "history").
HISTORY_STAGE = """\
## Cases of the `history` stage

A case runs `history` ([tool.md](../spec/tool.md), section "history") in a
new working directory with the files of the case, as `history argv...`. The
environment variable `RUNCIL_HISTORY` has the value `records`, so a command
line without `--history` reads the directory `records`.

| Key | Meaning |
|---|---|
| `name` | Unique within the file |
| `files` | A mapping from paths relative to the working directory to their texts: the records of runs, and other files |
| `argv` | The arguments after the command name, a list of strings |
| `status` | The exit status: 0 or 2 |
| `runs` | For the status 0, the ids of the runs that the command shows, in their order |
| `shows` | Optional, for the status 0: other texts that the command shows, such as the tags of a selection |

- With the status 0, standard output names the ids of `runs` in this order
  and the id of no other record of `files`. It also has every text of
  `shows`, at any place. The layout is the choice of the tool, so compare
  nothing else.
- The id of a run stands only in its record and in the name of that file, and
  a text of `shows` stands once in the files of the case, so a harness can
  search the output for it.

The files use `/` as a separator. No path in the case can leave the working
directory.
"""


DOC_STAGE = """\
## Cases of the `doc` stage

Run `doc --format json` twice, in two fresh project roots. Use each root
as the working directory and project root. Compare the output bytes before
parsing the document. They must be identical. No case runs a scenario or
test. No command of the source may create a file.

| Key | Meaning |
|---|---|
| `name` | Unique within the file |
| `files`, `paths` | As for the `test` stage |
| `showDefaults` | Whether to pass `--show-defaults` |
| `status` | The exit status, 0, 2 or 3 |
| `document` | For status 0, the version 1 object in `spec/tool.md`, section “Document data”. Replace each nonempty usage string with true before comparing the data |
| `error` | For status 3, the first diagnostic of the check, as in a check case |

On failure standard output must be empty. Compare objects without regard
to property order. Compare arrays in order. Additional properties count
as differences so that a case can check that a value stays private.
"""


WORLD_PROTOCOL = """\
## Built programs

A compilation target runs every case of `evaluate` and `run` as a program.
The harness builds the program from the case file, starts it, and stands for
the machines of the case through the world protocol. Everything that passes
between the two is text, so a program of any language can take part.

The program is built for the `target` of the case, or for the machine of the
harness if the case has none, and it runs on a machine of that target.

### Starting a case

A program can hold all cases of a file that have one target. The cases are
numbered from 0 in the order of the file. The harness starts the program once
for each case:

- The arguments of the command line are `--events json` and then the
  `options` of the case.
- The standard input is one JSON object, and then the end of the input.
  `case` is the number of the case. `args` holds the arguments of the case
  in the notation of values.md, section 16, and is an empty object if the
  case has none. The program binds them to the parameters of the entry
  scenario, `main.rcl`, as language.md, chapter 6, says.
- For a run case, the environment has the variable `RUNCIL_WORLD`. An
  evaluate case runs without it: it performs no operation on a machine.

### The world protocol

`RUNCIL_WORLD=fd:R,W` names two file descriptors that are open in the
program. The program reads the answers of the harness from `R` and writes its
requests to `W`. With the variable, the program works on no real machine:

- Every operation of `host`, every network operation and every read of a
  stream through `fs.open` is a request `call`.
- Every try to open a session other than `local` is a request `open`, and
  every closing of such a session a request `close`.
- Every read of the boot id of a machine, for `reboot`, is a request `call`
  with the operation `bootId` and no `args`. The harness answers it from
  `boots` of the machine with `result`, whose `output` is the boot id
  (sessions.md, section 9). It needs no entry of `world`.
- Every time that passes in the run is a request `sleep`.
- The value of every secret comes from a request `secret`.
- Every line that a prompt reads is a request `terminal`.

`message`, `sleep`, `fail`, and `random.string` without `path`, are performed
by the program itself, as in every run. `local` is the machine of the
program. It needs no `open` and no `close`.

A message is one JSON object on one line, in UTF-8, followed by a line feed.
Values are in the notation of values.md, section 16. A request has the key
`request` with its kind. The program writes a request and reads its answer
before it writes the next one, also when steps run at the same time. Every
request has one answer.

| Request | Fields | Answer |
|---|---|---|
| `open` | `type`, the session type; `settings`, its settings; `via`, the name of the machine that the session works through | `machine`, the name of the machine that the session reaches; for an `ssh` machine whose try succeeds, `kernel`, the name of the kernel that the machine reports; and for a try that fails, `failure` with `code`, and `message` if the case gives one |
| `call` | `machine`, the name of the machine; `operation`; `args`, the arguments of the operation, a secret with its real value | `result`, `failure`, `duration` and `state` of the entry of `world` that answers the call, those that the entry has |
| `close` | `machine` | An empty object |
| `sleep` | `duration`, above `0s` | `clock`, the time on the clock of the case after the sleep; `canceled` with the value `true` if the case cancels the run during the sleep |
| `secret` | `name` | `value`, the value from `secrets` of the case, or `{"$missing": true}` if the case gives none |
| `terminal` | `secret`, `true` for `prompt.secret` | `line`, the next line of `terminal` of the case; or `none` with the value `true` if the case has no `terminal`. A request after the last line fails the case |

The harness answers a `call` with the entry of `world` that the rules of the
run stage choose, and an `open` by the description of the machine
(sessions.md, section 9). A call that no entry answers, and a session that
fits no machine, fail the case. The harness then ends the program.

The program compares `kernel` of an answer with the profile of the session
(sessions.md, section 4.2). If they differ, the try failed with `RCL5307`:
the session is not open, and the program sends no `close` for it.

### The clock

The clock of a case starts at `0s`, and only `sleep` moves it. The program
keeps the time of the run on this clock:

- A call takes the `duration` of its answer, or no time without one.
- A wait between two tries, and a `sleep` step, take their duration.
- A deadline (execution.md, section 3.5) is a moment on this clock.

The program sends `sleep` when nothing in the run can go on until the clock
moves: every part of the run that is running waits for the end of a call or
of a wait, or for a deadline. The duration of the `sleep` is the time to the
earliest of these moments. So steps that run at the same time share one
clock, and their calls overlap in time.

When the clock reaches a moment, a call or a wait that ends at that moment
keeps its result. Then a deadline at that moment ends what runs under it, with
`RCL5003`. An operation whose last try succeeded with such a call has ended
and does not run then: the deadline of a group or of a module invocation
around it stops the step that would start next (execution.md, section 3.5).

### Cancellation

If a `sleep` would bring the clock to `cancelAt` of the case or past it, the
harness moves the clock only to `cancelAt` and answers with `canceled`. Only
this one answer has the field. The run is canceled at that moment
(execution.md, section 8): a call or a wait that ends then keeps its result,
and every other one that runs is ended with `RCL5004`, also where a deadline
falls on the same moment. The cleanup goes on with the same clock, and its
time limit is a deadline on it.

### Reading the result

When the program has ended, the harness reads three things.

- The exit status: 0 for `success`, 6 for `failed` with the error `GDX5010`,
  and 1 for `failed` with another error (tool.md, section "Exit status").
  Another status fails the case.
- Standard output: after a run that succeeded, the output of the entry
  scenario in the notation of values.md, section 16, on one line. A program
  that the harness builds writes this notation in the place of the text of
  `json(output)`, so that the types of the values can be compared. A
  scenario without an output writes nothing.
- Standard error: the event stream ([events.md](../events.md)). The error of
  the run is the `error` of the event `end`. Its `at` gives `at` and, for
  another file than `main.rcl`, `file` of the case; its `frames` give
  `frames`. The entries of `events` are compared as the run stage says.

The harness builds the list that it compares with `calls` from the events, in
their order:

- A `started` event of an operation is an entry with its `operation`,
  `args`, `machine` and `title`. A `started` event of a module invocation is
  an entry with `module`, `args` and `title`. An event whose `at` names
  another file than `main.rcl` gives the entry `file`.
- A `waiting` event is an entry `wait` with the duration of its `wait`.
- The events of a group give no entry.

- An `opening` event is an entry `open` with its `machine`, and a `closed`
  event is an entry `close` with its `machine`. A program writes the
  `opening` event of a try after the answer to its request `open`, so that
  the event names the machine of the answer.

### Example

This run case has two calls and a wait between them:

```yaml
  - name: second try after a wait
    source: |
      exec "systemctl restart app" as restart:
          policy.attempts: 2
          policy.delay: 5s

      output: restart.attempts
    world:
      - machine: local
        operation: exec
        args: {cmd: ["systemctl", "restart", "app"]}
        result: {exitCode: 1, stdout: "", stderr: "Job failed\\n"}
        duration: {"$duration": "2s"}
      - machine: local
        operation: exec
        args: {cmd: ["systemctl", "restart", "app"]}
        result: {exitCode: 0, stdout: "", stderr: ""}
        duration: {"$duration": "3s"}
    status: success
    output: 2
    calls:
      - machine: local
        operation: exec
        args: {cmd: ["systemctl", "restart", "app"]}
      - wait: {"$duration": "5s"}
      - machine: local
        operation: exec
        args: {cmd: ["systemctl", "restart", "app"]}
```

The harness starts the program with the argument `--events json`, the
variable `RUNCIL_WORLD=fd:3,4`, and this standard input:

```json
{"case":0,"args":{}}
```

The exchange, with `>` for a request on descriptor 4 and `<` for an answer
on descriptor 3:

```text
> {"request":"call","machine":"local","operation":"exec","args":{"cmd":["systemctl","restart","app"],"okCodes":[0],"readOnly":false}}
< {"result":{"exitCode":1,"stdout":"","stderr":"Job failed\\n"},"duration":{"$duration":"2s"}}
> {"request":"sleep","duration":{"$duration":"2s"}}
< {"clock":{"$duration":"2s"}}
> {"request":"sleep","duration":{"$duration":"5s"}}
< {"clock":{"$duration":"7s"}}
> {"request":"call","machine":"local","operation":"exec","args":{"cmd":["systemctl","restart","app"],"okCodes":[0],"readOnly":false}}
< {"result":{"exitCode":0,"stdout":"","stderr":""},"duration":{"$duration":"3s"}}
> {"request":"sleep","duration":{"$duration":"3s"}}
< {"clock":{"$duration":"10s"}}
```

The first `sleep` is the time of the first try, the second is the wait of
`delay`, and the third is the time of the second try. The program writes
these events to standard error, shown here without `time` and `args`:

```json
{"version":1,"event":"started","at":"main.rcl:1:1","depth":0,"operation":"exec","attempt":1,"machine":"local"}
{"version":1,"event":"waiting","at":"main.rcl:1:1","depth":0,"operation":"exec","attempt":1,"machine":"local","wait":"5s"}
{"version":1,"event":"started","at":"main.rcl:1:1","depth":0,"operation":"exec","attempt":2,"machine":"local"}
{"version":1,"event":"finished","at":"main.rcl:1:1","depth":0,"operation":"exec","attempt":2,"machine":"local","result":{"status":"success","outcome":"completed","succeeded":true,"failed":false,"skipped":false,"changed":null,"attempts":2,"duration":{"$duration":"10s"},"error":null,"stdout":"","stderr":"","exitCode":0,"text":""}}
{"version":1,"event":"end","status":"success","duration":"10s"}
```

It writes `2` and a line feed to standard output and ends with the status 0.
From the events the harness builds the calls `exec`, `wait` and `exec`. They
match `calls`, both entries of `world` were used, and the case passes.
"""


TOOL_STAGE = """\
## Cases of the `tool` stage

A tool case gives a scenario a command line ([command-line.md](../command-line.md)). It tests
which arguments the command line binds, not what the scenario does.

| Key | Meaning |
|---|---|
| `name` | Unique within the file |
| `source` | Text of the entry scenario. The check accepts it |
| `argv` | The arguments after the path of the scenario, a list of strings |
| `argsFile` | A file for `--args-file`: `name`, the name of the file, and `text`, its content. The file is in the working directory of the run, and `argv` names it |
| `inventory` | A file for `--inventory`, with the same keys. `argv` names it (inventory.md, section 10) |
| `args` | The arguments that the command line binds, by the names of the parameters, in the notation of values.md, section 16 |
| `status` | The exit status |
| `stdout` | With `status`: the text that the tool writes to standard output. Without the key, that text is not compared |
| `description` | With the status 0 and `--describe`: properties of the object that the tool writes to standard output. A property that the case does not name is not compared. The object matches `spec/program/description.schema.json` |
| `error` | With the status 2, for an error that has a code: `code`, and `at`, the position as `line:column`. For `RCL2012` also `leftOut`, the position of the step that the selection leaves out (execution.md, section 11.5). The text on standard error holds the code, and each position after the path of the scenario and a colon |

A case has `args` or `status`, never both.

- With `args`, the command line is valid, and the scenario starts with exactly
  these arguments: what `args` holds in the scenario (language.md, section
  6.4). A parameter that the command line does not give is not listed. The
  scenario runs on the machine of the harness, so its steps start only `echo`
  and `uname`, and write nothing.
- With `status`, the tool runs nothing and ends with this status: 2 for a
  command line or arguments that are not valid, 0 for `--help`,
  `--version`, `--describe` and `--list-tags`.

A case gives the same result with `run` on the source and with a program that
a tool builds from the source. How an implementation observes the arguments is
its own choice, for example a scenario that writes them as its output.
"""


GRAMMAR_CORPUS = """\
## The grammar corpus

`grammar/corpus.json` holds short inputs derived from spec/grammar.ebnf, with
the results of the reference review (language.md, appendix A): every rule in
its shortest context, every rule in each place of another rule, and every word
and spelling of a token. Negative inputs leave out one symbol of a rule, or put
a word that an identifier class excludes in place of the identifier, so their
text need not be valid. It belongs to the `syntax` stage and is no case file.
`tools/grammar_corpus.py --write` writes it, and the checks of this repository
fail when it is not what the grammar gives.

The file is one JSON object:

| Key | Meaning |
|---|---|
| `version` | `2`, the version of this format |
| `grammar` | `path` and `sha256` of the grammar that gives the inputs |
| `profile` | The limits of the derivation: `depth`, `maxTokens` and `maxCases` |
| `cases` | The inputs, sorted by `root` and then by `source`, one on each line of the file |

An input has these keys:

| Key | Meaning |
|---|---|
| `root` | `File`: `source` is a `.rcl` file. `Expr`: `source` is a template file `$(...)` whose insertion is the expression |
| `source` | The text |
| `result` | `accept` or `reject` |
| `error` | For a rejected input, if the reference gives it: `code` and `at` (`line:column`) of the first error |
| `shape` | For an accepted input: the shape of its reading |

The result covers the scanner, the grammar and the rules of language.md,
section 33.14, but not the constraints of section 33.15, whose codes are
`RCL1201` to `RCL1206`. Compare it before those constraints: an accepted input
has no other syntax error, though it can break a constraint, and a rejected
input has a syntax error outside those constraints; `code` and `at` are those
of the first one. Only one code of that range is in the corpus, because
section 3.3 gives it in place of an error of the grammar: a statement that
starts with a reserved word, such as `use` or `embed`, is `RCL1205` at the
word, not `RCL1101`. Compare it as an error of the grammar. A rejection by the
scanner has no `error`, because a token before the place where the scanner
stops can fail first (section 33.13).

The shape is a sorted list of pairs `[first, last]`. Each pair is a node of a
named production of the grammar that spans two tokens or more: the offsets of
its first and its last token, in code points from the start of `source`. `NL`,
`IN`, `OUT` and `EOF` do not count, the node of the whole input is left out,
and so are the nodes of an insertion in a string. Compare the shape without the
names of the grammar: no node of the tree of an implementation crosses a pair,
where `[a, b]` and `[c, d]` cross if `a < c <= b < d` or `c < a <= d < b`. A
tree with other nodes than the grammar can agree with the shape; a tree that
groups the tokens in another way, such as `x + y * z` read as `(x + y) * z`,
cannot.

"""


def edit_conformance_readme(text, read):
    readme = read("spec/README.md")

    # One notation for bytes in the values of a case (rnclang/rnclang#200).
    text = replace(text, "trailing spaces and carriage returns, written with escapes.\n",
                   "trailing spaces and carriage returns, written with escapes.\n\n"
                   "Arguments, results and outputs are values in the notation of\n"
                   "values.md, section 16. A value of the type `bytes` is\n"
                   "`{$bytes: \"...\"}` with the base64 of RFC 4648, section 4: the standard\n"
                   "alphabet, with padding, and no other characters. Each sequence of bytes has\n"
                   "exactly one such text. A YAML value with the tag `!!binary` is not part of the\n"
                   "notation.\n\n"
                   "A string stands for its UTF-8 bytes only where the value is a stream, which an\n"
                   "operation reads as bytes. These are the arguments with the type `stream` in their\n"
                   "contract (network.md, section 10.2), and two results of `world`:\n\n"
                   "- `stdin` of `exec`, `sh` and `probe`;\n"
                   "- `content` of `file`;\n"
                   "- `body` of `http.post`, `http.put` and `http.patch`;\n"
                   "- in a `result`, `body` of a network operation and `content` of `fs.open`.\n\n"
                   "There `\"abc\"` and `{$bytes: \"YWJj\"}` are the same value, and a harness compares\n"
                   "the bytes. Everywhere else a string is a string: an argument, a result or an\n"
                   "output of the type `bytes` is written with `$bytes`, also for a parameter with\n"
                   "the marker `utf8` (language.md, section 6.7), and a string is never equal to\n"
                   "bytes.\n")

    # A port that speaks no HTTP (rnclang/rnclang#462).
    row = "| `http.check` | `url`, `headers`, `user`, `password`, `ca`, `connectTimeout`, `redirects` | `statusCode` |\n"
    text = replace(text, row, row + "| `net.check` | `host`, `port`, `connectTimeout` | None |\n")

    # net.upload speaks http and https only (network.md, section 4.1).
    text = replace(text, "| `statusCode`, missing for a scheme without a status |", "| `statusCode` |")

    text = replace(text, "| `yaml` | Reading the YAML form | Rejected, or the GDX text that a YAML file denotes |\n", "")
    text = replace(
        text,
        "| `run` | Operations, against scripted machines | The operations that ran, the status, and the output or an error |\n",
        "| `run` | Operations, against scripted machines | The operations that ran, the status, and the output or an error |\n"
        "| `tool` | The command line of a scenario | The arguments that it binds, or the exit status |\n"
        "| `test` | The tests of selected files | The exit status and the tests that failed |\n"
        "| `doc` | The reference for the selected files | The public document or an error |\n"
        "| `history` | The command that shows the records of runs | The runs that it shows, or the exit status |\n"
        "| `lint` | Lint rules and annotations | The advice that is reported, or an error |\n",
    )
    text = cut(text, "## Cases of the `yaml` stage\n", "## Cases of the `check` stage\n")
    # The inputs derived from the grammar, with their reference results, as
    # data for every implementation (rnclang/rnclang#233).
    text = replace(text, "## Cases of the `check` stage\n", GRAMMAR_CORPUS + "## Cases of the `check` stage\n")
    # The argument permissions of a file is mode (design/spec-review.md,
    # section 5.2).
    text = replace(text, "`sha256` in lower case, `permissions`,", "`sha256` in lower case, `mode`,")

    # The overview of godexer defined two more keys of a check case.
    text = replace(
        text,
        "| `files` | Instead of `source`: the texts of several files by their names. The entry is `main.gdx` |\n",
        "| `files` | Instead of `source`: the texts of several files by their names. The names are paths from the root of the project. The entry is `main.gdx` |\n"
        "| `tool` | The version of the tool for the case ([project.md](../spec/project.md), section 2.6). A case whose `runcil.yaml` has the key `tool` has one |\n"
        "| `contracts` | Contract documents in addition to those of the specification |\n"
        "| `profile` | A profile, for a case about `GDX2104`. It is the profile of the program and of every session. Without it and without `profiles`, each of them has a profile that provides everything ([profiles/README.md](../spec/profiles/README.md)) |\n"
        "| `profiles` | Profiles by their names, for a case about the profile of a session ([sessions.md](../spec/sessions.md), section 1.3). The program has the profile with the name of `os` of `target`, and a session the profile that its setting `os` names. A name that the key does not give has the profile of the specification. A case with `profiles` has `target` and no `profile` |\n"
        "| `os` | The profile of the target of the entry file, by its name, as `--os` of `check` gives it ([tool.md](../spec/tool.md), section \"The build target\"). Without it, the profile of the program. A case with `os` has `profiles` |\n"
        "| `target` | The build target: a mapping with `os` and `arch` ([language.md](../spec/language.md), section 40.3). A case that uses `@build` or `@unit.build` has one. A case without it has the same result for every target |\n"
        "| `std` | Files of standard packages for the case, by their paths below `std/`, such as `fixture/package.yaml`. They are files of `std/` ([language.md](../spec/language.md), section 13.16) and stand beside the packages of the specification, under a name that the specification does not use. An error in such a file has `file` with the path below the root, such as `std/fixture/check.gdx` |\n",
    )
    # The target selects the source of every stage that checks it.
    text = replace(
        text,
        "| `args` | The supplied arguments by name, in the notation of [portability.md](../portability.md), section 16 |\n",
        "| `args` | The supplied arguments by name, in the notation of [portability.md](../portability.md), section 16 |\n"
        "| `target` | As for the check stage |\n",
    )

    # The overview of godexer defined the keys of a run case. Runcil keeps
    # them here, with the cases.
    run = between(readme, "A run case replaces the machines with a script.\n", "**Which stages")
    run = replace(run, "for a network operation, see [conformance/README.md](conformance/README.md)",
                  "for a network operation, see below")
    run = rebase(run, "spec/README.md", "spec/conformance/README.md")
    # The operations on files of operations.md, section 4.
    run = replace(run, "`exec`, `readfile`, `writefile`, `fs.stat` or `fs.list`;",
                  "`exec`, `readfile`, `fs.bytes`, `writefile`, `directory`, `link`, `fs.stat`, "
                  "`fs.list`, or `random.string` with `path`;")
    run = replace(run, "`output` for `readfile`, `fs.stat` and `fs.list`; `changed` for `writefile`;",
                  "`output` for `readfile`, `fs.bytes`, `fs.stat` and `fs.list`; `changed` for "
                  "`writefile`, `directory` and `link`; `output` and `changed` for `random.string`;")
    # The prompts and random.string without path are performed by the engine
    # (operations.md, section 5). The output of the entry scenario is a
    # public sink (secrets.md, section 4).
    run = replace(run, "- `message`, `sleep` and `fail` are performed by the engine and have no entry in "
                  "`world`. `sleep` does not wait in a test.",
                  "- `message`, `sleep`, `fail`, `prompt`, `prompt.secret`, and `random.string` without "
                  "`path`, are performed by the engine and have no entry in `world`. `sleep` does not "
                  "wait in a test. A prompt reads the next line of `terminal`. A case that gives too "
                  "few lines fails.")
    run = replace(run, "- `calls` lists every operation that started, also `message`, `sleep` and `fail`.",
                  "- `calls` lists every operation that started, also those that the engine performs.")
    run = replace(run, "The calls of `host` that it makes are answered by entries of `world` and are not "
                  "listed in `calls`.",
                  "The calls of `host` that it makes are answered by entries of `world` and are not "
                  "listed in `calls`. Its failure has the position of the invocation, without `file` "
                  "and `frames` (language.md, section 13.16).")
    run = replace(run, "In `calls` and in `output`, a value that is not public is `{$redacted: true}`.",
                  "In `calls`, a value that is not public is `{$redacted: true}`, and so is every argument of a step with `sensitive: true`.")
    # Nothing binds a required session of the entry scenario (sessions.md,
    # section 3).
    run = replace(run, "| `machines`, `sessions` | The scripted machines of the case by name, and the machines "
                  "of the required sessions of the entry scenario (sessions.md, section 9) |",
                  "| `machines` | The scripted machines of the case by name (sessions.md, section 9) |\n"
                  "| `inventory` | The inventory file: `name` and `text`. `options` names it with "
                  "`--inventory=name`. Without a parameter of the type `Inventory` the case runs through "
                  "the wrapper (inventory.md, section 10) |")
    run = replace(run, "| `name`, `source`, `files`, `args` | As above |",
                  "| `name`, `source`, `files`, `std`, `args`, `target` | As above |")
    run = replace(run, "A command line is the list of its words.",
                  "A command line is the list of its words.\n"
                  "- A `probe` also uses `exec` in `world` and `calls`. The engine accepts "
                  "every exit code and computes `ok` (operations.md, section 3.8).\n"
                  "- A machine receives `stdin` of a process, `content` of `file` and `body` of a "
                  "request as bytes. The case writes UTF-8 text as a string or with `$bytes`, and "
                  "other bytes with `$bytes` (section \"Files\").\n"
                  "- The path checks of `creates` and `removes` use `fs.stat` in `world`. "
                  "The checks are absent from `calls`, even when they skip the process.\n"
                  "- `file` with `backup` checks `path` and `backup` with `fs.stat` in `world` (operations.md, "
                  "section 4.2). The copy is a step of the write of `path`: the entry of `file` in `world` has "
                  "`backup` among its `args`, and a copy that cannot be written is the `failure` of that entry. No case shows the "
                  "owner, the group and the mode of the copy: a test of the machine checks them.\n"
                  "- For a `failure` of `file` with the code `GDX5206`, `message` is the end of the standard "
                  "error that the command of `validate` wrote. The engine under test decides whether the "
                  "message of the error quotes it (operations.md, section 4.2).")
    # Options of the program, and the events of a run (execution.md, section
    # 8; language.md, section 27.7).
    run = replace(run, "| `cancelAt` | The time on the clock of the case at which the run is canceled |\n",
                  "| `cancelAt` | The time on the clock of the case at which the run is canceled |\n"
                  "| `options` | Options of the program for the run, a list of strings, such as "
                  "`--run-handlers` (command-line.md) |\n"
                  "| `events` | Events that the run must report, in their order. See below |\n"
                  "| `collector` | What a collector of OpenTelemetry gets from the run (otlp.md). "
                  "See below |\n"
                  "| `terminal` | The lines that a person types on the terminal of the program, in "
                  "their order. Without it, the program has no terminal (operations.md, section 5.1) |\n")
    run = replace(run, "The steps of a hook are entries like all others.\n",
                  "The steps of a hook are entries like all others.\n\n"
                  "An entry of `events` is an event of the run, as `--events json` writes it "
                  "([events.md](../events.md)), with `event` and the fields that the case compares. Only the "
                  "events of the kinds that `events` names are compared: the run reports exactly "
                  "these, in this order. A field that an entry does not have is not compared, and one with the value `null` must be absent from the event. Inside `result`, `null` is the value null.\n\n"
                  "The size of a piece of output is not defined (events.md, section 3), so `output` "
                  "events are compared after their pieces are joined. The pieces of one stream of one "
                  "try count as one event, at the place of the first piece, whose `text` holds their "
                  "texts in their order. If a try has pieces of both streams, the event of `stdout` "
                  "comes first. A run case that compares `output` events has `--verbose` in "
                  "`options`.\n\n" + COLLECTOR_CASES)
    text = replace(
        text,
        "A script stands for the machines that a scenario works on. [The overview of\n"
        "the specification](../README.md) defines the keys of a case and the rules of\n"
        "the script.\n",
        run.rstrip("\n") + "\n",
    )
    text = replace(text,
                   "A network operation of the extension `godexer/http` (network.md) is an entry\n"
                   "of `world` with its name, such as `http.get`, as an operation of `host` is.\n",
                   "A network operation (network.md) is an entry of `world` with its name, such\n"
                   "as `http.get`, as an operation of `host` is.\n")
    text = replace(text, "It is a stream as the README of the specification says for every\nstream:",
                   "It is a stream as the rules above say for every\nstream:")
    text = replace(text, "has `changed` as `true`, `false`, or null if only the content of the URL can\ntell.\n",
                   "has `changed` as `true`, `false`, or null if only the content of the URL can\ntell. "
                   "`random.string` with `path` has `dryRun: true` among its `args` too.\nIts `result` "
                   "has `output` and `changed: false` for a file that exists, and\nonly `changed: true` "
                   "for a path where nothing is (operations.md, section 5.2).\n")
    # "read" is not part of Runcil (design/spec-review.md, section 5.2).
    text = cut(text, "`read` has no machine.", "The engine under test judges")

    # The stage tool is new in Runcil: the command line of a scenario is
    # tested as data (design/backends.md, constraint B11).
    # How a built program meets the harness (design/backends.md, section 4.1,
    # constraint B9).
    text = (text.rstrip("\n") + "\n\n" + WORLD_PROTOCOL + "\n" + TOOL_STAGE + "\n" + TEST_STAGE + "\n"
            + DOC_STAGE + "\n" + HISTORY_STAGE + "\n" + LINT_STAGE + "\n" + CONVERT_STAGE)
    # A process that outlives its connection (sessions.md, section 5.4).
    text = replace(text, "or a network operation by its name, such as `http.get` (network.md) |",
                   "`exec.resume`, which picks up a process whose connection was lost; or a network "
                   "operation by its name, such as `http.get` (network.md) |")
    text = replace(text, "| `duration` | How long the operation takes on the clock of the case. Without it, no time |\n",
                   "| `duration` | How long the operation takes on the clock of the case. Without it, no time |\n"
                   "| `state` | For `exec.resume` that finds neither the process nor its result: `absent`, "
                   "`gone` or `short`. See below |\n")
    text = replace(text, "- A `probe` also uses `exec` in `world` and `calls`.", RESUME
                   + "- A `probe` also uses `exec` in `world` and `calls`.")

    stages = between(readme, "**Which stages an implementation must pass**\n", "## Versions")
    stages = rebase(stages, "spec/README.md", "spec/conformance/README.md")
    stages = stages.replace("**Which stages an implementation must pass**\n",
                            "## Which stages an implementation must pass\n")
    stages = replace(stages, "| Checker | Syntax, Check |",
                     "| Checker | Syntax, Check |\n| Built-in test command | Test |\n"
                     "| Built-in doc command | Doc |\n| Built-in history command | History |\n"
                     "| Converter of Ansible input (`convert`) | Convert |\n"
                     "| Linter | Syntax, Check, Lint |")
    # A tool need not report advice (design/spec-review.md, finding K9).
    stages = replace(stages, "| Engine that reads source | All |",
                     "| Engine that reads source | All but Lint |")
    stages = replace(stages, "| Engine that reads plans | Evaluate, Run, with plans",
                     "| Engine that reads plans | Evaluate, Run, Tool, with plans")
    stages = replace(stages, "| Compilation target | Evaluate, Run: each case is compiled and the program is run",
                     "| Compilation target | Evaluate, Run, Tool: each case is compiled, and the program is run "
                     "as section \"Built programs\" says")
    text = (text.rstrip("\n") + "\n\n" + stages.rstrip("\n") + "\n\n"
            "A tool need not report advice, the codes `RCL7xxx`. Only a linter runs\n"
            "the lint stage.\n")
    # A step has a title, not a description (language.md, section 12.8).
    text = replace(text, "`machine` for an operation of `host`, and `description` if the case compares it.",
                   "`machine` for an operation of `host`, and `title` if the case compares it.")
    return text


# A variable that gave a secret is not passed on (rnclang/rnclang#326).
SECRET_VARIABLE = """\
Some programs read a token from their environment themselves. Such a program gets the variable only if the scenario writes it into `env`:

```gdx
secret token: string

exec "gh release list":
    env:
        GITHUB_TOKEN: token
```

With `--secret-env token=GITHUB_TOKEN`, the process gets the value under its old name. It got a secret from the scenario, so `stdout`, `stderr` and `text` of its result are not public (section 3).
"""

SECRETS_NO_CASES = """

No case tests the sources of section 8, or that a process gets no variable that gave a secret: in a run case the script stands for the machine, and no process runs. An implementation tests this with processes of its own.
"""


TEMPLATE_KEYS = """
A template is checked without its callers, and its parameters are public there. So the keys that it builds from a parameter are judged where `render` binds the parameter:

```rcl
secret token: string

template variables returns map[string]:
    param name: string
    param value: string

    data:
        "TOOL_$name": value

exec "tool", env: render(variables, name: "TOKEN", value: token)

exec "tool", env: render(variables, name: token, value: "1")
```

The first operation is valid. The second has the error at the argument `token`, because `name` reaches a key. The position is the same if the template is in another file: the template is right for its other callers.

- A parameter reaches a key if the key reads it, directly or through values, sections, the names of an `each`, and the parameters of a template that this one renders.
- If the call does not bind the parameter, its default gives the key, and each parameter that the default reads reaches the key. A key inside a default counts only if the call uses the default.
"""


def edit_secrets(text, read):
    """Sensitive values in the words of Runcil: no providers and no program
    that embeds the engine, the file descriptor as a source, and the output
    of a process that got a secret (design/spec-review.md, section 5.7)."""
    text = replace(text, "It belongs to [gdx.md](gdx.md), Version 2, Draft 3.",
                   "It belongs to [gdx.md](gdx.md), language version 1.")

    # 1. The types of language.md, section 4.9. A tool and a built program
    # get secrets in the same way.
    text = replace(text, "- `T` is `string`, `bytes`, or a scalar type of an extension, such as "
                   "`ssh.identity`. Another type",
                   "- `T` is `string` or `bytes`. Another type")
    text = replace(text,
                   "| The entry scenario, run by a command-line tool | A provider (section 7) |\n"
                   "| The entry scenario, run by a program | The program |\n",
                   "| The entry scenario | The sources of section 8 |\n")

    # 2. The record run is public (language.md, section 6.4).
    text = replace(text, "| The name of a parameter; `args`, `params`; a static resource | Public |",
                   "| The name of a parameter; `args`, `params`, `run`; `@embed` | Public |")
    # A file of the project is an annotation (rnclang/rnclang#468).
    text = replace(text, "A static resource is never a secret.", "A file of the project is never a secret.")

    # 4, 5 and 7. Braces mean what a block of fields means (language.md,
    # section 11.2; rnclang/rnclang#290): they are judged and redacted part
    # by part, and the keys of a map between them are a public sink.
    text = replace(text, "| The keys of a map or of a block | Public |",
                   "| The keys of a map, of a block and of braces | Public |")
    text = replace(text, "| A list that is written in brackets or as a block, a block of fields | "
                   "The first element or entry that the sink does not accept |",
                   "| A list that is written in brackets or as a block, a block of fields, braces | "
                   "The first element or entry that the sink does not accept |")
    text = replace(text, "A list or a block that is written in place is judged part by part. "
                   "A name is judged as a whole:",
                   "A list, a block or braces that are written in place are judged part by part. "
                   "A name is judged as a whole:")
    text = replace(text, "A list or a block that is written in place is redacted part by part; "
                   "the keys of a map stay |",
                   "A list, a block or braces that are written in place are redacted part by part; "
                   "the keys of a map stay |")

    # 3. The output of a process that got a value that is not public.
    text = replace(text, "if the contract gives it the level of an argument whose value is not public "
                   "(gdx.md, section 30.12), or if",
                   "if the contract gives it the level of an argument whose value is not public "
                   "([contracts/README.md](contracts/README.md)), or if")
    text = replace(text, "| `output` | Sensitive if `output` or `outputs` of the invocation",
                   "| `stdout`, `stderr` and `text` of `exec`, `sh` and `probe` | As every result field "
                   "of the contract. They are also sensitive if the process got a value that is not "
                   "public: in `env`, in `stdin`, or in its command or its script through `expose`. "
                   "`sensitive: false` makes them public again |\n"
                   "| `output` | Sensitive if `output` or `outputs` of the invocation")
    text = replace(text, "and the fields that it names if it is a list. `false` covers nothing.",
                   "and the fields that it names if it is a list. `false` covers nothing. On a "
                   "process it says that the output holds no secret: `stdout`, `stderr` and `text` "
                   "are then public, even if the process got a value that is not public. A field "
                   "that the contract marks stays sensitive.")
    text = replace(text, "The author marks the results that carry a secret. A program that prints a "
                   "secret that it received makes its output sensitive in fact, and only the author "
                   "knows that.",
                   "A program that got a secret can print it, so its output is sensitive by default. "
                   "A program can also print a secret that it did not get from the scenario, for "
                   "example one that it read from a file. Only the author knows that, and marks "
                   "such results.\n\n"
                   "The answer of an HTTP request is public too, also when the server repeats a "
                   "secret of the URL, of a header or of the body in it. The author marks it with "
                   "`sensitive: [\"headers\"]` or `sensitive: [\"body\"]` "
                   "([network.md](network.md), section 9.4).\n\n"
                   "A failure of a process whose output is not public still reports its code, its "
                   "position, its machine and its exit code. Its message quotes no output.")

    # 4. The class of an argument is in the contract; a step has a title; a
    # tool and a program print the output of the entry scenario.
    text = replace(text, "| The class that the contract gives it with `sensitive` (gdx.md, section 30.12). "
                   "Without one: public |",
                   "| The class that the contract gives it with `sensitive` "
                   "([contracts/README.md](contracts/README.md)). Without one: public |")
    # A parameter is a public sink with every marker (language.md, section 6.7).
    text = replace(text, "| An argument of a module invocation | Public |",
                   "| An argument of a module invocation, also the words of a command line for a "
                   "parameter with the marker `command` (gdx.md, section 6.7) | Public |")
    text = replace(text, "| `description`; the name of a group; every policy; `concurrency`; `maxFailures` | Public |",
                   "| `title`; every policy; `concurrency`; `maxFailures` | Public |")
    text = replace(text, "| `output` and `outputs` of the entry scenario, if a command-line tool runs it | Public |",
                   "| `output` and `outputs` of the entry scenario, which a tool and a program print | Public |")

    # A template is checked without its callers, so render judges a key that a
    # template builds from a parameter (rnclang/rnclang#374).
    text = replace(text, "| The keys of a map, of a block and of braces | Public |\n",
                   "| The keys of a map, of a block and of braces | Public |\n"
                   "| An argument of `render` for a parameter that reaches a key of a map in the "
                   "template (section 5) | Public |\n")
    text = replace(text, "These places are not sinks. A value of any level can stand there:\n\n",
                   "These places are not sinks. A value of any level can stand there:\n\n"
                   "- Every other argument of `render`. The result has the highest level of the "
                   "arguments (section 2).\n")
    text = replace(text, "\n---\n\n# 6. Modules\n", TEMPLATE_KEYS + "\n---\n\n# 6. Modules\n")

    # 7. No resumed run; the record of runs and the output of the scenario.
    text = replace(text, "| The record of a run (command-line.md, \"History\") | A value that is not public is "
                   "redacted, in the arguments and in the results. A resumed run does not get such a "
                   "value back (resume.md, section 7.2) |",
                   "| The record of a run ([tool.md](tool.md), section \"The record of a run\") | A value "
                   "that is not public is redacted, in the arguments, in the key of an iteration and "
                   "in the messages of failures. The record holds no result |")
    # A command of validate quotes the file that it refuses
    # (rnclang/rnclang#322), and the key of an iteration is a value
    # (rnclang/rnclang#323).
    text = replace(text, "An evaluation error that would quote such a value quotes nothing |\n",
                   "An evaluation error that would quote such a value quotes nothing |\n"
                   "| The message of an error of `validate` (operations.md, section 4.2) | It quotes "
                   "nothing of the standard error of the command if the new content or a word of the "
                   "command is not public, or if the operation has `sensitive: true` |\n"
                   "| The process that failed inside an operation, `process` ([events.md](events.md), "
                   "section 3) | It is redacted like the arguments and the result of the step inside. If "
                   "that step, or an operation or a module around it, has `sensitive: true`, there is no "
                   "`process` |\n"
                   "| The key of an iteration ([events.md](events.md), section 3) | It is redacted if "
                   "the collection of `each` is not public. The index is shown |\n")
    text = replace(text, "| The output of the scenario | A sensitive output is given to a program as it is. "
                   "A command-line tool does not accept one (section 4) |",
                   "| The output of the scenario | It is never sensitive (section 4) |")

    # 8. The options of a tool and of a program, the file descriptor, and no
    # variable of a secret in a process.
    text = replace(text, "# 8. Where a command-line tool gets secrets",
                   "# 8. Where a tool gets secrets")
    text = replace(text, "For every secret of the entry scenario, a tool uses the first source that applies.",
                   "For every secret of the entry scenario, `runcil run` and a built program use the "
                   "first source that applies.")
    text = replace(text, "1. An option of the command line: `--secret-env name=VARIABLE` or "
                   "`--secret-file name=path`.",
                   "1. An option of the command line: `--secret-env name=VARIABLE`, "
                   "`--secret-file name=path` or `--secret-fd name=N`. For a secret that none of them names, `--secrets-fd N`.")
    text = replace(text, "2. The entry for the name under `secrets` in `godexer.yaml`, the manifest of the project.",
                   "2. The entry for the name under `secrets` in `godexer.yaml`, the manifest of the "
                   "project ([project.md](project.md), section 2). A built program has no project "
                   "and skips this source, unless `run` starts it ([tool.md](tool.md), section "
                   "\"A program that was built before\").")
    # Where the command runs, and the size of its output (rnclang/rnclang#377).
    text = replace(text, "which runs on the machine of the tool with an empty input. An exit code "
                   "other than 0 is an error. Its standard error is not shown |",
                   "which runs on the machine of the tool, in the root of the project, with an empty "
                   "input. An exit code other than 0 is an error, and so is an output above the "
                   "limit of the tool: a secret is a token or a key, and no document. The error "
                   "names the secret. Its standard error is not shown |")
    text = replace(text, "| `command` | The standard output of the program,",
                   "| `--secret-fd` | The bytes that the tool reads from its open file descriptor `N` "
                   "until the end. A descriptor that is not open is an error |\n"
                   "| `--secrets-fd` | The value of the name in a JSON object ([values.md](values.md), "
                   "section 12.2) that the tool reads from its open file descriptor `N` until the end. "
                   "A value is a string, or `{\"$bytes\": \"…\"}` in base64 for a secret of the type "
                   "`bytes`. A name that is no secret of the scenario, and a text that is not one "
                   "complete object, are errors. `run` reads the object before the program starts, and has "
                   "the limit of the row `command` for it: 16 KiB or more |\n"
                   "| `command` | The standard output of the program,")
    text = replace(text, "- For the type `string` and for a scalar type of an extension, the value must be "
                   "valid UTF-8. From a file and from a command,",
                   "- For the type `string`, the value must be valid UTF-8. From a file, a file "
                   "descriptor, a command and Vault,")
    text = replace(text, "- For the type `bytes`, a file and a command give their bytes unchanged.",
                   "- For the type `bytes`, a file, a file descriptor and a command give their bytes "
                   "unchanged.")
    text = replace(text, "- An empty value is a value.\n",
                   "- An empty value is a value.\n"
                   "- The variables `GDX_SECRET_…` are not passed on to the processes of the "
                   "scenario ([operations.md](operations.md), section 3.2). Neither is a variable that "
                   "gave the value of a secret because `--secret-env` or the key `env` of the "
                   "manifest names it.\n\n" + SECRET_VARIABLE)
    # The arguments come before the secrets (rnclang/rnclang#405).
    text = replace(text, "All secrets are obtained before the first step,",
                   "The arguments are bound, and the selection of `--tags` and `--skip-tags` is "
                   "checked ([tool.md](tool.md), sections \"Argument file\" and \"Tags\"), before "
                   "the first secret is obtained. A command line that is not valid therefore asks "
                   "for no secret and starts no `command`. There is one exception: if the argument "
                   "file or the inventory can be read only once, as a pipe can, `run` may obtain the "
                   "secrets before it reads it.\n\n"
                   "All secrets are obtained before the first step,")

    # A server of Vault as a source (rnclang/rnclang#438).
    text = replace(text, "    command: [\"pass\", \"show\", \"infrastructure/vault\"]\n",
                   "    command: [\"pass\", \"show\", \"infrastructure/vault\"]\n"
                   "  dbPassword:\n    vault: {mount: secret, path: app/db, field: password}\n")
    text = replace(text, "| Prompt | The line that was typed, without its end |\n",
                   "| `vault` | A field of a secret that a server of HashiCorp Vault keeps (section "
                   "8.1) |\n| Prompt | The line that was typed, without its end |\n")
    text = replace(text, "therefore asks for no secret and starts no `command`.",
                   "therefore asks for no secret, starts no `command` and connects to no `vault`.")
    text = replace(text, "Left out for now: sources that fetch a value when it is first needed, "
                   "values that expire, and providers that are extensions.\n",
                   SERVICE_SECRETS +
                   "Left out for now: sources that fetch a value when it is first needed, values "
                   "that expire, and providers that are extensions.\n\n" + VAULT)

    # 10. A harness gives the secrets in the place of the sources.
    text = replace(text, "A harness passes them to the engine as a program would |",
                   "A harness passes them to the engine in the place of the sources of section 8 |")
    text = text.rstrip("\n") + SECRETS_NO_CASES
    text = replace(text, "| `output` | `{$redacted: true}` for a sensitive output |\n", "")
    # Redaction of messages is section 7.
    text = replace(text, "The message of an `error` never contains a sensitive value (section 5)",
                   "The message of an `error` never contains a sensitive value (section 7)")

    # 7. The property `sensitive` hides the arguments too
    # (rnclang/rnclang#418).
    text = replace(text, "are then public, even if the process got a value that is not public. A field "
                   "that the contract marks stays sensitive.",
                   "are then public, even if the process got a value that is not public. A field "
                   "that the contract marks stays sensitive. `true` also hides the arguments "
                   "(section 7.1), which has no effect on the level of a field.")
    text = replace(text, "| The arguments of an operation in an event | A value that is not public is redacted.",
                   "| The arguments of an operation in an event | Every value is redacted if the "
                   "operation has `sensitive: true`. Otherwise a value that is not public is redacted.")
    text = replace(text, "It is redacted if the collection of `each` is not public. The index is shown |",
                   "It is redacted if the collection of `each` is not public, or if the operation has "
                   "`sensitive: true`. The index is shown |")
    text = replace(text, "Redaction follows the level of the expression in the source, as the checker "
                   "computes it. An engine does not search values for secrets.\n",
                   "Redaction follows the level of the expression in the source, as the checker "
                   "computes it, and the property `sensitive`. An engine does not search values for "
                   "secrets.\n\n" + SENSITIVE_STEP)
    return text


VAULT = """\
## 8.1. Vault

The source `vault` reads one field of a secret from an engine of the type KV of a server of HashiCorp Vault, or of a server with the same HTTP API. The tool sends the requests itself and needs no other program.

```yaml
secrets:
  dbPassword:
    vault:
      mount: secret
      path: app/db
      field: password
```

| Key | Required | Meaning |
|---|---|---|
| `mount` | Yes | The path where the engine is mounted |
| `path` | Yes | The path of the secret in the engine, without the part `data/` that the API adds |
| `field` | Yes | The name of the field |
| `kv` | No | The version of the engine: `2`, which is the value without it, or `1` |

`mount` and `path` have no `/` at their start or end, no empty part, and no part `.` or `..`.

These variables of the environment say which server the tool asks, and with which token. `VAULT_ADDR`, `VAULT_TOKEN`, `VAULT_NAMESPACE` and `VAULT_CACERT` are those of the client of Vault:

| Variable | Meaning |
|---|---|
| `VAULT_ADDR` | The URL of the server, with the scheme `https` or `http`. Required |
| `VAULT_TOKEN` | The token |
| `VAULT_ROLE_ID` | The id of a role of AppRole. The tool logs in with it |
| `VAULT_SECRET_ID`, `VAULT_SECRET_ID_FILE` | The secret id for this login, or a file with it. Both together are an error |
| `VAULT_APPROLE_MOUNT` | The path where AppRole is mounted. Without it `approle` |
| `VAULT_NAMESPACE` | The namespace. Without it the request names none |
| `VAULT_CACERT` | A file with certificates in PEM. The certificate of the server has to lead to one of them, and no other authority counts then. Without the variable, the authorities of `http.get` on the machine of the tool count ([network.md](network.md), section 3.1) |

A variable with an empty value counts as one that is not set.

The tool takes the first token that it finds:

1. The value of `VAULT_TOKEN`.
2. The token of a login with AppRole, if `VAULT_ROLE_ID` is set. This is the way for a machine without a person: the token is new in every run, and lives as long as the role says.
3. The content of the file `.vault-token` in the directory that `HOME` names, without the white space around it. `vault login` writes this file.
4. None. The requests then have no header `X-Vault-Token`. A proxy of Vault on the same machine can add a token of its own, and a server refuses the request.

The login is a `POST` of `/v1/auth/<mount>/login` with a JSON object that has `role_id`, and `secret_id` if there is one. A role can do without. The secret id from a file has no white space around it. The answer has the status 200 and the token in `auth.client_token`. One login is enough for all entries. The rules below hold for it too: the namespace, the proxy, another server, and the errors.

Other ways to log in are left out, such as a certificate of the machine, a JWT or the identity that a cloud gives. The proxy of Vault knows them, and the tool can ask it without a token.

- The request is `GET` of `/v1/<mount>/data/<path>` for the version 2, and of `/v1/<mount>/<path>` for the version 1, below the path of `VAULT_ADDR`. It has the headers `X-Vault-Token` if there is a token, `X-Vault-Request` with the value `true`, and `X-Vault-Namespace` if there is a namespace. Entries with the same engine, path and version need one request.
- The proxy comes from the variables of [network.md](network.md), section 3.2, in the environment of the tool.
- A server can send the tool to another one with the status 307 or 308. The tool follows once, and never from `https` to `http`.
- The answer has the status 200 and the field in `data.data` for the version 2, and in `data` for the version 1. A field that is no string is an error. The type `bytes` gets the UTF-8 encoding of the string.
- Every other status, a server that cannot be reached, a certificate that is not trusted, and a server that does not answer in 30 seconds are errors. The error names the secret, the path of the request and the status, and the messages that the server gives in `errors`. It never holds a value, the token or the secret id. If there was no token, the error says so.
- The tool can read `VAULT_TOKEN` and `VAULT_SECRET_ID` for its own login.
  A scenario program started by the tool does not inherit either variable,
  even if the run reads nothing from Vault. A command that the manifest
  names as a secret source does not inherit them either. The same restriction applies
  to local commands of a standalone program or a library. A library leaves
  the environment of its host unchanged. As with other secret sources,
  a step can give its process an explicit value in `env`.
- A token is used before the first step only. One that expires during the run changes nothing. The tool neither renews nor revokes it, and the token of a login ends by itself.
- A lease is neither renewed nor revoked. An engine that makes a new secret for every request, such as the one for databases, is no source.

The tool connects to the server when it obtains the secrets, so `check`, `test`, `fmt` and `doc` never do. A built program reads no manifest. It gets such a secret from its caller: `run` can start it and obtain the secrets ([tool.md](tool.md), section "A program that was built before"), and another caller can hand them over with `--secrets-fd`.
"""


# Secrets of a program that a service manager starts (rnclang/rnclang#475).
SERVICE_SECRETS = """\
A service manager can give a secret to a program as a file that only this service reads. systemd does it with a credential, and `%d` stands for the directory of the credentials:

```ini
[Service]
LoadCredentialEncrypted=registry-token
ExecStart=/opt/app/deploy --secret-file registryToken=%d/registry-token
```

"""


DRY_RUN_OPERATIONS = """\
For the operations of the prelude this gives:

| Operation | In a dry run |
|---|---|
| `message` | Performed |
| `sleep` | Performed, but it does not wait |
| `fail` | Performed. The dry run fails as a run does |
| `prompt`, `prompt.secret` | Performed: the question is asked, and the answer is the output ([operations.md](operations.md), section 5.1) |
| `fs.read`, `fs.stat`, `fs.list`, `fs.bytes` | Performed |
| `probe`, and `exec` or `sh` with `readOnly: true` | Performed. `readOnly` is an assertion of the author ([operations.md](operations.md), section 3) |
| Every other `exec` and `sh` | Left out. With `creates` or `removes`, the check of the path is made first, and the step is skipped if it says so ([operations.md](operations.md), section 3.6) |
| `file` | Compares, and writes nothing ([operations.md](operations.md), section 4.5) |
| `directory`, `link` | Compare with one call of `fs.stat`, and change nothing ([operations.md](operations.md), sections 4.7 and 4.8) |
| `random.string` | Without `path`, makes no value: the output is unknown. With `path`, reads a file that exists, and writes no file that does not ([operations.md](operations.md), section 5.2) |
| `file.line`, `file.block` | Read the file and compare with `file`: they write nothing, and their end reports the diff ([operations.md](operations.md), sections 4.9 and 4.10) |
| `reboot` | Left out. It reads no boot id and opens no session ([operations.md](operations.md), section 5.3) |
| `fs.stream` | Performed. It reads nothing ([network.md](network.md), section 10.1) |
| `http.get`, `http.check`, `net.check` | Performed ([network.md](network.md), section 9.3) |
| `http.post`, `http.put`, `http.patch`, `http.delete` | Performed with `readOnly: true`, and left out without it |
| `net.download` | Compares, and fetches nothing ([network.md](network.md), section 9.3) |
| `net.upload` | Left out |
| `facts`, `facts.user` | Performed: each of their calls only reads ([operations.md](operations.md), section 8) |
| `package`, `package.upgrade`, `service`, `service.restart`, `service.reload`, `user`, `user.group` | Make their probes and leave out their changes ([operations.md](operations.md), section 9.1) |
| An operation that is a module (gdx.md, section 13.16) | Its module is gone through. Its steps follow these rules, and the operation is planned if one of its steps is |
"""


def edit_dry_run(text, read):
    """Dry runs with the operations and the capabilities of Runcil, without
    the stale points of section 11 (design/spec-review.md, findings C5 and
    C6)."""
    text = replace(text, "A scenario cannot ask whether it runs dry, and no expression tests for an "
                   "unknown value.", "A scenario and every module it calls can read `run.dryRun` "
                   "([language.md](language.md), section 6.4). It is `true` in a dry run and `false` "
                   "in an ordinary run. For example, a guard `when: not run.dryRun` can leave out a "
                   "probe of a service that is yet to start. A true guard does not change which "
                   "operations a dry run can perform. No expression tests for an unknown value.")
    # The order of handlers is that of the text (rnclang/rnclang#525).
    text = replace(text, "are gone through in the order of their first notification (gdx.md, "
                   "section 27.2)", "are gone through in the order of gdx.md, section 27.2")
    text = replace(text, "as a step in the state unknown, in the order in which the handlers became "
                   "possible.", "as a step in the state unknown, in the same order.")
    text = replace(text, "It belongs to [gdx.md](gdx.md), Version 2, Draft 3.",
                   "It belongs to [gdx.md](gdx.md), language version 1.")
    text = replace(text, "Section 29.6 of gdx.md introduces it. This document defines",
                   "A tool starts it with `--dry-run` ([command-line.md](command-line.md)). This document defines")
    text = replace(text, "[operations.md](operations.md), sections 4.5 and 9, defines what `writefile` and the "
                   "state operations do in a dry run.",
                   "[operations.md](operations.md) defines what each operation does in a dry run: section 2.1 "
                   "by the capabilities of its contract, and the section of the operation where it compares.")

    # 1. The processes and the composed operations of Runcil.
    text = replace(text, "- The engine never calls `writefile` of a machine. It calls `exec` only for a process "
                   "that the scenario marks with `readOnly: true`, and for the probes of a composed operation "
                   "(operations.md, sections 8 and 9).\n"
                   "- It sends a network request only if the request cannot change anything "
                   "([network.md](network.md), section 9.3).\n",
                   "- The engine never changes a file, a directory or a link of a machine. It runs a process "
                   "only if the process has `readOnly: true`, as `exec.read` and `probe` give it.\n"
                   "- It sends a network request only if the request cannot change anything "
                   "([network.md](network.md), section 9.3).\n")

    # 2. operations.md, section 2.1, decides by the capabilities.
    text = replace(text, between(text, "The contract of an operation says what a dry run does with it",
                                 "A group, a module invocation and a `match` step are entered as in a run."),
                   "The contract of an operation says what a dry run does with it, with the capabilities "
                   "`planning` and `application` ([operations.md](operations.md), section 2.1). "
                   "`planning: true` performs the operation, and `conditional` performs it if its argument "
                   "`readOnly` is true. With `application: true` as well, the operation has a form for a dry "
                   "run: it reads and compares, and leaves the change out. The specification of the operation "
                   "defines the form. Every other operation is left out.\n\n"
                   + DRY_RUN_OPERATIONS + "\n")

    # 3 and 4. A step has a title (gdx.md, section 12.8).
    text = replace(text, "| The description of a step; the name of a group | The step goes on. Its event has no "
                   "description |",
                   "| The title of a step or of a group | The step goes on. Its event has no title |")
    text = replace(text, "- Nothing of a step in the state unknown is evaluated or performed: no description, no "
                   "argument,",
                   "- Nothing of a step in the state unknown is evaluated or performed: no title, no argument,")

    # Each entry of outputs is judged on its own (rnclang/rnclang#393).
    text = replace(text, "| `output` or `outputs` | The output is unknown |\n",
                   "| `output` | The output is unknown as a whole |\n"
                   "| An entry of `outputs` | The entry is unknown. The other entries are evaluated and "
                   "keep their values, so the output is a record |\n")
    text = replace(text, "| The `output` of the scenario | The dry run reports the output as unknown |\n",
                   "| `output` or an entry of `outputs` of the scenario | The dry run reports the output, "
                   "or the entry, as unknown |\n")
    text = replace(text, "| `output` | `output` or `outputs` of the invocation, evaluated with this result. "
                   "Without them, the output of the contract: unknown |\n",
                   "| `output` | `output` or `outputs` of the invocation, evaluated with this result "
                   "(section 3.3). Without them, the output of the contract: unknown |\n")
    text = replace(text, "- `output` is evaluated as in a run. It is unknown if it reads an unknown value.\n",
                   "- `output` and `outputs` are evaluated as in a run. Section 3.3 says what is unknown if "
                   "they read an unknown value.\n")
    text = replace(text, "- `items` is unknown if the output of an iteration is unknown.\n",
                   "- `items` is unknown if the output of an iteration is unknown as a whole.\n")
    text = replace(text, "- the output of the scenario, which can be unknown.\n",
                   "- the output of the scenario, which can be unknown as a whole or in entries of `outputs`.\n")
    text = replace(text, "| `output` | `{$unknown: true}` if the output is unknown |\n",
                   "| `output` | `{$unknown: true}` if the output is unknown. An unknown entry of `outputs` "
                   "has this form in its place |\n")

    # 5. The contract key changed (operations.md, section 2.1).
    text = replace(text, "3. Null for `exec`, `http.post`, `http.put`, `http.patch`, `http.delete` and "
                   "`http.upload`: that is what these operations give after every success.",
                   "3. Null for an operation whose contract gives `changed: null`, such as `exec` and `sh`: "
                   "that is what it gives after every success.")
    text = replace(text, "`writefile` and the state operations publish what their comparison found: a success, "
                   "the `changed` that the comparison gives, and an output that says what a run would do. "
                   "operations.md, sections 4.5 and 9.1, defines the values.",
                   "`file`, `directory`, `link` and `random.string` with `path` publish what their comparison "
                   "found: a success, the `changed` that the comparison gives, and the output where the "
                   "operation has one. operations.md, sections 4.5, 4.7, 4.8 and 5.2, defines the values.")

    # 6. An operation of host works on a machine. Streams belong to a later
    # part, and so do the state operations of GDX.
    text = replace(text, " It covers a session that cannot be opened, and a state operation that finds no tool "
                   "(`GDX5007`).", " It covers a session that cannot be opened.")
    text = replace(text, "An operation works on a machine if it has the receiver `host` or reads a stream: "
                   "`read` works on the machine of its source.",
                   "An operation works on a machine if it is an operation of `host` "
                   "([operations.md](operations.md)).")

    # 9. Events are defined in events.md. An operation that is a module is
    # one step, so it carries the diffs of the files that it compares.
    text = replace(text, "| `diff` | For `writefile`: the old and the new content (operations.md, section 4.5) |\n",
                   "| `diff` | For `writefile`: the old and the new content (operations.md, section 4.5) |\n"
                   "| `diffs` | For an operation that is a module: the diffs of the `writefile` operations "
                   "inside it that have one, in their order, each with `path` in addition. Absent if "
                   "none has one |\n")
    text = replace(text, "- The diff of every `writefile` that has one.",
                   "- The diff of every `writefile` that has one, also inside an operation that is a module.")
    text = replace(text, "| `diff` | For `writefile`: `before` and `after`. It is always compared: an entry of a "
                   "`writefile` without it expects that the engine reports no diff |\n",
                   "| `diff` | For `writefile`: `before` and `after`. It is always compared: an entry of a "
                   "`writefile` without it expects that the engine reports no diff |\n"
                   "| `diffs` | For an operation that is a module: its list of diffs, each with `path`, "
                   "`before` and `after`. It is always compared: an entry of such an operation without "
                   "it expects that the engine reports no diff |\n")
    text = replace(text, "A dry run reports the events of a run (README.md),",
                   "A dry run reports the events of a run ([events.md](events.md)),")
    text = replace(text, "It names the step as the source writes it and has the position of the step. It has "
                   "no description and no arguments.",
                   "It names the step as the source writes it and has the position of the step. It has "
                   "no title and no arguments.")
    text = replace(text, "- Every step in the state planned or unknown: its position, its operation, its "
                   "description, its state, and its `changed`.",
                   "- Every step in the state planned or unknown: its position, its operation, its title, its "
                   "state, and its `changed`.")

    # 8. A session that opens is verified (sessions.md, section 4.2).
    text = replace(text, "- `sudo` and `ssh` work as in a run. A probe through a `sudo` session runs as the "
                   "other user.",
                   "- `sudo` and `ssh` work as in a run. A probe through a `sudo` session runs as the "
                   "other user. An `ssh` session that opens verifies the system of its machine "
                   "([sessions.md](sessions.md), section 4.2); a session that no operation of the dry run "
                   "opens is not verified.")

    # 10. The calls of the operations that compare.
    text = replace(text, "Its keys are those of a run case (README.md), with these differences.",
                   "Its keys are those of a run case ([conformance/README.md](conformance/README.md)), with "
                   "these differences.")
    text = replace(text, "| `world` | Holds the calls that a dry run makes: the read-only operations, the calls of "
                   "`writefile` in a dry run, and the probes.",
                   "| `world` | Holds the calls that a dry run makes: the operations that only read, the calls "
                   "that an operation with a form for a dry run makes, and the processes with "
                   "`readOnly: true`.")

    # 11. The events fix a format (finding C5), and no setting distrusts
    # readOnly (finding C6).
    text = replace(text, "- A format of the report for programs. The events carry everything that the report "
                   "shows; their format is not fixed yet (README.md).\n",
                   "- A format of the report for programs. Programs read the events, which carry everything "
                   "that the report shows.\n")
    text = replace(text, "- A setting that does not trust `readOnly: true` (gdx.md, section 12.7).\n", "")

    # A dry run with a selection (execution.md, section 11).
    text = replace(text, "A dry run answers one question:",
                   "A dry run takes `--tags` and `--skip-tags` as a run does "
                   "([execution.md](execution.md), section 11). The selection and its errors are those "
                   "of a run, and they come before the first step. The dry run then goes through the "
                   "steps that the selection kept. A step that the selection leaves out has no state: "
                   "it is neither planned nor unknown, and the report has no line for it.\n\n"
                   "A dry run answers one question:")
    text = replace(text, "- A last line that says how many operations are planned and how many steps are unknown.\n",
                   "- A last line that says how many operations are planned and how many steps are unknown.\n"
                   "- The tags of `--tags` and of `--skip-tags`, if the dry run has a selection.\n")

    # What the work that is left says about the machine (rnclang/rnclang#471).
    text = replace(text, "A dry run has work left if at least one step is planned or unknown. "
                   "This fact is part of its outcome (section 9).\n",
                   "A dry run has work left if at least one step is planned or unknown. "
                   "This fact is part of its outcome (section 9). An operation that was left out and then "
                   "failed, because its `output` cannot be evaluated, is in the state failed. Its work is "
                   "left all the same, and the counts of section 9.2 hold it as a planned operation.\n\n"
                   "Work that is left does not always mean that a machine differs from its scenario. "
                   "A dry run that came to its end says one of three things:\n\n"
                   "| The dry run | When |\n|---|---|\n"
                   "| Found nothing to do | No work is left |\n"
                   "| Found a difference | An operation is planned, and its result has `changed: true`: "
                   "a comparison or a probe saw the difference, or `changedWhen` says so |\n"
                   "| Cannot say | Work is left, and there is no such operation. A process that was left "
                   "out has `changed: null`, and a step whose guard reads its output is unknown |\n")
    text = replace(text, "- whether work is left (section 4); and\n",
                   "- how many operations are planned, how many of them have `changed: true` in their "
                   "result, and how many steps are unknown. These counts say which case of section 4 the "
                   "dry run is; and\n")
    return text


# Sessions (design/spec-review.md, sections 5.2 and 5.7; design/sugar.md,
# S4 and S5): every execution has a target, local and sudo need no
# declaration, ssh opens a connection with three tries, and a lost
# connection is tried again by the rule of execution.md.
SESSION_NAMES = """\
An operation of `host` that is written without a session works on the target (section 1.1).

`local`, `sudo` and `ssh` are the session types of the prelude ([gdx.md](gdx.md), section 25.8). A scenario uses them without an import. A name that a file declares comes before `sudo` and `ssh`: a parameter, a secret, a value, a result, a session, an alias and a name of `each` can have such a name, and in the scope that declares it the name means what the file declares ([gdx.md](gdx.md), sections 25.12 and 28.8). The session type keeps its name where the type of a session stands. `local` and `target` are names of the language: a value, a session or an alias with one of these names is the error `GDX2006`, at the name, and `GDX2007` in an inner scope.

## 1.1. The target

Every execution has a target: a session whose type implements the interface `host`.

| Execution | Its target |
|---|---|
| The entry scenario | The machine that runs the engine, a session of the type `local`, unless a tool binds another one |
| A step of a group with `on` | The session that `on` names ([gdx.md](gdx.md), section 25.11) |
| An invocation whose head starts with a session | That session |
| A module invocation without a session | The target of its caller |
| A hook or a handler | The target of the scope that declares it |
| Every other step | The target of the scope that holds it |

- An operation of `host`, or a command whose receiver is `host`, that is written without a session works on the target. `exec "uname"` and `target.exec "uname"` are the same operation.
- A session before the head of an invocation sets the target of that invocation, for an operation and for a module: `root.package "nginx"` and `root.webserver domain: name`. Inside the module, an operation without a session works on that session.
- A module needs no declaration to work on its target. One module file runs on the machine of the program, through `sudo` and over `ssh`, as its caller decides.
- `target` is a predeclared name of the type `session[host]`. It stands where a session stands: `via: target`, or a binding in `using`. It names the target of the scope where it stands. In the properties of an invocation, that is the target of the scope that holds the invocation, also when a session stands before the head. In a `sessions` block and in `on` of a group, it is the target of the scope around the group, so that a session of the group can work through it.
- `local.exec` works on the machine that runs the engine, whatever the target is.

## 1.2. Sessions without a declaration

The name of a session type of the prelude whose settings all have defaults stands for a session of that type with those defaults. `local` has no settings. The settings of `sudo` all have defaults: `via` is the target, and `user` is `root`.

```gdx
sudo.exec "systemctl restart app"
```

is the short form of

```gdx
sessions:
    admin: sudo:
        via: target

admin.exec "systemctl restart app"
```

- The name stands wherever a session stands: before the head of an invocation, as the value of `on`, in `using` and in `via`.
- In one sequence of steps it is one session for every use. The steps of a scenario, of a group, of an iteration of a group, of a hook and of a handler are such a sequence. The session is opened at its first use, as section 2.2 says, and closed when the sequence ends. If the sequence gave handlers to the sequence around it ([gdx.md](gdx.md), section 27.8), it is closed when the sequence that runs them ends.
- In the `sessions` block of a group and in `on` of a group, the name is the session of the sequence that holds the group, as `target` there is the target around the group (section 1.1). So `on: sudo` works through the target around the group, and the later steps of the sequence that holds the group use the same session. A group that declares a session with the name `sudo` hides that session, and `on: sudo` then names the session of the group.
- It counts as declared after the sessions that the scope declares, in the order of its first use, so it is closed before them. A session that a setting names, as in `via: sudo`, counts as declared just before the first session that names it instead. It is therefore closed after the sessions that work through it (section 2.4).
- `ssh` has settings without a default, so its name is no session: `ssh.exec "uname"` is the error `GDX2203`, at `ssh`.
- A `sudo` with a password, with another user or through another session than the target needs a declaration.

## 1.3. The profile of a session

A profile says what a system provides (profiles/README.md). The program has the profile of its build target ([gdx.md](gdx.md), section 40.3). Every session has a profile too: that of the system of its machine. The two are independent, so a program for macOS can work on Linux machines.

| Session | Its profile |
|---|---|
| A session of the type `local` | The profile of the program |
| A session of the type `ssh` | The profile that its setting `os` names: `linux` without the setting |
| A session of the type `sudo` | The profile of the session of `via`. A `sudo` without `via` works through the target and has its profile |
| A required session | The profile of the session that the caller binds |
| `target` | The profile of the session that it names |

The contract of a session type says which of the first three rows holds for it, with the key `profile` ([contracts/README.md](contracts/README.md)). A session type of a later part or of a package says it in the same way, so a machine of another kind brings a profile of its own.

- The check knows the profile of every session. A profile never depends on a value of the run: the setting `os` is a constant expression ([gdx.md](gdx.md), section 8.10), and its value is the name of a profile.
- A step is checked with the profile of its target (section 1.1). An operation that this profile lacks is the error `GDX2104` (section 8). An operation that needs no session, such as `message`, is performed by the program and is checked with the profile of the program. An operation needs a session if it belongs to an interface or has one as its receiver, as the network operations have `host`.
- A module is checked once for each set of profiles that its invocations give to its target and to its required sessions. An operation that one of these profiles lacks is the error `GDX2104` in the file of the module. So a module that invokes `package` is valid on a Linux machine, and an invocation on a session with `os: "darwin"` makes it an error.
- In an entry file, the target is a session of the type `local`, unless a tool binds another session. A tool does so in a run over an inventory (inventory.md, section 5.5), and for a check with `--os` ([command-line.md](command-line.md), section "The build target"): the target then has the profile that the tool names. A required session of an entry file, which nothing binds, has the profile of that target.
- An `ssh` session that connects through another session keeps the profile of its own setting `os`: `via` of `ssh` is a way to reach the machine, and the machine is not that of `via` (section 4.2).
- `@build` and `@unit.build` select source by the build target of the program, never by a session ([gdx.md](gdx.md), section 40.3).
- The run verifies the profile of an `ssh` session each time it opens it (section 4.2).

"""

SESSION_ENTRY = """\
The entry scenario has no caller, so nothing binds a required session of it. A tool refuses such a scenario before the run, as an error of its arguments, and nothing runs ([command-line.md](command-line.md)). A scenario that works on the machine of its target needs no required session (section 1.1)."""

SESSION_SYSTEM = """\
**The system of the machine.** Each time `ssh` opens a connection, it reads the name of the kernel of the machine after the login, as `uname -s` prints it, and compares it with the key `kernel` of the profile of the session (profiles/README.md). `facts` gives the same name as `kernel` ([operations.md](operations.md), section 8.1). A profile without the key is not compared.

If the machine reports a name that is not the `kernel` of the profile, it does not have the system that the scenario was checked for. The try fails with `RCL5307`, and the engine closes the connection: the session is not open, and no operation of the scenario has run on the machine. The failure is not tried again (section 6.1). Its message names the machine, the kernel that it reported and the profile of the session, and says that the setting `os` names the profile.

The read is part of the try and of its limit `connectTimeout`:

| The read | The try |
|---|---|
| Gives a name | Succeeds if the name is the `kernel` of the profile. Otherwise it fails with `RCL5307` |
| Gives no name: the machine has no `uname`, or `uname` ends with another exit code than 0 or prints nothing | Fails with `RCL5307`. The message says that the machine did not name its system |
| Does not end within `connectTimeout`, or the connection is lost before it ends | Fails with `RCL5301`, as for a machine that does not answer, and is tried again (section 6.3) |

**The name of the machine.** The events and the record of a run name the machine of an `ssh` session by its setting `host`, as the scenario gives it ([events.md](events.md), section 4). In a run case, the script names the machines (section 9)."""

SESSION_END = """\
When the run is canceled or a deadline passes, the engine asks the machine to end the process and gives up the operation. It does not wait for the process, and it cannot know whether it ended. The outcome is `unknown` (operations.md, section 3.5).

`ssh` and `sudo` send `TERM`, and `KILL` five seconds later. The signals go to the process group of the shell of the call if that shell leads a group: the machine has `setsid`, or its SSH server starts the command in a group of its own. What the process started then ends with it, unless it left the group. Otherwise the signals reach only the process: what it started can go on, and the message of the failure says so.

On macOS, the processes of a group do not get a signal at the same moment. This holds for every session type. A shell can see that its command was ended before its own signal comes, and then it runs the next command of its script. The shell of `sh` has the option `-e` (operations.md, section 3.7) and ends there. A script without this option can go on: with `exec ["sh", "-c", "pg_dump db >new; mv new current"]`, a deadline can leave a part of the dump as `current`. If the commands of such a script depend on each other, it begins with `set -e`."""

SESSION_TOOLS = """\
| Session type | The machine has |
|---|---|
| `ssh` | An SSH server that lets the user run a command, and that allows forwarded connections for the network operations ([network.md](network.md), section 3); a POSIX shell with the name `sh`; for the file operations the tools `cat`, `chmod`, `chown`, `ln`, `ls`, `mkdir`, `mv`, `readlink`, `rm`, `rmdir`, `stat` and `sync`, `cp`, `getfacl` and `setfacl` to keep the attributes and the ACL of a file ([operations.md](operations.md), section 4.2), and `chcon` and `restorecon` on a machine with SELinux; `sleep` to end a process (section 5.1); `cat`, `dd`, `mkdir`, `rm`, `sleep`, `tee` and `wc`, and on macOS `ps` and `sysctl`, to keep a process whose connection is lost (section 5.4); and `uname` to name its system when the session opens (section 4.2) |
| `sudo` | The program `sudo`; `sh`; and the same tools as `ssh`, without `uname` |

A machine can lack `setsid`. Without it, `ssh` and `sudo` end a process alone, unless the SSH server starts the shell of the call as the leader of a group (section 5.1). It can also lack the tools that keep a process: the process then ends as section 6.2 says when its connection is lost.

No interpreter, no agent and nothing that a scenario would have to install first."""

SESSION_MODULES = """\
An operation that is a module ([gdx.md](gdx.md), section 13.16) works through the operations that it invokes. It needs what they need, and the programs that its processes run.

`reboot` ([operations.md](operations.md), section 5.3) needs `systemctl`, or `shutdown` on a machine without `systemctl`. It reads the boot id from the file `/proc/sys/kernel/random/boot_id` on Linux, and with `sysctl` on macOS.

## 5.4. A process that outlives its connection

Under the conditions below, a process that `exec` or `sh` runs over
`ssh` can continue after a disconnect. The machine keeps the process.
If the engine reconnects in time, it collects the result and the
remaining output of that same process. Losing access to a machine
does not establish that the command stopped or that it can safely
run a second time.

This holds for a session of the type `ssh`, and for a `sudo` session that works through one, if all of these are true:

- `reconnectTimeout` of the `ssh` session is above `0s`.
- The process has neither `readOnly: true` nor `stdin`, and it is no `probe`. A process that only reads runs again after a loss ([execution.md](execution.md), section 3.2). An input that the loss cut off would look complete to the program.
- The machine has the tools for it (section 5.3) and a place for the output that takes a new directory. The place is `/tmp`. If the output of the process is not public ([secrets.md](secrets.md), section 4), as after a process that got a secret, it is `/dev/shm`, which Linux keeps in memory. A machine without it, such as macOS, has no place for such an output.
- The shell of the call leads a process group (section 5.1).

Otherwise the process is as section 6.2 says. Nothing tells the difference before a connection is lost. The message of `GDX5304` does.

The engine gives the call a new name that nobody can guess. On the machine, the shell of the call makes a directory with this name, which only the user of the session can enter, and then starts the program. The output goes to the engine and into files of this directory. The exit code goes there too.

After a loss the engine waits for the machine (section 6.3) and asks for the directory. The request makes the directory if the machine does not have it, and a directory is made only once. So the first request cannot start the program any more, also if it is still on its way:

| The machine has | What happens |
|---|---|
| No directory. Its system did not start again since the call, and the call was sent less than `reconnectTimeout` plus one minute ago | The program did not start and cannot start any more. The operation fails with `GDX5304` and the outcome `notStarted`, and gets a further try ([execution.md](execution.md), section 3.2) |
| The process, which runs | The engine reads on from the byte after the last one that it has. What came in the meantime follows at once |
| The exit code | The engine reads the rest of the output, and the operation has the result of the process |
| No directory, and the row above does not hold, or the engine heard that the program started | The program can have run, and its result is gone. `GDX5304` with the outcome `unknown` |
| A directory with neither the process nor an exit code | Something ended the process, or the system started again. `GDX5304` with the outcome `unknown` |
| An output that is not complete, because a disk was full | `GDX5304` with the outcome `unknown`. The process itself does not see this |

- A missing directory proves only for a while that nothing started, because the machine removes the directory of a process that nobody asks for (below). The engine measures the time since the call with a clock that also goes on while its computer sleeps. Otherwise a laptop that slept for an hour would run a command again that had ended long ago.
- All of this is one try. `attempts` counts it once, and there is no limit for the number of losses that the engine bridges.
- The process does not stop while the machine is away, so the timeout of the operation goes on too. (One that prints a lot can wait until the machine notices the loss or the engine is back.) If the timeout passes meanwhile, the engine still waits for the machine: a process that ended counts with its result, and one that still runs is ended then, with `GDX5003`.
- A deadline of a group or a module around the operation, and a cancellation, end the wait. The operation fails with `GDX5003` or `GDX5004` and the outcome `unknown`.
- A machine that accepts the login and then says nothing about the process has not come back. The engine asks again, with the pauses of section 6.3, and the time goes on.
- If the machine does not come back in time, the operation fails with `GDX5304` and the outcome `unknown`. If it is back but the session cannot be opened, for example because it refuses the login, the code is that of the opening (section 6.1), and the outcome is `unknown` too. In all these cases the process can go on, and the message says so.
- When the engine has the result, the machine removes the directory. If the engine does not come back, the machine removes it by itself: when the process has ended and the machine has noticed the loss, it waits one minute more than `reconnectTimeout`. After a restart of the system the directory can stay until the system cleans its temporary files.
- A value of `env` or of the command is in none of these files, and no output that is not public is on a disk.
- With `KillUserProcesses=yes` of systemd, the end of a connection ends the processes of its login. Such a process is gone when the engine asks.

The shell of the call waits for the program, and not the SSH server. A shell reports a program that a signal ended with an exit code above 128. For most signals it also says so, and then the operation fails with `GDX5104` as on every machine. `INT`, `PIPE` and `TERM` are the exceptions: some shells give nothing but the exit codes 130, 141 and 143, and so does the operation.
"""

RESUME = """\
- An `exec` with the `failure` `GDX5304` is a process that lost its connection. Its `result` can have the `stdout` and `stderr` that arrived before. If the machine keeps the process (sessions.md, section 5.4), the engine opens the session again and picks the process up with `exec.resume`, which has the `args` of the `exec` and is absent from `calls`. Its entry in `world` has what an `exec` has: `result`, whose `stdout` and `stderr` are what the engine does not have yet, and `failure` for a process that a signal ended or whose connection was lost once more. `duration` is how long the process still runs. Without it, the process has ended, so its result counts also after its timeout. `state` stands in the place of all of them: `absent` for a process that did not start, `gone` for one that left no exit code, and `short` for one whose output is not complete.
"""

SESSION_LOST = """\
A process that its machine keeps is the exception to the second row: the operation waits for the machine and goes on with the process (section 5.4).

The engine cannot say whether an operation with the outcome `unknown` did its work. Whether it is tried again follows [execution.md](execution.md), section 3.2: only if the operation is safe to repeat, and if tries are left or the loss of the connection gives a further one. Of the operations of `host`, `fs.read`, `fs.bytes`, `fs.stat`, `fs.list`, `file`, `directory` and `link` are safe to repeat, and so are a process with `readOnly: true`, a `probe`, and a process with `creates` or `removes`. Before the next try, the session is opened again (section 6.3).

After a try with an unknown outcome, `changed` of the result is not `false`, whatever the later tries report (execution.md, section 3.2).

## 6.3. Opening again

Each time a connection must be opened, for the first use or after a loss, `ssh` makes up to three tries, and after a loss more (below). It waits one second before the second try, and three seconds before the third. Only `GDX5301` leads to a further try: a failure before the login changed nothing, so a further try is always safe. A try that logs in ends with the check of the system of the machine (section 4.2). Each try has the limit `connectTimeout`. The waits are `waiting` events with `session` ([events.md](events.md), section 4), and the tries count toward the deadline of the operation that waits.

**After a loss.** A machine whose connection was lost is often back a moment later: a laptop changes its network, or a router starts again. So an `ssh` session that lost its connection waits longer for its machine than one that was never open. After the third try it goes on, with a wait of ten seconds before each further try, until the time `reconnectTimeout` of the session is over.

- The time starts with the first try after the loss. After the third try, a wait that would end later than this time does not start, and the opening has failed.
- Every other rule is that of a first opening. A machine that refuses the login or has another key, such as one that was installed again, fails at once.
- The opening does not count toward the timeout of the operation that needs the session ([execution.md](execution.md), section 3.5). The deadline of a group or a module around it, and a cancellation, end it as section 6.4 says.
- Each of these waits is a `waiting` event with `remaining`, so that a person sees how long the run still waits.
- After an opening that failed, and that no deadline or cancellation ended, the engine no longer expects the machine. Until the session is open again, an opening makes up to three tries, as a first one does. So the steps of a cleanup do not wait that long one after the other.
- If the session works through another `ssh` session that lost its connection too, the time of both starts with the first try that the operation makes for one of them. The times do not add up.
- `reconnectTimeout: 0s` leaves the three tries. The option `--reconnect-timeout` of a run takes the place of the setting in every `ssh` session ([tool.md](tool.md), section "Options of a program").

A connection that `reboot` ended is not lost: `reboot` waits for the machine itself ([operations.md](operations.md), section 5.3).

`sudo` tests `sudo` once when its session opens, after the session that it works through is open. The test has the limit `connectTimeout` of the `sudo` session.

| The test | The operation fails with |
|---|---|
| `sudo` ran and refused, or gave no answer within the limit | `GDX5305`. It is not tried again |
| The machine below did not start the command of the test within the limit, or its connection was lost before the test ended | `GDX5304` and the outcome `notStarted`. `sudo` said nothing, and the connection below counts as lost |

After `GDX5304` the operation is tried again if tries are left or the loss gives a further one ([execution.md](execution.md), section 3.2). The next try opens the lost session below first, and then tests `sudo` again.

A try of `ssh` through `via` that reaches no machine can have two causes. If the session of `via` does not answer either, or its connection has ended, that connection is lost: the operation fails with `GDX5304` and the outcome `notStarted`, without a further try of the session, and the next try of the operation opens the session of `via` again first. Otherwise the failure is `GDX5301`.

Operations that wait for the same session share one opening. They do not each open a connection.

A session is opened again after a loss because its type has the capability `reconnect` ([operations.md](operations.md), section 2.1). `ssh` and `sudo` have it. `local` loses no connection.

These tries are separate from the tries of an operation. With `attempts: 2` in the policy of an operation, a machine that was never reached is contacted up to six times before the operation fails.

## 6.4. A stop while a session opens

A deadline or a cancellation can end the opening of a session: a try to open it, the test of `sudo`, or a wait between two tries. The operation that needed the session then fails with `GDX5003` or `GDX5004` ([execution.md](execution.md), sections 3.5 and 8). The session stays closed. A stop says nothing about the machine: after a loss, the next opening waits for the machine again (section 6.3).

The outcome of the operation says whether the operation reached the machine:

| Situation | `outcome` |
|---|---|
| The session could not be opened, and the operation was not sent | `notStarted` |
| The operation may have been sent, with no confirmation | `unknown` |
| The operation ran, and the connection was lost | `unknown` |

A deadline or a cancellation during the opening, when the operation has certainly not been sent, gives `notStarted`, as every other failure of an opening does (section 6.1). The outcome is `notStarted` only when the operation has certainly not been sent: once it may have been sent, the outcome is `unknown`. This distinction is what makes automatic retries safe (execution.md, section 3.2). `notStarted` does not mean that opening the session had no side effects, such as a login that the machine records. It means that the operation was not sent.
"""

SESSION_CASES = """\
A run case scripts machines by name.

| Key | Meaning |
|---|---|
| `machines` | A map from the name of a scripted machine to its description. `local` always exists and is not listed |

A description has:

| Key | Meaning |
|---|---|
| `type` | The session type: `ssh` or `sudo` |
| `settings` | Settings that the session must have, in the notation of portability.md, section 16. A setting that is not listed is not compared. A secret stands with its real value |
| `via` | The name of the machine that the session works through. A `sudo` without a declaration has the machine of its target, `local` in the entry scenario |
| `open` | A list with one entry for each try to open the session, in the order of the tries of the case. An entry is `{}` for a success, or has `failure` with a `code`. Without the key, every try succeeds. With it, a try after the last entry fails the case |
| `boots` | For an `ssh` machine: its boot ids, one for each start of its system, for `reboot`. The first is the id before the first reboot of the case. A `sudo` has the boot ids of the machine that it works through |
| `kernel` | For an `ssh` machine: the name of the kernel that the machine reports when a session opens (section 4.2). Without the key, `Linux`. A `sudo` reads no system and has no such key |

When the engine opens a session, the harness finds the machine with this type, these settings and this `via`. A session that fits no machine fails the case.

A run case is checked with profiles that provide everything (profiles/README.md). An `ssh` session of the case has the `kernel` of the profile of the specification that its setting `os` names: `Linux` for `linux`, and `Darwin` for `darwin`. A try that the script lets succeed ends with the check of section 4.2. If the kernel of the machine is another one, the try fails with `RCL5307`: it is an entry `open` in `calls`, the session is not open, and no entry `close` follows for it.

In `calls`:

- Every try to open a session is an entry with the single key `open` and the name of the machine. Closing is an entry with the single key `close`.
- An operation on a machine has `machine` with its name, as before.
- A wait between two tries to open is a `wait` entry.

In `world`, an entry with `failure` and the code `GDX5304` also closes the connection of its machine. The next operation there must open the session again. An entry of `open` with this code does the same to the machine that the session works through.

An entry `exec` with this failure is a process that lost its connection. If the machine keeps the process (section 5.4), the engine opens the session again and asks for it with the operation `exec.resume`, whose `args` are those of the `exec`. This entry of `world` says what the machine has then ([conformance/README.md](../conformance/README.md)). It is a part of the try and has no entry in `calls`.

`reboot` is an entry of `world` with its machine and no `result`. A read of the boot id is no entry: the harness answers it from `boots`, with the id of the current start of the system. After the entry of `reboot`, every connection to that system is closed: of the machine, of the machine that a `sudo` among them works through, and of every `sudo` that works through one of them. The first try after it that opens a session there starts the next boot id of `boots`, or keeps the last one if no other follows. So a machine whose `boots` has one id comes back with its old boot id.

A `reboot` that fails before it starts opens no session. Its entry in `calls` has no `machine` when its session is not open, as for `sudo.reboot` in the entry scenario.
"""


EXEC_BEHIND_A_SHELL = """\
`ssh` and `sudo` start a program through the shell of the machine, which cannot do everything that `local` does. A scenario that has to run on every machine relies on the second column only.

| | On every machine | On `local` too |
|---|---|---|
| A name in `env` | The letters `A` to `Z` and `a` to `z`, digits and `_`, without a digit at the start, and not a name that a shell keeps for itself (the list below) | Every name that operations.md, section 3.2, allows |
| A file that can be started | A script whose first two bytes are `#!`, and a binary in the format of the system: ELF on Linux, Mach-O on macOS | Every file that the system starts, such as one of a format that is registered with `binfmt_misc` of Linux |
| The first argument of the process | The first element of `cmd`. If the shell knows another program by that name than the one that operations.md, section 3.1, finds, it is the path of the program, whose last part is that name | The first element of `cmd` |

- `local` starts a process without a shell, so nothing keeps it from passing every name, and some programs read names such as `npm_config_//registry.npmjs.org/:_authToken`. That is why it takes more names than `ssh` and `sudo`.
- With another name in `env`, the operation fails on `ssh` and `sudo` with `GDX5006` before the process starts, and the message names the variable. A shell can keep these names for itself: `_`, `BASHOPTS`, `BASHPID`, `BASH_ARGV0`, `DIRSTACK`, `EPOCHREALTIME`, `EUID`, `FUNCNAME`, `GROUPS`, `HISTCMD`, `LINENO`, `OPTIND`, `PIPESTATUS`, `PPID`, `RANDOM`, `SECONDS`, `SHELLOPTS`, `SRANDOM` and `UID`. The program `env` can set every name, but it takes the value on its command line, which other users of the machine can read. An author who accepts that for a value writes it there: `exec ["env", "A.B=1", "program"]`.
- Another file is `GDX5103` on `ssh` and `sudo`, before anything of it runs. A shell would take it for a script and run its lines, also those of a damaged binary. The author names the interpreter instead, as in `exec ["sh", "script"]` and `exec ["java", "-jar", "app.jar"]`, or uses `sh`, and the message says so.
- A file that starts like a binary of the system and is none that it can start, such as one for another processor, is `GDX5103` on `local`. On `ssh` and `sudo` the shell can have tried it. Then the exit code of the shell counts like that of a program: `GDX5101`, unless `okCodes` accepts it.

"""


def edit_sessions(text, read):
    """Sessions with the target, the short forms S4 and S5, the tries of ssh
    and the end of a process on another machine (design/spec-review.md,
    sections 5.2 and 5.7; design/runtime.md, section 4.3)."""
    # The scope that runs the handlers of another one closes the sessions of
    # that one (language.md, section 27.8).
    text = replace(text, "- A session is closed after a failure and after a cancellation too",
                   "- If the scope gave handlers to the scope around it ([gdx.md](gdx.md), section 27.8), its "
                   "sessions are closed at the end of the scope that runs these handlers, before the sessions of "
                   "that scope. Of two such scopes, one inside the other, the sessions of the inner one are closed "
                   "first.\n"
                   "- A session is closed after a failure and after a cancellation too")
    text = replace(text, "It belongs to [gdx.md](gdx.md), Version 2, Draft 3.",
                   "It belongs to [gdx.md](gdx.md), language version 1.")
    text = replace(text, "This document makes them exact: when a session is opened",
                   "This document makes them exact: the target, the profile of a session, when a session is opened")

    # 1. Sessions, the target and the names of the prelude.
    text = replace(text, "| `session name: T` | A required session. The caller provides it |\n",
                   "| `session name: T` | A required session. The caller provides it |\n"
                   "| `local`, `sudo` | A session without a declaration (section 1.2) |\n"
                   "| `target` | The target of the scope (section 1.1) |\n")
    text = replace(text, "A session is not data. Its name stands in three places only:\n\n"
                   "- As the first name of an invocation head: `remote.exec [\"uname\"]`.\n",
                   "A session is not data. Its name stands in four places only:\n\n"
                   "- As the first name of an invocation head: `remote.exec [\"uname\"]`, `remote.deploy`.\n"
                   "- As the value of `on` of a group: `on: remote`.\n")
    text = replace(text, between(text, "An operation of `host` that is written without a session works on the machine",
                                 "---\n\n# 2. Managed sessions"),
                   SESSION_NAMES)
    text = replace(text, "and sessions that are declared before it. A session can therefore",
                   "sessions that are declared before it, and `target`, which is the target of the scope "
                   "around the block (section 1.1). A session can therefore")

    # 2. A setting that fails, and the sessions whose settings were never bound
    # (rnclang/rnclang#269, points 1 to 3).
    text = replace(text, "| At the top of a scenario | After the parameters are bound, before the first step, in the "
                   "order of the source |",
                   "| At the top of a scenario | After the parameters are bound, before the first step, in the "
                   "order of the source. In a module this is a part of the binding of the invocation, as "
                   "the defaults of its parameters are: after them, and before the module is entered "
                   "(execution.md, section 2) |")
    text = replace(text, "A setting that cannot be evaluated, or that is outside its limits, fails the scope: the run "
                   "before its first step, or the group as a failure of its binding (execution.md, section 2).",
                   "A setting that cannot be evaluated, or that is outside its limits, fails the scope: the run "
                   "before its first step; a group, as a failure of its binding; and the invocation of a module "
                   "that declares the session at its top, as a failure of the binding of the invocation "
                   "(execution.md, section 2). `allowFail` does not cover the failure of a group or of an "
                   "invocation, it is not tried again, and the hooks run. Section 2.2 says what happens to an "
                   "operation in such a hook that needs a session whose settings were not bound.")
    text = replace(text, "If the session cannot be opened, the operation that needed it fails (section 6). The session "
                   "stays closed, and the next operation that needs it tries again.\n",
                   "If the session cannot be opened, the operation that needed it fails (section 6). The session "
                   "stays closed, and the next operation that needs it tries again.\n\n"
                   "A session whose settings were never bound cannot be opened. This happens when a group fails "
                   "before the run reaches the declaration of the session, for example because a policy or a "
                   "setting of the group fails (section 2.1), and a hook of the group works on the session "
                   "through `on`. An operation that needs such a session fails before it starts, with `GDX5006` "
                   "and the outcome `notStarted`, at the operation. Its message names the session. The operation "
                   "never works on another machine in the place of its target, so nothing runs on any machine.\n")
    text = replace(text, "- The sessions of a scope are closed in the reverse order of their declarations. A session is "
                   "therefore closed before the session that it works through.",
                   "- The sessions of a scope are closed in the reverse order of their declarations. A session is "
                   "therefore closed before the session that it works through. A session without a declaration "
                   "counts as declared where section 1.2 says.")

    # 3. A required session is for a second machine. target is predeclared.
    text = replace(text, "A module says which sessions it needs.\n\n```gdx\nsession target: host\n```",
                   "A module works on its target and needs no declaration for that. A required session is "
                   "for a second machine, and for a session type that is not a host.\n\n"
                   "```gdx\nsession backup: host\n```")
    text = replace(text, "```gdx\nrestart \"nginx.service\":\n    using:\n        target: remote\n```",
                   "```gdx\narchive \"/var/lib/app\":\n    using:\n        backup: storage\n```")
    text = replace(text, between(text, "A required session of the entry scenario is bound by the program",
                                 "\n\n---\n\n# 4. The session types"),
                   SESSION_ENTRY)

    # 4.1. local needs no declaration.
    text = replace(text, "Such a session is useful for one purpose: to bind it where a module requires a `host`.",
                   "A scenario needs no such declaration: `local` is a session without one (section 1.2). "
                   "`local.exec` works on the machine that runs the engine whatever the target is.\n\n"
                   "A `local` session has the profile of the program (section 1.3). Nothing is verified: "
                   "the program runs on a machine of its build target.")

    # 4.2. ssh: a secret is a string, reconnect is gone, and the session
    # names the profile of its machine (rnclang#208).
    text = replace(text, "| `user` | `string` | Required | The user on the machine |\n",
                   "| `user` | `string` | Required | The user on the machine |\n"
                   "| `os` | `string` | `\"linux\"` | The profile of the machine: `\"linux\"` or `\"darwin\"`. "
                   "A constant expression (section 1.3) |\n")
    text = replace(text, "After three checks without an answer the connection counts as lost.",
                   "After three checks without an answer the connection counts as lost.\n\n" + SESSION_SYSTEM)
    text = replace(text, "| `identity` | `secret[ssh.identity]` | None |", "| `identity` | `string` | None |")
    text = replace(text, "| `passphrase` | `secret[string]` | None |", "| `passphrase` | `string` | None |")
    text = replace(text, "| `password` | `secret[string]` | None | The password of the user |",
                   "| `password` | `string` | None | The password of the user |")
    text = replace(text, "| `connectTimeout` | `duration` | `30s` | Above `0s`. The limit for reaching the machine "
                   "and logging in |",
                   "| `connectTimeout` | `duration` | `30s` | Above `0s`. The limit of each try to reach the "
                   "machine, log in and read its system (section 6.3) |\n"
                   "| `reconnectTimeout` | `duration` | `5m` | Not negative. How long the session waits for its "
                   "machine after its connection was lost (section 6.3) |")
    text = replace(text, "| `reconnect` | A record | One try | How often and how patiently a connection is opened: "
                   "see section 6.3 |\n", "")
    text = replace(text, "**Logging in.** At least one of",
                   "`identity`, `passphrase` and `password` accept a sensitive value and keep it protected "
                   "([secrets.md](secrets.md)).\n\n**Logging in.** At least one of")
    text = replace(text, "With `via`, the connection starts from the machine of that session instead of the "
                   "machine of the engine. Everything else is the same.",
                   "With `via`, the connection starts from the machine of that session instead of the "
                   "machine of the engine. Everything else is the same. Without `via`, it starts from the "
                   "machine of the engine, also when the target is another machine.")

    # 4.3. sudo works through the target by default, and its test has a limit.
    text = replace(text, "| `via` | `session[host]` | Required | The session to work through |",
                   "| `via` | `session[host]` | The target | The session to work through |")
    text = replace(text, "| `password` | `secret[string]` | None | The password that `sudo` asks for |",
                   "| `password` | `string` | None | The password that `sudo` asks for. It accepts a sensitive "
                   "value |\n"
                   "| `connectTimeout` | `duration` | `30s` | Above `0s`. The limit of the test of `sudo` when "
                   "the session opens (section 6.3) |")
    text = replace(text, "- If `sudo` refuses, the operation fails with `GDX5305`.",
                   "- When the session opens, the engine tests `sudo` once (section 6.3).\n"
                   "- If `sudo` refuses, the operation fails with `GDX5305`.\n"
                   "- The session has the profile of the session of `via` (section 1.3). `sudo` reads no "
                   "system: its machine is that of `via`.\n"
                   "- The events name its machine by its `user`, `@` and the name of the machine of the session "
                   "that it works through: "
                   "`root@web01` through an `ssh` session with the `host` `web01`, and `root@local` on the "
                   "machine of the engine. So two sessions with different rights have different names.")

    # 5. The end of a process, the files of Runcil and the tools of a machine.
    text = replace(text, between(text, "When the run is canceled or a deadline passes, the engine asks",
                                 "\n\n> One way to meet these rules"),
                   SESSION_END)
    text = replace(text, "`readfile`, `writefile`, `fs.stat` and `fs.list` follow operations.md, section 4, "
                   "with these additions:",
                   "The operations on files follow operations.md, section 4, with these additions:")
    text = replace(text, between(text, "| Session type | The machine has |\n|---|---|\n| `ssh` |",
                                 "\n\nThe operation `sh` needs the shell"),
                   SESSION_TOOLS)
    text = replace(text, "\n" + between(text, "`facts` is a composed operation.", "\n---\n\n# 6. Failures"),
                   "\n" + SESSION_MODULES)
    text = replace(text, "with `GDX5103` for a missing program and `GDX5204` for a file operation that cannot be "
                   "done.",
                   "with `GDX5103` for a missing program and `GDX5204` for a file operation that cannot be "
                   "done. A machine without `uname` does not name its system, and the session does not open "
                   "(section 4.2).")

    # 6. Failures without categories and without recovery.
    text = replace(text, "| Code | Name | When | `outcome` | Category |\n|---|---|---|---|---|",
                   "| Code | Name | When | `outcome` |\n|---|---|---|---|")
    text = replace(text, "within `connectTimeout` | `notStarted` | `connection` |", "within `connectTimeout` | `notStarted` |")
    text = replace(text, "or the machine is not known | `notStarted` | None |", "or the machine is not known | `notStarted` |")
    text = replace(text, "or the key cannot be used | `notStarted` | None |", "or the key cannot be used | `notStarted` |")
    # A loss while a session opens (rnclang/rnclang#339).
    text = replace(text, "while the operation ran | `unknown` | `connection` |",
                   "while the operation ran | `unknown` |\n"
                   "| `GDX5304` | ConnectionLost | The connection below was lost while the session opened "
                   "(section 6.3) | `notStarted` |")
    text = replace(text, "as the other user | `notStarted` | None |",
                   "as the other user | `notStarted` |\n"
                   "| `RCL5307` | SystemMismatch | The system of the machine is not that of the profile of the "
                   "session, or the machine does not name its system (section 4.2) | `notStarted` |")
    text = replace(text, "A failure without a category is never tried again. A wrong key or a wrong password does not "
                   "get better by repeating.",
                   "Whether the operation is tried again follows [execution.md](execution.md), section 3.2. "
                   "`GDX5301` has the outcome `notStarted`, so the operation is tried again if tries are left. "
                   "So has `GDX5304` while a session opens. "
                   "`GDX5302`, `GDX5303` and `GDX5305` are never tried again: a wrong key or a wrong password "
                   "does not get better by repeating. Neither is `RCL5307`: the machine keeps its system.")
    text = replace(text, between(text, "The engine cannot say whether an operation with the outcome `unknown` did "
                                 "its work.", "---\n\n# 7. Many machines"),
                   SESSION_LOST + "\n")

    # 7. The module works on its target.
    text = replace(text, "                admin: sudo\n                    via: remote\n\n"
                   "            steps:\n                deploy as done:\n                    using:\n"
                   "                        target: admin\n\n                    policy:\n"
                   "                        allowFail: true\n",
                   "                admin: sudo:\n                    via: remote\n\n"
                   "            on: admin\n\n"
                   "            steps:\n                deploy as done:\n                    policy:\n"
                   "                        allowFail: true\n")
    text = replace(text, "- The module declares `session target: host`. It runs unchanged with `local`, `ssh` or "
                   "`sudo`.",
                   "- The module declares no session. It works on its target, so it runs unchanged on `local`, "
                   "through `sudo` and over `ssh`.")

    # 8. Diagnostics of the target, of the names of the prelude and of the
    # profile of a session.
    text = replace(text, "| The type of a session is not in the profile | `GDX2104` | The type |\n",
                   "| The type of a session is not in the profile of the program; for a type that works "
                   "through another session, such as `sudo`, in the profile of that session "
                   "(profiles/README.md) | `GDX2104` | The type. Without a declaration, the name of the type "
                   "where it stands for the session |\n"
                   "| The setting `os` is not a constant expression | `GDX2208` | The first name or call "
                   "that is not constant |\n"
                   "| The setting `os` names no profile | `GDX4005` | The value |\n")
    text = replace(text, "| An operation that the type of the session does not have | `GDX2004` | The first part "
                   "of the head after the session |\n",
                   "| An operation that the type of the session does not have | `GDX2004` | The first part "
                   "of the head after the session |\n"
                   "| An operation that the profile of its target lacks (section 1.3) | `GDX2104` | The first "
                   "part of the head after the session and after the alias of the prelude; without them, "
                   "the first word of the head |\n")
    text = replace(text, "| A session used outside the scope that declares it | `GDX2009` | The name |\n",
                   "| A session used outside the scope that declares it | `GDX2009` | The name |\n"
                   "| A value, a session or an alias with the name `local` or `target` | "
                   "`GDX2006`; `GDX2007` in an inner scope | The name |\n"
                   "| A name before the head that the file declares as something that is neither a session "
                   "nor an alias, such as `sudo` after `values: sudo: 1` | `GDX2004` | The name |\n"
                   "| `ssh`, or another session type with a setting without a default, used as a session | "
                   "`GDX2203` | The name |\n"
                   "| `on` with a value that is no session, or a session whose type does not implement `host` | "
                   "`GDX2301` | The value |\n")

    # 9. The keys of a run case, without the binding of required sessions of
    # the entry scenario, and with reboot.
    text = replace(text, between(text, "A run case scripts machines by name.", "The script stands for the session type."),
                   SESSION_CASES + "\n")
    # What exec can rely on behind a shell (rnclang/rnclang#362).
    text = replace(text, "No shell on the way changes a character of them.",
                   "No shell on the way changes a character of them. The table below has an exception for "
                   "the first one.")
    text = replace(text, "The shell of `sh` is a program of the machine of the session.\n",
                   EXEC_BEHIND_A_SHELL + "The shell of `sh` is a program of the machine of the session.\n")
    return text


def edit_ssh_contract(text, read):
    """The session type ssh of the prelude, in the format of contract 1. A
    secret is a string or bytes (secrets.md, section 1), and reconnect is
    gone (design/spec-review.md, section 5.7)."""
    text = replace(text, between(text, "# Contract of the extension godexer/ssh", "name: ssh\nlanguage: 2\n"),
                   "# Contract of the session type ssh of the prelude.\n"
                   "#\n"
                   "# README.md in this directory defines the keys, and schema.json their form.\n"
                   "# sessions.md defines what the session type does.\n"
                   "#\n"
                   "# The session type implements the interface \"host\" of core.yaml. It declares\n"
                   "# no operations of its own.\n\n")
    text = replace(text, "name: ssh\nlanguage: 2\n", "contract: 1\nname: ssh\n")
    text = replace(text, "\n" + between(text, "types:\n", "sessions:\n"), "\n")
    for name in ("identity", "passphrase", "password"):
        text = replace(text, f"      {name}:\n        type: secret[{'ssh.identity' if name == 'identity' else 'string'}]\n",
                       f"      {name}:\n        type: string\n        sensitive: accept\n")
    text = replace(text, "\n      reconnect:\n        type: ssh.Reconnect\n        default: {}\n", "")
    # A session names the profile of its machine (sessions.md, section 1.3).
    text = replace(text, "sessions:\n  ssh:\n    implements: [host]\n",
                   "sessions:\n  ssh:\n    implements: [host]\n    profile: {argument: os}\n")
    text = replace(text, "      user:\n        type: string\n        required: true\n",
                   "      user:\n        type: string\n        required: true\n\n"
                   "      os:                     # the profile of the machine; a constant\n"
                   "        type: string\n        default: linux\n        enum: [linux, darwin]\n")
    # A session waits for a machine whose connection was lost (sessions.md,
    # section 6.3; rnclang/rnclang#442).
    text = replace(text, "      keepAlive:\n",
                   "      reconnectTimeout:\n        type: duration\n        default: {$duration: 5m}\n"
                   "        minimum: {$duration: 0s}\n\n      keepAlive:\n")
    return text


def edit_functions(text, read):
    """A contract file of format 1 (contracts/README.md), with the functions
    that Runcil adds (design/spec-review.md, section 5.4)."""
    text = replace(
        text,
        "# Contracts of the standard functions of GDX, Version 2, Draft 3.\n"
        "#\n"
        "# This file is normative. A checker loads it to resolve and to type-check\n"
        "# calls. gdx.md, section 30.6, defines the keys; section 8.6 says how a call\n"
        "# is bound. portability.md defines the results.\n",
        "# Contracts of the standard functions of Runcil.\n"
        "#\n"
        "# This file is normative. A checker loads it to resolve and to type-check\n"
        "# calls. README.md in this directory defines the keys, and schema.json their\n"
        "# form. gdx.md, section 8.6, says how a call is bound. portability.md defines\n"
        "# the results.\n",
    )
    # language.md writes the notation of types in chapter 4.
    text = replace(text, "# A type is written in the grammar of gdx.md, section 33.2. The name of a type\n",
                   "# A type is written in the notation of gdx.md, chapter 4. The name of a type\n")
    text = replace(text, "\nlanguage: 2\n", "\ncontract: 1\nname: functions\n")
    text = replace(
        text,
        "        type: list[list[T]]\n    returns: list[T]\n",
        "        type: list[list[T]]\n    returns: list[T]\n"
        "\n"
        "  concat:\n"
        "    typeParameters:\n"
        "      - name: T\n"
        "    arguments:\n"
        "      - name: first\n"
        "        type: list[T]\n"
        "      - name: second\n"
        "        type: list[T]\n"
        "      - name: others\n"
        "        type: list[T]\n"
        "        variadic: true\n"
        "    returns: list[T]\n",
    )
    # The empty map is written with braces: {} where a map is expected, and
    # map[T] {} (language.md, section 11.2; rnclang/rnclang#290).
    text = replace(
        text,
        "  emptyMap:\n"
        "    typeParameters:\n"
        "      - name: T\n"
        "    arguments: []\n"
        "    returns: map[T]\n"
        "\n",
        "",
    )
    secrets = ("  # -------------------------------------------------------------------------\n"
               "  # Secrets (gdx.md, section 24.4)\n")
    return replace(text, secrets, ENCODING_FUNCTIONS + secrets)


ENCODING_FUNCTIONS = """\
  # -------------------------------------------------------------------------
  # Encodings and digests (values.md, section 15.3)

  base64.encode:
    arguments:
      - name: data
        type: bytes
    returns: string

  base64.decode:
    arguments:
      - name: text
        type: string
    returns: bytes
    errors:
      - code: RCL4006
        when: the text is not the base64 form of bytes

  hex.encode:
    arguments:
      - name: data
        type: bytes
    returns: string

  hex.decode:
    arguments:
      - name: text
        type: string
    returns: bytes
    errors:
      - code: RCL4006
        when: the text has an odd length, or a character that is not a hexadecimal digit

  sha256:
    overloads:
      - arguments:
          - name: text
            type: string
        returns: string
      - arguments:
          - name: data
            type: bytes
        returns: string

"""


def edit_evaluate(outputs=0, note=None, edits=()):
    """The edit of a file of evaluate cases.

    outputs: the number of sources that declare "outputs:". Each becomes
    "output:" with the same block of fields. The block is an anonymous
    record whose possibly missing values make optional fields
    (language.md, section 11.2), which is what "outputs" means in GDX
    (gdx.md, section 16.6). So the case keeps its result and needs no
    later part.

    note: a comment for the end of the first comment of the file. It names
    the constructs of later parts that some cases need (language.md,
    "Scope of this part").

    edits: replacements (old, new, count) of the file, each of which must
    match count times.
    """

    def edit(text, read):
        text, count = re.subn(r"^      outputs:$", "      output:", text, flags=re.MULTILINE)
        if count != outputs:
            raise PortError(f"expected {outputs} sources with outputs, found {count}")
        for old, new, times in edits:
            text = replace(text, old, new, times)
        if note:
            first = text[:text.index("\n") + 1]
            text = replace(text, first, first + note)
        return text

    return edit


# A key of a map is a string in quotes; a name without quotes is a name of
# the program (design/spec-review.md, section 5.2, keys of a map). These are
# the blocks of the evaluate cases of GDX that build a map.
MAP_KEYS_COLLECTIONS = [
    ("          a: map[int]\n"
     "              x: 1\n"
     "              y: 2\n"
     "          b: map[int]\n"
     "              y: 3\n",
     "          a: map[int]\n"
     "              \"x\": 1\n"
     "              \"y\": 2\n"
     "          b: map[int]\n"
     "              \"y\": 3\n", 1),
    ("          values: map[string]\n"
     "              other: \"y\"\n",
     "          values: map[string]\n"
     "              \"other\": \"y\"\n", 1),
]
# The empty map is written with braces: {} where its place gives a type, and
# map[T] {} (language.md, section 11.2; rnclang/rnclang#290).
EMPTY_MAP_COLLECTIONS = [
    ('          merge: merge(m, pick(m, ["a", "x"]), emptyMap())\n',
     '          merge: merge(m, pick(m, ["a", "x"]), {})\n', 1),
    ("          maps: [emptyMap(), merge(emptyMap[int](), emptyMap())]\n",
     "          maps: [{}, merge(map[int] {}, {})]\n", 1),
]
EMPTY_MAP_OPERATORS = [
    ("      param b: map[int] = emptyMap()\n"
     "\n"
     "      output: [a == [], [] == a, a != [], b == emptyMap()]\n",
     "      param b: map[int] = {}\n"
     "\n"
     "      output: [a == [], [] == a, a != [], b == {}]\n", 1),
]
EMPTY_MAP_TEXT = [
    ("          map: convert[map[string]](merge(emptyMap[int](), emptyMap()))\n",
     "          map: convert[map[string]](merge(map[int] {}, {}))\n", 1),
]
EMPTY_MAP_DOCUMENTS = [
    ("json(emptyMap[int](), indent: 1)", "json(map[int] {}, indent: 1)", 1),
]
MAP_KEYS_DOCUMENTS = [
    ("              labels:\n"
     "                  b: \"2\"\n"
     "                  a: \"1\"\n",
     "              labels:\n"
     "                  \"b\": \"2\"\n"
     "                  \"a\": \"1\"\n", 4),
]

# The run and check cases of execution, processes, handlers, recovery, skip
# and modules. The cases that are left out, by file, with the reason. The
# pull requests that port them list the same.
NO_INCLUDE = "include starts no invocation (language.md, section 3.3)"
LEFT_OUT_CASES = {
    "run/http.yaml": {
        "download over sftp with a login that is refused":
            "net.download speaks http and https only (network.md, section 4.1), and RCL5504 is not part of Runcil",
        "upload to ftp has no status":
            "net.upload speaks http and https only (network.md, section 4.1); \"upload to https judges the "
            "status\" covers the status",
        "an upload with an unknown outcome is sent again only with retry":
            "recovery is not part of Runcil, and net.upload is not safe to repeat (network.md, section 9.2); "
            "run/network-tries.yaml has the case",
    },
    "run/streams.yaml": {
        "resumed run makes the stream again": "resumed runs are not part of Runcil",
        "read of a file into bytes":
            "read is not part of Runcil; run/files.yaml has the same case for fs.bytes as \"fs.bytes returns the "
            "bytes of a file below the default limit\"",
        "read of a value": "read is not part of Runcil, and fs.bytes reads a file, not a value",
        "read of a file that does not exist":
            "read is not part of Runcil; run/files.yaml has the same case for fs.bytes as \"fs.bytes of a path "
            "that nothing has\"",
    },
    "check/streams.yaml": {
        "output of read from a secret is sensitive":
            "read is not part of Runcil, and fs.bytes takes a path, not a secret; \"sensitive output of "
            "fs.bytes\" covers a sensitive output",
    },
    "run/execution.yaml": {
        "tries with growing waits":
            "backoff and maxDelay are not part of Runcil; the wait is always delay "
            "(execution.md, section 3.2), and \"constant wait\" covers it",
        "category that is not retried":
            "retryOn is not part of Runcil; the outcome of a try decides (execution.md, "
            "section 3.2), and run/policies.yaml covers a try that is not made again",
        "output that cannot be evaluated with recovery":
            "an output that cannot be evaluated is never tried again (execution.md, section 3.2); "
            "the case before it covers that",
    },
    "run/processes.yaml": {
        "words of a command line": "run/slice1.yaml has the same case",
        "quotes and empty words": "run/slice1.yaml has the same case",
        "value with characters of a shell is one word": "run/slice1.yaml has the same case",
        "list in a command line": "run/slice1.yaml has the same case with the list in values",
        "number in a command line": "run/slice1.yaml covers it in \"number and expression in a command line\"",
        "characters between quotes reach the program": "run/slice1.yaml has the same case",
        "first word that is empty when the operation starts": "run/slice1.yaml has the same case",
    },
    "check/sessions.yaml": {
        "result of an operation is public":
            "the output of a process that got a secret in stdin is not public (secrets.md, section 3); "
            "check/secrets.yaml has \"output of a process with a secret in stdin\"",
        "secret of a module that is not bound":
            "check/secrets.yaml has the same case as \"a secret of a module that is not bound\"",
        "unknown field of the result in sensitive":
            "check/secrets.yaml has the same case as \"sensitive names a field that the result does not have\"",
        "sensitive that is not constant":
            "check/secrets.yaml has the same case as \"sensitive that is not a constant\"",
    },
    "run/sessions.yaml": {
        "sensitive output":
            "the output of the entry scenario is a public sink (secrets.md, section 4); check/secrets.yaml "
            "has \"a sensitive output of the entry scenario\"",
    },
    "check/execution.yaml": {
        "policy that a module invocation cannot have":
            "check/module-invocations.yaml has the same case as \"a policy that a module invocation cannot have\"",
        "reconcile with the capability": "recovery is not part of Runcil; check/policies.yaml has \"recovery is no policy\"",
        "reconcile without the capability": "recovery is not part of Runcil; check/policies.yaml has \"recovery is no policy\"",
        "unknown backoff": "backoff is not part of Runcil; check/policies.yaml has \"backoff is no policy\"",
        "timeout of zero": "check/policies.yaml has the same case with a dotted policy",
    },
    "check/processes.yaml": {
        "command line": "check/slice1.yaml has the same case as \"command line with an insertion\"",
        "quotes in a command line": SAME_IN_SLICE1,
        "command line in a literal string": "check/slice1.yaml has the same case as \"command line in single quotes\"",
        "list in a command line": "check/slice1.yaml has the same case with the list in values",
        "number in a command line": SAME_IN_SLICE1,
        "characters of a shell between single quotes": SAME_IN_SLICE1,
        "characters of a shell between double quotes": SAME_IN_SLICE1,
        "quote that is not closed": SAME_IN_SLICE1,
        "quote from an escape that is not closed": SAME_IN_SLICE1,
        "pipeline in a command line": SAME_IN_SLICE1,
        "redirection inside a word": SAME_IN_SLICE1,
        "dollar sign outside quotes": SAME_IN_SLICE1,
        "dollar sign between double quotes": SAME_IN_SLICE1,
        "backslash in a command line": SAME_IN_SLICE1,
        "backslash from an escape between double quotes": SAME_IN_SLICE1,
        "list next to other text": "check/slice1.yaml has the same case with the list in values",
        "list between quotes": "check/slice1.yaml has the same case with the list in values",
        "list of numbers in a command line": "check/slice1.yaml has the same case with the list in values",
        "command line without a word": SAME_IN_SLICE1,
        "empty first word": SAME_IN_SLICE1,
        "computed string is no command line": SAME_IN_SLICE1,
        "string in parentheses is no command line": SAME_IN_SLICE1,
    },
    "check/modules.yaml": {
        "module that does not exist": "check/imports.yaml has the same case as \"a missing local module\"",
        "path that is not relative":
            "a path without ./ or ../ names a package (language.md, section 13.2), which a later part defines",
        "path that leaves the root": "check/imports.yaml has the same case as \"an import above the root\"",
        "cycle of imports": "check/imports.yaml has the same case as \"a cycle through another module\"",
        "module that includes itself":
            NO_INCLUDE + "; in the direct form it is the case \"normalized module imports itself\" of check/imports.yaml",
        "module without a scenario":
            "check/module-invocations.yaml has the same case as \"an invocation of a module without a scenario\"",
        "forwarded field that can be missing":
            "check/module-invocations.yaml has the same case as "
            "\"a forwarded argument that can be missing for a required parameter\"",
        "name in only that the module does not declare":
            "check/module-invocations.yaml has the same case as \"a name in only that the module does not declare\"",
        "parameter with the name of a structural property":
            "description is no structural property (language.md, section 12.8); check/titles.yaml has the "
            "same case with title as \"a title given to an argument of the module only through args\"",
        "parameter with the name of a structural property through args":
            "description is no structural property (language.md, section 12.8); check/titles.yaml has the "
            "same case with title as \"a title and an argument named title\"",
        "alias of a module as a value":
            "check/module-invocations.yaml has the same case as \"the alias of a module as a value\"",
        "empty part in a path": "check/imports.yaml has the same case as \"an empty path component\"",
        "one file under two names of its path": "check/imports.yaml has the same case as \"two aliases of one module\"",
        "alias with the name of an operation":
            "check/module-invocations.yaml has the same case as \"an alias with the name of an operation\"",
        "alias and parameter with one name":
            "check/module-invocations.yaml has the same case as \"an alias and a parameter with one name\"",
        "include of a name that is no module":
            NO_INCLUDE + "; without include the step is a valid message, and syntax/modules.yaml has "
            "include as RCL1205",
        "include of a path that does not exist":
            NO_INCLUDE + "; in the direct form it is the case \"a missing local module\" of check/imports.yaml",
        "include of a module without a scenario":
            NO_INCLUDE + "; in the direct form it is the case \"an invocation of a module without a scenario\" "
            "of check/module-invocations.yaml",
    },
}

LATER_CASES = {}

LATER_HEADER = (
    "# A comment before a case names the construct of a later part that the\n"
    "# case needs.\n"
)

# The cases that change by hand, by file: (old, new, count). Each needs a
# reason, which the comment before it gives.
CASE_EDITS = {
    # A handler notifies only later ones (rnclang/rnclang#525).
    "check/handlers.yaml": [
        ("              notify: a\n    error: {code: GDX2008, at: \"1:9\"}\n"
         "  - name: handler that notifies itself\n",
         "              notify: a\n    error: {code: GDX2013, at: \"7:17\"}\n"
         "  - name: handler that notifies itself\n", 1),
        ("error: {code: GDX2008, at: \"1:9\"}", "error: {code: GDX2013, at: \"3:17\"}", 1),
    ],
    "run/handlers.yaml": [
        ("handlers in the order of their first notification", "handlers in the order of their declarations", 1),
        ("      - operation: message\n        args: {text: \"second\"}\n"
         "      - operation: message\n        args: {text: \"first\"}\n",
         "      - operation: message\n        args: {text: \"first\"}\n"
         "      - operation: message\n        args: {text: \"second\"}\n", 1),
        ("      handler restart:\n          message \"restart\"\n\n"
         "      handler reload:\n          exec [\"reload\"]:\n              notify: restart\n\n"
         "              policy:\n                  changedWhen: true\n",
         "      handler reload:\n          exec [\"reload\"]:\n              notify: restart\n\n"
         "              policy:\n                  changedWhen: true\n\n"
         "      handler restart:\n          message \"restart\"\n", 1),
    ],
    "run/http.yaml": [
        # --version is an option of a program (tool.md, section "Options of a
        # program"), so no parameter of the entry scenario has its name.
        ("      param version: string\n", "      param release: string\n", 1),
        ("app-$version.tar.gz\" as artifact:", "app-$release.tar.gz\" as artifact:", 1),
        ("to: \"/opt/app/app-$version.tar.gz\"", "to: \"/opt/app/app-$release.tar.gz\"", 1),
        ("args: {version: \"1.2.0\", ", "args: {release: \"1.2.0\", ", 1),
        # RCL5008 has the outcome completed, so it is tried again while tries
        # are left (execution.md, section 3.2).
        ("    world:\n      - machine: local\n        operation: http.get\n"
         "        args: {url: \"https://api.example.com/v1/dump\", maxBody: 4}\n"
         "        result: {statusCode: 200, headers: {\"$map\": {\"content-type\": \"text/plain\"}}, body: \"12345\"}\n"
         "    status: success\n"
         "    output: {code: \"GDX5008\", statusCode: 200, type: \"text/plain\", body: false, attempts: 1}\n"
         "    calls:\n      - machine: local\n        operation: http.get\n"
         "        args: {url: \"https://api.example.com/v1/dump\"}\n",
         "    world:\n" + 3 * ("      - machine: local\n        operation: http.get\n"
         "        args: {url: \"https://api.example.com/v1/dump\", maxBody: 4}\n"
         "        result: {statusCode: 200, headers: {\"$map\": {\"content-type\": \"text/plain\"}}, body: \"12345\"}\n")
         + "    status: success\n"
         "    output: {code: \"GDX5008\", statusCode: 200, type: \"text/plain\", body: false, attempts: 3}\n"
         "    calls:\n" + 3 * ("      - machine: local\n        operation: http.get\n"
         "        args: {url: \"https://api.example.com/v1/dump\"}\n"), 1),
        ("# The operations of the extension godexer/http (network.md). The script\n"
         "# answers a network operation by its name, as it answers an operation of\n"
         "# host (README.md of the specification, \"Conformance\").\n",
         "# The network operations (network.md). The script answers a network\n"
         "# operation by its name, as it answers an operation of host\n"
         "# (conformance/README.md).\n", 1),
        # recovery is not part of Runcil: http.put has the capability
        # reconciliation (network.md, section 9.2).
        ("  - name: recovery reconcile sends an interrupted put again\n",
         "  - name: an interrupted put is sent again\n", 1),
        ("              attempts: 2\n              recovery: \"reconcile\"\n", "              attempts: 2\n", 1),
        # A required session of the entry scenario is refused (sessions.md,
        # section 3), so the case declares the session.
        ("      session target: host\n\n      target.http.check \"http://localhost:8080/health\"\n"
         "    sessions: {target: web01}\n",
         "      secret key: ssh.identity\n\n      sessions:\n          web: ssh:\n              host: \"web01\"\n"
         "              user: \"deploy\"\n              identity: key\n\n"
         "      web.http.check \"http://localhost:8080/health\"\n"
         "    secrets: {key: \"PRIVATE KEY\"}\n"
         "    machines: {web01: {type: \"ssh\", settings: {host: \"web01\", user: \"deploy\"}}}\n", 1),
        ("        result: {statusCode: 204}\n    status: success\n    calls:\n      - machine: web01\n"
         "        operation: http.check\n        args: {url: \"http://localhost:8080/health\"}\n",
         "        result: {statusCode: 204}\n    status: success\n    calls:\n      - open: web01\n"
         "      - machine: web01\n        operation: http.check\n        args: {url: \"http://localhost:8080/health\"}\n"
         "      - close: web01\n", 1),
        # The argument permissions is mode, as for file (design/spec-review.md,
        # section 5.2).
        ("          permissions: 0o640\n", "          mode: 0o640\n", 1),
        ("          permissions: 416\n", "          mode: 416\n", 1),
        ("permissions: null, sha256: \"\"}", "mode: null, sha256: \"\"}", 1),
        ("          permissions: 0o600\n", "          mode: 0o600\n", 1),
        ("          permissions: 384\n", "          mode: 384\n", 1),
    ],
    "run/streams.yaml": [
        # The argument permissions of file is mode (design/spec-review.md,
        # section 5.2).
        ("            permissions: 0o755\n", "            mode: 0o755\n", 1),
        ("content: {\"$bytes\": \"f0VMRgAB\"}, permissions: 493}", "content: {\"$bytes\": \"f0VMRgAB\"}, mode: 493}", 1),
    ],
    "check/streams.yaml": [
        ("            permissions: 0o755\n", "            mode: 0o755\n", 1),
        # read is not part of Runcil: fs.bytes reads a file of a machine
        # (design/spec-review.md, section 5.2).
        ("  - name: read of a stream and of a value\n    source: |\n      fs.stream \"/etc/app/version\" as file\n\n"
         "      read file.output as version:\n          limit: 64\n\n      read \"text\" as text\n\n"
         "      message \"$(len(version.output))\"\n\n      outputs:\n          version: version.output\n"
         "          text: text.output\n",
         "  - name: fs.bytes in the place of read\n    source: |\n      fs.bytes \"/etc/app/version\" as version:\n"
         "          limit: 64\n\n      message \"$(len(version.output))\"\n\n      outputs:\n"
         "          version: version.output\n", 1),
        ("  - name: read of a number\n    source: |\n      read 42\n    error: {code: GDX2301, at: \"1:6\"}\n",
         "  - name: fs.bytes of a number\n    source: |\n      fs.bytes 42\n    error: {code: GDX2301, at: \"1:10\"}\n", 1),
        ("  - name: output of read from a sensitive stream is sensitive\n    source: |\n"
         "      fs.stream \"/etc/app/key\" as key:\n          sensitive: true\n\n      read key.output as copy\n\n"
         "      message \"$(len(copy.output))\"\n    error: {code: GDX2401, at: \"6:9\"}\n",
         "  - name: sensitive output of fs.bytes\n    source: |\n      fs.bytes \"/etc/app/key\" as key:\n"
         "          sensitive: true\n\n      message \"$(len(key.output))\"\n    error: {code: GDX2401, at: \"4:9\"}\n", 1),
    ],
    "check/sessions.yaml": [
        # A step has a title, not a description (language.md, section 12.8).
        ("  - name: secret in a description\n", "  - name: secret in a title\n", 1),
        ("          description: \"Using $token\"\n    error: {code: GDX2401, at: \"4:18\"}\n",
         "          title: \"Using $token\"\n    error: {code: GDX2401, at: \"4:12\"}\n", 1),
        # reboot is an operation of host (operations.md, section 5.3).
        ("      remote.reboot \"now\"\n", "      remote.shutdown \"now\"\n", 1),
        # target is a predeclared name (sessions.md, section 1.1), so a
        # required session has another name.
        ("                target: here\n      lib.gdx: |\n        session target: ssh\n\n"
         "        target.exec [\"deploy\"]\n    error: {code: GDX2301, at: \"8:17\"}\n",
         "                web: here\n      lib.gdx: |\n        session web: ssh\n\n"
         "        web.exec [\"deploy\"]\n    error: {code: GDX2301, at: \"8:14\"}\n", 1),
        ("                target: here\n\n        lib:\n            using:\n                target: admin\n"
         "      lib.gdx: |\n        session target: host\n\n        target.exec [\"deploy\"]\n",
         "                web: here\n\n        lib:\n            using:\n                web: admin\n"
         "      lib.gdx: |\n        session web: host\n\n        web.exec [\"deploy\"]\n", 1),
        ("        session target: host\n\n        target.exec [\"deploy\"]\n    error: {code: GDX2206",
         "        session web: host\n\n        web.exec [\"deploy\"]\n    error: {code: GDX2206", 1),
    ],
    "run/sessions.yaml": [
        # The machine does not keep a process with an input (sessions.md,
        # section 5.4).
        ("      remote.exec [\"migrate\"] as m:\n",
         "      remote.exec [\"migrate\"] as m:\n          stdin: \"x\"\n", 1),
        # ssh opens a connection with three tries, one and three seconds
        # apart, and has no setting reconnect (sessions.md, section 6.3).
        ("  - name: machine that answers at the second try\n",
         "  - name: machine that answers after the tries of the session\n", 1),
        ("open: [{failure: {code: \"GDX5301\"}}, {}]}}\n",
         "open: [{failure: {code: \"GDX5301\"}}, {failure: {code: \"GDX5301\"}}, {failure: {code: \"GDX5301\"}}, {}]}}\n", 1),
        ("      - open: web01\n      - wait: {\"$duration\": \"5s\"}\n      - open: web01\n",
         "      - open: web01\n      - wait: {\"$duration\": \"1s\"}\n      - open: web01\n"
         "      - wait: {\"$duration\": \"3s\"}\n      - open: web01\n"
         "      - wait: {\"$duration\": \"5s\"}\n      - open: web01\n", 1),
        ("  - name: tries of the session to open a connection\n",
         "  - name: three tries of the session to open a connection\n", 1),
        ("              identity: key\n\n              reconnect:\n                  attempts: 3\n"
         "                  delay: 2s\n", "              identity: key\n", 1),
        ("      - open: web01\n      - wait: {\"$duration\": \"2s\"}\n      - open: web01\n"
         "      - wait: {\"$duration\": \"2s\"}\n      - open: web01\n",
         "      - open: web01\n      - wait: {\"$duration\": \"1s\"}\n      - open: web01\n"
         "      - wait: {\"$duration\": \"3s\"}\n      - open: web01\n", 1),
        # recovery is not part of Runcil: readOnly and the capability
        # reconciliation make an operation safe to repeat (execution.md,
        # section 3.2).
        ("  - name: lost connection and recovery by retry\n",
         "  - name: lost connection and a process with readOnly\n", 1),
        ("              attempts: 2\n              recovery: \"retry\"\n", "              attempts: 2\n", 1),
        ("  - name: lost connection and reconcile\n",
         "  - name: lost connection and an operation with reconciliation\n", 1),
        ("              attempts: 2\n              recovery: \"reconcile\"\n", "              attempts: 2\n", 1),
        # A module works on its target, which a session before its head sets
        # (sessions.md, section 1.1).
        ("                deploy as done:\n                    using:\n                        target: remote\n\n"
         "                    policy:\n",
         "                remote.deploy as done:\n                    policy:\n", 1),
        ("        session target: host\n\n        target.exec [\"deploy\"]\n", "        exec [\"deploy\"]\n", 1),
        ("b: {type: \"ssh\", settings: {host: \"b\"}, open: [{failure: {code: \"GDX5301\"}}]}}\n",
         "b: {type: \"ssh\", settings: {host: \"b\"}, open: [{failure: {code: \"GDX5301\"}}, "
         "{failure: {code: \"GDX5301\"}}, {failure: {code: \"GDX5301\"}}]}}\n", 1),
        ("      - module: deploy.gdx\n        args: {}\n      - open: b\n",
         "      - module: deploy.gdx\n        args: {}\n      - open: b\n      - wait: {\"$duration\": \"1s\"}\n"
         "      - open: b\n      - wait: {\"$duration\": \"3s\"}\n      - open: b\n", 1),
    ],
    "run/dry-run.yaml": [
        # The argument permissions of file is mode (design/spec-review.md,
        # section 5.2). The field of FileInfo keeps its name.
        ("          permissions: 0o644\n", "          mode: 0o644\n", 1),
        ("  - name: change of the permissions alone has no diff\n",
         "  - name: change of the mode alone has no diff\n", 1),
        ("          permissions: 0o600\n", "          mode: 0o600\n", 1),
        # package and service are modules of std/prelude (operations.md,
        # section 9): their entries in calls have no machine, and the probe
        # of apt reads the version too (section 9.3).
        ('"--showformat=${db:Status-Status}\\\\n", "nginx"]',
         '"--showformat=${db:Status-Status} ${Version}\\\\n", "nginx"]', 1),
        ("      - machine: local\n        operation: package\n", "      - operation: package\n", 1),
        ("      - machine: local\n        operation: service\n", "      - operation: service\n", 1),
    ],
    "run/execution.yaml": [
        # run is a predeclared record (language.md, section 6.4).
        ("              exec [\"install\"] as run\n", "              exec [\"install\"] as done\n", 1),
        ("                  version: trim(run.stdout)\n", "                  version: trim(done.stdout)\n", 1),
        # The policies backoff, maxDelay, retryOn and recovery are gone
        # (execution.md, section 3.1). The first case keeps its point
        # without retryOn: an output that cannot be evaluated is never tried
        # again. The second is tried again because file has the capability
        # reconciliation, so it needs no recovery.
        ("              attempts: 3\n              retryOn: [\"execution\", \"decode\"]\n",
         "              attempts: 3\n", 1),
        ("              attempts: 2\n              recovery: \"reconcile\"\n",
         "              attempts: 2\n", 1),
        # A map is {$map: ...} (values.md, section 16; rnclang/rnclang#288).
        ("    args: {ports: {web: 80, api: 81}}\n", "    args: {ports: {$map: {web: 80, api: 81}}}\n", 1),
    ],
    "run/recovery.yaml": [
        # A lost connection needs a session other than local.
        ("  - name: lost connection before the backup leaves the file unchanged\n"
         "    source: |\n"
         "      writefile \"/etc/app.conf\" as conf:\n",
         "  - name: lost connection before the backup leaves the file unchanged\n"
         "    source: |\n"
         "      secret key: ssh.identity\n\n"
         "      sessions:\n"
         "          remote: ssh:\n"
         "              host: \"web01\"\n"
         "              user: \"deploy\"\n"
         "              identity: key\n\n"
         "      remote.writefile \"/etc/app.conf\" as conf:\n", 1),
        ("      output: conf.changed\n"
         "    world:\n"
         "      - machine: local\n"
         "        operation: fs.stat\n"
         "        args: {path: \"/etc/app.conf\"}\n"
         "        failure: {code: GDX5304}\n"
         "    status: success\n"
         "    output: false\n"
         "    calls:\n"
         "      - machine: local\n",
         "      output: conf.changed\n"
         "    secrets: {key: \"PRIVATE KEY\"}\n"
         "    machines: {web01: {type: \"ssh\", settings: {host: \"web01\", user: \"deploy\"}}}\n"
         "    world:\n"
         "      - machine: web01\n"
         "        operation: fs.stat\n"
         "        args: {path: \"/etc/app.conf\"}\n"
         "        failure: {code: GDX5304}\n"
         "    status: success\n"
         "    output: false\n"
         "    calls:\n"
         "      - open: web01\n"
         "      - machine: web01\n", 1),
    ],
    "check/execution.yaml": [
        # retryOn is no policy (execution.md, section 3.1), so it is RCL2202
        # at its name.
        ("  - name: unknown category\n", "  - name: retryOn is no policy\n", 1),
        ("              retryOn: [\"execution\", \"network\"]\n    error: {code: GDX4005, at: \"3:18\"}\n",
         "              retryOn: [\"execution\", \"network\"]\n    error: {code: GDX2202, at: \"3:9\"}\n", 1),
        # timeout is a duration, not a duration? (language.md, section
        # 21.2: a scenario cannot write "no deadline"), and maxDelay is gone.
        # The literal null where no null is allowed is RCL2304 at the literal
        # (language.md, section 4.10).
        ("  - name: policies that are null\n", "  - name: timeout that is null\n", 1),
        ("              timeout: null\n              maxDelay: null\n    ok: true\n",
         "              timeout: null\n    error: {code: GDX2304, at: \"3:18\"}\n", 1),
        # --limit is an option of a program (tool.md, section "Options of a
        # program"), so no parameter of the entry scenario has its name.
        ("      param limit: duration\n", "      param wait: duration\n", 1),
        ("timeout: limit if patient", "timeout: wait if patient", 1),
    ],
    "run/modules.yaml": [
        # run is a predeclared record (language.md, section 6.4).
        ("        param run: bool\n", "        param enabled: bool\n", 1),
        ("            when: run\n", "            when: enabled\n", 1),
        ("    args: {run: false}\n", "    args: {enabled: false}\n", 1),
        # title replaced the structural property description (language.md,
        # section 12.8).
        ("            description: \"Cleaning\"\n", "            title: \"Cleaning\"\n", 1),
        ("        description: \"Cleaning\"\n", "        title: \"Cleaning\"\n", 1),
        # include starts no invocation (language.md, section 3.3). The direct
        # form keeps the point: a module in a directory, invoked through the
        # alias of a short import (section 39.7).
        ("  - name: include of a path\n", "  - name: invocation of a module through a short import\n", 1),
        ("        include \"./lib/x.gdx\" as x:\n            n: 2\n\n        output: x.output\n",
         "        import \"./lib/x.gdx\"\n\n        x as doubled:\n            n: 2\n\n        output: doubled.output\n", 1),
    ],
    "run/processes.yaml": [
        # --verbose is an option of a program (tool.md, section "Options of a
        # program"), so no parameter of the entry scenario has its name.
        ("      param verbose: bool\n", "      param loud: bool\n", 1),
        ("echo $verbose\"", "echo $loud\"", 1),
        ("\"1m30s\"}, verbose: true}", "\"1m30s\"}, loud: true}", 1),
    ],
    "check/processes.yaml": [
        # target is a predeclared name for the current target
        # (design/spec-review.md, section 5.2), so the session has another
        # name.
        ("      session target: host\n", "      session web: host\n", 1),
        ("      target.sh \"systemctl", "      web.sh \"systemctl", 1),
        # A name that a file declares comes before an operation of the
        # prelude (rnclang/rnclang#331): the alias sh is valid, and the
        # head invokes the module.
        ("        message name\n    error: {code: GDX2006, at: \"1:23\"}\n",
         "        message name\n    ok: true\n", 1),
    ],
}


# Network operations and streams (design/spec-review.md, section 5.2,
# "Network operations"; design/runtime.md, section 6): the client is part of
# the runtime, a connection starts on the machine of the session, the
# transfers are net.download and net.upload and speak http and https only,
# and the outcome of a try decides whether it is made again.
NETWORK_OVERVIEW = """\
# 1. Overview

This document defines two parts of the language.

| Part | What it adds | Sections |
|---|---|---|
| The network operations | Requests with a typed answer: `http.get`, `http.post`, `http.put`, `http.patch` and `http.delete`. A check of a service: `http.check`, or `net.check` for a port that speaks no HTTP. Transfers of a file: `net.download` and `net.upload` | 2 to 9 |
| The type `stream` | A reference to bytes that an operation passes on without holding them | 10 |

```gdx
param release: string
param digest: string

secret apiToken: string
secret backupPassword: string

net.download "https://releases.example.com/app-$release.tar.gz" as artifact:
    to: "/opt/app/releases/app-$release.tar.gz"
    sha256: digest

sh "tar -xzf /opt/app/releases/app-$release.tar.gz --directory /opt/app/current":
    when: artifact.changed ?? true

http.check "http://localhost:8080/health":
    title: "Waiting for the application"
    expect: 200

    policy:
        attempts: 30
        delay: 2s

values:
    deployment:
        version: release
        state: "running"

http.post "https://api.example.com/v1/deployments" as created:
    body: json(deployment)

    headers:
        Authorization: "Bearer $apiToken"
        "Content-Type": "application/json"

message "The API answered with the status $(created.statusCode)"

net.upload "/var/backups/db.sql.gz":
    to: "https://backup.example.com/incoming/"
    user: "backup"
    password: backupPassword
```

The design follows four rules.

- No protocol is written in GDX. The runtime of a program provides the operations (section 3).
- A network operation belongs to a machine, as a process does. It runs where its session is.
- A contract says what an operation does. It does not say which program or which library does it.
- A stream is a reference and not an open connection. Nothing stays open between two operations.

---

# 2. The operations

The network operations belong to the prelude: a scenario uses them without an import. [contracts/http.yaml](contracts/http.yaml) holds their contracts.

Each of them is an operation whose receiver is the interface `host` ([gdx.md](gdx.md), section 25.8). Written without a session, it works on the target ([sessions.md](sessions.md), section 1.1). Written after a session, it works on the machine of that session.

```gdx
http.check "https://example.com/health"

remote.http.check "http://localhost:8080/health"
```

A module uses them without a session. It runs unchanged on `local`, through `ssh` and through `sudo`, as its caller decides.

---

# 3. Where an operation runs

A network operation runs on the machine of its session.

- The connection starts from that machine. Names are resolved there, its routes and its firewall apply, and `localhost` is that machine.
- The settings of that machine apply: the certificates that it trusts (section 3.1), and the proxy that its environment names (section 3.2).
- Under `sudo` the operation works as the user that `sudo` changes to. That user owns a downloaded file and must be able to read an uploaded one.

A machine needs no program for a network operation. The runtime of the program has the client, and the session opens the connection for it:

| Session type | The connection starts | The certificate store and the proxy variables |
|---|---|---|
| `local` | On the machine that runs the program | Its files, and the environment of the engine |
| `ssh` | On the machine: the SSH server makes the connection and forwards it through the session | Read through the session, once for each session |
| `sudo` | As on the session that it works through. The network of a machine is the same for all its users | Read through `sudo`, once for each session |

- TLS ends in the program. The server sees a connection from the machine of the session.
- The URL, the headers, the body and the credentials go to the server and nowhere else. No process gets them, and nothing of them is written to a file of the machine.
- The data of a request, of a download and of an upload passes through the program. Through `ssh` it crosses the connection of the session: from the server to the program, and from the program to the file of `net.download`. A transfer of many gigabytes to a machine is better done by a program of that machine.
- Through `ssh`, the machine must allow forwarded connections ([sessions.md](sessions.md), section 5.3). If it does not, the operation fails with `RCL5306`, with the outcome `notStarted`, and it is not tried again ([execution.md](execution.md), section 3.2). A connection that the machine cannot make is `GDX5501`.
- `connectTimeout` is the time in which the connection for a request must be ready. It covers all of these together: finding the address of the name, the connection to the server or to the proxy, the tunnel of the proxy, and the TLS handshake. The wait for the answer is not part of it. Each request after a redirection has the whole time again.
- The deadline of the operation and a cancellation end the connection at any moment.

A runtime that provides the network operations has:

- A client for HTTP/1.1, with TLS 1.2 and 1.3 for `https`. It sends one request on each connection and asks for no compression.
- A set of root certificates of public authorities that it carries itself (section 3.1).
- For every session type that it provides, a way to open a TCP connection from the machine of the session to a host and a port, as the table above says.

## 3.1. Trust

- Without `ca`, a server is trusted if its certificate leads to a root that the runtime carries, or to a root of the certificate store of the machine. Both are used: a container can have no store, and a company puts its own authority into the store of its machines.
- The store of a machine is the first of these files that exists there: the file that the variable `SSL_CERT_FILE` of the machine names, `/etc/ssl/certs/ca-certificates.crt`, `/etc/pki/tls/certs/ca-bundle.crt`, `/etc/ssl/ca-bundle.pem`, `/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem` and `/etc/ssl/cert.pem`. It is read as PEM text, up to 4 MiB. A certificate that cannot be read is passed over.
- An authority that a machine keeps elsewhere, such as in the keychain of macOS, is given with `ca` or with `SSL_CERT_FILE`.
- With `ca`, a server is trusted only if its certificate leads to one of the certificates of `ca`.
- A certificate is always verified, and it must name the host of the URL. Nothing turns this off. A server that is not trusted fails the operation with `GDX5502`, and the operation is not tried again (section 9.2).
- The roots that a runtime carries belong to its version. A newer set of roots comes with a newer runtime.

## 3.2. Proxies

- For an `https` URL, the proxy is the first of the variables `https_proxy`, `HTTPS_PROXY`, `all_proxy` and `ALL_PROXY` that is set in the environment of the machine. For an `http` URL, it is `http_proxy`, then `all_proxy` and `ALL_PROXY`. `HTTP_PROXY` in capitals is not read: a program that serves CGI gets that variable from the header `Proxy` of a request.
- `no_proxy`, or `NO_PROXY`, lists the hosts that are reached without a proxy, separated by commas: `*` for every host, a name together with its subdomains, an address, or a block of addresses in CIDR notation, each with an optional port. A dot before a name changes nothing.
- A variable of this section whose value is empty counts as not set.
- `localhost` and the loopback addresses, `127.0.0.0/8` and `::1`, are always reached without a proxy. They are the machine of the session (section 3), and a proxy would reach its own machine.
- The URL of a proxy can leave out the scheme and the port: `proxy.example.com` means `http://proxy.example.com:80`.
- The proxy is reached through the session, so it is the proxy as the machine of the session sees it. For `https` the client asks the proxy for a tunnel with `CONNECT`. For `http` it sends the request to the proxy.
- A user name and a password in the URL of the proxy are sent to the proxy with Basic authentication. They are never shown.
- A proxy that the runtime cannot use, such as one whose URL has another scheme than `http`, fails the operation with `GDX5501`. It is not passed over in silence.

---

# 4. Common arguments

## 4.1. URLs

- A URL has the scheme `http` or `https`. Another scheme is the error `GDX4005`, at the URL.
- A URL is a protected sink (section 9.4). It often holds a token, and a URL that was signed is a secret as a whole.
- A URL can hold a user name and a password. The arguments `user` and `password` are the better place for them: an event shows a public URL as it is, with its login (section 9.4).

"""

# The last items of section 4.2, and section 4.3 (rnclang/rnclang#292).
NETWORK_REDIRECTIONS = """\
- A header `Authorization` of the author replaces every other login. Without it, `user` replaces both parts of a login in the URL, and `password` without `user` replaces the password alone: it is the password of the user that the URL names. A part that nothing gives is empty.

## 4.3. Redirections

`http.get` and `net.download` follow redirections. An answer with the status 301, 302, 303, 307 or 308 is a redirection, and the next request is a `GET` with the same headers to the URL that its header `Location` names. A relative `Location` is resolved against the URL of the request that it answers.

- A redirection is not followed if as many as `redirects` were followed before it, or if its `Location` is missing or cannot be used: it is not a URL of `http` or `https`, or it holds a user name or a password. A server must not send a login there, and a client treats one as an error (RFC 9110, section 4.2.4).
- A redirection from `https` to `http` is not followed. The certificate of an `https` server is always verified (section 3.1), and nobody verifies what comes over `http`. An author who wants the `http` address writes it. A redirection from `http` to `https` is followed.
- A redirection that is not followed is the answer. Its status is judged like every other: it is `GDX5503`, unless `expect` names it, and the message says why the redirection was not followed. `expect` does not stop a redirection. A scenario that wants the redirection itself writes `redirects: 0`.
- These parts of a request belong to the server of the first URL: the login, the headers `Authorization`, `Cookie` and `Host`, and every header whose value is not public (section 9.4). They are sent only to the scheme, host and port of the first URL. A request to another place goes without them.
"""

NET_CHECK = """\
## 6.2. net.check

`net.check` tests once whether something accepts a TCP connection at a port. It is for a service that speaks no HTTP, such as a database.

```gdx
net.check "db01":
    port: 5432

    policy:
        attempts: 30
        delay: 2s
```

| Argument | Type | Without it | Meaning |
|---|---|---|---|
| `host` | `string` | Required, primary | The name or the address, as the machine of the session sees it. It is not empty (`GDX4005`). An IPv6 address has no brackets |
| `port` | `int` | Required | From 1 to 65535 |
| `connectTimeout` | `duration` | `30s` | Above `0s`. The time in which the connection must be ready |

- The connection starts on the machine of the session (section 3). It never goes through a proxy.
- The check succeeds when the connection is open. Nothing is sent or read, and the connection is closed at once. So the check says that the port is open, and not that the service behind it works.
- A host that is not found, a connection that is refused and one that is not ready in time are `GDX5501`.
- The operation has no result field of its own. `changed` is `false`, and it has the capability `reconciliation`.
- A check is one try, as in section 6.1.
"""

NETWORK_FAILURES = """\
## 9.1. Failures

diagnostics.yaml lists these codes.

| Code | Name | When | `outcome` |
|---|---|---|---|
| `GDX5501` | ServerUnreachable | The name of the server cannot be resolved, the server refuses the connection, the connection is not ready within `connectTimeout`, or the proxy cannot be used (section 3.2) | `notStarted` |
| `GDX5502` | ServerNotTrusted | The certificate of the server is not trusted (section 3.1) | `notStarted` |
| `GDX5503` | UnacceptedStatus | The server answered with a status that is not accepted | `completed` |
| `GDX5505` | TransferInterrupted | The connection ended before the answer or the data was complete | `unknown`; `completed` for `net.download` |
| `GDX5506` | DigestMismatch | The fetched content does not have the digest of `sha256` | `completed` |
| `GDX5008` | DataTooLarge | The answer is larger than `maxBody` | `completed` |
| `RCL5306` | ForwardingRefused | The machine does not allow a connection through its session (section 3) | `notStarted` |

The position of each of them is the operation. A failure of the file on the machine has its code of operations.md, section 7. A failure of the session has its code of sessions.md, section 6.

## 9.2. Tries and deadlines

The policies of execution.md, section 3, work as for every operation. The outcome of a try decides whether it is made again ([execution.md](execution.md), section 3.2).

- A try that failed with the outcome `notStarted` or `completed` is made again while tries are left: a server that cannot be reached, or a status that is not accepted.
- A try with the outcome `unknown` is made again only if the operation is safe to repeat. `http.get`, `http.put`, `http.delete`, `http.check`, `net.check` and `net.download` have the capability `reconciliation`. `http.post`, `http.patch` and `net.upload` do not. A request with `readOnly: true` is safe to repeat as well.
- `RCL5306`, `GDX5502` and `GDX5506` are never tried again, whatever their outcome ([execution.md](execution.md), section 3.2). The machine will not allow the connection at the next try either, the certificate of the server stays the same, and the server gives the same content.
- The default deadline of a network operation is 10 minutes, and 30 minutes for `net.download` and `net.upload`: the key `timeout` of their contracts. The policy `timeout` replaces it. When the deadline passes, the operation is ended and fails with `GDX5003` (execution.md, section 3.5).
- `connectTimeout` limits the connection for each request, and not the wait for the answer (section 3).
- A cancellation ends the operation as it ends a process (operations.md, section 3.5).

"""

NETWORK_CONTRACTS = """\
## 10.6. The contracts

[contracts/core.yaml](contracts/core.yaml) gives `stdin` of `exec`, `sh` and `probe`, and `content` of `writefile`, the type `stream`. It declares `fs.stream`, an operation of `host` whose output is a `stream`. [contracts/http.yaml](contracts/http.yaml) gives `body` of `http.post`, `http.put` and `http.patch` the same type.

---

# 11. What is left out, and open points

Left out, with the reasons:

- **The output of a process as a source.** A reference must be readable again, and a process that runs again on every read would hide an effect in another operation. A process writes to a file on its machine with `sh`, and the file is the source. Or it sends the data itself, with a program of the machine.
- **A URL as a source.** A source that performs a `GET` when it is read fits the rules of section 10, and can follow when a scenario needs it. Until then `net.download` writes the content of a URL to a file, and the file is the source.
- **Places that take bytes as values.** A stream is always read by an operation. There is no reference to a place that is written.
- **Parts of a stream.** No offset, no range, no reading twice from one opening.
- **Work on the bytes of a stream inside the engine.** Compression and encryption are done by programs on a machine.
- **Streams as parameters of modules, and in collections.** Section 10.3 gives the reason.
- **Other schemes.** `ftp`, `ftps` and `sftp`. A file of a machine that speaks SSH is reached with an `ssh` session.
- **`HEAD` and `OPTIONS`, client certificates, cookies, a proxy as an argument, and proxies over TLS or SOCKS.** They can be added later without a change to the rest.

Open points:

- A wait for a port that closes, or for the end of the connections that it has.
- A check of freshness for `net.download` without `sha256`, with the headers `ETag` and `If-Modified-Since`, so that an unchanged file is not fetched again.
- Progress of a long transfer as events.

---

# 12. Conformance cases

A run case scripts a network operation by its name, as it scripts an operation of `host` ([conformance/README.md](conformance/README.md)). The cases do not test how an operation reaches the network, so they do not change with the place of the client. That needs tests against real servers and proxies, as for the session types.
"""


def edit_network(text, read):
    """network.md with the client in the runtime, the new names of the
    transfers, http and https only, and the tries of execution.md."""
    text = replace(text, between(text, "**Status: normative.**", "---\n\n# 1. Overview"),
                   "This document is normative. It belongs to [gdx.md](gdx.md), language version 1. "
                   "[contracts/http.yaml](contracts/http.yaml) holds the contracts of the network operations, and "
                   "[conformance/run/network.yaml](conformance/run/network.yaml), "
                   "[conformance/run/network-answers.yaml](conformance/run/network-answers.yaml) and "
                   "[conformance/run/network-tries.yaml](conformance/run/network-tries.yaml) their cases. The type "
                   "`stream` and "
                   "`fs.stream` are in [contracts/core.yaml](contracts/core.yaml), and the conformance cases "
                   "[conformance/check/streams.yaml](conformance/check/streams.yaml) and "
                   "[conformance/run/streams.yaml](conformance/run/streams.yaml) cover them.\n\n")

    # 1 to 4.1. The overview, the operations of the prelude, where an
    # operation runs, and the schemes.
    text = replace(text, between(text, "# 1. Overview\n", "## 4.2. Arguments that several operations have"),
                   NETWORK_OVERVIEW)

    # 4.2. Credentials go only to the first place.
    text = replace(text, "| `user` | `string` | None | The user name for the server: Basic authentication for `http` "
                   "and `https`, the login for `ftp`, `ftps` and `sftp` |",
                   "| `user` | `string` | None | The user name for the server, sent with Basic authentication |")
    text = replace(text, "| `password` | `secret[string]` | None | The password of that user |",
                   "| `password` | `string` | None | The password of that user. It accepts a sensitive value and "
                   "keeps it protected |")
    text = replace(text, "| `ca` | `string` | The certificates that the machine trusts |",
                   "| `ca` | `string` | The roots of the runtime and of the machine (section 3.1) |")
    text = replace(text, "| `connectTimeout` | `duration` | `30s` | Above `0s`. The limit for reaching the server |",
                   "| `connectTimeout` | `duration` | `30s` | Above `0s`. The time in which the connection for a "
                   "request must be ready (section 3) |")
    text = replace(text, "A user name has no colon, because", "A user name, also one in a URL, has no colon, because")
    text = replace(text, "It is evaluated after every try that got an answer, as it is",
                   "It is evaluated after a try that succeeded or failed with `GDX5503`, as it is")
    text = replace(text, "- For `sftp` the key of the server must be in the file of known hosts of the user on the "
                   "machine.\n", NETWORK_REDIRECTIONS)

    # 5. A body from another machine comes through its session, a request
    # without a body says so, and the size of an answer comes first.
    text = replace(text, "How many redirections `http.get` follows. The other", "How many redirections `http.get` "
                   "follows (section 4.3). The other")
    text = replace(text, "of the author replaces the choice of the engine.\n",
                   "of the author replaces the choice of the engine.\n\n"
                   "Without `body`, `http.post`, `http.put` and `http.patch` send `Content-Length: 0`, and "
                   "`http.delete` sends no header about a body.\n")
    text = replace(text, "| An answer whose body is larger than `maxBody` |",
                   "| An answer whose body is larger than `maxBody`, whatever its status is |")
    text = replace(text, "An answer that does not fit into `maxBody` belongs in a file: `http.download`.",
                   "An answer that does not fit into `maxBody` belongs in a file: `http.download`. Its result has no "
                   "`body`, so `failedWhen` does not judge it, whatever the status is "
                   "([execution.md](execution.md), section 3.3).")
    text = replace(text, "A body from a file of another machine passes through the engine (section 10.4), and its "
                   "length is known only at its end",
                   "A body from a file of another machine is read through the session of that machine "
                   "(section 10.4), and its length is known only at its end")
    text = replace(text, "| The server was not reached, or is not trusted | `failed` | `notStarted` | Missing | "
                   "`GDX5501`, `GDX5502` |",
                   "| The server was not reached, or is not trusted | `failed` | `notStarted` | Missing | "
                   "`GDX5501`, `GDX5502`, `RCL5306` |")

    # 6. The outcome decides about another try.
    text = replace(text, "- A check is one try. To wait for a service, give the operation a policy: `attempts` and "
                   "`delay`. With the default `retryOn`, a server that cannot be reached and a status that is not "
                   "accepted are both tried again.",
                   "- A check is one try. To wait for a service, give the operation a policy: `attempts` and "
                   "`delay`. A server that cannot be reached and a status that is not accepted are both tried "
                   "again (section 9.2).")

    # 6.2. A port that speaks no HTTP (rnclang/rnclang#462).
    text = replace(text, "# 6. http.check\n\n", "# 6. Checks\n\n## 6.1. http.check\n\n")
    text = replace(text, "---\n\n# 7. http.download\n", NET_CHECK + "\n---\n\n# 7. http.download\n")

    # 7. net.download has the argument mode of file.
    text = replace(text, "| `permissions` | `int` | As for `writefile` | The permissions of the file |",
                   "| `mode` | `int` | As for `writefile` | The mode of the file |")
    text = replace(text, "2. With `sha256`: if the target exists and has this digest, nothing is requested.",
                   "2. With `sha256`: if the target exists and has this digest, nothing is requested. The digest of "
                   "the target is computed on the machine where it has a program for it, and otherwise from the "
                   "bytes of the file, read through the session. The machine needs no program for it.")
    text = replace(text, "5. If the target exists with the same content and the same permissions, the new file is "
                   "removed and `changed` is `false`. If only the permissions differ, they are set and `changed` is "
                   "`true`.",
                   "5. If the target exists with the same content and the same mode, the new file is removed and "
                   "`changed` is `false`. If only the mode differs, it is set and `changed` is `true`.")
    text = replace(text, "6. The permissions and the owner follow the rules of `writefile`.",
                   "6. The mode and the owner follow the rules of `writefile`. The file belongs to the user of the "
                   "session. Without `mode`, a new file gets `0o644`, the mode of `writefile` for public "
                   "content: what a server sends counts as public, as the result fields do (section 9.4), also if "
                   "the request had credentials. A file that holds a secret needs a `mode` such as `0o600`.")
    text = replace(text, "| `redirects` | `int` | 10 | Not negative. How many redirections are followed |",
                   "| `redirects` | `int` | 10 | Not negative. How many redirections are followed (section 4.3) |")
    text = replace(text, "4. With `sha256`: if the fetched content has another digest, the operation fails with "
                   "`GDX5506`.",
                   "4. With `sha256`: if the fetched content has another digest, the operation fails with "
                   "`GDX5506`, and it is not tried again (section 9.2).")
    text = replace(text, "- For `http` and `https` a status outside 200 to 299, after the redirections, is `GDX5503`.",
                   "- A status outside 200 to 299, after the redirections, is `GDX5503`.")

    # 7. A call on a file system that hangs is given up (design/runtime.md,
    # section 4.2).
    text = replace(text, "Only a lost session (`GDX5304`) leaves the outcome unknown.",
                   "The outcome is unknown only after a lost session (`GDX5304`), and after a deadline or a "
                   "cancellation that comes when the new file can already have taken the place of the target.")

    # 8. net.upload: http and https only, and no recovery.
    text = replace(text, "| `method` | `string` | `\"PUT\"` | For `http` and `https`: `PUT` or `POST` |",
                   "| `method` | `string` | `\"PUT\"` | `PUT` or `POST` |")
    text = replace(text, "- For `http` and `https` the content of the file is the body of the request. For `ftp`, "
                   "`ftps` and `sftp` the file is stored under the name that the URL gives, and replaces a file with "
                   "that name.\n- The result field `statusCode` is an `int?`. It is null for a scheme without a "
                   "status.\n",
                   "- The content of the file is the body of the request.\n"
                   "- The result field `statusCode` is the status. It is an optional field, like those of a "
                   "request.\n")
    text = replace(text, "- It does not have the capability `reconciliation`. After an unknown outcome the author "
                   "decides with `recovery: \"retry\"`.",
                   "- It does not have the capability `reconciliation`, so a try with the outcome `unknown` is not "
                   "made again (section 9.2).")

    # 9.1 and 9.2. No categories, no recovery.
    text = replace(text, between(text, "## 9.1. Failures\n", "## 9.3. Dry runs"), NETWORK_FAILURES)

    # 9.3. A dry run needs no program on the machine; fs.bytes is an
    # operation of operations.md.
    text = replace(text, "| `read` | Performed. `changed` is `false` |\n", "")
    text = replace(text, "| `http.get`, `http.check` | Performed. `changed` is `false` |",
                   "| `http.get`, `http.check`, `net.check` | Performed. `changed` is `false` |")
    text = replace(text, "`planning: true` for `http.get` and `http.check`,",
                   "`planning: true` for `http.get`, `http.check` and `net.check`,")
    text = replace(text, " It applies the rules of a run to the target (section 7, rule 1), and fails as a run fails "
                   "when a program is missing (section 3). Then it compares:",
                   " It applies the rules of a run to the target (section 7, rule 1). Then it compares:")
    text = replace(text, "| Has the digest and the permissions | Given | `false` | Performed |\n"
                   "| Has the digest, and other permissions | Given | `true` | Planned |",
                   "| Has the digest and the mode | Given | `false` | Performed |\n"
                   "| Has the digest, and another mode | Given | `true` | Planned |")

    # The copy of backup comes between the comparison and the replacement,
    # as for a value (rnclang/rnclang#205).
    text = replace(text, "Three rules of `writefile` change when `content` is a stream:",
                   "Two rules of `writefile` change when `content` is a stream:")
    text = replace(text, "- **`backup`.** The old content is not compared with the stream before the copy "
                   "(operations.md, section 4.2, the rule 4 of `backup`), because the stream is read once. "
                   "A copy is made whenever the target exists.\n", "")
    text = replace(text, "write the new file first and compare the two files before one replaces the other.\n",
                   "write the new file first and compare the two files before one replaces the other.\n\n"
                   "`backup` keeps its rule as well (operations.md, section 4.2, rule 4 of `backup`). The "
                   "stream is written to the new file next to the target, the new file is compared with the "
                   "target, the old content is copied to `backup` only if the two differ, and then the new file "
                   "takes the place of the target. This is the order for a value too. A copy that fails leaves "
                   "the target as it was: the operation fails with the code of that write, and `changed` is "
                   "`false`.\n")
    text = replace(text, "as for `exec` (gdx.md, section 12.7)", "as for `exec` ([operations.md](operations.md), section 3)")

    # 9.4. No value reaches a process.
    text = replace(text, "- A value that is not public never becomes part of a command line, on no machine. A session "
                   "type that cannot guarantee this fails the operation with `GDX5002` before it starts (sessions.md, "
                   "section 5.1).",
                   "- A value that is not public goes to the server of the URL and nowhere else (section 3), also "
                   "after a redirection (section 4.3). No process gets it, and it is never part of a command "
                   "line.")

    # 10.1. The argument mode of file.
    text = replace(text, "    content: artifact.output\n    permissions: 0o644\n",
                   "    content: artifact.output\n    mode: 0o644\n")

    # 10.2. read goes: fs.bytes reads a file of a machine.
    text = replace(text, between(text, "## 10.2. Places that take a stream\n", "## 10.3. What a scenario can do"),
                   "## 10.2. Places that take a stream\n\n"
                   "| Operation | Argument |\n"
                   "|---|---|\n"
                   "| `writefile` | `content` |\n"
                   "| `exec`, `sh`, `probe` | `stdin` |\n"
                   "| `http.post`, `http.put`, `http.patch` | `body` |\n\n"
                   "A `string` in these places means the text itself, never the name of a file. A `bytes` value "
                   "is given as it is. With it, `writefile` writes a binary file of the project (language.md, chapter 23).\n\n"
                   "A scenario gets the content of a file as a value with `readfile` or `fs.bytes` "
                   "([operations.md](operations.md), sections 4.1 and 4.6). Each reads the file on the machine of "
                   "its session.\n\n"
                   "```gdx\n"
                   "values:\n"
                   "    wanted: @embed.bytes(\"./VERSION\")\n\n"
                   "remote.fs.bytes \"/opt/app/VERSION\" as current:\n"
                   "    limit: 64\n\n"
                   "remote.sh \"systemctl restart app\":\n"
                   "    when: current.output != wanted\n"
                   "```\n\n")

    # 10.4. The client is in the program, and there is no resumed run.
    text = replace(text, "A scenario gets facts about a file from `fs.stat`, and content as a value from `readfile` "
                   "or `read`.",
                   "A scenario gets facts about a file from `fs.stat`, and content as a value from `readfile` "
                   "or `fs.bytes`.")
    text = replace(text, "| A value | From the engine to the reader |\n",
                   "| A value | From the engine to the reader |\n"
                   "| The body of a request | Through the engine, which holds the client (section 3) |\n")
    text = replace(text, between(text, "**Resumed runs.**", "## 10.5."), "")

    # 10.6 to 13. The contracts in short; no section on an implementation;
    # what is left out; the cases.
    text = replace(text, text[text.index("## 10.6. The contracts\n"):], NETWORK_CONTRACTS)
    return text


NET_CONTRACT_HEADER = """\
# Contract of the network operations of the prelude.
#
# README.md in this directory defines the keys, and schema.json their form.
# network.md, sections 2 to 9, defines what the operations do. Section 9.3
# says what a dry run does with them; the capabilities "planning" and
# "application" say the same (dry-run.md, section 2).
#
# Every command has the receiver "host" of core.yaml: it works on the target,
# or on the machine of the session that its head names (network.md,
# section 2).
#
# "body" has the type stream (network.md, section 10.2): a string, bytes,
# or a file of a machine.
#
# "expect" has no default, because a contract cannot write a range. Without
# the argument, every status from 200 to 299 is accepted.

contract: 1
name: net
"""

# The value of changed after a success (contracts/README.md) and the default
# deadline of each command (design/spec-review.md, section 5.7).
NET_COMMANDS = [
    ("get", "http.get", "false", None),
    ("post", "http.post", "null", None),
    ("put", "http.put", "null", None),
    ("patch", "http.patch", "null", None),
    ("delete", "http.delete", "null", None),
    ("check", "http.check", "false", None),
    ("download", "net.download", "computed", "30m"),
    ("upload", "net.upload", "null", "30m"),
]


# A port that speaks no HTTP (rnclang/rnclang#462).
NET_CHECK_CONTRACT = """\
  # Whether something accepts a TCP connection (network.md, section 6.2).
  net.check:
    receiver: host
    primary: host
    changed: false

    arguments:
      host:
        type: string
        required: true

      port:
        type: int
        required: true
        minimum: 1
        maximum: 65535

      connectTimeout:
        type: duration
        default: {$duration: 30s}
        minimum: {$duration: 1ns}

    capabilities:
      cancellation: true
      planning: true
      reconciliation: true

"""


def edit_net_contract(text, read):
    """contracts/http.yaml as contracts/net.yaml: the format of contract 1,
    the names of the prelude, changed and timeout, and no capability outside
    the closed set (operations.md, section 2.1)."""
    text = replace(text, between(text, "# Contract of the extension", "commands:\n"), NET_CONTRACT_HEADER + "\n")
    for old, new, changed, timeout in NET_COMMANDS:
        primary = "path" if old == "upload" else "url"
        keys = f"    changed: {changed}\n" + (f"    timeout: {timeout}\n" if timeout else "")
        if new == "net.download":
            keys += "    manages: {kind: file, key: [to]}\n"
        text = replace(text, f"  {old}:\n    receiver: host\n    primary: {primary}\n",
                       f"  {new}:\n    receiver: host\n    primary: {primary}\n{keys}")
    before = "  # A file of the machine with the content of a URL (network.md, section 7).\n"
    text = replace(text, before, NET_CHECK_CONTRACT + before)
    # A password is a string that accepts a sensitive value, as the
    # settings of ssh are (contracts/ssh.yaml).
    text = replace(text, "      password:\n        type: secret[string]\n",
                   "      password:\n        type: string\n        sensitive: accept\n", 8)
    # inspection is not a capability of Runcil.
    text = replace(text, "      inspection: true\n", "", 3)
    # net.download has the argument mode of file.
    text = replace(text, "      permissions:\n        type: int\n        minimum: 0\n        maximum: 4095       # 0o7777\n",
                   "      mode:\n        type: int\n        minimum: 0\n        maximum: 4095       # 0o7777\n")
    # Every scheme of net.upload has a status.
    text = replace(text, "  # A file of the machine sent to a URL (network.md, section 8). \"statusCode\"\n"
                   "  # is null for a scheme without a status.\n",
                   "  # A file of the machine sent to a URL (network.md, section 8).\n")
    text = replace(text, "      statusCode:\n        type: int?\n", "      statusCode:\n        type: int\n")
    return text


def edit_cases(name):
    """The edit of the case file name, such as "run/execution.yaml": the
    cases that are left out, the edits by hand, and the comments that name
    a later part."""

    def edit(text, read):
        text = drop_cases(text, LEFT_OUT_CASES.get(name, {}))
        for old, new, count in CASE_EDITS.get(name, []):
            text = replace(text, old, new, count)
        notes = LATER_CASES.get(name)
        if notes:
            text = note_cases(text, notes)
            text = replace(text, "cases:\n", LATER_HEADER + "cases:\n")
        return text

    return edit


def edit_case(text, name, edits):
    """Apply the edits (old, new) to the case with the given name only."""
    start = text.find(f"  - name: {name}\n")
    if start < 0 or text.find(f"  - name: {name}\n", start + 1) >= 0:
        raise PortError(f"the case must occur once: {name!r}")
    end = text.find("\n  - name: ", start + 1)
    end = len(text) if end < 0 else end + 1
    case = text[start:end]
    for old, new in edits:
        case = replace(case, old, new)
    return text[:start] + case + text[end:]


def world_entry(operation, args, answer):
    """An entry of world on the machine local, in the text of a case."""
    return (f"      - machine: local\n        operation: {operation}\n        args: {args}\n"
            f"        {answer}\n")


# The copy of backup is a step of the write of the target (operations.md,
# section 4.2, rule 4 of backup; rnclang/rnclang#205). So the engine reads
# no old content with readfile, the copy is no call of writefile of its own,
# and the write of the target has backup among its arguments. A case that
# keeps the content checks the place of the copy too, because the engine
# cannot know before the write that the content stays.
NO_COPY = world_entry("fs.stat", "{path: \"/etc/app.conf.bak\"}", "result: {output: null}")
RECOVERY_BACKUP_EDITS = {
    "backup of a file whose content changes": [
        (world_entry("readfile", "{path: \"/etc/app.conf\"}", "result: {output: \"port=8080\\n\"}"), ""),
        (world_entry("writefile", "{path: \"/etc/app.conf.bak\", content: \"port=8080\\n\", permissions: 416}",
                     "result: {changed: true}"), ""),
        ("        args: {path: \"/etc/app.conf\", content: \"port=9090\\n\"}\n        result:",
         "        args: {path: \"/etc/app.conf\", content: \"port=9090\\n\", backup: \"/etc/app.conf.bak\"}\n"
         "        result:"),
    ],
    "no backup of a file with the same content": [
        (world_entry("readfile", "{path: \"/etc/app.conf\"}", "result: {output: \"port=8080\\n\"}"), NO_COPY),
        ("        args: {path: \"/etc/app.conf\", content: \"port=8080\\n\"}\n        result:",
         "        args: {path: \"/etc/app.conf\", content: \"port=8080\\n\", backup: \"/etc/app.conf.bak\"}\n"
         "        result:"),
    ],
    # The mode of the copy of a link is a rule of the write, which the script
    # of the machine does not show.
    "backup of a link is for its owner only": [
        ("  - name: backup of a link is for its owner only\n", "  - name: backup of a file behind a link\n"),
        (world_entry("readfile", "{path: \"/etc/app.conf\"}", "result: {output: \"a\"}"), ""),
        (world_entry("writefile", "{path: \"/root/app.conf.old\", content: \"a\", permissions: 384}",
                     "result: {changed: true}"), ""),
        ("        args: {path: \"/etc/app.conf\", content: \"b\"}\n        result:",
         "        args: {path: \"/etc/app.conf\", content: \"b\", backup: \"/root/app.conf.old\"}\n"
         "        result:"),
    ],
    "failed backup leaves the file alone": [
        (world_entry("readfile", "{path: \"/etc/app.conf\"}", "result: {output: \"a\"}"), ""),
        (world_entry("writefile", "{path: \"/backup/app.conf\", content: \"a\", permissions: 420}",
                     "failure: {code: GDX5201}"),
         world_entry("writefile", "{path: \"/etc/app.conf\", content: \"b\", backup: \"/backup/app.conf\"}",
                     "failure: {code: GDX5201}")),
    ],
    "backup is never written through a link": [
        (world_entry("readfile", "{path: \"/etc/app.conf\"}", "result: {output: \"a\"}"), ""),
    ],
    "rollback of a configuration when the restart fails": [
        (world_entry("readfile", "{path: \"/etc/app.conf\"}", "result: {output: \"port=8080\\n\"}"), ""),
        (world_entry("writefile", "{path: \"/etc/app.conf.bak\", content: \"port=8080\\n\", permissions: 420}",
                     "result: {changed: true}"), ""),
        ("        args: {path: \"/etc/app.conf\", content: \"port=9090\\n\"}\n        result:",
         "        args: {path: \"/etc/app.conf\", content: \"port=9090\\n\", backup: \"/etc/app.conf.bak\"}\n"
         "        result:"),
    ],
    "rollback is left out if nothing changed": [
        (world_entry("readfile", "{path: \"/etc/app.conf\"}", "result: {output: \"port=9090\\n\"}"), NO_COPY),
        ("        args: {path: \"/etc/app.conf\", content: \"port=9090\\n\"}\n        result:",
         "        args: {path: \"/etc/app.conf\", content: \"port=9090\\n\", backup: \"/etc/app.conf.bak\"}\n"
         "        result:"),
    ],
}

# A stream as the content of a file with backup: the same order as a value
# (network.md, section 10.4; rnclang/rnclang#205). They follow the cases of
# backup.
RECOVERY_STREAM_CASES = """\
  - name: no backup and no change when a stream has the same content
    source: |
      fs.stream "/srv/release/app.conf" as release

      file "/etc/app.conf" as conf:
          content: release.output
          backup: "/etc/app.conf.bak"

      output: conf.changed
    world:
      - machine: local
        operation: fs.stat
        args: {path: "/etc/app.conf"}
        result: {output: {name: "app.conf", path: "/etc/app.conf", kind: "file", size: 10, modified: {"$datetime": "2026-01-01T00:00:00Z"}, permissions: 420}}
      - machine: local
        operation: fs.stat
        args: {path: "/etc/app.conf.bak"}
        result: {output: null}
      - machine: local
        operation: file
        args: {path: "/etc/app.conf", content: {"$stream": {file: "/srv/release/app.conf"}}, backup: "/etc/app.conf.bak"}
        result: {changed: false}
    status: success
    output: false
    calls:
      - machine: local
        operation: fs.stream
        args: {path: "/srv/release/app.conf"}
      - machine: local
        operation: file
        args: {path: "/etc/app.conf", content: {"$stream": {file: "/srv/release/app.conf", session: "local"}}, backup: "/etc/app.conf.bak"}
  - name: a failed backup of a stream leaves the file unchanged
    source: |
      fs.stream "/srv/release/app.conf" as release

      file "/etc/app.conf" as conf:
          content: release.output
          backup: "/backup/app.conf"

          policy:
              allowFail: true

      outputs:
          changed: conf.changed
          code: conf.error.code if conf.failed else ""
    world:
      - machine: local
        operation: fs.stat
        args: {path: "/etc/app.conf"}
        result: {output: {name: "app.conf", path: "/etc/app.conf", kind: "file", size: 10, modified: {"$datetime": "2026-01-01T00:00:00Z"}, permissions: 420}}
      - machine: local
        operation: fs.stat
        args: {path: "/backup/app.conf"}
        result: {output: null}
      - machine: local
        operation: file
        args: {path: "/etc/app.conf", content: {"$stream": {file: "/srv/release/app.conf"}}, backup: "/backup/app.conf"}
        failure: {code: RCL5201}
    status: success
    output: {changed: false, code: "RCL5201"}
    calls:
      - machine: local
        operation: fs.stream
        args: {path: "/srv/release/app.conf"}
      - machine: local
        operation: file
        args: {path: "/etc/app.conf", content: {"$stream": {file: "/srv/release/app.conf", session: "local"}}, backup: "/backup/app.conf"}
"""


def edit_recovery(text, read):
    """run/recovery.yaml: the copy of backup as a step of the write."""
    text = edit_cases("run/recovery.yaml")(text, read)
    for name, edits in RECOVERY_BACKUP_EDITS.items():
        text = edit_case(text, name, edits)
    # One try is enough for this case (sessions.md, section 6.3).
    text = edit_case(text, "lost connection before the backup leaves the file unchanged",
                     [("              identity: key\n", "              identity: key\n              reconnectTimeout: 0s\n")])
    return replace(text, "  - name: rollback of a configuration when the restart fails\n",
                   RECOVERY_STREAM_CASES + "  - name: rollback of a configuration when the restart fails\n")


# The cases of read, rewritten to fs.bytes, which reads a file of a machine
# (design/spec-review.md, section 5.2). They replace the end of
# run/streams.yaml, from its comment on read; LEFT_OUT_CASES removes the
# cases of read that run/files.yaml already has.
STREAM_BYTES_CASES = """\
  # fs.bytes reads a file of a machine in the place of read (network.md,
  # section 10.2)
  - name: fs.bytes of a file of another machine
    source: |
      secret key: ssh.identity

      sessions:
          build: ssh:
              host: "build01"
              user: "ci"
              identity: key

      build.fs.bytes "/srv/out/digest" as digest

      output: digest.output
    secrets: {key: "PRIVATE KEY"}
    machines:
      build01: {type: "ssh", settings: {host: "build01", user: "ci"}}
    world:
      - machine: build01
        operation: fs.bytes
        args: {path: "/srv/out/digest", limit: 1048576}
        result: {output: {"$bytes": "AP8="}}
    status: success
    output: {"$bytes": "AP8="}
    calls:
      - open: build01
      - machine: build01
        operation: fs.bytes
        args: {path: "/srv/out/digest"}
      - close: build01
  - name: fs.bytes of more bytes than the limit has no output
    source: |
      fs.bytes "/var/log/app.log" as tail:
          limit: 4

          policy:
              allowFail: true

      outputs:
          status: tail.status
          outcome: tail.outcome
          code: tail.error.code if tail.error != null else ""
          output: tail.output is present
    world:
      - machine: local
        operation: fs.bytes
        args: {path: "/var/log/app.log", limit: 4}
        failure: {code: GDX5008}
    status: success
    output: {status: "failed", outcome: "completed", code: "GDX5008", output: false}
    calls:
      - machine: local
        operation: fs.bytes
        args: {limit: 4}
  - name: dry run performs fs.bytes
    dryRun: true
    source: |
      fs.bytes "/etc/app/version" as version

      output: version.output
    world:
      - machine: local
        operation: fs.bytes
        args: {path: "/etc/app/version"}
        result: {output: {"$bytes": "MQ=="}}
    status: success
    output: {"$bytes": "MQ=="}
    calls:
      - machine: local
        operation: fs.bytes
        args: {path: "/etc/app/version"}
        changed: false
  - name: fs.bytes that fails after left-out work does not fail the dry run
    dryRun: true
    source: |
      exec ["make", "dist/VERSION"]

      fs.bytes "dist/VERSION" as version

      output: version.output
    world:
      - machine: local
        operation: fs.bytes
        args: {path: "dist/VERSION"}
        failure: {code: GDX5201}
    status: success
    output: {"$unknown": true}
    calls:
      - operation: exec
        args: {cmd: ["make", "dist/VERSION"]}
        state: planned
        changed: null
      - machine: local
        operation: fs.bytes
        args: {path: "dist/VERSION"}
        state: planned
        changed: false
        failure: {code: GDX5201}
"""


def edit_run_streams(text, read):
    """run/streams.yaml: the cases of edit_cases, and the cases of read
    rewritten to fs.bytes."""
    text = edit_cases("run/streams.yaml")(text, read)
    return replace(text, text[text.index("  # read (network.md, section 10.2)\n"):], STREAM_BYTES_CASES)


# (source in godexer, destination here, edit)
MOVES = [
    ("spec/portability.md", "spec/values.md", edit_values),
    ("spec/conformance/syntax/accepted.yaml", "conformance/syntax/accepted.yaml", edit_syntax_accepted),
    ("spec/conformance/syntax/errors.yaml", "conformance/syntax/errors.yaml", edit_syntax_errors),
    ("spec/conformance/syntax/format.yaml", "conformance/syntax/canonical.yaml", edit_syntax_format),
    ("spec/conformance/check/accepted.yaml", "conformance/check/accepted.yaml", edit_check_accepted),
    ("spec/conformance/check/errors.yaml", "conformance/check/errors.yaml", edit_check_errors),
    ("spec/conformance/check/templates.yaml", "conformance/check/templates.yaml", unchanged),
    ("spec/diagnostics.yaml", "spec/diagnostics.yaml", edit_diagnostics),
    ("spec/conformance/README.md", "conformance/README.md", edit_conformance_readme),
    ("spec/operations.md", "spec/operations.md", edit_operations),
    ("spec/execution.md", "spec/execution.md", edit_execution),
    ("spec/contracts/functions.yaml", "spec/contracts/functions.yaml", edit_functions),
    ("spec/events.md", "spec/events.md", edit_events),
    ("spec/secrets.md", "spec/secrets.md", edit_secrets),
    ("spec/dry-run.md", "spec/dry-run.md", edit_dry_run),
    ("spec/conformance/evaluate/collections.yaml", "conformance/evaluate/collections.yaml",
     edit_evaluate(outputs=11, edits=MAP_KEYS_COLLECTIONS + EMPTY_MAP_COLLECTIONS)),
    ("spec/conformance/evaluate/documents.yaml", "conformance/evaluate/documents.yaml",
     edit_evaluate(edits=MAP_KEYS_DOCUMENTS + EMPTY_MAP_DOCUMENTS)),
    ("spec/conformance/evaluate/operators.yaml", "conformance/evaluate/operators.yaml",
     edit_evaluate(edits=EMPTY_MAP_OPERATORS)),
    ("spec/conformance/evaluate/regex.yaml", "conformance/evaluate/regex.yaml",
     edit_evaluate()),
    ("spec/conformance/evaluate/templates.yaml", "conformance/evaluate/templates.yaml",
     edit_evaluate()),
    ("spec/conformance/evaluate/text.yaml", "conformance/evaluate/text.yaml",
     edit_evaluate(outputs=3, edits=EMPTY_MAP_TEXT)),
    ("spec/conformance/run/execution.yaml", "conformance/run/execution.yaml", edit_cases("run/execution.yaml")),
    ("spec/conformance/run/processes.yaml", "conformance/run/commands.yaml", edit_cases("run/processes.yaml")),
    ("spec/conformance/run/handlers.yaml", "conformance/run/handlers.yaml", edit_cases("run/handlers.yaml")),
    ("spec/conformance/run/recovery.yaml", "conformance/run/recovery.yaml", edit_recovery),
    ("spec/conformance/run/skip.yaml", "conformance/run/skip.yaml", edit_cases("run/skip.yaml")),
    ("spec/conformance/run/dry-run.yaml", "conformance/run/dry-run.yaml", edit_cases("run/dry-run.yaml")),
    ("spec/conformance/check/execution.yaml", "conformance/check/execution.yaml", edit_cases("check/execution.yaml")),
    ("spec/conformance/check/processes.yaml", "conformance/check/commands.yaml", edit_cases("check/processes.yaml")),
    ("spec/conformance/check/handlers.yaml", "conformance/check/handlers.yaml", edit_cases("check/handlers.yaml")),
    ("spec/conformance/run/modules.yaml", "conformance/run/modules.yaml", edit_cases("run/modules.yaml")),
    ("spec/conformance/check/modules.yaml", "conformance/check/modules.yaml", edit_cases("check/modules.yaml")),
    ("spec/sessions.md", "spec/sessions.md", edit_sessions),
    ("spec/network.md", "spec/network.md", edit_network),
    ("spec/contracts/http.yaml", "spec/contracts/net.yaml", edit_net_contract),
    ("spec/conformance/run/http.yaml", "conformance/run/network.yaml", edit_cases("run/http.yaml")),
    ("spec/conformance/run/streams.yaml", "conformance/run/streams.yaml", edit_run_streams),
    ("spec/conformance/check/streams.yaml", "conformance/check/streams.yaml", edit_cases("check/streams.yaml")),
    ("spec/contracts/ssh.yaml", "spec/contracts/ssh.yaml", edit_ssh_contract),
    ("spec/conformance/check/sessions.yaml", "conformance/check/sessions.yaml", edit_cases("check/sessions.yaml")),
    ("spec/conformance/run/sessions.yaml", "conformance/run/sessions.yaml", edit_cases("run/sessions.yaml")),
]

# The files that this script writes. A link to one of them is kept.
WRITTEN = {destination for _, destination, _ in MOVES}

# A typed block has a colon after its type (language.md, section 4.4;
# rnclang/rnclang#282). For each file: the lines that hold a type before a
# block of fields, with the number of times that each stands there. The
# type keeps its column, so no position of a diagnostic changes.
TYPED_BLOCKS = {
    "conformance/check/accepted.yaml": {"a: Server": 1},
    "conformance/check/errors.yaml": {"a: Server": 2, "a: map[int]": 1, "t: T": 6, "u: U": 2},
    "conformance/check/modules.yaml": {"a: Local": 1, "page: types.Page[types.Server]": 1},
    "conformance/evaluate/collections.yaml": {
        "a: map[int]": 1, "b: map[int]": 1, "m: map[int]": 1, "a: Server": 1, "b: Server": 1,
        "empty: Config": 1, "values: map[string]": 1, "c: Config": 1, "s: Source": 1, "t: Target": 1,
        "u: Target": 1, "page: Page[int]": 1, "patch: partial[Settings]": 1, "output: Server": 1,
        "r: R": 1, "p: P": 1, "t: T": 1},
    "conformance/evaluate/documents.yaml": {"web: Server": 4},
}


# The names of the cases that call a typed block a construction.
TYPED_NAMES = [
    ("  - name: construction with a default\n", "  - name: a typed block with a default\n"),
    ("  - name: unknown field in a construction\n", "  - name: unknown field in a typed block\n"),
]


def typed_blocks(text, lines):
    """Write the listed lines, where a block of fields follows them, with
    a colon after the type. A line with the same text that no block
    follows, such as a field of a record type, stays."""
    for old, new in TYPED_NAMES:
        text = text.replace(old, new)
    out = text.split("\n")
    found = dict.fromkeys(lines, 0)
    for number, line in enumerate(out):
        bare = line.strip()
        if bare not in lines:
            continue
        indent = len(line) - len(bare)
        following = next((other for other in out[number + 1:] if other.strip()), "")
        if len(following) - len(following.lstrip(" ")) <= indent:
            continue
        out[number] = line + ":"
        found[bare] += 1
    for line, count in lines.items():
        if found[line] != count:
            raise PortError(f"expected {count} typed blocks {line!r}, found {found[line]}")
    return "\n".join(out)


# The block of settings of a session follows a colon after its type
# (language.md, section 25.2; rnclang/rnclang#279). For each file: the
# number of such entries that come from the source without the colon. The
# text of this script has it.
SESSION_BLOCKS = {
    "conformance/syntax/accepted.yaml": 1,
    "conformance/check/sessions.yaml": 12,
    "conformance/check/streams.yaml": 3,
    "conformance/run/commands.yaml": 2,
    "conformance/run/dry-run.yaml": 1,
    "conformance/run/network.yaml": 4,
    "conformance/run/sessions.yaml": 12,
    "conformance/run/streams.yaml": 10,
    "spec/sessions.md": 1,
}
SESSION_ENTRY_LINE = re.compile(r"( *)[A-Za-z_]\w*: [A-Za-z_][\w.]*")


def session_blocks(text, count):
    """Write a colon after the type of every entry of a sessions block that
    a block of settings follows. An entry with its settings on its line, or
    without settings, stays."""
    out = text.split("\n")
    found = 0
    # The indentation of the sessions block that the line stands in.
    block = None
    for number, line in enumerate(out):
        bare = line.lstrip(" ")
        if not bare:
            continue
        indent = len(line) - len(bare)
        if block is not None and indent <= block:
            block = None
        if bare == "sessions:":
            block = indent
            continue
        entry = SESSION_ENTRY_LINE.fullmatch(line)
        if block is None or not entry:
            continue
        following = next((other for other in out[number + 1:] if other.strip()), "")
        if len(following) - len(following.lstrip(" ")) > indent:
            out[number] = line + ":"
            found += 1
    if found != count:
        raise PortError(f"expected {count} sessions with a block of settings, found {found}")
    return "\n".join(out)


# A file of the project stands in the place of a value, and no block declares
# it (language.md, chapter 23; rnclang/rnclang#468). For each file: the texts
# of its cases before and after, each found once.
EMBEDDED = {
    "conformance/evaluate/templates.yaml": [
        ("""# Templates and static resources (""", """# Templates and files of the project ("""),
        ("""  - name: resources
    files:
      main.rcl: |
        resources:
            note: text "./data/note.txt.raw"
            raw: bytes "./data/note.txt.raw"

        template page:
            param title: string = trim(resources.note)

            text: "$title $(len(resources.raw))"

        param note: string = resources.note
""", """  - name: files of the project
    files:
      main.rcl: |
        template page:
            param title: string = trim(@embed("./data/note.txt.raw"))

            text: "$title $(len(@embed.bytes("./data/note.txt.raw")))"

        param note: string = @embed("./data/note.txt.raw")
"""),
        ("""  - name: text resource with a byte order mark
    files:
      main.rcl: |
        resources:
            note: text "./note.txt.raw"

        output: resources.note
""", """  - name: text file with a byte order mark
    files:
      main.rcl: |
        output: @embed("./note.txt.raw")
"""),
    ],
    "conformance/check/templates.yaml": [
        ("""# Templates, their tests, and static resources (""", """# Templates, their tests, and files of the project ("""),
        ("""  - name: resource that does not exist
    source: |
      resources:
          note: text "./note.txt"

      message resources.note
    error: {code: RCL2101, at: "2:16"}
  - name: resource declared twice
    files:
      main.rcl: |
        resources:
            note: text "./note.txt"
            note: text "./note.txt"
      note.txt: |
        x
    error: {code: RCL2006, at: "3:5"}
  - name: unknown resource
    files:
      main.rcl: |
        resources:
            note: text "./note.txt"

        message resources.notes
      note.txt: |
        x
    error: {code: RCL2002, at: "4:19"}
  - name: path of a resource that leaves the project
    source: |
      resources:
          note: text "../note.txt"
    error: {code: RCL2106, at: "2:16"}
""", """  - name: file of the project that does not exist
    source: |
      message @embed("./note.txt")
    error: {code: RCL2101, at: "1:16"}
  - name: one file of the project in two places
    files:
      main.rcl: |
        message @embed("./note.txt")
        message "$(len(@embed.bytes("./note.txt")))"
      note.txt: |
        x
    ok: true
  - name: file of the project as bytes where a text is needed
    files:
      main.rcl: |
        message @embed.bytes("./note.txt")
      note.txt: |
        x
    error: {code: RCL2301, at: "1:9"}
  - name: path of a file that leaves the project
    source: |
      message @embed("../note.txt")
    error: {code: RCL2106, at: "1:16"}
"""),
    ],
    "conformance/check/streams.yaml": [
        ("""        resources:
            tool: bytes "./tool"
            note: text "./note.txt"

        file "/usr/local/bin/tool":
            content: resources.tool
""", """        file "/usr/local/bin/tool":
            content: @embed.bytes("./tool")
"""),
        ("""            content: resources.note

        exec ["sh"]:
            stdin: resources.tool
""", """            content: @embed("./note.txt")

        exec ["sh"]:
            stdin: @embed.bytes("./tool")
"""),
    ],
    "conformance/run/streams.yaml": [
        ("""  - name: binary resource as content and as input
""", """  - name: binary file of the project as content and as input
"""),
        ("""        resources:
            tool: bytes "./tool"

        file "/usr/local/bin/tool":
            content: resources.tool
            mode: 0o755

        exec ["sh"]:
            stdin: resources.tool
""", """        file "/usr/local/bin/tool":
            content: @embed.bytes("./tool")
            mode: 0o755

        exec ["sh"]:
            stdin: @embed.bytes("./tool")
"""),
    ],
    "conformance/run/network.yaml": [
        ("""        resources:
            payload: bytes "./payload.bin"

        http.patch "https://api.example.com/v1/blobs/1":
            body: resources.payload
""", """        http.patch "https://api.example.com/v1/blobs/1":
            body: @embed.bytes("./payload.bin")
"""),
    ],
    "spec/diagnostics.yaml": [
        ("above 1, and the operation has no delay",
         "above 1, and the step has no delay"),
    ],
    "spec/operations.md": [
        ("is a module has no contract and so no capability `reconciliation`: a try with "
         "the outcome `unknown` is not made again ([execution.md](execution.md), "
         "section 3.2).\n",
         "is a module is tried again only if no operation inside it can still run "
         '([execution.md](execution.md), section 3.2, "A try of a sequence").\n'),
        ("a module is tried again only if no operation inside it can still run "
         "([execution.md](execution.md),",
         "a module is not tried again if an operation inside it ended with the outcome "
         "`unknown` and is not safe to repeat ([execution.md](execution.md),"),
    ],
    "spec/execution.md": [
        ("and arguments.\n",
         'and arguments. For a module invocation, "the operation" in this list is the '
         "module.\n"),
        ("`timeout`, `allowFail` | Yes | Yes |\n"
         "| `attempts`, `delay`, `changedWhen`,",
         "`timeout`, `allowFail`, `attempts`, `delay` | Yes | Yes |\n"
         "| `changedWhen`,"),
        ("A group and a module are never tried again by the engine, and nothing judges "
         "their result from outside",
         "Nothing judges the result of a group or of a module from outside"),
        ("the operation is tried again",
         "the operation, the group or the module is tried again"),
        ("not canceled.\n",
         "not canceled.\n"
         "\n"
         "For a try that runs several steps, the second and the third point cover all "
         'of them. See "A try of a sequence" below.\n'),
        ("Neither does an operation that is a module get one: the operations inside it "
         "do.\n",
         "Neither does a group, a module invocation or an operation that is a module "
         "get one: the operations inside it do.\n"
         "\n"
         "**A try of a sequence.** A group, a module invocation and an operation that "
         "is a module run a sequence of steps.\n"
         "\n"
         "- A try runs the sequence from its start. The values, the results and the "
         "names inside are new in each try, and a session that the sequence declares is "
         "opened again. A step cannot read a result of the try before: what a try has "
         "to know, it reads from the machine. The title, the policies and the arguments "
         "stay those of the first try, and so do the defaults of the parameters.\n"
         "- More than one step can fail in a try, for example steps that run at the "
         "same time. Every failure in the try that was not tolerated has to allow "
         "another try, also if the error of the try is another one. So a `fail` ends "
         "the tries wherever it stands in the text.\n"
         "- The outcome of the try counts as `unknown` if any operation in it ended "
         "with this outcome and is not safe to repeat, also if its failure was "
         "tolerated. Its process may still run, and the next try would start beside it. "
         "`outcome` of the result is not changed by this (language.md, section 13.14).\n"
         "- A `values` block of a group or a module is part of the try. If it cannot be "
         "evaluated, another try can follow, because it can read what the machine "
         "answered. An argument or a guard that cannot be evaluated ends the tries.\n"
         "- A step that changed something runs again in the next try. An operation that "
         "compares first finds its work done. An `exec` needs `creates`, `removes` or a "
         "guard for that.\n"
         "- The policies of the steps inside hold in each try. An operation with "
         "`attempts: 3` in a group with `attempts: 5` is tried at most 15 times.\n"
         "- A handler that a failed try notified is not lost (language.md, section "
         "27.7).\n"
         "\n"
         "```rcl\n"
         'group "Create the bucket":\n'
         "    policy:\n"
         "        attempts: 5\n"
         "        delay: 30s\n"
         "\n"
         "    steps:\n"
         '        exec ["storage", "status"] as state:\n'
         "            readOnly: true\n"
         "            policy.allowFail: true\n"
         "\n"
         '        fail "The storage does not answer":\n'
         "            when: state.failed\n"
         "\n"
         '        exec ["storage", "create", "backups"]\n'
         "```\n"
         "\n"
         "The group is tried again if the creation fails, and it ends at once if the "
         "storage does not answer.\n"),
        ("nothing is random.\n",
         "nothing is random.\n"
         "\n"
         "In a dry run, a group, a module invocation and an operation that is a module "
         "make one try.\n"),
        ("`notStarted`. `concurrency`",
         "`notStarted`. This is a failure of the binding. `concurrency`"),
        ("policies `timeout` and `allowFail` (section 3.1),",
         "policies `timeout`, `allowFail`, `attempts` and `delay` (section 3.1),"),
        ("all its steps (section 3.5).\n",
         "all its steps (section 3.5), with all tries and the waits between them.\n"
         "- With `attempts`, points 2 and 3 of the list above are one try. After a try "
         "that failed, they start again, if section 3.2 allows it. The output is "
         "evaluated once, after the try that succeeded, and the hooks run after the "
         "last try. With `each`, every iteration has its own tries.\n"),
        ("`notStarted`. This is a failure of the binding. `concurrency`",
         "`notStarted`. `allowFail` does not cover this failure, it is never tried "
         "again, and no hook runs, because there is no iteration. `concurrency`"),
        ("most 15 times.\n",
         "most 15 times, without the further tries after a lost connection.\n"),
        ("else happens.\n",
         "else happens. With `sharedLimit`, the execution then waits for its place "
         "(section 5.4).\n"),
        ("`concurrency` or `maxFailures`, or of a setting",
         "`concurrency`, `maxFailures` or `sharedLimit`, or of a setting"),
        ("its timeout. The deadline",
         "its timeout. With `sharedLimit`, it is the moment when the execution got its "
         "place, plus its timeout. The deadline"),
        ("`concurrency` and `maxFailures` are evaluated,",
         "`concurrency`, `maxFailures` and `sharedLimit` are evaluated,"),
        ("`concurrency` and `maxFailures` are integers",
         "`concurrency`, `maxFailures` and `sharedLimit` are integers"),
        ("not cover it.\n",
         "not cover it.\n"
         "\n"
         "## 5.4. A limit for the whole run\n"
         "\n"
         "At most `sharedLimit` executions of a step run at the same time in one run of "
         "the program. The step is the one in the source. It does not matter which "
         "iteration, which host or which invocation of a module leads to it. Two runs "
         "do not know each other.\n"
         "\n"
         "- The value is evaluated in the scope around the step: with `each` once, "
         "together with `concurrency`, and otherwise after the guard. A value that "
         "cannot be evaluated or is below 1 is a failure of the binding.\n"
         "- An execution waits for its place after its guard was found true. A skipped "
         "execution takes no place.\n"
         "- An execution starts when fewer executions of the step run than its own "
         "value says, and fewer than the value of each of them says. The smallest value "
         "wins until the execution that has it ends.\n"
         "- The execution that waits longest is the next to start.\n"
         "- An execution holds its place until it ends: with its title, its tries and "
         "the waits between them, and its hooks. For a group and a module invocation "
         "this covers all steps inside and their handlers. Handlers that the scope "
         "around runs (language.md, section 27.8) are not covered.\n"
         "- The deadline of the execution starts with its place (section 3.5). The "
         "deadline of a group or of a module invocation around it goes on during the "
         "wait. If it passes, the execution fails with `RCL5003` and the outcome "
         "`notStarted`.\n"
         "- A failure frees the place like a success. The executions that wait go on, "
         "whatever `maxFailures` of a repeated step around them says, because their "
         "iterations have started.\n"
         "- An execution that waits when the run is canceled ends with `RCL5004` and "
         "the outcome `notStarted`.\n"
         "- If the wait ends without a place, nothing of the execution has started. Its "
         "hooks do not run, and `allowFail` does not cover the failure.\n"
         "- `duration` of the result starts with the place.\n"
         "- With `each` on the same step, `concurrency` limits the iterations of this "
         "repetition, and `sharedLimit` those of all.\n"
         "- A dry run holds the limit too.\n"
         "\n"
         "An execution that has to wait reports the event `queued` "
         "([events.md](events.md), section 3).\n"
         "\n"
         "A step can hold a place and wait for one of a step inside it. This never "
         "blocks a run for good: the steps of a program contain each other without a "
         "cycle, because modules cannot be recursive.\n"),
        ("`concurrency` or `maxFailures` is not an `int` | `RCL2301` | The value |\n"
         "| A constant `concurrency` or `maxFailures` below 1 | `RCL4005`",
         "`concurrency`, `maxFailures` or `sharedLimit` is not an `int` | `RCL2301` | "
         "The value |\n"
         "| A constant `concurrency`, `maxFailures` or `sharedLimit` below 1 | `RCL4005`"),
    ],
    "spec/events.md": [
        ("in section 3.\n",
         "in section 3. If the group or the invocation is in a try after the first "
         "([execution.md](execution.md), section 3.2), the entry has `attempt`, the "
         "number of the try.\n"),
        ("of a step. Two events of",
         "of a step. The steps of two tries of a group are different frames, because "
         "`attempt` stands in `path`. Two events of"),
        ("an operation starts, or a group or a module invocation starts. Every "
         "iteration of a repeated step has events of its own | `args`: the arguments, "
         "or the parameters of a module; `manages`, for an operation that manages a "
         "thing on a machine. See below |\n"
         "| `waiting` | The engine waits before the next try of an operation, or of the "
         "opening",
         "an operation, a group or a module invocation starts. Every iteration of a "
         "repeated step has events of its own | `args`: the arguments, or the "
         "parameters of a module; `manages`, for an operation that manages a thing on a "
         "machine. See below |\n"
         "| `waiting` | The engine waits before the next try of a step, or of the "
         "opening"),
        ("`handler`. Its `at` is the",
         "`handler`. Inside a step with several tries it does so after the last one. "
         "Its `at` is the"),
        ('`"waiting"`, `"output"`, `"finished"`,',
         '`"waiting"`, `"queued"`, `"output"`, `"finished"`,'),
        ("the machine |\n",
         "the machine |\n"
         "| `queued` | An execution has to wait for its place under `sharedLimit` "
         "([execution.md](execution.md), section 5.4). It comes before `started`, and "
         "before the title is evaluated, so it has neither `attempt` nor `title` | "
         "`limit`: the value of `sharedLimit` |\n"),
    ],
    "spec/secrets.md": [
        ("`maxFailures` | Public |\n",
         "`maxFailures`; `sharedLimit` | Public |\n"),
    ],
    "spec/dry-run.md": [
        ("`concurrency` and `maxFailures`; the subject",
         "`concurrency`, `maxFailures` and `sharedLimit`; the subject"),
    ],
}


def port(godexer):
    def read(path):
        return subprocess.run(
            ["git", "-C", str(godexer), "show", f"{GODEXER_COMMIT}:{path}"],
            check=True, capture_output=True,
        ).stdout.decode("utf-8")

    out = {}
    for source, destination, edit in MOVES:
        text = edit(read(source), read)
        if source.endswith(".md"):
            text = relink(text, source, destination)
        text = header(destination) + rename(text)
        if destination in TYPED_BLOCKS:
            text = typed_blocks(text, TYPED_BLOCKS[destination])
        if destination in SESSION_BLOCKS:
            text = session_blocks(text, SESSION_BLOCKS[destination])
        for old, new in EMBEDDED.get(destination, []):
            text = replace(text, old, new)
        left = LEFTOVER.search(text)
        if left:
            line = text.count("\n", 0, left.start()) + 1
            raise PortError(f"{destination}:{line}: {left.group(0)!r} is left after the renames")
        out[destination] = text
    out["spec/diagnostics.yaml"] = keep_named(out["spec/diagnostics.yaml"], named_codes(out))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--godexer", help="a checkout of godexer")
    parser.add_argument("--check", action="store_true", help="change nothing; exit 1 if a file differs")
    parser.add_argument("--commit", action="store_true", help="print the commit of godexer that is read")
    args = parser.parse_args()
    if args.commit:
        print(GODEXER_COMMIT)
        return 0
    if not args.godexer:
        parser.error("--godexer is required")

    try:
        files = port(Path(args.godexer))
    except PortError as err:
        print(f"port.py: {err}", file=sys.stderr)
        return 2

    differ = 0
    for destination, text in files.items():
        path = ROOT / destination
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        if old == text:
            continue
        if args.check:
            differ += 1
            sys.stdout.writelines(difflib.unified_diff(
                old.splitlines(keepends=True), text.splitlines(keepends=True),
                f"a/{destination}", f"b/{destination}"))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print(f"wrote {destination}", file=sys.stderr)
    if differ:
        print(f"port.py: {differ} files differ from what the script writes", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
