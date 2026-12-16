# Song & Album Cover Art

A cover is generated locally, approved by the user, then uploaded to Suno for `0` Visuals credits. The user's pick of concept is the point of this route: a cover nobody chose costs a generation and anchors the user on art they never asked for.

## 1. Pitch or keep: decide before generating anything

Read the whole lyric (songbook entry in `{songbook_folder}`) and the band's visual DNA (profile in `{band_profiles_folder}`) first; titles alone invert themes.

- **New song:** pitch 3–4 distinct concepts in varied artistic styles, each grounded in the lyric's meaning, and wait for the user's pick.
- **Re-cut or Cover replacement:** ask whether to keep the existing art or see 3–4 fresh concepts. Keep inherited art only when the user says so. Before the replacement, warn when the song has an animated cover made in Suno's app: it can't be downloaded and `visuals-library` doesn't list it, so the replacement loses it (LOCAL, 2026-12-12).
- **Bulk batch the user asked for:** skip pitching for those songs only; later songs get the pitch again.
- **Same poem across bands:** make each band's cover visibly distinct, so listeners and the artist can tell the versions apart at a glance.
- **User likes two forms:** make both.

Done when the user has picked a concept or chosen to keep the existing art.

## 2. Generate and review locally

```bash
uv run "{skill-root}/scripts/external_frames.py" cover --title "<title>" --prompt "<chosen concept>" --kind <song|album> --out-dir "{workflow.cover_output_path}" --provider {workflow.external_image_provider}
```

A cover that has to look like a real person, or match a given image, takes `--reference <image>` (repeatable; `agy` and `gemini` only). Put a real person's likeness in only when that person asked for it. Crop a group photo to the one subject first: given several faces, the model picks its own. Describe the person in the prompt as well, so a reference the model reads loosely still lands.

Suno's own `image-1`/`image-2`/`image-4` are the alternative when the user asks for them; those cost Visuals credits, so show the cost first.

Show the saved file path (and the image when the host can) and wait for the user's approval before uploading anything to Suno. Inside WSL, give the `windows_path` the script reports, which comes from `wslpath -w`: a `\\wsl.localhost\<distro>\` path typed by hand with the wrong distro name doesn't open. When a terminal wraps a long path and breaks the link, copy the file to a short folder on the Windows drive and give that path.

When a generated cover misses, try two fresh prompts before editing the near miss, then make small edits on the fresh pick; the user may still choose edit or fresh per image (LOCAL, n=1, 2026-12-10).

## 3. Image providers: who pays, and how each host gets an image

`external_frames.py` draws covers and storyboard keyframes with one of these. Ask the owner which they want the first time; to keep the answer, they invoke the `bmad-customize` skill naming `external_image_provider`.

| Provider | Who pays | Needs | Status |
|---|---|---|---|
| `agy` | The owner's Antigravity subscription (weekly limits already paid for); no per-image bill | `agy` on PATH, signed in | Tested live, inside Antigravity and headless from other hosts |
| `gemini` | Per image, on the Google AI API key's billing | `GEMINI_API_KEY` or `GOOGLE_API_KEY` | Tested live |
| `openai`, `xai`, `openai-compat` | Per image, on that API key's billing | The provider's key (`--api-key-env` for `openai-compat`) | Unit-tested against mocked responses |
| `manual` | Nobody: prompt cards only | Nothing | Always works |

- **`auto`** takes `SUNO_VISUALS_IMAGE_PROVIDER` when it is set (any other `--provider` value wins over it), else `agy` when installed, else the first API key found, else `manual`. A subscription comes before per-image billing so nobody is charged by surprise.
- **Model:** the script reads the provider's model list and takes the newest image model. If it finds none, it fails and names the fix: `--model <id>`.
- **`agy` from any host:** outside Antigravity the script drives `agy` headless and saves the image itself. Inside an Antigravity session it writes a prompt card for the host's own `image-generator` instead. `SUNO_AGY_HEADLESS=1` forces the headless run, `0` the card.
- **API keys come from the environment only.** For a key kept in a file (a project's `.env`), load it for one command: `(set -a; . /path/to/.env; set +a; uv run "{skill-root}/scripts/external_frames.py" cover ... --provider gemini)`. Use a paid API only when the owner asks for it, and never print the key.
- **A host with no image tool of its own** still gets real images through `agy` or an API key; use one when available rather than stopping at the prompt card.

## 4. Upload (`0` Visuals credits)

- Send Suno MCP calls one at a time; parallel bursts trip `Unauthorized: rejected by transport`. On a transport error, probe once with `account-usage`; if it answers, retry with the same `idempotency_key`.
- Validate the file: `uv run "{skill-root}/scripts/external_frames.py" scan --cover <path> --kind <song|album> --song-ids <csv>`.
- Upload: `visuals-upload-create`, save its result to a file, run the curl that `uv run "{skill-root}/scripts/external_frames.py" upload-cmd --upload-json <result.json> --file <path>` prints, then `visuals-upload-complete` → `visuals-wait`. Note the full `asset_id` it returns now: nothing in the MCP gives it back later (section 7).
- On `403 upload_consent_required` (the account's first Visuals upload), the user accepts Suno's upload notice once at `https://suno.com/create/visuals?visual_upload_notice=1`; then retry `visuals-upload-create`.

## 5. Attach

- **Static image on a song, or on every track of an album:** `audio-edit` (`id`, `cover_image_id: "<ready image ast_ id>"`) once per song the user approved, then `audio-retrieve` the song: its `cover_image_url` names `image_<that ast_ id>` when the attach took. If Suno refuses an uploaded id, hand over the approved local file for Suno's cover picker.
- **Animated `.mp4` on a song:** upload it the same way with `content_type: "video/mp4"`; that puts it in the user's Visuals library. `audio-edit` accepts only image assets (a video id returns `404 not_found`), so hand over the local `.mp4` and its asset id for the cover picker at `suno.com/song/<song_id>` (manual in Suno's web UI).
- **Album container or playlist cover:** Suno MCP has no album-edit or playlist-cover tool (`albums-list` forbids offering album creation or editing), and playlists take static images only. Hand over the approved `1:1` still for Suno's web cover picker, and offer to stamp it onto the album's tracks with `audio-edit`.

## 6. Animated loop

For a short seamless-loop animated cover, take the approved still to `references/comfyui-loop-cover.md`.

## 7. Record

In each song's songbook entry (`{songbook_folder}`), record the approved file's path in the project and the full asset id of every upload: the still's `ast_` id, and the loop's id when one goes on. Write it as the upload completes, not from memory afterwards. The MCP can't give it back: `visuals-library` lists only images and videos made in Suno, not uploads, and once a loop replaces a still, the song's `cover_image_url` names the loop (`video_upload_<id>`), not the still (`SUNO-REFERENCE.md`, "Suno Visuals through MCP").

Done when the approved cover is attached to every song the user named, or handed over with its local path for the web picker, and each song's entry records its file and full asset ids.
