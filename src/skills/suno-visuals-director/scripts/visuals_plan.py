#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Deterministic timing, shot-list, Visuals credit budgeting, storyboard rendering, and MCP validation.

Zero third-party dependencies — runs instantly via `uv run`. Makes no network calls.

Subcommands:
  scaffold  Build a 5–15 s timed shot-list skeleton from local DSP archives
            (`-section-map.json`, `-beat-grid.json`, `-summary.json`), a Suno MCP
            `audio-analysis` JSON, or a bare duration.
  budget    Compute exact Suno Visuals credit costs (separate wallet from song
            credits) for animatic, hybrid, and full-motion plans, with optional
            live `visuals-models` JSON and wallet-balance comparison.
  render    Render a complete Markdown storyboard (header, budget snapshot, Style
            Bible, Cast/Sets, and timed Shot List) from a single `plan.json` file.
  record    Merge a Suno MCP result (sequence-create ids, keyframe/clip asset ids,
            an export's asset id) into plan.json, the resume state.
  validate  Check a storyboard / Sequence plan against Suno Visuals constraints
            (shot durations, image/video aspect compatibility, character/set refs,
            <=8 shots per `sequence-generate` batch, `lip_sync` support) and emit
            `dry_run: true` + live MCP call skeletons with shot prompts.

Usage:
    uv run visuals_plan.py scaffold --audio "docs/audio/my-band/Song.mp3" --format text
    uv run visuals_plan.py budget --plan plan.json --mode hybrid --hero-shots shot-05,shot-12 --wallet 300
    uv run visuals_plan.py render --plan plan.json --wallet 300 -o storyboard.md
    uv run visuals_plan.py validate --plan plan.json --models-json visuals_models.json
    uv run visuals_plan.py record --plan plan.json --from sequence-create.json --kind sequence

Exit codes:
  0 = success / valid (`status: "pass"` or `"ready"`)
  1 = usage error, unreadable/corrupt input, or validation blocked (`status: "fail"` or `"blocked"`)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_NAME = "visuals-plan"
VERSION = "1.1.0"

# Built-in fallback rates, used only without `--models-json`. Output computed from it is
# marked `rates_source: "builtin"` with a warning; a live `visuals-models` result replaces it.
DEFAULT_MODELS: dict[str, Any] = {
    "defaults": {
        "extend": "video-1",
        "image_edit": "image-1",
        "image_to_video": "video-1",
        "text_to_image": "image-1",
        "text_to_video": "video-1",
    },
    "models": [
        {
            "id": "video-1",
            "label": "Fast",
            "media_type": "video",
            "tasks": ["text_to_video", "image_to_video", "extend"],
            "max_takes": 2,
            "default_takes": 2,
            "durations": [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
            "resolutions": ["480p"],
            "default_resolution": "480p",
            "aspects": ["9:16", "1:1", "16:9", "4:3", "3:4"],
            "audio": "optional",
            "lip_sync": False,
            "credits_per_second": {"480p": 15},
        },
        {
            "id": "video-2",
            "label": "Standard",
            "media_type": "video",
            "tasks": ["text_to_video", "image_to_video", "extend"],
            "max_takes": 2,
            "default_takes": 2,
            "durations": [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
            "resolutions": ["720p"],
            "default_resolution": "720p",
            "aspects": ["9:16", "1:1", "16:9", "4:3", "3:4"],
            "audio": "optional",
            "lip_sync": False,
            "credits_per_second": {"720p": 30},
        },
        {
            "id": "image-1",
            "label": "Fast",
            "media_type": "image",
            "tasks": ["text_to_image", "image_edit"],
            "max_takes": 2,
            "default_takes": 2,
            "aspects": ["1:1", "9:16", "16:9"],
            "audio": "not_supported",
            "lip_sync": False,
            "output_size": "1K",
            "credits_per_generation": 1,
        },
        {
            "id": "image-2",
            "label": "Standard",
            "media_type": "image",
            "tasks": ["text_to_image", "image_edit"],
            "max_takes": 2,
            "default_takes": 2,
            "aspects": ["1:1", "9:16", "16:9"],
            "audio": "not_supported",
            "lip_sync": False,
            "output_size": "1K",
            "credits_per_generation": 25,
        },
        {
            "id": "image-4",
            "label": "Max",
            "media_type": "image",
            "tasks": ["text_to_image", "image_edit"],
            "max_takes": 2,
            "default_takes": 2,
            "aspects": ["1:1", "9:16", "16:9"],
            "audio": "not_supported",
            "lip_sync": False,
            "output_size": "2K",
            "credits_per_generation": 50,
        },
    ],
}

BUILTIN_RATES_WARNING = (
    "Credit rates come from the built-in table, which may be out of date: call `visuals-models` "
    "and pass its result as --models-json before quoting a spend."
)

MAX_SEQUENCE_GENERATE_BATCH = 8
MAX_REFS_PER_ENTITY = 3
MAX_ENTITIES_PER_SEQUENCE = 12


def fail(message: str, code: int = 1, extra: dict[str, Any] | None = None) -> None:
    payload: dict[str, Any] = {"script": SCRIPT_NAME, "status": "fail", "error": message}
    if extra:
        payload.update(extra)
    print(json.dumps(payload, indent=2))
    print(message, file=sys.stderr)
    sys.exit(code)


def write_output(text: str, path: str | None) -> None:
    if not path:
        print(text)
        return
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text + "\n", encoding="utf-8")
    except OSError as exc:
        fail(f"Cannot write {path}: {exc.strerror or exc}")


def _slugify(name: str) -> str:
    s = name.lower().replace("'", "").replace("\u2019", "")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return re.sub(r"-+", "-", s).strip("-") or "untitled"


def _find_project_root(start: Path) -> Path:
    here = start.resolve()
    if here.is_file():
        here = here.parent
    for folder in (here, *here.parents):
        if (folder / "_bmad").is_dir() or (folder / ".git").exists():
            return folder
    return Path.cwd()


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        fail(f"Cannot read {label} ({path}): {exc.strerror or exc}")
    except json.JSONDecodeError as exc:
        fail(f"Invalid JSON in {label} ({path}): {exc}")
    if not isinstance(data, dict):
        fail(f"Expected JSON object in {label} ({path})")
    return data


def fmt_mmss(seconds: float | int) -> str:
    total = max(0, int(round(float(seconds))))
    mins, secs = divmod(total, 60)
    return f"{mins}:{secs:02d}"


def _parse_duration_str(dur: str) -> float | None:
    m = re.match(r"^\s*(\d+):(\d{2})(?:\.(\d+))?\s*$", str(dur))
    if not m:
        return None
    return int(m.group(1)) * 60 + int(m.group(2)) + (float(f"0.{m.group(3)}") if m.group(3) else 0.0)


def _safe_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def index_models(models_doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for entry in models_doc.get("models", []):
        if isinstance(entry, dict) and entry.get("id"):
            result[str(entry["id"])] = entry
    return result


def discover_local_archives(audio_path: Path) -> dict[str, Path]:
    """Locate archived local DSP JSONs beside `docs/audio-analysis/songs/`."""
    root = _find_project_root(audio_path)
    p = audio_path.resolve()
    slug = _slugify(p.stem)
    band_slug = _slugify(p.parent.name) if p.parent.parent.name == "audio" else None
    base = root / "docs" / "audio-analysis" / "songs"
    if band_slug:
        base = base / band_slug

    found: dict[str, Path] = {}
    for key, suffix in (
        ("section_map", "section-map"),
        ("beat_grid", "beat-grid"),
        ("summary", "summary"),
        ("vocal_placement", "vocal-placement"),
    ):
        cand = base / f"{slug}-{suffix}.json"
        if cand.is_file():
            found[key] = cand
    return found


def extract_timing_segments(
    *,
    section_map: dict[str, Any] | None = None,
    beat_grid: dict[str, Any] | None = None,
    summary: dict[str, Any] | None = None,
    suno_analysis: dict[str, Any] | None = None,
    duration_override: float | None = None,
    explicit_sources: set[str] | None = None,
) -> tuple[float, float | None, str | None, list[dict[str, Any]], list[str]]:
    """Return `(duration_s, bpm, key, raw_segments, sources_used)`."""
    explicit = explicit_sources or set()
    sources: list[str] = []
    duration_s: float | None = duration_override
    bpm: float | None = None
    key: str | None = None
    segments: list[dict[str, Any]] = []

    if summary is not None:
        tracks = summary.get("metrics", {}).get("tracks") if isinstance(summary.get("metrics"), dict) else None
        if isinstance(tracks, list) and tracks and isinstance(tracks[0], dict):
            t = tracks[0]
            sources.append("summary")
            if duration_s is None and t.get("duration"):
                duration_s = _parse_duration_str(t["duration"])
            if t.get("bpm") is not None:
                bpm = _safe_float(t["bpm"])
            if t.get("key"):
                key = str(t["key"])
        elif "summary" in explicit:
            fail("Explicit --summary JSON has no usable `metrics.tracks[0]` data.")

    if beat_grid is not None:
        tracks = beat_grid.get("metrics", {}).get("tracks") if isinstance(beat_grid.get("metrics"), dict) else None
        if isinstance(tracks, list) and tracks and isinstance(tracks[0], dict):
            t = tracks[0]
            sources.append("beat_grid")
            if duration_s is None and t.get("duration_s") is not None:
                duration_s = _safe_float(t["duration_s"])
            if t.get("bpm") is not None:
                bpm = _safe_float(t["bpm"])
        elif "beat_grid" in explicit:
            fail("Explicit --beat-grid JSON has no usable `metrics.tracks[0]` data.")

    if section_map is not None:
        m = section_map.get("metrics") if isinstance(section_map.get("metrics"), dict) else None
        added_sections = 0
        if m:
            if duration_s is None and m.get("duration_s") is not None:
                duration_s = _safe_float(m["duration_s"])
            if bpm is None and m.get("overall_bpm") is not None:
                bpm = _safe_float(m["overall_bpm"])
            for sec in m.get("sections", []):
                if not isinstance(sec, dict):
                    continue
                st = _safe_float(sec.get("start_s"))
                en = _safe_float(sec.get("end_s"))
                if st is None or en is None or en <= st:
                    continue
                segments.append(
                    {
                        "section": str(sec.get("name") or sec.get("tag") or "Section"),
                        "start_s": st,
                        "end_s": en,
                        "mix_lufs": sec.get("mix_lufs"),
                        "step_lu": sec.get("step_lu"),
                        "vocal_minus_band_lu": sec.get("vocal_minus_band_lu"),
                        "feel": sec.get("feel"),
                        "status": sec.get("status"),
                    }
                )
                added_sections += 1
                if key is None and sec.get("key"):
                    key = str(sec["key"])
        if added_sections > 0:
            sources.append("section_map")
        elif "section_map" in explicit:
            fail("Explicit --section-map JSON contains zero valid timed sections.")

    if not segments and suno_analysis is not None:
        added_suno = 0
        if duration_s is None and suno_analysis.get("duration_s") is not None:
            duration_s = _safe_float(suno_analysis["duration_s"])
        if bpm is None and suno_analysis.get("bpm") is not None:
            bpm = _safe_float(suno_analysis["bpm"])
        if key is None and suno_analysis.get("key"):
            key = str(suno_analysis["key"])
        for idx, sec in enumerate(suno_analysis.get("sections", []), start=1):
            if not isinstance(sec, dict):
                continue
            st = _safe_float(sec.get("start_s"))
            en = _safe_float(sec.get("end_s"))
            if st is None or en is None or en <= st:
                continue
            label = sec.get("label") or f"Part {idx}"
            segments.append({"section": f"Section {label}", "start_s": st, "end_s": en})
            added_suno += 1
        if added_suno > 0 or (duration_s is not None and suno_analysis.get("duration_s") is not None):
            sources.append("suno_analysis")
        elif "suno_analysis" in explicit:
            fail("Explicit --suno-analysis JSON contains no usable `sections` or `duration_s`.")

    if duration_s is None and segments:
        duration_s = max(s["end_s"] for s in segments)
    if duration_s is None or duration_s <= 0:
        fail("Could not determine song duration. Pass --audio (with archives), --section-map, --suno-analysis, or --duration <seconds>.")

    if not segments:
        segments = [{"section": "Full Track", "start_s": 0.0, "end_s": float(duration_s)}]
        if not sources:
            sources.append("duration")

    return float(duration_s), bpm, key, segments, sources


def split_into_shots(
    segments: list[dict[str, Any]],
    *,
    total_duration_s: float,
    min_shot_s: int = 5,
    max_shot_s: int = 15,
    target_shot_s: int = 10,
) -> list[dict[str, Any]]:
    """Split contiguous song sections into Suno-valid integer-second shots (default 5–15 s)."""
    if min_shot_s < 1 or max_shot_s < min_shot_s:
        fail(f"Invalid shot bounds: min={min_shot_s}, max={max_shot_s}")
    target = max(min_shot_s, min(target_shot_s, max_shot_s))

    ordered = sorted(segments, key=lambda s: s["start_s"])
    contiguous: list[dict[str, Any]] = []
    cursor = 0.0
    for seg in ordered:
        start = max(cursor, float(seg["start_s"]))
        end = min(total_duration_s, float(seg["end_s"]))
        if start - cursor >= 1.0:
            contiguous.append({"section": "Transition / Instrumental", "start_s": cursor, "end_s": start})
        if end > start:
            entry = dict(seg)
            entry["start_s"] = start
            entry["end_s"] = end
            contiguous.append(entry)
            cursor = end
    if total_duration_s - cursor >= 1.0:
        contiguous.append({"section": "Outro / Tail", "start_s": cursor, "end_s": total_duration_s})
    if not contiguous:
        contiguous = [{"section": "Full Track", "start_s": 0.0, "end_s": total_duration_s}]

    merged: list[dict[str, Any]] = []
    for seg in contiguous:
        seg_len = seg["end_s"] - seg["start_s"]
        if merged and seg_len < min_shot_s:
            merged[-1]["end_s"] = seg["end_s"]
            if seg["section"] not in merged[-1]["section"]:
                merged[-1]["section"] = f"{merged[-1]['section']} + {seg['section']}"
        else:
            merged.append(seg)
    if len(merged) >= 2 and (merged[0]["end_s"] - merged[0]["start_s"]) < min_shot_s:
        merged[1]["start_s"] = merged[0]["start_s"]
        merged[1]["section"] = f"{merged[0]['section']} + {merged[1]['section']}"
        merged.pop(0)

    shots: list[dict[str, Any]] = []
    total_int = max(min_shot_s, int(round(total_duration_s)))
    prev_end_int = 0

    for seg_idx, seg in enumerate(merged):
        is_last = seg_idx == len(merged) - 1
        start_int = prev_end_int
        end_int = total_int if is_last else max(start_int + min_shot_s, int(round(seg["end_s"])))
        if not is_last and (total_int - end_int) < min_shot_s:
            end_int = total_int
        span = end_int - start_int
        if span <= 0:
            continue

        n_parts = max(1, int(round(span / target)))
        while math.ceil(span / n_parts) > max_shot_s:
            n_parts += 1
        while n_parts > 1 and (span // n_parts) < min_shot_s:
            n_parts -= 1

        base_len, rem = divmod(span, n_parts)
        cur = start_int
        for part_i in range(n_parts):
            dur = base_len + (1 if part_i < rem else 0)
            shot_end = cur + dur
            shot_num = len(shots) + 1
            part_label = f"{seg['section']} ({part_i + 1}/{n_parts})" if n_parts > 1 else seg["section"]
            shot: dict[str, Any] = {
                "shot_id": f"shot-{shot_num:02d}",
                "index": shot_num,
                "section": part_label,
                "song_start_s": cur,
                "song_end_s": shot_end,
                "duration_s": dur,
                "time_range": f"{fmt_mmss(cur)}-{fmt_mmss(shot_end)}",
                "mode": "still",
                "characters": [],
                "set": None,
                "prompt": "",
                "notes": "",
            }
            if seg.get("mix_lufs") is not None:
                shot["mix_lufs"] = seg["mix_lufs"]
            if seg.get("step_lu") is not None:
                shot["step_lu"] = seg["step_lu"]
            if seg.get("feel"):
                shot["feel"] = seg["feel"]
            shots.append(shot)
            cur = shot_end
        prev_end_int = end_int
        if prev_end_int >= total_int:
            break

    return shots


def compute_budget(
    *,
    shots: list[dict[str, Any]],
    models_doc: dict[str, Any],
    mode: str,
    image_model: str,
    video_model: str,
    resolution: str | None = None,
    hero_shots: list[str] | int | None = None,
    wallet: int | None = None,
    keyframe_source: str = "suno",
) -> dict[str, Any]:
    """Compute exact Suno Visuals credit costs and compare animatic / hybrid / full motion."""
    models = index_models(models_doc)
    external_kf = keyframe_source in ("external", "local", "gemini", "openai", "xai")
    if not external_kf and (image_model not in models or models[image_model].get("media_type") != "image"):
        fail(f"Unknown image model `{image_model}`. Available: {[k for k, v in models.items() if v.get('media_type') == 'image']}")
    if video_model not in models or models[video_model].get("media_type") != "video":
        fail(f"Unknown video model `{video_model}`. Available: {[k for k, v in models.items() if v.get('media_type') == 'video']}")

    img_cfg = models.get(image_model) or {}
    vid_cfg = models[video_model]
    res = resolution or vid_cfg.get("default_resolution") or next(iter(vid_cfg.get("credits_per_second", {})), "480p")
    cps_map = vid_cfg.get("credits_per_second") or {}
    if res not in cps_map:
        fail(f"Resolution `{res}` not supported by `{video_model}` (supported: {list(cps_map.keys())})")

    img_cost = 0 if external_kf else int(img_cfg["credits_per_generation"])
    vid_cps = int(cps_map[res])

    known_ids = {str(s["shot_id"]) for s in shots if isinstance(s, dict) and s.get("shot_id")}
    animated_ids: set[str] = set()
    if mode == "motion":
        animated_ids = set(known_ids)
    elif mode == "hybrid":
        if isinstance(hero_shots, list):
            unknown = [sid for sid in hero_shots if sid not in known_ids]
            if unknown:
                fail(f"Unknown --hero-shots ID(s): {', '.join(unknown)}. Valid shot IDs: {', '.join(sorted(known_ids))}")
            animated_ids = set(hero_shots)
        elif isinstance(hero_shots, int):
            if hero_shots < 0:
                fail(f"--hero-shots count must be >= 0 (got {hero_shots}).")
            explicit = [str(s["shot_id"]) for s in shots if s.get("mode") == "clip"]
            if explicit:
                animated_ids = set(explicit[:hero_shots])
            else:
                ranked = sorted(
                    enumerate(shots, start=1),
                    key=lambda pair: (
                        float(pair[1].get("mix_lufs", -99.0)),
                        int(pair[1].get("index", pair[0])),
                    ),
                    reverse=True,
                )
                animated_ids = {str(s["shot_id"]) for _, s in ranked[:hero_shots]}
        else:
            animated_ids = {str(s["shot_id"]) for s in shots if s.get("mode") == "clip"}

    n_keyframes = len(shots)
    keyframe_credits = n_keyframes * img_cost
    animated_seconds = sum(int(round(float(s["duration_s"]))) for s in shots if str(s["shot_id"]) in animated_ids)
    clip_credits = animated_seconds * vid_cps
    total_credits = keyframe_credits + clip_credits

    total_seconds = sum(int(round(float(s["duration_s"]))) for s in shots)
    v1_cps = int(models.get("video-1", {}).get("credits_per_second", {}).get("480p", 15))
    v2_cps = int(models.get("video-2", {}).get("credits_per_second", {}).get("720p", 30))
    img1_cost = int(models.get("image-1", {}).get("credits_per_generation", 1))

    comparison = {
        "animatic_external_upload": {
            "description": f"{n_keyframes} external/Gemini/BYO keyframes uploaded via visuals-upload-* + free sequence-export",
            "credits": 0,
        },
        "animatic_image_1": {
            "description": f"{n_keyframes} keyframes on image-1 + free sequence-export (stills + synced lyrics)",
            "credits": n_keyframes * img1_cost,
        },
        "hybrid_3_hero_video_1": {
            "description": f"{n_keyframes} keyframes on image-1 + 3 hero shots animated on video-1 (480p)",
            "credits": n_keyframes * img1_cost
            + sum(int(round(float(s["duration_s"]))) for s in shots[:3]) * v1_cps,
        },
        "full_motion_video_1_480p": {
            "description": f"{n_keyframes} keyframes on image-1 + all {total_seconds}s animated on video-1 (480p)",
            "credits": n_keyframes * img1_cost + total_seconds * v1_cps,
        },
        "full_motion_video_2_720p": {
            "description": f"{n_keyframes} keyframes on image-1 + all {total_seconds}s animated on video-2 (720p)",
            "credits": n_keyframes * img1_cost + total_seconds * v2_cps,
        },
    }

    result: dict[str, Any] = {
        "mode": mode,
        "keyframe_source": "external" if external_kf else "suno",
        "image_model": "external-upload" if external_kf else image_model,
        "image_credits_per_gen": img_cost,
        "video_model": video_model,
        "video_resolution": res,
        "video_credits_per_sec": vid_cps,
        "lip_sync_supported": bool(vid_cfg.get("lip_sync", False)),
        "shot_count": n_keyframes,
        "total_duration_s": total_seconds,
        "animated_shot_ids": sorted(animated_ids),
        "animated_seconds": animated_seconds,
        "keyframe_credits": keyframe_credits,
        "clip_credits": clip_credits,
        "export_credits": 0,
        "total_credits": total_credits,
        "comparison": comparison,
        "rates_source": "builtin" if models_doc is DEFAULT_MODELS else "live",
    }
    if models_doc is DEFAULT_MODELS:
        result["warnings"] = [BUILTIN_RATES_WARNING]
    if wallet is not None:
        result["wallet_credits"] = wallet
        result["within_wallet"] = total_credits <= wallet
        result["remaining_after"] = wallet - total_credits
    return result


def _idempotency_key(prefix: str, seed: str) -> str:
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}-{digest}"


def validate_plan(plan: dict[str, Any], models_doc: dict[str, Any]) -> dict[str, Any]:
    """Validate a storyboard/Sequence plan for Suno Visuals MCP and emit dry-run call skeletons."""
    models = index_models(models_doc)
    blocked: list[str] = []
    warnings: list[str] = []

    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        blocked.append("Plan has no shots (expected non-empty `shots` list).")
        shots = []

    image_model = str(plan.get("image_model") or models_doc.get("defaults", {}).get("text_to_image", "image-1"))
    video_model = str(plan.get("video_model") or models_doc.get("defaults", {}).get("image_to_video", "video-1"))
    aspect = str(plan.get("aspect") or "16:9")

    models_ok = True
    if image_model not in models or models[image_model].get("media_type") != "image":
        blocked.append(f"Image model `{image_model}` is not a valid image model in visuals-models.")
        models_ok = False
    else:
        img_aspects = models[image_model].get("aspects", [])
        if img_aspects and aspect not in img_aspects:
            blocked.append(f"Aspect `{aspect}` is not supported by image model `{image_model}` (supported: {img_aspects}).")

    if video_model not in models or models[video_model].get("media_type") != "video":
        blocked.append(f"Video model `{video_model}` is not a valid video model in visuals-models.")
        models_ok = False
    else:
        vid_cfg = models[video_model]
        vid_aspects = vid_cfg.get("aspects", [])
        if vid_aspects and aspect not in vid_aspects:
            blocked.append(f"Aspect `{aspect}` is not supported by video model `{video_model}` (supported: {vid_aspects}).")
        if plan.get("lip_sync") and not vid_cfg.get("lip_sync", False):
            warnings.append(
                f"Plan requested `lip_sync: true`, but `{video_model}` currently reports `lip_sync: false` on Suno MCP. "
                "Drop lip sync or verify a lip-sync-capable model before animating."
            )

    valid_durs = set(int(d) for d in models.get(video_model, {}).get("durations", range(5, 16)))

    characters = plan.get("characters") or []
    sets = plan.get("sets") or []
    char_names: set[str] = set()
    set_names: set[str] = set()

    if len(characters) > MAX_ENTITIES_PER_SEQUENCE:
        blocked.append(f"Plan declares {len(characters)} characters (max {MAX_ENTITIES_PER_SEQUENCE}).")
    if len(sets) > MAX_ENTITIES_PER_SEQUENCE:
        blocked.append(f"Plan declares {len(sets)} sets (max {MAX_ENTITIES_PER_SEQUENCE}).")

    for label, entries, target_names in (("Character", characters, char_names), ("Set", sets, set_names)):
        for entry in entries:
            if not isinstance(entry, dict) or not entry.get("name"):
                blocked.append(f"Every entry in `{label.lower()}s` needs a `name`.")
                continue
            name = str(entry["name"])
            target_names.add(name)
            refs = entry.get("asset_ids") if "asset_ids" in entry else (entry.get("reference_asset_ids") or entry.get("refs"))
            if refs is not None:
                if not isinstance(refs, list):
                    blocked.append(f"{label} `{name}` reference list must be an array of asset IDs.")
                elif len(refs) > MAX_REFS_PER_ENTITY:
                    blocked.append(f"{label} `{name}` has {len(refs)} reference images (max {MAX_REFS_PER_ENTITY}).")
                elif len(refs) == 0:
                    warnings.append(f"{label} `{name}` has 0 reference images; add 1–3 before calling sequence-create if citing it in shots.")

    if plan.get("lyrics") and not plan.get("song_id"):
        warnings.append("`lyrics: true` needs `song_id` before calling `sequence-create` or `video-assemble`.")

    seen_ids: set[str] = set()
    valid_shots: list[dict[str, Any]] = []
    clip_shots: list[dict[str, Any]] = []
    structural_shot_error = False

    for idx, s in enumerate(shots, start=1):
        if not isinstance(s, dict):
            blocked.append(f"Shot #{idx} is not an object.")
            structural_shot_error = True
            continue
        sid = str(s.get("shot_id") or f"shot-{idx:02d}")
        if sid in seen_ids:
            blocked.append(f"Duplicate shot_id `{sid}`.")
            structural_shot_error = True
        seen_ids.add(sid)

        dur_num = _safe_float(s.get("duration_s"))
        mode = str(s.get("mode") or "still")
        if dur_num is None or dur_num <= 0:
            blocked.append(f"Shot `{sid}` has missing, non-numeric, or non-positive `duration_s`.")
            structural_shot_error = True
            continue

        if mode == "clip":
            if int(dur_num) != dur_num or int(dur_num) not in valid_durs:
                blocked.append(
                    f"Clip shot `{sid}` duration `{dur_num:g}s` is not valid for `{video_model}` "
                    f"(allowed integer seconds: {min(valid_durs)}–{max(valid_durs)})."
                )
            clip_shots.append(s)
        elif dur_num > max(valid_durs):
            warnings.append(f"Still shot `{sid}` runs {dur_num:g}s (> {max(valid_durs)}s); fine as an animatic hold, must split before animating.")

        if not str(s.get("prompt") or "").strip():
            warnings.append(f"Shot `{sid}` has an empty `prompt` (fill before calling sequence-generate).")

        for cname in s.get("characters") or []:
            if str(cname) not in char_names:
                blocked.append(f"Shot `{sid}` cites undeclared character `{cname}`.")
        if s.get("set") and str(s["set"]) not in set_names:
            blocked.append(f"Shot `{sid}` cites undeclared set `{s['set']}`.")

        valid_shots.append(s)

    if blocked or structural_shot_error:
        return {
            "script": SCRIPT_NAME,
            "version": VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "blocked",
            "blocked": blocked,
            "warnings": warnings,
            "budget": None,
            "mcp_plan": None,
        }

    title = str(plan.get("title") or "Untitled Music Video")
    keyframe_batches = [
        valid_shots[i : i + MAX_SEQUENCE_GENERATE_BATCH]
        for i in range(0, len(valid_shots), MAX_SEQUENCE_GENERATE_BATCH)
    ]
    clip_batches = [
        clip_shots[i : i + MAX_SEQUENCE_GENERATE_BATCH]
        for i in range(0, len(clip_shots), MAX_SEQUENCE_GENERATE_BATCH)
    ]

    def _batch_shots_payload(batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "shot_id": str(s.get("shot_id", f"shot-{i:02d}")),
                "prompt": str(s.get("prompt") or ""),
            }
            for i, s in enumerate(batch, start=1)
        ]

    mcp_plan: dict[str, Any] = {
        "sequence_create": {
            "tool": "sequence-create",
            "arguments": {
                "idempotency_key": _idempotency_key("seq-create", f"{title}:{plan.get('song_id','')}:{len(valid_shots)}"),
                "title": title,
                "aspect": aspect,
                **({"song_id": plan["song_id"]} if plan.get("song_id") else {}),
                **({"song_start_s": plan["song_start_s"]} if plan.get("song_start_s") is not None else {}),
                **({"lyrics": bool(plan["lyrics"])} if "lyrics" in plan else {}),
                **({"style": plan["style"]} if plan.get("style") else {}),
                **({"characters": characters} if characters else {}),
                **({"sets": sets} if sets else {}),
                "shots": [
                    {
                        "duration_s": int(round(float(s["duration_s"]))),
                        **({"notes": s["notes"]} if s.get("notes") else {}),
                        **({"characters": s["characters"]} if s.get("characters") else {}),
                        **({"set": s["set"]} if s.get("set") else {}),
                    }
                    for s in valid_shots
                ],
            },
        },
        "keyframe_batches": [
            {
                "batch": bi,
                "tool": "sequence-generate",
                "dry_run_arguments": {
                    "idempotency_key": _idempotency_key("kf-dry", f"{title}:b{bi}:{len(batch)}"),
                    "step": "keyframes",
                    "model": image_model,
                    "aspect": aspect,
                    "dry_run": True,
                    "shots": _batch_shots_payload(batch),
                },
                "live_arguments": {
                    "idempotency_key": _idempotency_key("kf", f"{title}:b{bi}:{len(batch)}"),
                    "step": "keyframes",
                    "model": image_model,
                    "aspect": aspect,
                    "shots": _batch_shots_payload(batch),
                },
            }
            for bi, batch in enumerate(keyframe_batches, start=1)
        ],
        "clip_batches": [
            {
                "batch": bi,
                "tool": "sequence-generate",
                "dry_run_arguments": {
                    "idempotency_key": _idempotency_key("clip-dry", f"{title}:b{bi}:{len(batch)}"),
                    "step": "clips",
                    "model": video_model,
                    "aspect": aspect,
                    "dry_run": True,
                    "shots": _batch_shots_payload(batch),
                },
                "live_arguments": {
                    "idempotency_key": _idempotency_key("clip", f"{title}:b{bi}:{len(batch)}"),
                    "step": "clips",
                    "model": video_model,
                    "aspect": aspect,
                    "shots": _batch_shots_payload(batch),
                },
            }
            for bi, batch in enumerate(clip_batches, start=1)
        ],
    }

    mode = "motion" if len(clip_shots) == len(valid_shots) else ("hybrid" if clip_shots else "animatic")
    kf_source = str(plan.get("keyframe_source") or "suno")
    budget = (
        compute_budget(
            shots=valid_shots,
            models_doc=models_doc,
            mode=mode,
            image_model=image_model,
            video_model=video_model,
            hero_shots=[str(s["shot_id"]) for s in clip_shots] if clip_shots else None,
            wallet=plan.get("wallet_credits"),
            keyframe_source=kf_source,
        )
        if models_ok
        else None
    )

    return {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "ready",
        "blocked": [],
        "warnings": warnings + (budget.get("warnings", []) if budget else []),
        "rates_source": "builtin" if models_doc is DEFAULT_MODELS else "live",
        "budget": budget,
        "mcp_plan": mcp_plan,
    }


def render_storyboard_markdown(plan: dict[str, Any], models_doc: dict[str, Any], wallet: int | None = None) -> str:
    """Render a complete Markdown storyboard from a plan JSON (single source of truth)."""
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        fail("Cannot render storyboard: plan has no `shots` list.")

    title = str(plan.get("title") or "Untitled Song")
    aspect = str(plan.get("aspect") or "16:9")
    image_model = str(plan.get("image_model") or "image-1")
    video_model = str(plan.get("video_model") or "video-1")
    duration_s = float(plan.get("duration_s") or sum(float(s.get("duration_s", 0)) for s in shots))
    clip_ids = [str(s["shot_id"]) for s in shots if s.get("mode") == "clip"]
    mode = "motion" if len(clip_ids) == len(shots) else ("hybrid" if clip_ids else "animatic")
    effective_wallet = wallet if wallet is not None else plan.get("wallet_credits")
    kf_source = str(plan.get("keyframe_source") or "suno")

    budget = compute_budget(
        shots=shots,
        models_doc=models_doc,
        mode=mode,
        image_model=image_model,
        video_model=video_model,
        hero_shots=clip_ids if clip_ids else None,
        wallet=effective_wallet,
        keyframe_source=kf_source,
    )

    lines = [
        f"# Music Video Storyboard — {title}",
        f"- **Duration:** {fmt_mmss(duration_s)} ({duration_s:.1f} s)"
        + (f" · **BPM:** {plan['bpm']}" if plan.get("bpm") else "")
        + (f" · **Key:** {plan['key']}" if plan.get("key") else ""),
        f"- **Aspect:** `{aspect}` · **Shots:** `{len(shots)}` · **Mode:** `{mode}`"
        + (f" · **Lyrics Overlay:** `{'on' if plan.get('lyrics') else 'off'}`" if "lyrics" in plan else ""),
    ]
    if plan.get("sources"):
        lines.append(f"- **Timing Sources:** {', '.join(plan['sources'])}")
    if plan.get("song_id"):
        lines.append(f"- **Suno Song ID:** `{plan['song_id']}`")
    if plan.get("sequence_id"):
        lines.append(f"- **Active Sequence ID:** `{plan['sequence_id']}`")

    lines.extend(
        [
            "",
            "## Visuals Credit Budget (Separate Wallet)",
            *([f"- **Rates:** built-in table, not live `visuals-models`; re-check before spending."] if budget["rates_source"] == "builtin" else []),
            f"- **Current Plan ({mode}):** `{budget['total_credits']}` credits ({budget['keyframe_credits']} keyframes + {budget['clip_credits']} clips + 0 export)"
            + (
                f" — wallet `{budget['wallet_credits']}` ({'fits' if budget['within_wallet'] else 'OVER by ' + str(-budget['remaining_after'])})"
                if "wallet_credits" in budget
                else ""
            ),
            f"- **Animatic (external/Gemini upload + free export):** `0` credits",
            f"- **Animatic (`image-1` + free export):** `{budget['comparison']['animatic_image_1']['credits']}` credits",
            f"- **Hybrid (`image-1` + 3 hero shots on `video-1` 480p):** `{budget['comparison']['hybrid_3_hero_video_1']['credits']}` credits",
            f"- **Full Motion (`video-1` 480p / `video-2` 720p):** `{budget['comparison']['full_motion_video_1_480p']['credits']}` / `{budget['comparison']['full_motion_video_2_720p']['credits']}` credits",
        ]
    )

    style = plan.get("style") or plan.get("style_bible")
    if isinstance(style, dict) and style:
        lines.extend(["", "## Style Bible"])
        for k, v in style.items():
            lines.append(f"- **{str(k).replace('_', ' ').title()}:** {v}")
    elif isinstance(style, str) and style.strip():
        lines.extend(["", "## Style Bible", style.strip()])

    characters = plan.get("characters") or []
    sets = plan.get("sets") or []
    if characters or sets:
        lines.extend(["", "## Cast & Sets"])
        for c in characters:
            desc = f" — {c['description']}" if c.get("description") else ""
            lines.append(f"- **Character — {c.get('name', 'Unnamed')}**{desc}")
        for st in sets:
            desc = f" — {st['description']}" if st.get("description") else ""
            lines.append(f"- **Set — {st.get('name', 'Unnamed')}**{desc}")

    lines.extend(
        [
            "",
            "## Shot List",
            "| Shot | Time | Dur | Section | Energy / Notes | Mode | Prompt |",
            "| :--- | :--- | ---: | :--- | :--- | :--- | :--- |",
        ]
    )
    cursor = 0
    for idx, s in enumerate(shots, start=1):
        sid = s.get("shot_id", f"shot-{idx:02d}")
        dur = int(round(float(s.get("duration_s", 0))))
        tr = s.get("time_range") or f"{fmt_mmss(cursor)}-{fmt_mmss(cursor + dur)}"
        cursor += dur
        energy = []
        if s.get("mix_lufs") is not None:
            energy.append(f"{s['mix_lufs']:.1f} LUFS")
        if s.get("step_lu") is not None:
            energy.append(f"{s['step_lu']:+.1f} LU")
        if s.get("feel"):
            energy.append(str(s["feel"]))
        if s.get("notes"):
            energy.append(str(s["notes"]))
        prompt_txt = str(s.get("prompt") or "[fill visual prompt]").replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| `{sid}` | `{tr}` | {dur}s | {s.get('section', '—')} | {', '.join(energy) or '—'} | {s.get('mode', 'still')} | {prompt_txt} |"
        )
    return "\n".join(lines)


RECORD_KINDS = ("sequence", "keyframes", "clips", "export")


def _unwrap_response(doc: Any) -> dict[str, Any]:
    """Peel an MCP tool result down to its JSON object: a `content` text block,
    then `result` / `sequence` wrappers."""
    for _ in range(4):
        if isinstance(doc, dict) and isinstance(doc.get("content"), list):
            texts = [c.get("text") for c in doc["content"] if isinstance(c, dict) and c.get("type") == "text"]
            if texts:
                try:
                    doc = json.loads(texts[0])
                    continue
                except (TypeError, json.JSONDecodeError):
                    pass
        if isinstance(doc, dict):
            for key in ("result", "sequence"):
                inner = doc.get(key)
                if isinstance(inner, dict) and not any(k in doc for k in ("shots", "asset_id", "sequence_id")):
                    doc = inner
                    break
            else:
                break
    if not isinstance(doc, dict):
        raise ValueError("MCP response is not a JSON object.")
    return doc


def _entry_id(entry: dict[str, Any]) -> str | None:
    val = entry.get("shot_id") or entry.get("id")
    return str(val) if val else None


def _entry_assets(entry: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    if entry.get("asset_id"):
        ids.append(str(entry["asset_id"]))
    for key in ("asset_ids", "assets", "takes"):
        for item in entry.get(key) or []:
            if isinstance(item, str):
                ids.append(item)
            elif isinstance(item, dict) and (item.get("asset_id") or item.get("id")):
                ids.append(str(item.get("asset_id") or item.get("id")))
    return list(dict.fromkeys(ids))


def record_response(plan: dict[str, Any], response: Any, kind: str, label: str = "animatic") -> dict[str, Any]:
    """Merge one Suno MCP result into `plan` in place and return what was recorded.

    - `sequence` (sequence-create): `sequence_id`, `editor_url`, and each server shot id onto
      the plan shot in the same position as `suno_shot_id`.
    - `keyframes` / `clips` (sequence-generate, visuals-wait, sequence-update): asset ids onto the
      shot whose `suno_shot_id` or `shot_id` matches; clips also set the plan's `hero_shots`.
    - `export` (sequence-export / visuals-wait): the asset id and `suno_url` under `exports.<label>`.
    Raises ValueError when the response does not fit the plan."""
    if kind not in RECORD_KINDS:
        raise ValueError(f"Unknown kind {kind!r}; expected one of {', '.join(RECORD_KINDS)}.")
    resp = _unwrap_response(response)
    shots = plan.get("shots")
    if kind != "export" and (not isinstance(shots, list) or not shots):
        raise ValueError("Plan has no `shots` list.")

    if kind == "sequence":
        seq_id = resp.get("sequence_id") or resp.get("id")
        if not seq_id:
            raise ValueError("sequence-create response has no `sequence_id`.")
        server_shots = [s for s in resp.get("shots") or [] if isinstance(s, dict)]
        if server_shots and len(server_shots) != len(shots):
            raise ValueError(
                f"Response has {len(server_shots)} shots but the plan has {len(shots)}; "
                "the Sequence and plan.json no longer describe the same cut."
            )
        plan["sequence_id"] = str(seq_id)
        if resp.get("editor_url"):
            plan["editor_url"] = str(resp["editor_url"])
        mapped = []
        for idx, (shot, server) in enumerate(zip(shots, server_shots), start=1):
            sid = _entry_id(server)
            if not sid:
                raise ValueError(f"Server shot #{idx} has no `shot_id`.")
            shot["suno_shot_id"] = sid
            mapped.append({"shot_id": str(shot.get("shot_id") or f"shot-{idx:02d}"), "suno_shot_id": sid})
        return {"sequence_id": plan["sequence_id"], "editor_url": plan.get("editor_url"), "shots": mapped}

    if kind == "export":
        asset = resp.get("asset_id") or resp.get("id") or next(iter(_entry_assets(resp)), None)
        if not asset:
            raise ValueError("Export response has no `asset_id`.")
        entry = {"asset_id": str(asset)}
        if resp.get("suno_url") or resp.get("url"):
            entry["suno_url"] = str(resp.get("suno_url") or resp.get("url"))
        plan.setdefault("exports", {})[label] = entry
        return {"exports": {label: entry}}

    field = "keyframe_asset_ids" if kind == "keyframes" else "clip_asset_ids"
    by_id: dict[str, dict[str, Any]] = {}
    for idx, shot in enumerate(shots, start=1):
        if isinstance(shot, dict):
            by_id[str(shot.get("shot_id") or f"shot-{idx:02d}")] = shot
            if shot.get("suno_shot_id"):
                by_id[str(shot["suno_shot_id"])] = shot
    entries = [e for e in (resp.get("shots") or resp.get("assets") or []) if isinstance(e, dict)]
    if not entries:
        raise ValueError(f"{kind} response has no `shots` (or `assets`) list.")
    recorded, pending, unmatched = [], [], []
    for entry in entries:
        eid = _entry_id(entry)
        shot = by_id.get(eid or "")
        if shot is None:
            unmatched.append(eid)
            continue
        assets = _entry_assets(entry)
        local_id = str(shot.get("shot_id"))
        if not assets:
            pending.append({"shot_id": local_id, "status": entry.get("status")})
            continue
        shot[field] = assets
        recorded.append({"shot_id": local_id, field: assets})
    if unmatched:
        raise ValueError(f"Response shot id(s) not in plan.json: {', '.join(str(u) for u in unmatched)}.")
    if kind == "clips":
        heroes = set(plan.get("hero_shots") or []) | {r["shot_id"] for r in recorded}
        plan["hero_shots"] = sorted(heroes)
    return {"shots": recorded, "pending": pending}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Timed storyboard scaffold, Visuals credit budgeting, storyboard rendering, and Suno MCP plan validator.")
    sub = p.add_subparsers(dest="command", required=True)

    sc = sub.add_parser("scaffold", help="Build a 5–15 s timed shot-list skeleton from local DSP archives or Suno audio-analysis.")
    sc.add_argument("--audio", default=None, help="Audio file path (auto-discovers archived local DSP JSONs).")
    sc.add_argument("--section-map", default=None, help="Path to section_map.py archive JSON.")
    sc.add_argument("--beat-grid", default=None, help="Path to beat_grid.py archive JSON.")
    sc.add_argument("--summary", default=None, help="Path to analyze_audio.py summary archive JSON.")
    sc.add_argument("--suno-analysis", default=None, help="Path to Suno MCP audio-analysis JSON.")
    sc.add_argument("--duration", type=float, default=None, help="Fallback track duration in seconds.")
    sc.add_argument("--title", default=None, help="Song / storyboard title.")
    sc.add_argument("--song-id", default=None, help="Optional Suno song clip UUID.")
    sc.add_argument("--aspect", default="16:9", choices=("16:9", "9:16", "1:1"), help="Aspect ratio supported by both image and video models (default: 16:9).")
    sc.add_argument("--min-shot-s", type=int, default=5, help="Minimum shot length in seconds (default: 5).")
    sc.add_argument("--max-shot-s", type=int, default=15, help="Maximum shot length in seconds (default: 15).")
    sc.add_argument("--target-shot-s", type=int, default=10, help="Target shot length in seconds (default: 10).")
    sc.add_argument("--models-json", default=None, help="Optional live `visuals-models` JSON to override built-in credit rates.")
    sc.add_argument("--wallet", type=int, default=None, help="Optional current Visuals credit balance from `account-usage`.")
    sc.add_argument("--format", choices=("json", "text"), default="json")
    sc.add_argument("-o", "--output", default=None)

    bg = sub.add_parser("budget", help="Calculate exact Visuals credit costs for animatic, hybrid, or full-motion plans.")
    bg.add_argument("--plan", default=None, help="Path to storyboard/scaffold JSON.")
    bg.add_argument("--duration", type=float, default=None, help="Song duration in seconds (if no --plan).")
    bg.add_argument("--shots", type=int, default=None, help="Shot count (if no --plan; defaults to duration / 10).")
    bg.add_argument("--mode", choices=("animatic", "hybrid", "motion"), default="animatic")
    bg.add_argument("--image-model", default="image-1")
    bg.add_argument("--keyframe-source", choices=("suno", "external"), default="suno", help="Use Suno image credits (`suno`) or 0-Visuals-credit external uploads (`external`).")
    bg.add_argument("--video-model", default="video-1")
    bg.add_argument("--resolution", default=None)
    bg.add_argument("--hero-shots", default=None, help="For hybrid: non-negative integer count (e.g. 3) or comma-separated shot IDs.")
    bg.add_argument("--models-json", default=None, help="Optional live `visuals-models` JSON.")
    bg.add_argument("--wallet", type=int, default=None, help="Optional current Visuals credit balance.")
    bg.add_argument("--format", choices=("json", "text"), default="json")
    bg.add_argument("-o", "--output", default=None)

    rn = sub.add_parser("render", help="Render a complete Markdown storyboard from a plan JSON.")
    rn.add_argument("--plan", required=True, help="Path to plan JSON (raw plan or scaffold output).")
    rn.add_argument("--models-json", default=None, help="Optional live `visuals-models` JSON.")
    rn.add_argument("--wallet", type=int, default=None, help="Optional current Visuals credit balance.")
    rn.add_argument("-o", "--output", default=None)

    rc = sub.add_parser("record", help="Merge a Suno MCP result (sequence ids, asset ids, export) into plan.json in place.")
    rc.add_argument("--plan", required=True, help="Path to plan.json (updated in place).")
    rc.add_argument("--from", dest="response", required=True, help="File holding the MCP tool result JSON.")
    rc.add_argument("--kind", required=True, choices=RECORD_KINDS, help="sequence = sequence-create; keyframes/clips = generate/wait/update results; export = sequence-export.")
    rc.add_argument("--label", default="animatic", help="For --kind export: name of the export (e.g. animatic, final).")

    vl = sub.add_parser("validate", help="Validate a storyboard/Sequence plan and emit dry_run-first MCP call skeletons.")
    vl.add_argument("--plan", required=True, help="Path to storyboard/Sequence plan JSON.")
    vl.add_argument("--models-json", default=None, help="Optional live `visuals-models` JSON.")
    vl.add_argument("-o", "--output", default=None)

    return p


def _unwrap_plan(doc: dict[str, Any]) -> dict[str, Any]:
    if "shots" not in doc and isinstance(doc.get("metrics"), dict):
        return doc["metrics"]
    return doc


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    models_doc = _load_json(Path(args.models_json), "models-json") if getattr(args, "models_json", None) else DEFAULT_MODELS
    rates_source = "live" if getattr(args, "models_json", None) else "builtin"

    if args.command == "record":
        plan_path = Path(args.plan)
        doc = _load_json(plan_path, "plan")
        response = _load_json(Path(args.response), "MCP response")
        try:
            recorded = record_response(_unwrap_plan(doc), response, args.kind, label=args.label)
        except ValueError as exc:
            fail(str(exc))
        tmp = plan_path.with_suffix(plan_path.suffix + ".tmp")
        try:
            tmp.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
            tmp.replace(plan_path)
        except OSError as exc:
            fail(f"Cannot write {plan_path}: {exc.strerror or exc}")
        write_output(json.dumps({
            "script": SCRIPT_NAME,
            "version": VERSION,
            "status": "pass",
            "kind": args.kind,
            "plan": str(plan_path),
            "recorded": recorded,
        }, indent=2), None)
        return

    if args.command == "scaffold":
        sm = bg_doc = sum_doc = suno_doc = None
        explicit_sources: set[str] = set()
        if args.audio:
            ap = Path(args.audio)
            found = discover_local_archives(ap)
            if "section_map" in found:
                sm = _load_json(found["section_map"], "discovered section-map")
            if "beat_grid" in found:
                bg_doc = _load_json(found["beat_grid"], "discovered beat-grid")
            if "summary" in found:
                sum_doc = _load_json(found["summary"], "discovered summary")
        if args.section_map:
            sm = _load_json(Path(args.section_map), "section-map")
            explicit_sources.add("section_map")
        if args.beat_grid:
            bg_doc = _load_json(Path(args.beat_grid), "beat-grid")
            explicit_sources.add("beat_grid")
        if args.summary:
            sum_doc = _load_json(Path(args.summary), "summary")
            explicit_sources.add("summary")
        if args.suno_analysis:
            suno_doc = _load_json(Path(args.suno_analysis), "suno-analysis")
            explicit_sources.add("suno_analysis")

        dur_s, bpm, key, segments, sources = extract_timing_segments(
            section_map=sm,
            beat_grid=bg_doc,
            summary=sum_doc,
            suno_analysis=suno_doc,
            duration_override=args.duration,
            explicit_sources=explicit_sources,
        )
        shots = split_into_shots(
            segments,
            total_duration_s=dur_s,
            min_shot_s=args.min_shot_s,
            max_shot_s=args.max_shot_s,
            target_shot_s=args.target_shot_s,
        )
        title = args.title or (Path(args.audio).stem if args.audio else "Untitled Song")
        budget = compute_budget(
            shots=shots,
            models_doc=models_doc,
            mode="animatic",
            image_model="image-1",
            video_model="video-1",
            wallet=args.wallet,
        )
        plan_metrics = {
            "title": title,
            "slug": _slugify(title),
            "song_id": args.song_id,
            "aspect": args.aspect,
            "duration_s": round(dur_s, 2),
            "bpm": bpm,
            "key": key,
            "sources": sources,
            "shots": shots,
            "budget": budget,
        }
        envelope = {
            "script": SCRIPT_NAME,
            "version": VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "pass",
            "metrics": plan_metrics,
            "summary": f"Scaffolded {len(shots)} shots across {fmt_mmss(dur_s)} ({', '.join(sources)}); animatic estimate = {budget['total_credits']} Visuals credits.",
        }
        out = render_storyboard_markdown(plan_metrics, models_doc, wallet=args.wallet) if args.format == "text" else json.dumps(envelope, indent=2)
        write_output(out, args.output)
        return

    if args.command == "budget":
        if args.plan:
            plan_doc = _unwrap_plan(_load_json(Path(args.plan), "plan"))
            shots = plan_doc.get("shots")
            if not isinstance(shots, list) or not shots:
                fail("No `shots` list found in --plan JSON.")
        elif args.duration and args.duration > 0:
            n_shots = args.shots or max(1, int(round(args.duration / 10.0)))
            shots = split_into_shots(
                [{"section": "Full Track", "start_s": 0.0, "end_s": args.duration}],
                total_duration_s=args.duration,
                target_shot_s=max(5, min(15, int(round(args.duration / n_shots)))),
            )
        else:
            fail("Provide either --plan <json> or --duration <seconds>.")

        hero_arg: list[str] | int | None = None
        if args.hero_shots is not None:
            raw_hero = args.hero_shots.strip()
            if re.fullmatch(r"-?\d+", raw_hero):
                hero_arg = int(raw_hero)
            else:
                hero_arg = [s.strip() for s in raw_hero.split(",") if s.strip()]

        b = compute_budget(
            shots=shots,
            models_doc=models_doc,
            mode=args.mode,
            image_model=args.image_model,
            video_model=args.video_model,
            resolution=args.resolution,
            hero_shots=hero_arg,
            wallet=args.wallet,
            keyframe_source=args.keyframe_source,
        )
        envelope = {
            "script": SCRIPT_NAME,
            "version": VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "pass",
            "metrics": b,
            "summary": f"{b['mode']} budget: {b['total_credits']} Visuals credits ({b['keyframe_credits']} keyframes + {b['clip_credits']} clips + 0 export).",
        }
        if args.format == "text":
            lines = [
                f"Visuals Credit Budget ({b['mode']})",
                f"- Keyframes: {b['shot_count']} × {b['image_credits_per_gen']} ({b['image_model']}) = {b['keyframe_credits']} credits",
                f"- Clips: {b['animated_seconds']}s × {b['video_credits_per_sec']}/s ({b['video_model']} {b['video_resolution']}) = {b['clip_credits']} credits",
                "- Export (`sequence-export` / `video-assemble`): 0 credits (free)",
                *([f"- Rates: {BUILTIN_RATES_WARNING}"] if b["rates_source"] == "builtin" else []),
                f"- Total: {b['total_credits']} Visuals credits"
                + (
                    f" (wallet: {b['wallet_credits']} -> {'fits' if b['within_wallet'] else 'OVER by ' + str(-b['remaining_after'])}, remaining: {b['remaining_after']})"
                    if "wallet_credits" in b
                    else ""
                ),
            ]
            write_output("\n".join(lines), args.output)
        else:
            write_output(json.dumps(envelope, indent=2), args.output)
        return

    if args.command == "render":
        plan_doc = _unwrap_plan(_load_json(Path(args.plan), "plan"))
        md = render_storyboard_markdown(plan_doc, models_doc, wallet=args.wallet)
        write_output(md, args.output)
        return

    if args.command == "validate":
        plan_doc = _unwrap_plan(_load_json(Path(args.plan), "plan"))
        res = validate_plan(plan_doc, models_doc)
        write_output(json.dumps(res, indent=2), args.output)
        if res["status"] != "ready":
            sys.exit(1)


if __name__ == "__main__":
    main()
