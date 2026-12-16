#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Checkpoint bullets the records contradict.

`memory/work/current.md` holds one bullet per thread, each opening
`- **<title>**`. A bullet is written by the session that moved the song, but a
song often moves on elsewhere: the owner publishes it by hand on Suno, or a
later session (on another host, perhaps) files its songbook entry. Nothing
writes back to the bullet, so it keeps saying "NOT published" long after the
songbook and the playlist say otherwise, and the next waking greets the owner
from a stale picture.

For each bullet this reads what the bullet claims about publishing and checks
it against the song's songbook entry (frontmatter `status`) and its band's
playlist YAML:

  - the bullet's title is matched with any trailing qualifier dropped
    ("Harbor Lights (redo)" is matched as "Harbor Lights");
  - the band comes from the parenthetical right after the title
    ("(Paper Lanterns, Live)"), matched against the band profiles' `name:`;
    a band whose playlist names a `songbook_band` keeps its entries there;
  - a claim of not published: "not published", "not yet published",
    "unpublished", "undecided", "still private", "owner publishes";
    otherwise a claim of published: "published", "public on Suno".

Findings:

  - `stale`: the records contradict the claim (a "not published" bullet for a
    song whose songbook entry is published or that its band's playlist places;
    a "published" bullet for an entry that isn't). The bullet needs rewriting
    from the records, or removing when nothing is left open.
  - `check_suno`: a "not published" claim that no songbook entry or playlist
    can settle. Carries the Suno ids the bullet names, for an MCP read.

A bullet that claims nothing, or claims published with no entry to check
(a campaign or module thread), is not reported.

Usage:
    uv run {skill-root}/scripts/_checkpoint_check.py <project-root> [--sanctum-dir PATH]
        [--songbook-folder PATH] [--band-profiles-folder PATH]

Prints JSON: {"stale": [...], "check_suno": [...]}. Exit 0 when both are empty,
1 when either holds anything, 2 on bad input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

CURRENT_REL = Path("_bmad") / "memory" / "suno-agent-band-manager" / "memory" / "work" / "current.md"
_BULLET = re.compile(r"^- \*\*(.+?)\*\*(.*)$")
_QUALIFIER = re.compile(r"\s*\([^()]*\)\s*$")
_BAND_HINT = re.compile(r"^\s*\(([^()]+)\)")
_NOT_PUBLISHED = re.compile(
    r"\bnot\s+(?:yet\s+)?published\b|\bunpublished\b|\bundecided\b|\bstill\s+private\b"
    r"|\bowner\s+publishes\b|\bpublishes\s+(?:it|them|these)\b",
    re.IGNORECASE,
)
_PUBLISHED = re.compile(r"\bpublished\b|\bpublic\s+on\s+suno\b", re.IGNORECASE)
_SUNO_ID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
_FRONTMATTER = re.compile(r"\A\ufeff?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)


def _norm(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'")
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _folder(value: str | None, default: str, project_root: Path) -> Path:
    path = Path((value or default).replace("{project-root}", str(project_root)))
    return path if path.is_absolute() else project_root / path


def _yaml_file(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return None


def read_bullets(text: str) -> list[dict]:
    """Each `- **title**` bullet with its continuation lines joined to its text."""
    bullets: list[dict] = []
    for line in text.splitlines():
        match = _BULLET.match(line)
        if match:
            bullets.append({"title": match.group(1).strip(), "text": match.group(2).strip()})
        elif bullets and line.startswith((" ", "\t")) and line.strip():
            bullets[-1]["text"] += " " + line.strip()
    return bullets


def claim_of(text: str) -> str | None:
    if _NOT_PUBLISHED.search(text):
        return "not_published"
    if _PUBLISHED.search(text):
        return "published"
    return None


class Records:
    """The songbook entries, band names and playlist tracks a bullet is checked against."""

    def __init__(self, project_root: Path, songbook_root: Path, profiles_dir: Path):
        self.project_root = project_root
        self.names: dict[str, str] = {}  # band slug -> normalized display name
        self.songbook_band: dict[str, str] = {}  # band slug -> the band whose songbook holds its songs
        self.playlist: dict[str, set[str]] = {}  # band slug -> normalized track names
        self.entries: dict[str, list[dict]] = {}  # songbook band slug -> entries
        if profiles_dir.is_dir():
            for profile in sorted(profiles_dir.glob("*.yaml")):
                data = _yaml_file(profile)
                if isinstance(data, dict) and str(data.get("name") or "").strip():
                    self.names[profile.stem] = _norm(str(data["name"]))
        playlists_dir = profiles_dir.parent
        for path in sorted(playlists_dir.glob("*-playlist.yaml")) if playlists_dir.is_dir() else []:
            slug = path.name[: -len("-playlist.yaml")]
            data = _yaml_file(path)
            if not isinstance(data, dict):
                continue
            source = str(data.get("songbook_band") or "").strip()
            if source:
                self.songbook_band[slug] = source
            tracks = data.get("tracks") or []
            self.playlist[slug] = {
                _norm(str(t.get("name", ""))) for t in tracks if isinstance(t, dict) and str(t.get("name", "")).strip()
            }
        if songbook_root.is_dir():
            for band_dir in sorted(p for p in songbook_root.iterdir() if p.is_dir()):
                entries = []
                for path in sorted(band_dir.glob("*.md")):
                    entry = self._entry(path)
                    if entry:
                        entries.append(entry)
                self.entries[band_dir.name] = entries

    def _entry(self, path: Path) -> dict | None:
        try:
            match = _FRONTMATTER.match(path.read_text(encoding="utf-8"))
            meta = yaml.safe_load(match.group(1)) if match else None
        except (OSError, UnicodeDecodeError, yaml.YAMLError):
            return None
        if not isinstance(meta, dict):
            return None
        title = str(meta.get("title") or path.stem).strip()
        published = meta.get("published")
        return {
            "key": _norm(title),
            "path": self._shown(path),
            "status": str(meta.get("status") or "").strip().lower(),
            "published": str(published) if published else None,
        }

    def _shown(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.project_root))
        except ValueError:
            return str(path)

    def band_for(self, hint: str | None) -> str | None:
        if not hint:
            return None
        key = _norm(hint)
        for slug, name in self.names.items():
            if name == key:
                return slug
        matches = [slug for slug, name in self.names.items() if key.startswith(name) or name.startswith(key)]
        return max(matches, key=lambda s: len(self.names[s])) if matches else None

    def lookup(self, title: str, band: str | None) -> tuple[list[dict], list[str]]:
        """(songbook entries, playlists placing the song) for a title, narrowed to the band when known."""
        key = _norm(title)
        if band:
            bands = [self.songbook_band.get(band, band)]
            playlists = [band] if band in self.playlist else []
        else:
            bands = list(self.entries)
            playlists = list(self.playlist)
        entries = [e for b in bands for e in self.entries.get(b, []) if e["key"] == key]
        placed = [slug for slug in playlists if key in self.playlist.get(slug, set())]
        return entries, placed


def check(project_root: Path, current: Path, songbook_root: Path, profiles_dir: Path) -> dict:
    result: dict = {"stale": [], "check_suno": []}
    if not current.is_file():
        return result
    try:
        bullets = read_bullets(current.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return result
    records = Records(project_root, songbook_root, profiles_dir)
    for bullet in bullets:
        claim = claim_of(bullet["text"])
        if claim is None:
            continue
        title = _QUALIFIER.sub("", bullet["title"]).strip() or bullet["title"]
        hint_match = _BAND_HINT.match(bullet["text"])
        hint = hint_match.group(1).strip() if hint_match else None
        band = records.band_for(hint)
        entries, placed = records.lookup(title, band)
        published = [e for e in entries if e["status"] == "published"]
        finding = {
            "bullet": bullet["title"],
            "band": band,
            "claim": claim,
            "songbook": [{k: e[k] for k in ("path", "status", "published")} for e in entries],
            "in_playlist": placed,
        }
        if claim == "not_published" and (published or placed):
            result["stale"].append(finding)
        elif claim == "published" and entries and not published:
            result["stale"].append(finding)
        elif claim == "not_published" and not entries:
            finding["suno_ids"] = sorted(set(_SUNO_ID.findall(bullet["text"])))
            result["check_suno"].append(finding)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project_root")
    parser.add_argument("--sanctum-dir", help="the sanctum folder, when not the standard one (tests)")
    parser.add_argument("--songbook-folder", help="default docs/songbook")
    parser.add_argument("--band-profiles-folder", help="default docs/band-profiles")
    args = parser.parse_args()
    root = Path(args.project_root)
    if not root.is_dir():
        print(json.dumps({"status": "error", "reason": f"not a folder: {root}"}))
        return 2
    current = (Path(args.sanctum_dir) / "memory" / "work" / "current.md") if args.sanctum_dir else root / CURRENT_REL
    result = check(
        root,
        current,
        _folder(args.songbook_folder, "docs/songbook", root),
        _folder(args.band_profiles_folder, "docs/band-profiles", root),
    )
    print(json.dumps(result, indent=2))
    return 1 if result["stale"] or result["check_suno"] else 0


if __name__ == "__main__":
    sys.exit(main())
