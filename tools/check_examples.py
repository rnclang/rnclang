#!/usr/bin/env python3
"""Read the Runcil blocks of a document and check complete examples.

Usage: check_examples.py --self-test
       check_examples.py --runcil PATH [root]
"""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path


FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")


def blocks(path):
    """Yield the opening line, source and whole-file marker of each block."""
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    number = 0
    while number < len(lines):
        match = FENCE.match(lines[number])
        number += 1
        if not match:
            continue
        indent, fence, info = match.groups()
        if fence[0] == "`" and "`" in info:
            continue
        start = number
        close = re.compile(r"^ {0,3}" + fence[0] + "{%d,}" % len(fence) + r"[ \t]*$")
        while number < len(lines) and not close.match(lines[number]):
            number += 1
        words = info.split()
        if words in (["rcl"], ["rcl", "file"]):
            if number == len(lines):
                raise ValueError(f"{path}:{start}: unclosed Runcil block")
            source = "".join(re.sub(r"^ {0,%d}" % len(indent), "", line)
                             for line in lines[start:number])
            yield start, source, len(words) == 2
        number += 1


def check(root, binary):
    """Run only the formatter and checker, each example in its own project."""
    checked = 0
    errors = 0
    for top in ("spec", "examples"):
        for path in sorted((root / top).rglob("*.md")):
            for start, source, whole in blocks(path):
                if not whole:
                    continue
                checked += 1
                with tempfile.TemporaryDirectory() as folder:
                    Path(folder, "main.rcl").write_text(source, encoding="utf-8")
                    for command in (["fmt", "--check"], ["check"]):
                        run = subprocess.run([binary, *command, "main.rcl"], cwd=folder,
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                        if run.returncode:
                            print(f"{path}:{start}: runcil {' '.join(command)} failed", file=sys.stderr)
                            print(run.stdout, file=sys.stderr)
                            errors += 1
    print(f"{checked} complete examples checked, {errors} errors")
    if not checked:
        raise ValueError("no complete examples found")
    return int(errors != 0)


def self_test():
    """A fragment, a nested fence, a complete example and a missing end."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "examples.md")
        path.write_text("```rcl\n(\n```\n````text\n```rcl file\n(\n```\n````\n"
                        "  ```rcl file  \n  message \"ready\"\n  ```\n"
                        "~~~rcl file\nmessage \"ok\"\n~~~\n", encoding="utf-8")
        assert list(blocks(path)) == [(1, "(\n", False), (9, 'message "ready"\n', True),
                                     (12, 'message "ok"\n', True)]
        path.write_text("```rcl file\n(", encoding="utf-8")
        try:
            list(blocks(path))
        except ValueError as error:
            assert ":1: unclosed" in str(error)
        else:
            raise AssertionError("an unclosed example passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--runcil", type=Path)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    try:
        return check(args.root, args.runcil.resolve())
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
