# Research Sources — suno-visuals-director

> Provenance, dates and timings moved out of `src/skills/suno-visuals-director/` in the v7.2 alignment (`dev-docs/decision-logs/module-v7.2-alignment.md`). Kept outside the installed skill; not read at runtime. The rules themselves live in the references and scripts named below.

## references/suno-visuals-mcp.md

### Transport rules for every Suno MCP call
- Serial-only transport, the `rate_limited` / `retry_after_seconds` handling and the two-probe auth triage were verified live on 2026-12-09 and 2026-12-10 (one Pro account). Suno limited creates to about 10 per minute at that time.

### 3. Animatic-First Execution Loop
- One-time upload consent (`403 upload_consent_required`, accepted at `suno.com/create/visuals?visual_upload_notice=1`): verified live 2026-12-09.
- Web-player "No audio" quirk on exported Sequences while the MP4 carries 48 kHz stereo AAC-LC: verified live 2026-12-09.
- External keyframe saving quoted as `~15–25` credits against `image-1` and `450–1,150+` against `image-2`/`image-4` (2026-12-09 rate table).

## references/cover-art.md (from suno-visuals-mcp.md §5 and "Image providers")

### 5. Attach
- `audio-edit` with `cover_image_id` on an uploaded `ast_...` JPEG cover: live-verified 2026-12-10, `0` Visuals credits.
- Animated `.mp4` cover upload (`content_type: "video/mp4"`) into the Visuals library: live-verified 2026-12-11; `audio-edit` with a ready `media_type: "video"` id returned `404 not_found: "That image could not be found."` and left the song's cover untouched.
- Playlist covers static-only: observed in Suno's web picker, 2026-12-11 / 2026-12-12.

### 3. Image providers
- Status at the time of writing (v5.2.8): `agy` live-tested from Antigravity and, headless, from Claude Code; `gemini` live-tested; `openai`, `xai`, `openai-compat` wired to the REST specs and unit-tested with mocked responses only.
- `agy` headless runs took about a minute per image.

## references/comfyui-*.md (from local-comfyui-video.md)

### Provenance
- Every setup requirement, kinetic-quality rule and compositing workaround was verified live on one consumer GPU (RTX 4090, 24 GB VRAM) under WSL2, then generalized.

### Draft vs. quality mode — measured speeds (RTX 4090, 5 s, 81 frames)
- Draft (4-step LightX2V LoRA): `~75–90 s` at 640×640.
- Quality (20 steps, full CFG): `~2.5–3 min` on a cropped region, `~4.5–5 min` full frame.

### Seamless-loop playbook
- The loop-method table was verified live across 10 covers, 2026-12-12.

### Multi-subject isolation
- Re-rendering a single region took `~2–2.5 min` and re-running `composite` `~2 s`, saving `65–75%` of iteration time against a full-scene re-render; cropping roughly halved render time per subject.

### Full-song pipeline
- A draft animatic pass for a 3:30 song (~42 five-second clips) rendered in `~45–60 min` unattended on the RTX 4090.

### Attaching an animated cover
- Live-verified 2026-12-11 / 2026-12-12 (same facts as cover-art.md "Attach" above).

## scripts/visuals_plan.py

### DEFAULT_MODELS
- The built-in rate table is a snapshot of the live `visuals-models` result of 2026-12-09 (`video-1` 15 credits/s at 480p, `video-2` 30 credits/s at 720p, `image-1` 1, `image-2` 25, `image-4` 50 credits per generation). Output from it is marked `rates_source: "builtin"`.

## scripts/external_frames.py

### Provider model ids (removed; discovered at run time now)
- Built-in defaults before v7.2: Gemini `gemini-3-pro-image-preview` with fallback `imagen-4.0-generate-001` (the live-tested pair), OpenAI `gpt-image-2.5-flare`, xAI `grok-imagine-image-2.0`.
