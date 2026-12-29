"""What still answers after closing a local controlling terminal?

Run with python3 -I design/answers/hangup.py on macOS or Linux, Python 3.11+.
The terminal carries no data. All checks use separate pipes.
"""

from contextlib import ExitStack
import fcntl
import os
import pty
from select import select
import signal
import subprocess
import sys
import termios

LIMIT = 3
PYTHON = [sys.executable, "-I", "-S", __file__]


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def expect(fd, marker):
    check(select([fd], [], [], LIMIT)[0], "no response")
    check(os.read(fd, 1) == marker, "unexpected response")


def launch(stack, args, **options):
    child = stack.enter_context(
        subprocess.Popen(PYTHON + args, stdout=subprocess.PIPE, **options)
    )
    stack.callback(child.kill)
    return child


def worker(group, gate):
    signal.alarm(8)
    signal.signal(signal.SIGHUP, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGHUP})
    actual = os.tcgetpgrp(0)
    check(actual == os.getsid(0), "wrong foreground group")
    check((actual == os.getpgrp()) == (group == "foreground"), "wrong worker group")
    os.write(1, b"R")
    check(os.read(gate, 1) == b"", "unexpected command")
    os.write(1, b"A")


def leader(stop):
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)
    check(os.getsid(0) == os.getpgrp() == os.getpid(), "no private session")
    with ExitStack() as stack:
        notice, notify = os.pipe()
        signal.signal(signal.SIGHUP, lambda *_: os.write(notify, b"H"))
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGHUP})
        wait, release = os.pipe()
        workers = {}
        for group in ("foreground", "background"):
            child = launch(
                stack, ["worker", group, str(wait)], pass_fds=(wait,),
                process_group=0 if group == "background" else None,
            )
            expect(child.stdout.fileno(), b"R")
            workers[group] = child
        os.close(wait)
        check(not select([notice], [], [], 0)[0], "early hangup")
        os.write(1, b"R")
        if stop == "group":
            os.killpg(os.getpgrp(), signal.SIGHUP)
            status = workers["foreground"].wait(timeout=LIMIT)
            check(status == -signal.SIGHUP, "foreground control did not end on hangup")
        if stop != "hold":
            expect(notice, b"H")
        os.close(release)
        for group, child in workers.items():
            status = child.wait(timeout=LIMIT)
            answer = child.stdout.read()
            if status == -signal.SIGHUP:
                check(not answer and stop != "hold", "unexpected hangup")
                check(stop != "group" or group == "foreground", "wrong group signaled")
                outcome = "hangup"
            else:
                check(status == 0 and answer == b"A", "missing worker acknowledgment")
                outcome = "answered"
            print(f"{group}={outcome}", flush=True)
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        os.close(notify)
        os.close(notice)


def trial(stop):
    with ExitStack() as stack:
        master, slave = pty.openpty()
        terminal = stack.enter_context(os.fdopen(master, "rb", buffering=0))
        with os.fdopen(slave, "rb", buffering=0):
            child = launch(stack, ["leader", stop], stdin=slave, start_new_session=True)
        expect(child.stdout.fileno(), b"R")
        if stop == "close":
            terminal.close()
        check(child.wait(timeout=LIMIT + 1) == 0, "leader failed")
        print(stop, *child.stdout.read().decode().splitlines(), "reaped")


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        worker(sys.argv[2], int(sys.argv[3]))
    elif sys.argv[1:2] == ["leader"]:
        leader(sys.argv[2])
    else:
        for mode in ("hold", "group", "close"):
            trial(mode)
