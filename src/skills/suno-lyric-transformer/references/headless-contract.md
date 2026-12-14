# Headless Contract

Read this when the skill runs with `--headless` / `-H`. The Band Manager agent calls it this way for every package with lyrics, so the return must be complete without a conversation. The entry's workflow still applies (Analyze the Input, Select Transformations, Transform, Check and Present, Decision Log and Handoff); this file covers the inputs, the defaults that replace questions, what is written, and what comes back.

## Modes

| Flag | Runs | Returns |
|------|------|---------|
| `--headless` (`--headless:transform` is the same mode) | Analyze the Input through Check and Present, with the defaults below | Transform return |
| `--headless:analyze` | Analyze the Input only | Analysis return |
| `--headless:refine` | Refinement (below) | Transform return, with `adjustments_applied` |

## Inputs

| Field | Notes |
|---|---|
| `text` | The source. Required except for refine |
| `options` | Codes, e.g. `["ST", "RA", "CD"]`. When given they win over `creativity_mode`. Check them with `uv run "{skill-root}/scripts/validate_options.py" "<codes>"` before starting |
| `creativity_mode` | `conservative` / `balanced` (default) / `experimental`; sets the default codes when `options` is absent (below). Any other value runs as `balanced`, recorded in `decision_log` |
| `band_profile` | Profile name, read from `{band_profiles_folder}/{name}.yaml` (or explicit path); its state comes from `analyze_input.py --profile` (see Band profile, below) |
| `direction` | Genre, mood, energy |
| `section_cues` | Per-section instructions from the style prompt's section map, e.g. `{"Verse 1": "riff continues under vocal, drums drive"}`. ST writes each into its section's tag verbatim (`[Verse 1 - riff continues under vocal, drums drive]`); a cue for a section the arc doesn't have goes in `decision_log` |
| `reference_tracks`, `language`, `model` | Optional context; `language` defaults to the source text's |
| `song_path` | The songbook entry, when one exists (decides where the decision log is written) |

## Flat Copy

If Suno's lyrics field needs a flat copy (for example, spacing pushes the text over the budget), return it in `flat_copy_lyrics`, taken from the `flat_copy` of `uv run "{skill-root}/scripts/spacing_check.py" --original <source> --transformed <lyrics> --flatten`, and add a caveat. `transformed_lyrics` stays the spaced, canonical version.

## Defaults That Replace Questions

Record each one you apply in `decision_log`.

- **Options:** `options` when given. Otherwise start from the entry's Select Transformations defaults for this input (pre-structured, over ~2,500 characters, short, raw) and apply `creativity_mode`:

  | `creativity_mode` | Codes |
  |---|---|
  | `conservative` | The defaults with CE in place of CC: promote the writer's own lines rather than write a new chorus |
  | `balanced` | The defaults as they are |
  | `experimental` | The defaults, with ST taking structural liberties using the writer's own lines: reorder sections, repeat or split lines, call-and-response, unconventional forms (the Band Manager's Jam mode). The writer's words stay theirs, since no one in a headless run can approve new ones: add FR or RE only when `direction` asks for a rewrite or new rhymes |
- **Non-Latin or mixed script** (`analyze_input.py` `script_type`): add a caveat; the line count it gives is the length of the scripts' `skipped_lines`, not a count by eye. Latin-script non-English text: run the checks and caveat that they are tuned for English.
- **Oversized input:** focus on the single strongest section that fits the budget and return `complete_with_caveats`. Block only if even that section is over the 5,000 hard limit.
- **Band profile:** a named `band_profile` whose `profile.state` is `not_found` or `malformed` returns `blocked` with the path and its `candidates`, because a caller who names a band expects its voice held; `no_writer_voice` proceeds, noted in `decision_log`.
- **Narrative section labels:** record each label you translate to direction in `decision_log`.

## Transform Return

**The reply is the JSON object alone:** no text before or after it and no code fence, so a script can parse it. Anything worth saying goes in a field: `caveats` qualify the lyrics, `warnings` carry only setup notices (a resolver that failed, one entry), `decision_log` the calls made.

`assemble_summary.py --spacing <json> --headless`, run on the exact lyrics you return (after the last edit; its `character_count` equals their length), prints `transformation_summary`, `cliche_report` (`null` when CD didn't run), `validation_result` and `spacing_check`: copy them as they are, adding only `replaced` and `kept` to `cliche_report`. Each `changes[]` entry takes its `lines` from the script's `change_lines`, never a count by hand: a line edit's `lines`, or, for a section the transform built (an ST tag, a section repeating the writer's own lines), the `line` of its tag in `added_tag_lines`, not the writer's lines under it. An edit with no line left in the lyrics (a removed title line) has `"lines": []` and quotes the source line in `detail`. `transformed_lyrics` carries no trailing newline (the scripts count it that way).

```json
{
  "status": "complete | complete_with_caveats | blocked",
  "reason": "one line, only when blocked",
  "caveats": ["degraded: syllable_counter.py failed, counts are estimates"],
  "warnings": [],
  "transformed_lyrics": "complete lyrics with metatags, writer's spacing intact",
  "flat_copy_lyrics": "only when needed: a paste aid, not the canonical lyrics",
  "transformation_summary": {
    "sections": ["Verse 1", "Chorus", "Verse 2", "Chorus", "Bridge", "Final Chorus"],
    "section_count": 6,
    "estimated_duration": "2:45-3:30",
    "transformations_applied": ["ST", "CC", "RA", "CD"],
    "syllable_range": "6-10",
    "character_count": 1850,
    "lyric_character_count": 1640,
    "metatag_character_count": 210,
    "character_budget": "1850/3000 (62%)"
  },
  "changes": [{"code": "RA", "lines": [7, 8], "detail": "split line 7 at the breath"}],
  "cliche_report": {"flagged": 3, "replaced": 2, "kept": ["phrase"]},
  "validation_result": {"status": "pass", "findings": []},
  "spacing_check": {"status": "pass", "line_edits": 4},
  "source_hash": "analyze_input.py metrics.source_hash, or unavailable",
  "decision_log": [
    {"assumption": "non-Latin lines 5-8 → structure only", "basis": "analyze_input.py script_type"},
    {"assumption": "band profile 'x' has no writer_voice → no voice constraints", "basis": "analyze_input.py profile.state"}
  ],
  "intentional_keeps": [{"keep": "cliche 'broken heart'", "reason": "central to the poem's thesis"}],
  "decision_log_path": "path written, or null",
  "adjustments_applied": [{"type": "section-restructure", "status": "applied | partial | skipped", "detail": "..."}]
}
```

`adjustments_applied` appears on refine only.

**Analysis return** (`--headless:analyze`): `status`, `reason`, `decision_log`, `source_hash` and `analysis`. The `analysis` object holds `structure`, `emotional_arc`, `hooks`, the `analyze_input.py` metrics, a syllable summary, and `recommended_codes` with a one-line rationale each. Transform fields are left out.

**Status.** `complete` is a clean run. Use `complete_with_caveats`, and say why in `caveats`, when lyrics come back but are qualified:
- the voice-preservation read flagged a real risk (whatever `decision_log` flags as a risk is also a caveat);
- a line that isn't the writer's was written (name it; it's also in `changes`);
- a length the writer asked for ("a whole song, not a sketch") isn't reached by `estimated_duration` (give both figures);
- a script failed and figures are estimates;
- oversized input was focused down;
- non-Latin or mixed script forced structure-only work;
- a flat copy was needed.

**Before returning,** check the draft against these, since no one reviews it after you:
- A section sung once is a verse, bridge or refrain, not `[Chorus]`: a chorus returns.
- A short poem uses one short-poem strategy from `section-jobs.md`, named in `decision_log`. A section-length finding never justifies padding (repeating a line to reach a minimum): leave the section short and say so in `decision_log`.
- Each edit carries the code of what was done, whatever the mode: any section built from the writer's own lines (a chorus, a refrain, an outro repeating the closing line) is CE, a newly written chorus CC, and a caveat never says lines weren't repeated when a section repeats them. When that departs from the mode's codes, `decision_log` says why.

`blocked` means no source text (or a path the scripts can't read), a named band profile that is `not_found` or `malformed`, no section that fits the hard limit, or options that cannot be reconciled (`validate_options.py` exit 1). Give a one-line `reason` and still return `decision_log`.

## Where Keeps Are Written

The decision log's name, format and append-only rule are the entry's Decision Log and Handoff step; headless, `song_path` decides whether it is written.

- **`song_path` given:** record the keeps of a log already beside it in `intentional_keeps`; then append this run's session and return the path in `decision_log_path`.
- **No `song_path`** (for example, the pipeline before the song is saved): write nothing. Return `decision_log` and `intentional_keeps`; the caller appends them as a session when it saves the songbook entry.

## Refinement

For `--headless:refine`, or an adjustment spec from the `suno-feedback-elicitor` skill, skip the full pipeline and apply targeted changes.

1. Apply each adjustment, except one that contradicts a logged keep: mark that one `skipped`, with the conflict in `detail`, and add a caveat.
2. Run the entry's Check and Present checks. `spacing_check.py` compares against `source_lyrics`, the writer's current version.
3. Append the session to the log when `song_path` is given (Where Keeps Are Written, above) and return the transform contract.

```json
{
  "source_lyrics": "the current lyrics text",
  "adjustments": [
    {"type": "section-restructure", "detail": "add a bridge between chorus 2 and final chorus"},
    {"type": "line-rewrite", "lines": [3, 4], "reason": "too wordy, needs tighter phrasing"},
    {"type": "metatag-change", "section": "Chorus", "add": "[Energy: building]"},
    {"type": "rhythmic-fix", "section": "Verse 2", "detail": "lines too long for vocal phrasing"}
  ],
  "context": {"band_profile": "profile-name", "original_intent": "dreamy indie folk song about loss", "model_used": "v6"},
  "song_path": "optional: the songbook entry"
}
```

Run `{workflow.on_complete}` (if non-empty) just before returning.
