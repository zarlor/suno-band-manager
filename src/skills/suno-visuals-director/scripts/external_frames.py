#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Multi-provider external keyframe generator and Suno upload planner (`0` Visuals credits).

Lets any host agent (Antigravity, Claude Code, Codex, Cursor, OpenCode) generate
or collect storyboard keyframes outside Suno and prepare them for Suno's free
`visuals-upload-create` -> `visuals-upload-complete` -> `sequence-update` ->
`sequence-export` workflow (`0` Suno Visuals credits, reserving the user's entire
Visuals wallet for motion clips).

Zero third-party dependencies — runs instantly via `uv run`.

Providers (`--provider`):
  - `auto`          : `SUNO_VISUALS_IMAGE_PROVIDER` when set; else `agy` when the
                      Antigravity CLI is on PATH (subscription limits the owner
                      already pays for, no per-image billing), then the
                      pay-per-use APIs: `gemini` (`GEMINI_API_KEY`/
                      `GOOGLE_API_KEY`), `openai` (`OPENAI_API_KEY`), `xai`
                      (`XAI_API_KEY`); else `manual`. Any other `--provider`
                      value wins over the variable.
  - `agy`           : Antigravity's image generation on the owner's subscription.
                      Run from any other host (Claude Code, Codex, Gemini CLI),
                      the script drives `agy -p` headless and saves the image
                      itself. Run inside an Antigravity session, it writes the
                      manifest + prompt briefs for Antigravity's own
                      `image-generator` instead of starting a nested agy
                      (`SUNO_AGY_HEADLESS=1` / `0` forces either way).
  - `gemini`        : Gemini Developer REST API (`generateContent`, with an
                      Imagen `predict` fallback). Live-tested provider family.
  - `openai`        : OpenAI Images REST API (`/v1/images/generations`).
                      Unit-tested with mocked responses.
  - `xai`           : xAI Images REST API (`https://api.x.ai/v1/images/generations`).
                      Unit-tested with mocked responses.
  - `openai-compat` : Any OpenAI-compatible `/images/generations` endpoint via
                      `--base-url`, `--api-key-env`, and `--model`.
  - `manual`        : Writes `prompt-cards.md` + `frames-manifest.json` with no
                      network calls, for Gemini web, ChatGPT, Grok, Midjourney,
                      Flux, or local art workflows.

Model ids: `--model`, else `SUNO_GEMINI_IMAGE_MODEL` / `SUNO_OPENAI_IMAGE_MODEL` /
`SUNO_XAI_IMAGE_MODEL`, else the provider's model list read at run time (newest
image model). When none can be found the run fails and says how to name one.

Network: the API providers are web services, so generation calls them over HTTPS;
`manual`, `scan` and `upload-cmd` make no network calls.

Subcommands:
  generate  Build self-contained prompts from `plan.json` and generate frames
            (or emit `agy` / `manual` prompt cards).
  cover     Generate a local `1:1` song or album cover (or emit `agy` / `manual`
            prompt card) for user review before uploading (`0` Visuals credits).
  upload-cmd  Turn a `visuals-upload-create` result plus a local file into the
            exact curl argv for the presigned upload (fields first, file last).
  scan      Inspect a local `--frames-dir` against `plan.json` (or a single
            `--cover <file>`), verify Suno upload rules (JPEG/PNG/WebP/BMP magic
            bytes, <= 10 MB), and emit the sequential `visuals-upload-create` +
            `sequence-update` or `audio-edit` (`cover_image_id`) plan.

Usage:
    uv run external_frames.py generate --plan plan.json --provider manual
    uv run external_frames.py generate --plan plan.json --provider gemini --shots shot-01,shot-11
    uv run external_frames.py cover --title "Harbor Lights" --prompt "..." --out-dir docs/covers/my-band
    uv run external_frames.py cover --title "..." --prompt "..." --reference face.jpg --provider agy
    uv run external_frames.py scan --plan plan.json --frames-dir frames/
    uv run external_frames.py scan --cover docs/covers/my-band/harbor-lights-cover.png --song-ids <uuid>

Exit codes:
  0 = success (`status: "pass"` or `"ready"`)
  1 = usage error, missing/invalid inputs, provider/HTTP failure, or blocked upload scan
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_NAME = "external-frames"
VERSION = "1.3.0"

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # Suno visuals-upload-create image cap (10 MB)
DEFAULT_TIMEOUT_SECONDS = 120

# No model ids are built in: with no `--model` and no setting below, each provider's own
# model list is read at run time (`discover_image_model`).
MODEL_ENV = {
    "gemini": "SUNO_GEMINI_IMAGE_MODEL",
    "openai": "SUNO_OPENAI_IMAGE_MODEL",
    "xai": "SUNO_XAI_IMAGE_MODEL",
}
DEFAULT_GEMINI_BASE = "https://generativelanguage.googleapis.com"
DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"
DEFAULT_XAI_BASE = "https://api.x.ai/v1"

OPENAI_SIZE_BY_ASPECT = {
    "16:9": "1536x1024",
    "9:16": "1024x1536",
    "1:1": "1024x1024",
}

ALLOWED_IMAGE_MIMES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/bmp": ".bmp",
}
ALLOWED_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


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


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        fail(f"Cannot read {label} ({path}): {exc.strerror or exc}")
    except json.JSONDecodeError as exc:
        fail(f"Invalid JSON in {label} ({path}): {exc}")
    if not isinstance(data, dict):
        fail(f"Expected JSON object in {label} ({path})")
    if "shots" not in data and isinstance(data.get("metrics"), dict):
        return data["metrics"]
    return data


def windows_path(path: Path) -> str | None:
    r"""The path a Windows user opens a file at, when this runs inside WSL; else None.

    Asks `wslpath -w`, which knows the real distro name: a hand-typed
    `\\wsl.localhost\<distro>\` prefix with the wrong name doesn't open.
    """
    if not os.environ.get("WSL_DISTRO_NAME"):
        return None
    wslpath = shutil.which("wslpath")
    if not wslpath:
        return None
    try:
        out = subprocess.run(
            [wslpath, "-w", str(Path(path).resolve())],
            capture_output=True, text=True, timeout=10, check=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return out or None


def _slugify(name: str) -> str:
    s = name.lower().replace("'", "").replace("\u2019", "")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return re.sub(r"-+", "-", s).strip("-") or "item"


def detect_image_mime(raw: bytes) -> str | None:
    """Identify image MIME type from file header magic bytes (Suno-allowed types only)."""
    if len(raw) >= 8 and raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(raw) >= 3 and raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if len(raw) >= 2 and raw[:2] == b"BM":
        return "image/bmp"
    return None


def resolve_provider(requested: str) -> tuple[str, str]:
    """Resolve `--provider` (`auto` honors env, then API keys, then `agy`, then `manual`)."""
    req = requested.strip().lower()
    if req != "auto":
        return req, "explicit"
    env_pref = os.environ.get("SUNO_VISUALS_IMAGE_PROVIDER", "").strip().lower()
    if env_pref in ("agy", "gemini", "openai", "xai", "openai-compat", "manual"):
        return env_pref, "env:SUNO_VISUALS_IMAGE_PROVIDER"
    # A subscription the owner already pays for comes before per-image billing.
    if shutil.which("agy"):
        return "agy", "auto:agy_on_path"
    if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
        return "gemini", "auto:GEMINI_API_KEY"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai", "auto:OPENAI_API_KEY"
    if os.environ.get("XAI_API_KEY"):
        return "xai", "auto:XAI_API_KEY"
    return "manual", "auto:no_api_key_fallback_manual"


def inside_agy() -> bool:
    """True when this script runs inside an Antigravity session (an `agy`
    process among its ancestors), where Antigravity's own image-generator does
    the drawing. `SUNO_AGY_HEADLESS=1` says no (drive agy headless anyway),
    `=0` says yes (write the brief only)."""
    forced = os.environ.get("SUNO_AGY_HEADLESS", "").strip()
    if forced in ("0", "1"):
        return forced == "0"
    pid = os.getppid()
    for _ in range(64):
        if pid <= 1:
            return False
        try:
            comm = Path(f"/proc/{pid}/comm").read_text(encoding="utf-8").strip()
            stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
        except OSError:
            return False  # no /proc (macOS, Windows): drive agy headless
        if comm == "agy":
            return True
        try:
            pid = int(stat.rsplit(")", 1)[1].split()[1])
        except (IndexError, ValueError):
            return False
    return False


def generate_via_agy(
    prompt: str,
    *,
    aspect: str,
    model: str | None = None,
    timeout: int = 600,
    agy_bin: str | None = None,
    ref_images: list[Path] | None = None,
) -> tuple[bytes, str]:
    """Draw one image with Antigravity's image generation, driving `agy -p`
    headless in an empty folder (so no project instructions load), and return
    its bytes. Reference images are named by absolute path for agy to open.
    Raises RuntimeError when agy is missing, fails or saves nothing."""
    exe = agy_bin or os.environ.get("SUNO_AGY_BIN") or shutil.which("agy")
    if not exe:
        raise RuntimeError("`agy` (Antigravity CLI) not found on PATH.")
    with tempfile.TemporaryDirectory(prefix="suno-agy-image-") as work:
        target = Path(work) / "image.png"
        refs = [str(Path(r).resolve()) for r in (ref_images or [])]
        ref_note = (
            "Give your image generation tool these reference images as input, and follow them "
            "for the likeness and look the prompt asks to match: " + ", ".join(refs) + " .\n\n"
            if refs else ""
        )
        ask = (
            ref_note
            + "Use your image generation tool to create exactly one image and save it to "
            f"{target} . Aspect ratio {aspect}. Image prompt:\n\n{prompt}\n\n"
            "Do nothing else. Reply with only the saved path."
        )
        cmd = [exe, "-p", ask, "--mode", "accept-edits", "--output-format", "json",
               "--disable-slash-commands", "--print-timeout", f"{timeout}s"]
        if model:
            cmd += ["--model", model]
        try:
            proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=timeout + 30)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"agy timed out after {timeout}s without an image.")
        except OSError as exc:
            raise RuntimeError(f"Failed to launch agy ({exe}): {exc.strerror or exc}")
        saved = [f for f in Path(work).iterdir() if f.is_file() and f.suffix.lower() in ALLOWED_EXTS]
        if not saved:
            detail = (proc.stderr or proc.stdout or "").strip()[-400:]
            raise RuntimeError(f"agy saved no image (exit {proc.returncode}). {detail}".strip())
        raw = (target if target.is_file() else saved[0]).read_bytes()
        if not detect_image_mime(raw):
            raise RuntimeError("agy saved a file that is not a PNG, JPEG, WebP or BMP image.")
        return raw, f"agy:{model or 'default'}"


def compose_shot_prompt(plan: dict[str, Any], shot: dict[str, Any]) -> str:
    """Build a self-contained single-frame visual prompt from Style Bible + cast/set + shot."""
    style = plan.get("style") or plan.get("style_bible") or {}
    chars_by_name = {
        str(c.get("name")): str(c.get("description") or "").strip()
        for c in (plan.get("characters") or [])
        if isinstance(c, dict) and c.get("name")
    }
    sets_by_name = {
        str(st.get("name")): str(st.get("description") or "").strip()
        for st in (plan.get("sets") or [])
        if isinstance(st, dict) and st.get("name")
    }

    parts: list[str] = []
    aspect = str(plan.get("aspect") or "16:9")
    parts.append(f"Single cinematic {aspect} still frame.")

    if isinstance(style, dict):
        if style.get("medium"):
            parts.append(f"Visual style: {style['medium']}.")
        if style.get("palette"):
            parts.append(f"Color palette and lighting: {style['palette']}.")
    elif isinstance(style, str) and style.strip():
        parts.append(f"Visual style: {style.strip()}.")

    shot_prompt = str(shot.get("prompt") or "").strip()
    if shot_prompt:
        parts.append(f"Scene: {shot_prompt}")

    cited_chars = [str(c) for c in (shot.get("characters") or []) if str(c) in chars_by_name]
    if cited_chars:
        char_lines = [
            f"{name} ({chars_by_name[name]})" if chars_by_name[name] else name
            for name in cited_chars
        ]
        parts.append(f"Characters in frame: {'; '.join(char_lines)}.")

    set_name = str(shot.get("set") or "").strip()
    if set_name and set_name in sets_by_name:
        desc = sets_by_name[set_name]
        parts.append(f"Setting: {set_name} ({desc})." if desc else f"Setting: {set_name}.")

    avoid = style.get("avoid") if isinstance(style, dict) else None
    if avoid:
        parts.append(f"Strict avoids: {avoid}.")

    return " ".join(parts)


def _http_post_json(
    url: str,
    payload: dict[str, Any],
    *,
    headers: dict[str, str],
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:500]
        except OSError:
            pass
        raise RuntimeError(f"HTTP {exc.code} from {url}: {err_body or exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error calling {url}: {exc.reason}") from exc
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Non-JSON response from {url}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError(f"Unexpected JSON root from {url}")
    return parsed


def _http_get_json(url: str, *, headers: dict[str, str] | None = None, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> dict[str, Any]:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} listing models: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error listing models: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Non-JSON model list: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError("Unexpected JSON root in model list.")
    return parsed


def _version_key(model_id: str) -> tuple[Any, ...]:
    """Rank model ids without dates: higher version numbers first, then `pro` over
    lighter tiers, then stable over preview/experimental."""
    nums = tuple(float(n) for n in re.findall(r"\d+(?:\.\d+)?", model_id))
    tier = 1 if "pro" in model_id else 0
    stable = 0 if re.search(r"preview|exp", model_id) else 1
    return (nums, tier, stable)


def pick_image_model(provider: str, listing: dict[str, Any]) -> tuple[str | None, str | None]:
    """From a provider's model list, the image model to call and (Gemini only) an Imagen
    fallback. Gemini lists no dates, so its ids rank by `_version_key`; OpenAI and xAI rank
    by the `created` timestamp they list."""
    if provider == "gemini":
        native, imagen = [], []
        for m in listing.get("models") or []:
            name = str(m.get("name") or "").removeprefix("models/")
            methods = m.get("supportedGenerationMethods") or []
            if "image" in name and "generateContent" in methods and not name.startswith("imagen"):
                native.append(name)
            elif name.startswith("imagen") and "predict" in methods:
                imagen.append(name)
        best = max(native, key=_version_key, default=None)
        fallback = max(imagen, key=_version_key, default=None)
        return (best or fallback), (fallback if best else None)
    data = [m for m in listing.get("data") or [] if isinstance(m, dict) and m.get("id")]
    if provider == "openai":
        cands = [m for m in data if str(m["id"]).startswith("gpt-image")] or [
            m for m in data if str(m["id"]).startswith("dall-e")
        ]
    else:
        cands = [m for m in data if "image" in str(m["id"]) and "vision" not in str(m["id"])]
    best = max(cands, key=lambda m: (int(m.get("created") or 0), _version_key(str(m["id"]))), default=None)
    return (str(best["id"]) if best else None), None


def discover_image_model(provider: str, *, base: str, api_key: str, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> tuple[str, str | None]:
    """Ask the provider which image models this key can use. Raises RuntimeError naming how
    to choose one by hand when the list cannot be read or holds no image model."""
    env_var = MODEL_ENV[provider]
    if provider == "gemini":
        url = f"{base}/v1beta/models?pageSize=1000&key={urllib.parse.quote(api_key, safe='')}"
        shown, headers = f"{base}/v1beta/models", {}
    else:
        url = shown = f"{base}/models"
        headers = {"Authorization": f"Bearer {api_key}"}
    hint = f"pass --model <id> or set {env_var}; the ids this key can use are listed at GET {shown}"
    try:
        listing = _http_get_json(url, headers=headers, timeout=timeout)
    except RuntimeError as exc:
        raise RuntimeError(f"Could not list {provider} models ({exc}); {hint}.") from exc
    model, fallback = pick_image_model(provider, listing)
    if not model:
        raise RuntimeError(f"No image model in {provider}'s model list; {hint}.")
    return model, fallback


def _http_get_bytes(url: str, *, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> bytes:
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except (urllib.error.HTTPError, urllib.error.URLError) as exc:
        raise RuntimeError(f"Failed downloading generated image URL ({url}): {exc}") from exc


def _extract_gemini_image_bytes(resp: dict[str, Any]) -> bytes:
    """Extract image bytes from either Gemini generateContent or Imagen predict responses."""
    for cand in resp.get("candidates") or []:
        content = cand.get("content") or {}
        for part in content.get("parts") or []:
            inline = part.get("inlineData") or part.get("inline_data")
            if isinstance(inline, dict) and inline.get("data"):
                return base64.b64decode(inline["data"])
    for pred in resp.get("predictions") or []:
        b64 = pred.get("bytesBase64Encoded") or pred.get("image", {}).get("imageBytes")
        if b64:
            return base64.b64decode(b64)
    raise RuntimeError("Gemini response contained no image payload.")


def _extract_openai_style_image_bytes(resp: dict[str, Any], *, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> bytes:
    data = resp.get("data")
    if isinstance(data, list) and data and isinstance(data[0], dict):
        item = data[0]
        if item.get("b64_json"):
            return base64.b64decode(item["b64_json"])
        if item.get("url"):
            return _http_get_bytes(str(item["url"]), timeout=timeout)
    raise RuntimeError("Image API response contained neither `data[0].b64_json` nor `data[0].url`.")


def generate_via_gemini(
    prompt: str,
    *,
    aspect: str,
    model: str | None = None,
    ref_images: list[Path] | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> tuple[bytes, str]:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY (or GOOGLE_API_KEY) for `--provider gemini`.")

    base = os.environ.get("SUNO_GEMINI_API_BASE", DEFAULT_GEMINI_BASE).rstrip("/")
    explicit = model or os.environ.get(MODEL_ENV["gemini"])
    if explicit:
        chosen, fallback = explicit, None
    else:
        chosen, fallback = discover_image_model("gemini", base=base, api_key=api_key, timeout=timeout)
    headers = {"Content-Type": "application/json"}

    def _call_generate_content(model_id: str) -> bytes:
        parts: list[dict[str, Any]] = []
        for rp in (ref_images or []):
            if rp.is_file():
                raw_ref = rp.read_bytes()
                mime = detect_image_mime(raw_ref)
                if mime:
                    parts.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(raw_ref).decode("ascii")}})
        parts.append({"text": prompt})
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "responseModalities": ["IMAGE"],
                "imageConfig": {"aspectRatio": aspect},
            },
        }
        url = f"{base}/v1beta/models/{urllib.parse.quote(model_id, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        resp = _http_post_json(url, payload, headers=headers, timeout=timeout)
        return _extract_gemini_image_bytes(resp)

    def _call_imagen_predict(model_id: str) -> bytes:
        payload = {
            "instances": [{"prompt": prompt}],
            "parameters": {"sampleCount": 1, "aspectRatio": aspect},
        }
        url = f"{base}/v1beta/models/{urllib.parse.quote(model_id, safe='')}:predict?key={urllib.parse.quote(api_key, safe='')}"
        resp = _http_post_json(url, payload, headers=headers, timeout=timeout)
        return _extract_gemini_image_bytes(resp)

    if chosen.startswith("imagen-"):
        if ref_images:
            raise RuntimeError(f"`{chosen}` can't take reference images; choose a Gemini image model with `--model`.")
        return _call_imagen_predict(chosen), chosen

    try:
        return _call_generate_content(chosen), chosen
    except RuntimeError as primary_err:
        if not fallback or ref_images:
            raise
        try:
            return _call_imagen_predict(fallback), fallback
        except RuntimeError as fb_err:
            raise RuntimeError(f"Primary `{chosen}` failed ({primary_err}); fallback `{fallback}` failed ({fb_err})") from fb_err


def generate_via_openai(
    prompt: str,
    *,
    aspect: str,
    model: str | None = None,
    quality: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> tuple[bytes, str]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Set OPENAI_API_KEY for `--provider openai`.")
    base = os.environ.get("SUNO_OPENAI_API_BASE", DEFAULT_OPENAI_BASE).rstrip("/")
    chosen = model or os.environ.get(MODEL_ENV["openai"]) or discover_image_model(
        "openai", base=base, api_key=api_key, timeout=timeout
    )[0]
    payload: dict[str, Any] = {
        "model": chosen,
        "prompt": prompt,
        "n": 1,
        "size": OPENAI_SIZE_BY_ASPECT.get(aspect, "1536x1024"),
    }
    if quality:
        payload["quality"] = quality
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    resp = _http_post_json(f"{base}/images/generations", payload, headers=headers, timeout=timeout)
    return _extract_openai_style_image_bytes(resp, timeout=timeout), chosen


def generate_via_xai(
    prompt: str,
    *,
    aspect: str,
    model: str | None = None,
    quality: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> tuple[bytes, str]:
    api_key = os.environ.get("XAI_API_KEY")
    if not api_key:
        raise RuntimeError("Set XAI_API_KEY for `--provider xai`.")
    base = os.environ.get("SUNO_XAI_API_BASE", DEFAULT_XAI_BASE).rstrip("/")
    chosen = model or os.environ.get(MODEL_ENV["xai"]) or discover_image_model(
        "xai", base=base, api_key=api_key, timeout=timeout
    )[0]
    payload: dict[str, Any] = {
        "model": chosen,
        "prompt": prompt,
        "n": 1,
        "aspect_ratio": aspect,
        "response_format": "b64_json",
    }
    if quality:
        payload["quality"] = quality
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    resp = _http_post_json(f"{base}/images/generations", payload, headers=headers, timeout=timeout)
    return _extract_openai_style_image_bytes(resp, timeout=timeout), chosen


def generate_via_openai_compat(
    prompt: str,
    *,
    aspect: str,
    base_url: str,
    api_key_env: str,
    model: str,
    quality: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> tuple[bytes, str]:
    api_key = os.environ.get(api_key_env)
    if not api_key:
        raise RuntimeError(f"Set {api_key_env} for `--provider openai-compat`.")
    payload: dict[str, Any] = {
        "model": model,
        "prompt": prompt,
        "n": 1,
        "size": OPENAI_SIZE_BY_ASPECT.get(aspect, "1536x1024"),
    }
    if quality:
        payload["quality"] = quality
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    resp = _http_post_json(f"{base_url.rstrip('/')}/images/generations", payload, headers=headers, timeout=timeout)
    return _extract_openai_style_image_bytes(resp, timeout=timeout), model


def _existing_frame_for_shot(out_dir: Path, shot_id: str) -> Path | None:
    for ext in ALLOWED_EXTS:
        cand = out_dir / f"{shot_id}{ext}"
        if cand.is_file():
            return cand
    return None


def _save_image_bytes(out_dir: Path, stem: str, raw: bytes) -> tuple[Path, str]:
    mime = detect_image_mime(raw)
    if not mime or mime not in ALLOWED_IMAGE_MIMES:
        raise RuntimeError("Generated payload is not a valid PNG/JPEG/WebP/BMP image.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise RuntimeError(f"Generated image exceeds Suno's 10 MB upload cap ({len(raw)} bytes).")
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = ALLOWED_IMAGE_MIMES[mime]
    # Remove stale files with another extension for the same stem so scan stays unambiguous
    for old_ext in ALLOWED_EXTS:
        old_path = out_dir / f"{stem}{old_ext}"
        if old_ext != ext and old_path.is_file():
            old_path.unlink()
    target = out_dir / f"{stem}{ext}"
    target.write_bytes(raw)
    return target, mime


def _write_prompt_cards(
    plan: dict[str, Any],
    items: list[dict[str, Any]],
    out_dir: Path,
    provider: str,
) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    title = str(plan.get("title") or "Untitled Song")
    aspect = str(plan.get("aspect") or "16:9")

    md_lines = [
        f"# External Keyframe Prompt Cards — {title}",
        f"- **Aspect Ratio:** `{aspect}` · **Frames:** `{len(items)}` · **Target Folder:** `{out_dir}`",
        f"- **Mode:** `{provider}` (save each frame as `<shot_id>.png` or `.jpg` in `{out_dir}`, then run `external_frames.py scan` to validate and upload to Suno for `0` Visuals credits)",
        "",
    ]
    for it in items:
        md_lines.extend(
            [
                f"## `{it['shot_id']}` ({it['time_range']}, {it['duration_s']}s — {it['section']})",
                f"- **Save as:** `{it['suggested_path']}`",
                "",
                "```text",
                it["prompt"],
                "```",
                "",
            ]
        )

    cards_path = out_dir / "prompt-cards.md"
    cards_path.write_text("\n".join(md_lines), encoding="utf-8")

    manifest_path = out_dir / "frames-manifest.json"
    manifest_payload = {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "title": title,
        "aspect": aspect,
        "provider": provider,
        "out_dir": str(out_dir),
        "items": items,
    }
    manifest_path.write_text(json.dumps(manifest_payload, indent=2) + "\n", encoding="utf-8")
    return cards_path, manifest_path


def scan_frames_dir(plan: dict[str, Any], frames_dir: Path) -> dict[str, Any]:
    """Match local image files in `frames_dir` to `plan.json` shots and validate Suno upload limits."""
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        fail("Plan has no `shots` list.")
    if not frames_dir.is_dir():
        fail(f"Frames directory does not exist: {frames_dir}")

    matched: list[dict[str, Any]] = []
    missing: list[str] = []
    blocked: list[str] = []

    for idx, s in enumerate(shots, start=1):
        sid = str(s.get("shot_id") or f"shot-{idx:02d}")
        candidates: list[Path] = []
        for stem in (sid, f"{idx:02d}", str(idx)):
            for ext in ALLOWED_EXTS:
                p = frames_dir / f"{stem}{ext}"
                if p.is_file() and p not in candidates:
                    candidates.append(p)

        if not candidates:
            missing.append(sid)
            continue

        chosen = candidates[0]
        raw = chosen.read_bytes()
        size_bytes = len(raw)
        mime = detect_image_mime(raw)
        if not mime:
            blocked.append(f"{sid} ({chosen.name}): unrecognized image format (Suno accepts PNG, JPEG, WebP, BMP).")
            continue
        if size_bytes > MAX_UPLOAD_BYTES:
            blocked.append(f"{sid} ({chosen.name}): {size_bytes} bytes exceeds Suno's 10 MB upload limit.")
            continue

        matched.append(
            {
                "shot_id": sid,
                "suno_shot_id": s.get("suno_shot_id"),
                "file": str(chosen),
                "bytes": size_bytes,
                "content_type": mime,
                "visuals_upload_create_arguments": {
                    "bytes": size_bytes,
                    "content_type": mime,
                },
            }
        )

    title = str(plan.get("title") or "Untitled")
    seed = f"{title}:{len(matched)}:{','.join(m['shot_id'] for m in matched)}"
    idem = f"ext-upload-{hashlib.sha256(seed.encode('utf-8')).hexdigest()[:16]}"

    status = "blocked" if blocked or not matched else "ready"
    return {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "frames_dir": str(frames_dir),
        "total_shots": len(shots),
        "matched_count": len(matched),
        "missing_shots": missing,
        "blocked": blocked,
        "visuals_credits_cost": 0,
        "uploads": matched,
        "sequence_update_skeleton": {
            "tool": "sequence-update",
            "arguments": {
                "id": plan.get("sequence_id") or "<sequence_id>",
                "idempotency_key": idem,
                "shots": [
                    {
                        "shot_id": m["suno_shot_id"] or f"<suno_shot_id:{m['shot_id']}>",
                        "asset_id": f"<uploaded_asset_id:{m['shot_id']}>",
                    }
                    for m in matched
                ],
            },
        },
        "notes": [
            "Upload each file sequentially: visuals-upload-create -> `external_frames.py upload-cmd` (run the curl it prints) -> visuals-upload-complete -> visuals-wait.",
            "First upload on an account returns 403 upload_consent_required until the user accepts Suno's upload notice once at https://suno.com/create/visuals?visual_upload_notice=1.",
            "All upload, sequence-update, and sequence-export calls cost 0 Suno Visuals credits.",
        ],
    }


def compose_cover_prompt(
    *,
    title: str,
    prompt: str,
    kind: str = "song",
    aspect: str = "1:1",
    style: str | None = None,
    avoid: str | None = None,
) -> str:
    """Build a self-contained square cover-art prompt for a song or album."""
    label = "album cover artwork" if kind == "album" else "single song cover artwork"
    parts = [f"Square {aspect} {label} for \"{title}\"."]
    if style and style.strip():
        parts.append(f"Visual style: {style.strip()}.")
    parts.append(f"Artwork concept: {prompt.strip()}")
    default_avoid = "No garbled AI text, no watermarks, no borders or mockups"
    parts.append(f"Strict avoids: {avoid.strip() if avoid and avoid.strip() else default_avoid}.")
    return " ".join(parts)


def scan_cover_file(
    cover_path: Path,
    *,
    song_ids: list[str] | None = None,
    kind: str = "song",
) -> dict[str, Any]:
    """Validate a local cover image against Suno upload limits and emit upload + audio-edit plan."""
    if not cover_path.is_file():
        fail(f"Cover image file does not exist: {cover_path}")

    raw = cover_path.read_bytes()
    size_bytes = len(raw)
    mime = detect_image_mime(raw)
    blocked: list[str] = []
    if not mime:
        blocked.append(f"{cover_path.name}: unrecognized image format (Suno accepts PNG, JPEG, WebP, BMP).")
    if size_bytes > MAX_UPLOAD_BYTES:
        blocked.append(f"{cover_path.name}: {size_bytes} bytes exceeds Suno's 10 MB upload limit.")

    ids = [s.strip() for s in (song_ids or []) if s.strip()]
    status = "blocked" if blocked else "ready"
    notes = [
        "Confirm the user has reviewed and approved the local cover image before uploading.",
        "Upload sequentially: visuals-upload-create -> `external_frames.py upload-cmd` (run the curl it prints) -> visuals-upload-complete -> visuals-wait (0 Suno Visuals credits).",
        "First upload on an account returns 403 upload_consent_required until accepted once in the host uploader or at https://suno.com/create/visuals?visual_upload_notice=1.",
        "Apply to one or more songs via `audio-edit` (`cover_image_id`: the ready image `ast_...` ID); if Suno refuses an uploaded ID, hand the approved file over for suno.com's cover picker.",
    ]
    if kind == "album":
        notes.append(
            "Suno MCP has no album-edit or playlist-cover tool: upload the local cover file manually on suno.com for the Album/Playlist container cover, and optionally run the `audio-edit` calls below to stamp the same cover onto each track."
        )

    return {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "kind": kind,
        "file": str(cover_path),
        "bytes": size_bytes,
        "content_type": mime,
        "blocked": blocked,
        "visuals_credits_cost": 0,
        "visuals_upload_create_arguments": (
            {"bytes": size_bytes, "content_type": mime} if not blocked else None
        ),
        "audio_edit_calls": [
            {
                "tool": "audio-edit",
                "arguments": {
                    "id": sid,
                    "cover_image_id": "<uploaded_asset_id>",
                },
            }
            for sid in ids
        ],
        "notes": notes,
    }


def _run_provider_image(
    provider: str,
    prompt: str,
    *,
    aspect: str,
    model: str | None,
    quality: str | None,
    base_url: str | None,
    api_key_env: str,
    timeout: int,
    ref_images: list[Path] | None = None,
) -> tuple[bytes, str]:
    if ref_images and provider not in ("agy", "gemini"):
        raise RuntimeError(f"`--reference` works with `--provider agy` or `gemini`; `{provider}` can't take reference images.")
    if provider == "agy":
        return generate_via_agy(prompt, aspect=aspect, model=model, timeout=max(timeout, 600), ref_images=ref_images)
    if provider == "gemini":
        return generate_via_gemini(prompt, aspect=aspect, model=model, timeout=timeout, ref_images=ref_images)
    if provider == "openai":
        return generate_via_openai(prompt, aspect=aspect, model=model, quality=quality, timeout=timeout)
    if provider == "xai":
        return generate_via_xai(prompt, aspect=aspect, model=model, quality=quality, timeout=timeout)
    if provider == "openai-compat":
        return generate_via_openai_compat(
            prompt,
            aspect=aspect,
            base_url=str(base_url),
            api_key_env=api_key_env,
            model=str(model),
            quality=quality,
            timeout=timeout,
        )
    raise RuntimeError(f"Unsupported provider: {provider}")


def build_upload_cmd(upload: dict[str, Any], file_path: Path) -> dict[str, Any]:
    """The curl argv that POSTs `file_path` to the presigned form a `visuals-upload-create`
    result returns: every form field first (as `--form-string`, so no value is read as a
    file reference), the file last, as the storage service requires."""
    for key in ("result", "upload"):
        if isinstance(upload.get(key), dict) and not upload.get("upload_url"):
            upload = upload[key]
    url = upload.get("upload_url") or upload.get("url")
    fields = upload.get("upload_fields") or upload.get("fields") or {}
    if not url:
        raise ValueError("visuals-upload-create result has no `upload_url`.")
    if not isinstance(fields, dict):
        raise ValueError("`upload_fields` must be an object of form fields.")
    if not file_path.is_file():
        raise ValueError(f"File to upload does not exist: {file_path}")
    argv = ["curl", "-fsS", "-X", "POST", str(url)]
    for key, value in fields.items():
        argv += ["--form-string", f"{key}={value}"]
    argv += ["-F", f"file=@{file_path}"]
    return {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "status": "ready",
        "asset_id": upload.get("asset_id") or upload.get("id"),
        "file": str(file_path),
        "argv": argv,
        "shell": " ".join(shlex.quote(a) for a in argv),
        "next_step": "Run it, then call `visuals-upload-complete` and `visuals-wait` with the asset id.",
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Generate or validate external storyboard keyframes and song/album covers for 0-credit Suno Visuals uploads."
    )
    sub = p.add_subparsers(dest="command", required=True)

    gn = sub.add_parser("generate", help="Generate frames (or emit agy/manual prompt cards) from plan.json.")
    gn.add_argument("--plan", required=True, help="Path to storyboard plan.json.")
    gn.add_argument("--out-dir", default=None, help="Output folder for frames (default: <plan_dir>/frames).")
    gn.add_argument("--shots", default=None, help="Optional comma-separated shot_ids to generate (e.g. shot-11,shot-12).")
    gn.add_argument(
        "--provider",
        choices=("auto", "agy", "gemini", "openai", "xai", "openai-compat", "manual"),
        default="auto",
        help="Image provider backend (default: auto).",
    )
    gn.add_argument("--model", default=None, help="Override provider model ID.")
    gn.add_argument("--base-url", default=None, help="Base URL for `--provider openai-compat` (e.g. https://.../v1).")
    gn.add_argument("--api-key-env", default="OPENAI_API_KEY", help="Env var holding API key for `openai-compat`.")
    gn.add_argument("--quality", default=None, help="Optional quality tier for OpenAI/xAI (e.g. low, medium, high).")
    gn.add_argument("--overwrite", action="store_true", help="Regenerate frames even if a file already exists.")
    gn.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS, help="Per-image HTTP timeout in seconds.")
    gn.add_argument("--format", choices=("json", "text"), default="json")
    gn.add_argument("-o", "--output", default=None)

    cv = sub.add_parser("cover", help="Generate a local song or album cover (or emit agy/manual brief) for user review before uploading.")
    cv.add_argument("--title", required=True, help="Song or album title.")
    cv.add_argument("--prompt", required=True, help="Visual concept for the cover artwork.")
    cv.add_argument("--kind", choices=("song", "album"), default="song", help="Cover target type (default: song).")
    cv.add_argument("--style", default=None, help="Optional visual style / medium / palette note.")
    cv.add_argument("--avoid", default=None, help="Optional avoids override.")
    cv.add_argument("--aspect", choices=("1:1", "16:9", "9:16"), default="1:1", help="Cover aspect ratio (default: 1:1).")
    cv.add_argument("--out-dir", default="docs/covers", help="Local directory where the cover is saved for review.")
    cv.add_argument("--song-ids", default=None, help="Optional comma-separated Suno song clip UUIDs to attach via `audio-edit` after approval.")
    cv.add_argument("--reference", action="append", default=[], metavar="IMAGE", help="Reference image the cover follows (a face to caricature, a look to match); repeatable. agy and gemini only. Crop a group photo to the one subject first.")
    cv.add_argument(
        "--provider",
        choices=("auto", "agy", "gemini", "openai", "xai", "openai-compat", "manual"),
        default="auto",
        help="Image provider backend (default: auto).",
    )
    cv.add_argument("--model", default=None, help="Override provider model ID.")
    cv.add_argument("--base-url", default=None, help="Base URL for `--provider openai-compat`.")
    cv.add_argument("--api-key-env", default="OPENAI_API_KEY", help="Env var holding API key for `openai-compat`.")
    cv.add_argument("--quality", default=None, help="Optional quality tier for OpenAI/xAI.")
    cv.add_argument("--overwrite", action="store_true", help="Regenerate cover even if a file already exists.")
    cv.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS, help="HTTP timeout in seconds.")
    cv.add_argument("--format", choices=("json", "text"), default="json")
    cv.add_argument("-o", "--output", default=None)

    sc = sub.add_parser("scan", help="Validate local frames or a local cover image against Suno upload limits and emit upload plan.")
    sc.add_argument("--plan", default=None, help="Path to storyboard plan.json (for multi-frame scans).")
    sc.add_argument("--frames-dir", default=None, help="Directory with local frames (default: <plan_dir>/frames).")
    sc.add_argument("--cover", default=None, help="Single local cover image file to validate for Suno upload / audio-edit.")
    sc.add_argument("--song-ids", default=None, help="Optional comma-separated Suno song clip UUIDs (used with --cover).")
    sc.add_argument("--kind", choices=("song", "album"), default="song", help="Cover target type when using --cover.")
    sc.add_argument("--format", choices=("json", "text"), default="json")
    sc.add_argument("-o", "--output", default=None)

    uc = sub.add_parser("upload-cmd", help="Emit the exact curl argv that uploads a file to a `visuals-upload-create` presigned form.")
    uc.add_argument("--upload-json", required=True, help="File holding the `visuals-upload-create` result JSON.")
    uc.add_argument("--file", required=True, help="Image or MP4 to upload.")

    return p


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "cover":
        out_dir = Path(args.out_dir)
        slug = _slugify(args.title)
        stem = f"{slug}-cover"
        provider, provider_source = resolve_provider(args.provider)
        if provider == "openai-compat" and (not args.base_url or not args.model):
            fail("`--provider openai-compat` requires both `--base-url` and `--model`.")

        full_prompt = compose_cover_prompt(
            title=args.title,
            prompt=args.prompt,
            kind=args.kind,
            aspect=args.aspect,
            style=args.style,
            avoid=args.avoid,
        )
        song_ids = [s.strip() for s in (args.song_ids or "").split(",") if s.strip()]
        references: list[Path] = []
        for ref in args.reference:
            rp = Path(ref).expanduser()
            if not rp.is_file():
                fail(f"Reference image not found: {ref}")
            if not detect_image_mime(rp.read_bytes()):
                fail(f"Reference is not a PNG, JPEG, WebP or BMP image: {ref}")
            references.append(rp.resolve())

        if provider == "manual" or (provider == "agy" and inside_agy()):
            out_dir.mkdir(parents=True, exist_ok=True)
            suggested = out_dir / f"{stem}.png"
            card_path = out_dir / f"{stem}-prompt.md"
            manifest_path = out_dir / f"{stem}-manifest.json"
            card_path.write_text(
                "\n".join(
                    [
                        f"# Cover Art Prompt — {args.title} ({args.kind})",
                        f"- **Aspect:** `{args.aspect}` · **Save for review as:** `{suggested}`",
                        f"- **Provider mode:** `{provider}` (`0` Suno Visuals credits)",
                        *([f"- **Reference images (give these to the image tool with the prompt):** " + ", ".join(f"`{r}`" for r in references)] if references else []),
                        "",
                        "```text",
                        full_prompt,
                        "```",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            manifest_path.write_text(
                json.dumps(
                    {
                        "script": SCRIPT_NAME,
                        "version": VERSION,
                        "title": args.title,
                        "kind": args.kind,
                        "aspect": args.aspect,
                        "provider": provider,
                        "prompt": full_prompt,
                        "suggested_path": str(suggested),
                        "song_ids": song_ids,
                        "references": [str(r) for r in references],
                        "review_required": True,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            next_step = (
                f"Generate the cover with Antigravity's `image-generator` subagent, save to `{suggested}`, present it locally for user review, then run `external_frames.py scan --cover <file>` once approved."
                if provider == "agy"
                else f"Generate the cover with your preferred image tool using `{card_path}`, save to `{suggested}`, review locally, then run `external_frames.py scan --cover <file>`."
            )
            envelope = {
                "script": SCRIPT_NAME,
                "version": VERSION,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": "pass",
                "kind": args.kind,
                "provider": provider,
                "provider_source": provider_source,
                "prompt_card": str(card_path),
                "manifest": str(manifest_path),
                "suggested_path": str(suggested),
                "review_required": True,
                "visuals_credits_cost": 0,
                "next_step": next_step,
            }
            win = windows_path(card_path)
            if win:
                envelope["windows_path"] = win
            out_text = (
                f"Prepared {args.kind} cover brief for {args.title} ({provider})\n- Prompt card: {card_path}\n- Next: {next_step}"
                if args.format == "text"
                else json.dumps(envelope, indent=2)
            )
            write_output(out_text, args.output)
            return

        existing = _existing_frame_for_shot(out_dir, stem)
        if existing and not args.overwrite:
            saved_path = existing
            mime = detect_image_mime(existing.read_bytes()) or "image/png"
            size_bytes = existing.stat().st_size
            used_model = args.model or provider
            gen_status = "skipped_existing"
        else:
            try:
                raw, used_model = _run_provider_image(
                    provider,
                    full_prompt,
                    aspect=args.aspect,
                    model=args.model,
                    quality=args.quality,
                    base_url=args.base_url,
                    api_key_env=args.api_key_env,
                    timeout=args.timeout,
                    ref_images=references,
                )
                saved_path, mime = _save_image_bytes(out_dir, stem, raw)
                size_bytes = len(raw)
                gen_status = "generated"
            except RuntimeError as exc:
                fail(str(exc))

        envelope = {
            "script": SCRIPT_NAME,
            "version": VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "pass",
            "result_status": gen_status,
            "kind": args.kind,
            "provider": provider,
            "provider_source": provider_source,
            "model": used_model,
            "file": str(saved_path),
            "content_type": mime,
            "bytes": size_bytes,
            "song_ids": song_ids,
            "references": [str(r) for r in references],
            "review_required": True,
            "visuals_credits_cost": 0,
            "next_step": f"Review `{saved_path}` locally first. Once approved, run `external_frames.py scan --cover \"{saved_path}\"` to prepare the 0-credit Suno upload.",
        }
        win = windows_path(saved_path)
        if win:
            envelope["windows_path"] = win
        out_text = (
            f"Saved {args.kind} cover locally for review ({gen_status}): {saved_path}\n" + (f"- Open from Windows: {envelope['windows_path']}\n" if "windows_path" in envelope else "") + f"- Provider: {provider} ({used_model}) · Suno Visuals credits: 0\n- Next: {envelope['next_step']}"
            if args.format == "text"
            else json.dumps(envelope, indent=2)
        )
        write_output(out_text, args.output)
        return

    if args.command == "upload-cmd":
        upload = _load_json(Path(args.upload_json), "upload-json")
        try:
            res = build_upload_cmd(upload, Path(args.file))
        except ValueError as exc:
            fail(str(exc))
        print(json.dumps(res, indent=2))
        return

    if args.command == "scan":
        if args.cover:
            song_ids = [s.strip() for s in (args.song_ids or "").split(",") if s.strip()]
            res = scan_cover_file(Path(args.cover), song_ids=song_ids, kind=args.kind)
            if args.format == "text":
                lines = [
                    f"External Cover Scan ({res['status']})",
                    f"- File: {res['file']} ({res['bytes']} bytes, {res['content_type']})",
                    f"- Suno Visuals credits to upload: 0",
                    f"- Song `audio-edit` targets: {len(res['audio_edit_calls'])}",
                ]
                if res["blocked"]:
                    lines.append("- Blocked:")
                    lines.extend(f"  - {b}" for b in res["blocked"])
                write_output("\n".join(lines), args.output)
            else:
                write_output(json.dumps(res, indent=2), args.output)
            if res["status"] != "ready":
                sys.exit(1)
            return

        if not args.plan:
            fail("`scan` requires either `--plan <plan.json>` or `--cover <image_file>`.")
        plan_path = Path(args.plan)
        plan = _load_json(plan_path, "plan")
        frames_dir = Path(args.frames_dir) if args.frames_dir else (plan_path.parent / "frames")
        res = scan_frames_dir(plan, frames_dir)
        if args.format == "text":
            lines = [
                f"External Frames Scan ({res['status']})",
                f"- Frames folder: {res['frames_dir']}",
                f"- Matched: {res['matched_count']}/{res['total_shots']} shots (0 Suno Visuals credits to upload + assemble)",
            ]
            if res["missing_shots"]:
                lines.append(f"- Missing shots: {', '.join(res['missing_shots'])}")
            if res["blocked"]:
                lines.append("- Blocked:")
                lines.extend(f"  - {b}" for b in res["blocked"])
            write_output("\n".join(lines), args.output)
        else:
            write_output(json.dumps(res, indent=2), args.output)
        if res["status"] != "ready":
            sys.exit(1)
        return

    # generate
    plan_path = Path(args.plan)
    plan = _load_json(plan_path, "plan")
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        fail("Plan has no `shots` list.")

    selected_filter = (
        {s.strip() for s in args.shots.split(",") if s.strip()} if args.shots else None
    )
    target_shots: list[dict[str, Any]] = []
    for idx, s in enumerate(shots, start=1):
        sid = str(s.get("shot_id") or f"shot-{idx:02d}")
        if selected_filter is None or sid in selected_filter:
            target_shots.append(s)

    if not target_shots:
        fail(f"No shots matched `--shots {args.shots}`.")

    out_dir = Path(args.out_dir) if args.out_dir else (plan_path.parent / "frames")
    aspect = str(plan.get("aspect") or "16:9")
    provider, provider_source = resolve_provider(args.provider)

    if provider == "openai-compat" and (not args.base_url or not args.model):
        fail("`--provider openai-compat` requires both `--base-url` and `--model`.")

    prompt_items = [
        {
            "shot_id": str(s.get("shot_id") or f"shot-{i:02d}"),
            "time_range": str(s.get("time_range") or ""),
            "duration_s": int(round(float(s.get("duration_s", 0)))),
            "section": str(s.get("section") or ""),
            "prompt": compose_shot_prompt(plan, s),
            "suggested_path": str(out_dir / f"{s.get('shot_id') or f'shot-{i:02d}'}.png"),
        }
        for i, s in enumerate(target_shots, start=1)
    ]

    if provider == "manual" or (provider == "agy" and inside_agy()):
        cards_path, manifest_path = _write_prompt_cards(plan, prompt_items, out_dir, provider)
        next_step = (
            "Invoke Antigravity's built-in `image-generator` subagent on each item in `frames-manifest.json`, then run `external_frames.py scan`."
            if provider == "agy"
            else "Generate frames with your preferred image tool using `prompt-cards.md`, save them in `out_dir`, then run `external_frames.py scan`."
        )
        envelope = {
            "script": SCRIPT_NAME,
            "version": VERSION,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "pass",
            "provider": provider,
            "provider_source": provider_source,
            "out_dir": str(out_dir),
            "prompt_cards": str(cards_path),
            "manifest": str(manifest_path),
            "shot_count": len(prompt_items),
            "visuals_credits_cost": 0,
            "next_step": next_step,
        }
        out_text = (
            f"Prepared {len(prompt_items)} external keyframe briefs ({provider})\n"
            f"- Prompt cards: {cards_path}\n"
            f"- Manifest: {manifest_path}\n"
            f"- Next: {next_step}"
            if args.format == "text"
            else json.dumps(envelope, indent=2)
        )
        write_output(out_text, args.output)
        return

    results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    for item in prompt_items:
        sid = item["shot_id"]
        existing = _existing_frame_for_shot(out_dir, sid)
        if existing and not args.overwrite:
            results.append(
                {
                    "shot_id": sid,
                    "status": "skipped_existing",
                    "file": str(existing),
                    "provider": provider,
                }
            )
            continue
        try:
            if provider == "agy":
                raw, used_model = generate_via_agy(
                    item["prompt"], aspect=aspect, model=args.model, timeout=max(args.timeout, 600)
                )
            elif provider == "gemini":
                raw, used_model = generate_via_gemini(
                    item["prompt"], aspect=aspect, model=args.model, timeout=args.timeout
                )
            elif provider == "openai":
                raw, used_model = generate_via_openai(
                    item["prompt"], aspect=aspect, model=args.model, quality=args.quality, timeout=args.timeout
                )
            elif provider == "xai":
                raw, used_model = generate_via_xai(
                    item["prompt"], aspect=aspect, model=args.model, quality=args.quality, timeout=args.timeout
                )
            elif provider == "openai-compat":
                raw, used_model = generate_via_openai_compat(
                    item["prompt"],
                    aspect=aspect,
                    base_url=args.base_url,
                    api_key_env=args.api_key_env,
                    model=args.model,
                    quality=args.quality,
                    timeout=args.timeout,
                )
            else:
                raise RuntimeError(f"Unsupported provider: {provider}")

            saved_path, mime = _save_image_bytes(out_dir, sid, raw)
            results.append(
                {
                    "shot_id": sid,
                    "status": "generated",
                    "file": str(saved_path),
                    "content_type": mime,
                    "bytes": len(raw),
                    "provider": provider,
                    "model": used_model,
                }
            )
        except RuntimeError as exc:
            errors.append({"shot_id": sid, "error": str(exc)})

    envelope = {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "pass" if not errors else "fail",
        "provider": provider,
        "provider_source": provider_source,
        "out_dir": str(out_dir),
        "generated_count": sum(1 for r in results if r["status"] == "generated"),
        "skipped_count": sum(1 for r in results if r["status"] == "skipped_existing"),
        "error_count": len(errors),
        "visuals_credits_cost": 0,
        "results": results,
        "errors": errors,
    }
    if args.format == "text":
        lines = [
            f"External Keyframes ({provider}): {envelope['generated_count']} generated, {envelope['skipped_count']} skipped, {envelope['error_count']} errors",
            f"- Output folder: {out_dir}",
            "- Suno Visuals credits spent: 0",
        ]
        for err in errors:
            lines.append(f"- ERROR {err['shot_id']}: {err['error']}")
        write_output("\n".join(lines), args.output)
    else:
        write_output(json.dumps(envelope, indent=2), args.output)

    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
