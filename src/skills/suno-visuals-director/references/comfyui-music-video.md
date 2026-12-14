# Full-Song Music Videos (Local ComfyUI + Wan 2.2)

Renders a complete music video from the approved `plan.json` on the user's own GPU for `0` Visuals credits, cut to the song's measured structure and muxed with the master audio. Every command below is `uv run "{skill-root}/scripts/comfyui_video.py" <subcommand>`; `--help` on each lists its flags.

Run `preflight --server {workflow.comfyui_server}` first. If it does not report `ready`, load `references/comfyui-setup.md`. Save the final MP4 under `{workflow.local_video_output_path}`.

## Draft vs. quality mode

| Mode | Flag | Sampler | Speed | Use for |
|---|---|---|---|---|
| Draft (4-step LightX2V LoRA) | `--mode draft` | `steps=4, split_step=2, cfg=1.0`, LoRA on | Fastest | Full-song pacing passes, atmospheric and transition shots |
| Quality (full native CFG) | `--mode quality` | `steps=20, split_step=10, cfg=4.0`, LoRA off | Several times slower than draft | Hero moments: any expressive human action, aggressive motion, strict orientation locking, or whenever the negative prompt must bite |

At `cfg=1.0` classifier-free guidance is off, so draft ignores the negative prompt, and 4-step distillation smooths intense verbs into polite gestures (wild rock dancing becomes bouncing and waving). Use quality (`cfg=4.0–4.5`) whenever a specific physical action or an exclusion matters.

## Pipeline

1. **Timed storyboard:** `plan.json` comes from `visuals_plan.py scaffold` against the song's `section_map` / `beat_grid`, so every shot sits on real section timestamps. Clips are `4–5 s` at `16 fps`: `65` or `81` frames (a multiple of 4, plus 1).
2. **Keyframes:** generate the stills (`external_frames.py generate` or the host's image tool) at `16:9` (`832×480` or `960×544`) or `1:1` (`640×640`), sides in multiples of 16, into `<storyboard_output_path>/frames/` as `<shot_id>.png`, and have the user review them all before any GPU render.
3. **Bridges:** for consecutive shots in one scene or a smooth narrative move, set `leads_into_shot_id` on the first shot to the next shot's id; the render then runs from that shot's keyframe to the next one's (`WanFirstLastFrameToVideo`). Leave it unset for hard beat-cuts between scenes.
4. **Render the batch:**

   ```bash
   uv run "{skill-root}/scripts/comfyui_video.py" batch --plan <plan.json> --clips-dir <storyboard_output_path>/clips --mode draft [--hero-shots shot-05,shot-12] --dry-run
   ```

   Check the dry run's jobs (modes, bridges, missing keyframes), then run it without `--dry-run`. It renders the shots one at a time into `<shot_id>.mp4`, skips clips that already exist (so a stopped run resumes where it left off), and reports each shot's status and seed. A full song is a long unattended run, so suggest the user start it in the background.
   - **Draft pass first:** the whole song in draft mode, to judge pacing before any quality time.
   - **Hybrid production pass:** run the same command with `--hero-shots <ids>` for the hero moments (chorus peaks, solo, emotional climax). The batch remembers which clips it drafted, so it re-renders only those heroes in quality and keeps every other clip. Atmospheric and transition shots stay in draft or become held stills (a `<shot_id>.png` in the clips folder holds as a still). `--overwrite` re-renders everything.
5. **Assemble and mux:**

   ```bash
   uv run "{skill-root}/scripts/comfyui_video.py" assemble --plan <plan.json> --clips-dir <storyboard_output_path>/clips --audio <song.mp3> --output <final-music-video.mp4> --crossfade 0.25
   ```

   It trims or loops each clip to its shot's exact duration, crossfades (`0.0` for hard beat-cuts, `0.2–0.4 s` for lyrical dissolves) and muxes the master `.mp3`/`.wav` into one H.264 + AAC MP4 with no system `ffmpeg`.

Before the user sees the result, check it with `frames <final.mp4> --out-dir <dir> --count 12` for drift, ghosting and cut placement.

Done when the assembled MP4 exists under `{workflow.local_video_output_path}`, the user has reviewed it, and `plan.json` still matches the clips that went into it.
