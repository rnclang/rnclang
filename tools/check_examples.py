#!/usr/bin/env python3
"""Check formatting in Runcil blocks and names in complete examples.

Usage: check_examples.py --self-test
       check_examples.py --runcil PATH [root]
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
DIAGNOSTIC = re.compile(r"^main\.rcl:(\d+:\d+): error (RCL\d+):", re.MULTILINE)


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


def cases(root, exceptions):
    """Each exception must belong to exactly one unchanged fragment."""
    pending = {}
    for row in exceptions:
        if not (isinstance(row, dict) and set(row) == {"file", "sha256", "reason", "expect"}
                and all(isinstance(row[k], str) for k in ("file", "sha256", "reason"))):
            raise ValueError(f"invalid formatting exception: {row!r}")
        key = row["file"], row["sha256"]
        expected = row["expect"]
        if expected != "reformat" and not (
            isinstance(expected, list) and expected
            and all(isinstance(d, str) and re.fullmatch(r"\d+:\d+ RCL\d{4}", d) for d in expected)
        ):
            raise ValueError(f"{key}: invalid expectation")
        if key in pending or not row["reason"].strip():
            raise ValueError(f"{key}: duplicate or unexplained exception")
        pending[key] = expected

    used = set()
    for top in ("spec", "examples"):
        for path in sorted((root / top).rglob("*.md")):
            for start, source, whole in blocks(path):
                key = path.relative_to(root).as_posix(), hashlib.sha256(source.encode()).hexdigest()
                if key in used or (whole and key in pending):
                    raise ValueError(f"{path}:{start}: exception reused or applied to a complete file")
                if key in pending:
                    used.add(key)
                yield path, start, source, whole, pending.pop(key, None)
    if pending:
        raise ValueError(f"stale formatting exceptions: {list(pending)}")


def examples(root):
    manifest = root / "tools" / "example_formats.json"
    exceptions = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else []
    if not isinstance(exceptions, list):
        raise ValueError(f"{manifest}: expected a list of exceptions")
    return cases(root, exceptions)


def matches(status, output, expected):
    """Match the exit status and all diagnostic positions and codes."""
    if expected is None:
        return status == 0
    if expected == "reformat":
        return status == 1 and output.splitlines() == ["main.rcl"]
    return status == 3 and [f"{pos} {code}" for pos, code in DIAGNOSTIC.findall(output)] == expected


def check(root, binary):
    """Run only the formatter and checker, each example in its own project."""
    formatted = checked = errors = 0
    for path, start, source, whole, expected in examples(root):
        formatted += 1
        commands = [(["fmt", "--check"], expected)]
        if whole:
            checked += 1
            commands.append((["check"], None))
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "main.rcl").write_text(source, encoding="utf-8")
            for command, want in commands:
                run = subprocess.run([binary, *command, "main.rcl"], cwd=folder,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                if not matches(run.returncode, run.stdout, want):
                    print(f"{path}:{start}: runcil {' '.join(command)} expected {want or 'success'}, "
                          f"got exit {run.returncode}", file=sys.stderr)
                    print(run.stdout, file=sys.stderr)
                    errors += 1
    print(f"{formatted} formatting checks, {checked} complete examples checked, {errors} errors")
    if not checked:
        raise ValueError("no complete examples found")
    return int(errors != 0)


def self_test():
    """Fences, exact exceptions and unexpected CLI results."""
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

        root = Path(folder)
        (root / "spec").mkdir()
        path = root / "spec" / "test.md"
        fragment = "```rcl\nmessage   1\n```\n"
        row = dict(file="spec/test.md", reason="input before formatting",
                   sha256=hashlib.sha256(b"message   1\n").hexdigest(), expect="reformat")
        path.write_text("\n" + fragment, encoding="utf-8")
        assert list(cases(root, [row])) == [(path, 2, "message   1\n", False, "reformat")]
        for text, rows in (
            (fragment.replace("1", "2"), [row]),
            (fragment.replace("rcl", "rcl file"), [row]),
            (fragment * 2, [row]),
            (fragment, [row, row]),
            (fragment, [dict(row, reason="")]),
            (fragment, [dict(row, expect="skip")]),
        ):
            path.write_text(text, encoding="utf-8")
            try:
                list(cases(root, rows))
            except ValueError:
                continue
            raise AssertionError("a stale or invalid formatting exception passed")

    diagnostic = "main.rcl:1:9: error RCL1101: example\n"
    expected = ["1:9 RCL1101"]
    assert matches(3, diagnostic, expected)
    assert not matches(3, diagnostic * 2, expected)
    assert not matches(3, diagnostic, ["1:8 RCL1101"])
    assert not matches(3, diagnostic, ["1:9 RCL1201"])
    assert not matches(0, "", expected)
    assert matches(1, "main.rcl\n", "reformat")
    assert not matches(1, "main.rcl\n", None)
    assert not matches(0, "", "reformat")
    assert not matches(3, diagnostic, "reformat")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--runcil", type=Path)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
            # CI can reject stale exceptions before the CLI is released.
            list(examples(args.root))
            return 0
        return check(args.root, args.runcil.resolve())
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
