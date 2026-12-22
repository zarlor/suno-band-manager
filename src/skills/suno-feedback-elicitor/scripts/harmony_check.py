#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"  # librosa>=1.1 requires Python 3.13
# dependencies = ["librosa>=1.1", "numpy>=2.3", "torch>=2.7", "torchaudio>=2.7", "nnAudio==0.3.3", "einops>=0.8", "tqdm", "soundfile", "skey @ https://github.com/deezer/skey/archive/80d9590e150b836a341dfc6dbf05aa20bc81d10b.zip", "lv-chordia==1.1.0", "audioop-lts>=0.2"]
#
# [tool.uv]
# override-dependencies = ["torch>=2.7", "torchaudio>=2.7", "numpy>=2.3"]  # skey pins older ones; its network runs unchanged on these
# ///
"""Harmony check — several readings of a song's key and chords, set against each other.

No key or chord reader is right every time, so this runs unrelated ones and
reports where they agree.

Key votes:
- `chroma`: Krumhansl profiles over the whole song's pitch content, the reading
  analyze_audio.py gives.
- `skey`: Deezer's S-KEY, a small neural network trained on key.
- `chords`: the key that best fits the chords below, by how long each lasts. It
  and `chroma` fit the same profiles, so they repeat each other's mistakes and
  count half a vote each; every other reading counts one.
- anything passed with `--reading NAME=KEY` (Suno's own analysis, a Gemini
  listen, the user's ear).
The verdict is `agreed` (every reading the same), `leaning` (more than half the
vote), or `split` (no majority; the key shown is S-KEY's, or your own
`--reading` when that ties it). A dissenting vote carries its relation to the leader (`relative`,
`fifth`, `parallel`, `other`): relative and fifth are near misses, sharing most
of their notes.

Chords: lv-chordia names them (triads, 7ths, sus, inversions). It has no power
chord in its list, so a bare root-and-fifth comes out as a major. The template
matcher from chord_progression.py reads each chord's span again: `root_agrees`
says whether the two hear the same root, and `third_unheard` marks a chord the
template hears as a power chord, whose major or minor is a guess.

`ending`: the last chord that lasts, and its place in the leading key. Off the
tonic is evidence for an unresolved ending; the ear decides.

Optional and heavy: PyTorch, plus about 35 MB of models with the packages. It
uses a CUDA GPU when there is one, one track at a time, and waits for any other
heavy audio script to finish.

Usage:
    uv run harmony_check.py <audio-file-or-directory> [options]

    uv run harmony_check.py "docs/audio/my-band/Song.mp3" --format text
    uv run harmony_check.py "docs/audio/my-band/Song.mp3" --reading "suno=F major" --reading "ear=D minor"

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
import contextlib
import json
import os
import sys
import warnings
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from audio_deps import require_modules
from chord_progression import _build_chord_templates, match_chord
from gpu_turn import heavy_turn
from json_archiver import find_project_root, input_archive_identifier, resolve_archive_arg, write_archive
from vocal_placement import collect_inputs, rel_label, resolve_device

SCRIPT_NAME = "harmony-check"
VERSION = "1.0.0"
INSTALL_CMD = f"uv run {Path(__file__).resolve()}  (provisions every dependency from the PEP 723 header)"
# Readers that repeat each other's mistakes share one vote: both of these fit the Krumhansl profiles.
SHARED_VOTE = {"chroma": 0.5, "chords": 0.5}
PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
LETTERS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
MAJOR_PROFILE = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
MINOR_PROFILE = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)
DEGREES = ("I", "bII", "II", "bIII", "III", "IV", "bV", "V", "bVI", "VI", "bVII", "VII")
# Semitones above the root for each chord family lv-chordia names; an unlisted one counts as its triad.
CHORD_TONES = {"maj": (0, 4, 7), "min": (0, 3, 7), "dim": (0, 3, 6), "aug": (0, 4, 8), "7": (0, 4, 7, 10),
               "maj7": (0, 4, 7, 11), "min7": (0, 3, 7, 10), "dim7": (0, 3, 6, 9), "hdim7": (0, 3, 6, 10),
               "sus2": (0, 2, 7), "sus4": (0, 5, 7), "sus4(b7)": (0, 5, 7, 10)}
SR = 22050
HOP = 512
ENDING_MIN_S = 1.0  # the last chord has to last this long to count as an ending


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


def pitch_class(name):
    """'Bb' or 'A♯' -> 10; ValueError when it isn't a note name."""
    name = name.strip()
    if not name or name[0].upper() not in LETTERS or name[1:] not in ("", "#", "♯", "b", "♭"):
        raise ValueError(f"not a note name: {name!r}")
    return (LETTERS[name[0].upper()] + {"": 0, "#": 1, "♯": 1, "b": -1, "♭": -1}[name[1:]]) % 12


def parse_key(text):
    """'F major', 'Bb min', 'D#m', 'C#/Db minor' -> 'F major' spelled in sharps; ValueError otherwise."""
    raw = text.strip()
    tonic, _, mode = raw.partition(" ")
    if not mode and len(tonic) > 1 and tonic[-1] in "mM":
        tonic, mode = tonic[:-1], "minor" if tonic[-1] == "m" else "major"
    mode = {"major": "major", "maj": "major", "": "major", "minor": "minor", "min": "minor"}.get(mode.strip().lower())
    if mode is None:
        raise ValueError(f"not a key (F major, D# minor): {text!r}")
    return f"{PITCH_CLASSES[pitch_class(tonic.split('/')[0])]} {mode}"


def relation(key, leader):
    """How one key sits against another: same, relative, fifth, parallel or other."""
    if key == leader:
        return "same"
    (ta, ma), (tb, mb) = key.split(), leader.split()
    a, b = PITCH_CLASSES.index(ta), PITCH_CLASSES.index(tb)
    if ma == mb:
        return "fifth" if (a - b) % 12 in (5, 7) else "other"
    if a == b:
        return "parallel"
    major, minor = (a, b) if ma == "major" else (b, a)
    return "relative" if (major - 3) % 12 == minor else "other"


def best_key(weights):
    """(key, correlation) of a 12-bin pitch-class weighting against the Krumhansl profiles; (None, None) when flat."""
    import numpy as np

    w = np.asarray(weights, dtype=float)
    if np.ptp(w) < 1e-9:
        return None, None
    r, key = max((float(np.corrcoef(np.roll(w, -i), profile)[0, 1]), f"{PITCH_CLASSES[i]} {mode}")
                 for i in range(12) for profile, mode in ((MAJOR_PROFILE, "major"), (MINOR_PROFILE, "minor")))
    return key, round(r, 3)


def parse_chord(label):
    """'C#:min7/b3' -> (1, 'min7'); None for no chord."""
    if label in ("N", "X"):
        return None
    root, _, quality = label.partition(":")
    return pitch_class(root.split("/")[0]), quality.split("/")[0] or "maj"


def key_from_chords(chords):
    """The key vote of a chord list: each chord's notes, weighted by how long it lasts."""
    weights = [0.0] * 12
    for c in chords:
        parsed = parse_chord(c["chord"])
        if parsed:
            root, quality = parsed
            for step in CHORD_TONES.get(quality, CHORD_TONES["min" if quality.startswith("min") else "maj"]):
                weights[(root + step) % 12] += c["end_s"] - c["start_s"]
    return best_key(weights)


def consensus(votes):
    """The leading key of {reader: key}, how firmly it leads, who backs it, and each dissent's relation to it.

    `chroma` and `chords` share one vote (SHARED_VOTE). A tie goes to the first reader in `votes` that names
    a tied key, so the caller's order is the tie-break.
    """
    cast = {name: key for name, key in votes.items() if key}
    if not cast:
        return {"key": None, "verdict": "none", "backed_by": [], "dissent": {}}
    weight = Counter()
    for name, key in cast.items():
        weight[key] += SHARED_VOTE.get(name, 1.0)
    top = max(weight.values())
    leader = next(k for k in cast.values() if weight[k] == top)
    backers = [n for n, k in cast.items() if k == leader]
    firm = len(backers) > 1
    verdict = "agreed" if firm and len(backers) == len(cast) else \
        "leaning" if firm and top * 2 > sum(weight.values()) else "split"
    return {"key": leader, "verdict": verdict, "backed_by": backers,
            "dissent": {n: {"key": k, "relation": relation(k, leader)} for n, k in cast.items() if k != leader}}


def second_reading(chords, chroma, templates):
    """Mark each chord with the template matcher's own reading of the same span."""
    for c in chords:
        parsed = parse_chord(c["chord"])
        a, b = int(c["start_s"] * SR / HOP), int(c["end_s"] * SR / HOP)
        if not parsed or b <= a or a >= chroma.shape[1]:
            continue
        name, _ = match_chord(chroma[:, a:b].mean(axis=1), templates)
        if name == "silence":
            continue
        c["template"] = name
        c["root_agrees"] = pitch_class(name.rstrip("m5")) == parsed[0]
        c["third_unheard"] = name.endswith("5") and parsed[1] in ("maj", "min")
    return chords


def chord_summary(chords):
    """Totals over the chord list: time per chord, and how far the second reading backs it."""
    named = [c for c in chords if parse_chord(c["chord"])]
    read = [c for c in named if "template" in c]
    total = sum(c["end_s"] - c["start_s"] for c in read)
    held = Counter()
    for c in named:
        held[c["chord"]] += c["end_s"] - c["start_s"]

    def share(field):
        return round(sum(c["end_s"] - c["start_s"] for c in read if c[field]) / total, 3) if total else None

    return {"most_used": [{"chord": k, "seconds": round(v, 1)} for k, v in held.most_common(8)],
            "root_agreement": share("root_agrees"), "third_unheard_share": share("third_unheard")}


def ending_of(chords, key):
    """The last lasting chord and its degree in the key; None when nothing lasts."""
    last = next((c for c in reversed(chords) if parse_chord(c["chord"]) and c["end_s"] - c["start_s"] >= ENDING_MIN_S),
                None)
    if last is None:
        return None
    out = {"chord": last["chord"], "start_s": last["start_s"], "end_s": last["end_s"]}
    if key:
        step = (parse_chord(last["chord"])[0] - PITCH_CLASSES.index(key.split()[0])) % 12
        out.update({"degree": DEGREES[step], "on_tonic": step == 0})
    return out


def load_skey(device):
    """S-KEY's network and a function (mono audio at the returned rate) -> [(key, probability), best first]."""
    import numpy as np
    import skey.key_detection as sk
    import torch

    # The checkpoint is tensors plus numpy numbers: allow those and keep torch's safe loader on.
    numbers = [(np._core.multiarray.scalar, "numpy.core.multiarray.scalar"), np.dtype,
               *(type(np.dtype(t)) for t in ("f8", "f4", "i8", "i4"))]
    with torch.serialization.safe_globals(numbers):
        ckpt = torch.load(sk.DEFAULT_CHECKPOINT_PATH, map_location="cpu", weights_only=True)
    with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):  # nnAudio prints its filter setup
        vqt, net, crop = sk.load_model_components(ckpt, torch.device(device))

    def read(audio):
        x = torch.tensor(audio / (np.abs(audio).max() + 1e-9), dtype=torch.float32, device=device)[None, None]
        with torch.no_grad():
            p = net(crop(vqt(x), torch.zeros(1, device=device))).mean(dim=0).cpu().numpy()
        return [(parse_key(sk.key_map[int(i)]), round(float(p[i]), 3)) for i in np.argsort(-p)]

    return int(ckpt["audio"]["sr"]), read


@contextlib.contextmanager
def old_checkpoints():
    """lv-chordia's own model files predate torch's safe format, so its loads (and only its) run without it."""
    import torch

    real = torch.load
    torch.load = lambda *a, **k: real(*a, **{**k, "weights_only": False})
    try:
        yield
    finally:
        torch.load = real


def read_chords(path):
    """[{start_s, end_s, chord}] from lv-chordia, with sharps for flats."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # pydub's note that ffmpeg is missing; nothing here uses it
        from lv_chordia.chord_recognition import chord_recognition

        with open(os.devnull, "w") as quiet, old_checkpoints(), contextlib.redirect_stdout(quiet), \
                contextlib.redirect_stderr(quiet):
            found = chord_recognition(audio_path=os.path.abspath(path), chord_dict_name="submission")
    out = []
    for c in found:
        label = c["chord"]
        parsed = parse_chord(label)
        if parsed:
            label = f"{PITCH_CLASSES[parsed[0]]}:{label.partition(':')[2]}"
        out.append({"start_s": round(c["start_time"], 1), "end_s": round(c["end_time"], 1), "chord": label})
    return out


def analyze_file(path, skey_sr, skey_read, templates, extra=None):
    import librosa

    y, _ = librosa.load(path, sr=SR)
    if len(y) < 5 * SR:
        raise ValueError("under 5 seconds of audio: too short to read a key")
    chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=HOP)
    chords = second_reading(read_chords(path), chroma, templates)
    ranked = skey_read(librosa.resample(y, orig_sr=SR, target_sr=skey_sr))
    chroma_key, chroma_r = best_key(chroma.mean(axis=1))
    chord_key, chord_r = key_from_chords(chords)
    votes = {**(extra or {}), "skey": ranked[0][0], "chroma": chroma_key, "chords": chord_key}
    verdict = consensus(votes)
    return {
        "duration_s": round(len(y) / SR, 1),
        "key": {**verdict, "readings": votes,
                "detail": {"skey_probability": ranked[0][1],
                           "skey_runner_up": {"key": ranked[1][0], "probability": ranked[1][1]},
                           "chroma_correlation": chroma_r, "chords_correlation": chord_r}},
        "ending": ending_of(chords, verdict["key"]),
        **chord_summary(chords),
        "chords": chords,
    }


def clock(seconds):
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


def format_text(results):
    lines = []
    for r in results:
        if lines:
            lines.append("")
        lines.append(r["file"])
        if "error" in r:
            lines.append(f"  ERROR: {r['error']}")
            continue
        k = r["key"]
        lines.append(f"  Key: {k['key'] or 'no reading'} ({k['verdict']}, backed by {', '.join(k['backed_by']) or 'none'})")
        lines.append("    " + ", ".join(
            f"{n}: {v or 'none'}" + (f" ({k['dissent'][n]['relation']})" if n in k["dissent"] else "")
            for n, v in k["readings"].items()))
        lines.append("  Most used: " + ", ".join(f"{c['chord']} {c['seconds']:.0f} s" for c in r["most_used"]))
        if r["root_agreement"] is not None:
            lines.append(f"  Second reading hears the same root {r['root_agreement']:.0%} of the time; "
                         f"no third heard {r['third_unheard_share']:.0%} (may be power chords)")
        e = r["ending"]
        if e:
            place = "" if "degree" not in e else (", the tonic" if e["on_tonic"] else f", the {e['degree']}: off the tonic")
            lines.append(f"  Ends on {e['chord']} from {clock(e['start_s'])}{place}")
        lines.append("  " + " | ".join(f"{clock(c['start_s'])} {c['chord']}" + ("?" if c.get("root_agrees") is False else "")
                                       for c in r["chords"]))
    return "\n".join(lines)


def format_json(results, device):
    errors = [r for r in results if "error" in r]
    ok = len(results) - len(errors)
    return {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if not errors else "partial" if ok else "fail",
        "metrics": {"tracks_found": len(results), "tracks_analyzed": ok, "tracks_errored": len(errors),
                    "device": device, "tracks": results},
        "findings": [{"file": r["file"], "level": "error", "message": r["error"]} for r in errors],
        "summary": {"total": len(errors)},
    }


def parse_readings(items):
    """['suno=F major'] -> {'suno': 'F major'}; ValueError on a malformed one or a name this script uses."""
    out = {}
    for item in items or []:
        name, eq, key = item.partition("=")
        name = name.strip().lower()
        if not eq or not name:
            raise ValueError(f"expected NAME=KEY, got {item!r}")
        if name in ("skey", "chroma", "chords"):
            raise ValueError(f"{name!r} is one of this script's own readers")
        out[name] = parse_key(key)
    return out


def main():
    parser = argparse.ArgumentParser(description="Key and chords from several readers, and where they agree.")
    parser.add_argument("input", help="Audio file, or a directory searched recursively")
    parser.add_argument("--reading", action="append", metavar="NAME=KEY",
                        help="Another key reading of this one track to count as a vote, e.g. \"suno=F major\" (repeatable)")
    parser.add_argument("--device", default="auto",
                        help="auto (CUDA when available, else CPU), cpu, cuda, cuda:1 ...")
    parser.add_argument("--format", choices=["json", "text"], default="json", dest="output_format",
                        help="Output format (default: json)")
    parser.add_argument("-o", "--output", default=None, help="Output file path (default: stdout)")
    parser.add_argument("--archive", nargs="?", const="", default="",
                        help=("Persist the JSON to the analysis archive: "
                              "catalog/<YYYY-MM-DD>-harmony-check[-<folder>].json for a directory, "
                              "songs/[{band-slug}/]{song}-harmony-check.json for one file, under "
                              "docs/audio-analysis/. Default: ON."))
    parser.add_argument("--no-archive", dest="archive", action="store_const", const=None,
                        help="Skip writing the JSON archive.")
    parser.error = lambda message: fail(f"usage: {message}")
    args = parser.parse_args()
    try:
        extra = parse_readings(args.reading)
    except ValueError as exc:
        parser.error(f"--reading: {exc}")
    if not os.path.exists(args.input):
        fail(f"Not found: {args.input}")
    if extra and not os.path.isfile(args.input):
        parser.error("--reading goes with one audio file, not a directory")
    files = collect_inputs(args.input)
    if not files:
        fail(f"No audio files in {args.input}")

    if args.device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = ""  # lv-chordia takes any GPU it can see
    require_modules(["librosa", "numpy", "torch", "skey", "lv_chordia"], INSTALL_CMD, "Harmony check")
    results = []
    with heavy_turn(SCRIPT_NAME):
        device = resolve_device(args.device)
        try:
            skey_sr, skey_read = load_skey(device)
        except Exception as exc:
            fail(f"Could not load S-KEY on {device}: {exc}")
        templates = _build_chord_templates()
        for i, path in enumerate(files, 1):
            label = rel_label(path, args.input)
            print(f"  [{i}/{len(files)}] {label}", file=sys.stderr, flush=True)
            try:
                results.append({"file": label, **analyze_file(path, skey_sr, skey_read, templates, extra)})
            except Exception as exc:
                results.append({"file": label, "error": f"{type(exc).__name__}: {exc}"})

    json_data = format_json(results, device)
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
