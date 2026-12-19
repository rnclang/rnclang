#!/usr/bin/env python3
"""Check the contract files and the profiles.

Every file spec/contracts/*.yaml must validate against
spec/contracts/schema.json, and every profile against
spec/profiles/schema.json: the files in spec/profiles/ and the key "profile"
of the check cases in conformance/check/. The script also checks what a
schema cannot express:

- "primary" and the "sensitive" of a result field name an argument;
- "default" of an interface names a session type of the file that
  implements the interface, and "implements" names interfaces of the file;
- a profile names only contracts, session types and operations that exist.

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
    for interface, body in contract.get("interfaces", {}).items():
        commands += list(body.get("commands", {}).items())
    for name, command in commands:
        arguments = command.get("arguments", {})
        primary = command.get("primary")
        if primary is not None and primary not in arguments:
            errors.append(f"{name}: the primary argument {primary} is not an argument")
        for field, body in command.get("result", {}).items():
            level = body.get("sensitive")
            if isinstance(level, str) and level not in arguments:
                errors.append(f"{name}: the result field {field} names no argument {level}")
    interfaces = contract.get("interfaces", {})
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


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    contract_validator = Draft202012Validator(
        json.loads((root / "spec/contracts/schema.json").read_text(encoding="utf-8")))
    profile_validator = Draft202012Validator(
        json.loads((root / "spec/profiles/schema.json").read_text(encoding="utf-8")))
    errors = []
    count = 0

    contracts = {}
    for path in sorted((root / "spec/contracts").glob("*.yaml")):
        count += 1
        relative = path.relative_to(root)
        contract = load(path)[0]
        found = schema_errors(contract_validator, contract)
        if not found:
            found = contract_errors(contract)
            contracts[contract["name"]] = contract
        errors += [f"{relative}: {error}" for error in found]

    profiles = [(path.relative_to(root), load(path)[0]) for path in sorted((root / "spec/profiles").glob("*.yaml"))]
    for path in sorted((root / "conformance/check").glob("*.yaml")):
        for case in load(path)[0].get("cases", []):
            if "profile" in case:
                profiles.append((f"{path.relative_to(root)} ({case.get('name')})", case["profile"]))
    for label, profile in profiles:
        count += 1
        found = schema_errors(profile_validator, profile) or profile_errors(profile, contracts)
        errors += [f"{label}: {error}" for error in found]

    for error in errors:
        print(error)
    print(f"{count} contracts and profiles checked, {len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
