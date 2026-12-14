#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Tests for songbook_entry.py"""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-lyric-transformer" / "scripts"  # the scripts under test
import json
import subprocess
import sys
import tempfile
import unittest

import yaml

SCRIPT = str(SCRIPTS_DIR / "songbook_entry.py")


def run(*args):
    result = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)
    return (json.loads(result.stdout) if result.stdout else None), result.returncode, result.stderr


def frontmatter_of(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    return yaml.safe_load(text.split("---\n")[1])


class TestSongbookEntry(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.book = self.root / "songbook"
        self.lyrics = self.root / "draft.txt"
        self.original = self.root / "source.txt"
        self.lyrics.write_text("[Verse 1]\n  Day   by   Day\n\n[End]\n")
        self.original.write_text("  Day   by   Day\n")

    def write_new(self, title="Paper Moon: Part 2/3", *extra):
        return run("--songbook-folder", str(self.book), "--title", title, "--band-profile", "my-band",
                   "--source-hash", "abc123", "--transformations", "st, RA", "--character-count", "42",
                   "--date", "2026-01-02", "--lyrics", str(self.lyrics), "--original", str(self.original),
                   "--write", *extra)

    def test_slug_turns_each_run_of_other_characters_into_one_hyphen(self):
        report, code, _ = run("--songbook-folder", str(self.book), "--title", "Paper Moon: Part 2/3!")
        self.assertEqual(code, 0)
        self.assertEqual(report["slug"], "paper-moon-part-2-3")
        self.assertEqual(report["path"], str(self.book / "untitled" / "paper-moon-part-2-3.md"))
        self.assertEqual(report["decision_log_path"],
                         str(self.book / "untitled" / "paper-moon-part-2-3.decision-log.md"))
        self.assertEqual((report["exists"], report["entry_version"], report["written"]), (False, 1, False))
        self.assertFalse(self.book.exists())

    def test_title_without_letters_or_digits_exits_2(self):
        _, code, err = run("--songbook-folder", str(self.book), "--title", "?!—")
        self.assertEqual(code, 2)
        self.assertIn("ask the writer for a title", err)

    def test_band_profile_as_path_exits_2(self):
        _, code, _ = run("--songbook-folder", str(self.book), "--title", "Song", "--band-profile", "../x")
        self.assertEqual(code, 2)

    def test_yaml_suffix_on_band_profile_is_dropped(self):
        report, _, _ = run("--songbook-folder", str(self.book), "--title", "Song", "--band-profile", "my-band.yaml")
        self.assertEqual(report["band_folder"], "my-band")

    def test_new_entry_has_frontmatter_lyrics_and_original_verbatim(self):
        report, code, err = self.write_new()
        self.assertEqual(code, 0, err)
        self.assertTrue(report["written"] and report["body_written"])
        path = Path(report["path"])
        self.assertEqual(path.parent.name, "my-band")
        fields = frontmatter_of(path)
        self.assertEqual(fields, {"title": "Paper Moon: Part 2/3", "band_profile": "my-band",
                                  "source_hash": "abc123", "transformations": ["ST", "RA"],
                                  "date": "2026-01-02", "version": 1, "character_count": 42})
        text = path.read_text(encoding="utf-8")
        self.assertIn("## Lyrics\n\n[Verse 1]\n  Day   by   Day\n\n[End]\n", text)
        self.assertIn("## Original Text\n\n  Day   by   Day\n", text)

    def test_resave_bumps_version_and_keeps_the_body(self):
        report, _, _ = self.write_new()
        path = Path(report["path"])
        path.write_text(path.read_text(encoding="utf-8") + "\n## Generation Log\n\n- kept take 2\n", encoding="utf-8")
        report, code, err = run("--songbook-folder", str(self.book), "--title", "Paper Moon: Part 2/3",
                                "--band-profile", "my-band", "--transformations", "ST,CE",
                                "--character-count", "50", "--date", "2026-02-03", "--write")
        self.assertEqual(code, 0, err)
        self.assertEqual((report["exists"], report["previous_entry_version"], report["entry_version"]), (True, 1, 2))
        self.assertFalse(report["body_written"])
        fields = frontmatter_of(path)
        self.assertEqual(fields["version"], 2)
        self.assertEqual(fields["transformations"], ["ST", "CE"])
        self.assertEqual(fields["source_hash"], "abc123")
        self.assertIn("- kept take 2", path.read_text(encoding="utf-8"))

    def test_existing_entry_without_version_counts_as_version_1(self):
        path = self.book / "my-band" / "song.md"
        path.parent.mkdir(parents=True)
        path.write_text('---\ntitle: "Song"\nstatus: wip\n---\n\n## Lyrics\n')
        report, code, _ = run("--songbook-folder", str(self.book), "--title", "Song", "--band-profile", "my-band")
        self.assertEqual(code, 0)
        self.assertEqual((report["previous_entry_version"], report["entry_version"]), (1, 2))

    def test_existing_entry_without_frontmatter_exits_2(self):
        path = self.book / "untitled" / "song.md"
        path.parent.mkdir(parents=True)
        path.write_text("just lyrics\n")
        _, code, err = run("--songbook-folder", str(self.book), "--title", "Song")
        self.assertEqual(code, 2)
        self.assertIn("frontmatter", err)

    def test_new_entry_without_text_files_exits_2(self):
        _, code, err = run("--songbook-folder", str(self.book), "--title", "Song", "--write")
        self.assertEqual(code, 2)
        self.assertIn("--lyrics and --original", err)

    def test_help(self):
        result = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--songbook-folder", result.stdout)


if __name__ == "__main__":
    unittest.main()
