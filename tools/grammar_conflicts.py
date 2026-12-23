#!/usr/bin/env python3
"""Report FIRST/FOLLOW overlaps and canonical LR(1) conflicts of the grammar.

The report is advisory: a conflict does not fail. It helps a reviewer of a
change of spec/grammar.ebnf to see where a parser with one token of
lookahead has to choose. A conflict is no ambiguity: the reference review
(tools/grammar_review.py) parses every source with a chart parser that
keeps every reading. The report calls a conflict ambiguous only when that
parser finds two readings of a concrete input that the report built.

The analysis starts from the syntax grammar that grammar_review.py lowers
from the EBNF: each ?, * and + is a rule of its own, named by its EBNF
text, and each rule maps back to the production that holds it.

Token model. The analysis works on the tokens of the scanner (language.md,
sections 33.13 and 33.14). An identifier class of the grammar, such as VAR,
is ID minus a list of words, so the classes overlap. The report splits the
identifiers into disjoint terminals: one for each word that the grammar
names, written as "word", and ID for every other identifier. A symbol of
the grammar is the set of terminals that it accepts. These parts of the
reference rules are approximations:

- BAREWHEN is a terminal of its own in a grammar that has it: the pinned
  grammars of the studies in design/. The reference rules make it from the
  identifier "when" by the next token. The grammar of the language has no
  such token since "when" is a reserved word (language.md, section 14.1).
- NL, IN, OUT, DASH and BLOCK are terminals. The scanner makes them from
  lines and indentation; a parser of tokens never sees the characters.
- The source-space rules after a parse (grammar_review.py) are left out.
- The character roots (CommandLine, TemplateFile, BlockMarker, Comment,
  Space, Newline) are not analyzed: they are not grammars of tokens.

Usage: grammar_conflicts.py [--markdown FILE] [--json FILE] [--limit N] [root]
       grammar_conflicts.py --self-test

The exit status is 0 when the analysis is complete, with or without
conflicts, and 1 when it fails or is incomplete.
"""

import argparse
import hashlib
import json
import sys
import threading
from collections import deque
from pathlib import Path

from ebnf_check import Parser as EBNFParser, tokenize as ebnf_tokens
from grammar_review import IDENT, Chart, Grammar, Token, describe

ROOTS = ("File", "Expr")
# The largest number of LR(1) states; a larger automaton is an incomplete run.
STATE_LIMIT = 200000
TOKEN_TEXT = {"NUM": "1", "DUR": "1s", "STR": '"s"', "RAW": "'r'"}


class AnalysisError(Exception):
    """The analysis cannot be completed."""


class Terminals:
    """The disjoint terminals of a lowered grammar, as bits of an int."""

    def __init__(self, grammar):
        words = set()
        kinds = set()
        punctuation = set()
        for _, rhs in grammar.rules:
            for symbol in rhs:
                if isinstance(symbol, str):
                    continue
                if symbol[0] == "lit":
                    (words if IDENT.fullmatch(symbol[1]) else punctuation).add(symbol[1])
                elif symbol[0] == "class":
                    words |= symbol[2]
                elif symbol[1] != "ID":
                    kinds.add(symbol[1])
        self.other = next(f"x{n}" if n else "x" for n in range(len(words) + 1) if (f"x{n}" if n else "x") not in words)
        self.words = words
        self.names = (["ID"] + [f'"{w}"' for w in sorted(words)]
                      + [f'"{p}"' for p in sorted(punctuation)] + sorted(kinds) + ["$end"])
        self.index = {name: i for i, name in enumerate(self.names)}
        self.word_bits = {w: 1 << self.index[f'"{w}"'] for w in words}
        self.all_ids = (1 << self.index["ID"]) | sum(self.word_bits.values())
        self.memo = {}

    def bits(self, symbol):
        """The terminals that a terminal symbol of the grammar accepts."""
        if symbol in self.memo:
            return self.memo[symbol]
        if symbol[0] == "lit":
            result = 1 << self.index[f'"{symbol[1]}"']
        elif symbol[0] == "class":
            result = self.all_ids & ~sum(self.word_bits[w] for w in symbol[2])
        elif symbol[1] == "ID":
            result = self.all_ids
        else:
            result = 1 << self.index[symbol[1]]
        self.memo[symbol] = result
        return result

    def list(self, bits):
        return [name for i, name in enumerate(self.names) if bits >> i & 1]

    def token(self, name):
        """A token of the scanner for a terminal, for the reference parser."""
        if name == "ID":
            return Token("ID", self.other, 1, 1)
        if name == "BAREWHEN":
            return Token("ID", "when", 1, 1)
        if name.startswith('"'):
            text = name[1:-1]
            return Token("ID" if text in self.words else "PUNCT", text, 1, 1)
        return Token(name, TOKEN_TEXT.get(name, ""), 1, 1)

    def representative(self, bits):
        """The terminal that stands for a set in an example."""
        if bits & 1:
            return "ID"
        return self.names[(bits & -bits).bit_length() - 1]


def owners(grammar, definitions):
    """The productions of the EBNF that hold each lowered nonterminal. The
    lowering names a group, an option or a repetition by its EBNF text, so
    two productions with the same text share one nonterminal."""
    owner = {name: {name} for name in grammar.by_lhs if name in definitions}
    changed = True
    while changed:
        changed = False
        for lhs, rhs in grammar.rules:
            for symbol in rhs:
                if isinstance(symbol, str) and symbol not in definitions:
                    found = owner.setdefault(symbol, set())
                    if not owner.get(lhs, set()) <= found:
                        found |= owner[lhs]
                        changed = True
    return {name: sorted(found) for name, found in owner.items()}


class Analysis:
    """FIRST, FOLLOW, predictive conflicts and canonical LR(1) conflicts of
    a lowered grammar for one root."""

    def __init__(self, grammar, terminals, root, definitions, lines, limit=STATE_LIMIT):
        self.grammar = grammar
        self.terminals = terminals
        self.root = root
        self.definitions = definitions
        self.lines = lines
        self.limit = limit
        self.owner = owners(grammar, definitions)
        # The rules reachable from the root, and an augmented start rule.
        self.start = f"{root}'"
        self.rules = list(grammar.rules)
        self.by_lhs = {name: list(rules) for name, rules in grammar.by_lhs.items()}
        end = ("kind", "$end")
        terminals.memo[end] = 1 << terminals.index["$end"]
        self.rules.append((self.start, (root,) if root == "File" else (root, end)))
        self.by_lhs[self.start] = [len(self.rules) - 1]
        self.reachable = self.find_reachable()
        self.nullable = set(grammar.nullable)
        self.first = self.find_first()
        self.follow = self.find_follow()
        self.shortest = self.find_shortest()

    def find_reachable(self):
        seen = {self.start}
        queue = deque([self.start])
        while queue:
            name = queue.popleft()
            for r in self.by_lhs[name]:
                for symbol in self.rules[r][1]:
                    if isinstance(symbol, str) and symbol not in seen:
                        seen.add(symbol)
                        queue.append(symbol)
        return seen

    def first_of(self, symbols):
        """FIRST of a sequence, and whether it is nullable."""
        bits = 0
        for symbol in symbols:
            if isinstance(symbol, str):
                bits |= self.first[symbol]
                if symbol not in self.nullable:
                    return bits, False
            else:
                return bits | self.terminals.bits(symbol), False
        return bits, True

    def find_first(self):
        self.first = {name: 0 for name in self.by_lhs}
        changed = True
        while changed:
            changed = False
            for lhs, rhs in self.rules:
                bits, _ = self.first_of(rhs)
                if bits & ~self.first[lhs]:
                    self.first[lhs] |= bits
                    changed = True
        return self.first

    def find_follow(self):
        follow = {name: 0 for name in self.by_lhs}
        changed = True
        while changed:
            changed = False
            for lhs, rhs in self.rules:
                if lhs not in self.reachable:
                    continue
                for k, symbol in enumerate(rhs):
                    if not isinstance(symbol, str):
                        continue
                    bits, nullable = self.first_of(rhs[k + 1:])
                    if nullable:
                        bits |= follow[lhs]
                    if bits & ~follow[symbol]:
                        follow[symbol] |= bits
                        changed = True
        return follow

    def find_shortest(self):
        """The shortest yield of each nonterminal, as terminal symbols."""
        shortest = {}
        changed = True
        while changed:
            changed = False
            for lhs, rhs in self.rules:
                out = []
                for symbol in rhs:
                    if isinstance(symbol, str):
                        if symbol not in shortest:
                            break
                        out += shortest[symbol]
                    else:
                        out.append(symbol)
                else:
                    if lhs not in shortest or len(out) < len(shortest[lhs]):
                        shortest[lhs] = out
                        changed = True
        return shortest

    def yield_of(self, symbols):
        out = []
        for symbol in symbols:
            if isinstance(symbol, str):
                out += [self.terminals.representative(self.terminals.bits(s)) for s in self.shortest[symbol]]
            else:
                out.append(self.terminals.representative(self.terminals.bits(symbol)))
        return out

    def where(self, name):
        """The productions that hold a nonterminal, with the line of each."""
        productions = self.owner.get(name, [name])
        return ", ".join(productions), ", ".join(str(self.lines.get(p, 0)) for p in productions)

    def rule_text(self, r, dot=None):
        lhs, rhs = self.rules[r]
        names = [self.symbol_text(s) for s in rhs]
        if dot is not None:
            names.insert(dot, "•")
        return f"{lhs} = {' '.join(names) or 'ε'}"

    @staticmethod
    def symbol_text(symbol):
        if isinstance(symbol, str):
            return symbol
        if symbol[0] == "lit":
            return f'"{symbol[1]}"'
        return symbol[1]

    # -- Predictive conflicts -------------------------------------------------

    def predictive(self):
        """The choices that one token of lookahead cannot make, as dicts."""
        found = []
        for name in sorted(self.reachable - {self.start}):
            rules = self.by_lhs[name]
            if name not in self.definitions and name[-1] in "*+?":
                # A repetition or an option: go on, or stop.
                inner = [rhs for _, rhs in (self.rules[r] for r in rules) if rhs and rhs[0] != name]
                inner += [rhs[1:] for _, rhs in (self.rules[r] for r in rules) if rhs and rhs[0] == name]
                bits = 0
                for rhs in inner:
                    bits |= self.first_of(rhs)[0]
                overlap = bits & self.follow[name]
                if overlap:
                    found.append(self.predictive_entry(
                        name, "go on or stop" if name[-1] != "?" else "take or leave out",
                        [self.symbol_text_seq(inner[0]), "(end of " + name + ")"], overlap))
                continue
            alternatives = []
            for r in rules:
                bits, nullable = self.first_of(self.rules[r][1])
                if nullable:
                    bits |= self.follow[name]
                alternatives.append((r, bits))
            for a in range(len(alternatives)):
                for b in range(a + 1, len(alternatives)):
                    overlap = alternatives[a][1] & alternatives[b][1]
                    if overlap:
                        found.append(self.predictive_entry(
                            name, "alternatives",
                            [self.symbol_text_seq(self.rules[alternatives[a][0]][1]),
                             self.symbol_text_seq(self.rules[alternatives[b][0]][1])], overlap))
        return found

    def symbol_text_seq(self, symbols):
        return " ".join(self.symbol_text(s) for s in symbols) or "ε"

    def predictive_entry(self, name, choice, alternatives, overlap):
        production, line = self.where(name)
        return {"root": self.root, "production": production, "line": line, "nonterminal": name,
                "choice": choice, "alternatives": alternatives,
                "lookahead": self.terminals.list(overlap)}

    # -- Canonical LR(1) --------------------------------------------------------

    def closure(self, kernel):
        """The items of a state: a dict (rule, dot) -> lookahead bits."""
        items = dict(kernel)
        work = deque(items)
        while work:
            core = work.popleft()
            r, d = core
            rhs = self.rules[r][1]
            if d >= len(rhs) or not isinstance(rhs[d], str):
                continue
            bits, nullable = self.first_of(rhs[d + 1:])
            if nullable:
                bits |= items[core]
            for r2 in self.by_lhs[rhs[d]]:
                key = (r2, 0)
                old = items.get(key, 0)
                if bits & ~old:
                    items[key] = old | bits
                    work.append(key)
        return items

    def build(self):
        """Build the canonical LR(1) automaton and collect its conflicts."""
        start = ((self.by_lhs[self.start][0], 0), 1 << self.terminals.index["$end"])
        initial = (start,)
        self.states = {initial: 0}
        self.kernels = [initial]
        self.parent = [None]
        self.conflicts = []
        queue = deque([0])
        while queue:
            number = queue.popleft()
            items = self.closure(dict(self.kernels[number]))
            moves = {}
            terminal_moves = {}
            for (r, d), la in items.items():
                rhs = self.rules[r][1]
                if d == len(rhs):
                    continue
                symbol = rhs[d]
                if isinstance(symbol, str):
                    moves.setdefault(("n", symbol), {})[(r, d + 1)] = la
                else:
                    bits = self.terminals.bits(symbol)
                    while bits:
                        low = bits & -bits
                        bits ^= low
                        target = terminal_moves.setdefault(low.bit_length() - 1, {})
                        target[(r, d + 1)] = target.get((r, d + 1), 0) | la
            for t, kernel in terminal_moves.items():
                moves[("t", t)] = kernel
            self.find_conflicts(number, items, terminal_moves)
            for key in sorted(moves, key=lambda m: (m[0], str(m[1]))):
                kernel = tuple(sorted(moves[key].items()))
                if kernel not in self.states:
                    if len(self.kernels) >= self.limit:
                        raise AnalysisError(f"{self.root}: more than {self.limit} LR(1) states")
                    self.states[kernel] = len(self.kernels)
                    self.kernels.append(kernel)
                    self.parent.append((number, key))
                    queue.append(self.states[kernel])
        return self.conflicts

    def find_conflicts(self, number, items, terminal_moves):
        reduces = {}
        for (r, d), la in items.items():
            if d == len(self.rules[r][1]) and r != self.by_lhs[self.start][0]:
                bits = la
                while bits:
                    low = bits & -bits
                    bits ^= low
                    reduces.setdefault(low.bit_length() - 1, []).append(r)
        for t in sorted(reduces):
            rules = sorted(set(reduces[t]))
            shifts = sorted(core for core in terminal_moves.get(t, {}))
            if len(rules) > 1 or shifts:
                self.conflicts.append((number, t, rules, [(r, d - 1) for r, d in shifts], items))

    def path(self, number):
        """The transitions from the start state to a state."""
        steps = []
        while self.parent[number] is not None:
            previous, key = self.parent[number]
            steps.append((previous, key))
            number = previous
        steps.reverse()
        return steps

    def prefix(self, steps):
        out = []
        for _, (kind, value) in steps:
            if kind == "t":
                out.append(self.terminals.names[value])
            else:
                out += self.yield_of([value])
        return out

    def completion(self, steps, number, core, items_of):
        """Terminals that finish a sentence after the item core of a state,
        following the items that put it there; None if there is no chain."""
        states = [s for s, _ in steps] + [number]
        out = []
        position = len(states) - 1
        r, d = core
        seen = set()
        while True:
            lhs, rhs = self.rules[r]
            out += self.yield_of(rhs[d:])
            if lhs == self.start:
                return out
            position -= d
            if position < 0:
                return None
            items = items_of(states[position])
            parents = sorted((c for c in items if c[1] < len(self.rules[c[0]][1])
                              and self.rules[c[0]][1][c[1]] == lhs), key=lambda c: (-c[1], c))
            parents = [c for c in parents if (c, position) not in seen]
            if not parents:
                return None
            r, d = parents[0]
            seen.add(((r, d), position))
            # The parent sits at this state with its dot before lhs; after
            # lhs its dot is one further, as if one state later.
            position += 1
            d += 1

    def confirm(self, tokens):
        """Parse a concrete input with the reference parser: the number of
        readings up to two, and the readings if there are two."""
        concrete = [self.terminals.token(name) for name in tokens if name != "$end"]
        chart = Chart(self.grammar, concrete, self.root)
        if not chart.accepted:
            return 0, []
        count = chart.count(self.root, 0, len(concrete))
        if count >= 2:
            return 2, describe(chart, chart.locate(self.root, 0, len(concrete)))
        return 1, []

    def lr_entries(self):
        cache = {}

        def items_of(state):
            if state not in cache:
                cache[state] = self.closure(dict(self.kernels[state]))
            return cache[state]

        entries = []
        for number, t, rules, shifts, items in self.conflicts:
            steps = self.path(number)
            prefix = self.prefix(steps)
            lookahead = self.terminals.names[t]
            candidates = []
            for core in shifts:
                tail = self.completion(steps, number, core, items_of)
                if tail is not None:
                    candidates.append(prefix + tail)
            for r in rules:
                tail = self.completion(steps, number, (r, len(self.rules[r][1])), items_of)
                if tail is not None:
                    candidates.append(prefix + tail)
            readings, example = [], None
            for candidate in candidates:
                count, found = self.confirm(candidate)
                if count == 2:
                    readings, example = found, candidate
                    break
                if count == 1 and example is None:
                    example = candidate
            first = rules[0] if rules else shifts[0][0]
            production, line = self.where(self.rules[first][0])
            entries.append({
                "root": self.root, "state": number, "production": production, "line": line,
                "kind": "shift/reduce" if shifts else "reduce/reduce",
                "lookahead": lookahead,
                "reduce": [self.rule_text(r) + f"   ({self.where(self.rules[r][0])[0]})" for r in rules],
                "shift": [self.rule_text(r, d) + f"   ({self.where(self.rules[r][0])[0]})" for r, d in shifts],
                "prefix": prefix,
                "example": example,
                "ambiguous": bool(readings),
                "readings": readings,
            })
        return entries


def group(entries):
    """One entry for the conflicts of the same items in several states and
    with several lookaheads: the states, the lookaheads, and the first
    example, or the first that the reference parser reads twice."""
    groups = {}
    for e in entries:
        key = (e["root"], e["kind"], tuple(e["reduce"]), tuple(e["shift"]))
        found = groups.get(key)
        if found is None:
            found = groups[key] = dict(e, states=[], lookahead=[], pairs=0)
            del found["state"]
        found["pairs"] += 1
        if e["state"] not in found["states"]:
            found["states"].append(e["state"])
        if e["lookahead"] not in found["lookahead"]:
            found["lookahead"].append(e["lookahead"])
        if e["ambiguous"] and not found["ambiguous"]:
            found.update(example=e["example"], prefix=e["prefix"], ambiguous=True, readings=e["readings"])
        elif found["example"] is None and e["example"]:
            found.update(example=e["example"], prefix=e["prefix"])
    out = list(groups.values())
    for e in out:
        e["lookahead"].sort()
    out.sort(key=lambda e: (e["root"], not e["ambiguous"], -e["pairs"],
                            e["kind"], e["reduce"], e["shift"]))
    return out


def lowered(text, roots=ROOTS):
    grammar = Grammar(text, roots=roots)
    source_tokens, marked = ebnf_tokens(text)
    productions = list(EBNFParser(source_tokens).productions())
    definitions = {name: expression for name, _, _, expression in productions}
    lines = {name: line for name, line, _, _ in productions}
    return grammar, definitions, lines, marked


def analyze(text, roots=ROOTS, limit=STATE_LIMIT):
    """Analyze the grammar text for each root; return the report as data."""
    grammar, definitions, lines, marked = lowered(text, roots)
    terminals = Terminals(grammar)
    report = {"roots": [], "predictive": [], "lr": [], "states": {}, "rules": len(grammar.rules),
              "productions": len(definitions), "terminals": len(terminals.names) - 1}
    for root in roots:
        analysis = Analysis(grammar, terminals, root, definitions, lines, limit)
        report["predictive"] += analysis.predictive()
        analysis.build()
        report["lr"] += group(analysis.lr_entries())
        report["states"][root] = len(analysis.kernels)
        report["roots"].append(root)
    marked_roots = marked.get("roots", [])
    report["not analyzed"] = [r for r in marked_roots if r not in roots]
    return report


def markdown(report, source, digest):
    out = ["# Grammar conflicts", "",
           f"Grammar: `{source}`, SHA-256 `{digest}`.",
           f"Roots: {', '.join(report['roots'])}. Not analyzed, because they are grammars of characters: "
           f"{', '.join(report['not analyzed']) or 'none'}.",
           f"{report['productions']} productions, {report['rules']} lowered rules, "
           f"{report['terminals']} terminals. LR(1) states: "
           + ", ".join(f"{root} {count}" for root, count in report["states"].items()) + ".",
           "",
           "The report is advisory. A conflict is a choice that one token of lookahead cannot make. "
           "It is ambiguous only if the reference parser read the example twice. "
           "Reproduce it with `python3 tools/grammar_conflicts.py`.",
           "Approximations: NL, IN, OUT, DASH and BLOCK are terminals, and so is BAREWHEN in an "
           "older grammar that has it; the source-space rules are left out. `ID` in a lookahead is an identifier "
           "that is no word of the grammar.", ""]
    ambiguous = [e for e in report["lr"] if e["ambiguous"]]
    out += ["## Summary", "",
            f"- Predictive conflicts (FIRST/FIRST and FIRST/FOLLOW): {len(report['predictive'])}",
            f"- Canonical LR(1) conflicts: {sum(e['pairs'] for e in report['lr'])} "
            f"pairs of a state and a lookahead, in {len(report['lr'])} groups of the same items "
            f"({sum(e['kind'] == 'shift/reduce' for e in report['lr'])} shift/reduce, "
            f"{sum(e['kind'] == 'reduce/reduce' for e in report['lr'])} reduce/reduce)",
            f"- Confirmed ambiguities: {len(ambiguous)}", ""]
    out += ["## Canonical LR(1) conflicts", ""]
    if not report["lr"]:
        out += ["None.", ""]
    for number, e in enumerate(report["lr"], 1):
        shown = ", ".join(e["lookahead"][:12]) + (f", and {len(e['lookahead']) - 12} more"
                                                  if len(e["lookahead"]) > 12 else "")
        out += [f"### {number}. {e['kind']} in {e['production']} (lines {e['line']}), root {e['root']}", "",
                f"- in {len(e['states'])} states, with the lookahead {shown}"]
        out += [f"- reduce: `{text}`" for text in e["reduce"]]
        out += [f"- shift: `{text}`" for text in e["shift"]]
        out.append(f"- prefix: `{' '.join(e['prefix'])} •`")
        if e["example"]:
            out.append(f"- example: `{' '.join(t for t in e['example'] if t != '$end')}`")
        else:
            out.append("- example: none found")
        if e["ambiguous"]:
            out.append("- **ambiguous**: the reference parser reads the example twice:")
            out += [f"  - `{line.strip()}`" for line in e["readings"]]
        else:
            out.append("- not shown to be ambiguous")
        out.append("")
    out += ["## Predictive conflicts", "",
            "| Root | Productions | Lines | Rule | Choice | Alternatives | Overlap |", "|---|---|---|---|---|---|---|"]
    for e in report["predictive"]:
        overlap = e["lookahead"]
        shown = ", ".join(overlap[:8]) + (f", and {len(overlap) - 8} more" if len(overlap) > 8 else "")
        alternatives = " / ".join(f"`{a}`" for a in e["alternatives"])
        out.append(f"| {e['root']} | {e['production']} | {e['line']} | `{e['nonterminal']}` | {e['choice']} "
                   f"| {alternatives} | {shown} |".replace("|`", "| `"))
    out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Self-test

SELF_TESTS = [
    # name, grammar, expected: (lr conflicts > 0, confirmed ambiguities > 0, predictive > 0)
    ("ambiguous", 'File = Expr EOF\nExpr = Expr "+" Expr | ID\n', (True, True, True)),
    ("unambiguous with a conflict",
     'File = Item EOF\nItem = "a" ID "b" | Other "c"\nOther = "a" ID\n'
     'Expr = ID\n', (False, False, True)),
    ("unambiguous with an LR(1) conflict",
     'File = (Left | Right) EOF\nLeft = Ax "x" "y"\nRight = Bx "x" "z"\nAx = "a"\nBx = "a"\nExpr = ID\n',
     (True, False, True)),
    ("conflict-free", 'File = "a" ID EOF\nExpr = ID "+" ID\n', (False, False, False)),
]


def self_test():
    errors = []
    for name, text, (lr, ambiguous, predictive) in SELF_TESTS:
        report = analyze(text + '(* scanner: EOF *)\n')
        got = (bool(report["lr"]), any(e["ambiguous"] for e in report["lr"]), bool(report["predictive"]))
        if got != (lr, ambiguous, predictive):
            errors.append(f"self-test {name}: LR conflicts, ambiguity, predictive conflicts are {got}, "
                          f"expected {(lr, ambiguous, predictive)}")
        if lr and not all(e["example"] for e in report["lr"]):
            errors.append(f"self-test {name}: a conflict has no example")
    again = analyze(SELF_TESTS[0][1] + '(* scanner: EOF *)\n')
    if markdown(again, "a", "b") != markdown(analyze(SELF_TESTS[0][1] + '(* scanner: EOF *)\n'), "a", "b"):
        errors.append("self-test: two reports of one grammar differ")
    try:
        analyze(SELF_TESTS[0][1] + '(* scanner: EOF *)\n', limit=2)
        errors.append("self-test: a state limit did not stop the analysis")
    except AnalysisError:
        pass
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--markdown", help="write the report as Markdown to this file")
    parser.add_argument("--json", help="write the report as JSON to this file")
    parser.add_argument("--limit", type=int, default=STATE_LIMIT, help="the largest number of LR(1) states")
    parser.add_argument("--self-test", action="store_true", help="check the analysis on small grammars")
    args = parser.parse_args()
    if args.self_test:
        errors = self_test()
        for error in errors:
            print(error)
        print(f"{len(SELF_TESTS)} grammars of the self-test, {len(errors)} errors", file=sys.stderr)
        return 1 if errors else 0
    source = Path(args.root).resolve() / "spec" / "grammar.ebnf"
    data = source.read_bytes()
    try:
        report = analyze(data.decode("utf-8"), limit=args.limit)
    except (AnalysisError, ValueError) as error:
        print(f"grammar_conflicts.py: incomplete: {error}")
        return 1
    text = markdown(report, "spec/grammar.ebnf", hashlib.sha256(data).hexdigest())
    if args.markdown:
        Path(args.markdown).write_text(text, encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if not args.markdown:
        print(text)
    print(f"{len(report['predictive'])} predictive conflicts, {len(report['lr'])} groups of LR(1) conflicts, "
          f"{sum(e['ambiguous'] for e in report['lr'])} confirmed ambiguities; LR(1) states: "
          + ", ".join(f"{root} {count}" for root, count in report["states"].items()), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.setrecursionlimit(100000)
    threading.stack_size(256 * 1024 * 1024)
    result = []
    worker = threading.Thread(target=lambda: result.append(main()))
    worker.start()
    worker.join()
    sys.exit(result[0] if result else 1)
