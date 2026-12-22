#!/usr/bin/env python3
# /// script
# requires-python = ">=3.13"
# dependencies = ["numpy"]
# ///
"""Tests for vocal_range.py (Demucs vocal stem read by SwiftF0 and CREPE).

The models are too heavy for the suite, so these feed made-up tracker output to
the parts that decide what counts as a sung note, and pin the exit-code contract.
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-feedback-elicitor" / "scripts"
SCRIPT = SCRIPTS_DIR / "vocal_range.py"
sys.path.insert(0, str(SCRIPTS_DIR))
spec = importlib.util.spec_from_file_location("vocal_range", SCRIPT)
vr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vr)

FPS = 1 / vr.FRAME_S


def hz(note):
    return 440 * 2 ** ((vr.parse_note(note) - 69) / 12)


def track(*parts):
    """[(seconds, note a, note b, level dB)] -> the five arrays confirm_pitch takes; None = no pitch."""
    cols = [[], [], [], [], []]
    for seconds, a, b, db in parts:
        n = round(seconds * FPS)
        for col, value in zip(cols, (hz(a) if a else 100.0, 0.9 if a else 0.1, hz(b) if b else 100.0,
                                     0.9 if b else 0.1, db)):
            col.extend([value] * n)
    return [np.array(c) for c in cols]


def report(*parts, **kwargs):
    return vr.summarize(*vr.confirm_pitch(*track(*parts)), **kwargs)


class NoteTest(unittest.TestCase):
    def test_notes_round_trip_and_flats_read_as_sharps(self):
        self.assertEqual(vr.parse_note("A4"), 69)
        self.assertEqual(vr.note_name(vr.parse_note("Bb3")), "A#3")
        self.assertEqual(vr.note_name(vr.parse_note("C4")), "C4")

    def test_a_note_without_an_octave_is_refused(self):
        for bad in ("A", "H4", "", "A44x"):
            with self.assertRaises(ValueError):
                vr.parse_note(bad)


class RangeTest(unittest.TestCase):
    def test_range_and_held_extremes_with_their_times(self):
        r = report((2, "C3", "C3", -20), (4, "A3", "A3", -20), (2, "E4", "E4", -20))
        self.assertEqual((r["range"]["low"], r["range"]["middle"], r["range"]["high"]), ("C3", "A3", "E4"))
        self.assertEqual(r["highest_held"]["note"], "E4")
        self.assertAlmostEqual(r["highest_held"]["at_s"], 6.0, delta=0.1)
        self.assertEqual(r["lowest_held"]["note"], "C3")
        self.assertEqual(r["trackers"]["reliability"], "good")

    def test_an_octave_slip_by_one_tracker_never_sets_the_range(self):
        r = report((6, "A3", "A3", -20), (2, "A4", "A3", -20))
        self.assertEqual(r["range"]["high"], "A3")
        self.assertEqual(r["highest_held"]["note"], "A3")
        self.assertAlmostEqual(r["trackers"]["octave_apart"], 0.25, delta=0.01)
        self.assertEqual(r["trackers"]["reliability"], "poor")

    def test_a_whisper_is_unpitched_and_silence_is_not(self):
        r = report((4, "A3", "A3", -20), (2, None, None, -35), (4, None, None, -90))
        self.assertEqual(len(r["unpitched"]["spans"]), 1)
        self.assertAlmostEqual(r["unpitched"]["spans"][0]["start_s"], 4.0, delta=0.1)
        self.assertAlmostEqual(r["unpitched"]["spans"][0]["end_s"], 6.0, delta=0.1)

    def test_an_instrumental_reports_no_range(self):
        r = report((10, None, None, -90))
        self.assertIsNone(r["range"])
        self.assertIsNone(r["highest_held"])
        self.assertEqual(r["trackers"]["reliability"], "none")
        self.assertIn("too little singing", vr.format_text([{"file": "x.mp3", **r}]))

    def test_above_lists_each_passage_once(self):
        r = report((3, "A3", "A3", -20), (1, "C5", "C5", -20), (3, "A3", "A3", -20), (1, "A4", "A4", -20),
                   above=vr.parse_note("A4"))
        self.assertEqual([p["peak"] for p in r["above"]["passages"]], ["C5", "A4"])
        self.assertAlmostEqual(r["above"]["sung_s"], 2.0, delta=0.1)

    def test_sections_get_their_own_range(self):
        r = report((3, "C3", "C3", -20), (3, "E4", "E4", -20),
                   sections=[{"name": "Verse", "start_s": 0, "end_s": 3}, {"name": "Chorus", "start_s": 3, "end_s": 6}])
        self.assertEqual([s["range"]["high"] for s in r["sections"]], ["C3", "E4"])

    def test_empty_input_gives_no_range(self):
        self.assertIsNone(vr.summarize(*vr.confirm_pitch([], [], [], [], []))["range"])


class SectionFileTest(unittest.TestCase):
    def test_reads_timed_sections_and_refuses_a_map_without_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp) / "a.json", Path(tmp) / "b.json"
            good.write_text(json.dumps({"metrics": {"sections": [
                {"tag": "[Verse 1]", "name": "Verse 1", "start_s": 1.0, "end_s": 9.0},
                {"tag": "[Bridge]", "name": "Bridge", "start_s": None, "end_s": None}]}}))
            bad.write_text("{}")
            self.assertEqual(vr.load_sections(good), [{"name": "Verse 1", "start_s": 1.0, "end_s": 9.0}])
            with self.assertRaises(ValueError):
                vr.load_sections(bad)


class ExitCodeTest(unittest.TestCase):
    def run_script(self, *argv):
        proc = subprocess.run([sys.executable, str(SCRIPT), *argv], capture_output=True, text=True, timeout=60)
        return proc.returncode, json.loads(proc.stdout)

    def test_bad_paths_and_flags_exit_1_with_the_reason(self):
        for argv, reason in ((["/nonexistent-xyz"], "Not found"), (["x", "--above", "H9"], "--above"),
                             (["x", "--shifts", "0"], "--shifts"), ([], "usage")):
            code, out = self.run_script(*argv)
            self.assertEqual(code, 1, argv)
            self.assertIn(reason, out["error"])

    def test_sections_with_a_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self.run_script(tmp, "--sections", "x.json")
        self.assertEqual(code, 1)
        self.assertIn("one audio file", out["error"])


if __name__ == "__main__":
    unittest.main()
