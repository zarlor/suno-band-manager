"""Unit tests for loop_fx.py (2.5D loop effects) and the subcommands that drive it from comfyui_video.py."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-visuals-director" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import comfyui_video as cv  # noqa: E402
import loop_fx as fx  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pytest_shim as pytest  # noqa: E402


def _need():
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    pytest.importorskip("scipy")
    return np


def _cover(tmp_path: Path, size: int = 64):
    np = _need()
    from PIL import Image

    yy, xx = np.mgrid[0:size, 0:size]
    arr = np.stack([xx * 3, yy * 3, (xx + yy) * 2], axis=-1).clip(0, 255).astype(np.uint8)
    Image.fromarray(arr).save(tmp_path / "cover.png")
    return arr.astype(np.float32)


def _depth(tmp_path: Path, size: int = 64, near_box=(20, 20, 44, 44)):
    np = _need()
    from PIL import Image

    d = np.zeros((size, size), dtype=np.uint8)
    x0, y0, x1, y1 = near_box
    d[y0:y1, x0:x1] = 255
    Image.fromarray(d).save(tmp_path / "depth.png")
    return d


def _run(spec_path: Path):
    captured = {}
    with mock.patch.object(cv, "write_video_frames", side_effect=lambda fr, out, fps, crf: captured.update(frames=fr)):
        res = cv.composite_from_spec(spec_path, spec_path.parent / "out.mp4")
    return res, captured["frames"]


def _spec(tmp_path: Path, **blocks):
    spec = {"base_image": "cover.png", "frames": 16, **blocks}
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


# --- parallax ---


def test_parallax_starts_still_closes_the_loop_and_moves_near_more_than_far(tmp_path: Path):
    np = _need()
    arr = _cover(tmp_path)
    _depth(tmp_path)
    res, frames = _run(_spec(tmp_path, depth="depth.png",
                             parallax={"amount": [6, 0], "motion": "sway", "overscan": 0}))
    assert res["parallax"] is True
    assert np.allclose(frames[0], arr, atol=1.0)  # no offset at frame 0, and overscan 0: the still
    mid = frames[4]  # a quarter loop: full sway to one side
    assert abs(float(mid[32, 32, 0]) - float(arr[32, 32, 0])) > 10  # near patch moved
    assert abs(float(mid[5, 5, 0]) - float(arr[5, 5, 0])) < 1.0  # far corner held (focus 0)
    assert np.allclose(fx.parallax_offsets({"amount": [6, 3]}, 16, 16), fx.parallax_offsets({"amount": [6, 3]}, 0, 16))


def test_parallax_needs_depth_and_a_known_motion(tmp_path: Path):
    _cover(tmp_path)
    with pytest.raises(ValueError, match="depth"):
        _run(_spec(tmp_path, parallax={"amount": [4, 2]}))
    with pytest.raises(ValueError, match="motion"):
        fx.parallax_offsets({"motion": "spiral"}, 1, 16)


def test_parallax_overscan_covers_the_largest_move():
    ov = fx.parallax_overscan({"amount": [10, 4], "motion": "orbit"}, (512, 512))
    assert ov >= 10  # orbit reaches 2·ay = 8 vertically, 10 sideways


# --- chains ---


def test_chain_pose_keeps_segment_lengths_and_the_tip_follows_through():
    np = _need()
    rest = fx.resample_polyline([[50, 10], [50, 90]], 8)
    assert np.allclose(np.diff(rest[:, 1]), 10.0)
    pose = fx.chain_pose(rest, {"degrees": 20, "lag": 0.5}, 4, 16)
    assert np.allclose(np.linalg.norm(np.diff(pose, axis=0), axis=1), 10.0, atol=1e-4)
    assert np.allclose(pose[0], rest[0])  # the anchor holds
    assert abs(pose[-1][0] - 50) > abs(pose[2][0] - 50)  # the tip swings further than the root
    assert np.allclose(fx.chain_pose(rest, {"degrees": 20}, 16, 16), fx.chain_pose(rest, {"degrees": 20}, 0, 16))
    with pytest.raises(ValueError, match="two points"):
        fx.resample_polyline([[1, 1]], 4)


def test_composite_chain_swings_the_cord_over_its_plate(tmp_path: Path):
    np = _need()
    from PIL import Image

    still = np.full((64, 64, 3), 100, dtype=np.uint8)
    still[8:50, 31:34] = [240, 20, 20]  # a cord hanging from (32, 8)
    still[50:58, 28:37] = [20, 20, 240]  # something hanging from its end
    Image.fromarray(still).save(tmp_path / "cover.png")
    Image.new("RGB", (64, 64), (100, 100, 100)).save(tmp_path / "plate.png")
    spec = _spec(tmp_path, chains=[{
        "clean_plate": "plate.png", "points": [[32, 8], [32, 50]], "segments": 6, "degrees": 25,
        "lag": 0.3, "reach": 12, "areas": [{"polygon": [[20, 4], [44, 4], [44, 62], [20, 62]], "feather": 0}]}])
    res, frames = _run(spec)
    assert res["chains"] == 1
    swung = frames[4]
    red = np.nonzero((swung[..., 0] > 200) & (swung[..., 2] < 80))
    assert len(red[1]) and np.ptp(red[1]) > 4  # the cord now leans: its pixels spread across columns
    blue = np.nonzero((swung[..., 2] > 200) & (swung[..., 0] < 80))
    assert len(blue[1]) and abs(float(np.mean(blue[1])) - 32.0) > 2  # the hanging end rides with it
    assert abs(float(swung[30, 5, 0]) - 100) < 1  # background outside the chain untouched


# --- particles ---


def test_particles_close_the_loop_and_hide_behind_nearer_scenery():
    np = _need()
    field = fx.particle_field((64, 64), {"kind": "embers", "count": 80, "seed": 3, "glow": 0, "layers": [0.5]})
    a0 = fx.particle_frame((64, 64), field, 0, 16)
    assert np.allclose(a0[0][0], fx.particle_frame((64, 64), field, 16, 16)[0][0])
    assert not np.allclose(a0[0][0], fx.particle_frame((64, 64), field, 3, 16)[0][0])
    depth = np.zeros((64, 64), dtype=np.float32)
    depth[:, :32] = 1.0  # left half is nearer than the particles' layer
    hidden = fx.particle_frame((64, 64), field, 0, 16, depth)[0][0]
    assert hidden[:, :28].max() < 1e-3 and hidden[:, 36:].max() > 0.1
    with pytest.raises(ValueError, match="kind"):
        fx.particle_field((64, 64), {"kind": "confetti"})


def test_anchored_particles_show_in_front_of_a_near_object(tmp_path: Path):
    np = _need()
    arr = _cover(tmp_path)
    _depth(tmp_path)  # the centre patch is near (white)
    blocks = {"depth": "depth.png", "particles": [{"kind": "embers", "count": 120, "seed": 5, "glow": 0,
                                                    "areas": [{"polygon": [[20, 20], [44, 20], [44, 44], [20, 44]], "feather": 0}]}]}
    _, hidden = _run(_spec(tmp_path, **blocks))
    assert np.abs(np.stack(hidden)[:, 22:42, 22:42] - arr[22:42, 22:42]).max() < 1.0  # default layers: behind it
    blocks["particles"][0]["anchor"] = [32, 32]
    _, shown = _run(_spec(tmp_path, **blocks))
    assert np.abs(np.stack(shown)[:, 22:42, 22:42] - arr[22:42, 22:42]).max() > 20  # anchored: in front of it
    assert np.allclose(fx.anchored_layers(np.full((8, 8), 0.5, dtype=np.float32), [4, 4]), [0.44, 0.53, 0.56])
    with pytest.raises(ValueError, match="outside"):
        fx.anchored_layers(np.zeros((8, 8), dtype=np.float32), [20, 4])


def test_particles_with_bounds_are_born_and_wrap_inside_them():
    np = _need()
    field = fx.particle_field((100, 100), {"kind": "embers", "count": 30, "glow": 0, "sway": 0, "layers": [0.5]},
                              bounds=(40, 50, 60, 90))
    a = fx.particle_frame((100, 100), field, 5, 16)[0][0][..., 0]
    ys, xs = np.nonzero(a > 0.05)
    assert len(xs) and xs.min() >= 35 and xs.max() <= 65
    assert ys.min() >= 50 - 17 and ys.max() <= 90 + 17  # within the box, give or take the wrap margin


def test_composite_particles_add_glow(tmp_path: Path):
    np = _need()
    arr = _cover(tmp_path)
    res, frames = _run(_spec(tmp_path, particles=[{"kind": "dust", "count": 40, "seed": 1}]))
    assert res["particles"] == 1
    assert (frames[2] - arr).max() > 5 and (frames[2] - arr).min() > -1  # add blend only brightens


# --- relight ---


def test_normals_from_depth_face_the_viewer_and_tilt_on_slopes():
    np = _need()
    flat = fx.normals_from_depth(np.zeros((32, 32), dtype=np.float32), blur=0)
    assert np.allclose(flat[..., 2], 1.0)
    ramp = np.tile(np.linspace(0, 1, 32, dtype=np.float32), (32, 1))  # nearer to the right
    n = fx.normals_from_depth(ramp, blur=0)
    assert n[16, 16, 0] < 0  # the surface faces left, away from where it rises
    enc = fx.normals_to_image(n)
    assert np.allclose(fx.normals_from_image(enc), n, atol=0.02)


def test_relight_light_moves_and_brightens_its_side(tmp_path: Path):
    np = _need()
    arr = _cover(tmp_path)
    _depth(tmp_path)
    spec = _spec(tmp_path, depth="depth.png", relight={
        "ambient": 0.8, "lights": [{"sway": [[0, 32], [63, 32]], "intensity": 0.8, "height": 20, "radius": 30}]})
    res, frames = _run(spec)
    assert res["relight"] == 1
    gain0 = frames[0][32, 4, 1] / max(arr[32, 4, 1], 1)
    gain8 = frames[8][32, 4, 1] / max(arr[32, 4, 1], 1)
    assert gain0 > gain8  # the light starts on the left and has moved right by mid-loop
    assert np.allclose(fx.light_position({"orbit": [10, 10, 5, 5]}, 0, 8), fx.light_position({"orbit": [10, 10, 5, 5]}, 8, 8))
    with pytest.raises(ValueError, match="orbit"):
        fx.light_position({}, 0, 8)


def test_relight_needs_normals_or_depth(tmp_path: Path):
    _cover(tmp_path)
    with pytest.raises(ValueError, match="normal_map"):
        _run(_spec(tmp_path, relight={"lights": [{"position": [1, 1]}]}))


# --- film ---


def test_cube_parse_identity_and_film_steps_with_hold(tmp_path: Path):
    np = _need()
    n = 2
    rows = [f"{r} {g} {b}" for b in (0, 1) for g in (0, 1) for r in (0, 1)]
    (tmp_path / "id.cube").write_text("TITLE \"id\"\nLUT_3D_SIZE 2\n" + "\n".join(rows) + "\n", encoding="utf-8")
    lut = fx.parse_cube((tmp_path / "id.cube").read_text(encoding="utf-8"))
    assert lut.shape == (n, n, n, 3)
    frame = np.full((8, 8, 3), 120.0, dtype=np.float32)
    frame[..., 0] = 30.0
    assert np.allclose(fx.apply_cube(frame, lut, 1.0), frame, atol=0.5)
    with pytest.raises(ValueError, match="LUT_3D_SIZE"):
        fx.parse_cube("1 2 3\n")
    arr = _cover(tmp_path)
    res, frames = _run(_spec(tmp_path, hold=2, film={"gate_weave": 1.5, "grain": 4, "lut": "id.cube", "seed": 2}))
    assert res["film"] is True
    assert np.allclose(frames[0], frames[1]) and not np.allclose(frames[1], frames[2])  # weave and grain step on twos


def test_halation_glows_round_highlights_only():
    np = _need()
    frame = np.full((40, 40, 3), 60.0, dtype=np.float32)
    frame[18:22, 18:22] = 255.0
    out = fx.apply_film(frame, {"halation": 0.5, "halation_radius": 4}, 0)
    assert out[16, 20, 0] > frame[16, 20, 0] + 5 and abs(out[2, 2, 0] - 60.0) < 0.5


# --- clean plates and keys ---


def test_inpaint_changes_only_the_masked_area_and_fill_confines_a_repaint():
    np = _need()
    pytest.importorskip("cv2")
    img = np.full((40, 40, 3), 90.0, dtype=np.float32)
    img[15:25, 15:25] = [250, 10, 10]
    mask = np.zeros((40, 40), dtype=np.float32)
    mask[13:27, 13:27] = 1.0
    out = fx.inpaint(img, mask, feather=0, grain=False)
    assert abs(out[20, 20, 0] - 90) < 15  # the red part is gone
    assert np.allclose(out[2, 2], img[2, 2])  # outside: untouched
    repaint = np.full((40, 40, 3), 200.0, dtype=np.float32)  # a provider that also changed everything else
    confined = fx.inpaint(img, mask, fill=repaint, feather=0)
    assert np.allclose(confined[20, 20], 200.0) and np.allclose(confined[2, 2], 90.0)


def test_borrowed_texture_copies_the_weave_but_not_a_lone_mark():
    np = _need()
    rng = np.random.default_rng(0)
    img = np.full((60, 60, 3), 100.0, dtype=np.float32) + rng.normal(0, 3, (60, 60, 1))
    img[30, 5] = 255.0  # a star in the patch beside the hole
    hole = np.zeros((60, 60), dtype=bool)
    hole[25:35, 20:30] = True
    tex = fx.borrowed_texture(img, hole)
    assert tex[~hole].max() == 0  # nothing lands outside the hole
    inside = tex[hole]
    assert inside.std() > 0.5  # the weave comes across
    assert np.abs(inside).max() < 20  # the star does not
    full = np.ones((10, 10), dtype=bool)
    assert fx.borrowed_texture(np.zeros((10, 10, 3), dtype=np.float32), full).max() == 0  # no room: none


def test_cleanplate_cli_from_boxes(tmp_path: Path):
    np = _need()
    pytest.importorskip("cv2")
    arr = _cover(tmp_path)
    rc = cv.main(["cleanplate", "--image", str(tmp_path / "cover.png"), "-o", str(tmp_path / "plate.png"),
                  "--boxes", "10,10,8,8", "--feather", "0", "--no-grain"])
    assert rc == 0
    from PIL import Image

    plate = np.asarray(Image.open(tmp_path / "plate.png"), dtype=np.float32)
    assert np.allclose(plate[50, 50], arr[50, 50], atol=1.0)
    assert cv.main(["cleanplate", "--image", str(tmp_path / "cover.png"), "-o", str(tmp_path / "p2.png")]) == 1
    big = cv.run_cleanplate(tmp_path / "cover.png", tmp_path / "p3.png", boxes="5,5,40,40", grain=False)
    assert "warning" in big and big["erased_span_px"] >= 40
    small = cv.run_cleanplate(tmp_path / "cover.png", tmp_path / "p4.png", boxes="5,5,40,40",
                              fill=tmp_path / "cover.png")
    assert "warning" not in small  # a provider's repaint is the fix the warning asks for


def test_plate_key_can_take_a_matte_mask(tmp_path: Path):
    np = _need()
    from PIL import Image

    m = np.zeros((16, 16), dtype=np.uint8)
    m[4:8, 4:8] = 255
    Image.fromarray(m).save(tmp_path / "m.png")
    still = np.zeros((16, 16, 3), dtype=np.float32)
    key = cv.plate_key(still, still, {"mask": str(tmp_path / "m.png"), "grow": 0})
    assert key[5, 5, 0] == 1.0 and key[12, 12, 0] == 0.0


# --- ComfyUI graphs (no server) ---


def test_depth_and_matte_graphs_use_stock_nodes_and_check_sizes():
    d = cv.build_depth_workflow("in.png", resolution=1008)
    assert [d[k]["class_type"] for k in sorted(d)] == ["LoadImage", "LoadDA3Model", "DA3Inference", "DA3Render", "SaveImage"]
    assert d["3"]["inputs"]["mode"] == "mono" and d["4"]["inputs"]["output"] == "depth"
    with pytest.raises(ValueError, match="multiple of 14"):
        cv.build_depth_workflow("in.png", resolution=1000)
    assert d["4"]["inputs"]["output.normalization"] == "v2_style"
    with pytest.raises(ValueError, match="normalization"):
        cv.build_depth_workflow("in.png", normalization="raw")
    m = cv.build_matte_workflow("in.png")
    assert [m[k]["class_type"] for k in sorted(m)] == ["LoadImage", "LoadBackgroundRemovalModel", "RemoveBackground", "MaskToImage", "SaveImage"]
    with pytest.raises(ValueError, match="multiple of 32"):
        cv.build_matte_workflow("in.png", resolution=1000)


def test_missing_model_names_the_download():
    pytest.importorskip("requests")
    info = {"LoadDA3Model": {"input": {"required": {"model_name": [["other.safetensors"], {}]}}}}
    resp = mock.Mock()
    resp.json.return_value = info
    with mock.patch("requests.get", return_value=resp), pytest.raises(RuntimeError, match="huggingface.co"):
        cv.require_comfy_model("x:1", "LoadDA3Model", "model_name", cv.DEPTH_MODEL, "geometry_estimation", cv.DEPTH_MODEL_URL)


# --- review ---


def test_review_builds_the_reviewer_folder(tmp_path: Path):
    np = _need()
    frames = [np.full((48, 48, 3), 100.0, dtype=np.float32) for _ in range(12)]
    for i, f in enumerate(frames):
        f[10:20, 10:20] = 100.0 + 60.0 * (i % 3)
    with mock.patch.object(cv, "read_video_frames", side_effect=lambda p: (frames, 16.0)):
        rep = cv.review_loop(tmp_path / "v.mp4", tmp_path / "rev", count=6, thumb=24)
    assert rep["boxes"] and rep["boxes"][0][0] <= 10 and rep["boxes"][0][1] <= 10
    for key in ("contact_sheet", "thumbs", "motion_map", "motion_thumb"):
        assert Path(rep[key]).exists()
    assert rep["crops"] and rep["closure"] and (tmp_path / "rev" / "review.json").exists()
    assert rep["thumb_size"] == [24, 24]
    assert len(rep["box_shifts"]) == len(rep["boxes"])


def test_box_shift_measures_a_whole_part_move():
    np = _need()
    rng = np.random.default_rng(1)
    base = rng.uniform(0, 255, (64, 64, 3)).astype(np.float32)
    frames = [np.roll(base, k, axis=1) for k in (0, 2, 4, 6)]
    assert abs(cv.box_shift(frames, (0, 0, 64, 64), [0, 1, 2, 3]) - 6.0) < 1.0


pytest.as_unittest(globals(), "LoopFxTest")


if __name__ == "__main__":
    unittest.main()
