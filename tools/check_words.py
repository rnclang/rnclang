#!/usr/bin/env python3
"""Check that the normative directories name no implementation.

The specification does not depend on an implementation language. Only the
documents in design/ discuss the implementation. This script searches spec/,
std/ and conformance/ for the words below, in any case, and reports each
place. It is the one file outside design/ that has to name them.

Usage:
    check_words.py [root]      check a checkout
    check_words.py --self-test show that the check finds a word under spec/
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

DIRECTORIES = ["spec", "std", "conformance"]
WORDS = re.compile(r"\b(rust|llvm|cargo|crates?)\b", re.IGNORECASE)


def files(root):
    out = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *DIRECTORIES],
        cwd=root, check=True, capture_output=True,
    ).stdout.decode()
    return sorted(root / p for p in set(out.split("\0")) if p and (root / p).is_file())


def check(root):
    """Print every place that names a word, and return their number."""
    found = 0
    for path in files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = path.read_bytes().decode("latin-1")
        for number, line in enumerate(text.splitlines(), 1):
            for match in WORDS.finditer(line):
                found += 1
                print(f"{path.relative_to(root)}:{number}:{match.start() + 1}: {match.group(0)}")
    return found


def self_test():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        (root / "spec").mkdir()
        (root / "spec" / "clean.md").write_text("Nothing to report.\n", encoding="utf-8")
        if check(root) != 0:
            print("self-test: a clean tree was reported", file=sys.stderr)
            return 1
        (root / "spec" / "language.md").write_text("Written in Rust.\n", encoding="utf-8")
        if check(root) != 1:
            print("self-test: the word under spec/ was not found", file=sys.stderr)
            return 1
    print("self-test: passed", file=sys.stderr)
    return 0


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    found = check(root)
    print(f"{found} places found in {', '.join(DIRECTORIES)}", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
