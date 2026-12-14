# v6 Build Core

Every-build rules for the v6 family (v6, v6-wild, v6-mini). Grades: OFFICIAL (Suno's docs), VENDOR (guide sites' tests), COMMUNITY (several users), ANECDOTAL (one report), LOCAL (this module's renders, small samples); "split" marks reports that disagree. Pre-v6 evidence is a mild suggestion, never a veto on a v6 test.

## The prompt: ordered production direction

v6 follows the style field literally and fills whatever it leaves unsaid with its safest default (COMMUNITY): a v5-style descriptor list gets a matching intro, then a band that thins out under the vocal. Six habits:

- **An order:** Genre → Vocals → Drums → Guitars → Bass → Other instruments → Arrangement/Energy → Production → Ending (COMMUNITY; unproven, costs nothing).
- **Each instrument gets a job per section, in verbs:** "the intro riff continues under the verse vocal, palm-muted and lower", not "big riffs". A section the prompt skips is one where the instrument drops out (COMMUNITY + VENDOR).
- **Place the vocal through arrangement space, not global volume slogans:** thinning the band under the vocal, section by section, is the lever that lifts it (LOCAL). Global phrases such as "lead vocal loudest in the mix" or "vocal in front of the band" had no measurable effect, fast tempos (120 BPM and up) recess the vocal further than slow ones (LOCAL), and forcing a user Voice "dry, narrow, centred" risks losing its likeness (ANECDOTAL). Describe what the instruments drop or thin to under each vocal section (VENDOR + COMMUNITY + LOCAL); "rhythm guitars leave midrange space for the lead vocal" is the band-side clause when the vocal must get in front.
- **State both edges, with lengths:** "4-bar guitar intro, instrumental only"; "ends on a hard stop after the final chorus". Unstated, the intro comes back as humming and the ending vamps or cuts off mid-lyric (VENDOR + COMMUNITY). Stop wording alone doesn't set the tail: "abrupt / clean stop" had no effect on median tail length, and a short lyric body (under about 120 words) under Duration Auto is what draws long tails (LOCAL). Expand a short body with a `[Solo]`/`[Guitar Solo]` or a repeated section, omit `[Outro]`, or plan a post-generation cut when the exact ending matters.
- **Positive text only:** every negative goes in Exclude Styles (No Inline Negatives in `references/safety-tables.md`).
- **A short production clause helps; mastering words don't:** "high-fidelity studio production, close-mic vocals, crisp transients, clear instrument separation" (COMMUNITY); "radio-ready, -14 LUFS" does nothing.

**Genre dominance.** The first genre term is the anchor: genre tags carry most of the arrangement (~60–70%, VENDOR) and each later genre is fainter color. Put the genre that should drive the arrangement first and demote the rest with "accents", "undertones" or "influences"; nothing promotes a buried genre to lead. Genre, mood and vocal go in the first ~200 characters.

**Length is contested.** Users split between short, sparse style prompts and long, detailed ones, and nobody has run a controlled comparison (COMMUNITY, split); the one A/B changed the tags along with the length. Neither is the v6 default. The six habits produce the detailed kind; when a take ignores a prompt of one length, the same content at the other length is a one-variable test.

**Mood comes from the prompt, not the lyrics** (COMMUNITY): state the emotional direction in the style field.

**The character budget is a hard stop.** The style field takes 1,000 characters, Exclude Styles 1,000 and the lyrics 5,000, and text past a limit is cut off without warning, the Suno MCP included (COMMUNITY). Never hand over a field over its budget and count on Suno to say so; the validator's character count is the check.

**Tempo as feel.** Suno keeps one tempo grid per song: a "tempo change" or "dynamic pacing" prompt produces arrangement-density changes (pull back for a half-time feel, compress for double-time) over one steady BPM (LOCAL). State **one** constant BPM for the whole song in the `64–160 BPM` working band (never two BPMs on one line: multi-BPM and tempo-change lines fail) and pair it with feel words and rhythm nouns (`"72 BPM feel with a slow heavy backbeat"`, `halftime groove`, `shuffle feel`) rather than "slow" and "fast". Community reports on bare numbers split (COMMUNITY, split), but a single stated BPM inside that band held within a few BPM on most measured keepers, while extreme fast targets (`170+ BPM`) drifted or collapsed (LOCAL). Carry section contrast as half-time or double-time drum feel and sparse or dense arrangement over that pulse, in the same scene-naming phrases in the style prompt and the lyric section cues (VENDOR + COMMUNITY + LOCAL). A feel switch lands sometimes, not reliably.

## Controls, top to bottom on the Create form

| Control | Package default | Why |
|---|---|---|
| Vocal Gender | Empty with a Voice or an instrumental | The Voice defines the singer; a setting can fight it (LOCAL: leaving it unset leaned cleaner and truer to the Voice) |
| Duration | Auto | **Last resort** to tame meandering endings: Custom at sung length + 15–20 s when Auto pads a long tail; it never cuts cleanly on a specific word (LOCAL). A set duration is a target, which users report not held (COMMUNITY). A set length, and sending one through the MCP, follow the strategies file's Duration Slider section |
| Max Mode | On for any take the user might keep (Pro/Premier; Free has no Max Mode, Variety or Personalize control: `v6_options` values are `null` there) | Applied at generation, so a finished take can't be upgraded; 2× credits (OFFICIAL). LOCAL: keep it on: it separated usable takes from unusable, and turning it off to shorten tails trades away style adherence. Users split on whether it helps (COMMUNITY, split); it helps most with busy, choral and orchestral mixes, so weigh the doubled cost |
| Weirdness | Chosen per song (safety tables) | Safe ↔ Chaos, 50 normal (OFFICIAL). v5.5's 60–75 counter-genre range and ~80 cliff are untested on v6. On v6 most users keep it low (0–35) and fewer run it high (COMMUNITY) |
| Style Influence | Chosen per song (safety tables) | Defaults to 50 (VENDOR), so set it. Plateaus above ~80: 100 did no better than 85 (ANECDOTAL, controlled). Users set it high for new songs; a few report it barely moves v6 output (COMMUNITY) |
| Audio Influence | Persona 15–25%, Voice 35–95% | Only with audio attached; a value from the other slot's range is an error. Profile each voice on v6. Uploads, Covers and Extends follow the strategies file's Slider Guidelines |
| Variety | Exact style | Any higher notch rewrites the prompt before generating (OFFICIAL; LOCAL: negatives flipped, details invented). Most users report the rewrite, and that Exact style keeps the prompt as typed (COMMUNITY); the rewritten text can be read on the finished song. Off for fidelity, high only to explore |
| Personalize | Off | My Taste makes the package irreproducible across accounts and pulls toward the user's history (COMMUNITY); turning it off stops the same style rewriting for some users, a few report the pull with it off, and separate Workspaces per genre is the reported fix |

Exclude Styles, the panel's first row, survives the Variety rewrite intact (ANECDOTAL, controlled). It steers rather than mutes: on v6, users report the bass kick, vocal gender, vocal repeats, synth loops and the opening swell coming through anyway, and its reliability is split (COMMUNITY, split), the successes coming from short, concrete lists: "yelling, screaming, shouting, belting" removed a strained vocal, and "oohs, aahs, yeahs, humming intro, hum, humming, vocalise…" cut intro humming. A broad list misses: "orchestral, percussion, cinematic, harp, piano" still left harp in a sparse cello-and-flute piece. Keep `vocal`/`vocals` to fewer than four mentions across the list: flooding it with vocal-token phrases (`vocal harmonies, backing vocals, layered vocals, distorted vocals, lo-fi vocal, screaming vocals`) suppressed articulated singing into wordless "ooooohs" on Extends (LOCAL); prefer non-vocal tokens (`harmonies, choir, harsh screaming, tinny distortion`). Users write the list as bare words, not "no X" (COMMUNITY, no tested outcome). Keep negatives there, short and concrete, and for an element the song can't have, also say in the style what plays instead.

## Guidelines from testing

Guidelines, not laws: a song that wants otherwise wins.

Use generally:

- **Describe the band's part, not song-wide gravity words:** `heavy`, `doom`, `crushing`, `massive`, `epic`, `cinematic` and `industrial` pull stock conventions (COMMUNITY) and measured the vocal under the band (LOCAL). Put the weight on moments. Single words are read literally; the crowd, venue and "live" lists are in `references/safety-tables.md`. Mood and texture words bring their stock elements (COMMUNITY): `cinematic`, `epic`, `emotional` and `dark` bring strings; `lo-fi`, `tape`, `vinyl` and `analog` bring hiss (the validator flags these, low); `concert` and `chanted` bring a crowd; `haunting` brings ghostly sounds. Keep a word only when its element is wanted.
- **Name the sounds, not just the genre or the mood:** describing the sound or the recording situation beat a bare genre label (COMMUNITY). Name signature sounds, instruments, drum patterns and textures ("squelchy 303 bassline, 909 drums"); "'303 bassline' or 'chord stabs' tells the model far more than 'dark' or 'energetic'." Users split on prompt length (above); most agree on specific words: a bare genre tag pulls toward that genre's stock sound, and naming the sounds, the drum kit and the guitar part escapes it (COMMUNITY). The word `rock` brings a boogie shuffle into classic-rock prompts; leaving it out removed the shuffle (COMMUNITY), so where a straight beat matters, name the parts and drop the word. Choose the era anchor for its production habits (`80s hair metal` brought a gated snare, ANECDOTAL), knowing era styles often come out modern (Genre notes); name an amp or tone character over "distortion" (ANECDOTAL).
- **Write the empty-then-full architecture; keep the structural map focused:** explicit sparse or empty sections set against full-band sections produced a wide loudness range, where flat or dense prompts stayed narrow, and lifted vocals where the band thinned (LOCAL). Stacking about eight competing section cues at Weirdness 35 / Style Influence 90 inverted the cues (LOCAL).
- **Spend no budget on what v6 does by default (LOCAL, rock and metal keepers):** energy builds from the first third to the last, `[Chorus]` runs louder than `[Verse]`, and lyric fidelity (no added words, no in-section repeats) holds with or without "word for word". Add an obedience slogan only when a track actually invents words.
- **Untagged space fills with unprompted instrumental stretches** (LOCAL): omitting `[Intro]` shortens the lead-in yet still leaves about 20 s of instrumental intro, and most tracks without a solo get unprompted 15–46 s mid-song gaps, especially on short lyric sheets (under about 120 words) under Duration Auto, or when "hypnotic" or "arrangement thickens" invites vamping.

Where the song calls for it:

- **An ending written as the singer's action plus the band leaving,** when a long instrumental tail must be avoided (LOCAL: it steered the last line, not the tail). Timing words are read literally: "the singer finishes as the band leaves" waited until after the singer finished, overriding a Final Verse "band falls away" cue (LOCAL).
- **No bare "vocal" in the style field** when a wordless "ooooh" intro would hurt (ANECDOTAL); open the lyrics on a sung line.
- **A heavy chorus gets its job, not its feeling:** "big", "emotional" and "epic" slow it into a ballad (COMMUNITY; the rewrite is in the trigger table).
- **`key change` in Exclude Styles when the song must hold its key:** v6 adds unrequested modulations in some genres (ANECDOTAL). Pair it, like every exclude, with a positive line in the prompt ("stays in one key to the end"). Leave it out where one would be welcome.

To try:

- **Carry "unresolved" as harmony** ("ends off the home chord"), not as a mood word: a mood tag on a bare verse made it the loudest section (LOCAL).
- **For distorted guitars, spend the words on guitar tone, not on the genre label** (ANECDOTAL, split: another user found the opposite): drums responded to prompting and exclusions where distorted guitars mostly didn't, and a detailed guitar-tone description kept the guitars intact through mid-song better than "modern heavy metal" did. Both still degraded toward the end (late-song degradation, which the `suno-feedback-elicitor` skill diagnoses).

## Genre notes (few reports)

COMMUNITY or ANECDOTAL; things to try.

- **Metal and hard rock:** still v6's weakest area (COMMUNITY: *"For metal, it's the model, not the prompter"*): one drum and guitar sound across sub-genres. Craft offered (COMMUNITY): era and subgenre words with harsh-vocal descriptors ("80s bay area speed metal", "harsh raspy shouts"), and a softer style when the drums distort; "thrash metal" brings a default-artist sound. Dense metal also degrades worst late in a song: plan a long one's ending as its own generation from the start (the `suno-feedback-elicitor` skill's technical resolution has the workarounds).
- **Odd meters:** rounded to `4/4` or `6/8` (COMMUNITY; LOCAL: no non-`4/4` meter held on any measured rock or metal keeper, explicit per-section `7/8` and `5/4` tags included); text alone fails, and an uploaded audio guide helps partly.
- **Solo instrument:** gets filled out with other instruments (COMMUNITY). The successes put the instruction in the lyrics field with an empty style, or named one instrument plus a concrete ban. Three recipes, each one user's outcome (ANECDOTAL): start in another genre and remix to metal; make a "live" Cover of the song; build breakdowns as separate generations.
- **Era and period styles:** come out modern (COMMUNITY).
- **Styles outside the mainstream:** most users prefer v6-wild or v6-mini there, a few the opposite (COMMUNITY, split).
- **Ambient:** describe the texture, not the genre; "cyberpunk" pulls in a beat (COMMUNITY).
- **Orchestral and cinematic:** sparse beats dense, "The less sound density, the better" (COMMUNITY). One user keeps orchestras dry ("close mic, dry") because "orchestras drown in reverb" (ANECDOTAL). With rock, "chamber music" in place of "symphonic rock" gave "MUCH MUCH better results" (ANECDOTAL).
- **Solo piano** (ANECDOTAL, two prompts with outcomes): "solo cinematic piano, expressive, film score, melancholic, minimalist, pure acoustic"; "Dry Close-Mic Upright Piano… Zero Electronic Elements, 96 Bpm".
- **Classical and Baroque:** classical and orchestral reports split evenly (COMMUNITY, split): "chamber orchestra with lush strings and sad english horn" gave good results, against "All orchestral sounds the same" and "Classical always starts with one held note"; judged from audio, v6 classical splits too. Baroque has one outcome, a Cover: a user's own metal track covered as Baroque *"kept mostly everything in terms of notes and rhythm"* (ANECDOTAL). Harpsichord, counterpoint and continuo have no prompting report; the one note is that in counterpoint "the '2nd melody' dies" (ANECDOTAL).
