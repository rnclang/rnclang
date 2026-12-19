#!/usr/bin/env python3
"""Check that the relative links of the Markdown files resolve.

A link to a file or a directory of the repository must name one that exists.
A link with an anchor must name a heading of the target file, by the rule
that GitHub uses for the ids of headings. Links with a scheme, such as
https:, are not followed. Code blocks and inline code are skipped.

Usage: check_links.py [root]
"""

import re
import subprocess
import sys
from pathlib import Path

INLINE = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REFERENCE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s+.*)?$")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
INLINE_CODE = re.compile(r"(`+)(?:(?!\1).)+?\1")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def markdown_files(root):
    out = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=root, check=True, capture_output=True,
    ).stdout.decode()
    return sorted(root / p for p in set(out.split("\0")) if p and (root / p).is_file())


def lines_outside_code(text):
    """Yield (line number, line) for lines outside fenced code blocks."""
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if fence is None:
            if match:
                fence = match.group(1)
                continue
            yield number, line
        elif match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence):
            fence = None


def slug(heading):
    """The id that GitHub gives a heading."""
    text = INLINE_CODE.sub(lambda m: m.group(0).strip("`"), heading)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(path, cache={}):
    if path not in cache:
        ids = set()
        seen = {}
        for _, line in lines_outside_code(path.read_text(encoding="utf-8")):
            match = HEADING.match(line)
            if not match:
                continue
            base = slug(match.group(1))
            count = seen.get(base, 0)
            seen[base] = count + 1
            ids.add(base if count == 0 else f"{base}-{count}")
        cache[path] = ids
    return cache[path]


def check_target(source, target, root):
    if SCHEME.match(target):
        return None
    path_part, _, anchor = target.partition("#")
    if path_part:
        resolved = (source.parent / path_part).resolve()
        try:
            resolved.relative_to(root)
        except ValueError:
            return f"leaves the repository: {target}"
        if not resolved.exists():
            return f"no such file: {target}"
    else:
        resolved = source
    if anchor and resolved.is_file() and resolved.suffix == ".md":
        if anchor not in anchors(resolved):
            return f"no heading for the anchor: {target}"
    return None


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    errors = 0
    count = 0
    for path in markdown_files(root):
        text = path.read_text(encoding="utf-8")
        for number, line in lines_outside_code(text):
            plain = INLINE_CODE.sub("", line)
            targets = [m.group(1) for m in INLINE.finditer(plain)]
            ref = REFERENCE.match(plain)
            if ref:
                targets.append(ref.group(1))
            for target in targets:
                count += 1
                problem = check_target(path, target, root)
                if problem:
                    errors += 1
                    print(f"{path.relative_to(root)}:{number}: {problem}")
    print(f"{count} links checked, {errors} broken", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
