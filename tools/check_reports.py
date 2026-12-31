#!/usr/bin/env python3
"""Check CLI reports against the cases of the specification.

Usage: check_reports.py --self-test
       check_reports.py --runcil PATH [--with-tests] [root]
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from check_cases import RECORD_FILE, relative_path, stage_cases


def invoke(command, case, args):
    """Keep the caller's project, settings and run records out of the case."""
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "project"
        root.mkdir()
        files = {root / name: text.encode() for name, text in case["files"].items()}
        for path, data in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        paths = set(root.rglob("*"))
        env = {"HOME": work, "RUNCIL_OFFLINE": "1",
               "RUNCIL_HISTORY": "records" if args[0] == "history" else "off"}

        def execute(options):
            return subprocess.run([command, *options], env=env, cwd=root, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=30)

        result = execute(args)
        if args[0] in ("doc", "check", "test", "lint", "run"):
            if (root.is_symlink() or not root.is_dir() or paths != set(root.rglob("*"))
                    or any(p.is_symlink() for p in paths)
                    or any(not p.is_file() or p.read_bytes() != data for p, data in files.items())):
                raise ValueError(f"{args[0]} changed the project")
        if args[0] == "convert" and result.returncode == case["status"]:
            check_output(root / "out", result.returncode, execute)
        return result


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def first_error(error, stderr):
    prefix = f"{error.get('file', 'main.rcl')}:{error['at']}: error {error['code']}:"
    line = next((s for s in stderr.splitlines() if b": error RCL" in s), b"")
    if not line.startswith(prefix.encode()):
        return f"expected the first diagnostic at {prefix}"


def document(case, run):
    args = ["doc", "--format", "json", "--project-root", "."]
    if case["showDefaults"]:
        args.append("--show-defaults")
    paths = ["./" + p if p.startswith("-") else p for p in case["paths"]]
    first = run(args + paths)
    second = run(args + (paths[::-1] if case["status"] == 0 else paths))
    if first.stdout != second.stdout:
        return "document bytes differ between projects"
    for result in (first, second):
        if result.returncode != case["status"]:
            return f"expected status {case['status']}, got {result.returncode}"
        if result.returncode and result.stdout:
            return "the failed command wrote a document"
        if "error" in case:
            issue = first_error(case["error"], result.stderr)
            if issue:
                return issue
    if case["status"]:
        return None

    try:
        actual = json.loads(first.stdout.decode(), object_pairs_hook=unique_object)
    except ValueError:
        return "invalid JSON document"
    if not isinstance(actual, dict) or not isinstance(actual.get("entries"), list):
        return "expected a document with entries"
    for entry in actual["entries"]:
        if not isinstance(entry, dict):
            return "expected an entry object"
        if "usage" in entry:
            if not isinstance(entry["usage"], str) or not entry["usage"]:
                return "expected nonempty usage text"
            entry["usage"] = True
    # In Python, True equals 1. Compare JSON to preserve the field types.
    if json.dumps(actual, sort_keys=True) != json.dumps(case["document"], sort_keys=True):
        return "the document differs from the case"


def history(case, run):
    args = case["argv"]
    for i, arg in enumerate(args):
        if arg == "--history" or arg.startswith("--history="):
            path = arg.partition("=")[2]
            if arg == "--history" and i + 1 < len(args):
                path = args[i + 1]
            if path and path != "." and not relative_path(path):
                return "the history path must stay in the project"
    result = run(["history", *args])
    if result.returncode != case["status"]:
        return f"expected status {case['status']}, got {result.returncode}"
    if result.returncode:
        return None
    # A case can give a record the wrong file name, or a broken record
    # the right one. Check the ID in the first line and the file name.
    ids = set()
    for name, contents in case["files"].items():
        match = RECORD_FILE.search(name)
        if match:
            ids.add(match[1])
        try:
            start = json.loads(contents.partition("\n")[0])
        except ValueError:
            start = None
        if (isinstance(start, dict) and start.get("record") == "start"
                and isinstance(start.get("id"), str) and start["id"]):
            ids.add(start["id"])
        elif not match and name.endswith(".jsonl"):
            ids.add(Path(name).stem)
    text = result.stdout.decode()
    found = [(m.start(), name) for name in ids
             if (m := re.search(r"(?<![a-z0-9-])" + re.escape(name) + r"(?![a-z0-9-])", text))]
    if [name for _, name in sorted(found)] != case["runs"]:
        return "the selected runs or their order differ"
    if any(item not in text for item in case.get("shows", [])):
        return "a required text is missing"


def check_output(out, status, run):
    """Check all generated modules together while the project still exists."""
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise ValueError("expected an output directory")
    if status != 2 and not out.is_dir():
        raise ValueError("convert did not create its output directory")
    files = []
    for path in out.rglob("*"):
        if path.is_symlink():
            raise ValueError("convert wrote a symbolic link")
        if path.is_dir():
            continue
        if status == 2:
            raise ValueError("the command error left an output file")
        if not path.is_file():
            raise ValueError("expected a regular output file")
        files.append(path.relative_to(out.parent))
    if status == 0 and not files:
        raise ValueError("a successful conversion produced no files")
    # An inventory can be the only result.
    modules = sorted(path for path in files if path.suffix == ".rcl")
    if modules:
        for args in (["check", "--os=linux"], ["fmt", "--check"]):
            if run(args + modules).returncode:
                raise ValueError(f"generated files failed {' '.join(args)}")


def convert(case, run):
    # A path starting with a dash still names a file.
    def path(name):
        return "./" + name if name.startswith("-") else name

    options = []
    if "roleDirs" in case or "collections" in case:
        options.extend(["--project-root", "."])
    for key, option in (("roleDirs", "--role-dir"), ("collections", "--collection")):
        for directory in case.get(key, []):
            options.extend([option, path(directory)])
    if "check" in case:
        result = run(["check", "--os=linux", *options, path(case["check"])])
    else:
        result = run(["convert", *options, *map(path, case["paths"]), "-o", "out"])
    if result.returncode != case["status"]:
        return f"expected status {case['status']}, got {result.returncode}"
    if result.returncode == 2:
        return None

    # Compare places with their multiplicity. A note or a reason can change.
    stderr = result.stderr.decode()
    if "check" in case:
        errors = re.findall(r"^([^:\r\n]+:\d+:\d+): error (RCL\d+):", stderr, re.MULTILINE)
        if sorted(f"{code} {place}" for place, code in errors) != sorted(case.get("errors", [])):
            return "the diagnostic codes or their positions differ"
    else:
        reports = re.findall(r"^([^:\r\n]+:\d+): not converted: ", stderr, re.MULTILINE)
        if sorted(reports) != sorted(case["reported"]):
            return "the places in the conversion report differ"


def test_name(quoted):
    """Read the escapes in a test name printed by the runtime."""
    simple = {"n": "\n", "r": "\r", "t": "\t", "0": "\0", '"': '"', "\\": "\\"}

    def decode(match):
        escape = match[1]
        if escape.startswith("u{"):
            return chr(int(escape[2:-1], 16))
        if escape not in simple:
            raise ValueError("unexpected escape in a test name")
        return simple[escape]

    return re.sub(r"\\(u\{[0-9a-f]{1,6}\}|.)", decode, quoted[1:-1])


def template_tests(case, run):
    paths = ["./" + p if p.startswith("-") else p for p in case["paths"]]
    result = run(["test", "--project-root", ".", *paths])
    if result.returncode != case["status"] or result.stdout:
        return f"expected status {case['status']} and empty stdout, got status {result.returncode}"
    lines = result.stderr.decode().split("\n")
    if any(line.startswith("runcil: unknown command") for line in lines):
        return "the CLI has no test command"
    if result.returncode == 2 and not any(
            line.startswith(f"runcil: {path}:") for path in paths for line in lines):
        return "expected a diagnostic for a selected path"
    if "error" in case:
        issue = first_error(case["error"], result.stderr)
        if issue:
            return issue
    want = [(t["file"], t["at"], t["name"]) for t in case["failed"]]
    got = []
    for line in lines:
        if ": test " not in line or not line.endswith(" failed"):
            continue
        match = re.fullmatch(r'(.+):(\d+:\d+): test ("(?:[^"\\]|\\.)*") failed', line)
        if not match:
            return "invalid test failure"
        got.append((match[1], match[2], test_name(match[3])))
    if sorted(want) != sorted(got):
        return f"expected failed tests {want!r}, got {got!r}"


def check(root, command, with_tests=False):
    stages = [("doc", document), ("history", history), ("convert", convert)]
    if with_tests:
        stages.append(("test", template_tests))
    failed = 0
    for stage, compare in stages:
        count = 0
        for label, case in stage_cases(root, stage):
            count += 1
            try:
                issue = compare(case, lambda args: invoke(command, case, args))
            except subprocess.TimeoutExpired:
                issue = "command timed out"
            except (OSError, ValueError) as error:
                raise ValueError(f"{label}: {error}") from error
            if issue:
                print(f"{label}: {issue}", file=sys.stderr)
                failed += 1
        print(f"Checked {count} {stage} cases")
    return int(failed != 0)


def self_test():
    def reply(data, status=0, stderr=b""):
        return subprocess.CompletedProcess([], status, data, stderr)

    doc = {"showDefaults": True, "paths": ["b.rcl", "a.rcl"], "status": 0,
           "document": {"version": 1, "entries": [{"usage": True}]}}
    data = b'{"entries":[{"usage":"a"}],"version":1}\n'
    assert document(doc, lambda _: reply(data)) is None
    for bad in (b"{}", data.replace(b'"a"', b'""'), data.replace(b'"a"', b'true'),
                data.replace(b':1', b':true'), data.replace(b':1', b':1,"extra":1'),
                data.replace(b':1', b':1,"version":1')):
        assert document(doc, lambda _: reply(bad))
    answers = iter([reply(data), reply(b" " + data)])
    assert document(doc, lambda _: next(answers))
    failed = {**doc, "status": 3, "error": {"code": "RCL2101", "at": "1:8"}}
    line = b"main.rcl:1:8: error RCL2101: missing import\n"
    assert document(failed, lambda _: reply(b"", 3, line)) is None
    assert document(failed, lambda _: reply(data, 3, line))
    assert document(failed, lambda _: reply(b"", 3, line.replace(b"1:8", b"1:9") + line))

    case = {"status": 1, "paths": [], "failed": [
        {"file": "a.rcl", "at": "3:1", "name": 'a "test"'},
        {"file": "b.rcl", "at": "3:1", "name": "b\n\u0301"},
    ]}
    one = b'a.rcl:3:1: test "a \\"test\\"" failed\n'
    two = b'b.rcl:3:1: test "b\\n\\u{301}" failed\n'
    assert template_tests(case, lambda _: reply(b"", 1, two + one)) is None
    for report in (one, one + one, one + two + one, one + two.replace(b"3:1", b"4:1"),
                   one + two.replace(b"b.rcl", b"a.rcl"), two + one.replace(b"a ", b"an ")):
        assert template_tests(case, lambda _: reply(b"", 1, report))
    assert template_tests(case, lambda _: reply(b"x", 1, one + two))
    assert template_tests(case, lambda _: reply(b"", 0, one + two))
    missing = {"status": 2, "paths": ["empty.rcl"], "failed": []}
    assert template_tests(missing, lambda _: reply(b"", 2, b"runcil: empty.rcl: missing")) is None
    assert template_tests(missing, lambda _: reply(b"", 2, b"runcil: unknown command test"))
    broken = {**missing, "status": 3, "error": {"code": "RCL2101", "at": "1:8"}}
    assert template_tests(broken, lambda _: reply(b"", 3, line)) is None
    assert template_tests(broken, lambda _: reply(b"", 3, line.replace(b"1:8", b"2:8") + line))

    records = {f"records/20261221T080000Z-{name}.jsonl": "" for name in ("one", "two", "other")}
    case = {"files": records, "status": 0, "argv": [], "runs": ["one", "two"], "shows": ["ok"]}
    records["records/invalid-run-tue.jsonl"] = '{"record":"start","id":"run-tue"}\n{}\n'
    assert history(case, lambda _: reply(b"ok one two")) is None
    for bad in (b"ok two one", b"one two", b"ok one two other", b"ok one-two", b"ok one two run-tue"):
        assert history(case, lambda _: reply(bad))
    assert history(case, lambda _: reply(b"ok one two", 2))
    assert history({**case, "argv": ["--history=../outside"]}, lambda _: reply(b"ok one two"))
    assert history({**case, "argv": ["--history", "/outside"]}, lambda _: reply(b"ok one two"))

    # The CLI runner and the Rust harness pass project directories in order.
    calls = []

    def record(args):
        calls.append(args)
        return reply(b"", 2)

    roles = {"roleDirs": ["one", "two", "-three"], "status": 2}
    assert convert({**roles, "paths": ["site.yml", "-more.yml"]}, record) is None
    assert convert({**roles, "check": "-entry.rcl"}, record) is None
    assert convert({"paths": ["site.yml"], "status": 2}, record) is None
    assert convert({"check": "main.rcl", "status": 2}, record) is None
    options = ["--project-root", ".", "--role-dir", "one", "--role-dir", "two", "--role-dir", "./-three"]
    assert calls == [
        ["convert", *options, "site.yml", "./-more.yml", "-o", "out"],
        ["check", "--os=linux", *options, "./-entry.rcl"],
        ["convert", "site.yml", "-o", "out"],
        ["check", "--os=linux", "main.rcl"],
    ], calls
    calls.clear()
    both = {"roleDirs": ["one"], "collections": [".", "-two"], "status": 2}
    assert convert({**both, "check": "main.rcl"}, record) is None
    assert convert({"collections": ["."], "paths": ["site.yml"], "status": 2}, record) is None
    assert calls == [
        ["check", "--os=linux", "--project-root", ".", "--role-dir", "one", "--collection", ".",
         "--collection", "./-two", "main.rcl"],
        ["convert", "--project-root", ".", "--collection", ".", "site.yml", "-o", "out"],
    ], calls

    case = {"paths": ["site.yml"], "status": 1, "reported": ["site.yml:2", "site.yml:1"]}
    report = b"site.yml:1: not converted: a\nsite.yml:1: note: not converted: b\nsite.yml:2: not converted: c\n"
    assert convert(case, lambda _: reply(b"", 1, report)) is None
    assert convert(case, lambda _: reply(b"", 0, report))
    assert convert(case, lambda _: reply(b"", 1, report + report))
    case = {"check": "main.rcl", "status": 3, "errors": ["RCL2101 main.rcl:1:8"]}
    assert convert(case, lambda _: reply(b"", 3, line)) is None
    assert convert(case, lambda _: reply(b"", 3, line + line))
    assert convert(case, lambda _: reply(b"", 3, line.replace(b"1:8", b"2:8")))

    with tempfile.TemporaryDirectory() as work:
        out = Path(work) / "out"
        (out / "role").mkdir(parents=True)
        (out / "role/task.rcl").touch()
        (out / "site.rcl").touch()
        calls = []

        def run(args):
            calls.append(args)
            return reply(b"")

        check_output(out, 1, run)
        files = [Path("out/role/task.rcl"), Path("out/site.rcl")]
        assert calls == [["check", "--os=linux", *files], ["fmt", "--check", *files]]
        try:
            check_output(out, 2, run)
        except ValueError:
            pass
        else:
            raise AssertionError("an invalid command left files")
        check_output(out / "missing", 2, run)
        empty = out / "empty"
        empty.mkdir()
        try:
            check_output(empty, 0, run)
        except ValueError:
            pass
        else:
            raise AssertionError("a successful conversion wrote nothing")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--runcil", type=Path)
    parser.add_argument("--with-tests", action="store_true",
                        help="also build and run template tests with a full offline CLI")
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    if args.with_tests and not args.runcil:
        parser.error("--with-tests requires --runcil")
    try:
        if args.self_test:
            self_test()
            return 0
        return check(args.root, args.runcil.resolve(), args.with_tests)
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
