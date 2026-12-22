#!/usr/bin/env python3
"""Check spec/grammar.ebnf.

The grammar uses the notation of language.md, section 33.1. The script
parses every production and fails if

- a production is defined twice, or its definition does not parse;
- a name is used but is neither a production nor a token that the scanner
  makes (the comment "(* scanner: ... *)");
- a production cannot be reached from the roots (the comment
  "(* roots: ... *)");
- a reachable production cannot derive finite input.

The productivity check handles exact finite exclusions, exclusions from an
infinite language by a finite one, and exclusions from the broad scanner
character classes by at most 4096 strings. Other exclusions fail explicitly.
For example, `A = "x" A` reports `A -> A` because it has no finite base.

Usage: ebnf_check.py [grammar] | --self-test
"""

import re
import sys
from collections import deque
from dataclasses import dataclass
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


@dataclass(frozen=True)
class Expr:
    kind: str
    children: tuple = ()
    value: str = ""
    line: int = 0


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
        """Yield (name, line, used names, expression) for every production."""
        while self.peek()[0] != "end":
            _, name, line = self.take("name")
            self.take("op", "=")
            used = set()
            expression = self.alternatives(used)
            yield name, line, used, expression

    def starts_production(self):
        return self.peek()[0] == "name" and self.peek(1) == ("op", "=", self.peek(1)[2])

    def alternatives(self, used):
        alternatives = [self.sequence(used)]
        while self.peek()[:2] == ("op", "|"):
            self.at += 1
            alternatives.append(self.sequence(used))
        return alternatives[0] if len(alternatives) == 1 else Expr("alt", tuple(alternatives))

    def sequence(self, used):
        terms = []
        while True:
            kind, value, _ = self.peek()
            if kind == "end" or (kind == "op" and value in "|)") or self.starts_production():
                break
            terms.append(self.term(used))
        if not terms:
            raise GrammarError(f"line {self.peek()[2]}: an empty alternative")
        return terms[0] if len(terms) == 1 else Expr("seq", tuple(terms))

    def term(self, used):
        node = self.factor(used)
        while self.peek()[:2] in (("op", "?"), ("op", "*"), ("op", "+")):
            kind = {"?": "opt", "*": "star", "+": "plus"}[self.peek()[1]]
            node = Expr(kind, (node,), line=self.peek()[2])
            self.at += 1
        if self.peek()[:2] == ("op", "-"):
            line = self.peek()[2]
            self.at += 1
            node = Expr("minus", (node, self.factor(used)), line=line)
        return node

    def factor(self, used):
        kind, value, line = self.peek()
        if kind == "name":
            used.add(value)
            self.at += 1
            return Expr("name", value=value, line=line)
        elif kind == "string":
            self.at += 1
            if self.peek()[0] == "range":
                self.at += 1
                end = self.take("string")[1]
                if len(value[1:-1]) != 1 or len(end[1:-1]) != 1 or value[1:-1] > end[1:-1]:
                    raise GrammarError(f"line {line}: a character range needs ordered single-character ends")
                return Expr("range", value=value[1:-1] + "\0" + end[1:-1], line=line)
            return Expr("literal", value=value[1:-1], line=line)
        elif kind == "code":
            self.at += 1
            if int(value[2:], 16) > 0x10FFFF:
                raise GrammarError(f"line {line}: a code point exceeds Unicode")
            return Expr("code", value=value, line=line)
        elif (kind, value) == ("op", "("):
            self.at += 1
            node = self.alternatives(used)
            self.take("op", ")")
            return node
        else:
            raise GrammarError(f"line {line}: unexpected {value!r}")


def finite_strings(node, definitions, scanner, seen=frozenset()):
    """Return an exact small finite language, or None when it is unknown."""
    if node.kind == "literal":
        return {node.value}
    if node.kind == "code":
        return {chr(int(node.value[2:], 16))}
    if node.kind == "range":
        first, last = node.value.split("\0")
        return {chr(code) for code in range(ord(first), ord(last) + 1)}
    if node.kind == "name":
        if node.value in scanner or node.value in seen or node.value not in definitions:
            return None
        return finite_strings(definitions[node.value], definitions, scanner, seen | {node.value})
    if node.kind == "opt":
        values = finite_strings(node.children[0], definitions, scanner, seen)
        return None if values is None else values | {""}
    if node.kind in ("star", "plus"):
        values = finite_strings(node.children[0], definitions, scanner, seen)
        return {""} if values == {""} else None
    if node.kind == "alt":
        out = set()
        for child in node.children:
            values = finite_strings(child, definitions, scanner, seen)
            if values is None:
                return None
            out |= values
            if len(out) > 4096:
                return None
        return out
    if node.kind == "seq":
        out = {""}
        for child in node.children:
            values = finite_strings(child, definitions, scanner, seen)
            if values is None or len(out) * len(values) > 4096:
                return None
            out = {left + right for left in out for right in values}
        return out
    if node.kind == "minus":
        left = finite_strings(node.children[0], definitions, scanner, seen)
        right = finite_strings(node.children[1], definitions, scanner, seen)
        return None if left is None or right is None else left - right
    raise GrammarError(f"line {node.line}: unsupported expression {node.kind}")


def broad_character_set(node, definitions, scanner, seen=frozenset()):
    """Recognize a union containing a scanner class with over 4096 characters."""
    if node.kind == "name":
        if node.value in scanner & {"NonNewline", "StringCharacter", "RawCharacter"}:
            return True
        if node.value in seen or node.value not in definitions:
            return False
        return broad_character_set(definitions[node.value], definitions, scanner,
                                   seen | {node.value})
    return node.kind == "alt" and any(
        broad_character_set(child, definitions, scanner, seen) for child in node.children)


def properties(node, productive, nonempty, infinite, definitions, scanner):
    """Prove finite, nonempty, and infinite derivations from current facts."""
    kind = node.kind
    if kind == "name":
        return (node.value in scanner or node.value in productive,
                node.value in scanner or node.value in nonempty,
                node.value in infinite)
    if kind in ("literal", "code", "range"):
        values = finite_strings(node, definitions, scanner)
        return bool(values), any(values), False
    children = [properties(child, productive, nonempty, infinite, definitions, scanner)
                for child in node.children]
    if kind == "alt":
        return tuple(any(child[index] for child in children) for index in range(3))
    if kind == "seq":
        possible = all(child[0] for child in children)
        return (possible,
                possible and any(child[1] for child in children),
                possible and any(child[2] for child in children))
    if kind == "opt":
        return True, children[0][1], children[0][2]
    if kind == "star":
        return True, children[0][1], children[0][1] or children[0][2]
    if kind == "plus":
        return children[0][0], children[0][1], children[0][1] or children[0][2]
    if kind == "minus":
        left = finite_strings(node.children[0], definitions, scanner)
        right = finite_strings(node.children[1], definitions, scanner)
        if left is not None and right is not None:
            remaining = left - right
            return bool(remaining), any(remaining), False
        if children[0][2] and right is not None:
            return True, True, True
        if right is not None and len(right) <= 4096 and broad_character_set(
                node.children[0], definitions, scanner):
            return True, True, False
        return False, False, False
    raise GrammarError(f"line {node.line}: unsupported expression {kind}")


def unproductive_chain(name, used, productive):
    """Show a short path to a dead end or repeated unproductive rule."""
    paths = deque([[name]])
    while paths:
        path = paths.popleft()
        following = sorted(used.get(path[-1], set()) - productive)
        if not following:
            return " -> ".join(path)
        for next_name in following:
            candidate = path + [next_name]
            if next_name in path:
                return " -> ".join(candidate)
            paths.append(candidate)


def unsupported_exclusions(node, definitions, scanner, productive, nonempty, infinite):
    """Find exclusions whose remaining language cannot be proved here."""
    errors = []
    if node.kind == "minus":
        left, right = node.children
        left_finite = finite_strings(left, definitions, scanner)
        right_finite = finite_strings(right, definitions, scanner)
        if right_finite is None or (left_finite is None
                                    and not properties(left, productive, nonempty, infinite,
                                                       definitions, scanner)[2]
                                    and not broad_character_set(left, definitions, scanner)):
            errors.append(f"line {node.line}: unsupported exclusion; "
                          "the left side must be finite, infinite, or a broad character class, "
                          "and the right side must be finite")
    for child in node.children:
        errors.extend(unsupported_exclusions(child, definitions, scanner,
                                             productive, nonempty, infinite))
    return errors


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
    for name, line, used, _ in productions:
        if name in defined:
            errors.append(f"line {line}: {name} is defined twice")
        if name in scanner:
            errors.append(f"line {line}: {name} is a token of the scanner and a production")
        defined[name] = used
    for name, line, used, _ in productions:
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
    for name, line, _, _ in productions:
        if name not in reached:
            errors.append(f"line {line}: {name} is not used")
    unused_tokens = scanner - set().union(*defined.values())
    for name in sorted(unused_tokens):
        errors.append(f"the scanner token {name} is not used")

    expressions = {name: expression for name, _, _, expression in productions}
    productive = set(scanner)
    nonempty = set(scanner)
    infinite = set()
    changed = True
    while changed:
        before = (len(productive), len(nonempty), len(infinite))
        for name, _, _, expression in productions:
            facts = properties(expression, productive, nonempty, infinite, expressions, scanner)
            for value, found in zip(facts, (productive, nonempty, infinite)):
                if value:
                    found.add(name)
        changed = before != (len(productive), len(nonempty), len(infinite))
    for name, line, _, expression in productions:
        if name in reached and name not in productive:
            chain = unproductive_chain(name, defined, productive)
            errors.append(f"line {line}: {name} cannot derive finite input ({chain})")
        if name in reached:
            errors.extend(unsupported_exclusions(expression, expressions, scanner,
                                                 productive, nonempty, infinite))
    return errors


def self_test():
    def errors(source):
        return check("(* scanner: *)\n(* roots: A *)\n" + source)

    cases = (
        ('A = "x" A\n', ("A cannot derive finite input (A -> A)",)),
        ("A = B\nB = A\n", ("A cannot derive finite input (A -> B -> A)",
                              "B cannot derive finite input (B -> A -> B)")),
        ('A = B\nB = C\nC = "x"\n', ()),
        ('A = "x" A | ""\n', ()),
        ('A = B?\nB = "x" B\n', ("B cannot derive finite input (B -> B)",)),
        ('A = "a"…"z" - "b"\n', ()),
        ('A = "x" - "x"\n', ("A cannot derive finite input (A)",)),
        ('A = B - B\nB = "x" B | "x"\n', ("A cannot derive finite input (A)",
                                           "unsupported exclusion")),
    )
    for source, expected in cases:
        found = errors(source)
        if len(found) != len(expected) or any(
                expected_part not in error for expected_part, error in zip(expected, found)):
            raise AssertionError(f"expected {expected!r}, got {found}: {source}")
    broad = check('(* scanner: NonNewline *)\n(* roots: A *)\nA = NonNewline - "x"\n')
    if broad:
        raise AssertionError(f"expected productive broad character exclusion, got {broad}")
    print(f"{len(cases) + 1} productivity fixtures passed", file=sys.stderr)


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        self_test()
        return 0
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "spec/grammar.ebnf")
    errors = check(path.read_text(encoding="utf-8"))
    for error in errors:
        print(f"{path}: {error}")
    print(f"{len(errors)} errors", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
