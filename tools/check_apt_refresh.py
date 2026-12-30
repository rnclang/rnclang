"""Exercise the actual APT transaction with a private root and a stand-in client."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "std/apt/index-time.rcl"
PREFIX = b"runcil:apt.refresh:1 "
PENDING = PREFIX + b"pending\n"
CLIENT = """#!/bin/sh
set -eu
[ "$*" = "update -o DPkg::Lock::Timeout=300 --error-on=any" ] || exit 75
[ "$LC_ALL:$DEBIAN_FRONTEND" = C:noninteractive ] || exit 76
[ "$(cat "$ROOT/runcil-refresh")" = 'runcil:apt.refresh:1 pending' ] || exit 77
# The transaction must hold the directory lock even while APT runs.
if flock -n "$ROOT" true; then exit 78; fi
echo update >>"$ROOT/calls"
case "$TEST" in
    new) echo package >"$ROOT/lists/mirror_Packages.xz" ;;
    fail) touch "$ROOT/lists"; exit 100 ;;
    foreign) echo unrelated >"$ROOT/runcil-refresh" ;;
    replaced) echo 'runcil:apt.refresh:1 pending' >"$ROOT/other"
              chmod 600 "$ROOT/other"; mv "$ROOT/other" "$ROOT/runcil-refresh" ;;
    same) ;;
    *) exit 79 ;;
esac
"""


@unittest.skipUnless(sys.platform == "linux", "the APT transaction targets Linux")
class Refresh(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.lists = self.root / "lists"
        self.lists.mkdir()
        self.index = self.lists / "mirror_Packages.lz4"
        (self.root / "periodic").mkdir()
        self.stamp = self.root / "periodic/update-success-stamp"
        self.record = self.root / "runcil-refresh"
        self.calls = self.root / "calls"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for tool in "flock date sed find stat grep mktemp mv rm sort true cat touch chmod".split():
            (self.bin / tool).symlink_to(shutil.which(tool))
        client = self.bin / "apt-get"
        client.write_text(CLIENT)
        client.chmod(0o700)
        literal = SOURCE.read_text().split("    script: |\n", 1)[1].split("\nexec ", 1)[0]
        self.assertEqual(literal.count("root=/var/lib/apt\n"), 1)
        self.script = textwrap.dedent(literal).replace("root=/var/lib/apt\n", "root=$ROOT\n")
        self.assertNotIn("/var/lib/apt", self.script)

    def invoke(self, action="inspect", *, cutoff="", effect="same", status=0, mask=-1):
        result = subprocess.run(
            ["/bin/sh", "-s", "--", action, cutoff],
            input=self.script, cwd=self.root, text=True, capture_output=True, timeout=5,
            umask=mask,
            env={"ROOT": str(self.root), "PATH": str(self.bin), "TEST": effect,
                 "LC_ALL": "C", "DEBIAN_FRONTEND": "noninteractive"},
        )
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertFalse(list(self.root.glob(".runcil-refresh.*")))
        return result.stdout

    def save(self, body):
        self.record.write_bytes(body)
        self.record.chmod(0o600)

    def test_empty_lists_override_the_stamp_and_record(self):
        self.stamp.touch()
        self.save(PREFIX + b"2024-02-29T04:05:06.001Z\n")
        (self.lists / "lock").touch()
        (self.lists / "mirror_InRelease").touch()
        (self.lists / "mirror_Packages.bak").touch()
        (self.lists / "partial").mkdir()
        (self.lists / "partial/mirror_Packages").touch()
        self.index.symlink_to(self.stamp)
        self.assertEqual(self.invoke(), "\n")
        self.assertFalse(self.calls.exists())
        self.assertEqual(self.invoke("update", effect="new"), "changed\n")
        self.assertTrue(self.invoke().strip())
        self.assertEqual(self.record.stat().st_mode & 0o7777, 0o600)

    def test_no_index_after_an_update(self):
        self.invoke("update", status=42)
        self.assertEqual(self.record.read_bytes(), PENDING)

    def test_invalid_records_never_reach_the_client(self):
        self.index.touch()
        for value in (b"", b"pending", b"pending\n\n", b"pen\0ding\n", b"x" * 65,
                      b"0000-01-01T00:00:00Z\n", b"2026-02-31T00:00:00Z\n",
                      b"2025-02-29T00:00:00Z\n", b"2026-03-01T25:00:00Z\n",
                      b"2026-03-01T00:00:60Z\n", b"2026-03-01T00:00:00.99Z\nmore\n"):
            with self.subTest(value=value):
                body = PREFIX + value
                self.save(body)
                for action in ("inspect", "update"):
                    self.invoke(action, status=42)
                    self.assertEqual(self.record.read_bytes(), body)
        self.assertFalse(self.calls.exists())

    def test_wrong_kind_or_mode(self):
        for path in (self.stamp, self.record, self.lists):
            if path == self.lists:
                path.rmdir()
            path.symlink_to(self.root / "absent")
            self.invoke("update", status=42)
            self.assertTrue(path.is_symlink())
            path.unlink()
        self.lists.mkdir()
        self.save(PENDING)
        self.record.chmod(0o644)
        self.invoke("update", status=42)
        self.record.chmod(0o600)
        os.link(self.record, self.root / "other")
        self.invoke("update", status=42)
        self.assertFalse(self.calls.exists())

    def test_intervening_writer_has_precedence(self):
        self.index.touch()
        for effect in ("foreign", "replaced"):
            with self.subTest(effect=effect):
                self.save(PENDING)
                self.invoke("update", effect=effect, status=42)
                expected = PENDING if effect == "replaced" else b"unrelated\n"
                self.assertEqual(self.record.read_bytes(), expected)

    def test_only_the_record_uses_the_private_mask(self):
        self.index.touch()
        for mask in (0o000, 0o022, 0o027):
            for effect, status in (("fail", 100), ("same", 0)):
                with self.subTest(mask=mask, effect=effect):
                    self.calls.unlink(missing_ok=True)
                    self.invoke("update", effect=effect, status=status, mask=mask)
                    self.assertEqual(self.record.stat().st_mode & 0o777, 0o600)
                    self.assertEqual(self.calls.stat().st_mode & 0o777, 0o666 & ~mask)
                    self.assertEqual(self.record.read_bytes() == PENDING, effect == "fail")

    def test_partial_transfer_is_retried_and_success_is_reusable(self):
        self.index.touch()
        self.invoke("update", effect="fail", status=100)
        self.assertEqual(self.record.read_bytes(), PENDING)
        self.assertEqual(self.invoke(), "\n")
        cutoff = "2001-01-01T00:00:00Z"
        self.assertEqual(self.invoke("update", cutoff=cutoff), "same\n")
        self.assertNotEqual(self.record.read_bytes(), PENDING)
        self.assertTrue(self.invoke().strip())
        first = self.record.stat().st_ino
        self.assertEqual(self.invoke("update", cutoff=cutoff), "same\n")
        self.assertEqual(self.calls.read_text(), "update\nupdate\n")
        self.assertEqual(self.record.stat().st_ino, first)

    def test_a_replaced_index_uses_its_own_time(self):
        (self.lists / "mirror_Sources.gz").touch()
        os.utime(self.lists, (0, 0))
        self.assertEqual(self.invoke(), "1970-01-01T00:00:00Z\n")
        self.assertEqual(self.invoke("update"), "same\n")
        self.assertNotEqual(self.invoke(), "1970-01-01T00:00:00Z\n")
        self.stamp.touch()
        os.utime(self.stamp, ns=(1, 1))
        self.assertEqual(self.invoke(), "1970-01-01T00:00:00.000000001Z\n")
        self.assertEqual(self.invoke("update", cutoff="1970-01-01T00:00:00.000000001Z"), "same\n")
        self.assertEqual(self.calls.read_text(), "update\n")
        self.assertEqual(self.invoke("update", cutoff="1970-01-01T00:00:00.000000002Z"), "same\n")
        self.assertEqual(self.calls.read_text(), "update\nupdate\n")


if __name__ == "__main__":
    unittest.main()
