"""Run telemetry.py over real Runcil SSH and sudo sessions in one container.

Usage: python3 design/answers/ssh_visibility.py /path/to/runcil CONTEXT
Pass --live as a final argument to check live_child.py.
The Docker daemon may be remote. No host paths or ports are shared.
"""

from contextlib import contextmanager
import itertools
from pathlib import Path
import secrets
from socketserver import BaseRequestHandler, ThreadingTCPServer
import subprocess
import sys
import tempfile
import threading

from telemetry import CHILD, check, trial


SETUP = r"""set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq </dev/null
apt-get install -y -qq --no-install-recommends openssh-server sudo python3 netcat-openbsd </dev/null >/dev/null
install -d -o root -g root -m 0755 /run/sshd
useradd -m -s /bin/sh trial
chpasswd
echo 'Defaults:trial timestamp_timeout=0
trial ALL=(nobody) PASSWD: ALL' >/etc/sudoers.d/trial
chmod 440 /etc/sudoers.d/trial
cat >/opt/server.conf <<'EOF'
ListenAddress 127.0.0.1
Port 2022
HostKey /etc/ssh/ssh_host_ed25519_key
AllowUsers trial
AuthenticationMethods password
PasswordAuthentication yes
PermitTTY no
DisableForwarding yes
LogLevel ERROR
EOF
/usr/sbin/sshd -f /opt/server.conf
cat /etc/ssh/ssh_host_ed25519_key.pub
"""

SESSIONS = """secret login: string

sessions:
    server: ssh:
        host: "127.0.0.1"
        port: {port}
        user: "trial"
        knownHosts: "known"
        password: login
"""

SUDO = """    switched: sudo:
        via: server
        user: "nobody"
        password: login
"""


@contextmanager
def container(context):
    docker = ["docker", "--context", context]
    cid = subprocess.check_output(docker + ["run", "--rm", "--init", "-d", "debian:12",
                                            "sleep", "600"], text=True).strip()
    try:
        yield docker + ["exec", "-i", cid]
    finally:
        subprocess.run(docker + ["stop", "-t", "1", cid], check=True, stdout=subprocess.DEVNULL)


@contextmanager
def relay(command, connections=None):
    # The SSH server listens only inside the container. Bridge the byte stream
    # to its loopback socket with Docker so no port on the daemon is published.
    class Bridge(BaseRequestHandler):
        def handle(self):
            if connections is not None:
                connections.put(self.request)
            subprocess.run(command + ["nc", "-N", "127.0.0.1", "2022"],
                           stdin=self.request, stdout=self.request, timeout=70)

    with ThreadingTCPServer(("127.0.0.1", 0), Bridge) as listener:
        thread = threading.Thread(target=listener.serve_forever)
        thread.start()
        try:
            yield listener.server_address[1]
        finally:
            listener.shutdown()
            thread.join()


def check_storage(command):
    paths = subprocess.check_output(command + ["find", "/tmp", "/var/tmp", "/dev/shm",
                                               "-mindepth", "1", "-print", "-quit"], timeout=15)
    check(not paths, "unexpected file in a temporary directory")


def configure(command):
    login = secrets.token_hex(24)
    public = subprocess.check_output(command + ["sh", "-c", SETUP],
                                     input=f"trial:{login}\n".encode(), timeout=180)
    host_key = b" ".join(public.split()[:2])
    check(host_key.startswith(b"ssh-ed25519 "), "missing host key")
    subprocess.run(command + ["dpkg-query", "-W", "openssh-server", "python3", "sudo"],
                   check=True, timeout=15)
    control = subprocess.run(command + ["runuser", "-u", "trial", "--", "sudo", "-n",
                                        "-u", "nobody", "true"], capture_output=True, timeout=15)
    check(control.returncode != 0 and b"a password is required" in control.stderr,
          "expected sudo to require a password")
    check_storage(command)
    return login, host_key


STAGES = b"first prompt\nsecond prompt\nafter echo\nafter output\n"


def witness(command):
    log = subprocess.check_output(command + ["cat", "/opt/witness/stages"], timeout=15)
    check(log == STAGES, "wrong or unexpected helper log")
    subprocess.run(command + ["rm", "/opt/witness/stages"], check=True, timeout=15)


def run(tool, command, live=False):
    login, host_key = configure(command)
    with relay(command) as port:
        for switched in (False, True):
            target = "switched" if switched else "server"
            user = "nobody" if switched else "trial"
            if live:
                subprocess.run(command + ["install", "-d", "-m", "700", "-o", user, "/opt/witness"],
                               check=True, timeout=15)
                child = Path(__file__).with_name("live_child.py").read_text()
            else:
                child = f"""import os, pwd
if os.isatty(0) or pwd.getpwuid(os.geteuid()).pw_name != "{user}":
    raise SystemExit(10)
""" + CHILD
            subprocess.run(command + ["sh", "-c", "cat >/opt/echo.py"],
                           input=child.encode(), check=True, timeout=15)
            sessions = SESSIONS.format(port=port) + (SUDO if switched else "")
            for args in itertools.product((False, True), (False, True), (0, 3)):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    (root / "known").write_bytes(f"[127.0.0.1]:{port} ".encode() + host_key + b"\n")
                    trial(tool, root, *args, sessions=sessions, target=target, login=login)
                if live:
                    witness(command)
                check_storage(command)
    print("All 16 runs passed with empty temporary directories.")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[3:] not in ([], ["--live"]):
        raise SystemExit("usage: ssh_visibility.py TOOL CONTEXT [--live]")
    executable = Path(sys.argv[1]).resolve(strict=True)
    with container(sys.argv[2]) as cmd:
        run(executable, cmd, live=bool(sys.argv[3:]))
