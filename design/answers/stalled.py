"""One write to a child terminal behind the loopback server of linux.sh."""

import os
from pathlib import Path
import pty
import pwd
from select import select
import signal
import subprocess
import tempfile
import time
import tty

DATA = b"blue" * 65536
LIMIT = 3


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def reader(witness, goal):
    # Both processes have the same controlling terminal and foreground
    # group. Each holds the witness pipe open until it exits.
    signal.signal(signal.SIGHUP, signal.SIG_DFL)
    signal.alarm(6)
    check(os.tcgetpgrp(0) == os.getpgrp(), "no foreground group")
    tty.setraw(0)
    if os.fork() == 0:
        signal.alarm(6)
        os.write(witness, b"D")
        signal.pause()
        os._exit(3)
    os.write(witness, b"R")
    seen = bytearray()
    while len(seen) < goal:
        part = os.read(0, min(4096, goal - len(seen)))
        check(part, "early end of input")
        seen.extend(part)
    check(seen == DATA[:goal], "wrong terminal bytes")
    os.write(witness, b"C")
    signal.pause()
    os._exit(4)


def receive(fd):
    check(select([fd], [], [], LIMIT)[0], "no witness")
    return os.read(fd, 1)


def write(master, witness, goal):
    # A full conversation would have to bound the SSH transfer too.
    # This experiment starts the timer with one reply in the helper.
    os.set_blocking(master, False)
    stop_at = time.monotonic() + LIMIT
    total = 0
    blocked = False
    while total < len(DATA):
        left = stop_at - time.monotonic()
        check(left > 0 or blocked, "writer took too long")
        ready, writable, _ = select([0], [master], [], max(0, left))
        if ready:
            reason = {b"!": "cancel", b"": "disconnect"}[os.read(0, 1)]
            return reason, total
        if not writable or time.monotonic() >= stop_at:
            check(blocked, "timeout before the queue filled")
            return "deadline", total
        try:
            n = os.write(master, DATA[total:])
        except BlockingIOError:
            continue
        check(n > 0, "no progress")
        total += n
        if not blocked and goal < total and not select([], [master], [], 0)[1]:
            if goal:
                check(receive(witness) == b"C", "missing read confirmation")
            print("blocked", flush=True)
            blocked = True
            stop_at = time.monotonic() + 0.5
    check(goal == total and receive(witness) == b"C", "unexpected full write")
    return "complete", total


def supervise(path, mode):
    # Read the entire public frame without buffering a later stop byte.
    goal = int(mode.split("-")[1])
    with os.fdopen(0, "rb", closefd=False) as stream:
        check(stream.read(len(DATA)) == DATA, "incomplete SSH frame")
    witness, events = os.pipe()
    pid, master = pty.fork()
    if pid == 0:
        os.close(witness)
        reader(events, goal)
    os.close(events)
    try:
        # The reader can report completion immediately for a zero-byte goal.
        expected = b"DR" if goal else b"CDR"
        check(b"".join(sorted(receive(witness) for _ in expected)) == expected,
              "missing reader or descendant")
        reason, count = write(master, witness, goal)
    finally:
        os.close(master)
    check(receive(witness) == b"", "a witness remained open")
    os.close(witness)
    _, status = os.waitpid(pid, 0)
    check(os.waitstatus_to_exitcode(status) == -signal.SIGHUP, "unexpected child exit")
    path.write_text(f"{reason} {count} {goal} closed\n")


def trials(root, ssh):
    for sudo in (False, True):
        for stop in ("complete", "cancel", "deadline", "disconnect"):
            for goal in ([len(DATA)] if stop == "complete" else [0, 4096]):
                with tempfile.TemporaryDirectory(dir=root) as folder:
                    os.chown(folder, pwd.getpwnam("nobody" if sudo else "trial").pw_uid, -1)
                    path = Path(folder) / "result"
                    helper = f"/usr/bin/python3 -I /opt/trial.py child {path} write-{goal}"
                    if sudo:
                        helper = "sudo -n -u nobody " + helper
                    with subprocess.Popen(ssh(2022, False, helper), stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as client:
                        client.stdin.write(DATA)
                        client.stdin.flush()
                        if stop != "complete":
                            check(client.stdout.readline() == b"blocked\n", "no stall")
                        start = time.monotonic()
                        if stop == "cancel":
                            client.stdin.write(b"!")
                            client.stdin.flush()
                        if stop == "disconnect":
                            client.terminate()
                        else:
                            check(client.wait(timeout=LIMIT) == 0, "helper failed")
                        out, err = client.communicate(timeout=LIMIT)
                        check((client.returncode != 0) == (stop == "disconnect"), "wrong status")
                        check(not out and b"blue" not in err, "terminal data on control channel")
                    while not path.exists() or not path.read_text().endswith("\n"):
                        check(time.monotonic() - start < LIMIT, "missing cleanup")
                        time.sleep(0.01)
                    reason, count, read, closed = path.read_text().split()
                    check((reason, int(read), closed) == (stop, goal, "closed"), "unexpected result")
                    accepted = int(count)
                    if stop == "complete":
                        check(accepted == goal, "short control")
                    else:
                        check(goal < accepted < len(DATA), "expected a partial write")
                    elapsed = time.monotonic() - start
                    check(elapsed < LIMIT, "late cleanup")
                    print(f"sudo={sudo} stop={stop} accepted={accepted} read={goal} "
                          f"cleanup={elapsed:.3f}s closed")
