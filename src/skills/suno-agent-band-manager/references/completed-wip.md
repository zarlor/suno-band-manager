# The COMPLETED WIP Marker

When a song is published from a WIP fragments file (`docs/wip-*.md`), the file is marked COMPLETED and kept. It is never deleted: the fragments are the record of how the song came to be (the brainstorming that didn't make it, the direction changes, the cut images, the working titles), and the marker is what tells the next session, on this machine or on another after a portable sync, that the file is finished work and not something to pick up.

## The marker

Write it with the script: `scan_wip_status.py` and `validate_sanctum.py` parse the marker, so a hand-typed one that drifts from their format leaves the WIP listed as live work.

`uv run "{skill-root}/scripts/scan_wip_status.py" "{project-root}" --mark-completed <docs/wip-….md> --title "<Published Song Title>" --date <YYYY-MM-DD> --songbook <songbook entry, project-relative> --context "<one line: the session, the band, the musical direction>"`

It puts the COMPLETED block at the top of the WIP, under its title and date lines, with the fragments unchanged beneath, and records the WIP as `source_wip:` in the songbook entry's frontmatter, so the scan ties the two together even after a rename. `status: marked` is done; `unchanged` means the WIP was already marked. Exit 2 names what it couldn't do (a missing file, a date that isn't ISO, an entry whose `source_wip` names another WIP): fix that and run it again.

## Listing WIPs in `memory/work/parked.md`

Before building or updating the sanctum's `memory/work/parked.md`, run `uv run "{skill-root}/scripts/scan_wip_status.py" "{project-root}" --format json` and work from its output instead of opening each file: a WIP reported `active` with no warning is pending work, and one reported `completed` is not. That file is where the next session looks for what to work on, so a finished WIP listed there gets picked up as a candidate.

A completed WIP kept in the list for reference goes under its own `### Resolved WIP fragments (historical record only — not active work)` subsection, with the songbook entry it became (`songbook_ref` in the scan). The validator reads a `###` heading containing "resolved" or "historical" as the boundary between active and finished work.

## An unmarked WIP for a published song

The scan's `correlation_warning` (with `correlated_by: source_wip | title`) names an active WIP that looks like the source of a published song. Confirm the song is published by finding its songbook entry, tell the owner in a line ("`docs/wip-X.md` is for a song already published as Y — marking it COMPLETED so it isn't picked up next session"), then write the marker as above.

When the match isn't certain, ask. The marker asserts that this WIP became that song, and on a WIP still in progress it would hide live work.
