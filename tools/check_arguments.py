#!/usr/bin/env python3
"""Check command-line cases on source files and compiled programs.

Usage: check_arguments.py --self-test
       check_arguments.py --runcil PATH [root]

This command runs scenarios. Use trusted cases and a trusted full installation
in a disposable environment. Offline mode only prevents toolchain downloads.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from check_cases import relative_path, stage_cases, value_errors
from check_reports import unique_object


def json_value(value):
    """Translate the values of section 16 of values.md to program output."""
    if isinstance(value, list):
        return [json_value(v) for v in value]
    if not isinstance(value, dict):
        return value
    if not all(isinstance(k, str) for k in value):
        raise ValueError("expected string keys")
    if len(value) == 1:
        key, payload = next(iter(value.items()))
        if key == "$map":
            if not isinstance(payload, dict) or not all(isinstance(k, str) for k in payload):
                raise ValueError("expected map entries with string keys")
            return {k: json_value(v) for k, v in payload.items()}
        if key in ("$bytes", "$duration", "$datetime"):
            return payload
        if key in ("$int", "$float"):
            if not isinstance(payload, str):
                raise ValueError(f"{key} needs a string")
            return int(payload) if key == "$int" else float(payload)
        if key.startswith("$") and not key.startswith("$$"):
            raise ValueError(f"unsupported command-line value {key}")
    return {k[1:] if k.startswith("$$") else k: json_value(v) for k, v in value.items()}


def same(actual, expected):
    # JSON distinguishes true, 1, 1.0 and "1".
    return (json.dumps(actual, sort_keys=True, allow_nan=False)
            == json.dumps(json_value(expected), sort_keys=True, allow_nan=False))


def invalid_number(text):
    raise ValueError(f"{text} is not a JSON number")


def compare(case, result, schema):
    status = case.get("status", 0)
    if result.returncode != status:
        return f"expected status {status}, got {result.returncode}"
    if result.stderr.startswith(b"runcil: unknown command"):
        return "missing CLI command"
    if "stdout" in case and result.stdout != case["stdout"].encode():
        return "stdout differs"
    if "error" in case:
        error = case["error"]
        text = result.stderr.decode()
        first = re.search(r"(?<!\S)main\.rcl:(\d+:\d+): (RCL\d{4}):", text)
        if not first or first.groups() != (error["at"], error["code"]):
            return "the diagnostic or its position differs"
        if "leftOut" in error:
            positions = re.findall(r"(?<!\S)main\.rcl:(\d+:\d+)", text[first.end():].split("\n")[0])
            if error["leftOut"] not in positions:
                return "missing the position of the step left out"
    if "args" not in case and "description" not in case:
        return None
    if not result.stdout.endswith(b"\n") or result.stdout.count(b"\n") != 1:
        return "expected one line of JSON"
    data = json.loads(result.stdout.decode(), object_pairs_hook=unique_object,
                      parse_constant=invalid_number)
    if not isinstance(data, dict):
        return "expected a JSON object"
    if "args" in case:
        errors = value_errors(case["args"], "args")
        if errors:
            return errors[0]
        if not same(data, case["args"]):
            return "the bound arguments differ"
    else:
        if not schema.is_valid(data):
            return "invalid program description"
        for key, value in case["description"].items():
            if key not in data or not same(data[key], value):
                return f"the description differs at {key}"


def project(case):
    files = {"main.rcl": case["source"] + "\noutput: args\n"}
    for kind in ("argsFile", "inventory"):
        if kind in case:
            name = case[kind]["name"]
            if not relative_path(name) or name in files:
                raise ValueError(f"invalid or repeated name for {kind}")
            files[name] = case[kind]["text"]
    for i, arg in enumerate(case["argv"]):
        option, equals, path = arg.partition("=")
        if option in ("--args-file", "--inventory", "--history"):
            if not equals and i + 1 < len(case["argv"]):
                path = case["argv"][i + 1]
            if path and not relative_path(path):
                raise ValueError(f"{option} needs a project path")
    return files


def invoke(command, case, built):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "project"
        root.mkdir()
        for name, text in project(case).items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())
        env = {"HOME": work, "PATH": os.defpath, "RUNCIL_OFFLINE": "1", "RUNCIL_HISTORY": "off"}

        def run(args):
            return subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=60)

        options = ["--link", "objects", "--project-root", "."]
        if not built:
            return run([command, "run", *options, "main.rcl", *case["argv"]]), False
        program = Path(work) / "program"
        build = run([command, "build", *options, "-o", program, "main.rcl"])
        if build.returncode:
            if program.exists() or program.is_symlink():
                raise ValueError("the failed build left a program")
            return build, True
        return run([program, *case["argv"]]), False


def unbound_session(case, source, build):
    """An entry that needs a session cannot produce a program in 0.1."""
    match = re.fullmatch(rb"runcil: main\.rcl: the scenario requires the session (\w+), "
                         rb"which nothing binds\n", build.stderr)
    return (match is not None and build.stderr == source.stderr
            and build.returncode == source.returncode == case.get("status") == 2
            and not source.stdout and not build.stdout
            and re.search(rf"^session {re.escape(match[1].decode())}:", case["source"], re.M) is not None)


def check(root, command):
    path = root / "spec/program/description.schema.json"
    schema = Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))
    count = refused = failed = 0
    for label, case in stage_cases(root, "tool"):
        count += 1
        try:
            source, _ = invoke(command, case, False)
            issue = compare(case, source, schema)
            if issue:
                print(f"{label} (run): {issue}", file=sys.stderr)
                failed += 1
            result, stopped = invoke(command, case, True)
            if stopped and unbound_session(case, source, result):
                print(f"{label}: build refused the required session")
                refused += 1
                continue
            issue = "build failed" if stopped else compare(case, result, schema)
            if issue:
                print(f"{label} (program): {issue}", file=sys.stderr)
                failed += 1
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            raise ValueError(f"{label}: {error}") from error
    if not count:
        raise ValueError("no tool cases")
    print(f"Checked {count} tool cases, {refused} expected build refusals, {failed} mismatches.")
    return int(failed != 0)


def self_test():
    def reply(status, out=b"", err=b""):
        return subprocess.CompletedProcess([], status, out, err)

    args = {"args": {"ports": [80], "labels": {"$map": {"$flag": True}}}}
    line = b'{"ports":[80],"labels":{"$flag":true}}\n'
    assert not compare(args, reply(0, line), None)
    for wrong in (line + line, line.replace(b"true", b"1"), line.replace(b"80", b'"80"')):
        assert compare(args, reply(0, wrong), None)
    assert same([42, 0.1, "YQ=="], [{"$int": "42"}, {"$float": "0.1"}, {"$bytes": "YQ=="}])
    assert same({"$k": False}, {"$$k": False})
    schema = Draft202012Validator({"type": "object", "required": ["program"]})
    doc = {"status": 0, "description": {"version": 1}}
    assert not compare(doc, reply(0, b'{"program":{},"version":1}\n'), schema)
    assert compare(doc, reply(0, b'{"version":1}\n'), schema)
    assert compare(doc, reply(0, b'{"program":{},"version":true}\n'), schema)
    for bad in (b'{"version":1,"program":{},"bad":NaN}\n',
                b'{"version":0,"version":1,"program":{}}\n'):
        try:
            compare(doc, reply(0, bad), schema)
        except ValueError:
            continue
        raise AssertionError(bad)
    assert compare({"status": 0, "stdout": "a\n"}, reply(0, b"a"), None)
    diag = {"status": 2, "error": {"code": "RCL2012", "at": "3:1", "leftOut": "1:1"}}
    text = b"main.rcl:3:1: RCL2012: reference to main.rcl:1:1\n"
    assert not compare(diag, reply(2, err=text), None)
    for wrong in (text.replace(b"2012", b"2013"), text.replace(b"3:1", b"3:10"),
                  text.replace(b"1:1", b"1:11"), text.replace(b"main.rcl", b"domain.rcl")):
        assert compare(diag, reply(2, err=wrong), None)
    session = {"source": "session web: host\n", "status": 2, "argv": []}
    stopped = reply(2, err=b"runcil: main.rcl: the scenario requires the session web, which nothing binds\n")
    assert unbound_session(session, stopped, stopped)
    assert not unbound_session(session, stopped, reply(2, err=b"another error"))
    assert not unbound_session({**session, "source": ""}, stopped, stopped)
    for case in ({"argv": ["--history", "../out"]}, {"argv": ["--args-file=/input"]},
                 {"argsFile": {"name": "main.rcl", "text": ""}}):
        try:
            project({**session, **case})
        except ValueError:
            continue
        raise AssertionError(case)
    print("The argument checker passed its self-test")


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
