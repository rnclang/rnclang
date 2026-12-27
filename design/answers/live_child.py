"""One two-question terminal fixture inside the disposable Linux target."""

import os
from pathlib import Path
import pty
import signal
import sys
import tempfile
import termios


DIRECTORIES = ("/tmp", "/var/tmp", "/dev/shm")


def entries(directory):
    return set(Path(directory).iterdir())


def snapshot(log, stage):
    for directory in DIRECTORIES:
        if entries(directory):
            raise RuntimeError("unexpected temporary entry")
    log.write(stage + "\n")
    log.flush()


def question():
    attrs = termios.tcgetattr(0)
    attrs[1] &= ~termios.ONLCR
    attrs[3] |= termios.ICANON
    attrs[3] &= ~termios.ECHO
    termios.tcsetattr(0, termios.TCSANOW, attrs)
    os.write(1, b"Ready? ")
    if os.read(0, 64) != b"go\n":
        return 2
    # The second reader changes the mode after the first reply.
    attrs[3] |= termios.ECHO
    termios.tcsetattr(0, termios.TCSANOW, attrs)
    os.write(1, b"Line? ")
    if not os.read(0, 64).endswith(b"\n"):
        return 3
    attrs[3] &= ~termios.ECHO
    termios.tcsetattr(0, termios.TCSANOW, attrs)
    os.write(1, b"read\n")
    return 0 if os.read(0, 64) == b"done\n" else 4


def receive(master, wanted):
    got = b""
    while len(got) < len(wanted):
        part = os.read(master, len(wanted) - len(got))
        if not part:
            raise RuntimeError("early end of terminal output")
        got += part
    if got != wanted:
        raise RuntimeError("unexpected terminal output")
    return got


def conversation(line, log):
    pid, master = pty.fork()
    if pid == 0:
        signal.alarm(12)
        os._exit(question())
    try:
        receive(master, b"Ready? ")
        snapshot(log, "first prompt")
        os.write(master, b"go\n")
        receive(master, b"Line? ")
        snapshot(log, "second prompt")
        os.write(master, line)
        echo = receive(master, line)
        receive(master, b"read\n")
        snapshot(log, "after echo")
        for piece in (echo[:8], echo[8:]):
            for stream in (1, 2):
                os.write(stream, piece)
        snapshot(log, "after output")
        os.write(master, b"done\n")
        _, status = os.waitpid(pid, 0)
    except BaseException:
        os.close(master)
        os.waitpid(pid, 0)
        raise
    os.close(master)
    if status != 0:
        raise RuntimeError("reader failed")


def main():
    signal.alarm(20)
    if os.isatty(0) or os.geteuid() != os.stat("/opt/witness").st_uid:
        raise RuntimeError("unexpected session")
    line = sys.stdin.buffer.readline(64)
    if not line.endswith(b"\n"):
        raise RuntimeError("missing line")
    for directory in DIRECTORIES:
        with tempfile.NamedTemporaryFile(dir=directory) as control:
            if entries(directory) != {Path(control.name)}:
                raise RuntimeError("failed temporary file control")
    with open("/opt/witness/stages", "x", encoding="ascii") as log:
        conversation(line, log)
    return int(sys.argv[1])


if __name__ == "__main__":
    sys.exit(main())
