#!/usr/bin/env python3
"""Searches of the study of typed records that write words where the
corpus writes the name x (design/typed-records.md, section 2.4).

The corpus of grammar_corpus.py and the bounded searches spell every
identifier x, so they never put a word such as "when" in the place of a
name. These searches do. Each reads its inputs with a candidate of
study.yaml, in the way of tools/grammar_study.py, and prints the inputs
that the candidate reads twice, and how many of them the grammar of
master reads twice too.

Usage, from the root of the repository, at the pinned revision:

    words.py strings CANDIDATE [PLACE]   every string of an alphabet
    words.py names CANDIDATE             every word in the place of a name
    words.py slots CANDIDATE             two words in the forms of SLOTS

strings: every string of up to five words of LONG, and of up to four
words of WIDE, with balanced brackets, in each place of PLACES. A place
that takes a line holds only strings with braces, and a place that
takes a block below it only strings that end with a colon, because only
those can hold a typed record or a typed block. PLACE is the number of
one place, from 0.

names: every valid input of the corpus of the candidate, with each word
of the grammar in the place of each x, one at a time.

slots: each form of SLOTS with every pair of words of the grammar.
"""

import itertools
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True

import grammar_study as gs  # noqa: E402
from check_yaml import load  # noqa: E402

BRACES = "{a: 1}"
LONG = ["when", "x", "-", "[", "]", BRACES, ":", ",", "(", ")", ".", "1", "for", "in", "as", "is"]
WIDE = LONG + ["new", "?", "=", "if", "else", "not", "collect", "each", "match", "{}", "|>"]
PAIRS = {")": "(", "]": "["}

# (name, root, form, what a string must hold)
PLACES = [
    ("an expression", "Expr", "{}", "braces"),
    ("after a head", "File", "deploy {}\n", "braces"),
    ("after a key", "File", "values:\n    web: {}\n", "braces"),
    ("after a dash", "File", "output:\n    - {}\n", "braces"),
    ("after a key, fields below", "File", "values:\n    web: {}\n        a: 1\n", "colon"),
    ("after a key, elements below", "File", "values:\n    web: {}\n        - 1\n", "colon"),
    ("after a dash, fields below", "File", "output:\n    - {}\n        a: 1\n", "colon"),
    ("after the type of an output, fields below", "File", "output: x = {}\n    a: 1\n", "colon"),
]

SLOTS = [
    "deploy {} {{a: 1}}\n",
    "deploy x {} {{a: 1}}\n",
    "deploy {} {} {{a: 1}}\n",
    "deploy {} {{a: 1}} {}: 1\n",
    "deploy {} {{a: 1}}, when: x\n",
    "deploy, when: x {} {{a: 1}}\n",
    "deploy x as {} {} {{a: 1}}\n",
    "deploy each: {} in {} {{a: 1}}\n",
    "group {} {{a: 1}} as {}:\n    steps:\n        deploy\n",
    "match {} {{a: 1}} as {}:\n    1:\n        deploy\n",
    "output: {} {{a: 1}}\n",
    "output: x {} {{a: 1}}\n",
    "output: {} {} {{a: 1}}\n",
    "output: {} = {} {{a: 1}}\n",
    "output: {} {{a: 1}} {} x\n",
    "output: [a for x in xs {} {{a: 1}}]\n",
    "output: [{} {{a: 1}} for {} in xs]\n",
    "output: {} {{a: 1}} if {} else x\n",
    "output: x if {} {{a: 1}} else {}\n",
    "output: x is {} {{a: 1}}\n",
    "output: x |> {} {{a: 1}}\n",
    "output: {}.{} {{a: 1}}\n",
    "output: {}[{}] {{a: 1}}\n",
    "output: ({} {{a: 1}}).{}\n",
    "output: f({}: {} {{a: 1}})\n",
    "output: {{{}: {} {{a: 1}}}}\n",
    "output: {} {{\n    {}: 1\n    b: 2\n}}\n",
    "output: {{\n    a: {}\n    {}: 2\n}}\n",
    "output: {{\n    a: x {}\n    {} y\n}}\n",
    "output: {{\n    a: {} {{b: 1}}\n    {}\n}}\n",
    "output:\n    - {} {{a: 1}}\n",
    "output:\n    - {}: {} {{a: 1}}\n",
    "output:\n    - {}:\n        {}: 1\n",
    "output:\n    - {}: {}:\n          a: 1\n",
    "output: {}:\n    {}: 1\n",
    "output: {}:\n    - {}\n",
    "output: {} = {}:\n    a: 1\n",
    "values:\n    {}: {}:\n        a: 1\n",
    "values:\n    {}: {}:\n        - 1\n",
    "values:\n    x: {}.{}:\n        a: 1\n",
    "values:\n    x: {}[{}]:\n        a: 1\n",
    "values:\n    x: {}[{}]:\n        - a: 1\n",
    "values:\n    x: {}:\n        {}\n",
    "values:\n    x: {}:\n        forward {}\n",
    "values:\n    x: {} {}\n        each: a in b\n        item: T:\n            a: 1\n",
    "values:\n    x: match {} {{a: 1}}\n        1: {}:\n            a: 1\n",
    "values: x: {} {{a: 1}}, y: {}\n",
    "deploy:\n    {}: {}:\n        a: 1\n",
    "defaults for deploy:\n    {}: {}:\n        a: 1\n",
    "defaults for deploy: {}: {} {{a: 1}}\n",
    "@[{}]: {}:\n    a: 1\ndeploy\n",
    "@[{}]: {} {{a: 1}}\ndeploy\n",
    "param {}: x = {} {{a: 1}}\n",
    "template t:\n    param {}: T = {} {{a: 1}}\n    text: \"s\"\n",
    "template t:\n    data: {}:\n        {}: 1\n",
    "message \"$(({} {{a: 1}}).{})\"\n",
    "sessions:\n    {}: {}:\n        a: 1\ndeploy\n",
]


def balanced(words):
    stack = []
    for word in words:
        if word in PAIRS.values():
            stack.append(word)
        elif word in PAIRS and (not stack or stack.pop() != PAIRS[word]):
            return False
    return not stack


def grammars(name):
    study = load(ROOT / "design" / "typed-records" / "study.yaml")[0]
    master = (ROOT / "spec" / "grammar.ebnf").read_text(encoding="utf-8")
    edits = {c["id"]: c["edits"] for c in study["candidates"]}[name]
    text = gs.apply(master, edits, name)
    return master, gs.lower(master, "master"), text, gs.lower(text, name)


def report(name, counts, twice, already):
    print(f"{name}: {counts[1]} with one reading, {counts[2]} with two "
          f"({already} of them with two on master too), {counts[0]} rejected", flush=True)
    for source in twice[:8]:
        print(f"    two readings: {source!r}", flush=True)


def strings(candidate, only):
    _, base, _, changed = grammars(candidate)
    for number, (name, root, form, need) in enumerate(PLACES):
        if only is not None and number != only:
            continue
        counts, twice, already = [0, 0, 0], [], 0
        for alphabet, most in ((LONG, 5), (WIDE, 4)):
            for length in range(1, most + 1):
                for words in itertools.product(alphabet, repeat=length):
                    if alphabet is WIDE and all(word in LONG for word in words):
                        continue
                    if need == "braces" and not any(word.startswith("{") for word in words):
                        continue
                    if need == "colon" and words[-1] != ":":
                        continue
                    if not balanced(words):
                        continue
                    source = form.format(" ".join(words))
                    found = gs.readings(changed, source, root)
                    counts[found] += 1
                    if found == 2:
                        twice.append(source)
                        already += gs.readings(base, source, root) == 2
        report(f"{candidate}, {name}", counts, twice, already)


def names(candidate):
    from grammar_corpus import classify, generate
    master, base, text, changed = grammars(candidate)
    words = sorted(set(re.findall(r'"([A-Za-z]+)"', master)))
    _, cases, _ = generate(text)
    counts, twice, already, inputs = [0, 0, 0], [], 0, 0
    for case in cases:
        result, source, _ = classify(changed, case["toks"], case["root"])
        if result != "valid":
            continue
        inputs += 1
        root = case["root"]
        body = source[2:-2] if root == "Expr" else source
        for place in re.finditer(r"\bx\b", body):
            for word in words:
                written = body[:place.start()] + word + body[place.end():]
                found = gs.readings(changed, written, root)
                counts[found] += 1
                if found == 2:
                    twice.append(written)
                    already += gs.readings(base, written, root) == 2
    print(f"{inputs} valid inputs of the corpus, {len(words)} words")
    report(f"{candidate}, a word for each name", counts, twice, already)


def slots(candidate):
    master, base, _, changed = grammars(candidate)
    words = sorted(set(re.findall(r'"([A-Za-z]+)"', master))) + ["x"]
    counts, twice, already = [0, 0, 0], [], 0
    for form in SLOTS:
        for chosen in itertools.product(words, repeat=form.count("{}")):
            source = form.format(*chosen)
            found = gs.readings(changed, source)
            counts[found] += 1
            if found == 2:
                twice.append(source)
                already += gs.readings(base, source) == 2
    print(f"{len(SLOTS)} forms, {len(words)} words")
    report(f"{candidate}, two words in a form", counts, twice, already)


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    mode, candidate = sys.argv[1], sys.argv[2]
    if mode == "strings":
        strings(candidate, int(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif mode == "names":
        names(candidate)
    elif mode == "slots":
        slots(candidate)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    # The chart parser recurses deeply, as in tools/grammar_study.py. The
    # status of the thread is the status of the process.
    sys.setrecursionlimit(100000)
    threading.stack_size(256 * 1024 * 1024)
    status = []

    def run():
        try:
            main()
            status.append(0)
        except SystemExit as stop:
            if stop.code not in (None, 0):
                print(stop.code, file=sys.stderr)
            status.append(0 if stop.code in (None, 0) else 1)

    thread = threading.Thread(target=run)
    thread.start()
    thread.join()
    sys.exit(status[0] if status else 1)
