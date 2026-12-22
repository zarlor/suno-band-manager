#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tests for gpu_turn.py: one heavy audio job at a time, across processes."""

import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SHARED = Path(__file__).resolve().parents[2] / "src" / "_shared"
sys.path.insert(0, str(SHARED))
import gpu_turn  # noqa: E402

HOLDER = """
import sys
sys.path.insert(0, sys.argv[1])
from gpu_turn import heavy_turn
with heavy_turn("holder", path=sys.argv[2]):
    print("held", flush=True)
    sys.stdin.readline()
"""


class HeavyTurnTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "turn.lock"

    def hold(self):
        proc = subprocess.Popen([sys.executable, "-c", HOLDER, str(SHARED), str(self.path)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(proc.stdout.close)
        self.addCleanup(proc.stdin.close)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.kill)
        self.assertEqual(proc.stdout.readline().strip(), "held")
        return proc

    def test_a_free_slot_is_taken_without_a_notice(self):
        log = io.StringIO()
        with gpu_turn.heavy_turn("job", path=self.path, log=log):
            pass
        self.assertEqual(log.getvalue(), "")

    def test_a_second_process_waits_and_says_so_once(self):
        holder = self.hold()
        released = []

        class Log(io.StringIO):
            def write(self, text):
                if "waiting" in text:
                    released.append(text)
                    holder.stdin.write("\n")
                    holder.stdin.flush()
                return super().write(text)

        with gpu_turn.heavy_turn("job", path=self.path, log=Log(), poll_s=0.02):
            holder.wait(timeout=10)
        self.assertEqual(len(released), 1)

    def test_a_killed_holder_frees_the_slot(self):
        holder = self.hold()
        holder.kill()
        holder.wait(timeout=10)
        with gpu_turn.heavy_turn("job", path=self.path, log=io.StringIO(), poll_s=0.02):
            pass

    def test_no_lock_file_never_blocks_the_measurement(self):
        log = io.StringIO()
        ran = False
        with gpu_turn.heavy_turn("job", path=self.path.parent / "missing" / "x.lock", log=log):
            ran = True
        self.assertTrue(ran)
        self.assertIn("without waiting", log.getvalue())


if __name__ == "__main__":
    unittest.main()
