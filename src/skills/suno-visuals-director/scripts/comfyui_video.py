#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["av", "numpy", "opencv-python-headless", "pillow", "requests", "scipy", "websocket-client"]
# ///
"""Headless local ComfyUI + Wan 2.2 I2V-14B CLI toolkit for suno-visuals-director.

Zero GUI required. Drives ComfyUI's REST + WebSocket API (`127.0.0.1:8188`) with
100% stock ComfyUI nodes for:
  - `preflight`: verify GPU/VRAM, stock Wan 2.2 nodes, and model files
  - `animate`:   render draft (4-step LightX2V LoRA) or quality (20-step full CFG)
                 clips, native seamless loops (`--loop`), or shot-to-shot bridges (`--end-image`)
  - `frames`:    extract labeled keyframes + a visual-review contact sheet
  - `composite`: merge isolated regional-crop MP4s onto a native-res still cover with
                 feathered polygon masks, Frame-0 color matching, tail-wrap looping,
                 and optional mathematically synchronized mirror/reflection warps; plus
                 render-free, frame-exact loop effects: `turns` (a masked area turning or
                 swaying), `spins` (a part turning about a vertical axis over a clean plate),
                 `reveals` (a drawn part erasing and redrawing itself over a clean plate),
                 `sprites` (a cut-out crossing the frame, rolling and bouncing),
                 `ripples` (reflections on water wobbling in travelling waves),
                 `lights` (a light and everything it lights flickering on one curve),
                 `shadows` (a soft shadow crossing the frame), `rain` and `hold` (stop-motion);
                 and the 2.5D blocks in `loop_fx.py`: `parallax` (a camera drifting over a depth
                 map), `chains` (a cord or chain swinging over a clean plate), `particles` (embers,
                 dust, snow in depth layers), `relight` (lights moving over flat art) and `film`
  - `assemble`:  stitch timed clips/stills from `plan.json` + mux master audio into a
                 full-song H.264 + AAC MP4 using PyAV (no system `ffmpeg` required)
  - `batch`:     render every shot of `plan.json` in order (hero shots in quality mode,
                 `leads_into_shot_id` bridges), resumable: existing non-empty clips are skipped
                 unless a drafted shot has since become a hero
  - `loop-cut`:  cut an optimal seamless cycle from a longer clip, with an optional flash layer
  - `flash-extract`: lift a flash layer as max(0, original - clean) inside a strike box
  - `crop`:      cut a Wan-valid (multiple-of-16) region from a cover and stub its composite spec
  - `audit`:     velocity/seam audit of a loop
  - `review`:    the review folder a fresh reviewer grades: frames, thumbnails, motion map,
                 2x crops of the moving parts, loop closure and the audit
  - `depth`:     a depth map of a still (Depth Anything 3 on the ComfyUI server)
  - `matte`:     a part's mask and cut-out (BiRefNet background removal on the ComfyUI server)
  - `normals`:   a normal map from a depth map, for `relight`
  - `cleanplate`: erase a masked part (OpenCV fill, or an image provider's repaint confined to the mask)

Network: talks only to the local ComfyUI daemon given by `--server`; it renders there.
JSON results go to stdout; render progress goes to stderr.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import loop_fx as fx  # noqa: E402  (the 2.5D effects and still-image tools beside this script)

DEFAULT_MODELS = {
    "clip": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
    "vae": "wan_2.1_vae.safetensors",
    "unet_high": "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors",
    "unet_low": "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors",
    "lora_high": "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors",
    "lora_low": "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors",
}

REQUIRED_STOCK_NODES = (
    "CLIPLoader",
    "VAELoader",
    "UNETLoader",
    "LoraLoaderModelOnly",
    "ModelSamplingSD3",
    "LoadImage",
    "CLIPTextEncode",
    "WanImageToVideo",
    "WanFirstLastFrameToVideo",
    "KSamplerAdvanced",
    "VAEDecode",
    "CreateVideo",
    "SaveVideo",
)

DEFAULT_NEGATIVE = (
    "static frozen image, blurry details, low quality, worst quality, JPEG artifacts, "
    "text, subtitles, watermark, camera drift, distorted limbs, flickering artifacts"
)


def validate_dimensions(width: int, height: int, frames: int) -> None:
    """Enforce Wan 2.2 latent geometry constraints (width/height % 16 == 0, frames % 4 == 1)."""
    if width < 64 or height < 64 or width % 16 != 0 or height % 16 != 0:
        raise ValueError(
            f"width ({width}) and height ({height}) must be >= 64 and multiples of 16 for Wan 2.2."
        )
    if frames < 5 or (frames - 1) % 4 != 0:
        raise ValueError(
            f"frames ({frames}) must satisfy (frames - 1) % 4 == 0 (e.g., 49, 65, 81) for Wan 2.2."
        )


def resolve_mode_defaults(
    mode: str,
    steps: int | None,
    split_step: int | None,
    cfg: float | None,
    use_lora: bool | None,
) -> tuple[int, int, float, bool]:
    """Resolve draft vs quality sampler presets while honoring explicit CLI overrides."""
    if mode == "draft":
        d_steps, d_split, d_cfg, d_lora = 4, 2, 1.0, True
    elif mode == "quality":
        d_steps, d_split, d_cfg, d_lora = 20, 10, 4.0, False
    else:
        raise ValueError(f"Unsupported mode {mode!r}; expected 'draft' or 'quality'.")

    final_steps = steps if steps is not None else d_steps
    final_split = split_step if split_step is not None else (
        d_split if steps is None else max(1, final_steps // 2)
    )
    final_cfg = cfg if cfg is not None else d_cfg
    final_lora = use_lora if use_lora is not None else d_lora
    if not (1 <= final_split < final_steps):
        raise ValueError(
            f"split_step ({final_split}) must satisfy 1 <= split_step < steps ({final_steps})."
        )
    return final_steps, final_split, final_cfg, final_lora


def build_wan22_workflow(
    image_name: str,
    prompt: str,
    negative: str = DEFAULT_NEGATIVE,
    *,
    end_image_name: str | None = None,
    loop: bool = False,
    width: int = 640,
    height: int = 640,
    frames: int = 81,
    fps: int = 16,
    steps: int = 20,
    split_step: int = 10,
    cfg: float = 4.0,
    shift: float = 5.0,
    seed: int = 42,
    use_lora: bool = False,
    models: dict[str, str] | None = None,
    prefix: str = "video/sbm_wan22_i2v",
) -> dict[str, Any]:
    """Build 100% stock-node ComfyUI API workflow JSON for Wan 2.2 I2V-14B FP8."""
    validate_dimensions(width, height, frames)
    if not (1 <= split_step < steps):
        raise ValueError(f"split_step ({split_step}) must satisfy 1 <= split_step < steps ({steps}).")

    m = {**DEFAULT_MODELS, **(models or {})}
    use_flf = bool(loop or end_image_name)

    wf: dict[str, Any] = {
        "84": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": m["clip"], "type": "wan", "device": "default"},
        },
        "90": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": m["vae"]},
        },
        "95": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": m["unet_high"], "weight_dtype": "default"},
        },
        "96": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": m["unet_low"], "weight_dtype": "default"},
        },
        "97": {
            "class_type": "LoadImage",
            "inputs": {"image": image_name},
        },
        "93": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": prompt, "clip": ["84", 0]},
        },
        "89": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": negative, "clip": ["84", 0]},
        },
    }

    if use_flf:
        if end_image_name and end_image_name != image_name:
            wf["99"] = {"class_type": "LoadImage", "inputs": {"image": end_image_name}}
            end_ref = ["99", 0]
        else:
            end_ref = ["97", 0]
        wf["98"] = {
            "class_type": "WanFirstLastFrameToVideo",
            "inputs": {
                "positive": ["93", 0],
                "negative": ["89", 0],
                "vae": ["90", 0],
                "start_image": ["97", 0],
                "end_image": end_ref,
                "width": width,
                "height": height,
                "length": frames,
                "batch_size": 1,
            },
        }
    else:
        wf["98"] = {
            "class_type": "WanImageToVideo",
            "inputs": {
                "positive": ["93", 0],
                "negative": ["89", 0],
                "vae": ["90", 0],
                "start_image": ["97", 0],
                "width": width,
                "height": height,
                "length": frames,
                "batch_size": 1,
            },
        }

    if use_lora:
        wf["101"] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": ["95", 0], "lora_name": m["lora_high"], "strength_model": 1.0},
        }
        wf["102"] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": ["96", 0], "lora_name": m["lora_low"], "strength_model": 1.0},
        }
        high_src = ["101", 0]
        low_src = ["102", 0]
    else:
        high_src = ["95", 0]
        low_src = ["96", 0]

    wf["104"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": high_src, "shift": float(shift)}}
    wf["103"] = {"class_type": "ModelSamplingSD3", "inputs": {"model": low_src, "shift": float(shift)}}
    wf["86"] = {
        "class_type": "KSamplerAdvanced",
        "inputs": {
            "model": ["104", 0],
            "add_noise": "enable",
            "noise_seed": seed,
            "steps": steps,
            "cfg": float(cfg),
            "sampler_name": "euler",
            "scheduler": "simple",
            "positive": ["98", 0],
            "negative": ["98", 1],
            "latent_image": ["98", 2],
            "start_at_step": 0,
            "end_at_step": split_step,
            "return_with_leftover_noise": "enable",
        },
    }
    wf["85"] = {
        "class_type": "KSamplerAdvanced",
        "inputs": {
            "model": ["103", 0],
            "add_noise": "disable",
            "noise_seed": 0,
            "steps": steps,
            "cfg": float(cfg),
            "sampler_name": "euler",
            "scheduler": "simple",
            "positive": ["98", 0],
            "negative": ["98", 1],
            "latent_image": ["86", 0],
            "start_at_step": split_step,
            "end_at_step": steps,
            "return_with_leftover_noise": "disable",
        },
    }
    wf["87"] = {"class_type": "VAEDecode", "inputs": {"samples": ["85", 0], "vae": ["90", 0]}}
    wf["94"] = {"class_type": "CreateVideo", "inputs": {"images": ["87", 0], "fps": float(fps)}}
    wf["108"] = {
        "class_type": "SaveVideo",
        "inputs": {
            "video": ["94", 0],
            "filename_prefix": prefix,
            "format": "mp4",
            "codec": "h264",
        },
    }
    return wf


def _extract_combo_choices(node_info: dict[str, Any], node_name: str, field: str) -> list[str]:
    req = node_info.get(node_name, {}).get("input", {}).get("required", {})
    spec = req.get(field)
    if isinstance(spec, list) and spec and isinstance(spec[0], list):  # [[choices], {...}]
        return [str(x) for x in spec[0]]
    if isinstance(spec, list) and len(spec) > 1 and spec[0] == "COMBO" and isinstance(spec[1], dict):
        return [str(x) for x in spec[1].get("options", [])]  # ["COMBO", {"options": [...]}], newer nodes
    return []


def run_preflight(server: str, models: dict[str, str] | None = None) -> dict[str, Any]:
    """Probe a running ComfyUI server for GPU/VRAM, required stock nodes, and Wan 2.2 weights.

    `optional` says whether the `depth` and `matte` subcommands can run; they never block `ready`.
    """
    import requests

    m = {**DEFAULT_MODELS, **(models or {})}
    report: dict[str, Any] = {
        "server": server,
        "reachable": False,
        "status": "error",
        "devices": [],
        "missing_nodes": [],
        "missing_models": [],
        "warnings": [],
    }
    try:
        stats = requests.get(f"http://{server}/system_stats", timeout=5).json()
    except Exception as exc:
        report["error"] = f"Cannot reach ComfyUI at http://{server}: {exc}"
        report["hint"] = "Start headless ComfyUI: cd ~/ComfyUI && .venv/bin/python main.py --listen 127.0.0.1 --port 8188"
        return report

    report["reachable"] = True
    sys_info = stats.get("system", {})
    report["comfyui_version"] = sys_info.get("comfyui_version")
    report["pytorch_version"] = sys_info.get("pytorch_version")
    devices = stats.get("devices", [])
    report["devices"] = [
        {
            "name": d.get("name"),
            "type": d.get("type"),
            "vram_total_gb": round((d.get("vram_total") or 0) / 1e9, 2),
            "vram_free_gb": round((d.get("vram_free") or 0) / 1e9, 2),
        }
        for d in devices
    ]
    if devices and (devices[0].get("vram_total") or 0) < 15e9:
        report["warnings"].append(
            "Detected <15 GB VRAM: dual-14B FP8 Wan 2.2 may offload heavily; consider Wan 2.2 TI2V-5B or GGUF Q4/Q8."
        )

    info = requests.get(f"http://{server}/object_info", timeout=15).json()
    missing_nodes = [n for n in REQUIRED_STOCK_NODES if n not in info]
    report["missing_nodes"] = missing_nodes

    checks = [
        ("CLIPLoader", "clip_name", m["clip"]),
        ("VAELoader", "vae_name", m["vae"]),
        ("UNETLoader", "unet_name", m["unet_high"]),
        ("UNETLoader", "unet_name", m["unet_low"]),
        ("LoraLoaderModelOnly", "lora_name", m["lora_high"]),
        ("LoraLoaderModelOnly", "lora_name", m["lora_low"]),
    ]
    missing_models = []
    for node_name, field, expected in checks:
        if node_name in info:
            avail = _extract_combo_choices(info, node_name, field)
            if expected not in avail:
                missing_models.append({"node": node_name, "field": field, "expected": expected})
    report["missing_models"] = missing_models
    report["status"] = "ready" if (not missing_nodes and not missing_models) else "incomplete"
    optional = {}
    for tool, node, field, name, folder, url in (
        ("depth", "LoadDA3Model", "model_name", DEPTH_MODEL, "geometry_estimation", DEPTH_MODEL_URL),
        ("matte", "LoadBackgroundRemovalModel", "bg_removal_name", MATTE_MODEL, "background_removal", MATTE_MODEL_URL),
    ):
        if node not in info:
            optional[tool] = {"ready": False, "missing": f"node {node} (update ComfyUI)"}
        elif name not in _extract_combo_choices(info, node, field):
            optional[tool] = {"ready": False, "missing": f"{COMFY_MODELS_HINT}/{folder}/{name}", "url": url}
        else:
            optional[tool] = {"ready": True}
    report["optional"] = optional
    return report


def upload_image(server: str, image_path: Path) -> str:
    import requests

    mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
    with open(image_path, "rb") as f:
        r = requests.post(
            f"http://{server}/upload/image",
            files={"image": (image_path.name, f, mime)},
            data={"overwrite": "true"},
            timeout=60,
        )
    r.raise_for_status()
    return r.json()["name"]


VIDEO_EXTS = (".mp4", ".webm", ".mkv", ".gif")


def execute_workflow(server: str, wf: dict[str, Any], out_path: Path, ws_timeout: int = 600,
                     exts: tuple[str, ...] = VIDEO_EXTS) -> dict[str, Any]:
    import requests
    import websocket

    client_id = str(uuid.uuid4())
    ws = websocket.create_connection(f"ws://{server}/ws?clientId={client_id}", timeout=30)
    ws.settimeout(ws_timeout)
    t0 = time.time()
    try:
        r = requests.post(
            f"http://{server}/prompt",
            json={"prompt": wf, "client_id": client_id},
            timeout=30,
        )
        if r.status_code != 200:
            raise RuntimeError(f"ComfyUI rejected prompt ({r.status_code}): {r.text}")
        prompt_id = r.json()["prompt_id"]
        print(f"Queued prompt_id={prompt_id}", file=sys.stderr, flush=True)

        while True:
            raw = ws.recv()
            if not isinstance(raw, str):
                continue
            msg = json.loads(raw)
            mtype = msg.get("type")
            data = msg.get("data", {})
            if mtype == "executing" and data.get("prompt_id") == prompt_id:
                node = data.get("node")
                if node is None:
                    break
                print(f"  node {node} ({wf.get(str(node), {}).get('class_type', '?')})...", file=sys.stderr, flush=True)
            elif mtype == "progress" and data.get("prompt_id") == prompt_id:
                print(f"    step {data.get('value')}/{data.get('max')}", file=sys.stderr, flush=True)
            elif mtype == "execution_error" and data.get("prompt_id") == prompt_id:
                raise RuntimeError(f"ComfyUI execution error: {json.dumps(data, indent=2)}")
    finally:
        ws.close()

    elapsed = round(time.time() - t0, 1)
    hist = requests.get(f"http://{server}/history/{prompt_id}", timeout=30).json()
    outputs = hist.get(prompt_id, {}).get("outputs", {})
    video_info = None
    for out in outputs.values():
        for key in ("videos", "gifs", "images"):
            for cand in out.get(key) or []:
                if str(cand.get("filename", "")).lower().endswith(exts):
                    video_info = cand
                    break
            if video_info:
                break
        if video_info:
            break
    if not video_info:
        raise RuntimeError(f"No {'/'.join(exts)} output found in ComfyUI history: {json.dumps(outputs)[:600]}")

    params = urllib.parse.urlencode(
        {
            "filename": video_info["filename"],
            "subfolder": video_info.get("subfolder", ""),
            "type": video_info.get("type", "output"),
        }
    )
    vr = requests.get(f"http://{server}/view?{params}", timeout=120)
    vr.raise_for_status()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(vr.content)
    return {"prompt_id": prompt_id, "elapsed_s": elapsed, "output": str(out_path), "bytes": len(vr.content)}


def read_video_frames(path: Path) -> tuple[list[Any], float]:
    import av
    import numpy as np

    frames = []
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        fps = float(stream.average_rate or 16)
        for frame in container.decode(video=0):
            frames.append(np.asarray(frame.to_image().convert("RGB"), dtype=np.float32))
    if not frames:
        raise RuntimeError(f"No video frames decoded from {path}")
    return frames, fps


def write_video_frames(
    frames: list[Any],
    out_path: Path,
    fps: float = 16.0,
    crf: int = 17,
    audio_path: Path | None = None,
) -> Path:
    """Encode RGB uint8/float32 numpy frames to H.264 MP4, optionally muxing audio via PyAV."""
    import av
    import numpy as np

    if not frames:
        raise ValueError("Cannot write an empty frame sequence.")
    h, w, _ = frames[0].shape
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with av.open(str(out_path), mode="w") as out_container:
        vstream = out_container.add_stream("libx264", rate=int(round(fps)))
        vstream.width, vstream.height = w, h
        vstream.pix_fmt = "yuv420p"
        vstream.options = {"crf": str(crf), "preset": "medium"}

        astream = None
        in_audio = None
        if audio_path is not None:
            in_audio = av.open(str(audio_path))
            in_as = in_audio.streams.audio[0]
            astream = out_container.add_stream("aac", rate=in_as.rate or 48000)

        for arr in frames:
            u8 = np.clip(arr, 0, 255).astype(np.uint8)
            vf = av.VideoFrame.from_ndarray(u8, format="rgb24")
            for pkt in vstream.encode(vf):
                out_container.mux(pkt)
        for pkt in vstream.encode():
            out_container.mux(pkt)

        if in_audio is not None and astream is not None:
            max_dur_s = len(frames) / float(fps)
            resampler = av.AudioResampler(format="fltp", layout="stereo", rate=astream.rate)
            samples_written = 0
            max_samples = int(round(max_dur_s * astream.rate))
            for aframe in in_audio.decode(audio=0):
                for rf in resampler.resample(aframe):
                    if samples_written >= max_samples:
                        break
                    for pkt in astream.encode(rf):
                        out_container.mux(pkt)
                    samples_written += rf.samples
                if samples_written >= max_samples:
                    break
            for pkt in astream.encode():
                out_container.mux(pkt)
            in_audio.close()

    return out_path


def motion_map(video_path: Path, out_path: Path, threshold: float = 4.0, frames: list[Any] | None = None) -> dict[str, Any]:
    """Where the loop moves: each pixel's spread over the loop, painted red over a dimmed frame 0.

    Motion outside the thing meant to move (the wall behind a swinging handset, the water around
    a rocking boat, a rectangle's edge) shows as red where it should be dark, which a contact
    sheet hides. `moving_share` is the share of pixels whose spread passes `threshold`.
    """
    import numpy as np
    from PIL import Image

    if frames is None:
        frames, _ = read_video_frames(video_path)
    stack = np.stack([np.asarray(f, dtype=np.float32) for f in frames])
    spread = stack.std(axis=0).mean(axis=-1)
    level = np.clip(spread / max(float(np.percentile(spread, 99.5)), 1e-6), 0.0, 1.0)[..., None]
    base = stack[0] * 0.35
    red = np.array([255.0, 40.0, 40.0], dtype=np.float32)
    out = base * (1.0 - level) + red * level
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(out_path)
    return {"motion_map": str(out_path), "frames": len(frames),
            "moving_share": round(float((spread > threshold).mean()), 4)}


def extract_contact_sheet(video_path: Path, out_dir: Path, count: int = 6) -> dict[str, Any]:
    """Extract evenly spaced labeled keyframes and a 3-column contact sheet."""
    import numpy as np
    from PIL import Image, ImageDraw

    frames, fps = read_video_frames(video_path)
    total = len(frames)
    out_dir.mkdir(parents=True, exist_ok=True)
    indices = [round(i * (total - 1) / max(1, count - 1)) for i in range(count)]
    imgs = []
    saved_frames = []
    for k, idx in enumerate(indices):
        im = Image.fromarray(np.clip(frames[idx], 0, 255).astype(np.uint8))
        t_sec = idx / fps
        fp = out_dir / f"frame_{k:02d}_f{idx:03d}_{t_sec:.2f}s.jpg"
        im.save(fp, quality=92)
        saved_frames.append(str(fp))
        labeled = im.copy()
        draw = ImageDraw.Draw(labeled)
        draw.rectangle([8, 8, 195, 34], fill=(0, 0, 0))
        draw.text((14, 14), f"f{idx}/{total - 1} ({t_sec:.2f}s)", fill=(255, 255, 255))
        imgs.append(labeled)

    w, h = imgs[0].size
    cols = min(3, len(imgs))
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (15, 15, 15))
    for i, im in enumerate(imgs):
        r, c = divmod(i, cols)
        sheet.paste(im, (c * w, r * h))
    sheet_path = out_dir / "contact_sheet.jpg"
    sheet.save(sheet_path, quality=92)
    return {
        "video": str(video_path),
        "total_frames": total,
        "fps": round(fps, 2),
        "duration_s": round(total / fps, 2),
        "contact_sheet": str(sheet_path),
        "frames": saved_frames,
    }


def make_polygon_mask(size: tuple[int, int], polygon: list[list[int]], feather: float = 6.0) -> Any:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon([tuple(pt) for pt in polygon], fill=255)
    if feather > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(radius=feather))
    return (np.asarray(mask, dtype=np.float32) / 255.0)[..., None]


def compute_color_match(src_f0: Any, ref_crop: Any, mask: Any) -> tuple[Any, Any, Any]:
    """Match Frame-0 per-channel mean and std back to the original still crop to hide VAE edge seams."""
    import numpy as np

    w = mask[..., 0] > 0.5
    if not np.any(w):
        z = np.zeros(3, dtype=np.float32)
        return z, z, np.ones(3, dtype=np.float32)
    s_vals = src_f0[w]
    r_vals = ref_crop[w]
    s_mean = s_vals.mean(axis=0)
    r_mean = r_vals.mean(axis=0)
    s_std = np.maximum(s_vals.std(axis=0), 1e-4)
    r_std = r_vals.std(axis=0)
    return s_mean, r_mean, r_std / s_std


def apply_tail_wrap(frames: list[Any], wrap_frames: int) -> list[Any]:
    """Smoothly crossfade the final `wrap_frames` frames back into Frame 0 for seamless looping."""
    if wrap_frames <= 0 or len(frames) <= wrap_frames + 1:
        return frames
    out = [f.copy() for f in frames]
    n = len(out)
    for k in range(wrap_frames):
        t = (k + 1) / (wrap_frames + 1)
        alpha = 0.5 * (1.0 - math.cos(math.pi * t))
        idx = n - wrap_frames + k
        out[idx] = out[idx] * (1.0 - alpha) + out[0] * alpha
    return out


def find_optimal_cycle_loop(
    frames: list[Any],
    min_len: int = 56,
    max_len: int = 78,
    blend_frames: int = 16,
    roi: tuple[int, int, int, int] | None = None,
) -> tuple[list[Any], dict[str, Any]]:
    """Find the best natural loop window [i..j] in an unconstrained render and overlap-dissolve it.

    Searches candidate cycles of length ``min_len..max_len`` minimizing both pose difference and
    temporal velocity difference across the ``blend_frames`` overlap window, then applies a smooth
    cosine crossfade. Solves Wan 2.2 FFLF start==end freezing and 2-stage velocity splits on
    organic motion (fire, smoke, storms, water, foliage).

    Args:
        frames: List of RGB float32/uint8 numpy arrays ``(H, W, 3)``.
        min_len: Minimum output loop length in frames.
        max_len: Maximum output loop length in frames.
        blend_frames: Cosine overlap crossfade width in frames (requires ``len(frames) > min_len + blend_frames``).
        roi: Optional ``(x0, y0, x1, y1)`` region of interest weighted heavily for pose/velocity match.

    Returns:
        ``(loop_frames, metadata_dict)``.
    """
    import numpy as np

    n = len(frames)
    if n <= min_len + blend_frames:
        raise ValueError(
            f"Need more than min_len + blend_frames ({min_len + blend_frames}) frames; got {n}."
        )
    arr = np.stack([np.asarray(f, dtype=np.float32) for f in frames])
    if roi is not None:
        x0, y0, x1, y1 = roi
        focus = arr[:, y0:y1, x0:x1, :]
    else:
        focus = arr
    vel = focus[1:] - focus[:-1]

    best: tuple[float, int, int, float, float, float] | None = None
    for i in range(blend_frames, n - min_len + 1):
        j_hi = min(n, i + max_len)
        for j in range(i + min_len, j_hi + 1):
            pose_err = float(np.mean(np.abs(focus[i - blend_frames : i] - focus[j - blend_frames : j])))
            vel_err = float(np.mean(np.abs(vel[i - blend_frames : i - 1] - vel[j - blend_frames : j - 1])))
            full_err = float(np.mean(np.abs(arr[i - blend_frames : i] - arr[j - blend_frames : j])))
            score = pose_err + 0.5 * vel_err + 0.35 * full_err
            if best is None or score < best[0]:
                best = (score, i, j, pose_err, vel_err, full_err)

    assert best is not None
    score, i, j, pose_err, vel_err, full_err = best
    cycle_len = j - i
    out_frames: list[Any] = []
    for k in range(cycle_len):
        if k < cycle_len - blend_frames:
            out_frames.append(arr[i + k].copy())
        else:
            b = k - (cycle_len - blend_frames)
            t = (b + 1) / (blend_frames + 1)
            alpha = 0.5 * (1.0 - math.cos(math.pi * t))
            blended = (1.0 - alpha) * arr[j - blend_frames + b] + alpha * arr[i - blend_frames + b]
            out_frames.append(np.clip(blended, 0.0, 255.0))

    meta = {
        "start_frame": i,
        "end_frame": j,
        "loop_frames": cycle_len,
        "blend_frames": blend_frames,
        "score": round(score, 3),
        "pose_err": round(pose_err, 3),
        "vel_err": round(vel_err, 3),
        "full_err": round(full_err, 3),
    }
    return out_frames, meta


def composite_flash_layer(
    frames: list[Any],
    flash_rgb: Any,
    start_frame: int | None = None,
    envelope: list[tuple[float, float]] | None = None,
    ambient_center: tuple[float, float] | None = None,
    ambient_color: tuple[float, float, float] = (26.0, 28.0, 32.0),
) -> tuple[list[Any], dict[str, Any]]:
    """Deterministically composite a crisp sub-second double-flicker flash layer onto a loop.

    Replaces diffusion's 2-second slow-motion flash stretching with a sharp 5-frame (~0.31 s @ 16 fps)
    painterly flash + subtle radial ambient illumination lifted cleanly from the original artwork.
    """
    import numpy as np

    arr_flash = np.asarray(flash_rgb, dtype=np.float32)
    h, w, _ = np.asarray(frames[0]).shape
    if arr_flash.shape[:2] != (h, w):
        from PIL import Image
        arr_flash = np.asarray(
            Image.fromarray(np.clip(arr_flash, 0, 255).astype(np.uint8)).resize((w, h)),
            dtype=np.float32,
        )

    env = envelope or [
        (0.85, 0.70),  # crisp initial strike
        (0.25, 0.20),  # 1-frame realistic flicker dip
        (1.25, 1.00),  # peak main restrike
        (0.45, 0.35),  # brief afterglow
        (0.12, 0.08),  # rapid decay
    ]
    mid = start_frame if start_frame is not None else max(2, len(frames) // 2 - len(env))
    cx, cy = ambient_center if ambient_center is not None else (w * 0.25, h * 0.38)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = np.sqrt(((xs - cx) / max(w * 0.4, 1.0)) ** 2 + ((ys - cy) / max(h * 0.45, 1.0)) ** 2)
    amb_mask = np.clip(1.0 - dist, 0.0, 1.0) ** 1.4
    amb_rgb = amb_mask[:, :, None] * np.array(ambient_color, dtype=np.float32)

    out = [np.asarray(f, dtype=np.float32).copy() for f in frames]
    applied_frames: list[int] = []
    for offset, (bolt_gain, amb_gain) in enumerate(env):
        idx = mid + offset
        if 0 <= idx < len(out):
            out[idx] = np.clip(out[idx] + arr_flash * bolt_gain + amb_rgb * amb_gain, 0.0, 255.0)
            applied_frames.append(idx)

    return out, {"flash_start_frame": mid, "flash_frames": applied_frames}


def audit_loop_motion(
    frames: list[Any],
    fps: float = 16.0,
    regions: dict[str, tuple[int, int, int, int]] | None = None,
    min_median_motion: float = 1.0,
    min_ratio: float = 0.70,
    max_ratio: float = 1.40,
) -> dict[str, Any]:
    """Audit seamless-loop motion continuity, seam closeness, and Half-1 vs Half-2 velocity uniformity.

    Detects three failure modes that static contact sheets miss:
      1. Frozen background hidden by a single flash spike (via ``adj_median`` vs ``peak``),
      2. Two-speed half-clip splits from 2-stage FFLF bridges (via ``half2_to_half1_ratio``),
      3. Mid-clip regional freezes (via per-second ``chunks`` per named region).
    """
    import numpy as np

    arr = np.stack([np.asarray(f, dtype=np.float32) for f in frames])
    n = len(arr)
    if n < 4:
        raise ValueError(f"Need at least 4 frames to audit; got {n}.")

    def _zone_stats(sub: Any) -> dict[str, Any]:
        d = np.mean(np.abs(sub[1:] - sub[:-1]), axis=(1, 2, 3))
        h1_arr = d[: len(d) // 2]
        h2_arr = d[len(d) // 2 :]
        h1_mean = float(np.mean(h1_arr))
        h2_mean = float(np.mean(h2_arr))
        h1_med = float(np.median(h1_arr))
        h2_med = float(np.median(h2_arr))
        ratio = round(h2_med / max(h1_med, 1e-6), 2)
        step = max(1, int(round(fps)))
        chunks = [round(float(np.mean(d[s : s + step])), 2) for s in range(0, len(d), step)]
        return {
            "adj_median": round(float(np.median(d)), 2),
            "adj_mean": round(float(np.mean(d)), 2),
            "half1_mean": round(h1_mean, 2),
            "half2_mean": round(h2_mean, 2),
            "half1_median": round(h1_med, 2),
            "half2_median": round(h2_med, 2),
            "half2_to_half1_ratio": ratio,
            "per_second_chunks": chunks,
        }

    overall = _zone_stats(arr)
    seam = round(float(np.mean(np.abs(arr[0] - arr[-1]))), 2)
    peak = round(float(np.max(np.mean(np.abs(arr[1:] - arr[0]), axis=(1, 2, 3)))), 2)

    region_reports: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []
    if regions:
        for name, (x0, y0, x1, y1) in regions.items():
            rep = _zone_stats(arr[:, y0:y1, x0:x1, :])
            region_reports[name] = rep
            if rep["adj_median"] < min_median_motion:
                warnings.append(f"Region '{name}' looks nearly static (adj_median={rep['adj_median']}).")
            if not (min_ratio <= rep["half2_to_half1_ratio"] <= max_ratio):
                warnings.append(
                    f"Region '{name}' velocity uneven across halves (ratio={rep['half2_to_half1_ratio']})."
                )
    else:
        if overall["adj_median"] < min_median_motion:
            warnings.append(f"Full frame looks nearly static (adj_median={overall['adj_median']}).")
        if not (min_ratio <= overall["half2_to_half1_ratio"] <= max_ratio):
            warnings.append(
                f"Full frame velocity uneven across halves (ratio={overall['half2_to_half1_ratio']})."
            )

    return {
        "frames": n,
        "fps": fps,
        "duration_s": round(n / fps, 2),
        "loop_seam": seam,
        "peak_vs_frame0": peak,
        "overall": overall,
        "regions": region_reports,
        "status": "pass" if not warnings else "review",
        "warnings": warnings,
    }


def apply_sync_warp(base_arr: Any, cfg: dict[str, Any], frame_idx: int, total_frames: int) -> Any:
    """Apply a mathematically periodic synchronized displacement field to primary + mirrored targets."""
    import numpy as np
    from scipy.ndimage import map_coordinates

    h, w, c = base_arr.shape
    cycles = int(cfg.get("cycles", 1))
    if cycles < 1:
        raise ValueError("sync_warp `cycles` is whole sways per loop, 1 or more.")
    theta = 2.0 * math.pi * cycles * (frame_idx / float(total_frames))
    sway = math.sin(theta)
    breath = math.sin(2.0 * theta)
    amp_x = float(cfg.get("sway_px", 6.0))
    amp_y = float(cfg.get("breath_px", 3.0))

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = np.zeros((h, w), dtype=np.float32)
    dy = np.zeros((h, w), dtype=np.float32)

    for target in cfg.get("targets", []):
        cx, cy = float(target["center"][0]), float(target["center"][1])
        rx, ry = float(target["radius"][0]), float(target["radius"][1])
        scale = float(target.get("scale", 1.0))
        sway_scale = float(target.get("sway_scale", scale))  # per-axis overrides: a chest breathes without swaying
        breath_scale = float(target.get("breath_scale", scale))
        inv_x = -1.0 if target.get("invert_x", False) else 1.0
        inv_y = -1.0 if target.get("invert_y", False) else 1.0
        weight = np.exp(-0.5 * (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2))
        dx += weight * (amp_x * sway * sway_scale * inv_x)
        dy += weight * (-amp_y * breath * breath_scale * inv_y)

    sx = np.clip(xx - dx, 0, w - 1)
    sy = np.clip(yy - dy, 0, h - 1)
    out = np.empty_like(base_arr)
    for ch in range(c):
        out[..., ch] = map_coordinates(base_arr[..., ch], [sy, sx], order=1, mode="nearest")
    return out


def make_area_mask(size: tuple[int, int], area: dict[str, Any]) -> Any:
    """Soft mask for one spec area: `{"polygon": [[x, y], ...]}` or `{"ellipse": [cx, cy, rx, ry]}`, plus `feather` px."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    if "mask" in area:  # a painted mask, white where the effect goes: water picked out by its colour
        painted = Image.open(area["mask"]).convert("L")
        if painted.size != size:
            raise ValueError(f"Area mask {Path(area['mask']).name} is {painted.size[0]}x{painted.size[1]}; the cover is {size[0]}x{size[1]}.")
        mask = painted
    elif "ellipse" in area:
        cx, cy, rx, ry = (float(v) for v in area["ellipse"])
        draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    elif "polygon" in area:
        draw.polygon([tuple(pt) for pt in area["polygon"]], fill=255)
    else:
        raise ValueError("An area needs a `polygon`, an `ellipse` or a `mask` image.")
    feather = float(area.get("feather", 6.0))
    if feather > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(radius=feather))
    return (np.asarray(mask, dtype=np.float32) / 255.0)[..., None]


def union_mask(size: tuple[int, int], areas: list[dict[str, Any]]) -> Any:
    import numpy as np

    if not areas:
        raise ValueError("A light or turn needs at least one area.")
    out = make_area_mask(size, areas[0])
    for area in areas[1:]:
        out = np.maximum(out, make_area_mask(size, area))
    return out


def light_curve(cfg: dict[str, Any], total_frames: int) -> list[float]:
    """Periodic per-frame light level: a `hum` wobble below `base`, then `events` that set the level outright.

    `hum`: `{"depth": 0.12, "cycles": [3, 7, 11], "seed": 1}`; each cycle count is a whole number of
    periods per loop, so the curve's last frame runs straight into its first. `events`:
    `[{"frame": 20, "length": 2, "level": 0.4}]`, wrapping past the end; `random_events`:
    `{"count": 3, "length": [1, 3], "level": [0.3, 0.6], "seed": 2}` places more the same way.
    """
    n = total_frames
    base = float(cfg.get("base", 1.0))
    levels = [base] * n
    hum = cfg.get("hum")
    if hum:
        depth = float(hum.get("depth", 0.12))
        cycles = [int(c) for c in hum.get("cycles", [3, 7, 11])]
        if any(c < 1 for c in cycles):
            raise ValueError("Hum `cycles` are whole periods per loop, 1 or more.")
        rng = random.Random(int(hum.get("seed", 1)))
        phases = [rng.uniform(0, 2 * math.pi) for _ in cycles]
        raw = [
            sum(math.sin(2 * math.pi * c * i / n + ph) for c, ph in zip(cycles, phases))
            for i in range(n)
        ]
        lo, hi = min(raw), max(raw)
        span = (hi - lo) or 1.0
        levels = [base - depth * (r - lo) / span for r in raw]
    events = list(cfg.get("events", []))
    rnd = cfg.get("random_events")
    if rnd:
        rng = random.Random(int(rnd.get("seed", 2)))
        len_lo, len_hi = (int(v) for v in rnd.get("length", [1, 3]))
        lvl_lo, lvl_hi = (float(v) for v in rnd.get("level", [0.3, 0.6]))
        for _ in range(int(rnd.get("count", 3))):
            events.append({
                "frame": rng.randrange(n),
                "length": rng.randint(len_lo, len_hi),
                "level": rng.uniform(lvl_lo, lvl_hi),
            })
    for ev in events:
        start, length = int(ev["frame"]), max(1, int(ev.get("length", 1)))
        for k in range(length):
            levels[(start + k) % n] = float(ev["level"])
    return levels


def apply_turn(canvas: Any, still: Any, cfg: dict[str, Any], mask: Any, frame_idx: int, total_frames: int,
               plate: Any = None, key: Any = None) -> Any:
    """Turn a masked area of the still about `center`, periodic over the loop.

    `motion: "turn"` (default) turns forward `degrees` per loop and dissolves into a copy one loop
    behind, so the area keeps turning one way and frame 0 recurs exactly; a turn by the subject's
    own symmetry (180 for two spiral arms) needs `"dissolve": false`. `motion: "sway"` swings
    `±degrees` on a sine, whole `cycles` per loop; `motion: "flick"` tips out to `degrees` and back `flicks` times inside
    `window` (an ear twitch) and rests at frame 0's angle outside it. With a `clean_plate` (the
    cover with the part painted out), only the keyed part turns and the plate shows behind it,
    so a swinging thing never drags its background along.
    """
    import numpy as np
    from PIL import Image

    cx, cy = (float(v) for v in cfg["center"])
    deg = float(cfg.get("degrees", 15.0))
    t = frame_idx / float(total_frames)
    img = Image.fromarray(np.clip(still, 0, 255).astype(np.uint8))

    key_img = None if key is None else Image.fromarray((np.clip(key[..., 0], 0, 1) * 255).astype(np.uint8))

    def rotated(angle: float) -> Any:
        part = np.asarray(img.rotate(angle, resample=Image.BICUBIC, center=(cx, cy)), dtype=np.float32)
        if plate is None:
            return part
        k = np.asarray(key_img.rotate(angle, resample=Image.BICUBIC, center=(cx, cy)), dtype=np.float32)[..., None] / 255.0
        return plate * (1.0 - k) + part * k

    motion = cfg.get("motion", "turn")
    if motion == "sway":
        layer = rotated(deg * math.sin(2 * math.pi * int(cfg.get("cycles", 1)) * t))
    elif motion == "flick":
        f0, f1 = (float(v) for v in cfg.get("window", [0.05, 0.2]))
        if not 0.0 <= f0 < f1 <= 1.0:
            raise ValueError("A flick's `window` is [start, end] within 0..1, start before end.")
        if not f0 <= t <= f1:
            return canvas
        u = (t - f0) / (f1 - f0)
        layer = rotated(deg * abs(math.sin(math.pi * int(cfg.get("flicks", 1)) * u)))
    elif cfg.get("dissolve", True):
        alpha = 0.5 * (1.0 - math.cos(math.pi * t))
        layer = rotated(deg * t) * (1.0 - alpha) + rotated(deg * (t - 1.0)) * alpha
    else:
        layer = rotated(deg * t)
    return canvas * (1.0 - mask) + layer * mask


def shadow_mask(size: tuple[int, int], cfg: dict[str, Any], frame_idx: int, total_frames: int) -> Any:
    """Soft elliptical shadow moving along `path` during `window`, absent outside it.

    The ellipse must lie wholly off frame at both ends of the path, so it enters and leaves
    rather than popping in, and every frame outside the window equals the still.
    """
    import numpy as np

    w, h = size
    rx, ry = (float(v) for v in cfg["size"])
    (x0, y0), (x1, y1) = cfg["path"]
    ang = math.radians(float(cfg.get("angle", 0.0)))
    ca, sa = math.cos(ang), math.sin(ang)
    hx, hy = math.hypot(rx * ca, ry * sa), math.hypot(rx * sa, ry * ca)  # the turned ellipse's half-extents
    bx0, by0, bx1, by1 = 0.0, 0.0, float(w), float(h)
    if cfg.get("areas"):  # confined to its areas, it need only clear their bounding box
        pts = []
        for a in cfg["areas"]:
            if "ellipse" in a:
                ex, ey, erx, ery = (float(v) for v in a["ellipse"])
                pts += [(ex - erx, ey - ery), (ex + erx, ey + ery)]
            else:
                pts += [(float(px), float(py)) for px, py in a["polygon"]]
        bx0, by0 = max(0.0, min(p[0] for p in pts)), max(0.0, min(p[1] for p in pts))
        bx1, by1 = min(float(w), max(p[0] for p in pts)), min(float(h), max(p[1] for p in pts))
    for px, py in ((x0, y0), (x1, y1)):
        if px + hx > bx0 and px - hx < bx1 and py + hy > by0 and py - hy < by1:
            where = "its areas" if cfg.get("areas") else f"the {w}x{h} frame"
            raise ValueError(
                f"Shadow path point ({px}, {py}) leaves part of the {rx:g}x{ry:g} shadow on "
                f"{where}; start and end it fully off {'them' if cfg.get('areas') else 'frame'}."
            )
    t0, t1 = (float(v) for v in cfg.get("window", [0.0, 1.0]))
    if not 0.0 <= t0 < t1 <= 1.0:
        raise ValueError("Shadow `window` is [start, end] within 0..1, start before end.")
    t = frame_idx / float(total_frames)
    if not t0 <= t <= t1:
        return None
    u = (t - t0) / (t1 - t0)
    cx, cy = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
    soft = min(max(float(cfg.get("softness", 0.5)), 0.01), 1.0)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx, dy = xx - cx, yy - cy
    along, across = dx * ca + dy * sa, -dx * sa + dy * ca
    r = np.sqrt((along / rx) ** 2 + (across / ry) ** 2)
    m = np.clip((1.0 - r) / soft, 0.0, 1.0)
    m = m * m * (3.0 - 2.0 * m)
    return m[..., None]


def steam_layer(size: tuple[int, int], cfg: dict[str, Any], frame_idx: int, total_frames: int) -> Any:
    """Wisps rising from `source` (a cup's rim), periodic over the loop. Returns a 0..1 alpha mask.

    A tileable noise, stretched upward into strands, scrolls up `cycles` whole tile heights per
    loop and curls sideways more the higher it rises, inside a plume that widens and fades out by
    `height`; so it reads as steam drifting up, not a painted shape moving, and the last frame
    runs into frame 0.
    """
    import numpy as np
    from scipy import ndimage

    w, h = size
    sx, sy = (float(v) for v in cfg["source"])
    width, rise = float(cfg.get("width", 60)), float(cfg.get("height", 200))
    cycles = int(cfg.get("cycles", 1))
    if cycles < 1:
        raise ValueError("Steam `cycles` is whole rises per loop, 1 or more.")
    sway = float(cfg.get("sway", width * 0.4))
    tile = int(round(rise))
    pad = width * 1.6 + sway
    x0, x1 = max(0, int(sx - pad)), min(w, int(sx + pad) + 1)
    y0, y1 = max(0, int(sy - rise)), min(h, int(sy) + 1)
    out = np.zeros((h, w), dtype=np.float32)
    if x1 <= x0 or y1 <= y0:
        return out
    rng = np.random.default_rng(int(cfg.get("seed", 0)))
    noise = ndimage.gaussian_filter(rng.standard_normal((tile, x1 - x0)).astype(np.float32),
                                    sigma=(rise * 0.09, width * 0.06), mode="wrap")
    noise = (noise - noise.mean()) / (noise.std() + 1e-6)
    t = frame_idx / float(total_frames)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    up = sy - yy  # height above the rim
    v = np.clip(up / rise, 0.0, 1.0)
    trail = up - cycles * tile * t  # where this pixel's steam started: it rises with the loop
    waves = max(1, int(round(tile / max(width * 1.2, 1.0))))
    curl = sway * v ** 1.2 * np.sin(2.0 * math.pi * waves * trail / tile + float(cfg.get("phase", 0.0)))
    curl += sway * 0.35 * v * np.sin(2.0 * math.pi * (t + v * 0.5))
    col = np.clip(xx - x0 - curl, 0, x1 - x0 - 1)
    strands = ndimage.map_coordinates(noise, [np.mod(trail, tile), col], order=1, mode="grid-wrap")
    strands = np.clip((strands - float(cfg.get("threshold", 0.2))) * 1.2, 0.0, 1.0)
    spread = width * 0.28 * (1.0 + 1.6 * v)
    plume = np.exp(-((xx - sx - curl) ** 2) / (2.0 * spread ** 2))
    fade = np.clip(up / (rise * 0.08), 0.0, 1.0) * (1.0 - v) ** 1.5 * (up >= 0)
    alpha = strands * plume * fade
    blur = float(cfg.get("blur", 2.0))
    if blur > 0:
        alpha = ndimage.gaussian_filter(alpha, blur)
    out[y0:y1, x0:x1] = alpha
    return out


def hold_frames(frames: list[Any], hold: int) -> list[Any]:
    """Stop-motion: show each kept frame `hold` times ("on twos" is 2). The count must divide evenly."""
    if hold <= 1:
        return frames
    if len(frames) % hold:
        raise ValueError(
            f"`hold` {hold} does not divide the loop's {len(frames)} frames; set `frames` to a multiple of {hold}."
        )
    return [frames[(i // hold) * hold] for i in range(len(frames))]


def spin_scale(cfg: dict[str, Any], frame_idx: int, total_frames: int) -> float:
    """Horizontal scale of a layer turning about a vertical axis, seen side-on: cos of its angle.

    `motion: "swing"` (default) goes out to `degrees` and back on a cosine ease (180 flips the
    layer to face the other way at mid-loop); `motion: "spin"` makes `turns` whole turns per loop.
    """
    t = frame_idx / float(total_frames)
    if cfg.get("motion", "swing") == "spin":
        turns = int(cfg.get("turns", 1))
        if turns < 1:
            raise ValueError("A spin's `turns` is a whole number of turns per loop, 1 or more.")
        angle = 360.0 * turns * t
    else:
        angle = float(cfg.get("degrees", 180.0)) * 0.5 * (1.0 - math.cos(2 * math.pi * t))
    return math.cos(math.radians(angle))


def plate_key(still: Any, plate: Any, cfg: dict[str, Any]) -> Any:
    """Soft mask of what the still has and the clean plate lacks: the part that was painted out.

    `threshold` (largest channel difference, default 40) and `softness` (default 20) set the edge;
    `grow` px (default 2) widens it to take in the part's antialiased rim. A `mask` image (the
    part's matte) is used as the key instead of the difference.
    """
    import numpy as np
    from scipy.ndimage import gaussian_filter, grey_dilation

    if cfg.get("mask"):  # the part's own mask (from `matte`), white where the part is
        key = fx.load_gray(Path(cfg["mask"]), (still.shape[1], still.shape[0]), "Key mask")
    else:
        diff = np.abs(still - plate).max(axis=-1)
        thr = float(cfg.get("threshold", 40.0))
        soft = max(float(cfg.get("softness", 20.0)), 1.0)
        key = np.clip((diff - thr) / soft, 0.0, 1.0)
    grow = int(cfg.get("grow", 2))
    if grow > 0:
        key = grey_dilation(key, size=(2 * grow + 1, 2 * grow + 1))
        key = gaussian_filter(key, sigma=grow / 2.0)
    return key.astype(np.float32)[..., None]


def apply_spin(canvas: Any, still: Any, plate: Any, mask: Any, cfg: dict[str, Any], frame_idx: int, total_frames: int) -> Any:
    """Turn the part of the still about the vertical line x = `axis_x`, over a clean plate.

    The plate is the cover with the turning part painted out; the part is keyed as what the still
    has and the plate lacks, inside `areas`, and the plate shows wherever it no longer covers. Shade darkens the layer as it turns edge-on (`shade`, 0..1).
    """
    import numpy as np
    from scipy.ndimage import map_coordinates

    h, w, _ = still.shape
    ax = float(cfg["axis_x"])
    k = spin_scale(cfg, frame_idx, total_frames)
    base = canvas * (1.0 - mask) + plate * mask
    if abs(k) < 1e-3:
        return base
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx = np.clip(ax + (xx - ax) / k, -1, w)
    coords = [yy, sx]
    layer = np.stack([map_coordinates(still[..., c], coords, order=1, mode="constant", cval=0.0) for c in range(3)], axis=-1)
    lmask = map_coordinates(mask[..., 0], coords, order=1, mode="constant", cval=0.0)[..., None]
    shade = 1.0 - float(cfg.get("shade", 0.25)) * (1.0 - abs(k))
    return base * (1.0 - lmask) + layer * shade * lmask


def rain_layer(size: tuple[int, int], cfg: dict[str, Any], frame_idx: int, total_frames: int) -> Any:
    """Straight rain streaks, drawn at the cover's resolution, periodic over the loop.

    Each streak falls `cycles` whole frame-heights per loop along `angle` degrees from vertical,
    so the last frame runs into frame 0. Returns a 0..1 alpha mask.
    """
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    w, h = size
    cycles = int(cfg.get("cycles", 6))
    if cycles < 1:
        raise ValueError("Rain `cycles` is whole falls per loop, 1 or more.")
    count = int(cfg.get("count", 300))
    length = float(cfg.get("length", 28.0))
    slant = math.tan(math.radians(float(cfg.get("angle", 12.0))))
    width = int(cfg.get("width", 1))
    rng = random.Random(int(cfg.get("seed", 3)))
    span = h + length
    t = frame_idx / float(total_frames)
    img = Image.new("L", size, 0)
    draw = ImageDraw.Draw(img)
    for _ in range(count):
        # spawn wide enough that slanted streaks cover the whole frame, whichever way they lean
        x0, y0 = rng.uniform(-max(slant, 0.0) * span, w + max(-slant, 0.0) * span), rng.uniform(0, span)
        lvl = int(255 * rng.uniform(0.5, 1.0))
        y = (y0 + cycles * span * t) % span - length
        x = x0 + slant * y
        draw.line([(x, y), (x + slant * length, y + length)], fill=lvl, width=width)
    blur = float(cfg.get("blur", 0.6))
    if blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur))
    return (np.asarray(img, dtype=np.float32) / 255.0)[..., None]


def reveal_level(cfg: dict[str, Any], key: Any, frame_idx: int, total_frames: int) -> Any:
    """Per-pixel visibility (0..1) of a drawn part that erases and redraws itself once per loop.

    Shown in full until `erase` [start, end] fades it out; hidden until `draw` [start, end] wipes it
    back in along `direction` (`left_to_right`, `right_to_left`, `top_to_bottom`, `bottom_to_top`)
    with a soft `edge` in px; shown in full after, so frame 0 is the still.
    """
    import numpy as np

    e0, e1 = (float(v) for v in cfg.get("erase", [0.15, 0.3]))
    d0, d1 = (float(v) for v in cfg.get("draw", [0.4, 0.85]))
    if not 0.0 <= e0 < e1 <= d0 < d1 <= 1.0:
        raise ValueError("A reveal needs 0 <= erase start < erase end <= draw start < draw end <= 1.")
    t = frame_idx / float(total_frames)
    h, w = key.shape[:2]
    if t < e0 or t >= d1:
        return np.ones((h, w, 1), dtype=np.float32)
    if t < e1:
        return np.full((h, w, 1), 1.0 - (t - e0) / (e1 - e0), dtype=np.float32)
    if t < d0:
        return np.zeros((h, w, 1), dtype=np.float32)
    direction = cfg.get("direction", "left_to_right")
    ys, xs = np.nonzero(key[..., 0] > 0.05)
    if len(xs) == 0:
        return np.ones((h, w, 1), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    along = {
        "left_to_right": xx - xs.min(), "right_to_left": xs.max() - xx,
        "top_to_bottom": yy - ys.min(), "bottom_to_top": ys.max() - yy,
    }.get(direction)
    if along is None:
        raise ValueError(f"Unknown reveal direction `{direction}`.")
    length = float((xs.max() - xs.min()) if "left" in direction else (ys.max() - ys.min())) + 1.0
    edge = max(float(cfg.get("edge", 24.0)), 1.0)
    front = (t - d0) / (d1 - d0) * (length + edge)
    return np.clip((front - along) / edge, 0.0, 1.0)[..., None].astype(np.float32)


def load_sprite(path: Path, cfg: dict[str, Any]) -> tuple[Any, Any]:
    """A sprite's RGB and 0..1 alpha: its own alpha channel, or a flat `key_color` background keyed out.

    It is keyed at full size and only then scaled (premultiplied), and `despill` (default on) takes
    the key colour's excess out of what stays, so no tint of it is left on thin edges.
    """
    import numpy as np
    from PIL import Image

    im = Image.open(path)
    if "key_color" in cfg:
        rgb = np.asarray(im.convert("RGB"), dtype=np.float32)
        key = np.asarray(cfg["key_color"], dtype=np.float32)
        dist = np.sqrt(((rgb - key) ** 2).sum(axis=-1))
        tol = float(cfg.get("key_tolerance", 90.0))
        alpha = np.clip((dist - tol) / max(tol * 0.5, 1.0), 0.0, 1.0)
        # pull the key colour's spill out of the soft edge
        a3 = alpha[..., None]
        rgb = np.where(a3 > 0, (rgb - key * (1.0 - a3)) / np.maximum(a3, 1e-3), rgb)
        rgb = np.clip(rgb, 0, 255)
        if cfg.get("despill", True):
            high = key > 127
            if high.any() and (~high).any():
                spill = np.clip(rgb[..., high].min(axis=-1) - rgb[..., ~high].max(axis=-1), 0, None)
                rgb[..., high] -= spill[..., None]
    else:
        rgba = np.asarray(im.convert("RGBA"), dtype=np.float32)
        rgb, alpha = rgba[..., :3], rgba[..., 3] / 255.0
    scale = float(cfg.get("scale", 1.0))
    if scale != 1.0:
        h, w = alpha.shape
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
        premult = [Image.fromarray(rgb[..., c] * alpha).resize(size, Image.LANCZOS) for c in range(3)]
        alpha_s = np.clip(np.asarray(Image.fromarray(alpha.astype(np.float32)).resize(size, Image.LANCZOS)), 0.0, 1.0)
        rgb = np.stack([np.asarray(ch) for ch in premult], axis=-1) / np.maximum(alpha_s[..., None], 1e-3)
        rgb, alpha = np.clip(rgb, 0, 255), alpha_s
    return rgb, alpha


def sprite_pose(cfg: dict[str, Any], sprite_size: tuple[int, int], frame_size: tuple[int, int], frame_idx: int, total_frames: int) -> tuple[float, float, float] | None:
    """Centre and rotation of a sprite crossing the frame along `path` during `window`; None outside it.

    It rolls (`roll: true`, default: turns by distance over its radius), hops `bounces` times up to
    `bounce` px, and must be wholly off frame at both path ends so it never pops in.
    """
    sw, sh = sprite_size
    w, h = frame_size
    (x0, y0), (x1, y1) = cfg["path"]
    half = math.hypot(sw, sh) / 2.0
    for px, py in ((x0, y0), (x1, y1)):
        if px + half > 0 and px - half < w and py + half > 0 and py - half < h:
            raise ValueError(f"Sprite path point ({px}, {py}) leaves part of the sprite on the {w}x{h} frame; start and end it fully off frame.")
    t0, t1 = (float(v) for v in cfg.get("window", [0.0, 1.0]))
    if not 0.0 <= t0 < t1 <= 1.0:
        raise ValueError("Sprite `window` is [start, end] within 0..1, start before end.")
    t = frame_idx / float(total_frames)
    if not t0 <= t <= t1:
        return None
    u = (t - t0) / (t1 - t0)
    cx, cy = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
    bounces = int(cfg.get("bounces", 0))
    if bounces > 0:
        cy -= float(cfg.get("bounce", 20.0)) * abs(math.sin(math.pi * bounces * u))
    angle = 0.0
    if cfg.get("roll", True):
        dist = math.hypot(x1 - x0, y1 - y0) * u
        angle = -math.degrees(dist / max(min(sw, sh) / 2.0, 1.0)) * (1.0 if x1 >= x0 else -1.0)
    angle += float(cfg.get("spin", 0.0)) * u
    return cx, cy, angle


def paste_sprite(canvas: Any, rgb: Any, alpha: Any, pose: tuple[float, float, float]) -> Any:
    import numpy as np
    from PIL import Image

    cx, cy, angle = pose
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    amask = Image.fromarray((alpha * 255).astype(np.uint8))
    if angle:
        img = img.rotate(angle, resample=Image.BICUBIC, expand=True)
        amask = amask.rotate(angle, resample=Image.BICUBIC, expand=True)
    srgb = np.asarray(img, dtype=np.float32)
    sa = np.asarray(amask, dtype=np.float32)[..., None] / 255.0
    sh, sw = sa.shape[:2]
    h, w = canvas.shape[:2]
    x0, y0 = int(round(cx - sw / 2.0)), int(round(cy - sh / 2.0))
    cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x0 + sw, w), min(y0 + sh, h)
    if cx0 >= cx1 or cy0 >= cy1:
        return canvas
    sl = (slice(cy0 - y0, cy1 - y0), slice(cx0 - x0, cx1 - x0))
    region = canvas[cy0:cy1, cx0:cx1]
    canvas[cy0:cy1, cx0:cx1] = region * (1.0 - sa[sl]) + srgb[sl] * sa[sl]
    return canvas


def apply_ripples(canvas: Any, mask: Any, cfg: dict[str, Any], frame_idx: int, total_frames: int) -> Any:
    """Wobble a masked area like reflections on water: travelling sine waves, whole `cycles` per loop.

    Each pixel is displaced sideways by `amplitude` px along horizontal bands `wavelength` px apart,
    with a second, finer wave (`detail`, 0..1) on top; both advance whole cycles per loop.
    """
    import numpy as np
    from scipy.ndimage import map_coordinates

    h, w, _ = canvas.shape
    cycles = int(cfg.get("cycles", 3))
    if cycles < 1:
        raise ValueError("Ripple `cycles` is whole wave periods per loop, 1 or more.")
    amp = float(cfg.get("amplitude", 3.0))
    lam = max(float(cfg.get("wavelength", 18.0)), 2.0)
    detail = float(cfg.get("detail", 0.4))
    phase = 2 * math.pi * cycles * frame_idx / float(total_frames)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = amp * (np.sin(2 * math.pi * yy / lam - phase) + detail * np.sin(2 * math.pi * (yy / (lam * 0.37) + xx / (lam * 3.1)) - 2 * phase))
    dy = 0.3 * amp * np.sin(2 * math.pi * xx / (lam * 2.3) - phase)
    m = mask[..., 0]
    coords = [np.clip(yy + dy * m, 0, h - 1), np.clip(xx + dx * m, 0, w - 1)]
    out = np.stack([map_coordinates(canvas[..., c], coords, order=1, mode="nearest") for c in range(3)], axis=-1)
    return canvas * (1.0 - mask) + out * mask


def composite_from_spec(spec_path: Path, out_path: Path) -> dict[str, Any]:
    """Composite isolated regional-crop MP4 clips onto a native-res cover per JSON spec."""
    import numpy as np
    from PIL import Image

    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    def resolve_masks(node: Any) -> None:  # an area's `mask` image sits beside the spec
        if isinstance(node, dict):
            if isinstance(node.get("mask"), str) and not Path(node["mask"]).is_absolute():
                node["mask"] = str((spec_path.parent / node["mask"]).resolve())
            for v in node.values():
                resolve_masks(v)
        elif isinstance(node, list):
            for v in node:
                resolve_masks(v)

    resolve_masks(spec)
    base_path = Path(spec["base_image"])
    if not base_path.is_absolute():
        base_path = (spec_path.parent / base_path).resolve()
    base_im = Image.open(base_path).convert("RGB")
    base_arr = np.asarray(base_im, dtype=np.float32)
    fps = float(spec.get("fps", 16.0))
    drop_last = bool(spec.get("drop_last_frame", False))

    loaded_regions = []
    min_frames = None
    for reg in spec.get("regions", []):
        rframes = []
        for k, v in enumerate(reg["video"] if isinstance(reg["video"], list) else [reg["video"]]):
            # an entry is a path, or {"file": path, "reverse": true} to play a clean clip backwards
            # (a gesture's clean return half, reversed, stands in for a broken outbound half)
            vpath = Path(v["file"] if isinstance(v, dict) else v)
            if not vpath.is_absolute():
                vpath = (spec_path.parent / vpath).resolve()
            clip, rfps = read_video_frames(vpath)
            if isinstance(v, dict) and v.get("reverse"):
                clip = clip[::-1]
            # clips listed together run end to end (calm into a gust, the gust back to calm); each
            # later clip starts on the frame the one before ended on, so that repeat is dropped
            rframes = rframes + (clip[1:] if k else clip)
        fps = float(spec.get("fps", rfps))
        if drop_last and len(rframes) > 1:
            rframes = rframes[:-1]
        speed = int(reg.get("speed", 1))
        if speed < 1:
            raise ValueError("A region's `speed` is a whole number, 1 or more.")
        if speed > 1:  # every `speed`-th frame: the same motion, faster and harder, repeated to fill the loop
            rframes = rframes[::speed]
        if reg.get("once"):  # a gesture (a nod) that plays once from loop frame `start`, at rest otherwise
            if not spec.get("frames"):
                raise ValueError("A region played `once` needs the spec's `frames`.")
            total, start = int(spec["frames"]), int(reg.get("start", 0))
            if start < 0 or start + len(rframes) > total:
                raise ValueError(f"Region {reg.get('name', '')} plays {len(rframes)} frames from {start}; the loop has {total}.")
            rframes = [rframes[0]] * start + rframes + [rframes[0]] * (total - start - len(rframes))
        elif speed > 1:
            if spec.get("frames"):
                total = int(spec["frames"])
                plays = max(1, -(-total // len(rframes)))  # fewest repeats the clip can fill
                if total % plays:
                    raise ValueError(f"Region {reg.get('name', vpath.name)} at `speed` {speed} cannot repeat evenly in {total} frames.")
                rframes = rframes[: total // plays]
        wrap_n = int(reg.get("tail_wrap_frames", 0))
        if wrap_n > 0:
            rframes = apply_tail_wrap(rframes, wrap_n)
        min_frames = len(rframes) if min_frames is None else min(min_frames, len(rframes))

        x0, y0 = int(reg["offset"][0]), int(reg["offset"][1])
        ch, cw, _ = rframes[0].shape
        poly = reg.get("polygon") or [[0, 0], [cw, 0], [cw, ch], [0, ch]]
        feather = float(reg.get("feather", 6.0))
        mask = make_polygon_mask((cw, ch), poly, feather=feather)
        ref_crop = base_arr[y0 : y0 + ch, x0 : x0 + cw]
        if reg.get("color_match", True):
            s_m, r_m, gain = compute_color_match(rframes[0], ref_crop, mask)
        else:
            s_m = np.zeros(3, dtype=np.float32)
            r_m = np.zeros(3, dtype=np.float32)
            gain = np.ones(3, dtype=np.float32)
        loaded_regions.append((x0, y0, cw, ch, mask, ref_crop, s_m, r_m, gain, rframes))

    total_frames = int(spec.get("frames") or min_frames or 80)
    sync_warp = spec.get("sync_warp")
    size = (base_im.width, base_im.height)
    turns = []
    for cfg in spec.get("turns", []):
        source = None
        if cfg.get("source"):
            src_path = Path(cfg["source"])
            if not src_path.is_absolute():
                src_path = (spec_path.parent / src_path).resolve()
            src_im = Image.open(src_path).convert("RGB")
            if src_im.size != base_im.size:
                raise ValueError(f"Turn `source` {src_path.name} is {src_im.size[0]}x{src_im.size[1]}; the cover is {size[0]}x{size[1]}.")
            source = np.asarray(src_im, dtype=np.float32)
        tmask = union_mask(size, cfg["areas"])
        plate = tkey = None
        if cfg.get("clean_plate"):
            plate_path = Path(cfg["clean_plate"])
            if not plate_path.is_absolute():
                plate_path = (spec_path.parent / plate_path).resolve()
            plate_im = Image.open(plate_path).convert("RGB")
            if plate_im.size != base_im.size:
                raise ValueError(f"`clean_plate` {plate_path.name} is {plate_im.size[0]}x{plate_im.size[1]}; the cover is {size[0]}x{size[1]}.")
            plate = np.asarray(plate_im, dtype=np.float32)
            tkey = tmask * plate_key(base_arr if source is None else source, plate, cfg.get("key", {}))
        turns.append((cfg, tmask, source, plate, tkey))
    lights = []
    for cfg in spec.get("lights", []):
        lit = None
        if cfg.get("lit_image"):
            lit_path = Path(cfg["lit_image"])
            if not lit_path.is_absolute():
                lit_path = (spec_path.parent / lit_path).resolve()
            lit_im = Image.open(lit_path).convert("RGB")
            if lit_im.size != base_im.size:
                raise ValueError(f"`lit_image` {lit_path.name} is {lit_im.size[0]}x{lit_im.size[1]}; the cover is {size[0]}x{size[1]}.")
            lit = np.asarray(lit_im, dtype=np.float32)
        lmask = union_mask(size, cfg["areas"])
        if cfg.get("exclude"):  # lit by another, steady light: keep it out of this one's flicker
            lmask = lmask * (1.0 - union_mask(size, cfg["exclude"]))
        lights.append((lmask, light_curve(cfg, total_frames), lit))
    spins = []
    for cfg in spec.get("spins", []):
        plate_path = Path(cfg["clean_plate"])
        if not plate_path.is_absolute():
            plate_path = (spec_path.parent / plate_path).resolve()
        plate_im = Image.open(plate_path).convert("RGB")
        if plate_im.size != base_im.size:
            raise ValueError(f"`clean_plate` {plate_path.name} is {plate_im.size[0]}x{plate_im.size[1]}; the cover is {size[0]}x{size[1]}.")
        spin_scale(cfg, 0, total_frames)  # check the motion before rendering anything
        plate = np.asarray(plate_im, dtype=np.float32)
        spins.append((cfg, plate, union_mask(size, cfg["areas"]) * plate_key(base_arr, plate, cfg.get("key", {}))))
    reveals = []
    for cfg in spec.get("reveals", []):
        plate_path = Path(cfg["clean_plate"])
        if not plate_path.is_absolute():
            plate_path = (spec_path.parent / plate_path).resolve()
        plate_im = Image.open(plate_path).convert("RGB")
        if plate_im.size != base_im.size:
            raise ValueError(f"`clean_plate` {plate_path.name} is {plate_im.size[0]}x{plate_im.size[1]}; the cover is {size[0]}x{size[1]}.")
        plate = np.asarray(plate_im, dtype=np.float32)
        rkey = union_mask(size, cfg["areas"]) * plate_key(base_arr, plate, cfg.get("key", {}))
        reveal_level(cfg, rkey, 0, total_frames)  # check the timing before rendering anything
        reveals.append((cfg, plate, rkey))
    sprites = []
    for cfg in spec.get("sprites", []):
        sp_path = Path(cfg["image"])
        if not sp_path.is_absolute():
            sp_path = (spec_path.parent / sp_path).resolve()
        srgb, salpha = load_sprite(sp_path, cfg)
        sprite_pose(cfg, (srgb.shape[1], srgb.shape[0]), size, 0, total_frames)  # check the path first
        sprites.append((cfg, srgb, salpha))
    ripples = []
    for cfg in spec.get("ripples", []):
        if int(cfg.get("cycles", 3)) < 1:
            raise ValueError("Ripple `cycles` is whole wave periods per loop, 1 or more.")
        ripples.append((cfg, union_mask(size, cfg["areas"])))
    rains = list(spec.get("rain", []))
    for cfg in rains:
        if int(cfg.get("cycles", 6)) < 1:
            raise ValueError("Rain `cycles` is whole falls per loop, 1 or more.")
    shadows = list(spec.get("shadows", []))
    for cfg in shadows:
        shadow_mask(size, cfg, 0, total_frames)  # check the path before rendering anything
    shadow_areas = [union_mask(size, cfg["areas"]) if cfg.get("areas") else None for cfg in shadows]
    steams = list(spec.get("steam", []))

    def spec_file(value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else (spec_path.parent / path).resolve()

    def spec_rgb(value: str, label: str) -> Any:
        im = Image.open(spec_file(value)).convert("RGB")
        if im.size != size:
            raise ValueError(f"{label} {Path(value).name} is {im.size[0]}x{im.size[1]}; the cover is {size[0]}x{size[1]}.")
        return np.asarray(im, dtype=np.float32)

    depth = None
    if spec.get("depth"):
        depth = fx.load_depth(spec_file(spec["depth"]), size, invert=bool(spec.get("depth_invert", False)),
                              blur=float(spec.get("depth_blur", 0.0)))
    parallax = spec.get("parallax")
    if parallax:
        if depth is None:
            raise ValueError("`parallax` needs the spec's `depth` map (the `depth` subcommand makes one).")
        fx.parallax_offsets(parallax, 0, total_frames)  # check the motion before rendering anything
    chains = []
    for cfg in spec.get("chains", []):
        plate = spec_rgb(cfg["clean_plate"], "`clean_plate`")
        rest = fx.resample_polyline(cfg["points"], int(cfg.get("segments", 12)))
        fx.chain_pose(rest, cfg, 0, total_frames)
        chains.append((cfg, plate, union_mask(size, cfg["areas"]) * plate_key(base_arr, plate, cfg.get("key", {})), rest))
    particle_sets = []
    for cfg in spec.get("particles", []):
        pdepth = depth if cfg.get("use_depth", True) else None
        if cfg.get("anchor"):
            if pdepth is None:
                raise ValueError("A particle `anchor` places them by depth: it needs the spec's `depth` map.")
            cfg = {**cfg, "layers": fx.anchored_layers(pdepth, cfg["anchor"], float(cfg.get("spread", 0.06)))}
        parea, bounds = None, None
        if cfg.get("areas"):
            parea = union_mask(size, cfg["areas"])
            ys, xs = np.nonzero(parea[..., 0] > 0.02)
            if len(xs):
                bounds = (float(xs.min()), float(ys.min()), float(xs.max() + 1), float(ys.max() + 1))
        field = fx.particle_field(size, cfg, bounds)
        particle_sets.append((field, pdepth, parea))
    relight = spec.get("relight")
    relight_state = None
    if relight:
        if relight.get("normal_map"):
            normals = fx.normals_from_image(spec_rgb(relight["normal_map"], "`normal_map`"),
                                            green_up=bool(relight.get("normal_green_up", True)))
        elif depth is not None:
            lum = base_arr.mean(axis=-1) / 255.0
            normals = fx.normals_from_depth(depth, strength=float(relight.get("strength", 2.4)),
                                            detail=lum if relight.get("detail", True) else None)
        else:
            raise ValueError("`relight` needs a `normal_map` or the spec's `depth` map.")
        if not relight.get("lights"):
            raise ValueError("`relight` needs at least one entry in `lights`.")
        levels = []
        for light in relight["lights"]:
            fx.light_position(light, 0, total_frames)
            levels.append(light_curve({"base": 1.0, **light}, total_frames))
        rarea = union_mask(size, relight["areas"]) if relight.get("areas") else None
        relight_state = (normals, levels, rarea)
    film = spec.get("film")
    film_lut = None
    if film and film.get("lut"):
        film_lut = fx.parse_cube(spec_file(film["lut"]).read_text(encoding="utf-8"))

    out_frames = []
    for i in range(total_frames):
        canvas = apply_sync_warp(base_arr, sync_warp, i, total_frames) if sync_warp else base_arr.copy()
        still = canvas.copy()
        for cfg, tmask, source, plate, tkey in turns:
            canvas = apply_turn(canvas, still if source is None else source, cfg, tmask, i, total_frames, plate, tkey)
        for cfg, plate, smask_ in spins:
            canvas = apply_spin(canvas, still, plate, smask_, cfg, i, total_frames)
        for cfg, plate, ckey, rest in chains:
            canvas = fx.apply_chain(canvas, still, plate, ckey, rest, cfg, i, total_frames)
        for cfg, plate, rkey in reveals:
            v = reveal_level(cfg, rkey, i, total_frames)
            canvas = canvas * (1.0 - rkey) + (plate * (1.0 - v) + still * v) * rkey
        for x0, y0, cw, ch, mask, ref_crop, s_m, r_m, gain, rframes in loaded_regions:
            rf = (rframes[i % len(rframes)] - s_m) * gain + r_m
            bg = canvas[y0 : y0 + ch, x0 : x0 + cw]  # what is already there, so overlapping regions keep each other's motion
            canvas[y0 : y0 + ch, x0 : x0 + cw] = bg * (1.0 - mask) + rf * mask
        for cfg, rmask in ripples:
            canvas = apply_ripples(canvas, rmask, cfg, i, total_frames)
        for cfg, srgb, salpha in sprites:
            pose = sprite_pose(cfg, (srgb.shape[1], srgb.shape[0]), size, i, total_frames)
            if pose is not None:
                canvas = paste_sprite(canvas, srgb, salpha, pose)
        for lmask, levels, lit in lights:
            v = levels[i]
            if lit is None:
                canvas = canvas * (1.0 - lmask * (1.0 - v))
            else:
                canvas = canvas * (1.0 - lmask * v) + lit * (lmask * v)
        if relight_state is not None:
            normals, levels, rarea = relight_state
            canvas = fx.apply_relight(canvas, normals, relight, levels, i, total_frames, rarea)
        for cfg, sarea in zip(shadows, shadow_areas):
            smask = shadow_mask(size, cfg, i, total_frames)
            if smask is not None:
                if sarea is not None:
                    smask = smask * sarea
                canvas = canvas * (1.0 - smask * float(cfg.get("strength", 0.35)))
        for cfg in steams:
            alpha = steam_layer(size, cfg, i, total_frames)[..., None] * float(cfg.get("opacity", 0.5))
            colour = np.asarray(cfg.get("color", [250, 248, 242]), dtype=np.float32)
            canvas = canvas * (1.0 - alpha) + colour * alpha
        for cfg in rains:
            alpha = rain_layer(size, cfg, i, total_frames) * float(cfg.get("opacity", 0.35))
            colour = np.asarray(cfg.get("color", [215, 220, 225]), dtype=np.float32)
            canvas = canvas * (1.0 - alpha) + colour * alpha
        for field, pdepth, parea in particle_sets:
            canvas = fx.apply_particles(canvas, field, i, total_frames, pdepth, parea)
        if parallax:
            canvas = fx.apply_parallax(canvas, depth, parallax, i, total_frames)
        out_frames.append(canvas)
    hold = int(spec.get("hold", 1))
    out_frames = hold_frames(out_frames, hold)
    if film:
        out_frames = [fx.apply_film(f, film, k // max(hold, 1), film_lut) for k, f in enumerate(out_frames)]

    write_video_frames(out_frames, out_path, fps=fps, crf=int(spec.get("crf", 17)))
    return {
        "output": str(out_path),
        "frames": total_frames,
        "fps": fps,
        "duration_s": round(total_frames / fps, 2),
        "resolution": f"{base_im.width}x{base_im.height}",
        "regions": len(loaded_regions),
        "turns": len(turns),
        "lights": len(lights),
        "shadows": len(shadows),
        "steam": len(steams),
        "spins": len(spins),
        "reveals": len(reveals),
        "sprites": len(sprites),
        "ripples": len(ripples),
        "rain": len(rains),
        "chains": len(chains),
        "particles": len(particle_sets),
        "relight": len(relight["lights"]) if relight else 0,
        "parallax": bool(parallax),
        "film": bool(film),
        "hold": hold,
    }


def _fit_clip_frames(frames: list[Any], target_n: int, target_size: tuple[int, int]) -> list[Any]:
    import numpy as np
    from PIL import Image

    w, h = target_size
    resized = []
    for arr in frames:
        if arr.shape[1] != w or arr.shape[0] != h:
            im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).resize((w, h), Image.Resampling.LANCZOS)
            resized.append(np.asarray(im, dtype=np.float32))
        else:
            resized.append(arr)
    if len(resized) >= target_n:
        return resized[:target_n]
    if len(resized) == 1:
        return [resized[0]] * target_n
    # Seamless ping-pong extend if a clip is shorter than its shot slot
    out = list(resized)
    rev = list(reversed(resized[:-1])) + resized[1:]
    idx = 0
    while len(out) < target_n:
        out.append(rev[idx % len(rev)])
        idx += 1
    return out


def assemble_music_video(
    plan_path: Path,
    clips_dir: Path,
    audio_path: Path,
    out_path: Path,
    fps: float = 16.0,
    crossfade_s: float = 0.0,
    size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Assemble timed shots from `plan.json` (MP4 clips or still-image fallbacks) + audio into an MP4."""
    import numpy as np
    from PIL import Image

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    shots = plan.get("shots") or []
    if not shots:
        raise ValueError(f"No shots found in {plan_path}")

    resolved_shots = []
    target_size = size
    for idx, shot in enumerate(shots, 1):
        sid = str(shot.get("shot_id") or shot.get("id") or f"shot_{idx:02d}")
        dur = float(
            shot.get("duration_s")
            or (float(shot.get("end_s", 0)) - float(shot.get("start_s", 0)))
            or 5.0
        )
        clip_cand = clips_dir / f"{sid}.mp4"
        if not clip_cand.exists():
            alt = clips_dir / f"shot_{idx:02d}.mp4"
            if alt.exists():
                clip_cand = alt

        still_cand = None
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            p = clips_dir / f"{sid}{ext}"
            if p.exists():
                still_cand = p
                break

        if clip_cand.exists():
            frames, _ = read_video_frames(clip_cand)
            if target_size is None:
                target_size = (frames[0].shape[1], frames[0].shape[0])
            resolved_shots.append((sid, dur, frames, "video"))
        elif still_cand is not None:
            im = Image.open(still_cand).convert("RGB")
            arr = np.asarray(im, dtype=np.float32)
            if target_size is None:
                target_size = (im.width, im.height)
            resolved_shots.append((sid, dur, [arr], "still"))
        else:
            raise FileNotFoundError(
                f"Missing clip or still for {sid} inside {clips_dir} (expected {sid}.mp4 or {sid}.jpg/.png)."
            )

    assert target_size is not None
    xfade_n = max(0, int(round(crossfade_s * fps)))
    timeline: list[Any] = []
    for sid, dur, raw_frames, _kind in resolved_shots:
        n_frames = max(1, int(round(dur * fps)))
        fitted = _fit_clip_frames(raw_frames, n_frames, target_size)
        if xfade_n > 0 and timeline and len(fitted) > xfade_n and len(timeline) >= xfade_n:
            for k in range(xfade_n):
                alpha = (k + 1) / (xfade_n + 1)
                timeline[-xfade_n + k] = timeline[-xfade_n + k] * (1.0 - alpha) + fitted[k] * alpha
            timeline.extend(fitted[xfade_n:])
        else:
            timeline.extend(fitted)

    write_video_frames(timeline, out_path, fps=fps, audio_path=audio_path)
    return {
        "output": str(out_path),
        "shots_assembled": len(resolved_shots),
        "total_frames": len(timeline),
        "fps": fps,
        "duration_s": round(len(timeline) / fps, 2),
        "resolution": f"{target_size[0]}x{target_size[1]}",
        "audio": str(audio_path),
    }


KEYFRAME_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
SIZE_BY_ASPECT = {"16:9": (832, 480), "9:16": (480, 832), "1:1": (640, 640)}


def parse_box(text: str) -> tuple[int, int, int, int]:
    """Parse an `x,y,w,h` box (non-negative x/y, positive w/h)."""
    try:
        x, y, w, h = (int(v) for v in text.split(","))
    except ValueError as exc:
        raise ValueError(f"Box {text!r} must be four integers x,y,w,h.") from exc
    if x < 0 or y < 0 or w <= 0 or h <= 0:
        raise ValueError(f"Box {text!r} needs x,y >= 0 and w,h > 0.")
    return x, y, w, h


def snap_box(box: tuple[int, int, int, int], img_w: int, img_h: int) -> tuple[int, int, int, int]:
    """Grow a box to Wan-valid dimensions (multiples of 16, at least 64) around its centre,
    shifted inside the image. Raises ValueError when the image itself is too small."""
    x, y, w, h = box
    if x >= img_w or y >= img_h:
        raise ValueError(f"Box {box} starts outside the {img_w}x{img_h} image.")

    def _axis(start: int, length: int, limit: int) -> tuple[int, int]:
        cap = (limit // 16) * 16
        if cap < 64:
            raise ValueError(f"Image side {limit}px is too small for a 64px Wan crop.")
        snapped = min(cap, max(64, -(-length // 16) * 16))
        new_start = start - (snapped - length) // 2
        new_start = max(0, min(new_start, limit - snapped))
        return new_start, snapped

    nx, nw = _axis(x, w, img_w)
    ny, nh = _axis(y, h, img_h)
    return nx, ny, nw, nh


def flash_delta(original: Any, clean: Any, box: tuple[int, int, int, int], feather: float = 0.0) -> Any:
    """The flash layer: max(0, original - clean) per channel, kept only inside `box`
    (soft-edged by `feather` px), as a float32 HxWx3 array the size of `original`."""
    import numpy as np

    orig = np.asarray(original, dtype=np.float32)
    cln = np.asarray(clean, dtype=np.float32)
    if orig.shape != cln.shape:
        raise ValueError(f"Original {orig.shape} and clean {cln.shape} frames differ in size.")
    h, w = orig.shape[:2]
    x, y, bw, bh = box
    if x >= w or y >= h:
        raise ValueError(f"Box {box} starts outside the {w}x{h} image.")
    mask = np.zeros((h, w), dtype=np.float32)
    mask[y : min(h, y + bh), x : min(w, x + bw)] = 1.0
    if feather > 0:
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
        edge = np.minimum.reduce([xs - x, (x + bw - 1) - xs, ys - y, (y + bh - 1) - ys])
        mask = np.where(mask > 0, np.clip((edge + 1.0) / feather, 0.0, 1.0), 0.0).astype(np.float32)
    delta = np.clip(orig - cln, 0.0, 255.0)
    return delta * mask[:, :, None]


def find_keyframe(frames_dir: Path, shot_id: str, index: int) -> Path | None:
    """A shot's keyframe: `<shot_id>.<ext>`, `<NN>.<ext>` or `<N>.<ext>` (first match)."""
    for stem in (shot_id, f"{index:02d}", str(index)):
        for ext in KEYFRAME_EXTS:
            cand = frames_dir / f"{stem}{ext}"
            if cand.is_file():
                return cand
    return None


BATCH_MANIFEST = "batch-manifest.json"


def read_batch_manifest(clips_dir: Path) -> dict[str, Any]:
    """What `batch` rendered into `clips_dir` (per shot: mode, seed, images); {} when none."""
    path = clips_dir / BATCH_MANIFEST
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def plan_batch(
    plan: dict[str, Any],
    frames_dir: Path,
    clips_dir: Path,
    *,
    mode: str = "draft",
    hero_shots: set[str] | None = None,
    overwrite: bool = False,
) -> list[dict[str, Any]]:
    """Per-shot render jobs for a full-song batch, in plan order.

    A shot bridges into the next (`--end-image` = the next shot's keyframe) only when its
    `leads_into_shot_id` names that next shot; every other shot is a single-start clip.
    Hero shots render in quality mode, the rest in `mode`. An existing non-empty
    `<clips_dir>/<shot_id>.mp4` is skipped, so a stopped batch resumes, unless `overwrite` or
    the batch manifest says that clip was a draft and the shot is now a hero (the hybrid pass)."""
    if "shots" not in plan and isinstance(plan.get("metrics"), dict):
        plan = plan["metrics"]
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("Plan has no `shots` list.")
    heroes = hero_shots or set()
    ids = [str(s.get("shot_id") or f"shot-{i:02d}") for i, s in enumerate(shots, 1)]
    unknown = sorted(heroes - set(ids))
    if unknown:
        raise ValueError(f"Unknown hero shot id(s): {', '.join(unknown)}.")
    keyframes = [find_keyframe(frames_dir, sid, i) for i, sid in enumerate(ids, 1)]
    rendered_modes = {k: v.get("mode") for k, v in read_batch_manifest(clips_dir).items() if isinstance(v, dict)}

    jobs: list[dict[str, Any]] = []
    for i, (shot, sid) in enumerate(zip(shots, ids)):
        out = clips_dir / f"{sid}.mp4"
        job: dict[str, Any] = {
            "shot_id": sid,
            "mode": "quality" if sid in heroes else mode,
            "image": str(keyframes[i]) if keyframes[i] else None,
            "end_image": None,
            "prompt": str(shot.get("motion_prompt") or shot.get("prompt") or "").strip(),
            "output": str(out),
        }
        nxt = ids[i + 1] if i + 1 < len(ids) else None
        if nxt and str(shot.get("leads_into_shot_id") or "") == nxt:
            job["end_image"] = str(keyframes[i + 1]) if keyframes[i + 1] else None
            if not keyframes[i + 1]:
                job["status"] = "missing_keyframe"
                job["error"] = f"Bridge target {nxt} has no keyframe in {frames_dir}."
        if not keyframes[i]:
            job["status"] = "missing_keyframe"
            job["error"] = f"No keyframe for {sid} in {frames_dir} (expected {sid}.png/.jpg/.webp/.bmp)."
        elif not job["prompt"]:
            job["status"] = "missing_prompt"
            job["error"] = f"Shot {sid} has no `prompt` or `motion_prompt`."
        elif "status" not in job:
            exists = out.is_file() and out.stat().st_size > 0
            upgrade = rendered_modes.get(sid) == "draft" and job["mode"] == "quality"
            job["status"] = "skipped_existing" if (exists and not overwrite and not upgrade) else "pending"
        jobs.append(job)
    return jobs


def run_batch(
    jobs: list[dict[str, Any]],
    *,
    server: str,
    width: int,
    height: int,
    frames: int,
    fps: int,
    seed: int,
    negative: str = DEFAULT_NEGATIVE,
) -> list[dict[str, Any]]:
    """Render every pending job one at a time, recording seed/elapsed or the error per shot.
    Each finished shot is reported on stderr as one JSON line."""
    validate_dimensions(width, height, frames)
    for n, job in enumerate(jobs):
        if job["status"] != "pending":
            print(json.dumps({"shot_id": job["shot_id"], "status": job["status"]}), file=sys.stderr, flush=True)
            continue
        steps, split_step, cfg, use_lora = resolve_mode_defaults(job["mode"], None, None, None, None)
        shot_seed = seed + n if seed >= 0 else random.randint(1, 2**31 - 1)
        try:
            img_name = upload_image(server, Path(job["image"]))
            end_name = upload_image(server, Path(job["end_image"])) if job["end_image"] else None
            wf = build_wan22_workflow(
                image_name=img_name,
                prompt=job["prompt"],
                negative=negative,
                end_image_name=end_name,
                width=width,
                height=height,
                frames=frames,
                fps=fps,
                steps=steps,
                split_step=split_step,
                cfg=cfg,
                seed=shot_seed,
                use_lora=use_lora,
                prefix=f"video/sbm_batch_{job['shot_id']}",
            )
            out_path = Path(job["output"])
            out_path.parent.mkdir(parents=True, exist_ok=True)
            res = execute_workflow(server, wf, out_path)
            job.update(status="rendered", seed=shot_seed, elapsed_s=res.get("elapsed_s"))
            manifest = read_batch_manifest(out_path.parent)
            manifest[job["shot_id"]] = {k: job.get(k) for k in ("mode", "seed", "image", "end_image", "prompt")}
            (out_path.parent / BATCH_MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        except Exception as exc:  # one failed shot must not lose the rest of an unattended batch
            job.update(status="failed", seed=shot_seed, error=str(exc))
        print(json.dumps({k: job.get(k) for k in ("shot_id", "status", "mode", "seed", "error")}), file=sys.stderr, flush=True)
    return jobs


def crop_region(
    cover: Path,
    box: tuple[int, int, int, int],
    out_dir: Path,
    name: str,
    spec_path: Path | None = None,
    feather: float = 6.0,
) -> dict[str, Any]:
    """Cut a Wan-valid region out of a full-res cover and add it to a `composite` spec stub."""
    from PIL import Image

    im = Image.open(cover).convert("RGB")
    x, y, w, h = snap_box(box, im.width, im.height)
    out_dir.mkdir(parents=True, exist_ok=True)
    crop_path = out_dir / f"{name}.png"
    im.crop((x, y, x + w, y + h)).save(crop_path)

    spec_file = spec_path or (out_dir / "composite-spec.json")
    if spec_file.is_file():
        spec = json.loads(spec_file.read_text(encoding="utf-8"))
    else:
        spec = {"base_image": str(cover.resolve()), "fps": 16, "regions": []}
    region = {
        "name": name,
        "video": str((out_dir / f"{name}.mp4").resolve()),
        "offset": [x, y],
        "feather": feather,
        "color_match": True,
    }
    spec["regions"] = [r for r in spec.get("regions", []) if r.get("name") != name] + [region]
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return {
        "status": "pass",
        "crop": str(crop_path),
        "requested_box": list(box),
        "box": [x, y, w, h],
        "width": w,
        "height": h,
        "spec": str(spec_file),
        "region_video": region["video"],
        "next_step": f"Render the crop with `animate --image {crop_path} --width {w} --height {h} --output {region['video']}`, then `composite --spec {spec_file}`.",
    }


COMFY_MODELS_HINT = "~/ComfyUI/models"
DEPTH_MODEL = "depth_anything_3_mono_large.safetensors"
DEPTH_MODEL_URL = "https://huggingface.co/Comfy-Org/Depth-Anything-3/resolve/main/geometry_estimation/" + DEPTH_MODEL
MATTE_MODEL = "birefnet.safetensors"
MATTE_MODEL_URL = "https://huggingface.co/Comfy-Org/BiRefNet/resolve/main/background_removal/" + MATTE_MODEL


def require_comfy_model(server: str, node: str, field: str, name: str, folder: str, url: str) -> None:
    """Fail early, with the download that fixes it, when a ComfyUI node or its model file is missing."""
    import requests

    info = requests.get(f"http://{server}/object_info/{node}", timeout=15).json()
    if node not in info:
        raise RuntimeError(f"ComfyUI has no `{node}` node; update ComfyUI (it ships in core since 2026-12).")
    if name not in _extract_combo_choices(info, node, field):
        raise RuntimeError(
            f"Model {name} is not in {COMFY_MODELS_HINT}/{folder}/. Download it (with the owner's yes) from {url} "
            f"into that folder, then run again."
        )


def build_depth_workflow(image_name: str, model: str = DEPTH_MODEL, resolution: int = 1008,
                         sky_clip: bool = False, normalization: str = "v2_style") -> dict[str, Any]:
    """Stock ComfyUI Depth Anything 3 graph: one still in, a greyscale depth PNG out."""
    if resolution % 14 or not 140 <= resolution <= 2520:
        raise ValueError("Depth `resolution` is a multiple of 14 between 140 and 2520.")
    if normalization not in ("v2_style", "min_max"):
        raise ValueError("Depth `normalization` is v2_style or min_max.")
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": "LoadDA3Model", "inputs": {"model_name": model, "weight_dtype": "default"}},
        "3": {"class_type": "DA3Inference", "inputs": {
            "da3_model": ["2", 0], "image": ["1", 0], "resolution": resolution,
            "resize_method": "upper_bound_resize", "mode": "mono"}},
        "4": {"class_type": "DA3Render", "inputs": {
            "da3_geometry": ["3", 0], "output": "depth",
            "output.normalization": normalization, "output.apply_sky_clip": sky_clip}},
        "5": {"class_type": "SaveImage", "inputs": {"images": ["4", 0], "filename_prefix": "suno-visuals/depth"}},
    }


def build_matte_workflow(image_name: str, model: str = MATTE_MODEL, resolution: int = 1024) -> dict[str, Any]:
    """Stock ComfyUI background removal graph: one image in, its foreground mask out as a PNG."""
    if resolution % 32 or not 256 <= resolution <= 4096:
        raise ValueError("Matte `resolution` is a multiple of 32 between 256 and 4096.")
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": model}},
        "3": {"class_type": "RemoveBackground", "inputs": {
            "bg_removal_model": ["2", 0], "image": ["1", 0], "resolution": resolution}},
        "4": {"class_type": "MaskToImage", "inputs": {"mask": ["3", 0]}},
        "5": {"class_type": "SaveImage", "inputs": {"images": ["4", 0], "filename_prefix": "suno-visuals/matte"}},
    }


def run_depth(server: str, image: Path, out_path: Path, model: str = DEPTH_MODEL, resolution: int = 1008,
              invert: bool = False, sky_clip: bool = False, gamma: float = 1.0,
              normalization: str = "v2_style", pad: float = 0.06) -> dict[str, Any]:
    """Depth map of `image`, near white, the image's size. `gamma` above 1 spreads the near range,
    which the model packs close to white: 2–3 separates foreground objects from the ground for parallax.

    The image is mirror-padded by `pad` (a share of its size) before the model sees it and the
    padding cut off after: at a hard border the model reads the frame edge as a near object, and a
    bright fringe along an edge would drift with a parallax camera.
    """
    import tempfile

    import numpy as np
    from PIL import Image

    if gamma <= 0:
        raise ValueError("Depth `gamma` is above 0.")
    if not 0 <= pad <= 0.25:
        raise ValueError("Depth `pad` is a share of the image size, 0 to 0.25.")
    wf = build_depth_workflow("", model, resolution, sky_clip, normalization)
    require_comfy_model(server, "LoadDA3Model", "model_name", model, "geometry_estimation", DEPTH_MODEL_URL)
    src = Image.open(image).convert("RGB")
    w, h = src.size
    px, py = round(w * pad), round(h * pad)
    with tempfile.TemporaryDirectory() as tmp:
        padded = Path(tmp) / f"{image.stem}-depth-in.png"
        Image.fromarray(np.pad(np.asarray(src), ((py, py), (px, px), (0, 0)), mode="reflect")).save(padded)
        wf["1"]["inputs"]["image"] = upload_image(server, padded)
        raw = Path(tmp) / "depth.png"
        res = execute_workflow(server, wf, raw, exts=(".png",))
        full = Image.open(raw).convert("L").resize((w + 2 * px, h + 2 * py), Image.Resampling.BICUBIC)
    arr = np.asarray(full, dtype=np.float32)[py : py + h, px : px + w]
    lo, hi = float(arr.min()), float(arr.max())
    arr = (arr - lo) / max(hi - lo, 1e-6)  # the padding took part of the range; give it back
    if invert:
        arr = 1.0 - arr
    arr = np.clip(arr ** gamma * 255.0 + 0.5, 0, 255).astype(np.uint8)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr).save(out_path)
    return {"status": "pass", "output": str(out_path), "size": [w, h], "model": model,
            "inverted": invert, "gamma": gamma, "sky_clip": sky_clip, "pad": pad, "elapsed_s": res["elapsed_s"],
            "check": "open it beside the cover: near must be white (else --invert), a sky dark (else --sky-clip), "
                     "and no bright fringe along an edge (paint it out)"}


def run_matte(server: str, image: Path, out_path: Path, box: tuple[int, int, int, int] | None = None,
              cutout: Path | None = None, model: str = MATTE_MODEL, resolution: int = 1024,
              grow: int = 0) -> dict[str, Any]:
    import tempfile

    import numpy as np
    from PIL import Image
    from scipy.ndimage import grey_dilation

    wf = build_matte_workflow("", model, resolution)
    require_comfy_model(server, "LoadBackgroundRemovalModel", "bg_removal_name", model, "background_removal", MATTE_MODEL_URL)
    src = Image.open(image).convert("RGB")
    x, y, w, h = box if box else (0, 0, src.width, src.height)
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > src.width or y + h > src.height:
        raise ValueError(f"Box {x},{y},{w},{h} is not inside the {src.width}x{src.height} image.")
    with tempfile.TemporaryDirectory() as tmp:
        part = Path(tmp) / f"{image.stem}-matte-in.png"
        src.crop((x, y, x + w, y + h)).save(part)
        wf["1"]["inputs"]["image"] = upload_image(server, part)
        raw = Path(tmp) / "matte.png"
        res = execute_workflow(server, wf, raw, exts=(".png",))
        crop_mask = Image.open(raw).convert("L").resize((w, h), Image.Resampling.BICUBIC)
    full = np.zeros((src.height, src.width), dtype=np.uint8)
    full[y : y + h, x : x + w] = np.asarray(crop_mask, dtype=np.uint8)
    if grow > 0:
        full = grey_dilation(full, size=(2 * grow + 1, 2 * grow + 1))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(full).save(out_path)
    result = {"status": "pass", "mask": str(out_path), "box": [x, y, w, h], "model": model,
              "coverage": round(float((full > 127).mean()), 4), "elapsed_s": res["elapsed_s"]}
    if cutout:
        rgba = np.dstack([np.asarray(src, dtype=np.uint8), full])
        cutout.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(rgba, "RGBA").save(cutout)
        result["cutout"] = str(cutout)
    return result


def parse_shapes(boxes: str = "", ellipses: str = "") -> list[dict[str, Any]]:
    """`x,y,w,h;...` boxes and `cx,cy,rx,ry;...` ellipses as hard-edged spec areas."""
    areas: list[dict[str, Any]] = []
    for item in filter(None, (b.strip() for b in boxes.split(";"))):
        x, y, w, h = parse_box(item)
        areas.append({"polygon": [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], "feather": 0})
    for item in filter(None, (e.strip() for e in ellipses.split(";"))):
        vals = [float(v) for v in item.split(",")]
        if len(vals) != 4:
            raise ValueError(f"Ellipse `{item}` needs cx,cy,rx,ry.")
        areas.append({"ellipse": vals, "feather": 0})
    return areas


def run_cleanplate(image: Path, out_path: Path, mask: Path | None = None, boxes: str = "", ellipses: str = "",
                   fill: Path | None = None, method: str = "telea", radius: float = 6.0, dilate: int = 4,
                   feather: float = 5.0, grain: bool = True) -> dict[str, Any]:
    import numpy as np
    from PIL import Image
    from scipy.ndimage import binary_dilation

    src = Image.open(image).convert("RGB")
    size = src.size
    hard = np.zeros((size[1], size[0]), dtype=bool)
    if mask:
        hard |= fx.load_gray(mask, size, "Mask") > 0.5
    shapes = parse_shapes(boxes, ellipses)
    if shapes:
        hard |= union_mask(size, shapes)[..., 0] > 0.5
    if not hard.any():
        raise ValueError("Nothing to erase: give a --mask, --boxes or --ellipses that covers the part.")
    if dilate > 0:
        hard = binary_dilation(hard, iterations=dilate)
    fill_arr = None
    if fill:
        fim = Image.open(fill).convert("RGB")
        if fim.size != size:
            fim = fim.resize(size, Image.Resampling.LANCZOS)
        fill_arr = np.asarray(fim, dtype=np.float32)
    plate = fx.inpaint(np.asarray(src, dtype=np.float32), hard.astype(np.float32), method=method, radius=radius,
                       fill=fill_arr, feather=feather, grain=grain)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(plate.astype(np.uint8)).save(out_path)
    ys, xs = np.nonzero(hard)
    span = int(max(ys.max() - ys.min(), xs.max() - xs.min())) + 1
    result = {"status": "pass", "output": str(out_path), "erased_share": round(float(hard.mean()), 4),
              "erased_span_px": span, "source": "fill" if fill else f"opencv-{method}", "feather_px": feather}
    if not fill and span > 0.15 * max(size):
        result["warning"] = (f"An OpenCV fill {span} px across smears on busy ground. Look at it; for a big part, "
                             "have the image provider paint it out of the whole cover and pass that as --fill.")
    return result


def motion_boxes(frames: list[Any], max_boxes: int = 4, pad: int = 16, threshold: float = 4.0) -> list[tuple[int, int, int, int]]:
    """Boxes round the largest moving areas of a loop (per-pixel spread over `threshold`), padded."""
    import numpy as np
    from scipy import ndimage

    stack = np.stack(frames)
    moving = stack.std(axis=0).mean(axis=-1) > threshold
    moving = ndimage.binary_closing(moving, iterations=3)
    labels, n = ndimage.label(moving)
    if not n:
        return []
    sizes = ndimage.sum(moving, labels, range(1, n + 1))
    h, w = moving.shape
    boxes = []
    for idx in np.argsort(sizes)[::-1][:max_boxes]:
        sl = ndimage.find_objects((labels == idx + 1).astype(int))[0]
        y0, y1 = max(0, sl[0].start - pad), min(h, sl[0].stop + pad)
        x0, x1 = max(0, sl[1].start - pad), min(w, sl[1].stop + pad)
        boxes.append((x0, y0, x1 - x0, y1 - y0))
    return boxes


def box_shift(frames: list[Any], box: tuple[int, int, int, int], picks: list[int]) -> float:
    """Largest whole-part move (px) of a box's content away from frame 0, by phase correlation.

    It measures a part that moves as one piece (a drift, a sway, a swing); particles and steam
    that change shape show in the motion map instead.
    """
    import numpy as np

    x, y, bw, bh = box
    win = np.outer(np.hanning(bh), np.hanning(bw))
    ref = frames[0][y : y + bh, x : x + bw].mean(axis=-1) * win
    fref = np.fft.fft2(ref - ref.mean())
    best = 0.0
    for idx in picks:
        cur = frames[idx][y : y + bh, x : x + bw].mean(axis=-1) * win
        cross = fref * np.conj(np.fft.fft2(cur - cur.mean()))
        corr = np.fft.ifft2(cross / np.maximum(np.abs(cross), 1e-9)).real
        py, px = np.unravel_index(int(np.argmax(corr)), corr.shape)
        dy = py - bh if py > bh // 2 else py
        dx = px - bw if px > bw // 2 else px
        best = max(best, float(np.hypot(dx, dy)))
    return best


def review_loop(video: Path, out_dir: Path, count: int = 12, thumb: int = 160,
                boxes: list[tuple[int, int, int, int]] | None = None, upscale: float = 2.0,
                crop_frames: int = 6) -> dict[str, Any]:
    """Build the folder a fresh reviewer grades a loop from (see `references/loop-qa.md`).

    `wide/` full frames and `contact_sheet.jpg`; `thumbs.jpg` the same frames at the size the cover
    plays; `motion.png` and `motion-thumb.png`; `crops/` the moving parts at `upscale` (no longer
    side past 1024 px), at
    `crop_frames` points; `closure/` the last frame beside frame 0 for each crop; `box_shifts`,
    how far each box's content moves as one piece, full size and at thumbnail size; `review.json`
    with the audit and every file's path.
    """
    import numpy as np
    from PIL import Image

    frames, fps = read_video_frames(video)
    out_dir.mkdir(parents=True, exist_ok=True)
    sheet = extract_contact_sheet(video, out_dir / "wide", count=count)
    sheet_path = out_dir / "contact_sheet.jpg"
    Path(sheet["contact_sheet"]).replace(sheet_path)
    n = len(frames)
    picks = [round(k * (n - 1) / max(1, count - 1)) for k in range(count)]
    h, w = frames[0].shape[:2]
    tw = thumb
    th = max(1, round(h * thumb / w))
    cols = min(6, count)
    rows = -(-count // cols)
    strip = Image.new("RGB", (cols * (tw + 4), rows * (th + 4)), (20, 20, 20))
    for k, idx in enumerate(picks):
        im = Image.fromarray(np.clip(frames[idx], 0, 255).astype(np.uint8)).resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(k, cols)
        strip.paste(im, (c * (tw + 4) + 2, r * (th + 4) + 2))
    strip.save(out_dir / "thumbs.jpg", quality=92)
    mm = motion_map(video, out_dir / "motion.png", frames=frames)
    Image.open(out_dir / "motion.png").resize((tw, th), Image.Resampling.LANCZOS).save(out_dir / "motion-thumb.png")
    boxes = boxes if boxes is not None else motion_boxes(frames)
    crop_dir, closure_dir = out_dir / "crops", out_dir / "closure"
    crop_dir.mkdir(exist_ok=True)
    closure_dir.mkdir(exist_ok=True)
    crops, closures, shifts = [], [], []
    shift_picks = [round(k * (n - 1) / 15) for k in range(16)]
    cpicks = [round(k * (n - 1) / max(1, crop_frames - 1)) for k in range(crop_frames)]
    for b, (x, y, bw, bh) in enumerate(boxes):
        scale = max(1.0, min(upscale, 1024.0 / max(bw, bh)))  # a frame-wide box gains nothing at 2x
        size = (max(1, round(bw * scale)), max(1, round(bh * scale)))
        for idx in cpicks:
            im = Image.fromarray(np.clip(frames[idx][y : y + bh, x : x + bw], 0, 255).astype(np.uint8))
            fp = crop_dir / f"box{b}_f{idx:03d}.jpg"
            im.resize(size, Image.Resampling.LANCZOS).save(fp, quality=94)
            crops.append(str(fp))
        pair = Image.new("RGB", (size[0] * 2 + 6, size[1]), (255, 0, 255))
        for j, idx in enumerate((n - 1, 0)):
            im = Image.fromarray(np.clip(frames[idx][y : y + bh, x : x + bw], 0, 255).astype(np.uint8))
            pair.paste(im.resize(size, Image.Resampling.LANCZOS), (j * (size[0] + 6), 0))
        fp = closure_dir / f"box{b}_last-then-first.jpg"
        pair.save(fp, quality=94)
        closures.append(str(fp))
        moved = box_shift(frames, (x, y, bw, bh), shift_picks)
        shifts.append({"box": b, "shift_px": round(moved, 1), "thumb_shift_px": round(moved * tw / w, 1)})
    audit = audit_loop_motion(frames, fps=fps)
    report = {
        "video": str(video), "frames": n, "fps": round(fps, 2), "size": [w, h],
        "contact_sheet": str(sheet_path), "wide": sheet["frames"], "thumbs": str(out_dir / "thumbs.jpg"),
        "thumb_size": [tw, th], "motion_map": mm["motion_map"], "motion_thumb": str(out_dir / "motion-thumb.png"),
        "moving_share": mm["moving_share"], "boxes": [list(b) for b in boxes], "box_shifts": shifts, "crops": crops,
        "closure": closures, "audit": audit,
    }
    (out_dir / "review.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Headless ComfyUI + Wan 2.2 local video CLI toolkit.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_pre = sub.add_parser("preflight", help="Verify ComfyUI API readiness, GPU/VRAM, nodes, and models.")
    p_pre.add_argument("--server", default="127.0.0.1:8188")

    p_anim = sub.add_parser("animate", help="Render a single Wan 2.2 I2V clip, seamless loop, or shot bridge.")
    p_anim.add_argument("--server", default="127.0.0.1:8188")
    p_anim.add_argument("--image", type=Path, required=True)
    p_anim.add_argument("--end-image", type=Path, default=None)
    p_anim.add_argument("--loop", action="store_true", help="Seamless loop via WanFirstLastFrameToVideo (start=end).")
    p_anim.add_argument("--drop-last-frame", action="store_true", help="Drop duplicate end frame for seamless loop.")
    p_anim.add_argument("--prompt", required=True)
    p_anim.add_argument("--negative", default=DEFAULT_NEGATIVE)
    p_anim.add_argument("--mode", choices=("draft", "quality"), default="quality")
    p_anim.add_argument("--width", type=int, default=640)
    p_anim.add_argument("--height", type=int, default=640)
    p_anim.add_argument("--frames", type=int, default=81)
    p_anim.add_argument("--fps", type=int, default=16)
    p_anim.add_argument("--steps", type=int, default=None)
    p_anim.add_argument("--split-step", type=int, default=None)
    p_anim.add_argument("--cfg", type=float, default=None)
    p_anim.add_argument("--shift", type=float, default=5.0)
    p_anim.add_argument("--seed", type=int, default=-1)
    p_anim.add_argument("--output", type=Path, required=True)
    p_anim.add_argument("--contact-sheet", type=Path, default=None, help="Optional dir for 6-frame review contact sheet.")

    p_fr = sub.add_parser("frames", help="Extract evenly spaced keyframes and a labeled contact sheet.")
    p_fr.add_argument("video", type=Path)
    p_fr.add_argument("--out-dir", type=Path, required=True)
    p_fr.add_argument("--count", type=int, default=6)

    p_mm = sub.add_parser("motion", help="Map where a loop moves (red over a dimmed frame 0) to catch motion outside the moving part.")
    p_mm.add_argument("video", type=Path)
    p_mm.add_argument("--output", type=Path, required=True)
    p_mm.add_argument("--threshold", type=float, default=4.0)

    p_comp = sub.add_parser("composite", help="Composite regional-crop MP4s and frame-exact loop effects (turns, spins, chains, reveals, ripples, sprites, lights, relight, shadows, steam, rain, particles, parallax, hold, film) onto a full-res still cover.")
    p_comp.add_argument("--spec", type=Path, required=True)
    p_comp.add_argument("--output", type=Path, required=True)

    p_asm = sub.add_parser("assemble", help="Assemble timed clips from plan.json + mux master audio into MP4.")
    p_asm.add_argument("--plan", type=Path, required=True)
    p_asm.add_argument("--clips-dir", type=Path, required=True)
    p_asm.add_argument("--audio", type=Path, required=True)
    p_asm.add_argument("--output", type=Path, required=True)
    p_asm.add_argument("--fps", type=float, default=16.0)
    p_asm.add_argument("--crossfade", type=float, default=0.0)
    p_asm.add_argument("--width", type=int, default=None)
    p_asm.add_argument("--height", type=int, default=None)

    p_lc = sub.add_parser(
        "loop-cut",
        help="Cut an optimal seamless cycle from a longer unconstrained clip + optional VFX flash & velocity audit.",
    )
    p_lc.add_argument("video", type=Path)
    p_lc.add_argument("--output", type=Path, required=True)
    p_lc.add_argument("--min-len", type=int, default=56)
    p_lc.add_argument("--max-len", type=int, default=78)
    p_lc.add_argument("--blend-frames", type=int, default=16)
    p_lc.add_argument("--roi", default=None, help="Optional focus box x0,y0,x1,y1 for cycle pose/velocity match.")
    p_lc.add_argument("--flash-layer", type=Path, default=None, help="Optional painterly flash RGB PNG/JPG to composite as 5-frame strike.")
    p_lc.add_argument("--flash-frame", type=int, default=None, help="Optional start frame index for the 5-frame flash.")
    p_lc.add_argument("--contact-sheet", type=Path, default=None, help="Optional dir for 12-frame review contact sheet.")

    p_aud = sub.add_parser("audit", help="Audit a loop MP4 for static frames, seam closeness, and velocity uniformity.")
    p_aud.add_argument("video", type=Path)
    p_aud.add_argument("--regions-json", type=Path, default=None, help="Optional JSON mapping region name -> [x0,y0,x1,y1].")
    p_aud.add_argument("--min-median", type=float, default=1.0)

    p_bat = sub.add_parser(
        "batch",
        help="Render every shot of plan.json in order, resumable (skips existing non-empty clips).",
    )
    p_bat.add_argument("--plan", type=Path, required=True)
    p_bat.add_argument("--frames-dir", type=Path, default=None, help="Keyframes folder (default: <plan dir>/frames).")
    p_bat.add_argument("--clips-dir", type=Path, required=True, help="Where <shot_id>.mp4 clips are written.")
    p_bat.add_argument("--mode", choices=("draft", "quality"), default="draft", help="Mode for non-hero shots.")
    p_bat.add_argument("--hero-shots", default="", help="Comma-separated shot ids rendered in quality mode.")
    p_bat.add_argument("--server", default="127.0.0.1:8188")
    p_bat.add_argument("--width", type=int, default=None, help="Default from the plan's aspect (16:9 832x480, 9:16 480x832, 1:1 640x640).")
    p_bat.add_argument("--height", type=int, default=None)
    p_bat.add_argument("--frames", type=int, default=81)
    p_bat.add_argument("--fps", type=int, default=16)
    p_bat.add_argument("--seed", type=int, default=-1, help="Base seed; shot n uses seed+n. Default: random per shot.")
    p_bat.add_argument("--negative", default=DEFAULT_NEGATIVE)
    p_bat.add_argument("--overwrite", action="store_true", help="Re-render every shot, even those whose clip already exists.")
    p_bat.add_argument("--dry-run", action="store_true", help="List the jobs (modes, bridges, skips) without rendering.")

    p_fx = sub.add_parser(
        "flash-extract",
        help="Lift a flash layer (lightning, muzzle flash) as max(0, original - clean) inside a box, for loop-cut --flash-layer.",
    )
    p_fx.add_argument("--original", type=Path, required=True, help="Cover with the flash baked in.")
    p_fx.add_argument("--clean", type=Path, required=True, help="Same cover with the flash removed.")
    p_fx.add_argument("--box", required=True, help="Strike zone x,y,w,h in original-image pixels.")
    p_fx.add_argument("--feather", type=float, default=8.0, help="Soft edge inside the box, px (0 = hard edge).")
    p_fx.add_argument("-o", "--output", type=Path, required=True, help="Flash layer PNG.")

    p_crop = sub.add_parser(
        "crop",
        help="Cut one moving region from a full-res cover at Wan-valid size and add it to a composite spec.",
    )
    p_crop.add_argument("--cover", type=Path, required=True)
    p_crop.add_argument("--box", required=True, help="Region x,y,w,h; grown to multiples of 16 (min 64) around its centre.")
    p_crop.add_argument("--name", required=True, help="Region name; the crop is <name>.png, its render <name>.mp4.")
    p_crop.add_argument("--out-dir", type=Path, required=True)
    p_crop.add_argument("--spec", type=Path, default=None, help="Composite spec to create or extend (default: <out-dir>/composite-spec.json).")
    p_crop.add_argument("--feather", type=float, default=6.0, help="Mask feather written into the spec, px.")

    p_rev = sub.add_parser("review", help="Build the folder a fresh reviewer grades a loop from: frames, thumbnails, motion map, 2x crops, loop closure, audit.")
    p_rev.add_argument("video", type=Path)
    p_rev.add_argument("--out-dir", type=Path, required=True)
    p_rev.add_argument("--count", type=int, default=12, help="Frames in the contact sheet and thumbnail strip.")
    p_rev.add_argument("--thumb", type=int, default=160, help="Thumbnail width in px: about the size a cover plays.")
    p_rev.add_argument("--crops", default=None, help="Boxes x,y,w,h;... to inspect at 2x (default: round the largest moving areas).")
    p_rev.add_argument("--upscale", type=float, default=2.0)

    p_dep = sub.add_parser("depth", help="Depth map of a still (near = white) with Depth Anything 3 on the ComfyUI server.")
    p_dep.add_argument("--image", type=Path, required=True)
    p_dep.add_argument("-o", "--output", type=Path, required=True)
    p_dep.add_argument("--server", default="127.0.0.1:8188")
    p_dep.add_argument("--model", default=DEPTH_MODEL)
    p_dep.add_argument("--resolution", type=int, default=1008, help="Model's working size, longest side, a multiple of 14.")
    p_dep.add_argument("--invert", action="store_true", help="Flip the map when far came out white.")
    p_dep.add_argument("--sky-clip", action="store_true", help="Set a sky as far as the farthest scenery; without it a sky can come out near.")
    p_dep.add_argument("--gamma", type=float, default=1.0, help="Above 1 spreads the near range (2-3 for parallax).")
    p_dep.add_argument("--normalization", choices=("v2_style", "min_max"), default="v2_style")
    p_dep.add_argument("--pad", type=float, default=0.06, help="Mirror-pad by this share of the size first, so the frame edge is not read as near (0 to turn off).")

    p_mat = sub.add_parser("matte", help="A part's mask (white = the part) and optional RGBA cut-out, with BiRefNet on the ComfyUI server.")
    p_mat.add_argument("--image", type=Path, required=True)
    p_mat.add_argument("-o", "--output", type=Path, required=True, help="Mask PNG, the image's size.")
    p_mat.add_argument("--box", default=None, help="x,y,w,h round the part; only it is matted (default: the whole image).")
    p_mat.add_argument("--cutout", type=Path, default=None, help="Also write the image with the mask as alpha.")
    p_mat.add_argument("--grow", type=int, default=0, help="Widen the mask by px.")
    p_mat.add_argument("--server", default="127.0.0.1:8188")
    p_mat.add_argument("--model", default=MATTE_MODEL)
    p_mat.add_argument("--resolution", type=int, default=1024)

    p_nrm = sub.add_parser("normals", help="Normal map (OpenGL convention, green up) from a depth map, for composite `relight`.")
    p_nrm.add_argument("--depth", type=Path, required=True)
    p_nrm.add_argument("-o", "--output", type=Path, required=True)
    p_nrm.add_argument("--image", type=Path, default=None, help="The cover, to add its fine relief.")
    p_nrm.add_argument("--strength", type=float, default=2.4)
    p_nrm.add_argument("--blur", type=float, default=2.0)

    p_cp = sub.add_parser("cleanplate", help="Erase a masked part: OpenCV fill, or an image provider's repaint confined to the mask.")
    p_cp.add_argument("--image", type=Path, required=True)
    p_cp.add_argument("-o", "--output", type=Path, required=True)
    p_cp.add_argument("--mask", type=Path, default=None, help="White where to erase (a `matte` mask works).")
    p_cp.add_argument("--boxes", default="", help="x,y,w,h;... to erase.")
    p_cp.add_argument("--ellipses", default="", help="cx,cy,rx,ry;... to erase.")
    p_cp.add_argument("--fill", type=Path, default=None, help="The image provider's repaint; only its masked area is used.")
    p_cp.add_argument("--method", choices=("telea", "ns"), default="telea")
    p_cp.add_argument("--radius", type=float, default=6.0)
    p_cp.add_argument("--dilate", type=int, default=4, help="Grow the mask by px first, to take the part's rim.")
    p_cp.add_argument("--feather", type=float, default=5.0)
    p_cp.add_argument("--no-grain", action="store_true", help="Leave the OpenCV fill smooth.")

    args = ap.parse_args(argv)

    if args.cmd == "preflight":
        rep = run_preflight(args.server)
        print(json.dumps(rep, indent=2))
        return 0 if rep["status"] == "ready" else 1

    if args.cmd == "animate":
        steps, split_step, cfg, use_lora = resolve_mode_defaults(
            args.mode, args.steps, args.split_step, args.cfg, None
        )
        seed = args.seed if args.seed >= 0 else random.randint(1, 2**31 - 1)
        img_name = upload_image(args.server, args.image)
        end_name = upload_image(args.server, args.end_image) if args.end_image else None
        wf = build_wan22_workflow(
            image_name=img_name,
            prompt=args.prompt,
            negative=args.negative,
            end_image_name=end_name,
            loop=args.loop,
            width=args.width,
            height=args.height,
            frames=args.frames,
            fps=args.fps,
            steps=steps,
            split_step=split_step,
            cfg=cfg,
            shift=args.shift,
            seed=seed,
            use_lora=use_lora,
        )
        res = execute_workflow(args.server, wf, args.output)
        if args.drop_last_frame:
            fr, rfps = read_video_frames(args.output)
            if len(fr) > 1:
                write_video_frames(fr[:-1], args.output, fps=rfps)
        if args.contact_sheet:
            res["review"] = extract_contact_sheet(args.output, args.contact_sheet)
        res["seed"] = seed
        res["mode"] = args.mode
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "frames":
        res = extract_contact_sheet(args.video, args.out_dir, count=args.count)
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "motion":
        print(json.dumps(motion_map(args.video, args.output, threshold=args.threshold), indent=2))
        return 0

    if args.cmd == "composite":
        try:
            res = composite_from_spec(args.spec, args.output)
        except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            print(json.dumps({"status": "error", "error": f"{type(exc).__name__}: {exc}"}, indent=2))
            return 1
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "assemble":
        sz = (args.width, args.height) if (args.width and args.height) else None
        res = assemble_music_video(
            args.plan, args.clips_dir, args.audio, args.output,
            fps=args.fps, crossfade_s=args.crossfade, size=sz,
        )
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "loop-cut":
        raw_frames, rfps = read_video_frames(args.video)
        roi = tuple(int(v) for v in args.roi.split(",")) if args.roi else None
        loop_frames, cycle_meta = find_optimal_cycle_loop(
            raw_frames,
            min_len=args.min_len,
            max_len=args.max_len,
            blend_frames=args.blend_frames,
            roi=roi,
        )
        audit_pre = audit_loop_motion(loop_frames, fps=rfps)
        flash_meta = None
        if args.flash_layer:
            from PIL import Image
            import numpy as np
            bolt_arr = np.asarray(Image.open(args.flash_layer).convert("RGB"), dtype=np.float32)
            loop_frames, flash_meta = composite_flash_layer(
                loop_frames, bolt_arr, start_frame=args.flash_frame
            )
        write_video_frames(loop_frames, args.output, fps=rfps)
        res: dict[str, Any] = {
            "output": str(args.output),
            "cycle": cycle_meta,
            "audit_pre_flash": audit_pre,
            "flash": flash_meta,
        }
        if args.contact_sheet:
            res["review"] = extract_contact_sheet(args.output, args.contact_sheet, count=12)
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "batch":
        try:
            plan = json.loads(args.plan.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(json.dumps({"status": "fail", "error": f"Cannot read plan {args.plan}: {exc}"}, indent=2))
            return 1
        frames_dir = args.frames_dir or (args.plan.parent / "frames")
        heroes = {h.strip() for h in args.hero_shots.split(",") if h.strip()}
        try:
            jobs = plan_batch(plan, frames_dir, args.clips_dir, mode=args.mode, hero_shots=heroes, overwrite=args.overwrite)
        except ValueError as exc:
            print(json.dumps({"status": "fail", "error": str(exc)}, indent=2))
            return 1
        aspect = str((plan.get("metrics") or plan).get("aspect") or "16:9")
        dw, dh = SIZE_BY_ASPECT.get(aspect, SIZE_BY_ASPECT["16:9"])
        width, height = args.width or dw, args.height or dh
        if not args.dry_run:
            try:
                jobs = run_batch(
                    jobs, server=args.server, width=width, height=height,
                    frames=args.frames, fps=args.fps, seed=args.seed, negative=args.negative,
                )
            except ValueError as exc:
                print(json.dumps({"status": "fail", "error": str(exc)}, indent=2))
                return 1
        counts: dict[str, int] = {}
        for job in jobs:
            counts[job["status"]] = counts.get(job["status"], 0) + 1
        problems = sum(n for st, n in counts.items() if st in ("failed", "missing_keyframe", "missing_prompt"))
        print(json.dumps({
            "status": "fail" if problems else ("planned" if args.dry_run else "pass"),
            "clips_dir": str(args.clips_dir),
            "width": width,
            "height": height,
            "frames": args.frames,
            "counts": counts,
            "shots": jobs,
        }, indent=2))
        return 1 if problems else 0

    if args.cmd == "flash-extract":
        import numpy as np
        from PIL import Image

        try:
            box = parse_box(args.box)
            orig_im = Image.open(args.original).convert("RGB")
            clean_im = Image.open(args.clean).convert("RGB")
            resized = clean_im.size != orig_im.size
            if resized:
                clean_im = clean_im.resize(orig_im.size, Image.Resampling.LANCZOS)
            layer = flash_delta(np.asarray(orig_im), np.asarray(clean_im), box, feather=args.feather)
        except (OSError, ValueError) as exc:
            print(json.dumps({"status": "fail", "error": str(exc)}, indent=2))
            return 1
        args.output.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.clip(layer, 0, 255).astype(np.uint8)).save(args.output)
        print(json.dumps({
            "status": "pass",
            "output": str(args.output),
            "size": list(orig_im.size),
            "box": list(box),
            "clean_resized": resized,
            "peak": int(layer.max()),
            "next_step": f"loop-cut <clip.mp4> --output <loop.mp4> --flash-layer {args.output}",
        }, indent=2))
        return 0

    if args.cmd == "crop":
        try:
            res = crop_region(args.cover, parse_box(args.box), args.out_dir, args.name, args.spec, feather=args.feather)
        except (OSError, ValueError) as exc:
            print(json.dumps({"status": "fail", "error": str(exc)}, indent=2))
            return 1
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "audit":
        frames, rfps = read_video_frames(args.video)
        regions = None
        if args.regions_json:
            raw_reg = json.loads(args.regions_json.read_text(encoding="utf-8"))
            regions = {k: tuple(int(v) for v in box) for k, box in raw_reg.items()}
        rep = audit_loop_motion(frames, fps=rfps, regions=regions, min_median_motion=args.min_median)
        print(json.dumps(rep, indent=2))
        return 0 if rep["status"] == "pass" else 1

    if args.cmd == "review":
        try:
            boxes = [parse_box(b) for b in args.crops.split(";") if b.strip()] if args.crops else None
            rep = review_loop(args.video, args.out_dir, count=args.count, thumb=args.thumb, boxes=boxes, upscale=args.upscale)
        except (OSError, ValueError, RuntimeError) as exc:
            print(json.dumps({"status": "fail", "error": str(exc)}, indent=2))
            return 1
        print(json.dumps({"status": "pass", "review": str(args.out_dir / "review.json"), "audit": rep["audit"]["status"],
                          "boxes": rep["boxes"], "next_step": "hand the folder and references/loop-qa.md to a fresh reviewer"}, indent=2))
        return 0

    if args.cmd in ("depth", "matte"):
        try:
            if args.cmd == "depth":
                res = run_depth(args.server, args.image, args.output, args.model, args.resolution, args.invert,
                                args.sky_clip, args.gamma, args.normalization, args.pad)
            else:
                res = run_matte(args.server, args.image, args.output, parse_box(args.box) if args.box else None,
                                args.cutout, args.model, args.resolution, args.grow)
        except Exception as exc:  # unreachable server, missing model, rejected graph: say which, as JSON
            print(json.dumps({"status": "fail", "error": f"{type(exc).__name__}: {exc}"}, indent=2))
            return 1
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "normals":
        import numpy as np
        from PIL import Image

        try:
            dim = Image.open(args.depth).convert("L")
            d = np.asarray(dim, dtype=np.float32) / 255.0
            detail = None
            if args.image:
                detail = fx.load_gray(args.image, dim.size, "Cover")
            n = fx.normals_from_depth(d, strength=args.strength, blur=args.blur, detail=detail)
        except (OSError, ValueError) as exc:
            print(json.dumps({"status": "fail", "error": str(exc)}, indent=2))
            return 1
        args.output.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(fx.normals_to_image(n)).save(args.output)
        print(json.dumps({"status": "pass", "output": str(args.output), "convention": "OpenGL, green up"}, indent=2))
        return 0

    if args.cmd == "cleanplate":
        try:
            res = run_cleanplate(args.image, args.output, args.mask, args.boxes, args.ellipses, args.fill,
                                 args.method, args.radius, args.dilate, args.feather, not args.no_grain)
        except (OSError, ValueError) as exc:
            print(json.dumps({"status": "fail", "error": str(exc)}, indent=2))
            return 1
        print(json.dumps(res, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
