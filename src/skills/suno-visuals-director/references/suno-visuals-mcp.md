# Suno Visuals MCP Playbook

Visuals credits are a separate wallet from song credits; nothing account-specific goes in tracked files.

## Transport rules for every Suno MCP call

- Send calls one at a time, reads and waits included; parallel bursts trip `Unauthorized: rejected by transport` while the session is still authenticated.
- Prefer `sequence-generate` (up to 8 shots per call). On `status: "rate_limited"`, wait `retry_after_seconds`, then resubmit only the unstarted shots with a fresh `idempotency_key`.
- Pass `visuals-wait` `ids` as one comma-separated string; `view: "summary"` keeps payloads small.
- On a transport error (including `Unauthorized: rejected by transport`, a timeout or a dropped request), pause a few seconds and probe once with the free `account-usage`. If it answers, retry with the same `idempotency_key`, which cannot charge twice. Report an auth drop, with the error and the probes run, only after two read-only probes about 10 s apart both fail.

## 1. Check connection and live models (free)

Match Suno Visuals MCP tools by suffix (hosts prefix them differently, e.g., `mcp__suno__visuals-models`); check whether `visuals-models` and `sequence-create` are mounted.

- **Not mounted:** tell the user in one line that Suno MCP is not connected in this session, hand them the rendered storyboard from `references/storyboard-guide.md`, and stop here.
- **Mounted:** call two free read-only tools first:
  - `visuals-models` — read live model IDs, credit rates, durations, aspects, resolutions, and `lip_sync` flags; save the result beside `plan.json` as `visuals-models.json` and pass it as `--models-json` to every `visuals_plan.py` call, so budgets come out `rates_source: "live"` rather than from the built-in table.
  - `account-usage` — read `suno_account.visuals_credits_remaining` (separate from song `credits_remaining`) and `download_credits_remaining`.

## 2. Validate before touching Suno

Keep `plan.json` in `{workflow.storyboard_output_path}` beside the rendered storyboard (never only in ephemeral scratch) and validate against live models:

```bash
uv run "{skill-root}/scripts/visuals_plan.py" validate --plan <plan.json> --models-json <visuals-models.json>
```

Fix every `blocked` issue before calling MCP; on `ready`, surface `warnings` and run the script's chunked `mcp_plan` batches with their `idempotency_key`s.

## 3. Animatic-First Execution Loop

1. **Cast & Sets (optional):** list existing references with `characters-list` (`presets: true` for Suno presets), or generate 1–3 refs per entity sequentially via `image-create`. To bring in user artwork, logos, or external clips, call `visuals-upload-create` → wait for upload → `visuals-upload-complete` → `visuals-wait`. Save approved generated portraits with `characters-save`.
2. **Create Sequence (free):** call `sequence-create` with `mcp_plan.sequence_create.arguments` (decide `lyrics: true|false` here — `sequence-update` cannot toggle it later), then save its result to a file and run `uv run "{skill-root}/scripts/visuals_plan.py" record --plan <plan.json> --from <result.json> --kind sequence`, which writes the `sequence_id`, `editor_url` and server shot ids into `plan.json`, the state a later session resumes from.
3. **Keyframes — Suno Native OR `0`-Visuals-Credit External Upload:**
   - **Suno native (`image-1`/`image-2`/`image-4`):** send each `keyframe_batches` entry's `dry_run_arguments` (`dry_run: true`, `<= 8` shots per batch) to preview exact Visuals credit cost. State the total against `visuals_credits_remaining` and wait for the user's yes before sending `live_arguments`.
   - **External / BYO keyframes (`0` Visuals credits; `budget --keyframe-source external` shows the saving):**
     - Generate frames locally with `uv run "{skill-root}/scripts/external_frames.py" generate --plan <plan.json> --provider {workflow.external_image_provider}` (which provider to use, who pays and how each host gets an image: `references/cover-art.md`, "Image providers"). Users can also drop their own PNG/JPEG/WebP/BMP frames into `<storyboard_output_path>/frames/`.
     - Run `uv run "{skill-root}/scripts/external_frames.py" scan --plan <plan.json> --frames-dir <dir>` to verify magic bytes and Suno's 10 MB image cap, then upload each frame in turn: `visuals-upload-create` (save its result to a file) → run the curl that `uv run "{skill-root}/scripts/external_frames.py" upload-cmd --upload-json <result.json> --file <frame>` prints → `visuals-upload-complete` → `visuals-wait`.
     - **One-time upload consent:** if the account has never uploaded to Visuals, `visuals-upload-create` returns `403 upload_consent_required`. In CLI hosts without an inline uploader, direct the user to accept Suno's upload notice once at `https://suno.com/create/visuals?visual_upload_notice=1`, then retry `visuals-upload-create`.
     - Place all ready uploaded `asset_id`s into the Sequence in one free `sequence-update` call (`0` Visuals credits), then record the `sequence-update` result with `uv run "{skill-root}/scripts/visuals_plan.py" record --plan <plan.json> --from <result.json> --kind keyframes`; uploaded frames work as held animatic stills and as opening frames for video clips.
4. **Wait & Inspect Visually:** poll `visuals-wait` until `ready`, then call `visuals-show` on the returned `asset_id`s so the user sees the frames in chat. Swap alternate takes or re-roll single shots via `sequence-update` / `image-create`.
5. **Free Animatic Export (`0` credits):** call `sequence-export` → `visuals-wait`, record it with `uv run "{skill-root}/scripts/visuals_plan.py" record --plan <plan.json> --from <result.json> --kind export --label animatic`, and share the `suno_url` so the user can judge pacing before paying per-second video rates. **Web-player audio quirk:** Suno's web player at `suno.com/visual/<asset_id>` can display `"No audio"` with a disabled unmute button on exported Sequences even though the MP4 itself carries the full 48 kHz stereo AAC-LC soundtrack — advise the user to download the MP4 (from the page or via `visuals-download`) to watch with audio. On suno.com, Visuals live under Workspaces (LOCAL, 2026-12-09).
6. **Opt-In Hero Motion Clips:** inspect target keyframes via `visuals-show` first (catch any weird objects before paying per-second rates). Only for shots the user explicitly approves to animate, compute exact cost with `uv run "{skill-root}/scripts/visuals_plan.py" budget --plan <plan.json> --mode hybrid --hero-shots <ids> --models-json <visuals-models.json> --wallet <n>`, then run `clip_batches` `dry_run_arguments` and get an explicit yes before sending `live_arguments`. For adjacent hero shots sharing a set, pass `leads_into_shot_id` on the first shot so it bridges smoothly onto the next shot's opening frame. Poll `visuals-wait`, inspect the 4-frame contact sheets via `visuals-show`, swap takes via `sequence-update`, and run the final free `sequence-export`. Record the clip results with `uv run "{skill-root}/scripts/visuals_plan.py" record --plan <plan.json> --from <result.json> --kind clips` (this also sets the plan's `hero_shots`) and the export with `--kind export --label final`.

**Ad-hoc assembly (no Sequence):** use `video-assemble` (free) to stitch ready clips and held stills over `song_id` (`lyrics: true` optional).

## 4. Download & Song-Unlock Gate

Call `visuals-download` on the exported render's `asset_id` only when the user wants the MP4 file locally:
- If it returns `403` with `reason: "clip_not_unlocked"`, call `audio-download` on `song_id` **without `confirm`** first; if it answers `requires_credit`, tell the user it costs 1 song download credit (with `download_credits_remaining`) and wait for explicit approval before sending `confirm: true`. Once unlocked, retry `visuals-download`.
- Fetch the signed URL with `curl -fL -o <path> "<url>"` (links expire in ~1 hour); ask before overwriting an existing local file.
