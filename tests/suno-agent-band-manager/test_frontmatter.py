#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Round-trip tests for frontmatter.py, the stock frontmatter reader Mac ships unchanged."""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import sys
import unittest

sys.path.insert(0, str(SCRIPTS_DIR))

import frontmatter  # noqa: E402

DOC = '---\nname: Create Song\ndescription: "A song: start to finish."\ncode: CS\norder: 1\n---\n\n# Body\n'


class FrontmatterTests(unittest.TestCase):
    def test_split_and_load_keep_values_as_text(self):
        yaml_text, body = frontmatter.split("﻿" + DOC)
        self.assertEqual(body, "\n# Body\n")
        self.assertEqual(frontmatter.load(yaml_text),
                         {"name": "Create Song", "description": "A song: start to finish.", "code": "CS", "order": "1"})
        self.assertEqual(frontmatter.load(yaml_text, typed=True)["order"], 1)

    def test_dump_then_load_round_trips(self):
        fields = {"name": "Liner Notes", "code": "LX", "tags": ["a", "b"], "note": frontmatter.Quoted("x: y")}
        text = frontmatter.dump(fields, flow_lists=True)
        self.assertIn('note: "x: y"\n', text)
        self.assertIn("tags: [a, b]\n", text)
        self.assertEqual(frontmatter.load(frontmatter.split(text)[0]), fields)

    def test_set_fields_rewrites_one_entry_and_keeps_the_rest(self):
        yaml_text = "# kept comment\nname: Old\ncode: CS\n"
        out = frontmatter.set_fields(yaml_text, {"name": "New", "retired": True}, remove=("code",))
        self.assertTrue(out.startswith("# kept comment\nname: New\nretired: true\n"))
        self.assertNotIn("code", out)

    def test_bad_input_raises_value_error(self):
        for text in ("no fence here\n", "---\nname: open\n"):
            with self.assertRaises(ValueError):
                frontmatter.split(text)
        for yaml_text in ("name: [unclosed\n", "- a list\n"):
            with self.assertRaises(ValueError):
                frontmatter.load(yaml_text)
        self.assertEqual(frontmatter.load(""), {})


if __name__ == "__main__":
    unittest.main()
