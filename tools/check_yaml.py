#!/usr/bin/env python3
"""Check that every YAML file of the repository parses.

A mapping with the same key twice is an error too: the parser would keep the
last value silently, and a conformance case or a contract would lose data.

Usage: check_yaml.py --self-test
       check_yaml.py [root]
"""

import re
import subprocess
import sys
from pathlib import Path

import yaml


BOOLEAN = re.compile(r"(?:true|True|TRUE|false|False|FALSE)\Z")


class StrictLoader(yaml.SafeLoader):
    """A safe loader that reads YAML 1.2 Booleans and rejects duplicate keys."""

    # Replace only the implicit Boolean rule. The default table belongs to
    # SafeLoader, which other readers in the same process may still use.
    yaml_implicit_resolvers = {
        first: [(tag, BOOLEAN if tag == "tag:yaml.org,2002:bool" else pattern)
                for tag, pattern in rules]
        for first, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }


def construct_mapping(loader, node, deep=False):
    keys = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in keys:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping", node.start_mark,
                f"found the key {key!r} twice", key_node.start_mark,
            )
        keys.add(key)
    return loader.construct_mapping(node, deep=deep)


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)


def yaml_files(root):
    out = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "*.yaml", "*.yml"],
        cwd=root, check=True, capture_output=True,
    ).stdout.decode()
    return sorted(root / p for p in set(out.split("\0")) if p and (root / p).is_file())


def load(path):
    """Parse a file strictly and return its documents."""
    with path.open(encoding="utf-8") as stream:
        return list(yaml.load_all(stream, Loader=StrictLoader))


def self_test():
    words = "yes Yes YES no No NO on On ON off Off OFF".split()
    text = "[" + ", ".join(words) + ', "true", "false", true, True, TRUE, false, False, FALSE]'
    values = yaml.load(text, Loader=StrictLoader)
    if values != words + ["true", "false"] + [True] * 3 + [False] * 3:
        raise ValueError(f"unexpected Boolean or string in {values!r}")
    keys = yaml.load("{yes: on, true: off}", Loader=StrictLoader)
    if keys != {"yes": "on", True: "off"}:
        raise ValueError("the words changed in a mapping")
    for duplicate in ('{yes: a, "yes": b}', "{True: a, true: b}"):
        try:
            yaml.load(duplicate, Loader=StrictLoader)
        except yaml.constructor.ConstructorError:
            continue
        raise ValueError(f"accepted a duplicate key in {duplicate}")


def main():
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        return 0
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    errors = 0
    files = yaml_files(root)
    for path in files:
        try:
            load(path)
        except (yaml.YAMLError, UnicodeDecodeError) as err:
            errors += 1
            print(f"{path.relative_to(root)}: {err}")
    print(f"{len(files)} files checked, {errors} with errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
