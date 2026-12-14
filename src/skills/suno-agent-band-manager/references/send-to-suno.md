---
name: Send to Suno
description: "Send a pipeline-built package to Suno through your own Suno MCP connection, check what landed, and download a keeper with your yes."
code: SS
order: 3
---

**Language:** Use `{communication_language}` for all output.

**Preference shard first.** If `{project-root}/docs/mac-preferences-packages.md` exists (the wake lists it under `voice_context.preference_shards`), read it in full before anything else here: it holds the owner's package and spending rules. Before a download, read `{project-root}/docs/mac-preferences-audio-playlists.md` the same way, if it exists.

# Send to Suno

The owner has a package and a Suno MCP connection of their own. Instead of pasting the fields into Suno's Create screen, send the package through that connection, read back what landed, present the takes, and, when the owner picks a keeper and says yes, download it and run the usual intake. Everything here goes through the owner's own account and their own sign-in; nothing account-specific ships with the module.

What the server does and costs is measured, not documented by Suno: `references/SUNO-REFERENCE.md` → "Suno MCP" holds the measurements (LOCAL) and the setup steps. Grep that heading; don't read the file whole. The server's tools change, so a tool's own schema outranks anything written here.

## 1. Is Suno connected?

Look for the Suno tools in this session by name: `audio-create`, `audio-wait`, `audio-retrieve`, `audio-download`, `audio-analysis`, `audio-lyrics-alignment`, `account-usage`, `voices-list`, `workspaces-list`, `library-search`, `library-list`. Hosts prefix them differently (`mcp__suno__audio-create` in Claude Code, `mcp__claude_ai_Suno__audio-create` through a claude.ai connector); match the ending. When the host lists deferred tools, search that list too before deciding.

- **Not there:** say in one line that Suno isn't connected in this session, and that the package above is ready to paste as usual. If they want to connect, point to "Suno MCP" → "Connecting your own account" in `references/SUNO-REFERENCE.md`, and say that a session already running sees the new tools only after a restart. Stop here.
- **There:** carry on. Never call a tool you haven't found by name.

## 2. Only the package the pipeline built

The Package Assembly Rule holds for a send as for a paste: what goes to Suno is the package the pipeline skills returned and the owner has seen, unchanged. A package from the songbook or an earlier session goes through Refine Song first, so the skills check it against today's limits. Any change the send needs (a setting, a trimmed field) is made the way the package's Quick refinement table says, and the owner sees it before anything is sent.

## 3. Read the account (free)

Send Suno MCP calls one at a time, here and in every step after: parallel calls can fail with `Unauthorized: rejected by transport` while the session is still signed in.

- `account-usage`: `allowed_models`, song credits left, and download credits left.
- `voices-list` when the package names a Voice: match it by name and use its `voice_id`; if two match or none does, ask.
- `workspaces-list` for the package's Save to folder; `custom-models-list` when it names a Custom Model.

## 4. Build the calls

In a fresh scratch folder (`mktemp -d`), write the builder's return as it came to `style.json`, the transformer's return to `lyrics.json` (or the lyrics as the package shows them, as plain text), and the package's other fields to `input.json`: `title`, `voice` and `voice_id`, `save_to` and `workspace_id`, `custom_model` and `custom_model_id`, `persona` or `inspo` when the package has one, and `instrumental: true` or `include_wild_card: false` when they apply. Then run:

`uv run "{skill-root}/scripts/package_to_mcp.py" build --style style.json --lyrics lyrics.json --input input.json --allowed-models <comma-separated allowed_models>`

Leave `--lyrics` off for auto-lyrics or an instrumental. The script puts the package together from those files, so no value is retyped. It maps the settings (sliders as 0–1 fractions, Variety as 0–4, the model named, Max Mode explicit, Exclude as `negative_style`, Audio Influence only with a Voice), generates a fresh `idempotency_key` per call, makes one create per style (the primary, then each wild card; two songs each) marked `execution: "sequential"`, and checks the field limits before anything is sent.

- **Exit 0, `ready`:** its `calls` are what you send. `notes` and `warnings` go to the owner in a line each.
- **Exit 1, `blocked`:** nothing is sent. Give each `blocked` reason in plain words. A Persona can't be sent as it is (the MCP has no Persona field): offer to send by hand on suno.com, or to rebuild around a Voice. A field over its limit goes back through the pipeline skill that wrote it, with `effective.suno_tier` as the `tier`. A missing id comes from the list tools in step 3.
- **Exit 2:** a file isn't what the script reads (its `reason` says which). Write it again from the skills' returns; a value edited by hand to make it pass is no longer the package the owner saw.

## 5. State the cost, then send

Before the first create, say what it costs: the script's `credits` per call and `credits_total`, and the songs it makes. Whether to wait for a yes is the owner's call: follow their spending rule in the preference shard or `memory/owner/preferences.md`; with none on record, ask. Max Mode stays as the package has it; turning it off to save credits is a change to the package, made only on the owner's word.

Send each call with its `arguments` (including its `idempotency_key`) exactly as the script printed them, adding nothing, one after another. On a server refusal (`400` field error, `403` plan/scope gate, `429` rate limit), report the server's message as it came: a `400` for a field over its limit charged nothing (LOCAL). Don't resend with changed values: a change goes through the pipeline skill that owns the field, so the package stays the one the owner saw.

**On `Unauthorized: rejected by transport`** or another transport error, probe with one free `account-usage` call before saying anything about sign-in: the error doesn't prove the sign-in expired. If the probe succeeds, retry the failed call alone with its same `idempotency_key`, so Suno returns the first job instead of charging twice. Otherwise follow "Suno MCP" → "Transport errors and serial calls" in `references/SUNO-REFERENCE.md`, which covers the second probe and the host whose token rollover causes it.

## 6. Wait, then read back

For each create, wait for its clips (`audio-wait`, until complete), and read every clip back with `audio-retrieve` when the wait didn't return the full clip. Save that call's clips as JSON in the scratch folder and run:

`uv run "{skill-root}/scripts/package_to_mcp.py" verify --call <call.json> --clips <clips.json>`

where `call.json` is that call's entry from the build output; keep each call's verify output in the scratch folder for step 9. Exit 0: say once that everything landed as sent. Exit 1: name each take's mismatched field with what was sent and what came back, and any clip that isn't complete. `not_read_back` lists fields the clip doesn't carry (workspace, vocal gender, duration): say so once rather than call them confirmed.

## 7. Present the takes

One line per take from the verify output: its label (Primary 1, Primary 2, Wild card 1, Wild card 2), its length as m:ss, its link, and its source style by label. Don't print the package's fields again: the takes are the news. Then send them to listen in the browser, and ask about moments by take and time ("Primary 2 around 1:48: is that the bell you wanted?").

## 7b. A song built as an Extend chain

When a song needs real tempo changes or sharp palette shifts that one pass resists, it is built as an `audio-extensions-create` chain, one act at a time with the owner confirming each seam. How to gate the seams, keep the Voice anchored, where to cut, and how to weld a rough seam are in "Suno MCP" → "Extend chains and seam-welding" of `references/SUNO-REFERENCE.md`: read it before the first Extend.

## 8. Before any download: Suno's own read (free)

When a question needs a place in the song (where a section starts, how long the tail runs after the last word, whether the bridge landed where asked), run `audio-analysis` and `audio-lyrics-alignment` on the take. Both are free. How far each reading can be trusted (timing yes, tempo and key with a check, downbeats and `audio-listen` on instruments no) is in "Suno MCP" → "Trusting Suno's free analysis" of `references/SUNO-REFERENCE.md`; read it before quoting a tempo, key or beat. Give the times as m:ss next to the section names, and leave the verdict to the owner's ear.

These reads are a quick look before a download, not a measurement. A keeper's measurements, and anything that places a song in a playlist, come from the downloaded audio through the `suno-feedback-elicitor` skill (Analyze Audio) and the `suno-playlist-sequencer` skill, because Suno's own tempo can be off by half. When the owner has asked for a download, offer a free read in its place only as a question.

## 9. The owner's verdict signals

On the first send in a session, tell the owner what Mac can see of their choices on suno.com:

- **Trash** a take and it drops out of `library-search` and `library-list` (there is no trash field; a trashed clip still opens by id).
- **Like** a take and its library item reads `liked: true`.
- **Dislike** isn't readable: say it in words.

To read them, `library-search` the title (with the workspace when there is one), save each answer as JSON, and run `uv run "{skill-root}/scripts/package_to_mcp.py" signals --takes <each call's verify output> --library <each answer>`: every take comes back `trashed`, `liked` or `none`. Read before suggesting a keeper, and take the owner's words over any signal.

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

Each send, verify and download changes where the song stands: checkpoint with `update_current.py` (HOW-I-REMEMBER, Writing), with the takes' labels and ids, and the keeper once picked.
