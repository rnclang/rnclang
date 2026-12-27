"""Measure the existing stdin path with a child that echoes a synthetic line.

Run with python3 design/answers/telemetry.py /path/to/runcil and a native
kit and pack. The receiver listens on loopback for one run at a time.
"""

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

from visibility import HIDDEN, MARKER, check

CONTROL = "collector control"
CHILD = r'''import os
import pty
import select
import sys
import termios
import time

line = sys.stdin.buffer.readline()
if not line.endswith(b"\n"):
    sys.exit(7)
master, slave = pty.openpty()
try:
    attrs = termios.tcgetattr(slave)
    attrs[1] &= ~termios.ONLCR
    attrs[3] |= termios.ICANON
    attrs[3] &= ~termios.ECHO
    termios.tcsetattr(slave, termios.TCSANOW, attrs)
    attrs[3] |= termios.ECHO
    termios.tcsetattr(slave, termios.TCSANOW, attrs)
    os.write(master, line)
    echo = b""
    while len(echo) < len(line):
        if not select.select([master], [], [], 2)[0]:
            sys.exit(8)
        echo += os.read(master, len(line) - len(echo))
    if echo != line or os.read(slave, len(line)) != line:
        sys.exit(9)
finally:
    os.close(master)
    os.close(slave)
for part in (echo[:8], echo[8:]):
    for stream in (1, 2):
        os.write(stream, part)
    time.sleep(0.05)
sys.exit(int(sys.argv[1]))
'''


class Receiver(BaseHTTPRequestHandler):
    timeout = 3

    def log_message(self, *args):
        pass

    def do_POST(self):
        length = self.headers.get("Content-Length", "")
        size = int(length) if length.isdecimal() and len(length) <= 7 else 0
        if self.path not in ("/v1/traces", "/v1/logs") or not 0 < size <= 1_000_000:
            self.send_error(400)
            return
        self.server.requests.append((self.path, self.rfile.read(size)))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")


def collect(tool, root, private, login):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OTEL_", "TRACE", "RUNCIL_SECRET_"))
           and not k.lower().endswith("_proxy")}
    if private:
        env["RUNCIL_SECRET_answer"] = MARKER
    if login:
        env["RUNCIL_SECRET_login"] = login
    with ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as server:
        server.requests = []
        env["OTEL_EXPORTER_OTLP_ENDPOINT"] = f"http://127.0.0.1:{server.server_port}"
        env["OTEL_EXPORTER_OTLP_PROTOCOL"] = "http/json"
        cmd = [tool, "run", "main.rcl", "--verbose", "--events=json", "--otlp",
               "--history=" + str(root / "records")]
        thread = threading.Thread(target=server.serve_forever, args=(0.02,))
        thread.start()
        try:
            run = subprocess.run(cmd, cwd=root, env=env, capture_output=True, timeout=60)
        finally:
            server.shutdown()
            thread.join()
    return run, server.requests


def attribute(item, name):
    return next((a["value"]["stringValue"] for a in item.get("attributes", [])
                 if a["key"] == name), None)


def telemetry(requests, nested, status, machine):
    spans, logs = [], []
    for path, body in requests:
        data = json.loads(body)
        if path == "/v1/traces":
            for resource in data["resourceSpans"]:
                for scope in resource["scopeSpans"]:
                    spans.extend(scope["spans"])
        else:
            for resource in data["resourceLogs"]:
                for scope in resource["scopeLogs"]:
                    logs.extend(scope["logRecords"])
    execution, = [s for s in spans if attribute(s, "runcil.operation") == "exec"]
    check(attribute(execution, "runcil.status") == status, "wrong execution status")
    if machine:
        check(attribute(execution, "runcil.machine") == machine, "wrong execution machine")
    workers = [s for s in spans if attribute(s, "runcil.operation") == "worker"]
    check(len(workers) == int(nested), "wrong module count")
    if nested:
        worker, = workers
        check(attribute(worker, "runcil.module") == "worker.rcl"
              and attribute(worker, "runcil.status") == status
              and execution["parentSpanId"] == worker["spanId"]
              and execution["traceId"] == worker["traceId"], "wrong parent span")
    check(any(log["body"].get("stringValue") == CONTROL
              and log["traceId"] == execution["traceId"] for log in logs),
          "missing control message")
    streams = {}
    for log in logs:
        key = attribute(log, "log.iostream")
        if key is not None:
            check(log["spanId"] == execution["spanId"]
                  and log["traceId"] == execution["traceId"], "wrong output span")
            streams.setdefault(key, []).append(log["body"]["stringValue"])
    return streams


def trial(tool, root, private, nested, code, *, sessions="", target="", login=""):
    declaration = "secret answer: string" if private else f'param answer: string = "{MARKER}"'
    script = "/opt/echo.py" if target else "echo.py"
    step = f'exec ["python3", "-I", "{script}", "{code}"], stdin: "$answer\\n"\n'
    entry = f'{declaration}\n{sessions}\nmessage "{CONTROL}"\n'
    if target:
        entry += target + "."
    if nested:
        (root / "worker.rcl").write_text(declaration + "\n\n" + step)
        binding = "    using:\n        answer: answer" if private else "    answer: answer"
        entry = 'import "./worker.rcl"\n\n' + entry + "worker:\n" + binding + "\n"
    else:
        entry += step
    (root / "main.rcl").write_text(entry)
    if not target:
        (root / "echo.py").write_text(CHILD)
    run, requests = collect(tool, root, private, login)
    check(run.returncode == (1 if code else 0), "unexpected run status")
    report = run.stdout + run.stderr
    rows = [json.loads(line) for line in report.splitlines() if line.startswith(b"{")]
    files = list((root / "records").glob("*.jsonl"))
    check(len(files) == 1, "expected one record")
    history = files[0].read_bytes()
    records = list(map(json.loads, history.splitlines()))
    status = "failed" if code else "success"
    check(records[0]["record"] == "start" and records[-1]["record"] == "end"
          and records[-1]["status"] == status
          and records[-1]["exitStatus"] == run.returncode, "incomplete record")
    steps = [(r["operation"], r["depth"], r["status"])
             for r in records if r["record"] == "step"]
    expected_steps = [("exec", int(nested), status)]
    if nested:
        expected_steps.append(("worker", 0, status))
    check(steps == expected_steps, "wrong history steps")
    started, = [e for e in rows if e["event"] == "started" and e["operation"] == "exec"]
    start = started["args"]
    result, = [e["result"] for e in rows if e["event"] == "finished" and e["operation"] == "exec"]
    check(result["exitCode"] == code, "child did not finish the echo test")
    encoded = base64.b64encode((MARKER + "\n").encode())
    check(start["stdin"] == (HIDDEN if private else {"$bytes": encoded.decode()}), "wrong input")
    for key in ("stdout", "stderr", "text"):
        public = MARKER if key == "text" else MARKER + "\n"
        check(result[key] == (HIDDEN if private else public), "wrong " + key)
    sinks = [report, history, *(body for _, body in requests)]
    machine = None
    if target:
        opening, = [e for e in rows if e["event"] == "opening" and e["session"] == target]
        machine = opening["machine"]
        record, = [r for r in records if r.get("operation") == "exec"]
        check(machine and machine == started["machine"] == record["machine"],
              "inconsistent remote machine")
        for value in (login.encode(), base64.b64encode(login.encode())):
            check(all(value not in sink for sink in sinks), "login in a public sink")
    if private:
        for value in (MARKER[:8].encode(), MARKER[8:].encode(), encoded):
            check(all(value not in sink for sink in sinks), "private fragment in a public sink")
    events = {}
    for row in rows:
        if row["event"] == "output":
            events.setdefault(row["stream"], []).append(row["text"])
    logs = telemetry(requests, nested, status, machine)
    expected = {} if private else {key: MARKER + "\n" for key in ("stdout", "stderr")}
    for streams in (events, logs):
        check({k: "".join(v) for k, v in streams.items()} == expected, "wrong stream content")
    print(f"target={target or 'local'} private={private} nested={nested} exit={code} "
          f"events={sum(map(len, events.values()))} logs={sum(map(len, logs.values()))} passed")


if __name__ == "__main__":
    binary = Path(sys.argv[1]).resolve(strict=True)
    for args in itertools.product((False, True), (False, True), (0, 3)):
        with tempfile.TemporaryDirectory() as tmp:
            trial(binary, Path(tmp), *args)
