"""Measure two configuration questions. Run through installer.sh."""

import errno
import os
from pathlib import Path
import pty
import re
import select
import subprocess
import tempfile
import time

FILES = ("etc/first/study.conf", "etc/second/study.conf")


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def package(work, version):
    source = work / str(version)
    meta = source / "DEBIAN"
    meta.mkdir(parents=True)
    (meta / "control").write_text(f"""Package: rcl-question-test
Version: {version}
Architecture: all
Maintainer: Test <test@example.invalid>
Description: Two test configuration files
""")
    (meta / "conffiles").write_text("".join(f"/{name}\n" for name in FILES))
    for name in FILES:
        path = source / name
        path.parent.mkdir(parents=True)
        path.write_text(f"version {version}\n")
    archive = work / f"{version}.deb"
    subprocess.run(["dpkg-deb", "--build", source, archive],
                   check=True, stdout=subprocess.DEVNULL)
    return archive


def read(fd, deadline):
    left = deadline - time.monotonic()
    check(left > 0 and select.select([fd], [], [], left)[0], "no terminal response")
    try:
        return os.read(fd, 4096)
    except OSError as error:
        if error.errno == errno.EIO:
            return b""
        raise


QUESTION = re.compile(rb"(?m)^\*\*\* study\.conf [^\r\n?]*\? ")


def converse(cmd, env, prefix, trace):
    master, slave = pty.openpty()
    deadline = time.monotonic() + 10
    proc = None
    try:
        # A wrapper begins a progress line before the installer starts.
        if prefix:
            os.write(slave, prefix)
            opening = b""
            while len(opening) < len(prefix):
                part = read(master, deadline)
                check(part, "incomplete prefix")
                opening += part
            check(opening == prefix, "different progress prefix")
            os.write(master, b"i\n")
            check(select.select([slave], [], [], 2)[0], "no line in the queue")
            os.write(slave, b"Checking files.\n")

        watch = ["strace", "-o", trace, "-e", "ioctl"]
        proc = subprocess.Popen(watch + cmd, stdin=slave, stdout=slave, stderr=slave, env=env)
        os.close(slave)
        slave = None
        output = b""
        questions = []
        # With a queued answer, explicitly keep the first file and replace the second.
        responses = [b"\n", b"i\n"] if prefix else [b"!\n", b"i\n", b"\n"]
        while data := read(master, deadline):
            output += data
            while match := QUESTION.search(output):
                check(len(questions) < len(responses), "extra question")
                position = len(questions)
                if position == 0 or position == len(responses) - 1:
                    check(FILES[int(position > 0)].encode() in output[:match.start()],
                          "missing file name before the question")
                questions.append(match.group())
                os.write(master, responses[position])
                output = output[match.end():]
        check(proc.wait(timeout=2) == 0, "package installation failed")
        check(len(questions) == len(responses) and len(set(questions)) == 1, "questions differ")
        flushes = re.findall(r"ioctl\(0, TCFLSH, TCIFLUSH\)\s+= 0", trace.read_text())
        check(len(flushes) == len(questions), "unexpected number of input flushes")
        return questions[0]
    finally:
        if slave is not None:
            os.close(slave)
        os.close(master)
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()


def trial(old, new, locale, prefix=None, unattended=False):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / "var/lib/dpkg").mkdir(parents=True)
        (root / "var/lib/dpkg/status").touch()
        env = dict(os.environ, LC_ALL=locale, LANGUAGE=locale[:2], TERM="dumb", DPKG_COLORS="never")
        cmd = ["dpkg", f"--root={root}"]
        subprocess.run(cmd + ["--install", old], env=env, check=True, stdout=subprocess.DEVNULL)
        for file in FILES:
            (root / file).write_text("local\n")
        if unattended:
            subprocess.run(cmd + ["--force-confold", "--install", new], check=True, env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
            question = None
        else:
            question = converse(cmd + ["--install", new], env, prefix, root / "trace")
        contents = [(root / file).read_text() for file in FILES]
        expected = ["local\n", "local\n"]
        if not unattended:
            expected[int(bool(prefix))] = "version 2\n"
        check(contents == expected, "unexpected file contents")
        return question


if __name__ == "__main__":
    check(Path("/.dockerenv").exists(), "run installer.sh")
    print(Path("/etc/debian_version").read_text().strip(),
          subprocess.check_output(["dpkg-query", "-W", "dpkg"], text=True).strip())
    with tempfile.TemporaryDirectory() as folder:
        old, new = (package(Path(folder), version) for version in (1, 2))
        questions = []
        for lang in ("C", "de_DE.UTF-8"):
            prompt = trial(old, new, lang)
            print(lang, repr(prompt))
            check(trial(old, new, lang, prefix=prompt) == prompt, "changed prompt")
            trial(old, new, lang, unattended=True)
            print("invalid reply, queued reply and unattended control passed")
            questions.append(prompt)
        check(questions[0] != questions[1], "missing translation")
