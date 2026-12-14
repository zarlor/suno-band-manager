# Interactive Session

The steps of an interactive run, the record it keeps and how the accepted order lands. `{docs}` is the folder holding `{band_profiles_folder}` (default `{project-root}/docs`); the playlist is `{docs}/{band-slug}-playlist.yaml`. Every script runs as `uv run "{skill-root}/scripts/<name>.py"`; the sequencing script takes `--project-root {project-root}`, so no path depends on the working directory.

## Step 1: Intake

Settle the band and playlist, the job (a first ordering, a re-eval after regens, or one new track to slot), and the fixed points: locked arcs, a deliberate opener or closer, a track the user won't move. Say back the scope and its depth; a full re-sequence with a thematic read of every song is a bigger commitment than a one-track slot. No playlist YAML yet: invoke the `suno-band-profile-manager` skill (Manage Playlist) to scaffold it; if that skill isn't installed, `references/playlist-input.md` has the fallback.

Done when the playlist path, the job and the fixed points are settled and the workspace memlog is open (see "Workspace and resume"), with any prior placements read.

## Step 2: Sequencing Data

Run `uv run "{skill-root}/scripts/playlist_sequencing_data.py" --playlist {docs}/{band-slug}-playlist.yaml --project-root "{project-root}"`. On a non-zero exit, a non-empty `dropped[]` or `felt_bpm_ignored[]`, or an `artifacts` status other than `written`, follow `references/playlist-input.md`: a confident sequence over the wrong track list is the failure it prevents. On a re-eval, lead the proposal with the `compare` block (what moved, which seams got worse or better), not a fresh derivation; a second run in one session compares against the first, so keep the first run's block. Pass on a non-null `tempo_source_note`.

Done when the data is in hand, or the run is knowingly narrative-only, and every drop is confirmed with the user.

## Step 3: Apply the Methodology

Reload `references/playlist-sequencing-methodology.md` (and `references/album-craft.md` for a full sequence) and work its three gates: surface locked arcs; settle felt BPM and read the theme of every song involved before drafting; recommend with trade-offs. For a full re-sequence, run a sonic-flow lens and a narrative-flow lens side by side and reconcile where they disagree rather than letting one silently win.

## Step 4: Present and Sign Off

Present an opinionated proposal, not a metrics dump: the order, per-move rationale, the arc's shape, which arcs held, and honest trade-offs ("trades A-jarring for B-jarring", not "cleaner"), naming where the user's ear should break the tie. Iterate, logging as you go, and write the accepted order back through the validator as "Sign-off" below sets out.

Done when the YAML holds the accepted order (`"written": true`), the archive and companion are refreshed (or, with the audio off this machine, the user is told they still list the old order), and the decisions are logged.

## Workspace and resume

The workspace, `{workspace}`, is `{workflow.workspace_output_path}` with `{output_folder}`, `{active_initiative}` and `{band-slug}` filled in; `{output_folder}` and `{active_initiative}` come from activation's config load, and with no active initiative that segment is dropped. If `{docs}/{band-slug}-playlist-sequencing` exists, continue there instead, so a sequencing job in progress keeps its record.

If the workspace holds a `.memlog.md`, read it once at intake and treat settled placements as the standing record: raise any conflict with a prior call before changing it. Otherwise run `uv run "{project-root}/_bmad/scripts/memlog.py" init --workspace {workspace} --field topic="{album} sequencing"`. Without `memlog.py` (a standalone install), append each entry below to `{workspace}/.memlog.md` as one dated line that starts with its type.

## Logging

Append with `uv run "{project-root}/_bmad/scripts/memlog.py" append --workspace {workspace} --type <type> --text "<the entry>"` (`--text` is required):

- `--type decision` for each placement, with the alternatives rejected and any locked-arc break the user authorizes.
- `--type event` for the write itself (the YAML rewritten), not another decision, appended only after the `--write` output shows `"written": true` (a separate command, never chained after the write).
- `--type direction` for narrative asides ("that one's really about my dad"), which are often the thematic context a songbook read would otherwise have to find.

When the user confirms a felt BPM by ear, offer to record it as `felt_bpm:` on that track, so the script stops misreading it.

## Sign-off

1. Write the accepted order to `{workspace}/accepted-order.txt`, one name per line.
2. Run `uv run "{skill-root}/scripts/validate_sequence.py" {docs}/{band-slug}-playlist.yaml --order {workspace}/accepted-order.txt --archive <archive>`, adding `--locked "A > B"` for every arc the user named that isn't in the YAML. Show the moves it previews (when step 3 writes without asking again, the moves still go in your reply, beside the write) and fix any error it names.
   - `<archive>` is the archive JSON you sequenced from, under `{docs}/audio-analysis/playlists/` (the path `playlist_sequencing_data.py` reports under `artifacts`), when this session's run reported its status as `written`. After any other status (`kept-prior`, `error`, `skipped`) that file holds an earlier run's measurements or none: run `uv run "{skill-root}/scripts/playlist_sequencing_data.py" --playlist {docs}/{band-slug}-playlist.yaml --project-root "{project-root}" --no-archive --no-companion --no-compare -o {workspace}/sequencing-run.json` and pass that file as `<archive>`.
   - Its `seams` label every transition, so use those labels when you describe one. A seam that carries `missing` instead of labels is unmeasured (a neighbour was dropped or isn't in the archive): say so rather than describing it.
3. After the user confirms, run it again with `--write`. It rewrites only the `tracks:` order, and only when every check passes. A clear go-ahead given before the preview ("yes, write it") counts as confirmation when the preview passed and the proposal named every move and every seam in the preview's `seams_to_disclose` (new seams with a tempo or loudness label that isn't `smooth`, a distant key, or no measurement). If it lists one the proposal didn't name, show it and ask once; if everything was named, write without asking again. If the write's output says `"rewrite": "re-rendered"`, tell the user that comments and quoting inside the `tracks:` list were not kept (the list wasn't a plain block list, so it was written out again).
4. Re-run the sequencing script, `uv run "{skill-root}/scripts/playlist_sequencing_data.py" --playlist {docs}/{band-slug}-playlist.yaml --project-root "{project-root}" --no-compare` (and `--force-archive` if the user accepted drops), so the archive and companion match the new order. Without the audio on this machine the script can't re-measure: leave the archive as it is, and say that it still lists the old order until the audio is here and that command runs again (give the user the full command).
5. Write the proposal narrative and any saved document in the user's language, then run `{workflow.on_complete}` if it's set.
