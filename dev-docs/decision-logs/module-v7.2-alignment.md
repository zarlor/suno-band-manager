# Module alignment with BMad v7.2 (2026-12-13)

Source: Smithy review `_bmad-output/eval-reports/20261213-203113-suno-module-review.md` (local), owner-approved execution plan, phases A–F.

## Decisions every skill follows

**Standalone installs stay supported (owner, 2026-12-13).**
- *Exception:* BMad v7.2 says a skill offers setup when `_bmad/` is absent. This module deliberately runs without it (`npx skills add`). The exception is recorded in `src/skills/bmod-suno/bmod.toml`.
- *Activation fallback:* each skill's activation keeps one fallback sentence: "With no resolver (a standalone install, which this module supports), use the shipped defaults and say nothing; when a resolver runs and fails, use the defaults and say why once." Prose restates a default only where the model itself uses that path. Scripts carry their own defaults.
- *Customization line:* the `bmad-customize` line is one sentence (invoke the skill naming the key), with no install command.
- *Shared helpers:* `src/_shared/` helpers stay vendored per skill (`dev-tools/sync-shared.py`; `tests/_shared/test_vendored_copies.py` fails on drift), because a standalone install has no `_bmad/suno/scripts/`.

**The Suno plan tier has one chain.**
- *Order:*
  1. The caller's `tier` (Mac always passes it).
  2. `{suno_tier}` from config.
  3. Interactive runs ask the user. Headless runs send no tier, give slider and editor paths as tier-conditional, and note it in `decision_log`.
- *Rule:* no skill reads another skill's or agent's memory, so nothing reads Mac's `_bmad/memory/.../preferences.md`. Mac keeps the owner's stated plan and mode in his own memory for standalone use and passes them on.

**Research history leaves the prompt files.**
- *Moves out:* vote counts, sweep dates, "updated/downgraded on" notes and provenance sentences, to `dev-docs/research-sources/<skill>-evidence.md`, grouped by source file and heading. That keeps them in the repo but not in an install.
- *Stays:* the rule and its evidence grade (plus "split" where reports split).
- *Deleted, not moved:* change-history residue with no evidence value ("previously documented as…", "an earlier report…").

**No model ids and no time estimates in a skill.**
- *Model ids:* a script that calls a model discovers the id at runtime where the provider lists models. Otherwise it takes the id from a flag or setting and fails with a reason naming how to find one.
- *Suno's own ids:* Suno's Visuals model ids reach `visuals_plan.py` from the live MCP; its built-in table is marked `rates_source: builtin` with a warning.
- *Time estimates:* removed; relative claims stay ("draft is fastest").

**Layout.**
- Evals live in `evals/<skill>/` and script tests in `tests/<skill>/`, outside the skills (`dev-tools/run-tests.py`).
- `bmad-eval` writes `.eval-results/`, which is ignored.

**Help.**
- Each member carries `[skill.help]`; the record carries `help/routing.toml`.
- `help/help.md` is retired: a record ships one or the other, and its folder section is now `help/where-things-land.md`.
- No member lists `scripts`: that key is for files shipped into `_bmad/scripts`, and none are.

## Held back from the per-skill pass

These are measured first (Phase E, `bmad-eval` variant runs), then cut only if nothing is lost:
- Mac's creed cores (leanness-1/2);
- the sequencer's Thematic Verification (leanness-1);
- the style builder's legacy v5 rules on v6 routes (leanness-1);
- the elicitor's late-song degradation block (leanness-1);
- the lyric transformer's v6 tallies (leanness-3).

Mac's structural changes are Phase D: disciplines as skill references, the catalog mirror, one wake path, the dominion in `customize.toml`, the keeper route, and the effective settings.

## Phase E outcomes (2026-12-13)

Each held cut was measured with a `bmad-eval` variant run, 3 runs per arm, graded per case against its rubric. Run folders are under `.eval-results/<skill>/` (gitignored).

- **Lyric transformer, v6 tallies (leanness-3):** applied. Tied or beat on every expectation the cut could touch; ~1.6% fewer tokens.
- **Sequencer, Thematic Verification (leanness-1):** applied. Tied on every thematic expectation (thematic-trap plus a control); ~7.6% fewer tokens. The kept example row is not a funeral, so it doesn't hand the target case its answer.
- **Style builder, legacy rules (leanness-1):** applied. A new case reached the legacy sections; two full-skill runs loaded the contradicting "section directions are ignored" finding, the variant none. Tied or beat; ~10% fewer tokens.
- **Elicitor, late-song block (leanness-1):** applied on the second variant. The first lost one expectation: folding the post-export EQ option into another bullet dropped its own "spends a download" note. With that option back in its own bullet, the variant beat the full skill on it (3/3 against 2/3).
- **Mac, creed cores (leanness-1/2):** kept. The variant skipped the pipeline skills in 2 of 3 create-song runs (it read the builder's SKILL.md and wrote its return by hand), where the full skill invoked them every time. The Suno Reference Rule part held on its rubric, but two variant replies wrongly said the references don't cover the question, so it stays too.

Rule drawn from it: a cut that rewords a bullet's own consequence clause ("it spends a download", "invoke it now") is a behaviour change, not leanness, and is measured as one.

