#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Turn a pipeline-built Suno package into Suno MCP create calls, and check what came back.

Two subcommands, both deterministic, JSON in and JSON out. Neither calls Suno: Mac
makes the calls through the user's own MCP connection and passes the results here.

build   PACKAGE.json | -   [--allowed-models v6,v6-wild]
    One `audio-create` call per style the package holds: the primary, then each wild
    card (every call makes two songs). The package is the builder's success JSON
    with the package's other fields beside it:

      style_prompt, exclusion_prompt, model, vocal_gender, v6_options
        {variety, max_mode, duration, personalize}, sliders {weirdness,
        style_influence, audio_influence, audio_source}, title_suggestion,
        wild_card (the builder's object, or null) or wild_cards (a list)
      lyrics (the transformer's transformed_lyrics), lyrics_mode, instrumental,
      title, voice / voice_id, persona, inspo, custom_model / custom_model_id,
      save_to / workspace_id, allowed_models (from account-usage)

    Mapping: sliders are the percentages the web shows and go out as 0-1 fractions
    (45 -> 0.45); Variety goes out as an integer 0-4 (Off / Exact style = 0); the
    model is always named, unless a Custom Model goes in its place (the two can't be
    combined); Max Mode is sent as true or false; Exclude goes in negative_style;
    audio_influence goes only with a voice_id. Duration Auto is left out; a Custom
    duration ("2:45" or seconds) goes out as whole seconds, 15-360. Lyrics lose a
    trailing newline, as a paste into the field does; nothing else is changed.

    Field limits (the server's schema, LOCAL 2026-11-30): style 1000, negative_style
    1000, lyrics 5000, title 256 characters, counted in UTF-16 units as a browser
    counts them. Over a limit the server refuses the call with a 400 and charges
    nothing; this script refuses it first.

    Not sendable as built (status "blocked", nothing to send): a Persona (the MCP has
    no Persona field; a Voice goes by voice_id), Inspo, an uploaded audio clip, a
    Personalize setting that is on (no field), a field over its limit, a model the
    account doesn't hold, and a Voice, Custom Model or Save to folder named without
    its id (the ids come from voices-list, custom-models-list and workspaces-list).

    Cost (LOCAL, 2026-11-30, one Pro account): 10 credits per create, 20 with Max Mode.

verify  --call CALL.json  --clips CLIPS.json
    CALL is one entry of build's `calls` (label and arguments); CLIPS is the clip
    objects audio-wait or audio-retrieve returned for it (a list, one object, or
    {"clips": [...]}). Each clip's read-back is checked against every field that
    was sent. With Max Mode off the read-back leaves max_mode out, which reads as
    false. Workspace, vocal gender, duration and instrumental are not in the clip
    payload, so they are listed as not read back, as is a Custom Model id when the
    clip doesn't carry one. Each take gets its label
    ("Primary 1", "Wild card 2"), its length as m:ss and its link.

Exit codes: build 0 ready, 1 blocked; verify 0 every field matches, 1 a mismatch or
a clip not complete; 2 bad input for either.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from pathlib import Path

LIMITS = {"style": 1000, "negative_style": 1000, "lyrics": 5000, "title": 256}
LYRICS_WORKING_CEILING = 3000
CREDITS_PER_CREATE = 10
CREDITS_MAX_MODE = 20
SONGS_PER_CREATE = 2
DURATION_RANGE = (15, 360)
SLIDERS = ("weirdness", "style_influence", "audio_influence")
VARIETY_LABELS = {
    "off": 0, "exact style": 0, "exact": 0,
    "normal": 1, "high": 2, "extra": 3, "max": 4, "unreasonably varied": 4,
}
NOT_READ_BACK = ("workspace_id", "vocal_gender", "duration", "instrumental")
SONG_URL = "https://suno.com/song/{}"
WILD_LETTERS = "BCDEFGHIJKLMNOPQRSTUVWXYZ"


class BadInput(ValueError):
    """Input the script can't interpret; exit 2."""


def chars(text: str) -> int:
    """Length as a browser counts it (UTF-16 code units), never less than len()."""
    return len(text.encode("utf-16-le")) // 2


def fraction(name: str, value) -> float:
    """A slider percentage (0-100, as the web shows it) as a 0-1 fraction."""
    if isinstance(value, str):
        value = value.strip().rstrip("%").strip()
        try:
            value = float(value)
        except ValueError:
            raise BadInput(f"{name}: '{value}' is not a percentage") from None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BadInput(f"{name}: {value!r} is not a percentage")
    if not 0 <= value <= 100:
        raise BadInput(f"{name}: {value} is outside 0-100")
    if 0 < value < 1 and value != int(value):
        raise BadInput(f"{name}: {value} looks like a fraction already; give the percentage the web shows (45, not 0.45)")
    return round(value / 100, 4)


def variety(value) -> int:
    if isinstance(value, bool):
        raise BadInput(f"variety: {value!r} is not a Variety setting")
    if isinstance(value, int):
        if 0 <= value <= 4:
            return value
        raise BadInput(f"variety: {value} is outside 0-4")
    if isinstance(value, str):
        key = value.strip().lower()
        if key.isdigit():
            return variety(int(key))
        if key in VARIETY_LABELS:
            return VARIETY_LABELS[key]
    raise BadInput(f"variety: '{value}' is not a known setting; give an integer 0-4 (0 = Off / Exact style)")


def duration_seconds(value) -> int | None:
    """None for Auto or unset; whole seconds for a Custom duration."""
    if value is None or (isinstance(value, str) and value.strip().lower() in ("", "auto")):
        return None
    if isinstance(value, bool):
        raise BadInput(f"duration: {value!r} is not a duration")
    if isinstance(value, (int, float)):
        return int(round(value))
    match = re.fullmatch(r"\s*(\d+):([0-5]\d)\s*", str(value))
    if match:
        return int(match.group(1)) * 60 + int(match.group(2))
    raise BadInput(f"duration: '{value}' is not Auto, m:ss or seconds")


def mmss(seconds) -> str:
    total = int(round(float(seconds)))
    return f"{total // 60}:{total % 60:02d}"


def slugify(text: str, fallback: str = "song", max_len: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return (slug[:max_len].strip("-") or fallback)


def make_idempotency_key(title: str | None, label: str) -> str:
    """Unique 1-255 char non-whitespace key for audio-create; reuse on retry."""
    title_slug = slugify(title or "", fallback="song", max_len=40)
    label_slug = slugify(label, fallback="create", max_len=24)
    return f"sbm-{title_slug}-{label_slug}-{uuid.uuid4().hex[:12]}"


def build_calls(pkg: dict, allowed_models: list[str] | None = None) -> tuple[dict, int]:
    """The create calls for a package, and the exit code (0 ready, 1 blocked)."""
    if not isinstance(pkg, dict):
        raise BadInput("the package must be a JSON object")
    blocked: list[str] = []
    missing: list[str] = []
    warnings: list[str] = []
    notes: list[str] = []

    options = pkg.get("v6_options") or {}
    sliders = pkg.get("sliders") or {}
    if not isinstance(options, dict) or not isinstance(sliders, dict):
        raise BadInput("v6_options and sliders must be objects (or null)")

    # Attachments the MCP has no route for.
    if pkg.get("persona"):
        blocked.append("The package carries a Persona, and the Suno MCP has no Persona field. "
                       "Send it on suno.com, or rebuild it with a Voice (voice_id from voices-list).")
    if pkg.get("inspo"):
        blocked.append("The package carries Inspo, which the Suno MCP doesn't expose. Send it on suno.com.")
    source = sliders.get("audio_source")
    if source == "persona" and not pkg.get("persona"):
        blocked.append("Audio Influence is set for a Persona, and the Suno MCP has no Persona field.")
    elif source == "audio":
        blocked.append("The package attaches an uploaded audio clip; a create through the MCP takes reference "
                       "audio only in simple mode, without lyrics or style. Send it on suno.com.")
    if options.get("personalize") is True:
        blocked.append("Personalize is on, and the Suno MCP has no Personalize field. Send it on suno.com, "
                       "or turn Personalize off in the package first (a settings change).")

    voice_id = pkg.get("voice_id") or None
    if not voice_id and (pkg.get("voice") or source == "voice"):
        missing.append("voice_id")
    custom_model_id = pkg.get("custom_model_id") or None
    if not custom_model_id and pkg.get("custom_model"):
        missing.append("custom_model_id")
    workspace_id = pkg.get("workspace_id") or None
    if not workspace_id and pkg.get("save_to"):
        missing.append("workspace_id")

    model = (pkg.get("model") or "").strip() or None
    if custom_model_id:
        if model:
            notes.append(f"model '{model}' left out: a Custom Model goes in its place, and the two can't be combined.")
        model = None
    elif not model:
        missing.append("model")
    allowed = allowed_models if allowed_models is not None else pkg.get("allowed_models")
    if model and allowed and model not in allowed:
        blocked.append(f"model '{model}' isn't in this account's allowed_models ({', '.join(allowed)}); "
                       "Suno would refuse it (403).")

    # Settings shared by every call.
    shared: dict = {}
    title = pkg.get("title") or pkg.get("title_suggestion")
    if title:
        shared["title"] = title
    if workspace_id:
        shared["workspace_id"] = workspace_id
    if voice_id:
        shared["voice_id"] = voice_id
    if model:
        shared["model"] = model
    if custom_model_id:
        shared["custom_model_id"] = custom_model_id
    max_mode = bool(options.get("max_mode"))
    shared["max_mode"] = max_mode
    gender = (pkg.get("vocal_gender") or "").strip().lower()
    if gender:
        if gender not in ("male", "female"):
            raise BadInput(f"vocal_gender: '{gender}' is not male or female")
        shared["vocal_gender"] = gender
    seconds = duration_seconds(options.get("duration"))
    if seconds is not None:
        low, high = DURATION_RANGE
        if not low <= seconds <= high:
            blocked.append(f"Duration {mmss(seconds)} is outside what the MCP takes ({low}-{high} s).")
        shared["duration"] = seconds

    controls = slider_controls(sliders, options, voice_id, notes)

    instrumental = bool(pkg.get("instrumental")) or pkg.get("lyrics_mode") == "Instrumental"
    lyrics = pkg.get("lyrics")
    if instrumental:
        shared["instrumental"] = True
        if lyrics:
            warnings.append("The package is instrumental and also carries lyrics; the lyrics are not sent.")
    elif lyrics:
        if not isinstance(lyrics, str):
            raise BadInput("lyrics must be a string")
        trimmed = lyrics.rstrip("\r\n")
        if trimmed != lyrics:
            notes.append("lyrics: the trailing newline is dropped, as a paste into the field does.")
        shared["lyrics"] = trimmed
        if chars(trimmed) > LYRICS_WORKING_CEILING:
            warnings.append(f"lyrics run {chars(trimmed)} characters; past about {LYRICS_WORKING_CEILING} "
                            "Suno may rush or cut sections.")
    else:
        warnings.append("No lyrics and not instrumental (Suno's auto-lyrics): a create with a style and no "
                        "lyrics is untested through the MCP, so read the takes back before trusting it.")

    # One call per style: the primary, then each wild card.
    primary_style = pkg.get("style_prompt")
    if not primary_style or not isinstance(primary_style, str):
        raise BadInput("style_prompt is missing: send only a package the style builder returned")
    primary_exclude = pkg.get("exclusion_prompt") or None
    specs = [("Primary", primary_style, primary_exclude, None, None)]
    wild = pkg.get("wild_cards")
    if wild is None:
        wild = [pkg["wild_card"]] if pkg.get("wild_card") else []
    if not isinstance(wild, list):
        raise BadInput("wild_cards must be a list")
    for index, card in enumerate(wild):
        if not isinstance(card, dict) or not card.get("style_prompt"):
            raise BadInput(f"wild card {index + 1} has no style_prompt")
        label = "Wild card" if index == 0 else f"Wild card {WILD_LETTERS[index - 1]}"
        exclude = card.get("exclusion_prompt")
        specs.append((label, card["style_prompt"], exclude if exclude else primary_exclude,
                      card.get("model"), card.get("sliders")))

    calls = []
    checks = []
    for label, style, exclude, card_model, card_sliders in specs:
        args = dict(shared)
        args["style"] = style
        if exclude:
            args["negative_style"] = exclude
        if card_model and model and card_model != model:
            args["model"] = card_model
            notes.append(f"{label}: runs on '{card_model}', as the builder set it.")
        call_controls = controls
        if isinstance(card_sliders, dict):
            call_controls = slider_controls(card_sliders, options, voice_id, notes)
        if call_controls:
            args["controls"] = call_controls
        for field in ("title", "style", "negative_style", "lyrics"):
            if field in args:
                count = chars(args[field])
                ok = count <= LIMITS[field]
                checks.append({"call": label, "field": field, "chars": count, "limit": LIMITS[field], "ok": ok})
                if not ok:
                    blocked.append(f"{label}: {field} is {count} characters, over the {LIMITS[field]} limit. "
                                   "Suno refuses it (400, no charge); trim it through the pipeline skill.")
        credits = CREDITS_MAX_MODE if max_mode else CREDITS_PER_CREATE
        args["idempotency_key"] = make_idempotency_key(title, label)
        calls.append({"label": label, "tool": "audio-create", "arguments": args,
                      "credits": credits, "songs": SONGS_PER_CREATE})

    if missing:
        blocked.append("Missing ids: " + ", ".join(missing) + " (voices-list, custom-models-list, workspaces-list).")
    status = "blocked" if blocked else "ready"
    if status == "ready":
        notes.append(
            "Send all Suno MCP calls serially, one at a time — never in parallel over Streamable HTTP "
            "(concurrent bursts can trigger 'Unauthorized: rejected by transport' while the connection stays authenticated). "
            "Reuse each call's idempotency_key when retrying a timed-out or transport-rejected call."
        )
    out = {
        "status": status,
        "execution": "sequential" if status == "ready" else None,
        "calls": calls if status == "ready" else [],
        "credits_total": sum(c["credits"] for c in calls) if status == "ready" else 0,
        "songs_total": sum(c["songs"] for c in calls) if status == "ready" else 0,
        "checks": checks,
        "blocked": blocked,
        "missing": missing,
        "warnings": warnings,
        "notes": notes,
    }
    return out, 0 if status == "ready" else 1


def slider_controls(sliders: dict, options: dict, voice_id, notes: list[str]) -> dict:
    controls: dict = {}
    for name in SLIDERS:
        value = sliders.get(name)
        if value is None:
            continue
        if name == "audio_influence" and not voice_id:
            note = "audio_influence left out: on a create it is accepted only together with a voice_id."
            if note not in notes:
                notes.append(note)
            continue
        controls[name] = fraction(name, value)
    if options.get("variety") is not None:
        controls["variety"] = variety(options["variety"])
    return controls


def load_json(path: str):
    try:
        text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
        return json.loads(text)
    except (OSError, UnicodeDecodeError) as exc:
        raise BadInput(f"{path}: can't be read ({exc})") from None
    except json.JSONDecodeError as exc:
        raise BadInput(f"{path}: not JSON ({exc})") from None


def clip_list(data) -> list[dict]:
    if isinstance(data, dict) and isinstance(data.get("clips"), list):
        data = data["clips"]
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not all(isinstance(c, dict) for c in data):
        raise BadInput("clips must be a clip object, a list of them, or {\"clips\": [...]}")
    return data


def compare(field: str, sent, read) -> dict | None:
    if sent == read:
        return None
    entry = {"field": field, "sent": sent, "read": read}
    if isinstance(sent, str) and isinstance(read, str) and sent.split() == read.split():
        entry["kind"] = "whitespace only"
    return entry


def verify(call: dict, clips: list[dict]) -> tuple[dict, int]:
    if not isinstance(call, dict) or not isinstance(call.get("arguments"), dict):
        raise BadInput("call must be one entry of build's calls, with label and arguments")
    label = call.get("label") or "Take"
    sent = call["arguments"]
    takes = []
    problem = False
    for number, clip in enumerate(clips, start=1):
        meta = clip.get("metadata") or {}
        mismatches = []
        checks = [("title", sent.get("title"), clip.get("title"))]
        for field in ("style", "negative_style", "lyrics", "model", "voice_id", "custom_model_id"):
            if field == "custom_model_id" and field not in meta:
                continue
            if field in sent:
                checks.append((field, sent[field], meta.get(field)))
        checks.append(("max_mode", bool(sent.get("max_mode")), bool(meta.get("max_mode", False))))
        for field, want, got in checks:
            if field == "title" and want is None:
                continue
            found = compare(field, want, got)
            if found:
                mismatches.append(found)
        read_controls = meta.get("controls") or {}
        for name, want in (sent.get("controls") or {}).items():
            got = read_controls.get(name)
            if name == "variety":
                same = got == want
            else:
                same = isinstance(got, (int, float)) and abs(got - want) < 0.005
            if not same:
                mismatches.append({"field": f"controls.{name}", "sent": want, "read": got})
        status = clip.get("status")
        error = clip.get("error")
        incomplete = status not in (None, "complete") or bool(error)
        problem = problem or incomplete or bool(mismatches)
        clip_id = clip.get("id")
        length = meta.get("duration", clip.get("duration"))
        takes.append({
            "label": f"{label} {number}",
            "id": clip_id,
            "length": mmss(length) if isinstance(length, (int, float)) else None,
            "seconds": length,
            "link": clip.get("song_url") or (SONG_URL.format(clip_id) if clip_id else None),
            "source": label,
            "status": status,
            "error": error,
            "mismatches": mismatches,
        })
    not_read = [f for f in NOT_READ_BACK if f in sent]
    if "custom_model_id" in sent and not any("custom_model_id" in (c.get("metadata") or {}) for c in clips):
        not_read.append("custom_model_id")
    out = {
        "status": "mismatch" if problem else "match",
        "call": label,
        "takes": takes,
        "not_read_back": not_read,
    }
    return out, 1 if problem else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="package JSON -> create-call arguments, with the limits checked")
    b.add_argument("package", help="package JSON file, or - for stdin")
    b.add_argument("--allowed-models", help="comma-separated allowed_models from account-usage")
    v = sub.add_parser("verify", help="check a call's clips against what was sent")
    v.add_argument("--call", required=True, help="one entry of build's calls (JSON file, or - for stdin)")
    v.add_argument("--clips", required=True, help="the clip objects read back for that call (JSON file)")
    args = parser.parse_args()
    try:
        if args.command == "build":
            allowed = [m.strip() for m in args.allowed_models.split(",") if m.strip()] if args.allowed_models else None
            out, code = build_calls(load_json(args.package), allowed)
        else:
            out, code = verify(load_json(args.call), clip_list(load_json(args.clips)))
    except BadInput as exc:
        print(json.dumps({"status": "error", "reason": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
