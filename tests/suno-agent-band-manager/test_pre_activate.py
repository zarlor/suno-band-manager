#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Tests for pre_activate.py

The menu the wake renders comes from capability files the tests write
(SAMPLE_REFERENCES), so no test depends on the frontmatter the shipped
references/ happen to hold. The scaffold tests run the real init_sanctum.py against the shipped skill and check
shape only (mode, file names, block markers).
"""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import argparse
import io
import json
import shutil
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fake_resolver import install_resolver  # noqa: E402
from helpers import TempDirMixin, make_skill  # noqa: E402

sys.path.insert(0, str(SCRIPTS_DIR))
from importlib.util import spec_from_file_location, module_from_spec

# Load module
spec = spec_from_file_location(
    "pre_activate",
    SCRIPTS_DIR / "pre_activate.py",
)
mod = module_from_spec(spec)
spec.loader.exec_module(mod)

# Capability frontmatter for a synthetic references/: (code, name, description, order, skill, action).
SAMPLE_REFERENCES = {
    "create-song.md": ("CS", "Create Song", "Create a song package.", 1, None, None),
    "refine-song.md": ("RS", "Refine Song", "Refine a song.", 2, None, None),
    "manage-bands.md": ("MB", "Manage Bands", "Manage band profiles.", 3, "suno-band-profile-manager", "manage-profiles"),
    "analyze-audio.md": ("AA", "Analyze Audio", "Measure a render.", 4, "suno-feedback-elicitor", "analyze-audio"),
}
# The stock wake.py, as pre_activate imported it: the real references_dir, before setUp patches it.
REAL_REFERENCES_DIR = mod.references_dir


def capability_file(code, name, description, order=None, skill=None, action=None, extra=""):
    """A capability file's text: frontmatter, then a one-line body."""
    lines = ["---", f"name: {name}", f'description: "{description}"', f"code: {code}"]
    lines += [f"order: {order}"] if order is not None else []
    lines += [f"skill: {skill}", f"action: {action}"] if skill else []
    return "\n".join([*lines, *([extra] if extra else []), "---", "", f"# {name}", ""])


def write_references(folder, entries=SAMPLE_REFERENCES):
    """A synthetic references/ folder: the capability files plus a reference with no frontmatter."""
    folder.mkdir(parents=True, exist_ok=True)
    for filename, fields in entries.items():
        (folder / filename).write_text(capability_file(*fields), encoding="utf-8")
    (folder / "SUNO-REFERENCE.md").write_text("# Not a capability\n", encoding="utf-8")
    return folder


SPINE = ["PERSONA.md", "CREED.md", "BOND.md", "HOW-I-REMEMBER.md", "CAPABILITIES.md"]
V2_SPINE = [
    "access-boundaries.md",
    "INDEX.md",
    "MEMORY.md",
    "CREED.md",
    "PERSONA.md",
    "BOND.md",
    "CAPABILITIES.md",
]


def _full_spine(sanctum, names=SPINE):
    for name in names:
        (sanctum / name).write_text(f"# {name}\n")
    if names is SPINE:  # a born v7 sanctum
        (sanctum / "memory").mkdir(exist_ok=True)
        (sanctum / "memory" / ".born").write_text("2026-06-18\n")


# The real skill directory — init_sanctum.py reads its assets/ templates from here.
SKILL_DIR = SCRIPTS_DIR.parent


# --- three-way (four-state) sidecar-format detection ---


def _make_sanctum(tmp_path):
    sanctum = tmp_path / "_bmad" / "memory" / "suno-agent-band-manager"
    sanctum.mkdir(parents=True)
    return sanctum


def _make_legacy(tmp_path):
    sanctum = tmp_path / "_bmad" / "_memory" / "band-manager-sidecar"
    sanctum.mkdir(parents=True)
    return sanctum


def _run_main_rc(argv):
    """Run main() with argv patched; return (exit code, what it printed to stdout)."""
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["pre_activate.py", *argv]), \
            redirect_stdout(out), redirect_stderr(io.StringIO()):
        code = mod.main()
    return code, out.getvalue()


def _run_main(argv):
    """Run main() with argv patched; return what it printed to stdout."""
    return _run_main_rc(argv)[1]


def _state_of(wake_output):
    """The compact state JSON a --wake output carries."""
    return json.loads(wake_output.split("===== STATE =====\n", 1)[1].split("\n", 1)[0])


def _args(**overrides):
    """Parsed arguments for build_state(), as main() would pass them."""
    values = {"wake": True, "pulse": False, "scaffold": False, "sanctum_dir": None, "user_name": None, "output": None}
    return argparse.Namespace(**{**values, **overrides})


def _skill_with_scripts(tmp_path, name="skill"):
    """The synthetic skill plus the two scripts a scaffold runs, so --scaffold works against it."""
    skill = make_skill(tmp_path, name=name)
    (skill / "scripts").mkdir()
    for script in ("init_sanctum.py", "_sanctum_seed.py"):
        shutil.copy2(Path(mod.__file__).parent / script, skill / "scripts" / script)
    return skill


class PreActivateTests(TempDirMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        # The wake's built-ins come from these files, not from the shipped references/.
        self.refs = write_references(self.tmp_path / "skill-references")
        self.enterContext(mock.patch.object(mod, "references_dir", lambda *_: self.refs))
        # Keep existing pre_activate tests offline and deterministic; tool_updates is tested directly below.
        self.enterContext(mock.patch.object(mod, "tool_updates", lambda *_: (None, None)))

    def test_check_first_run_true(self):
        """First run when sanctum doesn't exist."""
        tmp_path = self.tmp_path
        self.assertIs(mod.check_first_run(tmp_path), True)

    def test_check_first_run_false(self):
        """Not first run when the sanctum holds anything."""
        tmp_path = self.tmp_path
        sanctum = tmp_path / "_bmad" / "memory" / "suno-agent-band-manager"
        sanctum.mkdir(parents=True)
        self.assertIs(mod.check_first_run(tmp_path), True)  # an empty dir is not a sanctum
        (sanctum / "PERSONA.md").write_text("x")
        self.assertIs(mod.check_first_run(tmp_path), False)

    def test_check_first_run_honors_sanctum_dir_override(self):
        """--sanctum-dir override controls first-run detection."""
        tmp_path = self.tmp_path
        staging = tmp_path / "staging"
        # Override points at a non-existent dir → first run.
        self.assertIs(mod.check_first_run(tmp_path, sanctum_dir=str(staging)), True)
        staging.mkdir()
        self.assertIs(mod.check_first_run(tmp_path, sanctum_dir=str(staging)), True)  # empty
        (staging / "PERSONA.md").write_text("x")
        self.assertIs(mod.check_first_run(tmp_path, sanctum_dir=str(staging)), False)

    def test_detect_format_absent(self):
        """No sanctum dir → 'absent', no migration → genuine first run."""
        tmp_path = self.tmp_path
        state = mod.detect_sidecar_format(tmp_path)
        self.assertEqual(state["sidecar_format"], "absent")
        self.assertIs(state["needs_migration"], False)
        # first_run is the 'absent' case.
        self.assertIs(mod.check_first_run(tmp_path), True)

    def test_detect_format_v1_needs_migration(self):
        """Old v1 layout at the legacy path (index.md, no v2 markers) → 'v1', needs migration."""
        tmp_path = self.tmp_path
        sanctum = _make_legacy(tmp_path)
        (sanctum / "index.md").write_text("# old content store\n")
        (sanctum / "patterns.md").write_text("# patterns\n")
        state = mod.detect_sidecar_format(tmp_path)
        self.assertEqual(state["sidecar_format"], "v1")
        self.assertIs(state["needs_migration"], True)
        # Critically: NOT first_run (the dir exists), so the old code path would have
        # tried to load v2 files and fallen into the damaged fallback.
        self.assertIs(mod.check_first_run(tmp_path), False)

    def test_detect_format_v7_loads_normally(self):
        """The identity set present → 'v7', no migration → normal load."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        state = mod.detect_sidecar_format(tmp_path)
        self.assertEqual(state["sidecar_format"], "v7")
        self.assertIs(state["needs_migration"], False)
        self.assertEqual(state["missing_spine"], [])

    def test_detect_format_legacy_v2_needs_conversion(self):
        """The old seven-file spine at the legacy path → 'v2', converted, never woken."""
        tmp_path = self.tmp_path
        _full_spine(_make_legacy(tmp_path), V2_SPINE)
        state = mod.detect_sidecar_format(tmp_path)
        self.assertEqual(state["sidecar_format"], "v2")
        self.assertIs(state["needs_migration"], True)

    def test_detect_format_partial_spine_is_damaged(self):
        """A half-built v7 sanctum is damaged, never loaded as if whole."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        (sanctum / "HOW-I-REMEMBER.md").write_text("# layout\n")
        state = mod.detect_sidecar_format(tmp_path)
        self.assertEqual(state["sidecar_format"], "damaged")
        self.assertIs(state["needs_migration"], False)
        self.assertIn("PERSONA.md", state["missing_spine"])

    def test_detect_format_v2_wins_even_with_legacy_index(self):
        """A full v2 spine plus a stray legacy index.md is still v2."""
        tmp_path = self.tmp_path
        sanctum = _make_legacy(tmp_path)
        _full_spine(sanctum, V2_SPINE)
        (sanctum / "index.md").write_text("# stray legacy index\n")
        state = mod.detect_sidecar_format(tmp_path)
        self.assertEqual(state["sidecar_format"], "v2")

    def test_detect_format_v1_on_case_insensitive_filesystem(self):
        """On APFS/NTFS, is_file('INDEX.md') is true for a v1 index.md. Detection must
        compare real directory entries, so the store is still v1."""
        tmp_path = self.tmp_path
        sanctum = _make_legacy(tmp_path)
        (sanctum / "index.md").write_text("# v1 store\n")
        real_is_file = Path.is_file

        def insensitive_is_file(self):
            if self.parent == sanctum:
                return any(p.name.lower() == self.name.lower() for p in sanctum.iterdir())
            return real_is_file(self)

        self.enterContext(mock.patch.object(Path, "is_file", insensitive_is_file))
        state = mod.detect_sidecar_format(tmp_path)
        self.assertEqual(state["sidecar_format"], "v1")
        self.assertIs(state["needs_migration"], True)

    def test_detect_format_damaged(self):
        """A non-empty v7 dir with no identity file → 'damaged'."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        (sanctum / "stray.txt").write_text("junk\n")
        state = mod.detect_sidecar_format(tmp_path)
        self.assertEqual(state["sidecar_format"], "damaged")
        self.assertIs(state["needs_migration"], False)

    def test_detect_format_honors_sanctum_dir_override(self):
        """--sanctum-dir override drives format detection too."""
        tmp_path = self.tmp_path
        staging = tmp_path / "staging"
        staging.mkdir()
        (staging / "index.md").write_text("# v1\n")
        state = mod.detect_sidecar_format(tmp_path, sanctum_dir=str(staging))
        self.assertEqual(state["sidecar_format"], "v1")
        self.assertIs(state["needs_migration"], True)

    def test_main_emits_sidecar_format_and_needs_migration(self):
        """pre-activate JSON output carries sidecar_format + needs_migration, and the v1 mode."""
        tmp_path = self.tmp_path
        bmad_dir = tmp_path / "_bmad"
        bmad_dir.mkdir()
        sanctum = bmad_dir / "_memory" / "band-manager-sidecar"
        sanctum.mkdir(parents=True)
        (sanctum / "index.md").write_text("# old store\n")
        # A v1 store is found at the legacy path.

        payload = json.loads(_run_main([str(tmp_path)]))

        self.assertEqual(payload["sidecar_format"], "v1")
        self.assertIs(payload["needs_migration"], True)
        # first_run stays back-compatible: only true for the absent case.
        self.assertIs(payload["first_run"], False)
        # SKILL.md routes on the mode: a v1 store is never sent down the v2 route.
        self.assertEqual(payload["mode"], "UPGRADE_V1")
        self.assertEqual(payload["legacy_store"], {"path": str(sanctum.resolve()), "sidecar_format": "v1"})

    def test_wake_on_a_v1_store_routes_to_its_migration_and_prints_no_files(self):
        """A v1 store has no spine to become: MODE: UPGRADE_V1, the v1 route, nothing printed."""
        tmp_path = self.tmp_path
        legacy = _make_legacy(tmp_path)
        (legacy / "index.md").write_text("# old content store\n\n## User Preferences\n\n- secret\n")
        (legacy / "PULSE.md").write_text("# not a spine file\n")
        out = _run_main([str(tmp_path), "--wake"])
        self.assertTrue(out.startswith("MODE: UPGRADE_V1\n"))
        self.assertIn("references/upgrade-v1.md", out)
        self.assertNotIn("references/upgrade-v2.md", out)
        self.assertNotIn("===== PERSONA.md =====", out)
        self.assertNotIn("===== MENU =====", out)
        self.assertNotIn("===== memory map =====", out)
        self.assertNotIn("- secret", out)
        self.assertEqual(_state_of(out)["mode"], "UPGRADE_V1")

    def test_scaffold_delegates_to_init_sanctum(self):
        """Scaffold builds the v7 sanctum via init_sanctum.py."""
        tmp_path = self.tmp_path
        (tmp_path / "_bmad").mkdir()
        result = mod.scaffold_sidecar(tmp_path, SKILL_DIR)
        self.assertIs(result["scaffolded"], True)
        self.assertEqual(result["via"], "init_sanctum.py")

        sanctum = tmp_path / "_bmad" / "memory" / "suno-agent-band-manager"
        for name in SPINE:
            self.assertTrue((sanctum / name).exists(), name)
        self.assertTrue((sanctum / "memory" / "work").is_dir())
        self.assertTrue((sanctum / "raw").is_dir())

    def test_scaffold_idempotent(self):
        """Scaffold is a no-op when the sanctum already exists (init-sanctum guards)."""
        tmp_path = self.tmp_path
        (tmp_path / "_bmad").mkdir()
        mod.scaffold_sidecar(tmp_path, SKILL_DIR)
        sanctum = tmp_path / "_bmad" / "memory" / "suno-agent-band-manager"
        (sanctum / "BOND.md").write_text("custom content")

        # Second scaffold: init_sanctum.py reports "exists" and creates nothing.
        result = mod.scaffold_sidecar(tmp_path, SKILL_DIR)
        self.assertEqual(result["init_result"].get("status"), "exists")
        self.assertEqual((sanctum / "BOND.md").read_text(), "custom content")

    def _roster(self, sanctum=None):
        entries, warnings = mod.capability_roster(SKILL_DIR, sanctum)
        return entries, warnings

    def _learn(self, sanctum, filename, text):
        caps = sanctum / "capabilities"
        caps.mkdir(parents=True, exist_ok=True)
        (caps / filename).write_text(text, encoding="utf-8")

    def test_render_menu(self):
        """One numbered line per capability file, in `order`; a reference without frontmatter is not one."""
        entries, warnings = self._roster()
        self.assertEqual(warnings, [])
        self.assertEqual(mod.render_menu(entries).splitlines(), [
            "What would you like to do today?", "",
            "1. [CS] Create Song — Create a song package.",
            "2. [RS] Refine Song — Refine a song.",
            "3. [MB] Manage Bands — Manage band profiles.",
            "4. [AA] Analyze Audio — Measure a render.",
        ])

    def test_shipped_menu_renders_and_routes(self):
        """Smoke check on the shipped references/: every capability parses, routes, and keeps its place."""
        with mock.patch.object(mod, "references_dir", REAL_REFERENCES_DIR):
            entries, warnings = self._roster()
        self.assertEqual(warnings, [])
        lines = mod.render_menu(entries).splitlines()[2:]
        for number, line in enumerate(lines, 1):
            self.assertRegex(line, rf"^{number}\. \[[A-Z0-9]+\] .+ — .+")
        codes = [e["code"] for e in entries]
        self.assertEqual(codes[:5], ["CS", "RS", "SS", "SB", "SM"])
        self.assertEqual(len(codes), len(set(codes)))
        table = mod.build_routing_table(entries)
        self.assertEqual(table["FL"], "RS")
        for code in codes:
            route = table[code]
            self.assertTrue(route["name"] and route["target"], code)
            if route["type"] == "prompt":
                self.assertTrue((SKILL_DIR / route["target"]).is_file(), route["target"])
            else:
                self.assertEqual(route["type"], "skill", code)
                self.assertTrue(route["target"].startswith("suno-"), code)
                self.assertTrue((SKILL_DIR / route["stub"]).is_file(), route["stub"])

    def test_build_routing_table_agent_capabilities(self):
        """Mac's own capabilities route to their reference, named after the file."""
        table = mod.build_routing_table(self._roster()[0])
        self.assertEqual(table["CS"], {"name": "create-song", "type": "prompt", "target": "references/create-song.md"})
        self.assertEqual(table["RS"], {"name": "refine-song", "type": "prompt", "target": "references/refine-song.md"})

    def test_build_routing_table_external_skills(self):
        """A capability file naming a skill routes to that skill, with its action as the name
        and the file itself as the stub that says what to pass."""
        table = mod.build_routing_table(self._roster()[0])
        self.assertEqual(table["MB"], {"name": "manage-profiles", "type": "skill", "target": "suno-band-profile-manager",
                                       "stub": "references/manage-bands.md"})

    def test_routing_table_is_keyed_by_code_in_menu_order(self):
        """Codes only; their order is the menu's line order, so a number maps to a printed line."""
        entries = self._roster()[0]
        table = mod.build_routing_table(entries)
        self.assertFalse(any(key.isdigit() for key in table))
        # The alias has no line and comes last.
        self.assertEqual(list(table), ["CS", "RS", "MB", "AA", "FL"])

    def test_capabilities_without_order_follow_by_file_name(self):
        write_references(self.refs, {
            "zz-last.md": ("ZZ", "Zed", "Unordered, later file.", None, None, None),
            "aa-first.md": ("AF", "Ay", "Unordered, earlier file.", None, None, None),
        })
        codes = [e["code"] for e in self._roster()[0]]
        self.assertEqual(codes, ["CS", "RS", "MB", "AA", "AF", "ZZ"])

    def test_menu_folds_feedback_loop_into_refine_song(self):
        """FL has no menu line; typing FL routes to RS (the alias, defined once in the seed). AA stays."""
        entries = self._roster()[0]
        menu = mod.render_menu(entries)
        self.assertNotIn("[FL]", menu)
        self.assertIn("[AA]", menu)
        self.assertEqual(mod.build_routing_table(entries)["FL"], "RS")
        self.assertEqual(mod.MENU_ALIASES, mod._seed.MENU_ALIASES)
        # With no RS the alias points at nothing and is not routed.
        (self.refs / "refine-song.md").unlink()
        self.assertNotIn("FL", mod.build_routing_table(self._roster()[0]))

    def test_malformed_and_clashing_capability_files_are_left_off_and_warned(self):
        """Frontmatter that does not parse, a missing `code`, an alias code, and a code two files
        share: each leaves the menu, and the wake says which file."""
        sanctum = _make_sanctum(self.tmp_path)
        _full_spine(sanctum)
        (self.refs / "broken.md").write_text("---\nname: [unclosed\ncode: BR\n---\n", encoding="utf-8")
        (self.refs / "no-code.md").write_text("---\nname: No Code\ndescription: x\n---\n", encoding="utf-8")
        (self.refs / "feedback.md").write_text(capability_file("FL", "Feedback Loop", "An alias code."), encoding="utf-8")
        (self.refs / "create-again.md").write_text(capability_file("CS", "Create Again", "A shared code.", 1), encoding="utf-8")
        payload = json.loads(_run_main([str(self.tmp_path)]))
        self.assertEqual(list(payload["routing_table"]), ["CS", "RS", "MB", "AA", "FL"])
        self.assertEqual(payload["routing_table"]["FL"], "RS")
        for gone in ("No Code", "Feedback Loop", "Create Again"):
            self.assertNotIn(gone, payload["menu_text"])
        left_out = [w for w in payload["warnings"] if w.endswith("left off the menu.")]
        self.assertEqual(len(left_out), 4, payload["warnings"])
        self.assertTrue(any(w.startswith("references/broken.md: its frontmatter does not parse") for w in left_out))
        self.assertTrue(any(w.startswith("references/no-code.md: its frontmatter needs both") for w in left_out))
        self.assertTrue(any(w.startswith("references/feedback.md: [FL] clashes with the alias for [RS]") for w in left_out))
        self.assertTrue(any(w.startswith("references/create-again.md: [CS] is also the code of references/create-song.md")
                            for w in left_out))

    def test_learned_capabilities_reach_the_menu(self):
        """A file in the sanctum's capabilities/ is on the menu after the built-ins, marked learned."""
        sanctum = _make_sanctum(self.tmp_path)
        self._learn(sanctum, "liner-notes.md", capability_file("LX", "Liner Notes", "Draft liner notes."))
        self._learn(sanctum, "fan-mail.md", capability_file("FM", "Fan Mail", "Answer fan mail.", 2,
                                                             "suno-fan-mail", "answer"))
        entries, warnings = self._roster(sanctum)
        self.assertEqual(warnings, [])
        menu = mod.render_menu(entries).splitlines()
        # `order` 2 places it among the built-ins, after the built-in that holds 2.
        self.assertEqual(menu[4], "3. [FM] Fan Mail — Answer fan mail. (learned)")
        self.assertEqual(menu[-1], "6. [LX] Liner Notes — Draft liner notes. (learned)")
        table = mod.build_routing_table(entries)
        self.assertEqual(table["LX"], {"name": "liner-notes", "type": "learned",
                                       "target": str(sanctum / "capabilities" / "liner-notes.md")})
        self.assertEqual(table["FM"], {"name": "answer", "type": "skill", "target": "suno-fan-mail",
                                       "stub": str(sanctum / "capabilities" / "fan-mail.md")})

    def test_learned_capability_replaces_or_retires_a_built_in(self):
        """A learned file with a built-in's code takes its place; `retired: true` drops the code."""
        sanctum = _make_sanctum(self.tmp_path)
        self._learn(sanctum, "my-create.md", capability_file("CS", "Create My Way", "Create it my way."))
        self._learn(sanctum, "no-bands.md", "---\ncode: MB\nretired: true\n---\n")
        self._learn(sanctum, "old-idea.md", capability_file("OI", "Old Idea", "Gone.", extra="retired: true"))
        entries, warnings = self._roster(sanctum)
        self.assertEqual(warnings, [])
        self.assertEqual([e["code"] for e in entries], ["CS", "RS", "AA"])
        self.assertEqual(mod.render_menu(entries).splitlines()[2], "1. [CS] Create My Way — Create it my way. (learned)")
        self.assertEqual(mod.build_routing_table(entries)["CS"]["type"], "learned")

    def test_malformed_learned_capability_is_warned(self):
        sanctum = _make_sanctum(self.tmp_path)
        self._learn(sanctum, "half.md", "---\ncode: HF\n---\n")
        self._learn(sanctum, "two-a.md", capability_file("TW", "Two A", "First."))
        self._learn(sanctum, "two-b.md", capability_file("TW", "Two B", "Second."))
        entries, warnings = self._roster(sanctum)
        self.assertNotIn("HF", [e["code"] for e in entries])
        self.assertEqual([e["name"] for e in entries if e["code"] == "TW"], ["Two B"])
        self.assertEqual(warnings, [
            "capabilities/half.md: its frontmatter needs both `name` and `code`; left off the menu.",
            "capabilities/two-a.md: [TW] is also the code of capabilities/two-b.md, which takes it; left off the menu.",
        ])

    def test_sanctum_load_order_is_the_v7_identity_set(self):
        """The always-loaded waking set is the five identity files, in order; Pulse adds PULSE.md."""
        self.assertEqual(mod.SANCTUM_LOAD_ORDER, ["PERSONA.md", "CREED.md", "BOND.md", "HOW-I-REMEMBER.md", "CAPABILITIES.md"])
        self.assertEqual(mod.PULSE_LOAD_ORDER, [*mod.SANCTUM_LOAD_ORDER, "PULSE.md"])

    def test_no_capability_files_still_wakes(self):
        """No capability file at all: menu is null with a warning, the sanctum still wakes."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        self.enterContext(mock.patch.object(mod, "references_dir", lambda *_: tmp_path / "nowhere"))
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertEqual(payload["sidecar_format"], "v7")
        self.assertEqual(payload["mode"], "WAKING")
        self.assertIsNone(payload["menu_text"])
        self.assertIsNone(payload["routing_table"])
        self.assertTrue(any("No capability files" in w for w in payload["warnings"]))
        self.assertEqual(payload["sanctum_load_order"][0], "PERSONA.md")

    # --- effective settings ---------------------------------------------------

    def _preferences(self, sanctum, text):
        owner = sanctum / "memory" / "owner"
        owner.mkdir(parents=True, exist_ok=True)
        (owner / "preferences.md").write_text(text, encoding="utf-8")

    def test_effective_settings_fall_back_to_the_shipped_defaults(self):
        payload = json.loads(_run_main([str(self.tmp_path)]))
        self.assertEqual(payload["effective"], {
            "suno_tier": {"value": "free", "source": "default"},
            "default_mode": {"value": "demo", "source": "default"},
            "refinement_output": {"value": "changes", "source": "default"},
        })

    def test_effective_settings_read_fixed_preference_lines(self):
        """Standalone: a `- key: value` line in memory/owner/preferences.md is the owner's setting."""
        sanctum = _make_sanctum(self.tmp_path)
        _full_spine(sanctum)
        self._preferences(sanctum, "# Preferences\n\n- suno_tier: premier\n- **Tier:** pro (prose, not read)\n"
                                   "- default_mode: studio\r\n- default_mode: jam\n- refinement_output:\n")
        effective = json.loads(_run_main([str(self.tmp_path)]))["effective"]
        self.assertEqual(effective["suno_tier"], {"value": "premier", "source": "preferences"})
        self.assertEqual(effective["default_mode"], {"value": "jam", "source": "preferences"})
        self.assertEqual(effective["refinement_output"], {"value": "changes", "source": "default"})

    def test_effective_settings_config_wins_over_preferences(self):
        """A key config sets is config's; preferences fill only the keys config leaves unset."""
        bmad = self.tmp_path / "_bmad"
        bmad.mkdir()
        (bmad / "config.toml").write_text('[modules.suno]\nsuno_tier = "pro"\n', encoding="utf-8")
        install_resolver(self.tmp_path)
        sanctum = _make_sanctum(self.tmp_path)
        _full_spine(sanctum)
        self._preferences(sanctum, "- suno_tier: premier\n- refinement_output: full\n")
        effective = json.loads(_run_main([str(self.tmp_path)]))["effective"]
        self.assertEqual(effective["suno_tier"], {"value": "pro", "source": "config"})
        self.assertEqual(effective["refinement_output"], {"value": "full", "source": "preferences"})
        self.assertEqual(effective["default_mode"], {"value": "demo", "source": "default"})

    def test_effective_setting_without_a_default_is_unset(self):
        defaults = {**mod._seed.CONFIG_DEFAULTS, "suno_tier": None}
        with mock.patch.object(mod._seed, "CONFIG_DEFAULTS", defaults):
            effective = mod.effective_settings({}, {})
        self.assertEqual(effective["suno_tier"], {"value": None, "source": "unset"})
        self.assertEqual(mod.effective_settings({"suno_tier": "pro"}, {"suno_tier": "free"})["suno_tier"],
                         {"value": "pro", "source": "config"})

    def test_config_resolved_from_v7_config_and_bond(self):
        """pre-activate resolves the suno answers from BMad v7 config and the owner
        from BOND.md; the voice file matches with no --user-name."""
        tmp_path = self.tmp_path
        bmad = tmp_path / "_bmad"
        bmad.mkdir()
        (bmad / "config.toml").write_text(
            '[core]\noutput_folder = "{project-root}/out"\n'
            '[modules.suno]\nsuno_tier = "premier"\ndefault_mode = "studio"\n'
        )
        install_resolver(tmp_path)
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        (sanctum / "BOND.md").write_text("# Bond\n\n- **Name:** Alex Smith\n- **Language:** English\n")
        docs = tmp_path / "docs"
        docs.mkdir()
        (docs / "voice-context-alex-smith.md").write_text("# voice\n")
        (docs / "voice-context-someone-else.md").write_text("# voice\n")
        (docs / "mac-preferences.md").write_text("# prefs\n")
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertEqual(payload["config"]["user_name"], "Alex Smith")
        self.assertEqual(payload["config"]["suno_tier"], "premier")
        self.assertEqual(payload["config"]["default_mode"], "studio")
        self.assertEqual(payload["config"]["output_folder"], "{project-root}/out")
        vc = payload["voice_context"]
        self.assertEqual(vc["matched_file"], "docs/voice-context-alex-smith.md")
        self.assertEqual(vc["mac_preferences"], "docs/mac-preferences.md")
        self.assertGreaterEqual(vc["sizes"]["docs/mac-preferences.md"]["tokens_est"], 1)

    def test_lone_voice_file_is_reported_as_a_candidate_not_the_owner(self):
        """Before the owner is met, a lone voice file's name is `voice_context.owner_candidate`;
        `config.user_name` stays null, so nothing is matched or loaded on a guess."""
        tmp_path = self.tmp_path
        docs = tmp_path / "docs"
        docs.mkdir()
        (docs / "voice-context-mary-jane.md").write_text("# voice\n")
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertIsNone(payload["config"]["user_name"])
        vc = payload["voice_context"]
        self.assertEqual(vc["owner_candidate"], "Mary Jane")
        self.assertIsNone(vc["matched_file"])
        self.assertEqual(vc["voice_files"], ["docs/voice-context-mary-jane.md"])
        self.assertTrue(any("Mary Jane" in w for w in payload["warnings"]))

        # Named by BOND.md: no candidate, and the file matches.
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        (sanctum / "BOND.md").write_text("# Bond\n\n- **Name:** Mary Jane\n- **Language:** English\n")
        vc = json.loads(_run_main([str(tmp_path)]))["voice_context"]
        self.assertIsNone(vc["owner_candidate"])
        self.assertEqual(vc["matched_file"], "docs/voice-context-mary-jane.md")

        # Named on the command line: the override wins and the guess is dropped.
        (sanctum / "BOND.md").write_text("# Bond\n\n- **Name:** _(not yet known)_\n")
        payload = json.loads(_run_main([str(tmp_path), "--user-name", "Robin"]))
        self.assertEqual(payload["config"]["user_name"], "Robin")
        self.assertIsNone(payload["voice_context"]["owner_candidate"])

    def test_config_defaults_when_missing(self):
        """No config at all: English defaults, a warning, no crash."""
        tmp_path = self.tmp_path
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertEqual(payload["config"]["communication_language"], "English")
        self.assertIsNone(payload["config"]["user_name"])
        self.assertTrue(any(w.startswith("user_name") for w in payload["warnings"]))

    def test_wake_prints_spine_in_load_order(self):
        """--wake prints MODE, state, the identity files in order, then the memory map."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        (sanctum / "PULSE.md").write_text("# PULSE.md\n")
        (sanctum / "memory" / "work").mkdir(parents=True)
        (sanctum / "memory" / "work" / "current.md").write_text("pick up here")
        (sanctum / "memory" / "pending.md").write_text("Raise the Redux playlist.\n")
        out = _run_main([str(tmp_path), "--wake"])
        self.assertTrue(out.startswith("MODE: WAKING"))
        positions = [out.index(f"===== {name} =====") for name in [*SPINE, "memory map", "memory/pending.md"]]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("memory/work/ (1 files)", out)
        self.assertIn("Raise the Redux playlist.", out)
        self.assertNotIn("pick up here", out)  # memory is mapped, not printed
        self.assertNotIn("===== PULSE.md =====", out)

    def test_pulse_prints_maintenance_set(self):
        """--pulse prints the identity files, then PULSE.md, then the map."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        (sanctum / "PULSE.md").write_text("# PULSE.md\n")
        out = _run_main([str(tmp_path), "--pulse"])
        self.assertTrue(out.startswith("MODE: PULSE"))
        names = [*SPINE, "PULSE.md", "memory map"]
        positions = [out.index(f"===== {n} =====") for n in names]
        self.assertEqual(positions, sorted(positions))

    def test_wake_on_a_legacy_v2_store_routes_to_conversion(self):
        """A v2 store wakes as itself (old spine printed) and is told to convert."""
        tmp_path = self.tmp_path
        legacy = _make_legacy(tmp_path)
        _full_spine(legacy, V2_SPINE)
        (legacy / "BOND.md").write_text("- **Name:** Robin\n")
        out = _run_main([str(tmp_path), "--wake"])
        self.assertTrue(out.startswith("MODE: UPGRADE_V2"))
        self.assertIn("references/upgrade-v2.md", out)
        self.assertIn("===== MEMORY.md =====", out)
        self.assertIn("===== INDEX.md =====", out)
        self.assertNotIn("===== memory map =====", out)
        self.assertIn('"user_name":"Robin"', out)
        self.assertFalse((tmp_path / "_bmad" / "memory").exists())

    def test_pulse_without_sanctum_is_skipped(self):
        tmp_path = self.tmp_path
        out = _run_main([str(tmp_path), "--pulse"])
        self.assertTrue(out.startswith("MODE: PULSE_SKIPPED"))

    def test_wake_damaged_prints_present_files(self):
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        (sanctum / "PERSONA.md").write_text("# PERSONA.md\n")
        out = _run_main([str(tmp_path), "--wake"])
        self.assertTrue(out.startswith("MODE: DAMAGED"))
        self.assertIn("(missing: CREED.md)", out)

    def test_wake_scaffold_is_first_breath_and_prints_newborn(self):
        """--wake --scaffold on an absent sanctum: born, still First Breath, printed."""
        tmp_path = self.tmp_path
        (tmp_path / "_bmad").mkdir()
        out = _run_main([str(tmp_path), "--wake", "--scaffold"])
        self.assertTrue(out.startswith("MODE: FIRST_BREATH"))
        self.assertIn("references/first-breath.md", out)
        self.assertIn("===== HOW-I-REMEMBER.md =====", out)
        self.assertIn("===== memory map =====", out)
        self.assertNotIn("(missing:", out)

    def test_wake_first_breath_without_scaffold(self):
        tmp_path = self.tmp_path
        out = _run_main([str(tmp_path), "--wake"])
        self.assertTrue(out.startswith("MODE: FIRST_BREATH"))
        self.assertIn("--scaffold", out)
        self.assertFalse((tmp_path / "_bmad" / "memory").exists())

    def test_main_emits_menu_text_key(self):
        """The pre-activate JSON output uses the `menu_text` key (not `menu`), rendered from capability files."""
        tmp_path = self.tmp_path
        for path in self.refs.glob("*.md"):
            path.unlink()
        (self.refs / "only-row.md").write_text(capability_file("ZZ", "Only Row", "The one row of this menu."),
                                               encoding="utf-8")

        payload = json.loads(_run_main([str(tmp_path)]))

        self.assertIn("menu_text", payload)
        self.assertNotIn("menu", payload)
        self.assertEqual(payload["menu_text"],
                         "What would you like to do today?\n\n1. [ZZ] Only Row — The one row of this menu.")
        self.assertEqual(payload["routing_table"],
                         {"ZZ": {"name": "only-row", "type": "prompt", "target": "references/only-row.md"}})
        # The load order is surfaced as the v7 identity set.
        self.assertEqual(payload["sanctum_load_order"], mod.SANCTUM_LOAD_ORDER)
        self.assertEqual(mod.SANCTUM_LOAD_ORDER, SPINE)

    def test_unfinished_first_breath_resumes(self):
        """A v7 sanctum without memory/.born is a First Breath cut short."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        (sanctum / "memory" / ".born").unlink()
        out = _run_main([str(tmp_path), "--wake"])
        self.assertTrue(out.startswith("MODE: FIRST_BREATH"))
        self.assertIn("cut short", out)
        self.assertIn("===== PERSONA.md =====", out)
        self.assertIn('"resume":true', out)

    def test_wake_prints_the_menu_once_beside_a_compact_state(self):
        """The menu is its own block; the state JSON is one compact line without it."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        out = _run_main([str(tmp_path), "--wake"])
        self.assertTrue(out.startswith("MODE: WAKING"))
        state = json.loads(out.split("===== STATE =====\n", 1)[1].split("\n", 1)[0])
        self.assertNotIn("menu_text", state)
        self.assertEqual(state["routing_table"]["CS"]["type"], "prompt")
        self.assertEqual(state["routing_table"]["FL"], "RS")
        self.assertIn("===== MENU =====\nWhat would you like to do today?", out)
        self.assertEqual(out.count("[CS] Create Song"), 1)

    def test_scaffold_failure_is_its_own_mode_and_exits_nonzero(self):
        tmp_path = self.tmp_path
        (tmp_path / "_bmad").mkdir()
        self.enterContext(mock.patch.object(mod, "scaffold_sidecar", lambda *a, **k: {"scaffolded": False, "error": True, "message": "disk full"}))
        buf = io.StringIO()
        with mock.patch.object(sys, "argv", ["pre_activate.py", str(tmp_path), "--wake", "--scaffold"]), \
                redirect_stdout(buf), redirect_stderr(io.StringIO()):
            self.assertEqual(mod.main(), 1)
        out = buf.getvalue()
        self.assertTrue(out.startswith("MODE: SCAFFOLD_FAILED"))
        self.assertIn("disk full", out)

    def test_customization_arrays_reach_the_state(self):
        tmp_path = self.tmp_path
        scripts = tmp_path / "_bmad" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "resolve_customization.py").write_text(
            "import json\nprint(json.dumps({'agent': {'persistent_facts': ['file:docs/house-style.md'],"
            " 'activation_steps_prepend': ['say hi'], 'activation_steps_append': []}}))\n"
        )
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertEqual(payload["customization"]["persistent_facts"], ["file:docs/house-style.md"])
        self.assertEqual(payload["customization"]["activation_steps_prepend"], ["say hi"])

    def test_resolved_icon_reaches_the_wake_state(self):
        """A team override of agent.icon is what the wake prints, so the greeting can lead with it."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        scripts = tmp_path / "_bmad" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "resolve_customization.py").write_text(
            "import json\nprint(json.dumps({'agent': {'icon': 'SAX', 'persistent_facts': 'not-a-list'}}))\n")
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertEqual(payload["customization"]["icon"], "SAX")
        self.assertEqual(payload["customization"]["persistent_facts"], [])  # a non-list is not iterated
        state = _state_of(_run_main([str(tmp_path), "--wake"]))
        self.assertEqual(state["customization"]["icon"], "SAX")

    def test_icon_falls_back_to_the_skill_default(self):
        """No resolver, a resolver with no icon, or a failing one: the icon the skill ships."""
        tmp_path = self.tmp_path
        skill = tmp_path / "skill-with-toml"
        skill.mkdir()
        (skill / "customize.toml").write_text('[agent]\nname = "Mac"\nicon = "HORN"\n', encoding="utf-8")
        self.assertEqual(mod.shipped_icon(skill), "HORN")
        self.assertEqual(mod.shipped_icon(tmp_path / "no-skill"), "")
        (tmp_path / "broken").mkdir()
        (tmp_path / "broken" / "customize.toml").write_text("[agent\nicon =", encoding="utf-8")
        self.assertEqual(mod.shipped_icon(tmp_path / "broken"), "")

        resolved, warning = mod.resolve_customization(tmp_path, skill)
        self.assertEqual(resolved["icon"], "HORN")
        self.assertIsNone(warning)  # standalone is normal, not a fault

        scripts = tmp_path / "_bmad" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "resolve_customization.py").write_text("import json\nprint(json.dumps({'agent': {}}))\n")
        self.assertEqual(mod.resolve_customization(tmp_path, skill), (
            {"icon": "HORN", "activation_steps_prepend": [], "activation_steps_append": [], "persistent_facts": []},
            None))
        (scripts / "resolve_customization.py").write_text("import sys\nsys.exit(3)\n")
        resolved, warning = mod.resolve_customization(tmp_path, skill)
        self.assertEqual(resolved["icon"], "HORN")
        self.assertIn("could not be resolved", warning)

    def test_standalone_means_shipped_customization_and_no_warning(self):
        """No BMad here: the shipped defaults apply, and nothing about BMad is warned."""
        tmp_path = self.tmp_path
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertEqual(payload["customization"], {"icon": mod.shipped_icon(SKILL_DIR), "activation_steps_prepend": [],
                                                    "activation_steps_append": [], "persistent_facts": []})
        self.assertFalse(any("BMad" in w or "bmad setup" in w or "resolve_" in w for w in payload["warnings"]),
                         payload["warnings"])

    def test_standalone_is_a_plain_state_field(self):
        """`bmad` is false without BMad's resolver and true with it, on the JSON and the wake."""
        tmp_path = self.tmp_path
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertIs(payload["bmad"], False)
        self.assertEqual(payload["config"]["suno_tier"], "free")
        self.assertEqual(payload["config"]["default_mode"], "demo")
        state = _state_of(_run_main([str(tmp_path), "--wake"]))
        self.assertIs(state["bmad"], False)
        scripts = tmp_path / "_bmad" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "resolve_config.py").write_text("import json\nprint(json.dumps({'modules.suno': {'suno_tier': 'pro'}}))\n")
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertIs(payload["bmad"], True)
        self.assertEqual(payload["config"]["suno_tier"], "pro")

    def test_standalone_scaffold_wakes_with_the_menu_and_no_bmad_warning(self):
        """A standalone first run: the sanctum is born, the menu prints, and no warning names BMad."""
        tmp_path = self.tmp_path
        out = _run_main([str(tmp_path), "--wake", "--scaffold"])
        state = _state_of(out)
        self.assertEqual(state["mode"], "FIRST_BREATH")
        self.assertIs(state["bmad"], False)
        self.assertIn("===== MENU =====", out)
        self.assertFalse(any("BMad" in w or "bmad setup" in w for w in state["warnings"]), state["warnings"])

    # --- wake state keys the activation prompt branches on --------------------

    def test_template_upgrade_reaches_the_wake_with_its_warning(self):
        """A sanctum behind the shipped templates: the wake counts what is pending and warns."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertGreater(payload["template_upgrade"]["safe"], 0)
        self.assertIsInstance(payload["template_upgrade"]["integrate"], list)
        self.assertTrue(any("Template upgrade pending" in w for w in payload["warnings"]), payload["warnings"])
        state = _state_of(_run_main([str(tmp_path), "--wake"]))
        self.assertEqual(state["template_upgrade"], payload["template_upgrade"])

    def test_template_upgrade_counts_come_from_the_plan(self):
        """Against a synthetic skill the summary is exact: the stub titles are the owner's
        lines to integrate, every template section is a safe addition."""
        tmp_path = self.tmp_path
        skill = make_skill(tmp_path)
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        upgrade = mod.template_upgrade(tmp_path, sanctum, skill)
        self.assertEqual(upgrade["integrate"], [f"{name}#preamble" for name in SPINE])
        self.assertGreater(upgrade["safe"], 5)
        state = mod.build_state(_args(), tmp_path, skill)
        self.assertEqual(state["template_upgrade"], upgrade)
        self.assertIn(f"Template upgrade pending: {upgrade['safe']} safe change(s), 5 to integrate. "
                      "Follow references/upgrade-sanctum.md.", state["warnings"])

    def test_template_upgrade_warns_on_files_to_distill_and_learned_rows(self):
        """Nothing safe or to integrate, but files to distill or learned rows to fix: still warned."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        upgrade = {"safe": 0, "integrate": [], "to_distill": ["memory/disciplines/research.md"],
                   "learned_rows_without_frontmatter": ["capabilities/a.md", "capabilities/b.md"]}
        with mock.patch.object(mod, "template_upgrade", return_value=upgrade):
            state = mod.build_state(_args(), tmp_path, SKILL_DIR)
        self.assertIn("Template upgrade pending: 0 safe change(s), 0 to integrate, 1 in to_distill, "
                      "2 in learned_rows_without_frontmatter. Follow references/upgrade-sanctum.md.",
                      state["warnings"])

    def test_template_upgrade_is_null_and_silent_when_nothing_is_pending_to_check(self):
        tmp_path = self.tmp_path
        payload = json.loads(_run_main([str(tmp_path)]))  # no sanctum: nothing to compare
        self.assertIsNone(payload["template_upgrade"])
        self.assertFalse(any("Template upgrade pending" in w for w in payload["warnings"]))

    def test_sync_package_preference_shards_and_memory_reach_the_state(self):
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        docs = tmp_path / "docs"
        docs.mkdir()
        (docs / "portable-sync.tar.gz").write_bytes(b"archive")
        (docs / "mac-preferences-packages.md").write_text("# packages\n")
        (docs / "mac-preferences-archive.md").write_text("# archive\n")
        (sanctum / "raw").mkdir()
        (sanctum / "raw" / "x.md").write_text("---\nstatus: raw\n---\nnotes\n")
        (sanctum / "raw" / "y.md").write_text("---\nstatus: distilled\n---\nnotes\n")
        (sanctum / "memory" / "sessions").mkdir()
        (sanctum / "memory" / "sessions" / "2026-10-01-a.md").write_text("a\n")
        (sanctum / "memory" / "sessions" / "2026-10-02-b.md").write_text("b\n")
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertEqual(payload["sync_package"], {"found": True, "path": "docs/portable-sync.tar.gz"})
        self.assertEqual(payload["voice_context"]["preference_shards"], ["docs/mac-preferences-packages.md"])
        self.assertEqual(payload["memory"], {"tended": None, "session_notes_since": 2, "undistilled_raw": 1})
        (sanctum / "memory" / ".tended").write_text("2026-10-01\n")
        self.assertEqual(json.loads(_run_main([str(tmp_path)]))["memory"],
                         {"tended": "2026-10-01", "session_notes_since": 1, "undistilled_raw": 1})

    def test_sync_package_at_the_root_or_absent(self):
        tmp_path = self.tmp_path
        self.assertEqual(json.loads(_run_main([str(tmp_path)]))["sync_package"], {"found": False, "path": None})
        (tmp_path / "portable-sync.tar.gz").write_bytes(b"archive")
        self.assertEqual(json.loads(_run_main([str(tmp_path)]))["sync_package"],
                         {"found": True, "path": "portable-sync.tar.gz"})

    # --- an old store is never scaffolded beside -----------------------------

    def test_scaffold_builds_nothing_beside_a_legacy_store(self):
        for fmt, names in (("v2", V2_SPINE), ("v1", ["index.md"])):
            with self.subTest(fmt=fmt):
                root = tmp_path = self.tmp_path / fmt
                root.mkdir()
                _full_spine(_make_legacy(tmp_path), names)
                code, out = _run_main_rc([str(tmp_path), "--wake", "--scaffold"])
                self.assertEqual(code, 0)
                self.assertTrue(out.startswith(f"MODE: UPGRADE_{fmt.upper()}\n"))
                self.assertNotIn("scaffold", _state_of(out))
                self.assertFalse((tmp_path / "_bmad" / "memory").exists())

    def test_partial_legacy_store_wakes_damaged_not_first_breath(self):
        """One v2 spine file missing and nothing at the v7 path: reported, never born beside."""
        tmp_path = self.tmp_path
        legacy = _make_legacy(tmp_path)
        _full_spine(legacy, [n for n in V2_SPINE if n != "BOND.md"])
        code, out = _run_main_rc([str(tmp_path), "--wake", "--scaffold"])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("MODE: DAMAGED\n"))
        state = _state_of(out)
        self.assertEqual(state["sanctum_path"], str(legacy.resolve()))
        self.assertEqual(state["missing_spine"], ["BOND.md"])
        self.assertEqual(state["legacy_store"], {"path": str(legacy.resolve()), "sidecar_format": "damaged"})
        self.assertIs(state["first_run"], False)
        self.assertNotIn("scaffold", state)
        self.assertIn("===== MEMORY.md =====", out)
        self.assertIn("(missing: BOND.md)", out)
        self.assertNotIn("(missing: HOW-I-REMEMBER.md)", out)  # the old spine is what it lacks, not the v7 one
        self.assertNotIn("===== memory map =====", out)
        self.assertIn("never scaffold beside it", out)
        self.assertFalse((tmp_path / "_bmad" / "memory").exists())

    def test_damaged_v7_path_beside_an_unconverted_store_names_that_store(self):
        """A stub at the v7 path must not make the wake forget the old memory."""
        tmp_path = self.tmp_path
        legacy = _make_legacy(tmp_path)
        _full_spine(legacy, V2_SPINE)
        sanctum = _make_sanctum(tmp_path)
        (sanctum / "memory" / "work").mkdir(parents=True)
        (sanctum / "memory" / "work" / "current.md").write_text("# Current Work\n")
        code, out = _run_main_rc([str(tmp_path), "--wake", "--scaffold"])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("MODE: DAMAGED\n"))
        state = _state_of(out)
        self.assertEqual(state["sanctum_path"], str(sanctum.resolve()))
        self.assertEqual(state["legacy_store"], {"path": str(legacy.resolve()), "sidecar_format": "v2"})
        self.assertTrue(any(str(legacy.resolve()) in w and "not converted" in w for w in state["warnings"]))
        self.assertIn("unconverted old store", out.split("===== STATE =====")[0])
        self.assertNotIn("scaffold", state)
        self.assertFalse((sanctum / "PERSONA.md").exists())

    def test_damaged_sanctum_without_an_old_store_has_no_legacy_key_set(self):
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        (sanctum / "PERSONA.md").write_text("# PERSONA.md\n")
        out = _run_main([str(tmp_path), "--wake"])
        state = _state_of(out)
        self.assertIsNone(state["legacy_store"])
        self.assertIn("references/damaged-sanctum.md", out.split("===== STATE =====")[0])
        self.assertIn("===== memory map =====", out)

    # --- scaffold failures and overrides -------------------------------------

    def test_scaffold_failure_reason_comes_from_stderr_when_there_is_no_json(self):
        """init_sanctum.py dying with only stderr: the wake says why, not 'unknown'."""
        tmp_path = self.tmp_path
        skill = tmp_path / "broken-skill"
        (skill / "scripts").mkdir(parents=True)
        (skill / "scripts" / "init_sanctum.py").write_text(
            "import sys\nsys.stderr.write('PermissionError: [Errno 13] cannot create the sanctum\\n')\nsys.exit(3)\n")
        project = tmp_path / "project"
        project.mkdir()
        result = mod.scaffold_sidecar(project, skill)
        self.assertIs(result["scaffolded"], False)
        self.assertEqual(result["message"], "PermissionError: [Errno 13] cannot create the sanctum")
        state = mod.build_state(_args(scaffold=True), project, skill)
        self.assertEqual(state["mode"], "SCAFFOLD_FAILED")
        wake = mod.render_wake(state)
        self.assertIn("Reason: PermissionError: [Errno 13] cannot create the sanctum", wake)
        self.assertNotIn("Reason: unknown", wake)
        self.assertIn("Scaffold failed: PermissionError: [Errno 13] cannot create the sanctum", state["warnings"])

    def test_scaffold_with_a_missing_template_fails_instead_of_first_breath(self):
        tmp_path = self.tmp_path
        skill = _skill_with_scripts(tmp_path)
        (skill / "assets" / "BOND-template.md").unlink()
        project = tmp_path / "project"
        project.mkdir()
        state = mod.build_state(_args(scaffold=True), project, skill)
        self.assertEqual(state["mode"], "SCAFFOLD_FAILED")
        self.assertIn("assets/BOND-template.md", state["scaffold"]["message"])
        self.assertEqual(state["scaffold"]["init_result"]["status"], "error")
        self.assertFalse((project / "_bmad").exists())
        self.assertIn("Reason: ", mod.render_wake(state))

    def test_scaffold_follows_the_sanctum_dir_override(self):
        """--scaffold --sanctum-dir builds the staging copy, never the live sanctum."""
        tmp_path = self.tmp_path
        skill = _skill_with_scripts(tmp_path)
        project = tmp_path / "project"
        project.mkdir()
        staging = tmp_path / "staging"
        state = mod.build_state(_args(scaffold=True, sanctum_dir=str(staging)), project, skill)
        self.assertEqual(state["mode"], "FIRST_BREATH")
        self.assertIs(state["scaffold"]["scaffolded"], True)
        self.assertEqual(state["sanctum_path"], str(staging))
        self.assertEqual(state["scaffold"]["sanctum_path"], str(staging))
        for name in SPINE:
            self.assertTrue((staging / name).is_file(), name)
        self.assertFalse((project / "_bmad").exists())
        self.assertIn("===== PERSONA.md =====\n# Mac — Persona", mod.render_wake(state))

    def test_missing_project_root_is_an_error_not_first_breath(self):
        tmp_path = self.tmp_path
        missing = tmp_path / "no-such-project"
        code, out = _run_main_rc([str(missing), "--wake", "--scaffold"])
        self.assertEqual(code, 2)
        self.assertEqual(out, f"MODE: ERROR\nReason: project root not found (not a directory): {missing.resolve()}\n")
        self.assertFalse(missing.exists())
        code, out = _run_main_rc([str(missing)])
        self.assertEqual(code, 2)
        payload = json.loads(out)
        self.assertEqual((payload["status"], payload["mode"]), ("error", "ERROR"))
        self.assertIn(str(missing.resolve()), payload["reason"])
        a_file = tmp_path / "a-file"
        a_file.write_text("x")
        self.assertEqual(_run_main_rc([str(a_file), "--pulse"])[0], 2)

    # --- menu and identity-file edge cases -----------------------------------

    def test_learned_capability_using_an_alias_code_is_left_off_as_its_warning_says(self):
        """A learned [FL] would hijack the FL -> RS alias: it stays off the menu and the route."""
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        self._learn(sanctum, "fan-letters.md", capability_file("FL", "Fan Letters", "Draft fan letters."))
        self._learn(sanctum, "liner-notes.md", capability_file("LX", "Liner Notes", "Draft liner notes."))
        payload = json.loads(_run_main([str(tmp_path)]))
        self.assertNotIn("Fan Letters", payload["menu_text"])
        self.assertNotIn("[FL]", payload["menu_text"])
        self.assertIn("[LX] Liner Notes", payload["menu_text"])
        self.assertEqual(payload["routing_table"]["FL"], "RS")
        self.assertEqual(payload["routing_table"]["LX"]["type"], "learned")
        self.assertTrue(any("[FL] clashes" in w and "left off the menu" in w for w in payload["warnings"]))

    def test_non_utf8_identity_file_does_not_stop_the_wake(self):
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        (sanctum / "PERSONA.md").write_bytes(b"# Persona\n\nNOLA \xff soul.\n")
        (sanctum / "BOND.md").write_bytes(b"- **Name:** Robin \xff\n")
        (sanctum / "capabilities").mkdir()
        (sanctum / "capabilities" / "liner-notes.md").write_bytes(
            b"---\nname: Liner \xff Notes\ndescription: Draft.\ncode: LX\n---\n")
        (sanctum / "memory" / "pending.md").write_bytes(b"Raise \xff it.\n")
        code, out = _run_main_rc([str(tmp_path), "--wake"])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("MODE: WAKING\n"))
        self.assertIn("NOLA \ufffd soul.", out)
        self.assertIn("Raise \ufffd it.", out)
        self.assertIn("[LX] Liner \ufffd Notes", out)
        self.assertEqual(json.loads(_run_main([str(tmp_path)]))["mode"], "WAKING")

    def test_wake_surfaces_tool_updates_and_honors_no_tool_check_flag(self):
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        fake_report = {
            "status": "outdated",
            "cached": True,
            "checked_at": "2026-12-09T12:00:00Z",
            "checked": 2,
            "outdated": [{"name": "uv", "installed": "0.12.13", "latest": "0.13.13", "upgrade": "uv self update"}],
        }
        fake_warn = "Tool updates available: uv 0.12.13 -> 0.13.13 (run `uv self update`)."
        with mock.patch.object(mod, "tool_updates", return_value=(fake_report, fake_warn)):
            state = _state_of(_run_main([str(tmp_path), "--wake"]))
            self.assertEqual(state["tool_updates"], fake_report)
            self.assertIn(fake_warn, state["warnings"])

            skipped = _state_of(_run_main([str(tmp_path), "--wake", "--no-tool-check"]))
            self.assertIsNone(skipped["tool_updates"])
            self.assertNotIn(fake_warn, skipped["warnings"])


    def test_wake_names_keepers_that_have_no_record(self):
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        audio = tmp_path / "docs" / "audio" / "paper-lanterns"
        audio.mkdir(parents=True)
        (audio / "Harbor Lights.mp3").write_bytes(b"\0")
        state = _state_of(_run_main([str(tmp_path), "--wake"]))
        self.assertEqual([k["file"] for k in state["unrecorded_keepers"]], ["docs/audio/paper-lanterns/Harbor Lights.mp3"])
        self.assertTrue(any("have no record" in w for w in state["warnings"]))
        self.assertEqual([k["missing"][0] for k in state["unmeasured_keepers"]], ["summary"])
        self.assertTrue(any("missing standard measurements" in w for w in state["warnings"]))

        (sanctum / "memory" / "work").mkdir(parents=True, exist_ok=True)
        (sanctum / "memory" / "work" / "current.md").write_text("- **Harbor Lights** (paper-lanterns) — keeper\n", encoding="utf-8")
        state = _state_of(_run_main([str(tmp_path), "--wake"]))
        self.assertEqual(state["unrecorded_keepers"], [])
        self.assertFalse(any("have no record" in w for w in state["warnings"]))

    def test_wake_names_checkpoint_bullets_the_records_contradict(self):
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        _full_spine(sanctum)
        songbook = tmp_path / "docs" / "songbook" / "paper-lanterns"
        songbook.mkdir(parents=True)
        (songbook / "harbor-lights.md").write_text('---\ntitle: "Harbor Lights"\nstatus: published\n---\n', encoding="utf-8")
        (sanctum / "memory" / "work").mkdir(parents=True, exist_ok=True)
        current = sanctum / "memory" / "work" / "current.md"
        current.write_text("- **Harbor Lights** — keeper, NOT published\n", encoding="utf-8")
        state = _state_of(_run_main([str(tmp_path), "--wake"]))
        self.assertEqual([f["bullet"] for f in state["stale_checkpoint"]["stale"]], ["Harbor Lights"])
        self.assertTrue(any("records contradict" in w for w in state["warnings"]))

        current.write_text("- **Harbor Lights** — published, nothing open\n", encoding="utf-8")
        state = _state_of(_run_main([str(tmp_path), "--wake"]))
        self.assertEqual(state["stale_checkpoint"], {"stale": [], "check_suno": []})
        self.assertFalse(any("records contradict" in w for w in state["warnings"]))

    def test_guard_hook_offers_name_unguarded_hosts_until_answered(self):
        tmp_path = self.tmp_path
        sanctum = _make_sanctum(tmp_path)
        home = tmp_path / "home"
        (home / ".gemini" / "antigravity-cli").mkdir(parents=True)
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".agents").mkdir()
        offers = mod.guard_hook_offers(tmp_path, sanctum, home=home)
        self.assertEqual([o["host"] for o in offers], ["claude", "agy"])

        (tmp_path / ".claude" / "settings.local.json").write_text('{"hooks": {"Stop": [{"hooks": [{"command": "python3 x/pipeline_guard.py"}]}]}}', encoding="utf-8")
        prefs = sanctum / "memory" / "owner" / "preferences.md"
        prefs.parent.mkdir(parents=True, exist_ok=True)
        prefs.write_text("- Guard hooks (agy): no, 2026-12-13\n", encoding="utf-8")
        self.assertEqual(mod.guard_hook_offers(tmp_path, sanctum, home=home), [])

    def test_repository_unasked_until_bond_records_an_answer(self):
        sanctum = _make_sanctum(self.tmp_path)
        bond = sanctum / "BOND.md"
        bond.write_text("## Owner Summary\n\n- **Name:** Sam\n", encoding="utf-8")
        self.assertTrue(mod.repository_unasked(sanctum))
        bond.write_text("## Owner Summary\n\n- **Repository:** _(asked at First Breath: theirs alone, or shared with others)_\n", encoding="utf-8")
        self.assertTrue(mod.repository_unasked(sanctum))
        bond.write_text("## Owner Summary\n\n- **Repository:** alone, 2026-12-13\n", encoding="utf-8")
        self.assertFalse(mod.repository_unasked(sanctum))

    def test_a_bare_agents_folder_is_not_taken_for_antigravity(self):
        sanctum = _make_sanctum(self.tmp_path)
        (self.tmp_path / ".agents").mkdir()
        self.assertEqual(mod.guard_hook_offers(self.tmp_path, sanctum, home=self.tmp_path / "nohome"), [])


if __name__ == "__main__":
    unittest.main()
