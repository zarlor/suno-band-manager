"""Unit tests for comfyui_video.py (headless ComfyUI + Wan 2.2 local video toolkit)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest import mock

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import comfyui_video as cv  # noqa: E402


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
