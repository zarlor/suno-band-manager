# Audio Analysis Scripts

Objective measurements to set beside the user's ear. The ear still decides: every number here is evidence, not a verdict, and the scripts are cross-checks on each other ("Setting the readings against each other" below). Run each script as `uv run "{skill-root}/scripts/<name>.py"`; `--help` lists its flags, output fields and archive paths. Exit 1 is a failed measurement (a wrong path, an unreadable or too-short file, a malformed command): the reason is in the script's JSON (`error`, or per-file `findings` when every file failed) and on stderr. Exit 2 is a script that can't provision its dependencies, with install instructions in its JSON; the feedback workflow runs fully without any of them.

## Analyze Audio route (measure only)

Numbers for a render, no triage and no recommendations. Run `analyze_audio.py <render>` (a folder works for a catalog run) for tempo, key, duration and loudness. When `{pytorch_audio_tools}` is `on` and you have the lyrics the render came from, also run `section_map.py <render> --lyrics <file>`. With the tools `on`, a question about the key, chords or how a song ends takes `harmony_check.py` too, and one about how high, low or strained the singing is takes `vocal_range.py`. Run the other scripts only when the question needs them. With the tools off or a dependency missing, say what the reading would have added and carry on.

A non-zero exit is a failed measurement, not a reading: give its reason and no numbers. **Interactive:** present the numbers with the reading notes below that apply (a halftime ambiguity, low key confidence) and let the ear decide; if the user then wants changes, start the feedback steps. **Headless:** return the audio-mode JSON from the headless contract.

## Before a download: Suno's own read

With the user's Suno MCP connected, Suno's `audio-analysis` and `audio-lyrics-alignment` are free and need no download, so they can place a moment before a take is downloaded and measured here (LOCAL, `n = 6`: 3 minor and 3 major tracks). Trust their timing: section boundaries and single-word times landed within about 1 s of these scripts. Tempo matched Beat This! closely on `5/6` (picking halftime cleanly on a slow doom track, and half-time on one fast track whose beat grid itself dipped mid-song); key matched local analysis on `4/6` (including two major-key rock tracks, while diverging on two darker heavy riffs — check by ear when they disagree). Don't cut on `bar_position` downbeats (they still break to 1-2-1-2 or 5-6-7 in tails); and don't let Suno's `audio-listen` tool judge which instruments play (it missed a bell the user heard on three takes). Once the keeper is downloaded, these scripts' numbers replace Suno's.

## Which script for what

**librosa (light):**
- `analyze_audio.py` — BPM, key, duration and BS.1770 loudness (integrated LUFS, loudness range) for one render or every track in a folder. Exits 1 and writes nothing when no file could be measured.
- `audio_deep_analysis.py` — one track in depth: energy arc, chords over time, section-edge candidates, spectral balance. The edges come from self-similarity novelty, each with a `strength` (0–1): about half are real section edges, so they say where to listen, not where the sections are.
- `tempo_detail.py` — tempo over time with stability and beat regularity; on Beat This! beats it reports 15-second window medians, so one stray beat doesn't read as a tempo change.
- `chord_progression.py` — beat-synchronized chords and a key centre per 30 seconds. It reports no Camelot codes, so give none from its key names; harmonic-mixing codes are the `suno-playlist-sequencer` skill's work. Bar-by-bar chords are noisy under distorted guitars; the 30-second key-centre summaries hold up.

**PyTorch (opt-in, heavy):** the first `uv run` provisions 1–3 GB plus model weights, and uses a CUDA GPU when present. All but `beat_grid.py` take turns on the machine, so a second one waits for the first; to measure many songs, give one script the folder.
- `beat_grid.py` — Beat This! beats and downbeats: BPM, entry and exit BPM (first and last 30 s), beats per bar, and how librosa's BPM relates to it (agree / double / half / triplet grid).
- `vocal_placement.py` — vocal-stem loudness minus the rest of the mix (LU), overall and by thirds; thirds with no real vocal are flagged. It describes placement rather than grading it — most useful for comparing renders of one song, or one voice across models.
- `section_map.py` — lines a render up with its lyrics so each tagged section gets a real start and end even where Suno runs sections together. Per section: loudness and the step from the section before, vocal-minus-band, tempo and feel, key, the harmonic-layer key (`harmonic_key`: drums and transients removed, with the runner-up key and `major_minus_minor_r`, positive leaning major, near zero sitting between a key and its relative), and brightness (`centroid_hz`). A section with no lyrics is placed between its sung neighbours and marked inferred; its `novelty_edges_s` lists where the music changes inside that gap, the candidates for its real start and end. Use it for any question about where a section's harmonic centre or tone colour moves; a per-song script for the same numbers can't be rerun or compared with the next take. `--lyrics` takes a plain lyrics file or a package or songbook doc. The first run downloads the Whisper model (~1.5 GB).
- `vocal_range.py` — the notes the lead sings: low, middle and high of the range, the highest and lowest held notes and when, and `unpitched` stretches (a whisper, speech, a growl, breath). It reads the vocal stem with two pitch trackers and counts only notes both hear. `--above A4` lists every passage that reaches a note; `--sections <section-map JSON>` gives each section its own range. Stacked harmonies share the stem, so a high note can be a backing voice.
- `harmony_check.py` — the key from three readers (S-KEY, chroma, and the key its chord list fits) plus any you pass with `--reading "suno=F major"`, a chord list with a second opinion on every chord, and whether the song ends on its tonic. A `?` marks a chord whose root the second reader hears differently; a high "no third heard" share means power chords, whose major or minor is a guess.

**Qualitative listen (optional, zero extra deps):**
- `gemini_listen.py` — an anchored qualitative listen; see `references/gemini-audio-analysis.md`.

**What gets written:** `analyze_audio.py` and `audio_deep_analysis.py` archive their JSON under `docs/audio-analysis/` (a single render to its per-song archive, a folder to the dated catalog archive); a folder run of `analyze_audio.py` also refreshes the catalog's markdown companion (AUTOGEN markers keep hand-written sections). A run over one band's folder keeps its own dated archive and its own companion (`docs/audio-analysis-reference-<band-slug>.md`), so it never replaces the catalog-wide ones. The PyTorch scripts archive their JSON. Paths start at the project that holds the audio, whatever the working directory, and a run in which every file failed archives nothing. `--no-archive` skips the archive on every script (`analyze_audio.py --help` names its companion flag).

`audio_files_manifest.py` and `verify_audio_files.py` are multi-machine housekeeping (has every audio file arrived on this machine?), not feedback tools.

## Setting the readings against each other

No single tool is right every time, so ask each question of tools that work differently and see where they meet. **Agreement between unrelated tools is the strongest reading there is short of the ear; a split is a finding too: it says where to listen, and what to ask.** Tools that share a method repeat each other's mistakes, so two of them agreeing counts for little more than one.

| Question | Readings to set side by side | Where they usually part |
|---|---|---|
| Tempo and feel | librosa, its slow-prior reading, Beat This!, Suno's analysis, a hi-hat count | double or half: ask which pulse is felt |
| Key | `harmony_check.py` (S-KEY, chroma, chords), `section_map.py`'s harmonic-layer key, Suno's analysis, passed in with `--reading` | the relative key or a fifth away: near misses that share most notes |
| Chords and the ending | `harmony_check.py`'s two readers; `chord_progression.py`'s 30-second centres | power chords, and heavy distortion |
| Range and strain | `vocal_range.py`'s two trackers | an octave apart, on distorted or layered vocals |
| Where sections fall | `section_map.py`, novelty edges, Suno's section times | gaps with no lyrics |
| Which instruments play | the user's ear, then a Gemini listen | no script here answers this |

**How far to trust the key verdict** (LOCAL, 47 rock tracks from one catalogue, scored against Suno's stated key, which is itself a reading): `agreed` matched 23 of 24, `leaning` 9 of 11, `split` 6 of 12. So state an agreed key, name the runner-up on a leaning one, and on a split give both and let the user's ear or instrument settle it. Alone, S-KEY matched 38, chroma 31 and chords 30. Chroma and chords share a method, and so one vote: agreeing with each other they matched only 26 of 36.

**How far to trust the range:** `reliability` is how often the two trackers named the same note. `poor` (6 of those 47, the most distorted vocals) still gives a usable middle, but check its highest and lowest notes by ear before quoting them.

Report it as the user can use it: the reading, who backs it, and the one dissent worth hearing ("F major by three of four readers; S-KEY hears B♭, a fifth away. Does it come home on F?").

## Reading the section map

Run `section_map.py <render> --lyrics <file> --format text` before judging structure, dynamics or vocal placement, and compare each section's timing, loudness step, vocal-minus-band, tempo and feel, key and harmonic-layer key against the tags and cues that were asked for rather than assuming the render followed them.
- Transcribing sung vocals is imperfect: a line reported **not heard** means listen there, not proof the line changed.
- **Added words** matter: v6 sometimes pads a set line, which can rule out a take. A run that looks like a riff on a lyric line carries a `looks_like_riff_of` hint instead of being filed as a repeat — the ear decides which it is.
- **Whole-line repeats** are listed separately because they're often fine.
- Vocals outside the lyric sections, and untagged lead-ins and tails, get their own rows.

## Tempo source

With the PyTorch audio tools on (`pytorch_audio_tools`), `analyze_audio.py`, `tempo_detail.py` and `chord_progression.py` take tempo and beats from Beat This! instead of librosa, and `chord_progression.py` then reads chords per real bar. If Beat This! can't run they fall back to librosa with a note; every report names its `tempo_source`. `--tempo-source auto|beat-this|librosa` overrides the switch for one run.

When Beat This! and librosa differ by a clean ratio, the ear decides which pulse is felt; neither number settles it alone. Beats per bar reads how the pulse groups, not the notated meter: a 6/8 *feel* typically reads 4.

## Reading tempo and key

- **Felt BPM** — the tempo a listener perceives — is what matters for feedback; compare "it feels too fast" against the felt tempo, not the raw number.
- **librosa misreads by genre, both ways** (about one track in five in production testing): speed metal reads half-time (99 for a felt ~198); doom and sludge read double (144 for a felt ~72); power ballads and heartbeat-pulse tracks overcount (96 for a felt ~68, or a tagged 60). Slow contemplative songs (felt 70–80) consistently read 150–160. Apply the genre-aware correction before acting on a number; librosa is deterministic, so the same file always gives the same reading.
- **The slow-prior reading.** librosa starts its search at 120 BPM, the main reason slow songs read double, so the scripts take a second reading starting at 80 (`bpm_librosa_slow_prior`, or `librosa_bpm_slow_prior` in beat_grid.py; `Slow80` / `lib@80` in tables) and report how they relate (`librosa_prior_relation`: `agree`, `double`, `other`). Neither reading wins every song, so the default stays the headline. A **`double`** (e.g. 117.5 against 60.1) means librosa is torn between two pulses — a likely halftime ambiguity: ask which one the song moves at, or check Beat This! or a hi-hat count.
- **Beat This!** is the better second opinion and fixes most slow-song double reads, but still reads slow doom and ballad feels double, so a clean-ratio disagreement goes to the ear.
- **A big stated-vs-measured miss, once a double read is ruled out, is a listening cue:** listen for an instrument whose job was dropped, and mention it when you find one. In one outside series every off-tempo take had also dropped a requested instrument (ANECDOTAL-controlled, one song). A cue, not a verdict.
- **A short tempo change inside a song: read it with `tempo_detail.py --tempo-source librosa`, not from Beat This! beats.** On one synthetic click file with a four-bar section at 76 BPM between sections at 92 and 100 (LOCAL, one file), Beat This! carried the surrounding pulse through the slow section (10 of its 16 hits got no beat, and 14 beats fell where nothing was played), while the librosa windows showed the 76 and flagged the jump back up. Outside that section the two agreed with the written tempo. One file, a bare click, so a guide to which tool to trust when a tempo change is the question, not a rule.
- **Hi-hat count** is the cheap reliable check when sources disagree: count hi-hat hits in 10 seconds of a steady groove; for straight eighths, `(hits ÷ 2) × 6` = quarter-note BPM (25 hits → 75 BPM).
- `analyze_audio.py`'s key is the chroma reading alone; confidence below 0.5 is low reliability, and `harmony_check.py` is the second opinion. Enharmonics: D# = Eb, C# = Db, A# = Bb, F# = Gb.
