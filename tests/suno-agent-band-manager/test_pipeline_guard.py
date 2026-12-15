#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Tests for pipeline_guard.py: package structure, structural skill evidence,
turn scoping, fail-open on unreadable transcripts, the Dominion hook, and the
Suno Reference Rule (Stop check and UserPromptSubmit reminder)."""

from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "src" / "skills" / "suno-agent-band-manager" / "scripts"  # the scripts under test
import html
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = SCRIPTS_DIR
spec = spec_from_file_location("pipeline_guard", SCRIPTS / "pipeline_guard.py")
mod = module_from_spec(spec)
spec.loader.exec_module(mod)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helpers import TempDirMixin  # noqa: E402


# ---------------------------------------------------------------------------
# Fixtures: synthetic transcript entries
# ---------------------------------------------------------------------------


def _write(path: Path, entries: list) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(e) for e in entries), encoding="utf-8")
    return str(path)


def transcript(tmp_path, entries, name="session"):
    return _write(tmp_path / f"{name}.jsonl", entries)


def user(text, **extra):
    return {"type": "user", "message": {"role": "user", "content": text}, **extra}


def tool_use(name, tool_input, use_id="toolu_x", **extra):
    return {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": use_id, "name": name, "input": tool_input}]}, **extra}


def skill(name, use_id="toolu_skill", **extra):
    return tool_use("Skill", {"skill": name}, use_id, **extra)


def agent(prompt, use_id="toolu_agent", **inp):
    return tool_use("Agent", {"description": "run it", "prompt": prompt, **inp}, use_id)


def agent_result(use_id, text, agent_id=None):
    entry = {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": use_id, "content": [{"type": "text", "text": text}]}]}}
    if agent_id:
        entry["toolUseResult"] = {"agentId": agent_id, "status": "completed"}
    return entry


def notification(use_id, task_id, result):
    return user(
        f"<task-notification>\n<task-id>{task_id}</task-id>\n<tool-use-id>{use_id}</tool-use-id>\n"
        f"<status>completed</status>\n<result>{result}</result>\n</task-notification>",
        origin={"kind": "task-notification"}, promptSource="system",
    )


def subagent_file(tmp_path, agent_id, entries, name="session", meta=None):
    folder = tmp_path / name / "subagents"
    _write(folder / f"agent-{agent_id}.jsonl", entries)
    if meta is not None:
        (folder / f"agent-{agent_id}.meta.json").write_text(json.dumps(meta), encoding="utf-8")


STYLE_RETURN = {
    "status": "complete", "mode": "build", "style_prompt": "warm folk, brushed drums",
    "style_prompt_chars": 24, "exclusion_prompt": "autotune", "validation": {"status": "pass"},
}
LYRIC_RETURN = {
    "status": "complete", "transformed_lyrics": "[Verse 1]\nThe porch light",
    "transformation_summary": {"section_count": 1}, "spacing_check": {"status": "pass"},
}


def fenced(obj):
    return "Done.\n```json\n" + json.dumps(obj, indent=2) + "\n```\n"


class GuardTestCase(TempDirMixin, unittest.TestCase):
    """Shared plumbing: a temp dir, env patching, running main(), and the
    Dominion project."""

    def setUp(self):
        super().setUp()
        # The guard reads $CLAUDE_PROJECT_DIR. Inside a Claude Code session (or
        # any shell that exports it) the ambient value names a real project, so
        # every test starts without it; a test that needs one calls setenv().
        patcher = patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("CLAUDE_PROJECT_DIR", None)

    def setenv(self, key, value):
        patcher = patch.dict(os.environ, {key: value})
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_main(self, payload, argv=("pipeline_guard.py",)):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", list(argv)), \
                patch.object(sys, "stdin", io.StringIO(json.dumps(payload))), \
                redirect_stdout(out), redirect_stderr(err):
            with self.assertRaises(SystemExit) as exc:
                mod.main()
        self.assertEqual(exc.exception.code, 0)  # hooks never crash the turn
        return SimpleNamespace(out=out.getvalue(), err=err.getvalue())

    def make_project(self):
        root = self.tmp_path / "proj"
        sanctum = root.joinpath(*mod.SANCTUM_REL)
        sanctum.mkdir(parents=True)
        (sanctum / "CREED.md").write_text(CREED, encoding="utf-8")
        self.setenv("CLAUDE_PROJECT_DIR", str(root))
        awake = _write(self.tmp_path / "awake.jsonl", [
            user(f"<command-message>{mod.AGENT_SKILL}</command-message>\n<command-name>/{mod.AGENT_SKILL}</command-name>")])
        asleep = _write(self.tmp_path / "asleep.jsonl", [user("fix the tests")])
        return root, sanctum, awake, asleep

    def project_with_shard(self):
        root = self.tmp_path / "proj"
        (root / "_bmad").mkdir(parents=True)
        (root / "docs").mkdir()
        (root / "docs" / "mac-preferences-packages.md").write_text("# package rules\n", encoding="utf-8")
        self.setenv("CLAUDE_PROJECT_DIR", str(root))
        return root


# ---------------------------------------------------------------------------
# Package structure (#6)
# ---------------------------------------------------------------------------

AUTO_LYRICS_PACKAGE = (
    "## Your Suno Package\n\n"
    "### Lyrics\nLyrics: Auto-generated by Suno — set Lyrics Mode to Auto\n\n"
    "### Style Prompt (v6)\n120/1000 characters\n\n```\nwarm folk, brushed drums\n```\n\n"
    "### Exclude Styles\n```\nautotune\n```\n\n"
    "### Settings\n- Model: v6\n\n"
    "### Song Title\n```\nPorch Light\n```\n\n"
    "### Save to\nPaper Lanterns\n\n"
    "### Wild Card Variant — The Unexpected Take\n```\n1960s coffeehouse folk\n```\n"
)

TAGGED_PACKAGE = AUTO_LYRICS_PACKAGE.replace(
    "Lyrics: Auto-generated by Suno — set Lyrics Mode to Auto",
    "```\n[Verse 1]\nThe porch light flickers on\n\n[Chorus]\nCome back home\n```",
)

INSTRUMENTAL_PACKAGE = AUTO_LYRICS_PACKAGE.replace(
    "Lyrics: Auto-generated by Suno — set Lyrics Mode to Auto",
    "Lyrics: Instrumental (no vocals)\n[Intro]\n[Build]",
)

# refine-song Step 4: only what changed, under the package's own headings.
LYRICS_ONLY_REFINEMENT = (
    "## Paper Lanterns Refinement Update\n\n### What Changed\n- added a bridge\n\n"
    "### Lyrics\n```\n[Verse 1]\nThe porch light\n\n[Bridge]\nSomething new\n```\n"
)
STYLE_ONLY_REFINEMENT = (
    "## Paper Lanterns Refinement Update\n\n### What Changed\n- rawer vocal\n\n"
    "### Style Prompt (v6)\n```\nraw folk vocal, brushed drums\n```\n"
)


class PackageStructureTests(GuardTestCase):
    def test_detects_full_package_and_refinement_updates(self):
        self.assertTrue(mod.detect_suno_package(AUTO_LYRICS_PACKAGE))
        self.assertTrue(mod.detect_suno_package(TAGGED_PACKAGE))
        self.assertTrue(mod.detect_suno_package(LYRICS_ONLY_REFINEMENT))
        self.assertTrue(mod.detect_suno_package(STYLE_ONLY_REFINEMENT))
        self.assertTrue(mod.detect_suno_package("## Copy-Ready Lyrics\n[Verse]\nline"))

    def test_chat_about_prompts_is_not_a_package(self):
        self.assertFalse(mod.detect_suno_package("Just a normal chat about music."))
        self.assertFalse(mod.detect_suno_package("### Style prompt thoughts\nMaybe rawer next time."))
        self.assertFalse(mod.detect_suno_package("Next I'll paste into Suno the usual way."))
        self.assertFalse(mod.detect_suno_package("### Lyrics\nWe could add a bridge, no tags yet."))

    def test_lyrics_only_refinement_needs_only_the_transformer(self):
        self.assertFalse(mod.needs_style_builder(LYRICS_ONLY_REFINEMENT))
        self.assertTrue(mod.needs_lyric_transformer(LYRICS_ONLY_REFINEMENT))
        missing, order = mod.build_violations(LYRICS_ONLY_REFINEMENT, {mod.LYRIC_SKILL})
        self.assertEqual(missing, [])
        self.assertEqual(order, [])
        missing, _ = mod.build_violations(LYRICS_ONLY_REFINEMENT, set())
        self.assertEqual(missing, [mod.LYRIC_SKILL])

    def test_style_only_refinement_needs_only_the_builder(self):
        missing, _ = mod.build_violations(STYLE_ONLY_REFINEMENT, set())
        self.assertEqual(missing, [mod.STYLE_SKILL])

    def test_auto_lyrics_package_needs_no_lyric_transformer(self):
        self.assertFalse(mod.needs_lyric_transformer(AUTO_LYRICS_PACKAGE))
        missing, order = mod.build_violations(AUTO_LYRICS_PACKAGE, {mod.STYLE_SKILL})
        self.assertEqual(missing, [])
        self.assertEqual(order, [])

    def test_instrumental_package_needs_no_lyric_transformer(self):
        self.assertFalse(mod.needs_lyric_transformer(INSTRUMENTAL_PACKAGE))

    def test_tagged_lyrics_need_lyric_transformer(self):
        self.assertTrue(mod.needs_lyric_transformer(TAGGED_PACKAGE))
        missing, _ = mod.build_violations(TAGGED_PACKAGE, {mod.STYLE_SKILL})
        self.assertEqual(missing, [mod.LYRIC_SKILL])

    def test_headingless_package_still_needs_style_builder(self):
        self.assertTrue(mod.needs_style_builder("Here you go: warm folk, brushed drums"))

    def test_unknown_evidence_reports_no_missing_skill(self):
        missing, _ = mod.build_violations(TAGGED_PACKAGE, None)
        self.assertEqual(missing, [])


# ---------------------------------------------------------------------------
# Package order
# ---------------------------------------------------------------------------


class PackageOrderTests(GuardTestCase):
    def test_package_in_create_screen_order_passes(self):
        self.assertEqual(mod.check_package_order(AUTO_LYRICS_PACKAGE), [])
        self.assertEqual(mod.package_sections(AUTO_LYRICS_PACKAGE), [
            "Lyrics", "Style Prompt", "Exclude Styles", "Settings", "Title", "Save to", "Wild Card",
        ])

    def test_title_first_is_flagged(self):
        msg = "## Your Suno Package\n### Song Title\nX\n### Lyrics\n...\n### Style Prompt\n..."
        self.assertIn("Lyrics should come before Title", mod.check_package_order(msg))

    def test_style_before_lyrics_is_flagged(self):
        msg = "## Your Suno Package\n### Style Prompt (v6)\n...\n### Lyrics\n..."
        self.assertEqual(mod.check_package_order(msg), ["Lyrics should come before Style Prompt"])

    def test_wild_card_style_prompt_heading_is_the_wild_card(self):
        msg = "### Lyrics\n..\n### Style Prompt\n..\n### Wild Card Style Prompt\n..\n"
        self.assertEqual(mod.package_sections(msg), ["Lyrics", "Style Prompt", "Wild Card"])

    def test_voice_and_persona_come_first(self):
        self.assertEqual(mod.check_package_order("### Persona\nX\n### Lyrics\n..\n### Style Prompt\n.."), [])
        self.assertEqual(mod.check_package_order("### Lyrics\n..\n### Voice\nX\n"), ["Voice should come before Lyrics"])


# ---------------------------------------------------------------------------
# Structural evidence (#1)
# ---------------------------------------------------------------------------


class StructuralEvidenceTests(GuardTestCase):
    def test_skill_tool_in_main_transcript_counts(self):
        path = transcript(self.tmp_path, [user("make a song"), skill(mod.STYLE_SKILL)])
        self.assertEqual(mod.check_skill_invocations(path), {mod.STYLE_SKILL})

    def test_agent_prompt_wording_never_counts(self):
        """'invoke', 'run', 'headless' and the skill name in a prompt are not evidence."""
        for prompt in (
            f"Invoke {mod.LYRIC_SKILL} in headless mode with this poem",
            f"Run {mod.STYLE_SKILL} --headless via the Skill tool",
            f"Summarize what {mod.STYLE_SKILL} returned last week",
        ):
            path = transcript(self.tmp_path, [user("go"), agent(prompt), agent_result("toolu_agent", "Here is the prompt: warm folk")])
            self.assertEqual(mod.check_skill_invocations(path), set(), prompt)

    def test_headless_named_but_subagent_hand_built_does_not_count(self):
        path = transcript(self.tmp_path, [
            user("go"),
            agent(f"Invoke {mod.STYLE_SKILL} headless", "toolu_a"),
            agent_result("toolu_a", "Style prompt: warm folk, brushed drums", agent_id="a1"),
        ])
        subagent_file(self.tmp_path, "a1", [
            tool_use("Bash", {"command": "echo 'warm folk' > /tmp/x"}, isSidechain=True, agentId="a1"),
        ])
        skills, unread = mod.gather_evidence(path)
        self.assertEqual(skills, set())
        self.assertEqual(unread, [])

    def test_skill_tool_in_subagent_transcript_counts(self):
        path = transcript(self.tmp_path, [
            user("go"), agent("build the style", "toolu_a"),
            agent_result("toolu_a", "Async agent launched", agent_id="a1"),
        ])
        subagent_file(self.tmp_path, "a1", [skill(mod.STYLE_SKILL, isSidechain=True, agentId="a1")])
        self.assertEqual(mod.check_skill_invocations(path), {mod.STYLE_SKILL})

    def test_subagent_reading_skill_md_or_running_its_scripts_counts(self):
        path = transcript(self.tmp_path, [
            user("go"),
            agent("style", "toolu_a"), agent_result("toolu_a", "launched", agent_id="a1"),
            agent("lyrics", "toolu_b"), agent_result("toolu_b", "launched", agent_id="a2"),
        ])
        subagent_file(self.tmp_path, "a1", [tool_use(
            "Read", {"file_path": f"/repo/.claude/skills/{mod.STYLE_SKILL}/SKILL.md"}, isSidechain=True)])
        subagent_file(self.tmp_path, "a2", [tool_use(
            "Bash", {"command": f"cd /repo/.claude/skills/{mod.LYRIC_SKILL} && uv run scripts/spacing_check.py x"},
            isSidechain=True)])
        self.assertEqual(mod.check_skill_invocations(path), {mod.STYLE_SKILL, mod.LYRIC_SKILL})

    def test_subagent_found_by_meta_tool_use_id(self):
        path = transcript(self.tmp_path, [user("go"), agent("style", "toolu_a")])
        subagent_file(self.tmp_path, "zz9", [skill(mod.STYLE_SKILL, isSidechain=True)],
                      meta={"toolUseId": "toolu_a", "description": "style"})
        self.assertEqual(mod.check_skill_invocations(path), {mod.STYLE_SKILL})

    def test_return_shape_in_sync_agent_result_counts(self):
        path = transcript(self.tmp_path, [
            user("go"),
            agent("style", "toolu_a"), agent_result("toolu_a", fenced(STYLE_RETURN)),
            agent("lyrics", "toolu_b"), agent_result("toolu_b", json.dumps(LYRIC_RETURN)),
        ])
        skills, unread = mod.gather_evidence(path)
        self.assertEqual(skills, {mod.STYLE_SKILL, mod.LYRIC_SKILL})
        self.assertEqual(unread, [])

    def test_return_shape_in_task_notification_counts_even_from_an_earlier_turn_launch(self):
        path = transcript(self.tmp_path, [
            user("go"),
            agent("lyrics", "toolu_b"), agent_result("toolu_b", "Async agent launched", agent_id="a2"),
            user("still there?"),
            notification("toolu_b", "a2", fenced(LYRIC_RETURN)),
        ])
        self.assertEqual(mod.check_skill_invocations(path), {mod.LYRIC_SKILL})

    def test_blocked_return_does_not_count(self):
        blocked = {"status": "blocked", "style_prompt": "", "exclusion_prompt": None, "missing": ["genre_mood"]}
        path = transcript(self.tmp_path, [user("go"), agent("style", "toolu_a"),
                                     agent_result("toolu_a", fenced(blocked), agent_id="a1")])
        subagent_file(self.tmp_path, "a1", [])
        self.assertEqual(mod.check_skill_invocations(path), set())

    def test_sendmessage_to_teammate_counts_only_work_after_the_message(self):
        entries = [
            user("first build", timestamp="2026-10-01T10:00:00Z"),
            agent("style", "toolu_a", name="grey-style"),
            user("now make it rawer", timestamp="2026-10-01T11:00:00Z"),
            tool_use("SendMessage", {"to": "grey-style", "message": "rawer"}, "toolu_s",
                     timestamp="2026-10-01T11:00:05Z"),
        ]
        path = transcript(self.tmp_path, entries)
        before = tool_use("Read", {"file_path": f"/r/{mod.STYLE_SKILL}/SKILL.md"}, isSidechain=True,
                          timestamp="2026-10-01T10:00:10Z")
        subagent_file(self.tmp_path, "agrey-style-1", [before], meta={"name": "grey-style"})
        self.assertEqual(mod.check_skill_invocations(path), set())
        after = tool_use("Bash", {"command": f"uv run /r/{mod.STYLE_SKILL}/scripts/validate_prompt.py --stdin"},
                         isSidechain=True, timestamp="2026-10-01T11:01:00Z")
        subagent_file(self.tmp_path, "agrey-style-1", [before, after], meta={"name": "grey-style"})
        self.assertEqual(mod.check_skill_invocations(path), {mod.STYLE_SKILL})

    def test_plugin_qualified_skill_names_count(self):
        """Installed as a plugin, the Skill tool names a skill `<plugin>:<skill>`."""
        path = transcript(self.tmp_path, [
            user("make a song"),
            skill(f"suno:{mod.STYLE_SKILL}"),
            agent("lyrics", "toolu_b"), agent_result("toolu_b", "launched", agent_id="a2"),
        ])
        subagent_file(self.tmp_path, "a2", [skill(f"bmad-suno-band-manager:{mod.LYRIC_SKILL}", isSidechain=True)])
        self.assertEqual(mod.check_skill_invocations(path), {mod.STYLE_SKILL, mod.LYRIC_SKILL})
        # Another plugin's skill that only ends with the name is a different skill.
        other = transcript(self.tmp_path, [user("go"), skill(f"suno:not-{mod.STYLE_SKILL}")], name="other")
        self.assertNotIn(mod.STYLE_SKILL, mod.check_skill_invocations(other))

    def test_html_escaped_return_in_a_task_notification_counts(self):
        path = transcript(self.tmp_path, [
            user("go"),
            agent("lyrics", "toolu_b"), agent_result("toolu_b", "Async agent launched", agent_id="a2"),
            notification("toolu_b", "a2", html.escape(json.dumps(LYRIC_RETURN))),
        ])
        self.assertIn("&quot;", Path(path).read_text(encoding="utf-8"))
        session = mod.scan_session(path)
        self.assertEqual(session.turns[-1].skills, {mod.LYRIC_SKILL})
        # The returned text is kept too, for the unchanged-re-show allowance.
        self.assertEqual(session.returned[mod.LYRIC_SKILL], {mod.normalize(LYRIC_RETURN["transformed_lyrics"])})

    def test_return_nested_inside_another_object_counts(self):
        path = transcript(self.tmp_path, [
            user("go"),
            agent("style", "toolu_a"),
            agent_result("toolu_a", json.dumps({"result": {"package": STYLE_RETURN}})),
        ])
        session = mod.scan_session(path)
        self.assertEqual(session.turns[-1].skills, {mod.STYLE_SKILL})
        self.assertIn(mod.normalize(STYLE_RETURN["style_prompt"]), session.returned[mod.STYLE_SKILL])

    def test_inline_sidechain_entries_count(self):
        path = transcript(self.tmp_path, [
            user("go"), agent("lyrics", "toolu_b"),
            tool_use("Read", {"file_path": f"/r/{mod.LYRIC_SKILL}/SKILL.md"}, isSidechain=True),
            user("subagent prompt text", isSidechain=True),
        ])
        self.assertIn(mod.LYRIC_SKILL, mod.check_skill_invocations(path))


# ---------------------------------------------------------------------------
# Turn scoping
# ---------------------------------------------------------------------------


class TurnScopingTests(GuardTestCase):
    def test_earlier_turn_invocation_does_not_count(self):
        path = transcript(self.tmp_path, [user("make me a song"), skill(mod.STYLE_SKILL), user("now another one")])
        self.assertEqual(mod.check_skill_invocations(path), set())

    def test_non_prompts_do_not_reset_turn(self):
        path = transcript(self.tmp_path, [
            user("make me a song"),
            skill(mod.STYLE_SKILL),
            agent_result("toolu_skill", "Launching skill"),
            {"type": "user", "isMeta": True, "message": {"content": [
                {"type": "text", "text": "Base directory for this skill: ..."}]}},
            user("<task-notification>agent finished</task-notification>",
                 origin={"kind": "task-notification"}, promptSource="system"),
            user("Another Claude session sent a message:\n<teammate-message teammate_id=\"x\">{}</teammate-message>"),
            user("Stop hook feedback: PIPELINE VIOLATION ..."),
            skill(mod.LYRIC_SKILL, "toolu_skill2"),
        ])
        self.assertEqual(mod.check_skill_invocations(path), {mod.STYLE_SKILL, mod.LYRIC_SKILL})

    def test_compaction_local_command_and_reminder_do_not_reset_turn(self):
        """Each of these lands between the skill runs and the package on a long
        session; none is the owner speaking."""
        interruptions = {
            "compact summary": user("This session is being continued from a previous conversation...",
                                    isCompactSummary=True),
            "local command": user("<local-command-stdout>ok</local-command-stdout>"),
            "system reminder": user("<system-reminder>x</system-reminder>"),
        }
        for label, entry in interruptions.items():
            with self.subTest(entry=label):
                self.assertFalse(mod.is_owner_prompt(entry))
                path = transcript(self.tmp_path, [
                    user("make me a song"),
                    skill(mod.STYLE_SKILL),
                    entry,
                    skill(mod.LYRIC_SKILL, "toolu_skill2"),
                ], name=label.replace(" ", "-"))
                self.assertEqual(mod.check_skill_invocations(path), {mod.STYLE_SKILL, mod.LYRIC_SKILL})
        # The owner's own words still start a turn.
        self.assertTrue(mod.is_owner_prompt(user("now another one")))


# ---------------------------------------------------------------------------
# Unreadable transcripts fail open (#22)
# ---------------------------------------------------------------------------


def stop_payload(message, path):
    return {"last_assistant_message": message, "transcript_path": path, "stop_hook_active": False}


class UnreadableTranscriptTests(GuardTestCase):
    def test_missing_transcript_raises_distinct_state(self):
        with self.assertRaises(mod.TranscriptUnavailable):
            mod.gather_evidence("")
        with self.assertRaises(mod.TranscriptUnavailable):
            mod.gather_evidence(str(self.tmp_path / "nope.jsonl"))

    def test_main_fails_open_without_a_transcript(self):
        for path in ("", "/nonexistent/session.jsonl"):
            with self.subTest(path=path):
                out = self.run_main(stop_payload(TAGGED_PACKAGE, path))
                self.assertEqual(out.out.strip(), "")
                self.assertIn("can't tell", out.err)

    def test_main_still_reports_order_without_a_transcript(self):
        msg = "## Your Suno Package\n### Style Prompt (v6)\n```\nx\n```\n### Lyrics\nAuto-generated by Suno\n"
        out = self.run_main(stop_payload(msg, ""))
        decision = json.loads(out.out)
        self.assertIn("PACKAGE ORDER", decision["reason"])
        self.assertNotIn("PIPELINE VIOLATION", decision["reason"])

    def test_main_fails_open_when_a_subagent_transcript_is_missing(self):
        path = transcript(self.tmp_path, [user("go"), skill(mod.STYLE_SKILL),
                                     agent("lyrics", "toolu_b"), agent_result("toolu_b", "launched", agent_id="gone")])
        out = self.run_main(stop_payload(TAGGED_PACKAGE, path))
        self.assertEqual(out.out.strip(), "")
        self.assertIn("unreadable", out.err)


# ---------------------------------------------------------------------------
# Stop hook end to end
# ---------------------------------------------------------------------------


class StopHookEndToEndTests(GuardTestCase):
    def test_main_blocks_when_pipeline_skipped(self):
        path = transcript(self.tmp_path, [user("make a song")])
        out = self.run_main(stop_payload(TAGGED_PACKAGE, path))
        decision = json.loads(out.out)
        self.assertEqual(decision["decision"], "block")
        self.assertIn(mod.STYLE_SKILL, decision["reason"])
        self.assertIn(mod.LYRIC_SKILL, decision["reason"])

    def test_main_blocks_lyrics_only_refinement_without_transformer(self):
        path = transcript(self.tmp_path, [user("add a bridge"), agent(f"invoke {mod.LYRIC_SKILL} headless", "toolu_b"),
                                     agent_result("toolu_b", "Here are the new lyrics", agent_id="a2")])
        subagent_file(self.tmp_path, "a2", [])
        decision = json.loads(self.run_main(stop_payload(LYRICS_ONLY_REFINEMENT, path)).out)
        self.assertEqual(decision["decision"], "block")
        self.assertIn(mod.LYRIC_SKILL, decision["reason"])
        self.assertNotIn(mod.STYLE_SKILL, decision["reason"])

    def test_main_silent_when_no_package(self):
        out = self.run_main(stop_payload("Just chatting, no package here.", ""))
        self.assertEqual(out.out.strip(), "")
        self.assertEqual(out.err.strip(), "")

    def test_main_passes_auto_lyrics_package_with_style_builder_this_turn(self):
        path = transcript(self.tmp_path, [user("surprise me"), skill(mod.STYLE_SKILL)])
        self.assertEqual(self.run_main(stop_payload(AUTO_LYRICS_PACKAGE, path)).out.strip(), "")

    def test_main_passes_parallel_headless_agents_returning_contract_json(self):
        path = transcript(self.tmp_path, [
            user("make a song"),
            agent("style", "toolu_a"), agent("lyrics", "toolu_b"),
            agent_result("toolu_a", fenced(STYLE_RETURN)), agent_result("toolu_b", fenced(LYRIC_RETURN)),
        ])
        self.assertEqual(self.run_main(stop_payload(TAGGED_PACKAGE, path)).out.strip(), "")

    def test_main_blocks_out_of_order_package(self):
        path = transcript(self.tmp_path, [user("go"), skill(mod.STYLE_SKILL)])
        msg = "## Your Suno Package\n### Style Prompt (v6)\n```\nx\n```\n### Lyrics\nAuto-generated by Suno\n"
        decision = json.loads(self.run_main(stop_payload(msg, path)).out)
        self.assertIn("PACKAGE ORDER", decision["reason"])
        self.assertNotIn("PIPELINE VIOLATION", decision["reason"])

    def test_stop_hook_active_is_silent(self):
        payload = {**stop_payload(TAGGED_PACKAGE, ""), "stop_hook_active": True}
        self.assertEqual(self.run_main(payload).out.strip(), "")


# ---------------------------------------------------------------------------
# Unchanged re-show of earlier pipeline output
# ---------------------------------------------------------------------------

STYLE_TEXT = "warm folk, brushed drums, close-miked tenor"
EXCLUDE_TEXT = "autotune, trap hats"
LYRICS_TEXT = "[Verse 1]\nThe porch light flickers on\n\n[Chorus]\nCome back home"


def package(style=STYLE_TEXT, exclude=EXCLUDE_TEXT, lyrics=LYRICS_TEXT):
    return (
        "## Your Suno Package\n\n"
        f"### Lyrics\n```\n{lyrics}\n```\n\n"
        f"### Style Prompt (v6)\n{len(style)}/1000 characters\n\n```\n{style}\n```\n\n"
        f"### Exclude Styles\n```\n{exclude}\n```\n\n"
        "### Settings\n- Model: v6\n"
    )


def assistant_text(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


def earlier_turn_with_returns():
    """Turn 1: both skills return through Agents, Mac presents the package."""
    style_ret = {**STYLE_RETURN, "style_prompt": STYLE_TEXT, "exclusion_prompt": EXCLUDE_TEXT}
    lyric_ret = {**LYRIC_RETURN, "transformed_lyrics": LYRICS_TEXT}
    return [
        user("make the porch song"),
        agent("style", "toolu_a"), agent("lyrics", "toolu_b"),
        agent_result("toolu_a", fenced(style_ret)), agent_result("toolu_b", fenced(lyric_ret)),
        assistant_text(package()),
    ]


class UnchangedReshowTests(GuardTestCase):
    def test_unchanged_reshow_in_a_later_turn_passes(self):
        # Extra whitespace in the re-show still matches.
        reshow = package(style="warm folk,  brushed drums,\nclose-miked tenor")
        path = transcript(self.tmp_path, earlier_turn_with_returns() + [user("show me the package again")])
        self.assertEqual(self.run_main(stop_payload(reshow, path)).out.strip(), "")

    def test_unchanged_reshow_of_presented_text_after_skill_tool_run_passes(self):
        """No JSON return: the earlier turn's presented sections count because the
        skills ran (Skill tool) in that turn."""
        path = transcript(self.tmp_path, [
            user("make it"), skill(mod.STYLE_SKILL), skill(mod.LYRIC_SKILL, "toolu_s2"),
            assistant_text(package()),
            user("harpsichord was fine, show it again"),
        ])
        self.assertEqual(self.run_main(stop_payload(package(), path)).out.strip(), "")

    def test_one_edited_word_in_the_style_prompt_blocks(self):
        edited = package(style=STYLE_TEXT.replace("warm", "cold"))
        path = transcript(self.tmp_path, earlier_turn_with_returns() + [user("make it colder")])
        decision = json.loads(self.run_main(stop_payload(edited, path)).out)
        self.assertEqual(decision["decision"], "block")
        self.assertIn(mod.STYLE_SKILL, decision["reason"])
        self.assertNotIn(mod.LYRIC_SKILL, decision["reason"])
        self.assertIn("Style Prompt", decision["reason"])

    def test_lyrics_edited_by_hand_block(self):
        edited = package(lyrics=LYRICS_TEXT.replace("[Chorus]", "[Chorus]\nOne new line"))
        path = transcript(self.tmp_path, earlier_turn_with_returns() + [user("add a line to the chorus")])
        decision = json.loads(self.run_main(stop_payload(edited, path)).out)
        self.assertEqual(decision["decision"], "block")
        self.assertIn(mod.LYRIC_SKILL, decision["reason"])
        self.assertNotIn(mod.STYLE_SKILL, decision["reason"])

    def test_swapped_lyric_word_reshown_as_a_tagged_lyrics_block_blocks(self):
        """A hand-swapped word is a changed Lyrics section: the tagged block may
        only be re-presented from a Lyric Transformer run."""
        edited = package(lyrics=LYRICS_TEXT.replace("flickers", "shivers"))
        path = transcript(self.tmp_path, earlier_turn_with_returns() + [user("swap flickers for shivers")])
        decision = json.loads(self.run_main(stop_payload(edited, path)).out)
        self.assertEqual(decision["decision"], "block")
        self.assertIn(mod.LYRIC_SKILL, decision["reason"])
        self.assertIn("Lyrics", decision["reason"])
        self.assertNotIn(mod.STYLE_SKILL, decision["reason"])

    def test_swapped_lyric_word_passes_through_the_transformer_or_as_a_bare_line(self):
        """The two ways a quick word swap gets past the guard: the transformer's
        refine run this turn, or the changed line alone (no tagged Lyrics block)."""
        swapped = LYRICS_TEXT.replace("flickers", "shivers")
        refine_return = {**LYRIC_RETURN, "transformed_lyrics": swapped}
        via_skill = transcript(self.tmp_path, earlier_turn_with_returns() + [
            user("swap flickers for shivers"),
            agent("refine", "toolu_c"), agent_result("toolu_c", fenced(refine_return)),
        ], name="via-skill")
        self.assertEqual(self.run_main(stop_payload(package(lyrics=swapped), via_skill)).out.strip(), "")
        bare = transcript(self.tmp_path, earlier_turn_with_returns() + [user("swap flickers for shivers")], name="bare")
        line_only = "Done. Verse 1, line 1 now reads:\n\n> The porch light shivers on\n\nEverything else in the package is unchanged."
        self.assertEqual(self.run_main(stop_payload(line_only, bare)).out.strip(), "")

    def test_presented_text_from_a_turn_without_the_skill_is_not_approved(self):
        """A hand-built package shown earlier doesn't become approved by being shown."""
        path = transcript(self.tmp_path, [
            user("make it"), assistant_text(package()), user("show it again"),
        ])
        decision = json.loads(self.run_main(stop_payload(package(), path)).out)
        self.assertIn(mod.STYLE_SKILL, decision["reason"])
        self.assertIn(mod.LYRIC_SKILL, decision["reason"])

    def test_only_tagged_blocks_under_a_lyrics_heading_are_lyrics(self):
        msg = f"## Take 2: the Lyrics-box test\n```\n{LYRICS_TEXT}\n```\n\nNotes:\n```\nnot lyrics at all\n```\n"
        approved = {mod.LYRIC_SKILL: {mod.normalize(LYRICS_TEXT)}, mod.STYLE_SKILL: set()}
        self.assertEqual(mod.changed_sections(msg, mod.LYRIC_SKILL, approved), [])

    def test_changed_sections_reports_only_the_edited_section(self):
        approved = {mod.STYLE_SKILL: {mod.normalize(STYLE_TEXT), mod.normalize(EXCLUDE_TEXT)}, mod.LYRIC_SKILL: set()}
        msg = package(exclude="autotune")
        self.assertEqual(mod.changed_sections(msg, mod.STYLE_SKILL, approved), ["Exclude Styles"])
        self.assertIsNone(mod.changed_sections("## Your Suno Package\nno sections", mod.STYLE_SKILL, approved))


# ---------------------------------------------------------------------------
# Dominion hook (#26)
# ---------------------------------------------------------------------------

CREED = """# Creed

## Dominion (Access Boundaries)

### Read Access
- `{project-root}/docs/` — owner docs

### Write Access
- `{project-root}/_bmad/memory/suno-agent-band-manager/` — own memory
- `docs/wip-*.md` — fragments

### Deny Zones
- `src/` — module source

## Next
"""


def write_payload(target, transcript_path, tool="Write"):
    return {"tool_name": tool, "tool_input": {"file_path": str(target)}, "transcript_path": transcript_path}


class DominionHookTests(GuardTestCase):
    def test_dominion_asks_on_a_deny_zone_write_while_mac_is_awake(self):
        root, _, awake, _ = self.make_project()
        decision = mod.run_dominion_hook(write_payload(root / "src" / "x.py", awake, "Edit"))
        out = decision["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("Deny Zone", out["permissionDecisionReason"])

    def test_dominion_asks_on_a_path_outside_write_access(self):
        root, _, awake, _ = self.make_project()
        decision = mod.run_dominion_hook(write_payload("docs/voice-context-sam.md", awake))
        self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("Write Access", decision["hookSpecificOutput"]["permissionDecisionReason"])

    def test_dominion_allows_listed_paths_and_the_sanctum(self):
        root, sanctum, awake, _ = self.make_project()
        self.assertIsNone(mod.run_dominion_hook(write_payload(root / "docs" / "wip-song.md", awake)))
        self.assertIsNone(mod.run_dominion_hook(write_payload(sanctum / "memory" / "work" / "current.md", awake)))

    def test_dominion_skill_tool_activation_counts_as_awake(self):
        root, _, _, _ = self.make_project()
        via_skill = _write(self.tmp_path / "skill.jsonl", [user("talk to Mac"), skill(mod.AGENT_SKILL)])
        self.assertIsNotNone(mod.run_dominion_hook(write_payload(root / "src" / "x.py", via_skill)))

    def test_dominion_plugin_qualified_activation_counts_as_awake(self):
        root, _, _, _ = self.make_project()
        via_skill = _write(self.tmp_path / "plugin-skill.jsonl", [user("talk to Mac"), skill(f"suno:{mod.AGENT_SKILL}")])
        self.assertIsNotNone(mod.run_dominion_hook(write_payload(root / "src" / "x.py", via_skill)))
        via_command = _write(self.tmp_path / "plugin-command.jsonl", [
            user(f"<command-message>suno:{mod.AGENT_SKILL}</command-message>\n"
                 f"<command-name>/suno:{mod.AGENT_SKILL}</command-name>")])
        self.assertIsNotNone(mod.run_dominion_hook(write_payload(root / "src" / "x.py", via_command)))

    def test_dominion_silent_when_mac_is_not_awake(self):
        root, _, _, asleep = self.make_project()
        self.assertIsNone(mod.run_dominion_hook(write_payload(root / "src" / "x.py", asleep)))

    def test_dominion_ignores_other_tools(self):
        root, _, awake, _ = self.make_project()
        self.assertIsNone(mod.run_dominion_hook({"tool_name": "Read", "tool_input": {"file_path": str(root / "src/x")},
                                      "transcript_path": awake}))

    def test_dominion_fails_open_without_sanctum(self):
        root, sanctum, awake, _ = self.make_project()
        (sanctum / "CREED.md").unlink()
        with redirect_stderr(io.StringIO()) as err:
            self.assertIsNone(mod.run_dominion_hook(write_payload(root / "src" / "x.py", awake)))
        self.assertIn("CREED.md", err.getvalue())

    def test_dominion_fails_open_without_validate_path(self):
        root, _, awake, _ = self.make_project()
        empty = self.tmp_path / "no-scripts"
        empty.mkdir()
        with redirect_stderr(io.StringIO()) as err:
            self.assertIsNone(mod.run_dominion_hook(write_payload(root / "src" / "x.py", awake), script_dir=empty))
        self.assertIn("validate_path.py", err.getvalue())

    def test_dominion_fails_open_without_transcript(self):
        root, _, _, _ = self.make_project()
        with redirect_stderr(io.StringIO()) as err:
            self.assertIsNone(mod.run_dominion_hook(write_payload(root / "src" / "x.py", "")))
        self.assertIn("can't tell", err.getvalue())

    def test_dominion_main_prints_decision(self):
        root, _, awake, _ = self.make_project()
        out = self.run_main(write_payload(root / "src" / "x.py", awake),
                       argv=("pipeline_guard.py", "--dominion"))
        self.assertEqual(json.loads(out.out)["hookSpecificOutput"]["permissionDecision"], "ask")


class DominionAreaTests(GuardTestCase):
    """Write areas from the merged [[agent.dominion]] customization widen the creed's lists."""

    def skill_with(self, toml_text):
        """A stand-in skill folder: validate_path.py beside a customize.toml holding toml_text."""
        skill_root = self.tmp_path / "skill"
        scripts = skill_root / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "validate_path.py").write_bytes((SCRIPTS_DIR / "validate_path.py").read_bytes())
        (scripts / "_sanctum_seed.py").write_bytes((SCRIPTS_DIR / "_sanctum_seed.py").read_bytes())
        (skill_root / "customize.toml").write_text(toml_text, encoding="utf-8")
        return scripts

    AREAS = (
        '[[agent.dominion]]\nid = "songbook"\npath = "{project-root}/docs/songbook"\naccess = "write"\n\n'
        '[[agent.dominion]]\nid = "docs"\npath = "{project-root}/docs"\naccess = "read"\n\n'
        '[[agent.dominion]]\nid = "source"\npath = "{project-root}/src"\naccess = "write"\n'
    )

    def test_shipped_write_area_allows_a_write_the_creed_does_not_list(self):
        root, _, awake, _ = self.make_project()
        scripts = self.skill_with(self.AREAS)
        self.assertIsNone(mod.run_dominion_hook(
            write_payload(root / "docs" / "songbook" / "band" / "song.md", awake), script_dir=scripts))

    def test_read_area_does_not_allow_a_write(self):
        root, _, awake, _ = self.make_project()
        scripts = self.skill_with(self.AREAS)
        decision = mod.run_dominion_hook(write_payload(root / "docs" / "notes.md", awake), script_dir=scripts)
        self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_creed_deny_zone_wins_over_a_write_area(self):
        root, _, awake, _ = self.make_project()
        scripts = self.skill_with(self.AREAS)
        decision = mod.run_dominion_hook(write_payload(root / "src" / "x.py", awake), script_dir=scripts)
        self.assertIn("Deny Zone", decision["hookSpecificOutput"]["permissionDecisionReason"])

    def test_overrides_replace_by_id_and_retire(self):
        root, _, awake, _ = self.make_project()
        scripts = self.skill_with(self.AREAS)
        custom = root / "_bmad" / "custom"
        custom.mkdir(parents=True)
        (custom / f"{mod.AGENT_SKILL}.toml").write_text(
            '[[agent.dominion]]\nid = "songbook"\npath = "{project-root}/music/songbook"\naccess = "write"\n'
            '\n[[agent.dominion]]\nid = "stems"\npath = "stems"\naccess = "write"\n', encoding="utf-8")
        (custom / f"{mod.AGENT_SKILL}.user.toml").write_text(
            '[[agent.dominion]]\nid = "stems"\npath = "stems"\naccess = "write"\nretired = true\n', encoding="utf-8")
        areas = {a["id"]: a for a in mod.dominion_areas(root.resolve(), scripts)}
        self.assertEqual(areas["songbook"]["path"], (root / "music" / "songbook").resolve())
        self.assertNotIn("stems", areas)
        self.assertIsNone(mod.run_dominion_hook(write_payload(root / "music" / "songbook" / "a.md", awake),
                                                script_dir=scripts))
        for target in (root / "docs" / "songbook" / "a.md", root / "stems" / "a.wav"):
            self.assertIsNotNone(mod.run_dominion_hook(write_payload(target, awake), script_dir=scripts), target)

    def test_unparseable_customization_falls_back_to_the_creed(self):
        root, _, awake, _ = self.make_project()
        scripts = self.skill_with("[[agent.dominion]\nnot toml")
        self.assertEqual(mod.dominion_areas(root.resolve(), scripts), [])
        self.assertIsNone(mod.run_dominion_hook(write_payload(root / "docs" / "wip-song.md", awake), script_dir=scripts))
        decision = mod.run_dominion_hook(write_payload(root / "docs" / "songbook" / "a.md", awake), script_dir=scripts)
        self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_shipped_customization_names_the_keeper_areas(self):
        """The skill's own customize.toml: songbook, analysis and audio are write areas, docs read."""
        root, _, awake, _ = self.make_project()
        areas = {a["id"]: a["access"] for a in mod.dominion_areas(root.resolve())}
        self.assertEqual(areas, {"songbook": "write", "audio-analysis": "write", "audio": "write",
                                 "band-profiles": "read", "docs": "read"})
        self.assertIsNone(mod.run_dominion_hook(write_payload(root / "docs" / "audio" / "band" / "a.wav", awake)))
        self.assertIsNotNone(mod.run_dominion_hook(write_payload(root / "docs" / "band-profiles" / "b.yaml", awake)))


# --- the packages shard of the owner's preferences must be read before a package ---


class AmbientEnvironmentTests(unittest.TestCase):
    def test_guard_tests_do_not_inherit_the_ambient_project_dir(self):
        """With $CLAUDE_PROJECT_DIR naming a project that has the packages shard,
        a Stop-hook test that sets no project still sees none."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "ambient"
            (root / "_bmad").mkdir(parents=True)
            (root / "docs").mkdir()
            (root / "docs" / "mac-preferences-packages.md").write_text("# package rules\n", encoding="utf-8")
            with patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": str(root)}):
                result = unittest.TestResult()
                StopHookEndToEndTests("test_main_passes_auto_lyrics_package_with_style_builder_this_turn").run(result)
                self.assertEqual(result.testsRun, 1)
                self.assertEqual(result.failures + result.errors, [])
                # The ambient value is back once the test has cleaned up.
                self.assertEqual(os.environ["CLAUDE_PROJECT_DIR"], str(root))


class PackagesShardTests(GuardTestCase):
    def test_package_without_reading_the_packages_shard_blocks(self):
        self.project_with_shard()
        path = transcript(self.tmp_path, [user("make the song"), skill(mod.STYLE_SKILL), skill(mod.LYRIC_SKILL, use_id="toolu_l")])
        decision = mod.run_stop_hook({"last_assistant_message": TAGGED_PACKAGE, "transcript_path": path})
        self.assertTrue(decision)
        self.assertIn("PREFERENCES NOT LOADED", decision["reason"])
        self.assertNotIn("PIPELINE VIOLATION", decision["reason"])

    def test_package_after_reading_the_shard_in_any_turn_passes(self):
        root = self.project_with_shard()
        path = transcript(self.tmp_path, [
            user("wake up"),
            tool_use("Read", {"file_path": str(root / "docs" / "mac-preferences-packages.md")}, use_id="toolu_r"),
            user("make the song"), skill(mod.STYLE_SKILL), skill(mod.LYRIC_SKILL, use_id="toolu_l"),
        ])
        self.assertIsNone(mod.run_stop_hook({"last_assistant_message": TAGGED_PACKAGE, "transcript_path": path}))

    def test_no_shard_in_the_project_means_no_preferences_check(self):
        root = self.tmp_path / "proj"
        (root / "_bmad").mkdir(parents=True)
        self.setenv("CLAUDE_PROJECT_DIR", str(root))
        path = transcript(self.tmp_path, [user("make the song"), skill(mod.STYLE_SKILL), skill(mod.LYRIC_SKILL, use_id="toolu_l")])
        self.assertIsNone(mod.run_stop_hook({"last_assistant_message": TAGGED_PACKAGE, "transcript_path": path}))


PLACEMENT_MSG = (
    "### Recommended Playlist Placement\n\n"
    "- **Slot #2** (between Just Human [8B] -> Smart Enough [8A] -> Passive Regressive [8B])\n"
    "- Tempo: 85.7 -> 74.8 -> 83.3 BPM\n"
)

ANALYSIS_MSG = (
    "### Audio Analysis\n\n"
    "- Tempo: 74.8 BPM\n"
    "- Loudness: -14.2 LUFS integrated, LRA 6.4 LU\n"
    "- Key: A minor (8A)\n"
)


class SpecialistSkillGuardTests(GuardTestCase):
    def test_placement_without_sequencer_blocks(self):
        path = transcript(self.tmp_path, [user("where should Smart Enough go?")])
        decision = mod.run_stop_hook({"last_assistant_message": PLACEMENT_MSG, "transcript_path": path})
        self.assertTrue(decision)
        self.assertIn("SKILL BYPASS VIOLATION", decision["reason"])
        self.assertIn(mod.SEQUENCER_SKILL, decision["reason"])

    def test_placement_with_sequencer_skill_passes(self):
        path = transcript(self.tmp_path, [user("where should Smart Enough go?"), skill(mod.SEQUENCER_SKILL)])
        self.assertIsNone(mod.run_stop_hook({"last_assistant_message": PLACEMENT_MSG, "transcript_path": path}))

    def test_placement_with_sequencer_script_in_main_bash_passes(self):
        path = transcript(self.tmp_path, [
            user("where should Smart Enough go?"),
            tool_use("Bash", {"command": "uv run .agents/skills/suno-playlist-sequencer/scripts/playlist_sequencing_data.py --playlist docs/lv.yaml"}),
        ])
        self.assertIsNone(mod.run_stop_hook({"last_assistant_message": PLACEMENT_MSG, "transcript_path": path}))

    def test_analysis_report_without_analysis_skill_blocks(self):
        path = transcript(self.tmp_path, [user("measure this take")])
        decision = mod.run_stop_hook({"last_assistant_message": ANALYSIS_MSG, "transcript_path": path})
        self.assertTrue(decision)
        self.assertIn("SKILL BYPASS VIOLATION", decision["reason"])
        self.assertIn(mod.FEEDBACK_SKILL, decision["reason"])

    def test_analysis_report_with_feedback_skill_script_passes(self):
        path = transcript(self.tmp_path, [
            user("measure this take"),
            tool_use("Bash", {"command": "uv run .agents/skills/suno-feedback-elicitor/scripts/analyze_audio.py docs/audio/song.mp3"}),
        ])
        self.assertIsNone(mod.run_stop_hook({"last_assistant_message": ANALYSIS_MSG, "transcript_path": path}))

    def test_analysis_report_with_sequencer_skill_passes(self):
        path = transcript(self.tmp_path, [user("run catalog analysis"), skill(mod.SEQUENCER_SKILL)])
        self.assertIsNone(mod.run_stop_hook({"last_assistant_message": ANALYSIS_MSG, "transcript_path": path}))

    def test_casual_chat_mentioning_bpm_does_not_false_positive(self):
        path = transcript(self.tmp_path, [user("what tempo should we try?")])
        msg = "I'd try a slow 78 BPM pulse in A minor for a quiet kitchen-table feel."
        self.assertIsNone(mod.run_stop_hook({"last_assistant_message": msg, "transcript_path": path}))


# ---------------------------------------------------------------------------
# Antigravity (--host agy)
# ---------------------------------------------------------------------------


def agy_step(i, kind, content="", calls=None):
    step = {"step_index": i, "source": "MODEL" if kind == "PLANNER_RESPONSE" else "SYSTEM",
            "type": kind, "status": "DONE", "content": content}
    if kind == "USER_INPUT":
        step["source"] = "USER_EXPLICIT"
        step["content"] = f"<USER_REQUEST>\n{content}\n</USER_REQUEST>\n<ADDITIONAL_METADATA>x</ADDITIONAL_METADATA>"
    if calls:
        # Antigravity logs each argument JSON-encoded.
        step["tool_calls"] = [{"name": n, "args": {k: json.dumps(v) for k, v in a.items()}} for n, a in calls]
    return step


SKILLS_ROOT = "/proj/.agents/skills"


class AgyHostTests(GuardTestCase):
    def agy_stop(self, steps, **extra):
        path = transcript(self.tmp_path, steps, name="agy")
        payload = {"conversationId": "c1", "transcriptPath": path, "hookEventName": "Stop",
                   "terminationReason": "NO_TOOL_CALL", "continuationActive": False,
                   "cwd": str(self.tmp_path), **extra}
        out = self.run_main(payload, argv=("pipeline_guard.py", "--host", "agy")).out
        return json.loads(out)

    def test_a_package_without_the_skills_is_sent_back(self):
        decision = self.agy_stop([
            agy_step(0, "USER_INPUT", "build the package"),
            agy_step(1, "PLANNER_RESPONSE", TAGGED_PACKAGE),
        ])
        self.assertEqual(decision["decision"], "continue")
        self.assertIn("PIPELINE VIOLATION", decision["reason"])
        self.assertEqual(set(decision), {"decision", "reason"})  # Antigravity parses its output strictly

    def test_skills_read_in_the_turn_count_as_run(self):
        decision = self.agy_stop([
            agy_step(0, "USER_INPUT", "build the package"),
            agy_step(1, "PLANNER_RESPONSE", "", [
                ("read_file", {"Path": f"{SKILLS_ROOT}/{mod.STYLE_SKILL}/SKILL.md"}),
                ("read_file", {"Path": f"{SKILLS_ROOT}/{mod.LYRIC_SKILL}/SKILL.md"})]),
            agy_step(2, "GENERIC", "file contents"),
            agy_step(3, "PLANNER_RESPONSE", TAGGED_PACKAGE),
        ])
        self.assertEqual(decision, {})

    def test_subagents_are_followed_into_their_logged_transcripts(self):
        sub = transcript(self.tmp_path, [
            agy_step(0, "USER_INPUT", "run it"),
            agy_step(1, "PLANNER_RESPONSE", "", [
                ("read_file", {"Path": f"{SKILLS_ROOT}/{mod.STYLE_SKILL}/SKILL.md"}),
                ("run_command", {"CommandLine": f"uv run {SKILLS_ROOT}/{mod.LYRIC_SKILL}/scripts/validate_lyrics.py x"})]),
        ], name="sub")
        decision = self.agy_stop([
            agy_step(0, "USER_INPUT", "build the package"),
            agy_step(1, "PLANNER_RESPONSE", "", [("invoke_subagent", {"Prompt": "run the skills"})]),
            agy_step(2, "GENERIC", f'Created the following subagent:\n{{"logAbsoluteUri":  "file://{sub}"}}'),
            agy_step(3, "PLANNER_RESPONSE", TAGGED_PACKAGE),
        ])
        self.assertEqual(decision, {})

    def test_a_subagent_reporting_back_in_a_later_turn_is_followed(self):
        brain = self.tmp_path / "brain"
        sid = "0f0e0d0c-1111-4222-8333-944455556666"
        log = brain / sid / ".system_generated" / "logs" / "transcript.jsonl"
        _write(log, [agy_step(0, "PLANNER_RESPONSE", "", [
            ("read_file", {"Path": f"{SKILLS_ROOT}/{mod.STYLE_SKILL}/SKILL.md"}),
            ("read_file", {"Path": f"{SKILLS_ROOT}/{mod.LYRIC_SKILL}/SKILL.md"})])])
        with patch.object(mod, "AGY_BRAIN", brain):
            decision = self.agy_stop([
                agy_step(0, "USER_INPUT", "build the package"),
                agy_step(1, "USER_INPUT", "a side question while it runs"),
                agy_step(2, "SYSTEM_MESSAGE", f"[Message] sender={sid} priority=HIGH content=done"),
                agy_step(3, "PLANNER_RESPONSE", TAGGED_PACKAGE),
            ])
        self.assertEqual(decision, {})

    def test_a_continued_or_errored_stop_is_left_alone(self):
        steps = [agy_step(0, "USER_INPUT", "go"), agy_step(1, "PLANNER_RESPONSE", TAGGED_PACKAGE)]
        self.assertEqual(self.agy_stop(steps, continuationActive=True), {})
        self.assertEqual(self.agy_stop(steps, terminationReason="ERROR"), {})

    def test_dominion_asks_in_antigravity_shape(self):
        root, _, _, _ = self.make_project()
        awake = transcript(self.tmp_path, [agy_step(0, "USER_INPUT", "/suno-agent-band-manager is a [Slash Command]")], name="agy-awake")
        payload = {"conversationId": "c1", "transcriptPath": awake, "hookEventName": "PreToolUse",
                   "toolCall": {"id": "t", "name": "edit_file", "args": {"Path": json.dumps(str(root / "src" / "x.py"))}},
                   "cwd": str(root)}
        out = json.loads(self.run_main(payload, argv=("pipeline_guard.py", "--host", "agy", "--dominion")).out)
        self.assertEqual(out["decision"], "ask")
        self.assertIn("Deny Zone", out["reason"])
        payload["toolCall"]["name"] = "run_command"
        self.assertEqual(json.loads(self.run_main(payload, argv=("pipeline_guard.py", "--host", "agy", "--dominion")).out), {})


# ---------------------------------------------------------------------------
# Suno Reference Rule
# ---------------------------------------------------------------------------

REF = "/proj/.claude/skills/suno-agent-band-manager/references/STUDIO-EDITOR-REFERENCE.md"
EDITOR_CLAIM = "On Pro the Song Editor works on one song at a time. Joining two songs is Studio, which is Premier only."
UNSURE = "The Suno web editor might join them, but I can't drive it from here and don't know for sure that it can."
MAC = f"<command-message>{mod.AGENT_SKILL}</command-message>\n<command-name>/{mod.AGENT_SKILL}</command-name>"


class SunoReferenceRuleTests(GuardTestCase):
    def stop(self, entries, message):
        path = transcript(self.tmp_path, entries)
        out = self.run_main(stop_payload(message, path)).out.strip()
        return json.loads(out) if out else None

    def test_a_capability_claim_without_a_reference_is_blocked(self):
        decision = self.stop([user("can I join these two?")], EDITOR_CLAIM)
        self.assertEqual(decision["decision"], "block")
        self.assertIn("SUNO REFERENCE RULE", decision["reason"])
        self.assertIn("STUDIO-EDITOR-REFERENCE.md", decision["reason"])

    def test_i_dont_know_about_suno_is_blocked(self):
        decision = self.stop([user("so what now")], UNSURE)
        self.assertIn("SUNO REFERENCE RULE", decision["reason"])

    def test_a_suno_question_is_blocked_even_when_the_answer_claims_nothing(self):
        decision = self.stop([user("Can the Suno Song Editor join two songs?")], "Good question, let me think.")
        self.assertIn("the owner asked a Suno question", decision["reason"])

    def test_reading_a_reference_this_turn_passes(self):
        for opened in (tool_use("Read", {"file_path": REF}),
                       tool_use("Bash", {"command": f"grep -n Studio {REF}"}),
                       tool_use("Grep", {"pattern": "Crop", "path": "/p/suno-feedback-elicitor/references/technical-resolution.md"}),
                       tool_use("Read", {"file_path": "/proj/docs/suno-v6-research.md"})):
            with self.subTest(opened=opened):
                self.assertIsNone(self.stop([user("can I join these two?"), opened], EDITOR_CLAIM))

    def test_a_reference_read_in_an_earlier_turn_does_not_count(self):
        decision = self.stop([user("first"), tool_use("Read", {"file_path": REF}), user("can I join these?")], EDITOR_CLAIM)
        self.assertEqual(decision["decision"], "block")

    def test_a_subagent_reading_the_reference_counts(self):
        entries = [user("can I join these two?"), agent("look it up", "toolu_r"),
                   agent_result("toolu_r", "Studio is Premier only", agent_id="r1")]
        subagent_file(self.tmp_path, "r1", [tool_use("Read", {"file_path": REF})])
        self.assertIsNone(self.stop(entries, EDITOR_CLAIM))

    def test_writing_a_reference_is_not_reading_it(self):
        decision = self.stop([user("can I join?"), tool_use("Edit", {"file_path": REF})], EDITOR_CLAIM)
        self.assertEqual(decision["decision"], "block")

    def test_ordinary_messages_pass(self):
        for message in ("Both takes are back; the seam lands at 0:59.",
                        "You can open the editor and run the tests now.",
                        "Done.\n```\nYou can't join songs in Suno\n```\n"):
            with self.subTest(message=message):
                self.assertIsNone(self.stop([user("thanks")], message))

    def test_everyday_words_count_once_mac_is_awake(self):
        claim = "An Extend can only grow forward from one recording."
        self.assertIsNone(self.stop([user("ok")], claim))
        decision = self.stop([user(MAC), user("ok")], claim)
        self.assertIn("SUNO REFERENCE RULE", decision["reason"])

    def test_an_everyday_word_about_another_service_is_not_a_suno_claim(self):
        for claim in ("- **Downloads:** GitHub can't give a real count.",
                      "npm can't show downloads for a git install."):
            with self.subTest(claim=claim):
                self.assertIsNone(self.stop([user(MAC), user("any new stars?")], claim))
        decision = self.stop([user(MAC), user("ok")], "Suno can't count GitHub downloads, only its own.")
        self.assertIn("SUNO REFERENCE RULE", decision["reason"])  # Suno named: still a claim

    def test_a_second_stop_is_not_blocked_again(self):
        path = transcript(self.tmp_path, [user("can I join?")])
        payload = {**stop_payload(EDITOR_CLAIM, path), "stop_hook_active": True}
        self.assertEqual(self.run_main(payload).out.strip(), "")

    def test_no_transcript_fails_open(self):
        out = self.run_main(stop_payload(EDITOR_CLAIM, ""))
        self.assertEqual(out.out.strip(), "")
        self.assertIn("no reference check", out.err)

    def test_the_rule_adds_to_a_package_violation(self):
        decision = self.stop([user("Can the Suno editor crop it? then make the song")], TAGGED_PACKAGE + "\n" + EDITOR_CLAIM)
        self.assertIn("PIPELINE VIOLATION", decision["reason"])
        self.assertIn("SUNO REFERENCE RULE", decision["reason"])


class PromptReminderTests(GuardTestCase):
    def prompt(self, text, entries=None):
        path = transcript(self.tmp_path, entries or [user("hi")])
        out = self.run_main({"prompt": text, "transcript_path": path}, argv=("pipeline_guard.py", "--prompt")).out.strip()
        return json.loads(out) if out else None

    def test_a_suno_question_gets_the_reminder(self):
        decision = self.prompt("Can the Suno Song Editor join two songs?")
        self.assertEqual(decision["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("STUDIO-EDITOR-REFERENCE.md", decision["hookSpecificOutput"]["additionalContext"])

    def test_other_prompts_are_silent(self):
        self.assertIsNone(self.prompt("Approved"))
        self.assertIsNone(self.prompt("can you fix the editor test?"))

    def test_task_notifications_are_not_the_owner_asking(self):
        for text in ("<task-notification>\n<result>Can the Suno editor join songs?</result>\n</task-notification>",
                     "[SYSTEM NOTIFICATION - NOT USER INPUT]\n<task-notification>Suno review done?</task-notification>"):
            with self.subTest(text=text[:30]):
                self.assertIsNone(self.prompt(text))

    def test_everyday_words_count_once_mac_is_awake(self):
        self.assertIsNone(self.prompt("does an Extend keep the tempo?"))
        self.assertIsNotNone(self.prompt("does an Extend keep the tempo?", [user(MAC)]))

    def test_a_question_about_another_service_gets_no_reminder(self):
        self.assertIsNone(self.prompt("Any new stars or downloads since our v5.2 release?", [user(MAC)]))
        self.assertIsNone(self.prompt("did the GitHub uploads finish?", [user(MAC)]))
        self.assertIsNotNone(self.prompt("can I get stem downloads on Pro?", [user(MAC)]))

    def test_antigravity_gets_no_prompt_hook(self):
        out = self.run_main({"prompt": "Can Suno join songs?"}, argv=("pipeline_guard.py", "--host", "agy", "--prompt")).out
        self.assertEqual(json.loads(out), {})


class AgyReferenceRuleTests(AgyHostTests):
    def test_a_claim_is_sent_back_in_antigravity_shape(self):
        decision = self.agy_stop([agy_step(0, "USER_INPUT", "can I join them?"), agy_step(1, "PLANNER_RESPONSE", EDITOR_CLAIM)])
        self.assertEqual(decision["decision"], "continue")
        self.assertIn("SUNO REFERENCE RULE", decision["reason"])

    def test_a_reference_read_passes(self):
        decision = self.agy_stop([
            agy_step(0, "USER_INPUT", "can I join them?"),
            agy_step(1, "PLANNER_RESPONSE", "", [("read_file", {"Path": REF})]),
            agy_step(2, "GENERIC", "file contents"),
            agy_step(3, "PLANNER_RESPONSE", EDITOR_CLAIM),
        ])
        self.assertEqual(decision, {})


if __name__ == "__main__":
    unittest.main()
