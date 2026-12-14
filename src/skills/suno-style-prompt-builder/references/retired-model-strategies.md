# Retired Model Strategies (retired 2026-09-09)

> Loaded by `:migrate` (when the source or target is a retired model) and when a user asks about an older record. Every pre-v6 model is retired: it can no longer generate, and songs made on it stay playable. Current-model guidance is in `references/model-prompt-strategies.md`.

Everything in this file describes models that can no longer generate. It stays because older profiles and songbook entries name these models and because `:migrate` reads it. Findings from this era that still describe features on v6 — the Voice-Character Principle, Custom Models, My Taste, the descriptor findings — live in `references/model-prompt-strategies.md`, and the "live"-family warning in `references/safety-tables.md`. Treat model-specific claims below as history until re-confirmed on v6.

## v4.5 Family (v4.5-all, v4.5 Pro, v4.5+ Pro)

### Prompt Style: Conversational

Write style prompts as flowing, descriptive sentences. The model responds well to narrative descriptions of the sound.

### Construction Pattern

```
[Genre and mood sentence]. [Instrumentation and texture sentence]. [Production and mix sentence]. [Energy and dynamics sentence].
```

### Example Prompts

**Indie folk-rock:**
> Create a melodic, emotional indie folk-rock song with organic textures and warm analog production. Acoustic guitar layered with subtle electronic elements, gentle percussion building through the song. Intimate male vocals with clear diction and restrained delivery, opening up on choruses.

**Upbeat pop:**
> Energetic, feel-good pop with a modern radio-ready sound. Bright synths, punchy drums, and a driving bass line. Female vocals with a confident, playful delivery. Big chorus with layered harmonies and a catchy hook.

**Dark electronic:**
> Deep, brooding electronic track with industrial textures and a slow-burning build. Heavy sub-bass, glitchy percussion, distorted synth drones. Minimal vocals — whispered, processed, barely human. Tension throughout, no release until the final drop.

### Tips

- Can be more verbose than v5 — the model handles longer descriptions well
- Conversational tone works: "Create a..." or "This should sound like..."
- Good for describing energy arcs: "begins with soft ambient layers, builds to..."
- Prompt Enhancement helper available in the UI — mention this to users

## v5 Pro (retired)

### Prompt Style: Crisp Film-Brief

Write style prompts as tight, evocative descriptors — like a creative brief for a film soundtrack. Emotional and textural language over technical specifications.

### Construction Pattern

```
[genre], [mood/emotion], [2-3 key sonic textures], [vocal character], [production quality notes]
```

Keep to **5-8 descriptors**. Each one should earn its place.

### Example Prompts

**Indie folk-rock:**
> indie folk-rock, melancholic warmth, acoustic guitar over ambient pads, breathy male vocal, intimate lo-fi mix with wide stereo field

**Upbeat pop:**
> modern pop, confident and bright, punchy drums, sparkling synths, female vocal with playful edge, radio-ready mix, big chorus harmonies

**Dark electronic:**
> dark electronic, industrial tension, sub-bass drones, glitchy percussion, whispered processed vocals, cinematic slow-burn

### Tips

- **Emotional descriptors beat technical ones:** "raw, yearning" > "120 BPM". Use rhythm nouns instead of BPM values: "halftime groove," "double-time driving," "shuffle feel." (v5 may respond better to BPM in style prompts than v4/v4.5 — see "Universal Rules" below — but rhythm nouns remain more reliable.)
- **Production-quality descriptors are highly effective in v5:** "radio-ready mix", "punchy drums", "wide stereo field", "crisp high-end", "warm bass"
- **Include mix notes:** register, tone, phrasing, harmony
- **Vocals sound more natural** in v5 — breaths, phrasing, harmonies are authentic
- **Better instrument separation** — can request specific instrument prominence
- **Composition-aware architecture** — v5 uses early style/genre info to maintain coherent sections throughout the song
- **Better nuanced interpretation** of complex prompts vs. v4.5
- **Full negative prompting support** — v5 handles in-prompt negatives ("no [element]") more reliably than v4.5's limited support
- **Existing v4/v4.5 prompts often work "even better" on v5** — migration is typically seamless
- **Section-level editing** available in editor — structure control shifted from prompt to editor
- Don't waste characters on things the editor handles (song structure, section ordering)

**Three-Pass Layered Prompting (v5 technique):**

For complex songs, build the prompt in three conceptual passes rather than trying to specify everything at once:

1. **Idea pass** — define concept, mood, genre (the style prompt core)
2. **Lyric pass** — write/refine lyrics with structural tags
3. **Performance pass** — add vocal delivery cues, energy tags, dynamics

This separates concerns and prevents overloading any single input field.

## v5.5 Pro (retired)

### Prompt Style: Same as v5 Pro — Crisp Film-Brief

v5.5 is an additive update over v5. It uses the same audio engine, metatags, and character limits. All v5 prompts work identically on v5.5, often with better results. No migration required.

### What Changed

- **Most expressive model yet** -- better at interpreting subtle, nuanced descriptors that v5 would flatten or ignore
- **More varied output** per generation -- generate 3-5 versions and pick the standout; the spread between "best" and "average" is wider
- **v5.5-optimized prompts can be more specific:** where v5 would use simpler terms like "808s, hi-hats," v5.5 responds well to granular detail: "deep sub 808s, glitchy hi-hat rolls, pitched vocal chops"
- 48kHz sample rate, up to 8 min generation, internal codename "chirp-fenix" (v5 was "chirp-crow")
- **Workflow paradigm shift:** v5.5 encourages generate -> inspect -> replace sections -> refine (not regenerate from scratch)

### What the field says about v5.5 quality (COMMUNITY, 2026-08)

Primary-source characterization of v5.5 is stable and close to unanimous, and it is less flattering than the release framing: **generic pop polish, muted bass, heavy compression, audible "AI hiss," plastic-sounding vocals, and character loss on covers** relative to v4.5 and v5. Genre-specific tells get named too (every v5.5 reggae groove opening with rim shots). Take it as the shape of the model's defaults rather than as a verdict — but two practical consequences:

- **It corroborates our own bass-forward limitation** (see "Bass Prominence" in `references/model-prompt-strategies.md`). Muted bass is not our prompting failing to land; it is what the field reports as the model's default balance.
- **Counter-programming the defaults is the job.** Production descriptors that fight compression and polish (`dynamic range`, `open mix`, `unpolished room sound`, `breathing room`) earn their place more on v5.5 than they did on v5.

**Within-track degradation past ~2 minutes — the most replicated technical claim in the 2026-08 sweep (4 independent reports).** Vocals lose timbre and turn robotic somewhere past the 2-4 minute mark ("ends up sounding like Alvin the Chipmunk"), and the style prompt reportedly stops being followed after the first 1-2 minutes. The circulating workaround is to **build in sub-2:00 segments and stitch**. This does not overturn our long-form work, but it does mean: when a long generation goes wrong in its back half specifically, suspect the length rather than the prompt, and consider whether the song can be built in two passes. It also raises the value of Replace Section on late material over full regeneration.

**Early-August 2026 wobble cluster (individually ANECDOTAL; the clustering is the signal):** broken composition and off-beat output (08-07), songs cutting off oddly (08-12), and a claimed A/B showing the v5.5 remaster engine adding high-frequency harshness versus native v4.5 even at Subtle strength (08-14). If output quality seems to have changed underneath a known-good prompt, this is a real possibility rather than user error.

### Tips

- All v5 Pro tips above applied -- v5.5 is additive, not a replacement
- Lean into specificity: replace broad descriptors with granular ones where you have a clear sonic vision
- When using Voices, reallocate the characters you save from dropping gender/vocal descriptors toward production detail
- When using Custom Models, reallocate the characters you save from dropping generic production descriptors toward song-specific creative direction
- The generate -> replace sections -> refine loop is more efficient than regenerating from scratch on v5.5

> v5.5's Voices, Custom Models, My Taste and Personalization Stack notes still apply on v6 and live in `references/model-prompt-strategies.md` → "Voices, Custom Models, and My Taste".

## v4 Pro (retired)

### Prompt Style: Simple Descriptors

Straightforward genre + mood + basic production notes. Less nuanced than v4.5+ models.

**IMPORTANT: v4 Pro has a 200-character hard limit** (not 1,000 like v4.5+/v5). Every word must earn its place.

### Construction Pattern

```
[genre], [mood], [key instruments], [vocal type], [one production note]
```

### Example

> indie folk-rock, melancholic, acoustic guitar and ambient synths, male vocals, warm production

### Tips

- **200-character hard limit** — be extremely concise
- Keep it simpler than v4.5/v5
- Don't over-describe — diminishing returns on detail
- Focus on genre accuracy and mood

## Universal Rules (the Retired Models)

The rules the pre-v6 prompts were built on, for reading or migrating an older prompt. A v6 prompt is built to `references/v6-build-core.md`.

1. **Character limits** — v4 Pro: 200-char hard limit. v4.5+/v5/v5.5: 1,000-char hard limit. All silently truncated at their respective limits.

    **Provenance caveat (added 2026-08-13):** these figures are **community-attested, not officially documented.** A full review of help.suno.com's article index on 2026-08-13 found **no** Suno article stating the 1,000-character style or 5,000-character lyrics limits — only third-party sites and API wrappers assert them. Nothing official contradicts the numbers either; they are neither confirmed nor refuted. Community reporting is also inconsistent (~200 chars for the v4 era vs ~1,000 for v5/v5.5; ~3,000 lyric chars on v4 vs ~5,000 on v5.5) — the v4-vs-v5 split is the coherent reading of that spread and is what we encode. Separately, Reddit-derived consensus suggests **soft** ceilings well below the hard limits: style under ~100 words and lyrics 100-120 words, past which content demotes to "optional suggestions" (ANECDOTAL, conflicts with the character-count figures). Keep enforcing 1,000/200 as the working limit, keep front-loading, and treat the limit as a validated-by-use convention rather than a documented platform fact. Verify in the live UI before changing the numbers.
2. **Critical zone (first ~200 chars)** — front-loaded terms have the strongest influence on generation. Front-load all essential genre, mood, and vocal descriptors within the first ~200 characters. Content beyond ~200 chars is supplementary but not wasted — it adds nuance and specificity. v5.5's improved descriptor interpretation may extend the effective window beyond 200 chars. A concise 100-char prompt can outperform a cluttered 200-char one, but a well-crafted 250-char prompt with specific descriptors can outperform a generic 150-char one. This is a priority guide, not a character limit.
3. **Word order is weighted** — front-loaded terms dominate generation. Priority order: Genre → Mood/Energy → Instruments → Vocals → Production. Whatever appears first sets the primary sound; everything after is progressively more "flavoring."

    **Exception for non-default vocal arrangements:** When the song requires a vocal arrangement that isn't the genre default (group backing vocals throughout a rockabilly or psychedelic-blues song, dual-vocal interplay in a singer-songwriter context, call-and-response in a genre where backing vocals are sparse), promote the arrangement descriptor to **position 1 of the style prompt** ahead of even genre. Example: `group backing vocals throughout, psychedelic swamp voodoo blues, narcotic gris-gris groove, ...`. Production-tested April 2026 on a song where positioning "group backing vocals" at position 3 produced inconsistent backing vocals; moving it to position 1 (combined with lyric-side wordless-chant intro — see lyric transformer's metatag-reference.md "Establishing Non-Default Vocal Arrangements") landed the pattern reliably. The genre signal stays strong enough at position 2 to drive the overall sound; what changes is Suno's pre-commit to the non-default arrangement being part of the song's identity.
4. **5-8 descriptors is the sweet spot** (HookGenius 1000+ prompt analysis, April 2026) — fewer than 4 produces generic results; exceeding 10 causes conflicting signals and quality degradation. Each descriptor should earn its place. **No community consensus exists on this number** (re-checked 2026-08): 4-7, 5-8, and 8-15 all circulate, each ANECDOTAL and none replicated against the others. Our 5-8 sits mid-range and is the most-repeated, so it stays the working default — but treat it as a default, not a finding, and don't argue a prompt down from 9 descriptors on the strength of it alone. **On v6, length is contested:** 18 users report better results from short, sparse prompts and 12 from long, detailed ones, with no controlled comparison (COMMUNITY, 2026-11); see `references/v6-build-core.md`.
5. **Hyper-specific beats generic** — "1980s synth-pop" not "pop"; "distorted electric guitar, power chords" not "guitar." Era descriptors instead of artist names: "late 70s disco" not an artist name.
6. **Genre and mood always go first** — they're the strongest signal (see rule 3)
7. **Never put style cues inside lyrics** — style prompt and lyrics are separate inputs
8. **No asterisks or special formatting** in style prompts
9. **Never put artist names in style prompts** — Suno strips them by policy (OFFICIAL); the rule and the decomposition check are in `references/safety-tables.md`.
10. **On v6, every negative goes in the Exclude Styles field** — inline negation reads as inclusion (VENDOR ×2 + COMMUNITY; 8 more users report negatives in the style text backfiring, 2026-11). *Retired-model history:* negatives went at the END of the style prompt ("no [element]" was the most reliable in-prompt phrasing), and v5 handled in-prompt negatives better than v4.5.
11. **Comma separation works across all models** — consistent delimiter
12. **Describe, don't command** — "dreamy shoegaze with female vocals" over "Create a dreamy shoegaze song." (v4.5 examples use "Create a..." which matches Suno's own v4.5 docs, but descriptive style generally works better.)
13. **Production tags are the most underused category** (HookGenius analysis) — adding even one production descriptor ("radio-ready mix", "punchy drums", "wide stereo") meaningfully improves output distinctiveness. Most users rely only on genre + mood.
14. **"Cinematic" is a universal quality modifier** — HookGenius's 1000+ prompt analysis found it consistently elevates production quality across every tested genre. Most versatile single tag for enhancing output. (Note: in guitar/bass-led arrangements, "cinematic" can pull keyboard/synth — see the Dangerous Words and Keyboard Triggers table in `references/safety-tables.md`. It is a texture modifier, not a genre.) On v6, 8 users report single words such as `cinematic`, `epic`, `arena` and `stadium` read literally, bringing crowds or a huge room (COMMUNITY, 2026-11).
15. **Conflicting tags produce bland compromise** — "aggressive, peaceful" or similar contradictions cause Suno to default to a generic middle ground, not an interesting hybrid. Opposing descriptors cancel out.
16. **Callback phrasing during Replace Section** — when using Replace Section or Extend, re-inject genre/mood and use callback phrases like "continue same chorus energy" every 1-2 extends to prevent drift.
17. **BPM in style prompts — treat numbers as a ballpark at best** — on v4/v4.5, BPM tags have zero detectable effect on Suno's output (confirmed by librosa analysis: songs tagged 60 BPM were delivered at 95.7 BPM; songs tagged 65-150 BPM across sections were delivered at a steady 123 BPM). The claim that v5 handles plain-text BPM better (e.g. `"deep house, 122 BPM, A minor, hypnotic groove"`) is now **contradicted by primary-source reports on v5.5**: users describe Suno using numbers "as a ballpark," a set 92 BPM coming back at 124, and "slow tempo around 85 BPM" returning fast — with **pace words reported to outperform numbers**. (Social note: people still write BPM into prompts by convention, so seeing it in a shared prompt is not evidence it worked.) Rhythm nouns and pace words are the reliable levers; include a number only as a directional anchor, never as a spec. On v6 the reports stay split: 5 users find a requested BPM not held, 4 find it held (COMMUNITY, 2026-11).
18. **Use rhythm nouns for tempo feel** — "halftime groove," "double-time driving," "shuffle," "breakbeat" lock rhythmic feel far more reliably than BPM numbers or tempo adjectives like "slow" or "fast." These describe specific drum patterns Suno can interpret.

    **Candidate — "number + pace word."** One publisher recommends pairing the BPM number with a pace word rather than using either alone: `95 BPM, slow and deliberate` over a bare `120 BPM`. ANECDOTAL, single publisher, not replicated. It is consistent with our triple-signal tempo stacking (which already pairs a number with a rhythm noun), so it is worth an internal A/B — but do **not** adopt it as guidance until we have run one, and note the A/B now starts from a **skeptical prior**: primary sources say the number contributes little and the pace word is doing the work (see rule 17). **Bracketed BPM remains prohibited** and was independently debunked again in 2026-07 community work: brackets belong to structure tags in the Lyrics field, and a bracketed BPM in the Style field "is not how the field parses." That reinforces our existing plain-text-BPM baseline.
19. **Perceived tempo is controlled through lyrics, not the style prompt** — Suno delivers a single steady BPM per song. Perceived tempo changes come from lyrical density (short fragmented lines = slower feel, packed lines = faster feel), arrangement dynamics (instrument dropout = slower feel), and half-time/double-time drum patterns. The style prompt can request rhythm nouns and "tempo changes" as priming, but the actual perceived control lives in the lyrics field.

   **Foundational principle (production-confirmed 2026-04-29):** Suno does NOT actually shift tempo within a song. When a style prompt requests "tempo shifts" / "tempo changes" / "dynamic pacing," what Suno produces is **arrangement-density variation** (instrumentation pullback for halftime *feel*, compression for double-time *feel*), not actual BPM changes. Underlying tempo stays absolutely constant. Confirmed across multiple production tracks where the prompt explicitly asked for tempo changes — librosa-measured BPM steady end-to-end despite clear felt-shifts in lucid vs. dense sections. **Practical implication:** "tempo changes" in a style prompt is an *arrangement* directive, not a *tempo* directive. Plan for one underlying BPM per song; use rhythm nouns (`halftime groove`, `double-time driving`) and arrangement framing to vary perceived feel within that fixed tempo. Felt-tempo readings should be taken from the densest section where the pulse is most countable. The lyric-side half-time and double-time drum-feel tags are the `suno-lyric-transformer` skill's job.
