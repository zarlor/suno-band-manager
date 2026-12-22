#!/usr/bin/env python3
# /// script
# requires-python = ">=3.13"
# dependencies = ["numpy", "librosa"]
# ///
"""Tests for harmony_check.py: key votes, chord cross-readings and endings.

The models are too heavy for the suite, so these pin what the script makes of
their output, and the exit-code contract.
"""

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-feedback-elicitor" / "scripts"
SCRIPT = SCRIPTS_DIR / "harmony_check.py"
sys.path.insert(0, str(SCRIPTS_DIR))
spec = importlib.util.spec_from_file_location("harmony_check", SCRIPT)
hc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hc)


def chords(*items):
    """[(seconds, label)] -> a chord list laid end to end."""
    out, t = [], 0.0
    for seconds, label in items:
        out.append({"start_s": t, "end_s": t + seconds, "chord": label})
        t += seconds
    return out


class KeyNameTest(unittest.TestCase):
    def test_spellings_come_out_the_same(self):
        for text, want in (("F major", "F major"), ("Bb minor", "A# minor"), ("D#m", "D# minor"), ("Eb min", "D# minor"),
                           ("C#/Db Major", "C# major"), ("a minor", "A minor"), ("G", "G major"), ("Cb major", "B major")):
            self.assertEqual(hc.parse_key(text), want, text)

    def test_not_a_key_is_refused(self):
        for bad in ("H major", "F dorian", "", "unknown"):
            with self.assertRaises(ValueError):
                hc.parse_key(bad)

    def test_relations(self):
        self.assertEqual(hc.relation("D minor", "F major"), "relative")
        self.assertEqual(hc.relation("F major", "D minor"), "relative")
        self.assertEqual(hc.relation("C major", "F major"), "fifth")
        self.assertEqual(hc.relation("F minor", "F major"), "parallel")
        self.assertEqual(hc.relation("E major", "F major"), "other")
        self.assertEqual(hc.relation("A minor", "F major"), "other")


class ConsensusTest(unittest.TestCase):
    def test_all_the_same_is_agreed(self):
        c = hc.consensus({"skey": "F major", "chroma": "F major", "chords": "F major"})
        self.assertEqual((c["verdict"], c["backed_by"], c["dissent"]), ("agreed", ["skey", "chroma", "chords"], {}))

    def test_a_majority_leans_and_names_the_dissent(self):
        c = hc.consensus({"skey": "F major", "chroma": "D minor", "chords": "F major"})
        self.assertEqual((c["key"], c["verdict"]), ("F major", "leaning"))
        self.assertEqual(c["dissent"], {"chroma": {"key": "D minor", "relation": "relative"}})

    def test_the_two_related_readers_never_outvote_an_unrelated_one(self):
        c = hc.consensus({"skey": "C major", "chroma": "F major", "chords": "F major"})
        self.assertEqual((c["key"], c["verdict"], c["backed_by"]), ("C major", "split", ["skey"]))
        c = hc.consensus({"suno": "F major", "skey": "C major", "chroma": "F major", "chords": "F major"})
        self.assertEqual((c["key"], c["verdict"]), ("F major", "leaning"))

    def test_no_majority_is_split_and_the_first_reader_breaks_the_tie(self):
        c = hc.consensus({"skey": "C major", "chroma": "D minor", "chords": "F major"})
        self.assertEqual((c["key"], c["verdict"]), ("C major", "split"))
        c = hc.consensus({"ear": "D major", "skey": "C major"})
        self.assertEqual((c["key"], c["verdict"]), ("D major", "split"))

    def test_one_vote_is_never_called_agreement(self):
        self.assertEqual(hc.consensus({"skey": "C major", "chroma": None})["verdict"], "split")
        self.assertEqual(hc.consensus({"skey": None})["verdict"], "none")


class ChordTest(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(hc.parse_chord("C#:min7/b3"), (1, "min7"))
        self.assertEqual(hc.parse_chord("F:sus4(b7)"), (5, "sus4(b7)"))
        self.assertIsNone(hc.parse_chord("N"))

    def test_the_key_the_chords_fit(self):
        key, r = hc.key_from_chords(chords((8, "F:maj"), (4, "A#:maj"), (4, "C:7"), (2, "N"), (6, "F:maj")))
        self.assertEqual(key, "F major")
        self.assertGreater(r, 0.8)
        self.assertEqual(hc.key_from_chords(chords((9, "N"))), (None, None))

    def test_ending_on_and_off_the_tonic(self):
        self.assertTrue(hc.ending_of(chords((4, "D#:maj"), (4, "G#:maj"), (5, "N")), "G# major")["on_tonic"])
        off = hc.ending_of(chords((4, "G#:maj"), (6, "D#:maj"), (0.4, "G#:maj")), "G# major")  # a blip is no ending
        self.assertEqual((off["chord"], off["degree"], off["on_tonic"]), ("D#:maj", "V", False))
        self.assertIsNone(hc.ending_of(chords((9, "N")), "G# major"))
        self.assertNotIn("degree", hc.ending_of(chords((4, "D:min")), None))

    def test_second_reading_flags_a_missing_third_and_a_different_root(self):
        frames = int(2 * hc.SR / hc.HOP)
        fifth, minor = np.zeros((12, frames)), np.zeros((12, frames))
        fifth[[4, 11]] = [[1.0], [0.9]]  # E and B, no third
        minor[[9, 0, 4]] = [[1.0], [0.8], [0.8]]  # A C E
        found = hc.second_reading(chords((2, "E:maj"), (2, "C:maj")), np.hstack([fifth, minor, minor]),
                                  hc._build_chord_templates())
        self.assertEqual((found[0]["template"], found[0]["root_agrees"], found[0]["third_unheard"]), ("E5", True, True))
        self.assertEqual((found[1]["template"], found[1]["root_agrees"], found[1]["third_unheard"]), ("Am", False, False))
        s = hc.chord_summary(found)
        self.assertEqual((s["root_agreement"], s["third_unheard_share"]), (0.5, 0.5))

    def test_text_report_reads_with_no_ending_and_no_second_reading(self):
        listed = chords((9, "N"))
        text = hc.format_text([{"file": "x.mp3", "key": {**hc.consensus({"skey": "C major"}), "readings": {"skey": "C major"}},
                                "ending": None, **hc.chord_summary(listed), "chords": listed},
                               {"file": "y.mp3", "error": "boom"}])
        self.assertIn("C major (split, backed by skey)", text)
        self.assertIn("ERROR: boom", text)


class ReadingTest(unittest.TestCase):
    def test_named_readings(self):
        self.assertEqual(hc.parse_readings(["Suno=Bb minor"]), {"suno": "A# minor"})
        for bad in (["F major"], ["=F major"], ["skey=F major"], ["suno=loud"]):
            with self.assertRaises(ValueError):
                hc.parse_readings(bad)

    def test_bad_paths_and_flags_exit_1_with_the_reason(self):
        for argv, reason in ((["/nonexistent-xyz"], "Not found"), (["x", "--reading", "suno"], "--reading"), ([], "usage")):
            proc = subprocess.run([sys.executable, str(SCRIPT), *argv], capture_output=True, text=True, timeout=60)
            self.assertEqual(proc.returncode, 1, argv)
            self.assertIn(reason, json.loads(proc.stdout)["error"])


if __name__ == "__main__":
    unittest.main()
