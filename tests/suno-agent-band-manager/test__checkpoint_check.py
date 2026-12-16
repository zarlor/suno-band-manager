#!/usr/bin/env python3
"""Tests for _checkpoint_check.py: current.md bullets the records contradict."""

import sys
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parent))

spec = spec_from_file_location("_checkpoint_check", SCRIPTS_DIR / "_checkpoint_check.py")
mod = module_from_spec(spec)
spec.loader.exec_module(mod)


class CheckpointCheckTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.current = self.root / "_bmad" / "memory" / "suno-agent-band-manager" / "memory" / "work" / "current.md"
        self.current.parent.mkdir(parents=True)
        self.songbook = self.root / "docs" / "songbook"
        self.profiles = self.root / "docs" / "band-profiles"
        self.profiles.mkdir(parents=True)
        self.band("paper-lanterns", "Paper Lanterns")
        self.band("tide-rail", "Tide Rail")

    def band(self, slug, name, songbook_band=None, tracks=()):
        (self.profiles / f"{slug}.yaml").write_text(f'name: "{name}"\n', encoding="utf-8")
        (self.songbook / slug).mkdir(parents=True, exist_ok=True)
        lines = [f'album: "{name}"']
        if songbook_band:
            lines.append(f'songbook_band: "{songbook_band}"')
        lines.append("tracks:")
        lines += [f'  - name: "{t}"' for t in tracks] or ["  []"]
        if not tracks:
            lines[-2:] = ["tracks: []"]
        (self.root / "docs" / f"{slug}-playlist.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def entry(self, band, slug, title, status):
        (self.songbook / band / f"{slug}.md").write_text(
            f'---\ntitle: "{title}"\nstatus: {status}\n---\n\nbody\n', encoding="utf-8"
        )

    def run_check(self, bullets):
        self.current.write_text("# Current Work\n\n" + bullets, encoding="utf-8")
        return mod.check(self.root, self.current, self.songbook, self.profiles)

    def test_not_published_bullet_for_published_song_is_stale(self):
        self.entry("paper-lanterns", "harbor-lights", "Harbor Lights", "published")
        result = self.run_check("- **Harbor Lights** (Paper Lanterns) — KEEPER, NOT published.\n")
        self.assertEqual([f["bullet"] for f in result["stale"]], ["Harbor Lights"])
        self.assertEqual(result["stale"][0]["band"], "paper-lanterns")
        self.assertEqual(result["check_suno"], [])

    def test_published_bullet_for_unpublished_entry_is_stale(self):
        self.entry("paper-lanterns", "harbor-lights", "Harbor Lights", "draft")
        result = self.run_check("- **Harbor Lights** (Paper Lanterns) — PUBLISHED 2026-12-01.\n")
        self.assertEqual([f["claim"] for f in result["stale"]], ["published"])

    def test_agreeing_bullet_is_not_reported(self):
        self.entry("paper-lanterns", "harbor-lights", "Harbor Lights", "draft")
        result = self.run_check("- **Harbor Lights** (Paper Lanterns) — keeper, owner undecided.\n")
        self.assertEqual(result, {"stale": [], "check_suno": []})

    def test_band_hint_picks_the_right_entry(self):
        self.entry("paper-lanterns", "harbor-lights", "Harbor Lights", "published")
        self.entry("tide-rail", "harbor-lights", "Harbor Lights", "draft")
        result = self.run_check("- **Harbor Lights** (Tide Rail) — NOT published.\n")
        self.assertEqual(result, {"stale": [], "check_suno": []})

    def test_songbook_band_from_playlist_and_placement_count(self):
        self.band("tide-rail-live", "Tide Rail - Live", songbook_band="tide-rail", tracks=["Low Water"])
        result = self.run_check("- **Low Water** (Tide Rail, Live) — keeper, NOT published.\n")
        self.assertEqual(result["stale"][0]["in_playlist"], ["tide-rail-live"])
        self.entry("tide-rail", "low-water", "Low Water", "published")
        result = self.run_check("- **Low Water** (Tide Rail, Live) — keeper, NOT published.\n")
        self.assertEqual(result["stale"][0]["songbook"][0]["path"], "docs/songbook/tide-rail/low-water.md")

    def test_title_qualifier_is_dropped(self):
        self.entry("paper-lanterns", "harbor-lights", "Harbor Lights", "published")
        result = self.run_check("- **Harbor Lights (redo)** (Paper Lanterns) — still private.\n")
        self.assertEqual([f["bullet"] for f in result["stale"]], ["Harbor Lights (redo)"])

    def test_unsettled_claim_goes_to_suno_with_its_ids(self):
        result = self.run_check(
            "- **New Song** (Paper Lanterns) — take 0b3001a3-cd4e-4933-bdbb-946806c1e918 kept, NOT published.\n"
        )
        self.assertEqual(result["stale"], [])
        self.assertEqual(result["check_suno"][0]["suno_ids"], ["0b3001a3-cd4e-4933-bdbb-946806c1e918"])

    def test_threads_without_a_publish_claim_or_entry_are_ignored(self):
        result = self.run_check(
            "- **Module** v9.9.9 released.\n- **Campaign** — PUBLISHED with the playlist.\n"
        )
        self.assertEqual(result, {"stale": [], "check_suno": []})

    def test_continuation_lines_belong_to_their_bullet(self):
        self.entry("paper-lanterns", "harbor-lights", "Harbor Lights", "published")
        result = self.run_check("- **Harbor Lights** (Paper Lanterns) — keeper,\n  NOT published.\n")
        self.assertEqual(len(result["stale"]), 1)

    def test_missing_current_md_reports_nothing(self):
        self.assertEqual(
            mod.check(self.root, self.current, self.songbook, self.profiles), {"stale": [], "check_suno": []}
        )

    def test_project_root_placeholder_in_folder_answers(self):
        self.assertEqual(mod._folder("{project-root}/docs/songbook", "x", self.root), self.root / "docs" / "songbook")


if __name__ == "__main__":
    unittest.main()
