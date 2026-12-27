"""Measure a local terminal write and a reader separately.

Run with python3 -I design/answers/pressure.py on macOS or Linux.
There is no remote connection. Only public test bytes enter the terminal.
"""

from contextlib import ExitStack
import os
import pty
from select import select
import subprocess
import sys
import threading
import time
import tty

DATA = b"blue" * 65536
LIMIT = 2.0

# Standard input is a raw terminal, not the controlling terminal of a
# session. Standard output and the stop signal use separate pipes. The
# child stays alive after its read until the parent explicitly releases it.
CHILD = """
import os
import sys

goal, stop = map(int, sys.argv[1:])
os.write(1, b'R')
seen = bytearray()
while len(seen) < goal:
    part = os.read(0, min(4096, goal - len(seen)))
    if not part:
        sys.exit(2)
    seen.extend(part)
if seen != b'blue' * (goal // 4):
    sys.exit(3)
os.write(1, b'C')
if os.read(stop, 1) != b'S':
    sys.exit(4)
os.write(1, b'D')
"""


def expect(child, marker):
    """Wait for a single control byte with a separate guard for the test."""
    fd = child.stdout.fileno()
    if not select([fd], [], [], LIMIT)[0] or os.read(fd, 1) != marker:
        raise RuntimeError(f"missing child acknowledgment {marker!r}")


def send(master, cancel, deadline):
    """Return a reason and the length accepted by the terminal."""
    accepted = 0
    data = memoryview(DATA)
    while accepted < len(data):
        left = deadline - time.monotonic()
        if left <= 0:
            return "deadline", accepted
        ready, writable, _ = select([cancel], [master], [], left)
        if ready:
            return "cancel", accepted
        if not writable or time.monotonic() >= deadline:
            return "deadline", accepted
        try:
            count = os.write(master, data[accepted:])
        except BlockingIOError:
            continue
        if count <= 0:
            raise RuntimeError("no progress on a successful write")
        accepted += count
    return "complete", accepted


def trial(stop, goal, before=False):
    """Run one attempt. A separate pipe proves liveness after close."""
    with ExitStack() as stack:
        def pipe():
            pair = os.pipe()
            for fd in pair:
                stack.callback(os.close, fd)
            return pair

        cancel, signal = pipe()
        release, finish = pipe()
        master, slave = pty.openpty()
        stack.callback(os.close, slave)
        with os.fdopen(master, "wb", buffering=0):
            tty.setraw(slave)
            os.set_blocking(master, False)
            child = subprocess.Popen(
                [sys.executable, "-I", "-S", "-c", CHILD, str(goal), str(release)],
                stdin=slave, stdout=subprocess.PIPE, pass_fds=(release,),
            )
            stack.enter_context(child)
            stack.callback(child.kill)
            expect(child, b"R")
            start = time.monotonic()
            deadline = start + LIMIT
            if stop == "deadline":
                deadline = start if before else start + 0.15
            if stop == "cancel":
                if before:
                    os.write(signal, b"x")
                else:
                    timer = threading.Timer(0.05, os.write, (signal, b"x"))
                    timer.start()
                    stack.callback(timer.join)
            reason, accepted = send(master, cancel, deadline)
            elapsed = time.monotonic() - start
            if reason != stop or elapsed > LIMIT:
                raise RuntimeError(f"unexpected stop {reason} after {elapsed:.3f}s")
            if before or stop == "complete":
                if accepted != goal:
                    raise RuntimeError(f"expected {goal} bytes, got {accepted}")
            elif not goal < accepted < len(DATA):
                raise RuntimeError(f"expected a partial write beyond {goal}, got {accepted}")
            expect(child, b"C")
        # No writes or second attempts after the master closes. The child
        # can acknowledge this new signal only if closing left it alive.
        os.write(finish, b"S")
        expect(child, b"D")
        if child.wait(timeout=LIMIT) != 0:
            raise RuntimeError("reader failed")
        print(f"{stop:8} accepted={accepted} read={goal} elapsed={elapsed:.3f}s alive_after_close=yes")


if __name__ == "__main__":
    for _ in range(5):
        trial("complete", len(DATA))
        for reason in ("cancel", "deadline"):
            trial(reason, 0, before=True)
            trial(reason, 0)
            trial(reason, 64)
