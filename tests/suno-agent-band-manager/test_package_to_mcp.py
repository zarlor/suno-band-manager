#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Tests for package_to_mcp.py — a pipeline package as Suno MCP create calls, and the read-back check."""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = SCRIPTS_DIR
SCRIPT = SCRIPTS / "package_to_mcp.py"
sys.path.insert(0, str(SCRIPTS))

import package_to_mcp as mod  # noqa: E402

LYRICS = "[Verse 1]\nSalt on the rail, the ferry lights low\n\n[Final Verse]\nAnd the tide takes the rest\n[End]\n"

PACKAGE = {
    "status": "complete",
    "style_prompt": "Slow harbour rock, 72 BPM, baritone guitar and brushed drums",
    "style_prompt_chars": 60,
    "exclusion_prompt": "screamed vocals, pop punk",
    "model": "v6",
    "vocal_gender": "",
    "v6_options": {"variety": "Exact style", "max_mode": True, "duration": "Auto", "personalize": False},
    "sliders": {"weirdness": 45, "style_influence": 85, "audio_influence": 85, "audio_source": "voice"},
    "title_suggestion": "Ferry Lights",
    "wild_card": {"style_prompt": "Dub-washed harbour blues, tape echo on the snare", "exclusion_prompt": None,
                  "model": "v6", "sliders": "same as primary"},
    "lyrics": LYRICS,
    "title": "Ferry Lights",
    "voice": "Example Voice",
    "voice_id": "voice-123",
    "save_to": "Tidewater Rail",
    "workspace_id": "ws-9",
}


def pkg(**changes):
    out = copy.deepcopy(PACKAGE)
    for key, value in changes.items():
        if value is ...:
            out.pop(key, None)
        else:
            out[key] = value
    return out


def clip_for(args, clip_id="clip-1", duration=177.6, **meta_changes):
    meta = {k: args[k] for k in ("style", "negative_style", "lyrics", "model", "voice_id") if k in args}
    meta["controls"] = dict(args.get("controls", {}))
    if args.get("max_mode"):
        meta["max_mode"] = True
    meta["duration"] = duration
    meta.update(meta_changes)
    return {"id": clip_id, "title": args.get("title"), "status": "complete", "error": None,
            "song_url": f"https://suno.com/song/{clip_id}", "metadata": meta}


class Build(unittest.TestCase):
    def test_primary_and_wild_card_are_separate_creates(self):
        out, code = mod.build_calls(pkg())
        self.assertEqual((code, out["status"]), (0, "ready"))
        self.assertEqual([c["label"] for c in out["calls"]], ["Primary", "Wild card"])
        self.assertEqual(out["songs_total"], 4)
        primary, wild = (c["arguments"] for c in out["calls"])
        self.assertEqual(primary["style"], PACKAGE["style_prompt"])
        self.assertEqual(wild["style"], PACKAGE["wild_card"]["style_prompt"])
        # A wild card with no excludes of its own shares the primary's.
        self.assertEqual(wild["negative_style"], "screamed vocals, pop punk")
        self.assertEqual(wild["controls"], primary["controls"])
        self.assertEqual(out["execution"], "sequential")
        self.assertTrue(any("serially" in n for n in out["notes"]))

    def test_idempotency_keys_generated_unique_and_non_whitespace(self):
        out1, code1 = mod.build_calls(pkg())
        out2, code2 = mod.build_calls(pkg())
        self.assertEqual((code1, code2), (0, 0))
        keys = [c["arguments"]["idempotency_key"] for c in out1["calls"] + out2["calls"]]
        self.assertEqual(len(keys), len(set(keys)))
        for k in keys:
            self.assertTrue(1 <= len(k) <= 255)
            self.assertEqual(k, k.strip())
            self.assertNotRegex(k, r"\s")

    def test_settings_mapping(self):
        args = mod.build_calls(pkg())[0]["calls"][0]["arguments"]
        self.assertEqual(args["controls"], {"weirdness": 0.45, "style_influence": 0.85,
                                            "audio_influence": 0.85, "variety": 0})
        self.assertEqual(args["model"], "v6")
        self.assertIs(args["max_mode"], True)
        self.assertEqual(args["negative_style"], "screamed vocals, pop punk")
        self.assertEqual((args["voice_id"], args["workspace_id"], args["title"]), ("voice-123", "ws-9", "Ferry Lights"))
        self.assertNotIn("duration", args)
        self.assertNotIn("vocal_gender", args)
        for absent in ("persona", "personalize", "description"):
            self.assertNotIn(absent, args)

    def test_lyrics_sent_verbatim_less_the_trailing_newline(self):
        out = mod.build_calls(pkg())[0]
        self.assertEqual(out["calls"][0]["arguments"]["lyrics"], LYRICS.rstrip("\n"))
        self.assertTrue(any("trailing newline" in n for n in out["notes"]))

    def test_cost_is_10_per_create_and_20_with_max_mode(self):
        self.assertEqual(mod.build_calls(pkg())[0]["credits_total"], 40)
        off = pkg(v6_options={"variety": 0, "max_mode": False, "duration": "Auto", "personalize": False})
        out = mod.build_calls(off)[0]
        self.assertEqual(out["credits_total"], 20)
        self.assertIs(out["calls"][0]["arguments"]["max_mode"], False)

    def test_variety_labels_and_integers(self):
        for value, want in (("Off", 0), ("Exact style", 0), ("High", 2), (3, 3), ("4", 4)):
            options = dict(PACKAGE["v6_options"], variety=value)
            self.assertEqual(mod.build_calls(pkg(v6_options=options))[0]["calls"][0]["arguments"]["controls"]["variety"], want)
        with self.assertRaises(mod.BadInput):
            mod.build_calls(pkg(v6_options=dict(PACKAGE["v6_options"], variety="Somewhat")))

    def test_slider_fraction_rejected_as_ambiguous(self):
        with self.assertRaises(mod.BadInput):
            mod.build_calls(pkg(sliders={"weirdness": 0.45}))
        with self.assertRaises(mod.BadInput):
            mod.build_calls(pkg(sliders={"weirdness": 145}))
        self.assertEqual(mod.fraction("weirdness", "45%"), 0.45)
        self.assertEqual(mod.fraction("weirdness", 0), 0.0)

    def test_audio_influence_only_with_a_voice(self):
        out, code = mod.build_calls(pkg(voice=..., voice_id=..., sliders={"weirdness": 45, "audio_influence": 85}))
        self.assertEqual(code, 0)
        self.assertNotIn("audio_influence", out["calls"][0]["arguments"]["controls"])
        self.assertTrue(any("voice_id" in n for n in out["notes"]))

    def test_persona_cannot_be_sent(self):
        out, code = mod.build_calls(pkg(persona="Harbour Persona"))
        self.assertEqual((code, out["status"], out["calls"]), (1, "blocked", []))
        self.assertTrue(any("Persona" in b for b in out["blocked"]))

    def test_personalize_inspo_and_audio_upload_cannot_be_sent(self):
        self.assertEqual(mod.build_calls(pkg(v6_options=dict(PACKAGE["v6_options"], personalize=True)))[1], 1)
        self.assertEqual(mod.build_calls(pkg(inspo=["Playlist A"]))[1], 1)
        self.assertEqual(mod.build_calls(pkg(sliders=dict(PACKAGE["sliders"], audio_source="audio")))[1], 1)

    def test_named_voice_or_folder_without_id_is_missing(self):
        out, code = mod.build_calls(pkg(voice_id=..., workspace_id=...))
        self.assertEqual(code, 1)
        self.assertEqual(out["missing"], ["voice_id", "workspace_id"])

    def test_model_must_be_named(self):
        out, code = mod.build_calls(pkg(model=...))
        self.assertEqual((code, out["missing"]), (1, ["model"]))

    def test_custom_model_replaces_model(self):
        out, code = mod.build_calls(pkg(custom_model_id="cm-7"))
        self.assertEqual(code, 0)
        args = out["calls"][0]["arguments"]
        self.assertEqual(args["custom_model_id"], "cm-7")
        self.assertNotIn("model", args)

    def test_allowed_models(self):
        self.assertEqual(mod.build_calls(pkg(model="v6-wild"), ["v6-mini"])[1], 1)
        self.assertEqual(mod.build_calls(pkg(), ["v6-mini", "v6", "v6-wild"])[1], 0)

    def test_limits_at_and_over(self):
        at = "a" * 1000
        out, code = mod.build_calls(pkg(style_prompt=at))
        self.assertEqual(code, 0)
        out, code = mod.build_calls(pkg(style_prompt=at + "b"))
        self.assertEqual((code, out["status"]), (1, "blocked"))
        self.assertIn({"call": "Primary", "field": "style", "chars": 1001, "limit": 1000, "ok": False}, out["checks"])
        self.assertEqual(mod.build_calls(pkg(exclusion_prompt="x" * 1001))[1], 1)
        self.assertEqual(mod.build_calls(pkg(lyrics="y" * 5001))[1], 1)
        self.assertEqual(mod.build_calls(pkg(title="t" * 257))[1], 1)

    def test_wild_card_over_limit_blocks_the_send(self):
        out, code = mod.build_calls(pkg(wild_card={"style_prompt": "w" * 1001}))
        self.assertEqual(code, 1)
        self.assertTrue(any(b.startswith("Wild card:") for b in out["blocked"]))

    def test_characters_counted_as_a_browser_does(self):
        self.assertEqual(mod.chars("é"), 1)
        self.assertEqual(mod.chars("\U0001F3B8"), 2)

    def test_custom_duration_and_range(self):
        options = dict(PACKAGE["v6_options"], duration="2:45")
        self.assertEqual(mod.build_calls(pkg(v6_options=options))[0]["calls"][0]["arguments"]["duration"], 165)
        options = dict(PACKAGE["v6_options"], duration="0:10")
        self.assertEqual(mod.build_calls(pkg(v6_options=options))[1], 1)

    def test_instrumental_and_free_tier(self):
        out, code = mod.build_calls(pkg(instrumental=True, lyrics=None, sliders=None, v6_options=None,
                                        exclusion_prompt=None, voice=..., voice_id=..., wild_card=None))
        self.assertEqual(code, 0)
        args = out["calls"][0]["arguments"]
        self.assertIs(args["instrumental"], True)
        self.assertNotIn("controls", args)
        self.assertNotIn("negative_style", args)
        self.assertEqual(out["credits_total"], 10)

    def test_auto_lyrics_warns(self):
        out, code = mod.build_calls(pkg(lyrics=None, lyrics_mode="Auto"))
        self.assertEqual(code, 0)
        self.assertTrue(any("untested" in w for w in out["warnings"]))

    def test_missing_style_is_bad_input(self):
        with self.assertRaises(mod.BadInput):
            mod.build_calls(pkg(style_prompt=...))


class Verify(unittest.TestCase):
    def setUp(self):
        self.call = mod.build_calls(pkg())[0]["calls"][0]

    def test_exact_read_back_matches_and_labels_takes(self):
        args = self.call["arguments"]
        out, code = mod.verify(self.call, [clip_for(args, "a1", 177.6), clip_for(args, "a2", 182.0)])
        self.assertEqual((code, out["status"]), (0, "match"))
        self.assertEqual([(t["label"], t["length"]) for t in out["takes"]], [("Primary 1", "2:58"), ("Primary 2", "3:02")])
        self.assertEqual(out["takes"][0]["link"], "https://suno.com/song/a1")
        self.assertEqual(out["not_read_back"], ["workspace_id"])

    def test_max_mode_off_reads_back_absent(self):
        call = mod.build_calls(pkg(v6_options=dict(PACKAGE["v6_options"], max_mode=False)))[0]["calls"][0]
        clip = clip_for(call["arguments"])
        self.assertNotIn("max_mode", clip["metadata"])
        self.assertEqual(mod.verify(call, [clip])[1], 0)

    def test_mismatches_reported_per_field(self):
        args = self.call["arguments"]
        clip = clip_for(args, controls={"weirdness": 0.65, "style_influence": 0.85, "audio_influence": 0.85, "variety": 0},
                        model="v6-mini", style=args["style"] + " ")
        out, code = mod.verify(self.call, [clip])
        self.assertEqual((code, out["status"]), (1, "mismatch"))
        fields = {m["field"]: m for m in out["takes"][0]["mismatches"]}
        self.assertEqual(set(fields), {"controls.weirdness", "model", "style"})
        self.assertEqual(fields["style"]["kind"], "whitespace only")

    def test_missing_max_mode_is_a_mismatch(self):
        clip = clip_for(self.call["arguments"])
        del clip["metadata"]["max_mode"]
        out, code = mod.verify(self.call, [clip])
        self.assertEqual(code, 1)
        self.assertEqual(out["takes"][0]["mismatches"][0]["field"], "max_mode")

    def test_incomplete_clip_is_a_problem(self):
        clip = clip_for(self.call["arguments"])
        clip["status"] = "error"
        self.assertEqual(mod.verify(self.call, [clip])[1], 1)

    def test_clip_list_shapes(self):
        clip = clip_for(self.call["arguments"])
        self.assertEqual(len(mod.clip_list(clip)), 1)
        self.assertEqual(len(mod.clip_list({"clips": [clip, clip]})), 2)
        with self.assertRaises(mod.BadInput):
            mod.clip_list("nope")


class Cli(unittest.TestCase):
    def run_script(self, *args, stdin=None):
        proc = subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True)
        return proc.returncode, json.loads(proc.stdout)

    def test_build_from_stdin_and_verify_from_files(self):
        code, out = self.run_script("build", "-", stdin=json.dumps(PACKAGE))
        self.assertEqual((code, out["status"]), (0, "ready"))
        with tempfile.TemporaryDirectory() as tmp:
            call_path = Path(tmp) / "call.json"
            clips_path = Path(tmp) / "clips.json"
            call = out["calls"][1]
            call_path.write_text(json.dumps(call), encoding="utf-8")
            clips_path.write_text(json.dumps([clip_for(call["arguments"], "w1", 233.96)]), encoding="utf-8")
            code, ver = self.run_script("verify", "--call", str(call_path), "--clips", str(clips_path))
        self.assertEqual((code, ver["takes"][0]["label"], ver["takes"][0]["length"]), (0, "Wild card 1", "3:54"))

    def test_blocked_exits_1_and_bad_input_exits_2(self):
        code, out = self.run_script("build", "-", stdin=json.dumps(pkg(persona="P")))
        self.assertEqual((code, out["status"]), (1, "blocked"))
        code, out = self.run_script("build", "-", stdin="{not json")
        self.assertEqual((code, out["status"]), (2, "error"))
        code, out = self.run_script("build", "-", "--allowed-models", "v6-mini", stdin=json.dumps(PACKAGE))
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
