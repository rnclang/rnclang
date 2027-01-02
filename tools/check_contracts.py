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
- "profile" of a session type names an argument of the type: a session for
  the form "session", and for the form "argument" a string with a default
  and an enum whose values are names of profiles of spec/profiles
  (contracts/README.md, section "The profile of a session type");
- a profile names only contracts, session types and operations that exist,
  among those of the specification and those of its own case; a profile of
  "profiles" of a check case has the name of its key;
- a signature of a function names each argument and type parameter once,
  only its last argument is variadic, and every code of its errors is in
  spec/diagnostics.yaml;
- the default of a field and of an argument is in the notation of values.md,
  section 16: a map is {$map: ...}, never a record, and a float, a duration,
  a datetime and bytes have their marker;
- a contract file and a profile file hold exactly one document;
- every manifest of std/ validates against spec/project/package.schema.json,
  every module of
  a manifest of std/ has one parse, a module of "once: session" has no
  parameter, and every operation that such a module can reach exists: an
  operation of a contract, of the prelude or of its own package;
- a profile lists an operation of the prelude only with every operation that
  its module can reach (language.md, section 13.16);
- every manifest in "std" of a check or run case validates against
  spec/project/package.schema.json, has the name of its directory, and names
  modules that the case has;
- the example project of spec/project/example validates against the schemas
  of spec/project, its modules have one parse, the names of its lint levels
  are rules of spec/diagnostics.yaml, and the digest of its package, computed
  by project.md, section 5, is the digest of its lock file and of project.md
  with every line of the list;
- in the files of a check or run case, runcil.yaml, runcil.lock and every
  package.yaml validate against their schemas, and the digest of a package
  below .runcil/packages/ is that of the lock file unless the case expects
  RCL2102. The manifest of a case that expects RCL2111 is left out.
  A case for an invalid manifest value (RCL6103) must have one schema
  error at that value;
- every schema of spec/history is valid, and every line of the JSON blocks of
  the section "The record of a run" of spec/tool.md validates against the
  schema of its kind, with every kind among them.

A fixture shows that the last check fails for a profile that lists an
operation of the prelude whose module runs exec, and not exec.

Usage: check_contracts.py [root]
"""

import hashlib
import json
import posixpath
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from case_outputs import strip_nullable
from check_cases import map_errors, value_errors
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
        errors += managed_errors(name, command, {argument: str(body.get("type"))
                                                 for argument, body in arguments.items()})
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


# The types of the arguments that can name a thing.
KEY_TYPE = re.compile(r"^(string|int|bool)\??$")
KEY_LIST = re.compile(r"^list\[(string|int|bool)\]\??$")


# The kinds of the prelude (spec/contracts/README.md).
KINDS = {"file", "directory", "package", "service", "user", "group"}


def managed_errors(name, entry, types, package=None):
    """The errors of the key "manages" of an operation. types holds the types
    of its arguments, or of the parameters of its module. package is the name
    of the package of the operation."""
    errors = []
    lists = 0
    thing = entry.get("manages", {}).get("kind")
    if thing is not None and thing not in KINDS and (package is None or not thing.startswith(package + "/")):
        errors.append(f"{name}: the kind {thing} is not one of the prelude and does not stand behind the name of the package")
    for argument in entry.get("manages", {}).get("key", []):
        kind = types.get(argument)
        if kind is None:
            errors.append(f"{name}: the key of manages names {argument}, which is no argument")
        elif KEY_LIST.match(kind):
            lists += 1
        elif not KEY_TYPE.match(kind):
            errors.append(f"{name}: the argument {argument} of the type {kind} cannot name a thing")
    if lists > 1:
        errors.append(f"{name}: the key of manages has more than one list")
    return errors


SESSION_TYPE = re.compile(r"^session\[[A-Za-z_][A-Za-z0-9_]*\]$")


def session_profile_errors(contract, profiles):
    """The errors of the key "profile" of the session types of a contract.
    profiles holds the names of the profiles of the specification."""
    errors = []
    for name, body in contract.get("sessions", {}).items():
        source = body.get("profile")
        if not isinstance(source, dict):
            continue
        arguments = body.get("arguments", {})
        (form, argument), = source.items()
        declared = arguments.get(argument)
        if declared is None:
            errors.append(f"session {name}: profile names no argument {argument}")
        elif form == "session":
            if not SESSION_TYPE.fullmatch(str(declared.get("type"))):
                errors.append(f"session {name}: the argument {argument} of profile is no session")
        else:
            values = declared.get("enum")
            if declared.get("type") != "string" or not values or declared.get("default") not in values:
                errors.append(f"session {name}: the argument {argument} of profile must be a string "
                              "with an enum and a default among its values")
                continue
            for value in values:
                if value not in profiles:
                    errors.append(f"session {name}: {argument} names {value}, which is no profile of spec/profiles")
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


def declarations(contract):
    """What can have a default in a contract, each with its place: the fields
    of the record types, and the arguments of the operations, the session types
    and the functions."""
    for name, record in contract.get("types", {}).items():
        for field, body in record.get("fields", {}).items():
            yield f"type {name}: the field {field}", body
    tables = [("", contract.get("commands", {})), ("session ", contract.get("sessions", {}))]
    tables += [(f"{interface}.", body.get("commands", {}))
               for interface, body in contract.get("interfaces", {}).items()]
    for prefix, table in tables:
        for name, body in table.items():
            for argument, declared in body.get("arguments", {}).items():
                yield f"{prefix}{name}: the argument {argument}", declared
    for name, function in contract.get("functions", {}).items():
        for signature in function.get("overloads", [function]):
            for declared in signature.get("arguments", []):
                yield f"{name}: the argument {declared['name']}", declared


# The types whose values always have a marker (values.md, section 16).
MARKED_TYPES = {"float", "duration", "datetime", "bytes"}


def default_errors(contract, contracts):
    """The defaults of a contract that are not in the notation of values.md,
    section 16. contracts holds the contracts whose record types the contract
    can name besides its own."""
    types = {name: {field: body["type"] for field, body in record.get("fields", {}).items()}
             for document in [*contracts, contract]
             for name, record in document.get("types", {}).items()}
    errors = []
    for place, declared in declarations(contract):
        value = declared.get("default")
        if value is None:
            continue
        kind = strip_nullable(declared["type"])
        where = f"{place}: default"
        found = value_errors(value, where) or map_errors(value, kind, types, where)
        if not found and kind in MARKED_TYPES and not (isinstance(value, dict) and set(value) == {f"${kind}"}):
            found = [f"{where}: a value of the type {kind} is {{${kind}: ...}}, not {value!r}"]
        errors += found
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
        self.package = manifest.get("package")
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
            if "manages" in entry:
                self.errors += managed_errors(name, entry, self.parameter_types(entry["module"]), self.package)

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

    def parameter_types(self, path):
        """The type of each parameter of the module at path, as its text. A
        type that comes from the default is empty. The parameters that embed
        gives are left out, so no key can name them."""
        chart = self.chart(path)
        types = {}
        for _, first, last in tree_nodes(chart, {"Param", "ParamEntry"}) if chart is not None else ():
            words = [token.text for token in chart.tokens[first:last] if token.kind not in ("NL", "IN", "OUT")]
            if words[0] == "embed":
                continue
            end = words.index("=") if "=" in words else len(words)
            colon = words.index(":", 0, end) if ":" in words[:end] else end
            types[words[colon - 1]] = "".join(words[colon + 1:end])
        return types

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


def checked_contract(validator, contract, codes, contracts=(), core=(), profiles=()):
    """The errors of one contract document. contracts holds the contracts
    whose record types it can name, core among them."""
    return (schema_errors(validator, contract)
            or contract_errors(contract, core) + session_profile_errors(contract, profiles)
            + function_errors(contract, codes) + default_errors(contract, contracts))


def standard_manifest_errors(validator, manifest):
    """The schema cannot compare names in two different mappings."""
    errors = schema_errors(validator, manifest)
    if errors:
        return errors
    constants = manifest.get("constants", {})
    for operation in manifest["operations"]:
        name = operation.split(".")[0]
        if name in constants:
            errors.append(f"constant {name} hides operation {operation}")
    return errors


def manifests(root, errors):
    """Validate every manifest of std/, and return the valid ones by the name
    of their directory, each with the texts of its modules."""
    validator = project_validators(root)["package.yaml"]
    packages = {}
    for path in sorted((root / "std").glob("*/package.yaml")):
        relative = path.relative_to(root)
        manifest = single(root, path, errors)
        if manifest is None:
            continue
        found = standard_manifest_errors(validator, manifest)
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
        found = standard_manifest_errors(validator, manifest)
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


PROJECT_SCHEMAS = {
    "runcil.yaml": "runcil.schema.json",
    "runcil.lock": "lock.schema.json",
    "package.yaml": "package.schema.json",
}
PACKAGE_DIRECTORY = re.compile(r"^\.runcil/packages/([^/]+/[^/]+)/(.+)$")


def project_validators(root):
    """A validator for each file of project.md, by its name. The schemas
    refer to each other by their ids."""
    schemas = {name: json.loads((root / "spec/project" / schema).read_text(encoding="utf-8"))
               for name, schema in PROJECT_SCHEMAS.items()}
    registry = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas.values())
    return {name: Draft202012Validator(schema, registry=registry) for name, schema in schemas.items()}


def digest_lines(files):
    """The lines of project.md, section 5, for files that map a path relative
    to the directory of a package to its bytes."""
    return "".join(f"{hashlib.sha256(files[path]).hexdigest()}  {path}\n"
                   for path in sorted(files, key=lambda path: path.encode("utf-8")))


def digest(files):
    """The digest of a package (project.md, section 5)."""
    return hashlib.sha256(digest_lines(files).encode("utf-8")).hexdigest()


def project_file_errors(validators, files, invalid_at=None):
    """The errors of runcil.yaml, runcil.lock and every package.yaml among
    files, which map a path from the root of a project to a text, and the
    documents that are valid by their path."""
    errors, documents = [], {}
    for path, text in sorted(files.items()):
        name = posixpath.basename(path) if path.endswith("/package.yaml") else path
        if name not in validators:
            continue
        try:
            document = yaml.load(text, Loader=StrictLoader)
        except yaml.YAMLError as error:
            errors.append(f"{path}: {error}")
            continue
        found = schema_errors(validators[name], document)
        if path == "runcil.yaml" and invalid_at:
            # The fixture must fail for the specified value. Check the
            # original YAML position, independent of the diagnostic text.
            if len(found) == 1:
                error = next(validators[name].iter_errors(document))
                node = yaml.compose(text, Loader=StrictLoader)
                for key in error.absolute_path:
                    if isinstance(node, yaml.MappingNode):
                        node = next(v for k, v in node.value if k.value == key)
                    else:
                        node = node.value[key]
                mark = node.start_mark
                if f"{mark.line + 1}:{mark.column + 1}" == invalid_at:
                    continue
            errors.append(f"{path}: expected one schema error at {invalid_at}")
        errors += [f"{path}: {error}" for error in found]
        if not found:
            documents[path] = document
    return errors, documents


def lock_errors(documents, files, expected):
    """The errors of the digests of the packages below .runcil/packages/, by
    the lock file. expected is true if a digest may differ."""
    packages = {}
    for path, data in files.items():
        match = PACKAGE_DIRECTORY.match(path)
        if match:
            packages.setdefault(match.group(1), {})[match.group(2)] = data
    lock = documents.get("runcil.lock", {}).get("packages", {})
    errors = []
    for name, content in sorted(packages.items()):
        manifest = documents.get(f".runcil/packages/{name}/package.yaml")
        if manifest is not None and manifest["package"] != name:
            errors.append(f".runcil/packages/{name}/package.yaml: the package is not {name}")
        if name in lock and lock[name]["sha256"] != digest(content) and not expected:
            errors.append(f".runcil/packages/{name}: the digest is {digest(content)}, "
                          f"and the lock file has {lock[name]['sha256']}")
    return errors


def case_project_errors(validators, case):
    """The errors of the files of project.md among the files of a case."""
    files = case["files"]
    if not all(isinstance(text, str) for text in files.values()):
        return []
    # A tool with another version than the project accepts need not know every
    # key of the manifest (project.md, section 2.6).
    if (case.get("error") or {}).get("code") == "RCL2111":
        files = {path: text for path, text in files.items() if path != "runcil.yaml"}
    diagnostic = case.get("error") or {}
    invalid_at = None
    if diagnostic.get("code") == "RCL6103" and diagnostic.get("file") == "runcil.yaml":
        invalid_at = diagnostic["at"]
    errors, documents = project_file_errors(validators, files, invalid_at)
    expected = (case.get("error") or {}).get("code") == "RCL2102"
    return errors + lock_errors(documents, {path: text.encode("utf-8") for path, text in files.items()}, expected)


def example_errors(root, validators, grammar, contracts, prelude_operations):
    """The errors of the example project of project.md."""
    base = root / "spec/project/example"
    data = {path.relative_to(base).as_posix(): path.read_bytes()
            for path in sorted(base.rglob("*")) if path.is_file()}
    errors, documents = project_file_errors(
        validators, {path: content.decode("utf-8") for path, content in data.items()
                     if path in ("runcil.yaml", "runcil.lock") or path.endswith("/package.yaml")})
    errors += lock_errors(documents, data, False)
    rules = {entry.get("rule") for entry in (load(root / "spec/diagnostics.yaml")[0] or {}).values()
             if isinstance(entry, dict)}
    for rule in documents.get("runcil.yaml", {}).get("lint", {}):
        if rule not in rules:
            errors.append(f"runcil.yaml: lint: {rule} is no rule of spec/diagnostics.yaml")
    text = (root / "spec/project.md").read_text(encoding="utf-8")
    lock = documents.get("runcil.lock", {}).get("packages", {})
    for name in sorted(lock):
        prefix = f".runcil/packages/{name}/"
        content = {path.removeprefix(prefix): value for path, value in data.items() if path.startswith(prefix)}
        if not content:
            errors.append(f"{prefix}: the package of the lock file is missing")
            continue
        if digest(content) not in text or digest_lines(content) not in text:
            errors.append(f"spec/project.md: the digest {digest(content)} of {name} or its lines are missing")
        manifest = documents.get(prefix + "package.yaml")
        if manifest is not None:
            modules = {"./" + path: value.decode("utf-8") for path, value in content.items() if path.endswith(".rcl")}
            package = Prelude(grammar, manifest, modules, contracts, prelude_operations)
            errors += [f"{prefix}{error.removeprefix('./')}" for error in package.errors]
    if "main.rcl" not in data or unique_chart(grammar, data["main.rcl"].decode("utf-8")) is None:
        errors.append("main.rcl: the entry file is missing or has no single parse")
    return [f"spec/project/example/{error}" if not error.startswith("spec/") else error for error in errors]


DESCRIPTION_SECTION = "### Description\n"


def description_errors(root):
    """The errors of the example description of tool.md against its schema and
    its scenario."""
    schema = json.loads((root / "spec/program/description.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    text = (root / "spec/tool.md").read_text(encoding="utf-8")
    if text.count(DESCRIPTION_SECTION) != 1:
        return ["spec/tool.md: the section \"Description\" is missing"]
    # A documentation comment of the scenario looks like a heading, so the
    # section has no end here: its two blocks are the next ones.
    section = text.split(DESCRIPTION_SECTION, 1)[1]
    blocks = dict(re.findall(r"^```(rcl|json)\n(.*?)^```$", section, re.M | re.S)[:2])
    if set(blocks) != {"rcl", "json"}:
        return ["spec/tool.md: the section \"Description\" needs a scenario and its description"]
    try:
        document = json.loads(blocks["json"])
    except json.JSONDecodeError as err:
        return [f"spec/tool.md: the example description: {err}"]
    errors = [f"spec/tool.md: the example description: {error}"
              for error in schema_errors(Draft202012Validator(schema), document)]
    digest = hashlib.sha256(blocks["rcl"].encode("utf-8")).hexdigest()
    if not errors and digest not in document["program"]["files"].values():
        errors.append("spec/tool.md: the example description does not have the SHA-256 of its scenario")
    return errors


RECORD_KINDS = ("start", "step", "handler", "host", "end")
RECORD_SECTION = "## The record of a run\n"


def record_errors(root):
    """The errors of the example record of tool.md against the schemas of the
    lines of a record."""
    validators = {}
    errors = []
    for kind in RECORD_KINDS:
        schema = json.loads((root / f"spec/history/{kind}.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validators[kind] = Draft202012Validator(schema)
    text = (root / "spec/tool.md").read_text(encoding="utf-8")
    if text.count(RECORD_SECTION) != 1:
        return ["spec/tool.md: the section \"The record of a run\" is missing"]
    section = text.split(RECORD_SECTION, 1)[1].split("\n## ", 1)[0]
    seen = set()
    for block in re.findall(r"^```json\n(.*?)^```$", section, re.M | re.S):
        for line in block.splitlines():
            label = f"spec/tool.md: record line {line[:40]!r}"
            try:
                document = json.loads(line)
            except json.JSONDecodeError as err:
                errors.append(f"{label}: {err}")
                continue
            kind = document.get("record") if isinstance(document, dict) else None
            if kind not in validators:
                errors.append(f"{label}: no kind of line")
                continue
            seen.add(kind)
            errors += [f"{label}: {error}" for error in schema_errors(validators[kind], document)]
    errors += [f"spec/tool.md: the example record has no line of the kind {kind}"
               for kind in RECORD_KINDS if kind not in seen]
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

    # The profiles of the specification, by name. A session type names one
    # of them (contracts/README.md).
    named = {}
    for path in sorted((root / "spec/profiles").glob("*.yaml")):
        profile = single(root, path, errors)
        if isinstance(profile, dict):
            named[profile.get("name")] = path.relative_to(root)
            if profile.get("name") != path.stem:
                errors.append(f"{path.relative_to(root)}: the name of the profile is not the name of its file")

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
        found = checked_contract(contract_validator, contract, codes, contracts.values(), core, named)
        if not found:
            contracts[contract["name"]] = contract
        errors += [f"{relative}: {error}" for error in found]

    # Each profile is checked against the contracts of the specification and
    # those of its own case, which no other case sees.
    profiles = []
    for path in sorted((root / "spec/profiles").glob("*.yaml")):
        profile = single(root, path, [])
        if profile is not None:
            profiles.append((path.relative_to(root), profile, contracts))
    for path in sorted((root / "conformance/check").glob("*.yaml")):
        cases = single(root, path, errors)
        for case in (cases or {}).get("cases", []):
            if "profile" not in case and "profiles" not in case and "contracts" not in case:
                continue
            label = f"{path.relative_to(root)} ({case.get('name')})"
            scope = dict(contracts)
            local = case.get("contracts", [])
            if not isinstance(local, list):
                errors.append(f"{label}: contracts must be a list of contract documents")
                local = []
            for number, contract in enumerate(local, 1):
                count += 1
                found = checked_contract(contract_validator, contract, codes, contracts.values(), core, named)
                if not found:
                    scope[contract["name"]] = contract
                errors += [f"{label}: contract {number}: {error}" for error in found]
            if "profile" in case:
                profiles.append((label, case["profile"], scope))
            # The profiles of a case by name (conformance/README.md). A name
            # that the case does not give has the profile of the
            # specification, so a session of the case can name it.
            by_name = case.get("profiles", {})
            if not isinstance(by_name, dict):
                errors.append(f"{label}: profiles must be a mapping from names to profiles")
                by_name = {}
            for name, profile in by_name.items():
                profiles.append((f"{label}, profile {name}", profile, scope))
                if isinstance(profile, dict) and profile.get("name") != name:
                    errors.append(f"{label}, profile {name}: the name of the profile is not its key")
            if "os" in case and case["os"] not in set(by_name) | set(named):
                errors.append(f"{label}: os names no profile of the case or of the specification")
    validators = project_validators(root)
    std_validator = validators["package.yaml"]
    for stage in ("check", "run"):
        for path in sorted((root / "conformance" / stage).glob("*.yaml")):
            for case in (single(root, path, []) or {}).get("cases", []):
                if isinstance(case, dict) and isinstance(case.get("std"), dict):
                    label = f"{path.relative_to(root)} ({case.get('name')})"
                    errors += [f"{label}: {error}" for error in case_manifest_errors(std_validator, case)]
                if isinstance(case, dict) and isinstance(case.get("files"), dict):
                    label = f"{path.relative_to(root)} ({case.get('name')})"
                    errors += [f"{label}: {error}" for error in case_project_errors(validators, case)]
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
    errors += example_errors(root, validators, grammar, contracts, prelude.operations)
    errors += record_errors(root)
    errors += description_errors(root)

    for error in errors:
        print(error)
    print(f"{count} contracts and profiles and {len(prelude.operations)} operations of the prelude "
          f"checked, {len(errors)} errors; the fixture of the prelude ran", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
