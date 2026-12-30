"""Replay a verified terminal recording. The input is never executed."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont

from film import GOOD, HERE, lines, load

SIZE = (1120, 644)
ROOT = HERE.parents[1]
ASSET = ROOT / ".github" / "assets" / "site.gif"
FONTS = {
    "Medium": "31c92d01a8a08528b718a43addf0ad3df0af2ca4b7b3290a452f70f358e14d3d",
    "Bold": "5590990c82e097397517f275f430af4546e1c45cff408bde4255dad142479dcb",
}
SCENES = (
    ("One file describes two pages", (0,), 2550),
    ("Preview the diff before writing", (1, 2), 1900),
    ("Notify once for both pages", (3, 4), 1700),
    ("Repeat without changing a file", (5,), 2000),
    ("Build a standalone program", (6, 7), 1700),
    ("Edit one page by hand", (8, 9), 1350),
    ("Repair just that page", (10, 11), 2000),
    ("Verify again with an empty PATH", (12,), 1950),
)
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
    """A twelve-line terminal with a caption and separate file observations."""

    def __init__(self, fonts):
        def font(weight, size):
            return read_font(fonts, weight, size)

        self.label = font("Bold", 18)
        self.title = font("Bold", 39)
        self.body = font("Medium", 21)
        self.state = font("Bold", 22)
        self.palette = palette()

    def frame(self, scene, rows, observed, cursor=False):
        image = Image.new("RGB", SIZE, NAVY)
        draw = ImageDraw.Draw(image)

        def put(x, y, string, font, color):
            width = draw.textlength(string, font=font)
            if x + width > SIZE[0] - 24:
                raise ValueError(f"line does not fit: {string}")
            draw.text((x, y), string, font=font, fill=color, anchor="ls")
            return x + width

        # The title and the file observations are outside the recorded terminal.
        put(38, 40, ">_", self.state, GOLD)
        put(86, 41, "RUNCIL", self.label, GOLD)
        put(187, 41, "/  site.rcl", self.label, SUB)
        for n in range(len(SCENES)):
            x = 732 + 33 * n
            draw.rounded_rectangle((x, 32, x + 24, 37), 3, GOLD if n <= scene else RULE)
        put(1011, 41, f"{scene + 1:02}/{len(SCENES):02}", self.label, WHITE)
        put(37, 100, SCENES[scene][0], self.title, WHITE)
        draw.rectangle((0, 128, SIZE[0], 539), fill=BG)
        draw.line((0, 128, SIZE[0], 128), fill=RULE)
        draw.line((0, 539, SIZE[0], 539), fill=RULE)
        display = rows[-12:]
        for index, (kind, text) in enumerate(display):
            y = 169 + 31 * index
            x = 40
            for part, color in spans(kind, text):
                x = put(x, y, part, self.body, color)
            if cursor and index + 1 == len(display):
                draw.rectangle((x + 2, y - 17, x + 12, y + 3), fill=GOLD)
        for i, name in enumerate((*GOOD, "deploy")):
            x = (40, 420, 817)[i]
            if i:
                draw.line((x - 26, 563, x - 26, 620), fill=RULE, width=2)
            if name == "deploy":
                label = "./deploy"
                value, color = ("executable", MINT) if observed["executable"] else ("not built", SUB)
            else:
                label = "site/" + name
                pages = observed["pages"]
                if pages is None:
                    value, color = "not created", SUB
                else:
                    value = pages[name].rstrip()
                    color = MINT if pages[name] == GOOD[name] else CORAL
            put(x, 579, label, self.label, SUB)
            draw.ellipse((x, 603, x + 10, 613), fill=color)
            put(x + 24, 616, value, self.state, color)
        return image.quantize(palette=self.palette, dither=Image.Dither.NONE)

    def replay(self, steps):
        observed = {"pages": None, "executable": False}
        rows = []
        for scene, (_, indices, hold) in enumerate(SCENES):
            # Keep the first application on screen for the repeat, and the
            # hand edit for the repair. Clear between independent chapters.
            if scene in (0, 1, 2, 4):
                rows.clear()
            else:
                rows.append(("output", ""))
            for index in indices:
                step = steps[index]
                command, *output = lines(step["tty"])
                if scene:
                    for length in range(0, len(command), 3):
                        prompt = ("input", command[:length])
                        yield self.frame(scene, rows + [prompt], observed, True), 60
                    yield self.frame(scene, rows + [("input", command)], observed, True), 220
                rows.append(("input", command))
                for n, line in enumerate(output, 1):
                    rows.append(("code" if index == 0 else "output", line))
                    if index == 2 and n in (3, 9, 14):
                        yield self.frame(scene, rows, observed), 550 if n == 9 else 320
                    elif index in (3, 5, 10, 12) and n <= 2:
                        yield self.frame(scene, rows, observed), 200
                observed = step
                last = index == indices[-1]
                yield self.frame(scene, rows, observed), hold if last else (650 if output else 350)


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
    frames = list(Screen(fonts).replay(film["steps"]))
    if stills is not None:
        stills.mkdir(exist_ok=True, parents=True)
        for i, frame in enumerate(frame for frame, ms in frames if ms >= 1000):
            frame.save(stills / f"scene-{i + 1}.png")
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
