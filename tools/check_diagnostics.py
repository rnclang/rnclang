#!/usr/bin/env python3
"""Check spec/diagnostics.yaml and the codes that the documents name.

Every code is RCL and four digits, in a range that the header of the file
names, in ascending order. Every code has the keys name, title and at, each
a text that is not empty, and no other key. No two codes have one name. An
advice code, RCL7xxx, also has the key rule: the name of its lint rule, a
symbol of lowercase identifiers, unique and not "all" (spec/language.md,
section 40.6). It can have the key level, the default level of the rule,
which only "off" needs.

The documents are the Markdown files of spec/, std/ and conformance/. Every
code that a document names is in spec/diagnostics.yaml, and every code of
spec/diagnostics.yaml is named by a document (design/spec-review.md,
finding C10).

Usage: check_diagnostics.py [root]
"""

import re
import sys
from pathlib import Path

from check_yaml import load

CODE = re.compile(r"^RCL([124567])\d{3}$")
USE = re.compile(r"\bRCL\d{4}\b")
DOCUMENTS = ["spec", "std", "conformance"]
NAME = re.compile(r"^[A-Z][A-Za-z0-9]*$")
KEYS = {"name", "title", "at"}
RULE = re.compile(r"^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$")


def check(path):
    errors = []
    docs = load(path)
    if len(docs) != 1 or not isinstance(docs[0], dict):
        return [f"{path}: one mapping is expected"]
    codes = docs[0]
    names = {}
    rules = {}
    previous = ""
    for code, entry in codes.items():
        if not isinstance(code, str) or not CODE.match(code):
            errors.append(f"{code}: not a code of a used range")
            continue
        if code <= previous:
            errors.append(f"{code}: not in ascending order after {previous}")
        previous = code
        if not isinstance(entry, dict):
            errors.append(f"{code}: a mapping is expected")
            continue
        keys = KEYS | {"rule"} if code.startswith("RCL7") else KEYS
        for key in sorted(keys - entry.keys()):
            errors.append(f"{code}: the key {key} is missing")
        for key in sorted(entry.keys() - keys - ({"level"} if "rule" in keys else set())):
            errors.append(f"{code}: unknown key {key}")
        if "rule" in keys and entry.get("level", "off") != "off":
            errors.append(f'{code}: level is "off" or absent')
        rule = entry.get("rule")
        if "rule" in keys and "rule" in entry:
            if not isinstance(rule, str) or not RULE.fullmatch(rule) or rule == "all":
                errors.append(f"{code}: the rule {rule!r} is not a name of a lint rule")
            elif rule in rules:
                errors.append(f"{code}: the rule {rule} is also the rule of {rules[rule]}")
            else:
                rules[rule] = code
        for key in sorted(KEYS & entry.keys()):
            if not isinstance(entry[key], str) or not entry[key].strip():
                errors.append(f"{code}: {key} must be a text")
        name = entry.get("name")
        if isinstance(name, str):
            if not NAME.match(name):
                errors.append(f"{code}: the name {name} is not in upper camel case")
            if name in names:
                errors.append(f"{code}: the name {name} is also the name of {names[name]}")
            names[name] = code
    return errors


def check_documents(root, codes):
    """Return the codes that a document names and the file does not define,
    and the codes of the file that no document names."""
    errors = []
    named = set()
    for top in DOCUMENTS:
        for path in sorted((root / top).rglob("*.md")):
            relative = path.relative_to(root).as_posix()
            lines = path.read_text(encoding="utf-8").splitlines()
            for number, line in enumerate(lines, 1):
                for match in USE.finditer(line):
                    code = match.group(0)
                    named.add(code)
                    if code not in codes:
                        errors.append(f"{relative}:{number}: {code} is not in spec/diagnostics.yaml")
    for code in sorted(set(codes) - named):
        errors.append(f"spec/diagnostics.yaml: {code}: no document of spec/, std/ or conformance/ names it")
    return errors


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    path = root / "spec" / "diagnostics.yaml"
    errors = [f"spec/diagnostics.yaml: {error}" for error in check(path)]
    docs = load(path)
    if len(docs) == 1 and isinstance(docs[0], dict):
        errors += check_documents(root, [code for code in docs[0] if isinstance(code, str)])
    for error in errors:
        print(error)
    print(f"{len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
