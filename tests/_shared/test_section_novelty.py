#!/usr/bin/env python3
"""Tests for _shared/section_novelty.py: section edges from self-similarity novelty."""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "_shared"  # the scripts under test
import importlib.util
import unittest

import numpy as np

spec = importlib.util.spec_from_file_location("section_novelty", SCRIPTS_DIR / "section_novelty.py")
sn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sn)

SR = 22050


def chord(freqs, seconds, pulse_hz=2.0):
    t = np.arange(int(seconds * SR)) / SR
    env = 0.5 + 0.5 * (np.sin(2 * np.pi * pulse_hz * t) > 0)
    return (sum(np.sin(2 * np.pi * f * t) for f in freqs) * env / len(freqs)).astype(np.float32)


class NoveltyEdgesTest(unittest.TestCase):
    def test_finds_the_change_between_two_parts(self):
        y = np.concatenate([chord([220.0, 261.6, 329.6], 40), chord([196.0, 246.9, 293.7, 1200.0], 40, 5.0)])
        edges = sn.novelty_edges(y, SR)
        self.assertTrue(edges)
        strongest = max(edges, key=lambda e: e["strength"])
        self.assertAlmostEqual(strongest["time_s"], 40.0, delta=2.0)
        self.assertEqual(strongest["strength"], 1.0)
        self.assertEqual([e["time_s"] for e in edges], sorted(e["time_s"] for e in edges))

    def test_a_track_shorter_than_the_kernel_has_no_edges(self):
        self.assertEqual(sn.novelty_edges(chord([220.0], 8), SR), [])

    def test_silence_has_no_edges(self):
        self.assertEqual(sn.novelty_edges(np.zeros(60 * SR, dtype=np.float32), SR), [])

    def test_edges_between_keeps_a_margin(self):
        edges = [{"time_s": t, "strength": 0.5} for t in (10.0, 10.5, 15.0, 19.5, 20.0)]
        self.assertEqual([e["time_s"] for e in sn.edges_between(edges, 10.0, 20.0)], [15.0])


if __name__ == "__main__":
    unittest.main()
