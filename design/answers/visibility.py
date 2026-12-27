"""Check the existing process output rules with a synthetic value.

Run with python3 design/answers/visibility.py /path/to/runcil and a native
kit and pack. No scenario uses the proposed argument.
"""

import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

MARKER = "fixture-violet-73"
HIDDEN = {"$redacted": True}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def trial(tool, root, private, code, events):
    declaration = "secret answer: string" if private else f'param answer: string = "{MARKER}"'
    source = f'''{declaration}

exec ["sh", "-c", 'read -r word || exit 7; echo "$word"; echo "$word" >&2; exit {code}'], stdin: "$answer\\n"
'''
    (root / "main.rcl").write_text(source)
    cmd = [tool, "run", "main.rcl", "--verbose", "--history=" + str(root / "records")]
    if events:
        cmd.append("--events=json")
    env = os.environ.copy()
    if private:
        env["RUNCIL_SECRET_answer"] = MARKER
    run = subprocess.run(cmd, cwd=root, env=env, capture_output=True, timeout=60)
    check(run.returncode == (1 if code else 0), "unexpected exit status")
    report = run.stdout + run.stderr
    records = list((root / "records").glob("*.jsonl"))
    check(len(records) == 1, "expected one record")
    history = records[0].read_bytes()
    check(json.loads(history.splitlines()[-1])["record"] == "end", "incomplete record")
    encoded = base64.b64encode((MARKER + "\n").encode())
    if private:
        for value in (MARKER.encode(), encoded):
            check(value not in report + history, "private marker in a public sink")
    else:
        check(MARKER.encode() in report, "public control produced no output")
    if events:
        rows = [json.loads(line) for line in report.splitlines() if line.startswith(b"{")]
        start, = [e["args"] for e in rows if e["event"] == "started"]
        result, = [e["result"] for e in rows if e["event"] == "finished"]
        check(result["exitCode"] == code, "child did not read the line")
        check(start["stdin"] == (HIDDEN if private else {"$bytes": encoded.decode()}), "wrong input")
        for key in ("stdout", "stderr", "text"):
            public = MARKER if key == "text" else MARKER + "\n"
            check(result[key] == (HIDDEN if private else public), "wrong " + key)
        streams = {}
        for event in rows:
            if event["event"] == "output":
                streams.setdefault(event["stream"], []).append(event["text"])
        expected = {} if private else {key: MARKER + "\n" for key in ("stdout", "stderr")}
        check({key: "".join(parts) for key, parts in streams.items()} == expected,
              "wrong output events")


if __name__ == "__main__":
    binary = Path(sys.argv[1]).resolve(strict=True)
    for private in (False, True):
        for code in (0, 3):
            for events in (False, True):
                with tempfile.TemporaryDirectory() as tmp:
                    trial(binary, Path(tmp), private, code, events)
                print(f"private={private} exit={code} events={events} passed")
