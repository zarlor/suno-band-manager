#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Unit tests for _tool_check.py (cached uv + audio-analysis version checks)."""

from __future__ import annotations

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import json
import os
import sys
import time
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import TempDirMixin  # noqa: E402

SCRIPTS_DIR = SCRIPTS_DIR
SKILL_DIR = SCRIPTS_DIR.parent

spec = spec_from_file_location("_tool_check", SCRIPTS_DIR / "_tool_check.py")
mod = module_from_spec(spec)
spec.loader.exec_module(mod)


def _make_fake_uv_cache(root: Path, script_envs: dict[str, dict[str, str]], *, windows: bool = False) -> Path:
    """Create a minimal uv cache `environments-v2/<env>/.../site-packages/<pkg>.dist-info/METADATA`."""
    envs = root / "environments-v2"
    envs.mkdir(parents=True, exist_ok=True)
    for idx, (env_name, pkgs) in enumerate(script_envs.items()):
        env_dir = envs / env_name
        sp = env_dir / ("Lib/site-packages" if windows else "lib/python3.12/site-packages")
        sp.mkdir(parents=True, exist_ok=True)
        for pkg, ver in pkgs.items():
            dist = sp / f"{pkg.replace('-', '_')}-{ver}.dist-info"
            dist.mkdir()
            (dist / "METADATA").write_text(
                f"Metadata-Version: 2.1\nName: {pkg}\nVersion: {ver}\n",
                encoding="utf-8",
            )
        # Ensure deterministic ordering across envs when testing mtime selection.
        ts = 1_700_000_000 + idx * 100
        os.utime(env_dir, (ts, ts))
    return root


class ToolCheckTests(TempDirMixin, unittest.TestCase):
    def test_is_outdated_handles_semver_cuda_local_tags_and_prereleases(self):
        self.assertTrue(mod.is_outdated("0.12.13", "0.13.13"))
        self.assertTrue(mod.is_outdated("1.0.0", "1.0.1"))
        self.assertFalse(mod.is_outdated("1.0.1", "1.0.1"))
        self.assertFalse(mod.is_outdated("2.15.0+cu128", "2.15.0"))
        self.assertTrue(mod.is_outdated("2.14.1+cu128", "2.15.0"))
        # Ignore PyPI pre-releases when user is on stable.
        self.assertFalse(mod.is_outdated("1.0.1", "1.1.0rc1"))
        self.assertTrue(mod.is_outdated("1.1.0rc1", "1.1.0"))
        self.assertFalse(mod.is_outdated(None, "1.0.0"))
        self.assertFalse(mod.is_outdated("1.0.0", None))

    def test_discover_audio_packages_reads_sibling_pep723_headers(self):
        pkgs, slugs = mod.discover_audio_packages(SKILL_DIR)
        for expected in ("librosa", "numpy", "pyloudnorm", "beat-this", "torch", "demucs", "faster-whisper"):
            self.assertIn(expected, pkgs)
        self.assertIn("analyze-audio", slugs)
        self.assertIn("vocal-placement", slugs)
        self.assertNotIn("pyyaml", pkgs)
        self.assertIn("swift-f0", pkgs)

    def test_a_pinned_or_url_dependency_gets_no_upgrade_notice(self):
        # `--upgrade` can't move them, and PyPI's own "skey" is an unrelated package.
        pkgs, slugs = mod.discover_audio_packages(SKILL_DIR)
        self.assertIn("harmony-check", slugs)
        for held in ("skey", "lv-chordia", "nnaudio"):
            self.assertNotIn(held, pkgs)

    def test_discover_audio_packages_falls_back_when_sibling_missing(self):
        isolated_skill = self.tmp_path / "only-mac"
        isolated_skill.mkdir()
        pkgs, slugs = mod.discover_audio_packages(isolated_skill)
        self.assertEqual(pkgs, list(mod.DEFAULT_AUDIO_PACKAGES))
        self.assertEqual(slugs, list(mod.AUDIO_SCRIPT_SLUGS))

    def test_detect_cached_package_versions_picks_newest_env_and_supports_windows_layout(self):
        cache = _make_fake_uv_cache(
            self.tmp_path / "uv-cache",
            {
                "analyze-audio-oldhash": {"librosa": "0.11.0", "numpy": "2.1.0"},
                "analyze-audio-newhash": {"librosa": "1.0.1", "numpy": "2.5.5", "pyloudnorm": "0.2.0"},
                "vocal-placement-abc123": {"torch": "2.15.0+cu128", "demucs": "4.1.0"},
            },
        )
        found = mod.detect_cached_package_versions(
            ["librosa", "numpy", "pyloudnorm", "torch", "demucs", "beat-this"],
            ["analyze-audio", "vocal-placement", "beat-grid"],
            cache_dir=cache,
        )
        self.assertEqual(found["librosa"], "1.0.1")
        self.assertEqual(found["numpy"], "2.5.5")
        self.assertEqual(found["torch"], "2.15.0+cu128")
        self.assertNotIn("beat-this", found)

        win_cache = _make_fake_uv_cache(
            self.tmp_path / "uv-win",
            {"analyze-audio-win1": {"librosa": "1.0.0"}},
            windows=True,
        )
        win_found = mod.detect_cached_package_versions(["librosa"], ["analyze-audio"], cache_dir=win_cache)
        self.assertEqual(win_found, {"librosa": "1.0.0"})

    def test_fresh_cache_avoids_network_and_flags_outdated(self):
        sanctum = self.tmp_path / "sanctum"
        (sanctum / "memory").mkdir(parents=True)
        now = 1_800_000_000.0
        (sanctum / "memory" / mod.CACHE_FILENAME).write_text(
            json.dumps({
                "checked_at": "2026-12-09T12:00:00Z",
                "checked_ts": now - 600,
                "latest": {"uv": "0.13.13", "librosa": "1.0.1", "numpy": "2.5.5"},
            }),
            encoding="utf-8",
        )
        uv_cache = _make_fake_uv_cache(
            self.tmp_path / "uv-cache",
            {"analyze-audio-1": {"librosa": "1.0.1", "numpy": "2.5.5"}},
        )
        calls = []

        def fake_fetch(pkg):
            calls.append(pkg)
            return "9.9.9"

        report = mod.check_tool_updates(
            sanctum,
            SKILL_DIR,
            now=now,
            uv_cache_dir=uv_cache,
            uv_version_fn=lambda: "0.12.13",
            fetcher=fake_fetch,
        )
        self.assertEqual(calls, [])  # fresh cache -> zero network calls
        self.assertTrue(report["cached"])
        self.assertEqual(report["status"], "outdated")
        self.assertEqual(report["checked"], 3)
        self.assertEqual([item["name"] for item in report["outdated"]], ["uv"])
        self.assertEqual(report["outdated"][0]["upgrade"], "uv self update")
        warn = mod.format_warning(report)
        self.assertIn("uv 0.12.13 -> 0.13.13", warn)
        self.assertIn("uv self update", warn)

    def test_stale_cache_refreshes_and_writes_cache_file(self):
        sanctum = self.tmp_path / "sanctum"
        (sanctum / "memory").mkdir(parents=True)
        now = 1_800_000_000.0
        cache_file = sanctum / "memory" / mod.CACHE_FILENAME
        cache_file.write_text(
            json.dumps({"checked_at": "2026-12-01T00:00:00Z", "checked_ts": now - 200_000, "latest": {"uv": "0.12.13"}}),
            encoding="utf-8",
        )
        uv_cache = _make_fake_uv_cache(
            self.tmp_path / "uv-cache",
            {"analyze-audio-1": {"librosa": "1.0.0", "torch": "2.15.0+cu128"}},
        )
        pypi = {"uv": "0.13.13", "librosa": "1.0.1", "torch": "2.15.0"}
        report = mod.check_tool_updates(
            sanctum,
            SKILL_DIR,
            now=now,
            uv_cache_dir=uv_cache,
            uv_version_fn=lambda: "0.13.13",
            fetcher=lambda pkg: pypi.get(pkg),
        )
        self.assertFalse(report["cached"])
        self.assertEqual(report["status"], "outdated")
        self.assertEqual([item["name"] for item in report["outdated"]], ["librosa"])
        saved = json.loads(cache_file.read_text(encoding="utf-8"))
        self.assertEqual(saved["latest"]["librosa"], "1.0.1")
        self.assertEqual(saved["checked_ts"], now)

    def test_offline_degrades_gracefully_with_no_error(self):
        sanctum = self.tmp_path / "sanctum"
        (sanctum / "memory").mkdir(parents=True)
        uv_cache = _make_fake_uv_cache(self.tmp_path / "uv-cache", {"analyze-audio-1": {"librosa": "1.0.1"}})
        report = mod.check_tool_updates(
            sanctum,
            SKILL_DIR,
            uv_cache_dir=uv_cache,
            uv_version_fn=lambda: "0.12.13",
            fetcher=lambda _pkg: None,
        )
        self.assertEqual(report["status"], "offline")
        self.assertEqual(report["outdated"], [])
        self.assertIsNone(mod.format_warning(report))

    def test_fetch_pypi_version_reads_the_json_api_offline(self):
        class Response:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return self.body

        seen = []

        def fake_urlopen(req, timeout):
            seen.append((req.full_url, timeout))
            return Response(json.dumps({"info": {"version": "1.2.3"}}).encode("utf-8"))

        with mock.patch.object(mod.urllib.request, "urlopen", fake_urlopen):
            self.assertEqual(mod.fetch_pypi_version("librosa", timeout=1.0), "1.2.3")
        self.assertEqual(seen, [("https://pypi.org/pypi/librosa/json", 1.0)])

        def no_network(req, timeout):
            raise mod.urllib.error.URLError("offline")

        with mock.patch.object(mod.urllib.request, "urlopen", no_network):
            self.assertIsNone(mod.fetch_pypi_version("librosa"))
            self.assertEqual(mod.fetch_latest_versions(["librosa", "numpy"]), {})
        with mock.patch.object(mod.urllib.request, "urlopen", lambda req, timeout: Response(b"not json")):
            self.assertIsNone(mod.fetch_pypi_version("librosa"))

    def test_python_satisfies_reads_requires_python_specs(self):
        self.assertFalse(mod.python_satisfies("3.12", ">=3.13"))
        self.assertTrue(mod.python_satisfies("3.13", ">=3.13"))
        self.assertTrue(mod.python_satisfies("3.13", ">=3.10, <4"))
        self.assertFalse(mod.python_satisfies("3.12", ">=3.10,!=3.12.*"))
        self.assertTrue(mod.python_satisfies(None, ">=3.13"))   # unknown env: don't claim a block
        self.assertTrue(mod.python_satisfies("3.12", None))
        self.assertTrue(mod.python_satisfies("3.12", "nonsense"))

    def test_env_python_comes_from_pyvenv_cfg_or_the_lib_folder(self):
        uv_cache = _make_fake_uv_cache(self.tmp_path / "uv-cache", {"analyze-audio-1": {"librosa": "1.0.1"}})
        pythons = {}
        mod.detect_cached_package_versions(["librosa"], ["analyze-audio"], cache_dir=uv_cache, pythons=pythons)
        self.assertEqual(pythons, {"librosa": "3.12"})  # from lib/python3.12
        win_cache = _make_fake_uv_cache(self.tmp_path / "uv-win", {"analyze-audio-w": {"librosa": "1.0.1"}}, windows=True)
        (win_cache / "environments-v2" / "analyze-audio-w" / "pyvenv.cfg").write_text(
            "home = C:\\Python\nversion_info = 3.13.1\n", encoding="utf-8")
        pythons = {}
        mod.detect_cached_package_versions(["librosa"], ["analyze-audio"], cache_dir=win_cache, pythons=pythons)
        self.assertEqual(pythons, {"librosa": "3.13"})

    def test_a_release_needing_a_newer_python_is_a_module_change_not_an_upgrade(self):
        sanctum = self.tmp_path / "sanctum"
        (sanctum / "memory").mkdir(parents=True)
        uv_cache = _make_fake_uv_cache(self.tmp_path / "uv-cache",
                                       {"analyze-audio-1": {"librosa": "1.0.1", "numpy": "2.3.0"}})
        pypi = {"uv": {"version": "0.13.13", "requires_python": ">=3.8"},
                "librosa": {"version": "1.1.0", "requires_python": ">=3.13"},
                "numpy": {"version": "2.4.0", "requires_python": ">=3.11"}}
        report = mod.check_tool_updates(sanctum, SKILL_DIR, now=1_800_000_000.0, uv_cache_dir=uv_cache,
                                        uv_version_fn=lambda: "0.13.13", fetcher=lambda pkg: pypi.get(pkg))
        by_name = {item["name"]: item for item in report["outdated"]}
        self.assertEqual(by_name["librosa"]["needs_python"], ">=3.13")
        self.assertEqual(by_name["librosa"]["env_python"], "3.12")
        self.assertIn("module change", by_name["librosa"]["upgrade"])
        self.assertNotIn("needs_python", by_name["numpy"])  # 2.4.0 runs on 3.12: --upgrade works
        warn = mod.format_warning(report)
        self.assertIn("numpy 2.3.0 -> 2.4.0", warn)
        self.assertIn("pass `--upgrade`", warn)
        self.assertIn("librosa 1.1.0 is out but needs Python >=3.13", warn)
        self.assertNotIn("librosa 1.0.1 -> 1.1.0", warn)
        saved = json.loads((sanctum / "memory" / mod.CACHE_FILENAME).read_text(encoding="utf-8"))
        self.assertEqual(saved["requires_python"]["librosa"], ">=3.13")

        # A later waking served from that cache keeps the verdict.
        again = mod.check_tool_updates(sanctum, SKILL_DIR, now=1_800_000_060.0, uv_cache_dir=uv_cache,
                                       uv_version_fn=lambda: "0.13.13", fetcher=lambda pkg: 1 / 0)
        self.assertTrue(again["cached"])
        self.assertEqual({i["name"]: i.get("needs_python") for i in again["outdated"]}["librosa"], ">=3.13")

    def test_fetch_pypi_release_reads_requires_python(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def read(self):
                return json.dumps({"info": {"version": "1.1.0", "requires_python": ">=3.13"}}).encode("utf-8")

        with mock.patch.object(mod.urllib.request, "urlopen", lambda req, timeout: Response()):
            self.assertEqual(mod.fetch_pypi_release("librosa"), {"version": "1.1.0", "requires_python": ">=3.13"})
            self.assertEqual(mod.fetch_pypi_version("librosa"), "1.1.0")

    def test_skip_env_var_short_circuits(self):
        with mock.patch.dict(os.environ, {"SUNO_SKIP_TOOL_CHECK": "1"}):
            report = mod.check_tool_updates(self.tmp_path, SKILL_DIR)
        self.assertEqual(report["status"], "skipped")
        self.assertEqual(report["checked"], 0)


if __name__ == "__main__":
    unittest.main()
