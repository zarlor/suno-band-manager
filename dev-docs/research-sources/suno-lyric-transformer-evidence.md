# Research Sources — suno-lyric-transformer

> Dates, provenance and lane-crossing findings moved out of the skill's references. Kept outside the installed skill; not read at runtime: the rules themselves live in those files.

## references/metatag-reference.md

### Descriptor Metatags — Dual Vocals — What Works and What Doesn't

- Section revised with community research on 2026-04-09.

### Lyric Formatting as Suno Controls — Structural Timing in Lyrics — Not Reliably Parsed

- Downgraded from HIGH on 2026-08-13, when community reports and production use agreed the timing lines are not reliably parsed.

### Placement Rules — two-level vocal tagging

- The `[Silence]`-bracketed whispered close and the organ drone under `[Break - drums stop, guitars stop, ...]`: v6 production test, 2026-12-11.

### Tags Confirmed Not Working — time signature tags

- Pre-v6 production testing, 2026-07, three takes: the sway and the slower pulse came through while the subdivision stayed 4/4 (formerly cited in `references/section-jobs.md`, Structural Metaphor).
- Suno's Studio 1.2 help article said the time-signature picker was "not yet sent to generative models"; the article is archived, and nothing has been published for Studio 2.0.

### Suno v6 — findings left to their owning skills

These bullets left the lyric catalog because another skill acts on them. The numbers are kept here so they are not lost.

- **Lead-ins and unprompted breaks** (LOCAL, n=41 rock and metal keepers): omitting `[Intro]` shaved about 7.6 s off the median true lead-in (21.6 s without, 29.2 s with), though v6 still inserted about 20 s of instrumental lead-in regardless; 19 of 28 non-solo tracks (68%) received unprompted 15–46 s mid-song instrumental gaps (34 gaps in all) under Duration: Auto. Held by `suno-style-prompt-builder` (`references/v6-build-core.md`).
- **BPM range for the style field:** one constant BPM in 64–160 BPM. Held by `suno-style-prompt-builder` (`references/v6-build-core.md`).
- **Slider settings:** the anti-added-words obedience stack used Weirdness 35 / Style Influence 90 (LOCAL, n=2 confounded; held by `suno-style-prompt-builder`, `references/model-prompt-strategies.md`); the relative-major modulation test stated the modulation at Weirdness 50 / Style Influence 80.
- **Suno MCP side effect:** inline chord brackets in a clip's display lyrics can make the Suno MCP's `audio-lyrics-alignment` return `unavailable`; stripping the brackets temporarily restores it, or local Whisper alignment serves when the prompted lyrics stay visible on the song. Held in the Band Manager's `references/SUNO-REFERENCE.md` → "Trusting Suno's free analysis".

### Suno v6 — tallies and dates

Moved from the section's bullets, which keep the rule and its grade. The findings date from the 2026-09-09 v6 launch onward.

- **Section cues:** 26 users report steering against 7 who say partly or not at all (early 2026-11); 28 against 9 late in the month, when one user measured the music level of a "no drums" reprise at about −31 against −20.3 in the verse; 25 against 19 ignored (2026-10). `[Break - synth pad holds, drums stop]` "came out almost exactly as written" for one user, and five repeat the key cues in the style field "because oftentimes Suno will ignore them" (both 2026-10).
- **Instrumental breaks as an empty tag plus the style field:** 12 users, 2026-11.
- **Write every line out:** `(repeat chorus)` skipped the chorus for one user, 2026-11.
- **Mid-song style change in both fields:** 7 users, 2026-11. From tags alone a drop "works maybe 1 in 5 times"; a Mashup of two contrasting takes did better for 4 users.
- **End-of-line commas:** production test 2026-09-15, many v6 takes with line-ending commas, no stutter.
- **Duets:** 25 users, 2026-10; 4 say `[Male]`/`[Female]` mostly works. The heavy-metal duet guide draws on dozens of duets.
- **Chatty lines drift into speech:** two anecdotal reports. `[Spoken, not sung]`: 7 users, 2026-10: "just make sure the words aren't poetic. Naturally spoken dialog."
- **Voice descriptor in every section tag:** helped 12 users against 7 for whom it did not, 2026-11. Voice or gender changing mid-song: 16 users against 4.
- **Lyric fidelity (n=41 keepers):** 38/41 (93%) zero confirmed added words and 38/41 (93%) zero in-section repeats, holding with (19/20 = 95%) or without (19/21 = 90%) "word for word".
- **Inline chords:** outside reports 6 for / 6 against, late 2026-11; local: 0 chord symbols sung across 16+ takes on 2 consecutive dark-minor → bright-major metal tracks.
- **Italian `piano` dynamics:** 1 song / 4 takes; the dynamics-wording staircase test ran across 12 metal takes.
- **`[Breakdown]` on v6 metal:** across 11 tagged sections, median loudness step +1.00 LU; rose >+0.5 LU in 6/11 (55%), dropped <−0.5 LU in 1/11 (9%). `[Bridge]` n=17, median −0.10 LU, dropped 6/17, rose 5/17. `[Final Verse]` stepped down in 6/15 (40%), max −7.4 LU.
- **Solo-instrument endings:** 10+ takes across one piece.
