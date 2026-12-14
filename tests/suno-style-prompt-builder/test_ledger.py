#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tests for ledger.py"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-style-prompt-builder" / "scripts"  # the scripts under test
SCRIPT = str(SCRIPTS_DIR / "ledger.py")
PATTERN = "{output_folder}/{active_initiative}/style-prompt-ledger-{song-slug}/style-prompt-ledger-{song-slug}.md"


def run(*args):
    proc = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)
    out = json.loads(proc.stdout) if proc.returncode == 0 else None
    return proc.returncode, out, proc.stderr


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def base(self, *extra):
        return ["--path-pattern", PATTERN, "--project-root", str(self.root), *extra]

    def test_slug_from_title(self):
        code, out, _ = run("--title", "Sightless Black (v2)", *self.base())
        self.assertEqual(code, 0)
        self.assertEqual(out["slug"], "sightless-black-v2")

    def test_slug_from_profile_and_genre(self):
        code, out, _ = run("--profile", "Iron Bayou", "--genre", "swamp metal", *self.base())
        self.assertEqual(out["slug"], "iron-bayou-swamp-metal")

    def test_untitled_fallback(self):
        code, out, _ = run("--title", "???", "--date", "2026-12-13", *self.base())
        self.assertEqual(out["slug"], "untitled-2026-12-13")

    def test_default_output_folder_and_dropped_initiative(self):
        code, out, _ = run("--title", "Song", *self.base())
        expected = self.root / "_bmad-output" / "style-prompt-ledger-song" / "style-prompt-ledger-song.md"
        self.assertEqual(out["path"], str(expected))
        self.assertFalse(out["appended"])
        self.assertFalse(Path(out["path"]).exists())

    def test_initiative_segment_and_output_folder_with_project_root(self):
        code, out, _ = run("--title", "Song", "--output-folder", "{project-root}/out",
                           "--active-initiative", "album-two", *self.base())
        expected = self.root / "out" / "album-two" / "style-prompt-ledger-song" / "style-prompt-ledger-song.md"
        self.assertEqual(out["path"], str(expected))

    def test_unfilled_config_values_count_as_unset(self):
        code, out, _ = run("--title", "Song", "--output-folder", "{output_folder}",
                           "--active-initiative", "{active_initiative}", *self.base())
        self.assertEqual(code, 0)
        expected = self.root / "_bmad-output" / "style-prompt-ledger-song" / "style-prompt-ledger-song.md"
        self.assertEqual(out["path"], str(expected))

    def test_v1_starts_fresh_and_later_versions_append(self):
        code, out, _ = run("--title", "Song", "--append", "v1 | first build | -", *self.base())
        self.assertEqual(code, 0)
        self.assertTrue(out["created"])
        path = Path(out["path"])
        code, out, _ = run("--title", "Song", "--append", "v2 | darker verse | weirdness", *self.base())
        self.assertFalse(out["created"])
        self.assertEqual(path.read_text().splitlines(), ["v1 | first build | -", "v2 | darker verse | weirdness"])
        code, out, _ = run("--title", "Song", "--append", "v1 | new song, same title | -", *self.base())
        self.assertTrue(out["created"])
        self.assertTrue(out["restarted"])
        self.assertEqual(path.read_text().splitlines(), ["v1 | new song, same title | -"])

    def test_malformed_entry_exits_2(self):
        code, out, err = run("--title", "Song", "--append", "first build", *self.base())
        self.assertEqual(code, 2)
        self.assertIn("vN", err)

    def test_unfilled_placeholder_exits_2(self):
        code, out, err = run("--title", "Song", "--path-pattern", "{unknown}/x-{song-slug}.md",
                             "--project-root", str(self.root))
        self.assertEqual(code, 2)
        self.assertIn("{unknown}", err)


if __name__ == "__main__":
    unittest.main()
