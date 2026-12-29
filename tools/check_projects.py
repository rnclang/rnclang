#!/usr/bin/env python3
"""Compare check cases that a standalone Runcil command can read.

Usage: check_projects.py --self-test
       check_projects.py --runcil PATH [--expected-failures FILE] [root]
"""

import argparse
import contextlib
import io
import re
import subprocess
import sys
from pathlib import Path

import yaml

from check_cases import STAGES, relative_path, stage_cases
from check_reports import invoke


# The CLI cannot inject another version, contract, standard package or profile.
FIXTURES = {"tool", "contracts", "std", "profile", "profiles"}
# Until package imports are implemented, the CLI rejects the import itself.
PACKAGE_ERROR = b"main.rcl:1:8: error RCL2104:"


def expected_failures(lines):
    """Read the CLI's conformance list. Only named package cases can differ."""
    pending = set()
    for number, line in enumerate(lines, 1):
        if not line or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) != 3:
            raise ValueError(f"line {number}: expected a stage/file, a name and an issue")
        path, name, issue = fields
        stage, _, file = path.partition("/")
        if (stage not in STAGES or not re.fullmatch(r"[^/\\]+\.yaml", file)
                or file == "slice1.yaml" or not name.strip()
                or not re.fullmatch(r"rnclang/[\w.-]+#[1-9][0-9]*", issue)):
            raise ValueError(f"line {number}: invalid expected failure")
        if stage != "check":
            continue
        label = f"{file}: {name}"
        if file != "packages.yaml" or label in pending:
            raise ValueError(f"line {number}: unexpected or repeated entry for {label}")
        pending.add(label)
    return pending


def project(case):
    files = case["files"] if "files" in case else {"main.rcl": case["source"]}
    if (not isinstance(files, dict) or "main.rcl" not in files
            or any(not relative_path(name) or not isinstance(text, str)
                   for name, text in files.items())):
        raise ValueError("expected main.rcl and project files with relative paths and text")
    return {"files": files}


def compare(case, result, listed):
    """A listed case must still have the known error at the import."""
    if result.stdout:
        return "check wrote to stdout"
    error = case.get("error")
    if error:
        prefix = f"{error.get('file', 'main.rcl')}:{error['at']}: error {error['code']}:".encode()
        matches = result.returncode == 3 and result.stderr.startswith(prefix)
    else:
        matches = result.returncode == 0 and not result.stderr
    if matches:
        return "the listed case passed" if listed else None
    if listed and result.returncode == 3 and result.stderr.startswith(PACKAGE_ERROR):
        return None
    want = PACKAGE_ERROR if listed else prefix if error else b"acceptance"
    return f"expected {want!r}, got status {result.returncode} and {result.stderr[:100]!r}"


def check(cases, pending, run):
    checked = fixtures = known = failed = 0
    for label, case in cases:
        if FIXTURES.intersection(case):
            fixtures += 1
            continue
        target = case.get("target", {"os": "linux", "arch": "amd64"})
        args = ["check", "--target", f"{target['os']}/{target['arch']}",
                "--project-root", ".", "main.rcl"]
        checked += 1
        listed = label in pending
        pending.discard(label)
        try:
            result = run(project(case), args)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            raise ValueError(f"{label}: {error}") from error
        issue = compare(case, result, listed)
        if issue:
            print(f"{label}: {issue}", file=sys.stderr)
            failed += 1
        elif listed:
            known += 1
    for label in sorted(pending):
        print(f"{label}: the listed case did not run", file=sys.stderr)
    print(f"Checked {checked} projects, {checked - known - failed} matched, "
          f"{known} expected failures, {failed} unexpected results. "
          f"Another {fixtures} cases require fixtures.")
    if not checked:
        raise ValueError("no projects were checked")
    return int(bool(failed or pending))


def self_test():
    line = "check/packages.yaml\timport from a directory\trnclang/runcil#43"
    assert expected_failures([line]) == {"packages.yaml: import from a directory"}
    for rows in ([line, line], [line.replace("packages", "slice1")], ["bad"], [line + "\t"]):
        try:
            expected_failures(rows)
        except ValueError:
            continue
        raise AssertionError(rows)
    for files in ({"other.rcl": ""}, {"main.rcl": "", "../outside": ""}):
        try:
            project({"files": files})
        except ValueError:
            continue
        raise AssertionError(files)
    assert project({"source": "a"}) == {"files": {"main.rcl": "a"}}

    def result(status, err=b"", out=b""):
        return subprocess.CompletedProcess([], status, stdout=out, stderr=err)

    good = {"ok": True}
    bad = {"error": {"file": "lib.rcl", "at": "3:6", "code": "RCL2002"}}
    error = b"lib.rcl:3:6: error RCL2002: unknown name\n"
    assert not compare(good, result(0), False)
    assert not compare(bad, result(3, error), False)
    assert compare(bad, result(3, b"other.rcl:3:6: error RCL2002:\n" + error), False)
    assert compare(bad, result(3, error.replace(b"3:6", b"3:7")), False)
    assert compare(bad, result(3, error.replace(b"2002", b"2003")), False)
    assert compare(good, result(3, PACKAGE_ERROR), False)
    assert not compare(good, result(3, PACKAGE_ERROR), True)
    for run in (result(0), result(3), result(3, error), result(1, PACKAGE_ERROR),
                result(3, PACKAGE_ERROR, b"output")):
        assert compare(good, run, True)

    label = "packages.yaml: import from a directory"
    cases = [(label, {**good, "source": "a"}), ("skip", {"tool": "1"})]

    def known(project, args):
        assert project == {"files": {"main.rcl": "a"}}
        assert args == ["check", "--target", "linux/amd64", "--project-root", ".", "main.rcl"]
        return result(3, PACKAGE_ERROR)

    def timeout(project, args):
        raise subprocess.TimeoutExpired(args, 30)

    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        pending = {label}
        assert check(cases, pending, known) == 0 and not pending
        assert check(cases, {label, "removed"}, known) == 1
        assert check(cases, set(), known) == 1
        try:
            check(cases, set(), timeout)
        except ValueError as error:
            assert label in str(error) and isinstance(error.__cause__, subprocess.TimeoutExpired)
        else:
            raise AssertionError("a timeout went unnoticed")
    assert "removed: the listed case did not run" in output.getvalue()
    print("The project checker passed its self-test")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--runcil", type=Path)
    parser.add_argument("--expected-failures", type=Path)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        if args.self_test:
            self_test()
            return 0
        lines = args.expected_failures.read_text(encoding="utf-8").splitlines() if args.expected_failures else []
        command = args.runcil.resolve()
        return check(stage_cases(args.root, "check"), expected_failures(lines),
                     lambda case, args: invoke(command, case, args))
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
