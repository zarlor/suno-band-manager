#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Plan or write a songbook entry for transformed lyrics.

Computes the song slug (the title in lower case, each run of characters outside
a-z and 0-9 one hyphen), the entry path {songbook_folder}/{band}/{slug}.md, the
decision log path beside it, and the version: 1 for a new entry, the existing
entry's version plus one on a re-save.

Without --write it only reports the plan. With --write, a new entry gets its
frontmatter (title, band_profile, source_hash, transformations, date, version,
character_count) and a body of the copy-ready lyrics, then the writer's original
text verbatim. An existing entry is never overwritten: only those frontmatter
fields are rewritten, the version bumped, and the body left for the run to edit
(`body_written: false`).

Usage:
    uv run songbook_entry.py --songbook-folder docs/songbook --title "Paper Moon" --band-profile my-band
    uv run songbook_entry.py --songbook-folder docs/songbook --title "Paper Moon" --band-profile my-band \\
        --source-hash abc123 --transformations "ST,RA" --character-count 1450 \\
        --lyrics draft.txt --original source.txt --write
"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from script_io import fail, read_file, write_output

try:
    import frontmatter
except ImportError as exc:
    fail(f"{exc}: reading songbook frontmatter needs pyyaml; run this script with uv run")

SCRIPT_NAME = "songbook-entry"
VERSION = "1.0.0"
UNTITLED_BAND = "untitled"


def slugify(title: str) -> str:
    """The title in lower case, each run of characters outside a-z and 0-9 one hyphen."""
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def band_folder(band_profile: str | None) -> str:
    """The band's folder name: the profile's file name without .yaml, or "untitled"."""
    name = (band_profile or "").strip()
    if not name:
        return UNTITLED_BAND
    name = re.sub(r"\.ya?ml$", "", name, flags=re.IGNORECASE)
    if "/" in name or "\\" in name or name in (".", ".."):
        fail(f"--band-profile must be a profile name, not a path: {band_profile!r}")
    return name


def existing_version(text: str, path: Path) -> int:
    """The version in an existing entry's frontmatter; an entry without one counts as version 1."""
    try:
        fields = frontmatter.load(frontmatter.split(text)[0])
    except ValueError as exc:
        fail(f"{path} has no readable frontmatter ({exc}); edit that entry by hand")
    raw = str(fields.get("version", "")).strip()
    return int(raw) if raw.isdigit() and int(raw) > 0 else 1


def entry_fields(args, version: int, band: str | None) -> dict:
    """The frontmatter fields this run sets, in their written order."""
    fields = {"title": frontmatter.Quoted(args.title.strip())}
    if band:
        fields["band_profile"] = band
    if args.source_hash:
        fields["source_hash"] = args.source_hash
    if args.transformations:
        fields["transformations"] = [c.strip().upper() for c in args.transformations.split(",") if c.strip()]
    fields["date"] = args.date or date.today().isoformat()
    fields["version"] = version
    if args.character_count is not None:
        fields["character_count"] = args.character_count
    return fields


def render_new(fields: dict, lyrics: str, original: str) -> str:
    """A new entry: frontmatter, the copy-ready lyrics, then the writer's original verbatim."""
    body = (f"\n## Lyrics\n\n{lyrics.rstrip(chr(10))}\n\n"
            f"## Original Text\n\n{original.rstrip(chr(10))}\n")
    return frontmatter.dump(fields, flow_lists=True) + body


def plan_entry(args) -> dict:
    slug = slugify(args.title or "")
    if not slug:
        fail("the title has no a-z or 0-9 to make a slug from; ask the writer for a title")
    band = band_folder(args.band_profile)
    folder = Path(args.songbook_folder) / band
    path = folder / f"{slug}.md"
    exists = path.is_file()
    previous = existing_version(read_file(str(path)), path) if exists else None
    return {
        "slug": slug,
        "band_folder": band,
        "path": str(path),
        "decision_log_path": str(folder / f"{slug}.decision-log.md"),
        "exists": exists,
        "previous_entry_version": previous,
        "entry_version": previous + 1 if exists else 1,
    }


def write_entry(args, plan: dict) -> dict:
    path = Path(plan["path"])
    band = None if plan["band_folder"] == UNTITLED_BAND else plan["band_folder"]
    fields = entry_fields(args, plan["entry_version"], band)
    if plan["exists"]:
        text = read_file(str(path))
        yaml_text, body = frontmatter.split(text)
        fields.pop("title")  # the entry keeps the title it was saved under
        try:
            new_yaml = frontmatter.set_fields(yaml_text, fields)
        except ValueError as exc:
            fail(f"cannot rewrite the frontmatter of {path}: {exc}")
        content, body_written = f"---\n{new_yaml}---\n{body}", False
    else:
        if not (args.lyrics and args.original):
            fail("a new entry needs --lyrics and --original")
        content = render_new(fields, read_file(args.lyrics), read_file(args.original))
        body_written = True
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    except OSError as exc:
        fail(f"cannot write {path}: {exc}")
    return {"written": True, "body_written": body_written}


def main():
    parser = argparse.ArgumentParser(
        description="Plan or write a songbook entry: slug, path, frontmatter and version.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Without --write the entry is only planned (path, slug, version). With --write a
new entry is created whole; an existing one gets its frontmatter fields rewritten
and its version bumped, and its body is left for the run to edit.

Exit codes: 0 = planned or written, 2 = a title with no a-z or 0-9, a band
profile given as a path, an existing entry without readable frontmatter, a new
entry without --lyrics and --original, or an unreadable or unwritable file
        """,
    )
    parser.add_argument("--songbook-folder", required=True, help="The module's songbook_folder")
    parser.add_argument("--title", required=True, help="The song's title")
    parser.add_argument("--band-profile", help="The band profile's name (its file name without .yaml); omit for untitled")
    parser.add_argument("--source-hash", help="analyze_input.py metrics.source_hash")
    parser.add_argument("--transformations", help="Comma-separated codes applied")
    parser.add_argument("--character-count", type=int, help="validate_lyrics.py metrics.character_count")
    parser.add_argument("--date", help="ISO date (default: today)")
    parser.add_argument("--lyrics", help="File with the copy-ready lyrics (new entry)")
    parser.add_argument("--original", help="File with the writer's original text (new entry)")
    parser.add_argument("--write", action="store_true", help="Write the entry; without it, only plan")
    parser.add_argument("-o", "--output", help="Write the JSON here instead of stdout")
    args = parser.parse_args()

    plan = plan_entry(args)
    result = write_entry(args, plan) if args.write else {"written": False, "body_written": False}
    report = {"script": SCRIPT_NAME, "version": VERSION, "status": "ok", **plan, **result}
    write_output(json.dumps(report, indent=2, ensure_ascii=False), args.output)
    sys.exit(0)


if __name__ == "__main__":
    main()
