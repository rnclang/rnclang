#!/usr/bin/env python3
"""Check spec/grammar.ebnf.

The grammar uses the notation of language.md, section 33.1. The script
parses every production and fails if

- a production is defined twice, or its definition does not parse;
- a name is used but is neither a production nor a token that the scanner
  makes (the comment "(* scanner: ... *)");
- a production cannot be reached from the roots (the comment
  "(* roots: ... *)").

Usage: ebnf_check.py [grammar]
"""

import re
import sys
from pathlib import Path

TOKEN = re.compile(
    r"""
    (?P<comment>\(\*.*?\*\))
    | (?P<string>"[^"\n]*")
    | (?P<code>U\+[0-9A-F]{4,6})
    | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
    | (?P<range>…)
    | (?P<op>[=|()?*+-])
    | (?P<space>\s+)
    | (?P<other>.)
    """,
    re.VERBOSE | re.DOTALL,
)
MARKED = re.compile(r"^\(\*\s*(scanner|roots):(.*?)\*\)$", re.DOTALL)


class GrammarError(Exception):
    pass


def tokenize(text):
    """Return the tokens as (kind, text, line) and the marked comments."""
    tokens = []
    marked = {}
    line = 1
    for match in TOKEN.finditer(text):
        kind, value = match.lastgroup, match.group()
        if kind == "comment":
            found = MARKED.match(value)
            if found:
                if found.group(1) in marked:
                    raise GrammarError(f"line {line}: a second comment {found.group(1)!r}")
                marked[found.group(1)] = found.group(2).split()
        elif kind == "other":
            raise GrammarError(f"line {line}: unexpected character {value!r}")
        elif kind != "space":
            tokens.append((kind, value, line))
        line += value.count("\n")
    return tokens, marked


class Parser:
    """Parse the productions of a token list."""

    def __init__(self, tokens):
        self.tokens = tokens
        self.at = 0

    def peek(self, offset=0):
        index = self.at + offset
        return self.tokens[index] if index < len(self.tokens) else ("end", "", 0)

    def take(self, kind, value=None):
        token = self.peek()
        if token[0] != kind or (value is not None and token[1] != value):
            raise GrammarError(f"line {token[2]}: expected {value or kind}, found {token[1]!r}")
        self.at += 1
        return token

    def productions(self):
        """Yield (name, line, used names) for every production."""
        while self.peek()[0] != "end":
            _, name, line = self.take("name")
            self.take("op", "=")
            used = set()
            self.alternatives(used)
            yield name, line, used

    def starts_production(self):
        return self.peek()[0] == "name" and self.peek(1) == ("op", "=", self.peek(1)[2])

    def alternatives(self, used):
        self.sequence(used)
        while self.peek()[:2] == ("op", "|"):
            self.at += 1
            self.sequence(used)

    def sequence(self, used):
        count = 0
        while True:
            kind, value, _ = self.peek()
            if kind == "end" or (kind == "op" and value in "|)") or self.starts_production():
                break
            self.term(used)
            count += 1
        if count == 0:
            raise GrammarError(f"line {self.peek()[2]}: an empty alternative")

    def term(self, used):
        self.factor(used)
        while self.peek()[:2] in (("op", "?"), ("op", "*"), ("op", "+")):
            self.at += 1
        if self.peek()[:2] == ("op", "-"):
            self.at += 1
            self.factor(used)

    def factor(self, used):
        kind, value, line = self.peek()
        if kind == "name":
            used.add(value)
            self.at += 1
        elif kind == "string":
            self.at += 1
            if self.peek()[0] == "range":
                self.at += 1
                self.take("string")
        elif kind == "code":
            self.at += 1
        elif (kind, value) == ("op", "("):
            self.at += 1
            self.alternatives(used)
            self.take("op", ")")
        else:
            raise GrammarError(f"line {line}: unexpected {value!r}")


def check(text):
    """Return the list of errors of a grammar."""
    try:
        tokens, marked = tokenize(text)
        productions = list(Parser(tokens).productions())
    except GrammarError as error:
        return [str(error)]
    errors = []
    for key in ("scanner", "roots"):
        if key not in marked:
            errors.append(f"the comment (* {key}: ... *) is missing")
    scanner = set(marked.get("scanner", []))
    roots = marked.get("roots", [])

    defined = {}
    for name, line, used in productions:
        if name in defined:
            errors.append(f"line {line}: {name} is defined twice")
        if name in scanner:
            errors.append(f"line {line}: {name} is a token of the scanner and a production")
        defined[name] = used
    for name, line, used in productions:
        for missing in sorted(used - defined.keys() - scanner):
            errors.append(f"line {line}: {name} uses {missing}, which is not defined")
    for root in roots:
        if root not in defined:
            errors.append(f"the root {root} is not defined")

    reached = set()
    todo = [root for root in roots if root in defined]
    while todo:
        name = todo.pop()
        if name in reached:
            continue
        reached.add(name)
        todo.extend(used for used in defined[name] if used in defined)
    for name, line, _ in productions:
        if name not in reached:
            errors.append(f"line {line}: {name} is not used")
    unused_tokens = scanner - set().union(*defined.values())
    for name in sorted(unused_tokens):
        errors.append(f"the scanner token {name} is not used")
    return errors


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "spec/grammar.ebnf")
    errors = check(path.read_text(encoding="utf-8"))
    for error in errors:
        print(f"{path}: {error}")
    print(f"{len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
