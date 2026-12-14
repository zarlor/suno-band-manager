# Listening Analysis with Gemini and ChatGPT

For a qualitative listen to one track beyond what local DSP scripts measure: vocal delivery and enunciation glitches, instrument timbre, dynamic feel, and how far a render matches its style prompt. Treat this as a **paired second layer after the local scripts**, not a replacement for them — the user runs the tool (or helper script) and you set its read beside the scripts and the user's ear.

Calibrations below reflect guidelines from two local benchmark eras — an earlier Pro/AI Studio pass and a current high-thinking Gemini pass (`n = 6`: 3 minor-key heavy/rock tracks and 3 major-key rock/metal tracks, compared blind and anchored against Beat This!, librosa, Demucs, Whisper, and human ear). Hold every tendency as a guideline with its sample size, not a hard rule.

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

### The helper (`gemini_listen.py`)

`uv run "{skill-root}/scripts/gemini_listen.py" <audio>` runs the anchored listen in one command: it reads the track's local archives (summary, beat grid, vocal placement, section map), adds the style prompt and lyrics from `--package` or `--lyrics`, and archives its JSON beside them. `--help` lists the flags.

- **Backend** (`--backend auto|agy|api|manual`, or `SUNO_GEMINI_BACKEND`): `agy` runs on the owner's Antigravity subscription (no per-call bill) and hears the audio itself, not just the anchors; `api` bills the Gemini API key; `manual` (`--emit-prompt`) prints the prompt to paste, with no key or CLI.
- **Model:** pass `--model <id>` to choose one. Without it, `agy` uses its default (`agy models` lists the ids) and `api` takes `SUNO_GEMINI_MODEL`, else the newest stable Pro model in the API's model list, and exits with the reason when it finds none.
- **Key:** read from the environment only. When the owner keeps it in a file (a project's `.env`) and asks for the API, load it for that one command, `(set -a; . /path/to/.env; set +a; uv run ".../gemini_listen.py" ... --backend api)`, and never print it.
- **A manual listen** (AI Studio, the Gemini web app, or any audio-capable model): `--emit-prompt --format text` prints the anchored prompt plus a follow-up to send in the same conversation for mood, dynamics, bass and stereo; add `--blind` for the unanchored first pass, and `--band <name>` to frame it as a band's track. Run `analyze_audio.py` first, or pass `--run-local`, so the prompt has anchors.

## Using it in feedback

- **Anchored qualitative check after DSP:** run `analyze_audio.py` (plus `section_map.py` / `vocal_placement.py` when PyTorch tools are on) first, then pass those numbers into Gemini so it catches vocal glitches, hidden tail vocals, and timbre mismatches without drifting on time, BPM, or major-vs-minor key.
- **Style Prompt Accuracy as a feedback loop:** what was prompted against what was heard shows what Suno ignored, misread, or added unbidden, and feeds the next adjustment.
- **A/B prompt testing:** change one variable, generate both, analyze both, compare.
- **Per-song measurements (BPM, key, dynamic arc, LUFS)** stay anchored to the local scripts and complement the user's reaction to the track in hand.
