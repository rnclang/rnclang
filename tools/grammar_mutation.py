#!/usr/bin/env python3
"""Measure how well the checks of the grammar detect a change of the
grammar itself.

The script makes mutants of spec/grammar.ebnf: copies with one change
each, in memory. It never writes a file of the repository, and a shard
whose run changes a file that the checks read ends as "changed files",
which makes the run incomplete. For each
mutant it runs the checks of the grammar, against the corpus and the
expected outcomes of the unchanged grammar:

1. structure: ebnf_check.py, and the lowering of grammar_review.py;
2. corpus: every input of grammar_corpus.py keeps the reference result
   that the unchanged grammar gives its text: accepted with the same
   shape, or rejected with the same code and position;
3. review: the checks of grammar_review.py: the sources of the cases and
   the fenced blocks, the rejected syntax cases with their stage and
   position, the command line, the marked roots, the source-space and
   comma fixtures, and the guards of the negative cases.

The checks stop at the first that fails. The outcome of a mutant is:

- invalid: the structure check fails, or a check crashes. This never
  counts as a detection;
- detected: the corpus or the review fails;
- surviving: every check passes;
- timeout: the checks took longer than --mutant-limit seconds;
- equivalent: the mutant is listed in EQUIVALENT with the reason why no
  check can detect it.

The score is detected / (detected + surviving): invalid, timed-out and
equivalent mutants are not in its denominator.

The mutations, each with a stable id of the form PRODUCTION/PATH:OPERATOR,
where PATH lists the child indexes from the root of the production:

- optionality and repetition: opt-to-required (X? to X), required-to-opt
  (X to X? in a sequence), star-to-plus, plus-to-star, star-to-opt;
- alternatives: drop-alternative, duplicate-alternative (never in a list
  of words that a minus excludes, which is no choice);
- punctuation: drop-punctuation (a mark in a sequence, such as a required
  separator), swap-punctuation (":" and "=", "(" and "[", ")" and "]",
  "," and ".");
- contextual word exclusions: drop-word, a word or a named list of words
  removed from a list of words that a class of identifiers excludes;
- CommandLine/:old-command-line, the old rule, under which a command line
  of blanks only has two readings.

The mutants of CONTROLS are known not to be equivalent, at least one of
every family; a run that does not detect one of them fails, and a run that
does not check one of them is incomplete.

The mutants are numbered in a fixed order, and the shard K/N takes the
range from floor(K*M/N) to floor((K+1)*M/N), without the last, of the M
mutants. A shard first checks that the unchanged grammar passes every
check, and ends complete, at its time limit (timeout), or at SIGINT or
SIGTERM (canceled). --merge reads the results of all shards and reports
the counts, the score, the surviving mutants with a small diff, and every
shard that is incomplete.

Usage: grammar_mutation.py [--shard K/N] [--result FILE] [--time-limit S]
                           [--mutant-limit S] [--only ID] [root]
       grammar_mutation.py --list [root]
       grammar_mutation.py --merge FILE... --shards N [--report FILE]
       grammar_mutation.py --self-test

The exit status is 0 when the run (or every shard of a merge) is
complete and detects every control mutant, and 1 otherwise.
"""

import argparse
import hashlib
import json
import signal
import sys
import threading
import time
from pathlib import Path

import ebnf_check
from ebnf_check import TOKEN, Expr, Parser, tokenize
from grammar_corpus import reference, references
from grammar_corpus import run as fast_corpus
from grammar_review import (Grammar, case_sources, check_command_line, check_grammar_roots,
                            check_invocation_spacing, check_negative_guard, check_negative_syntax,
                            check_optional_comma_fixtures, check_position_guard, fenced_sources,
                            negative_cases, review)

OLD_COMMAND_LINE = 'Blank* (Word (Blank+ Word)*)? Blank*'
SWAP = {":": "=", "=": ":", "(": "[", "[": "(", ")": "]", "]": ")", ",": ".", ".": ","}
MUTANT_LIMIT = 120
# Mutants that no check can detect, with the reason. A reviewer adds one
# only after reading the mutant. The reasons refer to the scanner of
# language.md, section 33.14.
EMPTY_BLOCK = ("the scanner makes no OUT right after an IN, so IN X+ OUT, IN X* OUT and IN (X+)? OUT "
               "read the same tokens")
NL_BEFORE_IN = ("the scanner makes an NL before every IN but one that starts the file, where no such rule "
                "stands, and the symbol before the NL never ends with one, so NL? IN reads the same tokens "
                "as NL IN")
EQUIVALENT = {
    **dict.fromkeys([
        "Suite/2:plus-to-star", "Suite/2:required-to-opt", "Params/4:plus-to-star",
        "Params/4:required-to-opt", "Sessions/4:plus-to-star", "Sessions/4:required-to-opt",
        "Members/2:plus-to-star", "Members/2:required-to-opt", "Bindings/0.2:plus-to-star",
        "Bindings/0.2:required-to-opt", "Fields/0.2:plus-to-star", "Fields/0.2:required-to-opt",
        "Elements/2:plus-to-star", "Elements/2:required-to-opt", "TypedBlock/2.0.2:plus-to-star",
        "TypedBlock/2.0.2:required-to-opt", "Collect/3:plus-to-star", "Collect/3:required-to-opt",
        "Resources/4:plus-to-star", "Resources/4:required-to-opt", "Tail/1.3:plus-to-star",
        "Tail/1.3:required-to-opt", "Group/6:plus-to-star", "Group/6:required-to-opt",
        "Entries/0.2:plus-to-star", "Entries/0.2:required-to-opt", "CaseBody/2:required-to-opt",
        "SessionEntry/3.0.3:plus-to-star", "SessionEntry/3.0.3:required-to-opt",
    ], EMPTY_BLOCK),
    **dict.fromkeys([
        "Suite/0:required-to-opt", "Params/2:required-to-opt", "Sessions/2:required-to-opt",
        "Members/0:required-to-opt", "Bindings/0.0:required-to-opt", "Fields/0.0:required-to-opt",
        "Elements/0:required-to-opt", "TypedBlock/2.0.0:required-to-opt", "Collect/1:required-to-opt",
        "MatchValue/2:required-to-opt", "Resources/2:required-to-opt",
        "Template/4:required-to-opt", "Section/3:required-to-opt", "TestDecl/3:required-to-opt",
        "Tail/1.1:required-to-opt", "Group/4:required-to-opt", "Entries/0.0:required-to-opt",
        "MatchStep/4:required-to-opt", "CaseBody/0:required-to-opt", "SessionEntry/3.0.1:required-to-opt",
    ], NL_BEFORE_IN),
    "File/5:required-to-opt": "the scanner ends every file with EOF, and EOF is in no other rule",
    **dict.fromkeys(["ElseArm/2:required-to-opt", "ElseCase/2:required-to-opt"],
                    'only OUT follows the arm, and the scanner makes an NL between ":" at the end of a line '
                    "and an OUT"),
    **dict.fromkeys(["Field/1.0:required-to-opt", "Forward/0:required-to-opt"],
                    "a Field and a Forward follow an IN or the end of a line of the same block, an NL, an OUT "
                    "or a BLOCK, and the scanner makes no NL right after any of them"),
    **dict.fromkeys(["UnitDirective/0.1:required-to-opt", "UnitDirective/1.1:required-to-opt",
                     "Build/1:required-to-opt", "NoLint/1:required-to-opt", "Tags/1:required-to-opt"],
                    'the scanner rejects "@" before a character that is no letter or "[" (rule 13), and the '
                    'token after the word is ".", "(" or ":"'),
}
# Mutants that the checks must detect, one or more of every family. A
# change of the grammar that changes the shape of one of these productions
# leaves its id unchecked, and the run is incomplete until it is updated.
CONTROLS = [
    "Args/1.0.0:drop-punctuation",
    "Atom/0:duplicate-alternative",
    "CommandLine/:old-command-line",
    "HeaderGuard/1:required-to-opt",
    "LineTail/0.0.0:opt-to-required",
    "Names/1:star-to-plus",
    "TypeArgs/0:swap-punctuation",
    "VarWord/0:drop-word",
]
STOP = threading.Event()


# ---------------------------------------------------------------------------
# The mutants

def serialize(node):
    """The EBNF text of an expression of ebnf_check."""
    kind = node.kind
    if kind == "name":
        return node.value
    if kind == "literal":
        return f'"{node.value}"'
    if kind == "code":
        return node.value
    if kind == "range":
        first, last = node.value.split("\0")
        return f'"{first}" … "{last}"'
    if kind in ("opt", "star", "plus"):
        inner = node.children[0]
        text = serialize(inner)
        if inner.kind in ("alt", "seq", "minus", "range"):
            text = f"({text})"
        return text + {"opt": "?", "star": "*", "plus": "+"}[kind]
    if kind == "minus":
        left, right = node.children
        left_text = serialize(left)
        if left.kind in ("alt", "seq", "minus", "range"):
            left_text = f"({left_text})"
        right_text = serialize(right)
        if right.kind not in ("name", "literal", "code"):
            right_text = f"({right_text})"
        return f"{left_text} - {right_text}"
    if kind == "seq":
        return " ".join(f"({serialize(c)})" if c.kind in ("alt", "range") else serialize(c)
                        for c in node.children)
    if kind == "alt":
        return " | ".join(f"({serialize(c)})" if c.kind == "alt" else serialize(c) for c in node.children)
    raise ValueError(f"unknown node {kind}")


def parse_expression(text):
    """The expression of an EBNF text."""
    return next(Parser(tokenize(f"X = {text}")[0]).productions())[3]


def strip(node):
    """An expression without line numbers, to compare two expressions."""
    return Expr(node.kind, tuple(strip(c) for c in node.children), node.value)


def productions(text):
    """The productions of a grammar text: name, expression, the start and
    end of the text of the expression, and its line."""
    tokens = [(m.lastgroup, m.group(), m.start(), m.end()) for m in TOKEN.finditer(text)
              if m.lastgroup not in ("space", "comment")]
    starts = [i for i in range(len(tokens) - 1)
              if tokens[i][0] == "name" and tokens[i + 1][:2] == ("op", "=")]
    parsed = list(Parser(tokenize(text)[0]).productions())
    out = []
    for number, i in enumerate(starts):
        last = (starts[number + 1] if number + 1 < len(starts) else len(tokens)) - 1
        name, line, _, expression = parsed[number]
        assert name == tokens[i][1]
        out.append((name, expression, tokens[i + 1][3], tokens[last][3], line))
    return out


def word_lists(parsed):
    """The productions that list words and that a class excludes."""
    excluded = set()

    def walk(node, under_minus=False):
        if node.kind == "name" and under_minus:
            excluded.add(node.value)
        for number, child in enumerate(node.children):
            walk(child, under_minus or (node.kind == "minus" and number == 1))

    expressions = {name: expression for name, expression, _, _, _ in parsed}
    for expression in expressions.values():
        walk(expression)
    # A list of words can name other lists: VarWord | RootWord.
    changed = True
    while changed:
        changed = False
        for name in list(excluded):
            node = expressions.get(name)
            for child in (node.children if node is not None and node.kind == "alt" else ()):
                if child.kind == "name" and child.value not in excluded:
                    excluded.add(child.value)
                    changed = True
    return {name for name in excluded
            if name in expressions and expressions[name].kind == "alt"
            and any(c.kind == "literal" for c in expressions[name].children)}


def replace(node, path, new):
    """node with the node at path replaced by new; None removes it."""
    if not path:
        return new
    children = list(node.children)
    child = replace(children[path[0]], path[1:], new)
    if child is None:
        del children[path[0]]
    else:
        children[path[0]] = child
    if node.kind in ("alt", "seq") and len(children) == 1:
        return children[0]
    if not children:
        return None
    return Expr(node.kind, tuple(children), node.value, node.line)


def nodes(node, path=()):
    yield path, node
    for number, child in enumerate(node.children):
        yield from nodes(child, path + (number,))


def changes(name, expression, words):
    """The mutations of one production: (operator, path, new expression).
    An alternative of a list of words that a minus excludes is no choice,
    so it is never doubled, and removing it is drop-word."""
    excluded = set()
    for path, node in nodes(expression):
        if node.kind == "minus":
            excluded |= {path + (1,) + inner for inner, _ in nodes(node.children[1])}
    for path, node in nodes(expression):
        parent = None
        if path:
            parent = expression
            for step in path[:-1]:
                parent = parent.children[step]
        if node.kind == "opt":
            yield "opt-to-required", path, replace(expression, path, node.children[0])
        if node.kind == "star":
            yield "star-to-plus", path, replace(expression, path, Expr("plus", node.children))
            yield "star-to-opt", path, replace(expression, path, Expr("opt", node.children))
        if node.kind == "plus":
            yield "plus-to-star", path, replace(expression, path, Expr("star", node.children))
        if parent is not None and parent.kind == "seq":
            if node.kind not in ("opt", "star"):
                yield "required-to-opt", path, replace(expression, path, Expr("opt", (node,)))
            if node.kind == "literal" and not node.value[:1].isalpha():
                yield "drop-punctuation", path, replace(expression, path, None)
        if node.kind == "literal" and node.value in SWAP and parent is not None:
            yield "swap-punctuation", path, replace(expression, path, Expr("literal", (), SWAP[node.value]))
        if parent is not None and parent.kind == "alt":
            if name in words:
                yield "drop-word", path, replace(expression, path, None)
            else:
                yield "drop-alternative", path, replace(expression, path, None)
                if path not in excluded:
                    doubled = parent.children[:path[-1] + 1] + (node,) + parent.children[path[-1] + 1:]
                    yield "duplicate-alternative", path, replace(expression, path[:-1],
                                                                  Expr("alt", doubled, "", parent.line))


def mutants(text):
    """The mutants of a grammar text, in a fixed order: a list of dicts
    with id, family, production, before, after and text."""
    parsed = productions(text)
    words = word_lists(parsed)
    family = {"opt-to-required": "optionality", "required-to-opt": "optionality",
              "star-to-plus": "repetition", "plus-to-star": "repetition", "star-to-opt": "repetition",
              "drop-alternative": "alternatives", "duplicate-alternative": "alternatives",
              "drop-punctuation": "punctuation", "swap-punctuation": "punctuation",
              "drop-word": "word exclusions", "old-command-line": "command line"}
    out = []
    seen = set()
    for name, expression, start, end, line in parsed:
        before = serialize(expression)
        found = list(changes(name, expression, words))
        if name == "CommandLine":
            found.append(("old-command-line", (), parse_expression(OLD_COMMAND_LINE)))
        for operator, path, new in found:
            if new is None:
                continue
            after = serialize(new)
            if after == before:
                continue
            identifier = f"{name}/{'.'.join(map(str, path))}:{operator}"
            if identifier in seen:
                continue
            seen.add(identifier)
            out.append({"id": identifier, "family": family[operator], "production": name, "line": line,
                        "before": before, "after": after, "text": text[:start] + " " + after + text[end:]})
    return out


# ---------------------------------------------------------------------------
# The checks

class Checks:
    """The checks of the grammar, with the corpus and the sources of the
    unchanged grammar."""

    def __init__(self, text, root):
        self.root = root
        grammar, cases, _, failures = fast_corpus(text)
        if failures:
            raise ValueError("the corpus of the unchanged grammar fails")
        self.corpus = references(grammar, cases)
        self.sources = [*case_sources(root), *fenced_sources(root)]
        self.negative = negative_cases(root)

    def run(self, text, deadline=None):
        """The outcome of a grammar text: (outcome, check, details)."""
        try:
            errors = ebnf_check.check(text)
            if errors:
                return "invalid", "structure", errors[:3]
            grammar = Grammar(text)
        except Exception as error:  # A crash of a check makes the mutant invalid.
            return "invalid", "structure", [f"{type(error).__name__}: {error}"]
        stages = (("corpus", lambda: self.corpus_errors(grammar)),
                  ("review", lambda: self.review_errors(text, grammar)))
        for name, stage in stages:
            if deadline is not None and time.monotonic() > deadline:
                return "timeout", name, []
            try:
                errors = stage()
            except Exception as error:  # A crash of a check makes the mutant invalid.
                return "invalid", name, [f"{type(error).__name__}: {error}"]
            # A stage that ends after the deadline is a timeout, whatever it
            # found, so that slow detections and slow survivors count alike.
            if deadline is not None and time.monotonic() > deadline:
                return "timeout", name, []
            if errors:
                return "detected", name, errors[:3]
        return "surviving", None, []

    def corpus_errors(self, grammar):
        for (root, source), wanted in self.corpus.items():
            found = reference(grammar, source, root)
            if found != wanted:
                return [f"{root} {source!r}: {found or 'two readings'}, not {wanted}"]
        return []

    def review_errors(self, text, grammar):
        root = self.root
        errors = []
        for label, kind, source, required in self.sources:
            parses, _ = review(grammar, source, kind)
            if parses == 2 or (parses == 0 and required):
                return [f"{label}: {'two parses' if parses == 2 else 'no parse'}"]
        errors += check_negative_syntax(grammar, root, cases=self.negative)[0]
        errors += check_command_line(text)
        errors += check_grammar_roots(text, grammar, root)[0]
        errors += check_invocation_spacing(grammar, root)
        errors += check_optional_comma_fixtures(grammar, root)
        errors += check_negative_guard(grammar, root) + check_position_guard(grammar, root)
        return errors


def shard_range(total, shard, shards):
    return total * shard // shards, total * (shard + 1) // shards


def search(text, root, shard=0, shards=1, time_limit=None, mutant_limit=MUTANT_LIMIT, only=None):
    """Check the mutants of a shard and return its result."""
    began = time.monotonic()
    found = mutants(text)
    if only:
        unknown = sorted(set(only) - {m["id"] for m in found})
        if unknown:
            raise LookupError(f"no mutant has the id {', '.join(unknown)}")
        found = [m for m in found if m["id"] in only]
    start, end = shard_range(len(found), shard, shards)
    checks = Checks(text, root)
    baseline = checks.run(text)
    result = {"shard": {"index": shard, "count": shards, "start": start, "end": end},
              "mutants": len(found), "baseline": list(baseline[:2]), "outcomes": [],
              "checks": {"corpus": len(checks.corpus), "sources": len(checks.sources),
                         "rejected cases": len(checks.negative)}}
    if baseline[0] != "surviving":
        result.update(status="baseline", reached=start)
        return result
    status = "complete"
    index = start
    while index < end:
        if STOP.is_set():
            status = "canceled"
            break
        if time_limit is not None and time.monotonic() - began >= time_limit:
            status = "timeout"
            break
        mutant = found[index]
        if mutant["id"] in EQUIVALENT:
            outcome, check, details = "equivalent", None, [EQUIVALENT[mutant["id"]]]
        else:
            outcome, check, details = checks.run(mutant["text"], time.monotonic() + mutant_limit)
        result["outcomes"].append({key: mutant[key] for key in ("id", "family", "production", "line", "before",
                                                                "after")}
                                  | {"index": index, "outcome": outcome, "check": check, "details": details})
        index += 1
    result.update(status=status, reached=index)
    return result


# ---------------------------------------------------------------------------
# Merge

OUTCOMES = ("detected", "surviving", "invalid", "timeout", "equivalent")


def merge(results, shards, controls=None):
    """The status of a run from the results of its shards: complete,
    failed or incomplete, with the lines of its report."""
    controls = CONTROLS if controls is None else controls
    by_shard = {}
    for result in results:
        by_shard.setdefault(result["shard"]["index"], result)
    if len(by_shard) != len(results):
        return "incomplete", ["Two results are of the same shard."]
    if any(r["grammar"] != results[0]["grammar"] or r["shard"]["count"] != shards
           or r["mutants"] != results[0]["mutants"] for r in results):
        return "incomplete", ["The results are of different grammars or numbers of shards."]
    states = []
    for shard in range(shards):
        result = by_shard.get(shard)
        if result is None:
            states.append(f"shard {shard}: no result: the shard was skipped or canceled, or failed before "
                          f"it wrote one")
        elif result["status"] == "baseline":
            states.append(f"shard {shard}: the unchanged grammar fails the check {result['baseline'][1]}")
        elif result["status"] != "complete":
            states.append(f"shard {shard}: {result['status']} at mutant {result['reached']} of "
                          f"{result['shard']['start']} to {result['shard']['end']}")
    outcomes = [o for r in results for o in r["outcomes"]]
    by_id = {o["id"]: o for o in outcomes}
    missed = [c for c in controls if c in by_id and by_id[c]["outcome"] != "detected"]
    unchecked = [c for c in controls if c not in by_id]
    counts = {}
    for o in outcomes:
        counts.setdefault(o["family"], dict.fromkeys(OUTCOMES, 0))[o["outcome"]] += 1
    total = {name: sum(c[name] for c in counts.values()) for name in OUTCOMES}
    scored = total["detected"] + total["surviving"]
    lines = []
    if results:
        lines += [f"Grammar: `{results[0]['grammar']['path']}`, SHA-256 `{results[0]['grammar']['sha256']}`. "
                  f"{results[0]['mutants']} mutants in {shards} shards; {len(outcomes)} checked.", "",
                  f"Score: {total['detected']} detected of {scored} = detected + surviving"
                  + (f" ({100 * total['detected'] / scored:.1f}%)" if scored else "")
                  + f". Not in the denominator: {total['invalid']} invalid, {total['timeout']} timed out, "
                  f"{total['equivalent']} equivalent.", "",
                  "| Family | Detected | Surviving | Invalid | Timed out | Equivalent |",
                  "|---|---|---|---|---|---|"]
        for name in sorted(counts):
            c = counts[name]
            lines.append(f"| {name} | {c['detected']} | {c['surviving']} | {c['invalid']} | {c['timeout']} "
                         f"| {c['equivalent']} |")
        lines.append("")
        lines += [f"Control mutants: {len(controls) - len(missed) - len(unchecked)} of {len(controls)} detected."]
        lines += [f"- missed: `{c}` is {by_id[c]['outcome']}" for c in missed]
        lines += [f"- not checked: `{c}`" for c in unchecked]
        lines.append("")
    if states:
        lines += ["The run is incomplete:", ""] + [f"- {s}" for s in states] + [""]
    survivors = [o for o in outcomes if o["outcome"] == "surviving"]
    if survivors:
        checked = results[0]["checks"]
        lines += ["## Surviving mutants", "",
                  f"Every check passed on these mutants: the structure, the corpus ({checked['corpus']} inputs), "
                  f"and the review ({checked['sources']} sources and {checked['rejected cases']} rejected "
                  f"syntax cases, the command line, the marked roots and the fixtures). The production "
                  f"changed is the rule that no check covers.", ""]
        for o in survivors:
            lines += [f"### `{o['id']}`", "", f"Production `{o['production']}`, line {o['line']} of "
                      f"`spec/grammar.ebnf`.", "", "```diff", f"- {o['production']} = {o['before']}",
                      f"+ {o['production']} = {o['after']}", "```", "",
                      f"Replay: `python3 tools/grammar_mutation.py --only '{o['id']}'`", ""]
    status = "incomplete" if states or unchecked else "failed" if missed else "complete"
    return status, [f"# Mutations of the grammar: {status}", ""] + lines


# ---------------------------------------------------------------------------
# Self-test

SMALL = ('(* scanner: EOF NL *)\n(* roots: File *)\n'
         'File = Item* EOF\nItem = "a" Name ("," Name)* NL | "b" Other NL\nName = ID - Word\n'
         'Word = "a" | "b" | More\nMore = "e"\nOther = ID - ("c" | "d")\nExpr = Name\n')


def shard_result(outcomes, shard=0, shards=1):
    """A result of a shard for the self-test."""
    return {"shard": {"index": shard, "count": shards, "start": 0, "end": len(outcomes)}, "mutants": len(outcomes),
            "status": "complete", "reached": len(outcomes), "grammar": {"path": "g", "sha256": "0"},
            "checks": {"corpus": 1, "sources": 1, "rejected cases": 1},
            "outcomes": [{"id": identifier, "family": "f", "outcome": outcome, "production": "P", "line": 1,
                          "before": "x", "after": "y"} for identifier, outcome in outcomes]}


def self_test():
    errors = []
    found = mutants(SMALL)
    identifiers = [m["id"] for m in found]
    if identifiers != [m["id"] for m in mutants(SMALL)] or len(set(identifiers)) != len(identifiers):
        errors.append("self-test: the ids of the mutants are not stable and unique")
    expected = {"File/0:star-to-plus", "Item/0.2:star-to-opt", "Item/0.2.0.0:drop-punctuation",
                "Item/0.2.0.0:swap-punctuation", "Item/1:drop-alternative", "Word/0:drop-word",
                "Other/1.0:drop-alternative", "Word/2:drop-word"}
    if not expected <= set(identifiers):
        errors.append(f"self-test: mutations are missing: {sorted(expected - set(identifiers))}")
    if {"Other/1.0:duplicate-alternative", "Word/0:duplicate-alternative", "Word/2:duplicate-alternative",
            "Word/2:drop-alternative"} & set(identifiers):
        errors.append("self-test: a word that a minus excludes is doubled, or dropped as an alternative")
    for mutant in found:
        changed = {name: serialize(expression) for name, expression, _, _, _ in productions(mutant["text"])}
        if changed.get(mutant["production"]) != mutant["after"]:
            errors.append(f"self-test: the text of {mutant['id']} is not its change")
    real = Path(__file__).resolve().parent.parent / "spec" / "grammar.ebnf"
    if real.is_file():
        text = real.read_text(encoding="utf-8")
        for name, expression, _, _, _ in productions(text):
            if strip(parse_expression(serialize(expression))) != strip(expression):
                errors.append(f"self-test: the text of {name} does not parse back to it")
        identifiers = {m["id"] for m in mutants(text)}
        missing = set(CONTROLS) - identifiers
        if missing:
            errors.append(f"self-test: control mutants are no mutants of the grammar: {sorted(missing)}")
        stale = set(EQUIVALENT) - identifiers
        if stale:
            errors.append(f"self-test: equivalent mutants are no mutants of the grammar: {sorted(stale)}")
        if set(EQUIVALENT) & set(CONTROLS):
            errors.append("self-test: a control mutant is listed as equivalent")
    if merge([shard_result([("a", "detected"), ("b", "surviving")])], 1, ["a"])[0] != "complete":
        errors.append("self-test: a run that detects its control mutants is not complete")
    if merge([shard_result([("a", "surviving")])], 1, ["a"])[0] != "failed":
        errors.append("self-test: a missed control mutant does not fail")
    if merge([shard_result([("a", "detected")], 0, 2)], 2, ["a"])[0] != "incomplete":
        errors.append("self-test: a missing shard is not incomplete")
    if merge([shard_result([("b", "detected")])], 1, ["a"])[0] != "incomplete":
        errors.append("self-test: an unchecked control mutant is not incomplete")
    twice = shard_result([("a", "detected")], 0, 2)
    if merge([twice, twice, shard_result([("b", "detected")], 1, 2)], 2, ["a"])[0] != "incomplete":
        errors.append("self-test: a merge counts two results of one shard")
    return errors


def tracked_digest(root):
    """The SHA-256 of the files that the checks read."""
    digest = hashlib.sha256()
    for path in sorted([*(root / "spec").rglob("*"), *(root / "conformance").rglob("*"),
                        *(root / "tools").glob("*.json")]):
        if path.is_file():
            digest.update(str(path.relative_to(root)).encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--shard", default="0/1", help="the shard K/N to check")
    parser.add_argument("--result", help="write the result of the shard as JSON to this file")
    parser.add_argument("--time-limit", type=float, help="stop the shard after this many seconds")
    parser.add_argument("--mutant-limit", type=float, default=MUTANT_LIMIT,
                        help="the seconds that the checks of one mutant may take")
    parser.add_argument("--only", nargs="+", help="check only the mutants with these ids")
    parser.add_argument("--list", action="store_true", help="list the ids of the mutants")
    parser.add_argument("--merge", nargs="+", help="merge the results of the shards in these files")
    parser.add_argument("--shards", type=int, help="the number of shards of a merge")
    parser.add_argument("--report", help="write the report of a merge as Markdown to this file")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        errors = self_test()
        for error in errors:
            print(error)
        print(f"self-test: {len(errors)} errors", file=sys.stderr)
        return 1 if errors else 0
    if args.merge:
        results = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.merge if Path(p).is_file()]
        status, lines = merge(results, args.shards or 1)
        text = "\n".join(lines) + "\n"
        if args.report:
            Path(args.report).write_text(text, encoding="utf-8")
        print(text)
        return 0 if status == "complete" else 1
    root = Path(args.root).resolve()
    text = (root / "spec" / "grammar.ebnf").read_text(encoding="utf-8")
    if args.list:
        for mutant in mutants(text):
            print(f"{mutant['id']}\t{mutant['after']}")
        return 0
    before = tracked_digest(root)
    shard, shards = (int(part) for part in args.shard.split("/"))
    try:
        result = search(text, root, shard, shards, args.time_limit, args.mutant_limit, args.only)
    except LookupError as error:
        print(f"grammar_mutation.py: {error}", file=sys.stderr)
        return 1
    result.update(version=1, grammar={"path": "spec/grammar.ebnf", "sha256": hashlib.sha256(text.encode()).hexdigest()})
    if tracked_digest(root) != before:
        print("the files of the repository changed during the run")
        result["status"] = "changed files"
    if args.result:
        Path(args.result).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    counts = {}
    for outcome in result["outcomes"]:
        counts[outcome["outcome"]] = counts.get(outcome["outcome"], 0) + 1
        if outcome["outcome"] in ("surviving", "invalid", "timeout") or args.only:
            print(f"{outcome['id']}: {outcome['outcome']}" + (f" by {outcome['check']}" if outcome["check"] else ""))
            print(f"  - {outcome['production']} = {outcome['before']}")
            print(f"  + {outcome['production']} = {outcome['after']}")
            for detail in outcome["details"]:
                print(f"  {detail}")
    missed = [c for c in CONTROLS if any(o["id"] == c and o["outcome"] != "detected" for o in result["outcomes"])]
    # A run of all mutants checks every control; a shard or --only need not.
    if shards == 1 and not args.only and result["status"] == "complete":
        missed += sorted(set(CONTROLS) - {o["id"] for o in result["outcomes"]})
    print(f"shard {shard}/{shards}: {result['status']}, {result['reached'] - result['shard']['start']} of the "
          f"{result['shard']['end'] - result['shard']['start']} mutants from {result['shard']['start']} of "
          f"{result['mutants']}; " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
          + (f"; missed controls: {', '.join(missed)}" if missed else ""), file=sys.stderr)
    return 0 if result["status"] == "complete" and not missed else 1


if __name__ == "__main__":
    sys.setrecursionlimit(100000)
    threading.stack_size(256 * 1024 * 1024)
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda *_: STOP.set())
    outcome = []
    worker = threading.Thread(target=lambda: outcome.append(main()))
    worker.start()
    while worker.is_alive():
        worker.join(0.5)
    sys.exit(outcome[0] if outcome else 1)
