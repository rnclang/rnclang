#!/usr/bin/env python3
"""Check the syntax cases with a built Runcil command.

Usage: check_syntax.py --self-test
       check_syntax.py --runcil PATH [root]
"""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from check_cases import check_documents
from check_yaml import load


def syntax_cases(root):
    """Use the same case and diagnostic checks as check_cases.py."""
    codes = set(load(root / "spec" / "diagnostics.yaml")[0])
    directory = root / "conformance" / "syntax"
    paths = sorted(directory.glob("*.yaml"))
    if not paths:
        raise ValueError(f"{directory}: no syntax cases")
    for path in paths:
        docs = load(path)
        errors = check_documents(docs, "syntax", codes)
        if errors:
            raise ValueError(f"{path.name}: {errors[0]}")
        for case in docs[0]["cases"]:
            yield f"{path.name}: {case['name']}", case


def compare(case, run):
    """Return the first difference. Keep the line endings of both streams."""
    first = run(case["source"].encode())
    if "error" in case:
        error = case["error"]
        # The suite specifies the first error only. Its text can change.
        prefix = f"<stdin>:{error['at']}: error {error['code']}:".encode()
        if first.returncode != 3 or first.stdout or not first.stderr.startswith(prefix):
            return (f"expected status 3, empty stdout and {prefix!r}, "
                    f"got {first.returncode}, {first.stdout[:80]!r} and {first.stderr[:100]!r}")
        return None

    if first.returncode or first.stderr:
        return f"expected acceptance, got status {first.returncode} and {first.stderr[:100]!r}"
    if "formatted" in case and first.stdout != case["formatted"].encode():
        return "the canonical text differs"
    second = run(first.stdout)
    if second.returncode or second.stderr or second.stdout != first.stdout:
        return "a second format failed or changed the text"
    return None


def check(root, command):
    total = failed = 0
    with tempfile.TemporaryDirectory() as work:
        def run(source):
            return subprocess.run([command, "fmt", "-"], cwd=work, input=source,
                                  capture_output=True, timeout=30)

        for label, case in syntax_cases(root):
            total += 1
            try:
                issue = compare(case, run)
            except (OSError, subprocess.TimeoutExpired) as error:
                raise ValueError(f"{label}: {error}") from error
            if issue:
                print(f"{label}: {issue}", file=sys.stderr)
                failed += 1
    print(f"Checked {total} syntax cases, {failed} failed")
    return int(failed != 0)


def self_test():
    """Exercise the comparisons without installing the command."""
    source = {"source": "message 1\r\n"}
    expected = {**source, "formatted": "message 1\n"}
    correct = subprocess.CompletedProcess([], 0, b"message 1\n", b"")
    changed = subprocess.CompletedProcess([], 0, b"message 2\n", b"")
    inputs = []

    def format_once(text):
        inputs.append(text)
        return correct

    assert compare(expected, format_once) is None
    assert inputs == [b"message 1\r\n", b"message 1\n"]
    assert compare(expected, lambda _: changed)
    replies = iter([correct, changed])
    assert compare(source, lambda _: next(replies))
    rejected = {"source": "\x00", "error": {"code": "RCL1001", "at": "1:1"}}
    line = b"<stdin>:1:1: error RCL1001: invalid character\n"
    later = b"<stdin>:2:2: error RCL1101: another error\n"

    def report(stderr, status=3, stdout=b""):
        return lambda _: subprocess.CompletedProcess([], status, stdout, stderr)

    assert compare(rejected, report(line + later)) is None
    assert compare(rejected, report(later + line))
    assert compare(rejected, report(line.replace(b"1:1", b"1:2")))
    assert compare(rejected, report(line.replace(b"RCL1001", b"RCL1101")))
    assert compare(rejected, report(line, status=1))
    assert compare(rejected, report(line, stdout=b"unexpected"))
    assert compare(rejected, lambda _: correct)
    assert compare(source, report(line))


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
            return 0
        return check(args.root, args.runcil.resolve())
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
