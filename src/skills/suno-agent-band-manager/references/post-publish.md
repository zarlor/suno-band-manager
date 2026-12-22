**Language:** Use `{communication_language}` for all output.

**Preference shard first.** If `{project-root}/docs/mac-preferences-audio-playlists.md` exists (the wake lists it under `voice_context.preference_shards`), read it in full before anything else here: it holds the owner's audio and playlist rules. The record and reconcile steps also need `{project-root}/docs/mac-preferences-file-hygiene.md`, read the same way.

# Post-Publish (When the Keeper Is Downloaded)

The owner has a keeper: a take they downloaded, or a track they published, with its audio in the band's audio folder. Offer this pass; it runs on that one file, because downloads are capped and each one is spent on purpose. When it's done, the songbook entry exists and holds measured numbers, every file that names the song agrees with it, and the coverage index includes it. In order:

1. **Measure.** Invoke the `suno-feedback-elicitor` skill with `--headless:audio --audio <keeper path>` for tempo, key, duration and loudness. With `pytorch_audio_tools` on it also returns the key cross-check with chords, and the vocal range; add `--lyrics <package lyrics file>` so the section map runs too, before judging structure or dynamics. Quote the cross-checked key when there is one, and a `split` one as unsettled. It returns `measurements`, each script's JSON verbatim. Handing the measuring to a subagent, give it the lyrics too: a "blind" run that withholds them drops the section map.
2. **Songbook entry.** Write it as "The songbook entry" below says: the path, the frontmatter and the body the catalog scripts parse.
   - No entry yet (an interactive Create Song writes none): create it from the package the pipeline returned, with the owner's say-so, at `{songbook_folder}/{band-slug}/{song-slug}.md` (`{songbook_folder}` is the wake's `config` value).
   - Set `status: published`, `published:` and the status line, write the measured BPM, key, duration and LUFS into it, and record `source_wip: docs/wip-<slug>.md` in its frontmatter when the song grew from a WIP.
   - If the Lyric Transformer returned a `decision_log` / `intentional_keeps` without a `song_path`, append them as a `## Session YYYY-MM-DD (transform)` section to `{song-slug}.decision-log.md` beside the entry.
3. **Reconcile** (below).
4. **Index.** `uv run "{skill-root}/scripts/genre_coverage.py" "{project-root}" --band {band-slug}` so the coverage index reflects the new song.

Scripts are the source of truth for numbers. Outside LLM listening notes (Gemini and the like) help with qualitative description but are unreliable for BPM, duration and vocal-dynamics claims — check them against the script output, never the other way round. Playlist placement goes to the suno-playlist-sequencer skill rather than being done inline; it weighs key transitions, tempo flow, energy arc and thematic fit together (`validate_sequence.py --slot-table`), and **locking a keeper always includes finding its optimal slot, updating the playlist YAML, and reordering the live Suno playlist when MCP is connected — never merely appending the new song to the end**.

## Reconciliation

Sync happens at the point of change (the sanctum `CREED.md` Principles): each publish write carries its cross-file updates in the same batch — songbook entry, the band's playlist YAML, the voice file's catalog count and Companion Files row, the sanctum's `memory/work/current.md` and `memory/work/parked.md`. Then one deterministic backstop:

- **Run `uv run "{skill-root}/scripts/validate_sanctum.py" "{project-root}" --format json`** and act on `playlist_drift` (the playlist and songbook name different songs), `voice_catalog_drift` (a stale published count), `pending_drift` (a COMPLETED WIP still listed, or an active one missing) and `companion_missing` findings.
- **Title changed from the working title:** load `references/reconcile.md` and run it with the old and new titles.
- **Song came from a WIP file:** mark that WIP COMPLETED and keep it, as "The COMPLETED WIP marker" below says. You know which WIP you worked from this session, so mark it directly. `uv run "{skill-root}/scripts/scan_wip_status.py" "{project-root}" --format json` is the backstop for WIPs this session didn't touch: its `correlation_warning` names unmarked WIPs that a published entry's `source_wip` points at, or whose working title matches. The marker is needed whenever a song came from a WIP, even if nothing else changed: without it the next session, especially on another machine after a portable sync, treats the finished song as pending work.

A song that published under its original title with no metadata changes needs nothing beyond the validator run.

## The songbook entry

A song's durable record: what went into Suno, what came back, and where the song stands. The catalog scripts (`songbook_catalog.py`, `validate_sanctum.py`, `genre_coverage.py`) parse it, and the `suno-lyric-transformer` skill's songbook save writes the same file, so the parts named below keep their names. `{songbook_folder}` is the wake's `config` value, a full path.

### When it is written

An interactive Create Song presents a package and writes no entry. The entry is created when the owner keeps a take (this pass), by a headless Create Song run asked for `save_to_songbook`, or by the Lyric Transformer when the writer saves lyrics to the songbook. An entry that already exists is creative work: change it with the owner's say-so (Law 3), and in a headless run stage the change and report it.

### Path

`{songbook_folder}/{band-slug}/{song-slug}.md`. `{band-slug}` is the band profile's file name without `.yaml`; `{song-slug}` is the title in lowercase, each run of characters other than a-z and 0-9 turned into one hyphen.

The catalog scripts work per band, by `band_profile`, so an entry needs a real band profile. When the song has no profile, offer to create one with the `suno-band-profile-manager` skill before writing the entry; a headless run skips the write and says so in `warnings`. An entry the Lyric Transformer saved without a profile sits in `{songbook_folder}/untitled/`: once the song has a profile, move it into the band's folder and set `band_profile`, with the owner's say-so.

### Frontmatter

The file opens with a `---` YAML block:

| Key | Value |
|-----|-------|
| `title` | The song's title, quoted |
| `band_profile` | The band slug, same as the folder |
| `status` | `wip` until the keeper is downloaded or published, then `published` |
| `date` | ISO date. The Lyric Transformer's save writes the day it saved, and rewrites it when it saves again |
| `published` | ISO publish date, set at publish. Without it, `date` is read as the publish date |
| `source_wip` | The `docs/wip-*.md` file the song grew from, when there is one |
| `source_hash`, `transformations`, `version`, `character_count` | Written by the Lyric Transformer's save; keep them as they are |

Keep bracketed text out of unquoted values (a list such as `[ST, CC]` is fine; an item holding `[Spoken]` breaks the YAML and the entry drops out of the catalog).

### Body

- `## Lyrics` — the lyrics as pasted, the writer's spacing intact.
- `## Original Text` — the writer's text before transformation, verbatim, when the Lyric Transformer saved the entry.
- `## Style Prompt` — the prompt in a code block; the catalog reads the first code block under this heading.
- `## Exclude Styles` — as pasted, or a line saying the tier has no field.
- `## Settings` — one table row or bullet per control, named as on the Create screen (Model, Voice, Persona, Custom Model, Vocal Gender, Lyrics Mode, Duration, Max Mode, Weirdness, Style Influence, Audio Influence, Variety, Personalize), so the catalog can tally them.
- `## Generation Log` — dated lines: what was generated, what was kept, measured numbers.
- One bold status line. `**Status: WIP**` while unpublished. At publish: ``**Status: LOCKED — Published <YYYY-MM-DD>. <one-line description>. Audio at `docs/audio/<band>/<file>`.**``

The validator needs `status: published` in the frontmatter and a `LOCKED` or `PUBLISHED` status line to agree, the frontmatter publish date (`published`, else `date`) to match the line's, and the audio file the line names to exist.

## The COMPLETED WIP marker

When a song is published from a WIP fragments file (`docs/wip-*.md`), the file is marked COMPLETED and kept. It is never deleted: the fragments are the record of how the song came to be (the brainstorming that didn't make it, the direction changes, the cut images, the working titles), and the marker is what tells the next session, on this machine or on another after a portable sync, that the file is finished work and not something to pick up.

Write it with the script: `scan_wip_status.py` and `validate_sanctum.py` parse the marker, so a hand-typed one that drifts from their format leaves the WIP listed as live work.

`uv run "{skill-root}/scripts/scan_wip_status.py" "{project-root}" --mark-completed <docs/wip-….md> --title "<Published Song Title>" --date <YYYY-MM-DD> --songbook <songbook entry, project-relative> --context "<one line: the session, the band, the musical direction>"`

It puts the COMPLETED block at the top of the WIP, under its title and date lines, with the fragments unchanged beneath, and records the WIP as `source_wip:` in the songbook entry's frontmatter, so the scan ties the two together even after a rename. `status: marked` is done; `unchanged` means the WIP was already marked. Exit 2 names what it couldn't do (a missing file, a date that isn't ISO, an entry whose `source_wip` names another WIP): fix that and run it again.

### Listing WIPs in `memory/work/parked.md`

Before building or updating the sanctum's `memory/work/parked.md`, run `uv run "{skill-root}/scripts/scan_wip_status.py" "{project-root}" --format json` and work from its output instead of opening each file: a WIP reported `active` with no warning is pending work, and one reported `completed` is not. That file is where the next session looks for what to work on, so a finished WIP listed there gets picked up as a candidate.

A completed WIP kept in the list for reference goes under its own `### Resolved WIP fragments (historical record only — not active work)` subsection, with the songbook entry it became (`songbook_ref` in the scan). The validator reads a `###` heading containing "resolved" or "historical" as the boundary between active and finished work.

### An unmarked WIP for a published song

The scan's `correlation_warning` (with `correlated_by: source_wip | title`) names an active WIP that looks like the source of a published song. Confirm the song is published by finding its songbook entry, tell the owner in a line ("`docs/wip-X.md` is for a song already published as Y — marking it COMPLETED so it isn't picked up next session"), then write the marker as above.

When the match isn't certain, ask. The marker asserts that this WIP became that song, and on a WIP still in progress it would hide live work.
