#!/usr/bin/env python3
"""Search a finite domain of inputs of the grammar exhaustively for an
input with two readings.

The fast corpus (grammar_corpus.py) derives one input for each rule and
each pair of rules. This search derives every input of a bounded domain
and reviews each one in the same way: it renders the tokens as text, scans
the text again, and parses it with the reference rules of
grammar_review.py. It never runs an input.

The domain:

- The roots are File, with at most 9 tokens, and Expr, with at most 6
  tokens (--file-tokens, --expr-tokens). A token is one token of the
  scanner, NL, IN, OUT and EOF included. An Expr is rendered as the
  insertion of a template file.
- The alphabet has one spelling for every terminal symbol of the lowered
  grammar: a word or a punctuation mark is its text, an identifier class
  and ID are x, a NUM 1, a DUR 1s, a STR "s", a RAW 'r', and a BLOCK the
  marker | with one line of text. The reference parser reads x in every
  class that admits it, so an ambiguity between two classes stays. A word
  stands only where the grammar names it, and the parser reads it in
  every class that admits it too, so an ambiguity between a word and an
  identifier is found where the grammar names the word. The fast corpus
  puts every word that a class admits in one place of that class.
- The inputs are the derivations of the lowered grammar within these
  limits, in a fixed order: by root, by length, and by the order of the
  rules. Recursion needs no other bound: the derivations of a length are
  finite, because no cycle of rules derives no token (ebnf_check.py). Each
  nullable path is a derivation of its own, so two paths with the same
  tokens are two readings, never one.

An unambiguous grammar has one derivation for each input, so the inputs
are distinct. Two derivations with the same tokens are an ambiguity, and
the reference parser confirms it.

The results of an input are those of grammar_corpus.py: valid, generator
output, ambiguous or rejected. Ambiguous and rejected fail. A failure is
reduced while it keeps its result, and shown with both readings, its root,
the SHA-256 of the grammar and a command that replays it.

The inputs are numbered from 0 over the whole domain. The shard K/N
reviews the inputs from floor(K*T/N) to floor((K+1)*T/N), without the
last, of the T inputs. A shard ends complete, at its time limit
(timeout), or at SIGINT or SIGTERM (canceled), and its result records the
status, the range, the index it reached, the counts of each root by
result, the lowered rules that valid inputs used, and the failures.
--merge reads the results of all shards and tells a complete search from
a timeout, a cancellation and a shard without a result.

Usage: grammar_exhaustive.py [--shard K/N] [--result FILE] [--time-limit S]
                             [--file-tokens N] [--expr-tokens N] [root]
       grammar_exhaustive.py --replay INDEX [--file-tokens N] [--expr-tokens N]
       grammar_exhaustive.py --merge FILE... --shards N [--report FILE]
       grammar_exhaustive.py --self-test

The exit status is 0 when the search (or every shard of a merge) is
complete and finds no failure, and 1 otherwise.
"""

import argparse
import hashlib
import json
import signal
import sys
import threading
import time
from pathlib import Path

from grammar_conflicts import Terminals
from grammar_corpus import Generator, Tok, classify, reduce_input
from grammar_corpus import run as fast_corpus
from grammar_review import Grammar

FILE_TOKENS = 9
EXPR_TOKENS = 6
# The most failures that a shard keeps and reduces.
MAX_FAILURES = 200
RESULTS = ("valid", "generator", "ambiguous", "rejected")
STOP = threading.Event()


class Domain:
    """The numbered derivations of the lowered grammar within the limits."""

    def __init__(self, text, limits):
        self.grammar = Grammar(text, roots=tuple(limits))
        self.terminals = Terminals(self.grammar)
        self.limits = limits
        self.length = Generator(self.grammar, self.terminals, next(iter(limits))).length
        rules = self.grammar.rules
        self.rest = {(r, k): sum(self.length[s] if isinstance(s, str) else 1 for s in rhs[k:])
                     for r, (_, rhs) in enumerate(rules) for k in range(len(rhs) + 1)}
        self.counts = {}
        self.rest_counts = {}
        self.spelling = {}
        self.blocks = []
        start = 0
        for root, limit in limits.items():
            for n in range(1, limit + 1):
                total = self.count(root, n)
                if total:
                    self.blocks.append((start, root, n, total))
                    start += total
        self.total = start
        self.reachable = {root: reachable(self.grammar, root) for root in limits}

    def count(self, name, n):
        """The number of derivations of a nonterminal with n tokens."""
        key = (name, n)
        if key not in self.counts:
            self.counts[key] = sum(self.count_rest(r, 0, n) for r in self.grammar.by_lhs[name])
        return self.counts[key]

    def count_rest(self, r, k, n):
        """The number of derivations of the symbols of rule r from k on,
        with n tokens."""
        key = (r, k, n)
        if key in self.rest_counts:
            return self.rest_counts[key]
        rhs = self.grammar.rules[r][1]
        if n < self.rest[r, k]:
            found = 0
        elif k == len(rhs):
            found = 1 if n == 0 else 0
        elif not isinstance(rhs[k], str):
            found = self.count_rest(r, k + 1, n - 1)
        else:
            found = sum(self.count(rhs[k], m) * self.count_rest(r, k + 1, n - m)
                        for m in range(self.length[rhs[k]], n - self.rest[r, k + 1] + 1))
        self.rest_counts[key] = found
        return found

    def terminal(self, symbol):
        if symbol not in self.spelling:
            self.spelling[symbol] = Tok(self.terminals.representative(self.terminals.bits(symbol)))
        return self.spelling[symbol]

    def input(self, index):
        """The root, the tokens and the rules of the input with an index."""
        for start, root, n, total in self.blocks:
            if index < start + total:
                tokens, rules = [], set()
                self.derive(root, n, index - start, tokens, rules)
                return root, tokens, rules
        raise IndexError(index)

    def derive(self, name, n, i, tokens, rules):
        for r in self.grammar.by_lhs[name]:
            ways = self.count_rest(r, 0, n)
            if i < ways:
                rules.add(r)
                self.derive_rest(r, n, i, tokens, rules)
                return
            i -= ways
        raise IndexError(i)

    def derive_rest(self, r, n, i, tokens, rules):
        rhs = self.grammar.rules[r][1]
        for k, symbol in enumerate(rhs):
            if not isinstance(symbol, str):
                tokens.append(self.terminal(symbol))
                n -= 1
                continue
            for m in range(self.length[symbol], n - self.rest[r, k + 1] + 1):
                after = self.count_rest(r, k + 1, n - m)
                ways = self.count(symbol, m) * after
                if i < ways:
                    self.derive(symbol, m, i // after, tokens, rules)
                    i %= after
                    n -= m
                    break
                i -= ways

    def describe(self):
        """The domain as data: the limits, the inputs of each length and the
        alphabet."""
        symbols = {s for _, rhs in self.grammar.rules for s in rhs if not isinstance(s, str)}
        return {"roots": {root: {"maxTokens": limit,
                                 "inputs": {str(n): total for _, r, n, total in self.blocks if r == root}}
                          for root, limit in self.limits.items()},
                "total": self.total,
                "alphabet": dict(sorted({self.terminal(s).name: self.terminal(s).text for s in symbols}.items()))}


def reachable(grammar, root):
    """The rules that a root reaches."""
    seen = {root}
    stack = [root]
    while stack:
        for r in grammar.by_lhs[stack.pop()]:
            for symbol in grammar.rules[r][1]:
                if isinstance(symbol, str) and symbol not in seen:
                    seen.add(symbol)
                    stack.append(symbol)
    return {r for r, (lhs, _) in enumerate(grammar.rules) if lhs in seen}


def shard_range(total, shard, shards):
    return total * shard // shards, total * (shard + 1) // shards


def search(domain, shard=0, shards=1, time_limit=None):
    """Review the inputs of a shard and return its result."""
    start, end = shard_range(domain.total, shard, shards)
    counts = {root: dict.fromkeys(RESULTS, 0) for root in domain.limits}
    covered = {root: set() for root in domain.limits}
    failures = []
    status = "complete"
    began = time.monotonic()
    index = start
    while index < end:
        if STOP.is_set():
            status = "canceled"
            break
        if time_limit is not None and time.monotonic() - began >= time_limit:
            status = "timeout"
            break
        root, tokens, rules = domain.input(index)
        result, source, messages = classify(domain.grammar, tokens, root)
        counts[root][result] += 1
        if result == "valid":
            covered[root] |= rules
        elif result in ("ambiguous", "rejected") and len(failures) < MAX_FAILURES:
            reduced = reduce_input(domain.grammar, tokens, root, result)
            _, witness, messages = classify(domain.grammar, reduced, root)
            failures.append({"index": index, "root": root, "result": result, "source": source,
                             "witness": witness, "messages": messages})
        index += 1
    return {"shard": {"index": shard, "count": shards, "start": start, "end": end},
            "status": status, "reached": index, "results": counts,
            "coverage": {root: {"rules": len(domain.reachable[root]), "covered": sorted(covered[root])}
                         for root in domain.limits},
            "failures": failures}


def replay_command(index, limits):
    options = ""
    if limits.get("File", FILE_TOKENS) != FILE_TOKENS:
        options += f" --file-tokens {limits['File']}"
    if limits.get("Expr", EXPR_TOKENS) != EXPR_TOKENS:
        options += f" --expr-tokens {limits['Expr']}"
    return f"python3 tools/grammar_exhaustive.py --replay {index}{options}"


def merge(results, shards):
    """The status of a search from the results of its shards: complete,
    failed or incomplete, with the lines of its report."""
    by_shard = {}
    lines = []
    for result in results:
        by_shard.setdefault(result["shard"]["index"], result)
    if len(by_shard) != len(results):
        return "incomplete", ["Two results are of the same shard."]
    first = results[0] if results else None
    if any(r["grammar"] != first["grammar"] or r["domain"] != first["domain"]
           or r["shard"]["count"] != shards for r in results):
        return "incomplete", ["The results are of different grammars, domains or numbers of shards."]
    states = []
    for shard in range(shards):
        result = by_shard.get(shard)
        if result is None:
            states.append((shard, "no result: the shard was skipped or canceled, or failed before it wrote one"))
        elif result["status"] != "complete":
            states.append((shard, f"{result['status']} at input {result['reached']} of "
                                  f"{result['shard']['start']} to {result['shard']['end']}"))
    failures = [f for r in results for f in r["failures"]]
    totals = {}
    covered = {}
    for result in results:
        for root, counts in result["results"].items():
            for name, value in counts.items():
                totals.setdefault(root, dict.fromkeys(RESULTS, 0))[name] += value
            covered.setdefault(root, set()).update(result["coverage"][root]["covered"])
    if first:
        domain = first["domain"]
        lines += [f"Grammar: `{first['grammar']['path']}`, SHA-256 `{first['grammar']['sha256']}`.", "",
                  f"Domain: {domain['total']} inputs, "
                  + ", ".join(f"{root} with at most {d['maxTokens']} tokens" for root, d in domain["roots"].items())
                  + f", in {shards} shards. Alphabet: "
                  + ", ".join(name if name.startswith('"') or not text else f"{name} `{text}`"
                              for name, text in domain["alphabet"].items()) + ".", "",
                  "| Root | Valid | Generator output | Ambiguous | Rejected | Rules used by a valid input |",
                  "|---|---|---|---|---|---|"]
        for root, counts in totals.items():
            lines.append(f"| {root} | {counts['valid']} | {counts['generator']} | {counts['ambiguous']} "
                         f"| {counts['rejected']} | {len(covered[root])} of {first['coverage'][root]['rules']} |")
        lines.append("")
    if states:
        lines += ["The search is incomplete:", ""] + [f"- shard {shard}: {text}" for shard, text in states] + [""]
    if failures:
        lines += ["## Failures", ""]
        seen = set()
        for failure in failures:
            key = (failure["root"], failure["result"], failure["witness"])
            if key in seen:
                continue
            seen.add(key)
            lines += [f"### Input {failure['index']}: {failure['result']}, root {failure['root']}", "",
                      "```rcl", (failure["witness"] or "").rstrip("\n"), "```", ""]
            lines += [f"    {m}" for m in failure["messages"]]
            limits = {root: d["maxTokens"] for root, d in first["domain"]["roots"].items()}
            lines += ["", f"Replay: `{replay_command(failure['index'], limits)}`", ""]
    status = "incomplete" if states else "failed" if failures else "complete"
    return status, [f"# Exhaustive search of the grammar: {status}", ""] + lines


def result_file(text, path, domain, outcome):
    """The result of a shard as data."""
    return dict(outcome, version=1, grammar={"path": path, "sha256": hashlib.sha256(text.encode()).hexdigest()},
                domain=domain.describe())


# ---------------------------------------------------------------------------
# Self-test

SCANNER = '(* scanner: EOF NL IN OUT *)\n'
# File has 1, 2 and 4 inputs of 1, 3 and 5 tokens; Expr 1 of 1, 3 and 5.
COUNTED = 'File = Item* EOF\nItem = "a" NL | "b" NL\nExpr = ID ("+" ID)*\n' + SCANNER
# "a b c" needs two rules that are not the shortest side by side, which the
# fast corpus never derives.
SIDE_BY_SIDE = ('File = Item* EOF\nItem = Left Right NL\nLeft = "q" | "a" | "a" "b"\nRight = "q" | "c" | "b" "c"\n'
                'Expr = ID\n' + SCANNER)
# Two nullable paths give "a c".
NULLABLE = 'File = Item* EOF\nItem = "a"? "a"? "c" NL\nExpr = ID\n' + SCANNER


def self_test():
    errors = []
    limits = {"File": 5, "Expr": 5}
    domain = Domain(COUNTED, limits)
    outcome = search(domain)
    sources = {domain.input(i)[0] + ":" + classify(domain.grammar, domain.input(i)[1], domain.input(i)[0])[1]
               for i in range(domain.total)}
    if (domain.describe()["roots"]["File"]["inputs"] != {"1": 1, "3": 2, "5": 4}
            or domain.describe()["roots"]["Expr"]["inputs"] != {"1": 1, "3": 1, "5": 1}
            or len(sources) != 10 or outcome["status"] != "complete"
            or outcome["results"]["File"]["valid"] != 7 or outcome["results"]["Expr"]["valid"] != 3):
        errors.append(f"self-test: the counted grammar has other inputs: {domain.describe()} {outcome['results']}")
    parts = [search(domain, shard, 3) for shard in range(3)]
    if ([(p["shard"]["start"], p["shard"]["end"]) for p in parts] != [(0, 3), (3, 6), (6, 10)]
            or sum(p["results"]["File"]["valid"] + p["results"]["Expr"]["valid"] for p in parts) != 10):
        errors.append("self-test: three shards do not cover the domain once")
    if fast_corpus(SIDE_BY_SIDE)[3]:
        errors.append("self-test: the fast corpus finds the ambiguity of two rules side by side")
    domain = Domain(SIDE_BY_SIDE, limits)
    outcome = search(domain)
    witnesses = {f["witness"] for f in outcome["failures"] if f["result"] == "ambiguous"}
    if witnesses != {"a b c\n"} or outcome["results"]["File"]["ambiguous"] != 2:
        errors.append(f"self-test: the ambiguity of two rules side by side is not found: {witnesses}")
    elif not any("two parses" in m for m in outcome["failures"][0]["messages"]):
        errors.append("self-test: the readings of an ambiguity are not shown")
    outcome = search(Domain(NULLABLE, limits))
    if {f["witness"] for f in outcome["failures"]} != {"a c\n"}:
        errors.append("self-test: the ambiguity of two nullable paths is not found")
    domain = Domain(COUNTED, limits)
    stopped = search(domain, time_limit=0)
    if stopped["status"] != "timeout" or stopped["reached"] != 0:
        errors.append("self-test: a shard at its time limit is not a timeout")
    STOP.set()
    canceled = search(domain)
    STOP.clear()
    if canceled["status"] != "canceled":
        errors.append("self-test: a stopped shard is not canceled")
    whole = [result_file(COUNTED, "g", domain, search(domain, shard, 2)) for shard in range(2)]
    if merge(whole, 2)[0] != "complete" or merge(whole[:1], 2)[0] != "incomplete":
        errors.append("self-test: a merge does not tell a complete search from a missing shard")
    if merge([result_file(COUNTED, "g", domain, stopped)], 1)[0] != "incomplete":
        errors.append("self-test: a merge counts a timeout as complete")
    if merge([whole[0], whole[0], whole[1]], 2)[0] != "incomplete":
        errors.append("self-test: a merge counts two results of one shard")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", default=".")
    parser.add_argument("--shard", default="0/1", help="the shard K/N to review")
    parser.add_argument("--result", help="write the result of the shard as JSON to this file")
    parser.add_argument("--time-limit", type=float, help="stop the shard after this many seconds")
    parser.add_argument("--file-tokens", type=int, default=FILE_TOKENS)
    parser.add_argument("--expr-tokens", type=int, default=EXPR_TOKENS)
    parser.add_argument("--replay", type=int, help="review the input with this index")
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
    path = Path(args.root) / "spec" / "grammar.ebnf"
    text = path.read_text(encoding="utf-8")
    limits = {"File": args.file_tokens, "Expr": args.expr_tokens}
    domain = Domain(text, limits)
    if args.replay is not None:
        root, tokens, _ = domain.input(args.replay)
        result, source, messages = classify(domain.grammar, tokens, root)
        print(f"input {args.replay}, root {root}: {result}")
        print("  " + (source or "(no text)").rstrip("\n").replace("\n", "\n  "))
        if result in ("ambiguous", "rejected"):
            _, witness, messages = classify(domain.grammar, reduce_input(domain.grammar, tokens, root, result), root)
            print("reduced:\n  " + (witness or "").rstrip("\n").replace("\n", "\n  "))
        for message in messages:
            print(f"  {message}")
        return 1 if result in ("ambiguous", "rejected") else 0
    shard, shards = (int(part) for part in args.shard.split("/"))
    outcome = search(domain, shard, shards, args.time_limit)
    result = result_file(text, "spec/grammar.ebnf", domain, outcome)
    if args.result:
        Path(args.result).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    for failure in outcome["failures"]:
        print(f"input {failure['index']}, root {failure['root']}: {failure['result']}")
        print("  " + (failure["witness"] or "").rstrip("\n").replace("\n", "\n  "))
        for message in failure["messages"]:
            print(f"  {message}")
        print(f"  replay: {replay_command(failure['index'], limits)}")
    counts = "; ".join(f"{root}: " + ", ".join(f"{k} {v}" for k, v in c.items())
                       for root, c in outcome["results"].items())
    start, end = outcome["shard"]["start"], outcome["shard"]["end"]
    print(f"shard {shard}/{shards}: {outcome['status']}, {outcome['reached'] - start} of the {end - start} inputs "
          f"from {start} of {domain.total}; {counts}", file=sys.stderr)
    return 0 if outcome["status"] == "complete" and not outcome["failures"] else 1


if __name__ == "__main__":
    sys.setrecursionlimit(100000)
    threading.stack_size(256 * 1024 * 1024)
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda *_: STOP.set())
    result = []
    worker = threading.Thread(target=lambda: result.append(main()))
    worker.start()
    while worker.is_alive():
        worker.join(0.5)
    sys.exit(result[0] if result else 1)
