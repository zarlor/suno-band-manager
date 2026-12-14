#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Model-agnostic Gemini qualitative audio listener, anchored to local DSP scripts.

Gives any host agent (Claude, Grok, OpenAI, Codex, Cursor, or Gemini) the exact
same anchored qualitative listening pass on a Suno render by loading local DSP
measurements (duration, BPM, key/mode, loudness, vocal placement, section map)
from `docs/audio-analysis/` and sending the audio + anchor block to Gemini.

Zero third-party dependencies — cold-starts instantly with `uv run`. It goes on the
network because the listen itself is Gemini's: the `api` backend calls the Gemini
REST API (and its model list), `agy` hands the call to the Antigravity CLI, and
`manual` stays offline.

Three backends (choose via `--backend`, or env `SUNO_GEMINI_BACKEND`):
  - `agy`    : Antigravity CLI (`agy -p --mode plan --output-format json`) —
               uses the user's Antigravity subscription quota instead of per-use
               API billing.
  - `api`    : Gemini Developer REST API (`GEMINI_API_KEY` / `GOOGLE_API_KEY`) —
               inline bytes for files <= 18 MB, Files API upload + delete above.
               The model is `--model`, else `SUNO_GEMINI_MODEL`, else the newest
               stable Pro model the API's model list offers; with none found it
               exits 1 naming how to pass one.
  - `manual` : Prints the fully populated prompt (anchored or blind) with no
               network call, for pasting into Google AI Studio / Gemini web or
               any audio-capable model manually (`--emit-prompt` is a shorthand),
               plus a calibrated follow-up to send in the same conversation.
  - `auto`   : Honors `SUNO_GEMINI_BACKEND` if set; else prefers `agy` when on
               PATH, then `api` when `GEMINI_API_KEY`/`GOOGLE_API_KEY` is set.

Usage:
    uv run gemini_listen.py "docs/audio/my-band/Song.mp3"
    uv run gemini_listen.py "docs/audio/my-band/Song.mp3" --backend agy --effort high
    uv run gemini_listen.py "docs/audio/my-band/Song.mp3" --backend api --package docs/workshop-song-package.md
    uv run gemini_listen.py "docs/audio/my-band/Song.mp3" --emit-prompt --format text
    uv run gemini_listen.py "docs/audio/my-band/Song.mp3" --blind --no-archive

Writes: JSON archive (default ON for `agy`/`api`, skipped for `manual`) at
`docs/audio-analysis/songs/[<band-slug>/]<song-slug>-gemini-listen.json`.

Exit codes:
  0 = success
  1 = usage error, unreadable audio, unconfigured/failing backend, or unwritable -o
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from json_archiver import (
    archive_path,
    find_project_root,
    input_archive_identifier,
    resolve_archive_arg,
    write_archive,
)

SCRIPT_NAME = "gemini-listen"
VERSION = "1.0.0"
PROMPT_VERSION = "2026-12-n6-anchored"
AUDIO_EXTS = (".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac")
INLINE_MAX_BYTES = 18 * 1024 * 1024  # 18 MB raw -> ~24 MB base64, safely under 20+ MB inline cap
DEFAULT_API_BASE = "https://generativelanguage.googleapis.com"
DEFAULT_EFFORT = "high"
DEFAULT_TEMPERATURE = 0.5
DEFAULT_TIMEOUT_SECONDS = 300
# A stable Pro model id as the models list names it ("models/gemini-<version>-pro").
STABLE_PRO_MODEL = re.compile(r"^(?:models/)?gemini-(\d+(?:\.\d+)*)-pro$")

# Sent as a second turn in the same conversation (manual mode) for deeper detail.
FOLLOW_UP_PROMPT = (
    "A few areas I'd like you to listen again more carefully for:\n\n"
    "1. **Mood/feel vs. heaviness:** How does this track feel? Describe what you actually perceive. "
    "Heavy instrumentation doesn't predict mood; a heavy song can feel many ways and so can a light one. "
    "Don't pick from a suggested list.\n"
    "2. **Volume/intensity dynamics:** Are there moments where the band gets noticeably quieter or sparser "
    "WITHOUT the tempo changing? Describe those shifts (and note if the band stayed dense under a quieter vocal).\n"
    "3. **Bass specifics:** Listen to the bass independently. Is it using any specific technique (slap/pop, "
    "fingerstyle, pick attack, melodic runs independent of guitar)? Does it ever take a lead role or sit "
    "forward of the guitars?\n"
    "4. **Stereo placement:** Are any instruments panned notably left or right, especially in the intro?"
)

MIME_BY_EXT = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
}


def fail(message: str) -> None:
    """Exit 1 with the standard JSON failure envelope on stdout and one line on stderr."""
    print(json.dumps({"script": SCRIPT_NAME, "status": "fail", "error": message}))
    print(message, file=sys.stderr)
    sys.exit(1)


def write_output(text: str, path: str | None) -> None:
    """Print to stdout or write to -o (creating parent directories)."""
    if not path:
        print(text)
        return
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text + "\n", encoding="utf-8")
    except OSError as exc:
        fail(f"Cannot write {path}: {exc.strerror or exc}; nothing archived")


def fmt_mmss(seconds: float | int | None) -> str | None:
    """Format seconds as m:ss (e.g. 207.6 -> '3:28' or 187.0 -> '3:07')."""
    if seconds is None:
        return None
    total = int(round(float(seconds)))
    if total < 0:
        return None
    mins, secs = divmod(total, 60)
    return f"{mins}:{secs:02d}"


def audio_mime_type(audio_path: Path) -> str:
    """Return the MIME type for a supported audio extension."""
    ext = audio_path.suffix.lower()
    if ext in MIME_BY_EXT:
        return MIME_BY_EXT[ext]
    guessed, _ = mimetypes.guess_type(str(audio_path))
    return guessed or "audio/mpeg"


def _load_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _first_track(archive: dict[str, Any] | None) -> dict[str, Any] | None:
    if not archive:
        return None
    metrics = archive.get("metrics")
    if not isinstance(metrics, dict):
        return None
    tracks = metrics.get("tracks")
    if isinstance(tracks, list) and tracks and isinstance(tracks[0], dict):
        return tracks[0]
    return None


def load_local_anchors(audio_path: Path, project_root: str) -> tuple[dict[str, Any], list[str]]:
    """Load archived local DSP measurements for `audio_path` if present.

    Checks the canonical per-song archive paths written by `analyze_audio.py`,
    `beat_grid.py`, `vocal_placement.py`, and `section_map.py`.
    Returns `(anchors_dict, sources_found)`.
    """
    sources: list[str] = []
    anchors: dict[str, Any] = {}

    suffixes = {
        "summary": "summary",
        "beat_grid": "beat-grid",
        "vocal_placement": "vocal-placement",
        "section_map": "section-map",
    }
    loaded: dict[str, dict[str, Any]] = {}
    for key, suffix in suffixes.items():
        cat, ident = input_archive_identifier(str(audio_path), suffix)
        p = Path(archive_path(cat, ident, project_root=project_root))
        data = _load_json_if_exists(p)
        if data and data.get("status") in ("pass", "partial"):
            loaded[key] = data
            sources.append(key)

    # 1. analyze_audio (-summary.json)
    summary_track = _first_track(loaded.get("summary"))
    if summary_track:
        if summary_track.get("duration"):
            anchors["duration"] = summary_track["duration"]
        if summary_track.get("bpm") is not None:
            anchors["bpm"] = summary_track["bpm"]
        if summary_track.get("tempo_source"):
            anchors["tempo_source"] = summary_track["tempo_source"]
        if summary_track.get("bpm_librosa") is not None:
            anchors["bpm_librosa"] = summary_track["bpm_librosa"]
        if summary_track.get("bpm_librosa_slow_prior") is not None:
            anchors["bpm_librosa_slow_prior"] = summary_track["bpm_librosa_slow_prior"]
        if summary_track.get("librosa_prior_relation"):
            anchors["librosa_prior_relation"] = summary_track["librosa_prior_relation"]
        if summary_track.get("tempo_relation"):
            anchors["tempo_relation"] = summary_track["tempo_relation"]
        if summary_track.get("key"):
            anchors["key"] = summary_track["key"]
        if summary_track.get("key_confidence") is not None:
            anchors["key_confidence"] = summary_track["key_confidence"]
        loudness = summary_track.get("loudness")
        if isinstance(loudness, dict):
            for lk in ("integrated_lufs", "lra_lu", "build_lu", "entry_lufs", "exit_lufs"):
                if loudness.get(lk) is not None:
                    anchors[lk] = loudness[lk]

    # 2. beat_grid (-beat-grid.json)
    grid_track = _first_track(loaded.get("beat_grid"))
    if grid_track:
        if grid_track.get("duration_s") is not None:
            anchors["duration_s"] = grid_track["duration_s"]
            anchors.setdefault("duration", fmt_mmss(grid_track["duration_s"]))
        if grid_track.get("bpm") is not None:
            anchors["bpm"] = grid_track["bpm"]
            anchors["tempo_source"] = "beat-this"
        for gk in ("beats_per_bar", "entry_bpm", "exit_bpm", "tempo_relation", "librosa_prior_relation"):
            if grid_track.get(gk) is not None:
                anchors.setdefault(gk, grid_track[gk])

    # 3. vocal_placement (-vocal-placement.json)
    vp_track = _first_track(loaded.get("vocal_placement"))
    if vp_track:
        if vp_track.get("duration_s") is not None:
            anchors.setdefault("duration_s", vp_track["duration_s"])
            anchors.setdefault("duration", fmt_mmss(vp_track["duration_s"]))
        for vk in (
            "vocals_lufs",
            "band_lufs",
            "vocal_minus_band_lu",
            "vocal_drift_lu",
            "vocal_present_thirds",
        ):
            if vp_track.get(vk) is not None:
                anchors[vk] = vp_track[vk]

    # 4. section_map (-section-map.json)
    sm = loaded.get("section_map")
    if sm and isinstance(sm.get("metrics"), dict):
        sm_metrics = sm["metrics"]
        if sm_metrics.get("duration_s") is not None:
            anchors.setdefault("duration_s", sm_metrics["duration_s"])
            anchors.setdefault("duration", fmt_mmss(sm_metrics["duration_s"]))
        if sm_metrics.get("overall_bpm") is not None:
            anchors.setdefault("bpm", sm_metrics["overall_bpm"])
            if sm_metrics.get("tempo_source"):
                anchors.setdefault("tempo_source", sm_metrics["tempo_source"])
        raw_sections = sm_metrics.get("sections")
        if isinstance(raw_sections, list) and raw_sections:
            compact_sections = []
            for sec in raw_sections:
                if not isinstance(sec, dict):
                    continue
                if sec.get("start_s") is None or sec.get("end_s") is None:
                    continue
                compact_sections.append(
                    {
                        "name": sec.get("name") or sec.get("tag") or "Section",
                        "start_s": sec.get("start_s"),
                        "end_s": sec.get("end_s"),
                        "status": sec.get("status"),
                        "mix_lufs": sec.get("mix_lufs"),
                        "step_lu": sec.get("step_lu"),
                        "vocal_minus_band_lu": sec.get("vocal_minus_band_lu"),
                        "bpm": sec.get("bpm"),
                        "feel": sec.get("feel"),
                        "key": sec.get("key"),
                    }
                )
            if compact_sections:
                anchors["sections"] = compact_sections

    return anchors, sources


def run_local_analyze_audio(audio_path: Path) -> None:
    """Run sibling `analyze_audio.py` via `uv run` so basic anchors exist before listening."""
    sibling = Path(__file__).resolve().parent / "analyze_audio.py"
    if not sibling.is_file():
        fail(f"Cannot run --run-local: sibling script not found at {sibling}")
    uv_bin = shutil.which("uv")
    if not uv_bin:
        fail("Cannot run --run-local: `uv` not found on PATH")
    proc = subprocess.run(
        [uv_bin, "run", str(sibling), str(audio_path)],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        msg = detail[-1] if detail else f"exit code {proc.returncode}"
        fail(f"Local analyze_audio.py failed: {msg}")


_FENCED_RE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)


def extract_package_context(path: Path) -> dict[str, str]:
    """Best-effort extraction of style prompt, exclude styles, and lyrics from a package/songbook doc."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        fail(f"Cannot read package file {path}: {exc.strerror or exc}")

    result: dict[str, str] = {}
    current_heading = ""
    in_fence = False
    fence_lines: list[str] = []

    for line in text.splitlines():
        stripped = line.strip()
        if not in_fence:
            h_match = re.match(r"^#{1,4}\s+(.+)$", stripped)
            if h_match:
                current_heading = h_match.group(1).strip().lower()
                continue
            if stripped.startswith("```"):
                in_fence = True
                fence_lines = []
                continue
        else:
            if stripped.startswith("```"):
                body = "\n".join(fence_lines).strip()
                in_fence = False
                fence_lines = []
                if not body or not current_heading:
                    continue
                if "exclude" in current_heading and "exclude_styles" not in result:
                    result["exclude_styles"] = body
                elif ("style prompt" in current_heading or current_heading == "style") and "wild" not in current_heading:
                    if "style_prompt" not in result:
                        result["style_prompt"] = body
                elif "lyric" in current_heading and "lyrics" not in result:
                    result["lyrics"] = body
            else:
                fence_lines.append(line)

    # Also catch inline `**Style Prompt:** ...` or `**Exclude Styles:** ...`
    if "style_prompt" not in result:
        m = re.search(r"(?im)^\*\*Style(?:\s+Prompt)?:\*\*\s*(.+)$", text)
        if m:
            result["style_prompt"] = m.group(1).strip().strip('"')
    if "exclude_styles" not in result:
        m = re.search(r"(?im)^\*\*Exclude(?:\s+Styles)?:\*\*\s*(.+)$", text)
        if m:
            result["exclude_styles"] = m.group(1).strip().strip('"')
    return result


def extract_lyrics_file(path: Path) -> str:
    """Read lyrics from a plain text file or extract the first lyric-looking fenced block from markdown."""
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        fail(f"Cannot read lyrics file {path}: {exc.strerror or exc}")
    if path.suffix.lower() in (".md", ".markdown"):
        ctx = extract_package_context(path)
        if ctx.get("lyrics"):
            return ctx["lyrics"]
        blocks = _FENCED_RE.findall(text)
        for blk in blocks:
            if "[" in blk and "]" in blk:
                return blk.strip()
        if blocks:
            return blocks[0].strip()
    return text


def format_anchor_block(anchors: dict[str, Any]) -> str:
    """Render deterministic local DSP anchors into a compact prompt block."""
    lines: list[str] = []
    if anchors.get("duration"):
        dur_s = anchors.get("duration_s")
        suffix = f" ({dur_s:.1f} s)" if isinstance(dur_s, (int, float)) else ""
        lines.append(f"- Exact Duration: {anchors['duration']}{suffix}")
    if anchors.get("bpm") is not None:
        src = anchors.get("tempo_source") or "local"
        extras: list[str] = [src]
        if anchors.get("beats_per_bar"):
            extras.append(f"{anchors['beats_per_bar']}/4 grid")
        if anchors.get("librosa_prior_relation") == "double" and anchors.get("bpm_librosa_slow_prior"):
            extras.append(f"halftime candidate ~{anchors['bpm_librosa_slow_prior']} BPM")
        elif anchors.get("tempo_relation") in ("double", "half") and anchors.get("bpm_librosa"):
            extras.append(f"librosa {anchors['bpm_librosa']} ({anchors['tempo_relation']})")
        if anchors.get("entry_bpm") and anchors.get("exit_bpm"):
            extras.append(f"entry {anchors['entry_bpm']} / exit {anchors['exit_bpm']}")
        lines.append(f"- Measured BPM: {anchors['bpm']} ({'; '.join(extras)})")
    if anchors.get("key"):
        conf = anchors.get("key_confidence")
        conf_txt = f" (confidence {conf:.3f})" if isinstance(conf, (int, float)) else ""
        lines.append(f"- Measured Key & Mode: {anchors['key']}{conf_txt}")

    loud_parts: list[str] = []
    if anchors.get("integrated_lufs") is not None:
        loud_parts.append(f"{anchors['integrated_lufs']:.2f} LUFS")
    if anchors.get("lra_lu") is not None:
        loud_parts.append(f"LRA {anchors['lra_lu']:.2f} LU")
    if anchors.get("vocal_minus_band_lu") is not None:
        vp = f"vocals vs. band {anchors['vocal_minus_band_lu']:+.2f} LU"
        if anchors.get("vocal_drift_lu") is not None:
            vp += f" (drift {anchors['vocal_drift_lu']:+.2f} LU)"
        loud_parts.append(vp)
    if loud_parts:
        lines.append(f"- Loudness & Vocal Placement: {'; '.join(loud_parts)}")

    sections = anchors.get("sections")
    if isinstance(sections, list) and sections:
        lines.append("- Section Map (local waveform + lyric alignment):")
        for sec in sections:
            start = fmt_mmss(sec.get("start_s")) or "?"
            end = fmt_mmss(sec.get("end_s")) or "?"
            name = sec.get("name", "Section")
            bits: list[str] = []
            if sec.get("mix_lufs") is not None:
                bits.append(f"{sec['mix_lufs']:.1f} LUFS")
            if sec.get("step_lu") is not None:
                bits.append(f"step {sec['step_lu']:+.1f} LU")
            if sec.get("vocal_minus_band_lu") is not None:
                bits.append(f"vox {sec['vocal_minus_band_lu']:+.1f} LU")
            if sec.get("feel"):
                bits.append(str(sec["feel"]))
            detail = f" — {', '.join(bits)}" if bits else ""
            lines.append(f"  - [{start}–{end}] {name}{detail}")

    return "\n".join(lines)


def build_prompt(
    *,
    audio_path: Path,
    backend: str,
    anchored: bool,
    anchors: dict[str, Any],
    band: str | None = None,
    style_prompt: str | None = None,
    exclude_styles: str | None = None,
    lyrics: str | None = None,
) -> str:
    """Assemble the qualitative listening prompt (anchored or blind)."""
    subject = f"a track from the band {band}" if band else "an AI-generated music track"
    parts: list[str] = []

    if backend == "agy":
        parts.append(
            f"Listen directly to ONLY this audio file using `read_file`: `{audio_path.resolve()}`.\n"
            "Do NOT read any markdown, JSON, YAML, or text files in the workspace — base your listen strictly on the audio file itself"
            + (" and the measured anchors provided below." if anchored and anchors else ".")
        )

    if anchored and anchors:
        dur_hint = anchors.get("duration") or "mm:ss"
        parts.append(
            f"You are doing a qualitative listening pass on {subject} to complement objective DSP measurements. "
            "Listen to the full track carefully before responding.\n\n"
            "MEASURED AUDIO ANCHORS (ground truth from local waveform analysis — use these to keep your clock aligned; "
            "do NOT re-estimate duration, BPM, or key unless you hear a clear modulation or halftime/double-time feel):\n"
            f"{format_anchor_block(anchors)}\n\n"
            "IMPORTANT LISTENING NOTES:\n"
            f"- Anchor every timestamp you report to the Exact Duration above ({dur_hint}).\n"
            "- Focus on what DSP scripts cannot measure: vocal delivery, enunciation or spelling glitches, stutters, "
            "altered/skipped/added words, hidden or quiet tail vocals, instrument timbres, arrangement feel, and how the ending actually behaves.\n"
            "- Distinguish between tempo changes (BPM actually shifts) and dynamic changes (volume/intensity shifts without tempo change). "
            "Do not over-call a quiet drop if the band stays loud under the voice.\n"
            "- Only describe instruments you can clearly identify. Do NOT guess brass, strings, synths, or piano from reverb tails, "
            "ambient swells, or clean electric guitar harmonics — if uncertain in a quiet passage, describe the sound neutrally.\n"
            "- Describe the genre or genres you actually hear without forcing or flattening a fusion.\n\n"
            "Provide your analysis in this exact Markdown format:\n\n"
            "## Sonic Profile\n"
            "- **Intro (first 15 seconds):** [what enters, in what order, timbre]\n"
            "- **Overall Genre Feel:** [single sub-genre or exact blend heard]\n"
            "- **Guitar / Bass / Drums:** [tones, standout playing, rhythm feel vs. measured BPM]\n"
            "- **Vocals & Articulation:** [delivery, grit vs. clean, harmonies/backing, crowding, any mispronounced/altered/stuttered words or quiet/hidden vocal lines with exact timestamps]\n"
            "- **Other Instruments:** [only clearly heard non-core elements; explicitly note if brass/keys/strings are absent]\n\n"
            "## Dynamic Arc & Ending\n"
            "- [0:00-0:xx] — [energy, arrangement shifts, contrast against measured section drops]\n"
            f"- **Ending / Final 15 seconds:** [exact behavior up to {dur_hint} — hard stop, ring-out, surprise hit, fade, tail vocals]\n\n"
            "## Notable Moments & Ear-Catch Anomalies\n"
            "List 3-5 timestamped moments worth checking by ear (glitches, standouts, unexpected timbres):\n"
            "- [timestamp] — [what happens and why it matters]"
        )
    else:
        parts.append(
            f"You are analyzing {subject} completely blind. Listen to the full track carefully before responding.\n\n"
            "IMPORTANT LISTENING NOTES:\n"
            "- Distinguish between tempo changes (BPM actually shifts) and dynamic changes (volume/intensity shifts without tempo change). Report both separately.\n"
            "- Describe the genre or genres you actually hear without assuming a fusion is present. Name one sub-genre if single, or every ingredient if blended.\n"
            "- Only describe instruments you can clearly identify. Do NOT guess brass, strings, synths, or piano from reverb tails, ambient swells, or clean electric guitar harmonics.\n"
            "- For BPM, report your quarter-note tap-along pulse and note any halftime/double-time feel separately.\n\n"
            "Provide your analysis in this exact Markdown format:\n\n"
            "## Technical\n"
            "- **Estimated BPM:** [BPM or range, halftime/double-time feel, stability]\n"
            "- **Estimated Key:** [key/scale — state confidence]\n"
            "- **Time Signature:** [detected]\n"
            "- **Duration:** [mm:ss]\n\n"
            "## Sonic Profile\n"
            "- **Intro (first 15 seconds):** [what enters, in what order, timbre]\n"
            "- **Overall Genre Feel:** [single sub-genre or exact blend heard]\n"
            "- **Guitar / Bass / Drums:** [tones, standout playing, rhythm feel]\n"
            "- **Vocals & Articulation:** [delivery, grit vs. clean, harmonies/backing, any articulation/enunciation glitches or quiet/hidden vocal lines]\n"
            "- **Other Instruments:** [only clearly heard non-core elements; explicitly note if brass/keys/strings are absent]\n\n"
            "## Dynamic Arc & Ending\n"
            "- [0:00-0:xx] — [energy and arrangement shifts]\n"
            "- **Ending / Final 15 seconds:** [hard stop, ring-out, surprise hit, fade, tail vocals]\n\n"
            "## Notable Moments & Ear-Catch Anomalies\n"
            "List 3-5 timestamped moments worth checking by ear:\n"
            "- [timestamp] — [what happens and why it matters]"
        )

    if anchored and lyrics:
        parts.append(
            "## Submitted Lyrics (for articulation / altered-word / skipped-line check)\n"
            "Flag any mispronounced, stuttered, altered, skipped, or added words you hear compared to these lyrics:\n"
            f"```\n{lyrics}\n```"
        )

    if anchored and (style_prompt or exclude_styles):
        sp_block = [
            "## Style Prompt Accuracy",
            "Compare what you hear against the generation prompt below (clearly present, missing/weak, notable unrequested elements):",
        ]
        if style_prompt:
            sp_block.append(f'Style prompt used: "{style_prompt}"')
        if exclude_styles:
            sp_block.append(f'Exclude styles requested: "{exclude_styles}"')
        parts.append("\n".join(sp_block))

    return "\n\n".join(parts)


def parse_markdown_sections(text: str) -> dict[str, str]:
    """Split a Markdown response by level-2 headings (`## Heading`) into a dict."""
    sections: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if current_key is not None:
                sections[current_key] = "\n".join(buf).strip()
            current_key = m.group(1).strip()
            buf = []
        elif current_key is not None:
            buf.append(line)
    if current_key is not None:
        sections[current_key] = "\n".join(buf).strip()
    return sections


def resolve_backend(requested: str, emit_prompt: bool, agy_bin: str | None = None) -> tuple[str, str]:
    """Choose backend (`agy`, `api`, `manual`) and explain why.

    Returns `(backend_name, reason)`.
    """
    if emit_prompt or requested == "manual":
        return "manual", "manual prompt bundle requested"

    choice = requested
    if choice == "auto":
        env_pref = os.environ.get("SUNO_GEMINI_BACKEND", "").strip().lower()
        if env_pref in ("agy", "api", "manual"):
            choice = env_pref

    if choice == "agy":
        found = agy_bin or shutil.which("agy")
        if not found:
            fail(
                "Backend `agy` selected, but `agy` was not found on PATH. "
                "Install Antigravity CLI, pass --agy-bin, switch to --backend api (with GEMINI_API_KEY), "
                "or run with --emit-prompt / --backend manual."
            )
        return "agy", "explicit/env preference"

    if choice == "api":
        if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
            fail(
                "Backend `api` selected, but neither GEMINI_API_KEY nor GOOGLE_API_KEY is set. "
                "Export GEMINI_API_KEY, switch to --backend agy (subscription tokens), "
                "or run with --emit-prompt / --backend manual."
            )
        return "api", "explicit/env preference"

    if choice == "manual":
        return "manual", "env SUNO_GEMINI_BACKEND=manual"

    # auto resolution: prefer agy (subscription tokens) -> api (key) -> actionable error
    if agy_bin or shutil.which("agy"):
        return "agy", "auto (agy on PATH; uses subscription quota)"
    if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
        return "api", "auto (GEMINI_API_KEY/GOOGLE_API_KEY set)"

    fail(
        "No Gemini backend available in auto mode: `agy` is not on PATH and GEMINI_API_KEY is not set. "
        "Install/sign into `agy` (subscription tokens), export GEMINI_API_KEY (`--backend api`), "
        "or pass `--emit-prompt` / `--backend manual` to paste the anchored prompt into Google AI Studio manually."
    )
    raise AssertionError("unreachable")


def run_agy_backend(
    *,
    audio_path: Path,
    prompt: str,
    model: str | None,
    effort: str | None,
    timeout: int,
    agy_bin: str | None = None,
) -> dict[str, Any]:
    """Run qualitative listening through `agy -p --output-format json --mode plan`."""
    exe = agy_bin or shutil.which("agy")
    if not exe:
        fail("`agy` binary not found on PATH")

    effective_model = model or os.environ.get("SUNO_AGY_MODEL", "").strip() or None
    cmd = [
        exe,
        "-p",
        prompt,
        "--output-format",
        "json",
        "--mode",
        "plan",
        "--disable-slash-commands",
        "--add-dir",
        str(audio_path.resolve().parent),
        "--print-timeout",
        f"{timeout}s",
    ]
    if effective_model:
        cmd.extend(["--model", effective_model])
    if effort and effort != "default":
        cmd.extend(["--effort", effort])

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout + 30,
        )
    except subprocess.TimeoutExpired:
        fail(f"agy timed out after {timeout}s")
    except OSError as exc:
        fail(f"Failed to launch agy ({exe}): {exc.strerror or exc}")

    elapsed = round(time.monotonic() - t0, 2)
    raw_out = (proc.stdout or "").strip()
    raw_err = (proc.stderr or "").strip()

    envelope: dict[str, Any] | None = None
    if raw_out:
        try:
            envelope = json.loads(raw_out)
        except json.JSONDecodeError:
            # Occasionally diagnostics precede the final JSON line; try the last non-empty line.
            for line in reversed(raw_out.splitlines()):
                line = line.strip()
                if line.startswith("{") and line.endswith("}"):
                    try:
                        envelope = json.loads(line)
                        break
                    except json.JSONDecodeError:
                        continue

    if proc.returncode != 0:
        err_msg = (
            (envelope.get("error") if isinstance(envelope, dict) else None)
            or raw_err
            or raw_out
            or f"exit code {proc.returncode}"
        )
        fail(f"agy failed: {err_msg.splitlines()[0]}")

    if not isinstance(envelope, dict):
        fail("agy returned non-JSON output in --output-format json mode")

    if envelope.get("status") != "SUCCESS":
        err_msg = envelope.get("error") or f"status={envelope.get('status')}"
        fail(f"agy returned non-success status: {err_msg}")

    response_text = (envelope.get("response") or "").strip()
    if not response_text:
        fail("agy succeeded but returned an empty response")

    return {
        "backend": "agy",
        "model": effective_model or "agy-default",
        "effort": effort,
        "response": response_text,
        "duration_seconds": envelope.get("duration_seconds", elapsed),
        "conversation_id": envelope.get("conversation_id"),
        "usage": envelope.get("usage"),
    }


def _http_json(
    url: str,
    *,
    method: str = "POST",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> tuple[dict[str, Any], dict[str, str]]:
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            data = json.loads(raw) if raw.strip() else {}
            return data, resp_headers
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        fail(f"Gemini API HTTP {exc.code}: {err_body}")
    except urllib.error.URLError as exc:
        fail(f"Gemini API network error: {exc.reason}")
    except json.JSONDecodeError as exc:
        fail(f"Gemini API returned invalid JSON: {exc}")
    raise AssertionError("unreachable")


def _upload_file_gemini_api(
    audio_path: Path,
    mime_type: str,
    api_key: str,
    api_base: str,
    timeout: int,
) -> tuple[str, str]:
    """Upload audio via Gemini Files API resumable protocol; return `(file_uri, file_name)`."""
    audio_bytes = audio_path.read_bytes()
    init_url = f"{api_base}/upload/v1beta/files"
    init_meta = json.dumps({"file": {"display_name": audio_path.name}}).encode("utf-8")
    _, resp_headers = _http_json(
        init_url,
        method="POST",
        headers={
            "x-goog-api-key": api_key,
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(len(audio_bytes)),
            "X-Goog-Upload-Header-Content-Type": mime_type,
            "Content-Type": "application/json",
        },
        body=init_meta,
        timeout=timeout,
    )
    upload_url = resp_headers.get("x-goog-upload-url")
    if not upload_url:
        fail("Gemini Files API did not return an x-goog-upload-url header")

    data, _ = _http_json(
        upload_url,
        method="POST",
        headers={
            "Content-Length": str(len(audio_bytes)),
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        },
        body=audio_bytes,
        timeout=timeout,
    )
    file_obj = data.get("file") if isinstance(data, dict) else None
    if not isinstance(file_obj, dict) or not file_obj.get("uri"):
        fail("Gemini Files API upload response missing file.uri")
    return str(file_obj["uri"]), str(file_obj.get("name", ""))


def _delete_file_gemini_api(file_name: str, api_key: str, api_base: str) -> None:
    if not file_name:
        return
    url = f"{api_base}/v1beta/{file_name}"
    req = urllib.request.Request(url, headers={"x-goog-api-key": api_key}, method="DELETE")
    try:
        with urllib.request.urlopen(req, timeout=30):
            pass
    except Exception:
        # Cleanup is best-effort; Files API auto-deletes after 48h anyway.
        pass


NO_MODEL_HINT = ("pass --model <id> or set SUNO_GEMINI_MODEL; the ids are listed at "
                 "GET <api-base>/v1beta/models with your key, or in Google AI Studio")


def pick_api_model(models: list[dict[str, Any]]) -> str | None:
    """The newest stable Pro model that supports generateContent, as a bare id; None when there is none."""
    best: tuple[tuple[int, ...], str] | None = None
    for m in models:
        if not isinstance(m, dict) or "generateContent" not in (m.get("supportedGenerationMethods") or []):
            continue
        name = str(m.get("name", ""))
        match = STABLE_PRO_MODEL.match(name)
        if not match:
            continue
        version = tuple(int(x) for x in match.group(1).split("."))
        if best is None or version > best[0]:
            best = (version, name.removeprefix("models/"))
    return best[1] if best else None


def discover_api_model(api_key: str, api_base: str, timeout: int) -> str:
    """Ask the Gemini API's model list for the model to use; exit 1 with a reason when it can't."""
    models: list[dict[str, Any]] = []
    page_token = ""
    for _ in range(20):  # the list is paged; 20 pages is far past its length
        query = "?pageSize=1000" + (f"&pageToken={urllib.parse.quote(page_token)}" if page_token else "")
        req = urllib.request.Request(f"{api_base}/v1beta/models{query}", headers={"x-goog-api-key": api_key})
        try:
            with urllib.request.urlopen(req, timeout=min(timeout, 60)) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace") or "{}")
        except urllib.error.HTTPError as exc:
            fail(f"Could not list Gemini models (HTTP {exc.code}); {NO_MODEL_HINT}")
        except (urllib.error.URLError, TimeoutError) as exc:
            fail(f"Could not list Gemini models ({getattr(exc, 'reason', exc)}); {NO_MODEL_HINT}")
        except json.JSONDecodeError:
            fail(f"The Gemini model list was not JSON; {NO_MODEL_HINT}")
        models.extend(data.get("models") or [])
        page_token = data.get("nextPageToken") or ""
        if not page_token:
            break
    chosen = pick_api_model(models)
    if not chosen:
        fail(f"The Gemini model list offers no stable Pro model that takes audio prompts; {NO_MODEL_HINT}")
    return chosen


def run_api_backend(
    *,
    audio_path: Path,
    prompt: str,
    model: str | None,
    effort: str | None,
    temperature: float,
    timeout: int,
    api_base: str = DEFAULT_API_BASE,
) -> dict[str, Any]:
    """Run qualitative listening via Gemini Developer REST API (`v1beta/models/*:generateContent`)."""
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        fail("Neither GEMINI_API_KEY nor GOOGLE_API_KEY is set for --backend api")

    effective_model = (model or os.environ.get("SUNO_GEMINI_MODEL", "").strip()
                       or discover_api_model(api_key, api_base, timeout))
    mime_type = audio_mime_type(audio_path)
    file_size = audio_path.stat().st_size

    uploaded_name: str | None = None
    t0 = time.monotonic()
    try:
        if file_size <= INLINE_MAX_BYTES:
            b64 = base64.b64encode(audio_path.read_bytes()).decode("ascii")
            audio_part: dict[str, Any] = {"inlineData": {"mimeType": mime_type, "data": b64}}
            transport = "inline"
        else:
            uri, uploaded_name = _upload_file_gemini_api(audio_path, mime_type, api_key, api_base, timeout)
            audio_part = {"fileData": {"mimeType": mime_type, "fileUri": uri}}
            transport = "files-api"

        gen_cfg: dict[str, Any] = {"temperature": temperature}
        if effort and effort not in ("default", "none"):
            level_map = {
                "low": "LOW",
                "medium": "MEDIUM",
                "high": "HIGH",
                "xhigh": "HIGH",
                "max": "HIGH",
            }
            mapped = level_map.get(effort.lower())
            if mapped:
                gen_cfg["thinkingConfig"] = {"thinkingLevel": mapped}

        payload = {
            "contents": [{"parts": [audio_part, {"text": prompt}]}],
            "generationConfig": gen_cfg,
        }
        encoded_model = urllib.parse.quote(effective_model, safe="")
        url = f"{api_base}/v1beta/models/{encoded_model}:generateContent"
        data, _ = _http_json(
            url,
            method="POST",
            headers={
                "x-goog-api-key": api_key,
                "Content-Type": "application/json",
            },
            body=json.dumps(payload).encode("utf-8"),
            timeout=timeout,
        )
    finally:
        if uploaded_name:
            _delete_file_gemini_api(uploaded_name, api_key, api_base)

    elapsed = round(time.monotonic() - t0, 2)
    candidates = data.get("candidates") if isinstance(data, dict) else None
    if not isinstance(candidates, list) or not candidates:
        fail("Gemini API returned no candidates")

    parts = candidates[0].get("content", {}).get("parts", [])
    text_chunks = [
        p.get("text", "")
        for p in parts
        if isinstance(p, dict) and isinstance(p.get("text"), str) and not p.get("thought")
    ]
    response_text = "\n".join(c for c in text_chunks if c.strip()).strip()
    if not response_text:
        fail("Gemini API returned an empty response")

    return {
        "backend": "api",
        "model": effective_model,
        "effort": effort,
        "temperature": temperature,
        "transport": transport,
        "response": response_text,
        "duration_seconds": elapsed,
        "usage": data.get("usageMetadata"),
    }


def format_text_report(envelope: dict[str, Any]) -> str:
    """Render a clean human-readable Markdown report from the JSON envelope."""
    m = envelope["metrics"]
    header = [
        f"# Gemini Qualitative Listen — {m['file']}",
        f"- **Backend:** `{m['backend']}` · **Model:** `{m.get('model')}` · **Anchored:** `{'yes' if m['anchored'] else 'no (blind)'}`",
    ]
    if m.get("anchor_sources"):
        header.append(f"- **Local Anchor Sources:** {', '.join(m['anchor_sources'])}")
    if m.get("duration_seconds") is not None:
        header.append(f"- **Elapsed:** {m['duration_seconds']} s")
    header.append("")
    header.append(m.get("response", ""))
    return "\n".join(header)


def format_manual_output(
    *,
    audio_path: Path,
    prompt: str,
    anchored: bool,
    anchor_sources: list[str],
    fmt: str,
) -> str:
    """Format `--backend manual` / `--emit-prompt` output for JSON or text."""
    if fmt == "json":
        return json.dumps(
            {
                "script": SCRIPT_NAME,
                "version": VERSION,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "pass",
                "metrics": {
                    "file": audio_path.name,
                    "audio_path": str(audio_path.resolve()),
                    "backend": "manual",
                    "anchored": anchored,
                    "anchor_sources": anchor_sources,
                    "prompt_version": PROMPT_VERSION,
                    "prompt": prompt,
                    "follow_up_prompt": FOLLOW_UP_PROMPT,
                },
                "findings": [],
                "summary": f"Emitted {'anchored' if anchored else 'blind'} prompt bundle for {audio_path.name} (manual mode).",
            },
            indent=2,
        )

    lines = [
        f"# Manual Gemini Listening Bundle — {audio_path.name}",
        f"- **Audio file to upload/attach:** `{audio_path.resolve()}`",
        f"- **Mode:** {'Anchored (' + ', '.join(anchor_sources) + ')' if anchored and anchor_sources else ('Anchored (no local archives found — run analyze_audio.py first or pass --run-local)' if anchored else 'Blind')}",
        "- **Recommended setup:** High-thinking Pro/reasoning Gemini model (Google AI Studio or Gemini web), temperature ~0.5 when configurable, search/grounding off, fresh context.",
        "",
        "---",
        "",
        prompt,
        "",
        "---",
        "",
        "## Follow-up (send in the same conversation for deeper detail on mood, dynamics, bass and stereo)",
        "",
        FOLLOW_UP_PROMPT,
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Model-agnostic Gemini qualitative audio listener anchored to local DSP measurements.",
    )
    p.add_argument("audio", help="Path to the audio file (.mp3, .wav, .flac, .ogg, .m4a, .aac)")
    p.add_argument(
        "--backend",
        choices=("auto", "agy", "api", "manual"),
        default="auto",
        help="Execution backend (default: auto -> SUNO_GEMINI_BACKEND -> agy -> api). Use `manual` or `--emit-prompt` for zero-key prompt output.",
    )
    p.add_argument(
        "--emit-prompt",
        action="store_true",
        help="Shorthand for `--backend manual`: build and print the ready-to-paste prompt without calling agy or the API.",
    )
    p.add_argument(
        "--model",
        default=None,
        help=("Model id for the chosen backend (overrides SUNO_AGY_MODEL / SUNO_GEMINI_MODEL). Without one, "
              "agy uses its default (`agy models` lists ids) and api picks the newest stable Pro model "
              "from the API's model list."),
    )
    p.add_argument(
        "--effort",
        choices=("none", "low", "medium", "high", "xhigh", "max", "default"),
        default=DEFAULT_EFFORT,
        help=f"Reasoning / thinking effort (default: {DEFAULT_EFFORT}).",
    )
    p.add_argument(
        "--temperature",
        type=float,
        default=DEFAULT_TEMPERATURE,
        help=f"Sampling temperature for `--backend api` (default: {DEFAULT_TEMPERATURE}).",
    )
    p.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"Timeout in seconds for backend call (default: {DEFAULT_TIMEOUT_SECONDS}).",
    )
    p.add_argument("--agy-bin", default=None, help="Explicit path to the `agy` executable.")
    p.add_argument("--band", default=None, help="Optional band name for prompt framing.")
    p.add_argument("--package", default=None, help="Optional songbook or workshop package .md to extract style prompt, excludes, and lyrics.")
    p.add_argument("--lyrics", default=None, help="Optional lyrics file (plain text or markdown) for articulation checking.")
    p.add_argument("--style-prompt", default=None, help="Optional style prompt text for Style Prompt Accuracy.")
    p.add_argument("--exclude-styles", default=None, help="Optional Exclude Styles text.")
    p.add_argument("--blind", action="store_true", help="Omit all local DSP anchors, lyrics, and style prompt for a 100%% blind listen.")
    p.add_argument(
        "--run-local",
        action="store_true",
        help="If no local summary archive exists yet, run `analyze_audio.py` first so duration/BPM/key/LUFS anchors are populated.",
    )
    p.add_argument("--format", choices=("json", "text"), default="json", help="Output format (default: json).")
    p.add_argument("-o", "--output", default=None, help="Write output to this path instead of stdout.")
    p.add_argument(
        "--archive",
        nargs="?",
        const="",
        default="",
        help="Archive JSON output path (default: canonical docs/audio-analysis/songs/... path).",
    )
    p.add_argument("--no-archive", action="store_true", help="Do not write the JSON archive under docs/audio-analysis/.")
    p.add_argument("--archive-dir", default=None, help="Custom project root for reading/writing JSON archives.")
    return p


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    audio_path = Path(args.audio)
    if not audio_path.is_file():
        fail(f"Audio file not found: {args.audio}")
    if audio_path.suffix.lower() not in AUDIO_EXTS:
        fail(f"Unsupported audio extension `{audio_path.suffix}` (supported: {', '.join(AUDIO_EXTS)})")

    backend, backend_reason = resolve_backend(args.backend, args.emit_prompt, agy_bin=args.agy_bin)
    project_root = args.archive_dir or find_project_root(str(audio_path))

    anchored = not args.blind
    anchors: dict[str, Any] = {}
    anchor_sources: list[str] = []
    if anchored:
        anchors, anchor_sources = load_local_anchors(audio_path, project_root)
        if args.run_local and "summary" not in anchor_sources:
            run_local_analyze_audio(audio_path)
            anchors, anchor_sources = load_local_anchors(audio_path, project_root)

    style_prompt = args.style_prompt
    exclude_styles = args.exclude_styles
    lyrics_text: str | None = None
    if anchored:
        if args.package:
            pkg = extract_package_context(Path(args.package))
            style_prompt = style_prompt or pkg.get("style_prompt")
            exclude_styles = exclude_styles or pkg.get("exclude_styles")
            lyrics_text = pkg.get("lyrics")
        if args.lyrics:
            lyrics_text = extract_lyrics_file(Path(args.lyrics))

    prompt = build_prompt(
        audio_path=audio_path,
        backend=backend,
        anchored=anchored,
        anchors=anchors,
        band=args.band,
        style_prompt=style_prompt,
        exclude_styles=exclude_styles,
        lyrics=lyrics_text,
    )

    if backend == "manual":
        out = format_manual_output(
            audio_path=audio_path,
            prompt=prompt,
            anchored=anchored,
            anchor_sources=anchor_sources,
            fmt=args.format,
        )
        write_output(out, args.output)
        return

    if backend == "agy":
        result = run_agy_backend(
            audio_path=audio_path,
            prompt=prompt,
            model=args.model,
            effort=args.effort,
            timeout=args.timeout,
            agy_bin=args.agy_bin,
        )
    else:
        result = run_api_backend(
            audio_path=audio_path,
            prompt=prompt,
            model=args.model,
            effort=args.effort,
            temperature=args.temperature,
            timeout=args.timeout,
        )

    parsed_sections = parse_markdown_sections(result["response"])
    findings: list[dict[str, str]] = []
    if anchored and not anchor_sources:
        findings.append(
            {
                "severity": "info",
                "code": "NO_LOCAL_ANCHORS",
                "message": "No archived local DSP measurements found for this track; run analyze_audio.py (or pass --run-local) to prevent blind clock drift and major-key bias.",
            }
        )

    envelope: dict[str, Any] = {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "pass",
        "metrics": {
            "file": audio_path.name,
            "backend": result["backend"],
            "backend_reason": backend_reason,
            "model": result.get("model"),
            "effort": result.get("effort"),
            "anchored": anchored and bool(anchor_sources),
            "anchor_mode": "blind" if args.blind else ("anchored" if anchor_sources else "unanchored-no-archive"),
            "anchor_sources": anchor_sources,
            "anchors": anchors if anchored else {},
            "prompt_version": PROMPT_VERSION,
            "duration_seconds": result.get("duration_seconds"),
            "conversation_id": result.get("conversation_id"),
            "usage": result.get("usage"),
            "sections": parsed_sections,
            "response": result["response"],
        },
        "findings": findings,
        "summary": (
            f"Qualitative listen via {result['backend']} ({result.get('model')}) on {audio_path.name}: "
            f"{'anchored (' + ', '.join(anchor_sources) + ')' if anchored and anchor_sources else ('blind' if args.blind else 'unanchored')}."
        ),
    }

    archive_target = None
    if not args.no_archive:
        cat, ident = input_archive_identifier(str(audio_path), "gemini-listen")
        archive_target = resolve_archive_arg(cat, ident, args.archive, project_root=project_root)

    if args.format == "text":
        write_output(format_text_report(envelope), args.output)
    else:
        write_output(json.dumps(envelope, indent=2), args.output)

    if archive_target:
        write_archive(archive_target, envelope)


if __name__ == "__main__":
    main()
