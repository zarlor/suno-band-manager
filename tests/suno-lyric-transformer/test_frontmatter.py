#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Tests for frontmatter.py, the canonical helper copied unchanged from Toolsmith."""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-lyric-transformer" / "scripts"  # the scripts under test
import importlib.util
import unittest

spec = importlib.util.spec_from_file_location("frontmatter", SCRIPTS_DIR / "frontmatter.py")
frontmatter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frontmatter)


class TestFrontmatter(unittest.TestCase):
    def test_split_and_load(self):
        yaml_text, body = frontmatter.split('﻿---\ntitle: "A: B"\nversion: 2\n---\n\n## Lyrics\n')
        self.assertEqual(body, "\n## Lyrics\n")
        self.assertEqual(frontmatter.load(yaml_text), {"title": "A: B", "version": "2"})
        self.assertEqual(frontmatter.load(yaml_text, typed=True)["version"], 2)

    def test_split_without_frontmatter_raises(self):
        with self.assertRaises(ValueError):
            frontmatter.split("no fences here\n")

    def test_dump_quotes_and_flow_lists(self):
        out = frontmatter.dump({"title": frontmatter.Quoted("Song"), "codes": ["ST", "RA"]}, flow_lists=True)
        self.assertEqual(out, '---\ntitle: "Song"\ncodes: [ST, RA]\n---\n')

    def test_set_fields_keeps_other_lines(self):
        text = "title: Song\n# a comment\nstatus: wip\nversion: 1\n"
        out = frontmatter.set_fields(text, {"version": 2, "codes": ["CE"]})
        self.assertIn("# a comment\n", out)
        self.assertIn("status: wip\n", out)
        self.assertEqual(frontmatter.load(out, typed=True)["version"], 2)
        self.assertEqual(frontmatter.load(out)["codes"], ["CE"])


if __name__ == "__main__":
    unittest.main()
