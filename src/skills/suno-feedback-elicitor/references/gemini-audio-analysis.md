# Listening Analysis with Gemini and ChatGPT

For a qualitative listen to one track beyond what local DSP scripts measure: vocal delivery and enunciation glitches, instrument timbre, dynamic feel, and how far a render matches its style prompt. Treat this as a **paired second layer after the local scripts**, not a replacement for them — the user runs the tool (or helper script) and you set its read beside the scripts and the user's ear.

Calibrations below reflect guidelines from two local benchmark eras — an earlier Pro/AI Studio pass and a 2026-12 high-thinking Gemini pass (`n = 6`: 3 minor-key heavy/rock tracks and 3 major-key rock/metal tracks, compared blind and anchored against Beat This!, librosa, Demucs, Whisper, and human ear). Hold every tendency as a guideline with its sample size, not a hard rule.

## Trust by field

- **Measurable fields (duration, BPM, key/mode, loudness, stem balance, exact section boundaries):** the local scripts stay primary — they measure the waveform, their quirks are predictable, and they do not drift or hallucinate.
  - **Duration & timestamps (blind clock drift):** in blind listens (`n = 6`), even high-thinking Gemini stretched or shifted perceived track length by **−3% to +44%** (e.g., reading a 2:58 track as 4:15). **Passing exact duration and section timestamps from the local scripts eliminates this drift**, bringing qualitative timestamps within roughly 2–5 seconds.
  - **BPM:** slow and halftime grooves (65–77 BPM) tended to land close blind (`3/3` within roughly ±3–8 BPM), while faster tracks (136–177 BPM) consistently read **10–30 BPM low** (`3/3`), tracking the blind clock stretch. Keep Beat This! / librosa primary and pass BPM into the prompt.
  - **Key & mode (minor bias still holds on heavy/rock tracks):** blind listens hit `3/3` on minor-key tracks but **`0/3` on verified major-key rock/metal tracks** — calling all three minor with high confidence (including a relative minor and a Mixolydian major rock progression). Keep local key analysis primary, and pass the measured key/mode when anchoring.
  - **Loudness & stem mix balance:** Demucs (`vocal_placement.py`) and `section_map.py` own mix balance and loudness steps. Blind listens did not volunteer subtle stem dominance (such as bass sitting ~0.9 LU ahead of guitars) and once called a vocal-buried bridge a "quiet strip-down" where LUFS only dropped −0.4 LU (`1/6`).
- **Instruments:** much stronger on current high-thinking Gemini than on older generations — **0/6 phantom brass hallucinations** in the `n = 6` pass (even when lyrics explicitly mentioned a marching band), with accurate core rhythm stacks, strings, chimes, and clean-vs-distorted switches. Keep one caution: verify surprise quiet-section instruments by ear (`1/6` blind pass read a clean electric guitar outro arpeggio as piano). On older Gemini models or ChatGPT, still hold anything beyond the basic rhythm section and lead vocal loosely — reverb tails, delays, and ambient swells can trigger phantom brass or strings, especially when atmospheric words ("cathedral roominess", "wide analog stereo with shimmer") appear in the style prompt.
- **Endings & first-pass fusion:** both improved sharply on high-thinking Gemini (`n = 6`) — **`6/6` endings accurately described** (acoustic ring-outs, hard-stop stabs, and a surprise post-quiet heavy chord slam, with zero fabricated fades), and **`1/1` fusion test** identified both Southern hard-rock and heavy-metal/shred ingredients on the first blind pass. Still confirm subtle secondary genres in a follow-up, and let the local scripts pin exact end timestamps.
- **Where Gemini adds real value over DSP scripts:** vocal delivery and articulation details that waveform scripts and Whisper miss — e.g., a mangled letter inside a spelled-out hook, a stuttered syllable, homograph stress flips, altered sung words, quiet hidden tail vocals, gang-chant echoes, dense-line crowding, and timbre distinctions (such as delicate music-box/glockenspiel chimes vs. heavy bells).
- **Mood and whether a track lands:** the human ear stays primary. AI mood reads still lean on prompt framing and tend to read heaviness as aggression by default, missing playful or ironic energy.

These calibrations hold as working guidelines across catalogs; don't relitigate them per track.

## ChatGPT: a blind first listen

Upload the MP3 with no style prompt or context and ask what it hears (genre, instruments, mood, vocal style, production): a model shown the prompt tends to hear the prompt. Then share the prompt and ask it to compare intent with result. Its audio analysis is inconsistent across tracks — accurate on one, unrelated on another — so treat it as a supplementary data point: when it agrees with the scripts it's likely right; when it's off by a genre family or by more than 30% on BPM, discard it.

## Gemini

**Setup:** a current high-thinking Pro/reasoning Gemini model (Google AI Studio, Gemini API, or a native-audio Gemini host), Thinking high, **temperature 0.5** when configurable (in earlier testing, a blind pass at 0.5 beat 0.3 with the prompt: better genre description, more accurate instruments, fewer hallucinations), search/grounding/code-execution off. MP3 is sufficient (WAV adds nothing). Use a fresh context per track. If using manual web surfaces, Google AI Studio and the Gemini web app keep separate daily rate limits.

**Anchored vs. blind workflow:**
- **Default (after local scripts): Anchored Qualitative Pass.** Feed Gemini the measured duration, BPM, key/mode, loudness, and section timestamps from `analyze_audio.py` / `beat_grid.py` / `section_map.py` (plus lyrics and style prompt when diagnosing a take). Anchoring eliminates blind clock drift (`-3%` to `+44%`) and minor-key bias so Gemini spends its attention on vocal articulation, timbre, dynamic feel, endings, and prompt adherence.
- **When diagnosing without scripts or testing prompt bias: Blind First Pass**, followed by sharing the style prompt or local anchors in a second turn. Keep follow-ups neutral: asking directly about a specific instrument can still prime a false positive, and leading framings ("this band plays genre fusion") invite invented content.

**Strong (`n = 6` high-thinking guideline):** core instrumentation, endings/tails, vocal articulation and pronunciation glitches, hidden/quiet vocals, timbre distinctions, macro genre and obvious fusions, Style Prompt Accuracy, anchored timestamped structure. **Weak / leave to local scripts:** blind duration/clock accuracy, fast-track BPM (`>130 BPM`), major-vs-minor key on heavy/rock tracks, objective LUFS drops and subtle stem mix balance, unverified quiet-section instrument guesses.

### Model-Agnostic Helper (`gemini_listen.py`)

Any host agent (Claude, Grok, OpenAI, Codex, Cursor, or Gemini) can run the exact same DSP-anchored qualitative listen in one command without hand-assembling the anchor block:

```bash
# Auto (prefers `agy` subscription tokens if installed, else `GEMINI_API_KEY` API)
uv run "{skill-root}/scripts/gemini_listen.py" "docs/audio/my-band/Song.mp3" --package docs/workshop-song-package.md

# Explicit backend choice (or set SUNO_GEMINI_BACKEND=agy|api|manual)
uv run "{skill-root}/scripts/gemini_listen.py" "docs/audio/my-band/Song.mp3" --backend agy          # uses your agy default model (or pass --model from `agy models`)
uv run "{skill-root}/scripts/gemini_listen.py" "docs/audio/my-band/Song.mp3" --backend api --model gemini-2.5-pro

# Manual mode (zero API key, zero CLI) — emits the ready-to-paste anchored prompt for AI Studio / web
uv run "{skill-root}/scripts/gemini_listen.py" "docs/audio/my-band/Song.mp3" --emit-prompt --format text
```

`agy` runs on the owner's Antigravity subscription (no per-call bill); `api` bills the key. The key is read from the environment only: when the owner keeps it in a file (a project's `.env`) and asks for the API, load it for that one command, `(set -a; . /path/to/.env; set +a; uv run ".../gemini_listen.py" ... --backend api)`, and never print it. Tested from Claude Code, the `agy` backend hears the audio itself (instrumentation, entries, feel), not just the anchors.

The helper automatically reads existing local archives (`-summary`, `-beat-grid`, `-vocal-placement`, `-section-map`), runs `analyze_audio.py` on demand when `--run-local` is passed, supports `--blind` for unanchored diagnostics, and archives JSON to `docs/audio-analysis/songs/[<band-slug>/]<song-slug>-gemini-listen.json` (zero third-party dependencies).

### Anchored Qualitative Pass (Recommended — After Local Scripts)

Run `analyze_audio.py` (and `beat_grid.py` / `section_map.py` / `vocal_placement.py` when PyTorch tools are on) first, then paste the measured anchors into the block below. Omit any anchor line you do not have; omit the Style Prompt Accuracy block if you want a prompt-blind qualitative listen.

```
You are doing a qualitative listening pass on an AI-generated track from [BAND NAME] (or an independent track) to complement objective DSP measurements. Listen to the full track carefully before responding.

MEASURED AUDIO ANCHORS (ground truth from local waveform analysis — use these to keep your clock aligned; do NOT re-estimate duration, BPM, or key unless you hear a clear modulation or halftime feel):
- Exact Duration: [mm:ss]
- Measured BPM: [BPM] ([tempo source]; note halftime/double-time feel if heard)
- Measured Key & Mode: [Key/Mode] (confidence [0.xx])
- Loudness & Vocal Placement: [integrated LUFS] LUFS, LRA [x.x] LU; vocals vs. band [x.xx] LU (drift [x.xx] LU)
- Section Map (if available):
  [paste section timestamps and LUFS steps from section_map.py]

IMPORTANT LISTENING NOTES:
- Anchor every timestamp you report to the Exact Duration above ([mm:ss]).
- Focus on what DSP scripts cannot measure: vocal delivery, enunciation or spelling glitches, stutters, altered/skipped/added words, hidden or quiet tail vocals, instrument timbres, arrangement feel, and how the ending actually behaves.
- Distinguish between tempo changes (BPM actually shifts) and dynamic changes (volume/intensity shifts without tempo change). Do not over-call a quiet drop if the band stays loud under the voice.
- Only describe instruments you can clearly identify. Do NOT guess brass, strings, synths, or piano from reverb tails, ambient swells, or clean guitar harmonics — if uncertain in a quiet passage, describe the sound neutrally.
- Describe the genre or genres you actually hear without forcing or flattening a fusion.

Provide your analysis in this format:

## Sonic Profile
- **Intro (first 15 seconds):** [what enters, in what order, timbre]
- **Overall Genre Feel:** [single sub-genre or exact blend heard]
- **Guitar / Bass / Drums:** [tones, standout playing, rhythm feel vs. measured BPM]
- **Vocals & Articulation:** [delivery, grit vs. clean, harmonies/backing, crowding, any mispronounced/altered/stuttered words or quiet/hidden vocal lines with exact timestamps]
- **Other Instruments:** [only clearly heard non-core elements; explicitly note if brass/keys/strings are absent]

## Dynamic Arc & Ending
- [0:00-0:xx] — [energy, arrangement shifts, contrast against measured section drops]
- **Ending / Final 15 seconds:** [exact behavior up to [mm:ss] — hard stop, ring-out, surprise hit, fade, tail vocals]

## Notable Moments & Ear-Catch Anomalies
List 3-5 timestamped moments worth checking by ear (glitches, standouts, unexpected timbres):
- [timestamp] — [what happens and why it matters]

## Style Prompt Accuracy (optional — omit for prompt-blind check)
Compare what you hear against the prompt below:
- Clearly present in the audio
- Missing or only weakly present
- Notable elements present that were NOT requested

Style prompt used: "[PASTE STYLE PROMPT]"
Exclude styles requested: "[PASTE EXCLUDES]"
```

### Blind First Pass — Unanchored Analysis

Use when no local scripts have been run yet, or for a completely unprimed diagnostic listen (remove the Style Prompt Accuracy block if diagnosing why a take went wrong, and share the prompt in a follow-up). Expect blind timestamps to drift and verify BPM and key (especially major keys on heavy/rock tracks) with local scripts before acting on them.

```
You are analyzing a track from the band [BAND NAME] for cataloging purposes. Listen to the full track carefully before responding.

IMPORTANT LISTENING NOTES:
- Distinguish between tempo changes (BPM actually shifts) and dynamic changes (volume/intensity shifts without tempo change). A song can get quieter or sparser without slowing down. Report both separately.
- Describe the genre or genres you actually hear without assuming a fusion is present. If the track is in a single sub-genre, name that single sub-genre. If you hear multiple genre influences blended together, name all the ingredients you actually hear — but do NOT manufacture a fusion that isn't present in the audio.
- Only describe instruments and elements you can clearly identify. Do NOT manufacture content that isn't there. If you're uncertain whether something is an actual instrument or a production effect (reverb tails, delay echoes, atmospheric pads, ambient swells, or clean electric guitar harmonics in quiet sections), describe what you hear without assigning it to a specific instrument category.
- For BPM, tap along to the most consistent rhythmic pulse (usually kick/snare or hi-hat). Report the underlying quarter-note pulse, not subdivision rates (don't count eighth notes or sixteenths as the BPM). Do NOT adjust your BPM estimate to fit a "feels fast" or "feels slow" impression — report what your tap-along count actually gives you, then separately note if the song feels different from that count.

Provide your analysis in this exact format:

## Technical
- **Estimated BPM:** [BPM or range if it shifts, note where shifts occur]
- **Estimated Key:** [key/scale — note confidence]
- **Time Signature:** [detected, note any changes with approximate timestamps]
- **Duration:** [mm:ss]

## Sonic Profile
- **Intro (first 15 seconds):** [exactly what instruments enter, in what order, what they're doing]
- **Overall Genre Feel:** [the genre you actually hear: one sub-genre if that is what it is, every ingredient if it is a blend]
- **Guitar:** [tone, style, notable techniques — clean/distorted, riff-driven/atmospheric, any solos and where]
- **Bass:** [how prominent, tone, role — following guitar or independent, any standout moments]
- **Drums:** [style, energy, notable fills or pattern changes, cymbal work]
- **Vocals:** [delivery style, grit level, harmonization, how many voices, any spoken/whispered sections or enunciation/articulation glitches]
- **Other Instruments:** [brass, keys, strings, chimes, anything else clearly present]

## Dynamic Arc
Describe how the energy moves through the song from start to finish. Note builds, drops, peaks, and transitions with approximate timestamps. Separately note any volume/intensity shifts that occur WITHOUT tempo changes.
- [0:00-0:xx] — [what's happening]
- [0:xx-0:xx] — [what's happening]
(continue through the full track)

## Outro
- **How it ends:** [fade, hard stop, instrumental tail, surprise hit, final vocal — be specific about the last 10–15 seconds]

## Notable Moments
List 3-5 specific timestamps where something musically interesting or anomalous happens:
- [timestamp] — [what happens and why it's notable]

## Style Prompt Accuracy
Compare what you hear to what was requested in the generation prompt below. Note:
- What the prompt asked for that IS clearly present in the audio
- What the prompt asked for that is NOT present or only weakly present
- Anything notable in the audio that was NOT in the prompt

Style prompt used: "[PASTE STYLE PROMPT]"
Exclude styles requested: "[PASTE EXCLUDES]"
```

### Second Pass — Calibrated Follow-Up (Same Context)

Send this as a follow-up in the same conversation when you want deeper detail on mood, dynamics, bass, or stereo field:

```
Good analysis. A few areas I'd like you to listen again more carefully for:

1. **Mood/feel vs. heaviness:** How does this track feel — describe what you actually perceive. Heavy instrumentation doesn't predict mood; a heavy song can feel many ways and so can a light one. Don't pick from a suggested list — describe what's there.
2. **Volume/intensity dynamics:** Are there moments where the band gets noticeably quieter or sparser WITHOUT the tempo changing? Describe those shifts (and note if the band stayed dense under a quieter vocal).
3. **Bass specifics:** Listen to the bass independently. Is it using any specific techniques — slap/pop, fingerstyle, pick attack, melodic runs independent of guitar? Does it ever take a lead role or sit forward of the guitars?
4. **Stereo placement:** Are any instruments panned notably left or right, especially in the intro?
```

### Non-Band-Specific Variant

For songs not part of a band project (solo work, one-offs), replace the opening line with:

```
You are analyzing an AI-generated music track for cataloging purposes. Listen to the full track carefully before responding.
```

## Using it in feedback

- **Anchored qualitative check after DSP:** run `analyze_audio.py` (plus `section_map.py` / `vocal_placement.py` when PyTorch tools are on) first, then pass those numbers into Gemini so it catches vocal glitches, hidden tail vocals, and timbre mismatches without drifting on time, BPM, or major-vs-minor key.
- **Style Prompt Accuracy as a feedback loop:** what was prompted against what was heard shows what Suno ignored, misread, or added unbidden, and feeds the next adjustment.
- **A/B prompt testing:** change one variable, generate both, analyze both, compare.
- **Per-song measurements (BPM, key, dynamic arc, LUFS)** stay anchored to the local scripts and complement the user's reaction to the track in hand.
