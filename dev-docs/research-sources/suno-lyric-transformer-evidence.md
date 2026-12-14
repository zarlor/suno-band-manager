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
