"""Send a line over SSH after a terminal prompt, then interrupt the exchange.

Run with python3 -I design/answers/late.py in an environment with Paramiko.
Both SSH endpoints belong to this test. No listener, accounts or real secrets.
"""

from contextlib import ExitStack, contextmanager
import fcntl
import os
import pty
from select import select
import signal
import socket
import subprocess
import sys
import termios
import threading
import time


SETUP = b"Line? \x00\x03\x7f\r\n"
LINE = b"synthetic-answer\n"
LIMIT = 5


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def reader(gate):
    """Only the observer can release the second read. Report it on a pipe."""
    signal.alarm(12)
    fcntl.ioctl(0, termios.TIOCSCTTY, 0)
    check(os.tcgetpgrp(0) == os.getpgrp(), "no foreground terminal")
    attrs = termios.tcgetattr(0)
    attrs[1] &= ~termios.ONLCR
    attrs[3] |= termios.ICANON
    attrs[3] &= ~termios.ECHO
    termios.tcsetattr(0, termios.TCSANOW, attrs)
    os.write(1, b"Ready? ")
    check(os.read(0, 64) == b"go\n", "bad first reply")
    attrs[3] |= termios.ECHO
    termios.tcsetattr(0, termios.TCSANOW, attrs)
    os.write(1, b"Line? ")
    if not os.read(gate, 1):
        os.write(2, b"queued" if select([0], [], [], 0)[0] else b"empty")
        return
    check(os.read(0, 64) == LINE, "bad second reply")
    os.write(2, b"read")
    check(os.read(gate, 1) == b"", "unexpected third request")


if __name__ == "__main__" and sys.argv[1:2] == ["reader"]:
    reader(int(sys.argv[2]))
    sys.exit(0)


import paramiko as ssh


class Fixture(ssh.ServerInterface):
    """The socket pair admits only our client. Never dispatch a shell."""

    def check_auth_none(self, username):
        return ssh.AUTH_SUCCESSFUL if username == "fixture" else ssh.AUTH_FAILED

    def check_channel_request(self, kind, chanid):
        if kind == "session" and chanid == 0:
            return ssh.OPEN_SUCCEEDED
        return ssh.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_exec_request(self, channel, command):
        return command == b"fixture"


@contextmanager
def connection(key):
    left, right = socket.socketpair()
    with ssh.Transport(left) as client, ssh.Transport(right) as server:
        server.add_server_key(key)
        server.start_server(event=threading.Event(), server=Fixture())
        client.start_client(timeout=LIMIT)
        check(client.get_remote_server_key() == key, "wrong host")
        client.auth_none("fixture")
        channel = client.open_session(timeout=LIMIT)
        peer = server.accept(timeout=LIMIT)
        check(peer is not None, "missing session")
        channel.settimeout(LIMIT)
        peer.settimeout(LIMIT)
        channel.exec_command("fixture")
        yield client, channel, peer


def expect(read, data):
    """Accumulate short reads. No terminal data goes to an error message."""
    seen = b""
    while len(seen) < len(data):
        part = read(len(data) - len(seen))
        check(part, "early end of stream")
        seen += part
    check(seen == data, "unexpected bytes")
    return seen


def from_fd(fd):
    def read(size):
        check(select([fd], [], [], LIMIT)[0], "no response from reader")
        return os.read(fd, size)
    return read


def transfer(client, channel, peer, stop):
    """Test a stall after a known prefix, before the line reaches the terminal."""
    channel.sendall(LINE[:2])
    frame = expect(peer.recv, LINE[:2])
    deadline = time.monotonic() + (0.25 if stop == "deadline" else LIMIT)
    if stop == "cancel":
        channel.shutdown_write()
    elif stop == "partial":
        client.close()
    elif stop != "deadline":
        channel.sendall(LINE[2:])

    while len(frame) < len(LINE):
        left = deadline - time.monotonic()
        if left <= 0:
            return "deadline", frame
        peer.settimeout(left)
        try:
            part = peer.recv(len(LINE) - len(frame))
        except TimeoutError:
            check(time.monotonic() >= deadline, "premature timeout")
            return "deadline", frame
        if not part:
            return "eof", frame
        frame += part
    return "complete", frame


def exchange(link, terminal, gate, witness, stop, private):
    client, channel, peer = link
    expect(from_fd(terminal), b"Ready? ")
    check(os.write(terminal, b"go\n") == 3, "short first answer")
    expect(from_fd(terminal), b"Line? ")
    peer.sendall(b"ready")
    expect(channel.recv, b"ready")

    reason, frame = transfer(client, channel, peer, stop)
    expected = {"partial": "eof", "cancel": "eof", "deadline": "deadline"}
    check(reason == expected.get(stop, "complete"), "unexpected transfer result")
    if reason != "complete":
        check(frame == LINE[:2], "wrong partial line")
        check(not select([terminal], [], [], 0)[0], "echo of an incomplete answer")
        if stop != "partial":
            peer.close()
    else:
        check(os.write(terminal, frame) == len(frame), "short terminal write")
        echo = expect(from_fd(terminal), LINE)
        # The echo is complete. The reader is still waiting at the gate.
        check(not select([witness], [], [], 0)[0], "read before release")
        if stop in ("discard", "late"):
            client.close()
            check(peer.recv(1) == b"", "missing disconnect")
        if stop != "discard":
            os.write(gate, b"R")
            check(select([witness], [], [], LIMIT)[0], "missing reader signal")
        if stop == "unconfirmed":
            client.close()
            check(peer.recv(1) == b"", "missing disconnect after read")
    if stop == "complete":
        if not private:
            for part in (echo[:8], echo[8:]):
                peer.sendall(part)
                peer.sendall_stderr(part)
        peer.send_exit_status(0)
        peer.close()
        if not private:
            expect(channel.recv, LINE)
            expect(channel.recv_stderr, LINE)
    check(channel.recv(1) == channel.recv_stderr(1) == b"", "unexpected public bytes")
    status = channel.recv_exit_status()
    check(status == (0 if stop == "complete" else -1), "unexpected exit status")


def trial(key, stop, private):
    with connection(key) as link, ExitStack() as stack:
        _, channel, peer = link
        channel.sendall(SETUP)
        expect(peer.recv, SETUP)
        master, slave = pty.openpty()
        stack.callback(os.close, master)
        wait, release = os.pipe()
        gate = stack.enter_context(os.fdopen(release, "wb", buffering=0))
        with os.fdopen(slave, "rb", buffering=0), os.fdopen(wait, "rb", buffering=0):
            child = subprocess.Popen(
                [sys.executable, "-I", "-S", __file__, "reader", str(wait)],
                stdin=slave, stdout=slave, stderr=subprocess.PIPE,
                start_new_session=True, pass_fds=(wait,),
            )
        stack.enter_context(child)
        stack.callback(child.kill)
        exchange(link, master, release, child.stderr.fileno(), stop, private)
        gate.close()
        check(child.wait(timeout=LIMIT) == 0, "reader failed")
        observed = child.stderr.read()
        expected = b"empty" if stop in ("partial", "cancel", "deadline") else b"read"
        check(observed == (b"queued" if stop == "discard" else expected), "wrong reader report")
        print(f"stop={stop} private={private} reader={observed.decode()} reaped")


def expired(signum, frame):
    raise RuntimeError("trial exceeded its time limit")


if __name__ == "__main__":
    signal.signal(signal.SIGALRM, expired)
    host_key = ssh.RSAKey.generate(2048)
    for mode in ("partial", "cancel", "deadline", "discard", "late", "unconfirmed", "complete"):
        for hidden in (False, True):
            signal.alarm(15)
            try:
                trial(host_key, mode, hidden)
            finally:
                signal.alarm(0)
