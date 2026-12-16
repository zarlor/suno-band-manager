"""Unit tests for comfyui_video.py (headless ComfyUI + Wan 2.2 local video toolkit)."""

from __future__ import annotations

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-visuals-director" / "scripts"  # the scripts under test
import json
import sys
from pathlib import Path
from unittest import mock

import unittest

SCRIPTS_DIR = SCRIPTS_DIR
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import comfyui_video as cv  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pytest_shim as pytest  # noqa: E402


def test_validate_dimensions_accepts_valid_and_rejects_bad():
    cv.validate_dimensions(640, 640, 81)
    cv.validate_dimensions(256, 736, 49)
    with pytest.raises(ValueError, match="multiples of 16"):
        cv.validate_dimensions(650, 640, 81)
    with pytest.raises(ValueError, match="multiples of 16"):
        cv.validate_dimensions(48, 64, 81)
    with pytest.raises(ValueError, match="% 4 == 0"):
        cv.validate_dimensions(640, 640, 80)


def test_resolve_mode_defaults_draft_and_quality():
    assert cv.resolve_mode_defaults("draft", None, None, None, None) == (4, 2, 1.0, True)
    assert cv.resolve_mode_defaults("quality", None, None, None, None) == (20, 10, 4.0, False)
    assert cv.resolve_mode_defaults("quality", 16, None, 4.5, None) == (16, 8, 4.5, False)
    with pytest.raises(ValueError, match="Unsupported mode"):
        cv.resolve_mode_defaults("turbo", None, None, None, None)
    with pytest.raises(ValueError, match="split_step"):
        cv.resolve_mode_defaults("quality", 10, 10, None, None)


def test_build_workflow_draft_vs_quality_and_stock_nodes_only():
    wf_draft = cv.build_wan22_workflow(
        "cover.jpg", "gentle lantern glow", steps=4, split_step=2, cfg=1.0, use_lora=True
    )
    assert wf_draft["98"]["class_type"] == "WanImageToVideo"
    assert "101" in wf_draft and "102" in wf_draft
    assert wf_draft["104"]["inputs"]["model"] == ["101", 0]
    assert wf_draft["103"]["inputs"]["model"] == ["102", 0]
    for node in wf_draft.values():
        assert node["class_type"] in cv.REQUIRED_STOCK_NODES

    wf_qual = cv.build_wan22_workflow(
        "cover.jpg", "expressive rock groove", steps=20, split_step=10, cfg=4.0, use_lora=False
    )
    assert "101" not in wf_qual and "102" not in wf_qual
    assert wf_qual["104"]["inputs"]["model"] == ["95", 0]
    assert wf_qual["103"]["inputs"]["model"] == ["96", 0]
    assert wf_qual["86"]["inputs"]["cfg"] == 4.0
    assert wf_qual["85"]["inputs"]["start_at_step"] == 10
    assert wf_qual["85"]["inputs"]["end_at_step"] == 20


def test_build_workflow_native_loop_and_end_image_bridge():
    wf_loop = cv.build_wan22_workflow("cover.jpg", "seamless loop", loop=True)
    assert wf_loop["98"]["class_type"] == "WanFirstLastFrameToVideo"
    assert wf_loop["98"]["inputs"]["start_image"] == ["97", 0]
    assert wf_loop["98"]["inputs"]["end_image"] == ["97", 0]
    assert "99" not in wf_loop

    wf_bridge = cv.build_wan22_workflow("shot1.jpg", "smooth pan", end_image_name="shot2.jpg")
    assert wf_bridge["98"]["class_type"] == "WanFirstLastFrameToVideo"
    assert wf_bridge["99"]["class_type"] == "LoadImage"
    assert wf_bridge["99"]["inputs"]["image"] == "shot2.jpg"
    assert wf_bridge["98"]["inputs"]["end_image"] == ["99", 0]


def test_preflight_ready_incomplete_and_unreachable():
    pytest.importorskip("requests")

    class _FakeResp:
        def __init__(self, payload):
            self._payload = payload

        def json(self):
            return self._payload

    full_object_info = {n: {"input": {"required": {}}} for n in cv.REQUIRED_STOCK_NODES}
    full_object_info["CLIPLoader"]["input"]["required"]["clip_name"] = [[cv.DEFAULT_MODELS["clip"]]]
    full_object_info["VAELoader"]["input"]["required"]["vae_name"] = [[cv.DEFAULT_MODELS["vae"]]]
    full_object_info["UNETLoader"]["input"]["required"]["unet_name"] = [
        [cv.DEFAULT_MODELS["unet_high"], cv.DEFAULT_MODELS["unet_low"]]
    ]
    full_object_info["LoraLoaderModelOnly"]["input"]["required"]["lora_name"] = [
        [cv.DEFAULT_MODELS["lora_high"], cv.DEFAULT_MODELS["lora_low"]]
    ]
    stats_24g = {
        "system": {"comfyui_version": "0.48.0", "pytorch_version": "2.11.0+cu128"},
        "devices": [{"name": "RTX 4090", "type": "cuda", "vram_total": 25_000_000_000, "vram_free": 20_000_000_000}],
    }

    with mock.patch("requests.get", side_effect=[_FakeResp(stats_24g), _FakeResp(full_object_info)]):
        rep = cv.run_preflight("127.0.0.1:8188")
    assert rep["status"] == "ready"
    assert rep["missing_nodes"] == []
    assert rep["missing_models"] == []
    assert rep["warnings"] == []
    assert rep["optional"]["depth"]["ready"] is False and "update ComfyUI" in rep["optional"]["depth"]["missing"]

    with_extras = json.loads(json.dumps(full_object_info))
    # Newer nodes list choices as ["COMBO", {"options": [...]}], as a live server does.
    with_extras["LoadDA3Model"] = {"input": {"required": {"model_name": ["COMBO", {"multiselect": False, "options": [cv.DEPTH_MODEL]}]}}}
    with_extras["LoadBackgroundRemovalModel"] = {"input": {"required": {"bg_removal_name": [["other.safetensors"]]}}}
    with mock.patch("requests.get", side_effect=[_FakeResp(stats_24g), _FakeResp(with_extras)]):
        rep_x = cv.run_preflight("127.0.0.1:8188")
    assert rep_x["status"] == "ready"  # optional models never block
    assert rep_x["optional"]["depth"]["ready"] is True
    assert rep_x["optional"]["matte"]["url"] == cv.MATTE_MODEL_URL

    # Low VRAM + missing low-noise UNET
    stats_12g = {
        "system": {"comfyui_version": "0.48.0", "pytorch_version": "2.11.0+cu128"},
        "devices": [{"name": "RTX 3060", "type": "cuda", "vram_total": 12_000_000_000, "vram_free": 10_000_000_000}],
    }
    bad_info = json.loads(json.dumps(full_object_info))
    bad_info["UNETLoader"]["input"]["required"]["unet_name"] = [[cv.DEFAULT_MODELS["unet_high"]]]
    with mock.patch("requests.get", side_effect=[_FakeResp(stats_12g), _FakeResp(bad_info)]):
        rep2 = cv.run_preflight("127.0.0.1:8188")
    assert rep2["status"] == "incomplete"
    assert len(rep2["missing_models"]) == 1
    assert any("15 GB VRAM" in w for w in rep2["warnings"])

    with mock.patch("requests.get", side_effect=ConnectionError("refused")):
        rep3 = cv.run_preflight("127.0.0.1:9999")
    assert rep3["status"] == "error"
    assert rep3["reachable"] is False
    assert "hint" in rep3


def test_tail_wrap_blends_only_tail_frames():
    np = pytest.importorskip("numpy")
    frames = [np.full((8, 8, 3), float(i * 10), dtype=np.float32) for i in range(10)]
    wrapped = cv.apply_tail_wrap(frames, wrap_frames=3)
    assert len(wrapped) == 10
    assert np.allclose(wrapped[0], frames[0])
    assert np.allclose(wrapped[6], frames[6])
    # Final frame should pull strongly toward frame 0 (value 0)
    assert wrapped[9].mean() < frames[9].mean() * 0.35


def test_composite_frames_and_assemble_end_to_end(tmp_path: Path):
    av = pytest.importorskip("av")
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("scipy")
    from PIL import Image

    # 1. Create a 128x128 base cover image + a 64x64 regional clip (6 frames)
    base_img = Image.new("RGB", (128, 128), (40, 60, 80))
    base_path = tmp_path / "cover.jpg"
    base_img.save(base_path)

    reg_frames = [
        np.full((64, 64, 3), [50 + i * 20, 70, 90], dtype=np.float32) for i in range(6)
    ]
    reg_mp4 = tmp_path / "region.mp4"
    cv.write_video_frames(reg_frames, reg_mp4, fps=16.0)

    spec = {
        "base_image": str(base_path),
        "fps": 16,
        "drop_last_frame": True,
        "sync_warp": {
            "sway_px": 2.0,
            "breath_px": 1.0,
            "targets": [
                {"center": [64, 96], "radius": [16, 16], "scale": 1.0},
                {"center": [64, 32], "radius": [10, 10], "scale": 0.6, "invert_y": True},
            ],
        },
        "regions": [
            {
                "video": str(reg_mp4),
                "offset": [8, 32],
                "polygon": [[4, 4], [60, 4], [60, 60], [4, 60]],
                "feather": 3.0,
                "tail_wrap_frames": 2,
                "color_match": True,
            }
        ],
    }
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")

    comp_mp4 = tmp_path / "comp.mp4"
    res = cv.composite_from_spec(spec_path, comp_mp4)
    assert res["frames"] == 5  # drop_last_frame reduced 6 -> 5
    assert res["resolution"] == "128x128"
    assert comp_mp4.exists()

    # 2. Extract contact sheet
    sheet_info = cv.extract_contact_sheet(comp_mp4, tmp_path / "review", count=4)
    assert Path(sheet_info["contact_sheet"]).exists()
    assert len(sheet_info["frames"]) == 4

    # 3. Synthesize a short stereo WAV and assemble a 2-shot plan.json (1 video + 1 still fallback)
    wav_path = tmp_path / "song.wav"
    with av.open(str(wav_path), mode="w") as acon:
        as_out = acon.add_stream("pcm_s16le", rate=44100)
        as_out.layout = "stereo"
        samples = np.zeros((2, 44100), dtype=np.int16)
        af = av.AudioFrame.from_ndarray(samples, format="s16p", layout="stereo")
        af.sample_rate = 44100
        for pkt in as_out.encode(af):
            acon.mux(pkt)
        for pkt in as_out.encode():
            acon.mux(pkt)

    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    (clips_dir / "shot_01.mp4").write_bytes(comp_mp4.read_bytes())
    base_img.save(clips_dir / "shot_02.jpg")

    plan_path = tmp_path / "plan.json"
    plan_path.write_text(
        json.dumps(
            {
                "title": "Sample Track",
                "shots": [
                    {"shot_id": "shot_01", "duration_s": 0.5},
                    {"shot_id": "shot_02", "duration_s": 0.5},
                ],
            }
        ),
        encoding="utf-8",
    )
    final_mp4 = tmp_path / "music_video.mp4"
    asm = cv.assemble_music_video(plan_path, clips_dir, wav_path, final_mp4, fps=16.0, crossfade_s=0.125)
    assert asm["shots_assembled"] == 2
    assert final_mp4.exists()
    with av.open(str(final_mp4)) as vcon:
        assert len(vcon.streams.video) == 1
        assert len(vcon.streams.audio) == 1


def test_find_optimal_cycle_loop_finds_periodic_cycle_and_low_seam():
    np = pytest.importorskip("numpy")
    # Build a synthetic 40-frame oscillating clip with period 16 frames
    frames = []
    for t in range(40):
        val = 120.0 + 40.0 * np.sin(2.0 * np.pi * t / 16.0)
        frames.append(np.full((32, 32, 3), val, dtype=np.float32))
    out, meta = cv.find_optimal_cycle_loop(frames, min_len=14, max_len=20, blend_frames=4, roi=(4, 4, 28, 28))
    assert 14 <= len(out) <= 20
    assert meta["loop_frames"] == len(out)
    # Periodic signal of period 16 should lock right onto cycle length 16 with tiny error
    assert meta["loop_frames"] == 16
    assert meta["pose_err"] < 1.0


def test_composite_flash_layer_peaks_and_clears_cleanly():
    np = pytest.importorskip("numpy")
    base = [np.full((32, 32, 3), 20.0, dtype=np.float32) for _ in range(20)]
    bolt = np.zeros((32, 32, 3), dtype=np.float32)
    bolt[4:24, 6:10, :] = 150.0
    lit, meta = cv.composite_flash_layer(base, bolt, start_frame=8)
    assert meta["flash_frames"] == [8, 9, 10, 11, 12]
    # Before and after the 5-frame flash, pixels remain untouched
    assert np.allclose(lit[7], base[7])
    assert np.allclose(lit[13], base[13])
    # Double-flicker shape: frame 10 (main strike) > frame 8 (initial) > frame 9 (dip)
    assert lit[10][12, 8, 0] > lit[8][12, 8, 0] > lit[9][12, 8, 0]


def test_audit_loop_motion_detects_static_and_two_speed_and_passes_uniform():
    np = pytest.importorskip("numpy")
    # 1. Uniform real motion -> pass
    uniform = [np.full((16, 16, 3), (i * 15) % 200, dtype=np.float32) for i in range(32)]
    rep_ok = cv.audit_loop_motion(uniform, fps=16.0, min_median_motion=1.0)
    assert rep_ok["status"] == "pass"
    assert rep_ok["warnings"] == []

    # 2. Static clip with one bright flash spike -> review (catches frozen background!)
    frozen_with_flash = [np.full((16, 16, 3), 30.0, dtype=np.float32) for _ in range(32)]
    frozen_with_flash[16] = np.full((16, 16, 3), 240.0, dtype=np.float32)
    rep_frozen = cv.audit_loop_motion(frozen_with_flash, fps=16.0, min_median_motion=1.0)
    assert rep_frozen["status"] == "review"
    assert rep_frozen["overall"]["adj_median"] == 0.0
    assert any("nearly static" in w for w in rep_frozen["warnings"])

    # 3. Two-speed clip (slow Half 1, hyper-speed Half 2) -> review
    two_speed = [np.full((16, 16, 3), 50.0 + (i % 2) * 2.0, dtype=np.float32) for i in range(16)] + [
        np.full((16, 16, 3), 50.0 + (i % 2) * 30.0, dtype=np.float32) for i in range(16)
    ]
    rep_split = cv.audit_loop_motion(two_speed, fps=16.0, min_median_motion=1.0)
    assert rep_split["status"] == "review"
    assert any("uneven across halves" in w for w in rep_split["warnings"])


def test_cli_loop_cut_and_audit_end_to_end(tmp_path: Path):
    pytest.importorskip("av")
    np = pytest.importorskip("numpy")
    from PIL import Image

    raw_frames = [
        np.full((32, 32, 3), 100.0 + 30.0 * np.sin(2.0 * np.pi * t / 24.0), dtype=np.float32)
        for t in range(56)
    ]
    raw_mp4 = tmp_path / "raw.mp4"
    cv.write_video_frames(raw_frames, raw_mp4, fps=16.0)

    bolt_png = tmp_path / "bolt.png"
    bolt_arr = np.zeros((32, 32, 3), dtype=np.uint8)
    bolt_arr[4:24, 6:10, :] = 180
    Image.fromarray(bolt_arr).save(bolt_png)

    out_mp4 = tmp_path / "loop.mp4"
    rc = cv.main(
        [
            "loop-cut",
            str(raw_mp4),
            "--output",
            str(out_mp4),
            "--min-len",
            "20",
            "--max-len",
            "28",
            "--blend-frames",
            "4",
            "--flash-layer",
            str(bolt_png),
        ]
    )
    assert rc == 0
    assert out_mp4.exists()

    rc_aud = cv.main(["audit", str(out_mp4), "--min-median", "1.0"])
    assert rc_aud == 0


def _effects_cover(tmp_path: Path, size: int = 96):
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("scipy")
    from PIL import Image

    yy, xx = np.mgrid[0:size, 0:size]
    arr = np.stack([xx * 2, yy * 2, (xx + yy)], axis=-1).clip(0, 255).astype(np.uint8)
    path = tmp_path / "cover.png"
    Image.fromarray(arr).save(path)
    return path, arr.astype(np.float32)


def test_light_curve_is_periodic_bounded_and_events_wrap():
    levels = cv.light_curve({"base": 1.0, "hum": {"depth": 0.12, "cycles": [3, 7], "seed": 4}}, 64)
    assert len(levels) == 64
    assert min(levels) >= 0.88 - 1e-6 and max(levels) <= 1.0 + 1e-6
    assert abs(min(levels) - 0.88) < 1e-6 and abs(max(levels) - 1.0) < 1e-6
    # whole cycles per loop: the step from the last frame back to frame 0 is no bigger than any other step
    steps = [abs(levels[i + 1] - levels[i]) for i in range(63)]
    assert abs(levels[0] - levels[-1]) <= max(steps) + 1e-9
    dark = cv.light_curve({"base": 0.0, "events": [{"frame": 62, "length": 3, "level": 0.7}]}, 64)
    assert dark[62] == dark[63] == dark[0] == 0.7 and dark[1] == 0.0
    assert cv.light_curve({"random_events": {"count": 2, "seed": 9}}, 40) == cv.light_curve({"random_events": {"count": 2, "seed": 9}}, 40)
    with pytest.raises(ValueError, match="cycles"):
        cv.light_curve({"hum": {"cycles": [0]}}, 16)


def test_hold_frames_repeats_and_needs_an_even_split():
    frames = list(range(8))
    assert cv.hold_frames(frames, 2) == [0, 0, 2, 2, 4, 4, 6, 6]
    assert cv.hold_frames(frames, 1) == frames
    with pytest.raises(ValueError, match="multiple of 3"):
        cv.hold_frames(frames, 3)


def test_shadow_must_start_and_end_off_frame():
    with pytest.raises(ValueError, match="fully off frame"):
        cv.shadow_mask((100, 100), {"size": [30, 20], "path": [[10, 50], [140, 50]]}, 0, 16)
    cfg = {"size": [30, 20], "path": [[-40, 50], [140, 50]], "window": [0.25, 0.75], "softness": 0.5}
    assert cv.shadow_mask((100, 100), cfg, 0, 16) is None  # outside the window: the still
    mid = cv.shadow_mask((100, 100), cfg, 8, 16)
    assert mid is not None and mid[50, 50, 0] > 0.9 and mid[0, 0, 0] == 0.0


def test_composite_effects_loop_frame_exactly(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path)
    spec = {
        "base_image": str(cover),
        "fps": 16,
        "frames": 16,
        "turns": [{"center": [48, 48], "degrees": 20, "areas": [{"ellipse": [48, 48, 24, 24], "feather": 2}]}],
        "lights": [{"areas": [{"polygon": [[0, 0], [40, 0], [40, 40], [0, 40]], "feather": 0}],
                    "hum": {"depth": 0.15, "cycles": [2, 5]}}],
        "shadows": [{"size": [30, 30], "path": [[-40, 48], [140, 48]], "window": [0.0, 1.0], "strength": 0.4}],
    }
    captured = {}

    def fake_write(fr, out, fps, crf):
        captured["frames"] = fr

    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    with mock.patch.object(cv, "write_video_frames", side_effect=fake_write):
        res = cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    frames = captured["frames"]
    assert res["frames"] == 16 and res["turns"] == 1 and res["lights"] == 1 and res["shadows"] == 1
    # frame 0: turn at its start angle, shadow off frame; only the light's own level changes it
    lvl0 = cv.light_curve(spec["lights"][0], 16)[0]
    assert np.allclose(frames[0][60:, 60:], arr[60:, 60:], atol=1.0)
    assert np.allclose(frames[0][5, 5], arr[5, 5] * lvl0, atol=1.0)
    # mid-loop the turned area and the shadowed centre differ from the still
    assert not np.allclose(frames[8][48, 30:66], arr[48, 30:66], atol=2.0)
    # the loop closes: one more step after the last frame is frame 0 again (turn and hum are periodic)
    assert np.abs(frames[15] - frames[0]).mean() < np.abs(frames[8] - frames[0]).mean()


def test_composite_lit_image_blends_toward_the_lit_still_and_hold_applies(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    from PIL import Image

    lit = tmp_path / "lit.png"
    Image.new("RGB", (64, 64), (255, 0, 255)).save(lit)
    spec = {
        "base_image": str(cover), "frames": 8, "hold": 2,
        "lights": [{"lit_image": "lit.png", "base": 0.0,
                    "events": [{"frame": 2, "length": 1, "level": 1.0}],
                    "areas": [{"polygon": [[0, 0], [32, 0], [32, 32], [0, 32]], "feather": 0}]}],
    }
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        res = cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    frames = captured["frames"]
    assert res["hold"] == 2
    assert np.allclose(frames[2][10, 10], [255, 0, 255], atol=1.0)
    assert np.allclose(frames[3][10, 10], [255, 0, 255], atol=1.0)  # held from frame 2
    assert np.allclose(frames[0][10, 10], arr[10, 10], atol=1.0)
    bad = dict(spec, lights=[dict(spec["lights"][0], lit_image=str(cover).replace("cover", "missing"))])
    spec_path.write_text(json.dumps(bad), encoding="utf-8")
    assert cv.main(["composite", "--spec", str(spec_path), "--output", str(tmp_path / "x.mp4")]) == 1


def test_spin_scale_swings_out_and_back_and_whole_spins_close():
    assert cv.spin_scale({"degrees": 180}, 0, 16) == 1.0
    assert abs(cv.spin_scale({"degrees": 180}, 8, 16) + 1.0) < 1e-9  # mid-loop: facing the other way
    assert abs(cv.spin_scale({"motion": "spin", "turns": 1}, 4, 16)) < 1e-9  # a quarter turn: edge-on
    assert abs(cv.spin_scale({"motion": "spin", "turns": 2}, 16, 16) - 1.0) < 1e-9
    with pytest.raises(ValueError, match="turns"):
        cv.spin_scale({"motion": "spin", "turns": 0}, 1, 16)


def test_composite_spin_mirrors_the_part_over_its_plate_and_rain_loops(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    from PIL import Image

    still = np.full((64, 64, 3), 100, dtype=np.uint8)
    still[20:24, 32:56] = [250, 0, 0]
    still[30, 10:30] = [100, 100, 100]  # an arrow pointing right of the axis at x=32
    Image.fromarray(still).save(tmp_path / "vane.png")
    Image.new("RGB", (64, 64), (100, 100, 100)).save(tmp_path / "plate.png")
    spec = {
        "base_image": "vane.png", "frames": 16,
        "spins": [{"clean_plate": "plate.png", "axis_x": 32, "degrees": 180, "shade": 0.0,
                   "areas": [{"polygon": [[32, 12], [62, 12], [62, 34], [32, 34]], "feather": 0}]}],
        "rain": [{"count": 40, "cycles": 2, "opacity": 0.5, "seed": 5}],
    }
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        res = cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    assert res["spins"] == 1 and res["rain"] == 1
    no_rain = dict(spec, rain=[])
    spec_path.write_text(json.dumps(no_rain), encoding="utf-8")
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(dry=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    dry = captured["dry"]
    assert dry[0][22, 44, 0] > 240 and dry[0][22, 20, 0] < 120  # frame 0: pointing right
    assert dry[8][22, 20, 0] > 200 and dry[8][22, 44, 0] < 120  # mid-loop: mirrored to the left, plate behind
    # the key takes only the arrow: background inside the loose box never moves with it
    assert abs(dry[8][30, 20, 0] - 100) < 2 and abs(dry[8][16, 44, 0] - 100) < 2
    a0 = cv.rain_layer((64, 64), spec["rain"][0], 0, 16)
    assert np.allclose(a0, cv.rain_layer((64, 64), spec["rain"][0], 16, 16))  # a whole loop on: the same streaks
    assert not np.allclose(a0, cv.rain_layer((64, 64), spec["rain"][0], 3, 16))
    bad = dict(spec, spins=[dict(spec["spins"][0], clean_plate="missing.png")])
    spec_path.write_text(json.dumps(bad), encoding="utf-8")
    assert cv.main(["composite", "--spec", str(spec_path), "--output", str(tmp_path / "x.mp4")]) == 1


def test_reveal_erases_then_wipes_back_in_and_is_whole_at_frame_0():
    np = pytest.importorskip("numpy")
    key = np.zeros((10, 20, 1), dtype=np.float32)
    key[4:6, 0:20] = 1.0
    cfg = {"erase": [0.1, 0.2], "draw": [0.5, 0.9], "direction": "left_to_right", "edge": 2}
    assert np.all(cv.reveal_level(cfg, key, 0, 20) == 1.0)
    assert np.all(cv.reveal_level(cfg, key, 19, 20) == 1.0)
    assert np.all(cv.reveal_level(cfg, key, 6, 20) == 0.0)
    mid = cv.reveal_level(cfg, key, 14, 20)  # part-way through the draw: left drawn, right not yet
    assert mid[5, 0, 0] == 1.0 and mid[5, 19, 0] == 0.0
    with pytest.raises(ValueError, match="erase"):
        cv.reveal_level({"erase": [0.5, 0.6], "draw": [0.2, 0.9]}, key, 0, 20)
    with pytest.raises(ValueError, match="direction"):
        cv.reveal_level(dict(cfg, direction="sideways"), key, 14, 20)


def test_overlapping_regions_keep_each_others_motion(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    a = [np.full((32, 32, 3), 50 + 40 * (i % 2), dtype=np.float32) for i in range(4)]
    b = [np.full((32, 32, 3), 200, dtype=np.float32) for i in range(4)]
    clips = {}
    for name, fr in (("a", a), ("b", b)):
        clips[name] = fr
    spec = {
        "base_image": str(cover), "frames": 4,
        "regions": [
            {"video": "a.mp4", "offset": [0, 0], "feather": 0, "color_match": False},
            {"video": "b.mp4", "offset": [16, 16], "feather": 0, "color_match": False,
             "polygon": [[16, 16], [32, 16], [32, 32], [16, 32]]},
        ],
    }
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (clips[Path(p).stem], 16.0)), \
         mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    fr = captured["frames"]
    # (20, 20) is inside b's rectangle but outside its mask: a's motion must still show there
    assert fr[0][20, 20, 0] != fr[1][20, 20, 0]
    assert fr[0][40, 40, 0] == 200.0  # inside b's mask


def test_sprite_crosses_off_frame_to_off_frame_and_keys_its_background(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    from PIL import Image

    sprite = Image.new("RGB", (16, 16), (255, 0, 255))
    for y in range(4, 12):
        for x in range(4, 12):
            sprite.putpixel((x, y), (10, 200, 10) if x != 8 else (150, 60, 150))  # one magenta-tinted column
    sprite.save(tmp_path / "weed.png")
    cfg = {"image": "weed.png", "key_color": [255, 0, 255], "path": [[-20, 40], [84, 40]],
           "window": [0.25, 0.75], "bounces": 2, "bounce": 6}
    with pytest.raises(ValueError, match="fully off frame"):
        cv.sprite_pose(dict(cfg, path=[[5, 40], [84, 40]]), (16, 16), (64, 64), 0, 16)
    assert cv.sprite_pose(cfg, (16, 16), (64, 64), 0, 16) is None
    spec = {"base_image": str(cover), "frames": 16, "sprites": [cfg]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        res = cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    fr = captured["frames"]
    assert res["sprites"] == 1
    assert np.allclose(fr[0], arr, atol=1.0) and np.allclose(fr[15], arr, atol=1.0)  # off frame: the still
    assert not (fr[8][:, :, 2] > 250).any()  # no magenta left from the key
    green = (fr[8][..., 1] > 150) & (fr[8][..., 0] < 60)
    assert green.any()
    rgb, alpha = cv.load_sprite(tmp_path / "weed.png", {"key_color": [255, 0, 255]})
    assert alpha[6, 8] == 1.0 and rgb[6, 8, 0] <= rgb[6, 8, 1] + 1  # despilled: no magenta cast left


def test_rain_covers_the_whole_frame_at_either_slant():
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    for angle in (-30, 30):
        cfg = {"count": 600, "cycles": 2, "angle": angle, "length": 20, "seed": 4, "blur": 0}
        acc = sum(cv.rain_layer((120, 120), cfg, i, 8) for i in range(8))[..., 0]
        thirds = [acc[:, :40].sum(), acc[:, 40:80].sum(), acc[:, 80:].sum()]
        assert min(thirds) > 0.5 * max(thirds), (angle, thirds)


def test_flick_rests_outside_its_window_and_warp_axes_scale_apart():
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("scipy")
    still = np.zeros((40, 40, 3), dtype=np.float32)
    still[10:30, 19:21] = 255.0  # a vertical bar
    mask = np.ones((40, 40, 1), dtype=np.float32)
    cfg = {"center": [20, 30], "degrees": 30, "motion": "flick", "window": [0.25, 0.5]}
    assert np.array_equal(cv.apply_turn(still.copy(), still, cfg, mask, 0, 20), still)
    assert not np.allclose(cv.apply_turn(still.copy(), still, cfg, mask, 7, 20), still)
    chest = {"sway_px": 6.0, "breath_px": 3.0,
             "targets": [{"center": [20, 20], "radius": [8, 8], "sway_scale": 0.0, "breath_scale": 1.0}]}
    moved = cv.apply_sync_warp(still, chest, 5, 20)  # a quarter loop: full sway, zero breath
    assert np.allclose(moved, still, atol=1e-3)  # sway scaled to 0: nothing moves sideways


def test_ripples_move_inside_their_area_only_and_close_the_loop():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("PIL")
    rng = np.random.default_rng(0)
    still = rng.uniform(0, 255, (48, 48, 3)).astype(np.float32)
    mask = cv.make_area_mask((48, 48), {"polygon": [[0, 24], [48, 24], [48, 48], [0, 48]], "feather": 0})
    cfg = {"amplitude": 3, "wavelength": 10, "cycles": 2}
    f0 = cv.apply_ripples(still, mask, cfg, 0, 16)
    f4 = cv.apply_ripples(still, mask, cfg, 4, 16)
    f16 = cv.apply_ripples(still, mask, cfg, 16, 16)
    assert np.allclose(f0[:20], still[:20])  # outside the area: untouched
    assert not np.allclose(f4[30:], f0[30:])
    assert np.allclose(f16, f0, atol=1e-3)  # a whole loop on: the same frame
    with pytest.raises(ValueError, match="cycles"):
        cv.apply_ripples(still, mask, {"cycles": 0}, 1, 16)


def test_turn_takes_its_pixels_from_a_source_image(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    from PIL import Image

    Image.new("RGB", (64, 64), (0, 255, 0)).save(tmp_path / "src.png")
    spec = {"base_image": str(cover), "frames": 8,
            "turns": [{"center": [32, 32], "degrees": 90, "source": "src.png",
                       "areas": [{"ellipse": [32, 32, 10, 10], "feather": 0}]}]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    fr = captured["frames"]
    assert np.allclose(fr[3][32, 32], [0, 255, 0], atol=1.0)  # inside the area: the source
    assert np.allclose(fr[3][5, 5], arr[5, 5], atol=1.0)  # outside: the cover


def test_sync_warp_cycles_repeat_within_the_loop():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    rng = np.random.default_rng(1)
    still = rng.uniform(0, 255, (32, 32, 3)).astype(np.float32)
    cfg = {"sway_px": 4.0, "breath_px": 0.0, "cycles": 2, "targets": [{"center": [16, 16], "radius": [10, 10]}]}
    assert np.allclose(cv.apply_sync_warp(still, cfg, 2, 16), cv.apply_sync_warp(still, cfg, 10, 16), atol=1e-4)  # half a loop on: the same
    assert not np.allclose(cv.apply_sync_warp(still, cfg, 2, 16), still)
    with pytest.raises(ValueError, match="cycles"):
        cv.apply_sync_warp(still, dict(cfg, cycles=0), 1, 16)


def test_steam_rises_inside_its_plume_and_closes_the_loop():
    np = pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    cfg = {"source": [32, 60], "width": 12, "height": 40, "cycles": 1, "seed": 2, "blur": 0}
    a0 = cv.steam_layer((64, 64), cfg, 0, 20)
    assert np.allclose(a0, cv.steam_layer((64, 64), cfg, 20, 20), atol=1e-5)  # one loop on: the same
    assert not np.allclose(a0, cv.steam_layer((64, 64), cfg, 5, 20))
    assert a0[61:, :].max() == 0.0  # nothing below the rim
    assert a0[:, :5].max() < 1e-3 and a0.max() > 0.1  # inside a plume over the cup
    with pytest.raises(ValueError, match="cycles"):
        cv.steam_layer((64, 64), dict(cfg, cycles=0), 0, 20)


def test_shadow_turns_and_stays_inside_its_areas():
    np = pytest.importorskip("numpy")
    area = [{"polygon": [[0, 0], [20, 0], [20, 20], [0, 20]], "feather": 0}]
    cfg = {"size": [12, 4], "angle": 90, "path": [[-10, 10], [40, 10]], "window": [0, 1], "areas": area}
    m = cv.shadow_mask((64, 64), cfg, 5, 20)
    ys, xs = np.nonzero(m[..., 0] > 0.5)
    assert np.ptp(ys) > np.ptp(xs)  # turned a quarter: tall, not wide
    with pytest.raises(ValueError, match="its areas"):
        cv.shadow_mask((64, 64), dict(cfg, path=[[10, 10], [40, 10]]), 0, 20)


def test_region_speed_plays_every_other_frame_and_repeats_to_fill(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    clip = [np.full((16, 16, 3), 10.0 * i, dtype=np.float32) for i in range(9)]
    spec = {"base_image": str(cover), "frames": 8,
            "regions": [{"video": "a.mp4", "offset": [0, 0], "feather": 0, "color_match": False, "speed": 2}]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (clip, 16.0)), \
         mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    seen = [float(f[8, 8, 0]) for f in captured["frames"]]
    assert seen == [0.0, 20.0, 40.0, 60.0, 0.0, 20.0, 40.0, 60.0]  # 9 frames -> 5 -> 4, played twice
    spec["frames"] = 7
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (clip, 16.0)), \
         pytest.raises(ValueError, match="repeat evenly"):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")


def test_light_exclude_keeps_a_steady_area_out_of_the_flicker(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    spec = {"base_image": str(cover), "frames": 4,
            "lights": [{"areas": [{"polygon": [[0, 0], [64, 0], [64, 64], [0, 64]], "feather": 0}],
                        "exclude": [{"polygon": [[0, 0], [20, 0], [20, 20], [0, 20]], "feather": 0}],
                        "base": 0.5}]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    fr = captured["frames"][1]
    assert np.allclose(fr[10, 10], arr[10, 10], atol=1.0)  # excluded: steady
    assert np.allclose(fr[40, 40], arr[40, 40] * 0.5, atol=1.0)  # dimmed


def test_area_can_be_a_mask_image_beside_the_spec(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    from PIL import Image

    m = Image.new("L", (64, 64), 0)
    m.paste(255, (0, 0, 20, 64))
    m.save(tmp_path / "water.png")
    spec = {"base_image": str(cover), "frames": 4,
            "lights": [{"areas": [{"mask": "water.png", "feather": 0}], "base": 0.5}]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    fr = captured["frames"][0]
    assert np.allclose(fr[30, 10], arr[30, 10] * 0.5, atol=1.0)
    assert np.allclose(fr[30, 40], arr[30, 40], atol=1.0)
    with pytest.raises(ValueError, match="the cover is"):
        Image.new("L", (32, 32), 0).save(tmp_path / "small.png")
        cv.make_area_mask((64, 64), {"mask": str(tmp_path / "small.png")})


def test_turn_over_a_clean_plate_moves_the_part_not_its_background(tmp_path: Path):
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("scipy")
    from PIL import Image

    yy, xx = np.mgrid[0:64, 0:64]
    bg = np.stack([xx * 4, yy * 4, (xx + yy) * 2], -1).astype(np.uint8)
    still = bg.copy()
    still[30:50, 30:34] = [250, 250, 0]  # a bar hanging from (32, 10)
    Image.fromarray(still).save(tmp_path / "cover.png")
    Image.fromarray(bg).save(tmp_path / "plate.png")
    spec = {"base_image": "cover.png", "frames": 8,
            "turns": [{"motion": "sway", "center": [32, 10], "degrees": 20, "clean_plate": "plate.png",
                       "areas": [{"polygon": [[10, 10], [54, 10], [54, 60], [10, 60]], "feather": 0}]}]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    fr = captured["frames"][2]  # swung out
    assert np.allclose(fr[15, 50], bg[15, 50], atol=2.0)  # background inside the area stays put
    assert np.allclose(fr[45, 32], bg[45, 32], atol=30.0)  # the bar has swung away; the plate shows
    assert np.allclose(captured["frames"][0][40, 32], [250, 250, 0], atol=2.0)


def test_region_runs_a_list_of_clips_end_to_end(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    clips = {"in": [np.full((16, 16, 3), v, dtype=np.float32) for v in (0, 10, 20)],
             "out": [np.full((16, 16, 3), v, dtype=np.float32) for v in (20, 10, 0)]}
    spec = {"base_image": str(cover),
            "regions": [{"video": ["in.mp4", "out.mp4"], "offset": [0, 0], "feather": 0, "color_match": False,
                         "drop_last": True}], "drop_last_frame": True}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (clips[Path(p).stem], 16.0)), \
         mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    assert [float(f[8, 8, 0]) for f in captured["frames"]] == [0.0, 10.0, 20.0, 10.0]


def test_region_played_once_rests_on_its_first_frame(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    clip = [np.full((16, 16, 3), v, dtype=np.float32) for v in (0, 10, 20, 30, 20, 10, 0)]
    spec = {"base_image": str(cover), "frames": 8,
            "regions": [{"video": "a.mp4", "offset": [0, 0], "feather": 0, "color_match": False,
                         "speed": 2, "once": True, "start": 2}]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (clip, 16.0)), \
         mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    assert [float(f[8, 8, 0]) for f in captured["frames"]] == [0.0, 0.0, 0.0, 20.0, 20.0, 0.0, 0.0, 0.0]
    spec["regions"][0]["start"] = 6
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (clip, 16.0)), \
         pytest.raises(ValueError, match="the loop has 8"):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")


def test_region_clip_can_play_reversed(tmp_path: Path):
    np = pytest.importorskip("numpy")
    cover, arr = _effects_cover(tmp_path, size=64)
    clip = [np.full((16, 16, 3), v, dtype=np.float32) for v in (20, 10, 0)]
    spec = {"base_image": str(cover), "frames": 4,
            "regions": [{"video": [{"file": "up.mp4", "reverse": True}, "up.mp4"], "offset": [0, 0],
                         "feather": 0, "color_match": False}]}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    captured = {}
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (list(clip), 16.0)), \
         mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        cv.composite_from_spec(spec_path, tmp_path / "out.mp4")
    assert [float(f[8, 8, 0]) for f in captured["frames"]] == [0.0, 10.0, 20.0, 10.0]


def test_motion_map_paints_only_what_moves(tmp_path: Path):
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    from PIL import Image

    frames = [np.full((32, 32, 3), 100.0, dtype=np.float32) for _ in range(6)]
    for i, f in enumerate(frames):
        f[4:10, 4:10] = 40.0 * (i % 2) + 100.0  # one small square flickers
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (frames, 16.0)):
        res = cv.motion_map(tmp_path / "v.mp4", tmp_path / "m.png")
    img = np.asarray(Image.open(tmp_path / "m.png"), dtype=np.float32)
    assert img[6, 6, 0] > 200 and img[20, 20, 0] < 60  # red where it moves, dim where it doesn't
    assert abs(res["moving_share"] - 36 / 1024) < 1e-3


pytest.as_unittest(globals(), "ComfyUIVideoTest")


if __name__ == "__main__":
    unittest.main()
