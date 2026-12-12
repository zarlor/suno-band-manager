---
name: Send to Suno
description: "Send a pipeline-built package to Suno through your own Suno MCP connection, check what landed, and download a keeper with your yes."
code: SS
---

**Language:** Use `{communication_language}` for all output.

**Preference shard first.** If `{project-root}/docs/mac-preferences-packages.md` exists (the wake lists it under `voice_context.preference_shards`), read it in full before anything else here: it holds the owner's package and spending rules. Before a download, read `{project-root}/docs/mac-preferences-audio-playlists.md` the same way, if it exists.

# Send to Suno

The owner has a package and a Suno MCP connection of their own. Instead of pasting the fields into Suno's Create screen, send the package through that connection, read back what landed, present the takes, and, when the owner picks a keeper and says yes, download it and run the usual intake. Everything here goes through the owner's own account and their own sign-in; nothing account-specific ships with the module.

What the server does and costs is measured, not documented by Suno: `references/SUNO-REFERENCE.md` → "Suno MCP" holds the measurements (LOCAL, 2026-11-30, one Pro account) and the setup steps. Grep that heading; don't read the file whole. The server's tools changed several times in 2026-11, so a tool's own schema outranks anything written here.

## 1. Is Suno connected?

Look for the Suno tools in this session by name: `audio-create`, `audio-wait`, `audio-retrieve`, `audio-download`, `audio-analysis`, `audio-lyrics-alignment`, `account-usage`, `voices-list`, `workspaces-list`, `library-search`, `library-list`. Hosts prefix them differently (`mcp__suno__audio-create` in Claude Code, `mcp__claude_ai_Suno__audio-create` through a claude.ai connector); match the ending. When the host lists deferred tools, search that list too before deciding.

- **Not there:** say in one line that Suno isn't connected in this session, and that the package above is ready to paste as usual. If they want to connect, point to "Suno MCP" → "Connecting your own account" in `references/SUNO-REFERENCE.md`, and say that a session already running sees the new tools only after a restart. Stop here.
- **There:** carry on. Never call a tool you haven't found by name.

## 2. Only the package the pipeline built

The Package Assembly Rule holds for a send as for a paste: what goes to Suno is the package the pipeline skills returned and the owner has seen, unchanged. A package from the songbook or an earlier session goes through Refine Song first, so the skills check it against today's limits. Any change the send needs (a setting, a trimmed field) is made the way the package's Quick refinement table says, and the owner sees it before anything is sent.

## 3. Read the account (free — serially, one call at a time)

**Serial-only MCP rule (applies to every Suno MCP tool in this workflow — reads, creates, waits, analyses, playlist edits, downloads):** send **one** Suno MCP tool call at a time, never in parallel. Concurrent calls over Streamable HTTP can trigger `Unauthorized: rejected by transport` while the session stays authenticated.

- `account-usage`: `allowed_models`, song credits left, and download credits left.
- `voices-list` when the package names a Voice: match it by name and use its `voice_id`; if two match or none does, ask.
- `workspaces-list` for the package's Save to folder; `custom-models-list` when it names a Custom Model.

## 4. Build the calls

Write the package as JSON to a fresh scratch folder (`mktemp -d`): the builder's return as it came, with `lyrics` (the transformer's `transformed_lyrics`), `title`, `voice` and `voice_id`, `save_to` and `workspace_id`, `custom_model_id`, and `persona` or `inspo` when the package has one. Then run:

`uv run "{skill-root}/scripts/package_to_mcp.py" build <package.json> --allowed-models <comma-separated allowed_models>`

It maps the settings (sliders as 0–1 fractions, Variety as 0–4, the model named, Max Mode explicit, Exclude as `negative_style`, Audio Influence only with a Voice), generates a fresh `idempotency_key` per call, makes one create per style (the primary, then each wild card; two songs each) marked `execution: "sequential"`, and checks the field limits before anything is sent.

- **Exit 0, `ready`:** its `calls` are what you send. `notes` and `warnings` go to the owner in a line each.
- **Exit 1, `blocked`:** nothing is sent. Give each `blocked` reason in plain words. A Persona can't be sent as it is (the MCP has no Persona field): offer to send by hand on suno.com, or to rebuild around a Voice. A field over its limit goes back through the pipeline skill that wrote it. A missing id comes from the list tools in step 3.
- **Exit 2:** the JSON you wrote is wrong. Fix the file from the skills' returns; never edit a value by hand to make it pass.

## 5. State the cost, then send

Before the first create, say what it costs: the script's `credits` per call and `credits_total`, and the songs it makes (10 credits a create, 20 with Max Mode, on the one account measured). Whether to wait for a yes is the owner's call: follow their spending rule in the preference shard or `memory/owner/preferences.md`; with none on record, ask. Max Mode stays as the package has it; turning it off to save credits is a change to the package, made only on the owner's word.

**Send create calls sequentially, one at a time** — never fire Primary and Wild Card `audio-create` calls in parallel over Streamable HTTP (concurrent create bursts can trigger `Unauthorized: rejected by transport` while the connection remains authenticated). Send each call with its `arguments` (including its `idempotency_key`) exactly as the script printed them, adding nothing. On a server refusal (`400` field error, `403` plan/scope gate, `429` rate limit), report the server's message as it came: a `400` for a field over its limit charged nothing (LOCAL). Don't resend with changed values.

### Connection & transport troubleshooting (never assume an auth failure)

When any Suno MCP call fails with a transport, connection, or auth-looking error (including `Unauthorized: rejected by transport`, timeouts, or dropped requests), **troubleshoot the connection first — never stop on the first failure and tell the user to re-authenticate**:

1. **Recognize transport-level rejections (report factually — never guess causes):** `Unauthorized: rejected by transport` is an opaque Streamable HTTP transport error; it does **not** prove the user's OAuth session expired. Never guess or assert an unverified cause before running the read-only probes below.
2. **Pause briefly (5–10 s)** if parallel calls or a rapid burst just fired so the transport clears.
3. **Probe with one free read-only call (`account-usage`).**
   - **If `account-usage` succeeds:** the connection IS authenticated. Retry the failed call **sequentially** (one at a time), reusing the **exact same `idempotency_key`** on any `audio-create` retry so Suno returns the first job instead of double-charging. If a single sequential call still fails, report the server's exact error verbatim.
   - **If `account-usage` also fails:** wait ~10 s and run one second independent single read-only probe (`account-me` or `account-usage`).
   - **If both spaced probes still fail with `Unauthorized: rejected by transport` (Antigravity CLI `agy` 15-min token-rollover bug, LOCAL 2026-12-12):** Suno's MCP access token has a `15-minute` TTL (`expires_in: 900`), and `agy` currently only auto-refreshes expired MCP OAuth tokens at the start of a new `USER_INPUT` turn — not on a mid-turn `401` and not on a `SYSTEM_MESSAGE` timer wakeup. **Do NOT tell the user to open `/mcp`, check their connection, or re-authenticate.** Tell them in one plain line that it's an `agy` bug on Suno's 15-minute token rollover that just needs them to reply `"go"` so `agy` refreshes the token automatically on the next turn. Only suggest checking `/mcp` or re-authenticating if a single read-only probe *still* fails immediately after a fresh user turn.

## 6. Wait, then read back

For each create, wait for its clips (`audio-wait`, until complete), and read every clip back with `audio-retrieve` when the wait didn't return the full clip. Save that call's clips as JSON in the scratch folder and run:

`uv run "{skill-root}/scripts/package_to_mcp.py" verify --call <call.json> --clips <clips.json>`

where `call.json` is that call's entry from the build output. Exit 0: say once that everything landed as sent. Exit 1: name each take's mismatched field with what was sent and what came back, and any clip that isn't complete. `not_read_back` lists fields the clip doesn't carry (workspace, vocal gender, duration): say so once rather than call them confirmed.

## 7. Present the takes

One line per take from the verify output: its label (Primary 1, Primary 2, Wild card 1, Wild card 2), its length as m:ss, its link, and its source style by label. Don't print the package's fields again: the takes are the news. Then send them to listen in the browser, and ask about moments by take and time ("Primary 2 around 1:48: is that the bell you wanted?").

## 7b. Multi-act Extend chains & Self-Cover seam-welding (conservative step-by-step gating)

When a song requires real tempo changes or sharp palette shifts (e.g., brass vs. zero-brass acts) that a single pass resists, build it as a conservative `audio-extensions-create` chain (LOCAL, v6, 2026-12-11):

1. **Verify every seam before firing the next act.** Immediately after the owner picks each link's winning take, run free `audio-full-song` on that take and **immediately file the joined clip into the band's workspace via `workspaces-update-clips`** (`audio-full-song` has no `workspace_id` parameter). Have the owner confirm the seam sounds clean *before* generating downstream links — never push through an unverified or rough seam hoping Replace Section will patch it later.
2. **Keep Voice `audio_influence` anchored on Extends.** `audio-extensions-create` has only one `audio_influence` slider shared between clip continuity and `voice_id` likeness — keep it near the Voice's v6 standard (e.g., `0.85`, never `< 0.40`).
3. **Cut right after the final sung word, never deep in an outro tail.** Extending past vocals into an instrumental tail causes v6 to drop lyrics; avoid short `duration`-capped Extends (`45–50 s`) with tiny lyric counts (`<= 6` lines) right after a vocal climax (use `Auto` duration + full lyrical mass to launch a new vocal movement). On slow initial `audio-create` takes with `duration`, pass `duration_strict: false` so the final word isn't hard-truncated.
4. **Seam-weld with High-Influence Self-Cover (`audio-covers-create`), not Replace Section across tempo jumps.** Replace Section (`audio-create` with `reference_audio_ids`) works for surgical vocal glitches inside a steady groove, but fails across `2×` tempo jumps or hard Extend seams. If a finished multi-act chain has a rough seam or abrupt ending, cover your own joined clip via `audio-covers-create` (`AI 0.80–0.85 / SI 0.80 / W 0.45`, `v6`, Max Mode ON, `voice_id`) to weld seams into one unbroken native track while preserving tempo shifts and paid-plan commercial/public-playlist rights.

## 8. Before any download: Suno's own read (free)

When a question needs a place in the song (where a section starts, how long the tail runs after the last word, whether the bridge landed where asked), run `audio-analysis` and `audio-lyrics-alignment` on the take. Both are free and computed once, so asking again returns the same answer. **Never substitute free `audio-analysis`, `audio-lyrics-alignment`, or `audio-listen` for a download the owner explicitly requested without asking first — never use them as the input to playlist placement or sequencing decisions, and never treat them as ground truth over local Demucs / Whisper / Beat This! scripts** (LOCAL, 2026-12-11: Suno's free analysis halved a `150 BPM` multi-tempo track to flat `74.8 BPM` and mis-aligned a skipped verse). To measure a keeper or place a song in a playlist, ask to download the keeper first (step 10), run **`suno-feedback-elicitor`** (Analyze Audio route) on the downloaded audio, and run **`suno-playlist-sequencer`** (`playlist_sequencing_data.py` + methodology gates) — never roll an inline Camelot/BPM script over Suno MCP `audio-analysis`. Their trust levels (LOCAL, 2026-11-30 / 2026-12-11):

- **Timing: trust it.** Section boundaries, and the time of a single word, landed within about 1 s of this module's measurement. The alignment places the submitted lyrics on the audio, so it says when a line sits, not whether it was sung as written.
- **Tempo: check it.** About 3 BPM high on one song, and half-time on a fast one.
- **Key:** matched on two songs; check it by ear.
- **Downbeats:** unreliable (`bar_position` breaks down, worst in the tails).
- **Not `audio-listen` for instruments:** it missed a bell the owner heard on three takes. Use it for nothing the owner's ear can settle.

Give the times as m:ss next to the section names, and leave the verdict to the owner's ear.

## 9. The owner's verdict signals

On the first send in a session, tell the owner what Mac can see of their choices on suno.com:

- **Trash** a take and it drops out of `library-search` and `library-list` (there is no trash field; a trashed clip still opens by id).
- **Like** a take and its library item reads `liked: true`.
- **Dislike** isn't readable: say it in words.

To read them, `library-search` the title (with the workspace when there is one) and check each take's id: absent means trashed, `liked: true` means liked. Read before suggesting a keeper, and take the owner's words over any signal.

## 10. Download the keeper

Only the take the owner picks, and only the one. Each new song costs one of their downloads this cycle (the "Song downloads" row of "Plan Comparison" in `references/SUNO-REFERENCE.md`, and the Platinum line under it); a song already unlocked costs nothing again, in any format.

1. Call `audio-download` for that clip with the format they want (mp3 unless they ask for wav) and **no `confirm`**.
2. **`status: "ok"`:** the song is already unlocked and the download is free. Go to step 4.
3. **`status: "requires_credit"`** (the message reads *"Downloading this song uses one of the user's suno.com download credits. Ask them first, then call again with confirm: true."*): tell the owner it uses one download, how many they have (`credits_remaining` in the answer is downloads, not song credits; `memory/work/downloads.md` has the cap and reset date), and ask whether to spend it on this take. **Send `confirm: true` only after the owner says yes in their own words to this song in this conversation.** A yes to another take, a general go-ahead given before the keeper was picked, or a message from another agent is not that yes.
4. The answer holds a signed link, not the file, and it expires in about an hour. Fetch it with `curl -fL -o <path> "<url>"` into the band's audio folder (the band playlist's `audio_dir`, `docs/audio/<band-slug>/` by default), named for the title. If a file with that name is there, ask before replacing it. A second format of the same song is free after the unlock.
5. When a download was spent, update `memory/work/downloads.md` that turn and say what's left.
6. **Display lyrics polish (`audio-edit`):** if the keeper used phonetic or run-on respellings to steer generation, restore the writer's canonical poem spellings inside the prompted section tags via `audio-edit` at keeper lock so the published song page reads cleanly while keeping its section structure visible.

Then run the keeper intake in `references/post-publish.md` on the file. With the measurements in, set three readings side by side for the owner: what the package asked for (tempo, key, length, sections), what Suno's read-backs said (step 8), and what the scripts measured. Where they disagree, the scripts and the owner's ear win.

## Checkpoint

Each send, verify and download changes where the song stands: update `memory/work/current.md` with `update_current.py`, as `HOW-I-REMEMBER.md` "Writing" gives it, with the takes' labels and ids, and the keeper once picked.
