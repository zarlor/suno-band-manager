"""Unit tests for external_frames.py (multi-provider keyframe helper & Suno upload scanner)."""

from __future__ import annotations

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-visuals-director" / "scripts"  # the scripts under test
import base64
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

import unittest

SCRIPTS_DIR = SCRIPTS_DIR
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import external_frames as ef  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pytest_shim as pytest  # noqa: E402

SCRIPT = SCRIPTS_DIR / "external_frames.py"


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP_BYTES = b"RIFF\x24\x00\x00\x00WEBP" + b"\x00" * 24


def _sample_plan() -> dict:
    return {
        "title": "Harbor Lights",
        "aspect": "16:9",
        "sequence_id": "cmp_test_123",
        "style": {
            "medium": "1970s Hammer horror 35mm film",
            "palette": "Midnight slate blue, bone ivory",
            "avoid": "No text, no watermarks",
        },
        "characters": [
            {"name": "The Watcher", "description": "Tall silhouetted figure in a charcoal trench coat"}
        ],
        "sets": [
            {"name": "Crypt Courtyard", "description": "Sunken fog-filled stone courtyard"}
        ],
        "shots": [
            {
                "shot_id": "shot-01",
                "suno_shot_id": "suno-uuid-01",
                "time_range": "0:00-0:10",
                "duration_s": 10,
                "section": "Intro",
                "characters": ["The Watcher"],
                "set": "Crypt Courtyard",
                "prompt": "Wide establishing frame under an onyx-spotted moon.",
            },
            {
                "shot_id": "shot-02",
                "suno_shot_id": "suno-uuid-02",
                "time_range": "0:10-0:20",
                "duration_s": 10,
                "section": "Interlude",
                "characters": [],
                "set": "",
                "prompt": "Antique wind-up music box in a shaft of moonlight.",
            },
        ],
    }


def _run(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env={**os.environ, **env} if env else None,
        check=False,
    )


def test_detect_image_mime() -> None:
    assert ef.detect_image_mime(PNG_BYTES) == "image/png"
    assert ef.detect_image_mime(JPG_BYTES) == "image/jpeg"
    assert ef.detect_image_mime(WEBP_BYTES) == "image/webp"
    assert ef.detect_image_mime(b"BM\x00\x00") == "image/bmp"
    assert ef.detect_image_mime(b"not an image") is None


def test_compose_shot_prompt_omits_empty_set() -> None:
    plan = _sample_plan()
    p1 = ef.compose_shot_prompt(plan, plan["shots"][0])
    assert "The Watcher" in p1
    assert "Crypt Courtyard" in p1
    assert "No text, no watermarks" in p1

    p2 = ef.compose_shot_prompt(plan, plan["shots"][1])
    assert "music box" in p2
    assert "Setting:" not in p2
    assert "Characters in frame:" not in p2


def test_resolve_provider_priority(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("SUNO_VISUALS_IMAGE_PROVIDER", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "XAI_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(ef.shutil, "which", lambda _cmd: None)
    assert ef.resolve_provider("auto")[0] == "manual"

    monkeypatch.setenv("XAI_API_KEY", "xai-test")
    assert ef.resolve_provider("auto")[0] == "xai"

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert ef.resolve_provider("auto")[0] == "openai"

    monkeypatch.setenv("GEMINI_API_KEY", "gem-test")
    assert ef.resolve_provider("auto")[0] == "gemini"

    monkeypatch.setenv("SUNO_VISUALS_IMAGE_PROVIDER", "xai")
    assert ef.resolve_provider("auto") == ("xai", "env:SUNO_VISUALS_IMAGE_PROVIDER")


def test_auto_prefers_agy_subscription_over_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SUNO_VISUALS_IMAGE_PROVIDER", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "gem-test")
    monkeypatch.setattr(ef.shutil, "which", lambda cmd: "/usr/bin/agy" if cmd == "agy" else None)
    assert ef.resolve_provider("auto") == ("agy", "auto:agy_on_path")


def _fake_agy(tmp_path: Path, body: str) -> str:
    """A stand-in `agy` that saves (or fails to save) an image where it is told."""
    exe = tmp_path / "agy"
    exe.write_text(f"#!{sys.executable}\nimport re, sys\nask = sys.argv[sys.argv.index('-p') + 1]\n"
                   "target = re.search(r'save it to (\\S+)', ask).group(1)\n" + body, encoding="utf-8")
    exe.chmod(0o755)
    return str(exe)


def test_generate_via_agy_returns_the_saved_image(tmp_path: Path) -> None:
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 16).decode()
    exe = _fake_agy(tmp_path, f"import base64\nopen(target, 'wb').write(base64.b64decode('{png}'))\nprint('{{}}')\n")
    raw, model = ef.generate_via_agy("a lantern", aspect="1:1", agy_bin=exe, timeout=30)
    assert raw.startswith(b"\x89PNG") and model == "agy:default"


def test_generate_via_agy_fails_loudly_when_nothing_is_saved(tmp_path: Path) -> None:
    exe = _fake_agy(tmp_path, "print('{\"status\": \"ERROR\"}')\nsys.exit(1)\n")
    with pytest.raises(RuntimeError):
        ef.generate_via_agy("a lantern", aspect="1:1", agy_bin=exe, timeout=30)


def test_cover_with_agy_outside_agy_saves_the_image(tmp_path: Path) -> None:
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 16).decode()
    exe = _fake_agy(tmp_path, f"import base64\nopen(target, 'wb').write(base64.b64decode('{png}'))\n")
    out_dir = tmp_path / "covers"
    proc = _run("cover", "--title", "Harbor Lights", "--prompt", "a lantern", "--out-dir", str(out_dir),
                "--provider", "agy", env={"SUNO_AGY_HEADLESS": "1", "SUNO_AGY_BIN": exe})
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["result_status"] == "generated" and data["provider"] == "agy"
    assert Path(data["file"]).read_bytes().startswith(b"\x89PNG")


def test_inside_agy_follows_the_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUNO_AGY_HEADLESS", "0")
    assert ef.inside_agy() is True
    monkeypatch.setenv("SUNO_AGY_HEADLESS", "1")
    assert ef.inside_agy() is False


def test_generate_manual_and_agy_write_prompt_cards(tmp_path: Path) -> None:
    plan_file = tmp_path / "plan.json"
    plan_file.write_text(json.dumps(_sample_plan()), encoding="utf-8")

    for provider in ("manual", "agy"):
        out_dir = tmp_path / f"frames-{provider}"
        # Inside an Antigravity session agy writes briefs; SUNO_AGY_HEADLESS=0 says so,
        # and keeps a test run from starting the real agy.
        proc = _run("generate", "--plan", str(plan_file), "--out-dir", str(out_dir), "--provider", provider,
                    env={"SUNO_AGY_HEADLESS": "0"})
        assert proc.returncode == 0, proc.stderr
        data = json.loads(proc.stdout)
        assert data["status"] == "pass"
        assert data["provider"] == provider
        assert data["visuals_credits_cost"] == 0
        assert Path(data["prompt_cards"]).is_file()
        assert Path(data["manifest"]).is_file()
        manifest = json.loads(Path(data["manifest"]).read_text(encoding="utf-8"))
        assert len(manifest["items"]) == 2


GEMINI_LISTING = {
    "models": [
        {"name": "models/gemini-8.0-flash", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-8.0-flash-image", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-9.0-pro-image-preview", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-9.0-flash-image", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/imagen-7.0-generate", "supportedGenerationMethods": ["predict"]},
        {"name": "models/imagen-6.0-generate", "supportedGenerationMethods": ["predict"]},
    ]
}


def test_pick_image_model_ranks_each_provider_listing() -> None:
    assert ef.pick_image_model("gemini", GEMINI_LISTING) == ("gemini-9.0-pro-image-preview", "imagen-7.0-generate")
    assert ef.pick_image_model("gemini", {"models": GEMINI_LISTING["models"][-2:]}) == ("imagen-7.0-generate", None)
    assert ef.pick_image_model("gemini", {"models": GEMINI_LISTING["models"][:1]}) == (None, None)
    openai_listing = {"data": [
        {"id": "gpt-text-9", "created": 300},
        {"id": "gpt-image-8", "created": 100},
        {"id": "gpt-image-9", "created": 200},
        {"id": "dall-e-9", "created": 400},
    ]}
    assert ef.pick_image_model("openai", openai_listing) == ("gpt-image-9", None)
    xai_listing = {"data": [{"id": "grok-9", "created": 9}, {"id": "grok-image-8", "created": 5}, {"id": "grok-vision-image-9", "created": 7}]}
    assert ef.pick_image_model("xai", xai_listing) == ("grok-image-8", None)


def test_discovery_failure_names_how_to_choose_a_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("SUNO_OPENAI_IMAGE_MODEL", raising=False)
    with mock.patch.object(ef, "_http_get_json", return_value={"data": [{"id": "gpt-text-9", "created": 1}]}):
        with pytest.raises(RuntimeError, match="--model <id> or set SUNO_OPENAI_IMAGE_MODEL"):
            ef.generate_via_openai("p", aspect="1:1")
    with mock.patch.object(ef, "_http_get_json", side_effect=RuntimeError("HTTP 401 listing models: Unauthorized")):
        with pytest.raises(RuntimeError, match="Could not list openai models .*GET https://api.openai.com/v1/models"):
            ef.generate_via_openai("p", aspect="1:1")


def test_generate_via_gemini_discovers_model_and_falls_back_to_imagen(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-gem-key")
    monkeypatch.delenv("SUNO_GEMINI_IMAGE_MODEL", raising=False)
    b64_png = base64.b64encode(PNG_BYTES).decode("ascii")

    with (
        mock.patch.object(ef, "_http_get_json", return_value=GEMINI_LISTING) as m_list,
        mock.patch.object(
            ef,
            "_http_post_json",
            return_value={"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": b64_png}}]}}]},
        ) as m_post,
    ):
        raw, model = ef.generate_via_gemini("test prompt", aspect="16:9")
        assert raw == PNG_BYTES
        assert model == "gemini-9.0-pro-image-preview"
        assert "/v1beta/models?" in m_list.call_args[0][0]
        called_url = m_post.call_args[0][0]
        assert "gemini-9.0-pro-image-preview:generateContent" in called_url

    calls: list[str] = []

    def _side_effect(url: str, payload: dict, **kwargs):
        calls.append(url)
        if "generateContent" in url:
            raise RuntimeError("HTTP 404 preview unavailable")
        return {"predictions": [{"bytesBase64Encoded": b64_png}]}

    with (
        mock.patch.object(ef, "_http_get_json", return_value=GEMINI_LISTING),
        mock.patch.object(ef, "_http_post_json", side_effect=_side_effect),
    ):
        raw, model = ef.generate_via_gemini("test prompt", aspect="16:9")
        assert raw == PNG_BYTES
        assert model == "imagen-7.0-generate"
        assert len(calls) == 2 and ":predict" in calls[1]

    # A model named by the caller is used as is: no listing, no fallback.
    with (
        mock.patch.object(ef, "_http_get_json") as m_list,
        mock.patch.object(ef, "_http_post_json", side_effect=RuntimeError("HTTP 500")),
    ):
        with pytest.raises(RuntimeError, match="HTTP 500"):
            ef.generate_via_gemini("p", aspect="1:1", model="gemini-custom")
        m_list.assert_not_called()


def test_generate_via_openai_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("SUNO_OPENAI_IMAGE_MODEL", "gpt-image-test")
    b64_png = base64.b64encode(PNG_BYTES).decode("ascii")

    with mock.patch.object(ef, "_http_post_json", return_value={"data": [{"b64_json": b64_png}]}) as m_post:
        raw, model = ef.generate_via_openai("test prompt", aspect="16:9", quality="medium")
        assert raw == PNG_BYTES
        assert model == "gpt-image-test"
        url, payload = m_post.call_args[0][0], m_post.call_args[0][1]
        assert url.endswith("/images/generations")
        assert payload["model"] == "gpt-image-test"
        assert payload["size"] == "1536x1024"
        assert payload["quality"] == "medium"
        assert "response_format" not in payload


def test_generate_via_xai_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XAI_API_KEY", "xai-test")
    monkeypatch.delenv("SUNO_XAI_IMAGE_MODEL", raising=False)
    b64_jpg = base64.b64encode(JPG_BYTES).decode("ascii")

    with (
        mock.patch.object(ef, "_http_get_json", return_value={"data": [{"id": "grok-image-9", "created": 2}]}),
        mock.patch.object(ef, "_http_post_json", return_value={"data": [{"b64_json": b64_jpg, "mime_type": "image/jpeg"}]}) as m_post,
    ):
        raw, model = ef.generate_via_xai("test prompt", aspect="9:16")
        assert raw == JPG_BYTES
        assert model == "grok-image-9"
        url, payload = m_post.call_args[0][0], m_post.call_args[0][1]
        assert "api.x.ai/v1/images/generations" in url
        assert payload["aspect_ratio"] == "9:16"
        assert payload["response_format"] == "b64_json"


def test_upload_cmd_puts_fields_first_and_file_last(tmp_path: Path) -> None:
    img = tmp_path / "cover.png"
    img.write_bytes(PNG_BYTES)
    upload = tmp_path / "upload.json"
    upload.write_text(json.dumps({
        "asset_id": "ast_123",
        "upload_url": "https://bucket.example/",
        "upload_fields": {"key": "uploads/a.png", "policy": "@not-a-file", "x-amz-signature": "sig"},
    }), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "upload-cmd", "--upload-json", str(upload), "--file", str(img)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    argv = data["argv"]
    assert argv[:5] == ["curl", "-fsS", "-X", "POST", "https://bucket.example/"]
    assert argv[5:11] == [
        "--form-string", "key=uploads/a.png",
        "--form-string", "policy=@not-a-file",
        "--form-string", "x-amz-signature=sig",
    ]
    assert argv[-2:] == ["-F", f"file=@{img}"]
    assert data["asset_id"] == "ast_123"

    upload.write_text(json.dumps({"upload_fields": {}}), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "upload-cmd", "--upload-json", str(upload), "--file", str(img)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 1 and "upload_url" in proc.stderr


def test_generate_via_openai_compat_url_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CUSTOM_IMG_KEY", "tok-123")
    with (
        mock.patch.object(ef, "_http_post_json", return_value={"data": [{"url": "https://cdn.example/frame.webp"}]}),
        mock.patch.object(ef, "_http_get_bytes", return_value=WEBP_BYTES),
    ):
        raw, model = ef.generate_via_openai_compat(
            "test prompt",
            aspect="1:1",
            base_url="https://api.example.com/v1",
            api_key_env="CUSTOM_IMG_KEY",
            model="flux-pro",
        )
        assert raw == WEBP_BYTES
        assert model == "flux-pro"


def test_scan_validates_magic_bytes_and_upload_skeleton(tmp_path: Path) -> None:
    plan_file = tmp_path / "plan.json"
    plan_file.write_text(json.dumps(_sample_plan()), encoding="utf-8")
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    (frames_dir / "shot-01.jpg").write_bytes(JPG_BYTES)

    proc = _run("scan", "--plan", str(plan_file), "--frames-dir", str(frames_dir))
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["status"] == "ready"
    assert data["matched_count"] == 1
    assert data["missing_shots"] == ["shot-02"]
    assert data["visuals_credits_cost"] == 0
    assert data["uploads"][0]["content_type"] == "image/jpeg"
    assert data["sequence_update_skeleton"]["arguments"]["shots"][0]["shot_id"] == "suno-uuid-01"

    # Corrupt file triggers blocked status (exit 1)
    (frames_dir / "shot-02.png").write_bytes(b"corrupt-not-png")
    proc_bad = _run("scan", "--plan", str(plan_file), "--frames-dir", str(frames_dir))
    assert proc_bad.returncode == 1
    bad_data = json.loads(proc_bad.stdout)
    assert bad_data["status"] == "blocked"
    assert any("shot-02" in msg for msg in bad_data["blocked"])


def test_cover_manual_and_scan_cover_with_song_ids(tmp_path: Path) -> None:
    out_dir = tmp_path / "covers"
    proc = _run(
        "cover",
        "--title",
        "Harbor Lights",
        "--prompt",
        "Moonlit gothic stone tomb with mist creeping from an open iron gate",
        "--kind",
        "album",
        "--out-dir",
        str(out_dir),
        "--provider",
        "manual",
        "--song-ids",
        "song-1,song-2",
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["status"] == "pass"
    assert data["review_required"] is True
    assert data["visuals_credits_cost"] == 0
    assert Path(data["prompt_card"]).is_file()
    assert Path(data["manifest"]).is_file()

    # Now drop a valid PNG and run scan --cover
    cover_file = out_dir / "harbor-lights-cover.png"
    cover_file.write_bytes(PNG_BYTES)
    scan_proc = _run(
        "scan",
        "--cover",
        str(cover_file),
        "--kind",
        "album",
        "--song-ids",
        "song-1,song-2",
    )
    assert scan_proc.returncode == 0, scan_proc.stderr
    sdata = json.loads(scan_proc.stdout)
    assert sdata["status"] == "ready"
    assert sdata["content_type"] == "image/png"
    assert sdata["visuals_credits_cost"] == 0
    assert len(sdata["audio_edit_calls"]) == 2
    assert sdata["audio_edit_calls"][0]["tool"] == "audio-edit"
    assert sdata["audio_edit_calls"][0]["arguments"]["id"] == "song-1"
    assert any("no album-edit" in n.lower() for n in sdata["notes"])



def test_windows_path_none_outside_wsl(tmp_path: Path) -> None:
    with mock.patch.dict(os.environ, {}, clear=False):
        os.environ.pop("WSL_DISTRO_NAME", None)
        assert ef.windows_path(tmp_path) is None


def test_windows_path_asks_wslpath_inside_wsl(tmp_path: Path) -> None:
    done = subprocess.CompletedProcess(args=[], returncode=0, stdout="\\\\wsl.localhost\\RealDistro\\x\\a.png\n", stderr="")
    with mock.patch.dict(os.environ, {"WSL_DISTRO_NAME": "RealDistro"}), \
         mock.patch.object(ef.shutil, "which", return_value="/usr/bin/wslpath"), \
         mock.patch.object(ef.subprocess, "run", return_value=done) as run:
        assert ef.windows_path(tmp_path / "a.png") == "\\\\wsl.localhost\\RealDistro\\x\\a.png"
        assert run.call_args[0][0][:2] == ["/usr/bin/wslpath", "-w"]


def test_windows_path_none_when_wslpath_missing_or_fails(tmp_path: Path) -> None:
    with mock.patch.dict(os.environ, {"WSL_DISTRO_NAME": "RealDistro"}):
        with mock.patch.object(ef.shutil, "which", return_value=None):
            assert ef.windows_path(tmp_path) is None
        with mock.patch.object(ef.shutil, "which", return_value="/usr/bin/wslpath"), \
             mock.patch.object(ef.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "wslpath")):
            assert ef.windows_path(tmp_path) is None


def test_cover_manual_reports_windows_path_only_inside_wsl(tmp_path: Path) -> None:
    out = _run("cover", "--title", "T", "--prompt", "p", "--provider", "manual", "--out-dir", str(tmp_path / "a"), env={"WSL_DISTRO_NAME": ""})
    assert out.returncode == 0, out.stderr
    assert "windows_path" not in json.loads(out.stdout)


def test_generate_via_agy_names_reference_images_in_its_ask(tmp_path: Path) -> None:
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 16).decode()
    ref = tmp_path / "face.png"
    ref.write_bytes(PNG_BYTES)
    seen = tmp_path / "ask.txt"
    exe = _fake_agy(tmp_path, f"import base64\nopen({str(seen)!r}, 'w').write(ask)\nopen(target, 'wb').write(base64.b64decode('{png}'))\n")
    ef.generate_via_agy("a clay figure", aspect="1:1", agy_bin=exe, timeout=30, ref_images=[ref])
    assert str(ref.resolve()) in seen.read_text()


def test_gemini_sends_references_inline_and_never_falls_back_to_imagen(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-gem-key")
    ref = tmp_path / "face.jpg"
    ref.write_bytes(JPG_BYTES)
    b64_png = base64.b64encode(PNG_BYTES).decode("ascii")
    ok = {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": b64_png}}]}}]}
    with mock.patch.object(ef, "_http_post_json", return_value=ok) as m_post:
        ef.generate_via_gemini("p", aspect="1:1", model="gemini-custom", ref_images=[ref])
        parts = m_post.call_args[0][1]["contents"][0]["parts"]
        assert parts[0]["inlineData"]["mimeType"] == "image/jpeg" and parts[-1] == {"text": "p"}
    with mock.patch.object(ef, "_http_get_json", return_value=GEMINI_LISTING), \
         mock.patch.object(ef, "_http_post_json", side_effect=RuntimeError("HTTP 404")) as m_post:
        with pytest.raises(RuntimeError, match="HTTP 404"):
            ef.generate_via_gemini("p", aspect="1:1", ref_images=[ref])
        assert m_post.call_count == 1
    with pytest.raises(RuntimeError, match="reference"):
        ef.generate_via_gemini("p", aspect="1:1", model="imagen-4", ref_images=[ref])


def test_reference_refused_by_providers_that_cant_take_one(tmp_path: Path) -> None:
    ref = tmp_path / "face.png"
    ref.write_bytes(PNG_BYTES)
    with pytest.raises(RuntimeError, match="--reference"):
        ef._run_provider_image("openai", "p", aspect="1:1", model=None, quality=None, base_url=None,
                               api_key_env="OPENAI_API_KEY", timeout=5, ref_images=[ref])


def test_cover_reference_must_be_an_image_and_shows_on_the_card(tmp_path: Path) -> None:
    missing = _run("cover", "--title", "T", "--prompt", "p", "--provider", "manual", "--out-dir", str(tmp_path / "a"),
                   "--reference", str(tmp_path / "nope.png"))
    assert missing.returncode == 1 and "not found" in (missing.stdout + missing.stderr)
    bad = tmp_path / "notes.txt"
    bad.write_text("hello")
    not_image = _run("cover", "--title", "T", "--prompt", "p", "--provider", "manual", "--out-dir", str(tmp_path / "b"),
                     "--reference", str(bad))
    assert not_image.returncode == 1
    ref = tmp_path / "face.png"
    ref.write_bytes(PNG_BYTES)
    out = _run("cover", "--title", "T", "--prompt", "p", "--provider", "manual", "--out-dir", str(tmp_path / "c"),
               "--reference", str(ref))
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout)
    assert str(ref.resolve()) in Path(data["prompt_card"]).read_text()
    assert json.loads(Path(data["manifest"]).read_text())["references"] == [str(ref.resolve())]


pytest.as_unittest(globals(), "ExternalFramesTest")


if __name__ == "__main__":
    unittest.main()
