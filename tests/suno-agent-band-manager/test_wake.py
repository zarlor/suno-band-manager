#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Tests for wake.py, the stock memory-agent wake Mac ships unchanged.

pre_activate.py reads the capability roster through wake.py's functions, so the
roster (built-ins from the shipped references/, learned files replacing,
retiring and failing to parse), the memory map and the MODE lines are checked
here against a fixture sanctum in a temp dir.
"""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import os
import subprocess
import sys
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location

SCRIPT = SCRIPTS_DIR / "wake.py"
SKILL = SCRIPTS_DIR.parent
IDENTITY = ["PERSONA.md", "CREED.md", "BOND.md", "HOW-I-REMEMBER.md", "CAPABILITIES.md"]

spec = spec_from_file_location("wake", SCRIPT)
wake = module_from_spec(spec)
spec.loader.exec_module(wake)


def run(root, *args):
    proc = subprocess.run([sys.executable, str(SCRIPT), str(root), *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class WakeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sanctum = self.root / "_bmad" / "memory" / SKILL.name

    def born(self):
        for name in IDENTITY:
            write(self.sanctum / name, f"# {name}\n\nSettled.\n")
        write(self.sanctum / "memory" / ".born", "2026-06-18\n")

    def learn(self, filename, text):
        write(self.sanctum / "capabilities" / filename, text)

    # --- MODE lines -----------------------------------------------------------

    def test_no_sanctum_is_first_breath(self):
        code, out = run(self.root)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("MODE: FIRST_BREATH\nNO SANCTUM at "))
        self.assertIn("===== capabilities =====", out)

    def test_incomplete_sanctum_names_what_is_missing(self):
        write(self.sanctum / "PERSONA.md", "# Persona\n")
        out = run(self.root)[1]
        self.assertTrue(out.startswith("MODE: FIRST_BREATH\nINCOMPLETE SANCTUM at "))
        self.assertIn("missing CREED.md, BOND.md, HOW-I-REMEMBER.md, CAPABILITIES.md", out)

    def test_unfinished_birth_prints_the_identity_and_the_open_placeholders(self):
        self.born()
        (self.sanctum / "memory" / ".born").unlink()
        write(self.sanctum / "BOND.md", "# Bond\n\n- **Name:** {learned at First Breath}\n")
        out = run(self.root)[1]
        self.assertTrue(out.startswith("MODE: FIRST_BREATH\nUNFINISHED BIRTH at "))
        self.assertIn("===== PERSONA.md =====", out)
        self.assertIn("===== still open =====\n  BOND.md: - **Name:** {learned at First Breath}", out)

    def test_born_sanctum_wakes_with_its_identity_in_load_order(self):
        self.born()
        code, out = run(self.root)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("MODE: WAKING\n"))
        positions = [out.index(f"===== {name} =====") for name in IDENTITY]
        self.assertEqual(positions, sorted(positions))
        self.assertLess(positions[-1], out.index("===== capabilities ====="))
        self.assertLess(out.index("===== capabilities ====="), out.index("===== memory map ====="))

    def test_pulse_needs_a_born_sanctum(self):
        self.assertEqual(run(self.root, "--pulse")[1].splitlines()[0], "MODE: UNBORN")
        self.born()
        write(self.sanctum / "PULSE.md", "# Pulse\n\nTend.\n")
        out = run(self.root, "--pulse")[1]
        self.assertTrue(out.startswith("MODE: PULSE\n"))
        self.assertIn("===== PULSE.md =====\n# Pulse", out)

    # --- the capability roster --------------------------------------------------

    def test_built_ins_come_from_the_shipped_reference_frontmatter(self):
        self.born()
        out = run(self.root)[1]
        self.assertIn("| [CS] | Create Song |", out)
        self.assertIn("| built-in | `references/create-song.md` |", out)
        self.assertIn("| [MB] | Manage Bands |", out)
        self.assertNotIn("Not listed", out)

    def test_learned_capability_is_listed_replaces_or_retires(self):
        self.born()
        self.learn("liner-notes.md", "---\nname: Liner Notes\ndescription: Draft liner notes.\ncode: LX\n---\n")
        self.learn("my-create.md", "---\nname: Create My Way\ndescription: Mine.\ncode: CS\n---\n")
        self.learn("no-bands.md", "---\ncode: MB\nretired: true\n---\n")
        out = run(self.root)[1]
        self.assertIn("| [LX] | Liner Notes | Draft liner notes. | learned | `capabilities/liner-notes.md` |", out)
        self.assertIn("| [CS] | Create My Way | Mine. | learned, replaces built-in | `capabilities/my-create.md` |", out)
        self.assertNotIn("Create Song", out)
        self.assertNotIn("[MB]", out)

    def test_malformed_learned_files_are_named_and_replace_nothing(self):
        self.born()
        self.learn("broken.md", "---\nname: [unclosed\ncode: CS\n---\n")
        self.learn("half.md", "---\ncode: SB\n---\n")
        self.learn("open.md", "---\nname: Never Closed\ncode: SM\n")
        out = run(self.root)[1]
        self.assertIn("| [CS] | Create Song |", out)
        self.assertIn("| [SB] | Browse Songbook |", out)
        self.assertIn("Not listed, and replacing or retiring nothing:", out)
        self.assertIn("  capabilities/broken.md: its frontmatter does not parse", out)
        self.assertIn("  capabilities/half.md: its frontmatter needs both `name` and `code`", out)
        self.assertIn("  capabilities/open.md: its frontmatter does not parse", out)

    def test_capability_rows_skip_files_without_frontmatter_and_the_skill_only_ones(self):
        folder = self.root / "refs"
        write(folder / "plain.md", "# Just a reference\n")
        write(folder / "first-breath.md", "---\nname: First Breath\ncode: FB\n---\n")
        write(folder / "song.md", "---\nname: Song\ndescription: A song.\ncode: SO\n---\n")
        found, problems = wake.capability_rows(folder, "refs", wake.SKILL_ONLY_FILES)
        self.assertEqual(list(found), ["SO"])
        self.assertEqual(found["SO"][1], "refs/song.md")
        self.assertEqual(problems, [])
        self.assertEqual(wake.capability_rows(self.root / "nowhere", "x", set()), ({}, []))

    def test_is_true_reads_yaml_truth_from_text(self):
        for value in ("true", "True", "yes", "on"):
            self.assertTrue(wake.is_true(value), value)
        for value in ("false", "no", "", None, "1"):
            self.assertFalse(wake.is_true(value), value)

    # --- the memory map ---------------------------------------------------------

    def test_memory_map_counts_folders_and_names_the_newest_and_the_undistilled(self):
        self.born()
        write(self.sanctum / "memory" / "sessions" / "2026-06-19.md", "A session.\n")
        write(self.sanctum / "memory" / "sessions" / "2026-06-20.md", "Another.\n")
        write(self.sanctum / "memory" / "owner" / "preferences.md", "source: raw/2026-06-18-chat.md\n\nLikes.\n")
        write(self.sanctum / "raw" / "2026-06-18-chat.md", "said\n")
        write(self.sanctum / "raw" / "2026-06-19-chat.md", "said more\n")
        write(self.sanctum / "memory" / "pending.md", "Ask about the bridge.\n")
        out = run(self.root)[1]
        memory_map = out.split("===== memory map =====\n", 1)[1]
        self.assertIn("memory/owner/ (1 files)", memory_map)
        self.assertIn("memory/sessions/ (2 files)", memory_map)
        self.assertIn("raw/ (2 files)", memory_map)
        self.assertIn("Newest:\n  memory/sessions/2026-06-20.md\n  memory/sessions/2026-06-19.md", memory_map)
        self.assertIn("Never tended; session notes: 2", memory_map)
        self.assertIn("Undistilled raw (1):\n  raw/2026-06-19-chat.md", memory_map)
        self.assertIn("===== pending.md =====\nAsk about the bridge.", memory_map)

    def test_tending_counts_only_notes_after_the_stamp(self):
        self.born()
        stamp = self.sanctum / "memory" / ".tended"
        write(self.sanctum / "memory" / "sessions" / "2026-06-19.md", "Before.\n")
        write(stamp, "2026-06-20\n")
        os.utime(stamp, (1_000_000, 1_000_000))
        write(self.sanctum / "memory" / "sessions" / "2026-06-20.md", "Same day, after the stamp.\n")
        write(self.sanctum / "memory" / "sessions" / "2026-06-21.md", "After.\n")
        self.assertIn("Tended: 2026-06-20; session notes since: 2", run(self.root)[1])

    def test_an_empty_memory_says_so(self):
        self.born()
        out = run(self.root)[1]
        self.assertIn("===== memory map =====\n(empty: nothing remembered yet)", out)


if __name__ == "__main__":
    unittest.main()
