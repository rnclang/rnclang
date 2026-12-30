"""Verify the transcript and observed files without executing any commands."""

import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SHOW = "cat site/home.html site/about.html"
RUN = "runcil run site.rcl"
DEPLOY = "PATH= ./deploy"
COMMANDS = (
    "cat site.rcl", "runcil check site.rcl", RUN + " --dry-run",
    RUN, SHOW, RUN, "runcil build site.rcl -o deploy", "ls -1",
    "echo edited > site/home.html", SHOW, DEPLOY, SHOW, DEPLOY,
)
GOOD = {name + ".html": f"<h1>{name}</h1>\n" for name in ("home", "about")}
EDITED = {**GOOD, "home.html": "edited\n"}


def lines(raw):
    """Apply the line discipline used by the CLI. Reject unknown controls."""
    if not raw.endswith("\r\n") or len(raw) > 16384:
        raise ValueError("incomplete terminal record")
    result = []
    for line in raw[:-2].split("\r\n"):
        draws = line.split("\r\x1b[2K")
        if any(not draw.isascii() or not draw.isprintable() or len(draw) >= 80 for draw in draws):
            raise ValueError("unexpected terminal data")
        for draw in draws[:-1]:
            if draw not in ("Building site.rcl", "running  Render home.html", "running  Render about.html"):
                raise ValueError("unexpected progress line")
        result.append(draws[-1])
    return result


def preview():
    output = [
        "planned  Render home.html", "planned  Render about.html", "Website updated",
        "planned site.rcl:4:1 directory on local (changed: true)",
    ]
    for index, (name, value) in enumerate(GOOD.items()):
        output.extend([
            f"planned site.rcl:6:1 file[{index}] on local: Render {name} (changed: true)",
            "  --- /dev/null", f"  +++ site/{name}", "  @@ -0,0 +1 @@", "  +" + value.rstrip(),
        ])
    return output + [
        "Dry run: 3 operations planned, 0 steps unknown",
        "Success: 1 ok, 0 changed, 0 skipped, 0 failed, 3 planned, 0 unknown",
    ]


def expected(index):
    if index == 0:
        return (HERE / "site.rcl").read_text(encoding="utf-8").splitlines()
    if index == 2:
        return preview()
    if index in (4, 9, 11):
        return [v.rstrip() for v in (EDITED if index == 9 else GOOD).values()]
    if index == 7:
        return ["deploy", "site", "site.rcl"]
    if index in (3, 5, 10, 12):
        changed = {3: 3, 5: 0, 10: 1, 12: 0}[index]
        ok = {3: 1, 5: 3, 10: 3, 12: 3}[index]
        output = [
            ("changed  " if changed else "ok       ") + "Render home.html",
            ("changed  " if changed == 3 else "ok       ") + "Render about.html",
        ]
        if changed:
            output.append("Website updated")
        return output + [f"Success: {ok} ok, {changed} changed, 0 skipped, 0 failed"]
    return []


def check(film):
    if set(film) != {"format", "steps"} or film["format"] != 1:
        raise ValueError("unrecognized recording")
    if len(film["steps"]) != len(COMMANDS):
        raise ValueError("incomplete recording")
    for i, (command, step) in enumerate(zip(COMMANDS, film["steps"], strict=True)):
        if set(step) != {"tty", "pages", "executable"}:
            raise ValueError(f"unexpected fields at step {i}")
        got = lines(step["tty"])
        if got[0] != command:
            raise ValueError(f"unexpected command at step {i}")
        output = got[1:]
        if i in (2, 3, 5, 10, 12):
            if not output or not re.search(r" in [0-9]+\.[0-9]+s$", output[-1]):
                raise ValueError(f"missing result at step {i}")
            output[-1] = output[-1].rsplit(" in ", 1)[0]
        if output != expected(i):
            raise ValueError(f"unexpected output at step {i} for {command}")
        want = None if i < 3 else EDITED if i in (8, 9) else GOOD
        if step["pages"] != want or step["executable"] is not (i >= 6):
            raise ValueError(f"unexpected file state at step {i}")


def load(path=HERE / "film.json"):
    film = json.loads(path.read_text(encoding="utf-8"))
    check(film)
    return film


if __name__ == "__main__":
    print(f"Verified {len(load()['steps'])} terminal commands and their effects.")
