#!/usr/bin/env python3
"""Check the form of the conformance cases.

conformance/README.md defines the keys of a case for every stage. Each
directory of conformance/ is a stage. For every case file the script checks
that it is one mapping with the key "cases", that the names of its cases
are unique, that every case has only the keys of its stage, and that every
error names a code of spec/diagnostics.yaml at a position "line:column".

Usage: check_cases.py [root]
"""

import re
import sys
from pathlib import Path

from check_yaml import load

# The keys of a case and of its error, by stage; conformance/README.md.
STAGES = {
    "syntax": {
        "case": {"name", "source", "formatted", "error"},
        "error": {"code", "at"},
    },
    "check": {
        "case": {"name", "source", "files", "contracts", "profile", "ok", "error"},
        "error": {"code", "at", "file"},
    },
    "evaluate": {
        "case": {"name", "source", "files", "args", "output", "error"},
        "error": {"code", "at", "file"},
    },
    "run": {
        "case": {
            "name", "source", "files", "args", "world", "status", "output", "error",
            "calls", "cancelAt", "machines", "sessions", "dryRun", "earlier", "unknown",
            "secrets",
        },
        "error": {"code", "at", "file", "frames", "message"},
    },
}
POSITION = re.compile(r"^[1-9]\d*:[1-9]\d*$")


def check_case(stage, case, codes):
    """Return the errors of one case."""
    errors = []
    keys = STAGES[stage]
    for key in sorted(case.keys() - keys["case"]):
        errors.append(f"unknown key {key}")
    if not isinstance(case.get("name"), str) or not case["name"]:
        errors.append("the name is missing")
    if stage == "syntax":
        if not isinstance(case.get("source"), str):
            errors.append("source must be a text")
        if "formatted" in case and "error" in case:
            errors.append("formatted and error exclude each other")
        if "formatted" in case and not isinstance(case["formatted"], str):
            errors.append("formatted must be a text")
    else:
        if ("source" in case) == ("files" in case):
            errors.append("a case has source or files")
    if stage == "check" and ("ok" in case) == ("error" in case):
        errors.append("a check case has ok or error")
    if stage == "check" and "ok" in case and case["ok"] is not True:
        errors.append("ok must be true")
    error = case.get("error")
    if error is not None:
        if not isinstance(error, dict):
            errors.append("error must be a mapping")
        else:
            for key in sorted(error.keys() - keys["error"]):
                errors.append(f"unknown key error.{key}")
            if error.get("code") not in codes:
                errors.append(f"the code {error.get('code')} is not in spec/diagnostics.yaml")
            at = error.get("at")
            if not isinstance(at, str) or not POSITION.match(at):
                errors.append(f"the position {at!r} is not line:column")
    return errors


def check_file(path, stage, codes):
    docs = load(path)
    if len(docs) != 1 or not isinstance(docs[0], dict) or set(docs[0]) != {"cases"}:
        return ["one mapping with the only key cases is expected"]
    cases = docs[0]["cases"]
    if not isinstance(cases, list) or not cases:
        return ["cases must be a list that is not empty"]
    errors = []
    names = set()
    for number, case in enumerate(cases, 1):
        if not isinstance(case, dict):
            errors.append(f"case {number}: a mapping is expected")
            continue
        label = f"case {number} ({case.get('name')})"
        if case.get("name") in names:
            errors.append(f"{label}: the name is used twice")
        names.add(case.get("name"))
        errors.extend(f"{label}: {error}" for error in check_case(stage, case, codes))
    return errors


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    codes = set(load(root / "spec" / "diagnostics.yaml")[0])
    count = 0
    errors = []
    for directory in sorted(p for p in (root / "conformance").iterdir() if p.is_dir()):
        if directory.name not in STAGES:
            errors.append(f"conformance/{directory.name}: not a stage of conformance/README.md")
            continue
        for path in sorted(directory.glob("*.yaml")):
            count += 1
            relative = path.relative_to(root)
            errors.extend(f"{relative}: {error}" for error in check_file(path, directory.name, codes))
    for error in errors:
        print(error)
    print(f"{count} files checked, {len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
