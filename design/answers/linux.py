"""One disposable Debian container. Run only through linux.sh."""

import itertools
import os
from pathlib import Path
import pty
import pwd
import runpy
import signal
import subprocess
import sys
import tempfile
import termios
import time

# Only this synthetic word goes to the terminal. The setup includes the
# prompt and bytes that a terminal could edit, expand or interpret.
SETUP = b"Color? \0\x03\x7f\r\n"
PROMPT = b"Color? "
REPLY = b"blue\n"
ROOT = Path("/opt/terminal-study")


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def record(path, event):
    with path.open("a") as log:
        print(event, file=log)


def child(path, echo):
    with open("/dev/tty", "r+b", buffering=0) as tty:
        check(os.tcgetpgrp(tty.fileno()) == os.getpgrp(), "no controlling terminal")
        attrs = termios.tcgetattr(tty)
        attrs[1] &= ~termios.ONLCR
        attrs[3] |= termios.ICANON
        attrs[3] &= ~termios.ECHO
        termios.tcsetattr(tty, termios.TCSANOW, attrs)
        if echo:
            attrs[3] |= termios.ECHO
            termios.tcsetattr(tty, termios.TCSANOW, attrs)
        record(path, "start")
        tty.write(PROMPT)
        check(tty.readline() == REPLY, "unexpected line")
        record(path, "read")
        tty.write(b"done\n")


def supervise(path, echo):
    # A pipe carries setup and acknowledgments. Only the child has a tty.
    stream = sys.stdin.buffer
    check(not stream.isatty(), "setup has a terminal")
    print("boot", flush=True)
    setup = stream.read(len(SETUP))
    if not setup:
        record(path, "aborted")
        return
    check(setup == SETUP, "setup changed")
    pid, master = pty.fork()
    if pid == 0:
        child(path, echo)
        os._exit(0)
    try:
        with os.fdopen(master, "rb", buffering=0) as output:
            check(output.read(len(PROMPT)) == PROMPT, "missing prompt")
            print("ready", flush=True)
            # The first fragment has no line feed. Only the controller
            # decides whether the rest will follow.
            for index, expected in enumerate([2, len(REPLY) - 2]):
                data = stream.read(expected)
                if len(data) != expected:
                    return
                check(os.write(master, data) == expected, "short terminal write")
                if index == 0:
                    print("partial", flush=True)
            if echo:
                check(output.readline() == REPLY, "missing echo")
            check(output.readline() == b"done\n", "unexpected terminal output")
            # Hold the confirmation so the test can cut the connection
            # after the read without racing a message from this process.
            if stream.read(1) != b"!":
                return
            print("received", flush=True)
            if stream.read(1) != b".":
                return
            record(path, "finish")
    finally:
        # Closing the master also sends a hangup to a waiting foreground job.
        _, status = os.waitpid(pid, 0)
        record(path, "reaped")
        if os.WIFEXITED(status):
            check(os.waitstatus_to_exitcode(status) == 0, "child failed")


def configure():
    # Only the container created by linux.sh has these paths and accounts.
    check(Path("/.dockerenv").exists() and os.getuid() == 0, "run linux.sh")
    ROOT.mkdir()
    Path("/run/sshd").mkdir(exist_ok=True)
    subprocess.run(["useradd", "-m", "trial"], check=True)
    for name in ("host", "client"):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", ROOT / name],
                       check=True)
    public = (ROOT / "host.pub").read_text()
    (ROOT / "known").write_text("test-server " + public)
    rule = Path("/etc/sudoers.d/terminal-study")
    rule.write_text("trial ALL=(nobody) NOPASSWD: /usr/bin/python3 -I /opt/trial.py child *\n")
    rule.chmod(0o440)
    (ROOT / "config").write_text(f"""ListenAddress 127.0.0.1
Port 2022
Port 2023
HostKey {ROOT}/host
PidFile {ROOT}/server.pid
AuthorizedKeysFile {ROOT}/client.pub
UsePAM yes
AuthenticationMethods publickey
AllowUsers trial
DisableForwarding yes
LogLevel ERROR
Match LocalPort 2023
    PermitTTY no
""")


def ssh(port, tty, command):
    return ["ssh", "-F", "/dev/null", "-tt" if tty else "-T", "-p", str(port),
            "-oBatchMode=yes", "-oIdentitiesOnly=yes", "-i", ROOT / "client",
            "-oStrictHostKeyChecking=yes", "-oHostKeyAlias=test-server",
            f"-oUserKnownHostsFile={ROOT}/known", "trial@127.0.0.1", command]


def allocation(allowed):
    result = subprocess.run(ssh(2022 if allowed else 2023, True, "tty"),
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
    if allowed:
        check(result.returncode == 0 and result.stdout.startswith(b"/dev/pts/"), "no tty")
    else:
        check(result.returncode == 255 and b"PTY allocation request failed" in result.stderr
              and not result.stdout, "unexpected terminal refusal")
    print(f"server terminal allowed={allowed} passed")


def wait_for(path, expected):
    end = time.monotonic() + 5
    while not path.exists() or path.read_text().splitlines() != expected:
        check(time.monotonic() < end, f"missing event sequence {expected}")
        time.sleep(0.02)


def trial(sudo, echo, stop):
    user = "nobody" if sudo else "trial"
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        os.chown(folder, pwd.getpwnam(user).pw_uid, -1)
        path = Path(folder) / "events"
        helper = f"/usr/bin/python3 -I /opt/trial.py child {path} {int(echo)}"
        if sudo:
            helper = "sudo -n -u nobody " + helper
        with subprocess.Popen(ssh(2022, False, helper), stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as client:
            def exchange(data, message):
                client.stdin.write(data)
                client.stdin.flush()
                check(client.stdout.readline() == message + b"\n", "bad control frame")

            exchange(b"", b"boot")
            if stop != "boot":
                exchange(SETUP, b"ready")
            if stop not in ("boot", "ready"):
                exchange(REPLY[:2], b"partial")
            if stop == "unconfirmed":
                client.stdin.write(REPLY[2:])
                client.stdin.flush()
                # Only the test can see the independent child log.
                wait_for(path, ["start", "read"])
            if stop in ("received", "finish"):
                exchange(REPLY[2:] + b"!", b"received")
            if stop == "finish":
                rest, errors = client.communicate(b".", timeout=5)
                check(client.returncode == 0, "no clean result")
            else:
                client.terminate()
                rest, errors = client.communicate(timeout=5)
                check(client.returncode != 0, "unexpected success")
            check(not rest and REPLY.strip() not in errors, "unexpected output")
        expected = [] if stop == "boot" else ["start"]
        if stop in ("unconfirmed", "received", "finish"):
            expected.append("read")
        if stop == "finish":
            expected.append("finish")
        expected.append("aborted" if stop == "boot" else "reaped")
        wait_for(path, expected)
        print(f"sudo={sudo} echo={echo} stop={stop} reads={expected.count('read')} passed")


def main():
    configure()
    with subprocess.Popen(["/usr/sbin/sshd", "-D", "-e", "-f", ROOT / "config"]) as server:
        try:
            end = time.monotonic() + 5
            while not (ROOT / "server.pid").exists():
                check(server.poll() is None and time.monotonic() < end, "server did not start")
                time.sleep(0.02)
            allocation(True)
            allocation(False)
            stops = ("finish", "boot", "ready", "partial", "unconfirmed", "received")
            for args in itertools.product((False, True), (False, True), stops):
                trial(*args)
            runpy.run_path("/opt/stalled.py")["trials"](ROOT, ssh)
        finally:
            server.terminate()


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "child":
        signal.alarm(12)
        if sys.argv[3].startswith("write-"):
            runpy.run_path("/opt/stalled.py")["supervise"](Path(sys.argv[2]), sys.argv[3])
        else:
            supervise(Path(sys.argv[2]), sys.argv[3] == "1")
    else:
        main()
