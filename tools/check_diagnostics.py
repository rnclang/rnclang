#!/usr/bin/env python3
"""Check the form of spec/diagnostics.yaml.

Every code is RCL and four digits, in a range that the header of the file
names, in ascending order. Every code has the keys name, title and at, each
a text that is not empty, and no other key. No two codes have one name.

Usage: check_diagnostics.py [root]
"""

import re
import sys
from pathlib import Path

from check_yaml import load

CODE = re.compile(r"^RCL([124567])\d{3}$")
NAME = re.compile(r"^[A-Z][A-Za-z0-9]*$")
KEYS = {"name", "title", "at"}


def check(path):
    errors = []
    docs = load(path)
    if len(docs) != 1 or not isinstance(docs[0], dict):
        return [f"{path}: one mapping is expected"]
    codes = docs[0]
    names = {}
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
        for key in sorted(KEYS - entry.keys()):
            errors.append(f"{code}: the key {key} is missing")
        for key in sorted(entry.keys() - KEYS):
            errors.append(f"{code}: unknown key {key}")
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


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    path = root / "spec" / "diagnostics.yaml"
    errors = check(path)
    for error in errors:
        print(f"spec/diagnostics.yaml: {error}")
    print(f"{len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
