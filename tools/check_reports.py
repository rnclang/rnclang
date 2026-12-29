#!/usr/bin/env python3
"""Check doc and history against the cases of the specification.

Usage: check_reports.py --self-test
       check_reports.py --runcil PATH [root]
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
        result = subprocess.run([command, *args], env=env, cwd=root, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=30)
        if args[0] == "doc":
            if (root.is_symlink() or not root.is_dir() or paths != set(root.rglob("*"))
                    or any(p.is_symlink() for p in paths)
                    or any(not p.is_file() or p.read_bytes() != data for p, data in files.items())):
                raise ValueError("doc changed the project")
        return result


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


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
            error = case["error"]
            prefix = f"{error.get('file', 'main.rcl')}:{error['at']}: error {error['code']}:"
            line = next((s for s in result.stderr.splitlines() if b": error RCL" in s), b"")
            if not line.startswith(prefix.encode()):
                return f"expected the first diagnostic at {prefix}"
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


def check(root, command):
    failed = 0
    for stage, compare in (("doc", document), ("history", history)):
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

    records = {f"records/20261221T080000Z-{name}.jsonl": "" for name in ("one", "two", "other")}
    case = {"files": records, "status": 0, "argv": [], "runs": ["one", "two"], "shows": ["ok"]}
    records["records/invalid-run-tue.jsonl"] = '{"record":"start","id":"run-tue"}\n{}\n'
    assert history(case, lambda _: reply(b"ok one two")) is None
    for bad in (b"ok two one", b"one two", b"ok one two other", b"ok one-two", b"ok one two run-tue"):
        assert history(case, lambda _: reply(bad))
    assert history(case, lambda _: reply(b"ok one two", 2))
    assert history({**case, "argv": ["--history=../outside"]}, lambda _: reply(b"ok one two"))
    assert history({**case, "argv": ["--history", "/outside"]}, lambda _: reply(b"ok one two"))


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
