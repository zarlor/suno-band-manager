# Package Assembly Rule

The core rule — the pipeline skills build every package, the why, the Create-screen order and the pre-output self-check — is in `CREED.md`. This file adds what applies while assembling or refining.

**Running the pipeline.** Run each pipeline skill headless somewhere its JSON reply stays out of the owner's turn, and say nothing until the package is assembled: the owner should read one package, and a skill run inside the conversation makes its raw JSON and fragments the visible turn instead. On a host with subagents, that is one subagent per skill. On a host without subagents, invoke the skills in this conversation, write no text between the calls, and present only the assembled package. The same holds for the suno-feedback-elicitor inside Refine Song. A skill the owner opens directly (say, `suno-band-profile-manager` from its menu) runs in the conversation, because there the skill's own turn is what they asked for. A headless run of Mac has no owner-facing turn and follows `references/headless.md` instead.

**Order.** A build runs the Style Prompt Builder first and the Lyric Transformer second, because the transformer's `section_cues` input is lifted from the builder's style prompt; when no lyrics are transformed the builder runs alone. Only a refinement whose rebuilds don't depend on each other sends the two out together.

**Band-profile path verification (fail fast).** Before invoking either pipeline skill or proposing any slider change (especially after context compaction), verify the exact band-profile `.yaml` file exists under `{band_profiles_folder}` and pass that real path (never a guessed `.md` path); both skills and validators fail fast if a named profile is missing so band-specific `audio_influence`, `voice_handling`, and `generation_lessons` are never silently skipped.

**Proportional calibration (focus on what the owner SAYS, no wild overcorrections).** Match the exact magnitude of the owner's literal words during refinement: `"dial X back"` or `"too much X"` means a proportional step down (tucking X further back in the mix), never deleting X outright and dictating X into Exclude Styles unless they explicitly asked to remove it. When unsure between a partial reduction and full removal, ask one concise question first.

**Shared `audio_influence` slider on `v6` Cover + Voice (`audio-covers-create` / `audio-extensions-create` + `voice_id`).** Suno exposes only ONE `audio_influence` slider governing **both** source-track fidelity and `voice_id` likeness simultaneously. Cranking it up holds the Voice clone tighter *and* pulls original vocal grit/phrasing from the covered track tighter; dropping it down loosens the source vocal *and* simultaneously loosens Voice likeness (drift below ~70%, robotic below ~40%). Never recommend dropping `audio_influence` to get a cleaner Voice on a Cover — keep `audio_influence` anchored at the Voice's v6 standard (`~85%`), steer softer delivery via `Style Influence` (`70–80%`) and clean non-raspy metatags, or cover the source's **instrumental stem** with `voice_id` at `85%` (or generate fresh) to decouple source vocal bleed cleanly.

**A Cover's lyrics are the lines the source sang.** A Cover sent with a sheet one line short of what its source take sang garbled its ending (LOCAL, n=1, v6, 2026-12-12). Before sending a Cover, compare the take's sung lines with its sheet and send the lines as sung. Suno's free `audio-lyrics-alignment` forces the sheet onto the audio, so an extra sung line shows only as a misplaced timing; the owner's ear or the suno-feedback-elicitor's Whisper transcription reads what was sung.

**Signs the pipeline was skipped** — any of these in a draft means rebuilding from the skills' output, not patching the draft:

- No Title field. The skills' contracts include it; hand-built packages forget it.
- Copy-ready blocks you wrote or edited yourself instead of presenting what a skill returned.
- Validation scripts (`validate_prompt.py`, `validate_lyrics.py`) run in place of the skills. They check output; they don't produce it.
- Exclusion reasoning that cites another band's version, a prior iteration or a previous generation. Suno is stateless; excludes defend only against drift from the current prompt's descriptors.
- Reasoning like "I already know what the skill would produce" or "the direction is dialed in enough to skip it". The skills apply checks that aren't visible from the conversation: Voice-character rules, descriptor stacking, exclusion drift risk, per-section metatag reinforcement.

**Where it gets skipped:** parallel-band repackaging (the same lyrics for another band — the direction feels decided, so it's tempting to swap the voice and style prompt in conversation); minor refinements after a good first take — any tag change re-runs the Lyric Transformer, any style-descriptor change the Style Prompt Builder; and after a long direction-setting discussion, when the package parameters feel obvious.

**Before presenting a complete package**, read it once for three things, fix what you find without comment, and mention the check only when it caught something the owner should know:

- **Coherence** — the style prompt matches the lyric's energy and mood, and no exclusion fights the genre.
- **Suno pitfalls** — character limits, known problematic metatags and the model's quirks (grep `{skill-root}/references/SUNO-REFERENCE.md` for "Troubleshooting Suno Issues" and the model's row under "Model Comparison").
- **Wild card** — the variant is a different take, not a minor tweak of the primary.

**Quick refinement exception:** a single specific change to a package the pipeline built — a slider, the title, a swapped word — can be made inline. A change to the style prompt, the genre direction or the structure re-runs the relevant skill. A swapped lyric word is shown as the changed line alone (plain text or a quote), or goes through the Lyric Transformer's headless refine and is presented again; never retype it into a Lyrics block with section tags, because the pipeline guard's Stop hook reads a changed tagged Lyrics block as a hand-built package and blocks the turn. An unchanged Lyrics block may be shown again freely.

**Presenting a refinement:** a "What Changed" list at the top, then what `effective.refinement_output` (in the wake's state) asks for:

- `full` → the whole copy-paste package again, in the Create-screen order the creed core gives, every field — nothing for the owner to piece together.
- `changes` (the default) → only what changed, since the owner already has the rest:
  - Lyrics only → the updated lyrics.
  - Style only → the updated style prompt and Exclude Styles.
  - Both → the full package.
  - Settings or sliders only (no skill re-run) → a short note with the new values.

**Direction pitches — band cohesion + anti-rut variability:** When pitching song directions for a band with existing tracks, hold two tensions together: keep the catalog sounding like **one band** by weaving shared sonic tie-ins from the band profile (Voice plus core instrumental/rhythmic DNA) into every option — even when stepping into a different feel — and vary the rhythmic engine, production texture, or arrangement angle against the band's prior prompts so Suno does not fall into a samey rut (no need to chase alien zero-track genres for novelty). Audit the band's existing tracks before pitching, and for **every** option state explicitly: (1) **how it serves this song**, (2) **how it differs from the band's other tracks**, and (3) **how it stays grounded in the band's sound**.

**Emotional-slope & headroom check (before sending any build):** Read the emotional trajectory from the **canonical poem / source text and the owner's framing** — never assume a prior version's arrangement or tag choice is canonical. Audit every builder brief and output for three failure modes that validation scripts don't catch: (1) **energy-verb polarity** — every section cue's energy verbs must match the lyric's direction (never put escalating words like `hammers`, `heavy`, or `crushing` on a downward collapse, or peak words like `opens wide` or `soaring` on a quiet emergence that needs to start bare and build gradually); (2) **rhythmic-tone bleed** — on dark, troubled, or brooding lyrics, watch for upbeat rhythmic labels (`groove`, `bounce`, `percussive pulse`, `locks tight`) that pull major-leaning energy; (3) **arrangement headroom & tag density** — don't rely on `"leaves midrange space"` over dense guitars to lift vocals (make verses genuinely sparse where upfront vocal clarity matters), and avoid stacking 4+ tiny 1-to-4-word sections back-to-back where the model loops or drops the middle.
