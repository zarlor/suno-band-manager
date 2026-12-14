#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Repair and upgrade an existing v7 sanctum from the shipped templates, carrying
the owner's own text into the new format.

The sanctum is `{project-root}/_bmad/memory/suno-agent-band-manager/`. Template
fixes never reach an existing sanctum on their own: First Breath
(init_sanctum.py) scaffolds only a fresh one. This script compares the live
sanctum with what the current skill would produce and plans the upgrade. It
never drops a line of the owner's on its own.

Three texts, not two. For each templated unit (an identity-file section) it compares the live text, the text the skill ships now
and the base: the shipped text the sanctum last took, recorded in
`memory/.template-base.json` (First Breath, the v2 converter and every upgrade
write it). From those:

  live = shipped now          in sync; nothing to do
  base = shipped now          the template hasn't changed since the sanctum took
                              it, so a live difference is the owner's (or Mac's)
                              own text and stands; nothing to do
  live = base                 nobody changed it: update to the new template (safe)
  live, base, new merge       the owner's edits and the template's edits touch
    cleanly                   different lines: both kept, merged (safe)
  otherwise                   integrate: Mac writes the new-format text with
                              the owner's lines carried in, and this script
                              checks every one of them landed (see --integrate)

A unit whose live text has no lines beyond the new template (nothing of the
owner's to carry) is an update. A unit with no base on record (a sanctum from
before the record existed, or converted from v2) is an integrate whenever it
holds lines the new template doesn't.

What it checks:
  - the identity files (PERSONA, CREED, BOND, HOW-I-REMEMBER, CAPABILITIES)
    and PULSE.md: missing ones are created from the templates (CREED with the
    Dominion rendered from the access-boundaries template, as First Breath
    does); existing ones are compared section by section
  - the folders: memory/<kind>/, raw/, capabilities/
  - CAPABILITIES.md's Built-in section, regenerated from the skill. The menu
    is read from capability frontmatter, so an older `## Learned` table is no
    longer in the template: it is kept as it is, and each row whose
    capabilities/ file lacks `name`/`description`/`code` frontmatter is listed
    in `learned_rows_without_frontmatter` (the wake leaves it off the menu
    until the frontmatter is added; this script never writes it)
  - memory/disciplines/ and memory/incidents/, which hold only what Mac
    learned: the disciplines ship as the skill's references/discipline-*.md.
    A file there whose text is exactly a discipline or story an older skill
    seeded (its base on record, or a text the skill once shipped) is removed.
    A file that differs and still carries shipped lines, or whose name is the
    older one (`research-discipline.md` for `research.md`), is listed in
    `to_distill`, never removed: Mac cuts it down to the learned part with
    the owner (--distill). A file of the owner's own that ships nowhere is
    left as it is.
  - memory/catalog/, a copy of the songbook an older layout kept: removed
    (songbook_catalog.py answers catalog questions on demand)

Change kinds:
  create-folder       a memory/<kind>/, raw/ or capabilities/ folder is missing (safe)
  create-file         an identity file is missing                               (safe)
  remove-file         a discipline or story file holds only shipped text        (safe)
  remove-folder       memory/catalog/                                           (safe)
  add-section         a template `## ` section the file lacks                   (safe)
  regenerate-section  CAPABILITIES.md Built-in differs from the skill's        (safe)
  update-section      untouched older template text, or nothing of the owner's (safe)
  update-file           in it; the new template replaces it
  merge-section       the owner's edits and the new template merged line by     (safe)
  merge-file            line, with no overlap
  integrate-section   the owner's text and the new template overlap, or there   (Mac)
  integrate-file        is no base: Mac carries the owner's lines into the new
                        format and applies it with --integrate

Sections the owner grows are never proposed: CREED Mission, PERSONA Evolution
Log, BOND Owner Summary / Boundaries / Notes, PULSE Owner Preferences, an
older CAPABILITIES Learned table, and any section the template does not have. Standing
memory files and raw/ are the owner's and Mac's own; never proposed.

An identity file that carries one of the template's `## ` headings twice is
not compared at all (a note says which): which of the two a change would land
in is not decidable, so the owner merges them first.

Every change has an id that stays the same from one plan to the next:
`<file>#<section-heading-slug>` for a section (`CREED.md#standing-orders`),
`<file>#<kind>` for a whole file or folder (`HOW-I-REMEMBER.md#create-file`,
`raw/#create-folder`, `memory/catalog/#remove-folder`). An id taken from an earlier plan therefore still names
the same unit after other changes were applied, or is reported unknown.

Default is a dry run that prints every proposed change with a diff. Then:

  --apply safe|ID,...   apply the safe changes and/or named ones. An integrate
                        change can't be applied this way: it would drop the
                        owner's lines.
  --integrate ID --text FILE [--also PATH ...] [--dropped FILE]
                        write Mac's integrated text (FILE: the whole section,
                        heading included) after
                        checking that each of the owner's lines (the change's
                        `owner_lines`) appears in FILE or in an --also file
                        (sanctum-relative, already written) or is listed in --dropped, a JSON list of
                        {"line": ..., "why": ...} for lines that were earlier
                        shipped wording, not the owner's. Any line unaccounted
                        for refuses the write and is listed. The previous text
                        goes to raw/ as a distilled record of the integration.
  --keep ID,...         the owner's text stays exactly as it is, on purpose.
                        Records the new template as its base, so the change
                        is not proposed again until the template changes.
  --distill FILE [--text FILE]
                        a `to_distill` file, cut down: --text holds what Mac
                        learned on top of the shipped discipline (the whole
                        file), written to the entry's `distill_to`; without
                        --text nothing was learned. Refused when `distill_to`
                        is another file already there whose lines the text
                        doesn't carry. The old file goes to raw/ as a
                        distilled record, then is removed (unless it is
                        `distill_to` itself, which the text replaces).

Every file touched is backed up first to a sibling
`.suno-agent-band-manager-upgrade-backup-<stamp>/` (a removed folder whole),
and every write records the base, as does any unit found in sync.

A v1 or v2 store (the legacy `_bmad/_memory/band-manager-sidecar/`) is not
upgraded here: it converts with migrate_sanctum_to_v7.py.

Exit codes: 0 for a dry run, or when every named action was done; 1 when an
action did nothing (a v1/v2 store or no sanctum), named an unknown id, named an
integrate change for --apply, or an --integrate check failed (the JSON says
which, in `status`, `unknown_ids`, `needs_integration`, `problems` and
`unaccounted`), or a --distill was refused; 2 for bad input (a --text or
--dropped file that is missing,
unreadable or not the JSON list it should be), with the reason on stderr and
nothing written. `--apply safe` with no safe change pending is
`nothing-to-apply`, exit 0.

Usage:
    uv run {skill-root}/scripts/upgrade_sanctum.py --project-root PATH [--sanctum-dir DIR]
        [--apply safe|ID[,ID...]] [--keep ID[,ID...]]
        [--integrate ID --text FILE [--also PATH ...] [--dropped FILE]]
        [--distill FILE [--text FILE]] [--format text|json]
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import shutil
import sys
from datetime import date, datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load_sanctum_seed():
    seed_path = Path(__file__).resolve().parent / "_sanctum_seed.py"
    spec = spec_from_file_location("_sanctum_seed", seed_path)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_seed = _load_sanctum_seed()

def _load_frontmatter():
    spec = spec_from_file_location("frontmatter", Path(__file__).resolve().parent / "frontmatter.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_frontmatter = _load_frontmatter()

BORN_RE = re.compile(r"\*\*Born:\*\*\s*(\d{4}-\d{2}-\d{2})")
PREAMBLE = _seed.PREAMBLE
split = _seed.template_units

# Identity files (and PULSE.md) built from a template.
TEMPLATES = {
    "PERSONA.md": "PERSONA-template.md",
    "CREED.md": "CREED-template.md",
    "BOND.md": "BOND-template.md",
    "HOW-I-REMEMBER.md": "HOW-I-REMEMBER-template.md",
    "PULSE.md": "PULSE-template.md",
}
PROTECTED = {
    "CREED.md": {"## Mission"},
    "PERSONA.md": {"## Evolution Log"},
    "BOND.md": {"## Owner Summary", "## Boundaries Observed", "## Notes Toward the Bond"},
    "PULSE.md": {"## Owner Preferences"},
    "CAPABILITIES.md": {"## Learned"},
}
# Sections generated from the skill, never owner content: refreshing them is safe.
GENERATED = {"CAPABILITIES.md": {"## Built-in"}}
FOLDERS = ["raw", "capabilities", *(f"memory/{kind}" for kind in _seed.MEMORY_KINDS)]
LEARNED_DIRS = ("memory/disciplines", "memory/incidents")
CATALOG_DIR = "memory/catalog"
# A shipped line long enough that a learned file only holds it by carrying the
# shipped text over.
SHIPPED_LINE_MIN = 40
# The first 16 hex digits of sha256(norm(text)) of every discipline and story
# file a released skill seeded into memory/disciplines/ and memory/incidents/.
# A file with one of these texts is shipped text nobody changed.
SEEDED_TEXTS = frozenset({
    "03a8c54e973a509b", "069d781bd02c2377", "0b6e3118c80d4b27", "0beb20e61f7a3d3d",
    "0c039fc515829f73", "20773fe1b1cc6255", "21153eaa33ff2138", "2c402a6a1bad58d6",
    "2e173a5077078586", "31dd0d2f459493b8", "3bc07094a13af4e1", "41835f63d852f3c5",
    "43acb895643cb30e", "4bc00c4821b6fbaa", "512736d9ee04a98a", "53b9fbb2ce5d5b9b",
    "5427c84707e9eba6", "59db90bda169a939", "5a6b04b3d23d5dd2", "5e06bc0e338632c1",
    "653e2c07951cb085", "6d5ac76267fa6a6b", "7655bfd90fcf7cbf", "77f3ffbea08e16c4",
    "834dc2b3b60b6b60", "84f58ea08e980bab", "862602c6b2910f87", "922f157ed63c0ac3",
    "9f1e21b7546db0c7", "a7203e50e7cdbbc2", "af7867a0c486a5b9", "b770b7e51128642a",
    "bb2186232d531228", "c41c58a02eeef233", "cac1c1e0ba513264", "cacaf68ba3763023",
    "dabeb3c1914bf161", "e3a0c6a70fb41fa2", "e61971fdd5c22fdc", "e75f39ca52af9acb",
    "e7f80a97d052ed5c", "ebc3465ec52e8e3a", "ef613a14062fd047", "f5e00acb2053d750",
    "ff6bfe5913cd9499",
})
OLD_STORE_MARKERS = ("INDEX.md", "MEMORY.md", "access-boundaries.md")
UNIT_KINDS = ("update", "merge", "integrate")
MARKDOWN_LEAD_RE = re.compile(r"^(?:[#>*+\-|]+\s*|\d+[.)]\s+|_+(?=\S))+")


def join(sections: list[tuple[str, str]]) -> str:
    return "".join(body if body.endswith("\n") else body + "\n" for _, body in sections)


def norm(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def diff_text(old: str, new: str, label: str, a: str = "live", b: str = "template") -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"{a}/{label}",
            tofile=f"{b}/{label}",
        )
    )


# ---------------------------------------------------------------------------
# Line accounting and the three-way merge
# ---------------------------------------------------------------------------


def line_key(line: str) -> str:
    """A line compared for content: markdown lead (#, >, -, 1.) and spacing stripped."""
    text = MARKDOWN_LEAD_RE.sub("", line.strip())
    return " ".join(text.split())


def owner_lines(live: str, reference: str) -> list[str]:
    """Lines of `live` (as written) whose content `reference` doesn't hold."""
    ref = {line_key(l) for l in reference.splitlines()}
    out: list[str] = []
    for line in live.splitlines():
        key = line_key(line)
        if key and key not in ref and line.strip() not in out:
            out.append(line.strip())
    return out


def flat(text: str) -> str:
    """The text as one run of content, so a re-wrapped or re-bulleted line still matches."""
    return " ".join(k for k in (line_key(l) for l in text.splitlines()) if k)


def _hunks(base: list[str], other: list[str]) -> list[tuple[int, int, list[str]]]:
    matcher = difflib.SequenceMatcher(None, base, other, autojunk=False)
    return [(i1, i2, other[j1:j2]) for tag, i1, i2, j1, j2 in matcher.get_opcodes() if tag != "equal"]


def merge3(base: str, live: str, new: str) -> str | None:
    """Line-level three-way merge, or None when the two sides' edits touch.

    Conservative: edits that overlap or merely touch on the base count as a
    conflict, so a merge is returned only when nothing of either side can be lost.
    """
    b = base.splitlines(keepends=True)
    if b and not b[-1].endswith("\n"):
        b[-1] += "\n"
    sides = {}
    for name, text in (("live", live), ("new", new)):
        lines = text.splitlines(keepends=True)
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        sides[name] = lines
    hunks = sorted(
        [(i1, i2, rep, "live") for i1, i2, rep in _hunks(b, sides["live"])]
        + [(i1, i2, rep, "new") for i1, i2, rep in _hunks(b, sides["new"])],
        key=lambda h: (h[0], h[1]),
    )
    groups: list[dict] = []
    for h in hunks:
        if groups and h[0] <= groups[-1]["end"]:
            groups[-1]["hunks"].append(h)
            groups[-1]["end"] = max(groups[-1]["end"], h[1])
        else:
            groups.append({"start": h[0], "end": h[1], "hunks": [h]})
    out: list[str] = []
    pos = 0
    for g in groups:
        out += b[pos:g["start"]]
        results = {}
        for side in ("live", "new"):
            mine = [h for h in g["hunks"] if h[3] == side]
            if not mine:
                continue
            seg, cur = [], g["start"]
            for i1, i2, rep, _ in mine:
                seg += b[cur:i1] + rep
                cur = i2
            results[side] = seg + b[cur:g["end"]]
        if len(results) == 2 and results["live"] != results["new"]:
            return None
        out += next(iter(results.values()))
        pos = g["end"]
    out += b[pos:]
    return "".join(out)


def classify(key: str, live: str, new: str, base: dict | None) -> dict | None:
    """The change for one templated unit, or None when nothing is to be done.

    Returns {"kind": update|merge|integrate, ...} or {"kind": "kept"} when the
    owner's text stands on purpose.
    """
    if norm(live) == norm(new):
        return None
    base_text = base["text"] if base else None
    if base_text is not None and norm(base_text) == norm(new):
        return {"kind": "kept"} if base.get("status") == "kept" else None
    if base_text is not None and norm(live) == norm(base_text):
        return {"kind": "update", "result": new}
    if base_text is not None:
        mine = owner_lines(live, base_text)
        if not mine:
            return {"kind": "update", "result": new}
        merged = merge3(base_text, live, new)
        if merged is not None:
            return {"kind": "merge", "result": merged}
        return {"kind": "integrate", "owner_lines": mine,
                "template_diff": diff_text(base_text, new, key, "base", "template")}
    mine = owner_lines(live, new)
    if not mine:
        return {"kind": "update", "result": new}
    return {"kind": "integrate", "owner_lines": mine}


# ---------------------------------------------------------------------------
# Expected content
# ---------------------------------------------------------------------------


def live_birth_date(sanctum: Path) -> str | None:
    for name in ("CREED.md", "PERSONA.md", "PULSE.md"):
        path = sanctum / name
        if path.is_file():
            match = BORN_RE.search(path.read_text(encoding="utf-8", errors="replace"))
            if match:
                return match.group(1)
    return None


def expected_identity(project_root: Path, sanctum: Path, skill_path: Path) -> tuple[dict, list[str]]:
    """{filename: expected text} for the identity files, as First Breath writes them."""
    config = _seed.resolve_config(project_root, sanctum)
    variables = _seed.template_variables(project_root, config, birth_date=live_birth_date(sanctum))
    assets = skill_path / "assets"
    variables["dominion"] = _seed.render_dominion(assets, variables)
    expected: dict[str, str] = {}
    notes: list[str] = []
    for out_name, template in TEMPLATES.items():
        path = assets / template
        if path.is_file():
            expected[out_name] = _seed.substitute_vars(path.read_text(encoding="utf-8"), variables)
        else:
            notes.append(f"assets/{template} not found; {out_name} not checked.")
    expected["CAPABILITIES.md"] = _seed.generate_capabilities_md()
    return expected, notes


def text_id(text: str) -> str:
    return hashlib.sha256(norm(text).encode("utf-8")).hexdigest()[:16]


def shipped_lines(skill_path: Path) -> dict[str, set[str]]:
    """{references/discipline-<name>.md: its line keys long enough to tell carried-over text}."""
    out: dict[str, set[str]] = {}
    for path in sorted((skill_path / "references").glob("discipline-*.md")):
        keys = {line_key(l) for l in path.read_text(encoding="utf-8").splitlines()}
        out[f"references/{path.name}"] = {k for k in keys if len(k) >= SHIPPED_LINE_MIN}
    return out


def plan_learned(sanctum: Path, skill_path: Path, base: dict, notes: list[str]) -> tuple[list[dict], list[dict]]:
    """(remove-file changes, to_distill entries) for memory/disciplines/ and memory/incidents/."""
    changes: list[dict] = []
    to_distill: list[dict] = []
    shipped = shipped_lines(skill_path)
    for folder in LEARNED_DIRS:
        for path in sorted((sanctum / folder).glob("*.md")) if (sanctum / folder).is_dir() else []:
            rel = f"{folder}/{path.name}"
            live = _read_live(path, rel, notes)
            if live is None:
                continue
            seeded = base.get(rel)
            if text_id(live) in SEEDED_TEXTS or (seeded and norm(seeded["text"]) == norm(live)):
                changes.append({"file": rel, "kind": "remove-file", "heading": None, "safe": True,
                                "live": live, "diff": diff_text(live, "", rel, "live", "removed")})
                continue
            name = _seed.discipline_name(path.stem)
            reference = f"references/discipline-{name}.md"
            keys = {line_key(l) for l in live.splitlines()}
            carried = {ref: len(keys & lines) for ref, lines in shipped.items() if keys & lines}
            distill_to = f"{folder}/{name}.md"
            if carried or (reference in shipped and rel != distill_to):
                to_distill.append({
                    "file": rel,
                    "distill_to": distill_to,
                    "reference": reference if reference in shipped else None,
                    "shipped_lines": sum(carried.values()),
                    "carried_from": sorted(carried),
                })
    return changes, to_distill


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------


def _unit_change(file: str, heading: str | None, live: str, new: str, base: dict | None) -> dict | None:
    key = _seed.unit_key(file, heading)
    found = classify(key, live, new, base)
    if found is None or found["kind"] == "kept":
        return found
    scope = "file" if heading is None else "section"
    label = key
    change = {
        "file": file, "kind": f"{found['kind']}-{scope}", "heading": heading, "key": key,
        "safe": found["kind"] != "integrate", "new": new, "live": live,
    }
    if found["kind"] == "integrate":
        change["owner_lines"] = found["owner_lines"]
        change["diff"] = diff_text(live, new, label)
        if found.get("template_diff"):
            change["template_diff"] = found["template_diff"]
    else:
        change["result"] = found["result"]
        change["diff"] = diff_text(live, found["result"], label, "live", "result")
    return change


def plan_file(name: str, live_text: str, new_text: str, base: dict | None = None) -> tuple[list[dict], list[str], dict]:
    """(changes, owner sections kept, units in sync {key: text}) for one existing identity file."""
    base = base or {}
    changes: list[dict] = []
    kept: list[str] = []
    synced: dict[str, str] = {}
    tmpl = split(new_text)
    template_headings = {h for h, _ in tmpl}
    live = split(live_text)
    live_by = {h: body for h, body in live}
    protected = PROTECTED.get(name, set())
    generated = GENERATED.get(name, set())

    for idx, (heading, body) in enumerate(tmpl):
        if heading not in live_by:
            if heading == PREAMBLE:
                continue
            # Insert after the nearest earlier template heading the live file has.
            after = next((h for h, _ in reversed(tmpl[:idx]) if h in live_by), None)
            changes.append({
                "file": name, "kind": "add-section", "heading": heading, "safe": True,
                "key": _seed.unit_key(name, heading), "after": after, "new": body,
                "diff": diff_text("", body, name),
            })
            continue
        live_body = live_by[heading]
        if heading in protected:
            if norm(live_body) != norm(body):
                kept.append(f"{name} {heading}")
            continue
        if norm(live_body) == norm(body):
            if heading not in generated:
                synced[_seed.unit_key(name, heading)] = body
            continue
        if heading in generated:
            changes.append({
                "file": name, "kind": "regenerate-section", "heading": heading, "safe": True,
                "new": body, "diff": diff_text(live_body, body, f"{name} {heading}"),
            })
            continue
        change = _unit_change(name, heading, live_body, body, base.get(_seed.unit_key(name, heading)))
        if change is None:
            continue
        if change["kind"] == "kept":
            kept.append(f"{name} {heading} (kept on purpose)")
            continue
        changes.append(change)
    for heading, _ in live:
        if heading not in template_headings and heading != PREAMBLE:
            kept.append(f"{name} {heading}")
    return changes, kept, synced


def duplicate_headings(live_text: str, new_text: str) -> list[str]:
    """Template headings the live file carries more than once.

    Such a file is not compared: a plan would read the last duplicate while a
    write lands in the first, losing its lines.
    """
    wanted = {h for h, _ in split(new_text)}
    seen: set[str] = set()
    dups: list[str] = []
    for heading, _ in split(live_text):
        if heading in seen and heading in wanted and heading not in dups:
            dups.append(heading)
        seen.add(heading)
    return dups


def _read_live(path: Path, label: str, notes: list[str]) -> str | None:
    """A live sanctum file's text, or None (with a note) when it is not valid UTF-8."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        notes.append(f"{label} is not valid UTF-8; not compared. Fix its encoding, then plan again.")
        return None


def change_id(change: dict, used: set[str]) -> str:
    """A change's stable id: its file plus the section heading's slug, or the
    change kind for a whole file or folder. The same unit keeps its id from one
    plan to the next, whatever else was applied in between."""
    base = f"{change['file']}#{_seed._slug(change.get('heading') or change['kind'])}"
    cid, n = base, 2
    while cid in used:  # two headings that slug alike
        cid = f"{base}-{n}"
        n += 1
    used.add(cid)
    return cid


def refusal(sanctum: Path, fmt: str) -> dict | None:
    """A not-applicable report for anything that is not a v7 sanctum to repair."""
    messages = {
        "absent": "No sanctum to upgrade — First Breath (`uv run {skill-root}/scripts/init_sanctum.py`) scaffolds one.",
        "v1": (
            "This is a v1 store. Convert it first: "
            "`uv run {skill-root}/scripts/migrate_sidecar_to_v2.py --in-place`, "
            "then `uv run {skill-root}/scripts/migrate_sanctum_to_v7.py`."
        ),
        "v2": (
            "This is a v2 store. Convert it with `uv run {skill-root}/scripts/migrate_sanctum_to_v7.py`; "
            "upgrade_sanctum.py repairs v7 sanctums only."
        ),
    }
    if fmt == "damaged" and _seed.is_legacy_path(sanctum):
        fmt, message = "damaged", (
            "This is an incomplete old store at the legacy path, not a v7 sanctum: nothing is created in it. "
            "Restore its missing files from a backup, then convert it with "
            "`uv run {skill-root}/scripts/migrate_sanctum_to_v7.py`."
        )
    elif fmt == "damaged" and sanctum.is_dir() and not (sanctum / "HOW-I-REMEMBER.md").exists() and any(
        (sanctum / m).exists() for m in OLD_STORE_MARKERS
    ):
        fmt, message = "v2", (
            "This looks like a partial v2 store (INDEX.md / MEMORY.md / access-boundaries.md). "
            "Restore its missing files, then convert it with "
            "`uv run {skill-root}/scripts/migrate_sanctum_to_v7.py`; "
            "upgrade_sanctum.py repairs v7 sanctums only."
        )
    elif fmt in messages:
        message = messages[fmt]
    else:
        return None
    return {"status": "not-applicable", "sanctum_path": str(sanctum), "sidecar_format": fmt,
            "message": message, "changes": []}


def unconverted_store_refusal(sanctum: Path, located: dict) -> dict | None:
    """A not-applicable report when the v7 path was never a finished sanctum
    and an old store still waits at the legacy path: restoring the identity
    files from the templates would make the wake ignore that store for good."""
    if not located.get("legacy_store") or _seed.is_legacy_path(sanctum):
        return None
    return {
        "status": "not-applicable", "sanctum_path": str(sanctum), "sidecar_format": located["sidecar_format"],
        "legacy_store": located["legacy_store"], "legacy_format": located["legacy_format"],
        "message": (
            f"This sanctum is incomplete and was never finished (no memory/.born), and an old memory store "
            f"({located['legacy_format']}) is still at {located['legacy_store']}. Restoring it from the "
            "templates would hide that store from every later wake, so nothing is proposed. With the owner's "
            "say-so, move this folder aside; the next wake then converts the old store."
        ),
        "changes": [],
    }


def plan(project_root: Path, sanctum: Path, skill_path: Path) -> dict:
    state = _seed.classify_sanctum(sanctum)
    refused = refusal(sanctum, state["sidecar_format"])
    if refused:
        return refused

    base = _seed.load_template_base(sanctum)
    changes: list[dict] = []
    kept: list[str] = []
    synced: dict[str, str] = {}

    for folder in FOLDERS:
        if not (sanctum / folder).is_dir():
            changes.append({"file": folder + "/", "kind": "create-folder", "heading": None, "safe": True,
                            "diff": f"+{folder}/\n"})

    expected, notes = expected_identity(project_root, sanctum, skill_path)
    for name, new_text in expected.items():
        path = sanctum / name
        if not path.is_file():
            changes.append({"file": name, "kind": "create-file", "heading": None, "safe": True,
                            "new": new_text, "diff": diff_text("", new_text, name)})
            continue
        live_text = _read_live(path, name, notes)
        if live_text is None:
            continue
        dups = duplicate_headings(live_text, new_text)
        if dups:
            notes.append(
                f"{name}: {', '.join(dups)} appears more than once, so the file was not compared. "
                "Merge the duplicate sections into one, then plan again."
            )
            continue
        file_changes, file_kept, file_synced = plan_file(name, live_text, new_text, base)
        changes.extend(file_changes)
        kept.extend(file_kept)
        synced.update(file_synced)

    learned_changes, to_distill = plan_learned(sanctum, skill_path, base, notes)
    changes.extend(learned_changes)
    if (sanctum / CATALOG_DIR).is_dir():
        changes.append({"file": CATALOG_DIR + "/", "kind": "remove-folder", "heading": None, "safe": True,
                        "diff": f"-{CATALOG_DIR}/ (generated from the songbook; songbook_catalog.py answers on demand)\n"})

    used: set[str] = set()
    for change in changes:
        change["id"] = change_id(change, used)
    return {
        "status": "dry-run",
        "sanctum_path": str(sanctum),
        "skill_path": str(skill_path),
        "sidecar_format": state["sidecar_format"],
        "missing_identity": state["missing_spine"],
        "has_base_record": bool(base),
        "changes": changes,
        "owner_sections_kept": kept,
        "to_distill": to_distill,
        "learned_rows_without_frontmatter": learned_rows_without_frontmatter(sanctum),
        "synced": synced,
        "notes": notes,
    }


# A learned capability's file needs these keys for the wake to put it on the menu.
CAPABILITY_KEYS = ("name", "description", "code")
LEARNED_ROW_RE = re.compile(r"^\|\s*\[?([A-Za-z0-9]+)\]?\s*\|\s*([^|]*?)\s*\|.*?`?(capabilities/[^`|\s]+\.md)`?")


def learned_rows_without_frontmatter(sanctum: Path) -> list[dict]:
    """Rows of an older CAPABILITIES.md `## Learned` table whose file the menu cannot read.

    The menu comes from capability frontmatter now, so a row registered only in
    the table is off the menu until its file carries `name`, `description` and
    `code`. Listed for Mac or the owner to add; nothing is written here.
    """
    path = sanctum / "CAPABILITIES.md"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    body = dict(split(text)).get("## Learned", "")
    rows: list[dict] = []
    for line in body.splitlines():
        match = LEARNED_ROW_RE.match(line.strip())
        if not match:
            continue
        code, name, rel = match.groups()
        target = sanctum / rel
        if not target.is_file():
            rows.append({"code": code, "name": name, "file": rel, "missing": "file", "keys": list(CAPABILITY_KEYS)})
            continue
        try:
            fields = _frontmatter.load(_frontmatter.split(target.read_text(encoding="utf-8"))[0])
        except (ValueError, OSError, UnicodeDecodeError):
            fields = {}
        absent = [key for key in CAPABILITY_KEYS if not str(fields.get(key) or "").strip()]
        if absent:
            rows.append({"code": code, "name": name, "file": rel, "missing": "frontmatter", "keys": absent})
    return rows


def pending_summary(report: dict) -> dict:
    """For the wake: safe changes pending, integrations and files to distill waiting on Mac."""
    changes = report.get("changes", [])
    return {
        "safe": sum(1 for c in changes if c.get("safe")),
        "integrate": [c["id"] for c in changes if c["kind"].startswith("integrate")],
        "to_distill": [d["file"] for d in report.get("to_distill", [])],
        "learned_rows_without_frontmatter": [r["file"] for r in report.get("learned_rows_without_frontmatter", [])],
    }


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------


class Writer:
    """Backs up each file once before its first write and keeps the base record."""

    def __init__(self, sanctum: Path, report: dict, today: str | None = None):
        self.sanctum = sanctum
        self.today = today or date.today().isoformat()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.backup = sanctum.parent / f".{sanctum.name}-upgrade-backup-{stamp}"
        n = 2
        while self.backup.exists():  # two runs in one second never share a backup
            self.backup = sanctum.parent / f".{sanctum.name}-upgrade-backup-{stamp}-{n}"
            n += 1
        self.backed: set[str] = set()
        self.base = _seed.load_template_base(sanctum)
        for key, text in report.get("synced", {}).items():
            if key not in self.base or norm(self.base[key]["text"]) != norm(text):
                self.base[key] = {"text": text, "status": "taken", "date": self.today}

    def back_up(self, rel: str) -> None:
        path = self.sanctum / rel
        if rel in self.backed or not path.exists():
            return
        (self.backup / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, self.backup / rel)
        self.backed.add(rel)

    def back_up_tree(self, rel: str) -> None:
        path = self.sanctum / rel
        if rel in self.backed or not path.is_dir():
            return
        shutil.copytree(path, self.backup / rel, dirs_exist_ok=True)
        self.backed.add(rel)

    def remove(self, rel: str) -> None:
        """Back the file or folder up, then remove it and its base record."""
        path = self.sanctum / rel
        if path.is_dir():
            self.back_up_tree(rel)
            shutil.rmtree(path)
        elif path.exists():
            self.back_up(rel)
            path.unlink()
        self.base.pop(rel, None)

    def record(self, key: str, text: str, status: str = "taken") -> None:
        self.base[key] = {"text": text, "status": status, "date": self.today}

    def record_file(self, rel: str, text: str) -> None:
        for key, entry in _seed.base_entries(rel, text, self.today).items():
            self.base[key] = entry

    def write_unit(self, change: dict, text: str) -> None:
        path = self.sanctum / change["file"]
        self.back_up(change["file"])
        if change.get("heading") is None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
            return
        sections = split(path.read_text(encoding="utf-8"))
        headings = [h for h, _ in sections]
        i = headings.index(change["heading"])
        if i < len(sections) - 1 and not text.endswith("\n\n"):
            text = text.rstrip("\n") + "\n\n"
        sections[i] = (change["heading"], text)
        path.write_text(join(sections), encoding="utf-8")

    def archive(self, change: dict, distilled_to: list[str], dropped: list[dict], what: str = "template upgrade") -> str:
        """The unit's previous text into raw/, marked distilled into where it went."""
        slug = _seed._slug(change["key"].replace("/", " ").replace("#", " "))
        rel = f"raw/{self.today}-upgrade-{slug}.md"
        n = 2
        while (self.sanctum / rel).exists():
            rel = f"raw/{self.today}-upgrade-{slug}-{n}.md"
            n += 1
        lines = [
            "---", "status: distilled", f"distilled_to: {json.dumps(distilled_to)}",
            f"note: \"{change['key']} before the {self.today} {what}; its lines were carried "
            f"into the new format (checked by upgrade_sanctum.py).\"",
            "---", "", f"# {change['key']} — before the {self.today} upgrade", "", change["live"].rstrip(), "",
        ]
        if dropped:
            lines += ["## Lines not carried over, and why", ""]
            lines += [f"- `{d['line']}` — {d['why']}" for d in dropped]
            lines.append("")
        out = self.sanctum / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines), encoding="utf-8")
        return rel

    def save(self) -> None:
        _seed.save_template_base(self.sanctum, self.base)

    @property
    def backup_path(self) -> str | None:
        return str(self.backup) if self.backup.exists() else None


def apply_changes(sanctum: Path, report: dict, selection: set[str], today: str | None = None) -> dict:
    """Apply the selected changes ('safe' and/or ids). Integrations are refused here."""
    ids = {c["id"] for c in report["changes"]}
    unknown = sorted(s for s in selection if s != "safe" and s not in ids)
    needs = sorted(c["id"] for c in report["changes"]
                   if c["id"] in selection and c["kind"].startswith("integrate"))
    chosen = [c for c in report["changes"]
              if not c["kind"].startswith("integrate")
              and (c["id"] in selection or ("safe" in selection and c["safe"]))]
    if not chosen:
        if selection == {"safe"} and not any(c["safe"] for c in report["changes"]):
            return {**report, "status": "nothing-to-apply", "applied": [], "unknown_ids": [],
                    "needs_integration": []}
        return {**report, "status": "nothing-applied", "applied": [], "unknown_ids": unknown,
                "needs_integration": needs}

    writer = Writer(sanctum, report, today)

    for change in chosen:
        if change["kind"] == "create-folder":
            (sanctum / change["file"]).mkdir(parents=True, exist_ok=True)

    for change in chosen:
        kind = change["kind"]
        if kind == "create-folder":
            continue
        path = sanctum / change["file"]
        if kind == "create-file":
            if path.exists():
                continue  # appeared since planning; never overwrite
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(change["new"], encoding="utf-8")
            if change["file"] != "CAPABILITIES.md":
                writer.record_file(change["file"], change["new"])
        elif kind in ("remove-file", "remove-folder"):
            writer.remove(change["file"].rstrip("/"))
        elif kind == "add-section":
            writer.back_up(change["file"])
            sections = split(path.read_text(encoding="utf-8"))
            headings = [h for h, _ in sections]
            after = change["after"]
            i = headings.index(after) + 1 if after in headings else len(sections)
            new_body = change["new"].rstrip("\n") + ("\n\n" if i < len(sections) else "\n")
            if i > 0 and not sections[i - 1][1].endswith("\n\n"):
                prev_h, prev_b = sections[i - 1]
                sections[i - 1] = (prev_h, prev_b.rstrip("\n") + "\n\n")
            sections.insert(i, (change["heading"], new_body))
            path.write_text(join(sections), encoding="utf-8")
            writer.record(change["key"], change["new"])
        elif kind == "regenerate-section":
            writer.write_unit(change, change["new"])
        elif kind.split("-")[0] in ("update", "merge"):
            writer.write_unit(change, change["result"])
            writer.record(change["key"], change["new"])
    writer.save()
    return {
        **report,
        "status": "applied",
        "applied": [c["id"] for c in chosen],
        "backup_path": writer.backup_path,
        "unknown_ids": unknown,
        "needs_integration": needs,
    }


def keep_changes(sanctum: Path, report: dict, selection: set[str], today: str | None = None) -> dict:
    """The owner's text stays as it is; the new template becomes its base."""
    by_id = {c["id"]: c for c in report["changes"]}
    unknown = sorted(s for s in selection if s not in by_id or by_id[s]["kind"].split("-")[0] not in UNIT_KINDS)
    chosen = [by_id[s] for s in sorted(selection) if s not in unknown]
    if not chosen:
        return {**report, "status": "nothing-kept", "kept": [], "unknown_ids": unknown}
    writer = Writer(sanctum, report, today)
    for change in chosen:
        writer.record(change["key"], change["new"], status="kept")
    writer.save()
    return {**report, "status": "kept", "kept": [c["id"] for c in chosen], "unknown_ids": unknown}


def integrate_change(sanctum: Path, report: dict, change_id: str, text: str,
                     also: list[str], dropped: list[dict], today: str | None = None) -> dict:
    """Write Mac's integrated text once every owner line is accounted for."""
    by_id = {c["id"]: c for c in report["changes"]}
    change = by_id.get(change_id)
    if change is None or change["kind"].split("-")[0] not in UNIT_KINDS:
        return {**report, "status": "nothing-integrated", "unknown_ids": [change_id]}
    problems: list[str] = []
    units = split(text)
    if not text.strip():
        problems.append("the text is empty")
    elif change.get("heading") is not None and (not units or units[0][0] != change["heading"]):
        problems.append(f"the text must be the whole section, starting with its heading ({change['heading']})")
    destinations = [flat(text)]
    for rel in also:
        path = (sanctum / rel).resolve()
        if not path.is_relative_to(sanctum.resolve()) or not path.is_file():
            problems.append(f"--also {rel}: not a file in the sanctum (write it first)")
            continue
        destinations.append(flat(path.read_text(encoding="utf-8")))
    bad_drops = [d for d in dropped if not isinstance(d, dict) or not str(d.get("line", "")).strip()
                 or not str(d.get("why", "")).strip()]
    if bad_drops:
        problems.append("--dropped: every entry needs a non-empty \"line\" and \"why\"")
    dropped_keys = {line_key(str(d.get("line", ""))) for d in dropped if isinstance(d, dict)}
    unaccounted = [
        line for line in change.get("owner_lines", [])
        if line_key(line) not in dropped_keys and not any(line_key(line) in dest for dest in destinations)
    ]
    if problems or unaccounted:
        return {**report, "status": "integration-refused", "integrated": [], "unknown_ids": [],
                "problems": problems, "unaccounted": unaccounted}
    writer = Writer(sanctum, report, today)
    writer.write_unit(change, text)
    writer.record(change["key"], change["new"], status="integrated")
    raw = writer.archive(change, [change["file"], *also], [d for d in dropped if isinstance(d, dict)])
    writer.save()
    return {**report, "status": "integrated", "integrated": [change_id], "unknown_ids": [],
            "archived_to": raw, "backup_path": writer.backup_path}


def distill_file(sanctum: Path, report: dict, rel: str, text: str | None, today: str | None = None) -> dict:
    """Replace a to_distill file by what Mac learned on top of the shipped discipline."""
    entry = next((d for d in report.get("to_distill", []) if d["file"] == rel), None)
    if entry is None:
        return {**report, "status": "nothing-distilled", "unknown_ids": [rel]}
    target = entry["distill_to"]
    problems: list[str] = []
    unaccounted: list[str] = []
    learned = (text or "").strip()
    existing = sanctum / target
    if target != rel and existing.is_file():
        if not learned:
            problems.append(f"{target} already exists: give --text with its lines and anything else learned")
        else:
            have = flat(learned)
            unaccounted = [line.strip() for line in existing.read_text(encoding="utf-8").splitlines()
                           if line_key(line) and line_key(line) not in have]
    if problems or unaccounted:
        return {**report, "status": "distill-refused", "distilled": [], "unknown_ids": [],
                "problems": problems, "unaccounted": unaccounted}
    writer = Writer(sanctum, report, today)
    live = (sanctum / rel).read_text(encoding="utf-8")
    raw = writer.archive({"key": rel, "live": live}, [target] if learned else [], [], "distillation")
    if learned:
        writer.write_unit({"file": target, "heading": None}, learned + "\n")
    if target != rel or not learned:
        writer.remove(rel)
    writer.save()
    return {**report, "status": "distilled", "distilled": [rel], "written": target if learned else None,
            "unknown_ids": [], "archived_to": raw, "backup_path": writer.backup_path}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def render_text(report: dict) -> str:
    out = [f"Sanctum: {report['sanctum_path']}  ({report.get('sidecar_format')})"]
    if report["status"] == "not-applicable":
        out.append(report["message"])
        return "\n".join(out) + "\n"
    changes = report["changes"]
    if report.get("missing_identity"):
        out.append(f"Missing identity files: {', '.join(report['missing_identity'])}")
    out.append(f"Status: {report['status']} — {len(changes)} proposed change(s)")
    for c in changes:
        if c["kind"].startswith("integrate"):
            flag = f"integrate ({len(c.get('owner_lines', []))} line(s) of the owner's to carry)"
        else:
            flag = "safe" if c["safe"] else "review"
        where = f" {c['heading']}" if c.get("heading") else ""
        out.append(f"  [{c['id']}] {c['kind']}{where} — {flag}")
    if report.get("owner_sections_kept"):
        out.append("Owner sections kept as they are:")
        out += [f"  = {k}" for k in report["owner_sections_kept"]]
    if report.get("to_distill"):
        out.append("To distill with the owner (cut down to what was learned on top of the shipped discipline):")
        for d in report["to_distill"]:
            ref = d["reference"] or "no shipped discipline of that name"
            out.append(f"  ~ {d['file']} -> {d['distill_to']} ({d['shipped_lines']} shipped line(s); {ref})")
    if report.get("learned_rows_without_frontmatter"):
        out.append("Learned capabilities the menu cannot read (add the frontmatter to the file):")
        for row in report["learned_rows_without_frontmatter"]:
            what = "file missing" if row["missing"] == "file" else "no " + "/".join(row["keys"])
            out.append(f"  ? [{row['code']}] {row['name']} — {row['file']} ({what})")
    for note in report.get("notes", []):
        out.append(f"  ! {note}")
    if report["status"] == "applied":
        out.append(f"Applied: {', '.join(report['applied'])}")
        out.append(f"Backup: {report.get('backup_path')}")
    if report["status"] == "kept":
        out.append(f"Kept as they are: {', '.join(report['kept'])}")
    if report["status"] == "integrated":
        out.append(f"Integrated: {', '.join(report['integrated'])}; previous text in {report['archived_to']}")
        out.append(f"Backup: {report.get('backup_path')}")
    if report["status"] == "distilled":
        out.append(f"Distilled: {', '.join(report['distilled'])}; previous text in {report['archived_to']}")
        out.append(f"Backup: {report.get('backup_path')}")
    if report["status"] == "distill-refused":
        out.append("Distillation refused; nothing was written.")
        out += [f"  ! {p}" for p in report.get("problems", [])]
        if report.get("unaccounted"):
            out.append("  Lines of the existing file not found in the text:")
            out += [f"    - {line}" for line in report["unaccounted"]]
    if report["status"] == "integration-refused":
        out.append("Integration refused; nothing was written.")
        out += [f"  ! {p}" for p in report.get("problems", [])]
        if report.get("unaccounted"):
            out.append("  Owner lines not found in the text, an --also file or --dropped:")
            out += [f"    - {line}" for line in report["unaccounted"]]
    if report["status"] in ("nothing-applied", "nothing-kept", "nothing-integrated", "nothing-distilled"):
        out.append("Nothing was done: no change this plan proposes was named for that action.")
    if report["status"] == "nothing-to-apply":
        out.append("Nothing to apply: no safe change is pending.")
    if report.get("needs_integration"):
        out.append("Not applied (they hold the owner's lines; use --integrate or --keep): "
                   + ", ".join(report["needs_integration"]))
    if report.get("unknown_ids"):
        out.append(f"Unknown ids (not applied): {', '.join(report['unknown_ids'])}")
    if report["status"] == "dry-run":
        for c in changes:
            out += ["", f"----- {c['id']} {c['kind']} -----"]
            if c["kind"].startswith("integrate"):
                if c.get("template_diff"):
                    out += ["What the template changed since this sanctum took it:", c["template_diff"].rstrip(), ""]
                out += ["The owner's lines to carry into the new format:"]
                out += [f"  | {line}" for line in c.get("owner_lines", [])]
                out += ["", "Live vs the new template:"]
            out.append(c["diff"].rstrip())
        out += [
            "",
            "Nothing was written. --apply safe writes the safe changes (folders, missing files, additions, "
            "the generated roster, removals of shipped text, updates and clean merges); each integrate change goes through "
            "--integrate ID --text FILE once its lines are carried into the new format, or --keep ID when "
            "the owner's text stays as it is.",
        ]
    return "\n".join(out) + "\n"


def _ids(value: str | None) -> set[str]:
    return {s.strip() for s in (value or "").split(",") if s.strip()}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Plan and apply the upgrade of an existing v7 sanctum to the shipped templates, "
                    "carrying the owner's own text into the new format."
    )
    parser.add_argument("--project-root", default=".", help="Project root (where _bmad/ lives).")
    parser.add_argument(
        "--sanctum-dir",
        default=None,
        help="Override the sanctum directory (default: <project-root>/_bmad/memory/suno-agent-band-manager).",
    )
    parser.add_argument("--skill-path", default=None, help="Skill dir (assets/, references/). Default: inferred.")
    parser.add_argument("--apply", default=None, help="'safe' and/or comma-separated change ids. Omit for a dry run.")
    parser.add_argument("--keep", default=None, help="Comma-separated change ids whose live text stays, on purpose.")
    parser.add_argument("--integrate", default=None, help="One change id to write from --text.")
    parser.add_argument("--text", default=None,
                        help="With --integrate: the integrated section. With --distill: the learned file.")
    parser.add_argument("--also", action="append", default=[],
                        help="Sanctum-relative file that also received the owner's lines (repeatable).")
    parser.add_argument("--dropped", default=None,
                        help='JSON file: [{"line": ..., "why": ...}] for lines that were earlier shipped wording.')
    parser.add_argument("--distill", default=None, metavar="FILE",
                        help="A to_distill file (sanctum-relative) to replace by what was learned (--text).")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="Output format.")
    args = parser.parse_args()
    if args.distill and (args.integrate or args.apply is not None or args.keep is not None):
        parser.error("--distill runs on its own")

    # Inputs are read before anything is planned or written, so a bad path
    # stops the run with a reason instead of a traceback after a --keep landed.
    text, dropped = None, []
    if args.distill and args.text:
        try:
            text = Path(args.text).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            parser.error(f"--text {args.text} could not be read: {exc}")
    if args.integrate:
        if not args.text:
            parser.error("--integrate needs --text FILE")
        try:
            text = Path(args.text).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            parser.error(f"--text {args.text} could not be read: {exc}")
        if args.dropped:
            try:
                dropped = json.loads(Path(args.dropped).read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                parser.error(f"--dropped {args.dropped} could not be read as JSON: {exc}")
            if not isinstance(dropped, list):
                parser.error("--dropped must hold a JSON list")

    project_root = Path(args.project_root).resolve()
    sanctum, located = _seed.locate_sanctum(project_root, args.sanctum_dir)
    sanctum = sanctum.resolve()
    skill_path = Path(args.skill_path).resolve() if args.skill_path else Path(__file__).resolve().parent.parent

    report = unconverted_store_refusal(sanctum, located) or plan(project_root, sanctum, skill_path)
    acting = any(v is not None for v in (args.apply, args.keep, args.integrate, args.distill))
    if report["status"] == "dry-run" and args.distill:
        report = distill_file(sanctum, report, args.distill.strip(), text)
    if report["status"] == "dry-run":
        if args.keep is not None:
            report = keep_changes(sanctum, report, _ids(args.keep))
            if report["status"] == "kept" and (args.apply is not None or args.integrate):
                report = plan(project_root, sanctum, skill_path)
        if args.integrate:
            report = integrate_change(sanctum, report, args.integrate.strip(), text, args.also, dropped)
            if report["status"] == "integrated" and args.apply is not None:
                report = plan(project_root, sanctum, skill_path)
        if args.apply is not None and report["status"] == "dry-run":
            selection = _ids(args.apply)
            if selection:
                report = apply_changes(sanctum, report, selection)
            else:
                report = {**report, "status": "nothing-applied", "applied": [], "unknown_ids": []}

    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8")
    if args.format == "json":
        slim = {**report, "changes": [{k: v for k, v in c.items() if k not in ("new", "live", "result")}
                                      for c in report["changes"]]}
        slim.pop("synced", None)
        print(json.dumps(slim, indent=2, ensure_ascii=False))
    else:
        sys.stdout.write(render_text(report))
    return exit_code(report, acting)


def exit_code(report: dict, acting: bool) -> int:
    """0 for a dry run or a clean action; 1 when an action did not do what it was asked."""
    if not acting:
        return 0
    if report.get("unknown_ids") or report.get("needs_integration"):
        return 1
    return 0 if report["status"] in ("applied", "nothing-to-apply", "kept", "integrated", "distilled") else 1


if __name__ == "__main__":
    sys.exit(main())
