"""Replay a verified terminal recording. The input is never executed."""

import argparse
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import subprocess
from typing import Literal

from PIL import Image, ImageDraw, ImageFont

from film import GOOD, HERE, lines, load

SIZE = (1120, 644)
HEADER = 60
FOOTER = 50
ROWS = 19
PITCH = 27
INTENT_MS = 2100
NAVY = "#102735"
BG = "#091B27"
RULE = "#294552"
GOLD = "#FFCC66"
WHITE = "#F2F7F9"
SUB = "#A0B8C6"
MINT = "#52E2BC"
SKY = "#78CFFF"
CORAL = "#FF9578"
LILAC = "#CCB5FF"
ROOT = HERE.parents[1]
ASSET = ROOT / ".github" / "assets" / "site.gif"
FONTS = {
    "Medium": "31c92d01a8a08528b718a43addf0ad3df0af2ca4b7b3290a452f70f358e14d3d",
    "Bold": "5590990c82e097397517f275f430af4546e1c45cff408bde4255dad142479dcb",
}


@dataclass(frozen=True)
class Scene:
    title: str
    intent: tuple[str, str]
    steps: tuple[int, ...]
    hold: int


SCENES = (
    Scene("One scenario, two pages", ("See how one loop", "defines both pages."), (0,), 2850),
    Scene("Preview the changes", ("Inspect the plan", "without writing files."), (1, 2), 2500),
    Scene("Two pages, one handler", ("Write both pages.", "Watch for one message."), (3, 4), 1800),
    Scene("Repeat the deployment", ("Will a second run", "change anything?"), (5,), 1950),
    Scene("Build a standalone program", ("Compile site.rcl", "into a single executable."), (6, 7), 1700),
    Scene("Edit one page by hand", ("Change home.html.", "Leave about.html alone."), (8, 9), 1550),
    Scene("Repair with an empty PATH", ("Can ./deploy restore", "just the edited page?"), (10, 11), 2200),
    Scene("Verify the repair", ("Run ./deploy again.", "Expect zero changes."), (12,), 2100),
)


@dataclass(frozen=True)
class Frame:
    """A snapshot of the terminal and the last observed file state."""

    scene: int
    rows: tuple[tuple[str, str], ...]
    observed: dict
    ms: int
    kind: Literal["intent", "typing", "output", "scene"]
    history: tuple[tuple[str, str], ...] = ()


def replay(steps):
    """Reserve each scene's rows before typing. Drop older scenes as a unit."""
    observed = {"pages": None, "executable": False}
    history = []
    for number, scene in enumerate(SCENES):
        yield Frame(number, (), observed, INTENT_MS, "intent")
        commands = [lines(steps[i]["tty"]) for i in scene.steps]
        needed = sum(map(len, commands))
        if needed > ROWS:
            raise ValueError(f"{scene.title} needs {needed} terminal rows")
        while needed + sum(len(block) + 1 for block in history) > ROWS:
            history.pop(0)
        previous = tuple(row for block in history for row in (*block, ("output", "")))
        rows = []

        def capture(ms, kind="output"):
            return Frame(number, tuple(rows), observed, ms, kind, previous)

        for index, (command, *output) in zip(scene.steps, commands, strict=True):
            rows.append(("input", ""))
            for length in range(0, len(command), 3):
                rows[-1] = ("input", command[:length])
                yield capture(60, "typing")
            rows[-1] = ("input", command)
            yield capture(220, "typing")
            for n, line in enumerate(output, 1):
                rows.append(("code" if index == 0 else "output", line))
                if index == 2 and n in (3, 9, 14):
                    yield capture(550 if n == 9 else 320)
                elif index in (3, 5, 10, 12) and n <= 2:
                    yield capture(200)
            observed = steps[index]
            if index == scene.steps[-1]:
                yield capture(scene.hold, "scene")
            else:
                yield capture(650 if output else 350)
        history.append(rows)


def palette():
    """Use one color table so repeated lines have identical GIF pixels."""
    colors = []
    for bg in (BG, NAVY):
        for fg in (RULE, WHITE, GOLD, SUB, MINT, SKY, CORAL, LILAC):
            start, end = (bytes.fromhex(c[1:]) for c in (bg, fg))
            for n in range(16):
                colors.extend(round((a * (15 - n) + b * n) / 15) for a, b in zip(start, end))
    table = Image.new("P", (1, 1))
    table.putpalette(colors)
    return table


def read_font(folder, weight, size):
    path = folder / f"{weight}.ttf"
    if hashlib.sha256(path.read_bytes()).hexdigest() != FONTS[weight]:
        raise ValueError(f"unexpected font file {path}")
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.BASIC)


def code_spans(text):
    """Apply syntax colors without changing the displayed text."""
    for token in re.split(r'("[^"]*"|\b(?:handler|file|directory|message|each|in|title|content|notify)\b)', text):
        if token:
            yield token, MINT if token.startswith('"') else SKY if token.isalpha() else WHITE


def spans(kind, text):
    if kind == "code":
        yield from code_spans(text)
    elif kind == "input":
        yield "$ ", GOLD
        yield text, WHITE
    elif text.startswith("Success:"):
        for token in re.split(r"(\d+ changed)", text):
            yield token, (MINT if token == "0 changed" else GOLD) if token.endswith(" changed") else WHITE
    elif text.startswith(("ok ", "planned ", "changed ")):
        status, rest = text.split(" ", 1)
        yield status, {"ok": MINT, "planned": SKY, "changed": GOLD}[status]
        yield " " + rest, WHITE
    else:
        color = SUB
        if text.startswith(("  +", "<h1", "Dry run:", "deploy")):
            color = MINT
        elif text.startswith("  -") or text == "edited":
            color = CORAL
        elif text == "Website updated":
            color = GOLD
        yield text, color


class Screen:
    """Keep the title and observed state visible during every scene."""

    def __init__(self, fonts):
        def font(weight, size):
            return read_font(fonts, weight, size)

        self.label = font("Bold", 18)
        self.title = font("Bold", 26)
        self.body = font("Medium", 21)
        self.state = font("Bold", 19)
        self.intent = font("Bold", 42)
        self.palette = palette()

    def draw(self, frame):
        image = Image.new("RGB", SIZE, NAVY)
        draw = ImageDraw.Draw(image)
        width, height = SIZE
        bottom = height - FOOTER
        scene = SCENES[frame.scene]

        def put(x, y, string, font, color, limit=width - 24):
            end = x + draw.textlength(string, font=font)
            if x < 0 or end > limit:
                raise ValueError(f"line does not fit: {string}")
            draw.text((x, y), string, font=font, fill=color, anchor="ls")
            return end

        def centered(y, string, font, color):
            x = (width - draw.textlength(string, font=font)) // 2
            put(x, y, string, font, color)

        # The title and progress share one line, including on the intent frames.
        put(32, 37, ">_", self.state, GOLD)
        put(69, 37, "RUNCIL", self.label, GOLD)
        put(147, 37, "/ site.rcl", self.label, SUB)
        draw.line((277, 17, 277, 43), fill=RULE, width=2)
        put(299, 39, scene.title, self.title, WHITE, 784)
        for n in range(len(SCENES)):
            x = 809 + 26 * n
            draw.rounded_rectangle((x, 27, x + 18, 32), 3, GOLD if n <= frame.scene else RULE)
        put(1032, 37, f"{frame.scene + 1:02}/{len(SCENES):02}", self.label, WHITE)
        draw.rectangle((0, HEADER, width, bottom), fill=BG)
        draw.line((0, HEADER, width, HEADER), fill=RULE)
        draw.line((0, bottom, width, bottom), fill=RULE)

        if frame.kind == "intent":
            # A separate title card keeps editorial text out of the transcript.
            cx, cy = width // 2, (HEADER + bottom) // 2
            centered(cy - 71, "UP NEXT", self.label, GOLD)
            for direction in (-1, 1):
                x = cx + 137 * direction
                draw.line((cx + 59 * direction, cy - 78, x, cy - 78), fill=RULE, width=2)
                draw.regular_polygon((x, cy - 78, 6), 6, fill=GOLD)
            centered(cy, scene.intent[0], self.intent, WHITE)
            centered(cy + 57, scene.intent[1], self.intent, GOLD)
        else:
            start = HEADER + 31
            for kind, text in frame.history:
                put(32, start, ("$ " if kind == "input" else "") + text, self.body, SUB)
                start += PITCH
            if frame.history:
                draw.line((13, start - 17, 13, start + PITCH * (len(frame.rows) - 1) + 4),
                          fill=GOLD, width=3)
            for index, (kind, text) in enumerate(frame.rows):
                y = start + PITCH * index
                x = 32
                for part, color in spans(kind, text):
                    x = put(x, y, part, self.body, color)
                if frame.kind == "typing" and index + 1 == len(frame.rows):
                    draw.rectangle((x + 2, y - 17, x + 12, y + 3), fill=GOLD)

        for i, name in enumerate((*GOOD, "deploy")):
            x = (32, 411, 830)[i]
            end = (368, 785, width - 24)[i]
            if i:
                draw.line((x - 24, bottom + 12, x - 24, height - 12), fill=RULE, width=2)
            if name == "deploy":
                label = "./deploy"
                value, color = ("executable", MINT) if frame.observed["executable"] else ("not built", SUB)
            else:
                label = "site/" + name
                pages = frame.observed["pages"]
                if pages is None:
                    value, color = "not created", SUB
                else:
                    value = pages[name].rstrip()
                    color = MINT if pages[name] == GOOD[name] else CORAL
            x = put(x, bottom + 32, label, self.label, SUB)
            draw.ellipse((x + 12, bottom + 21, x + 20, bottom + 29), fill=color)
            put(x + 32, bottom + 32, value, self.state, color, end)
        return image.quantize(palette=self.palette, dither=Image.Dither.NONE)


def fingerprint(frames):
    """Hash decoded pixels with their display times, independent of compression."""
    digest = hashlib.sha256()
    for frame, ms in frames:
        digest.update(ms.to_bytes(4, "big"))
        digest.update(frame.convert("RGB").tobytes())
    return digest.hexdigest()


def decoded(path):
    with Image.open(path) as gif:
        if gif.format != "GIF" or gif.size != SIZE or gif.info.get("loop") != 0:
            raise ValueError("expected the looping terminal recording")
        for i in range(gif.n_frames):
            gif.seek(i)
            yield gif.convert("RGB"), gif.info["duration"]


def render(fonts, film, dest, stills=None, mp4=None):
    screen = Screen(fonts)
    frames = []
    if stills is not None:
        stills.mkdir(exist_ok=True, parents=True)
    for frame in replay(film["steps"]):
        image = screen.draw(frame)
        frames.append((image, frame.ms))
        if stills is not None and frame.kind in ("intent", "scene"):
            image.save(stills / f"{frame.kind}-{frame.scene + 1}.png")
    first, *rest = [image for image, _ in frames]
    times = [ms for _, ms in frames]
    first.save(dest, format="GIF", save_all=True, append_images=rest, optimize=False,
               duration=times, loop=0, disposal=1, interlace=False)
    reference = fingerprint(frames)
    if fingerprint(decoded(dest)) != reference:
        raise ValueError("the saved animation changed a pixel or a frame duration")
    print(f"{len(frames)} frames, {sum(times) / 1000:.2f} seconds, {dest.stat().st_size} bytes")
    print(f"SHA256 of timed frames  {reference}")
    if mp4:
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(dest), "-an", "-r", "50",
                        "-c:v", "libx264", "-threads", "2", "-crf", "16", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", "-n", str(mp4)], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fonts", type=Path, required=True)
    parser.add_argument("--film", type=Path, default=HERE / "film.json")
    parser.add_argument("--gif", type=Path, default=ASSET)
    parser.add_argument("--stills", type=Path)
    parser.add_argument("--mp4", type=Path)
    args = parser.parse_args()
    render(args.fonts, load(args.film), args.gif, args.stills, args.mp4)
