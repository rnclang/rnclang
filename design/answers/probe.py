"""Reproduce the observations in design/answers.md on a Unix terminal.

Run with python3 design/answers/probe.py. Only the test owns either end of
the terminal. The test uses a fixed public word and no external programs.
"""

import os
import pty
import select
import termios
import time
from contextlib import contextmanager

QUESTION = b"Continue? "
REPLY = b"blue\n"


@contextmanager
def terminal():
    """Give the observer the master and the simulated program the other end."""
    master, slave = pty.openpty()
    try:
        attrs = termios.tcgetattr(slave)
        attrs[1] &= ~termios.ONLCR
        attrs[3] |= termios.ICANON
        attrs[3] &= ~termios.ECHO
        termios.tcsetattr(slave, termios.TCSANOW, attrs)
        yield master, slave
    finally:
        os.close(slave)
        os.close(master)


def read_exact(fd, expected):
    """The observer can get one write in several reads."""
    end = time.monotonic() + 2
    data = b""
    while len(data) < len(expected):
        if not select.select([fd], [], [], max(0, end - time.monotonic()))[0]:
            raise TimeoutError(f"received {data!r}, expected {expected!r}")
        block = os.read(fd, len(expected) - len(data))
        if not block:
            raise EOFError("terminal closed early")
        data += block
    if data != expected:
        raise ValueError(f"received {data!r}, expected {expected!r}")
    return data


def prefix(pieces, progress):
    """A real question and a progress message have the same visible prefix."""
    with terminal() as (observer, program):
        seen = b""
        for piece in pieces:
            os.write(program, piece)
            seen += read_exact(observer, piece)
        if seen != QUESTION:
            raise ValueError("the visible prefix differs")
        # A quiet period before sending a reply, just like a debounce timer.
        if select.select([observer], [], [], 0.05)[0]:
            raise ValueError("unexpected output during the pause")
        os.write(observer, REPLY)
        if progress:
            # The program never expected a reply to the progress message.
            suffix = b"Checking files.\nColor? "
            os.write(program, suffix)
            read_exact(observer, suffix)
        # Input written before the read is still there for the next question.
        return read_exact(program, REPLY)


def echo():
    """The program can change the terminal settings after startup."""
    with terminal() as (observer, program):
        attrs = termios.tcgetattr(program)
        attrs[3] |= termios.ECHO
        termios.tcsetattr(program, termios.TCSANOW, attrs)
        os.write(program, QUESTION)
        read_exact(observer, QUESTION)
        os.write(observer, REPLY)
        read_exact(program, REPLY)
        # The program wrote only QUESTION, yet the observer sees the reply.
        read_exact(observer, REPLY)


def line_processing():
    """A terminal can change data in either direction before a program sees it."""
    with terminal() as (observer, program):
        attrs = termios.tcgetattr(program)
        attrs[1] |= termios.OPOST | termios.ONLCR
        attrs[6][termios.VERASE] = b"\x7f"
        termios.tcsetattr(program, termios.TCSANOW, attrs)
        os.write(program, b"ready\n")
        read_exact(observer, b"ready\r\n")
        os.write(observer, b"ab\x7fc\n")
        read_exact(program, b"ac\n")


if __name__ == "__main__":
    for split in range(1, len(QUESTION)):
        prefix((QUESTION[:split], QUESTION[split:]), progress=False)
    print(f"Split question: {len(QUESTION) - 1} of {len(QUESTION) - 1} splits read the reply")
    prefix((QUESTION,), progress=True)
    print("Progress message: the next question read the reply")
    echo()
    print("Echo enabled again: the reply appeared in the output")
    line_processing()
    print("Line processing: LF became CRLF and erase removed one input byte")
