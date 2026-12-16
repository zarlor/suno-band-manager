#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Waking for Mac (suno-agent-band-manager).

One script decides the mode and gathers what activation needs:

  - config: BMad v7's `modules.suno` answers and output_folder, plus the
    owner's name and language from the sanctum's BOND.md — no separate step
  - `bmad`: whether BMad is installed here. False is a standalone install,
    the normal case: the module defaults apply and nothing is warned
  - the sanctum state: absent / v7 / v2 / v1 / damaged (case-sensitive
    markers; an incomplete identity set is damaged). The v7 sanctum is
    `_bmad/memory/suno-agent-band-manager/`; a v1/v2 store at the legacy
    `_bmad/_memory/band-manager-sidecar/` routes to its conversion, and a
    partial one, or any old store beside a damaged v7 sanctum, is named in
    `legacy_store` so it is never born over or left unmentioned
  - the dynamic menu and a code-keyed routing table from capability
    frontmatter: built-ins in the skill's references/, learned ones in the
    sanctum's capabilities/, read through the stock wake.py (null with a
    warning when no capability file is found — the sanctum still wakes)
  - `effective`: suno_tier, default_mode and refinement_output, each with its
    value and source (config, then a `- key: value` line in the sanctum's
    memory/owner/preferences.md, then the shipped default, else unset)
  - the voice file and docs/mac-preferences.md, with their sizes; while the
    owner has not been met, the name a lone voice file suggests is
    `voice_context.owner_candidate`, never `config.user_name`
  - the customization: the resolved `agent.icon` (the greeting leads with it)
    and the override arrays

Default output is JSON (headless callers, tests). `--wake` prints a MODE line,
the state as compact JSON, the menu as its own block, the identity files in load order and a generated map of
memory/ and raw/ (plus memory/pending.md when it has content) in one pass, so
the agent becomes itself in a single read. `--pulse` adds PULSE.md.

Usage:
    uv run {skill-root}/scripts/pre_activate.py <project-root> [--wake] [--pulse] [--scaffold]
                                   [--user-name NAME] [--sanctum-dir PATH] [-o OUTPUT]

Options:
    --wake          Print MODE + state + sanctum files (one-pass wake).
    --pulse         Pulse wake: also print PULSE.md (implies --wake).
    --scaffold      Scaffold the v7 sanctum (via init_sanctum.py) if it is absent.
    --user-name     Override the configured user name (voice-file matching).
    --sanctum-dir   Override the sanctum directory (staging copies, tests);
                    --scaffold then builds there too.
    -o, --output    Write the output to a file instead of stdout.

Exit codes: 0 ok; 1 the scaffold failed (MODE: SCAFFOLD_FAILED, with the
reason); 2 the project root is not a directory (MODE: ERROR and a Reason line
under --wake/--pulse, `{"status": "error", "mode": "ERROR", "reason": ...}`
otherwise).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load_script(name: str):
    spec = spec_from_file_location(name, Path(__file__).resolve().parent / f"{name}.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_seed = _load_script("_sanctum_seed")
# The stock wake: the capability roster is read with its frontmatter functions.
_wake = _load_script("wake")

AGENT_SKILL_NAME = _seed.AGENT_SKILL_NAME
SANCTUM_LOAD_ORDER = _seed.SANCTUM_LOAD_ORDER
PULSE_LOAD_ORDER = _seed.PULSE_LOAD_ORDER
MENU_ALIASES = _seed.MENU_ALIASES
normalize_username = _seed.normalize_username

VOICE_FILE_PREFIX = "voice-context-"
VOICE_FILE_SUFFIX = ".md"
PREFERENCES_FILE = "docs/mac-preferences.md"


def resolve_sanctum_dir(project_root: Path, sanctum_dir: str | None) -> Path:
    return _seed.sanctum_dir(project_root, sanctum_dir)


def file_size(path: Path) -> dict:
    """Size facts for a loaded file. tokens_est is chars/4 (a rough guide)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return {
        "chars": len(text),
        "lines": text.count("\n") + (1 if text and not text.endswith("\n") else 0),
        "tokens_est": round(len(text) / 4),
    }


def detect_voice_files(project_root: Path, user_name: str | None) -> dict:
    """Voice files in docs/, the one matching the user, and docs/mac-preferences.md."""
    docs_dir = project_root / "docs"
    result: dict = {
        "voice_files": [],
        "matched_file": None,
        "expected_filename": None,
        "mac_preferences": None,
        "preference_shards": [],
        "sizes": {},
    }
    if user_name:
        result["expected_filename"] = f"{VOICE_FILE_PREFIX}{normalize_username(user_name)}{VOICE_FILE_SUFFIX}"
    if docs_dir.is_dir():
        for path in sorted(docs_dir.glob(f"{VOICE_FILE_PREFIX}*{VOICE_FILE_SUFFIX}")):
            rel_path = str(path.relative_to(project_root))
            result["voice_files"].append(rel_path)
            if result["expected_filename"] and path.name == result["expected_filename"]:
                result["matched_file"] = rel_path
    prefs = project_root / PREFERENCES_FILE
    if prefs.is_file():
        result["mac_preferences"] = PREFERENCES_FILE
    if docs_dir.is_dir():
        result["preference_shards"] = [
            str(p.relative_to(project_root)) for p in sorted(docs_dir.glob("mac-preferences-*.md"))
            if p.stem != "mac-preferences-archive"
        ]
    for rel in (result["matched_file"], result["mac_preferences"]):
        if rel:
            result["sizes"][rel] = file_size(project_root / rel)
    return result


def detect_sync_package(project_root: Path) -> dict:
    """A portable-sync archive waiting to be unpacked (docs/ first, then root)."""
    for rel_path in ("docs/portable-sync.tar.gz", "portable-sync.tar.gz"):
        if (project_root / rel_path).is_file():
            return {"found": True, "path": rel_path}
    return {"found": False, "path": None}


def template_upgrade(project_root: Path, sanctum: Path, skill_dir: Path) -> dict | None:
    """What a module update left for this sanctum: safe template changes, and
    changes holding the owner's own lines that Mac integrates (upgrade_sanctum.py).
    None when it can't be checked; the wake never fails over it."""
    try:
        spec = spec_from_file_location("upgrade_sanctum", Path(__file__).resolve().parent / "upgrade_sanctum.py")
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)
        report = mod.plan(project_root, sanctum, skill_dir)
    except Exception:  # noqa: BLE001 — a broken upgrade check must not stop the wake
        return None
    if report.get("status") != "dry-run":
        return None
    return mod.pending_summary(report)


def tool_updates(sanctum: Path, skill_dir: Path) -> tuple[dict | None, str | None]:
    """Cached version check for `uv` and audio-analysis script packages (_tool_check.py).

    Returns (report, warning_line). Never downloads wheels and never stops the wake.
    """
    try:
        spec = spec_from_file_location("_tool_check", Path(__file__).resolve().parent / "_tool_check.py")
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)
        report = mod.check_tool_updates(sanctum, skill_dir)
        return report, mod.format_warning(report)
    except Exception:  # noqa: BLE001 — a broken tool check must not stop the wake
        return None, None


def keeper_records(project_root: Path, sanctum: Path, config: dict) -> tuple[list[dict] | None, list[dict] | None]:
    """(unrecorded, unmeasured) recent keepers in docs/audio/ (_keeper_records.py):
    ones that no songbook entry, decision log or current.md bullet mentions, and
    ones missing a standard measurement archive. None when it can't be checked."""
    try:
        spec = spec_from_file_location("_keeper_records", Path(__file__).resolve().parent / "_keeper_records.py")
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception:  # noqa: BLE001 — a broken record check must not stop the wake
        return None, None
    results = []
    for check in (
        lambda: mod.unrecorded_keepers(
            project_root,
            sanctum,
            songbook_folder=config.get("songbook_folder"),
            band_profiles_folder=config.get("band_profiles_folder"),
        ),
        lambda: mod.unmeasured_keepers(project_root, pytorch_audio_tools=config.get("pytorch_audio_tools") or "off"),
    ):
        try:
            results.append(check())
        except Exception:  # noqa: BLE001
            results.append(None)
    return results[0], results[1]


def stale_checkpoint(project_root: Path, sanctum: Path, config: dict) -> dict | None:
    """current.md bullets the songbook or playlists contradict, and "not published"
    claims no record settles (_checkpoint_check.py). None when it can't be checked."""
    try:
        spec = spec_from_file_location("_checkpoint_check", Path(__file__).resolve().parent / "_checkpoint_check.py")
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.check(
            project_root,
            sanctum / "memory" / "work" / "current.md",
            mod._folder(config.get("songbook_folder"), "docs/songbook", project_root),
            mod._folder(config.get("band_profiles_folder"), "docs/band-profiles", project_root),
        )
    except Exception:  # noqa: BLE001 — a broken checkpoint check must not stop the wake
        return None

# Hosts whose hooks can run Mac's guards (pipeline_guard.py), where the project
# shows them, and the settings file that holds the guard once configure_guard.py set it.
GUARD_HOSTS = (
    ("claude", "Claude Code", ".claude", (".claude/settings.local.json", ".claude/settings.json"), "~/.claude/settings.json"),
    ("agy", "Antigravity", ".agents", (".agents/hooks.json",), "~/.gemini/antigravity-cli"),
)
_GUARD_ANSWER_RE = re.compile(r"guard hooks \((claude|agy)\)", re.IGNORECASE)


REPOSITORY_RE = re.compile(r"^- \*\*Repository:\*\*\s*(.*)$", re.MULTILINE)


def repository_unasked(sanctum: Path) -> bool:
    """True when BOND.md holds no answer to First Breath's "theirs alone, or shared?" question.

    A sanctum born before the question existed never had it asked; the line is
    missing or still holds the template's placeholder.
    """
    bond = sanctum / "BOND.md"
    if not bond.is_file():
        return False
    match = REPOSITORY_RE.search(bond.read_text(encoding="utf-8", errors="replace"))
    return match is None or not match.group(1).strip() or match.group(1).strip().startswith("_(")


def guard_hook_offers(project_root: Path, sanctum: Path, home: Path | None = None) -> list[dict]:
    """Hook-capable hosts in use here whose guard hooks aren't set up and that the
    owner hasn't answered about (a `Guard hooks (<host>):` line in
    memory/owner/preferences.md). Antigravity counts only when it is installed."""
    home = home or Path.home()
    try:
        prefs = (sanctum / "memory" / "owner" / "preferences.md").read_text(encoding="utf-8")
    except OSError:
        prefs = ""
    answered = {m.lower() for m in _GUARD_ANSWER_RE.findall(prefs)}
    offers = []
    for key, name, folder, settings, marker in GUARD_HOSTS:
        if key in answered or not (project_root / folder).is_dir():
            continue
        user_level = home / marker.removeprefix("~/")
        if key == "agy" and not (user_level.exists() or (project_root / settings[0]).is_file()):
            continue  # a .agents/ folder alone is shared by several hosts
        files = [project_root / f for f in settings] + ([user_level] if key == "claude" else [])
        configured = False
        for f in files:
            try:
                configured |= f.is_file() and re.search(r"pipeline[-_]guard", f.read_text(encoding="utf-8")) is not None
            except (OSError, UnicodeDecodeError):
                continue
        if not configured:
            offers.append({"host": key, "name": name, "settings": settings[0]})
    return offers


def locate(project_root: Path, sanctum_dir: str | None = None) -> tuple[Path, dict]:
    """The sanctum to wake from: the v7 path, or a v1/v2 store at the legacy path."""
    return _seed.locate_sanctum(project_root, sanctum_dir)


def detect_sidecar_format(project_root: Path, sanctum_dir: str | None = None) -> dict:
    """absent / v7 / v2 / v1 / damaged — see _sanctum_seed.classify_sanctum."""
    return locate(project_root, sanctum_dir)[1]


def check_first_run(project_root: Path, sanctum_dir: str | None = None) -> bool:
    """True only when the sanctum is absent."""
    return detect_sidecar_format(project_root, sanctum_dir)["sidecar_format"] == "absent"


def scaffold_sidecar(project_root: Path, skill_dir: Path, sanctum_dir: str | None = None) -> dict:
    """Scaffold the v7 sanctum by delegating to init_sanctum.py."""
    init_script = skill_dir / "scripts" / "init_sanctum.py"
    if not init_script.is_file():
        return {"scaffolded": False, "error": True, "message": f"init_sanctum.py not found at {init_script}"}
    cmd = [sys.executable, str(init_script), str(project_root), str(skill_dir), "--format", "json"]
    if sanctum_dir:
        cmd += ["--sanctum-dir", str(sanctum_dir)]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except OSError as exc:
        return {"scaffolded": False, "error": True, "message": f"could not invoke init_sanctum.py: {exc}"}
    payload: dict = {}
    if result.stdout.strip():
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError:
            payload = {"raw_output": result.stdout.strip()}
    if not isinstance(payload, dict):
        payload = {"raw_output": payload}
    out = {
        "scaffolded": result.returncode == 0,
        "via": "init_sanctum.py",
        "sanctum_path": str(resolve_sanctum_dir(project_root, sanctum_dir)),
        "init_result": payload,
        "files_created": payload.get("created", []),
    }
    if result.returncode != 0:
        # The reason, wherever init_sanctum.py put it: its JSON message, else
        # the tail of stderr (a bad argument, a permission error, a traceback).
        out["error"] = True
        out["message"] = (
            payload.get("message")
            or result.stderr.strip()[-300:]
            or f"init_sanctum.py exited {result.returncode} with no output"
        )
    return out


# ---------------------------------------------------------------------------
# Menu + routing: capability frontmatter, read through the stock wake.py
# ---------------------------------------------------------------------------

# A capability without an `order` comes after the ordered ones, by file name.
UNORDERED = 10_000


def references_dir(skill_dir: Path) -> Path:
    """Where the built-in capabilities live: the skill's references/."""
    return skill_dir / "references"


def _order(meta: dict) -> int:
    try:
        return int(str(meta.get("order", "")).strip())
    except ValueError:
        return UNORDERED


def _shared_codes(folder: Path, label: str, skip: set[str]) -> list[str]:
    """Files in folder that carry the same `code`; wake.py's capability_rows keeps the last one."""
    by_code: dict[str, list[str]] = {}
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        meta = None if path.name in skip else _wake.read_frontmatter(path)
        if meta and meta.get("code"):
            by_code.setdefault(str(meta["code"]), []).append(f"{label}/{path.name}")
    return [
        f"{', '.join(files[:-1])}: [{code}] is also the code of {files[-1]}, which takes it"
        for code, files in by_code.items()
        if len(files) > 1
    ]


def _route(meta: dict, source: str, root: Path) -> dict:
    """Routing entry: `name` (the action, else the file's stem), `type` and `target`.

    A file naming a `skill` routes to that installed skill, with `stub` the
    file that says what to pass it (a skill-root path, or a learned file's
    absolute path); a built-in prompt's target is its skill-root path, a
    learned one's the file's absolute path.
    """
    name = str(meta.get("action") or Path(source).stem)
    if meta.get("skill"):
        stub = str(root / source) if source.startswith("capabilities/") else source
        return {"name": name, "type": "skill", "target": str(meta["skill"]), "stub": stub}
    if source.startswith("capabilities/"):
        return {"name": name, "type": "learned", "target": str(root / source)}
    return {"name": name, "type": "prompt", "target": source}


def capability_roster(skill_dir: Path, sanctum: Path | None) -> tuple[list[dict], list[str]]:
    """Menu entries in menu order, and a warning for each capability file kept off the menu.

    Built-ins come from the frontmatter of the skill's references/, learned ones
    from the sanctum's capabilities/, both read by wake.py's capability_rows: a
    learned file with a built-in's `code` replaces it and keeps its place, and
    `retired: true` drops it. Entries sort by their `order`, then by file. A
    file whose frontmatter does not parse or lacks `name` or `code`, a code two
    files share, and a code that is a menu alias are warned.
    """
    refs = references_dir(skill_dir)
    built_in, problems = _wake.capability_rows(refs, "references", _wake.SKILL_ONLY_FILES)
    problems += _shared_codes(refs, "references", _wake.SKILL_ONLY_FILES)
    learned: dict = {}
    if sanctum is not None:
        caps = sanctum / "capabilities"
        learned, learned_problems = _wake.capability_rows(caps, "capabilities", set())
        problems += learned_problems + _shared_codes(caps, "capabilities", set())
    entries = []
    for code, (meta, source) in {**built_in, **learned}.items():
        if _wake.is_true(meta.get("retired")):
            continue
        if code in MENU_ALIASES:
            problems.append(f"{source}: [{code}] clashes with the alias for [{MENU_ALIASES[code]}]")
            continue
        is_learned = code in learned
        order = _order(meta)
        if is_learned and order == UNORDERED and code in built_in:
            order = _order(built_in[code][0])
        name, desc = (" ".join(str(meta.get(k, "")).split()) for k in ("name", "description"))
        entries.append({
            "code": code,
            "name": name,
            "description": f"{desc} (learned)" if is_learned else desc,
            "sort": (order, is_learned, source),
            "route": _route(meta, source, sanctum if is_learned else skill_dir),
        })
    entries.sort(key=lambda e: e["sort"])
    return entries, [f"{problem}; left off the menu." for problem in problems]


# The settings the routes act on, and where each one's value came from.
EFFECTIVE_KEYS = ("suno_tier", "default_mode", "refinement_output")
PREFERENCES_REL = ("memory", "owner", "preferences.md")
# A setting the owner stated, kept as a fixed line in memory/owner/preferences.md: `- suno_tier: pro`.
_PREFERENCE_LINE_RE = re.compile(
    r"^- (" + "|".join(EFFECTIVE_KEYS) + r"):[ \t]*([A-Za-z0-9][\w-]*)[ \t]*\r?$", re.MULTILINE
)


def preference_settings(sanctum: Path) -> dict:
    """The EFFECTIVE_KEYS lines in memory/owner/preferences.md; the last line for a key wins."""
    try:
        text = sanctum.joinpath(*PREFERENCES_REL).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    return dict(_PREFERENCE_LINE_RE.findall(text))


def effective_settings(config_values: dict, preferences: dict) -> dict:
    """{key: {value, source}} per EFFECTIVE_KEYS: config, then preferences, then the shipped default.

    `config_values` are only what BMad's config set (`modules.suno`), not the
    defaults resolve_config fills in. Config wins over preferences: a value
    set in config is the team's or the owner's deliberate setting, and
    preferences hold what the owner said in conversation where config is silent
    (always, on a standalone install). A key with none of the three is
    null with source "unset".
    """
    out = {}
    for key in EFFECTIVE_KEYS:
        if config_values.get(key) not in (None, ""):
            out[key] = {"value": str(config_values[key]), "source": "config"}
        elif preferences.get(key):
            out[key] = {"value": preferences[key], "source": "preferences"}
        elif _seed.CONFIG_DEFAULTS.get(key) not in (None, ""):
            out[key] = {"value": _seed.CONFIG_DEFAULTS[key], "source": "default"}
        else:
            out[key] = {"value": None, "source": "unset"}
    return out


CUSTOMIZATION_ARRAYS = ("activation_steps_prepend", "activation_steps_append", "persistent_facts")


def shipped_icon(skill_dir: Path) -> str:
    """`agent.icon` as the skill's own customize.toml ships it ("" when unreadable)."""
    try:
        data = tomllib.loads((skill_dir / "customize.toml").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return ""
    agent = data.get("agent")
    icon = agent.get("icon") if isinstance(agent, dict) else None
    return icon if isinstance(icon, str) else ""


def resolve_customization(project_root: Path, skill_dir: Path) -> tuple[dict, str | None]:
    """The agent's resolved icon and v7 override arrays from BMad's resolve_customization.py.

    Without the resolver (a standalone install, which is normal) the shipped
    defaults apply quietly: the icon in the skill's customize.toml and empty
    arrays. A resolver that fails is reported, and the defaults apply.
    """
    empty = {"icon": shipped_icon(skill_dir), **{key: [] for key in CUSTOMIZATION_ARRAYS}}
    script = project_root / "_bmad" / "scripts" / "resolve_customization.py"
    if not script.is_file():
        return empty, None
    cmd = [sys.executable, str(script), "--skill", str(skill_dir), "--project-root", str(project_root), "--key", "agent"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        agent = (json.loads(proc.stdout or "{}") or {}).get("agent") or {}
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        return empty, f"customization could not be resolved ({exc}); shipped defaults apply."
    if proc.returncode != 0:
        return empty, f"customization could not be resolved ({(proc.stderr or '').strip()[-200:]}); shipped defaults apply."
    if not isinstance(agent, dict):
        return empty, "customization could not be resolved (agent is not a table); shipped defaults apply."
    icon = agent.get("icon")
    resolved = {"icon": icon if isinstance(icon, str) and icon else empty["icon"]}
    for key in CUSTOMIZATION_ARRAYS:
        value = agent.get(key)
        resolved[key] = list(value) if isinstance(value, list) else []
    return resolved, None


def render_menu(entries: list[dict]) -> str:
    """Mac's menu: one numbered line per roster entry, built-ins then learned."""
    lines = ["What would you like to do today?\n"]
    for i, entry in enumerate(entries, 1):
        lines.append(f"{i}. [{entry['code']}] {entry['name']} — {entry['description'] or 'No description'}")
    return "\n".join(lines)


def build_routing_table(entries: list[dict]) -> dict:
    """Menu code -> {name, type, target}; an alias (FL) maps to its target code.

    Keyed by code only, in menu order: a number the owner types is the menu line with that number.
    """
    table: dict = {entry["code"]: entry["route"] for entry in entries}
    for alias, code in MENU_ALIASES.items():
        if code in table and alias not in table:
            table[alias] = code
    return table


# ---------------------------------------------------------------------------
# State + wake
# ---------------------------------------------------------------------------


def mode_for(state: dict, pulse: bool) -> str:
    fmt = state["sidecar_format"]
    if pulse:
        return "PULSE" if fmt == "v7" else "PULSE_SKIPPED"
    return {
        "absent": "FIRST_BREATH",
        "v1": "UPGRADE_V1",
        "v2": "UPGRADE_V2",
        "v7": "WAKING",
        "damaged": "DAMAGED",
    }[fmt]


# template_upgrade lists that wait on Mac and the owner, beside the safe and integrate changes.
UPGRADE_LISTS = ("to_distill", "learned_rows_without_frontmatter")


def build_state(args, project_root: Path, skill_dir: Path) -> dict:
    sanctum, _ = locate(project_root, args.sanctum_dir)
    config = _seed.resolve_config(project_root, sanctum)
    user_name = args.user_name or config["values"].get("user_name")
    warnings: list[str] = list(config["warnings"])
    if args.user_name:
        warnings = [w for w in warnings if not w.startswith("user_name")]

    sidecar = detect_sidecar_format(project_root, args.sanctum_dir)
    if args.scaffold and sidecar["sidecar_format"] == "absent":
        scaffold = scaffold_sidecar(project_root, skill_dir, args.sanctum_dir)
        sanctum, sidecar = locate(project_root, args.sanctum_dir)
        if not scaffold.get("scaffolded"):
            warnings.append(f"Scaffold failed: {scaffold.get('message') or scaffold.get('init_result')}")
    else:
        scaffold = None

    entries, roster_warnings = capability_roster(skill_dir, sanctum)
    if entries:
        menu_text = render_menu(entries)
        routing_table = build_routing_table(entries)
    else:
        menu_text = None
        routing_table = None
        warnings.append(
            "No capability files in the skill's references/: the menu is unavailable. Wake normally and "
            "tell the owner that reinstalling the suno-agent-band-manager skill restores the menu."
        )
    warnings.extend(roster_warnings)
    # Only what BMad's config set counts as config; resolve_config has filled in the defaults.
    module_values = _seed.resolve_bmad_config(project_root)[0] if "resolve_config.py" in config["sources"] else {}
    effective = effective_settings(module_values, preference_settings(sanctum))

    customization, customization_warning = resolve_customization(project_root, skill_dir)
    if customization_warning:
        warnings.append(customization_warning)

    legacy_store = None
    if sidecar.get("legacy_store"):
        legacy_store = {"path": sidecar["legacy_store"], "sidecar_format": sidecar["legacy_format"]}
        if sidecar["sidecar_format"] == "damaged":
            warnings.append(
                f"An old memory store ({sidecar['legacy_format']}) is at {sidecar['legacy_store']}: "
                "it is not converted and nothing may be scaffolded or restored over it."
            )
    # A partial old store is woken from the legacy path: its own spine, no v7 map.
    legacy_damaged = sidecar["sidecar_format"] == "damaged" and _seed.is_legacy_path(sanctum)

    pulse = bool(getattr(args, "pulse", False))
    resume = sidecar["sidecar_format"] == "v7" and not (sanctum / "memory" / ".born").is_file()
    mode = mode_for(sidecar, pulse)
    if resume and mode == "WAKING":
        mode = "FIRST_BREATH"
    if scaffold is not None and not scaffold.get("scaffolded"):
        mode = "SCAFFOLD_FAILED"
    upgrade = None
    tools = None
    unrecorded = None
    unmeasured = None
    checkpoint = None
    hook_offers = None
    repo_unasked = False
    if sidecar["sidecar_format"] == "v7" and mode in ("WAKING", "PULSE"):
        unrecorded, unmeasured = keeper_records(project_root, sanctum, config["values"])
        if unrecorded:
            warnings.append(
                f"{len(unrecorded)} recent keeper(s) in docs/audio/ have no record "
                "(see unrecorded_keepers). Follow references/activation.md."
            )
        if unmeasured:
            warnings.append(
                f"{len(unmeasured)} recent keeper(s) in docs/audio/ are missing standard measurements "
                "(see unmeasured_keepers). Follow references/activation.md."
            )
        checkpoint = stale_checkpoint(project_root, sanctum, config["values"])
        if checkpoint and (checkpoint["stale"] or checkpoint["check_suno"]):
            warnings.append(
                f"{len(checkpoint['stale'])} current.md bullet(s) the records contradict, "
                f"{len(checkpoint['check_suno'])} to check on Suno (see stale_checkpoint). "
                "Follow references/activation.md."
            )
        try:
            hook_offers = guard_hook_offers(project_root, sanctum)
        except Exception:  # noqa: BLE001 — a broken host check must not stop the wake
            hook_offers = None
        if hook_offers:
            warnings.append(
                "Guard hooks could run here and aren't set up: "
                + ", ".join(o["name"] for o in hook_offers)
                + " (see guard_hook_offers). Follow references/activation.md."
            )
        repo_unasked = repository_unasked(sanctum)
        upgrade = template_upgrade(project_root, sanctum, skill_dir)
        if upgrade and any(upgrade.get(k) for k in ("safe", "integrate", *UPGRADE_LISTS)):
            listed = "".join(
                f", {len(upgrade[k])} in {k}" for k in UPGRADE_LISTS if upgrade.get(k)
            )
            warnings.append(
                f"Template upgrade pending: {upgrade['safe']} safe change(s), "
                f"{len(upgrade['integrate'])} to integrate{listed}. Follow references/upgrade-sanctum.md."
            )
        if not getattr(args, "no_tool_check", False):
            tools, tool_warning = tool_updates(sanctum, skill_dir)
            if tool_warning:
                warnings.append(tool_warning)
    voice_context = detect_voice_files(project_root, user_name)
    # A name read off a lone voice file is only a suggestion until the owner confirms it.
    voice_context["owner_candidate"] = None if user_name else config.get("owner_candidate")
    state = {
        "mode": mode,
        "resume": resume,
        "first_run": sidecar["sidecar_format"] == "absent",
        "sidecar_format": sidecar["sidecar_format"],
        "needs_migration": sidecar["needs_migration"],
        "missing_spine": sidecar["missing_spine"],
        "bmad": config["bmad"],
        "config": {**config["values"], "user_name": user_name},
        "config_sources": config["sources"],
        "sync_package": detect_sync_package(project_root),
        "menu_text": menu_text,
        "routing_table": routing_table,
        "effective": effective,
        "customization": customization,
        "voice_context": voice_context,
        "sanctum_path": str(sanctum),
        "legacy_store": legacy_store,
        "sanctum_load_order": (
            _seed.V2_SPINE if sidecar["sidecar_format"] == "v2" or legacy_damaged
            else PULSE_LOAD_ORDER if pulse else SANCTUM_LOAD_ORDER
        ),
        "memory": _seed.tending_state(sanctum) | {"undistilled_raw": len(_seed.undistilled_raw(sanctum))},
        "template_upgrade": upgrade,
        "tool_updates": tools,
        "unrecorded_keepers": unrecorded,
        "unmeasured_keepers": unmeasured,
        "stale_checkpoint": checkpoint,
        "guard_hook_offers": hook_offers,
        "repository_unasked": repo_unasked,
        "warnings": warnings,
    }
    if scaffold is not None:
        state["scaffold"] = scaffold
        if scaffold.get("scaffolded"):
            # Just born: the sanctum now exists, but this is still First Breath.
            state["mode"] = "FIRST_BREATH"
    return state


WAKE_GUIDANCE = {
    "FIRST_BREATH": (
        "No sanctum yet. Re-run with --scaffold to create it from the templates; "
        "the output will print the newborn sanctum. Then load references/first-breath.md."
    ),
    "UPGRADE_V2": (
        "Your memory is still in the old layout (printed below, so you wake as yourself). "
        "Load references/upgrade-v2.md: back it up and convert it to the v7 sanctum. "
        "Never re-scaffold over it."
    ),
    "UPGRADE_V1": (
        "A v1 memory store from an earlier version is here. Load references/upgrade-v1.md: "
        "back it up and migrate it. Never re-scaffold over it."
    ),
    "DAMAGED": (
        "The sanctum is incomplete (see missing_spine). The files that exist are printed "
        "below. Follow references/damaged-sanctum.md."
    ),
    "DAMAGED_LEGACY": (
        "An old memory store at the legacy path is incomplete (missing_spine names the v2 files it "
        "lacks), so it can't be converted as it stands. The files it still has are printed below. "
        "Tell the owner which are missing; never scaffold beside it. "
        "Follow references/damaged-sanctum.md."
    ),
    "DAMAGED_BESIDE_LEGACY": (
        "The sanctum is incomplete (see missing_spine) and an unconverted old store is still at the "
        "legacy path (see legacy_store). The files that exist here are printed below. Tell the owner "
        "about both before restoring or scaffolding anything. "
        "Follow references/damaged-sanctum.md."
    ),
    "PULSE_SKIPPED": "No complete sanctum, so there is nothing for Pulse to maintain. Stop.",
    "SCAFFOLD_FAILED": (
        "Creating the sanctum failed (see warnings and scaffold). Tell the owner what failed "
        "in a line; don't retry --scaffold until the cause is fixed."
    ),
}


def render_wake(state: dict) -> str:
    """MODE line, state JSON, then the sanctum files in load order."""
    mode = state["mode"]
    out = [f"MODE: {mode}", f"Sanctum: {state['sanctum_path']}"]
    if mode == "FIRST_BREATH" and state.get("scaffold", {}).get("scaffolded"):
        out.append("Sanctum created from the templates and printed below. Become it, then load references/first-breath.md.")
    elif mode == "FIRST_BREATH" and state.get("resume"):
        out.append("First Breath was cut short (no memory/.born). Your sanctum is printed below; "
                   "load references/first-breath.md and pick up from what is still unset.")
    elif mode == "DAMAGED" and state.get("legacy_store"):
        beside = state["legacy_store"]["path"] != state["sanctum_path"]
        out.append(WAKE_GUIDANCE["DAMAGED_BESIDE_LEGACY" if beside else "DAMAGED_LEGACY"])
    elif mode in WAKE_GUIDANCE:
        out.append(WAKE_GUIDANCE[mode])
    if mode == "SCAFFOLD_FAILED":
        scaffold = state.get("scaffold") or {}
        out.append(f"Reason: {scaffold.get('message') or scaffold.get('init_result') or 'unknown'}")
    # The menu prints as its own block, so the state JSON stays compact and the
    # menu reads exactly as it should be shown.
    shown = {k: v for k, v in state.items() if k != "menu_text"}
    out += ["", "===== STATE =====", json.dumps(shown, separators=(",", ":"), ensure_ascii=False)]
    if mode in ("WAKING", "DAMAGED") or (mode == "FIRST_BREATH" and (state.get("scaffold") or state.get("resume"))):
        out += ["\n===== MENU =====", state.get("menu_text") or "(no menu: no capability files were found; see warnings)"]
    sanctum = Path(state["sanctum_path"])
    newborn = mode == "FIRST_BREATH" and (state.get("scaffold", {}).get("scaffolded") or state.get("resume"))
    if mode in ("WAKING", "PULSE", "DAMAGED", "UPGRADE_V2") or newborn:
        for name in state["sanctum_load_order"]:
            path = sanctum / name
            out.append(f"\n===== {name} =====")
            if path.is_file():
                # A stray non-UTF-8 byte must not stop the wake: it prints as U+FFFD.
                out.append(path.read_text(encoding="utf-8", errors="replace").rstrip())
            else:
                out.append(f"(missing: {name})")
    legacy_damaged = mode == "DAMAGED" and _seed.is_legacy_path(sanctum)
    if (mode in ("WAKING", "PULSE", "DAMAGED") and not legacy_damaged) or newborn:
        out += ["\n===== memory map =====", _seed.memory_map(sanctum)]
        pending = _seed.pending_text(sanctum)
        if pending:
            out += ["\n===== memory/pending.md =====", pending]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Mac waking: config, sanctum state, menu, one-pass load")
    parser.add_argument("project_root", help="Project root directory")
    parser.add_argument("--wake", action="store_true", help="Print MODE + state + sanctum files")
    parser.add_argument("--pulse", action="store_true", help="Pulse wake (maintenance set); implies --wake")
    parser.add_argument("--scaffold", action="store_true", help="Scaffold the v7 sanctum if absent")
    parser.add_argument("--sanctum-dir", default=None, help="Override the sanctum directory")
    parser.add_argument("--user-name", help="Override the configured user name (voice-file matching)")
    parser.add_argument("--no-tool-check", action="store_true", help="Skip the cached uv/audio-tool version check")
    parser.add_argument("-o", "--output", help="Output file path")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    skill_dir = Path(__file__).resolve().parent.parent
    if not project_root.is_dir():
        # Not a project at all: an error, never a First Breath to scaffold into.
        reason = f"project root not found (not a directory): {project_root}"
        state = {"status": "error", "mode": "ERROR", "reason": reason}
        output = (f"MODE: ERROR\nReason: {reason}\n" if (args.wake or args.pulse)
                  else json.dumps(state, indent=2, ensure_ascii=False))
    else:
        state = build_state(args, project_root, skill_dir)
        output = render_wake(state) if (args.wake or args.pulse) else json.dumps(state, indent=2, ensure_ascii=False)

    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Results written to {args.output}", file=sys.stderr)
    else:
        reconfigure = getattr(sys.stdout, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
        sys.stdout.write(output if output.endswith("\n") else output + "\n")
    return {"ERROR": 2, "SCAFFOLD_FAILED": 1}.get(state["mode"], 0)


if __name__ == "__main__":
    sys.exit(main())
