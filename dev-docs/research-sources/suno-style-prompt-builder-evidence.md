# Evidence: suno-style-prompt-builder

The vote counts, sample sizes, measurements, sweep dates and provenance that back the rules in `src/skills/suno-style-prompt-builder/references/`. The reference files keep each rule and its grade (plus "split" where reports split); the numbers live here, in the repo but out of an install. Sources and sweep method are in `suno-style-prompt-builder.md` beside this file.

Counts are distinct users, de-duplicated floors; "A against B" is users reporting an effect against users reporting the opposite. "2026-11" is the 2026-10-28 → 2026-11-13 sweep; "late 2026-11" the late-November sweep. LOCAL figures are this module's measured v6 keepers (rock and metal, n=41 unless stated).

## v6-build-core.md

### The prompt: ordered production direction

- **Vocal placement:** per-section thinning lifted vocals `+0.4` to `+4.5 LU` (LOCAL). Global "lead vocal loudest" / "vocal in front of the band" phrasing: `-3.46 LU` median with it (n=25) against `-3.40 LU` without (n=16). Fast tempos (≥120 BPM) `-4.84 LU` median against `-3.50 LU` below 95 BPM.
- **Tail length:** "abrupt / clean stop" asked `23.4 s` median (mean `30.6 s`) against `24.7 s` (mean `28.1 s`) not asked. 7 of the 10 longest tails had under 120 lyric words; under 100 words `27.6 s` median (33% over 35 s) against `19.3 s` (11% over 35 s) at 220 words or more.
- **Positive text only:** users favour Exclude over "no X" in the style text, 23 against 5 (COMMUNITY, 2026-11, 7 first-hand); abstract and delivery negatives backfired for 9; a concrete whole-part ban held for 2. (Now in safety-tables.md, No Inline Negatives.)
- **Length is contested:** short and sparse 18, long and detailed 12 (COMMUNITY, 2026-11); late 2026-11 the split ran long 14, short 9.
- **Character budget:** silent cuts reported by 5 users, 3 first-hand; one found it through the Suno MCP after the credits were spent (2026-11).
- **Tempo as feel:** bare BPM numbers held or not, 5 against 4 (COMMUNITY, 2026-11). Single stated BPM within ±3 on 21/30 single-BPM keepers (70%), ±5 on 23/30 (77%), and ±3 on 19/22 (86%) inside 64–160 BPM. Targets of 170+ drifted `+6.5` to `+10 BPM` or collapsed (`-46.8 BPM`). Scene-naming feel phrases heard as "a LOT better" (LOCAL). One-tempo-grid finding (formerly safety-tables.md, One Tempo Per Song): production-confirmed 2026-04-29 by librosa.

### Controls

- **Vocal Gender:** unset leaned cleaner and truer to the Voice (LOCAL, n=1, hedged).
- **Duration:** Custom at sung length + 15–20 s (LOCAL, n=3); a set duration not held for 4 users (COMMUNITY, 2026-11). MCP `duration_strict` truncation (LOCAL, n=1), now in model-prompt-strategies.md, Duration Slider.
- **Max Mode:** credited by 18, no gain or harm for 15 (COMMUNITY, 2026-11); 13 against 9 late 2026-11, one measured "no".
- **Weirdness:** 19 keep it low (0–35), 8 run it high (COMMUNITY, 2026-11).
- **Style Influence:** high for new songs 10, low for Covers 6, barely moves output 3 (COMMUNITY, 2026-11); VENDOR ×2 for the default of 50.
- **Audio Influence:** 25 users run 75–100 to hold an upload, Cover source or Voice, 7 report limits (COMMUNITY, 2026-11). Shared slider on Covers and Extends with a Voice: LOCAL, v6, 2026-12-12 (moved to model-prompt-strategies.md, Slider Guidelines).
- **Variety:** 24 report the rewrite and that 0 keeps the prompt as typed, 5 the opposite (COMMUNITY, 2026-11); 7 note the rewrite is readable on the finished song; off for fidelity 9, high only to explore 6 (late 2026-11).
- **Personalize:** pull toward history 14; off to stop the style rewriting 6; pull with it off 2 (COMMUNITY, 2026-11).
- **Exclude Styles:** survives the Variety rewrite in 155 of 156 pairs (ANECDOTAL, controlled). Unreliable 16, works 9 (COMMUNITY, 2026-11); about 21 against 6 in 2026-10, the six all with short, concrete lists. Vocal-token flooding: LOCAL, n=4 takes. Bare-word lists: 5 users, no tested outcome (2026-11). Related word in the style prompt beating an exclude: ANECDOTAL, 2026-11.

### Cover and Extend craft (moved to model-prompt-strategies.md)

- **Fidelity Cover:** COMMUNITY, 12 users, 6 first-hand, late 2026-11.
- **Self-Cover seam-weld:** LOCAL, v6, 2026-12-11.
- **Voice-swap Covers:** LOCAL, v6, 2026-12-12.
- **Multi-Act Extend chains:** LOCAL, 2 multi-movement songs, v6, 2026-12-11; extending inside an outro tail dropped the lyrics on n=4 takes; short duration after a climax vamped on n=4 takes; Replace Section held inside a steady groove n=1, failed across seams on n=4 takes.

### Guidelines from testing

- **Single words read literally:** 8 users, 2026-11. **Mood and texture words bring their elements:** 20 users, late 2026-11.
- **Name the sounds:** 9 against 1 (2026-11); 13 users, all genres (2026-10); specific words escape the stock sound, 24 users (late 2026-11); `rock` shuffle 3 users, 2 first-hand; amp or tone over "distortion" ANECDOTAL ×3.
- **Empty-then-full architecture:** LRA 7.8–10.0 against 2.9 on flat or dense prompts (LOCAL, n=11 takes); cue inversion at W35/SI90 (n=1).
- **Structural baselines:** energy built from third 1 to third 3 on 41/41 (median `+2.79 LU`; master `-16.14 LUFS` median, LRA median 5.40); `[Chorus]` louder than `[Verse]` 17/17 (median `+1.73 LU`); zero added words 38/41 (93%) and zero in-section repeats 38/41; with "word for word" 19/20 (95%) against 19/21 (90%) without.
- **Untagged space:** omitting `[Intro]` cut the median lead-in from 29.2 s to 21.6 s; 19 of 28 non-Solo tracks (68%) got unprompted 15–46 s mid-song gaps, 34 in all.
- **Italian piano dynamics** (n=1 song, 4 takes) and **New Age / "jazzy" leakage** (n=2 songs; "jazzy" n=6 takes): moved to safety-tables.md.
- **Ending as the singer's action:** LOCAL, n=1. **No bare "vocal":** n=1. **Voice bullets** (genre roughening n=3 songs; range n=2 songs, 6+ takes; key gravity 20/41, 49%): moved to model-prompt-strategies.md, Voices on v6.
- **"Unresolved" as harmony:** n=1. **Guitar tone over the genre label:** one tester, 2026-10; the opposite from another user in the same thread.

### Genre notes

- **Metal and hard rock:** weakest area, 18 against 9 (2026-11), 15+ against 3 (late 2026-11); craft offered by 4 users.
- **Odd meters:** 8+ against 2 (2026-11); LOCAL 0/41 non-4/4 holds.
- **Solo instrument:** 5 failures, 3 successes (2026-11).
- **Era styles:** 9 against 2 (2026-11). **Outside the mainstream:** 11 prefer v6-wild or v6-mini, 3 the opposite (2026-11). **Ambient:** 8 users. **Orchestral sparse over dense:** 5 users; "chamber music" one user, 2026-11.
- **Classical and orchestral:** 5 against 5 (late 2026-11); from audio, poor 2, good 1. Baroque Cover: one user, 2026-11. No harpsichord, counterpoint or continuo report in two sweeps; the counterpoint note is from 2026-10.

## safety-tables.md

- **Public-domain composers:** LOCAL n=6 A/B on v5.5.
- **Choruses belt by default:** 17 users, 2026-10; belting words 3 users.
- **"live" family:** 10 users, 2026-10, two saying it no longer does; single literal words 8 users, 2026-11.
- **No Inline Negatives:** negatives backfired for 8 users (2026-11); see v6-build-core above for the Exclude preference counts.
- **Literal-trigger table:** every LOCAL row is n=1 except the bell-in-section-cue row (n=4 takes, v6); piano dynamics n=1 song, 4 takes; "jazzy" n=6 takes.
- **Exclude Styles:** genre DNA instrument n=2 (v6); sibling non-coverage n=5+ takes (v5.5).

## model-prompt-strategies.md

### Voices on v6

- Doubling: one Professional Voice, 2 songs; stem 5–7 dB wider than on v5.5. Grit and genre framing: n=3 songs. Range tempering: n=2 songs, 6+ takes. Key gravity: 20/41 (49%). Cold exposure: n=4+ songs (v5.5). Blend: one song; trigger rate one listener's read. Loudness: n=2. Voices FAQ last edited 2026-03-26.
- Stock voices alike 9; own Voice avoids it 12, not 4 (2026-11). Late 2026-11: default-voice pool 23 against 3; detailed description escaped it 18, failed 4; own-singing Voice keeps timbre 13.
- Persona or description, not both: 2 against 1 (2026-11). Full-song Persona carries the melody: 6 against 3; generate then Cover: 8 users, 5 first-hand (late 2026-11).
- Pre-v6 Voices and Personas no longer match 9, sound better 5 (2026-11); drift younger 5 against 1 (late 2026-11). Two Voices per song 6 users; upload-history limit 3. Accent snap-back 16 users (late 2026-11).

### Known weak spots

- Late-song degradation: 68 against 9 (early 2026-11); 61 against 5 plus 7 conditional (late 2026-11); about 90 in 2026-10.
- v6-wild covers: one user, 2026-10-14; two or three others prefer it; one later success, 2026-10. Professional clone blending: 2026-09-12.

### Voices, Custom Models and My Taste

- Voice Audio Influence table and Skill Level: JG BeatsLab testing, March 2026 (day-one tests). "Five identity layers": single source rebuilt 2026-08-01. Personas inside the Voices menu: re-confirmed 2026-08. Voices on mobile and free plans: release notes, 2026-08-07.
- Custom Models: checked 2026-10-15 (UI text, release note); sharing help article 2026-11-06; re-upload route COMMUNITY 3+; gains 14 against 5 (2026-11), about 16 against 6 (2026-10); "24+" one user, 2026-11; copying reported by three users. Sources: Suno Help "Custom Models" (articles/11362497), Blake Crosley's Suno reference, AudioNewsRoom on v5.5 (2026-03; also the privacy and consent note).
- My Taste: wand pre-fill and Genre Overrides verified in the live UI on a Pro account, 2026-08-14; controls confirmed by primary-source users, 2026-08; off to stop rewriting 6 users, 2026-11. An aggregation-based report in the 2026-08 sweep said My Taste "cannot be disabled"; primary sources contradict it.

### Duration Slider

- Shipped on v5.5 web 2026-07-20 (release note); v6 form observed 2026-09-12; range verified in the live UI 2026-08-14; 5-second steps COMMUNITY. Not held on v6: 4 users (2026-11). Auto behaviour: LOCAL n=41 (see v6-build-core tail figures). Adherence: a controlled batch 4 of 40, others 19 of 20, 6 of 7, one never past 3:00 in ten tries.

### Exclude Styles Field

- v6 misses (bass kick, vocal gender, repeats, synth loops, swell): 2026-10. Accent steering n=1 (v5.5). Reliability 16 against 9 (2026-11), about 21 against 6 (2026-10); bare words 5 users; related-word loss one user, 2026-11. Length cap read from the live page markup in the 2026-10-03 sweep.

### Instrument and dynamics sections

- Ad-lib suppression: 3+ users. Obedience stack n=2, confounded; near-echo leaks n=2.
- Bass: n=41; bass minus other stems `-4.14 LU` prompted against `-3.16 LU`; sparse vocal-groove passages `+5.34` to `+8.63 LU`; sparse tracks `+0.86` to `+3.08 LU` overall; bare-riff bass `+0.9 LU` ahead of guitars against `-3.2` to `-3.6` (doubling, gallop) and `-5.4 LU` (grunge wall); "groove" slap n=1 v6 + n=1 v5; trebly bass `-4.3 LU` on stems. Piano demotion and room-size cues n=2–3 (v5.5).
- Dynamic ladders: energetic-verb inversion n=1; timing wording n=1. Score notation: n=1 v6, hedged; staircase test across 12 metal takes; piano dynamics n=1 song, 4 takes.
- Brass-out: Replace Section's Pro availability re-confirmed 2026-08-13; the Studio 1.x tool names ("Remove FX", "Alternates / Quick Replace") were archived.

### Slider Guidelines

- Goal-based recipes: single publisher, the 2026-08 sweep. Upload steering: 45 against 9 (2026-11), about 50 with 9 noting limits (2026-10). Audio Influence 75–100: 25 against 7 (2026-11), 17 against 8 on lower values (2026-10); blank style box 7 users. Weirdness ceiling: primary sources, 2026-08. Default-Weirdness normalization: JG BeatsLab v5.5 testing.

### Counter-Genre Prompting

- Compound meter: three module production data points, 2026-07. Tempo audit and clean stack: n=1 each (v5.5). Studio 1.2's time-signature article was archived when Suno split its Studio docs on 2026-08-13.

### Persona, Cover and iteration

- Pre-v6 Personas: 9 against 5 (2026-11). The v4.5 "legacy voice mode" workaround (2026-07-28 restriction) was dropped with the retired models.
- Instrumental-then-Cover: 7 against 1 (2026-11), 6 users (2026-10). Cover settings: Audio Influence 25 users, 7 with limits; Style Influence low 6; reinterprets 19, follows 12 (2026-11). Rendered-part Cover one user. Full-song Cover estimate: one user, 2026-09. MIDI in Create: OFFICIAL 2026-11-04; no Advanced mode 4 users; audio route 4 users, 1 against for orchestral (2026-11).
- One-change tests across more takes: an outside measured series, 2026-10-03.
- Reference decomposition reliability: LOCAL n=3 (v5.5) + n=2 (v6).
