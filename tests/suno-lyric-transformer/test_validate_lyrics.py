#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tests for validate_lyrics.py"""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-lyric-transformer" / "scripts"  # the scripts under test
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = str(SCRIPTS_DIR / "validate_lyrics.py")


def run_script(*args):
    """Run the script and return parsed JSON output."""
    result = subprocess.run(
        [sys.executable, SCRIPT, *args],
        capture_output=True, text=True
    )
    return json.loads(result.stdout) if result.stdout else None, result.returncode


class TestValidateLyrics(unittest.TestCase):
    def test_valid_structured_lyrics(self):
        lyrics = (
            "[Verse 1]\n"
            "Walking through the morning light\n"
            "Counting shadows on the wall\n"
            "\n"
            "[Chorus]\n"
            "Come undone, come undone\n"
            "Let the weight fall where it may\n"
            "\n"
            "[Verse 2]\n"
            "Fingerprints on frosted glass\n"
            "Letters folded into cranes\n"
            "\n"
            "[Chorus]\n"
            "Come undone, come undone\n"
            "Let the weight fall where it may\n"
        )
        report, code = run_script("--text", lyrics + "\n[End]")
        self.assertIsNotNone(report)
        self.assertEqual((report["status"], code), ("pass", 0))
        self.assertEqual(report["script"], "validate-lyrics")
        self.assertEqual(report["metrics"]["section_count"], 4)
        self.assertIn("Verse 1", report["metrics"]["sections"])
        self.assertIn("Chorus", report["metrics"]["sections"])

    def test_no_section_tags(self):
        lyrics = "Just some raw text\nWith no structure at all\nThree lines of poetry"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        issues = [f["issue"] for f in report["findings"]]
        self.assertTrue(any("No section metatags" in i for i in issues))

    def test_style_cue_contamination(self):
        lyrics = "[Verse 1]\nThe punchy drums echo through my mind\n"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        # A high finding with no critical one is `warning`, and a gate short of pass exits 1.
        self.assertEqual((report["status"], code), ("warning", 1))
        issues = [f["issue"] for f in report["findings"]]
        self.assertTrue(any("style cue" in i.lower() for i in issues))

    def test_asterisk_detection(self):
        lyrics = "[Verse 1]\n*This line has asterisks*\n"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        issues = [f["issue"] for f in report["findings"]]
        self.assertTrue(any("Asterisk" in i for i in issues))

    def test_empty_lyrics(self):
        report, code = run_script("--text", "")
        self.assertIsNotNone(report)
        self.assertEqual(report["status"], "fail")
        self.assertEqual(code, 1)
        self.assertTrue(any(f["severity"] == "critical" for f in report["findings"]))

    def test_unrecognized_metatag(self):
        lyrics = "[Verse 1]\nSome line\n\n[Banana]\nAnother line\n"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        issues = [f["issue"] for f in report["findings"]]
        self.assertTrue(any("Unrecognized metatag" in i for i in issues))

    def test_valid_descriptor_metatags(self):
        lyrics = (
            "[Mood: haunting]\n\n"
            "[Verse 1]\n"
            "Walking through the fog\n"
            "Counting all the windows\n"
        )
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        # Descriptor metatags should not be flagged as unrecognized
        issues = [f["issue"] for f in report["findings"]]
        self.assertFalse(any("Mood" in i and "Unrecognized" in i for i in issues))

    def test_empty_section(self):
        lyrics = "[Verse 1]\n\n[Chorus]\nSome chorus line\n"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        issues = [f["issue"] for f in report["findings"]]
        self.assertTrue(any("Empty section" in i for i in issues))

    def test_instrumental_sections_are_not_flagged_empty(self):
        lyrics = "[Intro - acoustic guitar, instrumental]\n\n[Verse 1]\nline one\n\n[Guitar Solo]\n\n[Chorus]\n\n[Outro]\n\n[End]\n"
        report, code = run_script("--text", lyrics)
        empty = [f["issue"] for f in report["findings"] if "Empty section" in f["issue"]]
        self.assertEqual(empty, ["Empty section [Chorus] at line 8."])

    def test_repeat_shorthand_flagged(self):
        for lyrics in ("[Verse]\nline one\n(repeat chorus)\n[End]",
                       "[Verse]\nline one\n[Chorus x2]\n[End]",
                       "[Verse]\nline one\nRepeat chorus\n[End]",
                       "[Verse]\nline one\n(Repeat)\n[End]"):
            report, _ = run_script("--text", lyrics)
            issues = [f["issue"] for f in report["findings"]]
            self.assertTrue(any("Repeat shorthand" in i for i in issues), lyrics)

    def test_repeat_as_a_lyric_not_flagged(self):
        lyrics = "[Verse]\nI repeat the words you said\n(repeat after me)\n[Chorus]\nsing it\n[End]"
        report, _ = run_script("--text", lyrics)
        issues = [f["issue"] for f in report["findings"]]
        self.assertFalse(any("Repeat shorthand" in i for i in issues))

    def test_report_structure(self):
        lyrics = "[Verse 1]\nA simple test line here\n"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        self.assertIn("script", report)
        self.assertIn("version", report)
        self.assertIn("timestamp", report)
        self.assertIn("status", report)
        self.assertIn("metrics", report)
        self.assertIn("findings", report)
        self.assertIn("summary", report)

    def test_help_flag(self):
        result = subprocess.run(
            [sys.executable, SCRIPT, "--help"],
            capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("validate", result.stdout.lower())

    def test_character_count_error(self):
        """Lyrics exceeding 5000 chars (hard limit) should produce high severity finding."""
        # Build lyrics over 5000 characters (hard limit for v4.5+/v5/v5.5)
        line = "This is a long line of lyrics for testing character count limits yeah\n"
        lyrics = "[Verse 1]\n" + line * 80  # well over 5000 chars
        self.assertGreater(len(lyrics), 5000)
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        issues = [f for f in report["findings"] if "character count" in f["issue"].lower()]
        self.assertGreaterEqual(len(issues), 1)
        self.assertTrue(any(f["severity"] == "high" for f in issues))

    def test_character_count_warning(self):
        """Lyrics between 3000 and 5000 chars should produce medium severity finding (quality degrades)."""
        # Build lyrics between 3000 and 5000 characters (quality budget exceeded)
        line = "This is a medium line of lyrics for testing\n"
        base = "[Verse 1]\n"
        # Each line is 45 chars. Need total between 3000 and 5000.
        count = 72  # 10 + 72*45 = 3250
        lyrics = base + line * count
        total = len(lyrics)
        self.assertTrue(3000 < total < 5000, f"Got {total} chars")
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        issues = [f for f in report["findings"] if "character count" in f["issue"].lower()]
        self.assertGreaterEqual(len(issues), 1)
        self.assertTrue(any(f["severity"] == "medium" for f in issues))

    def test_character_count_in_metrics(self):
        """Report metrics should include character_count."""
        lyrics = "[Verse 1]\nHello world\n"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        self.assertIn("character_count", report["metrics"])
        self.assertEqual(report["metrics"]["character_count"], len(lyrics) - 1)  # closing newline not counted

    def test_lyric_vs_metatag_character_split(self):
        """Metrics expose the lyrics-vs-metatags char split so the LLM doesn't count by hand."""
        lyrics = "[Verse 1]\nHello world\n\n[Chorus]\nSing it\n"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        m = report["metrics"]
        self.assertIn("lyric_character_count", m)
        self.assertIn("metatag_character_count", m)
        # Tag lines: "[Verse 1]" (9) + "[Chorus]" (8) = 17 chars of metatags.
        self.assertEqual(m["metatag_character_count"], len("[Verse 1]") + len("[Chorus]"))
        # The split must reconstruct the total exactly.
        self.assertEqual(m["lyric_character_count"] + m["metatag_character_count"], m["character_count"])

    def test_punctuation_density_detection(self):
        """Lines with heavy punctuation should trigger a rhythm finding."""
        lyrics = "[Verse 1]\nwell, - ; : ... yes\n"
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        issues = [f for f in report["findings"] if "punctuation" in f["issue"].lower()]
        self.assertGreaterEqual(len(issues), 1)
        self.assertEqual(issues[0]["severity"], "low")
        self.assertEqual(issues[0]["category"], "rhythm")

    def test_clean_lyrics_normal_punctuation_passes(self):
        """Clean lyrics with normal punctuation should pass without punctuation findings."""
        lyrics = (
            "[Verse 1]\n"
            "Walking through the morning light\n"
            "Counting shadows on the wall\n"
            "\n"
            "[Chorus]\n"
            "Come undone, come undone\n"
            "Let the weight fall where it may\n"
            "\n"
            "[Verse 2]\n"
            "Fingerprints on frosted glass\n"
            "Letters folded into cranes\n"
            "\n"
            "[Chorus]\n"
            "Come undone, come undone\n"
            "Let the weight fall where it may\n"
        )
        report, code = run_script("--text", lyrics)
        self.assertIsNotNone(report)
        punct_issues = [f for f in report["findings"] if "punctuation" in f["issue"].lower()]
        self.assertEqual(len(punct_issues), 0)

    def test_new_section_tags_recognized(self):
        """New section tags like Guitar Solo, Instrumental, etc. should not be flagged."""
        new_tags = [
            "Guitar Solo", "Piano Solo", "Sax Solo", "Saxophone Solo",
            "Drum Solo", "Bass Solo", "Solo", "Instrumental", "Interlude",
            "Build", "Build-Up", "Buildup", "Drop", "Hook", "Refrain",
            "Post-Chorus", "End", "Fade Out", "Fade In", "Break",
            "Instrumental Break", "Reprise", "Coda", "Reprise: quieter",
            "Synth Solo", "Violin Solo", "Fiddle Solo", "Slide Guitar Solo",
            # Tags the metatag catalog rates reliable
            "Instrumental Intro", "Drum Break", "Percussion Break", "Big Finish",
            "Chorus x2", "Bass Drop", "Strings Rise",
        ]
        for tag in new_tags:
            with self.subTest(tag=tag):
                lyrics = f"[Verse 1]\nSome line one\nSome line two\n\n[{tag}]\nContent here\n"
                report, code = run_script("--text", lyrics)
                self.assertIsNotNone(report, f"No report for [{tag}]")
                unrecognized = [f for f in report["findings"]
                               if "Unrecognized" in f.get("issue", "") and tag in f.get("issue", "")]
                self.assertEqual(len(unrecognized), 0, f"[{tag}] was flagged as unrecognized")
                if tag != "End":  # recognized, but the stop marker is not a section
                    self.assertIn(tag, report["metrics"]["sections"])

    def test_standalone_and_delivery_tags_recognized_without_opening_a_section(self):
        """Mood, energy, rhythm, transition and delivery tags pass and stay inside their section."""
        tags = [
            "Haunting", "High Energy", "Half-Time", "Four on the Floor",
            "Whispered", "Spoken Word", "Raspy", "Belted", "Choir", "Whispered, vulnerable",
            "Unresolved tension", "Silence", "Soft End", "Piano", "Lo-fi",
            "Atmosphere: Dreamy", "Vocal Arrangement: lead with group responses",
        ]
        for tag in tags:
            with self.subTest(tag=tag):
                lyrics = f"[Verse 1]\nSome line one\n[{tag}]\nSome line two\n"
                report, _ = run_script("--text", lyrics)
                self.assertFalse(issues(report, "Unrecognized"))
                self.assertEqual(report["metrics"]["sections"], ["Verse 1"])

    def test_tags_the_catalog_rates_unreliable_stay_flagged(self):
        for tag in ["Heavy", "Loud", "Soft", "Quiet", "Stop", "hard cut", "Duet",
                    "No AutoTune", "Falsetto", "The Questions"]:
            with self.subTest(tag=tag):
                report, _ = run_script("--text", f"[Verse 1]\nSome line one\n\n[{tag}]\nSome line two\n")
                found = issues(report, f"Unrecognized metatag [{tag}]")
                self.assertEqual([f["severity"] for f in found], ["low"])
                self.assertEqual(report["metrics"]["sections"], ["Verse 1"])

    def test_vocal_cues_recognized(self):
        """Vocal delivery cues like [Harmonized] should not be flagged as unrecognized."""
        cues = ["Harmonized", "Hummed", "Humming", "Whistled", "Whistling",
                "Crooning", "Scat", "Call and Response"]
        for cue in cues:
            with self.subTest(cue=cue):
                lyrics = f"[Verse 1]\nSome line here\n[{cue}]\nMore content\n"
                report, code = run_script("--text", lyrics)
                self.assertIsNotNone(report, f"No report for [{cue}]")
                unrecognized = [f for f in report["findings"]
                               if "Unrecognized" in f.get("issue", "") and cue in f.get("issue", "")]
                self.assertEqual(len(unrecognized), 0, f"[{cue}] was flagged as unrecognized")
                # A cue is not a section: the line after it stays in the verse.
                self.assertEqual(report["metrics"]["sections"], ["Verse 1"])
                self.assertFalse(issues(report, "No blank line before"))


BODY = "[Verse 1]\nWalking through the morning light\nCounting shadows on the wall\n"


def issues(report, needle):
    return [f for f in report["findings"] if needle in f["issue"]]


class TestEndPlacement(unittest.TestCase):
    def test_end_last_line_is_clean(self):
        report, _ = run_script("--text", BODY + "\n[End]")
        self.assertFalse(issues(report, "[End]"))
        self.assertNotIn("End", report["metrics"]["sections"])

    def test_single_terminal_newline_after_end_is_fine(self):
        report, _ = run_script("--text", BODY + "\n[End]\n")
        self.assertFalse(issues(report, "after [End]"))

    def test_missing_end_flagged_low(self):
        report, _ = run_script("--text", BODY)
        found = issues(report, "No [End] tag")
        self.assertTrue(found)
        self.assertEqual(found[0]["severity"], "low")

    def test_text_after_end_flagged(self):
        report, _ = run_script("--text", BODY + "\n[End]\nOne more line")
        found = issues(report, "Text follows the final [End]")
        self.assertTrue(found)
        self.assertEqual(found[0]["severity"], "medium")

    def test_blank_line_after_end_flagged(self):
        report, _ = run_script("--text", BODY + "\n[End]\n\n")
        self.assertTrue(issues(report, "after [End]"))

    def test_trailing_spaces_on_end_line_flagged(self):
        report, _ = run_script("--text", BODY + "\n[End]   ")
        self.assertTrue(issues(report, "after [End]"))

    def test_end_not_counted_as_empty_section(self):
        report, _ = run_script("--text", BODY + "\n[End]")
        self.assertFalse(issues(report, "Empty section [End]"))

    def test_second_end_flags_the_earlier_one(self):
        report, _ = run_script("--text", BODY + "\n[End]\n\n[Verse 2]\nmore\n\n[End]")
        found = issues(report, "is not the last line")
        self.assertEqual([(f["severity"], f["location"]) for f in found], [("medium", {"line": 5})])
        self.assertFalse(issues(report, "Text follows the final [End]"))


class TestNarrativeLabels(unittest.TestCase):
    def test_em_dash_caps_label_flagged(self):
        report, _ = run_script("--text", "[Verse 1 — THE ROOM]\nline one\nline two\n\n[End]")
        found = issues(report, "Narrative section label")
        self.assertTrue(found)
        self.assertEqual(found[0]["severity"], "medium")
        self.assertIn("Verse 1 — THE ROOM", report["metrics"]["sections"])

    def test_en_dash_title_case_label_flagged(self):
        report, _ = run_script("--text", "[Breakdown – The Turn]\nline one\n\n[End]")
        self.assertTrue(issues(report, "Narrative section label"))

    def test_colon_caps_label_flagged(self):
        report, _ = run_script("--text", "[Verse 1: THE ROOM]\nline one\n\n[End]")
        self.assertTrue(issues(report, "Narrative section label"))

    def test_lowercase_colon_direction_passes(self):
        report, _ = run_script("--text", "[Verse 1: hushed, tense]\nline one\n\n[End]")
        self.assertFalse(issues(report, "Narrative section label"))
        self.assertFalse(issues(report, "Unrecognized metatag"))
        self.assertEqual(report["metrics"]["section_count"], 1)

    def test_pipe_and_hyphen_cues_are_sections(self):
        lyrics = "[Verse | whispered]\nline one\n\n[Chorus 1 - riff continues under vocal]\nline two\n\n[End]"
        report, _ = run_script("--text", lyrics)
        self.assertEqual(report["metrics"]["section_count"], 2)
        self.assertFalse(issues(report, "Unrecognized metatag"))
        self.assertFalse(issues(report, "Narrative section label"))


class TestTagFormatting(unittest.TestCase):
    def test_two_tags_on_one_line_flagged_and_both_read(self):
        report, _ = run_script("--text", "[Verse 1] [Banana]\nline one\nline two\n\n[End]")
        found = issues(report, "Several tags on line 1")
        self.assertEqual([f["severity"] for f in found], ["medium"])
        self.assertEqual(report["metrics"]["sections"], ["Verse 1"])
        self.assertEqual(report["metrics"]["lyric_lines"], 2)
        self.assertTrue(issues(report, "Unrecognized metatag [Banana]"))

    def test_unclosed_tag_is_high(self):
        report, code = run_script("--text", BODY + "\n[Chorus\nCome undone\n\n[End]")
        found = issues(report, "Unclosed tag at line 5")
        self.assertEqual([f["severity"] for f in found], ["high"])
        self.assertEqual((report["status"], code), ("warning", 1))
        self.assertEqual(report["metrics"]["sections"], ["Verse 1"])

    def test_lyric_lines_before_the_first_tag_flagged_once(self):
        report, _ = run_script("--text", "Salt on the Sill\nby someone\n\n" + BODY + "\n[End]")
        found = issues(report, "before the first section tag")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["severity"], "medium")
        self.assertEqual(found[0]["location"], {"line": 1})
        self.assertIn("2 lyric line(s)", found[0]["issue"])

    def test_no_orphan_finding_when_lyrics_start_under_a_tag(self):
        report, _ = run_script("--text", "[Mood: dark]\n\n" + BODY + "\n[End]")
        self.assertFalse(issues(report, "before the first section tag"))

    def test_untagged_text_gets_the_no_sections_finding_only(self):
        report, _ = run_script("--text", "Just some raw text\nWith no structure at all")
        self.assertTrue(issues(report, "No section metatags"))
        self.assertFalse(issues(report, "before the first section tag"))

    def test_blank_line_before_section_tag(self):
        report, _ = run_script("--text", "[Verse 1]\nline one\n[Chorus]\nline two\n\n[End]")
        found = issues(report, "No blank line before section tag [Chorus]")
        self.assertEqual([f["severity"] for f in found], ["medium"])
        self.assertEqual(found[0]["location"], {"line": 3})

    def test_descriptor_directly_above_a_section_tag_is_fine(self):
        report, _ = run_script("--text", "[Verse 1]\nline one\n\n[Energy: building]\n[Chorus]\nline two\n\n[End]")
        self.assertFalse(issues(report, "No blank line before"))


class TestLengthFindings(unittest.TestCase):
    @staticmethod
    def song(lyric_lines: int) -> str:
        return "[Verse 1]\n" + "\n".join(f"line {i}" for i in range(lyric_lines)) + "\n\n[End]"

    def test_short_lyrics_boundary(self):
        seven, _ = run_script("--text", self.song(7))
        eight, _ = run_script("--text", self.song(8))
        self.assertEqual([f["severity"] for f in issues(seven, "Very short lyrics (7 lines)")], ["low"])
        self.assertFalse(issues(eight, "Very short lyrics"))

    def test_long_lyrics_boundary(self):
        eighty, _ = run_script("--text", self.song(80))
        eighty_one, _ = run_script("--text", self.song(81))
        self.assertFalse(issues(eighty, "Very long lyrics"))
        self.assertEqual([f["severity"] for f in issues(eighty_one, "Very long lyrics (81 lines)")], ["medium"])

    def test_hard_limit_boundary(self):
        at_limit = "[Verse 1]\n" + "x" * 4990
        self.assertEqual(len(at_limit), 5000)
        report, _ = run_script("--text", at_limit)
        self.assertFalse([f for f in issues(report, "character count") if f["severity"] == "high"])
        self.assertEqual(report["metrics"]["character_count"], 5000)
        over, code = run_script("--text", at_limit + "x")
        found = [f for f in issues(over, "character count") if f["severity"] == "high"]
        self.assertEqual(len(found), 1)
        self.assertIn("(5001)", found[0]["issue"])
        self.assertEqual(code, 1)

    def test_closing_newline_does_not_count_toward_the_limit(self):
        report, _ = run_script("--text", "[Verse 1]\n" + "x" * 4990 + "\n")
        self.assertFalse([f for f in issues(report, "character count") if f["severity"] == "high"])

    def test_quality_budget_boundary(self):
        at_budget, _ = run_script("--text", "[Verse 1]\n" + "x" * 2990)
        over, _ = run_script("--text", "[Verse 1]\n" + "x" * 2991)
        self.assertFalse(issues(at_budget, "character count"))
        self.assertEqual([f["severity"] for f in issues(over, "character count")], ["medium"])


class TestExitCodes(unittest.TestCase):
    def test_missing_file_exits_2(self):
        report, code = run_script("/nonexistent/lyrics.txt")
        self.assertIsNone(report)
        self.assertEqual(code, 2)

    def test_no_input_exits_2(self):
        result = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)

    def test_medium_and_low_findings_still_pass(self):
        report, code = run_script("--text", "[Verse 1]\nline one\n[Chorus]\nline two")
        self.assertTrue(report["summary"]["medium"])
        self.assertEqual((report["status"], code), ("pass", 0))


class TestOutroAdvisory(unittest.TestCase):
    def test_bare_outro_flagged_low(self):
        lyrics = BODY + "\n[Outro]\nLast fading line\n\n[End]"
        report, code = run_script("--text", lyrics)
        found = issues(report, "Outro section [Outro]")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["severity"], "low")
        self.assertEqual(found[0]["category"], "structure")
        self.assertIn("[Final Verse]", found[0]["fix"])
        self.assertEqual((report["status"], code), ("pass", 0))

    def test_parameterized_and_instrumental_outro_flagged_low(self):
        for tag in ("Outro: stripped back, final chord rings out",
                    "Outro - one sustained Eb major chord",
                    "Instrumental Outro"):
            with self.subTest(tag=tag):
                report, code = run_script("--text", BODY + f"\n[{tag}]\n\n[End]")
                found = issues(report, f"Outro section [{tag}]")
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0]["severity"], "low")
                self.assertEqual((report["status"], code), ("pass", 0))

    def test_final_verse_with_end_not_flagged(self):
        lyrics = (
            "[Verse 1]\nWalking through the morning light\nCounting shadows on the wall\n\n"
            "[Final Verse]\nHold the breath until it settles\nLet the final chord hang bare\n\n"
            "[End]"
        )
        report, code = run_script("--text", lyrics)
        self.assertFalse(issues(report, "Outro section"))
        self.assertEqual((report["status"], code), ("pass", 0))


class TestFailFastBandProfilePath(unittest.TestCase):
    def test_missing_profile_exits_2_and_lists_yaml_candidates(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "paper-lanterns-redux.yaml").write_text("name: Paper Lanterns Redux\n")
            bad = p / "paper-lanterns.md"
            result = subprocess.run(
                [sys.executable, SCRIPT, "--text", BODY + "\n[End]", "--profile", str(bad)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("band profile not found", result.stderr)
            self.assertIn("paper-lanterns-redux.yaml", result.stderr)

    def test_valid_profile_passes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "band.yaml"
            good.write_text("name: Band\n")
            report, code = run_script("--text", BODY + "\n[End]", "--profile", str(good))
            self.assertEqual((report["status"], code), ("pass", 0))


if __name__ == "__main__":
    unittest.main()
