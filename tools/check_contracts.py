#!/usr/bin/env python3
"""Check the contract files and the profiles.

Every contract and profile must validate against its schema, including the
contracts and profiles local to a check case. The script also checks these
relationships across the document.

- "primary" and the "sensitive" of a result field name an argument;
- a form of exec has exec on its interface and conditional planning has a
  boolean readOnly argument;
- "default" of an interface names a session type of the file that
  implements the interface, and "implements" names interfaces of the file;
- the "receiver" of a command names an interface of the file;
- a profile names only contracts, session types and operations that exist,
  among those of the specification and those of its own case;
- a signature of a function names each argument and type parameter once,
  only its last argument is variadic, and every code of its errors is in
  spec/diagnostics.yaml;
- a contract file and a profile file hold exactly one document.

Usage: check_contracts.py [root]
"""

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from check_yaml import load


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


def contract_errors(contract):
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
        if receiver is not None and receiver not in interfaces:
            errors.append(f"{name}: the receiver {receiver} is no interface of this file")
    sessions = contract.get("sessions", {})
    for name, body in sessions.items():
        for interface in body.get("implements", []):
            if interface not in interfaces:
                errors.append(f"session {name}: no interface {interface} in this file")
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


def checked_contract(validator, contract, codes):
    """The errors of one contract document."""
    return (schema_errors(validator, contract)
            or contract_errors(contract) + function_errors(contract, codes))


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    contract_validator = Draft202012Validator(
        json.loads((root / "spec/contracts/schema.json").read_text(encoding="utf-8")))
    profile_validator = Draft202012Validator(
        json.loads((root / "spec/profiles/schema.json").read_text(encoding="utf-8")))
    codes = set(load(root / "spec/diagnostics.yaml")[0])
    errors = []
    count = 0

    contracts = {}
    for path in sorted((root / "spec/contracts").glob("*.yaml")):
        count += 1
        relative = path.relative_to(root)
        contract = single(root, path, errors)
        if contract is None:
            continue
        found = checked_contract(contract_validator, contract, codes)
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
                found = checked_contract(contract_validator, contract, codes)
                if not found:
                    scope[contract["name"]] = contract
                errors += [f"{label}: contract {number}: {error}" for error in found]
            if "profile" in case:
                profiles.append((label, case["profile"], scope))
    for label, profile, scope in profiles:
        count += 1
        found = schema_errors(profile_validator, profile) or profile_errors(profile, scope)
        errors += [f"{label}: {error}" for error in found]

    for error in errors:
        print(error)
    print(f"{count} contracts and profiles checked, {len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
