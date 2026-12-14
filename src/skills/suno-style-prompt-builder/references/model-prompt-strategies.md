# Model-Specific Prompt Strategies

## How to Load This File

Conditional material for the v6 family, too large to read whole. Load only the sections the song calls for: pass each name below to `uv run "{skill-root}/scripts/strategy_sections.py" --section "<name>"` (repeat `--section` for several). A name is a heading or the start of one; a section comes with its subsections. If the script can't run, search the file for each heading and read that section whole, never the head of the file. The every-build rules are in `references/v6-build-core.md`. Every pre-v6 model was retired 2026-09-09 (OFFICIAL); their prompt styles are in `references/retired-model-strategies.md`. Suno changes behavior often, so web-search current documentation when uncertain.

| When the song has | Load |
|---|---|
| A Voice attached | Voices on v6 · Voices (a distinct feature |
| A Persona attached | Persona Style Prompt Integration · Persona and Inspo Playlist Behavior |
| A Custom Model | Custom Models · Voices and Custom Models (v5.5) |
| A counter-genre lean (accessible inside heavy, slow inside driving, acoustic inside electric) | Counter-Genre Prompting · Slider Guidelines |
| Uploaded audio, Extend or Replace Section | Slider Guidelines |
| A Cover, or prewritten music (a MIDI file, a rendered part) | Cover Feature · Slider Guidelines |
| A reference track or "sounds like X" | Reference Track Translation Guide |
| Distorted guitars masking the vocal | Mix balance for heavy material |
| A real tempo change | True tempo change |
| Brass-band genre words | Brass-Band Gravity · Brass-Out-At-Outro Limitation |
| A build, fade or quiet-loud-quiet arc | Dynamic Control via Style Prompt |
| An instrument or vocal-behavior question | Instrument-Specific Guidance · Vocal Behavior and Triggers · Descriptor Findings From the Retired Models |
| An exclude that keeps failing | Exclude Styles Field |
| A set length | Duration Slider |
| Iteration advice | Iteration Best Practices · Cover Feature |
| A migrate | Quick Reference · Universal Rules |

## Quick Reference

| Model | Status | Style | Notes |
|-------|--------|-------|-------|
| **v6** | Current — Pro/Premier | Ordered production direction | Suno's "reliable, precise" model (OFFICIAL); the default for a fully specified package |
| **v6-wild** | Current — Pro/Premier | Same as v6 | "Less predictable" (OFFICIAL). A wild-card route: the primary prompt *unchanged* on it, since it adds its own variation. Said to carry more of the older models' character and to be the only v6 model that renders some grooves (COMMUNITY) |
| **v6-mini** | Current — all tiers (the Free model) | Same as v6 | "Faster, more efficient" (OFFICIAL); some users rate it highly for following performance prompts and extending a song's back half (ANECDOTAL) — test it rather than assume it is weaker |
| v5.5 Pro | Retired 2026-09-09 | Crisp film-brief (same as v5) | Its Voices, Custom Models, and My Taste notes still apply on v6 |
| v5 Pro | Retired 2026-09-09 | Crisp film-brief, 5-8 descriptors | — |
| v4.5-all / v4.5 Pro / v4.5+ Pro | Retired 2026-09-09 | Conversational sentences | — |
| v4 Pro | Retired 2026-09-09 | Simple descriptors, 200-char limit | — |

Style field 1,000 characters, lyrics 5,000 (VENDOR); a generation runs up to 8 minutes; a Create costs 10 credits for two songs, Max Mode doubles it (OFFICIAL).

## Suno v6 Family (current — PREVIEW guidance)

Grades: OFFICIAL (Suno-documented), VENDOR (guide sites' own tests), COMMUNITY (several independent users), ANECDOTAL (one report), LOCAL-OBSERVED (this module's own renders, measured). Where these sections conflict with the retired-model findings, they win for v6. The six habits, the Controls defaults, tempo as feel, the guidelines and the genre notes are in `references/v6-build-core.md`.

### True tempo change

A generation keeps one tempo grid (LOCAL-OBSERVED: lyric tags asking for 65 → 150 → 65 BPM came back on one flat grid; with Variety off, Max on and feel words in both fields the chorus lifted, but the fast verse never went double-time). Other v6 takes *have* switched half-time to double-time (LOCAL-OBSERVED), so a feel switch is possible but unreliable.

For a true tempo change, use one of these (VENDOR, mostly pre-v6):

- Replace Section on that span (v6: the song's ⋯ More Actions → Edit → Replace Section opens the Create form with the song attached; the full Styles box is the lever, since there's no separate instruction box — write a short style prompt describing only that span at its new tempo; untested for tempo);
- Extend from the section boundary with a new style (the chain craft is under "Slider Guidelines");
- generate the sections separately and splice them.

Studio's BPM-aware tools are Premier-only (OFFICIAL).

### Voices on v6 (PREVIEW)

- **v6 doubles the lead and adds backing vocals without being asked** (LOCAL-OBSERVED: the vocal stem measured wider in stereo than the same voice on v5.5). Don't spend prompt words on "dual vocals" or harmonies. If the doubling is too much, the next test is "backing vocals" in Exclude Styles (untested).
- **Grit words — AND heavy/doom/sludge genre framing — roughen a Voice sample** (LOCAL-OBSERVED). "Grit", "gravel" and "rasp" anywhere near the vocal description or the genre head make a clean-leaning Voice sing rougher. Attach grit to instruments ("guitars with a gritty saturated tone") and keep the vocal line clean — and expect heavy/doom/sludge genre framing itself to add chesty distortion or excess grit even with zero grit words on the vocal. Add no vocal character the Voice lacks; words matching its real character may help (ANECDOTAL + LOCAL).
- **Voice UI `Styles (optional)` bleed & no in-place upgrade (OFFICIAL UI + ANECDOTAL):** a Voice's saved `Styles (optional)` field in Suno UI can bleed genre or vocal accent ("twang") into unrelated songs — clear it if unwanted. Pre-v6 Voices cannot be upgraded in place (`Voice (new)` vs `Style Voice (legacy)` exists only at creation time).
- **Vocal range tempering on v6 (LOCAL):** naming `"falsetto"` (even in Exclude) invites falsetto; bare `"tenor"` pushes high; `"chest-voiced"` can pull emphatic final words too low. `"baritenor"` + `"full-voiced, grounded, weight in the middle of the voice"` + Exclude `high belting, soaring high notes` held mid-range cleanly.
- **Voice harmonic key gravity — watch for album key-rut (LOCAL):** with the key left unspecified and a single Voice attached, about half the measured keepers landed in one relative major/minor key cluster. That makes relative-major modulations inside the Voice's natural pocket effortless, but **specify varied explicit keys across tracks** when building an album or EP so songs don't pool into one tonal rut.
- **Cold-exposure vs. hushed-groove defense & artificial grit (LOCAL, v5.5):** expressive Voice clones tend to over-dramatize in *cold sparse exposure*, not low energy per se — keep bass and drums carrying a hushed groove instead of stripping completely bare. Clean/soft clones forced into gritty arrangements produce artificial-sounding grit; match clone choice to the arrangement's grit and evaluate over 2 Creates (4 takes) minimum.
- **Blend:** on v6 the Voice sat at the old heavy-genre Persona's level against the band. The same voice on v5.5 sat well forward (LOCAL-OBSERVED). Harsh-vocal triggers such as "metal" fired less often with the clean-leaning Voice than they did with the Persona (LOCAL-OBSERVED, by ear).
- **Loudness:** both v6 renders came out about 3 LU quieter than the same band's v5-era catalog (LOCAL-OBSERVED). Check playlist loudness seams when mixing eras.
- **Official status:** Suno's Voices FAQ still says to select v5.5 and that *"Other models do not support"* Voices, although every pre-v6 model is retired, so official v6 support is undocumented. Voices work on v6 in this module's own testing (above). The Voice profile also has an optional *"Skill level"* field (beginner / intermediate / advanced), which users call "Singer level"; Suno doesn't say what it changes. One user suggests moving it when a Voice misbehaves, and another uploads "as professional level and not beginner", with Audio Influence raised, for a closer likeness (ANECDOTAL each; it matches the v5.5 "Professional, always" finding below).
- **Voice drift:** a saved voice sample can drift subtly across a song, away from the singer's true voice (LOCAL-OBSERVED, by ear). Other users report stronger drift with some Personas and Voices — lost rasp, identity changing mid-line (COMMUNITY). Regenerate, or accept it if the take works.
- **Own Voice against the stock vocal** (COMMUNITY): the stock v6 voices sound alike, a small pool of default voices recurring across users. The user's own Voice mostly avoids that (split), a detailed voice description (age, register, phonation) mostly escapes it, and a Voice made from the user's own singing keeps their timbre.
- **Persona or vocal description, not both** (COMMUNITY, split): with a Persona or Voice attached, the style field's vocal words fight it (the Voice rules below say the same).
- **A Persona or Voice made from a full song carries that song's melody** (COMMUNITY, split). For a new song, generate without it, then Cover the take with it (COMMUNITY).
- **Voices and Personas made before v6:** users split between ones that no longer match on v6 and ones that sound better (COMMUNITY, split), and pre-v6 Voices drift younger (COMMUNITY). Hear a pre-v6 Voice or Persona on one v6 take before building a package around it.
- **Limits users report** (COMMUNITY): one song can't take two Voices, and a Voice can't be created from a song with an upload in its history.
- **Accent snaps back to US English** (COMMUNITY). Lyrics written fully in the language help; `[EN]`/`[DE]` line tags worked for one user (ANECDOTAL).

### Mix balance for heavy material (PREVIEW)

If distorted rhythm guitars mask the vocal on v6, one tested approach describes the *relationships* in the mix, never numbers (COMMUNITY: one poster after many A/B generations on melodic metalcore, hard rock and punk, one confirming tester). Add it as its own block, separate from the genre, mood and performance lines. The tester found it "has much more influence than you seem to suggest", possibly reaching into the arrangement, so test it on one Create first. The block:

> In-Your-Face Vocals, Tight Vocal Compression, Punchy Upfront Vocals, Vocal-Focused Midrange Space, Rhythm Guitars EQ-Carved Around Vocals, Reduced Guitar Midrange Masking, Distorted Compressed Rhythm Guitars Pushed Back, Tight Cohesive Rhythm Section, Punchy Bass Guitar, Strong Bass Attack, Tight Bass Compression, Punchy Kick and Bass Locked Together, Controlled Low-End, Defined Kick Attack, Clear Instrument Separation

A shorter, partial version at the end of the style prompt fits a tight character budget.

### Known weak spots

- **Late-song degradation** — the mix muffles, cymbals turn tinny, drums go synthetic in the back half, past ~2-4 minutes. First reported worst in rock/metal; it is the most-reported v6 defect across genres (COMMUNITY). Onset clusters near 2:00 or halfway through, and dense metal is worst, so for a long heavy song plan the ending as its own generation from the start. For the symptoms and the repairs (split-Cover-stitch, songs under about 4 minutes, Max Mode split), invoke the `suno-feedback-elicitor` skill.
- **Narrower genre reach** — metal and high-gain guitar, DnB/EDM, reggae skank, Italo disco, and glam are the most-reported failures; pop, lighter rock, and folk the strongest. High-gain metal users report that any Persona or Voice pulls guitars and drums toward a synthetic timbre. Metal, the metal recipes and the styles outside the mainstream where users reach for v6-wild or v6-mini are in the genre notes of `references/v6-build-core.md`.
- **Genre and mood words pull stock sounds, odd meters get rounded, solo instruments get filled out, and classical reports split:** the guidelines and genre notes of `references/v6-build-core.md`.
- **Take-to-take variance can exceed the effect of a prompt edit** (VENDOR). Judge both takes, and change one control per generation.
- **v6-wild on covers — contradiction, not a rule** (ANECDOTAL): one user's cover recipe (v6-wild, Weirdness 50, Variety 25, My Taste off, plain-language style box) says wild "seems to follow instructions better" than v6, and a few others prefer wild for covers or first drafts. Suno describes wild as pushing "further from the prompt." One user who tried the recipe "got it working in one go" (ANECDOTAL); a reasonable thing to try on a cover that v6 keeps ignoring, not a default.
- **Voices** — reports are split between clones that stay themselves and clones that "sound like another artist." LOCAL-OBSERVED: a Professional clone blended into mixes better on v6 than it had on v5.5, including in a heavier band's lane.

Lyric-side v6 findings (section cues, `[Silence]`, comma placement, edge templates) belong to the `suno-lyric-transformer` skill.

## Retired Models

The retired models' prompt strategies (v4.5 conversational, v5/v5.5 film-brief, v4 Pro simple descriptors) are in `references/retired-model-strategies.md` — read it for `:migrate` or an older record.

## Voices, Custom Models, and My Taste (introduced on v5.5; the features carry onto v6)

What v6 changes about Voices is in "Suno v6 Family" → "Voices on v6". The findings below were made on v5.5.

### Voices (a distinct feature alongside Personas — Personas were NOT removed)

- Actual voice cloning from a 15s-4min audio sample with anti-deepfake verification
- Pro/Premier only
- **Skill Level dropdown** (Beginner/Intermediate/Advanced/Professional): reshapes how the model reads the voice; set Professional whatever the actual singing ability (see "Getting the best voice clone").
- Drop gender descriptors ("male vocals", "female singer") when using Voices -- the Voice already defines these, freeing characters for production detail
- Audio Influence for Voices varies by goal (higher than the 25% default for Personas). Independent testing (VENDOR) found the practical ceiling is lower than Suno's UI suggests — at 85%, resemblance only reached ~70% with increasing artifacts:

  | Goal | Range | Notes |
  |------|-------|-------|
  | Voice as subtle flavor | 30-40% | Gentle influence, maximum generation polish |
  | Balanced voice + quality | 40-60% | **Recommended starting point** — recognizable with manageable artifacts |
  | Identity-focused | 60-70% | Quality trade-off begins here |
  | Maximum fidelity (caution) | 70-80% | Diminishing returns; artifacts increase faster than resemblance |

  Start at 50% and iterate in 5-10% increments. **The "above 70% is counterproductive" line is community-tested general guidance, not a ceiling** — see the three qualifications immediately below. Profile per voice rather than treating the table as a law.

  **Official escalation path when a clone doesn't sound right (OFFICIAL):** Suno's own guidance is to **raise Audio Influence first**, and if that doesn't fix it, **rebuild the voice profile from a clean acapella.** That is the opposite direction from the community ceiling, and it is the sequence to follow when the complaint is "this doesn't sound like me" — turn it up before concluding the clone is bad, and re-record from clean source before concluding the feature is.

  **Per-voice profiling can land well above the community range (LOCAL-OBSERVED).** Module production profiling of one voice found **clean results at 85%** where **55% showed artifacts** — the inverse of the table's expectation for that voice. One voice, not a general claim, but it is enough to establish that the ceiling is per-voice rather than platform-wide. Profile each voice: run the same short prompt at 40 / 55 / 70 / 85 and keep the number that voice likes.

  **Values split by intent, not by a single sweet spot (COMMUNITY for the split, ANECDOTAL for each number).** Primary-source users report: **70+** to preserve source character when layering v5.5 polish over older-model structure; **80** to stop invented intros on covers; **50+** to stop invented lyrics; **30-40** when the point is to let a strong style prompt through. **CONTESTED counterpoint** from the same discussions: "doesn't matter what you set influence to — 5.5 sheds way too much character," which is consistent with the broader v5.5 character-loss reports.
- Pairs well with delivery metatags (`[Whispered]`, `[Belted]`, `[Breathy]`, `[Raspy]` etc.) -- Voice sets *who* sings, metatags set *how*
- **Personas still exist** alongside Voices, inside the Voices menu. Voices is actual voice cloning; Personas is style essence capture.
- **Voices on mobile and free plans** (OFFICIAL): iOS and Android, "now available to try on free plans. Do more on paid plans." Whether the free plan covers clone creation and use or only recording is not stated: check the live UI before telling a free-tier user what they can do.
- **Five identity layers now exist** — Style Persona, Voice, Lyricist, Custom Model, My Taste — and **stacking them creates conflict, not control** (ANECDOTAL). Before building on a Persona, that source recommends recognition, controlled-variation, and boundary tests, and recording the source song + model version + full recipe. That last part is exactly what our band profiles are for.

**Getting the best voice clone:**
- **Clean recording matters more than expensive hardware** -- minimal background noise, no heavy reverb. A quiet room with a decent mic beats a studio mic in a noisy space. No compression, no background music. 44.1kHz minimum sample rate. The cleaner the input, the better the clone.
- **Consistency WITHIN a single clip wins** -- pick a part of your recording where you sound most like a single, stable version of yourself. No style switching, no big dynamic swings, no mixed energy levels within ONE sample. Vendor testing found consistency dramatically outperformed mixed-register clips: "longer, more varied recordings underperformed compared to shorter, focused clips every time."
- **Optimal length is 20-30 seconds of clean consistent content per clip** -- longer samples (3+ min) actively underperformed in testing. Focus beats breadth within a single clip.
- **Variety across MULTIPLE clips, not within one** -- one clip works, three clips across different moods works better for capturing range and character. The resolution to the apparent consistency-vs-variety tension: each clip should be internally consistent (one stable character sustained), variety lives at the profile level by uploading multiple Voice profiles (e.g., "Narrative Rock," "Ballad Intimate," "Speak-Sing Confessional"). When a song is built, pick the Voice profile that matches the target vibe.
- **Natural delivery, not performance** -- Suno captures your natural vocal tone, not a performance. Sing or speak normally. First-take recordings that lean operatic, theatrical, or "poetry-voice" are a documented failure mode — the model captures the affect as character, and Voice generations will deliver that affect back on every generated song. Re-record if the first take feels performative.
- **Preserve vocal quirks, don't smooth them out** -- slight rasp, slide between notes, natural vibrato, sibilant character — the model captures character, and character is what makes a voice recognizable. Don't try to sound "cleaner" than you naturally do. (Sibilance is largely a mic technique issue, not a voice issue — angling the mic 15-30 degrees off-axis reduces direct sibilant hits without changing the voice itself. A pop filter placed further back also helps.)
- **Skill Level: Professional, always** -- in vendor testing Professional gave the most stable, consistent and usable results in every test, and the gap from Beginner was substantial. It can't be changed after recording: re-record a Voice that wasn't set to Professional.
- **Range considerations** -- the Voice captures your current range, not your historical peak. If your range has narrowed, song selection for Voice tracks should work within current comfort. Most heartland rock / Americana / singer-songwriter territory doesn't require wide range anyway — it requires conviction.

**The v5.5 Voice-Character Principle:**

v5.5 Voice cloning trains on the user's vocal samples and captures **vocal character** — timbre, lilt, vibrato tendencies, attack patterns, dynamics behavior, mic artifacts. That's the literal training. There is no "trained genre gravity" — Suno adapts the captured character to the genre prompt: a Voice trained on a sample in one style can be used for songs in many styles. Training material genre ≠ output generation genre. (Example: a Voice trained on a Renaissance bawdy-song sample reliably generates folk, soft rock, and belt-forward arrangements depending on the song's prompt direction.)

**What Voice clones actually do:** They carry vocal character — how the singer delivers (breath, attack, held-note dynamics, vibrato tendencies, mic artifacts). This character is genre-neutral in itself. Suno's base model does associate some vocal characters with arrangement-default genres, which can *look* like "gravity" in early generations when the prompt is weak — but the cause is arrangement-default inference from voice character, not genre pre-baking in the clone. At most, the voice NAME itself (a clone called "Rock" vs one called "Soft") can lean Suno's interpretation via name-as-hint, but this is a subtler effect than the "gravity" framing implied. When matching a Voice to a song, frame it as **"the captured character fits X register well"** or **"this character's lineage is compatible with Y lane"** — NOT **"fighting the Voice's trained gravity toward Z."**

**Practical rules when shaping a song with a Voice:**

1. **Drop descriptors that duplicate what the Voice already delivers.** If the Voice captures vulnerable-breathy delivery, don't add "vulnerable delivery," "breathy," "soft male vocal" to the style prompt — they're redundant and can conflict with the captured character Suno will already reproduce. Use that budget for song-specific arrangement direction instead.

2. **Load descriptors that specify what the song needs from the arrangement.** The style prompt drives arrangement (instrumentation, genre, production, dynamics); the Voice provides the vocal character. Be explicit about arrangement — "overdriven rhythm guitar with crunch," "driving mid-tempo rock groove," "intimate fingerpicked acoustic" — rather than redundantly labeling what the Voice does.

3. **Keep Style Influence tight (65+)** so the prompt leads the arrangement firmly. The Voice character will shape the vocal delivery within that arrangement regardless; Style Influence governs how much the prompt directs the band.

4. **Never specify Vocal Gender when a Voice is active** — Voice defines it. Leaving Vocal Gender empty lets the Voice do its job; specifying can fight it.

5. **Voice-aware exclusion strategy** — when the Voice physically cannot produce harsh/screamed vocals (most clean-voice Voice clones can't), harsh-vocal exclusions are wasted Exclude Styles space. Focus exclusions on production and genre-direction protection (`heavy metal, heavy distortion, steel guitar, autotune, pop sheen`) instead of vocal protection. The clean Voice IS the natural guardrail against harsh vocals — trust it and reclaim the exclusion budget for what actually needs protection.

6. **Audio Influence floor caution** — the 30-40% "subtle flavor" range in the table above works with Professional-level Voices. For non-Professional Voices, dropping below ~40% can trigger a robotic-timbre failure mode where Suno's default interpretation bleeds into the Voice character and lands in uncanny valley. If a Voice wasn't set to Professional at recording time, keep Audio Influence at 50%+ until re-recording.

**Practical case study (what it actually validates):** A song written for a vulnerable-folk-leaning Voice clone but styled as heartland southern rock. First attempt used "warm vocals, vulnerable storytelling, clean male delivery" in the style prompt — all descriptors the Voice already delivered — plus "gentle Wurlitzer touches" and Audio Influence 20% (a Persona genre-departure setting, wrong for Voices). Result: robotic timbre, keyboards dominated the mix, too laid-back for the intended rock urgency. Fixed by: (1) dropping all vocal descriptors the Voice already delivered, (2) killing keyboards entirely from the style prompt, (3) loading rock-forward arrangement descriptors ("overdriven rhythm guitar with crunch," "cutting lead guitar accents," "driving mid-tempo rock groove"), (4) raising Audio Influence to 55% (Voice sweet spot), (5) removing harsh-vocal exclusions (the clean Voice couldn't produce them anyway), (6) specifying "heartland southern rock" as the genre anchor. Result: recognizable voice identity with the target rock arrangement.

**What the case study validates:** (a) correct Audio Influence setting for Voices (55% sweet spot), (b) don't duplicate descriptors the Voice already delivers, (c) specify arrangement/production direction explicitly.

### Custom Models

**How to make one (OFFICIAL unless marked):**
- Pro/Premier only, up to 3 models per account. In Create, open the model picker (top right) and choose **Create Custom Model**; add at least 6 tracks (Bulk Upload takes several at once), name the model, and create it; once trained, it appears in the model picker. Existing models were upgraded so that "v6 powers your model".
- **Which tracks:** audio you own the rights to, and Suno says that "includes your Suno library" — the user's own Suno songs are allowed. But the dialog's library browser lists only *uploaded* songs ("Custom models are only available for uploaded songs", OFFICIAL UI text), so songs generated in Suno must be downloaded and re-uploaded (COMMUNITY), which **spends the monthly download allowance** (Pro 20, Premier 60). Re-uploaded Suno songs are sometimes flagged as copyrighted and sometimes pass (reports conflict). No other person's voice on any upload (Terms).
- **Cost and limits (Suno's own UI text):** training costs **100 credits** on Pro and Premier alike, and every retrain is a new model, so another 100. At least 6 songs; the dialog says "Upload 24+ songs for best results" and stops at a per-account maximum (100 by default). What Premier's "2x the inputs" means is unconfirmed. Any audio file type is accepted, and no length rule is published. A **Base model** choice (v6-mini / v6 / v6-wild) may appear in the training dialog; no user has reported seeing it. **Still undocumented:** whether a Voice, Persona, Max Mode, Exclude or Remaster works with a Custom Model on v6. Section editing and multimodal inputs do (OFFICIAL).
- **Changing one:** you can't add tracks to a trained model; delete it from the model picker (permanent: "This cannot be undone") and train a new one for another 100 credits. Renaming is supported. With three slots, keep one style lane per slot.
- **Check the picker after attaching anything (OFFICIAL UI behaviour):** feature support is set per model, and when an attachment isn't supported the Create form switches the model ("Model was automatically changed to support your selected conditions") or removes the attachment. After adding a Voice, cover source or audio to a Custom Model generation, confirm the picker still shows the Custom Model.
- **Sharing (OFFICIAL):** Premier users can share a Custom Model with collaborators, "Now, with 2x the inputs." Sharing is Premier-only, up to 10 people per model. Per the live UI text: invite by username; collaborators "generate on their own credits", "can't edit, delete, or re-share this model", and "never see its training songs"; removing someone stops new generations, and songs they made stay theirs. Nothing official says what "2x the inputs" means, and the suno.com/custom-models page still says models "can't be shared, published or selected by other creators" — don't quote a new training limit.

**When to use one:**
- **Use it** when a band has a settled sound and enough finished tracks in that one lane to train on — 10–15 consistent finished mixes is the common advice; 6 is only the floor. It suits continuity work (the next song on an album, more songs in an established sound) better than exploration: a tightly trained model pulls other genres back toward its own (ANECDOTAL).
- **On v6, reports lean to gains** (COMMUNITY, split), mostly from models trained on the user's own pre-v6 Suno songs: "I trained a V6 model on my best 30 tracks from 4.5+ and it's a huge gap up." Users trained on 25 to 70 tracks; one user's figure is "24+ is the sweet spot" (ANECDOTAL), the number the training dialog itself gives. Against: no audible change, or songs that fall apart even when the model sounds like itself. A model can't add a trait its material lacks: one trained on 50 drumless ambient tracks "still adds drums". Offer it as worth a try, not as the fix.
- **Skip it** while a band is still finding its sound, for a one-off song, or for a catalog that mixes unrelated styles (a mixed 8-track set gave "mush", ANECDOTAL). A strong style prompt plus a Voice is the lighter route there.
- **Watch for copying:** users report a model reproducing recognizable melodies or chord progressions from its training songs (one estimates about 1 in 5 tracks); smaller sets copy more. Listen for it before publishing.
- **Heavy genres on v6:** one report keeps the musical identity but turns high-gain guitars into "a distorted synth or keyboard patch"; the same shift is reported with Personas and Voices. Results elsewhere are split (positive for emo/orchestral and symphonic rock, failure reported for indie rock).
- Whether a model learns vocals, and whether it adds creativity or only recombines, is contested; a Voice is still the tool for who sings.
- Drop generic production descriptors your model already knows -- if your Custom Model was trained on lo-fi indie tracks, you don't need "lo-fi warmth" in every prompt
- Think of Custom Model as "producer" and the prompt as "songwriter" -- the model brings the sonic palette, the prompt brings the creative direction
- Train separate models for separate styles -- mixing genres in training data confuses the model

**Training Data Best Practices:**
- **Format:** WAV at 44.1kHz preferred. Heavily compressed MP3 at low bitrates introduces artifacts that interfere with feature extraction.
- **Loudness:** System auto-normalizes (RMS leveling, DC offset removal, spectral masking, onset detection, key/scale estimation). Dynamic range preservation matters more than loudness — streaming-standard ~-14 LUFS is a reasonable baseline. Over-limited/brick-wall-mastered tracks may lose the dynamic character the model is trying to learn.
- **Quantity:** Minimum 6 tracks. 8-12 stylistically consistent tracks is the inferred sweet spot. No documented upper limit. Emphasis from all sources is on stylistic consistency over quantity.
- **Length:** Full-length tracks (3-5 minutes) provide richer training data for arrangement pattern learning. Short clips may not contain enough structural variety.
- **Quality:** Clean, well-mixed audio with minimal background noise and no heavy reverb. The system isolates vocals from mixed audio automatically, but acapella recordings may yield higher quality vocal style capture.

**Overfitting Mitigation:**
- Training data too narrow/homogeneous causes repetitive output with reduced variety
- Include variety within your chosen style lane — different tempos, moods, arrangements, instrumentation variations
- Overly detailed prompts + tightly-trained Custom Model = 'narrow and repetitive as if the AI has fewer options'
- Keep prompts shorter/simpler when using a well-trained Custom Model — it already knows your baseline

- **Voice + Custom Model is the most powerful combo:** who sings (Voice) + what style (Custom Model) + detailed prompt (creative direction)
- **Privacy/consent note (VENDOR):** The consent required to use Voices and Custom Models grants Suno permission to use your data for training their global models. This is NOT optional and NOT a private silo — you are uploading your creative fingerprint to their infrastructure.

**Voices limitations:** Voices is directional influence, not true vocal reproduction — the output drifts across generations and lacks true identity consistency (VENDOR). Realistic for demo vocals, pre-production emotional direction, and hearing yourself in new compositions. **Not suitable for** spoken word/narration (Voices drifts toward singing patterns, inconsistent tone between sections, unnatural pacing in longer spoken passages — Suno remains music-first).

### My Taste

- Passive personalization that shapes generation defaults based on your listening/generation history
- All tiers (including free), enabled by default
- Takes 20-30 generations to show noticeable influence
- **Magic wand / Style Augmentation:** the **pencil-and-stars button** on the Styles field (hover text: "Personalize style prompt to match your taste") auto-generates a personalized style description from your My Taste profile. This is the primary way My Taste manifests. **It pre-fills the Styles field with ordinary, editable prompt text** (verified in the live UI) — you can rewrite any part of it before generating. That matters for how you reason about it: the wand is a drafting shortcut, not a hidden layer applied at generation time, which is why explicit prompt content always wins.
- **Detailed manual prompts always override My Taste** — if you provide your own style prompt, My Taste is subordinate. Suno's stated boundary: "My Taste influences defaults, not your explicit prompts. A detailed style prompt always overrides My Taste preferences." The wand's behavior corroborates this mechanically: what it contributes arrives *as prompt text you can edit*, so a prompt you wrote yourself is not competing with anything hidden.
- **Controls: it CAN be turned off.** Avatar menu > "My Taste" to view, edit, or disable. Users confirm three separate counteractions: **delete individual entries**, **deactivate the feature**, and **write `...` into the taste board** (reported to restore variety). Location detail: **desktop browser only** — expand the nav, three dots, My Taste; on mobile you need browser mode. COMMUNITY.
- **On v6, some users turn it off to stop style rewriting** (COMMUNITY): My Taste / Personalize off stopped the same rewriting of the style prompt that Variety above *Exact style* does. The package default is already Off (`references/v6-build-core.md`).
- **The magic wand has its own toggle.** Turning My Taste off does not stop the wand from using the profile — there is a **separate control to make the wand disregard it**, and it has to be switched off independently. COMMUNITY. If a user says they disabled My Taste and still see its fingerprints, this is the first thing to check.
- **What contamination looks like** (COMMUNITY, concrete user reports): a stray element from the profile — one user's "train wheel foley," another's Swedish-language pull into English songs — appearing across unrelated generations, and profile elements surfacing **despite being listed in Exclude Styles.**
- **Profile-content guidance (ANECDOTAL, single experienced user) — and what it is NOT:** the advice is that a **hand-edited** My Taste profile works better carrying **no genre identifiers and no specific instruments** — only production and sonic qualities, moods, thematic overtones, and vocal qualities stated as universal generalities, because genres and instruments in the profile are what produce cross-genre bleed. **This is editing advice, not a description of what Suno produces.** Suno's own auto-derived wand pre-fill freely includes genre labels, named instruments, and even a numeric BPM (verified in the live UI). So a pre-fill full of genres is not evidence the profile is misconfigured — it is just what the auto-derivation does.
- **"Genre Overrides" free-text field.** The My Taste profile-edit screen exposes a field labelled **Genre Overrides** — observed in the live UI; untested. It presents as though it expects genre tags, but it accepts free text, and **whether non-genre values (a BPM, a production descriptor, an instrument) do anything at all is entirely untested.** Do not build guidance on it, and do not tell a user it accepts BPM — only that the field exists, takes free text, and has not been tested.
- **Competing explanation worth knowing:** the user who most thoroughly investigated homogenising output tested My Taste on and off, different models, sliders, and browsers, and **nothing fully restored variety**; the hypothesis with support was **per-workspace accumulation** — "a fresh workspace restores variety." COMMUNITY observation, mechanism unverified. If a catalog starts sounding same-y, a new workspace is a cheap thing to try alongside the My Taste controls.

**Reproducibility consequence (COMMUNITY).** Whatever the mechanism, My Taste is a **per-account layer that shapes defaults** — built from history, likes, and skips, biting after roughly 20-30 generations, active on all tiers including free. **The consequence for prompt building: a vague prompt is no longer reproducible across accounts — a detailed one is.** Two people running the same thin prompt on different accounts get different pulls; the same fully-specified prompt lands the same way. This argues directly *for* the fully-specified-package bias this skill already has: specificity is now a reproducibility mechanism, not just a quality one.

### Personalization Stack

Layers from broadest to most specific:
1. **My Taste** -- shapes generation defaults passively
2. **Custom Model** -- sets production DNA and sonic identity
3. **Voice** -- applies a specific vocal tone and character
4. **Prompt** -- steers the specific song (always the most important layer)

## Descriptor Findings From the Retired Models (re-test on v6)

Tested on v5/v5.5. Where the v6 section is silent these are hypotheses to re-test, not rules; pre-v6 evidence never vetoes a v6 test.

**Tested v5 Pro descriptors (from live testing):**
- "down-tuned" and "crushing" — effective for pushing v5 from rock toward metal weight
- "raw melodic singing" — key phrasing for gritty-but-not-screaming vocals (overcorrects less than "clean singing with grit on peaks")
- "dual gritty male vocals" + "raw melodic singing" — achieved gritty-but-melodic without triggering screaming
- "heavy swamp metal" with Exclude Styles blocking screaming — got heavy without full scream on v5
- NOLA funk elements came through well across multiple sections on v5
- v5 had more dynamism and better section transitions than v4.5+ Pro for complex multi-tempo songs
- "NOLA funk groove" functions as BOTH a genre descriptor AND a rhythmic looseness instruction — NOLA funk and jazz are inherently rhythmically loose (swing, syncopation, playing around the beat). This makes it a better vehicle for odd time signatures and time changes than pure metal, which tends to be metronomically precise. Non-obvious but powerful finding.

**Confirmed Descriptor Effects (from community research):**

These descriptors produce consistent, predictable results across v5 generations:

| Descriptor | What Suno Produces |
|---|---|
| `atmospheric` | Reverb, space, ambient pads |
| `airy` | Reverb/space on vocals |
| `lo-fi warmth` | Vintage character, low-pass filtering |
| `polished radio-ready` | Clean, modern, commercial mix |
| `unpolished room sound`, `natural room ambience` | Less processed, room sound — **use these instead of `raw live recording`**; see the "live"-family warning in `references/safety-tables.md` |
| `driving` | Forward momentum, energetic basslines |
| `lush` | Layered pads, dense production |
| `punchy` | Low-end presence, tight transients |
| `wide stereo` | Spatial separation |
| `gated drums` | 80s-style drum processing |
| `vintage Rhodes` | More specific/effective than "piano" |

**Confirmed Suno behavior (from Gemini analysis of production outputs):**
- "NOLA funk swing" lands as syncopation, not true swing — Suno interprets swing as a syncopation instruction rather than a jazz swing feel
- "Odd time signatures" is consistently ignored in 4/4 rock/metal context — the strong 4/4 pull of rock and metal genres overrides time signature instructions
- Suno adds unscripted guitar solos regularly — expect them even when not requested, especially in rock/metal genres
- Structural/section directions embedded in long style prompts are largely ignored — Suno treats the style prompt as a tonal palette, not a roadmap. Use metatags and the editor for structural control, not the style prompt.

## Universal Rules (All Models)

*Written against the retired models. Where the v6 rules (`references/v6-build-core.md`) disagree — negatives, descriptor count, prompt shape — they win for v6.*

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

## Duration Slider

The Create form's Duration control (OFFICIAL; the range as the live form shows it): Auto, or a Custom target from 0:10 to 6:00, set before generating; a generation can run up to 8 minutes. It needs Style set to Custom: if the slider is missing, check that first, then a gradual rollout. Suno documents nothing more, so the rest is reports (COMMUNITY unless marked).

- **Auto:** v6 gravitates toward about 3:20–3:45 and pads short lyric sheets (under about 120 words) with unprompted mid-song breaks and long closing tails (LOCAL). A longer song body or a post-generation cut fixes it; stop wording doesn't (`references/v6-build-core.md`, "State both edges").
- **A target, not a contract, failing both ways:** a hard cutoff at the target with no resolution or fade; rushed delivery, skipped sections or mid-phrase termination when a short target meets heavy lyrics (the model bends the BPM and crams syllables to hit the number); on a long target, a premature end followed by a restart to fill the time. On v6, users report set durations not held.
- **Adherence is inconsistent, and the reports split sharply;** nobody has explained the variance.
- **Worst on Covers, remixes, Extends and Custom Models,** where results come back far longer than set, with garbled audio: treat duration targeting as unavailable for derivative operations.
- **Weirdness at 100 reportedly breaks it,** every output running to 7:59 (ANECDOTAL).
- **Auto first, then Custom.** Run Auto to find the song's natural length, then set Custom at natural +10–15 s so the ending has room to resolve. The reported "golden length" is 2:00–3:30.
- **Pair a set length with an explicit `[Outro]`** (ANECDOTAL), the mitigation for the hard cutoff; the reported form is `[Outro – short resolved ending]`, and the ending tags are the `suno-lyric-transformer` skill's job. The slider is "a production decision, not a repair button."
- **Sending through the Suno MCP:** `audio-create`'s `duration_strict` defaults to `true` and can cut a slow song off mid-word (LOCAL). Pass `duration_strict: false`, or leave 15–20 s of runway past the vocal's finish.

Set a length only when the target is a real requirement (a placement, a playlist slot), and set it from an Auto run rather than a guess; otherwise the words decide the length.

Time-based instructions at the top of the lyrics (`lyrics begin at 0:00; instrumental only after 1:45`) are not reliably parsed (COMMUNITY + LOCAL): harmless as an extra, never load-bearing. A short instrumental intro is Suno-standard, and a post-generation crop is the only deterministic control of where the vocal starts; lyric-side timing is the `suno-lyric-transformer` skill's job.

## Brass-Band Gravity — Aggressive Counter-Emphasis Required

When the prompt includes brass-band genre descriptors (`brass band`, `second-line`, `sousaphone`, `New Orleans funk-rock-brass fusion`, etc.) and a non-brass instrument must surface, frame that instrument as a genre modifier and mention it several times in the critical zone: brass-band conventions are trained so deeply that a single mention gets buried, even at position 2.

**Production-confirmed pattern (A/B on a brass-fusion track):**

| Descriptor approach | Result |
|---|---|
| Genre-first + single guitar mention at position 5 (`Modern New Orleans funk-rock-brass fusion, ... electric guitar accents, ...`) | Guitar buried in output; brass dominates the mix |
| `rock-funk fusion, funk, New Orleans second-line, brass-band, swing` (user test) | Brass-heavy output, guitar barely audible |
| Single substantive guitar mention promoted to position 2 (`New Orleans funk-rock-brass fusion, overdriven rhythm guitar with cutting accents, ...`) | Guitar still gets buried in observed gens |
| **`Guitar-driven New Orleans funk-rock with brass band horns, overdriven rhythm guitar with cutting electric lead, ...`** — **THREE explicit guitar mentions in critical zone (Guitar-driven framing + overdriven rhythm guitar + cutting electric lead)** | Guitar finally surfaces in the mix; brass and guitar coexist as intended |

Three guitar mentions in 200 characters looks like over-correction; for brass-band gravity it is the level that worked.

## Exclude Styles Field

The Exclude Styles field (Pro/Premier only) is a separate input from the style prompt. Key behaviors:

- **Functions as probability reduction, not a hard ban — and can be used intentionally as a grit limiter (LOCAL, v5 Persona catalog):** excluded elements are less likely but can still appear. With a gritty Persona, excluding `harsh vocals` doesn't fully sterilize the singer — it trims full screams while preserving sharp harsh accents on key words, functioning as a useful **limiter rather than a wall**.
- **Exclude steers vocal accent and twang, not just instruments (LOCAL, v5.5):** adding `country, honky tonk` to Exclude stopped southern-twang vocal drift even when `"country"` did not appear in the positive prompt. Its limits on a genre's DNA instrument and on sibling terms are in `references/safety-tables.md`.
- **v6 leans on it:** users report Exclude is "far more necessary than previous versions" (COMMUNITY). Keep it to categories.
- **When an exclude keeps failing, look in the style prompt first:** an exclude loses when a related word sits in the style prompt (ANECDOTAL), so find the word that pulls toward it before adding terms. Its reliability on v6 is split (`references/v6-build-core.md`).
- **Length cap: 1,000 characters** (the live form; its counter is the final word).
- **Past 2-3 terms the arrangement destabilizes; past ~5, output reportedly goes "sparse and thin"** (ANECDOTAL). If a list has grown past five, cut it rather than adding.
- **Hyphen-prefix syntax works** (ANECDOTAL leaning COMMUNITY): a minus sign per term — `-oohs, -aahs, -humming, -vocalise, -crowd chants` — is reported working in the Exclude Styles field, and matches the minus-prefix form already used in our own catalog.
- **Weirdness above ~40 may override excludes** (ANECDOTAL, single user, who caps Weirdness at 40 to keep exclude integrity). This sits in direct tension with our production slider table, which routinely runs 50-75 and has not shown wholesale exclude failure — but it is a plausible partial explanation for the known "excludes are probability reduction, not a ban" behavior. **Practical reading:** if an exclusion keeps failing on a high-Weirdness song, try the same prompt at lower Weirdness before concluding the term is unexcludable. Do not lower Weirdness pre-emptively — the counter-genre work in this file depends on 60-70.
- **Never put a negation in a standalone lyric bracket.** `[no vocals]` and its relatives act as *positive* prompts — the model reads the noun and drops the negation. Negatives belong in this field; lyric brackets are the `suno-lyric-transformer` skill's job.

The rule for choosing excludes — **excludes defend against drift from the CURRENT prompt only** — is in `references/safety-tables.md`.

## Vocal Behavior and Triggers

The **Scream/Harsh Vocal Triggers**, the **"live" word family**, and **Crowd, Choir, and Extra-Vocal Avoidance** are in `references/safety-tables.md`.

### Ad-Lib & Added-Word Suppression (COMMUNITY; LOCAL, v6)

Unrequested ad-libs — improvised runs, "yeah"s, vocal fills — have two reported style-side levers:

1. **Style Influence 80%+.** Tighter prompt adherence leaves less room for the model to add its own vocal decoration.
2. **A denser style prompt with no empty space.** The reported contrast is stark: `Hard Rock, male vocal` is described as near-guaranteed ad-libs, while a ~20-descriptor prompt produces essentially none. The model appears to fill unspecified space with performance decoration.

SI 80+ buys ad-lib suppression at the cost of vocal phrasing variety, so reach for the density lever first (more *specific* descriptors, not merely more) and treat SI 80+ as the targeted fix when ad-libs are the problem being solved. Parenthetical density in the lyrics is the third contributor, on the side the `suno-lyric-transformer` skill handles.

**Anti-added-words obedience stack & near-match cue-leak scanning (LOCAL, v6):** when a track keeps adding unprompted words, combining `"sings every lyric word for word"` in the style field + `"sung exactly as written"` in section tags + `W35/SI90` + dropping call-and-response reduced extra words (LOCAL, confounded). Also scan section cues for **phonetic/lexical near-echoes** of nearby lyrics (e.g., `"down-tuned"` near `"knock down"`, `"pressure"` near `"pleasure"`), which can leak into the sung line.

### "Technical" as a Modifier

The word "technical" behaves differently depending on what it modifies:

- `technical guitar riffs` → produces shreddy, noodly guitar work
- `rocking guitar riffs` → better choice for most heavy songs that need energy without wankery
- `driving technical bass` → produces slightly more interesting bass lines without going overboard; worth including as a standard ingredient in bass-heavy arrangements

## Instrument-Specific Guidance

### Drum Programming

Drum descriptors are highly context-dependent — the same term produces different results depending on surrounding genre and energy keywords.

- **"Second line" drums** shift meaning based on context: paired with slow + atmospheric terms, they produce a hip-hop pocket feel; paired with up-tempo + energetic + hard rock terms, they produce a NOLA parade groove
- **Splitting funk from drums:** To get funky bass and guitars without funk drums, describe the funk in the bass/guitar descriptors and keep the drum descriptors in metal territory (e.g., `funky bass groove, driving metal drums`)
- **Swing and groove patterns:**
  - `swinging drums` + `blues-metal intensity` → Bill Ward-style groove (loose, behind-the-beat swagger)
  - `pounding drums` → rigid, mechanical, metronomic feel (use when you want deliberate, machine-like precision)

### Bass Prominence

On **v5.5**, simple descriptor asks (`"bass-forward"`, `"prominent bass"`) left bass buried in full-band rock/metal unless guitars were stripped out entirely (`bass and drums only`), and `funk metal` pulled slap/pop bass rather than overdriven fingerstyle.

**v6 concrete bass-forward method & global vs. per-section nuance (LOCAL):**
- **Global average vs. per-section reality:** across full metal tracks, bass-forward prompting does **not** raise the bass against the rest of the stems on average, because distorted guitars dominate full-band choruses and solos. **Per section**, however, bare or sparse vocal-groove passages land strongly bass-forward, and sparse or stripped tracks come out bass-forward overall.
- **Give fuzz/overdriven bass the bare riff alone, with guitars stacking on top** — this arrangement put the bass **ahead of the guitars** on stem measurements, where riff-doubling or a gallop left it behind and a grunge guitar wall further behind still. Treat this as a song- or section-specific arrangement lever when a track actually wants bass in front, not a universal metal default (and note loudness ≠ melodic complexity).
- **Watch `"bass-driven"` / `"bass carries the song"`:** on v6 those phrases tended to read as low-end guitar chug rather than prominent bass guitar.
- **Watch `"groove"`:** `"groove"` tends to pull unrequested slap-and-pop bass (LOCAL, v6 and v5). When groove without slap is wanted, specify pick or finger tone and add `slap bass` to Exclude Styles.
- **Measurement caveat:** stem LUFS understates bright/trebly bass (quiet on stems yet clearly audible to the ear); verify prominence by ear, not LUFS alone.

### Piano Demotion, Room-Size Ensemble Cues & Anti-Homophony (Classical / Ensemble)

- **Unqualified `"piano"` defaults to lead instrument (`COMMUNITY + ANECDOTAL`):** when piano should accompany rather than dominate, demote it via explicit role assignment and qualifiers (`soft piano beneath the strings`), rather than excluding `solo piano` (which risks killing accompaniment too).
- **Room-size wording cues ensemble size (COMMUNITY + LOCAL, v5.5):** `"dry chamber room"` tends to yield ~3 players, whereas `"full sections"` + `"warm resonant hall"` cues a full ensemble.
- **Equal-voice anti-homophony prompting (COMMUNITY + LOCAL, v5.5):** Suno homophonizes by default, and lead+accompaniment role grammar reinforces it. For genuine polyphony/counterpoint, name zero single lead instrument and assign every voice or section an independent moving line.

### Instrument Bleed-Through

The style prompt sets a global instrument palette (the rule is in `references/safety-tables.md`, "The Instrument Palette Is Global"). For section-specific instrumentation:

- Generate with every instrument in the prompt, accepting the bleed; extract stems (Suno Pro splits into up to 12, a dedicated brass stem included); then mute the unwanted stem per section in a DAW such as Audacity.
- External DAW editing is one-way: once a version is edited outside Suno, Suno's editing tools no longer apply to it.

## Dynamic Control via Style Prompt

Style prompt directives for energy and dynamics override lyric-level energy tags (like `[Building]` or `[Fade]`). This is powerful but requires careful handling.

### Build and Climax

- `slow massive build to crushing climax` makes Suno build ALL the way through the song, steadily increasing intensity. It will ignore any fade or cooldown tags in the lyrics — the style prompt's arc instruction wins.

### Decrescendo and Comedowns

Getting Suno to bring energy back down is harder than building up. Patterns that work:

- `slow build then fade` — tells Suno the arc goes up AND comes back down
- `dynamic shifts loud to quiet` — encourages contrast rather than one-directional energy
- `prog rock` + `slow build then fade` — the prog rock genre context supports patient dynamics, making the fade instruction more effective

**Key insight:** If a song needs to come DOWN after a peak, the decrescendo instruction must be in the style prompt. Lyric tags alone are not enough to counteract a style prompt that implies continuous build.

### Three-Phase Dynamic Arc (Quiet → Massive → Quiet)

Getting Suno to execute a full quiet-to-massive-to-quiet arc requires redundancy. State the arc **twice** in the style prompt using different phrasing: `building from gentle to crushing then returning to gentle` AND `dynamic arc quiet to massive to quiet`. One statement is not enough — Suno latches onto "crushing" and rides it out through the end of the song. The redundancy forces Suno to register the full arc rather than just the peak.

**Watch energetic verbs and strong lanes on dynamic ladders (LOCAL, v6):** energetic verbs (`"hammers"`, `"opens wide"`, `"soaring"`) inverted descent and crescendo ladders straight to the peak, and strong-lane style prompts override soft lyric outro tags. Stop and timing wording is in `references/v6-build-core.md`.

### Musical Dynamics, Score Notation, Cadence Endings & Movement Arcs (Classical / Acoustic Scope)

- **Real musical dynamics & Italian score notation (LOCAL, v6, hedged: *"seems to do terraced dynamics"*; OFFICIAL v5 precedent):** terms such as `ppp…fff`, `subito`, `fp`, `sfz`, `ritardando`, `diminuendo`, `tacet`, and `al niente` can replace English prose directly in style and section cues — **strictly scoped to classical, orchestral, chamber, acoustic, and keyboard-native genres.**
  - **Outside those genres**, `piano`-family loudness words spawn a literal piano (the trigger table in `references/safety-tables.md`), and in metal no dynamics notation (prose, `f/p/mf/mp` initials or Italian) moved v6 word by word across one-word staircases (LOCAL, v6).
- **Specific musical cadences for non-fade endings (`COMMUNITY / OFFICIAL`):** name the cadence explicitly in the style prompt (`resolving into a calm, luminous cadence`, `quick cadential turns`, `accelerando last 4 bars`, `Coda (perpetual-motion tag)`).
- **3-stage prose movement arcs & adjacent Italian tempo + BPM (`COMMUNITY / OFFICIAL`):** because multi-movement works aren't natively supported, encode `opening states → middle thins/enriches → finale surges/resolves` in one style prompt, and pair an Italian tempo character term directly with numeric BPM (`Presto 2/4 at 192 bpm`, `slow lyrical adagio (60–70 BPM)`).

### Brass-Out-At-Outro Limitation (Brass-Band-Fusion Genres)

**Documented platform limitation across v5 Pro and v5.5 Pro: brass-fade-out instructions in section tags or style prompts are unreliably honored for brass-band-fusion genres.**

Two production tests on the same source song confirmed the failure:
- **Heavy-lane rendering on v5 Pro** (swamp-metal + NOLA brass fusion) — used in-bracket per-section instrumentation tags including `[OUTRO — return to slow, sparse intro feel; sung; no brass; only final word whispered]`. Result: horns persisted throughout the song instead of fading at the outro. Documented as the primary failure mode at publish time.
- **Funk-lane rendering on v5.5 Pro** (modern NOLA funk-rock-brass fusion) — used v5.5 Pro's "significantly improved prompt accuracy," in-bracket per-section instrumentation (`[Intro] [Instrument: bare rock guitar, no brass]` ... `[Outro] [Instrument: no brass, bare rock guitar]`), AND stacked absence descriptors at intro/outro in the style prompt. Result: same failure — brass hits persisted into the outro and through the fade.

**Implication for Pro-tier users:** Pro includes Replace Section (Song Editor) and stem extraction (Auto Split, Split from Mix) (OFFICIAL). Replace Section's documented limits make it a poor fit for the brass-out case: melody drift on the 10–30 s span a brass-persisting outro needs, degradation when replacements are chained, no way to splice in prior generations, and best use on single-line or short-phrase spots, plus audible transition seams in our own use. Prompt-side techniques can't reliably fade the brass out, and re-rolls don't fix it, because brass-band gravity overrides outro fade instructions consistently. **Premier (Suno Studio 2.0)** offers more surgical tools: stem extraction with the brass muted on the bookends, and multitrack export into a real DAW. Name a Studio tool only after checking the live UI.

**How to architect around this:**
- **Plan for brass-persisting** when building brass-band-fusion songs. Don't expect the bookend-sparse three-act dynamic to land via prompt instructions alone.
- **Lyric-level adaptation:** if the song concept needs a sparse outro, consider whether the song works as a brass-band-fusion at all, or whether a different sub-genre anchor (rock-with-horn-section, NOLA R&B, etc.) would land the dynamic better than brass-band-led territory.
- **Subjective evaluation:** the build-up half of the three-act dynamic (Intro → V1 → Pre-Chorus carnival peak) DOES land cleanly in brass-band-fusion genres on v5.5 Pro. The failure is specifically the back-half release. Songs whose structural success doesn't depend on a sparse outro are unaffected.
- **Pro-tier Replace Section** (available, but with documented quality limitations): can be attempted on the outro section but expect melody drift, audio degradation when chained, and trial-and-error compromise. Documented best-case is single-line / short-phrase replacement; full-outro replacement is not its strength.
- **Premier-tier (Suno Studio 2.0) path** (NOT available to Pro users): post-gen stem extraction allows muting the brass stem on the intro/outro, and Studio's multitrack export carries the result into a DAW without spending a download against the monthly cap.

**The build-peak-elevated-settle dynamic archetype** is a direct consequence of this limitation — the outro can't return to bookend-sparse when brass keeps playing. That archetype emerges from the constraint rather than from a design choice, which is worth naming so it isn't mistaken for a stylistic preference.

## Slider Guidelines (counter-genre, uploaded audio, Extend)

For counter-genre prompts, uploaded audio and Extend or Replace Section work. Tuned on v5 and v5.5: a starting hypothesis on v6. The song-type table and the per-song rule are in `references/safety-tables.md`.

### Goal-Based Slider Recipes (ANECDOTAL — single source, consistent with the song-type table)

The ranges do not contradict our production-tested song-type table (in `references/safety-tables.md`); where they differ, ours wins because ours is measured on our own catalog. Useful mainly as a starting point for goals our table doesn't name — especially the upload/Audio-Influence cases.

| Goal | Weirdness | Style Influence | Audio Influence | Named failure mode |
|---|---|---|---|---|
| Fidelity-inversion (period / rare-instrument strict adherence, `COMMUNITY`, untested locally on v6) | 10-25 | 85-100 | — | rigidity — drop SI 5–10 points before rewriting prompt; SI 100 reported decisive for forcing rare instruments |
| Clean and predictable | 25-40 | 60-75 | — | "competent but anonymous" |
| Strong genre identity | 25-40 | 75-90 | — | genre cliché |
| Stable hook with variation | 35-50 | 65-80 | — | — |
| Adventurous bridge | 55-70 | 50-65 | — | loses the thread |
| Uploaded melody should lead | 25-40 | 55-70 | 65-85 | — |
| Upload as loose inspiration | 40-55 | 60-75 | 25-45 | — |

Stated principle: "protect the most important result, run a controlled comparison" — i.e. change one slider, regenerate, compare, exactly as our one-variable-at-a-time rule already requires.

**Style Influence and Audio Influence compete — never run both at 100** (COMMUNITY). Reported balances for upload/remix work: sample-primary AI 60-70 / SI 30-40; tags-primary AI 30-40 / SI 60-70; balanced remix both 50-55. Pushing both high produces incoherent output rather than maximum control.

**Upload-context Audio Influence (ANECDOTAL, distinct from our Voice-clone standard):** a ~55% sweet spot for uploaded audio, with sample-length thresholds — under 15s tends to loop the sample verbatim, 30-60s is optimal, over 60s fragments. This is the *upload* case; our Voice-clone Audio Influence guidance in the "Voices" section is separate and stands.

**On v6, an upload steers more than text** (COMMUNITY): a hum, a rough demo, table-banging or noodling — "It doesn't even have to be a great upload." To hold an upload, a Cover source or a Voice, users run Audio Influence at 75–100, a few reporting limits (COMMUNITY), above the ~55% upload sweet spot, with Style Influence low ("audio influence at 80 with style at 20, and it still sounded like my stuff"). When the upload carries the song, a short or blank style box works (COMMUNITY). Uploads can be flagged as copyrighted; the `suno-feedback-elicitor` skill handles that.

**v6 slider reports** are in the Controls table of `references/v6-build-core.md`. None comes from a controlled comparison, and the ranges in this section were tuned before v6, so treat both as starting points and change one slider per take.

**Upper-end behavior (COMMUNITY).** Our Weirdness-80 cliff finding holds, and field reports suggest the practical ceiling may be **lower** than 80: an unlistenable second half at 78, excludes reportedly overridden above ~40 (see the Exclude Styles section), and Weirdness at 100 breaking the Duration slider into 7:59 runaways. Our production table's 60-75 counter-genre range is unaffected; treat 78+ as the danger zone rather than 85.

**Weirdness is strongest during Extend and Bridge generation** — this is the primary cause of style drift in extended tracks. High Weirdness during Extend is more destabilizing than during initial generation. Keep Weirdness conservative during Extend operations; too-high Weirdness during Replace Section can also cause Persona/Voice identity shifts. Use callback phrasing ("continue same chorus energy") and re-inject genre/mood every 1-2 extends to prevent drift.

### Default Weirdness Normalizes Counter-Genre Prompts

v5.5 testing (VENDOR) documents a default-Weirdness behavior that matters specifically for counter-genre work: _"v5.5 doesn't refuse niche genres — it reformats them. Give it a dungeon synth prompt and it will accept it, then quietly pull the output toward a polished, cinematic equilibrium."_ Its practical guidance: _"Increase Weirdness for unusual fusions. The default Weirdness setting tries to normalize everything, which defeats the purpose of genre blending."_

This is the core counter-genre problem. Default Weirdness (50-55) quietly normalizes unusual descriptor combinations back toward Suno's trained equilibrium — polished, cinematic, conventionally-arranged. For prompts that mix against genre gravity (accessible inside heavy, slow inside driving, acoustic inside electric), push Weirdness to **60-70** to give the model permission to honor the unusual combination rather than reformatting it. The accessibility problem isn't Weirdness — it's genre-gravity pulling output back to the first-position anchor's defaults. Higher Weirdness attacks that normalization directly.

**Note:** The Extend-drift caution above still applies — higher Weirdness during Extend is more destabilizing than during initial generation. Use elevated Weirdness at the front end of the song, keep it conservative during Extend operations.

### One Shared Audio Influence on Covers and Extends With a Voice (LOCAL, v6)

`audio-covers-create` and `audio-extensions-create` expose one `audio_influence` slider that governs both the source track's fidelity and the `voice_id` likeness. Raising it holds the Voice tighter and pulls the source vocal's character (its rasp or grit) tighter too; lowering it loosens both, with likeness drifting below about 70% and turning robotic below about 40%. Keep it at the Voice's v6 standard (about 85%) rather than lowering it for a cleaner Voice: steer softer delivery with Style Influence (75–80%) and non-raspy metatags, or cover an instrumental stem with `voice_id` at 85% (or cut fresh) to decouple the source vocal.

### Multi-Act Extend Chains (LOCAL, v6)

When one pass resists a 2× tempo change or a sharp palette swap (brass acts against brass-free ones), build the chapters with `audio-extensions-create`:

- **Cut `continue_at` right after the final sung word ends,** never deep inside an instrumental outro tail: extending inside a tail dropped all the lyrics.
- **Start a new vocal movement with `duration` on Auto and the full lyrical mass:** a short `duration` (45–50 s) with six lines or fewer right after a vocal climax came back as an outro vamp of wordless "ooooohs".
- **Run the free `audio-full-song` after every link** to check each seam before building the next act.

Replace Section repairs a vocal artifact inside a steady groove but fails across 2× tempo jumps or hard Extend seams (LOCAL). A finished chain's seams can be welded with a high-influence self-Cover ("Cover Feature").

## Counter-Genre Prompting

Counter-genre prompting is when the desired output works **against** the gravity of the named genre — accessible clean guitars in a hard-rock prompt, a slow deliberate pace in a driving prompt, acoustic textures under an electric framing. Suno's default behavior is to honor genre conventions, and every new descriptor you add has to fight the first-position genre's gravity. Three techniques applied together reliably shift the arrangement instead of just decorating it.

### Displacement-Budget Descriptors

Adding `clean guitars` to a heavy-rock prompt doesn't remove the power chords — it just adds cleanness _alongside_ them. The power chords survive because nothing structurally displaces them. To actually displace an unwanted instrument voicing, fill the instrument's role-slot with a **structurally incompatible** descriptor — one that can't coexist with what you're trying to avoid.

| Wanted | Unwanted | Weak ask (doesn't displace) | Strong ask (displaces) |
|---|---|---|---|
| Accessible guitar texture | Power chords | `clean guitars` | `fingerpicked arpeggiated voicings` |
| Spacious feel | Wall-of-sound | `spacious mix` | `sparse instrumentation, single-guitar verses` |
| Restrained dynamics | Full-band bombast | `controlled dynamics` | `subdued mid-range, arrangement stays sparse to the end` |

Think of the descriptor budget as a **displacement budget**: each descriptor either crowds out its opposite or just sits next to it. Descriptors that occupy the same role-slot and can't structurally coexist are the ones that move the arrangement. Descriptors that name a quality without naming a form are weaker — Suno can honor `clean` while still deploying power chords.

Production observation (single track, folk-lane counter-genre test): `fingerpicked arpeggiated voicings` produced the first fingerpicked section across any iteration of that song. Prior attempts using `clean guitars` had never displaced the power chords. Single-observation data, not A/B — but consistent with the displacement framing.

### Triple-Signal Tempo Stacking

Rhythm nouns (`halftime`, `double-time`, `shuffle`, `breakbeat`) land more reliably than tempo adjectives (`slow`, `fast`) — this is documented above. The counter-genre extension: stack **three aligned signals** simultaneously so genre-gravity can't overpower any single one of them.

1. **Genre with aligned tempo default** — pick a genre whose native tempo already points where you want to go. `slowcore`, `doom`, or `dirge` for slow; `speed metal`, `breakbeat electronica` for fast. Using a counter-tempo genre forces the other two signals to fight it.
2. **Numeric BPM approximation** — give a specific number even though Suno treats it as loose guidance. Numbers anchor the direction; they don't lock the result.
3. **Rhythm noun** — specify the rhythmic feel directly: `halftime feel`, `driving quarter-note pulse`, `swung eighth-note groove`.

Example counter-genre slow prompt against a driving rock identity: `heartland rock at 72 BPM halftime feel with patient southern slow-build dynamics` stacks all three (genre with slower default, BPM number, rhythm noun).

Production observation (same counter-genre test): switching from single-signal (`slow`) to triple-signal stacking dropped felt tempo ~6 BPM, raw tempo ~32 BPM, and improved halftime cleanness from a 2.2× non-clean ratio to a 1.95× near-clean ratio. The strongest confirmed-win technique of the three.

**Secondary-descriptor tempo-contradiction audit & 4-signal clean-guitar stack (LOCAL, v5.5):**
- Audit secondary instrument descriptors for hidden tempo contradictions — e.g., `"driving technical bass"` sabotaged a slow ballad until swapped to `"patient melodic bass undertow"` + excluding `"driving anthem rock"`.
- Keeping rock guitars genuinely clean against rock's overdrive gravity required a **4-signal clean stack** (clean tone/voicing descriptors aligned across the prompt) plus `distorted guitars` in Exclude Styles.

### 6/8 and 12/8 Compound Meter — Buys Feel, Not Meter (LOCAL-CONFIRMED)

Compound meter (6/8, 12/8) subdivides each beat into threes rather than twos, so at the same numeric BPM a 6/8 feel perceptually reads slower than a 4/4 feel — the listener counts triplet subdivisions and the pulse lands as a lilt rather than a drive. That is general music theory, and it is why compound meter looks like a second lever on perceptual tempo when genre-gravity keeps dragging the numeric BPM upward.

**What actually happens on Suno (LOCAL-CONFIRMED):** style-side compound-meter signals move **feel and tempo but not meter.** The sway arrives, the tempo drops, and the **subdivision stays 4/4.** This held across the full escalation: genre-lane words with native compound feel, `slow 6/8` front-loaded into the critical zone, triplet-feel descriptors, `[6/8]` tags, and full stacks combining all of them. More signal produced more sway, not more meter.

**This is the same class of behavior as `[Fade Out]`** — the directive reads as *flavor*, not as an instruction the generator executes. It is also consistent with the long-standing finding in this file that "odd time signatures" is ignored in a 4/4 rock/metal context.

**How to prompt given that:**
- **Expect 4/4.** Plan the arrangement, the lyric phrasing, and the felt-tempo target on the assumption that the subdivision will not change.
- **Keep at most one meter signal** — a single `slow 6/8` or `[6/8]`, held as aspiration. Stacking more of them spends critical-zone budget for no additional meter.
- **Spend the freed budget on tempo and feel words that do land** — rhythm nouns, a BPM approximation, `lilting`, `swaying`, `triplet-feel groove`. The sway is genuinely reachable; the meter is not.
- If a song's structural point *depends* on the meter changing, Suno is the wrong tool for that element — build it in a DAW.

**Studio note:** Suno's Studio time-signature picker was documented as "not yet sent to generative models", and no Studio 2.0 article says otherwise, so treat its effect as unverified. The finding above is style-side and holds whatever the picker does.

### Synthesis — All Three Together

A counter-genre prompt deploying all three techniques in their right slots looks like:

```
acoustic singer-songwriter, heartland rock at 72 BPM halftime feel with patient southern slow-build dynamics,
fingerpicked arpeggiated voicings, subdued mid-range, arrangement stays sparse to the end, slow 6/8 lilt

Weirdness: 65 | Style Influence: 75
```

- **Position 1 anchor** — `acoustic singer-songwriter` — the counter-lane, not the electric default
- **Triple-signal tempo** — genre (heartland, slower default than prog or speed), BPM (72), rhythm noun (halftime feel) all aligned
- **Displacement descriptors** — `fingerpicked arpeggiated voicings`, `subdued mid-range, arrangement stays sparse to the end` — occupy role-slots that the unwanted qualities would need
- **One compound-meter signal** — `slow 6/8 lilt` — kept as a single aspirational nudge toward sway. **Expect 4/4 subdivision anyway**; it is here for the feel it reliably buys, not the meter it doesn't (see above). Two meter signals would be waste
- **Elevated Weirdness (65)** — permission for Suno to honor the unusual combination instead of reformatting to polished cinematic defaults

Any one of these alone can fail. Applied together they build redundant pressure against genre gravity — if one signal gets overridden by the anchor, the others hold the line.

## Persona Style Prompt Integration

The Persona auto-populates the Style of Music field. Song-specific prompts should **build on** this base, not replace it. The Style Prompt Builder should assume the Persona's Styles content is already present and add song-specific elements on top. The Persona's Styles field contains universal band DNA — the sonic identity that should be consistent across all songs. Song-specific elements (odd time signatures, tempo changes, brass accents, genre departures) get layered per-song on top of that foundation.

### Persona Bridge — Deriving a Persona From a v5.5 Voice (COMMUNITY)

To carry a v5.5 Voice's character into a Persona-based workflow (for use on models where the Voice isn't available, or where a Persona is the more convenient handle), the reported recipe is:

1. Generate a song with the Voice active at **Weirdness 0, Style Influence 0, Audio Influence 100**.
2. **Create a Persona from that generation.**

The slider extreme is the point: with Weirdness and Style Influence at zero and Audio Influence at maximum, the generation is as close to a pure rendering of the Voice as the platform allows, so the Persona derived from it captures the voice character rather than a prompt's arrangement. Note this deliberately violates the never-both-at-100 balance rule elsewhere in this file — that rule is about *making a good song*; this is about *making a clean capture*, and the output is a means, not a keeper.

### Persona Interaction Guidelines

- **Edit the auto-filled Style of Music intentionally** — the Persona populates it, but don't just leave it and pile on. Review and trim.
- **Keep style simple when Persona is active:** 1-2 genres, 1 mood, 2-4 instruments max. The Persona already carries vocal identity and character — the style prompt is the producer brief, not the artist identity.
- **Change ONE variable at a time** — adjust either the music direction OR the Persona settings, not both simultaneously. This isolates what's working vs. what's not.
- **Mental model:** Persona = artist identity (vocals, character); Style prompt = producer brief (sonic direction for this specific song).
- **A Persona made before v6 may not carry over:** users split between pre-v6 Personas that no longer match on v6 and ones that sound better (COMMUNITY, split). Hear it on one v6 take before building on it.

### Voices and Custom Models (v5.5)

The full treatment of Voices (gender-drop, Audio Influence ranges, delivery-metatag pairing, the 15s-4min + anti-deepfake requirement, the Voice-Character Principle, the case study) and Custom Models (drop-generic-descriptors, train-separate-per-style, the Voice + Custom Model stack, privacy/consent) lives in "Voices, Custom Models, and My Taste" above ("Voices (a distinct feature alongside Personas)" and "Custom Models"). Two points about building the prompt that it doesn't cover:

**Prompt strategy shift with Custom Models:** When a Custom Model is active, the priority order changes from genre-first to **mood/production-first** since genre is already encoded in the model. Simpler, more natural-language prompts may outperform tag-heavy prompts because the model already handles foundational style characteristics.

- **Optimal formula with Custom Models:** MOOD + PRODUCTION TEXTURE + ENERGY/TEMPO + SPECIFIC INSTRUMENTS + VOCAL DIRECTION
- **What becomes redundant:** Base genre tags, broad stylistic descriptors matching training data, foundation-level production characteristics. Spend that freed budget on mood modifiers, production specifications, and contextual modifiers like 'cinematic', 'anthemic', 'intimate'.

## Cover Feature

Cover re-performs an existing song in a new style: it keeps the melody, lyrics and structure and changes the genre, instrumentation, vocal character and production. Cover prompts use production language, clear genre descriptors and specific instrumentation.

**Commercial use:** Covers have been documented as not eligible for commercial use, even of the user's own songs, while the self-Cover seam-weld below kept the paid plan's commercial and public-playlist rights (LOCAL). Have the user check Suno's current terms before a commercial release, and prefer a fresh generation.

**Instrumental first, then Cover it with lyrics** (COMMUNITY): "if you start with a musically rich instrumental and then make a cover of it while adding lyrics, you can get a much richer, more musically interesting song." The upload settings, and the one shared Audio Influence a Cover with a Voice has, are under "Slider Guidelines".

**Cover settings users report on v6** (starting points to test one at a time, not defaults):

- Audio Influence 75–100 holds the source, with Style Influence low (COMMUNITY).
- How closely a Cover follows its source is split: it reinterprets for some users and follows closely for others (COMMUNITY, split).
- **Fidelity Cover** (COMMUNITY): Weirdness 0, Style Influence 100, Audio Influence 100, Variety off, the style box emptied and no Persona gives near-identical results, *"not perfect… but I can live with it"*; one user hears artifacts above about 85% Audio Influence. An earlier estimate (ANECDOTAL): full-song Covers at Weirdness 0, Style Influence 0, Audio Influence 100 pass 8–9 times in 10.
- A part rendered to audio and Covered at Weirdness 0, Audio Influence 85, Variety Off: "You don't need a full studio quality for input" (ANECDOTAL).
- Two recipes reported as repairs for late-song degradation, which the `suno-feedback-elicitor` skill diagnoses (ANECDOTAL, one user each): the song split into 1:30–2:00 sections and each Covered with Max Mode on, Weirdness 0–15, Style Influence 15, Audio Influence 85–100, Variety and My Taste off; and a Cover pass on v6-mini at Variety 0, Weirdness 23, Style Influence 80, Audio Influence 75. The two disagree on Style Influence.

**Self-Cover seam-weld** (LOCAL, v6): Covering the user's own joined multi-act Extend track with `audio-covers-create` at Audio Influence 80–85, Style Influence 80, Weirdness 45, Variety Off, Max Mode on and `voice_id` attached welds hard Extend tempo and instrument seams and abrupt endings into one unbroken native track and keeps the tempo shifts. A Cover-badged track carries Persona-seeding and downstream re-cover limits.

**Voice-swap Covers** (LOCAL, v6): Covering a pre-v6 track sung by a grittier Voice with a softer one (`audio-covers-create` + `voice_id`) is bound by the shared Audio Influence: keep it at the target Voice's v6 standard (about 85%), steer delivery with Style Influence (70–80%) and clean metatags (no `raspy` or `gritty` cues), and judge both takes. If the source rasp still bleeds through, Cover the source's instrumental stem (Get Stems → instrumental) with `voice_id` at 85%, or generate fresh. Expect v6 Covers to master about 2.5–3.8 LU quieter than v5.5 originals, and watch for v6's instrumental swell-back tail after a quiet or a cappella closing line.

**MIDI and prewritten music.** MIDI upload in Create runs in Simple mode on v6-wild only (OFFICIAL, at launch), so it bypasses the fields this skill builds; users confirm no Advanced mode and no sliders (COMMUNITY). The route users report for prewritten music is audio: render the part to audio and Cover it at high Audio Influence, which keeps Advanced mode and the sliders (COMMUNITY; one user reports the opposite for orchestral music). The `suno-agent-band-manager` skill covers MIDI and audio guides.

## Persona and Inspo Playlist Behavior

### Inspo Playlist Warning

Using your own songs as Inspo playlist entries homogenizes the sound across generations. Suno pulls tonal and structural patterns from Inspo tracks, which flattens out the distinctiveness of new songs. **Drop Inspo when a song needs its own identity** — particularly for songs that are meant to stand apart from the rest of a catalog.

**Single-song self-Inspiration distinction (`LOCAL, v6`):** attaching a single song as self-Inspiration is distinct from multi-song Inspo playlist homogenization — it still confounds prompt A/B comparisons (you cannot tell whether a change came from the prompt wording or from the attached track), so keep single-song self-Inspiration off during clean prompt A/B runs.

### Persona / Audio Influence on Era

Personas pull the overall sound toward the era of the source song used to create them. A persona built from a 70s-sounding track will drag new generations toward 70s production aesthetics, even when the style prompt targets a different era.

- Reducing Audio Influence to 10-15% helps but does not fully overcome the era pull
- For era-specific pieces where production style matters, consider generating without a persona entirely
- Alternatively, create era-specific personas — a "modern" persona and a "vintage" persona, for example — rather than fighting a single persona's baked-in era bias

**Note on Voices (v5.5):** Voices is a separate feature that sits alongside Personas — it does **not** replace them (both live in the Voices menu; Personas still work). For era work, prefer a Voice: because Voices is actual voice cloning rather than style essence capture, it carries less era bias — the Voice contributes vocal tone without dragging production aesthetics from a source song.

### Audio Influence Slider Behavior

The Audio Influence slider controls how strongly the persona's source audio shapes the generation. The effective range is **15-25%** — values outside this range are either too detached or produce diminishing returns.

| Audio Influence | Behavior |
|---|---|
| 15% | Nearly loses persona identity — too detached for most uses |
| 20% | Holds identity loosely — allows significant genre departure. Use for experimental tracks or era-specific pieces where the persona's default era would interfere |
| 25% (default) | Strong persona anchor — the standard setting for both typical tracks AND acoustic/stripped songs |
| Above 25% | Diminishing returns — 40% tested, did not override an incompatible style prompt |

**Critical finding:** Acoustic and stripped-down songs can handle full 25% Audio Influence. The style prompt's genre descriptors override the persona's instrumental heaviness — the persona contributes only vocal identity. Only reduce Audio Influence when pushing into a different *heavy* genre where the persona's heaviness would compete with the target genre's heaviness.

## Iteration Best Practices

- **One-change tests read better across more takes** (v6). In a measured outside series, take-to-take spread was bigger than the effect of rewording, and the ranking flipped between 2 and 4 takes (ANECDOTAL-controlled). Offer about 4 takes (two Creates) per variant as a suggestion, with that reason. How many takes to run is the user's call.
- **Change only 1-2 variables** per iteration — isolate what works vs. what doesn't
- **For structural problems (wrong arrangement, bad section):** edit rather than re-prompt. At Pro that means the Song Editor's Replace Section plus Auto Split / Split from Mix stems; at Premier it additionally means Studio 2.0. Studio is Premier-only, so leave it out of a Pro user's options

## Reference Track Translation Guide

When a user says "sounds like X meets Y," decompose it into concrete attributes. The artist-name rule and the confidence check (know the artist, or web-search, or ask) are in `references/safety-tables.md`.

### What to Extract from a Reference

The attributes to extract are in `references/safety-tables.md` ("Artist and Song Names").

**Reliability split (LOCAL, v5.5 and v6):** reference-artist decomposition works **reliably on acoustically concrete gear and playing-style signatures** (amp/fuzz type, picking style, drum pocket, specific instruments), and **poorly on vague atmospheric-production descriptions**. Anchor decompositions in tangible instruments and playing mechanics rather than abstract studio-vibe adjectives.
