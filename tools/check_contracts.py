#!/usr/bin/env python3
"""Check the contract files and the profiles.

Every contract and profile must validate against its schema, including the
contracts and profiles local to a check case. The script also checks these
relationships across the document.

- "primary" and the "sensitive" of a result field name an argument;
- a form of exec has exec on its interface and conditional planning has a
  boolean readOnly argument;
- "default" of an interface names a session type of the file that
  implements the interface, and "implements" names interfaces of the file
  or of the contract core, which every other contract can use;
- the "receiver" of a command names an interface of the file or of core;
- a profile names only contracts, session types and operations that exist,
  among those of the specification and those of its own case;
- a signature of a function names each argument and type parameter once,
  only its last argument is variadic, and every code of its errors is in
  spec/diagnostics.yaml;
- a contract file and a profile file hold exactly one document;
- every manifest of std/ validates against std/schema.json, every module of
  a manifest of std/ has one parse, a module of "once: session" has no
  parameter, and every operation that such a module can reach exists: an
  operation of a contract, of the prelude or of its own package;
- a profile lists an operation of the prelude only with every operation that
  its module can reach (language.md, section 13.16);
- every manifest in "std" of a check or run case validates against
  std/schema.json, has the name of its directory, and names modules that the
  case has.

A fixture shows that the last check fails for a profile that lists an
operation of the prelude whose module runs exec, and not exec.

Usage: check_contracts.py [root]
"""

import json
import posixpath
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from check_yaml import StrictLoader, load
from grammar_review import Grammar, tree_nodes, unique_chart


def schema_errors(validator, document):
    return [
        f"{'/'.join(str(p) for p in error.absolute_path) or '(root)'}: {error.message}"
        for error in sorted(validator.iter_errors(document), key=lambda e: list(e.absolute_path))
    ]


def operations(contract):
    """The operations of a contract by name, and the interface of each."""
    out = {name: None for name in contract.get("commands", {})}
    for interface, body in contract.get("interfaces", {}).items():
        for name in body.get("commands", {}):
            out[name] = interface
    return out


def contract_errors(contract, core=()):
    """The errors of the relationships inside one contract. core holds the
    names of the interfaces of the contract core."""
    errors = []
    commands = list(contract.get("commands", {}).items())
    for name, command in commands:
        if "formOf" in command:
            errors.append(f"{name}: a form of exec must belong to its interface")
    for interface, body in contract.get("interfaces", {}).items():
        local = body.get("commands", {})
        for name, command in local.items():
            if "formOf" in command and (name == "exec" or "exec" not in local):
                errors.append(f"{interface}.{name}: no distinct exec on the same interface")
        commands += list(local.items())
    for name, command in commands:
        arguments = command.get("arguments", {})
        if command.get("capabilities", {}).get("planning") == "conditional":
            if arguments.get("readOnly", {}).get("type") != "bool":
                errors.append(f"{name}: conditional planning needs a bool argument readOnly")
        primary = command.get("primary")
        if primary is not None and primary not in arguments:
            errors.append(f"{name}: the primary argument {primary} is not an argument")
        for field, body in command.get("result", {}).items():
            level = body.get("sensitive")
            if isinstance(level, str) and level not in arguments:
                errors.append(f"{name}: the result field {field} names no argument {level}")
    interfaces = contract.get("interfaces", {})
    for name, command in contract.get("commands", {}).items():
        receiver = command.get("receiver")
        if receiver is not None and receiver not in interfaces and receiver not in core:
            errors.append(f"{name}: the receiver {receiver} is no interface of this file or of core")
    sessions = contract.get("sessions", {})
    for name, body in sessions.items():
        for interface in body.get("implements", []):
            if interface not in interfaces and interface not in core:
                errors.append(f"session {name}: no interface {interface} in this file or in core")
    for name, body in interfaces.items():
        default = body.get("default")
        if default is not None and name not in sessions.get(default, {}).get("implements", []):
            errors.append(f"interface {name}: the default {default} is no session type that implements it")
    return errors


def function_errors(contract, codes):
    """The errors of the signatures of the functions of a contract."""
    errors = []
    for name, function in contract.get("functions", {}).items():
        signatures = function.get("overloads", [function])
        for number, signature in enumerate(signatures, 1):
            where = name if len(signatures) == 1 else f"{name}, signature {number}"
            for kind, items in (("argument", signature.get("arguments", [])),
                                ("type parameter", signature.get("typeParameters", []))):
                names = [item["name"] for item in items]
                for twice in sorted({n for n in names if names.count(n) > 1}):
                    errors.append(f"{where}: the {kind} {twice} is declared twice")
            arguments = signature.get("arguments", [])
            for argument in arguments[:-1]:
                if argument.get("variadic"):
                    errors.append(f"{where}: the variadic argument {argument['name']} is not the last")
            for error in signature.get("errors", []):
                if error["code"] not in codes:
                    errors.append(f"{where}: the code {error['code']} is not in spec/diagnostics.yaml")
    return errors


# A path of an import, and the last part of it, which is the alias of an
# import without "as" (language.md, section 39.7).
IMPORT_PATH = re.compile(r'^"(.*)"$')


class Prelude:
    """The operations of std/prelude/package.yaml, or of another manifest of
    std/, and what each can reach.

    files maps a path relative to the manifest to the text of a module, so
    that the fixture needs no files. outer holds the operations of the
    prelude, which a module of another package can invoke."""

    def __init__(self, grammar, manifest, files, contracts, outer=()):
        self.grammar = grammar
        self.outer = set(outer)
        self.operations = manifest.get("operations", {})
        self.files = files
        self.contracts = contracts
        self.sessions = {name for contract in contracts.values()
                         for name in contract.get("sessions", {})}
        self.errors = []
        self.parsed = {}
        self.reach = {}
        for name in self.operations:
            self.reached(name, ())
        for name, entry in self.operations.items():
            if entry.get("once") == "session" and self.has_parameters(entry["module"]):
                self.errors.append(f"{name}: once: session needs a module without parameters")

    def chart(self, path):
        if path not in self.parsed:
            text = self.files.get(path)
            chart = None
            if text is None:
                self.errors.append(f"{path}: the module does not exist")
            else:
                chart = unique_chart(self.grammar, text)
                if chart is None:
                    self.errors.append(f"{path}: the module has no single parse")
            self.parsed[path] = chart
        return self.parsed[path]

    def has_parameters(self, path):
        chart = self.chart(path)
        return chart is not None and bool(tree_nodes(chart, {"Param", "Params"}))

    def reached(self, name, stack):
        """The operations that the operation name of the prelude can reach."""
        if name in self.reach:
            return self.reach[name]
        if name in stack:
            self.errors.append(f"{name}: the operations of the prelude invoke each other in a cycle")
            return set()
        self.reach[name] = found = self.module_reach(self.operations[name]["module"], stack + (name,), ())
        return found

    def module_reach(self, path, stack, modules):
        """The operations that the module at path can reach."""
        if path in modules:
            return set()
        chart = self.chart(path)
        if chart is None:
            return set()
        tokens = chart.tokens
        aliases = {}
        for _, first, last in tree_nodes(chart, {"Import"}):
            words = [token.text for token in tokens[first:last] if token.kind not in ("NL", "IN", "OUT")]
            match = IMPORT_PATH.match(words[words.index("import") + 1])
            target = match.group(1) if match else ""
            alias = words[-1] if "as" in words else target.rsplit("/", 1)[-1].removesuffix(".rcl")
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
            if not target.startswith(("./", "../")) or resolved.startswith(".."):
                self.errors.append(f"{path}: the module imports {target}, which is not a file of its package")
                continue
            aliases[alias] = "./" + resolved
        found = set()
        for _, first, last in tree_nodes(chart, {"Head"}):
            head = "".join(token.text for token in tokens[first:last])
            parts = head.split(".")
            if parts[0] in aliases and len(parts) == 1:
                found |= self.module_reach(aliases[parts[0]], stack, modules + (path,))
                continue
            if parts[0] in self.sessions and len(parts) > 1:
                head = ".".join(parts[1:])
            if head == "exec.read":
                head = "exec"
            if head in self.operations:
                found.add(head)
                found |= self.reached(head, stack)
            elif any(head in operations(contract) for contract in self.contracts.values()) or head in self.outer:
                found.add(head)
            else:
                self.errors.append(f"{path}: {head} is no operation of a contract, of the prelude or of the package")
        return found


def prelude_errors(profile, contracts, prelude):
    """A profile lists an operation of the prelude only with every operation
    that its module can reach."""
    errors = []
    listed = set(profile.get("prelude", []))
    provided = {name: set(body.get("operations", []))
                for name, body in profile.get("contracts", {}).items()}
    for name in sorted(listed):
        if name not in prelude.operations:
            errors.append(f"no operation {name} in std/prelude/package.yaml")
            continue
        for operation in sorted(prelude.reach.get(name, set())):
            if operation in prelude.operations:
                if operation not in listed:
                    errors.append(f"{name} reaches {operation} of the prelude, which the profile does not list")
                continue
            owners = [contract for contract, body in contracts.items() if operation in operations(body)]
            if not any(operation in provided.get(owner, set()) for owner in owners):
                errors.append(f"{name} reaches {operation}, which the profile does not list")
    return errors


def prelude_fixture(grammar, contracts):
    """The errors of the fixture: the first profile must fail, the second
    must pass."""
    manifest = {"operations": {"package": {"module": "./package.rcl"}}}
    files = {"./package.rcl": 'primary param name: string\n\nexec "apt-get install --yes $name"\n'}
    prelude = Prelude(grammar, manifest, files, contracts)
    without = {"contracts": {"core": {"sessions": ["local"], "operations": ["message"]}}, "prelude": ["package"]}
    with_exec = {"contracts": {"core": {"sessions": ["local"], "operations": ["exec"]}}, "prelude": ["package"]}
    errors = [f"fixture: {error}" for error in prelude.errors]
    if not prelude_errors(without, contracts, prelude):
        errors.append("fixture: a profile with package and without exec passed")
    errors += [f"fixture: {error}" for error in prelude_errors(with_exec, contracts, prelude)]
    return errors


def profile_errors(profile, contracts):
    errors = []
    for name, provided in profile.get("contracts", {}).items():
        contract = contracts.get(name)
        if contract is None:
            errors.append(f"no contract {name}")
            continue
        for session in provided.get("sessions", []):
            if session not in contract.get("sessions", {}):
                errors.append(f"{name}: no session type {session}")
        known = operations(contract)
        for operation in provided.get("operations", []):
            if operation not in known:
                errors.append(f"{name}: no operation {operation}")
    return errors


def single(root, path, errors):
    """The one document of a file, or None and an error."""
    documents = load(path)
    if len(documents) != 1:
        errors.append(f"{path.relative_to(root)}: one document is expected, the file has {len(documents)}")
        return None
    return documents[0]


def checked_contract(validator, contract, codes, core=()):
    """The errors of one contract document."""
    return (schema_errors(validator, contract)
            or contract_errors(contract, core) + function_errors(contract, codes))


def manifests(root, errors):
    """Validate every manifest of std/, and return the valid ones by the name
    of their directory, each with the texts of its modules."""
    validator = Draft202012Validator(json.loads((root / "std/schema.json").read_text(encoding="utf-8")))
    packages = {}
    for path in sorted((root / "std").glob("*/package.yaml")):
        relative = path.relative_to(root)
        manifest = single(root, path, errors)
        if manifest is None:
            continue
        found = schema_errors(validator, manifest)
        errors += [f"{relative}: {error}" for error in found]
        if not found:
            directory = path.parent
            files = {"./" + module.relative_to(directory).as_posix(): module.read_text(encoding="utf-8")
                     for module in sorted(directory.rglob("*.rcl"))}
            packages[directory.name] = (manifest, files)
    if "prelude" not in packages:
        errors.append("std/prelude/package.yaml: no valid manifest of the prelude")
    return packages


def case_manifest_errors(validator, case):
    """The errors of the manifests of the files of std/ of a case."""
    errors = []
    std = case.get("std", {})
    for name, text in sorted(std.items()):
        directory, _, file = name.partition("/")
        if file != "package.yaml":
            continue
        try:
            manifest = yaml.load(text, Loader=StrictLoader)
        except yaml.YAMLError as error:
            errors.append(f"std/{name}: {error}")
            continue
        found = schema_errors(validator, manifest)
        errors += [f"std/{name}: {error}" for error in found]
        if found:
            continue
        if manifest["package"] != f"std/{directory}":
            errors.append(f"std/{name}: the package is not std/{directory}")
        modules = [(f"the module of {operation}", entry["module"])
                   for operation, entry in manifest["operations"].items()]
        if "types" in manifest:
            modules.append(("the module of types", manifest["types"]))
        for what, module in modules:
            if posixpath.normpath(posixpath.join(directory, module)) not in std:
                errors.append(f"std/{name}: {what} is not in std of the case")
    return errors


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    contract_validator = Draft202012Validator(
        json.loads((root / "spec/contracts/schema.json").read_text(encoding="utf-8")))
    profile_validator = Draft202012Validator(
        json.loads((root / "spec/profiles/schema.json").read_text(encoding="utf-8")))
    grammar = Grammar((root / "spec/grammar.ebnf").read_text(encoding="utf-8"))
    codes = set(load(root / "spec/diagnostics.yaml")[0])
    errors = []
    count = 0

    # A session type of any contract can implement an interface of core.
    documents = load(root / "spec/contracts/core.yaml")
    core = set(documents[0].get("interfaces", {})) if len(documents) == 1 and isinstance(documents[0], dict) else set()
    contracts = {}
    for path in sorted((root / "spec/contracts").glob("*.yaml")):
        count += 1
        relative = path.relative_to(root)
        contract = single(root, path, errors)
        if contract is None:
            continue
        found = checked_contract(contract_validator, contract, codes, core)
        if not found:
            contracts[contract["name"]] = contract
        errors += [f"{relative}: {error}" for error in found]

    # Each profile is checked against the contracts of the specification and
    # those of its own case, which no other case sees.
    profiles = []
    for path in sorted((root / "spec/profiles").glob("*.yaml")):
        profile = single(root, path, errors)
        if profile is not None:
            profiles.append((path.relative_to(root), profile, contracts))
    for path in sorted((root / "conformance/check").glob("*.yaml")):
        cases = single(root, path, errors)
        for case in (cases or {}).get("cases", []):
            if "profile" not in case and "contracts" not in case:
                continue
            label = f"{path.relative_to(root)} ({case.get('name')})"
            scope = dict(contracts)
            local = case.get("contracts", [])
            if not isinstance(local, list):
                errors.append(f"{label}: contracts must be a list of contract documents")
                local = []
            for number, contract in enumerate(local, 1):
                count += 1
                found = checked_contract(contract_validator, contract, codes, core)
                if not found:
                    scope[contract["name"]] = contract
                errors += [f"{label}: contract {number}: {error}" for error in found]
            if "profile" in case:
                profiles.append((label, case["profile"], scope))
    std_validator = Draft202012Validator(json.loads((root / "std/schema.json").read_text(encoding="utf-8")))
    for stage in ("check", "run"):
        for path in sorted((root / "conformance" / stage).glob("*.yaml")):
            for case in (single(root, path, []) or {}).get("cases", []):
                if isinstance(case, dict) and isinstance(case.get("std"), dict):
                    label = f"{path.relative_to(root)} ({case.get('name')})"
                    errors += [f"{label}: {error}" for error in case_manifest_errors(std_validator, case)]
    packages = manifests(root, errors)
    prelude = Prelude(grammar, *packages.get("prelude", ({}, {})), contracts)
    errors += [f"std/prelude/{error.removeprefix('./')}" for error in prelude.errors]
    for name, (manifest, files) in sorted(packages.items()):
        if name != "prelude":
            package = Prelude(grammar, manifest, files, contracts, prelude.operations)
            errors += [f"std/{name}/{error.removeprefix('./')}" for error in package.errors]
    for label, profile, scope in profiles:
        count += 1
        found = (schema_errors(profile_validator, profile)
                 or profile_errors(profile, scope) + prelude_errors(profile, scope, prelude))
        errors += [f"{label}: {error}" for error in found]
    errors += prelude_fixture(grammar, contracts)

    for error in errors:
        print(error)
    print(f"{count} contracts and profiles and {len(prelude.operations)} operations of the prelude "
          f"checked, {len(errors)} errors; the fixture of the prelude ran", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
