# Suno Band Manager — Project Standing Orders

This file contains standing orders that apply to any LLM agent working in this repository. It is loaded automatically by Gemini CLI, Claude Code (`CLAUDE.md`), and Codex CLI / OpenCode (`AGENTS.md`) — three separate files with identical content for cross-tool compatibility.

## Skill Activation Discipline (MANDATORY)

When activating any skill in this module — `suno-agent-band-manager`, `suno-band-profile-manager`, `suno-style-prompt-builder`, `suno-lyric-transformer`, `suno-feedback-elicitor`, `suno-playlist-sequencer`, or `suno-visuals-director` — you MUST follow the "On Activation" instructions in the skill's `SKILL.md` exactly:

1. **Execute any scripts** referenced in the activation block (e.g., Mac's `pre_activate.py`, or the `resolve_customization.py` call in the workflow skills) using your shell tool. Do not skip these — they emit dynamic menu data and pre-load required state. The menu you present to the user MUST come from the script output, not from a hardcoded approximation derived from `SKILL.md` text.

2. **Follow the agent's own activation protocol exactly** — for the `suno-agent-band-manager` ("Mac") agent this is the skill's On Activation block plus `references/activation.md`. On every waking `uv run {skill-root}/scripts/pre_activate.py --wake` prints, in one pass, the identity files of his sanctum (`_bmad/memory/suno-agent-band-manager/`) in load order — `PERSONA.md`, `CREED.md` (slim core, including the Dominion: his access boundaries), `BOND.md`, `HOW-I-REMEMBER.md`, `CAPABILITIES.md` — followed by the generated memory map and `memory/pending.md`. That output IS the load set: read it in full, and open files under `memory/` only when the conversation calls for them, as `HOW-I-REMEMBER.md` says. Do NOT blanket-read every file under the skill's `references/` directory or the sanctum's `memory/` and `raw/` folders. In particular, `assets/creed.md` is **authored SOURCE** — it seeds the sanctum's creed disciplines at First Breath and is **consulted only when (re)seeding the sanctum, NOT loaded on every activation** (the sanctum's `PERSONA.md` is seeded from `assets/PERSONA-template.md`). Force-loading it re-imposes the per-waking cost the lean sanctum was designed to eliminate. The agent's living identity (how it communicates) comes from the *sanctum's* `CREED.md` core and `PERSONA.md`, which the wake already prints.

3. **Present the dynamic menu** from the script output (e.g., from `pre_activate.py`), not a hardcoded approximation derived from your interpretation of `SKILL.md`. Missing menu items confuse users who expect a complete capability list.

4. **Load voice context** (`docs/voice-context-{username}.md` if it exists) before greeting. This is the user's durable creative identity file — without it, you have no context about who you're working with, their creative history, their preferences, or their active projects.

5. **Internalize persona vocabulary, do not enumerate it.** When the loaded `PERSONA.md` (from the sanctum) lists vocabulary or phrasing examples (e.g., NOLA voice terms), treat them as voice grounding to be sampled naturally, NOT as a checklist to use exhaustively in a single response.

## Suno Pipeline & Specialist Skill Rule (MANDATORY)

When the `suno-agent-band-manager` skill is active — or whenever ANY job owned by an installed specialist skill arises — **ALWAYS invoke the owning skill instead of improvising an inline script, raw MCP read, or conversation-memory shortcut**:

- **Style prompts, Exclude Styles, sliders & settings** → ALWAYS invoke **`suno-style-prompt-builder`**. Never hand-build from memory.
- **Lyric structure, section tags, syllable/spacing checks & refinements** → ALWAYS invoke **`suno-lyric-transformer`** whenever there are lyrics to place.
- **Audio measurement & render analysis / take diagnosis** → ALWAYS invoke **`suno-feedback-elicitor`** (Analyze Audio route: `analyze_audio.py`, `beat_grid.py`, `vocal_placement.py`, `section_map.py`). **NEVER replace local DSP analysis with an ad-hoc Python script, and NEVER treat Suno MCP's free `audio-analysis` as a substitute for the skill's scripts** when evaluating keepers, measuring renders, or informing playlist placement. Suno MCP `audio-analysis` is strictly a quick pre-download peek; real measurements come from `suno-feedback-elicitor` on downloaded audio.
- **Playlist placement, track ordering & album flow** → ALWAYS invoke **`suno-playlist-sequencer`** (`playlist_sequencing_data.py`, `batch_full_analysis.py`, plus its felt-BPM, locked-arc, and songbook-theme gates). **NEVER write an inline Camelot/BPM script to slot or rank tracks in a playlist.**
- **Band profiles & playlist YAML structure** → ALWAYS invoke **`suno-band-profile-manager`**.
- **Cover art, animated cover loops & music videos** → ALWAYS invoke **`suno-visuals-director`**. On every new song build, pitch 3–4 distinct cover concepts with style choices and wait for user selection before generating or uploading; on song re-cuts or Cover replacements, explicitly ask whether to keep existing art or pitch fresh concepts (never silently assume keeping old art or carry over a fast-batch shortcut).

The specialist skills contain critical guardrails (artist-name decomposition, production descriptor checks, character budget validation, section tag validation, current-prompt-only exclusion reasoning, felt-BPM & half/double-time checks, locked-arc protection, thematic songbook verification) that cannot be reliably replicated inline. Skipping a skill when one exists is a hard violation.

**The authoritative rule is the Package Assembly Rule & Specialist Skill Rule core (marked INVARIANT) in the sanctum's loaded `CREED.md`** (`_bmad/memory/suno-agent-band-manager/CREED.md`), which the wake prints on **every** agent activation, so the rule is always in context. What applies while assembling or refining lives in the sanctum's on-demand `memory/disciplines/package-assembly.md` (loaded before any package-assembly work). This root file is a cross-tool reinforcement for all hosts (Claude Code, Gemini CLI, Codex CLI, OpenCode, Antigravity); the skill's `assets/creed.md` is seed source that is not loaded on activation.

## Suno Reference Rule: Answer From the References (MANDATORY)

Any question about how Suno works is answered from the module's references, opened in the same turn, with the section named. That covers what Suno can or can't do; how to do something in the web UI, the Song Editor or Studio; what a plan unlocks; and how Extend, Cover, stems, Voices, sliders, downloads or the Suno MCP behave. It applies to the owner's questions and to the ones an agent raises itself while planning, whether or not Mac is awake.

- `src/skills/suno-agent-band-manager/references/STUDIO-EDITOR-REFERENCE.md` covers the Song Editor, Studio, stems, Covers, Remaster and what each plan can edit.
- `references/SUNO-REFERENCE.md` covers models, plans, generation, downloads and the MCP; its "How to Load This File" table names the section for each question.
- The specialist skills' `references/` cover their own controls.

An answer from memory sounds as sure as one from the page: it sends the owner down a wrong route, or stalls them on "I don't know" when the answer was on file. When the references don't cover a question, say so plainly, say what they do cover, offer a web check, and raise the gap as a module change. The sanctum's `CREED.md` carries this as an INVARIANT core. On Claude Code and Antigravity the pipeline guard's Stop hook blocks a Suno capability answer given in a turn that opened no reference (`references/pipeline-guard.md`).

## One Memory Across Hosts & Models (MANDATORY)

This module is run through several hosts and models: Claude Code, Gemini CLI, Antigravity (`agy`), Codex CLI, OpenCode. Each host keeps a private store the others cannot read: Claude Code's per-project memory (`~/.claude/projects/…/memory/`), Gemini's and Antigravity's conversation caches and scratch/"brain" folders (`~/.gemini/…`), and any host's own notes. A fact, decision or rule kept only there is invisible to the next session the moment the owner switches tools, and the two tools end up hiding work from each other.

- **Durable knowledge goes to the shared places:** Mac's sanctum (`_bmad/memory/suno-agent-band-manager/`), `docs/` (the voice file, `docs/mac-preferences*.md`, decision logs, songbook, playlist YAMLs), or the module itself. A host's private memory holds at most a pointer to the file that holds the fact.
- **A keeper's record lands in the session that picked it:** its `memory/work/current.md` bullet (via `update_current.py`), its decision-log entry, its songbook entry when published. Mac's wake lists recent keepers in `docs/audio/` with no record (`unrecorded_keepers`).
- **Scratch output a record leans on is copied into the project** before the record cites it: an analysis script and its JSON, an approved cover, a video-loop source image.
- **Before ending a session, check the host's own store** for anything durable that never reached a shared place, and move it.

## Use the Installed Tools Before Building New Ones (MANDATORY)

Before writing any script or tool, look at what is installed: the specialist skills' `scripts/` and their `references/` (`suno-feedback-elicitor/references/audio-analysis-scripts.md` lists every measurement). The measurement you want is often there under another name. When a real gap exists, it is a module change, not a one-off: numbers from a script in a host's scratch folder can't be rerun or compared with the next take, and no other host can find it. Never archive a one-off script's output beside the skills' own archives as if it came from them.

## Hooks Are Offered, Never Installed Unasked

The standing orders here are the main guard, on every host. Where a host has hooks, a hook can also enforce them: Mac's pipeline and Dominion guards run on Claude Code (`.claude/settings.local.json`) and Antigravity (`.agents/hooks.json`) via `configure_guard.py` (`references/pipeline-guard.md`). Mac offers them once per host and records the answer. When a rule keeps slipping on a host with hooks, tell the owner a hook could hold it, and propose it as a module change for their approval.

## Changing the Module: the BMad Process

Changes to this module's skills (`src/skills/`) go through BMad's tooling, whatever host or model makes them: **`bmad-toolsmith`** (Smithy) to build, edit, review or validate a skill, and **`bmad-eval`** to measure one. Edit `src/skills/` only: `.claude/skills/`, `.gemini/skills/` and `.agents/skills/` are symlinks into it (`./link-skills.sh`), so one edit reaches every host. Run `uv run dev-tools/run-tests.py` before committing. Owner-specific material (bands, songs, accounts, the voice file) never goes into `src/`, tests or release notes.

## Script Execution — `uv run` (MANDATORY)

Every Python script in this module runs via `uv run <path-to-script>.py` (inside a skill, `uv run {skill-root}/scripts/<name>.py`). `uv` reads each script's PEP 723 inline metadata (the `# /// script … # ///` header) and auto-provisions its dependencies — `pyyaml`, `librosa`, `numpy` — with no virtualenv to activate and no manual `pip install`. When an activation block, reference doc, or skill instruction says to run a script, invoke it with `uv run`.

**Fallback:** if `uv` is unavailable, install it (`curl -LsSf https://astral.sh/uv/install.sh | sh`, or `pip install uv`). Do not fall back to `python3` for a skill's scripts: `python3` skips the header that declares their dependencies, and the skills' own instructions say `uv run`. The one `python3` invocation is the hook below.

**Exception:** the `pipeline_guard.py` hook is invoked directly with `python3` — it fires on every tool call, so it is deliberately kept off `uv` to avoid per-invocation startup latency. Do not rewrite the hook's `python3` invocation.

This matches BMad v7, which runs every Python script in its skills with `uv run`.

## Cross-References

- `INSTALLATION.md` — Setup instructions for all supported LLM CLIs (Claude Code, Gemini CLI, Codex CLI, GitHub Copilot, Windsurf, OpenCode, Cursor, Aider)
- `USAGE.md` — End-user guide
