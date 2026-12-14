#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0"]
# ///
"""Scan docs/wip-*.md for COMPLETED markers and correlate against the songbook.

The `## STATUS: COMPLETED` marker is described across the prompts as
"machine-readable … that pending/parked listings should grep for" — yet nothing
grepped it; the LLM hand-scanned every WIP file at every save-memory, every
reconcile, and every post-publish. This script makes the marker actually
machine-read.

For each `docs/wip-*.md` file it emits:

  - status:               "completed" if the file carries a
                          `## STATUS: COMPLETED` marker, else "active"
  - completed_as:         the published title quoted in the marker (or null)
  - published_date:       the date in the marker (or null)
  - songbook_ref:         the songbook path the marker points at (or null)
  - correlation_warning:  for an *active* (unmarked) WIP that looks like the
                          source of a *published* songbook entry but isn't
                          marked. null when nothing correlates.
  - correlated_by:        "source_wip" when a published entry's `source_wip:`
                          frontmatter names this file (provenance recorded at
                          publish — survives renames), "title" when only the
                          working title matches (fallback), else null.

The LLM keeps only the genuinely judgmental part: confirming the match and
authorizing the marker write. This script does the scan + match + correlate,
and, with --mark-completed, the write itself:

  --mark-completed WIP --title T --date YYYY-MM-DD --songbook PATH [--context TEXT]
      inserts the COMPLETED block after the WIP's `# ` title and any `## WIP —`
      line, the fragments left unchanged beneath it, and records the WIP as
      `source_wip:` in the songbook entry's frontmatter when that key is absent.
      Prints JSON {status: marked | unchanged, wip, songbook, source_wip}. A WIP
      already marked is left alone (unchanged). Exit 2 when the WIP or the songbook
      entry is missing, the date is not ISO, or the entry already names another
      source_wip.

Songbook parsing reuses `validate_sanctum.py`'s helpers (load_all_songs / Song)
so there is one songbook parser, not two.

The songbook is the module's `songbook_folder` answer (`docs/songbook` by
default); `songbook_ref` and the correlation follow it.

Usage:
    uv run {skill-root}/scripts/scan_wip_status.py [project_root]
    uv run {skill-root}/scripts/scan_wip_status.py --format json
    uv run {skill-root}/scripts/scan_wip_status.py [project_root] --mark-completed docs/wip-x.md \
        --title "Song" --date 2026-12-01 --songbook docs/songbook/band/song.md [--context "..."]
    uv run {skill-root}/scripts/scan_wip_status.py --help
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load_validate_sanctum():
    """Import validate_sanctum.py by path to reuse its songbook parser.

    Registered in sys.modules before exec so its @dataclass definitions resolve
    (dataclasses looks the module up by name in sys.modules during class build).
    """
    mod_path = Path(__file__).resolve().parent / "validate_sanctum.py"
    spec = spec_from_file_location("validate_sanctum", mod_path)
    mod = module_from_spec(spec)
    sys.modules["validate_sanctum"] = mod
    spec.loader.exec_module(mod)
    return mod


_vs = _load_validate_sanctum()

# `## STATUS: COMPLETED as "<title>" — published <YYYY-MM-DD>` — the canonical
# marker from references/post-publish.md "The COMPLETED WIP marker". COMPLETED_RE matches
# the marker *line* (its presence is what flips status → completed); title and
# date are pulled from that line with separate, eager sub-patterns so quoting /
# separator variants don't swallow the captures.
COMPLETED_RE = _vs.COMPLETED_RE  # one marker definition, shared with validate_sanctum.py
COMPLETED_TITLE_RE = re.compile(r'\bas\s+["“]([^"”\n]+)["”]', re.IGNORECASE)
COMPLETED_DATE_RE = re.compile(r"published\s+(\d{4}-\d{2}-\d{2})", re.IGNORECASE)

# A songbook-path pointer inside the WIP's completion block, e.g.
# `docs/songbook/<band>/<slug>.md` (the default songbook folder).
SONGBOOK_REF_RE = re.compile(r"`(docs/songbook/[^`]+\.md)`")


def songbook_ref_re(project_root: Path) -> re.Pattern:
    """SONGBOOK_REF_RE for this project's songbook folder (`songbook_folder` in the module config)."""
    rel = _vs.shown(_vs.content_dirs(project_root)[0], project_root).as_posix()
    return re.compile(rf"`({re.escape(rel)}/[^`]+\.md)`")


def _normalize_title(title: str) -> str:
    """Lowercase + collapse whitespace + drop a trailing version suffix.

    So "Harbor Lights", "harbor lights", and "Harbor Lights v2" all compare equal enough to
    flag a correlation. Matching here is intentionally loose — it only raises a
    *warning* for the LLM to confirm, never an automatic state change.
    """
    t = title.strip().lower()
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\s+v\d+$", "", t)  # strip trailing "v2"/"v3"
    return t


def _wip_working_title(path: Path, text: str) -> str:
    """Best-effort working title for an active WIP.

    Prefer the first `# ` heading; fall back to the filename between the
    `wip-` prefix and a trailing `-fragments` suffix.
    """
    m = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if m:
        return m.group(1).strip()
    stem = path.stem
    stem = re.sub(r"^wip-", "", stem)
    stem = re.sub(r"-fragments?$", "", stem)
    return stem.replace("-", " ").strip()


def scan_wip_files(project_root: Path) -> list[dict]:
    """Scan docs/wip-*.md and correlate against published songbook titles."""
    docs_dir = project_root / "docs"
    results: list[dict] = []
    if not docs_dir.is_dir():
        return results

    # Published songbook entries → for the correlation warning. Provenance
    # (`source_wip:` recorded at publish) first; working-title match second.
    songs, _ = _vs.load_all_songs(project_root)
    published = [s for s in songs if s.is_published]
    by_source_wip = {
        s.source_wip.strip().lstrip("./"): s for s in published if s.source_wip
    }
    published_titles = {_normalize_title(s.title): str(s.path) for s in published}
    ref_re = songbook_ref_re(project_root)

    for wip_path in sorted(docs_dir.glob("wip-*.md")):
        try:
            text = wip_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        rel = str(wip_path.relative_to(project_root))
        marker = COMPLETED_RE.search(text)

        if marker:
            marker_line = marker.group(0)
            title_m = COMPLETED_TITLE_RE.search(marker_line)
            date_m = COMPLETED_DATE_RE.search(marker_line)
            ref_match = ref_re.search(text)
            results.append(
                {
                    "path": rel,
                    "status": "completed",
                    "completed_as": title_m.group(1).strip() if title_m else None,
                    "published_date": date_m.group(1) if date_m else None,
                    "songbook_ref": ref_match.group(1) if ref_match else None,
                    "correlation_warning": None,
                    "correlated_by": None,
                }
            )
            continue

        # Active (unmarked) WIP — correlate against published songs.
        working_title = _wip_working_title(wip_path, text)
        norm = _normalize_title(working_title)
        warning = songbook_ref = correlated_by = None
        source_song = by_source_wip.get(Path(rel).as_posix())
        if source_song is not None:
            songbook_ref, correlated_by = str(source_song.path), "source_wip"
            warning = (
                f"published songbook entry {songbook_ref} ({source_song.title!r}) "
                f"records this file as its source_wip, but this WIP carries no "
                f"'## STATUS: COMPLETED' marker. Mark it COMPLETED."
            )
        elif norm and norm in published_titles:
            songbook_ref, correlated_by = published_titles[norm], "title"
            warning = (
                f"working title {working_title!r} matches published songbook entry "
                f"{songbook_ref} but this WIP carries no "
                f"'## STATUS: COMPLETED' marker — looks like the source of a "
                f"published song. Confirm and mark COMPLETED if so."
            )
        results.append(
            {
                "path": rel,
                "status": "active",
                "completed_as": None,
                "published_date": None,
                "songbook_ref": songbook_ref,
                "correlation_warning": warning,
                "correlated_by": correlated_by,
            }
        )

    return results


def build_report(project_root: Path) -> dict:
    files = scan_wip_files(project_root)
    return {
        "status": "ok",
        "wip_count": len(files),
        "completed": sum(1 for f in files if f["status"] == "completed"),
        "active": sum(1 for f in files if f["status"] == "active"),
        "correlation_warnings": sum(
            1 for f in files if f["correlation_warning"]
        ),
        "files": files,
    }


class MarkError(ValueError):
    """The marker can't be written as asked; exit 2."""


def completed_block(title: str, date: str, songbook: str, context: str | None) -> str:
    """The COMPLETED block that references/post-publish.md "The COMPLETED WIP marker" describes and COMPLETED_RE reads."""
    about = f" {context.strip()}" if context and context.strip() else ""
    return (
        "---\n\n"
        f'## STATUS: COMPLETED as "{title}" — published {date}\n\n'
        f"This fragments file is preserved as historical record. The song was completed\n"
        f"as **{title}** on {date}.{about} See the songbook entry at\n"
        f"`{songbook}` for the finished form, style prompt,\n"
        "exclude styles, settings, and the full generation log.\n\n"
        "**This WIP file is NOT active work — do not list it in pending/parked work.**\n\n"
        "---\n\n"
    )


def _header_end(text: str) -> int:
    """Offset just past the WIP's `# ` title line, any `## WIP —` line, and the blank lines after them."""
    pos = 0
    lines = text.splitlines(keepends=True)
    index = 0
    if index < len(lines) and lines[index].startswith("# "):
        pos += len(lines[index]); index += 1
        while index < len(lines) and not lines[index].strip():
            pos += len(lines[index]); index += 1
        if index < len(lines) and re.match(r"^##\s*WIP\b", lines[index]):
            pos += len(lines[index]); index += 1
        while index < len(lines) and not lines[index].strip():
            pos += len(lines[index]); index += 1
    return pos


def set_source_wip(entry: Path, wip_rel: str) -> str:
    """Add `source_wip:` to the entry's frontmatter; 'added' or 'present'. MarkError on a conflict."""
    text = entry.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)(\r?\n)---[ \t]*(\r?\n|$)", text, re.DOTALL)
    if not match:
        raise MarkError(f"{entry}: no YAML frontmatter to record source_wip in")
    existing = re.search(r"^source_wip:[ \t]*(.*)$", match.group(1), re.MULTILINE)
    if existing:
        value = existing.group(1).strip().strip("\"'").lstrip("./")
        if value and value != wip_rel:
            raise MarkError(f"{entry}: source_wip already names {value}, not {wip_rel}")
        if value:
            return "present"
        start, end = existing.span()
        front = match.group(1)[:start] + f"source_wip: {wip_rel}" + match.group(1)[end:]
    else:
        front = match.group(1) + f"\nsource_wip: {wip_rel}"
    newline = match.group(2)
    entry.write_text(f"---{newline}{front}{newline}---{match.group(3)}" + text[match.end():], encoding="utf-8")
    return "added"


def mark_completed(project_root: Path, wip: str, title: str, date: str, songbook: str,
                   context: str | None = None) -> dict:
    import datetime as _dt

    try:
        _dt.date.fromisoformat(date)
    except ValueError:
        raise MarkError(f"--date {date!r} is not an ISO date (YYYY-MM-DD)") from None
    if not title.strip() or '"' in title:
        raise MarkError("--title must be the published title, without double quotes")
    wip_path = (project_root / wip).resolve() if not Path(wip).is_absolute() else Path(wip)
    entry = (project_root / songbook).resolve() if not Path(songbook).is_absolute() else Path(songbook)
    if not wip_path.is_file():
        raise MarkError(f"WIP not found: {wip}")
    if not entry.is_file():
        raise MarkError(f"songbook entry not found: {songbook}")
    try:
        wip_rel = wip_path.relative_to(project_root).as_posix()
        entry_rel = entry.relative_to(project_root).as_posix()
    except ValueError:
        raise MarkError("the WIP and the songbook entry must sit under the project root") from None
    text = wip_path.read_text(encoding="utf-8")
    source = set_source_wip(entry, wip_rel)
    if COMPLETED_RE.search(text):
        return {"status": "unchanged", "wip": wip_rel, "songbook": entry_rel, "source_wip": source,
                "reason": "the WIP already carries a STATUS: COMPLETED marker"}
    cut = _header_end(text)
    block = completed_block(title.strip(), date, entry_rel, context)
    wip_path.write_text(text[:cut] + block + text[cut:], encoding="utf-8")
    return {"status": "marked", "wip": wip_rel, "songbook": entry_rel, "source_wip": source}


def format_text(report: dict) -> str:
    lines = [
        "WIP Status Scan",
        "=" * 15,
        f"{report['wip_count']} WIP file(s): "
        f"{report['completed']} completed, {report['active']} active "
        f"({report['correlation_warnings']} correlation warning(s))",
        "",
    ]
    if not report["files"]:
        lines.append("No docs/wip-*.md files found.")
        return "\n".join(lines)
    for f in report["files"]:
        lines.append(f"[{f['status'].upper()}] {f['path']}")
        if f["completed_as"]:
            date = f["published_date"] or "?"
            lines.append(f'    completed as "{f["completed_as"]}" — published {date}')
        if f["songbook_ref"]:
            lines.append(f"    songbook: {f['songbook_ref']}")
        if f["correlation_warning"]:
            lines.append(f"    ! {f['correlation_warning']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Scan docs/wip-*.md for COMPLETED markers and correlate unmarked "
            "WIPs against published songbook entries (their source_wip: field "
            "first, the working title as fallback). The scan/match/correlate is "
            "deterministic; the LLM keeps the judgment (confirm the match, "
            "authorize the state change)."
        )
    )
    parser.add_argument(
        "project_root",
        nargs="?",
        default=".",
        help="Project root directory (default: current directory)",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument("--mark-completed", metavar="WIP",
                        help="write the COMPLETED marker into this WIP (project-relative path)")
    parser.add_argument("--title", help="with --mark-completed: the published song's title")
    parser.add_argument("--date", help="with --mark-completed: the publish date, YYYY-MM-DD")
    parser.add_argument("--songbook", help="with --mark-completed: the songbook entry, project-relative")
    parser.add_argument("--context", help="with --mark-completed: one line on the session, band and direction")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    if not project_root.is_dir():
        print(f"ERROR: project root not found: {project_root}", file=sys.stderr)
        return 2

    if args.mark_completed:
        missing = [flag for flag, value in (("--title", args.title), ("--date", args.date),
                                            ("--songbook", args.songbook)) if not value]
        try:
            if missing:
                raise MarkError("--mark-completed needs " + ", ".join(missing))
            result = mark_completed(project_root, args.mark_completed, args.title, args.date,
                                    args.songbook, args.context)
        except (MarkError, OSError, UnicodeDecodeError) as exc:
            print(json.dumps({"status": "error", "reason": str(exc)}))
            return 2
        print(json.dumps(result, indent=2))
        return 0

    report = build_report(project_root)
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(format_text(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
