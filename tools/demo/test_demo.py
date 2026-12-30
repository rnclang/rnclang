"""Black-box checks for the data, the page and the decoded animation."""

import copy
import hashlib
import unittest

from film import COMMANDS, HERE, check, lines, load
from render import ASSET, ROOT, SCENES, decoded, fingerprint


class Recording(unittest.TestCase):
    def setUp(self):
        self.film = load()

    def test_all_commands_are_shown_in_order(self):
        indices = [index for _, group, _ in SCENES for index in group]
        self.assertEqual(indices, list(range(len(COMMANDS))))
        self.assertEqual(lines("busy\r\nrunning  Render home.html\r\x1b[2Kok\r\n"), ["busy", "ok"])

    def test_no_missing_or_injected_output(self):
        for index, step in enumerate(self.film["steps"]):
            with self.subTest(step=index), self.assertRaises(ValueError):
                bad = copy.deepcopy(self.film)
                bad["steps"][index]["tty"] = step["tty"] + "unexpected\r\n"
                check(bad)
        self.film["steps"].pop()
        with self.assertRaises(ValueError):
            check(self.film)

    def test_terminal_controls_are_limited_to_the_recorded_protocol(self):
        for data in ("partial", "line\x1b[1A\r\n", "hidden\r\x1b[2Kok\r\n", "a" * 80 + "\r\n"):
            with self.assertRaises(ValueError):
                lines(data)

    def test_rejects_bad_effects_even_when_the_console_says_success(self):
        for index in (2, 3, 5, 6, 8, 10, 12):
            with self.subTest(step=index), self.assertRaises(ValueError):
                bad = copy.deepcopy(self.film)
                step = bad["steps"][index]
                if index == 6:
                    step["executable"] = False
                elif index == 2:
                    step["pages"] = {}
                else:
                    step["pages"]["about.html"] = "unexpected edit\n"
                check(bad)

    def test_rejects_a_wrong_repeat_or_extra_notification(self):
        for before, after in (("0 changed", "1 changed"), ("Success:", "Website updated\r\nSuccess:")):
            bad = copy.deepcopy(self.film)
            step = bad["steps"][5]
            self.assertIn(before, step["tty"])
            step["tty"] = step["tty"].replace(before, after)
            with self.assertRaises(ValueError):
                check(bad)

    def test_transcript_and_timed_pixels_match_the_reviewed_recording(self):
        self.assertEqual(hashlib.sha256((HERE / "film.json").read_bytes()).hexdigest(),
                         "a4038eab3117244b38cd113543773c1ef6a39850f61874689a6b3b16fd2fc282")
        self.assertLess(ASSET.stat().st_size, 1_000_000)
        self.assertEqual(fingerprint(decoded(ASSET)),
                         "6c2aad3b0fd0778b79996b11cc1937b5e21b95b14810d0ca1738ca2d3a58282c")

    def test_home_page_has_the_recording_and_a_text_alternative(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn('src=".github/assets/site.gif"', text)
        self.assertIn("tools/demo/README.md", text)
        self.assertTrue((HERE / "README.md").is_file())
        self.assertRegex(text, r'<img [^>]*alt="[^"]*repair[^"]*"[^>]*site\.gif')


if __name__ == "__main__":
    unittest.main()
