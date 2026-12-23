#!/usr/bin/env python3
"""Reproduce the experiments of a grammar study.

A study measures changes of the grammar before the language takes one.
design/grammar-study.md asks which parts of the grammar can become simpler
without weakening the language or blocking later syntax,
design/new-construction.md measures the typed construction with "new",
and design/typed-records.md the typed records without a word.
The data of a study is the file study.yaml of its directory, which is
design/grammar-study unless --study names another one:

- facts: sources with the number of readings that the grammar of this
  revision gives them: 0, 1 or 2. They are the regression fixtures of the
  study. A fact that changes means that a conclusion of the study has to
  be read again. A study that comes with its change of the grammar gives
  a fact the key "before" too: its readings by the pinned grammar, which
  the script checks there;
- candidates: changes of spec/grammar.ebnf, each a list of replacements,
  with witnesses: sources with their number of readings before and after
  the change;
- probes: later constructs, added to the grammar in the same way, alone
  and together with each candidate that names them.

A change is made in memory. This script never writes spec/grammar.ebnf,
and it never runs a source.

A baseline is pinned by the SHA-256 of its grammar: "master", the grammar
of the revision that the study measured, and, if the study has one,
"before", an older grammar that is kept as grammar-before.ebnf in the
directory of the study. When spec/grammar.ebnf is no longer the pinned
grammar, the experiments are skipped with a note, and only the facts are
checked: check out the pinned revision to repeat the experiments.

The reading of a fact and of a witness is that of grammar_review.py: its
scanner, its chart parser, which keeps every reading, and its
source-space rules. Two readings are two complete derivations. The
comparison of the sources under --measure is narrower on purpose: it
reads the tokens of each file with the grammar alone, to compare the
trees of two grammars. It applies no rule after the grammar, so a case
that only a source-space rule rejects counts as read, and it does not
read the expressions that the strings of a source insert. The corpus
and the searches cover expressions. A conflict of
grammar_conflicts.py is a choice that one token of lookahead cannot make,
and it is no ambiguity. A bounded search that finds nothing shows nothing
beyond its bounds.

Usage: grammar_study.py [--study DIR] [root]
       grammar_study.py [--study DIR] --measure [--write] [--only TEXT]
                        [--exhaustive] [--words] [--compiler PATH] [root]
       grammar_study.py [--study DIR] --report [root]
       grammar_study.py --self-test

--study DIR names the directory of the study, relative to the root.

Without an option, the script checks the facts and, at the pinned
grammar, that every change applies, keeps the structure rules of
ebnf_check.py, and gives every witness its stated number of readings,
and that report.md is what the script writes from results.json.

--measure repeats the measurements of results.json and compares them: for each change the conflicts of grammar_conflicts.py,
the corpus of grammar_corpus.py of the unchanged and of the changed
grammar, and the sources of the cases and documents, read with both
grammars and compared tree by tree. --write stores the results and the
report report.md; --report writes the report again
from the stored results. --only TEXT measures only the changes whose
name contains the text, such as "candidate named-comma" or "before the
revision", and keeps the other stored results. These parts are slow and
are stored only when their option is given:

- --exhaustive: the search of grammar_exhaustive.py with the bounds of
  the study file, for the candidates that name a search;
- --words: the mutants of grammar_mutation.py that drop one word from a
  contextual class, for the unchanged grammar;
- --compiler PATH: each fact with the root File through "PATH fmt -",
  twice, to compare the reference with a compiler.

The exit status is 0 when every check holds, and 1 otherwise.
"""

import argparse
import difflib
import hashlib
import json
import subprocess
import sys
import threading
from pathlib import Path

import ebnf_check
from check_yaml import load
from grammar_review import (Chart, Grammar, ScanError, case_sources, fenced_sources,
                            negative_cases, review, scan, tree_nodes)

STUDY = Path("design") / "grammar-study"
ADVICE = ("adopt", "defer", "reject")


class StudyError(Exception):
    """The study file or a change of the grammar is not usable."""


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def apply(text, edits, where):
    """The grammar text after the replacements. Each old text stands once."""
    for number, edit in enumerate(edits, 1):
        found = text.count(edit["old"])
        if found != 1:
            raise StudyError(f"{where}: the old text of edit {number} stands {found} times, not once")
        text = text.replace(edit["old"], edit["new"])
    return text


def lower(text, where):
    """The lowered grammar of a text that keeps the structure rules."""
    errors = ebnf_check.check(text)
    if errors:
        raise StudyError(f"{where}: {errors[0]}")
    return Grammar(text)


def readings(grammar, source, root="File"):
    """The number of readings of a source, up to two; 0 if it is rejected."""
    if root == "Expr":
        return review(grammar, f"$({source.strip()})", "template")[0]
    return review(grammar, source, "file")[0]


def shape(grammar, tokens, names):
    """(readings, nodes) of the tokens of a file: the named nodes of the
    reading when there is exactly one."""
    chart = Chart(grammar, tokens, "File")
    if not chart.accepted:
        return 0, None
    if chart.count("File", 0, len(tokens)) != 1:
        return 2, None
    return 1, tree_nodes(chart, names)


# ---------------------------------------------------------------------------
# The quick check

def check_facts(grammar, facts, pinned=False):
    """The errors of the facts. At the pinned grammar a fact has the
    readings of its key "before", if it has one."""
    errors = []
    for fact in facts:
        stated = fact.get("before", fact["readings"]) if pinned else fact["readings"]
        found = readings(grammar, fact["source"], fact.get("root", "File"))
        if found != stated:
            errors.append(f"fact {fact['id']}: {found} readings, not {stated}")
    return errors


def check_witnesses(variant, base, changed):
    errors = []
    for number, witness in enumerate(variant["witnesses"], 1):
        root = witness.get("root", "File")
        for name, grammar in (("before", base), ("after", changed)):
            if name not in witness or name not in variant["check"]:
                continue
            found = readings(grammar, witness["source"], root)
            if found != witness[name]:
                errors.append(f"{variant['where']}, witness {number} ({name}): "
                              f"{found} readings, not {witness[name]}")
    return errors


def variants(study, master, before):
    """Yield every change of the study as a dict: a candidate, a probe on
    each baseline, and a probe together with a candidate. "base" names the
    grammar before the change, and "check" the readings of a witness that
    the variant checks."""
    candidates = {c["id"]: c for c in study["candidates"]}

    def variant(kind, item, where, base, old, edits, witnesses, check):
        return {"kind": kind, "item": item, "where": where, "base": base, "old": old,
                "new": apply(old, edits, where), "witnesses": witnesses, "check": check}

    for candidate in study["candidates"]:
        yield variant("candidate", candidate, f"candidate {candidate['id']}", "master", master,
                      candidate["edits"], candidate.get("witnesses", []), ("before", "after"))
    for probe in study["probes"]:
        witnesses = probe.get("witnesses", [])
        yield variant("probe", probe, f"probe {probe['id']}", "master", master, probe["edits"],
                      witnesses, ("before", "after"))
        if "before_edits" in probe:
            if before is None:
                raise StudyError(f"probe {probe['id']}: before_edits without the baseline 'before'")
            edits = probe["edits"] if probe["before_edits"] == "same" else probe["before_edits"]
            yield variant("probe", probe, f"probe {probe['id']} before the revision", "before", before,
                          edits, probe.get("before_witnesses", witnesses), ("before", "after"))
        for entry in probe.get("with", []):
            if isinstance(entry, str):
                entry = {"candidate": entry}
            name = entry["candidate"]
            where = f"probe {probe['id']} with {name}"
            old = apply(master, candidates[name]["edits"], where)
            yield variant("probe", probe, where, name, old, entry.get("edits", probe["edits"]),
                          entry.get("witnesses", witnesses), ("after",))


def check_witness(witness, sides, where):
    """The errors of the keys of a witness: an unknown key, such as a
    misspelled one or the rest of a note that a comma cut, and a reading
    count that a checked side lacks."""
    errors = [f"{where}: the key {key!r} of a witness is unknown"
              for key in witness if key not in ("root", "source", "before", "after", "note")]
    errors += [f"{where}: a witness has no reading count for {side!r}"
               for side in sides if not isinstance(witness.get(side), int)]
    return errors


def check_study(study):
    errors = []
    ids = set()
    for kind in ("facts", "candidates", "probes"):
        for item in study[kind]:
            if item["id"] in ids:
                errors.append(f"{item['id']} stands twice")
            ids.add(item["id"])
    for candidate in study["candidates"]:
        if candidate["advice"] not in ADVICE:
            errors.append(f"candidate {candidate['id']}: the advice is none of {', '.join(ADVICE)}")
        if candidate["advice"] == "reject" and not candidate.get("witnesses"):
            errors.append(f"candidate {candidate['id']}: a rejected candidate needs a witness")
    both = ("before", "after")
    for kind in ("candidates", "probes"):
        for item in study[kind]:
            where = f"{kind[:-1]} {item['id']}"
            lists = [(item.get(key, []), both) for key in ("witnesses", "before_witnesses")]
            lists += [(entry.get("witnesses", []), ("after",)) for entry in item.get("with", [])
                      if isinstance(entry, dict)]
            for witnesses, sides in lists:
                for witness in witnesses:
                    errors += check_witness(witness, sides, where)
    return errors


def quick(study, master, before):
    """The errors of every change: its application, its structure and its
    witnesses."""
    errors = []
    lowered = {}

    def grammar(text, where):
        if text not in lowered:
            lowered[text] = lower(text, where)
        return lowered[text]

    try:
        for variant in variants(study, master, before):
            where = variant["where"]
            errors += check_witnesses(variant, grammar(variant["old"], where), grammar(variant["new"], where))
    except StudyError as error:
        errors.append(str(error))
    return errors


# ---------------------------------------------------------------------------
# The measurements

class Sources:
    """The sources of the cases and of the documents, scanned once."""

    def __init__(self, root):
        self.items = []
        seen = set()
        listed = [(label, text) for label, kind, text, _ in [*case_sources(root), *fenced_sources(root)]
                  if kind == "file"]
        listed += [(f"conformance/syntax/{label} (rejected)", case["source"])
                   for label, case in sorted(negative_cases(root).items())]
        for label, text in listed:
            if text in seen:
                continue
            seen.add(text)
            try:
                tokens, _ = scan(text)
            except ScanError:
                continue
            self.items.append((label, tokens))
        self.shapes = {}

    def shapes_of(self, text, grammar, names):
        key = (text, names)
        if key not in self.shapes:
            self.shapes[key] = [shape(grammar, tokens, names) for _, tokens in self.items]
        return self.shapes[key]

    def compare(self, base_text, base, text, changed):
        """Counts of the sources by what the change does to them, and the
        first sources of each kind of difference."""
        names = frozenset(base.definitions.keys() & changed.definitions.keys())
        counts = dict.fromkeys(("same", "other tree", "rejected", "ambiguous", "accepted",
                                "still rejected", "was ambiguous"), 0)
        first = {}
        pairs = zip(self.items, self.shapes_of(base_text, base, names),
                    self.shapes_of(text, changed, names))
        for (label, _), (before, old), (after, new) in pairs:
            if before == 2:
                result = "was ambiguous"
            elif before == 0:
                result = "accepted" if after else "still rejected"
            elif after == 0:
                result = "rejected"
            elif after == 2:
                result = "ambiguous"
            else:
                result = "same" if old == new else "other tree"
            counts[result] += 1
            if result not in ("same", "still rejected"):
                first.setdefault(result, []).append(label)
        return counts, {result: labels[:3] for result, labels in first.items()}


def conflicts(text):
    from grammar_conflicts import analyze
    report = analyze(text)
    return {"productions": report["productions"], "rules": report["rules"],
            "predictive": len(report["predictive"]), "lr groups": len(report["lr"]),
            "lr pairs": sum(entry["pairs"] for entry in report["lr"]),
            "confirmed": sum(1 for entry in report["lr"] if entry["ambiguous"])}


def corpus_counts(cases, grammar):
    from grammar_corpus import classify
    counts = {}
    first = {}
    for case in cases:
        result, source, _ = classify(grammar, case["toks"], case["root"])
        counts[result] = counts.get(result, 0) + 1
        if result in ("ambiguous", "rejected"):
            first.setdefault(result, []).append(source)
    return counts, {result: sources[:3] for result, sources in first.items()}


def own_corpus(text):
    from grammar_corpus import run
    _, cases, _, failures = run(text)
    counts = {}
    for case in cases:
        counts[case["result"]] = counts.get(case["result"], 0) + 1
    return counts, sorted({case["witness"] for case in failures if case["witness"]})[:5]


def measure(study, master, before, root, only=None):
    from grammar_corpus import generate
    sources = Sources(root)
    made = {}

    def base_of(text, where):
        if text not in made:
            grammar = lower(text, where)
            _, cases, _ = generate(text)
            valid = [case for case in cases
                     if corpus_counts([case], grammar)[0].get("valid")]
            made[text] = (grammar, valid, conflicts(text))
        return made[text]

    results = {}
    for variant in variants(study, master, before):
        where, base_text, text = variant["where"], variant["old"], variant["new"]
        if only and only not in where:
            continue
        base, valid, base_conflicts = base_of(base_text, where)
        changed = lower(text, where)
        entry = {"conflicts": conflicts(text) if text != base_text else base_conflicts,
                 "base conflicts": base_conflicts}
        entry["base corpus"], entry["base corpus witnesses"] = corpus_counts(valid, changed)
        entry["own corpus"], entry["own corpus witnesses"] = own_corpus(text)
        entry["sources"], entry["source examples"] = sources.compare(base_text, base, text, changed)
        results[where] = entry
        print(f"measured {where}", file=sys.stderr)
    return results


def searched(text, spec):
    """Review every derivation of the roots of a search within its limits.
    A root other than File and Expr is read in a context: as an Expr, or
    as a File with the tokens of "before" in front of it and the tokens
    of "after" behind it. A search with "of: candidate" is made only with
    the changed grammar, for a root that the grammar before the change
    does not have."""
    from grammar_corpus import Tok, classify
    from grammar_exhaustive import Domain
    domain = Domain(text, dict(spec["roots"]))
    full = Grammar(text)
    before = [Tok(name) for name in spec.get("before", [])]
    after = [Tok(name) for name in spec.get("after", [])]
    counts = {}
    valid = set()
    failures = set()
    for index in range(domain.total):
        root, tokens, _ = domain.input(index)
        result, source, _ = classify(full, before + tokens + after, spec.get("as", root))
        counts[result] = counts.get(result, 0) + 1
        if result == "valid":
            valid.add(source)
        elif result in ("ambiguous", "rejected"):
            failures.add(source)
    return {"inputs": domain.total, "results": dict(sorted(counts.items())),
            "valid": digest("".join(sorted(valid))),
            "witnesses": sorted(failures, key=lambda source: (len(source), source))[:5]}


def exhaustive(study, master, only=None):
    results = {}
    of_master = {}
    for candidate in study["candidates"]:
        if only and only not in f"candidate {candidate['id']}":
            continue
        entries = []
        for spec in candidate.get("search", []):
            key = json.dumps(spec, sort_keys=True)
            entry = {"search": spec}
            if spec.get("of") != "candidate":
                if key not in of_master:
                    of_master[key] = searched(master, spec)
                entry["master"] = of_master[key]
            entry["candidate"] = searched(apply(master, candidate["edits"], candidate["id"]), spec)
            if "master" in entry:
                entry["same valid inputs"] = entry["master"]["valid"] == entry["candidate"]["valid"]
            entries.append(entry)
            print(f"searched {candidate['id']}: {key}", file=sys.stderr)
        if entries:
            results[candidate["id"]] = entries
    return results


def words(master, root):
    from grammar_mutation import Checks, mutants
    checks = Checks(master, root)
    results = {}
    for mutant in mutants(master):
        if not mutant["id"].endswith(":drop-word"):
            continue
        outcome, check, details = checks.run(mutant["text"])
        results[mutant["id"]] = {"outcome": outcome, "check": check,
                                 "detail": details[0] if details else None}
        print(f"{mutant['id']}: {outcome}", file=sys.stderr)
    return results


def compiler(study, path):
    """Each fact with the root File through the formatter of a compiler,
    twice. The compiler reads a whole file, so a fact that is rejected
    after the grammar is listed as it is."""
    results = {}
    for fact in study["facts"]:
        if fact.get("root", "File") != "File":
            continue
        first = subprocess.run([path, "fmt", "-"], input=fact["source"], capture_output=True, text=True)
        entry = {"reference": fact["readings"], "accepted": first.returncode == 0}
        if first.returncode == 0:
            second = subprocess.run([path, "fmt", "-"], input=first.stdout, capture_output=True, text=True)
            entry["stable"] = second.returncode == 0 and second.stdout == first.stdout
        else:
            entry["diagnostic"] = (first.stderr.strip().splitlines() or [""])[0]
        results[fact["id"]] = entry
    version = subprocess.run([path, "version"], capture_output=True, text=True).stdout.split()
    return {"version": " ".join(version), "facts": results}


# ---------------------------------------------------------------------------
# The report

def diff(old, new):
    lines = difflib.unified_diff(old.splitlines(), new.splitlines(), "before", "after", lineterm="", n=1)
    return "\n".join(lines)


def changed_lines(old, new):
    """The lines that a difference removes and adds, without their place."""
    return [line for line in diff(old, new).splitlines()[2:]
            if line.startswith(("+", "-"))]


def counts_text(counts):
    return ", ".join(f"{name} {count}" for name, count in counts.items() if count) or "none"


def measured(entry):
    lines = []
    old, new = entry["base conflicts"], entry["conflicts"]
    lines.append("| | Productions | Lowered rules | Predictive conflicts | LR(1) groups | LR(1) pairs | "
                 "Confirmed ambiguities |")
    lines.append("|---|---|---|---|---|---|---|")
    for name, row in (("Before", old), ("After", new)):
        lines.append(f"| {name} | {row['productions']} | {row['rules']} | {row['predictive']} | "
                     f"{row['lr groups']} | {row['lr pairs']} | {row['confirmed']} |")
    lines.append("")
    lines.append(f"- Valid inputs of the corpus of the grammar before, read with the grammar after: "
                 f"{counts_text(entry['base corpus'])}.")
    for result, sources in entry["base corpus witnesses"].items():
        lines += [f"  - {result}: `{source!r}`" for source in sources]
    lines.append(f"- Corpus of the grammar after: {counts_text(entry['own corpus'])}.")
    lines += [f"  - fails: `{source!r}`" for source in entry["own corpus witnesses"]]
    if "sources" in entry:
        lines.append(f"- Sources of the cases and documents, read with both grammars: "
                     f"{counts_text(entry['sources'])}.")
        for result, labels in entry["source examples"].items():
            lines.append(f"  - {result}: {'; '.join(labels)}")
    return lines


def witness_rows(witnesses, check=("before", "after")):
    lines = ["| Source | Root | Readings before | Readings after | Note |", "|---|---|---|---|---|"]
    for witness in witnesses:
        source = witness["source"].rstrip("\n").replace("\n", "⏎").replace("|", "\\|")
        counts = [witness.get(name, "") if name in check else "" for name in ("before", "after")]
        lines.append(f"| `{source}` | {witness.get('root', 'File')} | {counts[0]} | {counts[1]} | "
                     f"{witness.get('note', '')} |")
    return lines


def outcome(entry, variant):
    """What a probe does to the grammar that it is added to, in words."""
    if variant["old"] == variant["new"]:
        return "no change of the grammar"
    sources = entry.get("sources", {})
    found = []
    if (any(witness.get("after") == 2 for witness in variant["witnesses"])
            or entry["own corpus"].get("ambiguous") or entry["base corpus"].get("ambiguous")
            or sources.get("ambiguous")):
        found.append("two readings")
    for key, text in (("other tree", "sources read in another way"), ("rejected", "sources rejected"),
                      ("accepted", "rejected sources accepted")):
        if sources.get(key):
            found.append(f"{sources[key]} {text}")
    if entry["base corpus"].get("rejected"):
        found.append("inputs of the corpus rejected")
    return "; ".join(found) or "local"


def extension_table(study, master, before, measurements):
    named = {entry if isinstance(entry, str) else entry["candidate"]
             for probe in study["probes"] for entry in probe.get("with", [])}
    columns = ["master"] + ["before"] * (before is not None)
    columns += [c["id"] for c in study["candidates"] if c["id"] in named]
    lines = ["| Probe | " + " | ".join(columns) + " |", "|---|" + "---|" * len(columns)]
    cells = {}
    for variant in variants(study, master, before):
        if variant["kind"] == "probe":
            cells[(variant["item"]["id"], variant["base"])] = outcome(measurements[variant["where"]], variant)
    for probe in study["probes"]:
        row = [cells.get((probe["id"], column), "not applicable") for column in columns]
        lines.append(f"| {probe['id']} | " + " | ".join(row) + " |")
    return lines


def report(study, master, before, results, directory=str(STUDY)):
    quick_results = results["measurements"]
    option = "" if Path(directory) == STUDY else f" --study {Path(directory).as_posix()}"
    out = [f"# {study.get('title', 'Grammar study')}: measurements", "",
           f"`tools/grammar_study.py{option} --measure --write` writes this file from "
           "[study.yaml](study.yaml) and [results.json](results.json). "
           f"[The study]({study.get('document', '../grammar-study.md')}) explains it. "
           "`⏎` stands for a line break in a source.", ""]
    out += ["## Candidates", ""]
    for candidate in study["candidates"]:
        where = f"candidate {candidate['id']}"
        out += [f"### {candidate['id']}", "",
                candidate["title"] + (f" Question {candidate['question']}." if "question" in candidate else "")
                + f" Advice: {candidate['advice']}.", "",
                "```diff", diff(master, apply(master, candidate["edits"], where)), "```", ""]
        out += measured(quick_results[where]) + [""]
        if candidate.get("witnesses"):
            out += witness_rows(candidate["witnesses"]) + [""]
        for found in results.get("exhaustive", {}).get(candidate["id"], []):
            spec = found["search"]
            limits = ", ".join(f"`{root}` with at most {limit} tokens" for root, limit in spec["roots"].items())
            context = ""
            if "as" in spec:
                context = f", read as `{spec['as']}`"
                for side in ("before", "after"):
                    if spec.get(side):
                        context += (" and" if side == "after" and spec.get("before") else " with") + " the tokens "
                        context += " ".join(f"`{name}`" for name in spec[side]) + f" {side} it"
            out += [f"Bounded search of every derivation of {limits}{context}:", ""]
            for name in ("master", "candidate"):
                if name not in found:
                    continue
                row = found[name]
                out.append(f"- {name}: {row['inputs']} inputs; {counts_text(row['results'])}.")
                out += [f"  - fails: `{source!r}`" for source in row["witnesses"]]
            if "master" in found:
                same = "the same" if found["same valid inputs"] else "not the same"
                out += [f"- The valid inputs of the two grammars are {same}.", ""]
            else:
                out += ["- Master has no production with this name, so it has no search to compare.", ""]
    out += ["## Candidates by extension", "",
            "Each cell says what a probe does to the grammar of its column: the grammar of master, "
            + "the grammar before the revision, " * (before is not None)
            + "or master with one candidate. `local` means that no source and "
            "no input of the corpus changes its reading and that no input has two readings."
            + (" `not applicable` means that the grammar before the revision does not have the "
               "construct." if before is not None else
               " `not applicable` means that the probe was not measured with that candidate."), ""]
    out += extension_table(study, master, before, quick_results) + [""]
    out += ["## Probes", ""]
    for probe in study["probes"]:
        out += [f"### {probe['id']}", "", probe["title"], ""]
        for variant in variants(study, master, before):
            if variant["item"] is not probe:
                continue
            base = {"master": "master", "before": "the grammar before the revision"}.get(
                variant["base"], f"master with {variant['base']}")
            entry = quick_results[variant["where"]]
            if variant["base"] not in ("master", "before") and variant["new"] != variant["old"]:
                # A probe on a candidate: the outcome, and the difference
                # only where it is not that of the probe on master.
                own = apply(master, probe["edits"], probe["id"])
                same = changed_lines(master, own) == changed_lines(variant["old"], variant["new"])
                out += [f"#### On {base}", "", f"{outcome(entry, variant).capitalize()}. "
                        + ("The difference is that of the probe on master." if same else "The difference:"), ""]
                if not same:
                    out += ["```diff", diff(variant["old"], variant["new"]), "```", ""]
                if any("after" in witness and witness.get("before") is None for witness in variant["witnesses"]):
                    out += witness_rows(variant["witnesses"], variant["check"]) + [""]
                continue
            out += [f"#### On {base}", "", "```diff", diff(variant["old"], variant["new"]), "```", ""]
            out += measured(entry) + [""]
            if variant["witnesses"]:
                out += witness_rows(variant["witnesses"], variant["check"]) + [""]
    if "words" in results:
        out += ["## Words of the contextual classes", "",
                "Each row drops one word from a class, as `grammar_mutation.py` does, and runs its checks.", "",
                "| Mutant | Outcome | First finding |", "|---|---|---|"]
        for name, row in results["words"].items():
            detail = (row["detail"] or "").replace("|", "\\|")
            out.append(f"| `{name}` | {row['outcome']} | {detail} |")
        out.append("")
    if "compiler" in results:
        out += ["## The facts in a compiler", "",
                f"`{results['compiler']['version']}`, `fmt -` twice. The reference counts the readings of the "
                "grammar. A compiler also applies the rules after the grammar.", "",
                "| Fact | Readings of the reference | Compiler accepts | Second pass equal | First diagnostic |",
                "|---|---|---|---|---|"]
        for name, row in results["compiler"]["facts"].items():
            out.append(f"| {name} | {row['reference']} | {'yes' if row['accepted'] else 'no'} | "
                       f"{ {True: 'yes', False: 'no', None: ''}[row.get('stable')] } | "
                       f"{row.get('diagnostic', '').replace('|', chr(92) + '|')} |")
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------

def self_test():
    grammar = 'File\n    = A EOF\n\nA\n    = "x" B?\n\nB\n    = "y"\n'
    errors = []
    try:
        apply(grammar, [{"old": '"z"', "new": '"y"'}], "test")
        errors.append("an edit that does not apply was accepted")
    except StudyError:
        pass
    try:
        apply(grammar, [{"old": '"', "new": "'"}], "test")
        errors.append("an edit that applies more than once was accepted")
    except StudyError:
        pass
    if apply(grammar, [{"old": "B?", "new": "B"}], "test") == grammar:
        errors.append("an edit changed nothing")
    study = {"facts": [{"id": "a"}], "probes": [{"id": "a"}],
             "candidates": [{"id": "b", "advice": "keep"}, {"id": "c", "advice": "reject"}]}
    found = check_study(study)
    if len(found) != 3:
        errors.append(f"the study check found {len(found)} errors of 3")
    cut = {"source": "f(a - b)", "before": 1, "befor": 2, "note": "A subtraction", "or two arguments": None}
    found = check_witness(cut, ("before", "after"), "test")
    if len(found) != 3:
        errors.append(f"the witness check found {len(found)} errors of 3")
    for error in errors:
        print(error, file=sys.stderr)
    print("self-test:", "failed" if errors else "passed")
    return 1 if errors else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("root", nargs="?", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--only")
    parser.add_argument("--exhaustive", action="store_true")
    parser.add_argument("--words", action="store_true")
    parser.add_argument("--compiler")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--study", default=str(STUDY))
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    root = Path(args.root)
    folder = root / args.study
    study = load(folder / "study.yaml")[0]
    current = (root / "spec" / "grammar.ebnf").read_text(encoding="utf-8")
    pins = study["baselines"]
    errors = check_study(study)
    before = None
    if "before" in pins:
        before = (folder / "grammar-before.ebnf").read_text(encoding="utf-8")
        if digest(before) != pins["before"]["sha256"]:
            errors.append("grammar-before.ebnf is not the pinned grammar")
    pinned = digest(current) == pins["master"]["sha256"]
    errors += check_facts(lower(current, "spec/grammar.ebnf"), study["facts"], pinned)
    if not pinned:
        print(f"spec/grammar.ebnf is not the grammar of {pins['master']['commit'][:7]}: the experiments "
              f"are skipped. Check out that revision to repeat them.")
        if args.measure:
            errors.append("--measure needs the pinned grammar")
    else:
        errors += quick(study, current, before)
    path = folder / "results.json"
    stored = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if pinned and not args.measure and not errors:
        text = report(study, current, before, stored, args.study) + "\n"
        if args.report:
            (folder / "report.md").write_text(text, encoding="utf-8")
        elif text != (folder / "report.md").read_text(encoding="utf-8"):
            errors.append("report.md is not what the script writes from results.json")
    if pinned and args.measure and not errors:
        results = dict(stored)
        results["measurements"] = {**stored.get("measurements", {}), **measure(
            study, current, before, root, args.only)} if args.only else measure(study, current, before, root)
        if args.exhaustive:
            results["exhaustive"] = {**(stored.get("exhaustive", {}) if args.only else {}),
                                     **exhaustive(study, current, args.only)}
        if args.words:
            results["words"] = words(current, root)
        if args.compiler:
            results["compiler"] = compiler(study, args.compiler)
        text = report(study, current, before, results, args.study)
        if args.write:
            path.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            (folder / "report.md").write_text(text + "\n", encoding="utf-8")
        else:
            if results != stored:
                differing = sorted(key for key in results if results[key] != stored.get(key))
                errors.append(f"results.json differs in: {', '.join(differing)}")
            if text + "\n" != (folder / "report.md").read_text(encoding="utf-8"):
                errors.append("report.md is not what the script writes")
    for error in errors:
        print(error, file=sys.stderr)
    counts = (f"{len(study['facts'])} facts, {len(study['candidates'])} candidates, "
              f"{len(study['probes'])} probes")
    print(f"{counts}: {len(errors)} errors" + ("" if pinned else " (facts only)"))
    return 1 if errors else 0


if __name__ == "__main__":
    # The chart parser recurses deeply on long sources, as in grammar_review.py.
    sys.setrecursionlimit(100000)
    threading.stack_size(256 * 1024 * 1024)
    status = []
    thread = threading.Thread(target=lambda: status.append(main()))
    thread.start()
    thread.join()
    sys.exit(status[0] if status else 1)
