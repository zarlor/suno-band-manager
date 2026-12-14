"""Mac against BMad's stock memory-agent shape (toolsmith shapes/memory-agent).

Mac ships the stock wake.py, init-sanctum.py and frontmatter.py unchanged and keeps
pre_activate.py as his own waking on top of them. These tests keep the two in step:
the built-in capabilities the stock wake lists from reference frontmatter match the
menu Mac prints, and the stock scripts work on Mac's skill folder.
"""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = SCRIPTS_DIR
SKILL = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import _sanctum_seed  # noqa: E402
import frontmatter  # noqa: E402


def menu_prompt_rows():
    with open(SKILL / "assets" / "menu.csv", encoding="utf-8", newline="") as handle:
        return [r for r in csv.DictReader(handle) if r.get("prompt")]


class TestCapabilityFrontmatter(unittest.TestCase):
    def test_prompt_rows_match_reference_frontmatter(self):
        rows = menu_prompt_rows()
        self.assertTrue(rows)
        for row in rows:
            text = (SKILL / row["prompt"]).read_text(encoding="utf-8")
            meta = frontmatter.load(frontmatter.split(text)[0])
            self.assertEqual(meta.get("code"), row["code"], row["prompt"])
            self.assertEqual(meta.get("name"), row["name"], row["prompt"])
            self.assertEqual(meta.get("description"), row["description"], row["prompt"])

    def test_no_other_reference_claims_a_menu_code(self):
        prompts = {r["prompt"] for r in menu_prompt_rows()}
        for path in sorted((SKILL / "references").glob("*.md")):
            rel = f"references/{path.name}"
            if rel in prompts:
                continue
            self.assertFalse(path.read_text(encoding="utf-8").startswith("---"), rel)


class TestStockScripts(unittest.TestCase):
    def test_capabilities_template_matches_generated(self):
        rows = _sanctum_seed.menu_rows(SKILL / "assets" / "menu.csv")
        self.assertEqual((SKILL / "assets" / "CAPABILITIES-template.md").read_text(encoding="utf-8"),
                         _sanctum_seed.generate_capabilities_md(rows))

    def test_only_shape_seeds_match_the_template_glob(self):
        names = sorted(p.name for p in (SKILL / "assets").glob("*-template.md"))
        self.assertEqual(names, ["BOND-template.md", "CAPABILITIES-template.md", "CREED-template.md",
                                 "HOW-I-REMEMBER-template.md", "PERSONA-template.md", "PULSE-template.md"])

    def test_stock_init_then_wake(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "_bmad").mkdir()
            init = subprocess.run([sys.executable, str(SCRIPTS / "init-sanctum.py"), str(root), str(SKILL)],
                                  capture_output=True, text=True)
            self.assertEqual(init.returncode, 0, init.stderr)
            sanctum = root / "_bmad" / "memory" / SKILL.name
            self.assertFalse((sanctum / "ACCESS-BOUNDARIES.md").exists())
            self.assertFalse((sanctum / "MEMORY.md").exists())
            (sanctum / "memory" / ".born").write_text("", encoding="utf-8")
            wake = subprocess.run([sys.executable, str(SCRIPTS / "wake.py"), str(root)],
                                  capture_output=True, text=True)
            self.assertEqual(wake.returncode, 0, wake.stderr)
            self.assertIn("MODE: WAKING", wake.stdout)
            for row in menu_prompt_rows():
                self.assertIn(f"| [{row['code']}] | {row['name']} |", wake.stdout)
            self.assertNotIn("Not listed", wake.stdout)


if __name__ == "__main__":
    unittest.main()
