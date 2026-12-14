#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Shared sanctum logic for Mac (suno-agent-band-manager).

One home for everything the waking, birth, migration and upgrade scripts must
agree on:

  - the BMad v7 sanctum path, the identity files that load at waking
    (SANCTUM_LOAD_ORDER) and the classification (absent / v7 / v2 / v1 /
    damaged, the legacy path checked when the v7 one is empty), matched
    case-sensitively
  - the waking map of memory/ and raw/
  - config resolution (BMad v7 `modules.suno` answers; the owner from BOND.md)
  - CAPABILITIES.md and the menu aliases (MENU_ALIASES)
  - the Dominion (access boundaries) rendered into CREED.md
  - the standing files a MEMORY.md section becomes, and the name a discipline
    goes by (`references/discipline-<name>.md` in the skill,
    `memory/disciplines/<name>.md` for what Mac learned on top)
  - the template base upgrade_sanctum.py compares against

A module imported by pre_activate.py, init_sanctum.py, migrate_sidecar_to_v2.py,
migrate_sanctum_to_v7.py and upgrade_sanctum.py; it has no CLI.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import warnings
from pathlib import Path, PurePosixPath

# ---------------------------------------------------------------------------
# The sanctum and its classification
# ---------------------------------------------------------------------------

# BMad v7 memory-agent layout (Continuity of Self): the sanctum lives at the
# standard path; five identity files load at waking, the memory itself is many
# small files under memory/ and raw/ that the waking map summarizes.
SANCTUM_REL = ("_bmad", "memory", "suno-agent-band-manager")
# Where the v1/v2 stores lived. A store found here is converted, never woken.
LEGACY_SANCTUM_REL = ("_bmad", "_memory", "band-manager-sidecar")

# The always-loaded set, in load order. This list is the single home of the
# load order: docs point here (via pre-activate's output) instead of copying it.
IDENTITY_FILES = [
    "PERSONA.md",         # Mac's living self
    "CREED.md",           # creed core: Constitution, Package Assembly core, Dominion
    "BOND.md",            # thin owner-model orienting file
    "HOW-I-REMEMBER.md",  # the memory layout and how it is written and tended
    "CAPABILITIES.md",    # built-in + learned capability roster
]
SANCTUM_LOAD_ORDER = IDENTITY_FILES
# The Pulse wake loads the same self plus the routine.
PULSE_LOAD_ORDER = [*IDENTITY_FILES, "PULSE.md"]

# The memory kinds a fresh sanctum starts with (HOW-I-REMEMBER.md explains each).
MEMORY_KINDS = ("work", "owner", "bands", "module", "disciplines", "incidents", "chronology", "sessions")

# v1 and v2 markers, for stores still at the legacy path.
V1_MARKER = "index.md"
V2_SPINE = [
    "access-boundaries.md",
    "INDEX.md",
    "MEMORY.md",
    "CREED.md",
    "PERSONA.md",
    "BOND.md",
    "CAPABILITIES.md",
]
V2_MARKERS = [n for n in V2_SPINE if n != "access-boundaries.md"]


def sanctum_dir(project_root: Path, override: str | None = None) -> Path:
    return Path(override) if override else Path(project_root).joinpath(*SANCTUM_REL)


def legacy_sanctum_dir(project_root: Path) -> Path:
    return Path(project_root).joinpath(*LEGACY_SANCTUM_REL)


def classify_sanctum(sanctum: Path) -> dict:
    """Classify a sanctum dir. Names are compared exactly (case-sensitive).

    - absent  : no directory, or an empty one -> First Breath
    - v7      : every identity file present -> wake normally
    - v2      : the old seven-file spine (INDEX.md, MEMORY.md...) -> convert to v7
    - v1      : an `index.md` content store and no v2 spine file -> migrate to v2, then v7
    - damaged : anything else, including a partial v7 identity -> recovery route

    `os.listdir` returns the real directory entries, so on case-insensitive
    filesystems (macOS APFS, Windows NTFS) a v1 `index.md` is never mistaken
    for the v2 `INDEX.md`.
    """
    if not sanctum.exists():
        return {"sidecar_format": "absent", "needs_migration": False, "missing_spine": []}
    if not sanctum.is_dir():
        return {"sidecar_format": "damaged", "needs_migration": False, "missing_spine": list(IDENTITY_FILES)}
    names = set(os.listdir(sanctum))
    if not names:
        return {"sidecar_format": "absent", "needs_migration": False, "missing_spine": []}
    missing = [n for n in IDENTITY_FILES if n not in names]
    if not missing:
        return {"sidecar_format": "v7", "needs_migration": False, "missing_spine": []}
    if "HOW-I-REMEMBER.md" not in names:
        if not any(n in names for n in V2_MARKERS) and V1_MARKER in names:
            return {"sidecar_format": "v1", "needs_migration": True, "missing_spine": missing}
        if all(n in names for n in V2_SPINE):
            return {"sidecar_format": "v2", "needs_migration": True, "missing_spine": []}
    return {"sidecar_format": "damaged", "needs_migration": False, "missing_spine": missing}


def locate_sanctum(project_root: Path, override: str | None = None) -> tuple[Path, dict]:
    """The sanctum to wake from and its classification.

    A complete v7 sanctum wins and the legacy path is not looked at. Otherwise
    anything at the legacy path is reported, so old memory is never born over
    or left unmentioned; the state then also carries `legacy_store` (its path)
    and `legacy_format` (v1 / v2 / damaged):

    - nothing at the v7 path, a v1/v2 store at the legacy one: that store,
      so the waking routes to its conversion
    - nothing at the v7 path, a partial or unrecognised legacy store: that
      store as damaged, `missing_spine` naming the v2 files it lacks
    - a damaged v7 path that was never a finished sanctum (no `memory/.born`)
      beside any legacy store: the v7 path as damaged, with the legacy store
      named, because that store was never converted. A damaged sanctum that
      has `memory/.born` was whole once (born or converted); the legacy store
      beside it is the rollback the owner kept, and is not reported.
    """
    sanctum = sanctum_dir(project_root, override)
    state = classify_sanctum(sanctum)
    if override or state["sidecar_format"] == "v7":
        return sanctum, state
    legacy = legacy_sanctum_dir(project_root)
    legacy_state = classify_sanctum(legacy)
    legacy_format = legacy_state["sidecar_format"]
    if legacy_format == "absent":
        return sanctum, state
    if legacy_format not in ("v1", "v2"):
        names = set(os.listdir(legacy)) if legacy.is_dir() else set()
        legacy_format = "damaged"
        legacy_state = {"sidecar_format": "damaged", "needs_migration": False,
                        "missing_spine": [n for n in V2_SPINE if n not in names]}
    found = {"legacy_store": str(legacy), "legacy_format": legacy_format}
    if state["sidecar_format"] == "absent":
        return legacy, {**legacy_state, **found}
    if (sanctum / "memory" / ".born").is_file():
        return sanctum, state
    return sanctum, {**state, **found}


def is_legacy_path(sanctum: Path) -> bool:
    """True when `sanctum` is a store at the legacy (v1/v2) location."""
    return Path(sanctum).parts[-len(LEGACY_SANCTUM_REL):] == LEGACY_SANCTUM_REL


# ---------------------------------------------------------------------------
# The waking map (memory/ and raw/ summarized, never printed)
# ---------------------------------------------------------------------------

RECENT_COUNT = 8
DATED_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")
STATUS_RAW_RE = re.compile(r"^status:\s*raw\s*$", re.MULTILINE)


def _folder_lines(root: Path, label: str) -> list[str]:
    if not root.is_dir():
        return []
    lines = []
    direct = [p for p in root.iterdir() if p.is_file() and not p.name.startswith(".")]
    if direct:
        lines.append(f"{label}/ ({len(direct)} files)")
    for folder in sorted(p for p in root.rglob("*") if p.is_dir()):
        count = sum(1 for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))
        lines.append(f"{folder.relative_to(root.parent).as_posix()}/ ({count} files)")
    return lines


def _recent_dated(root: Path) -> list[str]:
    if not root.is_dir():
        return []
    dated = [p for p in root.rglob("*") if p.is_file() and DATED_RE.match(p.name)]
    dated.sort(key=lambda p: (DATED_RE.match(p.name).group(1), p.name), reverse=True)
    return [p.relative_to(root.parent).as_posix() for p in dated[:RECENT_COUNT]]


def undistilled_raw(sanctum: Path) -> list[str]:
    raw = sanctum / "raw"
    if not raw.is_dir():
        return []
    out = []
    for p in sorted(raw.iterdir()):
        if not p.is_file():
            continue
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:2000]
        except OSError:
            continue
        if STATUS_RAW_RE.search(head):
            out.append(p.name)
    return out


def tending_state(sanctum: Path) -> dict:
    """When memory was last tended and the session notes written since."""
    stamp = sanctum / "memory" / ".tended"
    tended = stamp.read_text(encoding="utf-8", errors="replace").strip()[:10] if stamp.is_file() else ""
    sessions = sanctum / "memory" / "sessions"
    notes = [p.name for p in sessions.iterdir() if p.is_file() and DATED_RE.match(p.name)] if sessions.is_dir() else []
    since = [n for n in notes if DATED_RE.match(n).group(1) > tended] if tended else notes
    return {"tended": tended or None, "session_notes_since": len(since)}


def memory_map(sanctum: Path) -> str:
    """The generated map printed after the identity files at waking."""
    lines = _folder_lines(sanctum / "memory", "memory") + _folder_lines(sanctum / "raw", "raw")
    out = ["\n".join(lines) if lines else "(empty: nothing remembered yet)"]
    recent = _recent_dated(sanctum / "memory")
    if recent:
        out.append("Newest:\n" + "\n".join(f"  {r}" for r in recent))
    state = tending_state(sanctum)
    out.append(
        f"Tended: {state['tended']}; session notes since: {state['session_notes_since']}"
        if state["tended"] else f"Never tended; session notes: {state['session_notes_since']}"
    )
    raw = undistilled_raw(sanctum)
    if raw:
        out.append(f"Undistilled raw ({len(raw)}):\n" + "\n".join(f"  raw/{r}" for r in raw))
    return "\n\n".join(out)


def pending_text(sanctum: Path) -> str | None:
    pending = sanctum / "memory" / "pending.md"
    if pending.is_file():
        text = pending.read_text(encoding="utf-8", errors="replace").strip()
        return text or None
    return None


# ---------------------------------------------------------------------------
# Config resolution (BMad v7)
# ---------------------------------------------------------------------------

# BMad v7 config holds no owner keys: `bmad setup suno` asks only the module's
# questions (read as modules.suno.<key>) and core keeps output_folder. Who the
# owner is and which language they speak live in the sanctum's BOND.md, written
# at First Breath. Before the owner has said their name (no BOND.md, or one
# still carrying OWNER_UNSET), a lone voice file only suggests it: the name is
# reported as `owner_candidate` for Mac to confirm, never used as `user_name`.
CORE_KEYS = ("output_folder",)
OWNER_KEYS = ("user_name", "communication_language", "document_output_language")
SUNO_KEYS = (
    "suno_tier",
    "default_mode",
    "refinement_output",
    "band_profiles_folder",
    "songbook_folder",
    "pytorch_audio_tools",
)
# The SUNO_KEYS defaults are bmod-suno's config_questions defaults (a test holds them equal).
CONFIG_DEFAULTS = {
    "user_name": None,
    "communication_language": "English",
    "document_output_language": "English",
    "output_folder": "{project-root}/_bmad-output",
    "suno_tier": "free",
    "default_mode": "demo",
    "refinement_output": "changes",
    "band_profiles_folder": "{project-root}/docs/band-profiles",
    "songbook_folder": "{project-root}/docs/songbook",
    "pytorch_audio_tools": "off",
}
VOICE_GLOB = "voice-context-*.md"
# What First Breath writes for an owner fact it hasn't learned yet. BOND.md
# carries it until the owner says what to call them; owner_from_bond never
# reads it as a name, and the wake treats it as an unfinished birth.
OWNER_UNSET = "_(not yet known)_"
RESOLVER_REL = ("_bmad", "scripts", "resolve_config.py")


def resolve_bmad_config(project_root: Path) -> tuple[dict, list[str]]:
    """`core.output_folder` and `modules.suno` from BMad's resolve_config.py.

    Returns (values, warnings). Merging the config layers is the resolver's
    job; a failing resolver is reported, never papered over. No resolver is a
    standalone install, the normal case without BMad: the module defaults
    apply and nothing is warned (`bmad_present` exposes the state).
    """
    root = Path(project_root)
    script = root.joinpath(*RESOLVER_REL)
    if not script.is_file():
        return {}, []
    cmd = [sys.executable, str(script), "--project-root", str(root), "--key", "core.output_folder", "--key", "modules.suno"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return {}, [f"BMad config could not be resolved ({exc}); module defaults apply."]
    if proc.returncode != 0:
        reason = (proc.stderr or proc.stdout).strip().splitlines()
        return {}, [f"BMad config is broken ({reason[-1] if reason else 'resolve_config.py exited ' + str(proc.returncode)}); module defaults apply until it is fixed."]
    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return {}, ["resolve_config.py printed no JSON; module defaults apply."]
    values = dict(payload.get("modules.suno") or {})
    if payload.get("core.output_folder"):
        values["output_folder"] = payload["core.output_folder"]
    warnings_out = [] if payload.get("modules.suno") else [
        "No suno answers in BMad's config: the module defaults apply. `bmad setup suno` asks the questions."
    ]
    return values, warnings_out


def bmad_present(project_root: Path) -> bool:
    """True when BMad's config resolver is installed here; False is a standalone install."""
    return Path(project_root).joinpath(*RESOLVER_REL).is_file()


def owner_from_bond(sanctum: Path) -> dict:
    """`user_name` and `communication_language` from BOND.md's Owner Summary."""
    bond = sanctum / "BOND.md"
    found: dict = {}
    if not bond.is_file():
        return found
    labels = {"name": "user_name", "language": "communication_language"}
    for line in bond.read_text(encoding="utf-8", errors="replace").splitlines():
        match = re.match(r"^\s*-\s*\*\*(Name|Language):\*\*\s*(.+?)\s*$", line)
        if match:
            value = match.group(2)
            # An unfilled template token or the not-yet-known marker is not a name.
            if "{" not in value and value != OWNER_UNSET:
                found.setdefault(labels[match.group(1).lower()], value)
    return found


def owner_from_voice_file(project_root: Path) -> str | None:
    """A name the voice file suggests, when exactly one exists.

    The file name holds the slug (`voice-context-mary-jane.md`); its title-cased
    form ("Mary Jane") slugs back to the same file. It is derived from a file
    name, so resolve_config treats it as a candidate until the owner has been met.
    """
    docs = project_root / "docs"
    files = sorted(docs.glob(VOICE_GLOB)) if docs.is_dir() else []
    if len(files) != 1:
        return None
    slug = files[0].stem[len("voice-context-"):]
    return slug.replace("-", " ").title() or None


def owner_not_met(project_root: Path, sanctum: Path) -> bool:
    """True until the owner has said what to call them.

    A BOND.md that still carries OWNER_UNSET or an unfilled template token has
    not met them. With no BOND.md at all, the owner was met only if memory
    says so: the sanctum was born (`memory/.born`, a sanctum that lost its
    bond) or an old store sits at the legacy path (it is converted, not born).
    """
    sanctum = Path(sanctum)
    bond = sanctum / "BOND.md"
    if bond.is_file():
        text = bond.read_text(encoding="utf-8", errors="replace")
        return OWNER_UNSET in text or "{user_name}" in text
    if (sanctum / "memory" / ".born").is_file():
        return False
    legacy = legacy_sanctum_dir(project_root)
    return not (legacy.is_dir() and any(legacy.iterdir()))


def resolve_config(project_root: Path, sanctum: Path | None = None) -> dict:
    """Resolve Mac's config. Never raises; missing pieces fall back to defaults.

    Module answers and output_folder come from BMad's resolve_config.py when
    BMad is installed (`bmad` in the result says whether it is; standalone,
    the module defaults apply without a warning); the owner's name and language from the sanctum's BOND.md, then defaults (greet
    generically, English). A lone voice file names the owner only for a
    memory that has already met its owner but holds no readable name line (an
    older or hand-edited bond, a born sanctum that lost BOND.md, an old store
    being converted); while the owner has not been met (owner_not_met) its
    name is returned as `owner_candidate` and `user_name` stays unset. Config
    values hold `{project-root}`; the model fills it in.
    """
    project_root = Path(project_root)
    sanctum = sanctum or sanctum_dir(project_root)
    values: dict = {}
    sources: list[str] = []

    def fill(source: dict, keys: tuple, label: str) -> None:
        took = False
        for key in keys:
            if values.get(key) in (None, "") and source.get(key) not in (None, ""):
                values[key] = str(source[key])
                took = True
        if took and label not in sources:
            sources.append(label)

    bmad_values, warnings_out = resolve_bmad_config(project_root)
    fill(bmad_values, CORE_KEYS + SUNO_KEYS, "resolve_config.py")

    fill(owner_from_bond(sanctum), OWNER_KEYS, "BOND.md")
    voice_name = owner_from_voice_file(project_root)
    candidate = None
    if voice_name and not values.get("user_name"):
        if owner_not_met(project_root, sanctum):
            candidate = voice_name
        else:
            fill({"user_name": voice_name}, ("user_name",), "voice file")
    if values.get("communication_language"):
        values.setdefault("document_output_language", values["communication_language"])

    for key, default in CONFIG_DEFAULTS.items():
        if values.get(key) in (None, ""):
            values[key] = default
    if candidate:
        warnings_out.append(
            f"user_name not known yet: the one voice file suggests \"{candidate}\". "
            "Ask the owner whether that is them before using the name or loading the file."
        )
    elif not values.get("user_name"):
        warnings_out.append(
            "user_name not known yet (BOND.md has no name, no single voice file): ask what to call the owner."
        )
    return {"values": values, "sources": sources or ["defaults"], "warnings": warnings_out,
            "owner_candidate": candidate, "bmad": bmad_present(project_root)}


def normalize_username(name: str) -> str:
    """Lowercase, spaces to hyphens (the voice-file naming rule)."""
    return name.strip().lower().replace(" ", "-")


def folder_entry(value: str | None, default: str, project_root: Path) -> str:
    """A config folder answer as the sanctum templates write it.

    `{project-root}` is filled in and a relative value resolves from the root,
    as `_shared/bmad_config.module_path` reads the same answers for the scripts.
    A folder inside the project is written project-relative (`docs/songbook`,
    the form the Dominion has always used); one outside it stays absolute. No
    trailing slash: the template adds it.
    """
    root = Path(project_root)
    text = (value or default).replace("{project-root}", str(root)).replace("{project_root}", str(root))
    path = Path(text)
    if not path.is_absolute():
        path = root / path
    path = Path(os.path.normpath(path))
    try:
        return path.relative_to(Path(os.path.normpath(root))).as_posix() or "."
    except ValueError:
        return path.as_posix()


def template_variables(project_root: Path, config: dict | None = None, birth_date: str | None = None) -> dict:
    """The substitution map for sanctum templates. Owner facts not yet known stay OWNER_UNSET.

    `songbook_folder` and `band_profiles_folder` are the module's answers
    (`modules.suno.*`, through BMad's resolver), so the Dominion and the
    memory layout name the folders the other skills and scripts use.

    `{project-root}` is deliberately not in the map: the sanctum keeps the
    placeholder, which Mac resolves at run time as he does `{skill-root}` (the
    nearest folder holding `_bmad/`), and its paths are written
    project-relative. An absolute root baked in at First Breath or by an
    upgrade would point at one machine's, or one worktree's, checkout only
    (issue #34).
    """
    from datetime import date

    values = (config or resolve_config(project_root))["values"]
    user = values.get("user_name")
    known_language = user is not None and values.get("communication_language")
    profiles = folder_entry(
        values.get("band_profiles_folder"), CONFIG_DEFAULTS["band_profiles_folder"], Path(project_root))
    return {
        "user_name": user or OWNER_UNSET,
        "user_slug": normalize_username(user) if user else "<owner>",
        "communication_language": known_language or OWNER_UNSET,
        "birth_date": birth_date or date.today().isoformat(),
        "songbook_folder": folder_entry(
            values.get("songbook_folder"), CONFIG_DEFAULTS["songbook_folder"], Path(project_root)),
        "band_profiles_folder": profiles,
        # Band playlist YAMLs sit beside the band-profiles folder (the scripts'
        # `playlists_dir`), so the Dominion must follow that folder when it moves.
        "playlists_folder": PurePosixPath(profiles).parent.as_posix(),
    }


def substitute_vars(content: str, variables: dict) -> str:
    for key, value in variables.items():
        content = content.replace(f"{{{key}}}", value)
    return content


# ---------------------------------------------------------------------------
# CAPABILITIES.md
# ---------------------------------------------------------------------------

AGENT_SKILL_NAME = "suno-agent-band-manager"

# Codes a user may still type at Mac; they route to the target code. This is
# the one place an alias is defined: no capability file carries it, and the
# routing table and CAPABILITIES.md are built from here. Feedback Loop (FL) is
# folded into Refine Song (RS), which runs the suno-feedback-elicitor skill
# inside it.
MENU_ALIASES = {"FL": "RS"}


def generate_capabilities_md() -> str:
    """CAPABILITIES.md: where the roster comes from, the aliases, and the authoring pointer.

    The roster itself is not copied here: the wake reads it from capability
    frontmatter each waking and prints it as the menu.
    """
    aliases = "; ".join(f"{alias} routes to [{code}]" for alias, code in MENU_ALIASES.items())
    lines = [
        "# Capabilities",
        "",
        "## Built-in",
        "",
        "The menu the wake prints is my roster, read from frontmatter each waking: the built-ins "
        "from my skill's `references/`, then the ones I learned from `capabilities/`. A learned "
        "file with a built-in's `code` replaces it, and one with `retired: true` drops it."
        + (f" {aliases}." if aliases else ""),
        "",
        "## How to Add a Capability",
        "",
        "When the owner wants me to learn something new, I follow `references/capability-authoring.md`.",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# access-boundaries.md (the loaded-first Dominion contract)
# ---------------------------------------------------------------------------

ACCESS_BOUNDARIES_TEMPLATE = "ACCESS-BOUNDARIES-seed.md"


def render_access_boundaries(assets_dir: Path, variables: dict) -> str | None:
    """The access-boundaries.md body from its template, or None if it is missing."""
    template_path = assets_dir / ACCESS_BOUNDARIES_TEMPLATE
    if not template_path.exists():
        return None
    return substitute_vars(template_path.read_text(encoding="utf-8"), variables)


def write_access_boundaries(out_dir: Path, assets_dir: Path, variables: dict) -> str | None:
    """Write access-boundaries.md from the template. Returns the name, or None.

    The caller decides whether to call this: a preserved bespoke file must not
    be passed through here.
    """
    body = render_access_boundaries(assets_dir, variables)
    if body is None:
        return None
    (out_dir / "access-boundaries.md").write_text(body, encoding="utf-8")
    return "access-boundaries.md"


# ---------------------------------------------------------------------------
# v2 creed shards (the v1 -> v2 converter only)
# ---------------------------------------------------------------------------

# migrate_sidecar_to_v2.py slices a skill creed into v2 shard files when the
# skill folder holds one. A v7 sanctum is never seeded from it: the disciplines
# ship as references/discipline-*.md.
CREED_SOURCE_REL = ("assets", "creed.md")
CREED_SOURCE_LABEL = "/".join(CREED_SOURCE_REL)


def creed_source(skill_path: Path) -> Path:
    """The authored creed inside the skill folder."""
    return Path(skill_path).joinpath(*CREED_SOURCE_REL)


SECTION_SPLIT_RE = re.compile(r"(?m)^(?=##\s)")
# Within a creed section, the rule sits above this heading and its story below it.
INCIDENT_MARKER_RE = re.compile(r"(?m)^### Why — the incident\s*$")

# Source creed "## " headings -> shard destinations (prefix match).
SHARD_ROUTING = {
    "creed-workshop-capture.md": ["Workshop Capture Discipline"],
    "creed-disciplines.md": [
        "Research Discipline",
        "Thematic Discipline",
        "Catalog Verification Discipline",
        "Document State Marker Discipline",
        "Hedge Preservation Discipline",
        "Milestone Auto-Save",
    ],
    "creed-package-assembly.md": ["Package Assembly Rule"],
}
# Headings the CREED core template carries. The shipped creed source no longer
# has them; one that still does (an older bundle) is not sharded and not warned about.
CORE_HEADINGS = ("Mission", "Principles")


def _heading_of(section: str) -> str:
    return section.splitlines()[0].strip() if section.strip() else ""


def unrouted_headings(creed_text: str) -> list[str]:
    """Source creed headings that no shard takes and the core does not carry."""
    out: list[str] = []
    for section in SECTION_SPLIT_RE.split(creed_text):
        if not section.strip().startswith("##"):
            continue
        body = _heading_of(section).lstrip("#").strip()
        if any(body.startswith(p) for prefixes in SHARD_ROUTING.values() for p in prefixes):
            continue
        if any(body.startswith(c) for c in CORE_HEADINGS):
            continue
        out.append(body)
    return out


def shard_creed(creed_text: str) -> dict[str, str]:
    """Slice the source creed into shard files by heading prefix.

    Returns {shard_filename: content}, plus a `creed-incident-log.md` that
    gathers the sections carrying a `### Why — the incident` story. A heading that no shard
    takes (and that the core does not carry) raises a UserWarning, so a new
    discipline added to the creed cannot silently miss a freshly born sanctum.
    """
    for heading in unrouted_headings(creed_text):
        warnings.warn(
            f"{CREED_SOURCE_LABEL} heading not routed to any shard: '{heading}'. "
            "Add it to SHARD_ROUTING in _sanctum_seed.py.",
            UserWarning,
            stacklevel=2,
        )

    sections = [p for p in SECTION_SPLIT_RE.split(creed_text) if p.strip().startswith("##")]
    shard_content: dict[str, list[str]] = {name: [] for name in SHARD_ROUTING}
    incident_sections: list[str] = []

    for section in sections:
        heading_body = _heading_of(section).lstrip("#").strip()
        routed = False
        for shard_name, prefixes in SHARD_ROUTING.items():
            if any(heading_body.startswith(p) for p in prefixes):
                shard_content[shard_name].append(section.rstrip() + "\n")
                routed = True
                break
        if not routed:
            continue
        if INCIDENT_MARKER_RE.search(section) or "instance" in heading_body.lower():
            incident_sections.append(section.rstrip() + "\n")

    out: dict[str, str] = {}
    for shard_name, secs in shard_content.items():
        if not secs:
            continue
        title = shard_name.replace("creed-", "").replace(".md", "").replace("-", " ").title()
        header = (
            f"# Mac — Creed Shard: {title}\n\n"
            "> Loaded on demand. Lifted verbatim from the skill creed. The "
            "always-loaded CORE (Mission, Three Laws, Sacred Truth, Package "
            "Assembly core) lives in `CREED.md`.\n"
        )
        out[shard_name] = header + "\n" + "\n".join(secs).rstrip() + "\n"

    incident_body = "\n".join(incident_sections).rstrip() if incident_sections else (
        "_No verbose incident narratives extracted._"
    )
    out["creed-incident-log.md"] = (
        "# Mac — Creed Incident Log\n\n"
        "> Not loaded on waking. Verbose narratives behind the documented "
        "discipline-failure incidents — the 'why' archive. The rules themselves "
        "live in the creed shards; this is reference only.\n\n"
        + incident_body
        + "\n"
    )
    return out


# ---------------------------------------------------------------------------
# v7 memory files: standing sections, learned discipline additions, Dominion
# ---------------------------------------------------------------------------


def _slug(text: str, limit: int = 60) -> str:
    text = re.sub(r"[`*_\[\]()\"'’“”]", "", text.lower())
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if len(text) > limit:
        text = text[:limit].rsplit("-", 1)[0]
    return text or "untitled"


# A v2 MEMORY.md section (lower-cased heading prefix) -> its v7 standing file.
# The converter and First Breath (which seeds from assets/MEMORY-seed.md) share it.
MEMORY_SECTION_FILES = {
    "current work": "memory/work/current.md",
    "user preferences": "memory/owner/preferences.md",
    "downloads": "memory/work/downloads.md",
    "default exclusions": "memory/work/default-exclusions.md",
    "active band profiles": "memory/bands/active.md",
    "module state": "memory/module/state.md",
    "pending / parked work": "memory/work/parked.md",
    "pulse report": "memory/pending.md",
    "session history": "memory/work/session-history.md",
}
# MEMORY.md sections an older layout generated from the songbook. They get no
# file: songbook_catalog.py answers catalog questions on demand.
DERIVED_MEMORY_SECTIONS = ("recently published", "catalog status")


def split_sections(text: str, level: int = 2) -> tuple[str, list[tuple[str, str]]]:
    """(preamble, [(heading, body)]) split on headings of `level`; code fences respected."""
    marker = "#" * level + " "
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if not fenced and line.startswith(marker):
            sections.append((line[len(marker):].strip(), []))
            continue
        (sections[-1][1] if sections else preamble).append(line)
    return "\n".join(preamble).strip(), [(h, "\n".join(b).strip()) for h, b in sections]


def memory_section_file(heading: str) -> str | None:
    """The standing file for a MEMORY.md section: None for a derived catalog
    section (it has no file), memory/misc/ for an unknown one."""
    lower = heading.lower()
    if any(lower.startswith(k) for k in DERIVED_MEMORY_SECTIONS):
        return None
    key = next((k for k in MEMORY_SECTION_FILES if lower.startswith(k)), None)
    return MEMORY_SECTION_FILES[key] if key else f"memory/misc/{_slug(heading)}.md"


def discipline_name(text: str) -> str:
    """The name a discipline goes by, from its heading ("Research Discipline —
    ...") or an older file stem ("research-discipline"): `research`. The skill
    ships it as references/discipline-<name>.md; what Mac learned on top lives
    in memory/disciplines/<name>.md, its stories in memory/incidents/<name>.md."""
    slug = _slug(text.split("—")[0])
    for suffix in ("-discipline", "-rule"):
        if slug.endswith(suffix) and slug != suffix[1:]:
            slug = slug[: -len(suffix)]
    return slug


def discipline_file(heading: str) -> str:
    """memory/disciplines/<file> (or memory/incidents/<file>) for a discipline heading."""
    return discipline_name(heading) + ".md"


def render_dominion(assets_dir: Path, variables: dict) -> str:
    """The Dominion section body for CREED.md: the access-boundaries template's sections."""
    body = render_access_boundaries(assets_dir, variables)
    if body is None:
        return "_The access-boundaries template is missing; reinstall the skill._"
    parts = [p for p in SECTION_SPLIT_RE.split(body) if p.strip().startswith("##")]
    return "\n\n".join("#" + p.strip() for p in parts)


# ---------------------------------------------------------------------------
# Template base: the shipped text each sanctum file last took
# ---------------------------------------------------------------------------

# upgrade_sanctum.py compares three texts, not two: the live file, the text the
# skill ships now, and the shipped text the sanctum last took (its base). Live
# equal to its base means nobody changed it, so a newer template replaces it
# safely; live different from its base is the owner's (or Mac's) own text and
# is never replaced without the owner. An owner's "keep" records the current
# template as the base, so the same proposal doesn't come back until the
# template changes again.
TEMPLATE_BASE_REL = "memory/.template-base.json"
TEMPLATED_IDENTITY = ("PERSONA.md", "CREED.md", "BOND.md", "HOW-I-REMEMBER.md", "PULSE.md")
PREAMBLE = "(preamble)"


def template_units(text: str) -> list[tuple[str, str]]:
    """[(heading, text)] of an identity file, the text before the first `## ` as the preamble."""
    out: list[tuple[str, str]] = []
    for i, part in enumerate(SECTION_SPLIT_RE.split(text)):
        if not part:
            continue
        if i == 0 and not part.startswith("## "):
            out.append((PREAMBLE, part))
        else:
            out.append((part.splitlines()[0].strip(), part))
    return out


def unit_key(name: str, heading: str | None = None) -> str:
    """The base key of a section (`CREED.md ## Principles`) or a whole file (`memory/disciplines/x.md`)."""
    return name if heading is None else f"{name} {heading}"


def load_template_base(sanctum: Path) -> dict[str, dict]:
    """{unit key: {"text", "status", "date"}}; empty when there is no record (older sanctums)."""
    path = Path(sanctum) / TEMPLATE_BASE_REL
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    units = data.get("units") if isinstance(data, dict) else None
    return {k: v for k, v in (units or {}).items() if isinstance(v, dict) and isinstance(v.get("text"), str)}


def save_template_base(sanctum: Path, units: dict[str, dict]) -> None:
    path = Path(sanctum) / TEMPLATE_BASE_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "units": dict(sorted(units.items()))}
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def base_entries(name: str, text: str, today: str, template_text: str | None = None) -> dict[str, dict]:
    """Base records for one file just written from the templates.

    With `template_text`, only the units identical to the template are
    recorded (a converter that kept some owner sections records just the rest).
    """
    if name.startswith("memory/"):
        if template_text is not None and text.strip() != template_text.strip():
            return {}
        return {unit_key(name): {"text": text, "status": "taken", "date": today}}
    shipped = dict(template_units(template_text)) if template_text is not None else None
    out = {}
    for heading, body in template_units(text):
        if shipped is not None and (heading not in shipped or shipped[heading].strip() != body.strip()):
            continue
        out[unit_key(name, heading)] = {"text": body, "status": "taken", "date": today}
    return out


def record_seeded_base(sanctum: Path, today: str) -> str:
    """Record a freshly seeded sanctum's identity files as its base."""
    sanctum = Path(sanctum)
    units: dict[str, dict] = {}
    for name in TEMPLATED_IDENTITY:
        path = sanctum / name
        if path.is_file():
            units.update(base_entries(name, path.read_text(encoding="utf-8"), today))
    save_template_base(sanctum, units)
    return TEMPLATE_BASE_REL
