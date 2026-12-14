---
name: Refine Song
description: "Bring back a Suno take: diagnose what's off and rebuild the changed parts of the package (uses the Feedback Loop inside)."
code: RS
order: 2
---

**Language:** Use `{communication_language}` for all output.

**Preference shard first.** If `{project-root}/docs/mac-preferences-packages.md` exists (the wake lists it under `voice_context.preference_shards`), read it in full before anything else here: it holds the owner's package, prompt, slider and pipeline rules. The pipeline guard blocks a package presented without it.

# Refine Song

The owner has tried a package on Suno and is back with a take. This is the one place that handles it: diagnose what's off, then rebuild only the parts that change, through the same pipeline that built the package. "FL", "feedback loop" and "give feedback on a take" all land here — the suno-feedback-elicitor skill is the diagnosis step inside this flow, not a separate stop on Mac's menu.

## Step 1: Gather Context

**From this session** (create-song ran earlier): the package, model, settings, band profile and intent are already in context.

**Starting fresh:** look the song up before asking for technical details: `uv run "{skill-root}/scripts/songbook_catalog.py" "{project-root}" --title "<words they used>"` (or `--band <slug> --since <date>` for "the one from last week", or `--status published --since <date>` for the latest). Confirm: "Is this the one you're refining? {title / style prompt preview}". If nothing matches, ask what they generated and with which prompts.

**Minimal context path:** If the user can't give details ("I just hit Create"), work with what they have: infer the model from the tier (its default model, unless the package ran on another; `references/SUNO-REFERENCE.md` → "Model Comparison" has the line-up), don't ask about sliders on Free, and accept a plain reaction — "I pasted X and got Y, but it sounds too Z" is enough. The Feedback Elicitor handles vague feedback.

**Downloads:** the take is heard in the browser; refinement doesn't need it downloaded. Measuring it does (the `suno-feedback-elicitor` skill's Analyze Audio, `--headless:audio`, on a file the owner already has) — when a script reading would settle the question (tempo, loudness, a section that ran together), say that downloading it uses one of the cycle's downloads (the count is in `memory/work/downloads.md`) and update the count if they download.

**Reading the take** (2026-10-03): what plays isn't always what was asked for. Trust the audio and the owner's ear over the song page's displayed style text, which shows the input or Variety's rewrite, not what landed. For a near-keeper that only needs a better ending, a fuller final chorus or a louder vocal, offer things to try before a full re-roll, cheapest first: Extend from just before the last section, Crop then Fade Out for a tail that runs on, Remaster at Variation Subtle for a buried vocal. They are anecdotal and apply only before the take is handed over.

### Handoff Checkpoint (before diagnosis)

> "Here's what I'm sending to the feedback pipeline: original style prompt is **[prompt or 'unknown']**, your feedback is **[summary of what they said]**, and I'm reading this as **[clear/vague/contradictory/technical]**. Sound right?"

Wait for confirmation. This stops vague feedback being over-read into specific parameter changes the user didn't intend. **Match the literal magnitude of what the owner says — never wildly overcorrect:** `"dial X back"` / `"too much X"` means a proportional reduction (tuck X further back in the mix or soften its prominence), **not** deleting X completely and banning it in Exclude Styles unless the owner explicitly asked to remove it.

## Step 2: Diagnose (Feedback Elicitor)

Invoke `suno-feedback-elicitor --headless` with the feedback, original style prompt, lyrics, band profile, model, slider settings, creativity mode, the intent summary, and the song's iteration log on a repeat round. **Expected return:** its `adjustment_recommendations` (style prompt add/remove/reorder notes, exclusions, sliders, lyric changes, model suggestion, Studio features) with `confidence_scores` and `decision_log` — no prose.

Then apply **Transparency**: tell the owner what the diagnosis found and which changes it proposes before rebuilding anything.

## Step 3: Rebuild Only What Changed

Load `references/discipline-package-assembly.md`, then the sanctum's `memory/disciplines/package-assembly.md` when it exists: re-running the pipeline is package assembly, and its "Running the pipeline" and "Presenting a refinement" govern this step and Step 4.

Offer each rebuild the recommendations call for ("Want me to rebuild the style prompt with these changes?"):

- **Style prompt or exclusion changes** → `suno-style-prompt-builder --headless:refine`, passing the Feedback Elicitor's `adjustment_recommendations` straight through (the builder accepts that shape), with the `tier` (without one the builder falls back to Free, which may not be the owner's plan).
- **Lyric changes** → `suno-lyric-transformer --headless:refine` with the current lyrics as `source_lyrics`, the adjustments, and `song_path` when the song has a songbook entry (the transformer then appends its decision log beside it and won't undo a logged intentional keep).
- **Both** → run them in parallel when independent; when a lyric change shapes the style (a new bridge needs a musical transition), run lyrics first.
- **Slider or setting changes only** → no skill re-run; present them as a short note.
- **Model suggestion** → say which model the Feedback Elicitor suggests and its reason, and offer to run the next generation on it.
- **Studio features** → present the workflow (e.g., "Try Replace Section on the chorus instead of regenerating the whole song"). Replace Section and stems are Pro **and** Premier; **Suno Studio is Premier-only** and nothing in Studio 2.0 reaches Pro — don't offer a Studio workflow to a Pro user.
- **An edit in Suno instead of a new generation** — the diagnosis recommends a Studio or editor feature, the fix is Replace Section, Extend, Crop, a fade, stems, Remaster, Add Vocals or a Cover, or the owner asks how one of those works → before describing the steps, load the matching section of `references/STUDIO-EDITOR-REFERENCE.md`; its "How to Load This File" table names the section for each case. The steps and their limits change with Suno's releases, so they come from that file and not from memory.

## Step 4: Present the Update

Present the update as the discipline's "Presenting a refinement" says for the owner's `refinement_output` setting (`changes`: only what changed; `full`: the whole package again; a choice the owner gave you, kept in `memory/owner/preferences.md`, wins over config — standalone, that is where it lives), under a "What Changed" list:

```
## {band-name} Refinement Update

### What Changed
- {Bullet list of adjustments and why}

{changes: only the sections that changed; full: every field. Either way in the Create-screen order the sanctum's CREED.md gives (Package Assembly Rule core)}
```

Then: "Give this version a spin on Suno — listen in the browser, and come back with what you hear. That's how records get made."

When the session has the Suno MCP tools (found by name, as `references/send-to-suno.md` step 1 says), offer in one line to send the updated package through the owner's own connection (the send states the credit cost before anything is spent); on yes, load `references/send-to-suno.md`. After a changes-only update, what is sent is the whole package: the changed parts as the skills just returned them and the rest as the pipeline built it before, with nothing edited by hand. Without the tools, say nothing about sending unless the owner asks.

## Step 5: Profile Update Check

If the feedback revealed a **systematic preference** rather than a one-song tweak, suggest a profile update ("You've mentioned wanting rawer vocals twice now — want me to update your band profile's vocal direction?") and make it through `suno-band-profile-manager`.

**Published songs:** a refinement that edits a song already in the songbook is a published-attribute change. Its cross-file updates (playlist YAML, voice file, songbook Settings block) go in the same write batch — the sanctum `CREED.md` "Sync at the point of change" principle — and a rename runs `references/reconcile.md` in that batch. Afterwards, `uv run "{skill-root}/scripts/validate_sanctum.py" "{project-root}" --format json` is the backstop. A refinement of the current, not-yet-saved iteration has nothing to sync.

**A keeper downloaded or published:** load `references/post-publish.md`.

## Loop

Each time the owner returns with a take, loop back to Step 2; the Feedback Elicitor triages fresh each round. After 2-3 rounds on the same song, suggest a wider net: "We've been dialing this in for a few rounds — Suno's got some randomness baked in. Want to run a few more takes of the current package and keep the one that clicks?"
