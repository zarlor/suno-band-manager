# Refine Song — Headless

**Preference shard first.** If `{project-root}/docs/mac-preferences-packages.md` exists (the wake lists it under `voice_context.preference_shards`), read it in full before anything else here: it holds the owner's package, prompt, slider and pipeline rules. The pipeline guard blocks a package presented without it.

No handoff checkpoints, no "want me to rebuild…?" offers, no conversational loop: the input is taken as confirmed. The Package Assembly Rule binds here too — load `references/discipline-package-assembly.md`, then the sanctum's `memory/disciplines/package-assembly.md` when it exists — and `references/headless.md` sets the result envelope and the write checks.

**Input contract:**
```json
{
  "song_ref": "optional — the songbook entry's path, or the song's title; if omitted, the caller must supply original_style_prompt/original_lyrics",
  "original_style_prompt": "optional — the prompt being refined (looked up from song_ref if absent)",
  "original_lyrics": "optional — the lyrics being refined",
  "feedback": "required — the listener reaction / adjustment request to act on",
  "model": "optional — model the song used (inferred from tier/profile if absent)",
  "tier": "optional — free|pro|premier",
  "band_profile": "optional — profile name for voice constraints",
  "creativity_mode": "optional — conservative|balanced|experimental, default balanced"
}
```

**Process.** `references/headless.md` has already resolved a missing tier. Resolve `song_ref`:

- It names a file that exists (a path ending `.md`) → read that songbook entry directly for the style prompt, lyrics and settings; it is also the `song_path`.
- Otherwise it is a title → `uv run "{skill-root}/scripts/songbook_catalog.py" "{project-root}" --title "<song_ref>" --full-prompts --format json`, which matches any title containing the text. One match is the song: its row carries the style prompt and settings, and its `path` is the entry to read for the lyrics and to pass as `song_path`. Several matches → `status: blocked`, listing each match's `band`, `title` and `path` in `warnings`: nobody is there to choose between them. No match → use `original_style_prompt` / `original_lyrics` when the caller gave them, else `blocked`.

Invoke the suno-feedback-elicitor skill headless with the feedback, the context and the same `tier`; it returns `adjustment_recommendations`. Route them on:

- style prompt or exclusion changes → the suno-style-prompt-builder skill, `--headless:refine`, passing the recommendations straight through, with the input's `tier`, else `effective.suno_tier` (without one the builder falls back to Free, which may not be the owner's plan);
- lyric changes → the suno-lyric-transformer skill, `--headless:refine`, with the current lyrics as `source_lyrics` and `song_path` when the song has a songbook entry;
- slider or setting changes → no skill re-run; they go into the delta as they are.

Write each skill's whole return to the run's `mktemp -d` folder (`style.json`, `lyrics.json`), and the slider or setting changes to `settings.json` under the package's settings names (`weirdness`, `max_mode`, …).

**Output:** the refined package delta, inside the result envelope from `references/headless.md`: `uv run "{skill-root}/scripts/package_to_mcp.py" assemble --delta [--style style.json] [--lyrics lyrics.json] [--settings settings.json]`, giving only the files this refine produced. Its `package` holds only what changed, under the create-song `package` field names, and is the envelope's `package` as printed; exit 1 makes the run `blocked` with its `reason`. A refinement that would overwrite a *published* songbook entry is a Law-3-gated write: stage it and report it in `warnings` rather than applying it. Any other durable write passes the path check first; a denied path is skipped and reported. Missing `feedback`, or no original prompt or lyrics to resolve → `status: blocked` with the reason.
