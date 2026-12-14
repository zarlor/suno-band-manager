#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Resolve a song's style-prompt ledger path and append one version line to it.

The slug comes from the working title, or with no title from the profile name and
the genre joined by a space: lowercased, each run of characters other than a-z and
0-9 replaced by one hyphen, hyphens trimmed. A source that leaves nothing becomes
`untitled-<date>`.

The path pattern (the skill's `ledger_output_path`) may hold `{output_folder}`,
`{active_initiative}`, `{project-root}` and `{song-slug}`. A path segment left empty
(no active initiative) is dropped; an --output-folder or --active-initiative passed
as its own unfilled placeholder counts as unset. Any other placeholder left
unfilled is an error.

`--append "vN | change | variable"` writes the line: a `v1` entry starts the file
fresh (a new song), any later version appends. Without `--append` the script only
resolves the path.

Prints JSON: {"path", "slug", "created", "restarted", "appended"}. Exit 2 with a
reason on stderr for a malformed entry or an unfilled placeholder.

Usage:
    uv run ledger.py --title "Sightless Black (v2)" --path-pattern "{output_folder}/{active_initiative}/style-prompt-ledger-{song-slug}/style-prompt-ledger-{song-slug}.md" --project-root . --append "v1 | first build | -"
"""

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ENTRY = re.compile(r"^\s*v(\d+)\s*\|[^|]*\|.*\S")
PLACEHOLDER = re.compile(r"\{[^{}]+\}")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def song_slug(title: str, profile: str, genre: str, today: str) -> str:
    source = title.strip() or " ".join(p for p in (profile.strip(), genre.strip()) if p)
    return slugify(source) or f"untitled-{today}"


def resolve_path(pattern: str, values: dict[str, str]) -> str:
    """Fill placeholders segment by segment and drop segments left empty."""
    absolute = pattern.startswith("/")
    parts = []
    for segment in pattern.split("/"):
        for key, value in values.items():
            segment = segment.replace("{" + key + "}", value)
        if segment:
            parts.append(segment)
    path = "/".join(parts)
    # A filled value (output_folder) can itself hold {project-root}: fill once more.
    path = path.replace("{project-root}", values["project-root"])
    path = re.sub(r"/{2,}", "/", path)
    if absolute and not path.startswith("/"):
        path = "/" + path
    left = PLACEHOLDER.findall(path)
    if left:
        raise ValueError(f"unfilled placeholder(s) {left} in ledger path '{path}'")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--title", default="", help="working title of the song")
    parser.add_argument("--profile", default="", help="band profile name (used with --genre when there is no title)")
    parser.add_argument("--genre", default="", help="genre (used with --profile when there is no title)")
    parser.add_argument("--path-pattern", required=True, help="the skill's ledger_output_path")
    parser.add_argument("--project-root", default=".", help="project root (default: the working directory)")
    parser.add_argument("--output-folder", default="", help="config output_folder (default: {project-root}/_bmad-output)")
    parser.add_argument("--active-initiative", default="", help="config active_initiative; empty drops that path segment")
    parser.add_argument("--append", default="", help='the version line, "vN | key change | variable changed"')
    parser.add_argument("--date", default="", help="date for the untitled fallback (default: today, YYYY-MM-DD)")
    args = parser.parse_args()

    if args.append and not ENTRY.match(args.append):
        print(f'ledger: entry must read "vN | key change | variable changed", got {args.append!r}', file=sys.stderr)
        return 2

    # A value still reading as its own placeholder ("{output_folder}") was never filled: treat it as unset.
    for name in ("output_folder", "active_initiative"):
        if PLACEHOLDER.fullmatch(getattr(args, name).strip()):
            setattr(args, name, "")
    root = str(Path(args.project_root).resolve())
    today = args.date or dt.date.today().isoformat()
    slug = song_slug(args.title, args.profile, args.genre, today)
    values = {
        "output_folder": args.output_folder or "{project-root}/_bmad-output",
        "active_initiative": args.active_initiative.strip(),
        "song-slug": slug,
        "project-root": root,
    }
    try:
        path = Path(resolve_path(args.path_pattern, values))
    except ValueError as exc:
        print(f"ledger: {exc}", file=sys.stderr)
        return 2
    if not path.is_absolute():
        path = Path(root) / path

    existed = path.exists()
    created = restarted = appended = False
    if args.append:
        fresh = int(ENTRY.match(args.append).group(1)) == 1
        path.parent.mkdir(parents=True, exist_ok=True)
        line = args.append.strip() + "\n"
        if fresh or not existed:
            path.write_text(line, encoding="utf-8")
            created = True
            restarted = existed
        else:
            text = path.read_text(encoding="utf-8")
            with path.open("a", encoding="utf-8") as fh:
                if text and not text.endswith("\n"):
                    fh.write("\n")
                fh.write(line)
        appended = True

    print(json.dumps({"path": str(path), "slug": slug, "created": created,
                      "restarted": restarted, "appended": appended}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
