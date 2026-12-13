#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Keepers with no record: recent audio the memory never heard about.

A keeper downloaded into `docs/audio/<band-slug>/` is meant to leave a trail
the next session can find, whichever host or model does the next session:
a songbook entry, a decision-log entry, or a `memory/work/current.md` bullet.
When a session ends without writing one (a different host that kept its notes
in its own private store, a session that stopped without warning), the audio
is there and the story is not. This finds those files.

A file counts as recorded when any of these hold:

  - the band's songbook folder has an entry whose file name is the song's slug
  - its file name appears in the band's songbook, decision log or current.md
  - current.md has a `- **<title>**` bullet for the song
  - the band's decision log has a dated heading naming the song, dated no
    more than a day before the file changed

Only files changed in the last `days` days are checked (14 by default): an old
catalog predates this discipline, and flagging all of it would bury the one
file that just lost its story.

Stdlib only, so the wake can import it. Usage on its own:
    uv run {skill-root}/scripts/_keeper_records.py <project-root> [--days N] [--sanctum-dir PATH]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

AUDIO_SUFFIXES = {".mp3", ".wav", ".flac", ".m4a", ".ogg"}
DEFAULT_DAYS = 14
# A dated decision-log heading: "## 2026-12-11 — Harbor Lights keeper" or "### 2026-12-11 ...".
_LOG_HEADING = re.compile(r"^#{2,4}\s+(\d{4}-\d{2}-\d{2})\b(.*)$", re.MULTILINE)
_CURRENT_BULLET = re.compile(r"^\s*[-*]\s+\*\*(.+?)\*\*", re.MULTILINE)
# A trailing voice tag on a file name: "Harbor Lights-Ana" → "Harbor Lights".
_VOICE_TAG = re.compile(r"-[A-Za-z]{2,}$")


def _norm(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'")
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _folder(value: str | None, default: str, project_root: Path) -> Path:
    raw = (value or default).replace("{project-root}", str(project_root))
    path = Path(raw)
    return path if path.is_absolute() else project_root / path


def unrecorded_keepers(
    project_root: Path,
    sanctum: Path,
    *,
    songbook_folder: str | None = None,
    band_profiles_folder: str | None = None,
    days: int = DEFAULT_DAYS,
    today: dt.date | None = None,
) -> list[dict[str, str]]:
    """[{band, file, changed}] for recent keepers no record mentions, oldest first."""
    project_root = Path(project_root)
    audio_root = project_root / "docs" / "audio"
    if not audio_root.is_dir():
        return []
    songbook_root = _folder(songbook_folder, "docs/songbook", project_root)
    profiles_root = _folder(band_profiles_folder, "docs/band-profiles", project_root)
    today = today or dt.date.today()
    current = _read(Path(sanctum) / "memory" / "work" / "current.md")
    bullets = {_norm(m) for m in _CURRENT_BULLET.findall(current)}

    found: list[dict[str, str]] = []
    for band in sorted(p for p in audio_root.iterdir() if p.is_dir()):
        recent = []
        for f in sorted(band.iterdir()):
            if not f.is_file() or f.suffix.lower() not in AUDIO_SUFFIXES:
                continue
            changed = dt.date.fromtimestamp(f.stat().st_mtime)
            if (today - changed).days <= days:
                recent.append((f, changed))
        if not recent:
            continue
        songbook = songbook_root / band.name
        entries = sorted(songbook.glob("*.md")) if songbook.is_dir() else []
        entry_slugs = {_norm(p.stem) for p in entries}
        log_text = _read(profiles_root / f"{band.name}.decision-log.md")
        corpus = "\n".join([*(_read(p) for p in entries), log_text, current])
        headings = []
        for day, rest in _LOG_HEADING.findall(log_text):
            try:
                headings.append((dt.date.fromisoformat(day), _norm(rest)))
            except ValueError:
                continue
        for f, changed in recent:
            title = _norm(_VOICE_TAG.sub("", f.stem))
            if (
                title in entry_slugs
                or f.name in corpus
                or f.name.replace("'", "’") in corpus
                or title in bullets
                or any(day >= changed - dt.timedelta(days=1) and title and title in rest for day, rest in headings)
            ):
                continue
            found.append({"band": band.name, "file": str(f.relative_to(project_root)), "changed": changed.isoformat()})
    found.sort(key=lambda item: (item["changed"], item["file"]))
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("project_root")
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS)
    parser.add_argument("--sanctum-dir")
    args = parser.parse_args()
    root = Path(args.project_root).resolve()
    if not root.is_dir():
        print(json.dumps({"status": "error", "message": f"not a directory: {root}"}))
        return 2
    sanctum = Path(args.sanctum_dir) if args.sanctum_dir else root / "_bmad" / "memory" / "suno-agent-band-manager"
    print(json.dumps({"unrecorded_keepers": unrecorded_keepers(root, sanctum, days=args.days)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
