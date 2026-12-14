"""Tests for comfyui_video.py `batch`, `flash-extract` and `crop` (no ComfyUI server needed)."""

from __future__ import annotations

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-visuals-director" / "scripts"  # the scripts under test
import json
import sys
import unittest
from unittest import mock

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import comfyui_video as cv  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pytest_shim as pytest  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def _plan() -> dict:
    return {
        "aspect": "1:1",
        "shots": [
            {"shot_id": "shot-01", "prompt": "a", "leads_into_shot_id": "shot-02"},
            {"shot_id": "shot-02", "prompt": "b"},
            {"shot_id": "shot-03", "motion_prompt": "c-motion", "prompt": "c"},
            {"shot_id": "shot-04", "prompt": "d", "leads_into_shot_id": "shot-09"},
        ],
    }


def _frames(tmp_path: Path, ids=("shot-01", "shot-02", "shot-03", "shot-04")) -> Path:
    frames = tmp_path / "frames"
    frames.mkdir()
    for sid in ids:
        (frames / f"{sid}.png").write_bytes(PNG)
    return frames


def test_plan_batch_bridges_heroes_and_resumes(tmp_path: Path):
    frames = _frames(tmp_path)
    clips = tmp_path / "clips"
    clips.mkdir()
    (clips / "shot-02.mp4").write_bytes(b"done")
    (clips / "shot-03.mp4").write_bytes(b"")  # empty: a crashed render, so redo it
    jobs = cv.plan_batch(_plan(), frames, clips, mode="draft", hero_shots={"shot-03"})
    by = {j["shot_id"]: j for j in jobs}
    assert by["shot-01"]["end_image"] == str(frames / "shot-02.png")
    assert by["shot-04"]["end_image"] is None  # leads_into names a shot that does not follow
    assert by["shot-02"]["status"] == "skipped_existing"
    assert by["shot-03"]["status"] == "pending" and by["shot-03"]["mode"] == "quality"
    assert by["shot-03"]["prompt"] == "c-motion"
    assert by["shot-01"]["mode"] == "draft"
    again = cv.plan_batch(_plan(), frames, clips, overwrite=True)
    assert all(j["status"] == "pending" for j in again)
    with pytest.raises(ValueError, match="shot-99"):
        cv.plan_batch(_plan(), frames, clips, hero_shots={"shot-99"})


def test_plan_batch_flags_missing_keyframes_and_bridge_targets(tmp_path: Path):
    frames = _frames(tmp_path, ids=("shot-01", "shot-03", "shot-04"))
    jobs = {j["shot_id"]: j for j in cv.plan_batch(_plan(), frames, tmp_path / "clips")}
    assert jobs["shot-02"]["status"] == "missing_keyframe"
    assert jobs["shot-01"]["status"] == "missing_keyframe" and "shot-02" in jobs["shot-01"]["error"]


def test_run_batch_renders_pending_and_keeps_going_after_a_failure(tmp_path: Path):
    frames = _frames(tmp_path)
    jobs = cv.plan_batch(_plan(), frames, tmp_path / "clips")
    calls: list[str] = []

    def fake_execute(server, wf, out_path, ws_timeout=600):
        calls.append(out_path.name)
        if out_path.name == "shot-02.mp4":
            raise RuntimeError("OOM")
        return {"elapsed_s": 1.0}

    with (
        mock.patch.object(cv, "upload_image", side_effect=lambda server, p: p.name),
        mock.patch.object(cv, "execute_workflow", side_effect=fake_execute),
    ):
        done = cv.run_batch(jobs, server="x", width=640, height=640, frames=81, fps=16, seed=100)
    assert calls == ["shot-01.mp4", "shot-02.mp4", "shot-03.mp4", "shot-04.mp4"]
    assert [j["status"] for j in done] == ["rendered", "failed", "rendered", "rendered"]
    assert [j["seed"] for j in done] == [100, 101, 102, 103]
    assert done[1]["error"] == "OOM"

    # The manifest remembers draft renders; a later hybrid pass re-renders a drafted hero only.
    manifest = json.loads((tmp_path / "clips" / cv.BATCH_MANIFEST).read_text(encoding="utf-8"))
    assert sorted(manifest) == ["shot-01", "shot-03", "shot-04"] and manifest["shot-01"]["mode"] == "draft"
    for name in ("shot-01", "shot-03", "shot-04"):
        (tmp_path / "clips" / f"{name}.mp4").write_bytes(b"clip")
    hybrid = {j["shot_id"]: j["status"] for j in cv.plan_batch(_plan(), frames, tmp_path / "clips", hero_shots={"shot-03"})}
    assert hybrid == {"shot-01": "skipped_existing", "shot-02": "pending", "shot-03": "pending", "shot-04": "skipped_existing"}


def test_cli_batch_dry_run_reports_jobs(tmp_path: Path):
    frames = _frames(tmp_path)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps(_plan()), encoding="utf-8")
    out = []
    with mock.patch("builtins.print", side_effect=lambda *a, **k: out.append(a[0]) if not k.get("file") else None):
        code = cv.main(["batch", "--plan", str(plan), "--clips-dir", str(tmp_path / "clips"), "--dry-run", "--hero-shots", "shot-01"])
    data = json.loads(out[-1])
    assert code == 0 and data["status"] == "planned"
    assert (data["width"], data["height"]) == (640, 640)
    assert data["counts"] == {"pending": 4}
    assert data["shots"][0]["mode"] == "quality"


def test_snap_box_grows_to_multiples_of_16_inside_the_image():
    assert cv.snap_box((100, 100, 250, 730), 1024, 1024) == (97, 97, 256, 736)
    assert cv.snap_box((0, 0, 10, 10), 1024, 1024) == (0, 0, 64, 64)
    assert cv.snap_box((1000, 1000, 50, 50), 1024, 1024) == (960, 960, 64, 64)
    assert cv.snap_box((0, 0, 2000, 100), 1000, 1000)[2] == 992
    with pytest.raises(ValueError, match="outside"):
        cv.snap_box((2000, 0, 10, 10), 1024, 1024)
    with pytest.raises(ValueError, match="x,y,w,h"):
        cv.parse_box("1,2,3")


def test_flash_delta_keeps_only_brighter_pixels_inside_the_box():
    np = pytest.importorskip("numpy")
    clean = np.full((32, 32, 3), 50, dtype=np.float32)
    orig = clean.copy()
    orig[4:12, 4:12] = 250   # the bolt, inside the box
    orig[20:24, 20:24] = 250  # a highlight outside the box
    orig[14, 14] = 10         # darker than clean: never negative
    layer = cv.flash_delta(orig, clean, (0, 0, 16, 16))
    assert layer[8, 8].tolist() == [200.0, 200.0, 200.0]
    assert layer[22, 22].max() == 0 and layer[14, 14].max() == 0
    soft = cv.flash_delta(orig, clean, (4, 4, 8, 8), feather=4)
    assert soft[4, 4].max() < soft[7, 7].max() == 200.0
    with pytest.raises(ValueError, match="differ"):
        cv.flash_delta(orig, clean[:16], (0, 0, 8, 8))


def test_cli_crop_and_flash_extract_write_files_and_spec(tmp_path: Path):
    pytest.importorskip("PIL")
    np = pytest.importorskip("numpy")
    from PIL import Image

    cover = tmp_path / "cover.png"
    Image.new("RGB", (256, 256), (40, 40, 40)).save(cover)
    out = []
    with mock.patch("builtins.print", side_effect=lambda *a, **k: out.append(a[0])):
        assert cv.main(["crop", "--cover", str(cover), "--box", "10,20,50,100", "--name", "singer", "--out-dir", str(tmp_path / "regions")]) == 0
        assert cv.main(["crop", "--cover", str(cover), "--box", "150,20,40,40", "--name", "mirror", "--out-dir", str(tmp_path / "regions")]) == 0
    res = json.loads(out[0])
    assert res["box"][2] % 16 == 0 and res["box"][3] == 112
    assert Image.open(res["crop"]).size == (res["width"], res["height"])
    spec = json.loads(Path(res["spec"]).read_text(encoding="utf-8"))
    assert [r["name"] for r in spec["regions"]] == ["singer", "mirror"]
    assert spec["regions"][0]["offset"] == res["box"][:2]

    bolt = np.asarray(Image.open(cover), dtype=np.uint8).copy()
    bolt[30:40, 30:40] = 240
    orig = tmp_path / "orig.png"
    Image.fromarray(bolt).save(orig)
    out.clear()
    with mock.patch("builtins.print", side_effect=lambda *a, **k: out.append(a[0])):
        assert cv.main(["flash-extract", "--original", str(orig), "--clean", str(cover), "--box", "0,0,64,64", "--feather", "0", "-o", str(tmp_path / "flash.png")]) == 0
    fx = json.loads(out[0])
    assert fx["peak"] == 200
    layer = np.asarray(Image.open(tmp_path / "flash.png"))
    assert layer[35, 35].tolist() == [200, 200, 200] and layer[100, 100].max() == 0


pytest.as_unittest(globals(), "ComfyUIBatchTest")


if __name__ == "__main__":
    unittest.main()
