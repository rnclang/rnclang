# Two pages and one executable

The [recording](../../.github/assets/site.gif) shows a local deployment in
an empty directory. It only creates files. The handler prints a message
so you can see when it runs. No web server is required.

Each scene starts with a short goal or question in the middle of the
terminal. The title stays at the top. When earlier commands are still
visible, they appear in gray and a gold line marks the current group.
The bottom strip shows the last observed contents of both pages and
whether `deploy` is executable.

## Try it

Copy [site.rcl](site.rcl) into a new, empty directory. Use a full installation
of [Runcil](https://github.com/rnclang/runcil#install). The recording uses a
development build. Run the following in a POSIX shell in that directory.

```sh
cat site.rcl
runcil check site.rcl
runcil run site.rcl --dry-run
```

**Preview.** The `each` loop defines two pages. The check succeeds.
The diff shows a directory and both pages.
The preview includes the handler's message. The directory still does not exist.

```sh
runcil run site.rcl
cat site/home.html site/about.html
runcil run site.rcl
```

**Apply and repeat.** The first run creates the directory and the two files.
Both pages notify the same handler, which prints `Website updated` once.
The files contain `<h1>home</h1>` and `<h1>about</h1>`. The second run
reports `0 changed`. The handler stays quiet.

```sh
runcil build site.rcl -o deploy
ls -1
echo edited > site/home.html
cat site/home.html site/about.html
```

**Build and edit.** The executable is called `deploy`. A hand edit replaces
the first page with the word `edited`. The other page stays intact.

```sh
PATH= ./deploy
cat site/home.html site/about.html
PATH= ./deploy
```

**Repair.** Each invocation starts the program with an empty search path.
It restores the home page and reports `1 changed`. The second invocation
reports `0 changed`. Neither invocation needs the CLI on the search path.

## How to reproduce the recording

The [recorder](record.py) runs the fixed commands above on a pseudoterminal
in a new temporary directory. It saves the echoed input, terminal output,
and observations of both files and the executable after each command.
The recorder stops on any nonzero exit. It disables history and downloads,
uses a fresh cache, and selects the object link mode to shorten the build.
Only run it with trusted sources and a trusted installation.

From the repository root, record a new session in a scratch directory.

```sh
work=$(mktemp -d)
python3 tools/demo/record.py "$(command -v runcil)" "$work/film.json"
```

The [renderer](render.py) reads a [verified recording](film.json) as data.
It replays terminal line erases, adds syntax colors and a prompt, and uses
fixed reading times. The terminal has 19 rows. The renderer makes room
for a whole scene before typing the first command, so both preview
commands and their output stay together. The introductory frames, titles,
and file observations are separate from the recorded output. The playback
speed does not measure build or run time.

To render the checked-in session, use Python 3.13 or later and the two
[JetBrains Mono](https://github.com/JetBrains/JetBrainsMono/tree/cd5227bd1f61dff3bbd6c814ceaf7ffd95e947d9)
fonts under the [SIL Open Font License](https://github.com/JetBrains/JetBrainsMono/blob/cd5227bd1f61dff3bbd6c814ceaf7ffd95e947d9/OFL.txt).
The renderer verifies both files by digest.

```sh
python3 -m venv "$work/venv"
python="$work/venv/bin/python"
"$python" -m pip install --only-binary=:all: -r tools/demo/requirements.txt
rev=cd5227bd1f61dff3bbd6c814ceaf7ffd95e947d9
for style in Medium Bold; do
  gh api "repos/JetBrains/JetBrainsMono/contents/fonts/ttf/JetBrainsMono-$style.ttf?ref=$rev" --jq .content |
    "$python" -m base64 -d > "$work/$style.ttf"
done
"$python" tools/demo/render.py --fonts "$work" --gif "$work/site.gif" --stills "$work/stills"
"$python" tools/demo/test_demo.py
```

For each scene, `--stills` saves the introduction as `intent-N.png` and
the complete terminal view as `scene-N.png`. Both have the same title.
Pass `--film "$work/film.json"` to replay a fresh recording. Add
`--mp4 "$work/site.mp4"` for a silent video if FFmpeg with libx264 is installed.
The renderer decodes every saved GIF frame and checks its pixels and duration
against the source frames. The tests verify the checked-in transcript, the
file observations, and a digest over the decoded pixels and timing. They
never execute recorded commands. When the example changes, review the
new transcript and stills before updating the two digests in the tests.
Actual elapsed times can differ between recordings.
