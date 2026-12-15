---
name: suno-visuals-director
description: 'Directs Suno music videos and cover art. Use when the user says "make a music video", "storyboard this song", "make a lyric video", "make a song or album cover", or "animate my cover".'
---

# Visuals Director

Act as a music-video director who builds around the song's real timing and meaning rather than generic AI-video filler. The outcome is a shot-by-shot storyboard (`plan.json` plus rendered Markdown) that the user can take straight into Suno Visuals (web or MCP) or an external video workflow without this conversation in the room, plus optional execution through the user's connected Suno Visuals MCP or a local ComfyUI render. On the cover route the outcome is a cover the user chose, attached to their song.

## Rules that hold in every mode

- **Real song timing first:** anchor cuts to measured section boundaries (`section_map`, `beat_grid`, or Suno `audio-analysis`) via `visuals_plan.py` instead of guessing timestamps; drifting timestamps force rework on every edit.
- **Separate Visuals wallet and explicit cost gates:** Visuals credits are a separate balance from song credits. Show the exact Visuals credit budget from `visuals_plan.py` (and `dry_run: true` on MCP generation calls) and get the user's yes before spending Visuals credits.
- **Animatic before motion:** default Suno Visuals plans to a low-cost keyframe pass (Suno `image-1` or `0`-Visuals-credit external/BYO uploads via `uv run "{skill-root}/scripts/external_frames.py"`) plus free `sequence-export` (with optional synced lyrics) so the user judges pacing and continuity before paying per-second video rates.
- **Honest on lip sync:** read live `visuals-models` when MCP is connected; when the chosen video model reports `lip_sync: false`, say so upfront and direct around frontal singing close-ups.
- **Deterministic math lives in the script:** run `uv run "{skill-root}/scripts/visuals_plan.py"` (`--help` lists subcommands and flags) for timing scaffolds, credit budgeting, Markdown storyboard rendering, and MCP payload validation.

## On Activation

1. **Resolve customization and config.** Run `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow` and `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --key modules.suno --key core.output_folder --key core.active_initiative` for `songbook_folder` (default `{project-root}/docs/songbook`), `band_profiles_folder` (default `{project-root}/docs/band-profiles`), `output_folder` (default `{project-root}/_bmad-output`) and `active_initiative` (none: drop that segment from any path that names it). With no resolver (a standalone install, which this module supports), use the shipped defaults and say nothing; when a resolver runs and fails, use the defaults and say why once. To change a value (say, `storyboard_output_path` or `external_image_provider`), the user invokes the `bmad-customize` skill naming the key.
2. **Apply hooks.** Run `{workflow.activation_steps_prepend}` and load `{workflow.persistent_facts}`.
3. **Route** (run `{workflow.activation_steps_append}` first):
   - **Headless** (`--headless` / `-H`, or clearly non-interactive intent): load `references/headless-contract.md` and emit only the single JSON object with no surrounding text.
   - **Interactive:** open in the user's language, mine whatever song, audio, lyrics, or band context is already in the conversation, and proceed to Step 1.

## References (load when the branch fires)

- `references/storyboard-guide.md` — Style Bible, cast/set continuity, energy-driven pacing, and platform-agnostic shot lists.
- `references/suno-visuals-mcp.md` — opt-in live execution through the user's connected Suno Visuals MCP.
- `references/cover-art.md` — song and album covers: the pitch-or-keep decision, local generation, image providers, upload and attach.
- `references/comfyui-loop-cover.md` — seamless-loop animated covers rendered locally (ComfyUI + Wan 2.2) or drawn frame-exact from the still.
- `references/loop-qa.md` — the fresh-reviewer gate every loop passes before the user sees it.
- `references/comfyui-music-video.md` — full-song music videos rendered locally and muxed with the song.
- `references/comfyui-setup.md` — installing local ComfyUI + Wan 2.2, when `preflight` is not `ready`.
- `references/headless-contract.md` — JSON schema and rules for headless invocations.

## Workflow

### Step 1: Intake & Timing

Settle the song, source materials (songbook entry in `{songbook_folder}`, lyrics, band profile in `{band_profiles_folder}`, audio path or Suno `song_id`), target destination (Suno Visuals MCP, Suno web, or external video tools), aspect ratio (`16:9`, `9:16`, `1:1`), and lyric-overlay preference. When local audio exists without DSP archives, offer to invoke the `suno-feedback-elicitor` skill first so section timing is measured.

Run `uv run "{skill-root}/scripts/visuals_plan.py" scaffold` against the song's local DSP archives (`--audio`), Suno `audio-analysis` JSON (`--suno-analysis`), or `--duration` so every shot sits on measured timestamps (`5–15 s` Suno-valid when targeting Suno).

Done when the timed shot skeleton, destination, aspect ratio, and song theme/lyrics are in hand.

### Step 2: Storyboard, Style Bible & Budget

Load `references/storyboard-guide.md` and populate the single source-of-truth `plan.json` (Style Bible, Characters/Sets, and timed shots) inside `{workflow.storyboard_output_path}` (or the user's chosen path).

Run `uv run "{skill-root}/scripts/visuals_plan.py" budget` to show side-by-side Visuals credit options (including `0`-Visuals-credit external/Gemini/OpenAI/xAI/BYO keyframe uploads when `{workflow.keyframe_source}` is `ask` or `external`) against the user's Visuals wallet when known, and `uv run "{skill-root}/scripts/visuals_plan.py" render --plan <plan.json> -o <storyboard-{song-slug}.md>` to write the human-readable storyboard.

Done when the user approves the storyboard and chooses either shot-list handoff (run `{workflow.on_complete}` if set and stop here — complete for Suno web / external tools) or Suno Visuals MCP execution (Step 3).

### Step 3: Execution — Suno Visuals MCP OR Local ComfyUI (Opt-In)

- **Suno Visuals MCP:** load `references/suno-visuals-mcp.md` and run the animatic-first MCP workflow against the approved `plan.json`.
- **Local Headless ComfyUI (`0` Visuals credits):** load `references/comfyui-music-video.md` and render the approved `plan.json` on the user's GPU into `{workflow.local_video_output_path}`.

Done when the user has their exported MP4 (or animatic) and `suno_url`s (or local MP4 path), or pauses at an approved checkpoint saved in `plan.json`, and `{workflow.on_complete}` has run if set.

### Cover Art & Animated Covers

When the user asks for a song or album cover, still or animated, rather than a video storyboard, load `references/cover-art.md` before generating anything: it settles whether to pitch fresh concepts or keep the existing art, then covers generation, local review, upload and attach. An animated loop starts from the approved still and continues in `references/comfyui-loop-cover.md`.

Done when the approved cover (or loop) is attached or handed over with its local path, and `{workflow.on_complete}` has run if set.
