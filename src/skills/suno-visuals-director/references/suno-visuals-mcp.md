# Suno Visuals MCP Playbook

Standalone execution guide for directing a music video through the user's connected Suno MCP (`https://api.suno.com/mcp`). Every call uses the user's own Suno account and separate **Visuals credit wallet**; nothing account-specific belongs in tracked files.

## 1. Check connection and live models (free)

Match Suno Visuals MCP tools by suffix (hosts prefix them differently, e.g., `mcp__suno__visuals-models`); check whether `visuals-models` and `sequence-create` are mounted.

- **Not mounted:** tell the user in one line that Suno MCP is not connected in this session, hand them the rendered storyboard from `references/storyboard-guide.md`, and stop here.
- **Mounted:** call two free read-only tools first, **serially (one at a time, never in parallel)**:
  - `visuals-models` — read live model IDs, credit rates, durations, aspects, resolutions, and `lip_sync` flags; save to a scratch file for `visuals_plan.py --models-json`.
  - `account-usage` — read `suno_account.visuals_credits_remaining` (separate from song `credits_remaining`) and `download_credits_remaining`.

## 2. Validate before touching Suno

Keep `plan.json` in `{workflow.storyboard_output_path}` beside the rendered storyboard (never only in ephemeral scratch) and validate against live models:

```bash
uv run "{skill-root}/scripts/visuals_plan.py" validate --plan <plan.json> --models-json <visuals_models.json>
```

Fix every `blocked` issue before calling MCP; on `ready`, surface `warnings` and run the script's chunked `mcp_plan` batches with their `idempotency_key`s.

## 3. Animatic-First Execution Loop

**Serial transport, rate-limit & connection troubleshooting discipline (verified live, 2026-12-09/10):** send **ALL** Suno MCP calls **serially — one tool call at a time, never in parallel** (reads, `image-create`, `video-create`, `audio-create`, uploads, edits, waits — concurrent bursts over Streamable HTTP can trigger `Unauthorized: rejected by transport` while the connection stays authenticated). Prefer `sequence-generate` (up to 8 shots in a single call). Suno limits creates to ~10 per minute: when any shots return `status: "rate_limited"`, wait `retry_after_seconds` (never burn retries immediately) and submit only the unstarted shots with a fresh `idempotency_key`. Pass `visuals-wait` `ids` as a comma-separated string (`view: "summary"` keeps payloads lean). **Never jump straight to assuming a user auth failure** on a transport error (including `Unauthorized: rejected by transport`, timeouts, or dropped requests): pause briefly (~5–10 s), probe with one free read-only `account-usage` call — if it succeeds, the session is live, so retry serially reusing the same `idempotency_key` (never double-charging). Only conclude an auth/connection drop after **two spaced single read-only probes** (`account-usage` / `account-me`, ~10 s apart) both fail, and report the exact error and probes run before asking the user to reconnect.

1. **Cast & Sets (optional):** list existing references with `characters-list` (`presets: true` for Suno presets), or generate 1–3 refs per entity sequentially via `image-create`. To bring in user artwork, logos, or external clips, call `visuals-upload-create` → wait for upload → `visuals-upload-complete` → `visuals-wait`. Save approved generated portraits with `characters-save`.
2. **Create Sequence (free):** call `sequence-create` with `mcp_plan.sequence_create.arguments` (decide `lyrics: true|false` here — `sequence-update` cannot toggle it later) and save the returned `sequence_id`, `editor_url`, and server-assigned `shot_id`s back into `plan.json` so multi-turn resumes never lose state.
3. **Keyframes — Suno Native OR `0`-Visuals-Credit External Upload:**
   - **Suno native (`image-1`/`image-2`/`image-4`):** send each `keyframe_batches` entry's `dry_run_arguments` (`dry_run: true`, `<= 8` shots per batch) to preview exact Visuals credit cost. State the total against `visuals_credits_remaining` and wait for the user's yes before sending `live_arguments`.
   - **External / BYO keyframes (`0` Visuals credits — saves `~15–25` cr vs. `image-1`, or `450–1,150+` cr vs. `image-2`/`image-4`):**
     - Generate frames locally with `uv run "{skill-root}/scripts/external_frames.py" generate --plan <plan.json> --provider {workflow.external_image_provider}` (choices: `auto`, `agy`, `gemini`, `openai`, `xai`, `openai-compat`, `manual`; which one to use, what each costs and how each host gets an image are in "Image providers" below; users can also drop any local PNG/JPEG/WebP/BMP frames into `<storyboard_output_path>/frames/`).
     - Run `uv run "{skill-root}/scripts/external_frames.py" scan --plan <plan.json> --frames-dir <dir>` to verify magic bytes and Suno's 10 MB image cap, then upload each frame sequentially: `visuals-upload-create` → `curl -F` multipart POST (every `upload_fields` entry first, `file=@<path>` last) → `visuals-upload-complete` → `visuals-wait`.
     - **One-time upload consent (verified live, 2026-12-09):** if the account has never uploaded to Visuals, `visuals-upload-create` returns `403 upload_consent_required`. In CLI hosts without an inline uploader, direct the user to accept Suno's upload notice once at `https://suno.com/create/visuals?visual_upload_notice=1`, then retry `visuals-upload-create`.
     - Place all ready uploaded `asset_id`s into the Sequence in one free `sequence-update` call (`0` Visuals credits); uploaded frames work as held animatic stills and as opening frames for `video-1`/`video-2` clips.
4. **Wait & Inspect Visually:** poll `visuals-wait` until `ready`, then call `visuals-show` on the returned `asset_id`s so the user sees the frames in chat. Swap alternate takes or re-roll single shots via `sequence-update` / `image-create`.
5. **Free Animatic Export (`0` credits):** call `sequence-export` → `visuals-wait`, record the exported animatic `asset_id` in `plan.json`, and share the `suno_url` so the user can judge pacing before paying per-second video rates. **Web-player audio quirk (verified live, 2026-12-09):** Suno's web player at `suno.com/visual/<asset_id>` can display `"No audio"` with a disabled unmute button on exported Sequences even though the MP4 itself carries the full 48 kHz stereo AAC-LC soundtrack — advise the user to download the MP4 (from the page or via `visuals-download`) to watch with audio.
6. **Opt-In Hero Motion Clips:** inspect target keyframes via `visuals-show` first (catch any weird objects before paying per-second rates). Only for shots the user explicitly approves to animate, compute exact cost with `uv run "{skill-root}/scripts/visuals_plan.py" budget --plan <plan.json> --mode hybrid --hero-shots <ids> --models-json <visuals_models.json> --wallet <n>`, then run `clip_batches` `dry_run_arguments` and get an explicit yes before sending `live_arguments`. For adjacent hero shots sharing a set, pass `leads_into_shot_id` on the first shot so it bridges smoothly onto the next shot's opening frame. Poll `visuals-wait`, inspect the 4-frame contact sheets via `visuals-show`, swap takes via `sequence-update`, run the final free `sequence-export`, and record the final render `asset_id` and approved hero shots in `plan.json`.

**Ad-hoc assembly (no Sequence):** use `video-assemble` (free) to stitch ready clips and held stills over `song_id` (`lyrics: true` optional).

## 4. Download & Song-Unlock Gate

Call `visuals-download` on the exported render's `asset_id` only when the user wants the MP4 file locally:
- If it returns `403` with `reason: "clip_not_unlocked"`, call `audio-download` on `song_id` **without `confirm`** first; if it answers `requires_credit`, tell the user it costs 1 song download credit (with `download_credits_remaining`) and wait for explicit approval before sending `confirm: true`. Once unlocked, retry `visuals-download`.
- Fetch the signed URL with `curl -fL -o <path> "<url>"` (links expire in ~1 hour); ask before overwriting an existing local file.

## 5. Song & Album Cover Art (Local Review First, `0` Visuals Credits)

1. **Pitch Concepts First on New Song Builds & Cover/Re-cut Replacements (Never Silently Assume Keeping Old Art):** On every new song build — **and** on every song re-cut or Cover replacement — never silently assume keeping an inherited cover image and never carry over a bulk-batch shortcut. On new builds, pitch 3–4 distinct cover concepts with varied artistic styles grounded in the whole poem's meaning and wait for the user's pick before generating or uploading. On Cover/re-cut replacements, explicitly ask whether the user wants to keep the existing art or pitch 3–4 fresh concepts through `suno-visuals-director` (when the user likes two different visual forms, honor both rather than collapsing to one). Only skip concept pitching when the user explicitly requests a fast bulk-batch pass for a specific group of songs. When the same poem appears across parallel bands (e.g., solo singer-songwriter vs. metal band), always create visually distinct cover art per band so listeners and the artist can tell each version apart at a glance.
2. **Generate & Review Locally First:** run `uv run "{skill-root}/scripts/external_frames.py" cover --title "<title>" --prompt "<brief>" --kind <song|album> --out-dir "{workflow.cover_output_path}" --provider {workflow.external_image_provider}` (see "Image providers" below). Always show the saved local file path (and image when supported) and wait for explicit user approval before uploading anything to Suno.
3. **Validate & Upload (`0` Visuals credits):** run `uv run "{skill-root}/scripts/external_frames.py" scan --cover <path> --kind <song|album> --song-ids <csv>`, then upload sequentially via `visuals-upload-create` → `curl -F` → `visuals-upload-complete` → `visuals-wait` (same one-time upload-notice consent gate as Section 3 if triggered).
4. **Attach to Song(s) or Hand Off for Album / Video Cover:**
   - **Static image cover on single song or every track in an album:** call `audio-edit` (`id`, `cover_image_id: "<ready_image_ast_id>"`) once per explicitly approved song ID (`0` Visuals credits; live-verified 2026-12-10 on an uploaded `ast_...` JPEG cover — if Suno ever refuses an uploaded ID on `cover_image_id`, fall back cleanly to Suno's manual cover picker using the approved local file).
   - **Animated video cover (`.mp4`) on a song (live-verified 2026-12-11):** `visuals-upload-create` (`content_type: "video/mp4"`) → S3 upload → `visuals-upload-complete` → `visuals-wait` succeeds for `0` Visuals credits and puts the clip into the user's Suno Visuals library, **but `audio-edit` (`cover_image_id`) only accepts `media_type: "image"` assets** (passing a ready `media_type: "video"` `ast_...` ID returns `404 not_found: "That image could not be found."` and leaves the song's cover untouched). Hand the user the approved local `.mp4` (and uploaded Visuals library ID) to attach via Suno's web cover picker (`suno.com/song/<song_id>`).
   - **Album container cover or Playlist cover on `suno.com`:** Suno MCP has no album-edit or playlist-cover tool (`albums-list` explicitly forbids offering album creation/editing), and **Suno playlists only accept static images (not `.mp4` video loops)**. Hand the user the approved local `1:1` static image to drop into Suno's web cover picker **`(manual in Suno web UI)`**, and offer to stamp that same cover onto the album's individual tracks via `audio-edit`.

## Image providers: who pays, and how each host gets an image

`external_frames.py` (covers and storyboard keyframes) draws with one of these. Ask the owner which they want the first time, and keep their answer in `workflow.external_image_provider` (through the `bmad-customize` skill) or `SUNO_VISUALS_IMAGE_PROVIDER`.

| Provider | Who pays | Needs | Status |
|---|---|---|---|
| `agy` | The owner's Antigravity subscription (weekly limits already paid for); no per-image bill | `agy` on PATH, signed in | Live-tested from Antigravity and, headless, from Claude Code |
| `gemini` | Per image, on the Google AI API key's billing | `GEMINI_API_KEY` or `GOOGLE_API_KEY` | Live-tested |
| `openai`, `xai`, `openai-compat` | Per image, on that API key's billing | The provider's key (`--api-key-env` for `openai-compat`) | Wired to current REST specs; unit-tested with mocked responses |
| `manual` | Nobody: prompt cards only | Nothing | Always works |

- **`auto`** picks the setting above, else `agy` when it is installed, else the first API key found, else `manual`. A subscription comes before per-image billing so nobody is charged by surprise.
- **Any host can use `agy`.** Run from Claude Code, Codex, Gemini CLI or any host other than Antigravity, the script runs `agy -p` headless in an empty folder, waits for the saved image (about a minute each), checks it really is an image, and saves it where the other providers would. Run inside an Antigravity session, it writes the prompt card and manifest instead, and Antigravity's own `image-generator` draws them; that avoids starting a second agy. `SUNO_AGY_HEADLESS=1` forces the headless run, `0` the brief.
- **API keys are read from the environment only.** If the owner keeps a key in a file (a project's `.env`), load it for one command, never into a shell profile or a committed file: `(set -a; . /path/to/.env; set +a; uv run ".../external_frames.py" cover ... --provider gemini)`. Use a paid API only when the owner asks for it; never print the key.
- **A host with no image tool of its own** (most coding agents) still gets real images through `agy` or an API key. Don't stop at the prompt card when one of them is available; show the owner the saved file.
