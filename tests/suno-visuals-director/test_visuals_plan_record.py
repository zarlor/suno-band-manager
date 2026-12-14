"""Tests for visuals_plan.py `record` (MCP results into plan.json) and the budget's `rates_source`."""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-visuals-director" / "scripts"  # the scripts under test
import json
import subprocess
import sys
import tempfile
import unittest

SCRIPT = SCRIPTS_DIR / "visuals_plan.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def _plan() -> dict:
    return {
        "title": "Test Song",
        "aspect": "16:9",
        "shots": [
            {"shot_id": "shot-01", "duration_s": 10, "prompt": "a"},
            {"shot_id": "shot-02", "duration_s": 10, "prompt": "b"},
            {"shot_id": "shot-03", "duration_s": 10, "prompt": "c"},
        ],
    }


class RecordTest(unittest.TestCase):
    def setUp(self) -> None:
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.dir = Path(self._td.name)
        self.plan = self.dir / "plan.json"
        self.plan.write_text(json.dumps(_plan()), encoding="utf-8")

    def _record(self, kind: str, response: dict, *extra: str) -> subprocess.CompletedProcess:
        resp = self.dir / f"{kind}.json"
        resp.write_text(json.dumps(response), encoding="utf-8")
        return _run("record", "--plan", str(self.plan), "--from", str(resp), "--kind", kind, *extra)

    def _load(self) -> dict:
        return json.loads(self.plan.read_text(encoding="utf-8"))

    def test_sequence_maps_server_shot_ids_by_order_through_an_mcp_text_block(self):
        body = {
            "sequence_id": "seq_1",
            "editor_url": "https://suno.example/seq_1",
            "shots": [{"shot_id": "s-a"}, {"shot_id": "s-b"}, {"id": "s-c"}],
        }
        proc = self._record("sequence", {"content": [{"type": "text", "text": json.dumps(body)}]})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        plan = self._load()
        self.assertEqual(plan["sequence_id"], "seq_1")
        self.assertEqual(plan["editor_url"], "https://suno.example/seq_1")
        self.assertEqual([s["suno_shot_id"] for s in plan["shots"]], ["s-a", "s-b", "s-c"])

    def test_sequence_with_a_different_shot_count_fails_and_leaves_the_plan_alone(self):
        before = self.plan.read_text(encoding="utf-8")
        proc = self._record("sequence", {"sequence_id": "seq_1", "shots": [{"shot_id": "s-a"}]})
        self.assertEqual(proc.returncode, 1)
        self.assertIn("1 shots but the plan has 3", json.loads(proc.stdout)["error"])
        self.assertEqual(self.plan.read_text(encoding="utf-8"), before)

    def test_clips_merge_by_suno_or_local_id_and_set_hero_shots(self):
        self._record("sequence", {"sequence_id": "seq_1", "shots": [{"shot_id": "s-a"}, {"shot_id": "s-b"}, {"shot_id": "s-c"}]})
        proc = self._record("clips", {"shots": [
            {"shot_id": "s-b", "assets": [{"asset_id": "ast_b1"}, {"id": "ast_b2"}]},
            {"shot_id": "shot-03", "asset_id": "ast_c1"},
            {"shot_id": "s-a", "status": "rate_limited"},
        ]})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = json.loads(proc.stdout)["recorded"]
        self.assertEqual(out["pending"], [{"shot_id": "shot-01", "status": "rate_limited"}])
        plan = self._load()
        self.assertEqual(plan["shots"][1]["clip_asset_ids"], ["ast_b1", "ast_b2"])
        self.assertEqual(plan["shots"][2]["clip_asset_ids"], ["ast_c1"])
        self.assertEqual(plan["hero_shots"], ["shot-02", "shot-03"])

    def test_keyframes_with_an_unknown_shot_fail(self):
        proc = self._record("keyframes", {"shots": [{"shot_id": "ghost", "asset_id": "ast_x"}]})
        self.assertEqual(proc.returncode, 1)
        self.assertIn("ghost", json.loads(proc.stdout)["error"])

    def test_export_records_under_its_label(self):
        proc = self._record("export", {"asset_id": "ast_final", "suno_url": "https://suno.example/visual/ast_final"}, "--label", "final")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self._load()["exports"]["final"], {"asset_id": "ast_final", "suno_url": "https://suno.example/visual/ast_final"})
        self.assertEqual(self._record("export", {"status": "ready"}).returncode, 1)

    def test_record_keeps_a_scaffold_envelope(self):
        self.plan.write_text(json.dumps({"status": "pass", "metrics": _plan()}), encoding="utf-8")
        proc = self._record("export", {"asset_id": "ast_anim"})
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = self._load()
        self.assertEqual(doc["status"], "pass")
        self.assertEqual(doc["metrics"]["exports"]["animatic"]["asset_id"], "ast_anim")


class RatesSourceTest(unittest.TestCase):
    def test_builtin_rates_are_marked_and_warned_live_rates_are_not(self):
        builtin = json.loads(_run("budget", "--duration", "60").stdout)["metrics"]
        self.assertEqual(builtin["rates_source"], "builtin")
        self.assertTrue(any("visuals-models" in w for w in builtin["warnings"]))

        with tempfile.TemporaryDirectory() as td:
            models = Path(td) / "models.json"
            models.write_text(json.dumps({"models": [
                {"id": "image-1", "media_type": "image", "credits_per_generation": 2, "aspects": ["16:9"]},
                {"id": "video-1", "media_type": "video", "credits_per_second": {"480p": 20}, "default_resolution": "480p"},
            ]}), encoding="utf-8")
            live = json.loads(_run("budget", "--duration", "60", "--models-json", str(models)).stdout)["metrics"]
        self.assertEqual(live["rates_source"], "live")
        self.assertNotIn("warnings", live)
        self.assertEqual(live["image_credits_per_gen"], 2)


if __name__ == "__main__":
    unittest.main()
