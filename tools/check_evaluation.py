#!/usr/bin/env python3
"""Compare typed results and errors of the evaluate cases on this host.

Usage: check_evaluation.py --self-test
       check_evaluation.py --runcil PATH [root]

This command runs scenarios. Use trusted inputs and a full installation in
a disposable environment without a network. Offline mode only prevents
toolchain downloads.
"""

import argparse
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

import yaml

from check_arguments import invalid_number, json_value
from check_cases import parameters, stage_cases
from check_projects import project
from check_reports import invoke, unique_object


MISSING = {"$missing": True}
PARSERS = {"$bytes": "base64.decode", "$duration": "parse[duration]",
           "$datetime": "parse[datetime]"}


def host():
    arch = platform.machine().lower()
    return {"os": platform.system().lower(),
            "arch": {"x86_64": "amd64", "aarch64": "arm64"}.get(arch, arch)}


def quote(text):
    # JSON has two short escapes that a quoted string of the language lacks.
    return '"' + "".join({"\b": r"\u0008", "\f": r"\u000c", "$": "$$"}.get(
        char, json.dumps(char)[1:-1]) for char in text) + '"'


def dynamic(value, kind):
    """Write an argument of type any without turning a duration into text."""
    kind = kind.rstrip("?")
    if isinstance(value, list):
        inner = kind[5:-1] if kind.startswith("list[") else "any"
        return "[" + ", ".join(dynamic(v, inner) for v in value) + "]"
    if isinstance(value, str):
        return quote(value)
    if isinstance(value, dict):
        if set(value) == {"$map"}:
            inner = kind[4:-1] if kind.startswith("map[") else "any"
            fields = (f"{quote(k)}: {dynamic(v, inner)}" for k, v in value["$map"].items())
            return f"map[{inner}] {{" + ", ".join(fields) + "}"
        for key, parse in PARSERS.items():
            if set(value) == {key}:
                return f"{parse}({quote(value[key])})"
        if set(value) not in ({"$int"}, {"$float"}):
            raise ValueError("unexpected record in a dynamic argument")
    return json.dumps(json_value(value), allow_nan=False)


def needs_type(value):
    if isinstance(value, list):
        return any(map(needs_type, value))
    if isinstance(value, dict):
        if set(value) == {"$map"}:
            return any(map(needs_type, value["$map"].values()))
        return not PARSERS.keys().isdisjoint(value)
    return False


def prepare(case):
    files = project(case)["files"].copy()
    if {"driver.rcl", "arguments.json"} & files.keys():
        raise ValueError("the case already has a driver or argument file")
    args = case.get("args", {})
    supplied = json_value(args)
    typed = {}
    kinds = {}
    for _, name, rest in parameters(files["main.rcl"]):
        kind = re.match(r":\s*([^#=]+)", rest)
        if kind and re.search(r"\bany\b", kind[1]) and needs_type(args.get(name)):
            typed[name] = args[name]
            kinds[name] = "".join(kind[1].split())
    # An error in a default can precede the module call. A file with no
    # steps and no output cannot be invoked as a module at all.
    if case.get("output") == MISSING and typed:
        raise ValueError("the file has no scenario for the typed arguments")
    if ("error" in case and not typed) or case.get("output") == MISSING:
        files["arguments.json"] = json.dumps(supplied, allow_nan=False)
        return files, "main.rcl", {}
    lines = ['import "./main.rcl" as evaluated', ""]
    if args:
        # Args has no defaults. The original module applies its own defaults
        # only after it has received each explicitly typed value.
        supplied = {"supplied": supplied}
        lines.extend(["param supplied: evaluated.Args", "", "evaluated:", "    forward supplied"])
        for name, value in typed.items():
            lines.append(f"    {name}: {dynamic(value, kinds[name])}")
    else:
        lines.append("evaluated")
    files["arguments.json"] = json.dumps(supplied, allow_nan=False)
    files["driver.rcl"] = "\n".join(lines) + "\n"
    return files, "driver.rcl", typed


def normalized(value):
    """Compare equivalent number encodings even inside maps and records."""
    if isinstance(value, list):
        return list(map(normalized, value))
    if not isinstance(value, dict):
        return value
    if set(value) == {"$int"}:
        if not isinstance(value["$int"], str) or not re.fullmatch(r"-?[0-9]+", value["$int"]):
            raise ValueError("invalid integer")
        return int(value["$int"])
    if set(value) == {"$float"}:
        # Keep a marker so an integer with the same magnitude stays distinct.
        return {"$float": json_value(value)}
    if set(value) == {"$map"}:
        # Even a key named $int is data in this object.
        entries = value["$map"]
        if not isinstance(entries, dict):
            raise ValueError("invalid map")
        return {"$map": {k: normalized(v) for k, v in entries.items()}}
    return {k: normalized(v) for k, v in value.items()}


def equal(left, right):
    # The event stream preserves the markers of values.md, section 16.
    # Python equality alone would accept true in place of 1.
    return (json.dumps(normalized(left), sort_keys=True, allow_nan=False)
            == json.dumps(normalized(right), sort_keys=True, allow_nan=False))


def compare(case, typed, result):
    failure = case.get("error")
    status = 1 if failure else 0
    if result.returncode != status:
        return f"expected status {status}, got {result.returncode}: {result.stderr[:120]!r}"
    if result.stdout or not result.stderr.endswith(b"\n"):
        return "unexpected output or incomplete events"
    events = [json.loads(line.decode(), object_pairs_hook=unique_object,
                         parse_constant=invalid_number) for line in result.stderr.splitlines()]
    if any(not isinstance(e, dict) or type(e.get("version")) is not int
           or e["version"] != 1 for e in events):
        return "invalid event"
    end = events[-1]
    expected = "failed" if failure else "success"
    if end.get("event") != "end" or end.get("status") != expected:
        return f"expected an end event with status {expected}"
    if failure:
        error = end.get("error")
        at = failure.get("file", "main.rcl") + ":" + failure["at"]
        if (not isinstance(error, dict) or error.get("code") != failure["code"]
                or error.get("at") != at):
            return f"expected {failure['code']} at {at}"
    elif "error" in end:
        return "an error ended a successful run"
    if (failure and not typed) or case.get("output") == MISSING:
        return None if len(events) == 1 else "unexpected events before the end"
    if sum(e.get("event") == "end" for e in events) != 1:
        return "more than one end event"
    if (len(events) < 3 or events[0].get("event") != "started"
            or events[-2].get("event") != "finished"
            or any(e.get("module") != "main.rcl" or e.get("depth") != 0
                   for e in (events[0], events[-2]))):
        return "missing the invocation of main.rcl"
    args = events[0].get("args")
    if not isinstance(args, dict) or any(
            k not in args or not equal(args[k], value) for k, value in typed.items()):
        return "the dynamic arguments changed"
    outcome = events[-2].get("result")
    if not isinstance(outcome, dict) or outcome.get("status") != expected:
        return "the module status differs"
    if not failure and ("output" not in outcome or not equal(outcome["output"], case["output"])):
        return "the typed output differs"


def check(root, command):
    target = host()
    checked = failed = other = 0
    for label, case in stage_cases(root, "evaluate"):
        if case.get("target", target) != target:
            other += 1
            continue
        checked += 1
        try:
            files, entry, typed = prepare(case)
            result = invoke(command, {"files": files}, [
                "run", "--project-root", ".", entry, "--events", "json",
                "--no-history", "--args-file", "arguments.json"])
            issue = compare(case, typed, result)
        except (ValueError, OSError, subprocess.TimeoutExpired) as error:
            raise ValueError(f"{label}: {error}") from error
        if issue:
            print(f"{label}: {issue}", file=sys.stderr)
            failed += 1
    if not checked:
        raise ValueError("no evaluation cases for this host")
    print(f"Checked {checked} evaluation cases, {failed} mismatches. "
          f"Another {other} cases target other hosts.")
    return int(failed != 0)


def self_test():
    duration = {"$duration": "1s"}
    value = {"$map": {"cost": [duration, "$5"]}}
    case = {"source": "param v: any\noutput: v\n", "args": {"v": value}, "output": value}
    files, entry, typed = prepare(case)
    if (files["main.rcl"] != case["source"] or typed != case["args"]
            or 'v: map[any] {"cost": [parse[duration]("1s"), "$$5"]}' not in files[entry]):
        raise AssertionError(files)
    if quote('\b\f\\b$\n"') != r'"\u0008\u000c\\b$$\n\""':
        raise AssertionError("incorrect escapes")
    if equal(True, 1) or equal(1, {"$float": "1.0"}):
        raise AssertionError("a type changed")

    if not equal({"$float": "1e19"}, {"$float": "10000000000000000000.0"}):
        raise AssertionError("different spellings of a float")
    if (not equal({"$map": {"n": [{"$int": "1"}]}}, {"$map": {"n": [1]}})
            or equal({"$map": {"$int": "1"}}, {"$map": {"$int": 1}})):
        raise AssertionError("incorrect integer encoding in a map")
    for kind, data in [("any", duration), ("list[any]", [duration]),
                       ("map[any]", value), ("list[map[any]]", [value])]:
        source = f"param v: {kind}\noutput: v\n"
        if kind == "any":
            source = ('param v: any\nparam text: string = "bad"\n'
                      'param n: int = parse[int](text) if v is string else 1\noutput: n\n')
        supplied = {"v": data}
        project_files, path, bound = prepare({"source": source, "args": supplied})
        driver = project_files[path]
        arguments = json.loads(project_files["arguments.json"])
        if (bound != supplied or 'parse[duration]("1s")' not in driver
                or "param supplied: evaluated.Args" not in driver
                or "forward supplied" not in driver or "embed" in driver
                or arguments != {"supplied": json_value(supplied)}):
            raise AssertionError(f"lost an argument or copied a default for {kind}")

    def run(status, *events):
        stderr = "".join(json.dumps({"version": 1, **e}) + "\n" for e in events)
        return subprocess.CompletedProcess([], status, b"", stderr.encode())

    call = {"module": "main.rcl", "depth": 0}
    start = {**call, "event": "started", "args": typed}
    result = {"status": "success", "output": value}
    finish = {**call, "event": "finished", "result": result}
    end = {"event": "end", "status": "success"}
    if compare(case, typed, run(0, start, finish, end)):
        raise AssertionError("a matching module call failed")
    for bad in (run(0, start, finish), run(0, start, finish, end, end),
                run(0, {**start, "args": json_value(typed)}, finish, end),
                run(0, start, {**finish, "result": {**result, "output": json_value(value)}}, end)):
        if not compare(case, typed, bad):
            raise AssertionError("a changed event passed")
    fail = {"error": {"code": "RCL4006", "file": "lib.rcl", "at": "3:4"}}
    event = {"event": "end", "status": "failed",
             "error": {"code": "RCL4006", "at": "lib.rcl:3:4"}}
    if compare(fail, {}, run(1, event)):
        raise AssertionError("a matching error failed")
    if not compare(fail, {}, run(0, event)):
        raise AssertionError("a wrong exit status passed")
    event["error"]["at"] = "main.rcl:3:4"
    if not compare(fail, {}, run(1, event)):
        raise AssertionError("a wrong error location passed")
    print("The evaluation checker passed its self-test")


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
