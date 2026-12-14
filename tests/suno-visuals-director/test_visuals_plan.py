#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Offline unit tests for visuals_plan.py (storyboard timing, budgeting, rendering, MCP validation)."""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-visuals-director" / "scripts"  # the scripts under test
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = SCRIPTS_DIR / "visuals_plan.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
    )


class VisualsPlanTest(unittest.TestCase):
    def test_scaffold_from_section_map_produces_continuous_5_to_15s_shots(self):
        with tempfile.TemporaryDirectory() as td:
            sm = Path(td) / "song-section-map.json"
            sm.write_text(
                json.dumps(
                    {
                        "status": "pass",
                        "metrics": {
                            "duration_s": 180.0,
                            "overall_bpm": 120.0,
                            "sections": [
                                {"name": "Intro", "start_s": 0.0, "end_s": 18.0, "mix_lufs": -19.0},
                                {"name": "Verse 1", "start_s": 18.0, "end_s": 58.0, "mix_lufs": -16.0, "step_lu": 3.0},
                                {"name": "Chorus", "start_s": 58.0, "end_s": 90.0, "mix_lufs": -13.5, "step_lu": 2.5},
                                {"name": "Verse 2", "start_s": 90.0, "end_s": 135.0, "mix_lufs": -15.5},
                                {"name": "Outro", "start_s": 135.0, "end_s": 180.0, "mix_lufs": -17.0},
                            ],
                        },
                    }
                ),
                encoding="utf-8",
            )
            proc = _run("scaffold", "--section-map", str(sm), "--title", "Test Song", "--wallet", "300")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            shots = out["metrics"]["shots"]
            self.assertTrue(len(shots) >= 12)
            self.assertEqual(out["metrics"]["slug"], "test-song")
            self.assertEqual(shots[0]["song_start_s"], 0)
            self.assertEqual(shots[-1]["song_end_s"], 180)
            for s in shots:
                self.assertGreaterEqual(s["duration_s"], 5)
                self.assertLessEqual(s["duration_s"], 15)
            self.assertEqual(out["metrics"]["budget"]["total_credits"], len(shots))
            self.assertTrue(out["metrics"]["budget"]["within_wallet"])

    def test_scaffold_fails_on_corrupt_discovered_archive_or_empty_explicit_section_map(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "_bmad").mkdir()
            audio = root / "docs" / "audio" / "band" / "Broken.mp3"
            audio.parent.mkdir(parents=True)
            audio.write_bytes(b"ID3")
            bad_archive = root / "docs" / "audio-analysis" / "songs" / "band" / "broken-summary.json"
            bad_archive.parent.mkdir(parents=True)
            bad_archive.write_text("{not valid json", encoding="utf-8")

            proc = _run("scaffold", "--audio", str(audio), "--duration", "60")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("Invalid JSON", json.loads(proc.stdout)["error"])

            empty_sm = root / "empty-sm.json"
            empty_sm.write_text(json.dumps({"metrics": {"sections": []}}), encoding="utf-8")
            proc2 = _run("scaffold", "--section-map", str(empty_sm), "--duration", "60")
            self.assertEqual(proc2.returncode, 1)
            self.assertIn("zero valid timed sections", json.loads(proc2.stdout)["error"])

    def test_scaffold_from_suno_analysis_and_render_subcommand(self):
        with tempfile.TemporaryDirectory() as td:
            sa = Path(td) / "suno.json"
            sa.write_text(
                json.dumps(
                    {
                        "bpm": 137.2,
                        "key": "Eb major",
                        "duration_s": 60.0,
                        "sections": [
                            {"start_s": 0.0, "end_s": 22.0, "label": "A"},
                            {"start_s": 22.0, "end_s": 60.0, "label": "B"},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            plan_path = Path(td) / "plan.json"
            proc = _run("scaffold", "--suno-analysis", str(sa), "--title", "Streetcar", "-o", str(plan_path))
            self.assertEqual(proc.returncode, 0, proc.stderr)

            # Add style bible + prompt and render to Markdown
            doc = json.loads(plan_path.read_text(encoding="utf-8"))
            doc["metrics"]["style_bible"] = {"medium": "35mm cinema", "palette": "amber and slate"}
            doc["metrics"]["shots"][0]["prompt"] = "Rain-slick streetcar tracks at dusk"
            plan_path.write_text(json.dumps(doc), encoding="utf-8")

            md_path = Path(td) / "storyboard.md"
            rproc = _run("render", "--plan", str(plan_path), "--wallet", "300", "-o", str(md_path))
            self.assertEqual(rproc.returncode, 0, rproc.stderr)
            md = md_path.read_text(encoding="utf-8")
            self.assertIn("# Music Video Storyboard — Streetcar", md)
            self.assertIn("## Style Bible", md)
            self.assertIn("Rain-slick streetcar tracks at dusk", md)
            self.assertIn("wallet `300`", md)

    def test_budget_rejects_unknown_or_negative_hero_shots_and_handles_missing_index(self):
        with tempfile.TemporaryDirectory() as td:
            plan = Path(td) / "plan.json"
            plan.write_text(
                json.dumps(
                    {
                        "shots": [
                            {"shot_id": "shot-01", "duration_s": 10, "mode": "still"},
                            {"shot_id": "shot-02", "duration_s": 10, "mode": "still"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            # No `index` field on shots — integer count must still work cleanly
            ok = _run("budget", "--plan", str(plan), "--mode", "hybrid", "--hero-shots", "1")
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(json.loads(ok.stdout)["metrics"]["clip_credits"], 150)

            bad_id = _run("budget", "--plan", str(plan), "--mode", "hybrid", "--hero-shots", "shot-99")
            self.assertEqual(bad_id.returncode, 1)
            self.assertIn("shot-99", json.loads(bad_id.stdout)["error"])

            neg = _run("budget", "--plan", str(plan), "--mode", "hybrid", "--hero-shots", "-1")
            self.assertEqual(neg.returncode, 1)
            self.assertIn(">= 0", json.loads(neg.stdout)["error"])

            ext = _run("budget", "--plan", str(plan), "--mode", "animatic", "--keyframe-source", "external")
            self.assertEqual(ext.returncode, 0, ext.stderr)
            ext_m = json.loads(ext.stdout)["metrics"]
            self.assertEqual(ext_m["keyframe_source"], "external")
            self.assertEqual(ext_m["keyframe_credits"], 0)
            self.assertEqual(ext_m["total_credits"], 0)
            self.assertEqual(ext_m["comparison"]["animatic_external_upload"]["credits"], 0)

    def test_validate_ready_batches_by_8_includes_prompts_and_dry_run_args(self):
        with tempfile.TemporaryDirectory() as td:
            plan = Path(td) / "plan.json"
            shots = [
                {
                    "shot_id": f"shot-{i:02d}",
                    "duration_s": 10,
                    "mode": "clip" if i <= 2 else "still",
                    "characters": ["Mara"],
                    "set": "Alley",
                    "prompt": f"Shot {i} cinematic scene with Mara in Alley",
                }
                for i in range(1, 11)
            ]
            plan.write_text(
                json.dumps(
                    {
                        "title": "Night Walk",
                        "song_id": "11111111-2222-3333-4444-555555555555",
                        "aspect": "16:9",
                        "lyrics": True,
                        "lip_sync": True,
                        "characters": [{"name": "Mara", "asset_ids": ["asset-1"]}],
                        "sets": [{"name": "Alley", "asset_ids": ["asset-2"]}],
                        "shots": shots,
                    }
                ),
                encoding="utf-8",
            )
            proc = _run("validate", "--plan", str(plan))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual(out["status"], "ready")
            self.assertEqual(len(out["mcp_plan"]["keyframe_batches"]), 2)
            self.assertTrue(out["mcp_plan"]["keyframe_batches"][0]["dry_run_arguments"]["dry_run"])
            self.assertIn("Mara in Alley", out["mcp_plan"]["keyframe_batches"][0]["dry_run_arguments"]["shots"][0]["prompt"])
            self.assertTrue(any("lip_sync" in w for w in out["warnings"]))
            self.assertEqual(out["budget"]["total_credits"], 10 + 20 * 15)

    def test_validate_blocks_image_aspect_mismatch_and_malformed_shots_without_crashing(self):
        with tempfile.TemporaryDirectory() as td:
            plan = Path(td) / "bad.json"
            plan.write_text(
                json.dumps(
                    {
                        "title": "Bad Plan",
                        "aspect": "4:3",
                        "shots": [
                            "not-an-object",
                            {"shot_id": "shot-01", "duration_s": "ten", "mode": "clip"},
                            {"shot_id": "shot-02", "duration_s": 20, "mode": "clip", "characters": ["Ghost"]},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            proc = _run("validate", "--plan", str(plan))
            self.assertEqual(proc.returncode, 1)
            out = json.loads(proc.stdout)
            self.assertEqual(out["status"], "blocked")
            self.assertIsNone(out["mcp_plan"])
            self.assertTrue(any("4:3" in b for b in out["blocked"]))
            self.assertTrue(any("not an object" in b for b in out["blocked"]))
            self.assertTrue(any("non-numeric" in b for b in out["blocked"]))
            self.assertTrue(any("Ghost" in b for b in out["blocked"]))


if __name__ == "__main__":
    unittest.main()
