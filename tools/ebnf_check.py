#!/usr/bin/env python3
"""Check spec/grammar.ebnf.

The grammar uses the notation of language.md, section 33.1. The script
parses every production and fails if

- a production is defined twice, or its definition does not parse;
- a name is used but is neither a production nor a token that the scanner
  makes (the comment "(* scanner: ... *)");
- a production cannot be reached from the roots (the comment
  "(* roots: ... *)");
- a reachable production cannot derive finite input;
- a repeated operand can derive empty input;
- recursion can revisit a production without consuming input.

The productivity check handles exact finite exclusions, exclusions from an
infinite language proved by repetition, and exclusions from the broad scanner
character classes by at most 4096 strings in total. Other exclusions,
including recursion-derived infinite languages, fail explicitly.
For example, `A = "x" A` reports `A -> A` because it has no finite base.
Nullability is solved by dependency component. An exclusion cycle that makes
nullability indeterminate fails explicitly.

Usage: ebnf_check.py [grammar] | --self-test
"""

import re
import sys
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
        if ord(last) - ord(first) + 1 > 4096:
            return None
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
        if values is None or values - {""}:
            return None
        return {""} if node.kind == "star" else values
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


def broad_exclusions(node, definitions, scanner, seen=frozenset()):
    """Return removed strings from one broad scanner character branch."""
    if node.kind == "name":
        if node.value in scanner & {"NonNewline", "StringCharacter", "RawCharacter"}:
            return set()
        if node.value in seen or node.value not in definitions:
            return None
        return broad_exclusions(definitions[node.value], definitions, scanner,
                                seen | {node.value})
    if node.kind == "alt":
        branches = [broad_exclusions(child, definitions, scanner, seen)
                    for child in node.children]
        return min((branch for branch in branches if branch is not None),
                   key=len, default=None)
    if node.kind == "minus":
        removed = broad_exclusions(node.children[0], definitions, scanner, seen)
        right = finite_strings(node.children[1], definitions, scanner, seen)
        if removed is None or right is None or len(removed | right) > 4096:
            return None
        return removed | right
    return None


def properties(node, productive, nonempty, infinite, definitions, scanner,
               assume_unknown=False):
    """Prove finite, nonempty, and infinite derivations from current facts."""
    kind = node.kind
    if kind == "name":
        return (node.value in scanner or node.value in productive,
                node.value in scanner or node.value in nonempty,
                node.value in infinite)
    if kind == "range":
        return True, True, False
    if kind in ("literal", "code"):
        values = finite_strings(node, definitions, scanner)
        return bool(values), any(values), False
    children = [properties(child, productive, nonempty, infinite, definitions, scanner,
                           assume_unknown)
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
        removed = broad_exclusions(node.children[0], definitions, scanner)
        if right is not None and removed is not None and len(removed | right) <= 4096:
            return True, True, False
        if assume_unknown and children[0][0]:
            return True, True, False
        return False, False, False
    raise GrammarError(f"line {node.line}: unsupported expression {kind}")


def blocking_names(node, possible, nonempty, infinite, definitions, scanner):
    """Find named references that prevent a finite derivation."""
    if node.kind == "name":
        return {node.value} if node.value not in possible else set()
    if node.kind in ("opt", "star"):
        return set()
    if node.kind == "minus":
        children = node.children[:1]
    else:
        children = node.children
    return set().union(*(blocking_names(child, possible, nonempty, infinite,
                                        definitions, scanner)
                         for child in children
                         if not properties(child, possible, nonempty, infinite,
                                           definitions, scanner, assume_unknown=True)[0]))


def unproductive_chain(name, expressions, possible, nonempty, infinite, scanner):
    """Follow one blocking reference to a dead end or repeated rule."""
    path = [name]
    while True:
        current = path[-1]
        if current not in expressions:
            return " -> ".join(path)
        following = sorted(blocking_names(expressions[current], possible, nonempty,
                                          infinite, expressions, scanner))
        if not following:
            return " -> ".join(path)
        path.append(following[0])
        if path[-1] in path[:-1]:
            return " -> ".join(path)


def nullable(node, nullable_names):
    """Whether an expression can derive empty input from known nullable names."""
    if node.kind == "name":
        return node.value in nullable_names
    if node.kind == "literal":
        return node.value == ""
    if node.kind in ("code", "range"):
        return False
    if node.kind == "alt":
        return any(nullable(child, nullable_names) for child in node.children)
    if node.kind == "seq":
        return all(nullable(child, nullable_names) for child in node.children)
    if node.kind in ("opt", "star"):
        return True
    if node.kind == "plus":
        return nullable(node.children[0], nullable_names)
    if node.kind == "minus":
        return (nullable(node.children[0], nullable_names)
                and not nullable(node.children[1], nullable_names))
    raise GrammarError(f"line {node.line}: unsupported expression {node.kind}")


def nullable_dependencies(node, negative=False):
    """Yield named dependencies and whether exclusion reverses their sense."""
    if node.kind == "name":
        yield node.value, negative
    elif node.kind in ("opt", "star"):
        return
    elif node.kind == "minus":
        yield from nullable_dependencies(node.children[0], negative)
        yield from nullable_dependencies(node.children[1], not negative)
    else:
        for child in node.children:
            yield from nullable_dependencies(child, negative)


def components_of(graph):
    """Return deterministic strongly connected components of a name graph."""
    next_index = 0
    index = {}
    low = {}
    stack = []
    on_stack = set()
    components = []

    def visit(name):
        nonlocal next_index
        index[name] = low[name] = next_index
        next_index += 1
        stack.append(name)
        on_stack.add(name)
        for target in sorted(graph[name]):
            if target not in index:
                visit(target)
                low[name] = min(low[name], low[target])
            elif target in on_stack:
                low[name] = min(low[name], index[target])
        if low[name] == index[name]:
            component = set()
            while True:
                member = stack.pop()
                on_stack.remove(member)
                component.add(member)
                if member == name:
                    break
            components.append(component)

    for name in sorted(graph):
        if name not in index:
            visit(name)
    return components


def find_nullable_analysis(expressions):
    """Solve nullable names by dependency component, rejecting negative cycles."""
    graph = {name: [(target, negative) for target, negative
                    in nullable_dependencies(expression) if target in expressions]
             for name, expression in expressions.items()}
    components = components_of({name: {target for target, _ in edges}
                                for name, edges in graph.items()})
    owner = {name: number for number, component in enumerate(components)
             for name in component}
    bad = {number for number, component in enumerate(components)
           if any(negative and owner[target] == number
                  for name in component for target, negative in graph[name])}
    found = set()
    solved = set()

    def solve(number):
        if number in solved:
            return
        component = components[number]
        for name in sorted(component):
            for target, _ in graph[name]:
                if owner[target] != number:
                    solve(owner[target])
        if number not in bad:
            changed = True
            while changed:
                before = len(found)
                for name in sorted(component):
                    if nullable(expressions[name], found):
                        found.add(name)
                changed = len(found) != before
        solved.add(number)

    for number in range(len(components)):
        solve(number)
    return found, {name for number in bad for name in components[number]}


def nullable_reason(node, names, expressions, seen=frozenset()):
    """Explain one short derivation of empty input."""
    if not nullable(node, names):
        return None
    if node.kind == "name":
        if node.value in seen or node.value not in expressions:
            return None
        reason = nullable_reason(expressions[node.value], names, expressions,
                                 seen | {node.value})
        return None if reason is None else f"{node.value} -> {reason}"
    if node.kind == "literal":
        return "empty literal"
    if node.kind == "opt":
        return "optional term"
    if node.kind == "star":
        return "zero repetitions"
    if node.kind == "plus":
        return nullable_reason(node.children[0], names, expressions, seen)
    if node.kind == "alt":
        reasons = [nullable_reason(child, names, expressions, seen)
                   for child in node.children if nullable(child, names)]
        return min((reason for reason in reasons if reason is not None),
                   key=len, default=None)
    if node.kind == "seq":
        reasons = [nullable_reason(child, names, expressions, seen)
                   for child in node.children]
        return None if None in reasons else " and ".join(reasons)
    if node.kind == "minus":
        reason = nullable_reason(node.children[0], names, expressions, seen)
        return None if reason is None else f"{reason} survives exclusion"
    return None


def nullable_repetitions(name, node, names, expressions):
    """Report repetitions whose operand can consume no input."""
    errors = []
    if node.kind in ("star", "plus") and nullable(node.children[0], names):
        reason = nullable_reason(node.children[0], names, expressions)
        symbol = "*" if node.kind == "star" else "+"
        errors.append(f"line {node.line}: {name} repeats a nullable term with {symbol} "
                      f"({reason or 'empty derivation'})")
    for child in node.children:
        errors.extend(nullable_repetitions(name, child, names, expressions))
    return errors


def zero_width_edges(node, nullable_names, context=()):
    """Yield references with only nullable syntax around their occurrence."""
    if node.kind == "name":
        yield node.value, node.line, context or ("no surrounding input",)
    elif node.kind == "alt":
        for child in node.children:
            yield from zero_width_edges(child, nullable_names, context)
    elif node.kind == "seq":
        for index, child in enumerate(node.children):
            if all(nullable(other, nullable_names)
                   for other_index, other in enumerate(node.children)
                   if other_index != index):
                yield from zero_width_edges(child, nullable_names,
                                            context + ("nullable surrounding terms",))
    elif node.kind == "opt":
        yield from zero_width_edges(node.children[0], nullable_names,
                                    context + ("optional path",))
    elif node.kind in ("star", "plus"):
        # A nullable operand already has its own source-level diagnostic.
        if not nullable(node.children[0], nullable_names):
            yield from zero_width_edges(node.children[0], nullable_names,
                                        context + ("repetition body",))
    elif node.kind == "minus":
        yield from zero_width_edges(node.children[0], nullable_names,
                                    context + ("exclusion left side",))


def zero_width_cycles(expressions, nullable_names):
    """Report one cycle per component that can recurse on the same span."""
    edges = {name: [(target, line, context)
                    for target, line, context in zero_width_edges(expression, nullable_names)
                    if target in expressions]
             for name, expression in expressions.items()}
    graph = {name: {target for target, _, _ in found} for name, found in edges.items()}
    errors = []
    for component in components_of(graph):
        if len(component) == 1 and not graph[next(iter(component))] & component:
            continue
        visited = set()
        active = {}
        path = []

        def find_cycle(name):
            active[name] = len(path)
            for target, line, context in sorted(edges[name], key=lambda edge: (edge[0], edge[1])):
                if target not in component:
                    continue
                edge = (name, target, line, context)
                if target in active:
                    return path[active[target]:] + [edge]
                if target not in visited:
                    path.append(edge)
                    cycle = find_cycle(target)
                    if cycle is not None:
                        return cycle
                    path.pop()
            active.pop(name)
            visited.add(name)
            return None

        cycle = None
        for start in sorted(component):
            if start not in visited:
                cycle = find_cycle(start)
                if cycle is not None:
                    break
        if cycle is None:
            raise GrammarError(f"no cycle found in component {sorted(component)}")
        trail = cycle[0][0] + "".join(
            f" -[line {line}, {', '.join(context)}]-> {target}"
            for _, target, line, context in cycle)
        errors.append(f"line {cycle[0][2]}: recursion can consume no input: {trail}")
    return errors


def unsupported_exclusions(node, definitions, scanner, productive, nonempty, infinite):
    """Find exclusions whose remaining language cannot be proved here."""
    errors = []
    if node.kind == "minus":
        left, right = node.children
        left_finite = finite_strings(left, definitions, scanner)
        right_finite = finite_strings(right, definitions, scanner)
        removed = broad_exclusions(left, definitions, scanner)
        if right_finite is None or (left_finite is None
                                    and not properties(left, productive, nonempty, infinite,
                                                       definitions, scanner)[2]
                                    and not (removed is not None
                                             and len(removed | right_finite) <= 4096)):
            errors.append(f"line {node.line}: unsupported exclusion; "
                          "the left side must be finite, repetition-derived infinite, "
                          "or a broad character class, "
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
    nullable_names, negative_cycles = find_nullable_analysis(expressions)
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
    possible = set(scanner)
    possible_nonempty = set(scanner)
    possible_infinite = set()
    changed = True
    while changed:
        before = (len(possible), len(possible_nonempty), len(possible_infinite))
        for name, _, _, expression in productions:
            facts = properties(expression, possible, possible_nonempty, possible_infinite,
                               expressions, scanner, assume_unknown=True)
            for value, found in zip(facts, (possible, possible_nonempty, possible_infinite)):
                if value:
                    found.add(name)
        changed = before != (len(possible), len(possible_nonempty), len(possible_infinite))
    for name, line, _, expression in productions:
        if name in reached and name not in possible:
            chain = unproductive_chain(name, expressions, possible,
                                       possible_nonempty, possible_infinite, scanner)
            errors.append(f"line {line}: {name} cannot derive finite input ({chain})")
        if name in reached:
            if name in negative_cycles:
                errors.append(f"line {line}: {name} has an unresolved nullable exclusion cycle")
            errors.extend(unsupported_exclusions(expression, expressions, scanner,
                                                 productive, nonempty, infinite))
            errors.extend(nullable_repetitions(name, expression, nullable_names, expressions))
    errors.extend(zero_width_cycles(expressions, nullable_names))
    return errors


def self_test():
    def errors(source):
        return check("(* scanner: *)\n(* roots: A *)\n" + source)

    cases = (
        ('A = "x" A\n', ("A cannot derive finite input (A -> A)",)),
        ("A = B\nB = A\n", ("A cannot derive finite input (A -> B -> A)",
                              "B cannot derive finite input (B -> A -> B)",
                              "recursion can consume no input: A")),
        ('A = B\nB = C\nC = "x"\n', ()),
        ('A = "x" A | ""\n', ()),
        ('A = B?\nB = "x" B\n', ("B cannot derive finite input (B -> B)",)),
        ('A = "a"…"z" - "b"\n', ()),
        ('A = "x" - "x"\n', ("A cannot derive finite input (A)",)),
        ('A = B - B\nB = "x" B | "x"\n', ("unsupported exclusion",)),
        ('A = ("x" - "x")* - "x"\n', ()),
        ('A = ("x" - "x")+\n', ("A cannot derive finite input (A)",)),
        ('A = B - "x"\nB = "x" B | "x"\n', ("unsupported exclusion",)),
        ('A = B? C\nB = "x" B\nC = "y" C\n',
         ("A cannot derive finite input (A -> C -> C)",
          "B cannot derive finite input (B -> B)",
          "C cannot derive finite input (C -> C)")),
    )
    for source, expected in cases:
        found = errors(source)
        if len(found) != len(expected) or any(
                expected_part not in error for expected_part, error in zip(expected, found)):
            raise AssertionError(f"expected {expected!r}, got {found}: {source}")
    broad = check('(* scanner: NonNewline *)\n(* roots: A *)\nA = NonNewline - "x"\n')
    if broad:
        raise AssertionError(f"expected productive broad character exclusion, got {broad}")
    broad_cases = (
        ('A = (NonNewline - "n") - "x"\n', ()),
        ('A = NonNewline - B\nB = "x" B | "x"\n', ("unsupported exclusion",)),
        ('A = (NonNewline - "a"…"𐀀")?\n', ("unsupported exclusion",)),
    )
    for source, expected in broad_cases:
        found = check("(* scanner: NonNewline *)\n(* roots: A *)\n" + source)
        if len(found) != len(expected) or any(
                expected_part not in error for expected_part, error in zip(expected, found)):
            raise AssertionError(f"expected {expected!r}, got {found}: {source}")
    repetition_cases = (
        ('A = ("x"?)*\n', ("A repeats a nullable term with * (optional term)",)),
        ('A = B+\nB = "x"?\n', ("A repeats a nullable term with + (B -> optional term)",)),
        ('A = B*\nB = C\nC = "" | "x"\n',
         ("A repeats a nullable term with * (B -> C -> empty literal)",)),
        ('A = (("x"?)*)+\n', ("A repeats a nullable term with + (zero repetitions)",
                              "A repeats a nullable term with * (optional term)")),
        ('A = ("x"? "y")*\n', ()),
        ('A = "x"*\n', ()),
        ('A = B?\nB = "x"\n', ()),
        ('A = ("" - B)*\nB = "x"\n',
         ("A repeats a nullable term with * (empty literal survives exclusion)",)),
        ('A = (\n  "x"?\n)*\n', ("line 5: A repeats a nullable term with * (optional term)",)),
    )
    for source, expected in repetition_cases:
        found = errors(source)
        if len(found) != len(expected) or any(
                expected_part not in error for expected_part, error in zip(expected, found)):
            raise AssertionError(f"expected {expected!r}, got {found}: {source}")
    cycle_cases = (
        ('A = B | "x"\nB = A\n', ("recursion can consume no input: A",)),
        ('A = A "x" | "y"\n', ()),
        ('A = "x" A | "y"\n', ()),
        ('A = B C\nB = ""\nC = A | "x"\n',
         ("A -[line 3, nullable surrounding terms]-> C",)),
        ('A = A?\n', ("A -[line 3, optional path]-> A",)),
        ('A = ("x"? A) | "y"\n',
         ("A -[line 3, nullable surrounding terms]-> A",)),
        ('A = A*\n', ("A repeats a nullable term with *",)),
    )
    for source, expected in cycle_cases:
        found = errors(source)
        if len(found) != len(expected) or any(
                expected_part not in error for expected_part, error in zip(expected, found)):
            raise AssertionError(f"expected {expected!r}, got {found}: {source}")
    layers = ['A = A1 | B1 | "x"']
    for level in range(1, 24):
        next_level = f"A{level + 1} | B{level + 1} | \"x\""
        layers.extend((f"A{level} = {next_level}", f"B{level} = {next_level}"))
    layers.extend(('A24 = A | "x"', 'B24 = A | "x"'))
    layered = errors("\n".join(layers) + "\n")
    if len(layered) != 1 or "recursion can consume no input" not in layered[0]:
        raise AssertionError(f"layered cycle was not reported once: {layered}")
    print(f"{len(cases) + len(broad_cases) + 1} productivity, "
          f"{len(repetition_cases)} nullable, "
          f"and {len(cycle_cases) + 1} recursion fixtures passed", file=sys.stderr)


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
