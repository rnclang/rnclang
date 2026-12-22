#!/usr/bin/env python3
"""Generate a deterministic corpus of short inputs from the grammar and
review every input.

The generator derives token sequences from the syntax grammar that
grammar_review.py lowers from spec/grammar.ebnf, renders each one as
source text, scans the text again, and reviews it with the reference
rules of grammar_review.py: the chart parser and the source-space rules.
It never runs an input.

The fast profile of every pull request derives these inputs, for each
root, File and Expr, in this order:

- rules: one input for every lowered rule that the root reaches, in the
  shortest context that reaches it, with the shortest expansion of every
  other nonterminal;
- pairs: one input for every rule and every rule of each nonterminal in
  it, so that each alternative stands in each place where it can stand.
  This is the depth of the profile: two rules that are not the shortest;
- spellings: one input for every word that an identifier class admits,
  in the first place where the class stands, and one for every spelling
  of a token kind and of a block marker below.

Terminals are those of grammar_conflicts.py: one for each word of the
grammar and ID for every other identifier, spelled x. A NUM is 1, a DUR
1s, a STR "s", a RAW 'r' and a BLOCK the marker | with one line of text.
The spellings add the NUM 0o7 and 1.5, the DUR 1m30s, the STR "$(x)" with
an insertion, and the markers >, |- and f| with an insertion. Tokens are
separated by one space, except the parts of a Symbol, the token after
"@" and the token after a "-" that starts a line, which touch. NL ends a
line, and IN and OUT change the indentation of the next line by four
spaces. An indented block is never empty: the generator expands a
nonterminal of the block when its shortest expansion is empty. An Expr is
rendered as the insertion of a template file, $(...).

The result of an input is one of:

- valid: the scan gives the derived tokens and the review finds one
  reading;
- generator: the text is no valid source for a reason outside the
  context-free grammar, so it is no evidence: the scan gives other tokens,
  a source-space rule rejects the text, or BAREWHEN stands before "(", "["
  or "-";
- ambiguous: the review finds two readings. This fails the run;
- rejected: the scan gives the derived tokens and the review rejects them.
  This fails the run, because the input was derived from the grammar.

A failing input is reduced while it keeps its result, and shown with both
readings and with a command that replays it. Only the first 100 failures
are reduced, so that a broken grammar still fails fast.

The limits of the profile are the length of an input, --max-tokens, and
the number of inputs of a root, --max-cases, in the order above. Inputs
with the same tokens and spellings count once. An input that a limit drops
is truncated coverage, and the report and the corpus say how much.

The corpus is JSON with these keys: "version" (1), "grammar" (its path and
SHA-256), "profile" (the limits), "coverage" (for each root: the lowered
rules, those covered, the uncovered ones and the truncated inputs), and
"cases", a list of objects with "id", "root", "kind", "source" (the text,
or null if the tokens have no text), "tokens" (the terminal names),
"result" and "readings" (1 for valid, 2 for ambiguous, 0 otherwise).

Usage: grammar_corpus.py [--corpus FILE] [--report FILE] [--max-tokens N]
                         [--max-cases N] [--replay ID] [root]
       grammar_corpus.py --self-test

The exit status is 0 when no input is ambiguous or rejected, and 1
otherwise.
"""

import argparse
import hashlib
import heapq
import json
import sys
import threading
from pathlib import Path

from ebnf_check import Parser as EBNFParser, tokenize as ebnf_tokens
from grammar_conflicts import Terminals
from grammar_review import Grammar, ScanError, review, scan, scan_template

ROOTS = ("File", "Expr")
MAX_TOKENS = 40
MAX_CASES = 6000
# The most failures that are reduced; the others are shown as they are.
MAX_REDUCED = 100
TEXT = {"ID": "x", "BAREWHEN": "when", "DASH": "-", "NUM": "1", "DUR": "1s", "STR": '"s"', "RAW": "'r'",
        "BLOCK": "|"}
SPELLINGS = {"NUM": ["0o7", "1.5"], "DUR": ["1m30s"], "STR": ['"$(x)"'], "BLOCK": [">", "|-", "f|"]}
# The nonterminals whose tokens touch (grammar_review.py, source rule
# 33.14(15)).
TOUCHING = {"Symbol"}


class Tok:
    """A terminal of an input, its text, and whether it touches the token
    before it."""

    __slots__ = ("name", "text", "touching")

    def __init__(self, name, text=None, touching=False):
        self.name = name
        self.text = TEXT.get(name, name[1:-1] if name.startswith('"') else "") if text is None else text
        self.touching = touching

    def key(self):
        return (self.name, self.text, self.touching)


class Generator:
    """Derivations of a lowered grammar for one root."""

    def __init__(self, grammar, terminals, root):
        self.grammar = grammar
        self.terminals = terminals
        self.root = root
        self.find_shortest()
        self.find_nonempty()
        self.context = self.find_context()

    def find_shortest(self):
        """The length of the shortest expansion of each nonterminal, and the
        rule that gives it."""
        self.length = {}
        self.shortest = {}
        changed = True
        while changed:
            changed = False
            for r, (lhs, rhs) in enumerate(self.grammar.rules):
                if all(not isinstance(s, str) or s in self.length for s in rhs):
                    total = self.size(rhs)
                    if lhs not in self.length or total < self.length[lhs]:
                        self.length[lhs] = total
                        self.shortest[lhs] = r
                        changed = True

    def find_nonempty(self):
        """The shortest expansion of each nonterminal that has a token: the
        rule and the position of the symbol that gives the token."""
        size = {}
        self.nonempty = {}
        changed = True
        while changed:
            changed = False
            for r, (lhs, rhs) in enumerate(self.grammar.rules):
                base = self.size(rhs)
                for p, symbol in enumerate(rhs):
                    if not isinstance(symbol, str):
                        total, choice = base, (r, None)
                    elif symbol in size:
                        total, choice = base - self.length[symbol] + size[symbol], (r, p)
                    else:
                        continue
                    if lhs not in size or total < size[lhs]:
                        size[lhs] = total
                        self.nonempty[lhs] = choice
                        changed = True

    def find_context(self):
        """The shortest context of each nonterminal from the root: the path
        of (rule, position) pairs from the root to it."""
        context = {self.root: ()}
        cost = {self.root: 0}
        heap = [(0, 0, self.root)]
        order = 1
        while heap:
            weight, _, name = heapq.heappop(heap)
            if weight > cost[name]:
                continue
            for r in self.grammar.by_lhs[name]:
                rhs = self.grammar.rules[r][1]
                for k, symbol in enumerate(rhs):
                    if isinstance(symbol, str):
                        new = weight + self.size(rhs) - self.length[symbol]
                        if symbol not in cost or new < cost[symbol]:
                            cost[symbol] = new
                            context[symbol] = context[name] + ((r, k),)
                            heapq.heappush(heap, (new, order, symbol))
                            order += 1
        return context

    def size(self, symbols):
        return sum(self.length[s] if isinstance(s, str) else 1 for s in symbols)

    def terminal(self, symbol):
        return Tok(self.terminals.representative(self.terminals.bits(symbol)))

    def expand(self, name, nonempty=False):
        if nonempty:
            r, p = self.nonempty[name]
            return self.build(r, force=p)
        return self.build(self.shortest[name])

    def build(self, r, override=None, force=None):
        """The tokens of rule r. override is (k, tokens) for the k-th symbol;
        force is the position of a symbol that must give a token."""
        lhs, rhs = self.grammar.rules[r]
        pieces = []
        for k, symbol in enumerate(rhs):
            if override and override[0] == k:
                pieces.append(list(override[1]))
            elif not isinstance(symbol, str):
                pieces.append([self.terminal(symbol)])
            else:
                pieces.append(self.expand(symbol, nonempty=k == force))
        # An indented block is never empty: the scanner makes no OUT right
        # after an IN.
        for i, symbol in enumerate(rhs):
            if symbol != ("kind", "IN"):
                continue
            j = next((j for j in range(i + 1, len(rhs)) if rhs[j] == ("kind", "OUT")), None)
            if j is None or any(pieces[i + 1:j]):
                continue
            for p in range(i + 1, j):
                if isinstance(rhs[p], str) and not (override and override[0] == p) and rhs[p] in self.nonempty:
                    pieces[p] = self.expand(rhs[p], nonempty=True)
                    break
        out = [tok for piece in pieces for tok in piece]
        if lhs in TOUCHING:
            out = out[:1] + [Tok(t.name, t.text, True) for t in out[1:]]
        return out

    def sentence(self, name, tokens):
        """The tokens of the shortest context of name around tokens, a
        list of tokens that stands for name."""
        for r, k in reversed(self.context[name]):
            tokens = self.build(r, (k, tokens))
        return tokens

    def inputs(self):
        """Yield (kind, covers, tokens) in a fixed order. covers lists the
        lowered rules that the input uses beyond its context."""
        rules = self.grammar.rules
        reachable = [r for r, (lhs, _) in enumerate(rules) if lhs in self.context]
        for r in reachable:
            yield "rules", [r], self.sentence(rules[r][0], self.build(r))
        for r in reachable:
            lhs, rhs = rules[r]
            for k, symbol in enumerate(rhs):
                if isinstance(symbol, str):
                    for r2 in self.grammar.by_lhs[symbol]:
                        yield "pairs", [r, r2], self.sentence(lhs, self.build(r, (k, self.build(r2))))
        seen = set()
        for r in reachable:
            lhs, rhs = rules[r]
            for k, symbol in enumerate(rhs):
                if isinstance(symbol, str) or symbol in seen:
                    continue
                seen.add(symbol)
                bits = self.terminals.bits(symbol)
                if bits & (bits - 1):
                    spellings = [Tok(name) for name in self.terminals.list(bits) if name != "ID"]
                else:
                    name = self.terminals.list(bits)[0]
                    spellings = [Tok(name, text) for text in SPELLINGS.get(name, [])]
                for tok in spellings:
                    yield "spellings", [r], self.sentence(lhs, self.build(r, (k, [tok])))


def render(tokens, root):
    """The source text of a token list, or None if it has no text."""
    lines = []
    line = None
    indent = 0
    for i, tok in enumerate(tokens):
        if tok.name == "NL":
            if line is None:
                return None
            lines.append(line)
            line = None
        elif tok.name == "IN":
            if i + 1 < len(tokens) and tokens[i + 1].name == "OUT":
                return None
            indent += 4
        elif tok.name == "OUT":
            indent -= 4
            if indent < 0:
                return None
        elif tok.name in ("EOF", "$end"):
            continue
        elif line is None:
            line = " " * indent + tok.text
        else:
            previous = tokens[i - 1]
            glue = (tok.touching or previous.name == '"@"'
                    or previous.name == '"-"' and line.strip() == "-")
            line += ("" if glue else " ") + tok.text
        if tok.name == "BLOCK":
            lines.append(line)
            lines.append(" " * (indent + 4) + ("$(x)" if tok.text.startswith("f") else "text"))
            line = None
    if line is not None:
        lines.append(line)
    if root == "Expr":
        if len(lines) != 1:
            return None
        return "$(" + lines[0] + ")\n"
    return "".join(f"{text}\n" for text in lines)


def same_tokens(derived, scanned):
    """Whether the scanned tokens are the derived ones."""
    derived = [tok for tok in derived if tok.name != "$end"]
    if len(derived) != len(scanned):
        return False
    for tok, token in zip(derived, scanned):
        if tok.name in ("ID", "BAREWHEN") or tok.name.startswith('"'):
            if token.text != tok.text or token.kind not in ("ID", "PUNCT"):
                return False
        elif token.kind != tok.name or tok.name == "BLOCK" and token.text != tok.text:
            return False
    return True


def classify(grammar, tokens, root):
    """The result of an input: (result, text, messages)."""
    names = [tok.name for tok in tokens]
    for i, name in enumerate(names):
        if name == "BAREWHEN":
            rest = names[i + 1:i + 3]
            if rest and rest[0] in ('"when"', "BAREWHEN"):
                rest = rest[1:]
            if rest and rest[0] in ('"("', '"["', '"-"'):
                return "generator", None, ["BAREWHEN before a bracket or a minus"]
    text = render(tokens, root)
    if text is None:
        return "generator", None, ["the tokens have no text: a line without tokens, an empty indented "
                                   "block, or a layout token inside an expression"]
    try:
        if root == "Expr":
            # The insertion of a string in the expression comes first.
            insertions = scan_template(text)
            scanned = insertions[-1] if insertions else None
        else:
            scanned, _ = scan(text)
    except ScanError as error:
        return "generator", text, [f"scanner: {error}"]
    if scanned is None or not same_tokens(tokens, scanned):
        return "generator", text, ["the scan gives other tokens"]
    parses, messages = review(grammar, text, "template" if root == "Expr" else "file")
    if parses == 1:
        return "valid", text, []
    if parses == 2:
        return "ambiguous", text, messages
    if any("source rule" in m for m in messages):
        return "generator", text, messages
    return "rejected", text, messages


def reduce_input(grammar, tokens, root, result):
    """Remove runs of tokens, the longest first, while the input keeps its
    result."""
    current = list(tokens)
    size = len(current) - 1
    while size >= 1:
        for start in range(len(current) - size + 1):
            candidate = current[:start] + current[start + size:]
            if classify(grammar, candidate, root)[0] == result:
                current = candidate
                size = min(size, len(current) - 1)
                break
        else:
            size -= 1
    return current


def generate(text, roots=ROOTS, max_tokens=MAX_TOKENS, max_cases=MAX_CASES):
    """The cases of a grammar text and the coverage of each root."""
    grammar = Grammar(text, roots=roots)
    terminals = Terminals(grammar)
    cases = []
    coverage = {}
    for root in roots:
        generator = Generator(grammar, terminals, root)
        reachable = {r for r, (lhs, _) in enumerate(grammar.rules) if lhs in generator.context}
        covered = set()
        truncated = {"length": 0, "cases": 0}
        seen = {}
        count = 0
        for kind, covers, tokens in generator.inputs():
            key = tuple(tok.key() for tok in tokens)
            if key in seen:
                # The same input covers the rules of both derivations.
                if seen[key] is not None:
                    seen[key]["covers"] += [r for r in covers if r not in seen[key]["covers"]]
                    covered.update(covers)
                continue
            seen[key] = None
            if len(tokens) > max_tokens:
                truncated["length"] += 1
                continue
            if count >= max_cases:
                truncated["cases"] += 1
                continue
            count += 1
            covered.update(covers)
            seen[key] = {"id": f"{root}-{count}", "root": root, "kind": kind, "covers": list(covers),
                         "toks": tokens, "tokens": [tok.name for tok in tokens]}
            cases.append(seen[key])
        coverage[root] = {"rules": len(reachable), "covered": len(covered & reachable),
                          "uncovered": sorted(reachable - covered), "truncated": truncated}
    return grammar, cases, coverage


def run(text, max_tokens=MAX_TOKENS, max_cases=MAX_CASES, replay=None):
    """Generate and review the cases; reduce the failures."""
    grammar, cases, coverage = generate(text, max_tokens=max_tokens, max_cases=max_cases)
    if replay:
        cases = [c for c in cases if c["id"] == replay]
        if not cases:
            raise LookupError(f"no input {replay} with these limits")
    for case in cases:
        case["result"], case["source"], case["messages"] = classify(grammar, case["toks"], case["root"])
    failures = [c for c in cases if c["result"] in ("ambiguous", "rejected")]
    for number, case in enumerate(failures):
        case["witness"] = case["source"]
        if number < MAX_REDUCED:
            reduced = reduce_input(grammar, case["toks"], case["root"], case["result"])
            _, case["witness"], case["messages"] = classify(grammar, reduced, case["root"])
    return grammar, cases, coverage, failures


def replay_command(case, max_tokens, max_cases, root="."):
    limits = "" if root == "." else f" {root}"
    if max_tokens != MAX_TOKENS:
        limits += f" --max-tokens {max_tokens}"
    if max_cases != MAX_CASES:
        limits += f" --max-cases {max_cases}"
    return f"python3 tools/grammar_corpus.py{limits} --replay {case['id']}"


def alternatives(grammar, text):
    """The alternative of a production that each lowered rule of a named
    production is: its name and its number."""
    names = {name for name, _, _, _ in EBNFParser(ebnf_tokens(text)[0]).productions()}
    return {r: (name, number) for name in names
            for number, r in enumerate(grammar.by_lhs.get(name, ()), 1)}


def witnesses(failures):
    """The failures by their reduced input: a list of (first case, ids)."""
    found = {}
    for case in failures:
        found.setdefault((case["root"], case["result"], case["witness"]), []).append(case)
    return [(same[0], [c["id"] for c in same]) for same in found.values()]


def report(grammar, text, cases, coverage, digest, failures, max_tokens, max_cases, root="."):
    """The report as Markdown."""
    counts = {}
    for case in cases:
        key = (case["root"], case["result"])
        counts[key] = counts.get(key, 0) + 1
    out = ["# Grammar corpus", "",
           f"Grammar: `spec/grammar.ebnf`, SHA-256 `{digest}`. Profile: depth 2, at most {max_tokens} tokens "
           f"an input and {max_cases} inputs a root. Reproduce it with `python3 tools/grammar_corpus.py`.", "",
           "| Root | Inputs | Valid | Generator output | Ambiguous | Rejected | Rules covered | Truncated |",
           "|---|---|---|---|---|---|---|---|"]
    for name, data in coverage.items():
        total = sum(v for (r, _), v in counts.items() if r == name)
        out.append(f"| {name} | {total} | {counts.get((name, 'valid'), 0)} | {counts.get((name, 'generator'), 0)} "
                   f"| {counts.get((name, 'ambiguous'), 0)} | {counts.get((name, 'rejected'), 0)} "
                   f"| {data['covered']} of {data['rules']} "
                   f"| {data['truncated']['length']} too long, {data['truncated']['cases']} over the limit |")
    named = alternatives(grammar, text)
    out += ["", "## Alternatives of the productions", "",
            "An alternative is covered when a valid input uses its rule beyond its context.", ""]
    for name, data in coverage.items():
        valid = {r for case in cases if case["root"] == name and case["result"] == "valid" for r in case["covers"]}
        reached = {r for case in cases if case["root"] == name for r in case["covers"]}
        missing = sorted(f"{production} {number}" for r, (production, number) in named.items()
                         if r in reached and r not in valid)
        unreached = sorted(f"{production} {number}" for r, (production, number) in named.items()
                           if r in data["uncovered"])
        out.append(f"- {name}: {len({r for r in named if r in valid})} of "
                   f"{len({r for r in named if r in reached or r in data['uncovered']})} alternatives have a valid "
                   f"input. Only generator output: {', '.join(missing) or 'none'}. "
                   f"Dropped by a limit: {', '.join(unreached) or 'none'}.")
    out.append("")
    if failures:
        out += ["## Failures", ""]
        for case, ids in witnesses(failures):
            out += [f"### {case['id']}: {case['result']}", "",
                    f"Reduced from {', '.join(ids)}:", "", "```rcl",
                    (case["witness"] or "").rstrip("\n"), "```", ""]
            out += [f"    {m}" for m in case["messages"]]
            out += ["", f"Replay: `{replay_command(case, max_tokens, max_cases, root)}`", ""]
    return "\n".join(out) + "\n"


def corpus_json(cases, coverage, digest, max_tokens, max_cases):
    data = {"version": 1, "grammar": {"path": "spec/grammar.ebnf", "sha256": digest},
            "profile": {"depth": 2, "maxTokens": max_tokens, "maxCases": max_cases},
            "coverage": coverage,
            "cases": [{"id": c["id"], "root": c["root"], "kind": c["kind"], "source": c["source"],
                       "tokens": c["tokens"], "result": c["result"],
                       "readings": {"valid": 1, "ambiguous": 2}.get(c["result"], 0)}
                      for c in cases]}
    return json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------------------
# Self-test

SCANNER = '(* scanner: EOF NL IN OUT BLOCK *)\n'
PLAIN = ('File = Item* EOF\nItem = "a" Word NL | "b" ":" NL IN Part* OUT | "c" ":" BLOCK\n'
         'Part = "p" NL\nWord = ID\nExpr = ID ("+" ID)*\n' + SCANNER)


def self_test():
    errors = []
    first = corpus_json(*run(PLAIN)[1:3], "x", MAX_TOKENS, MAX_CASES)
    if first != corpus_json(*run(PLAIN)[1:3], "x", MAX_TOKENS, MAX_CASES):
        errors.append("self-test: two corpora of one grammar differ")
    grammar, cases, coverage, failures = run(PLAIN)
    # Only the empty repetition Part* is no text: an indented block is never
    # empty.
    if failures or [c["source"] for c in cases if c["result"] != "valid"] != [None]:
        errors.append("self-test: the plain grammar has inputs that are not valid: "
                      + ", ".join(f"{c['id']} {c['result']} {c['source']!r}" for c in cases if c["result"] != "valid"))
    if coverage["File"]["uncovered"] or coverage["Expr"]["uncovered"]:
        errors.append("self-test: the plain grammar is not covered")
    if not any(c["source"] == "b :\n    p\n" for c in cases):
        errors.append("self-test: an indented block was left empty")
    injected = PLAIN.replace('Word = ID\n', 'Word = ID | Other\nOther = ID\n')
    _, _, _, failures = run(injected)
    ambiguous = [c for c in failures if c["result"] == "ambiguous"]
    if not ambiguous:
        errors.append("self-test: the injected ambiguity was not found")
    elif ambiguous[0]["witness"] != "a x\n" or not any("two parses" in m for m in ambiguous[0]["messages"]):
        errors.append(f"self-test: the ambiguity was not reduced to 'a x': {ambiguous[0]['witness']!r}")
    narrower = Grammar(PLAIN.replace(' | "c" ":" BLOCK', ''))
    blocks = [c for c in cases if c["source"] == "c : |\n    text\n"]
    if not blocks or classify(narrower, blocks[0]["toks"], "File")[0] != "rejected":
        errors.append("self-test: an input that the review rejects is not rejected")
    marker = Grammar(PLAIN.replace('"c" ":" BLOCK', '"c" ":" ">"'))
    if classify(marker, [Tok('"c"'), Tok('":"'), Tok('">"'), Tok("NL"), Tok("EOF")], "File")[0] != "generator":
        errors.append("self-test: text that the scanner reads as other tokens is not generator output")
    _, _, coverage, _ = run(PLAIN, 4, 2)
    if not coverage["File"]["truncated"]["length"] or not coverage["File"]["truncated"]["cases"]:
        errors.append("self-test: the limits did not truncate the coverage")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--corpus", help="write the corpus with the reference results as JSON to this file")
    parser.add_argument("--report", help="write the report as Markdown to this file")
    parser.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    parser.add_argument("--max-cases", type=int, default=MAX_CASES)
    parser.add_argument("--replay", help="review only the input with this id")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        errors = self_test()
        for error in errors:
            print(error)
        print(f"self-test: {len(errors)} errors", file=sys.stderr)
        return 1 if errors else 0
    data = (Path(args.root) / "spec" / "grammar.ebnf").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    text = data.decode("utf-8")
    try:
        grammar, cases, coverage, failures = run(text, args.max_tokens, args.max_cases, args.replay)
    except LookupError as error:
        # A SystemExit would end only the thread of main, without a message.
        print(f"grammar_corpus.py: {error}", file=sys.stderr)
        return 1
    if args.report:
        Path(args.report).write_text(report(grammar, text, cases, coverage, digest, failures,
                                            args.max_tokens, args.max_cases, args.root), encoding="utf-8")
    if args.corpus:
        Path(args.corpus).write_text(corpus_json(cases, coverage, digest, args.max_tokens, args.max_cases),
                                     encoding="utf-8")
    for case, ids in witnesses(failures):
        print(f"{case['id']}: {case['result']}; reduced from {', '.join(ids)}")
        print("  " + (case["witness"] or "").rstrip("\n").replace("\n", "\n  "))
        for message in case["messages"]:
            print(f"  {message}")
        print(f"  replay: {replay_command(case, args.max_tokens, args.max_cases, args.root)}")
    for root, data in coverage.items():
        results = {}
        for case in cases:
            if case["root"] == root:
                results[case["result"]] = results.get(case["result"], 0) + 1
        print(f"{root}: {sum(results.values())} inputs, "
              + ", ".join(f"{k} {v}" for k, v in sorted(results.items()))
              + f"; rules {data['covered']} of {data['rules']}; truncated {data['truncated']['length']} "
              f"too long, {data['truncated']['cases']} over the limit", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.setrecursionlimit(100000)
    threading.stack_size(256 * 1024 * 1024)
    result = []
    worker = threading.Thread(target=lambda: result.append(main()))
    worker.start()
    worker.join()
    sys.exit(result[0] if result else 1)
