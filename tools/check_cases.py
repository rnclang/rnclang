#!/usr/bin/env python3
"""Check the form of the conformance cases.

conformance/README.md defines the keys of a case for every stage. Each
directory of conformance/ is a stage, but grammar/, which holds the corpus
that grammar_corpus.py writes and checks. For every case file the script checks
that it is one mapping with the key "cases", that the names of its cases
are unique, that every case has only the keys of its stage, and that every
error names a code of spec/diagnostics.yaml at a position "line:column".
Outside the syntax stage, a token or an insertion starts at that position and
at those of "frames", but for an error of the syntax and one at a character of
a command line.
For a run case it also checks the status, the keys of the entries of
"world" and "calls", and the form of "options", "events", "collector",
"terminal" and "inventory", and the "kernel" of a scripted machine. A check case with
"profiles" has a target and no "profile", and only such a case has "os". For
a tool case it checks the form of "argv", "argsFile",
"inventory", "args" and "status". For a convert case it checks the
paths, the status and the places of "reported". For a history case it checks
the files, the arguments and the status, that "runs" names records of the
files, and that a text of "shows" stands once in them. The files of std/ of a
check or run case have paths of a package below std/, and an error in one of
them names it. In a run or evaluate
case, a list that a scenario publishes as its output without a written type has
elements with a common type, and in these cases and the check cases that are
accepted, a value that can be null is not read, no operand and no condition
before a test narrows it (case_outputs.py). The same holds for the modules of
std/. The values of "args", "output", "world" and "calls" are in the notation
of spec/values.md, section 16, and a bytes value is {$bytes: ...} with
canonical base64 (conformance/README.md, section "Files"). An argument whose
type is a map is {$map: ...}: the types are those of the parameters in the
sources and of the contracts.
A source that the syntax stage accepts parses, and it declares no name that is
RCL1205 (spec/language.md, section 33.15). The examples of the documents and
the modules of std/ declare no such name either.

No example of spec/, examples/ or design/ and no case may declare a parameter whose
option is an option of a program (spec/tool.md), but in a case that expects
RCL2210.

Usage: check_cases.py [root]
"""

import base64
import binascii
import re
import sys
import textwrap
from pathlib import Path

from case_outputs import (Scope, load_arguments, load_contracts, nullable_operand_errors, nullable_read_errors,
                          output_list_errors, strip_nullable)
from check_examples import blocks
from check_yaml import load
from grammar_review import (RESERVED, Chart, Grammar, ScanError, case_sources, parts, scan, scan_template,
                            tree_nodes)

# The keys of a case and of its error, by stage; conformance/README.md.
STAGES = {
    "syntax": {
        "case": {"name", "source", "formatted", "error"},
        "error": {"code", "at"},
    },
    "check": {
        "case": {
            "name", "source", "files", "tool", "std", "contracts", "profile", "profiles", "os", "target", "ok",
            "error",
        },
        "error": {"code", "at", "file"},
    },
    "evaluate": {
        "case": {"name", "source", "files", "args", "target", "output", "error"},
        "error": {"code", "at", "file"},
    },
    "run": {
        "case": {
            "name", "source", "files", "std", "args", "world", "status", "output", "error",
            "calls", "cancelAt", "machines", "dryRun", "earlier", "unknown",
            "secrets", "options", "events", "collector", "target", "terminal", "inventory",
        },
        "error": {"code", "at", "file", "frames", "message"},
    },
    "doc": {
        "case": {"name", "files", "paths", "showDefaults", "status", "document", "error"},
        "error": {"code", "at", "file"},
    },
    "test": {
        "case": {"name", "files", "paths", "status", "failed", "error"},
        "error": {"code", "at", "file"},
    },
    "tool": {
        "case": {"name", "source", "argv", "argsFile", "inventory", "args", "status", "stdout", "description", "error"},
        "error": {"code", "at", "leftOut"},
    },
    "lint": {
        "case": {"name", "source", "files", "target", "contracts", "rules", "advice", "error"},
        "error": {"code", "at", "file"},
    },
    "convert": {
        "case": {"name", "files", "paths", "check", "roleDirs", "collections", "status", "reported", "errors"},
        "error": set(),
    },
    "history": {
        "case": {"name", "files", "argv", "status", "runs", "shows"},
        "error": set(),
    },
}
POSITION = re.compile(r"^[1-9]\d*:[1-9]\d*$")
# A file of std/ of a case: the directory of a package and a path in it.
STD_FILE = re.compile(r"^[a-z][a-z0-9-]*/([A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+$")

# The keys of the entries of "world" and "calls" of a run case.
WORLD = {"machine", "operation", "args", "result", "failure", "duration", "state"}
# What exec.resume can find in the place of a process and of its result.
STATES = {"absent", "gone", "short"}
CALL = {"machine", "operation", "module", "args", "title", "file"}
# The keys that an entry of "calls" has in addition in a dry run, and the
# handler that stands in the place of an operation (dry-run.md, section 10).
DRY_RUN_CALL = {"state", "changed", "diff", "diffs", "failure", "at", "handler"}
STATUS = {"success", "failed", "refused"}
# The keys of the description of a scripted machine, and its session types
# (spec/sessions.md, section 9).
MACHINE = {"type", "settings", "via", "open", "boots", "kernel"}
MACHINE_TYPES = {"ssh", "sudo"}

# The build targets of spec/language.md, section 40.3.
TARGET = {"os": {"linux", "darwin"}, "arch": {"amd64", "arm64"}}
BUILD_ANNOTATION = re.compile(r"^[ \t]*@(unit\.)?build\b", re.MULTILINE)


def target_errors(case):
    """Return the errors of the build target of a case. A case whose source
    selects by the target must name one."""
    texts = ([case.get("source")] + list((case.get("files") or {}).values())
             + list((case.get("std") or {}).values()))
    selects = any(isinstance(text, str) and BUILD_ANNOTATION.search(text) for text in texts)
    if "target" not in case:
        return ["a case that uses @build or @unit.build has a target"] if selects else []
    target = case["target"]
    if not isinstance(target, dict) or set(target) != set(TARGET):
        return ["target must be a mapping with os and arch"]
    return [f"target.{key} must be one of {sorted(values)}"
            for key, values in TARGET.items() if target[key] not in values]


# The rules of a lint case (conformance/README.md, cases of the lint stage).
RULE = re.compile(r"^[a-z][a-z0-9]*(-[a-z][a-z0-9]*)*$")
RULE_KEYS = {"reports", "level", "needs"}
LEVELS = {"off", "advice", "error"}
NEEDS = {"syntax", "check"}


def profiles_errors(case):
    """Return the errors of the keys "profiles" and "os" of a check case
    (conformance/README.md): a case with profiles by name has a target and
    no single profile, and only such a case names the profile of the target
    of its entry file."""
    errors = []
    if "profiles" in case:
        if not isinstance(case["profiles"], dict):
            errors.append("profiles must be a mapping from names to profiles")
        if "target" not in case:
            errors.append("a case with profiles has a target")
        if "profile" in case:
            errors.append("a case has profile or profiles, not both")
    if "os" in case:
        if not isinstance(case["os"], str):
            errors.append("os must be the name of a profile")
        if "profiles" not in case:
            errors.append("a case with os has profiles")
    return errors


def in_source(text, at):
    """Whether the position line:column names a character of the text."""
    if not isinstance(text, str) or not isinstance(at, str) or not POSITION.fullmatch(at):
        return False
    line, column = (int(n) for n in at.split(":"))
    lines = text.splitlines()
    return line <= len(lines) and column <= len(lines[line - 1])


# The errors at a character of a command line, which stands inside a token.
COMMAND_LINE = {"RCL2501", "RCL2502"}
# A dollar sign of a text, or an insertion with the first letter of its name.
DOLLAR = re.compile(r"\$\$|\$[(\[]|\$([A-Za-z_])")


def starts_token(name, text, row, column):
    """Whether a token of a source starts at a position, or an insertion, or
    the name of a short insertion such as $name. The tokens of insertions
    count. A token without text, such as the end of a line, and the comma
    that a line break stands for start nowhere."""
    template = name.endswith(".rclt")
    tokens, insertions = ([], scan_template(text)) if template else scan(text)
    lines = text.split("\n")
    written = [token for group in (tokens, *insertions) for token in group
               if token.text and lines[token.line - 1].startswith(token.text, token.column - 1)]
    if any((token.line, token.column) == (row, column) for token in written):
        return True
    if not any(column - 1 in (found.start(), found.start(1)) for found in DOLLAR.finditer(lines[row - 1])
               if found.group() != "$$"):
        return False
    # Only a string in double quotes, the text of a block literal with f and
    # a template file have insertions (spec/language.md, section 10).
    around = {token.kind for token in written
              if token.line == row and token.column < column < token.column + len(token.text)}
    return "RAW" not in around and (template or "STR" in around or any(
        token.kind == "BLOCK" and token.text.startswith("f") and token.line < row <= token.end_line
        for token in written))


def position_errors(case):
    """Return the errors of the positions of the expected error and of its
    frames. In a source a token or an insertion starts there. In another
    file, such as an inventory, it is a character that is no space. An error
    of the syntax, RCL1xxx, can stand where no token starts, such as the end
    of a line, so its position is not checked."""
    error = case["error"]
    frames = error.get("frames", [])
    if not isinstance(frames, list) or not all(isinstance(frame, str) for frame in frames):
        return ["frames must be a list of texts name:line:column"]
    if error["code"].startswith("RCL1"):
        return []
    files = {"main.rcl": case.get("source"), **(case.get("files") or {})}
    files.update({f"std/{name}": text for name, text in (case.get("std") or {}).items()})
    if "inventory" in case:
        files[case["inventory"]["name"]] = case["inventory"]["text"]
    errors = []
    for place in (f"{error.get('file', 'main.rcl')}:{error['at']}", *frames):
        name, _, at = place.partition(":")
        if not isinstance(files.get(name), str) or not POSITION.fullmatch(at):
            errors.append(f"{place} is no position in a file of the case")
            continue
        row, column = (int(n) for n in at.split(":"))
        line = files[name].split("\n")[row - 1:row]
        found = bool(line) and line[0][column - 1:column].strip() != ""
        if found and name.endswith((".rcl", ".rclt")) and error["code"] not in COMMAND_LINE:
            try:
                found = starts_token(name, files[name], row, column)
            except ScanError as problem:
                errors.append(f"{name}:{problem}")
                continue
        if not found:
            errors.append(f"no token starts at {place}")
    return errors


def check_lint(case, registered):
    """Return the errors of the rules and the advice of a lint case. Their
    positions are in main.rcl."""
    errors = []
    main = case["source"] if "source" in case else (case.get("files") or {}).get("main.rcl")
    rules = case.get("rules", {})
    if not isinstance(rules, dict):
        return ["rules must be a mapping"]
    for name, rule in rules.items():
        if not isinstance(name, str) or not RULE.fullmatch(name) or name == "all":
            errors.append(f"rules: {name!r} is not a name of a lint rule")
        elif name in registered:
            # A registered rule runs as language.md, section 40.7, defines
            # it. The case gives only its level.
            if not isinstance(rule, dict) or set(rule) - {"level"}:
                errors.append(f"rules.{name}: a registered rule has only a level")
            elif rule.get("level", "advice") not in LEVELS:
                errors.append(f"rules.{name}: level must be one of {sorted(LEVELS)}")
            continue
        if not isinstance(rule, dict) or not isinstance(rule.get("reports"), list):
            errors.append(f"rules.{name}: a mapping with a list reports is expected")
            continue
        for key in sorted(rule.keys() - RULE_KEYS):
            errors.append(f"rules.{name}: unknown key {key}")
        for at in rule["reports"]:
            if not in_source(main, at):
                errors.append(f"rules.{name}: the position {at!r} is not a position of main.rcl")
        level, needs = rule.get("level", "advice"), rule.get("needs", "syntax")
        if not isinstance(level, str) or level not in LEVELS:
            errors.append(f"rules.{name}: level must be one of {sorted(LEVELS)}")
        if not isinstance(needs, str) or needs not in NEEDS:
            errors.append(f"rules.{name}: needs must be one of {sorted(NEEDS)}")
    advice = case.get("advice", [])
    if not isinstance(advice, list):
        return errors + ["advice must be a list"]
    # The rules that run: those that the case names with a level other than
    # off, and unused-nolint unless the case names it.
    running = {name for name, rule in rules.items()
               if not isinstance(rule, dict) or rule.get("level", "advice") != "off"}
    if "unused-nolint" not in rules:
        running.add("unused-nolint")
    previous = (0, 0)
    for number, entry in enumerate(advice, 1):
        if (not isinstance(entry, dict) or set(entry) != {"rule", "at"}
                or not isinstance(entry["rule"], str) or not in_source(main, entry["at"])):
            errors.append(f"advice {number}: a mapping with a rule and a position of main.rcl is expected")
            continue
        if entry["rule"] not in running:
            errors.append(f"advice {number}: the rule {entry['rule']} does not run in the case")
        position = tuple(int(n) for n in entry["at"].split(":"))
        if position < previous:
            errors.append(f"advice {number}: not in the order of positions")
        previous = position
    return errors


# The exit statuses of a tool case that runs nothing: help and version, and
# a command line that is not valid (spec/tool.md, section "Exit status").
TOOL_STATUS = {0, 2}


# The markers of the notation of values (spec/values.md, section 16).
MARKERS = {"$int", "$float", "$duration", "$datetime", "$bytes", "$map", "$missing",
           "$redacted", "$unknown", "$stream"}


def canonical_base64(text):
    """Whether text is the base64 of RFC 4648, section 4, of its bytes: the
    standard alphabet, with padding, and nothing else."""
    try:
        return base64.b64encode(base64.b64decode(text, validate=True)).decode() == text
    except (binascii.Error, ValueError):
        return False


def value_errors(value, where):
    """Return the errors of a value in the notation of values.md, section 16.
    A marker is the only key of its object, a field that starts with $ is
    written with $$, and bytes are {$bytes: ...} with canonical base64."""
    if isinstance(value, (bytes, bytearray)):
        return [f"{where}: a YAML binary value is not part of the notation; bytes are {{$bytes: ...}}"]
    if isinstance(value, list):
        return [e for i, item in enumerate(value) for e in value_errors(item, f"{where}[{i}]")]
    if not isinstance(value, dict):
        return []
    marks = [k for k in value if isinstance(k, str) and k.startswith("$") and not k.startswith("$$")]
    if not marks:
        return [e for k, v in value.items() for e in value_errors(v, f"{where}.{k}")]
    if len(value) != 1 or marks[0] not in MARKERS:
        return [f"{where}: {', '.join(marks)} is not a marker of values.md, section 16: a marker is "
                "the only key of its object, and a field that starts with $ is written with $$"]
    mark, inner = marks[0], value[marks[0]]
    if mark == "$bytes" and not (isinstance(inner, str) and canonical_base64(inner)):
        return [f"{where}: $bytes holds the base64 of RFC 4648, section 4, with padding, not {inner!r}"]
    if mark == "$map":
        if not isinstance(inner, dict):
            return [f"{where}: $map holds a mapping"]
        return [e for k, v in inner.items() for e in value_errors(v, f"{where}[{k!r}]")]
    if mark in ("$missing", "$redacted", "$unknown") and inner is not True:
        return [f"{where}: {mark} holds true"]
    if mark == "$stream" and not isinstance(inner, dict):
        return [f"{where}: $stream holds a mapping"]
    if mark in ("$int", "$float", "$duration", "$datetime") and not isinstance(inner, str):
        return [f"{where}: {mark} holds a text"]
    return []


def map_errors(value, kind, types, where):
    """Return the places where a value in the notation of values.md, section
    16, has a record and its type kind is a map. A record under the type any
    is a map too (values.md, section 11.2). The fields of a type that types
    does not have are not checked."""
    kind = strip_nullable(kind)
    if isinstance(value, list):
        inner = kind[5:-1] if kind.startswith("list[") else kind
        return [e for i, item in enumerate(value) for e in map_errors(item, inner, types, f"{where}[{i}]")]
    if not isinstance(value, dict):
        return []
    if set(value) == {"$map"}:
        inner = kind[4:-1] if kind.startswith("map[") else kind
        return [e for k, v in value["$map"].items() for e in map_errors(v, inner, types, f"{where}[{k!r}]")]
    if len(value) == 1 and set(value) <= MARKERS:
        return []
    if kind == "any" or kind.startswith("map["):
        return [f"{where}: a value of the type {kind} is {{$map: ...}}, not a record"]
    fields = types.get(kind) or {}
    return [e for k, v in value.items() if k in fields for e in map_errors(v, fields[k], types, f"{where}.{k}")]


def argument_map_errors(case):
    """Return the errors of map_errors for the arguments of a case: those of
    the entry scenario, and those of the operations and the modules in its
    entries of world and calls."""
    files = {"main.rcl": case.get("source"), **(case.get("files") or {})}
    errors = []

    def check(args, kinds, types, where):
        if isinstance(args, dict):
            errors.extend(e for name, value in args.items() if name in kinds
                          for e in map_errors(value, kinds[name], types, f"{where}.{name}"))

    def check_module(args, name, where):
        text = files.get(name)
        if isinstance(text, str):
            kinds = {param: found[1].strip() for _, param, rest in parameters(text)
                     if (found := re.match(r":([^=#]+)", rest))}
            check(args, kinds, Scope(text, *CONTRACTS).types, where)

    def check_entries(entries, where):
        for number, entry in enumerate(entries, 1):
            place = f"{where} {number}"
            for sequence in entry.get("interleaved", []):
                check_entries(sequence, f"{place}, call")
            if "module" in entry:
                check_module(entry.get("args"), entry["module"], f"{place}: args")
            check(entry.get("args"), ARGUMENTS.get(entry.get("operation"), {}), CONTRACTS[1], f"{place}: args")

    check_module(case.get("args"), "main.rcl", "args")
    check_entries(case.get("world", []), "world entry")
    check_entries(case.get("calls", []), "call")
    return errors


# A parameter of the type bytes in the source of a case.
BYTES_PARAM = re.compile(r"^param (?:utf8 )?(\w+): bytes\??(?:\s|=|$)", re.MULTILINE)


def bytes_arg_errors(case):
    """Return the errors of the supplied arguments of the parameters of the
    type bytes: a string is never bytes there, also with the marker utf8
    (language.md, section 6.7)."""
    args = case.get("args")
    source = case.get("source")
    if not isinstance(args, dict) or not isinstance(source, str):
        return []
    return [f"args.{name}: the parameter has the type bytes, so its argument is {{$bytes: ...}}, not a string"
            for name in BYTES_PARAM.findall(source) if isinstance(args.get(name), str)]


def check_run(case, codes):
    """Return the errors of the keys that only a run case has."""
    errors = []
    if case.get("status") not in STATUS:
        errors.append(f"status must be one of {sorted(STATUS)}")
    if (case.get("status") == "failed") != ("error" in case):
        errors.append("a run case has an error if and only if its status is failed")
    world = case.get("world", [])
    if not isinstance(world, list):
        errors.append("world must be a list")
        world = []
    for number, entry in enumerate(world, 1):
        if not isinstance(entry, dict) or "operation" not in entry:
            errors.append(f"world entry {number}: a mapping with an operation is expected")
            continue
        for key in sorted(entry.keys() - WORLD):
            errors.append(f"world entry {number}: unknown key {key}")
        failure = entry.get("failure")
        if failure is not None and (not isinstance(failure, dict) or failure.get("code") not in codes):
            errors.append(f"world entry {number}: the failure has no code of spec/diagnostics.yaml")
        if "state" in entry:
            state = entry["state"]
            if entry["operation"] != "exec.resume" or not isinstance(state, str) or state not in STATES:
                errors.append(f"world entry {number}: state is one of {sorted(STATES)}, for exec.resume only")
            for key in sorted(entry.keys() & {"result", "failure", "duration"}):
                errors.append(f"world entry {number}: {key} does not stand next to state")
        for key in ("args", "result"):
            errors += value_errors(entry.get(key), f"world entry {number}: {key}")
        result = entry.get("result")
        if entry["operation"] == "fs.bytes" and isinstance(result, dict) and "output" in result:
            if not (isinstance(result["output"], dict) and set(result["output"]) in ({"$bytes"}, {"$redacted"})):
                errors.append(f"world entry {number}: the output of fs.bytes is bytes, {{$bytes: ...}}")
    errors += machine_errors(case.get("machines", {}), codes)
    calls = case.get("calls", [])
    if not isinstance(calls, list):
        errors.append("calls must be a list")
        calls = []
    errors += call_errors(calls, "call ", case.get("dryRun") is True)
    options = case.get("options", [])
    if not isinstance(options, list) or not all(isinstance(o, str) and o.startswith("--") for o in options):
        errors.append("options must be a list of options that start with --")
    events = case.get("events", [])
    if not isinstance(events, list) or not all(isinstance(e, dict) and "event" in e for e in events):
        errors.append("events must be a list of mappings, each with the key event")
    if "collector" in case:
        errors += collector_errors(case["collector"], options if isinstance(options, list) else [])
    terminal = case.get("terminal", [])
    if not isinstance(terminal, list) or not all(isinstance(line, str) for line in terminal):
        errors.append("terminal must be a list of strings")
    if "inventory" in case:
        errors += inventory_errors(case["inventory"], options if isinstance(options, list) else [])
    return errors


def collector_errors(collector, options):
    """Return the errors of what a collector of OpenTelemetry gets."""
    if not isinstance(collector, dict) or not collector or collector.keys() - {"root", "logs", "answer"}:
        return ["collector is a mapping of root, logs and answer"]
    errors = []
    if "--otlp" not in options:
        errors.append("a case with collector has the option --otlp")
    if type(collector.get("answer", 200)) is not int:
        errors.append("collector: answer is an HTTP status")

    def mappings(items, what, required, optional):
        if not isinstance(items, list):
            errors.append(f"collector: {what} must be a list")
            return []
        for item in items:
            if not isinstance(item, dict) or not required <= item.keys() <= required | optional:
                errors.append(f"collector: an entry of {what} has the keys {sorted(required)}, "
                              f"and can have {sorted(optional)}")
            elif not isinstance(item.get("attributes", {}), dict):
                errors.append(f"collector: attributes of {what} must be a mapping")
        return [item for item in items if isinstance(item, dict)]

    spans = [[collector["root"]]] if "root" in collector else []
    while spans:
        for span in mappings(spans.pop(), "spans", {"name"}, {"attributes", "error", "message", "events", "children"}):
            mappings(span.get("events", []), "events", {"name"}, {"attributes"})
            spans.append(span.get("children", []))
    mappings(collector.get("logs", []), "logs", {"severity", "body", "span"}, {"attributes"})
    return errors


def inventory_errors(file, arguments):
    """Return the errors of the inventory file of a case: a name and a text,
    and an option --inventory that names it (spec/inventory.md, section 10)."""
    if (not isinstance(file, dict) or set(file) != {"name", "text"}
            or not all(isinstance(value, str) for value in file.values())):
        return ["inventory must have the texts name and text"]
    if f"--inventory={file['name']}" not in arguments:
        return [f"the options of the case must name the inventory with --inventory={file['name']}"]
    return []


def machine_errors(machines, codes):
    """Return the errors of the scripted machines of a run case."""
    if not isinstance(machines, dict):
        return ["machines must be a mapping"]
    errors = []
    for name, machine in machines.items():
        where = f"machine {name}"
        if name == "local" or not isinstance(machine, dict):
            errors.append(f"{where}: a mapping that describes a machine other than local is expected")
            continue
        for key in sorted(machine.keys() - MACHINE):
            errors.append(f"{where}: unknown key {key}")
        if machine.get("type") not in MACHINE_TYPES:
            errors.append(f"{where}: type must be one of {sorted(MACHINE_TYPES)}")
        if not isinstance(machine.get("settings", {}), dict):
            errors.append(f"{where}: settings must be a mapping")
        via = machine.get("via")
        if via is not None and via != "local" and via not in machines:
            errors.append(f"{where}: via names no machine of the case")
        tries = machine.get("open", [])
        if not isinstance(tries, list):
            errors.append(f"{where}: open must be a list")
            tries = []
        for number, entry in enumerate(tries, 1):
            failure = entry.get("failure") if isinstance(entry, dict) else None
            if not isinstance(entry, dict) or entry.keys() - {"failure"} or (
                    "failure" in entry and (not isinstance(failure, dict) or failure.get("code") not in codes)):
                errors.append(f"{where}, try {number}: an empty mapping, or a failure with a code, is expected")
        # Only an ssh machine reports a kernel (spec/sessions.md, section 9).
        if "kernel" in machine and (machine.get("type") != "ssh" or not isinstance(machine["kernel"], str)
                                    or not machine["kernel"]):
            errors.append(f"{where}: kernel is a text, and only an ssh machine has one")
        boots = machine.get("boots", [])
        if (not isinstance(boots, list) or not all(isinstance(b, str) and b for b in boots)
                or len(set(boots)) != len(boots)):
            errors.append(f"{where}: boots must be a list of different texts")
    return errors


def call_errors(calls, label, dry_run=False):
    """Return the errors of a sequence of calls, and of the sequences inside
    each entry "interleaved". A dry run allows the keys of DRY_RUN_CALL."""
    keys = CALL | DRY_RUN_CALL if dry_run else CALL
    errors = []
    for number, entry in enumerate(calls, 1):
        where = f"{label}{number}"
        if not isinstance(entry, dict):
            errors.append(f"{where}: a mapping is expected")
        elif set(entry) == {"wait"}:
            continue
        elif set(entry) in ({"open"}, {"close"}):
            if not isinstance(next(iter(entry.values())), str):
                errors.append(f"{where}: open and close name a machine")
        elif set(entry) == {"interleaved"}:
            sequences = entry["interleaved"]
            if not isinstance(sequences, list) or not all(isinstance(s, list) for s in sequences):
                errors.append(f"{where}: interleaved must be a list of call sequences")
                continue
            for index, sequence in enumerate(sequences, 1):
                errors += call_errors(sequence, f"{where}, sequence {index}, call ", dry_run)
        elif [k in entry for k in ("operation", "module", "handler")].count(True) != 1:
            errors.append(f"{where}: a call has operation or module" + (", or handler" if dry_run else ""))
        else:
            for key in sorted(entry.keys() - keys):
                errors.append(f"{where}: unknown key {key}")
            errors += value_errors(entry.get("args"), f"{where}: args")
    return errors


# The properties of spec/program/description.schema.json.
DESCRIPTION = {"version", "program", "language", "target", "params", "secrets", "tags", "options"}


def check_tool(case):
    """Return the errors of the keys that only a tool case has."""
    errors = []
    if not isinstance(case.get("source"), str):
        errors.append("source must be a text")
    argv = case.get("argv")
    if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
        errors.append("argv must be a list of strings")
    if "argsFile" in case:
        file = case["argsFile"]
        if (not isinstance(file, dict) or set(file) != {"name", "text"}
                or not all(isinstance(value, str) for value in file.values())):
            errors.append("argsFile must have the texts name and text")
    if "inventory" in case:
        errors += inventory_errors(case["inventory"], argv if isinstance(argv, list) else [])
    if ("args" in case) == ("status" in case):
        errors.append("a tool case has args or status")
    if "args" in case and not isinstance(case["args"], dict):
        errors.append("args must be a mapping")
    if "status" in case:
        status = case["status"]
        if isinstance(status, bool) or status not in TOOL_STATUS:
            errors.append(f"status must be one of {sorted(TOOL_STATUS)}")
    if "stdout" in case and ("status" not in case or not isinstance(case["stdout"], str)):
        errors.append("stdout must be a text, in a case with status")
    if "description" in case:
        description = case["description"]
        if case.get("status") != 0 or "--describe" not in (argv or []):
            errors.append("description needs the status 0 and the option --describe")
        if not isinstance(description, dict) or not description or set(description) - DESCRIPTION:
            errors.append(f"description must have some of the properties {sorted(DESCRIPTION)}")
    if "error" in case:
        error = case["error"]
        if case.get("status") != 2:
            errors.append("error needs the status 2")
        if not isinstance(error, dict) or "code" not in error or "at" not in error:
            errors.append("error must have code and at")
        elif ("leftOut" in error) != (error["code"] == "RCL2012"):
            errors.append("leftOut stands in the error RCL2012, and only there")
        elif "leftOut" in error:
            at = error["leftOut"]
            if not isinstance(at, str) or not POSITION.fullmatch(at):
                errors.append(f"the position {at!r} of leftOut is not line:column")
            elif isinstance(case.get("source"), str):
                row, column = (int(n) for n in at.split(":"))
                if not in_source(case["source"], at) or not starts_token("main.rcl", case["source"], row, column):
                    errors.append(f"no token starts at leftOut, {at}")
    return errors


def relative_path(name):
    """Whether name is a path relative to the working directory of a case."""
    return (isinstance(name, str) and name and "\\" not in name
            and ":" not in name and "\0" not in name
            and all(part not in ("", ".", "..") for part in name.split("/")))


# The name of a file of a record: the start time and the id of the run
# (spec/tool.md, section "The file").
RECORD_FILE = re.compile(r"(?:^|/)[0-9]{8}T[0-9]{6}Z-([a-z0-9][a-z0-9-]{0,63})\.jsonl$")


def check_history(case):
    """Return the errors of the keys of a history case."""
    errors = []
    files = case.get("files")
    if not isinstance(files, dict) or not all(relative_path(k) and isinstance(v, str) for k, v in files.items()):
        errors.append("files must map paths to texts")
        files = {}
    argv = case.get("argv")
    if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
        errors.append("argv must be a list of strings")
    status = case.get("status")
    if type(status) is not int or status not in (0, 2):
        errors.append("status must be one of (0, 2)")
    if (status == 0) != ("runs" in case):
        errors.append("a history case has runs exactly when the status is 0")
    ids = {match[1] for match in map(RECORD_FILE.search, files) if match}
    runs = case.get("runs", [])
    if not isinstance(runs, list) or not all(isinstance(run, str) for run in runs):
        errors.append("runs must be a list of ids")
    elif set(runs) - ids:
        errors.append(f"runs: no record of files has the ids {sorted(set(runs) - ids)}")
    if "shows" in case:
        shows = case["shows"]
        if status != 0:
            errors.append("shows needs the status 0")
        if not isinstance(shows, list) or not shows or not all(isinstance(text, str) and text for text in shows):
            errors.append("shows must be a list of texts")
        else:
            # A text that stands twice says nothing about the place that a
            # tool shows.
            text = "\n".join([*files, *files.values()])
            errors.extend(f"shows: {wanted!r} does not stand exactly once in files"
                          for wanted in shows if text.count(wanted) != 1)
    return errors


# A place of a line of the report of convert: a file of the case and a line.
REPORTED = re.compile(r"^(.+):([1-9]\d*)$")


def check_convert(case, codes):
    """Return the errors of the keys of a convert case."""
    errors = []
    files = case.get("files")
    if not isinstance(files, dict) or not all(relative_path(k) and isinstance(v, str) for k, v in files.items()):
        errors.append("files must map paths to texts")
        files = {}
    for key in ("roleDirs", "collections"):
        if key in case:
            dirs = case[key]
            if not isinstance(dirs, list) or not dirs or not all(p == "." or relative_path(p) for p in dirs):
                errors.append(f"{key} must list project directories")
    if "check" in case:
        return errors + check_ansible_import(case, files, codes)
    if "errors" in case:
        errors.append("errors stands only next to check")
    paths = case.get("paths")
    if not isinstance(paths, list) or not paths or not all(relative_path(p) for p in paths):
        errors.append("paths must list one or more paths")
    status = case.get("status")
    if type(status) is not int or status not in (0, 1, 2):
        errors.append("status must be one of (0, 1, 2)")
    reported = case.get("reported")
    if status == 2:
        if "reported" in case:
            errors.append("a convert case with the status 2 has no reported")
    elif not isinstance(reported, list):
        errors.append("reported must be a list")
    else:
        if (status == 0) != (not reported):
            errors.append("reported is empty exactly when the status is 0")
        for place in reported:
            match = REPORTED.match(place) if isinstance(place, str) else None
            if not match or match.group(1) not in files:
                errors.append(f"the place {place!r} is not file:line of a file of the case")
    return errors


# An error of a case with an import of files of Ansible.
IMPORT_ERROR = re.compile(r"(RCL\d{4}) (.+):([1-9]\d*:[1-9]\d*)")


def check_ansible_import(case, files, codes):
    """Return the errors of the keys of a convert case that runs check."""
    errors = [f"{key} does not stand next to check" for key in ("paths", "reported") if key in case]
    entry = case["check"]
    if not isinstance(entry, str) or not any(f == entry or f.startswith(f"{entry}/") for f in files):
        errors.append("check must name a file of the case or a directory that holds one")
    status = case.get("status")
    if type(status) is not int or status not in (0, 2, 3):
        errors.append("the status of a case with check must be one of (0, 2, 3)")
    places = case.get("errors")
    if (status == 3) != isinstance(places, list) or (status == 3 and not places):
        errors.append("a case with check has errors exactly when the status is 3")
    for place in places if isinstance(places, list) else []:
        match = IMPORT_ERROR.fullmatch(place) if isinstance(place, str) else None
        if not match or match.group(2) not in files:
            errors.append(f"the error {place!r} is not CODE file:line:column of a file of the case")
            continue
        if match.group(1) not in codes:
            errors.append(f"the code {match.group(1)} is not in spec/diagnostics.yaml")
        # An error of a YAML file stands at the first column, which can be a space.
        if not in_source(files[match.group(2)], match.group(3)):
            errors.append(f"the error {place!r} names no character of its file")
    return errors


def check_project(case, stage):
    """Check the project inputs and the status shared by test and doc."""
    errors = []

    files = case.get("files")
    if not isinstance(files, dict) or not all(relative_path(k) and isinstance(v, str) for k, v in files.items()):
        errors.append("files must map project paths to texts")
        files = {}
    paths = case.get("paths")
    if not isinstance(paths, list) or not all(p == "." or relative_path(p) for p in paths):
        errors.append("paths must list project paths")
    status = case.get("status")
    allowed = (0, 1, 2, 3) if stage == "test" else (0, 2, 3)
    if type(status) is not int or status not in allowed:
        errors.append(f"status must be one of {allowed}")
    if ("error" in case) != (status == 3) or (status == 3 and not isinstance(case.get("error"), dict)):
        errors.append(f"a {stage} case has a check error exactly when the status is 3")
    elif status == 3:
        file = case["error"].get("file", "main.rcl")
        if not isinstance(file, str) or file not in files:
            errors.append("the file of the check error must be in files")
    return errors, files


def check_doc(case):
    """Check the document shape and its links before running a case."""
    errors, files = check_project(case, "doc")
    if type(case.get("showDefaults")) is not bool:
        errors.append("showDefaults must be a boolean")
    if case.get("status") != 0:
        if "document" in case:
            errors.append("a failed doc case cannot have a document")
        return errors
    doc = case.get("document")
    if (not isinstance(doc, dict) or set(doc) != {"version", "entries", "templates"}
            or type(doc["version"]) is not int or doc["version"] != 1
            or not isinstance(doc["entries"], list) or not doc["entries"]
            or not isinstance(doc["templates"], list)):
        return errors + ["a doc case needs a version 1 document with entries and templates"]
    ids, templates, refs = set(), set(), set()

    def identifier(row):
        key = row.get("id") if isinstance(row, dict) else None
        if not isinstance(key, str) or not key.startswith("d-") or key in ids:
            errors.append(f"missing or duplicate documentation ID {key!r}")
            return False
        ids.add(key)
        return True

    for kind in ("entries", "templates"):
        for row in doc[kind]:
            if not identifier(row):
                continue
            if not isinstance(row.get("path"), str) or row["path"] not in files:
                errors.append("a document path must name a project file")
            if kind == "templates":
                templates.add(row["id"])
            elif not isinstance(row.get("imports"), list):
                errors.append("imports must be a list")
            else:
                if "usage" in row and row["usage"] is not True:
                    errors.append("a usage line must be marked with true")
                for imp in row["imports"]:
                    if (not isinstance(imp, dict) or not isinstance(imp.get("refs"), list)
                            or not all(isinstance(s, str) for s in imp["refs"])):
                        errors.append("an import needs a list of reference IDs")
                    else:
                        refs.update(imp["refs"])
            if not isinstance(row.get("params"), list):
                errors.append("params must be a list")
                continue
            for param in row["params"]:
                if not identifier(param):
                    continue
                required = param.get("required")
                shown = "defaultSource" in param
                hidden = "defaultRedacted" in param
                if (type(required) is not bool or sum((required, shown, hidden)) != 1
                        or (hidden and param["defaultRedacted"] is not True)
                        or (shown and (case.get("showDefaults") is not True or kind == "templates"
                                       or not isinstance(param["defaultSource"], str)))):
                    errors.append(f"invalid default visibility for {param['id']}")
    if refs - templates:
        errors.append(f"unknown template references {sorted(refs - templates)}")
    return errors


def check_tests(case):
    """Check a project and the expected reports of the test command."""
    errors, files = check_project(case, "test")
    status = case.get("status")
    failed = case.get("failed")
    if not isinstance(failed, list) or bool(failed) != (status == 1):
        errors.append("failed must be a list and have entries exactly when the status is 1")
        return errors
    seen = set()
    for failure in failed:
        if (not isinstance(failure, dict) or set(failure) != {"file", "at", "name"}
                or not all(isinstance(s, str) for s in failure.values())):
            errors.append("a failed test must have the texts file, at and name")
            continue
        file, at = failure["file"], failure["at"]
        if file not in files or not POSITION.fullmatch(at):
            errors.append("a failed test needs a file in files and a position line:column")
        elif (file, at) in seen:
            errors.append(f"the failed test at {file}:{at} is listed twice")
        else:
            line, column = (int(n) for n in at.split(":"))
            lines = files[file].splitlines()
            if (not file.endswith(".rcl") or line > len(lines)
                    or not re.match(r"test\b", lines[line - 1][column - 1:])):
                errors.append(f"{file}:{at} does not point to a test declaration")
        seen.add((file, at))
    return errors


def std_errors(case):
    """Return the errors of the files of std/ of a case. A package of the
    case does not take the name prelude, and an error in such a file names
    it as std/ and its path."""
    std = case.get("std", {})
    if not isinstance(std, dict) or not all(
            isinstance(name, str) and STD_FILE.fullmatch(name) and isinstance(text, str)
            for name, text in std.items()):
        return ["std must map paths below std/, such as fixture/package.yaml, to texts"]
    errors = [f"std: {name} is in a package of the specification"
              for name in std if name.split("/")[0] == "prelude"]
    error = case.get("error")
    file = error.get("file") if isinstance(error, dict) else None
    files = case.get("files") or {}
    if (isinstance(file, str) and file.startswith("std/") and file not in files
            and file.removeprefix("std/") not in std):
        errors.append(f"the file {file} of the error is not in files or in std")
    return errors


# The result fields of the operations and the record types of the contracts,
# for the output lists of run and evaluate cases, and the types of the
# arguments of the operations, and the grammar.
CONTRACTS = ({}, {})
ARGUMENTS = {}
GRAMMAR = None


def null_errors(source):
    """Return the uses of a value that can be null where one is required."""
    return nullable_read_errors(source, *CONTRACTS) + nullable_operand_errors(GRAMMAR, source, *CONTRACTS)


def source_errors(case, stage):
    """Return the errors of the sources of a case that a checker must accept:
    an untyped output list without a common element type, of an evaluate or
    run case, and a value that can be null where one is required, without a
    test."""
    sources = [("source", case.get("source"))]
    for table in ("files", "std"):
        if isinstance(case.get(table), dict):
            sources += [(name, text) for name, text in case[table].items() if name.endswith(".rcl")]
    errors = []
    for name, text in sources:
        if not isinstance(text, str):
            continue
        if stage in ("evaluate", "run"):
            errors += [f"{name}: {error}" for error in output_list_errors(text, *CONTRACTS)]
        errors += [f"{name}: {error}" for error in null_errors(text)]
    return errors


def check_case(stage, case, codes, registered):
    """Return the errors of one case."""
    errors = []
    keys = STAGES[stage]
    for key in sorted(case.keys() - keys["case"]):
        errors.append(f"unknown key {key}")
    if not isinstance(case.get("name"), str) or not case["name"]:
        errors.append("the name is missing")
    if stage == "tool":
        errors.extend(check_tool(case))
    elif stage == "convert":
        errors.extend(check_convert(case, codes))
    elif stage == "history":
        errors.extend(check_history(case))
    elif stage == "doc":
        errors.extend(check_doc(case))
    elif stage == "test":
        errors.extend(check_tests(case))
    elif stage == "syntax":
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
    if stage == "run":
        errors.extend(check_run(case, codes))
    if stage in ("evaluate", "run") or (stage == "check" and case.get("ok") is True):
        errors.extend(source_errors(case, stage))
    if stage in ("evaluate", "run", "tool"):
        for key in ("args", "output"):
            errors.extend(value_errors(case.get(key), key))
        errors.extend(bytes_arg_errors(case))
        if not errors:
            errors.extend(argument_map_errors(case))
    if stage in ("check", "run"):
        errors.extend(std_errors(case))
    if stage in ("check", "evaluate", "run", "lint"):
        errors.extend(target_errors(case))
    if stage == "check":
        errors.extend(profiles_errors(case))
    if stage == "lint":
        errors.extend(check_lint(case, registered))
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
            elif stage != "syntax" and not errors:
                errors.extend(position_errors(case))
    return errors


def load_source_rules(root):
    """Load the contracts and grammar used to validate case sources."""
    global CONTRACTS, GRAMMAR
    CONTRACTS = load_contracts(root)
    GRAMMAR = Grammar((root / "spec" / "grammar.ebnf").read_text(encoding="utf-8"))


def diagnostics(root):
    return load(root / "spec" / "diagnostics.yaml")[0]


def lint_rules(registry):
    return {entry["rule"]: code for code, entry in registry.items()
            if isinstance(entry, dict) and "rule" in entry}


def stage_cases(root, stage, registry=None):
    """Yield labeled cases after checking the data of each file."""
    if stage in ("check", "evaluate", "run"):
        load_source_rules(root)
    if registry is None:
        registry = diagnostics(root)
    directory = root / "conformance" / stage
    paths = sorted(directory.glob("*.yaml"))
    if not paths:
        raise ValueError(f"{directory}: no {stage} cases")
    for path in paths:
        docs = load(path)
        errors = check_documents(docs, stage, registry)
        if errors:
            raise ValueError(f"{path.name}: {errors[0]}")
        for case in docs[0]["cases"]:
            yield f"{path.name}: {case['name']}", case


def check_documents(docs, stage, registry):
    registered = lint_rules(registry) if stage == "lint" else {}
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
        errors.extend(f"{label}: {error}" for error in check_case(stage, case, registry, registered))
    return errors


# A parameter of the entry scenario whose option is an option of a program is
# RCL2210 (spec/tool.md, section "Options"). The examples of the documents and
# the sources of the cases must not declare one.
EXAMPLES = ["spec", "examples", "design"]
MARKER = r"(?:(?:single|command|utf8) +)?"
PARAM = re.compile(rf"(?:primary +)?param +{MARKER}([A-Za-z_]\w*) *(.*)")
ENTRY = re.compile(rf"(?:primary +)?{MARKER}([A-Za-z_]\w*) *([:=].*)")


def reserved_options(root):
    """The options of the table in spec/tool.md, "Options of a program"."""
    text = (root / "spec" / "tool.md").read_text(encoding="utf-8")
    section = text.split("\n### Options of a program\n", 1)[1].split("\n### ", 1)[0]
    return {option for line in section.splitlines() if line.startswith("| `--")
            for option in re.findall(r"`--([a-z-]+)`", line.split("|")[1])}


def option_of(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", name).replace("_", "-").lower()


def parameters(source):
    """Yield (line, name, rest) for the parameters that a source declares, one
    a line or in a params block. The fields that embed adds are not seen."""
    block = False
    indent = None
    for number, line in enumerate(textwrap.dedent(source).splitlines(), 1):
        stripped = line.lstrip()
        if block and stripped:
            width = len(line) - len(stripped)
            if width == 0:
                block = False
            else:
                indent = indent or width
                found = ENTRY.match(stripped) if width == indent else None
                if found:
                    yield number, found.group(1), found.group(2)
        if re.match(r"params: *(#.*)?$", line):
            block, indent = True, None
        found = PARAM.match(line)
        if found:
            yield number, found.group(1), found.group(2)


def reserved_in(source, reserved):
    """Yield (line, name, option). A parameter of the type Inventory has no
    option of its own (spec/inventory.md, section 4)."""
    for number, name, rest in parameters(source):
        if option_of(name) in reserved and not re.match(r":\s*Inventory\b", rest):
            yield number, name, option_of(name)


def examples(root, tops=EXAMPLES):
    """Yield (path, first line, source) for the .rcl files and the fenced rcl
    blocks of the documents."""
    for top in tops:
        for path in sorted((root / top).rglob("*.rcl")):
            yield path.relative_to(root), 1, path.read_text(encoding="utf-8")
        for path in sorted((root / top).rglob("*.md")):
            for start, source, _ in blocks(path):
                yield path.relative_to(root), start + 1, source


def reserved_option_errors(root):
    reserved = reserved_options(root)
    errors = []
    for path, first, source in examples(root):
        errors.extend(f"{path}:{first + number - 1}: parameter {name} has the reserved option --{option}"
                      for number, name, option in reserved_in(source, reserved))
    for path in sorted((root / "conformance").glob("*/*.yaml")):
        for case in load(path)[0]["cases"]:
            if case.get("error", {}).get("code") == "RCL2210":
                continue
            # The entry file of a case with several files is main.rcl.
            for source in (case.get("source"), case.get("formatted"), case.get("files", {}).get("main.rcl")):
                errors.extend(f"{path.relative_to(root)}: case {case['name']!r}: parameter {name} "
                              f"has the reserved option --{option}"
                              for _, name, option in reserved_in(source or "", reserved))
    return errors


# The productions of spec/grammar.ebnf that declare names. The names are the
# identifiers that stand in the production itself, not in a part of it.
DECLARING = {"Import", "Param", "ParamEntry", "TemplateParam", "Secret", "Session", "SessionEntry",
             "Record", "Formals", "Binding", "LineBinding", "Iteration", "Comprehension",
             "Template", "Section", "Alias", "Handler"}


def identifiers(chart, name, first, last):
    """Yield the tokens of the identifiers that a production reads itself, or
    in a list Names."""
    for symbol, start, end in parts(chart, name, first, last):
        if symbol == ("kind", "ID"):
            yield chart.tokens[start]
        elif symbol == "Names":
            yield from identifiers(chart, symbol, start, end)


def name_errors(source, whole):
    """Return the errors (line, text) of the names that a source declares: a
    word of VarWord and a reserved word of section 3.3 are RCL1205
    (spec/language.md, section 33.15). A source that reads such a name does
    not parse, so the declarations before the place where it fails count too.
    A source that does not parse is an error if it is a whole file."""
    # The word embed is reserved only at the start of a statement.
    words = GRAMMAR.words(GRAMMAR.definitions["VarWord"]) | (RESERVED - {"embed"})
    try:
        chart = Chart(GRAMMAR, scan(source)[0], "File")
    except ScanError as error:
        return [(1, f"no parse: {error}")] if whole else []
    if chart.accepted:
        spans = tree_nodes(chart, DECLARING)
    else:
        spans = [(name, first, last) for (name, first), ends in chart.ends.items() if name in DECLARING
                 for last in ends]
    found = sorted({(token.line, token.column, token.text) for span in spans
                    for token in identifiers(chart, *span) if token.text in words})
    errors = [(line, f"{text} is no name that a source can declare (RCL1205)") for line, _, text in found]
    if whole and not chart.accepted and not errors:
        token = chart.tokens[min(chart.furthest, len(chart.tokens) - 1)]
        errors.append((token.line, f"no parse, at {token.text or token.kind}"))
    return errors


def declared_name_errors(root):
    errors = []
    for path, first, source in examples(root, [*EXAMPLES, "std", "conformance"]):
        errors.extend(f"{path}:{first + line - 1}: {error}" for line, error in name_errors(source, False))
    for label, kind, source, required in case_sources(root, STAGES):
        if kind == "file":
            errors.extend(f"{label}: line {line}: {error}" for line, error in name_errors(source, required))
    return errors


def module_errors(root):
    """Return the errors of the modules of std/, as null_errors finds them in
    the sources of the cases."""
    return [f"{path.relative_to(root)}: {error}" for path in sorted((root / "std").rglob("*.rcl"))
            for error in null_errors(path.read_text(encoding="utf-8"))]


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    registry = diagnostics(root)
    load_source_rules(root)
    ARGUMENTS.update(load_arguments(root))
    count = 0
    errors = []
    for directory in sorted(p for p in (root / "conformance").iterdir() if p.is_dir()):
        if directory.name == "grammar":
            continue
        if directory.name not in STAGES:
            errors.append(f"conformance/{directory.name}: not a stage of conformance/README.md")
            continue
        for path in sorted(directory.glob("*.yaml")):
            count += 1
            relative = path.relative_to(root)
            problems = check_documents(load(path), directory.name, registry)
            errors.extend(f"{relative}: {error}" for error in problems)
    errors.extend(reserved_option_errors(root))
    errors.extend(declared_name_errors(root))
    errors.extend(module_errors(root))
    for error in errors:
        print(error)
    print(f"{count} files checked, {len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
