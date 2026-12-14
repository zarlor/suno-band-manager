#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Fast, cached version check for `uv` and the audio-analysis script packages.

Called during Mac's wake (`pre_activate.py`) to spot outdated tooling without
ever downloading wheels or slowing down a waking. It calls the network because
the newest release of a package is known only to PyPI; the call is one small
JSON read per package, at most once a day, and a wake without a network loses
nothing but the notice:

  - Installed versions are read locally in a few milliseconds (`uv --version`,
    plus dist-info metadata from the most recently used `uv` script cache
    environments for the audio-analysis scripts).
  - Latest PyPI versions are cached for 24 hours in
    `<sanctum>/memory/.tool-versions.json` (a dotfile, ignored by memory maps
    and sanctum validators).
  - When the cache is stale or missing, PyPI is queried in parallel with a
    short timeout (2.5 s). Offline or timed-out wakes degrade quietly to
    `status: "offline"` and never fail or block activation.
  - Nothing is ever upgraded automatically — outdated items include an
    on-demand upgrade hint (`uv self update`, or `uv run --upgrade <script>`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_TTL_SECONDS = 24 * 60 * 60  # 24 hours
DEFAULT_TIMEOUT_SECONDS = 2.5
CACHE_FILENAME = ".tool-versions.json"

# Fallback audio-analysis scripts and packages when the sibling
# suno-feedback-elicitor skill is not installed beside this skill.
AUDIO_SCRIPT_SLUGS = (
    "analyze-audio",
    "audio-deep-analysis",
    "tempo-detail",
    "chord-progression",
    "beat-grid",
    "section-map",
    "vocal-placement",
)
DEFAULT_AUDIO_PACKAGES = (
    "librosa",
    "numpy",
    "pyloudnorm",
    "beat-this",
    "torch",
    "demucs",
    "faster-whisper",
)
HEAVY_PACKAGES = frozenset({"torch", "demucs", "beat-this", "faster-whisper"})

_PEP723_RE = re.compile(r"(?m)^# /// script\s*\n((?:#(?: .*)?\n)*?)# ///\s*$")
_DEP_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")
_UV_VER_RE = re.compile(r"\buv\s+([0-9][^\s)]*)")
_PRERELEASE_RE = re.compile(r"(?:a|b|rc|alpha|beta|dev)\d*", re.IGNORECASE)


def _norm_pkg(name: str) -> str:
    """Normalize a PyPI package name for case/separator-insensitive matching."""
    return re.sub(r"[-_.]+", "-", name).strip("-").lower()


def _parse_version(version_str: str) -> tuple[tuple[int, ...], bool] | None:
    """Parse a PEP 440-style version into ((major, minor, ...), is_prerelease).

    Strips local version tags (e.g. `2.15.0+cu128` -> `2.15.0`) so CUDA wheel
    builds compare cleanly against PyPI base releases. Returns None if
    unparseable.
    """
    if not version_str or not isinstance(version_str, str):
        return None
    cleaned = version_str.strip().split("+", 1)[0]
    cleaned = re.sub(r"\.post\d+$", "", cleaned, flags=re.IGNORECASE)
    is_pre = bool(_PRERELEASE_RE.search(cleaned))
    # Extract leading numeric dotted release segment (strip optional epoch N!)
    if "!" in cleaned:
        cleaned = cleaned.split("!", 1)[1]
    match = re.match(r"^(\d+(?:\.\d+)*)", cleaned)
    if not match:
        return None
    parts = tuple(int(p) for p in match.group(1).split("."))
    return parts, is_pre


def is_outdated(installed: str | None, latest: str | None) -> bool:
    """Return True when `latest` is a newer stable release than `installed`."""
    if not installed or not latest:
        return False
    inst = _parse_version(installed)
    lat = _parse_version(latest)
    if inst is None or lat is None:
        return False
    inst_nums, inst_pre = inst
    lat_nums, lat_pre = lat
    # Don't nag about PyPI pre-releases unless the user already runs one.
    if lat_pre and not inst_pre:
        return False
    max_len = max(len(inst_nums), len(lat_nums))
    inst_pad = inst_nums + (0,) * (max_len - len(inst_nums))
    lat_pad = lat_nums + (0,) * (max_len - len(lat_nums))
    if lat_pad != inst_pad:
        return lat_pad > inst_pad
    # Same numeric release: stable beats prerelease.
    return inst_pre and not lat_pre


def discover_audio_packages(skill_dir: Path) -> tuple[list[str], list[str]]:
    """Discover audio-analysis packages and script slugs from suno-feedback-elicitor.

    Reads PEP 723 `# /// script` headers from sibling audio scripts so the check
    stays in step with declared dependencies automatically. Falls back to
    DEFAULT_AUDIO_PACKAGES / AUDIO_SCRIPT_SLUGS when the sibling skill is absent.
    """
    scripts_dir = skill_dir.parent / "suno-feedback-elicitor" / "scripts"
    if not scripts_dir.is_dir():
        return list(DEFAULT_AUDIO_PACKAGES), list(AUDIO_SCRIPT_SLUGS)

    packages: list[str] = []
    seen_pkgs: set[str] = set()
    slugs: list[str] = []
    seen_slugs: set[str] = set()

    for script_path in sorted(scripts_dir.glob("*.py")):
        if script_path.name.startswith("_"):
            continue
        try:
            text = script_path.read_text(encoding="utf-8", errors="replace")[:4096]
        except OSError:
            continue
        match = _PEP723_RE.search(text)
        if not match:
            continue
        toml_body = "\n".join(
            line[2:] if line.startswith("# ") else line[1:]
            for line in match.group(1).splitlines()
        )
        try:
            meta = tomllib.loads(toml_body)
        except tomllib.TOMLDecodeError:
            continue
        deps = meta.get("dependencies") or []
        if not isinstance(deps, list) or not deps:
            continue
        # Only track audio/DSP scripts (exclude plain pyyaml-only helper scripts).
        parsed_names: list[str] = []
        for dep in deps:
            if not isinstance(dep, str):
                continue
            m = _DEP_NAME_RE.match(dep)
            if m:
                parsed_names.append(_norm_pkg(m.group(1)))
        non_yaml = [n for n in parsed_names if n != "pyyaml"]
        if not non_yaml:
            continue
        slug = script_path.stem.replace("_", "-")
        if slug not in seen_slugs:
            seen_slugs.add(slug)
            slugs.append(slug)
        for pkg in non_yaml:
            if pkg not in seen_pkgs:
                seen_pkgs.add(pkg)
                packages.append(pkg)

    if not packages:
        return list(DEFAULT_AUDIO_PACKAGES), list(AUDIO_SCRIPT_SLUGS)
    return packages, slugs


def detect_uv_version() -> str | None:
    """Return the installed `uv` version string (e.g. '0.12.13'), or None."""
    try:
        proc = subprocess.run(
            ["uv", "--version"],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    match = _UV_VER_RE.search(proc.stdout or "")
    return match.group(1) if match else None


def locate_uv_cache_dir() -> Path | None:
    """Locate `uv`'s cache directory quickly without walking it."""
    env_dir = os.environ.get("UV_CACHE_DIR")
    if env_dir:
        p = Path(env_dir).expanduser()
        return p if p.is_dir() else None
    # Check standard platform paths first (avoids spawning a subprocess on wake).
    candidates: list[Path] = []
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "uv" / "cache")
    elif sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Caches" / "uv")
    else:
        xdg = os.environ.get("XDG_CACHE_HOME")
        if xdg:
            candidates.append(Path(xdg) / "uv")
        candidates.append(Path.home() / ".cache" / "uv")
    for candidate in candidates:
        if (candidate / "environments-v2").is_dir():
            return candidate
    try:
        proc = subprocess.run(
            ["uv", "cache", "dir"],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            p = Path(proc.stdout.strip())
            if p.is_dir():
                return p
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _site_packages_dirs(env_dir: Path) -> list[Path]:
    """Return site-packages directories inside a uv virtual environment."""
    dirs: list[Path] = []
    lib_dir = env_dir / "lib"
    if lib_dir.is_dir():
        for py_dir in lib_dir.iterdir():
            sp = py_dir / "site-packages"
            if sp.is_dir():
                dirs.append(sp)
    win_sp = env_dir / "Lib" / "site-packages"
    if win_sp.is_dir():
        dirs.append(win_sp)
    return dirs


def _read_dist_version(dist_info_dir: Path) -> str | None:
    """Read the Version field from a .dist-info/METADATA file."""
    meta = dist_info_dir / "METADATA"
    if not meta.is_file():
        return None
    try:
        with meta.open("r", encoding="utf-8", errors="replace") as fh:
            for _ in range(30):
                line = fh.readline()
                if not line:
                    break
                if line.startswith("Version: "):
                    return line.split("Version: ", 1)[1].strip()
    except OSError:
        return None
    return None


def detect_cached_package_versions(
    packages: list[str],
    script_slugs: list[str],
    cache_dir: Path | None = None,
) -> dict[str, str]:
    """Read installed versions of `packages` from the newest uv cache env per script.

    Inspects only the most recently modified `environments-v2/<slug>-*` folder
    for each audio script — O(scripts), typically < 5 ms.
    """
    root = cache_dir if cache_dir is not None else locate_uv_cache_dir()
    if root is None:
        return {}
    envs_root = root / "environments-v2"
    if not envs_root.is_dir():
        return {}

    wanted = {_norm_pkg(p) for p in packages}
    # Index top-level entries once (one os.scandir call) and pick newest dir per slug.
    newest_by_slug: dict[str, tuple[float, Path]] = {}
    prefixes = tuple(f"{s}-" for s in script_slugs)
    try:
        with os.scandir(envs_root) as it:
            for entry in it:
                name = entry.name
                for slug, prefix in zip(script_slugs, prefixes):
                    if name.startswith(prefix) and entry.is_dir():
                        try:
                            mtime = entry.stat().st_mtime
                        except OSError:
                            mtime = 0.0
                        prev = newest_by_slug.get(slug)
                        if prev is None or mtime > prev[0]:
                            newest_by_slug[slug] = (mtime, Path(entry.path))
                        break
    except OSError:
        return {}

    versions: dict[str, str] = {}
    for _, env_dir in newest_by_slug.values():
        for sp in _site_packages_dirs(env_dir):
            try:
                with os.scandir(sp) as it:
                    for entry in it:
                        if not entry.name.endswith(".dist-info") or not entry.is_dir():
                            continue
                        pkg_part = entry.name.split("-", 1)[0]
                        norm = _norm_pkg(pkg_part)
                        if norm not in wanted:
                            continue
                        ver = _read_dist_version(Path(entry.path))
                        if not ver:
                            continue
                        prev_ver = versions.get(norm)
                        if prev_ver is None or is_outdated(prev_ver, ver):
                            versions[norm] = ver
            except OSError:
                continue
    return versions


def fetch_pypi_version(package: str, timeout: float = DEFAULT_TIMEOUT_SECONDS) -> str | None:
    """Fetch the latest version string for `package` from PyPI JSON API."""
    url = f"https://pypi.org/pypi/{package}/json"
    req = urllib.request.Request(url, headers={"User-Agent": "suno-band-manager-wake-check/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
        ver = (payload.get("info") or {}).get("version")
        return ver if isinstance(ver, str) and ver else None
    except (OSError, urllib.error.URLError, ValueError, json.JSONDecodeError):
        return None


def fetch_latest_versions(
    packages: list[str],
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    fetcher=None,
) -> dict[str, str]:
    """Fetch latest versions for `packages` in parallel with a short timeout."""
    if not packages:
        return {}
    fn = fetcher or (lambda pkg: fetch_pypi_version(pkg, timeout=timeout))
    results: dict[str, str] = {}
    workers = min(8, len(packages))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        future_map = {pool.submit(fn, pkg): pkg for pkg in packages}
        for fut, pkg in future_map.items():
            try:
                ver = fut.result(timeout=timeout + 1.0)
            except Exception:  # noqa: BLE001 — network/timeout must never break wake
                ver = None
            if ver:
                results[_norm_pkg(pkg)] = ver
    return results


def _read_cache(cache_path: Path | None) -> dict | None:
    if cache_path is None or not cache_path.is_file():
        return None
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8", errors="replace"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _write_cache(cache_path: Path | None, payload: dict) -> None:
    if cache_path is None or not cache_path.parent.is_dir():
        return
    try:
        cache_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except OSError:
        pass


def _upgrade_hint(pkg: str) -> str:
    if pkg == "uv":
        return "uv self update"
    if pkg in HEAVY_PACKAGES:
        return "pass --upgrade to uv run on a PyTorch audio script when ready (large wheel download)"
    return "pass --upgrade to uv run on an audio script when ready"


def check_tool_updates(
    sanctum: Path | None,
    skill_dir: Path,
    *,
    ttl_seconds: float = DEFAULT_TTL_SECONDS,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    now: float | None = None,
    offline: bool = False,
    uv_cache_dir: Path | None = None,
    uv_version_fn=None,
    fetcher=None,
) -> dict:
    """Check `uv` and cached audio-analysis packages against PyPI (with 24h cache).

    Returns a compact summary suitable for `pre_activate.py`'s state block:
      - status: "current" | "outdated" | "offline" | "skipped"
      - cached: bool (True when satisfied from the local TTL cache)
      - checked_at: ISO-8601 UTC timestamp of the version data, or None
      - checked: count of installed tools compared against PyPI
      - outdated: list of {"name", "installed", "latest", "upgrade"}
    """
    if os.environ.get("SUNO_SKIP_TOOL_CHECK") == "1":
        return {"status": "skipped", "cached": False, "checked_at": None, "checked": 0, "outdated": []}

    current_ts = time.time() if now is None else now
    audio_pkgs, script_slugs = discover_audio_packages(skill_dir)

    installed: dict[str, str] = {}
    uv_ver = (uv_version_fn or detect_uv_version)()
    if uv_ver:
        installed["uv"] = uv_ver
    installed.update(detect_cached_package_versions(audio_pkgs, script_slugs, cache_dir=uv_cache_dir))

    if not installed:
        return {"status": "current", "cached": False, "checked_at": None, "checked": 0, "outdated": []}

    cache_path = (sanctum / "memory" / CACHE_FILENAME) if sanctum is not None else None
    cache = _read_cache(cache_path)
    cache_ts = cache.get("checked_ts") if isinstance(cache, dict) else None
    cached_latest = cache.get("latest") if isinstance(cache, dict) and isinstance(cache.get("latest"), dict) else {}
    cache_fresh = (
        isinstance(cache_ts, (int, float))
        and (current_ts - cache_ts) < ttl_seconds
        and all(pkg in cached_latest for pkg in installed)
    )

    used_cache = False
    checked_at: str | None = None
    latest: dict[str, str] = {}

    if cache_fresh:
        used_cache = True
        latest = dict(cached_latest)
        checked_at = cache.get("checked_at") if isinstance(cache.get("checked_at"), str) else None
    elif offline or os.environ.get("SUNO_TOOL_CHECK_OFFLINE") == "1":
        if cached_latest:
            used_cache = True
            latest = dict(cached_latest)
            checked_at = cache.get("checked_at") if isinstance(cache.get("checked_at"), str) else None
        else:
            return {"status": "offline", "cached": False, "checked_at": None, "checked": 0, "outdated": []}
    else:
        fetched = fetch_latest_versions(sorted(installed), timeout=timeout, fetcher=fetcher)
        if fetched:
            latest = {**cached_latest, **fetched}
            checked_at = datetime.fromtimestamp(current_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            _write_cache(cache_path, {"checked_at": checked_at, "checked_ts": current_ts, "latest": latest})
        elif cached_latest:
            used_cache = True
            latest = dict(cached_latest)
            checked_at = cache.get("checked_at") if isinstance(cache.get("checked_at"), str) else None
        else:
            return {"status": "offline", "cached": False, "checked_at": None, "checked": 0, "outdated": []}

    outdated: list[dict] = []
    compared = 0
    for pkg in ("uv", *[p for p in audio_pkgs if p in installed]):
        inst_ver = installed.get(pkg)
        lat_ver = latest.get(pkg)
        if not inst_ver or not lat_ver:
            continue
        compared += 1
        if is_outdated(inst_ver, lat_ver):
            outdated.append({
                "name": pkg,
                "installed": inst_ver,
                "latest": lat_ver,
                "upgrade": _upgrade_hint(pkg),
            })

    status = "outdated" if outdated else ("current" if compared > 0 else "offline")
    return {
        "status": status,
        "cached": used_cache,
        "checked_at": checked_at,
        "checked": compared,
        "outdated": outdated,
    }


def format_warning(report: dict | None) -> str | None:
    """Format a one-line wake warning when any tracked tool is outdated."""
    if not report or not report.get("outdated"):
        return None
    parts = [f"{item['name']} {item['installed']} -> {item['latest']}" for item in report["outdated"]]
    uv_only = len(report["outdated"]) == 1 and report["outdated"][0]["name"] == "uv"
    if uv_only:
        hint = "run `uv self update`"
    elif any(item["name"] == "uv" for item in report["outdated"]):
        hint = "run `uv self update` and pass `--upgrade` to `uv run` on audio scripts when ready"
    else:
        hint = "pass `--upgrade` to `uv run` on audio scripts when ready"
    return f"Tool updates available: {', '.join(parts)} ({hint})."
