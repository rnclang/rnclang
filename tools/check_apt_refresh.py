"""Exercise the APT transaction with a stand-in and a private file archive."""

from email.utils import formatdate
import hashlib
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
UNCACHED = PREFIX + b"uncached\n"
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
    change) echo more >>"$ROOT/lists/mirror_Packages.lz4" ;;
    link) ln -s "$ROOT/archive" "$ROOT/lists/local_Sources.gz" ;;
    relink) ln -sfn "$ROOT/next" "$ROOT/lists/local_Sources.gz" ;;
    remove) rm -f "$ROOT/lists/local_Sources.gz" "$ROOT/lists/mirror_Packages.lz4" ;;
    unrelated) touch "$ROOT/lists/mirror_Release" "$ROOT/periodic/update-success-stamp" ;;
    replace) mv "$ROOT/lists" "$ROOT/old"; ln -s "$ROOT/old" "$ROOT/lists" ;;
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
        for tool in "flock date sed find stat grep mktemp mv rm sort true cat touch chmod ln".split():
            (self.bin / tool).symlink_to(shutil.which(tool))
        client = self.bin / "apt-get"
        client.write_text(CLIENT)
        client.chmod(0o700)
        literal = SOURCE.read_text().split("    script: |\n", 1)[1].split("\nexec ", 1)[0]
        self.assertEqual(literal.count("root=/var/lib/apt\n"), 1)
        self.script = textwrap.dedent(literal).replace("root=/var/lib/apt\n", "root=$ROOT\n")
        self.assertNotIn("/var/lib/apt", self.script)
        self.env = {"ROOT": str(self.root), "PATH": str(self.bin),
                    "LC_ALL": "C", "DEBIAN_FRONTEND": "noninteractive"}

    def invoke(self, action="inspect", *, cutoff="", effect="same", status=0, mask=-1):
        result = subprocess.run(
            ["/bin/sh", "-s", "--", action, cutoff],
            input=self.script, cwd=self.root, text=True, capture_output=True, timeout=5,
            umask=mask, env=dict(self.env, TEST=effect),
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
        self.assertEqual(self.invoke(), "\n")
        self.assertFalse(self.calls.exists())
        self.assertEqual(self.invoke("update", effect="new"), "changed\n")
        self.assertTrue(self.invoke().strip())
        self.assertEqual(self.record.stat().st_mode & 0o7777, 0o600)

    def test_absent_or_empty_lists_never_skip_an_update(self):
        self.stamp.touch()
        self.lists.rmdir()
        for state in ("absent", "empty"):
            with self.subTest(state=state):
                if state == "empty":
                    self.lists.mkdir()
                self.assertEqual(self.invoke("update", cutoff="2001-01-01T00:00:00Z"), "same\n")
                self.assertEqual(self.record.read_bytes(), UNCACHED)
                self.assertEqual(self.invoke(), "\n")
        self.assertEqual(self.calls.read_text(), "update\nupdate\n")

    def test_links_are_counted_but_never_followed_or_reused(self):
        # A regular list and a recent stamp cannot make a mixed index reusable.
        self.index.touch()
        self.stamp.touch()
        self.assertEqual(self.invoke("update", effect="link"), "changed\n")
        self.assertEqual(self.record.read_bytes(), UNCACHED)
        self.assertEqual(self.invoke(), "\n")
        cutoff = "2001-01-01T00:00:00Z"
        # Neither the target nor a release description is a list entry.
        (self.root / "archive").write_text("new target")
        self.assertEqual(self.invoke("update", cutoff=cutoff, effect="unrelated"), "same\n")
        self.assertEqual(self.invoke("update", cutoff=cutoff, effect="relink"), "changed\n")
        self.index.unlink()
        self.assertEqual(self.invoke("update", cutoff=cutoff), "same\n")
        self.assertEqual(self.invoke(), "\n")
        self.assertEqual(self.invoke("update", cutoff=cutoff, effect="remove"), "changed\n")
        self.assertEqual(self.record.read_bytes(), UNCACHED)
        self.assertEqual(self.calls.read_text(), "update\n" * 5)

    def test_list_changes_are_independent_of_the_success_stamp(self):
        self.index.touch()
        self.stamp.touch()
        self.assertEqual(self.invoke("update", effect="unrelated"), "same\n")
        self.assertEqual(self.invoke("update", effect="change"), "changed\n")
        self.assertEqual(self.invoke("update", effect="new"), "changed\n")
        self.assertEqual(self.invoke("update", effect="remove"), "changed\n")
        self.assertTrue(self.invoke().strip())
        (self.lists / "mirror_Packages.xz").unlink()
        self.index.touch()
        self.assertEqual(self.invoke("update", effect="remove"), "changed\n")
        self.assertEqual(self.record.read_bytes(), UNCACHED)
        self.assertEqual(self.invoke("update", effect="new"), "changed\n")
        self.assertTrue(self.invoke().strip())

    def test_invalid_lists_after_an_update_still_fail(self):
        self.invoke("update", effect="replace", status=42)
        self.assertEqual(self.record.read_bytes(), PENDING)

    @unittest.skipUnless(shutil.which("apt-get"), "needs the APT client")
    def test_file_archive_and_removal_of_the_last_source(self):
        # APT reads its configuration before any system parts. Keep the
        # sources, hooks, status, logs and cache under this temporary root.
        root = self.root
        for directory in ("empty", "cache", "log", "archive"):
            (root / directory).mkdir()
        (root / "status").touch()
        config = root / "apt.conf"
        sources = root / "sources.list"
        repo = root / "archive"
        self.env.update(APT_CONFIG=str(config), PATH=os.defpath, HOME=str(root))

        def publish(version):
            packages = repo / "Packages"
            data = (f"Package: sample\nVersion: {version}\nArchitecture: all\n"
                    "Filename: sample.deb\nSize: 0\nDescription: Local fixture\n\n").encode()
            packages.write_bytes(data)
            release = repo / "Release"
            # Move the source clock explicitly, even on a fast test machine.
            timestamp = 1700000000 + version
            release.write_text(
                f"Origin: Local\nLabel: Local\nDate: {formatdate(timestamp, usegmt=True)}\n"
                f"SHA256:\n {hashlib.sha256(data).hexdigest()} {len(data)} Packages\n"
            )
            for path in (packages, release):
                os.utime(path, (timestamp, timestamp))

        def update(changed, reusable):
            self.assertEqual(self.invoke("update"), "changed\n" if changed else "same\n")
            self.assertEqual(bool(self.invoke().strip()), reusable)
            self.assertEqual(self.record.read_bytes() == UNCACHED, not reusable)

        for compressed in (False, True):
            with self.subTest(compressed=compressed):
                config.write_text(f"""\
Dir::State "{root}";
Dir::State::lists "{self.lists}";
Dir::State::status "{root}/status";
Dir::Cache "{root}/cache";
Dir::Log "{root}/log";
Dir::Etc "{root}/empty";
Dir::Etc::main "-";
Dir::Etc::parts "{root}/empty";
Dir::Etc::sourcelist "{sources}";
Dir::Etc::sourceparts "{root}/empty";
Acquire::Languages "none";
Acquire::GzipIndexes "{str(compressed).lower()}";
""")
                sources.write_text("")
                update(False, False)
                publish(1)
                sources.write_text(f"deb [trusted=yes] {repo.as_uri()} ./\n")
                update(True, compressed)
                listed, = self.lists.glob("*_Packages*")
                self.assertEqual(listed.is_symlink(), not compressed)
                update(False, compressed)
                publish(2)
                update(True, compressed)
                sources.write_text("")
                update(True, False)
                update(False, False)

    def test_invalid_records_never_reach_the_client(self):
        self.index.touch()
        for value in (b"", b"pending", b"pending\n\n", b"pen\0ding\n", b"x" * 65,
                      b"uncached", b"uncached\n\n", b"uncached value\n",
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
        for indexed in (False, True):
            if indexed:
                self.index.touch()
            for effect in ("foreign", "replaced"):
                with self.subTest(indexed=indexed, effect=effect):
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
