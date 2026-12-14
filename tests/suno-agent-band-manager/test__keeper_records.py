#!/usr/bin/env python3
"""Tests for _keeper_records.py: recent keepers with no record."""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import datetime as dt
import os
import sys
import tempfile
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

spec = spec_from_file_location("_keeper_records", SCRIPTS_DIR / "_keeper_records.py")
mod = module_from_spec(spec)
spec.loader.exec_module(mod)

TODAY = dt.date(2026, 12, 13)


class KeeperRecordsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sanctum = self.root / "_bmad" / "memory" / "suno-agent-band-manager"
        (self.sanctum / "memory" / "work").mkdir(parents=True)
        self.audio = self.root / "docs" / "audio" / "the-band"
        self.audio.mkdir(parents=True)
        (self.root / "docs" / "songbook" / "the-band").mkdir(parents=True)
        (self.root / "docs" / "band-profiles").mkdir(parents=True)

    def keeper(self, name, day=TODAY):
        path = self.audio / name
        path.write_bytes(b"\0")
        stamp = dt.datetime.combine(day, dt.time(12)).timestamp()
        os.utime(path, (stamp, stamp))
        return path

    def found(self, **kwargs):
        return [item["file"] for item in mod.unrecorded_keepers(self.root, self.sanctum, today=TODAY, **kwargs)]

    def test_unrecorded_recent_keeper_is_flagged(self):
        self.keeper("Harbor Lights.mp3")
        self.assertEqual(self.found(), ["docs/audio/the-band/Harbor Lights.mp3"])

    def test_old_keepers_are_left_alone(self):
        self.keeper("Old Song.mp3", TODAY - dt.timedelta(days=40))
        self.assertEqual(self.found(), [])
        self.assertEqual(self.found(days=60), ["docs/audio/the-band/Old Song.mp3"])

    def test_songbook_entry_slug_records_it(self):
        self.keeper("Paper Moon-Ana.mp3")
        (self.root / "docs" / "songbook" / "the-band" / "paper-moon.md").write_text("x", encoding="utf-8")
        self.assertEqual(self.found(), [])

    def test_file_named_in_decision_log_records_it(self):
        self.keeper("Rollin' Slow, City Fast.mp3")
        (self.root / "docs" / "band-profiles" / "the-band.decision-log.md").write_text(
            "Keeper: `docs/audio/the-band/Rollin’ Slow, City Fast.mp3`\n", encoding="utf-8"
        )
        self.assertEqual(self.found(), [])

    def test_current_bullet_records_it(self):
        self.keeper("Lantern Song.mp3")
        (self.sanctum / "memory" / "work" / "current.md").write_text(
            "## Songs\n- **Lantern Song** (the-band) — keeper picked\n", encoding="utf-8"
        )
        self.assertEqual(self.found(), [])

    def test_dated_log_heading_counts_only_from_the_keeper_day(self):
        self.keeper("Dock Song.mp3", TODAY - dt.timedelta(days=2))
        log = self.root / "docs" / "band-profiles" / "the-band.decision-log.md"
        log.write_text("## 2026-11-01 — Dock Song, first pass\n", encoding="utf-8")
        self.assertEqual(self.found(), ["docs/audio/the-band/Dock Song.mp3"])
        log.write_text("## 2026-12-11 — Dock Song keeper\n", encoding="utf-8")
        self.assertEqual(self.found(), [])

    def test_configured_folders_are_honoured(self):
        self.keeper("Harbor Lights.mp3")
        custom = self.root / "music" / "songs" / "the-band"
        custom.mkdir(parents=True)
        (custom / "harbor-lights.md").write_text("x", encoding="utf-8")
        self.assertEqual(self.found(), ["docs/audio/the-band/Harbor Lights.mp3"])
        self.assertEqual(self.found(songbook_folder="{project-root}/music/songs"), [])

    def test_no_audio_folder_is_empty(self):
        self.assertEqual(mod.unrecorded_keepers(self.root / "nowhere", self.sanctum, today=TODAY), [])

    # --- unmeasured_keepers ---

    def archive(self, name):
        folder = self.root / "docs" / "audio-analysis" / "songs" / "the-band"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("{}", encoding="utf-8")

    def unmeasured(self, **kwargs):
        return [(i["file"], i["missing"]) for i in mod.unmeasured_keepers(self.root, today=TODAY, **kwargs)]

    def test_keeper_without_a_section_map_is_flagged_when_the_tools_are_on(self):
        self.keeper("Rollin' Slow, City Fast.mp3")
        self.archive("rollin-slow-city-fast-summary.json")
        self.assertEqual(self.unmeasured(pytorch_audio_tools="on"),
                         [("docs/audio/the-band/Rollin' Slow, City Fast.mp3", ["section-map"])])
        self.assertEqual(self.unmeasured(pytorch_audio_tools="off"), [])
        self.archive("rollin-slow-city-fast-section-map.json")
        self.assertEqual(self.unmeasured(pytorch_audio_tools="on"), [])

    def test_unmeasured_keeper_lists_everything_missing_and_old_ones_are_left_alone(self):
        self.keeper("Lantern Song-Ana.mp3")
        self.keeper("Dock Song.mp3", TODAY - dt.timedelta(days=40))
        self.assertEqual(self.unmeasured(pytorch_audio_tools=True),
                         [("docs/audio/the-band/Lantern Song-Ana.mp3", ["summary", "section-map"])])


if __name__ == "__main__":
    unittest.main()
