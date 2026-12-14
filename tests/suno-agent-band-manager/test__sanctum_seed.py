#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Tests for _sanctum_seed.py — the shared seeding logic.

This is the single source of the v2 creed sharding, Dominion rendering, sanctum
classification, config, memory-file and discipline naming logic that the
waking, birth, migration and upgrade scripts depend on, so it is tested
directly here. The inputs are synthetic (helpers.make_skill and inline text).
"""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fake_resolver import install_resolver  # noqa: E402
from helpers import SKILL_CREED, TempDirMixin, load_script, make_skill  # noqa: E402

SCRIPTS_DIR = SCRIPTS_DIR
SKILL_DIR = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

mod = load_script("_sanctum_seed", "_sanctum_seed.py")

VARS = {"project_root": "/tmp/proj", "project-root": "/tmp/proj"}


class TestSanctumSeed(TempDirMixin, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.skill = make_skill(self.tmp_path)
        self.assets = self.skill / "assets"
        self.out = self.tmp_path / "out"
        self.out.mkdir()

    # --- the creed source ---------------------------------------------------

    def test_creed_source_is_defined_once_and_followed(self):
        """The v1 -> v2 converter reads a creed at CREED_SOURCE_REL under the skill."""
        self.assertEqual(mod.creed_source(self.skill), self.skill.joinpath(*mod.CREED_SOURCE_REL))
        self.assertEqual(mod.CREED_SOURCE_LABEL, "/".join(mod.CREED_SOURCE_REL))
        moved = self.tmp_path / "moved-skill"
        with patch.object(mod, "CREED_SOURCE_REL", ("assets", "creed-source.md")):
            self.assertEqual(mod.creed_source(moved), moved / "assets" / "creed-source.md")

    def test_the_shipped_skill_has_no_creed_source(self):
        """The disciplines ship as references: nothing seeds them into a v7 sanctum."""
        self.assertFalse(mod.creed_source(SKILL_DIR).exists())
        self.assertTrue(sorted((SKILL_DIR / "references").glob("discipline-*.md")))
        for name in ("write_disciplines", "discipline_files", "write_creed_shards", "main"):
            self.assertFalse(hasattr(mod, name), name)

    # --- v2 shards ----------------------------------------------------------

    def test_shard_creed_routes_sections_and_gathers_incidents(self):
        shards = mod.shard_creed(SKILL_CREED)
        self.assertEqual(sorted(shards), ["creed-disciplines.md", "creed-incident-log.md",
                                          "creed-package-assembly.md", "creed-workshop-capture.md"])
        self.assertIn("## Research Discipline", shards["creed-disciplines.md"])
        self.assertIn("## Thematic Discipline", shards["creed-disciplines.md"])
        self.assertNotIn("## Workshop Capture Discipline", shards["creed-disciplines.md"])
        self.assertIn("Invoke the builder and the transformer.", shards["creed-package-assembly.md"])
        # Mission and Principles belong to the core, not to a shard.
        self.assertFalse(any("The species mission." in text for text in shards.values()))
        log = shards["creed-incident-log.md"]
        self.assertIn("A swing was lost before it was written down.", log)
        self.assertNotIn("## Research Discipline", log)  # no story, so not in the log

    def test_shard_creed_without_stories_writes_a_placeholder_log(self):
        shards = mod.shard_creed("## Research Discipline\n\nLook it up.\n")
        self.assertIn("_No verbose incident narratives extracted._", shards["creed-incident-log.md"])

    # --- access boundaries and the Dominion ---------------------------------

    def test_render_access_boundaries_substitutes_both_root_tokens(self):
        body = mod.render_access_boundaries(self.assets, VARS)
        self.assertNotIn("{project_root}", body)
        self.assertNotIn("{project-root}", body)
        self.assertIn("`/tmp/proj/_bmad/memory/suno-agent-band-manager/` — own memory", body)
        # {skill-root} stays a runtime placeholder (the bundle carve-out).
        self.assertIn("{skill-root}/", body)

    def test_render_access_boundaries_missing_template_returns_none(self):
        self.assertIsNone(mod.render_access_boundaries(self.out, {"project_root": "x"}))
        self.assertIsNone(mod.write_access_boundaries(self.out, self.out, {"project_root": "x"}))
        self.assertFalse((self.out / "access-boundaries.md").exists())

    def test_write_access_boundaries_writes_the_rendered_body(self):
        name = mod.write_access_boundaries(self.out, self.assets, VARS)
        self.assertEqual(name, "access-boundaries.md")
        self.assertEqual((self.out / "access-boundaries.md").read_text(encoding="utf-8"),
                         mod.render_access_boundaries(self.assets, VARS))

    def test_dominion_names_the_configured_songbook_and_profile_folders(self):
        """The module's folder answers are rendered into the Dominion, so a songbook the owner
        moved is inside the write list instead of under 'Anything not listed above'."""
        root = self.tmp_path / "proj"
        (root / "_bmad").mkdir(parents=True)
        (root / "_bmad" / "config.toml").write_text(
            '[modules.suno]\nsongbook_folder = "{project-root}/music/book"\n'
            f'band_profiles_folder = "{(self.tmp_path / "shared" / "bands").as_posix()}"\n', encoding="utf-8")
        install_resolver(root)
        variables = mod.template_variables(root)
        self.assertEqual(variables["songbook_folder"], "music/book")  # inside the project: relative
        self.assertEqual(variables["band_profiles_folder"], (self.tmp_path / "shared" / "bands").as_posix())
        # Playlist YAMLs sit beside the band-profiles folder, so their Dominion entry moves with it.
        self.assertEqual(variables["playlists_folder"], (self.tmp_path / "shared").as_posix())
        body = mod.render_dominion(self.assets, variables)
        self.assertIn("- `music/book/` — written by the song flows", body)
        self.assertIn(f"- `{(self.tmp_path / 'shared' / 'bands').as_posix()}/` — band profiles", body)
        self.assertNotIn("{songbook_folder}", body)
        self.assertNotIn("{band_profiles_folder}", body)

    def test_dominion_folders_default_to_the_docs_paths(self):
        """No answers (or no BMad at all): today's docs/ folders, written project-relative."""
        variables = mod.template_variables(self.tmp_path)
        self.assertEqual((variables["songbook_folder"], variables["band_profiles_folder"]),
                         ("docs/songbook", "docs/band-profiles"))
        self.assertEqual(variables["playlists_folder"], "docs")
        body = mod.render_dominion(self.assets, variables)
        self.assertIn("- `docs/songbook/` — the songbook", body)
        self.assertIn("- `docs/band-profiles/` — band profiles", body)

    def test_folder_entry_forms(self):
        root = self.tmp_path
        default = "{project-root}/docs/songbook"
        self.assertEqual(mod.folder_entry(None, default, root), "docs/songbook")
        self.assertEqual(mod.folder_entry("", default, root), "docs/songbook")
        self.assertEqual(mod.folder_entry("music/book/", default, root), "music/book")       # relative: from the root
        self.assertEqual(mod.folder_entry(str(root / "a" / ".." / "b"), default, root), "b")  # collapsed
        self.assertEqual(mod.folder_entry("{project_root}/x", default, root), "x")
        outside = (root.parent / "elsewhere").as_posix()
        self.assertEqual(mod.folder_entry(outside, default, root), outside)

    def test_render_dominion_demotes_sections_for_the_creed(self):
        body = mod.render_dominion(self.assets, VARS)
        for sub in ("### Read Access", "### Write Access", "### The Write Rule", "### Deny Zones", "### Notes"):
            self.assertIn(sub, body)
        self.assertNotIn("\n## ", "\n" + body)
        self.assertNotIn("# Synthetic Boundaries", body)  # the template's own title stays out
        self.assertIn("reinstall", mod.render_dominion(self.out, VARS))  # no template: says so

    # --- v7 memory files and discipline names -----------------------------

    def test_discipline_name_from_a_heading_or_an_older_file_stem(self):
        for given, name in (
            ("Research Discipline", "research"),
            ("Thematic Discipline — Read the Songbook", "thematic"),
            ("Catalog Verification Discipline — Grep First", "catalog-verification"),
            ("Workshop Capture Discipline — Verbatim", "workshop-capture"),
            ("Package Assembly Rule — anything", "package-assembly"),
            ("Milestone Auto-Save", "milestone-auto-save"),
            ("research-discipline", "research"),
            ("document-state-marker-discipline", "document-state-marker"),
            ("package-assembly", "package-assembly"),
            ("pre-presentation-review", "pre-presentation-review"),
            ("discipline", "discipline"),
        ):
            self.assertEqual(mod.discipline_name(given), name, given)
        self.assertEqual(mod.discipline_file("Thematic Discipline — Read the Songbook"), "thematic.md")

    def test_shipped_discipline_references_use_discipline_names(self):
        """upgrade_sanctum.py finds a learned file's reference by its name."""
        for path in (SKILL_DIR / "references").glob("discipline-*.md"):
            name = path.stem.removeprefix("discipline-")
            self.assertEqual(mod.discipline_name(name), name, path.name)

    def test_derived_catalog_sections_have_no_file(self):
        self.assertIsNone(mod.memory_section_file("Recently Published"))
        self.assertIsNone(mod.memory_section_file("Catalog Status (derived)"))
        self.assertEqual(mod.memory_section_file("Current Work"), "memory/work/current.md")
        self.assertEqual(mod.memory_section_file("Odd One"), "memory/misc/odd-one.md")
        self.assertNotIn("catalog", mod.MEMORY_KINDS)
        self.assertFalse(any("catalog" in rel for rel in mod.MEMORY_SECTION_FILES.values()))

    def test_unrouted_heading_warns_when_sharding(self):
        creed = (
            "## Mission\nm\n\n## Principles\np\n\n"
            "## Research Discipline\nr\n\n## Brand New Discipline\nn\n"
        )
        with self.assertWarnsRegex(UserWarning, "Brand New Discipline"):
            mod.shard_creed(creed)
        self.assertEqual(mod.unrouted_headings(creed), ["Brand New Discipline"])
        self.assertEqual(mod.unrouted_headings(SKILL_CREED), [])
        # A section merged into another discipline is no longer a route of its own.
        self.assertEqual(mod.unrouted_headings("## Pre-Presentation Review\nr\n"), ["Pre-Presentation Review"])
        self.assertEqual(mod.unrouted_headings("## Package Assembly Rule\nr\n\n## Milestone Auto-Save\nm\n"), [])

    # --- classification -------------------------------------------------------

    def test_classify_absent_v7_v2_v1_damaged(self):
        sanctum = self.tmp_path / "s"
        self.assertEqual(mod.classify_sanctum(sanctum)["sidecar_format"], "absent")
        sanctum.mkdir()
        self.assertEqual(mod.classify_sanctum(sanctum)["sidecar_format"], "absent")  # empty dir
        (sanctum / "index.md").write_text("v1")
        (sanctum / "access-boundaries.md").write_text("v1 stores carried this")
        self.assertEqual(mod.classify_sanctum(sanctum)["sidecar_format"], "v1")
        for name in mod.V2_SPINE:
            (sanctum / name).write_text(name)
        state = mod.classify_sanctum(sanctum)
        self.assertEqual(state["sidecar_format"], "v2")
        self.assertTrue(state["needs_migration"])
        (sanctum / "BOND.md").unlink()
        self.assertEqual(mod.classify_sanctum(sanctum)["sidecar_format"], "damaged")

        v7 = self.tmp_path / "v7"
        v7.mkdir()
        for name in mod.IDENTITY_FILES:
            (v7 / name).write_text(name)
        self.assertEqual(mod.classify_sanctum(v7), {"sidecar_format": "v7", "needs_migration": False, "missing_spine": []})
        (v7 / "BOND.md").unlink()
        state = mod.classify_sanctum(v7)
        self.assertEqual(state["sidecar_format"], "damaged")
        self.assertEqual(state["missing_spine"], ["BOND.md"])

    def test_locate_prefers_v7_and_falls_back_to_a_legacy_store(self):
        sanctum, state = mod.locate_sanctum(self.tmp_path)
        self.assertEqual(state["sidecar_format"], "absent")
        self.assertEqual(sanctum, mod.sanctum_dir(self.tmp_path))
        legacy = mod.legacy_sanctum_dir(self.tmp_path)
        legacy.mkdir(parents=True)
        for name in mod.V2_SPINE:
            (legacy / name).write_text(name)
        sanctum, state = mod.locate_sanctum(self.tmp_path)
        self.assertEqual(sanctum, legacy)
        self.assertEqual(state["sidecar_format"], "v2")
        v7 = mod.sanctum_dir(self.tmp_path)
        v7.mkdir(parents=True)
        for name in mod.IDENTITY_FILES:
            (v7 / name).write_text(name)
        sanctum, state = mod.locate_sanctum(self.tmp_path)
        self.assertEqual(sanctum, v7)
        self.assertEqual(state["sidecar_format"], "v7")

    def test_memory_map_counts_dates_tending_and_raw(self):
        (self.tmp_path / "memory" / "sessions").mkdir(parents=True)
        (self.tmp_path / "memory" / "work").mkdir()
        (self.tmp_path / "memory" / "work" / "current.md").write_text("x")
        (self.tmp_path / "memory" / "sessions" / "2026-10-01-a.md").write_text("x")
        (self.tmp_path / "memory" / "sessions" / "2026-10-09-b.md").write_text("x")
        (self.tmp_path / "memory" / ".tended").write_text("2026-10-05\n")
        (self.tmp_path / "raw").mkdir()
        (self.tmp_path / "raw" / "2026-10-02-notes.md").write_text("---\nstatus: raw\n---\nbody")
        (self.tmp_path / "raw" / "2026-10-03-old.md").write_text("---\nstatus: distilled\n---\nbody")
        text = mod.memory_map(self.tmp_path)
        self.assertIn("memory/sessions/ (2 files)", text)
        self.assertIn("memory/work/ (1 files)", text)
        self.assertIn("Tended: 2026-10-05; session notes since: 1", text)
        self.assertIn("raw/2026-10-02-notes.md", text)
        self.assertNotIn("2026-10-03-old.md", text.split("Undistilled")[1])
        self.assertTrue(mod.memory_map(self.tmp_path / "nothing") .startswith("(empty"))

    # --- config -------------------------------------------------------------

    def test_resolve_config_from_toml_layers_and_bond(self):
        bmad = self.tmp_path / "_bmad"
        bmad.mkdir()
        (bmad / "config.toml").write_text('[core]\noutput_folder = "{project-root}/out"\n[modules.suno]\nsuno_tier = "pro"\n')
        (bmad / "custom").mkdir()
        (bmad / "custom" / "config.user.toml").write_text('[modules.suno]\nsuno_tier = "free"\nsongbook_folder = "{project-root}/book"\n')
        (bmad / "config.yaml").write_text("user_name: Yaml\nsuno:\n  default_mode: jam\n")
        install_resolver(self.tmp_path)
        sanctum = mod.sanctum_dir(self.tmp_path)
        sanctum.mkdir(parents=True)
        (sanctum / "BOND.md").write_text("# Bond\n\n- **Name:** Robin\n- **Language:** French\n")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertEqual(cfg["values"]["user_name"], "Robin")
        self.assertEqual(cfg["values"]["communication_language"], "French")
        self.assertEqual(cfg["values"]["document_output_language"], "French")
        self.assertEqual(cfg["values"]["output_folder"], "{project-root}/out")
        self.assertEqual(cfg["values"]["suno_tier"], "free")
        self.assertEqual(cfg["values"]["default_mode"], "demo")  # legacy YAML is not read
        self.assertEqual(cfg["values"]["songbook_folder"], "{project-root}/book")
        self.assertEqual(cfg["warnings"], [])

    def test_lone_voice_file_is_a_candidate_until_the_owner_is_met(self):
        """A name read off a file name is never `user_name` before First Breath has asked."""
        docs = self.tmp_path / "docs"
        docs.mkdir()
        (docs / "voice-context-mary-jane.md").write_text("# voice\n")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertIsNone(cfg["values"]["user_name"])
        self.assertEqual(cfg["owner_candidate"], "Mary Jane")
        self.assertEqual(mod.normalize_username(cfg["owner_candidate"]), "mary-jane")
        self.assertTrue(any("Mary Jane" in w and "Ask the owner" in w for w in cfg["warnings"]))
        self.assertNotIn("voice file", cfg["sources"])
        # The newborn sanctum's templates stay unset rather than taking the guess.
        variables = mod.template_variables(self.tmp_path, cfg)
        self.assertEqual((variables["user_name"], variables["user_slug"]), (mod.OWNER_UNSET, "<owner>"))

        # A scaffolded bond that has not been filled in: still a candidate.
        sanctum = mod.sanctum_dir(self.tmp_path)
        sanctum.mkdir(parents=True)
        (sanctum / "BOND.md").write_text(f"# Bond\n\n- **Name:** {mod.OWNER_UNSET}\n", encoding="utf-8")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertEqual((cfg["values"]["user_name"], cfg["owner_candidate"]), (None, "Mary Jane"))

        # Once BOND.md names the owner there is no candidate.
        (sanctum / "BOND.md").write_text("# Bond\n\n- **Name:** Robin\n", encoding="utf-8")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertEqual((cfg["values"]["user_name"], cfg["owner_candidate"]), ("Robin", None))

        # Two voice files suggest nobody.
        (sanctum / "BOND.md").unlink()
        (docs / "voice-context-other.md").write_text("# voice\n")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertEqual((cfg["values"]["user_name"], cfg["owner_candidate"]), (None, None))
        self.assertTrue(any("ask what to call the owner" in w for w in cfg["warnings"]))

    def test_lone_voice_file_still_names_an_owner_memory_has_met(self):
        """Memory that met its owner but has no readable name line keeps the voice-file name, so
        an upgrade or a restore never renders a known owner as unknown."""
        docs = self.tmp_path / "docs"
        docs.mkdir()
        (docs / "voice-context-mary-jane.md").write_text("# voice\n")
        sanctum = mod.sanctum_dir(self.tmp_path)
        sanctum.mkdir(parents=True)

        # A hand-edited bond: filled in, no `- **Name:**` line.
        (sanctum / "BOND.md").write_text("# Bond — MJ\n\nWe go back years.\n", encoding="utf-8")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertEqual((cfg["values"]["user_name"], cfg["owner_candidate"]), ("Mary Jane", None))
        self.assertIn("voice file", cfg["sources"])

        # A born sanctum that lost BOND.md.
        (sanctum / "BOND.md").unlink()
        self.assertEqual(mod.resolve_config(self.tmp_path)["owner_candidate"], "Mary Jane")
        (sanctum / "memory").mkdir()
        (sanctum / "memory" / ".born").write_text("2026-06-18\n", encoding="utf-8")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertEqual((cfg["values"]["user_name"], cfg["owner_candidate"]), ("Mary Jane", None))

    def test_lone_voice_file_names_the_owner_of_an_old_store(self):
        """A v1 store has no BOND.md; its owner was met long ago, so the conversion keeps the name."""
        docs = self.tmp_path / "docs"
        docs.mkdir()
        (docs / "voice-context-mary-jane.md").write_text("# voice\n")
        legacy = mod.legacy_sanctum_dir(self.tmp_path)
        legacy.mkdir(parents=True)
        (legacy / "index.md").write_text("# v1\n", encoding="utf-8")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertEqual((cfg["values"]["user_name"], cfg["owner_candidate"]), ("Mary Jane", None))

    def test_standalone_config_takes_defaults_without_a_warning(self):
        """No BMad: module defaults, `bmad` false, and no warning about BMad."""
        cfg = mod.resolve_config(self.tmp_path)
        self.assertIs(cfg["bmad"], False)
        self.assertEqual(cfg["values"]["default_mode"], "demo")
        self.assertEqual(cfg["values"]["suno_tier"], "free")
        self.assertFalse(any("BMad" in w or "bmad setup" in w for w in cfg["warnings"]), cfg["warnings"])
        # A `_bmad/` holding only Mac's memory is still standalone.
        mod.sanctum_dir(self.tmp_path).mkdir(parents=True)
        self.assertIs(mod.resolve_config(self.tmp_path)["bmad"], False)

    def test_bmad_without_suno_answers_still_says_so(self):
        """BMad installed but `bmad setup suno` not run: the note BMad users rely on stays."""
        install_resolver(self.tmp_path)
        cfg = mod.resolve_config(self.tmp_path)
        self.assertIs(cfg["bmad"], True)
        self.assertTrue(any("No suno answers" in w for w in cfg["warnings"]), cfg["warnings"])

    def test_broken_config_is_reported_not_called_unset(self):
        (self.tmp_path / "_bmad").mkdir()
        (self.tmp_path / "_bmad" / "config.toml").write_text("[modules.suno\nbad")
        install_resolver(self.tmp_path)
        cfg = mod.resolve_config(self.tmp_path)
        self.assertTrue(any("broken" in w for w in cfg["warnings"]))
        self.assertFalse(any("bmad setup suno` asks" in w for w in cfg["warnings"]))
        self.assertEqual(cfg["values"]["songbook_folder"], "{project-root}/docs/songbook")

    def test_not_yet_known_marker_is_not_a_name(self):
        sanctum = mod.sanctum_dir(self.tmp_path)
        sanctum.mkdir(parents=True)
        (sanctum / "BOND.md").write_text("- **Name:** _(not yet known)_\n")
        self.assertIsNone(mod.resolve_config(self.tmp_path)["values"]["user_name"])

    def test_template_token_in_bond_is_not_a_name(self):
        sanctum = mod.sanctum_dir(self.tmp_path)
        sanctum.mkdir(parents=True)
        (sanctum / "BOND.md").write_text("- **Name:** {user_name}\n")
        cfg = mod.resolve_config(self.tmp_path)
        self.assertIsNone(cfg["values"]["user_name"])
        self.assertTrue(any("user_name" in w for w in cfg["warnings"]))

    # --- roster -------------------------------------------------------------

    def test_capabilities_md_takes_its_alias_line_from_menu_aliases(self):
        """The alias sentence is built from MENU_ALIASES, the alias's one definition."""
        self.assertIn(" FL routes to [RS].\n", mod.generate_capabilities_md())
        with patch.object(mod, "MENU_ALIASES", {"XX": "CS", "YY": "SB"}):
            self.assertIn(" XX routes to [CS]; YY routes to [SB].\n", mod.generate_capabilities_md())
        with patch.object(mod, "MENU_ALIASES", {}):
            self.assertNotIn("routes to", mod.generate_capabilities_md())

    def test_capabilities_md_points_to_the_frontmatter_roster(self):
        """The roster is not copied in, and there is no hand-kept Learned table."""
        text = mod.generate_capabilities_md()
        self.assertNotIn("Create Song", text)
        self.assertNotIn("## Learned", text)
        self.assertNotIn("|", text)
        self.assertIn("`references/capability-authoring.md`", text)

    # --- config defaults ----------------------------------------------------

    def test_config_defaults_are_the_module_questions_defaults(self):
        """CONFIG_DEFAULTS for the suno keys equal bmod-suno's config_questions defaults, so the
        standalone wake and `bmad setup suno` give the same value for an unanswered question."""
        import tomllib

        bmod = SKILL_DIR.parent / "bmod-suno" / "bmod.toml"
        questions = {q["key"]: q.get("default") for q in tomllib.loads(bmod.read_text(encoding="utf-8"))["bmod"]["config_questions"]}
        self.assertEqual(set(questions), set(mod.SUNO_KEYS))
        for key in mod.SUNO_KEYS:
            self.assertEqual(mod.CONFIG_DEFAULTS[key], questions[key], key)

    # --- old stores beside the v7 path --------------------------------------

    def _legacy(self, names):
        legacy = mod.legacy_sanctum_dir(self.tmp_path)
        legacy.mkdir(parents=True)
        for name in names:
            (legacy / name).write_text(name, encoding="utf-8")
        return legacy

    def test_locate_reports_a_partial_legacy_store_instead_of_first_breath(self):
        """One v2 spine file missing: the store is damaged, never 'absent' (a birth beside old memory)."""
        legacy = self._legacy([n for n in mod.V2_SPINE if n != "BOND.md"])
        sanctum, state = mod.locate_sanctum(self.tmp_path)
        self.assertEqual(sanctum, legacy)
        self.assertEqual(state["sidecar_format"], "damaged")
        self.assertEqual(state["missing_spine"], ["BOND.md"])
        self.assertEqual((state["legacy_store"], state["legacy_format"]), (str(legacy), "damaged"))
        self.assertFalse(state["needs_migration"])

    def test_locate_reports_an_unrecognised_legacy_store(self):
        legacy = self._legacy(["patterns.md"])
        sanctum, state = mod.locate_sanctum(self.tmp_path)
        self.assertEqual((sanctum, state["sidecar_format"], state["legacy_format"]), (legacy, "damaged", "damaged"))
        self.assertEqual(state["missing_spine"], mod.V2_SPINE)

    def test_locate_names_the_legacy_store_on_a_v1_or_v2_route(self):
        legacy = self._legacy(["index.md"])
        sanctum, state = mod.locate_sanctum(self.tmp_path)
        self.assertEqual((sanctum, state["sidecar_format"]), (legacy, "v1"))
        self.assertEqual((state["legacy_store"], state["legacy_format"]), (str(legacy), "v1"))

    def test_locate_surfaces_an_unconverted_store_beside_an_unfinished_v7_path(self):
        """A stub at the v7 path must not hide the old store: the state names it."""
        legacy = self._legacy(mod.V2_SPINE)
        v7 = mod.sanctum_dir(self.tmp_path)
        (v7 / "memory" / "work").mkdir(parents=True)
        (v7 / "memory" / "work" / "current.md").write_text("# Current Work\n", encoding="utf-8")
        sanctum, state = mod.locate_sanctum(self.tmp_path)
        self.assertEqual((sanctum, state["sidecar_format"]), (v7, "damaged"))
        self.assertEqual((state["legacy_store"], state["legacy_format"]), (str(legacy), "v2"))
        self.assertEqual(state["missing_spine"], mod.IDENTITY_FILES)

    def test_locate_ignores_the_kept_rollback_beside_a_sanctum_that_was_born(self):
        """A sanctum that was whole once (memory/.born) and lost a file: the old store is the
        owner's kept rollback, already converted, so it is not reported."""
        self._legacy(mod.V2_SPINE)
        v7 = mod.sanctum_dir(self.tmp_path)
        (v7 / "memory").mkdir(parents=True)
        (v7 / "memory" / ".born").write_text("2026-06-18\n", encoding="utf-8")
        for name in mod.IDENTITY_FILES[1:]:
            (v7 / name).write_text(name, encoding="utf-8")
        sanctum, state = mod.locate_sanctum(self.tmp_path)
        self.assertEqual((sanctum, state["sidecar_format"]), (v7, "damaged"))
        self.assertNotIn("legacy_store", state)
        # And a complete v7 sanctum never looks at the legacy path.
        (v7 / mod.IDENTITY_FILES[0]).write_text("x", encoding="utf-8")
        (v7 / "memory" / ".born").unlink()
        self.assertEqual(mod.locate_sanctum(self.tmp_path)[1],
                         {"sidecar_format": "v7", "needs_migration": False, "missing_spine": []})

    def test_locate_with_an_override_never_looks_at_the_legacy_path(self):
        self._legacy(mod.V2_SPINE)
        staging = self.tmp_path / "staging"
        sanctum, state = mod.locate_sanctum(self.tmp_path, str(staging))
        self.assertEqual((sanctum, state["sidecar_format"]), (staging, "absent"))
        self.assertNotIn("legacy_store", state)

    def test_is_legacy_path(self):
        self.assertTrue(mod.is_legacy_path(mod.legacy_sanctum_dir(self.tmp_path)))
        self.assertFalse(mod.is_legacy_path(mod.sanctum_dir(self.tmp_path)))

    # --- files that are not valid UTF-8 -------------------------------------

    def test_non_utf8_sanctum_files_are_read_with_replacement(self):
        sanctum = mod.sanctum_dir(self.tmp_path)
        (sanctum / "memory").mkdir(parents=True)
        (sanctum / "BOND.md").write_bytes(b"# Bond \xff\n\n- **Name:** Robin\n- **Language:** French\n")
        (sanctum / "memory" / "pending.md").write_bytes(b"Raise the \xff playlist.\n")
        (sanctum / "memory" / ".tended").write_bytes(b"2026-10-05\xff\n")
        self.assertEqual(mod.owner_from_bond(sanctum), {"user_name": "Robin", "communication_language": "French"})
        self.assertEqual(mod.pending_text(sanctum), "Raise the \ufffd playlist.")
        self.assertEqual(mod.tending_state(sanctum)["tended"], "2026-10-05")
        self.assertIn("Tended: 2026-10-05", mod.memory_map(sanctum))
        self.assertEqual(mod.resolve_config(self.tmp_path)["values"]["user_name"], "Robin")


if __name__ == "__main__":
    unittest.main()
