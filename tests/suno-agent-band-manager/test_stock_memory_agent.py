"""Mac against BMad's stock memory-agent shape (toolsmith shapes/memory-agent).

Mac ships the stock wake.py, init-sanctum.py and frontmatter.py unchanged and keeps
pre_activate.py as his own waking on top of them, reading the capability roster
through wake.py's functions. These tests keep the shipped capability frontmatter
whole and check the stock scripts work on Mac's skill folder.
"""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = SCRIPTS_DIR
SKILL = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

import _sanctum_seed  # noqa: E402
import frontmatter  # noqa: E402


def capability_files():
    """(file, frontmatter) for each shipped reference that opens with frontmatter."""
    found = []
    for path in sorted((SKILL / "references").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if text.startswith("---"):
            found.append((path, frontmatter.load(frontmatter.split(text)[0])))
    return found


class TestCapabilityFrontmatter(unittest.TestCase):
    def test_every_capability_reference_is_whole(self):
        """name, description and code on each; a skill route also names its action; codes and orders unique."""
        files = capability_files()
        self.assertEqual(len(files), 15)
        codes, orders = [], []
        for path, meta in files:
            for key in ("name", "description", "code", "order"):
                self.assertTrue(meta.get(key), f"{path.name}: {key}")
            if meta.get("skill"):
                self.assertTrue(meta.get("action"), path.name)
                self.assertTrue(meta["skill"].startswith("suno-"), path.name)
            codes.append(meta["code"])
            orders.append(int(meta["order"]))
        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual(sorted(orders), list(range(1, len(files) + 1)))
        self.assertFalse(set(codes) & set(_sanctum_seed.MENU_ALIASES))
        for code in _sanctum_seed.MENU_ALIASES.values():
            self.assertIn(code, codes)

    def test_skill_routes_name_skills_the_module_ships(self):
        skills = SKILL.parent
        for path, meta in capability_files():
            if meta.get("skill"):
                self.assertTrue((skills / meta["skill"] / "SKILL.md").is_file(), path.name)


class TestStockScripts(unittest.TestCase):
    def test_capabilities_template_matches_generated(self):
        self.assertEqual((SKILL / "assets" / "CAPABILITIES-template.md").read_text(encoding="utf-8"),
                         _sanctum_seed.generate_capabilities_md())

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
            for _, meta in capability_files():
                self.assertIn(f"| [{meta['code']}] | {meta['name']} |", wake.stdout)
            self.assertNotIn("Not listed", wake.stdout)


if __name__ == "__main__":
    unittest.main()
