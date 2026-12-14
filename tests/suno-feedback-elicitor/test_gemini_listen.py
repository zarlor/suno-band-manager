#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tests for gemini_listen.py (model-agnostic DSP-anchored Gemini audio listener).

All tests run 100% offline with mocked `agy` subprocesses and mocked Gemini REST
HTTP calls — zero network traffic, zero API keys, zero subscription tokens spent.
"""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-feedback-elicitor" / "scripts"  # the scripts under test
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = SCRIPTS_DIR / "gemini_listen.py"
spec = importlib.util.spec_from_file_location("gemini_listen", SCRIPT)
gl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gl)


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _make_sample_project(root: Path) -> Path:
    """Create a temp project with `_bmad/`, a dummy MP3, and all four local DSP archives."""
    (root / "_bmad").mkdir(parents=True, exist_ok=True)
    audio = root / "docs" / "audio" / "test-band" / "Demo Track.mp3"
    audio.parent.mkdir(parents=True, exist_ok=True)
    audio.write_bytes(b"ID3" + b"\x00" * 128)

    archive_dir = root / "docs" / "audio-analysis" / "songs" / "test-band"
    _write_json(
        archive_dir / "demo-track-summary.json",
        {
            "script": "analyze-audio",
            "status": "pass",
            "metrics": {
                "tracks": [
                    {
                        "file": "Demo Track.mp3",
                        "duration": "3:27",
                        "bpm": 130.4,
                        "tempo_source": "beat-this",
                        "bpm_librosa": 129.2,
                        "bpm_librosa_slow_prior": 66.3,
                        "librosa_prior_relation": "double",
                        "tempo_relation": "agree",
                        "key": "F major",
                        "key_confidence": 0.832,
                        "loudness": {
                            "integrated_lufs": -15.32,
                            "lra_lu": 5.01,
                            "build_lu": 2.56,
                            "entry_lufs": -18.18,
                            "exit_lufs": -15.85,
                        },
                    }
                ]
            },
        },
    )
    _write_json(
        archive_dir / "demo-track-beat-grid.json",
        {
            "script": "beat-grid",
            "status": "pass",
            "metrics": {
                "tracks": [
                    {
                        "file": "Demo Track.mp3",
                        "duration_s": 207.6,
                        "bpm": 130.4,
                        "beats_per_bar": 4,
                        "entry_bpm": 130.4,
                        "exit_bpm": 125.0,
                    }
                ]
            },
        },
    )
    _write_json(
        archive_dir / "demo-track-vocal-placement.json",
        {
            "script": "vocal-placement",
            "status": "pass",
            "metrics": {
                "tracks": [
                    {
                        "file": "Demo Track.mp3",
                        "duration_s": 207.6,
                        "vocals_lufs": -20.84,
                        "band_lufs": -16.33,
                        "vocal_minus_band_lu": -4.51,
                        "vocal_drift_lu": 0.02,
                        "vocal_present_thirds": [True, True, True],
                    }
                ]
            },
        },
    )
    _write_json(
        archive_dir / "demo-track-section-map.json",
        {
            "script": "section-map",
            "status": "pass",
            "metrics": {
                "file": "Demo Track.mp3",
                "duration_s": 207.6,
                "overall_bpm": 130.4,
                "sections": [
                    {
                        "name": "Intro",
                        "start_s": 0.0,
                        "end_s": 18.0,
                        "status": "instrumental (inferred)",
                        "mix_lufs": -18.5,
                        "step_lu": None,
                        "vocal_minus_band_lu": None,
                        "bpm": 130.4,
                        "feel": None,
                        "key": "F major",
                    },
                    {
                        "name": "Verse 1",
                        "start_s": 18.0,
                        "end_s": 62.0,
                        "status": "sung",
                        "mix_lufs": -15.2,
                        "step_lu": 3.3,
                        "vocal_minus_band_lu": -4.1,
                        "bpm": 130.4,
                        "feel": "halftime",
                        "key": "F major",
                    },
                ],
            },
        },
    )
    return audio


SAMPLE_MD_RESPONSE = """## Sonic Profile
- **Intro (first 15 seconds):** Fuzz bass and clean guitar arpeggio.
- **Overall Genre Feel:** Early-70s proto-metal doom.
- **Other Instruments:** No brass or keys.

## Dynamic Arc & Ending
- [0:00-0:18] — Sparse intro.
- **Ending / Final 15 seconds:** Surprise heavy three-chord slam.

## Notable Moments & Ear-Catch Anomalies
- [1:17] — Spelled-out hook mangles the letter N.
"""


class AnchorAndPromptTests(unittest.TestCase):
    def test_load_local_anchors_merges_all_four_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = _make_sample_project(root)
            anchors, sources = gl.load_local_anchors(audio, str(root))

            self.assertEqual(sources, ["summary", "beat_grid", "vocal_placement", "section_map"])
            self.assertEqual(anchors["duration"], "3:27")
            self.assertEqual(anchors["duration_s"], 207.6)
            self.assertEqual(anchors["bpm"], 130.4)
            self.assertEqual(anchors["key"], "F major")
            self.assertAlmostEqual(anchors["vocal_minus_band_lu"], -4.51)
            self.assertEqual(len(anchors["sections"]), 2)

            block = gl.format_anchor_block(anchors)
            self.assertIn("Exact Duration: 3:27 (207.6 s)", block)
            self.assertIn("Measured BPM: 130.4", block)
            self.assertIn("halftime candidate ~66.3 BPM", block)
            self.assertIn("Measured Key & Mode: F major (confidence 0.832)", block)
            self.assertIn("-15.32 LUFS", block)
            self.assertIn("vocals vs. band -4.51 LU", block)
            self.assertIn("[0:18–1:02] Verse 1", block)

    def test_extract_package_context_skips_wild_card_and_grabs_primary(self):
        with tempfile.TemporaryDirectory() as td:
            pkg = Path(td) / "workshop-song.md"
            pkg.write_text(
                "# Song\n\n"
                "### Wild Card (v6)\n```\nWild card style\n```\n\n"
                "### Style Prompt (120 chars)\n```\nDoom metal fuzz bass\n```\n\n"
                "### Exclude Styles\n```\nharsh screamed vocals, pop\n```\n\n"
                "## Lyrics\n```\n[Verse 1]\nLine one\n```\n",
                encoding="utf-8",
            )
            ctx = gl.extract_package_context(pkg)
            self.assertEqual(ctx["style_prompt"], "Doom metal fuzz bass")
            self.assertEqual(ctx["exclude_styles"], "harsh screamed vocals, pop")
            self.assertIn("[Verse 1]", ctx["lyrics"])

    def test_build_prompt_agy_includes_read_file_isolation_instruction(self):
        prompt = gl.build_prompt(
            audio_path=Path("/tmp/song.mp3"),
            backend="agy",
            anchored=True,
            anchors={"duration": "3:00", "bpm": 120.0},
            style_prompt="Heavy rock",
            exclude_styles="pop",
            lyrics="[Verse 1]\nHello",
        )
        self.assertIn("using `read_file`", prompt)
        self.assertIn("Do NOT read any markdown", prompt)
        self.assertIn("Exact Duration: 3:00", prompt)
        self.assertIn('Style prompt used: "Heavy rock"', prompt)
        self.assertIn("## Submitted Lyrics", prompt)

    def test_build_prompt_blind_omits_anchors_and_style(self):
        prompt = gl.build_prompt(
            audio_path=Path("/tmp/song.mp3"),
            backend="api",
            anchored=False,
            anchors={"duration": "3:00", "bpm": 120.0},
            style_prompt="Heavy rock",
            lyrics="[Verse 1]\nHello",
        )
        self.assertNotIn("MEASURED AUDIO ANCHORS", prompt)
        self.assertNotIn("Heavy rock", prompt)
        self.assertNotIn("Submitted Lyrics", prompt)
        self.assertIn("## Technical", prompt)

    def test_parse_markdown_sections(self):
        parsed = gl.parse_markdown_sections(SAMPLE_MD_RESPONSE)
        self.assertIn("Sonic Profile", parsed)
        self.assertIn("Dynamic Arc & Ending", parsed)
        self.assertIn("Notable Moments & Ear-Catch Anomalies", parsed)
        self.assertIn("letter N", parsed["Notable Moments & Ear-Catch Anomalies"])


class BackendResolutionTests(unittest.TestCase):
    def test_auto_prefers_agy_over_api(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "secret"}, clear=True):
            with mock.patch.object(gl.shutil, "which", return_value="/usr/local/bin/agy"):
                backend, reason = gl.resolve_backend("auto", False)
                self.assertEqual(backend, "agy")
                self.assertIn("subscription", reason)

    def test_auto_falls_back_to_api_when_no_agy(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "secret"}, clear=True):
            with mock.patch.object(gl.shutil, "which", return_value=None):
                backend, _ = gl.resolve_backend("auto", False)
                self.assertEqual(backend, "api")

    def test_env_preference_overrides_auto(self):
        with mock.patch.dict(os.environ, {"SUNO_GEMINI_BACKEND": "api", "GEMINI_API_KEY": "secret"}, clear=True):
            with mock.patch.object(gl.shutil, "which", return_value="/usr/local/bin/agy"):
                backend, _ = gl.resolve_backend("auto", False)
                self.assertEqual(backend, "api")

    def test_emit_prompt_forces_manual_without_agy_or_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch.object(gl.shutil, "which", return_value=None):
                backend, _ = gl.resolve_backend("auto", True)
                self.assertEqual(backend, "manual")

    def test_auto_fails_cleanly_when_nothing_available(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with mock.patch.object(gl.shutil, "which", return_value=None):
                buf = io.StringIO()
                err = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
                    with self.assertRaises(SystemExit) as cm:
                        gl.resolve_backend("auto", False)
                self.assertEqual(cm.exception.code, 1)
                payload = json.loads(buf.getvalue())
                self.assertEqual(payload["status"], "fail")
                self.assertIn("--emit-prompt", payload["error"])


class AgyBackendTests(unittest.TestCase):
    def test_agy_backend_flags_and_json_envelope(self):
        fake_stdout = json.dumps(
            {
                "conversation_id": "conv-123",
                "status": "SUCCESS",
                "response": SAMPLE_MD_RESPONSE,
                "duration_seconds": 14.2,
                "usage": {"total_tokens": 5000},
            }
        )
        fake_proc = subprocess.CompletedProcess(args=["agy"], returncode=0, stdout=fake_stdout, stderr="")

        with mock.patch.object(gl.subprocess, "run", return_value=fake_proc) as run_mock:
            res = gl.run_agy_backend(
                audio_path=Path("/tmp/audio/song.mp3"),
                prompt="Listen please",
                model="gemini-pro-test",
                effort="high",
                timeout=180,
                agy_bin="/usr/local/bin/agy",
            )

        called_cmd = run_mock.call_args.args[0]
        self.assertEqual(called_cmd[0], "/usr/local/bin/agy")
        self.assertIn("-p", called_cmd)
        self.assertIn("--output-format", called_cmd)
        self.assertIn("json", called_cmd)
        self.assertIn("--mode", called_cmd)
        self.assertIn("plan", called_cmd)
        self.assertIn("--disable-slash-commands", called_cmd)
        self.assertIn("--add-dir", called_cmd)
        self.assertIn("--model", called_cmd)
        self.assertIn("gemini-pro-test", called_cmd)
        self.assertIn("--effort", called_cmd)
        self.assertIn("high", called_cmd)
        self.assertIn("180s", called_cmd)

        self.assertEqual(res["backend"], "agy")
        self.assertEqual(res["conversation_id"], "conv-123")
        self.assertEqual(res["duration_seconds"], 14.2)
        self.assertIn("Sonic Profile", res["response"])

    def test_agy_backend_non_success_exits_1(self):
        fake_stdout = json.dumps({"status": "ERROR", "error": "authentication required"})
        fake_proc = subprocess.CompletedProcess(args=["agy"], returncode=1, stdout=fake_stdout, stderr="")
        buf = io.StringIO()
        err = io.StringIO()
        with mock.patch.object(gl.subprocess, "run", return_value=fake_proc):
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
                with self.assertRaises(SystemExit) as cm:
                    gl.run_agy_backend(
                        audio_path=Path("/tmp/song.mp3"),
                        prompt="Listen",
                        model=None,
                        effort="high",
                        timeout=60,
                        agy_bin="/usr/local/bin/agy",
                    )
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("authentication required", json.loads(buf.getvalue())["error"])


class ApiBackendTests(unittest.TestCase):
    def test_api_inline_filters_thought_parts(self):
        with tempfile.TemporaryDirectory() as td:
            audio = Path(td) / "clip.mp3"
            audio.write_bytes(b"FAKE-MP3-DATA")

            fake_response = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "internal chain of thought", "thought": True},
                                {"text": SAMPLE_MD_RESPONSE},
                            ]
                        }
                    }
                ],
                "usageMetadata": {"totalTokenCount": 4200},
            }

            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=True):
                with mock.patch.object(gl, "_http_json", return_value=(fake_response, {})) as http_mock:
                    res = gl.run_api_backend(
                        audio_path=audio,
                        prompt="Listen",
                        model="gemini-2.5-pro",
                        effort="high",
                        temperature=0.5,
                        timeout=120,
                    )

            self.assertEqual(res["transport"], "inline")
            self.assertEqual(res["model"], "gemini-2.5-pro")
            self.assertNotIn("internal chain of thought", res["response"])
            self.assertIn("Sonic Profile", res["response"])

            sent_body = json.loads(http_mock.call_args.kwargs["body"].decode("utf-8"))
            self.assertIn("inlineData", sent_body["contents"][0]["parts"][0])
            self.assertEqual(sent_body["generationConfig"]["temperature"], 0.5)
            self.assertEqual(sent_body["generationConfig"]["thinkingConfig"]["thinkingLevel"], "HIGH")

    def test_api_large_file_uses_files_api_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as td:
            audio = Path(td) / "big.wav"
            audio.write_bytes(b"WAV" * 100)

            fake_response = {
                "candidates": [{"content": {"parts": [{"text": SAMPLE_MD_RESPONSE}]}}],
            }

            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=True):
                with mock.patch.object(gl, "INLINE_MAX_BYTES", 10):
                    with mock.patch.object(
                        gl, "_upload_file_gemini_api", return_value=("https://files/abc", "files/abc")
                    ) as up_mock:
                        with mock.patch.object(gl, "_delete_file_gemini_api") as del_mock:
                            with mock.patch.object(gl, "_http_json", return_value=(fake_response, {})):
                                with mock.patch.object(gl, "discover_api_model",
                                                       return_value="gemini-9-pro") as disc_mock:
                                    res = gl.run_api_backend(
                                        audio_path=audio,
                                        prompt="Listen",
                                        model=None,
                                        effort="high",
                                        temperature=0.5,
                                        timeout=120,
                                    )

            self.assertEqual(res["transport"], "files-api")
            disc_mock.assert_called_once()
            self.assertEqual(res["model"], "gemini-9-pro")
            up_mock.assert_called_once()
            del_mock.assert_called_once_with("files/abc", "test-key", gl.DEFAULT_API_BASE)


class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ModelDiscoveryTests(unittest.TestCase):
    MODELS = [
        {"name": "models/gemini-3.0-pro", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-3.1-pro", "supportedGenerationMethods": ["generateContent", "countTokens"]},
        {"name": "models/gemini-9.0-pro", "supportedGenerationMethods": ["embedContent"]},
        {"name": "models/gemini-4.0-pro-preview-06", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-4.0-flash", "supportedGenerationMethods": ["generateContent"]},
    ]

    def test_pick_newest_stable_pro_that_generates(self):
        self.assertEqual(gl.pick_api_model(self.MODELS), "gemini-3.1-pro")

    def test_pick_none_when_no_stable_pro(self):
        self.assertIsNone(gl.pick_api_model(self.MODELS[2:]))

    def test_discover_reads_the_paged_list(self):
        pages = [
            json.dumps({"models": self.MODELS[3:], "nextPageToken": "p2"}).encode(),
            json.dumps({"models": self.MODELS[:2]}).encode(),
        ]
        with mock.patch.object(gl.urllib.request, "urlopen",
                               side_effect=[_FakeResponse(b) for b in pages]) as open_mock:
            self.assertEqual(gl.discover_api_model("k", gl.DEFAULT_API_BASE, 30), "gemini-3.1-pro")
        self.assertIn("pageToken=p2", open_mock.call_args_list[1].args[0].full_url)

    def test_discover_with_no_usable_model_exits_1_naming_the_flag(self):
        body = json.dumps({"models": self.MODELS[3:]}).encode()
        buf = io.StringIO()
        with mock.patch.object(gl.urllib.request, "urlopen", return_value=_FakeResponse(body)):
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    gl.discover_api_model("k", gl.DEFAULT_API_BASE, 30)
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("--model", json.loads(buf.getvalue())["error"])

    def test_discover_list_failure_exits_1_naming_the_flag(self):
        buf = io.StringIO()
        with mock.patch.object(gl.urllib.request, "urlopen",
                               side_effect=gl.urllib.error.URLError("offline")):
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as cm:
                    gl.discover_api_model("k", gl.DEFAULT_API_BASE, 30)
        self.assertEqual(cm.exception.code, 1)
        self.assertIn("SUNO_GEMINI_MODEL", json.loads(buf.getvalue())["error"])

    def test_explicit_model_skips_discovery(self):
        with tempfile.TemporaryDirectory() as td:
            audio = Path(td) / "clip.mp3"
            audio.write_bytes(b"FAKE")
            fake = {"candidates": [{"content": {"parts": [{"text": SAMPLE_MD_RESPONSE}]}}]}
            with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k", "SUNO_GEMINI_MODEL": "env-model"}, clear=True):
                with mock.patch.object(gl, "_http_json", return_value=(fake, {})):
                    with mock.patch.object(gl, "discover_api_model") as disc_mock:
                        res = gl.run_api_backend(audio_path=audio, prompt="Listen", model=None,
                                                 effort="high", temperature=0.5, timeout=60)
            disc_mock.assert_not_called()
            self.assertEqual(res["model"], "env-model")


class MainEndToEndTests(unittest.TestCase):
    def test_main_agy_writes_canonical_archive_and_json_stdout(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = _make_sample_project(root)
            fake_agy_result = {
                "backend": "agy",
                "model": "gemini-pro-test",
                "effort": "high",
                "response": SAMPLE_MD_RESPONSE,
                "duration_seconds": 11.5,
                "conversation_id": "conv-xyz",
                "usage": {"total_tokens": 3000},
            }

            buf = io.StringIO()
            with mock.patch.object(gl.shutil, "which", return_value="/usr/local/bin/agy"):
                with mock.patch.object(gl, "run_agy_backend", return_value=fake_agy_result):
                    with contextlib.redirect_stdout(buf):
                        gl.main([str(audio), "--backend", "agy"])

            out = json.loads(buf.getvalue())
            self.assertEqual(out["status"], "pass")
            self.assertTrue(out["metrics"]["anchored"])
            self.assertEqual(out["metrics"]["anchor_sources"], ["summary", "beat_grid", "vocal_placement", "section_map"])
            self.assertIn("Sonic Profile", out["metrics"]["sections"])

            archived = root / "docs" / "audio-analysis" / "songs" / "test-band" / "demo-track-gemini-listen.json"
            self.assertTrue(archived.is_file())
            archived_data = json.loads(archived.read_text(encoding="utf-8"))
            self.assertEqual(archived_data["metrics"]["conversation_id"], "conv-xyz")

    def test_main_emit_prompt_writes_no_archive(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            audio = _make_sample_project(root)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                gl.main([str(audio), "--emit-prompt", "--format", "json"])
            out = json.loads(buf.getvalue())
            self.assertEqual(out["metrics"]["backend"], "manual")
            self.assertIn("Exact Duration: 3:27", out["metrics"]["prompt"])
            self.assertIn("Bass specifics", out["metrics"]["follow_up_prompt"])
            archived = root / "docs" / "audio-analysis" / "songs" / "test-band" / "demo-track-gemini-listen.json"
            self.assertFalse(archived.exists())

    def test_emit_prompt_text_carries_the_follow_up(self):
        with tempfile.TemporaryDirectory() as td:
            audio = _make_sample_project(Path(td))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                gl.main([str(audio), "--emit-prompt", "--blind", "--format", "text"])
            text = buf.getvalue()
            self.assertIn("completely blind", text)
            self.assertIn("## Follow-up", text)
            self.assertIn("Stereo placement", text)

    def test_missing_audio_file_exits_1(self):
        buf = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as cm:
                gl.main(["/nonexistent/file.mp3", "--emit-prompt"])
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(json.loads(buf.getvalue())["status"], "fail")


if __name__ == "__main__":
    unittest.main()
