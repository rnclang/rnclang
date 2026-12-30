"""Record the isolated site example. Invoke this only on a trusted checkout."""

import argparse
import errno
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import signal
import struct
import subprocess
import tempfile
import termios
import time

from film import COMMANDS, HERE, check


def terminal(command, cwd, env):
    """Record the echo and the command on a real terminal, including erases."""
    master, slave = pty.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        line = (command + "\n").encode("ascii")
        os.write(master, line)
        if os.read(slave, 1024) != line:
            raise RuntimeError("terminal input did not round trip")
        with subprocess.Popen(
            ["/bin/sh", "-ec", command], cwd=cwd, env=env, stdin=slave,
            stdout=slave, stderr=slave, start_new_session=True,
        ) as process:
            os.close(slave)
            slave = None
            try:
                raw = bytearray()
                deadline = time.monotonic() + 300
                while True:
                    left = deadline - time.monotonic()
                    if left <= 0 or not select.select([master], [], [], left)[0]:
                        raise TimeoutError(command)
                    try:
                        chunk = os.read(master, 16384)
                    except OSError as error:
                        if error.errno == errno.EIO:
                            break
                        raise
                    if not chunk:
                        break
                    raw.extend(chunk)
                    if len(raw) > 16384:
                        raise ValueError("unexpected terminal output")
                code = process.wait(timeout=10)
            except BaseException:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
                raise
            if code:
                raise RuntimeError(f"{command} exited with {code}\n{raw.decode(errors='replace')}")
            return raw.decode("ascii")
    finally:
        if slave is not None:
            os.close(slave)
        os.close(master)


def record(cli):
    if cli.name != "runcil" or not cli.is_file() or not os.access(cli, os.X_OK):
        raise ValueError("pass an executable called runcil")
    steps = []
    with tempfile.TemporaryDirectory(prefix="runcil-film-") as tmp:
        base = Path(tmp).resolve()
        work = base / "demo"
        work.mkdir()
        (base / "home").mkdir()
        (work / "site.rcl").write_bytes((HERE / "site.rcl").read_bytes())
        env = {
            "HOME": str(base / "home"), "PATH": f"{cli.parent}:/usr/bin:/bin",
            "RUNCIL_HISTORY": "off", "RUNCIL_OFFLINE": "1",
            "RUNCIL_CACHE": str(base / "cache"), "RUNCIL_LINK": "objects",
            "TERM": "xterm-256color", "NO_COLOR": "1", "LANG": "C",
        }
        for command in COMMANDS:
            raw = terminal(command, work, env)
            site = work / "site"
            pages = None
            if site.exists():
                pages = {p.name: p.read_bytes().decode("ascii") for p in sorted(site.iterdir())}
            deploy = work / "deploy"
            executable = deploy.is_file() and os.access(deploy, os.X_OK) and deploy.stat().st_size > 0
            steps.append({"tty": raw, "pages": pages, "executable": executable})
    result = {"format": 1, "steps": steps}
    check(result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runcil", type=Path, help="path to a full installation of runcil")
    parser.add_argument("output", type=Path, help="where to save the verified recording")
    args = parser.parse_args()
    tape = record(args.runcil.resolve())
    args.output.write_text(json.dumps(tape, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded and verified {len(tape['steps'])} commands.")
