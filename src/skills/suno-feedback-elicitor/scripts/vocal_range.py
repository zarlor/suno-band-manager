#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"  # librosa>=1.1 requires Python 3.13
# dependencies = ["demucs>=4.0.1", "torch>=2.7", "librosa>=1.1", "numpy>=2.3", "swift-f0>=0.3", "torchcrepe>=0.0.24"]
# ///
"""Vocal range — how low and high the singing goes, and where it stops being sung.

Demucs (htdemucs) separates the vocal stem, then two unrelated pitch trackers
read it: SwiftF0 and CREPE. A note counts only where both land within half a
semitone of each other, so one tracker's octave slip never sets the range.

Per track:
- `low` / `middle` / `high`: the 5th, 50th and 95th percentile of the sung
  pitch, by time. The range the singer lives in, not the extremes.
- `lowest_held` / `highest_held`: the extremes held for at least 0.2 s.
- `highest_passages`: the places to listen when the question is "too high?".
- `unpitched`: stretches where the vocal stem sounds and neither tracker finds
  a note. Whispering, speech, breath, a growl or a reverb tail all read this way.
- `trackers`: how often the two agree, and how often they are an octave apart.
  `reliability` is `good` from 95% agreement, `fair` from 90%, else `poor`.

Distortion guitar left in the stem, screams and stacked voices can still fool
both trackers at once, so on a dense mix the highest notes are places to listen.

`--above A4` adds every passage at or above a note. `--sections` takes a
section_map.py JSON and gives the range of each section.

Optional and heavy: PyTorch, the htdemucs weights (~80 MB) and the CREPE weights,
downloaded on first use. It uses a CUDA GPU when there is one, one track at a
time, and waits for any other heavy audio script to finish.

Usage:
    uv run vocal_range.py <audio-file-or-directory> [options]

    uv run vocal_range.py "docs/audio/my-band/Song.mp3" --format text
    uv run vocal_range.py "docs/audio/my-band/Song.mp3" --above A4 \
        --sections docs/audio-analysis/songs/my-band/song-section-map.json

Writes: the JSON archive (default ON) under the project that holds the audio,
or under the working directory when there is none. Nothing is archived when
every file failed.

Exit codes:
  0 = success (status pass, or partial when some files failed)
  1 = usage error, no audio found, a model could not load, every file failed
      (status fail), or an -o file that could not be written. The reason is the
      JSON failure object on stdout and one line on stderr.
  2 = missing dependencies
"""

import argparse
import json
import math
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from audio_deps import require_modules
from gpu_turn import heavy_turn
from json_archiver import find_project_root, input_archive_identifier, resolve_archive_arg, write_archive
from vocal_placement import GPU_SHIFTS, MODEL_NAME, collect_inputs, rel_label, resolve_device, separate

SCRIPT_NAME = "vocal-range"
VERSION = "1.0.0"
INSTALL_CMD = f"uv run {Path(__file__).resolve()}  (provisions every dependency from the PEP 723 header)"
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
SR = 16000
HOP = 256  # both trackers: 16 ms frames
FRAME_S = HOP / SR
FMIN, FMAX = 50.0, 1100.0  # C2-ish to C6: past any sung note this is measuring noise
SOUNDING_DB = 25.0  # below the stem's loud level by more than this is a tail or bleed
CONFIDENT = 0.5
AGREE_ST = 0.5
MAX_STEP_ST = 1.5  # a jump between 16 ms frames wider than this is a tracker slip
MIN_RUN_S = 0.1
HELD_S = 0.2
UNPITCHED_S = 1.0
JOIN_S = 0.3  # passages closer than this read as one
TOP_PASSAGES = 5


def fail(message):
    """Exit 1 with the JSON failure object on stdout and the reason on stderr.

    Usage errors come here too: exit 2 is kept for missing dependencies, which is
    how the skill's prompts read it.
    """
    print(json.dumps({"script": SCRIPT_NAME, "status": "fail", "error": message}))
    print(message, file=sys.stderr)
    sys.exit(1)


def write_output(text, path):
    """Print the report, or write it to -o (creating its folder); an unwritable path fails with a reason."""
    if not path:
        print(text)
        return
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text + "\n", encoding="utf-8")
    except OSError as exc:
        fail(f"Cannot write {path}: {exc.strerror or exc}; nothing archived")


def note_name(midi):
    n = int(round(midi))
    return f"{NOTE_NAMES[n % 12]}{n // 12 - 1}"


def parse_note(text):
    """'A4', 'Bb3', 'F#4' -> MIDI number; ValueError when it isn't a note with an octave."""
    m = re.fullmatch(r"([A-Ga-g])([#b♯♭]?)(-?\d)", text.strip())
    if not m:
        raise ValueError(f"not a note with an octave (A4, Bb3, F#4): {text}")
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[m[1].upper()]
    return step + {"": 0, "#": 1, "♯": 1, "b": -1, "♭": -1}[m[2]] + 12 * (int(m[3]) + 1)


def runs(mask, min_frames=1, join_frames=0):
    """[start, end) frame spans where mask holds, gaps up to join_frames bridged, short ones dropped."""
    spans, start = [], None
    for i, on in enumerate([*mask, False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            if spans and start - spans[-1][1] <= join_frames:
                spans[-1][1] = i
            else:
                spans.append([start, i])
            start = None
    return [(a, b) for a, b in spans if b - a >= min_frames]


def _sec(frame):
    return round(frame * FRAME_S, 1)


def confirm_pitch(hz_a, conf_a, hz_b, conf_b, level_db):
    """The frames both trackers read as the same sung note, and how the two compare.

    Returns (midi per frame, confirmed mask, sounding mask, neither-pitched mask, tracker stats).
    """
    import numpy as np

    n = min(map(len, (hz_a, conf_a, hz_b, conf_b, level_db)))
    a, ca, b, cb, db = (np.asarray(x[:n], dtype=float) for x in (hz_a, conf_a, hz_b, conf_b, level_db))
    if not n:
        empty = np.zeros(0, dtype=bool)
        return np.zeros(0), empty, empty, empty, {"compared_s": 0.0, "agree": None, "octave_apart": None}
    midi_a = 69 + 12 * np.log2(np.maximum(a, 1.0) / 440)
    midi_b = 69 + 12 * np.log2(np.maximum(b, 1.0) / 440)
    sounding = (db > np.percentile(db, 95) - SOUNDING_DB) & (db > -70)
    voiced_a = sounding & (ca >= CONFIDENT) & (a >= FMIN) & (a <= FMAX)
    both = voiced_a & (cb >= CONFIDENT)
    apart = np.abs(midi_a - midi_b)
    same = both & (apart < AGREE_ST)
    steady = same & (np.abs(np.diff(midi_a, prepend=midi_a[0])) < MAX_STEP_ST)
    confirmed = np.zeros(n, dtype=bool)
    for s, e in runs(steady, math.ceil(MIN_RUN_S / FRAME_S)):
        confirmed[s:e] = True
    total = int(both.sum())
    stats = {
        "compared_s": round(total * FRAME_S, 1),
        "agree": round(float(same.sum()) / total, 3) if total else None,
        "octave_apart": round(float((both & (np.abs(apart - 12) < 1)).sum()) / total, 3) if total else None,
    }
    return midi_a, confirmed, sounding, sounding & (ca < CONFIDENT) & (cb < CONFIDENT), stats


def reliability(agree):
    if agree is None:
        return "none"
    return "good" if agree >= 0.95 else "fair" if agree >= 0.90 else "poor"


def range_of(midi, mask):
    """Low / middle / high of the masked frames, or None when too little is sung to say."""
    import numpy as np

    if mask.sum() * FRAME_S < 1.0:
        return None
    low, mid, high = np.percentile(midi[mask], [5, 50, 95])
    return {"low": note_name(low), "middle": note_name(mid), "high": note_name(high),
            "sung_s": round(float(mask.sum()) * FRAME_S, 1)}


def held_extreme(midi, mask, highest):
    """The highest (or lowest) note held HELD_S inside a semitone: {note, at_s}."""
    import numpy as np

    width = math.ceil(HELD_S / FRAME_S)
    best = None
    for s, e in runs(mask, width):
        windows = np.lib.stride_tricks.sliding_window_view(midi[s:e], width)
        steady = np.ptp(windows, axis=1) <= 1.0
        if not steady.any():
            continue
        level = np.where(steady, np.median(windows, axis=1), -np.inf if highest else np.inf)
        i = int(level.argmax() if highest else level.argmin())
        if best is None or (level[i] > best[0] if highest else level[i] < best[0]):
            best = (float(level[i]), s + i)
    return None if best is None else {"note": note_name(best[0]), "at_s": _sec(best[1])}


def passages(midi, mask, floor):
    """Spans at or above a MIDI note, each with its peak."""
    import numpy as np

    join = int(JOIN_S / FRAME_S)
    out = []
    for s, e in runs(mask & (midi >= floor - 0.5), 1, join):
        inside = mask[s:e] & (midi[s:e] >= floor - 0.5)
        held = float(inside.sum()) * FRAME_S
        if held >= MIN_RUN_S:
            out.append({"start_s": _sec(s), "end_s": _sec(e), "peak": note_name(np.max(midi[s:e][inside])),
                        "sung_s": round(held, 1)})
    return out


def summarize(midi, confirmed, sounding, unpitched, stats, above=None, sections=None):
    """The per-track report from the confirmed frames."""
    import numpy as np

    overall = range_of(midi, confirmed)
    sound_s = float(sounding.sum()) * FRAME_S
    spans = [{"start_s": _sec(s), "end_s": _sec(e)}
             for s, e in runs(unpitched, math.ceil(UNPITCHED_S / FRAME_S), int(0.15 / FRAME_S))]
    out = {
        "range": overall,
        "lowest_held": held_extreme(midi, confirmed, False),
        "highest_held": held_extreme(midi, confirmed, True),
        "highest_passages": [],
        "unpitched": {"share": round(float(unpitched.sum()) * FRAME_S / sound_s, 3) if sound_s else None,
                      "spans": spans},
        "trackers": {**stats, "reliability": reliability(stats["agree"])},
    }
    if overall:
        top = passages(midi, confirmed, float(np.percentile(midi[confirmed], 95)))
        top.sort(key=lambda p: (-parse_note(p["peak"]), -p["sung_s"]))
        out["highest_passages"] = sorted(top[:TOP_PASSAGES], key=lambda p: p["start_s"])
    if above is not None:
        found = passages(midi, confirmed, above)
        out["above"] = {"note": note_name(above), "sung_s": round(sum(p["sung_s"] for p in found), 1),
                        "passages": found}
    if sections is not None:
        t = np.arange(len(midi)) * FRAME_S
        out["sections"] = [{"name": s["name"], "start_s": s["start_s"], "end_s": s["end_s"],
                            "range": range_of(midi, confirmed & (t >= s["start_s"]) & (t < s["end_s"]))}
                           for s in sections]
    return out


def load_sections(path):
    """[{name, start_s, end_s}] from a section_map.py JSON; ValueError when it holds none."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read the section map {path}: {exc}") from exc
    found = [{"name": s.get("name") or s.get("tag") or "?", "start_s": s["start_s"], "end_s": s["end_s"]}
             for s in (data.get("metrics") or {}).get("sections") or []
             if s.get("start_s") is not None and s.get("end_s") is not None]
    if not found:
        raise ValueError(f"no timed sections in {path}")
    return found


def track_pitch(vocal_16k, swift, device):
    """Both trackers on the mono 16 kHz vocal: (hz, confidence) from SwiftF0, then from CREPE."""
    import numpy as np
    import torch
    import torchcrepe

    first = swift.detect(vocal_16k, SR)
    on_gpu = str(device).startswith("cuda")
    with torch.no_grad():
        hz, conf = torchcrepe.predict(torch.tensor(vocal_16k, dtype=torch.float32)[None], SR, HOP, FMIN, FMAX,
                                      "full" if on_gpu else "tiny", batch_size=512, device=device,
                                      return_periodicity=True)
    return (np.asarray(first.pitch_hz), np.asarray(first.confidence), hz[0].cpu().numpy(), conf[0].cpu().numpy())


def analyze_file(path, model, swift, device, shifts, seed=0, above=None, sections=None):
    import librosa
    import numpy as np

    y, _ = librosa.load(path, sr=model.samplerate, mono=False)
    if y.ndim == 1:
        y = np.stack([y, y])
    y = y[: model.audio_channels]
    vocal = separate(model, y, device, shifts, seed)["vocals"].mean(axis=0)
    if str(device).startswith("cuda"):
        import torch

        torch.cuda.empty_cache()  # hand Demucs' working memory back before CREPE loads
    vocal = librosa.resample(vocal, orig_sr=model.samplerate, target_sr=SR)
    level = librosa.amplitude_to_db(librosa.feature.rms(y=vocal, frame_length=1024, hop_length=HOP)[0], ref=1.0,
                                    amin=1e-6, top_db=None)
    return {"duration_s": round(y.shape[1] / model.samplerate, 1),
            **summarize(*confirm_pitch(*track_pitch(vocal, swift, device), level), above, sections)}


def clock(seconds):
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


def _range_text(r):
    return "too little singing to say" if not r else f"{r['low']} to {r['high']}, middle {r['middle']}"


def format_text(results):
    lines = []
    for r in results:
        if lines:
            lines.append("")
        lines.append(r["file"])
        if "error" in r:
            lines.append(f"  ERROR: {r['error']}")
            continue
        lines.append(f"  Range: {_range_text(r['range'])}")
        for label, key in (("Highest held", "highest_held"), ("Lowest held", "lowest_held")):
            if r[key]:
                lines.append(f"  {label}: {r[key]['note']} at {clock(r[key]['at_s'])}")
        if r["highest_passages"]:
            lines.append("  Highest passages: " + ", ".join(
                f"{clock(p['start_s'])} ({p['peak']})" for p in r["highest_passages"]))
        if r.get("above"):
            a = r["above"]
            lines.append(f"  At or above {a['note']}: {a['sung_s']} s" + (
                " at " + ", ".join(clock(p["start_s"]) for p in a["passages"]) if a["passages"] else ""))
        if r["unpitched"]["spans"]:
            lines.append("  Sounding with no note (whisper, speech, breath, growl or tail): " + ", ".join(
                f"{clock(s['start_s'])}-{clock(s['end_s'])}" for s in r["unpitched"]["spans"]))
        t = r["trackers"]
        if t["agree"] is None:
            lines.append("  Trackers: no singing to compare")
        else:
            lines.append(f"  Trackers agree on {t['agree']:.0%} ({t['reliability']}); "
                         f"an octave apart on {t['octave_apart']:.0%}")
        lines.extend(f"    {clock(s['start_s'])} {s['name']}: {_range_text(s['range'])}" for s in r.get("sections", []))
    return "\n".join(lines)


def format_json(results, device, shifts):
    errors = [r for r in results if "error" in r]
    ok = len(results) - len(errors)
    return {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if not errors else "partial" if ok else "fail",
        "metrics": {
            "tracks_found": len(results),
            "tracks_analyzed": ok,
            "tracks_errored": len(errors),
            "models": [MODEL_NAME, "swift-f0", "crepe"],
            "device": device,
            "shifts": shifts,
            "tracks": results,
        },
        "findings": [{"file": r["file"], "level": "error", "message": r["error"]} for r in errors],
        "summary": {"total": len(errors)},
    }


def main():
    parser = argparse.ArgumentParser(
        description="Vocal range from the separated vocal stem, read by two pitch trackers that check each other.")
    parser.add_argument("input", help="Audio file, or a directory searched recursively")
    parser.add_argument("--above", default=None, metavar="NOTE",
                        help="Also list every passage at or above this note (A4, Bb3, F#4)")
    parser.add_argument("--sections", default=None, metavar="JSON",
                        help="A section_map.py JSON for this one track: adds the range of each section")
    parser.add_argument("--device", default="auto",
                        help="Torch device: auto (CUDA when available, else CPU), cpu, cuda, cuda:1 ...")
    parser.add_argument("--shifts", type=int, default=None,
                        help=f"Demucs time-shifts to average (default: {GPU_SHIFTS} on a GPU, 1 on CPU)")
    parser.add_argument("--seed", type=int, default=0, help="Seed for the Demucs shifts (same seed, same numbers)")
    parser.add_argument("--format", choices=["json", "text"], default="json", dest="output_format",
                        help="Output format (default: json)")
    parser.add_argument("-o", "--output", default=None, help="Output file path (default: stdout)")
    parser.add_argument("--archive", nargs="?", const="", default="",
                        help=("Persist the JSON to the analysis archive: catalog/<YYYY-MM-DD>-vocal-range[-<folder>].json "
                              "for a directory, songs/[{band-slug}/]{song}-vocal-range.json for one file, under "
                              "docs/audio-analysis/. Default: ON."))
    parser.add_argument("--no-archive", dest="archive", action="store_const", const=None,
                        help="Skip writing the JSON archive.")
    parser.error = lambda message: fail(f"usage: {message}")
    args = parser.parse_args()
    if args.shifts is not None and args.shifts < 1:
        parser.error("--shifts must be 1 or more")
    try:
        above = parse_note(args.above) if args.above else None
    except ValueError as exc:
        parser.error(f"--above: {exc}")
    if not os.path.exists(args.input):
        fail(f"Not found: {args.input}")
    if args.sections and not os.path.isfile(args.input):
        parser.error("--sections goes with one audio file, not a directory")
    try:
        sections = load_sections(args.sections) if args.sections else None
    except ValueError as exc:
        fail(str(exc))
    files = collect_inputs(args.input)
    if not files:
        fail(f"No audio files in {args.input}")

    require_modules(["torch", "demucs", "librosa", "numpy", "swift_f0", "torchcrepe"], INSTALL_CMD, "Vocal range")
    results = []
    with heavy_turn(SCRIPT_NAME):
        from demucs.pretrained import get_model
        from swift_f0 import SwiftF0

        device = resolve_device(args.device)
        try:
            model = get_model(MODEL_NAME)
            model.to(device).eval()
            swift = SwiftF0(spin=False)
        except Exception as exc:
            fail(f"Could not load the models on {device}: {exc}")
        shifts = args.shifts if args.shifts is not None else (GPU_SHIFTS if str(device).startswith("cuda") else 1)
        for i, path in enumerate(files, 1):
            label = rel_label(path, args.input)
            print(f"  [{i}/{len(files)}] {label}", file=sys.stderr, flush=True)
            try:
                results.append({"file": label, **analyze_file(path, model, swift, device, shifts, args.seed, above,
                                                              sections)})
            except Exception as exc:
                results.append({"file": label, "error": f"{type(exc).__name__}: {exc}"})

    json_data = format_json(results, device, shifts)
    write_output(format_text(results) if args.output_format == "text" else json.dumps(json_data, indent=2), args.output)
    if json_data["status"] == "fail":
        print(f"  FAILED: none of {len(files)} file(s) could be analyzed; nothing archived", file=sys.stderr)
        sys.exit(1)
    category, identifier = input_archive_identifier(args.input, SCRIPT_NAME)
    target = resolve_archive_arg(category, identifier, args.archive, find_project_root(args.input))
    if target is not None:
        res = write_archive(target, json_data)
        print(f"  ARCHIVED: {res['path']} ({res['bytes_written']} bytes)", file=sys.stderr)


if __name__ == "__main__":
    main()
