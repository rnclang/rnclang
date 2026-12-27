"""Stop our loopback connection after the fixture records one input line.

Usage: python3 design/answers/interrupted.py /path/to/runcil CONTEXT
"""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from queue import Queue
import socket
import subprocess
import sys
import tempfile

from ssh_visibility import SESSIONS, configure, container, relay
from telemetry import HIDDEN, MARKER, check, collect

# The fixture recognizes a fixed test word and records one byte per read.
LINE = (MARKER + "\n").encode()
READER = f'''from pathlib import Path
import sys
import time

folder = Path(sys.argv[1])
mode = sys.argv[2]
if sys.stdin.buffer.readline() != {LINE!r}:
    sys.exit(7)
guard = folder / "guard"
if mode == "created":
    guard.touch()
if mode == "removed":
    guard.unlink()
reads = folder / "reads"
with reads.open("ab", buffering=0) as log:
    log.write(b"x")
if reads.stat().st_size == 1:
    time.sleep(20)
    sys.exit(8)
'''

# Only the "created" and "removed" cases change the path before the cut.
CASES = (
    ("plain", "", False),
    ("readonly", "readOnly: true", True),
    ("creating", 'creates: "{folder}/guard"', True),
    ("created", 'creates: "{folder}/guard"', False),
    ("removing", 'removes: "{folder}/guard"', True),
    ("removed", 'removes: "{folder}/guard"', False),
)


def interrupt(tool, command, root, login, host_key, mode, option, repeat):
    folder = "/home/trial/" + mode
    subprocess.run(command + ["install", "-d", "-o", "trial", folder], check=True, timeout=15)
    if mode in ("removing", "removed"):
        subprocess.run(command + ["touch", folder + "/guard"], check=True, timeout=15)
    connections = Queue()
    with relay(command, connections) as port, ThreadPoolExecutor(max_workers=1) as pool:
        (root / "known").write_bytes(f"[127.0.0.1]:{port} ".encode() + host_key + b"\n")
        source = "secret answer: string\n" + SESSIONS.format(port=port)
        source += f'''
server.exec ["python3", "-I", "/opt/read.py", "{folder}", "{mode}"]:
    stdin: "$answer\\n"
'''
        if option:
            source += "    " + option.format(folder=folder) + "\n"
        (root / "main.rcl").write_text(source)
        future = pool.submit(collect, tool, root, True, login)
        first = connections.get(timeout=15)
        subprocess.run(command + ["timeout", "12", "sh", "-c",
                                   'until test -s "$1/reads"; do sleep 0.02; done', "sh", folder],
                       check=True, timeout=15)
        first.shutdown(socket.SHUT_RDWR)
        run, requests = future.result(timeout=60)

    counts = subprocess.check_output(command + ["cat", folder + "/reads"], timeout=15)
    report = run.stdout + run.stderr
    records, = (root / "records").glob("*.jsonl")
    for value in (MARKER[:8].encode(), MARKER[8:].encode(), login.encode()):
        for sink in [report, records.read_bytes(), *(body for _, body in requests)]:
            check(value not in sink, "unexpected private input")
    rows = [json.loads(row) for row in report.splitlines() if row.startswith(b"{")]
    starts = [e for e in rows if e["event"] == "started" and e["operation"] == "exec"]
    check(len(starts) == len(counts) and all(e["args"]["stdin"] == HIDDEN for e in starts),
          "wrong number of starts or visible input")
    result, = [e["result"] for e in rows if e["event"] == "finished" and e["operation"] == "exec"]
    print(f"{mode} reads={len(counts)} attempts={result['attempts']} "
          f"status={result['status']} outcome={result['outcome']}", flush=True)
    check(counts == (b"xx" if repeat else b"x"), "wrong number of complete reads")
    check(result["attempts"] == len(counts), "attempt count differs from reads")
    check(result["stdout"] == HIDDEN and result["stderr"] == HIDDEN, "public output")
    if repeat:
        check(run.returncode == 0 and result["status"] == "success" and result["outcome"] == "completed"
              and result["exitCode"] == 0, "missing second result")
    else:
        check(run.returncode == 1 and result["status"] == "failed" and result["outcome"] == "unknown"
              and result["error"]["code"] == "RCL5304", "missing unknown outcome")


def run(tool, command):
    login, host_key = configure(command)
    subprocess.run(command + ["sh", "-c", "cat >/opt/read.py"], input=READER.encode(),
                   check=True, timeout=15)
    for case in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            interrupt(tool, command, Path(tmp), login, host_key, *case)


if __name__ == "__main__":
    executable = Path(sys.argv[1]).resolve(strict=True)
    with container(sys.argv[2]) as cmd:
        run(executable, cmd)
