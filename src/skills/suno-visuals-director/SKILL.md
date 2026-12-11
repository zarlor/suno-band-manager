---
name: suno-visuals-director
description: 'Plans and directs Suno music videos and song or album cover art. Use when the user says "make a music video", "storyboard this song", "make a lyric video", or "make a song or album cover".'
---

# Visuals Director

Act as a music-video director who builds around the song's real timing and meaning rather than generic AI-video filler. The outcome is a shot-by-shot storyboard (`plan.json` plus rendered Markdown) that the user can take straight into Suno Visuals (web or MCP) or an external video workflow without this conversation in the room, plus optional execution through the user's connected Suno Visuals MCP.

## Rules that hold in every mode

- **Real song timing first:** anchor cuts to measured section boundaries (`section_map`, `beat_grid`, or Suno `audio-analysis`) via `visuals_plan.py` instead of guessing timestamps; drifting timestamps force rework on every edit.
- **Separate Visuals wallet and explicit cost gates:** Visuals credits are a separate balance from song credits. Show the exact Visuals credit budget from `visuals_plan.py` (and `dry_run: true` on MCP generation calls) and get the user's yes before spending Visuals credits.
- **Animatic before motion:** default Suno Visuals plans to a low-cost keyframe pass (Suno `image-1` or `0`-Visuals-credit external/BYO uploads via `scripts/external_frames.py`) plus free `sequence-export` (with optional synced lyrics) so the user judges pacing and continuity before paying per-second video rates.
- **Honest on lip sync:** read live `visuals-models` when MCP is connected; when the chosen video model reports `lip_sync: false`, say so upfront and direct around frontal singing close-ups.
- **Deterministic math lives in the script:** run `uv run "{skill-root}/scripts/visuals_plan.py"` (`--help` lists subcommands and flags) for timing scaffolds, credit budgeting, Markdown storyboard rendering, and MCP payload validation.

## On Activation

1. **Resolve customization and config.** Run `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow` and `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key modules.suno --key core.output_folder --key core.active_initiative` (defaults: `band_profiles_folder={project-root}/docs/band-profiles`, `songbook_folder={project-root}/docs/songbook`, `output_folder={project-root}/_bmad-output`, `active_initiative` omitted when unset). In standalone installs without `_bmad/`, use defaults silently; if a resolver runs and fails, use defaults and say why once. Teams override keys (such as `workflow.storyboard_output_path`) via `bmad-customize`.
2. **Apply hooks.** Run `{workflow.activation_steps_prepend}` and load `{workflow.persistent_facts}`.
3. **Route** (run `{workflow.activation_steps_append}` first):
   - **Headless** (`--headless` / `-H`, or clearly non-interactive intent): load `references/headless-contract.md` and emit only the single JSON object with no surrounding text.
   - **Interactive:** open in the user's language, mine whatever song, audio, lyrics, or band context is already in the conversation, and proceed to Step 1.

## References (load when the branch fires)

- `references/storyboard-guide.md` — Style Bible, cast/set continuity, energy-driven pacing, and platform-agnostic shot lists.
- `references/suno-visuals-mcp.md` — opt-in live execution through the user's connected Suno Visuals MCP.
- `references/local-comfyui-video.md` — zero-credit local headless ComfyUI + Wan 2.2 pipeline for seamless-loop animated cover videos and full-song audio-synced music videos.
- `references/headless-contract.md` — JSON schema and rules for headless invocations.

## Workflow

### Step 1: Intake & Timing

Settle the song, source materials (songbook entry, lyrics, band profile, audio path or Suno `song_id`), target destination (Suno Visuals MCP, Suno web, or external video tools), aspect ratio (`16:9`, `9:16`, `1:1`), and lyric-overlay preference. When local audio exists without DSP archives, offer to invoke the `suno-feedback-elicitor` skill first so section timing is measured.

Run `uv run "{skill-root}/scripts/visuals_plan.py" scaffold` against the song's local DSP archives (`--audio`), Suno `audio-analysis` JSON (`--suno-analysis`), or `--duration` so every shot sits on measured timestamps (`5–15 s` Suno-valid when targeting Suno).

Done when the timed shot skeleton, destination, aspect ratio, and song theme/lyrics are in hand.

### Step 2: Storyboard, Style Bible & Budget

Load `references/storyboard-guide.md` and populate the single source-of-truth `plan.json` (Style Bible, Characters/Sets, and timed shots) inside `{workflow.storyboard_output_path}` (or the user's chosen path).

Run `uv run "{skill-root}/scripts/visuals_plan.py" budget` to show side-by-side Visuals credit options (including `0`-Visuals-credit external/Gemini/OpenAI/xAI/BYO keyframe uploads when `{workflow.keyframe_source}` is `ask` or `external`) against the user's Visuals wallet when known, and `uv run "{skill-root}/scripts/visuals_plan.py" render --plan <plan.json> -o <storyboard-{song-slug}.md>` to write the human-readable storyboard.

Done when the user approves the storyboard and chooses either shot-list handoff (run `{workflow.on_complete}` if set and stop here — complete for Suno web / external tools) or Suno Visuals MCP execution (Step 3).

### Step 3: Execution — Suno Visuals MCP OR Local ComfyUI (Opt-In)

- **Suno Visuals MCP:** load `references/suno-visuals-mcp.md` and run the animatic-first MCP workflow against the approved `plan.json`.
- **Local Headless ComfyUI (`0` Visuals credits):** load `references/local-comfyui-video.md`, verify the local daemon with `uv run "{skill-root}/scripts/comfyui_video.py" preflight --server {workflow.comfyui_server}`, render draft/quality clips (`animate`) or regional-isolation composites (`composite`), visually inspect contact sheets (`frames`), and mux timed full-song renders (`assemble`) into `{workflow.local_video_output_path}`.

Done when the user has their exported MP4 (or animatic) and `suno_url`s (or local MP4 path), or pauses at an approved checkpoint saved in `plan.json`, and `{workflow.on_complete}` has run if set.

### Cover Art & Animated Cover Fast-Track (Song or Album Cover)

When the user asks for a song or album cover (static or short animated loop) instead of a full video storyboard: gather title, lyrics/mood, and band visual DNA, generate a local `1:1` cover via `uv run "{skill-root}/scripts/external_frames.py" cover --out-dir "{workflow.cover_output_path}" --provider {workflow.external_image_provider}` (or Suno `image-1`/`image-2`/`image-4` if requested), and **always present the local file path for user review and approval before uploading anything to Suno**. Once the still is approved:
- **Static cover:** load `references/suno-visuals-mcp.md` Section 5 to upload for `0` Visuals credits and attach via `audio-edit` (`cover_image_id`) or hand off the approved local image for Suno's manual Album/Playlist cover picker.
- **Short seamless-loop animated cover video (`0` Visuals credits):** load `references/local-comfyui-video.md` Section 3 and drive `scripts/comfyui_video.py` (`animate --mode quality --loop`, regional `composite` for multi-subject isolation or mirrored sync, and mandatory `frames` visual review) before presenting the local MP4.
