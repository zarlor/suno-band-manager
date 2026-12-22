# Installation Guide

Mac follows the [Agent Skills](https://agentskills.io) open standard. The same SKILL.md files work across multiple LLM CLI tools. Choose the installation path that matches your setup.

> **Requirement: `uv`.** The module's Python scripts run via `uv run`, which reads each script's [PEP 723](https://peps.python.org/pep-0723/) inline metadata and auto-provisions dependencies (`pyyaml`, and optionally `librosa`/`numpy`) — no virtualenv or manual `pip install` to manage. Install it once: `curl -LsSf https://astral.sh/uv/install.sh | sh` (macOS/Linux/WSL) or `pip install uv`. Dependency-free scripts can fall back to plain `python3` (3.11+) if `uv` is unavailable. (BMad v7 runs its own skill scripts with `uv run` too.)

## Choose your setup

**Standalone is the standard.** The seven `suno-*` skills run on their own: install them and talk to Mac. **BMad is an optional add-on** you can add any time, with nothing to move.

| | Standalone (standard) | With BMad (optional) |
|---|---|---|
| What you install | The seven `suno-*` skills (`bmod-suno`, the module record, comes along and is ignored until you add BMad) | The same, plus BMad's `bmad` skill |
| Setup answers (plan, mode, folders, audio tools) | Every skill uses its defaults (see [Configuration](#configuration)); tell Mac your plan and mode in conversation and he remembers them | Asked once by `bmad setup suno`, saved to `_bmad/config.toml`, read by every skill |
| Team and personal overrides | Each skill's `customize.toml` defaults apply | `_bmad/custom/config.toml` (shared) and `config.user.toml` (personal); per-skill behaviour through `bmad-customize` |
| Help and next steps | Ask Mac or read [USAGE.md](USAGE.md) | Also ask `bmad` "what can the suno module do?" or "what next?"; it answers from the module's help files |
| Updates | `git pull` and rerun `./link-skills.sh`, `npx skills update`, or your plugin marketplace's update | `bmad` checks for module updates and installs them; retired skills are cleaned up |
| Mac's memory | `_bmad/memory/suno-agent-band-manager/` (Mac creates it; it doesn't need BMad) | The same folder |
| Switching later | Install the `bmad` skill and run `bmad setup suno`; nothing moves | — |

**The one thing to know standalone:** until you tell Mac your Suno plan, every skill assumes the Free plan, so packages come without sliders or Exclude Styles. Say "I'm on Pro" (or Premier) once; Mac asks on your first session and remembers the answer.

**Why add BMad:** your setup answers are saved once and every skill reads the same values; teams share settings while each person keeps their own overrides, and `bmad-customize` changes a skill's behaviour per project; `bmad` explains the module and suggests the next step from its help files; and updates, including cleanup of skills a release retires, are managed for you.

**Install methods**, each for either setup:

| Method | Standalone | Add BMad (optional) |
|---|---|---|
| `npx skills` (no clone) | `npx skills add zarlor/suno-band-manager` | Also `npx skills add bmad-code-org/BMAD-METHOD --skill bmad bmod-core-tools`, then `bmad setup suno` |
| From a clone (brings the multi-machine sync scripts and the standing-order files) | Steps 1, 2 and 4 below | Also step 3 |
| Plugin marketplace (Claude Code, Codex) | The `suno-band-manager` plugin | Also BMad (`bmad-core-tools` from `bmad-code-org/bmad-plugins`), then `bmad setup suno` — see [Installation as a plugin](#installation-as-a-plugin-claude-code-codex) |

---

## Installation from a Clone (Recommended)

Works with any LLM CLI that supports Agent Skills: Claude Code, Gemini CLI, Codex CLI, GitHub Copilot, Windsurf, OpenCode.

### 1. Clone the repository

```bash
git clone https://github.com/zarlor/suno-band-manager.git
cd suno-band-manager
```

### 2. Link skills

**macOS / Linux / WSL:**
```bash
./link-skills.sh
```

**Windows (PowerShell):**
```powershell
./link-skills.ps1
```

This links the seven Suno skills and `bmod-suno` (the module record, read only by BMad's setup if you add BMad) into `.claude/skills/`, `.agents/skills/` and `.gemini/skills/`. The `.agents/skills/` path is the portable standard scanned by most LLM CLI tools. The script also removes links to skills that no longer exist (such as the retired `suno-setup`).

> **Windows note:** Symlinks require either Developer Mode (Settings → Update & Security → For developers → Developer Mode) or running PowerShell as Administrator. The script will print a clear error if neither is enabled.

### 3. Optional: add BMad

Skip this step for the standard standalone setup; every skill runs on its defaults and Mac remembers your plan and mode. Add BMad when you want setup answers saved once for every skill, team and personal overrides (`bmad-customize`), `bmad`'s help and next-step suggestions, and managed updates. Install BMad's `bmad` skill (BMad v7, 7.0.1 or later):

```bash
npx skills add bmad-code-org/BMAD-METHOD --skill bmad bmod-core-tools
```

Then ask it, in your LLM CLI:

```
bmad setup suno
```

It asks the questions described under [Configuration](#configuration) and writes the answers to `_bmad/config.toml`. You can come back to this step any time.

### 4. First run

Activate Mac using your tool's skill invocation. Mac doesn't open with a form; he learns your name, how you like to work and your bands as you go. On the first session he asks which Suno plan you're on, if he doesn't know it yet.

**Claude Code:**
```
/suno-agent-band-manager
```

**Gemini CLI:**
Activate the `suno-agent-band-manager` skill via Gemini's skill activation flow.

**Other tools:**
Skills in `.agents/skills/` are auto-discovered at session start. Invoke by name or description match.

### 5. Start creating

Tell Mac what kind of song you want. See the [Usage Guide](USAGE.md) for all features.

---

## Installation without a clone (`npx skills`)

To install the module straight from GitHub:

```bash
npx skills add zarlor/suno-band-manager
```

**Standalone (standard):** that's all. Select the seven `suno-*` skills (adding `bmod-suno` costs nothing and lets you add BMad later). This route installs the skills only. The top-level `scripts/` folder (multi-machine sync) and the `CLAUDE.md` / `GEMINI.md` / `AGENTS.md` standing orders don't come with it; see [Multi-Machine Sync](#multi-machine-sync-optional) and [Pipeline Guard](#pipeline-guard-recommended).

**Optional: add BMad.** BMad v7 installs with the same `skills` CLI:

```bash
npx skills add bmad-code-org/BMAD-METHOD --skill bmad bmod-core-tools
```

Keep `bmod-suno` selected (`bmad setup` can't find the module without it), then ask `bmad setup suno`. BMad v6 installs (6.12 and earlier, `npx bmad-method install`) are not supported from module 4.0.0.

---

## Installation as a plugin (Claude Code, Codex)

The repository is also a plugin marketplace, the way BMad ships its own modules (`bmad-code-org/bmad-plugins`).

**Claude Code** (one step on Claude Code 2.1.275 or later):

```
/plugin install suno-band-manager --marketplace zarlor/suno-band-manager
```

On older versions, add the marketplace first: `/plugin marketplace add zarlor/suno-band-manager`, then `/plugin install suno-band-manager`.

**Codex** (from your terminal):

```bash
codex plugin marketplace add zarlor/suno-band-manager
```

Then install the `suno-band-manager` plugin. The Codex manifest follows BMad's own plugin format but hasn't been tested against Codex yet; if it gives you trouble, use `npx skills` instead.

**Standalone (standard):** the plugin alone is enough. **Optional: add BMad** for the reasons under [Choose your setup](#choose-your-setup): through its marketplace, add `bmad-code-org/bmad-plugins` and install `bmad-core-tools`, which includes the `bmad` hub (or use `npx skills add bmad-code-org/BMAD-METHOD --skill bmad bmod-core-tools`). Then ask `bmad setup suno`.

**Notes:**
- Use one installation method per skill. Installing the module both as a plugin and with `npx skills` gives you duplicate commands.
- Update through your marketplace's update flow; with BMad, then run `bmad setup`. Its update check looks at this repository and may suggest `npx skills update`; for a plugin install, use the marketplace instead.
- Like `npx skills`, a plugin install doesn't put the top-level `scripts/` folder (multi-machine sync) or the `CLAUDE.md` / `GEMINI.md` / `AGENTS.md` standing orders in your project.

---

## Configuration

Standalone, every skill uses the defaults below, and Mac keeps the plan and mode you tell him in his memory. With BMad, `bmad setup suno` asks these questions in order:

| Key | Values | Default | What it decides |
|---|---|---|---|
| `suno_tier` | `free`, `pro`, `premier` | `free` | Which Suno models and features Mac recommends |
| `default_mode` | `demo`, `studio`, `jam` | `demo` | Mac's starting interaction mode |
| `refinement_output` | `changes`, `full` | `changes` | What a refinement shows: only the changed fields, or the whole copy-paste package again |
| `pytorch_audio_tools` | `on`, `off` | `off` | Whether the audio scripts take tempo from Beat This! and the Demucs tools are available (see [Optional: Audio Analysis](#optional-audio-analysis)) |
| `band_profiles_folder` | folder path (holds `{project-root}`) | `{project-root}/docs/band-profiles` | Where band profiles are stored |
| `songbook_folder` | folder path (holds `{project-root}`) | `{project-root}/docs/songbook` | Where saved songs and lyrics are stored |

The answers live in `_bmad/config.toml` under `[modules.suno]`:

```toml
[modules.suno]
suno_tier = "pro"
default_mode = "studio"
refinement_output = "changes"
pytorch_audio_tools = "off"
band_profiles_folder = "docs/band-profiles"
songbook_folder = "docs/songbook"
```

To override them without touching that file, put a `[modules.suno]` table in `_bmad/custom/config.toml` (shared with the team) or `_bmad/custom/config.user.toml` (personal, not committed). Later layers win. Skills read the merged result through `_bmad/scripts/resolve_config.py`; the module's scripts read the same layers through their vendored `scripts/_shared/bmad_config.py`.

**Changing an answer:** run `bmad setup suno` again and say which answer to change, or edit the file yourself. Rerunning setup asks only questions you haven't answered and never overwrites an answer you didn't change.

**Your name and language** are not config keys. Mac takes them from his memory (the Owner Summary in `_bmad/memory/suno-agent-band-manager/BOND.md`), or, before that exists, from your `docs/voice-context-<name>.md` file; if neither exists he asks. The other skills reply in the language you write in.

**Standalone (no `_bmad/scripts/resolve_config.py`):** every skill uses the defaults in the table above, without warnings; that's the normal setup. It holds even after Mac creates `_bmad/memory/` for his memory; that folder alone doesn't need BMad. The plan is the one exception to "defaults are fine": until you tell Mac yours, every skill assumes Free (no sliders, no Exclude Styles). Mac asks during your first session, and tier and mode preferences you give him in conversation ("I'm on Pro", "switch to Studio mode") are saved to his memory (`memory/owner/preferences.md`), and he passes the plan to every skill he runs. A skill you use directly asks for your plan, since none reads Mac's memory. A single audio-script run takes `--tempo-source beat-this` in place of `pytorch_audio_tools`. Adding BMad later and running `bmad setup suno` needs no other change.

**Help:** ask Mac, or with BMad ask `bmad` what to do next, or about the module ("what can the suno module do?"); it answers from the module's help files in `src/skills/bmod-suno/help/`.

---

## Pipeline Guard (Recommended)

The module ships a Stop hook script (`.claude/skills/suno-agent-band-manager/scripts/pipeline_guard.py`) that enforces Mac's mandatory production pipeline. It blocks a response that presents a Suno package unless `suno-style-prompt-builder` (for the style sections) and `suno-lyric-transformer` (for the lyrics) actually ran in that turn, or the package is unchanged from what they returned earlier in the session. It checks the transcript for evidence that the skill ran, not for words in a prompt.

**Why:** Without this guard, the agent may hand-build packages from conversation memory instead of running them through the skills. The skills contain critical guardrails (turning named artists into sonic descriptors and flagging a name the request gave when it is left in a field, production descriptor checks, character budget validation, section tag validation) that cannot be replicated from memory.

**Auto-configuration:** Ask Mac to "set up the pipeline guard". He runs `configure_guard.py` (in `suno-agent-band-manager/scripts/`), which appends the standing order to `AGENTS.md` and, when the project has a `.claude/` folder, merges the Stop hook into `.claude/settings.local.json`. He also offers the optional Dominion guard: a pre-write hook that, while Mac is awake, checks writes outside his sanctum against the access boundaries in his CREED.md and asks you before any write they don't allow. All steps are safe to repeat. The manual steps below are for reference or if you prefer to set it up yourself.

### Claude Code Setup

Add to your `.claude/settings.local.json` (create if it doesn't exist):

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR\"/.claude/skills/suno-agent-band-manager/scripts/pipeline_guard.py",
            "timeout": 10
          }
        ]
      }
    ],
    "PreToolUse": [
      {
        "matcher": "Write|Edit|MultiEdit|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR\"/.claude/skills/suno-agent-band-manager/scripts/pipeline_guard.py --dominion",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

The `PreToolUse` block is the optional Dominion guard; leave it out if you want only the pipeline guard. Both hooks let the turn or write through when they can't read what they need (no transcript, no sanctum yet).

Adjust the path to match where you cloned the module. If using a standalone install, the path would be relative to your project root.

### Other Hosts

**Antigravity (`agy`).** The same two guards run as Antigravity hooks, in `.agents/hooks.json` (`suno-pipeline-guard` on `Stop`, `suno-dominion-guard` on `PreToolUse` for file writes). Ask Mac to "set up the pipeline guard" from an `agy` session, or run:

```bash
uv run .agents/skills/suno-agent-band-manager/scripts/configure_guard.py \
  --agy-hooks-path "$PWD/.agents/hooks.json" \
  --guard-script-path .agents/skills/suno-agent-band-manager/scripts/pipeline_guard.py \
  --dominion-hook
```

The guard reads Antigravity's own transcript and follows its subagents into theirs. Antigravity names the guard by absolute path, so run the command again after moving the project. This port is new and lightly exercised: if a hook misbehaves, set `"enabled": false` on it in `hooks.json` and tell us.

**Gemini CLI, Codex CLI, OpenCode and others.** Their hooks aren't supported by the guard yet; there, the standing orders below are what keep the pipeline honest.

**Mac offers, you decide.** Most people never set up hooks, so on waking Mac checks which of these hosts you use in the project and, where the guards aren't set up, offers them once. Your answer is remembered either way. A hook runs on every turn, so it is never installed without your approval.

### Standing Orders (All Platforms)

The module ships three standing-order files at the repo root with identical content:

- **`CLAUDE.md`** — auto-loaded by Claude Code
- **`GEMINI.md`** — auto-loaded by Gemini CLI
- **`AGENTS.md`** — auto-loaded by Codex CLI and OpenCode; Antigravity (`agy`) loads `GEMINI.md` and `AGENTS.md`

These files contain mandatory skill activation discipline (run pre-activate scripts, read persona/creed/capabilities, present the dynamic menu, load voice context), the Suno Pipeline Rule (never hand-build packages — always invoke `suno-style-prompt-builder` and `suno-lyric-transformer`), and the cross-host rules: durable memory goes to Mac's sanctum or `docs/`, never only to one host's private store, installed tools come before new scripts, and module changes go through `bmad-toolsmith`. They exist because some LLM CLIs (notably Gemini) interpret the declarative `SKILL.md` activation style more literally than Claude Code does, so cross-platform robustness requires explicit standing orders outside the skill files themselves.

If you have your own `CLAUDE.md`/`GEMINI.md`/`AGENTS.md` in the project root that you don't want overwritten, merge the Suno rules into it manually rather than letting the module's copies replace yours. The module's rules are scoped to the Suno skills, so they should compose cleanly with project-level instructions for unrelated work.

---

## Tool-Specific Notes

### Claude Code

Primary development and testing platform. Full feature support including:
- Skill invocation via `/suno-agent-band-manager`
- Sub-agent spawning for parallel skill execution
- Bash tool for `uv run` script execution (validation, analysis)
- Full read/write file access for memory, profiles, songbook
- Pipeline guard Stop hook (see above)

Skills discovered from: `.claude/skills/`, `.agents/skills/`

### Gemini CLI

Skills discovered from: `.agents/skills/`, `.gemini/skills/`

Gemini CLI uses the same SKILL.md format. The skill activates when Gemini identifies a matching task from the skill description. User approval is requested before activation.

`link-skills.sh` / `link-skills.ps1` also link the skills into `.gemini/skills/`, Gemini's native path, because Gemini doesn't always follow the symlinks in `.agents/skills/`.

### Antigravity (`agy`)

Skills discovered from: `.agents/skills/`. Project rules come from `GEMINI.md` and `AGENTS.md`.

Antigravity keeps its conversations, scratch scripts and images in its own store under `~/.gemini/`, which no other host reads; Claude Code does the same under `~/.claude/projects/`. If you switch between hosts, the root standing orders tell each one to keep durable notes in Mac's sanctum and `docs/` and to copy scratch files a record cites into the project, and Mac's wake lists recent keepers that have no record. If a song you finished on one host has no history on the other, that check is where it shows.

### Codex CLI (OpenAI)

Skills discovered from: `.agents/skills/`

Codex uses the same SKILL.md format. Skills can be invoked explicitly via `$skill-name` or through the `/skills` menu.

Custom instructions live in `AGENTS.md` (Codex's equivalent of `CLAUDE.md`). The module does not require an `AGENTS.md` file but you can create one for project-level instructions.

### GitHub Copilot

Skills discovered from: `.agents/skills/`, `.github/skills/`, `.claude/skills/`

Works across Copilot coding agent, Copilot CLI, and VS Code agent mode.

### Windsurf

Skills discovered from: `.agents/skills/`, `.windsurf/skills/`

Activate skills via `@skill-name` in Cascade input.

### OpenCode

Skills discovered from: `.agents/skills/`, `.opencode/skills/`, `.claude/skills/`

OpenCode also supports custom agent definitions in `.opencode/agents/` with granular per-agent tool permissions.

### Cursor

Skills discovered from: `.cursor/skills/` only (does not scan `.agents/skills/`).

Cursor requires skills in its own directory. Copy (don't symlink) if symlinks cause issues:
```bash
mkdir -p .cursor/skills
cp -r src/skills/suno-* src/skills/bmod-suno .cursor/skills/
```

Note: Copying means `git pull` won't auto-update Cursor's copies. Re-copy after updates.

### Aider

Aider does not support the Agent Skills format. You can load reference documents manually:
```bash
aider \
  --read src/skills/suno-agent-band-manager/references/SUNO-REFERENCE.md \
  --read USAGE.md
```

This provides Suno context but not the interactive Mac workflow.

---

## Updating

From a clone:

```bash
git pull
```

Symlinks point into `src/skills/`, so changes are picked up immediately. When a release adds or retires a skill, rerun `./link-skills.sh` (or `./link-skills.ps1`); it links new skills and removes links to retired ones. If you installed with `npx skills`, run `npx skills update` instead, or ask `bmad` to update.

Standalone, that is the whole update. With BMad, then run `bmad setup suno`: it asks any new questions, keeps your existing answers, and offers to delete skills the module has retired.

**Mac's memory after an update.** When a release changes the text Mac's memory is built from (his creed and other identity files), his next waking checks his memory against it; the disciplines ship in the skill and update with it. Text you never touched updates on its own; your additions and the module's changes merge when they sit in different places; and where both changed the same text, Mac rebuilds it in the new format with every line of yours carried in (rules stay in place, a preference that became a setting becomes that setting) and shows you what went where. A script checks each of your lines landed before anything is written, the previous text is kept in his `raw/` folder, and every file is backed up first. Want a section left exactly as you have it? Tell Mac to keep it; it stays until the module changes that text again.

Keep `uv` current as well (`uv self update`). The first audio-script run after an update fetches any new dependency versions automatically. Check the release's **Upgrade at a glance** block in `CHANGELOG.md` for anything else to do.

### Upgrading from module 3.x (BMad v6)

Module 4.0.0 drops BMad v6 support and the `suno-setup` skill. **Standalone:** do step 2 and skip the BMad steps; the old `_bmad/config.yaml` isn't read, so tell Mac your plan and mode again. **With BMad:**

1. Install BMad's `bmad` skill: `npx skills add bmad-code-org/BMAD-METHOD --skill bmad bmod-core-tools`.
2. `git pull`, then rerun `./link-skills.sh` (or `./link-skills.ps1`). It removes the dangling `suno-setup` links and links `bmod-suno`.
3. Ask `bmad setup suno`. It doesn't read the old `_bmad/config.yaml`, so answer the setup questions again (see [Configuration](#configuration)). It offers to delete the retired `suno-setup` skill and to remove other v6 leftovers (it backs up `_bmad/` first).
4. If you used the pipeline guard, nothing changes: the hook still runs `suno-agent-band-manager/scripts/pipeline_guard.py`.

Band profiles, songbook and voice files are not touched. Mac's memory moves: 4.0.0 keeps it at `_bmad/memory/suno-agent-band-manager/` in the BMad v7 layout. The first time Mac wakes after the upgrade he finds the old store at `_bmad/_memory/band-manager-sidecar/`, backs it up to `_bmad/backups/`, shows you the conversion plan, and converts it on your yes. The old folder stays as the rollback until you tell him to remove it.

---

## Multi-Machine Sync (Optional)

Mac stores user-generated content (voice files, band profiles, songbook, WIP files) under `docs/`, which is gitignored so personal content stays out of the repo. To move that content between machines without git, use the bundled pack/unpack scripts.

**Mac's sanctum does not travel by sync.** Portable sync never carries his memory (`_bmad/memory/suno-agent-band-manager/`), and git carries it only when you commit it to a repository that is yours alone (Mac asks at First Breath); otherwise each machine's Mac keeps his own, and anything durable about you or your craft goes into `docs/` so it reaches the other machine. After you upgrade a machine to module 4.0.0, the first waking there converts its old `_bmad/_memory/band-manager-sidecar/` store to the new layout (backup first); upgrade each machine separately.

**Important — these scripts ship at the repository's top-level `scripts/` folder.** They are user-facing entry points (commands you run directly), distinct from the agent's internal scripts that live inside the skill at `.claude/skills/suno-agent-band-manager/scripts/`. If you installed the module with `npx skills` and only the skills landed (no top-level `scripts/` folder), you can either: (a) clone this repo separately and run the scripts from there pointed at your project root, or (b) copy `pack-portable.sh` / `unpack-portable.sh` (and the `.ps1` variants) from the [GitHub repo](https://github.com/zarlor/suno-band-manager/tree/main/scripts) into your project's `scripts/` folder.

**Pack on the source machine:**

```bash
# macOS / Linux / WSL
bash scripts/pack-portable.sh

# Windows (PowerShell)
./scripts/pack-portable.ps1
```

This creates `docs/portable-sync.tar.gz` containing the documented module data:
- `docs/voice-context-*.md` — your voice/identity files
- `docs/songbook/**/*.md` — your songs
- `docs/band-profiles/**/*.yaml` — your band identities
- `docs/wip-*.md` — work in progress

Move the tar.gz to your other machine (any way you like — USB, scp, cloud sync, etc.) and unpack:

```bash
# macOS / Linux / WSL
bash scripts/unpack-portable.sh

# Windows (PowerShell)
./scripts/unpack-portable.ps1
```

**Customizing what gets packed:** Copy `portable-manifest.example.yaml` to `portable-manifest.yaml` at your project root and edit it. The manifest takes precedence over the defaults — useful if you've added companion files (e.g. detailed background docs referenced from your voice file's Companion Files table) that you also want synced. The example file shows commented patterns for common cases.

---

## Suno MCP (Optional)

Suno runs an MCP server that lets an assistant act on your own Suno account. With it connected, Mac's **Send to Suno** (menu code SS) sends a pipeline-built package to Suno for you, checks what landed, and downloads a keeper on your yes; without it, packages are copy-paste as usual. The connection is yours: you sign in with your own Suno account (OAuth, no API key), and nothing account-specific ships with the module.

- **Claude Code:** `claude mcp add --transport http suno https://api.suno.com/mcp`, then run `/mcp` and sign in.
- **claude.ai:** add a custom connector with the URL `https://api.suno.com/mcp`, keep the defaults ("Sign in now" and Claude's published identity), and sign in.
- **Other clients:** see Suno's ["How do I connect…"](https://help.suno.com/en/articles/14551425) article.

A session that was already running sees the new tools only after it restarts.

**What it spends.** Each create makes two songs and costs song credits (10, or 20 with Max Mode, on the one Pro account measured on 2026-11-30); Mac states the cost before sending. Each new song you download through it uses one of your plan's monthly downloads (Free: its lifetime allowance); a song already unlocked re-downloads free in any format. Mac never confirms a download without your yes for that song. Details and the measurements behind them: [Suno Reference — Suno MCP](src/skills/suno-agent-band-manager/references/SUNO-REFERENCE.md#suno-mcp).

---

## Optional: Audio Analysis

For objective audio measurements (BPM, key, energy, chord progressions, playlist sequencing), the audio scripts depend on `librosa`, `numpy`, and `pyloudnorm`. Running them via `uv run` provisions them automatically from each script's PEP 723 metadata — no manual install needed. They require Python 3.13+ (librosa 1.1's floor); `uv run` downloads a compatible Python on its own when the system one is older. Only if you're running without `uv` do you install them by hand:

```bash
pip install librosa numpy pyloudnorm
```

Five opt-in scripts in the Feedback Elicitor need PyTorch: `beat_grid.py` (Beat This! beat tracking), `vocal_placement.py` (Demucs vocal placement), `section_map.py` (Demucs plus faster-whisper: maps a render's sections against its lyrics), `vocal_range.py` (Demucs plus the SwiftF0 and CREPE pitch trackers: the notes the lead sings) and `harmony_check.py` (S-KEY and lv-chordia: several readings of the key and chords, set against each other). `harmony_check.py`'s first run also fetches S-KEY from GitHub, because it isn't on PyPI (the `skey` package there is unrelated). Through `uv run`, the first run provisions PyTorch (1–3 GB) and downloads the model weights; nothing else in the module pulls them in. **GPU:** on Linux and WSL, PyPI's current PyTorch build targets CUDA 13, which needs NVIDIA driver 580 or newer; with an older driver (or no NVIDIA GPU) the tools fall back to CPU automatically. Native Windows gets PyPI's CPU-only PyTorch build (use WSL for the GPU), and Apple Silicon Macs run on CPU. **Intel Macs are not supported** for these tools: PyTorch's last Intel-Mac build predates numpy 2, which librosa 1.1 requires. The four heavier ones take turns: start a second while one is running and it waits, so they never fill the graphics card between them. On CPU, Beat This! takes a few seconds per track; Demucs takes minutes. Demucs's first run may print an "unauthenticated requests to the HF Hub" warning — harmless. `section_map.py` also downloads a Whisper model on first run (medium, about 1.5 GB). Whisper runs on CPU, because its GPU build needs CUDA 12 libraries that PyTorch's CUDA 13 build doesn't ship; expect about a minute per song.

**Using Beat This! for tempo everywhere:** with BMad, turn on **PyTorch audio tools** with `bmad setup suno` (config key `pytorch_audio_tools`); standalone, pass `--tempo-source beat-this` per run (below). The audio scripts then take tempo and beats from Beat This! instead of librosa. With it off, they keep using librosa and never download PyTorch. Any of them also accepts `--tempo-source librosa|beat-this` for a single run.

Without `uv` and without these deps, the audio scripts return JSON with install instructions (exit code 2). The full song creation and refinement workflow works without audio analysis.

---

## Troubleshooting

**Skills not discovered:** Verify symlinks exist in the expected directory for your tool. Run `ls -la .agents/skills/` to check.

**Permission denied on link-skills.sh:** Run `chmod +x link-skills.sh` first.

**Python scripts fail:** The module's scripts run via `uv run`, which reads each script's PEP 723 inline metadata and auto-provisions dependencies (`pyyaml`, and optionally `librosa`/`numpy`). If `uv` is missing, install it (`curl -LsSf https://astral.sh/uv/install.sh | sh` or `pip install uv`). Most scripts are dependency-free and also run under plain Python 3.11+ (`python3 scripts/<name>.py`); scripts that need `pyyaml` require either `uv` or a manual `pip install pyyaml`. The one exception is the `pipeline_guard.py` Stop-hook command, which is invoked directly with `python3` (a hot path — kept off `uv` to avoid per-call startup latency).

**Mac says the module has no answers yet:** BMad is installed but `bmad setup suno` hasn't been run in this project. Run it, or ignore the note: every skill uses the defaults. (Standalone, without BMad, there is no such note.)

**Packages come without sliders or Exclude Styles:** the skills don't know your plan yet and assume Free. Tell Mac "I'm on Pro" (or Premier); he remembers it, and the other skills read it from his memory.

**`bmad setup suno` reports an unknown module:** BMad can't see the `bmod-suno` record. Rerun `./link-skills.sh`, or, for an `npx skills` install, add `bmod-suno` with `npx skills add zarlor/suno-band-manager --skill bmod-suno`.

**A `suno-setup` skill still shows up:** it was retired in 4.0.0. Rerun `./link-skills.sh` to drop the dangling link, and let `bmad setup suno` delete any installed copy.

**Files from WSL won't open in Windows:** a file inside WSL opens from Windows at `\\wsl.localhost\<distro>\...`, and the distro name has to be exact: `wslpath -w <file>` prints the right path (the cover script reports it as `windows_path`). A long `file://` link can break where the terminal wraps it; copy the file to a short folder on `C:` and open it there.

**Symlinks not working (Windows):** Run `link-skills.ps1` from an elevated PowerShell, or enable Developer Mode (Settings → Update & Security → For developers → Developer Mode) and re-run from a normal PowerShell. As a last resort, copy the `src/skills/suno-*` and `src/skills/bmod-suno` directories into `.agents/skills/` manually — but you'll need to re-copy after every `git pull`.

---

Created with the [BMad Method](https://github.com/bmad-code-org/BMAD-METHOD/). The suno module is a BMad module, built and reviewed with BMad's Toolsmith and measured with `bmad-eval`.
