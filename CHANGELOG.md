# Changelog

All notable changes to the Suno Band Manager module are documented here.

---

## [5.4.0] - 2026-12-22

Two new listening tools that check each other, a graphics card that no longer gets swamped, and Suno's last week: Studio 2.1, Spin, and v6.1 after seven days of use.

### Added

- **Vocal range** (`suno-feedback-elicitor`, `scripts/vocal_range.py`): the lowest and highest notes the lead sings, and where it sits most of the time. Two pitch trackers (SwiftF0 and CREPE) read the separated vocal, and only notes both hear count. It rates each reading good, fair or poor.
- **Key and chord cross-check** (`scripts/harmony_check.py`): the key from three readings (the S-KEY model, a chroma fit and the chord list), plus any outside reading you pass in, with a verdict: `agreed`, `leaning` or `split`. It also lists the chords with a second opinion on each, and says whether the song ends on its home chord. On 47 rendered songs, set against the key Suno reports (itself only a reading), an `agreed` verdict matched 23 of 24, `leaning` 9 of 11 and `split` 6 of 12.
- **How to set readings against each other** (`references/audio-analysis-scripts.md`): which tools to compare for tempo, key, range and sections, and how far to trust each verdict.
- **Studio 2.1** (`STUDIO-EDITOR-REFERENCE.md`): Vocal Tune, Actions and Video Tracks, with their starting settings and limits.
- **Suno, 2026-12-14 to 12-22** (`SUNO-REFERENCE.md`): Spin, v6.1's release note and FAQ, and what 120 Reddit threads say about v6.1 after its first week, with when to offer it.
- **Fixes and craft from the same research**, each graded by how many users report it:
  - v6.1 takes that break into static in the last seconds: redo only the ending.
  - Hi-hats that are too loud or jump between left and right.
  - Keeping a spoken passage spoken, a fast rap verse over a slow chorus, `[Pause]` before a chorus, and duets on v6.1.
  - Tracks with no drums, big band brass, and hearing a Voice on v6.1 before trusting it.

### Changed

- **Heavy audio scripts take turns** (`_shared/gpu_turn.py`): `section_map.py`, `vocal_placement.py`, `vocal_range.py` and `harmony_check.py` use the graphics card when there is one, and wait for each other, so starting several at once no longer fills its memory.
- The Feedback Elicitor's audio analysis without a conversation (headless) also runs the two new scripts when its PyTorch tools are turned on.
- Studio is listed for Premier and Platinum, as Suno now states.

### Fixed

- The tool-update notice no longer reports a tool that a script pins to a fixed version or address.

---

## [5.3.7] - 2026-12-16

One Python for every audio script, an update notice that can't send you in circles, and cover-art ids kept where they can be found again.

### Changed

- **Every audio script needs Python 3.13 and librosa 1.1** (`analyze_audio`, `beat_grid`, `chord_progression`, `tempo_detail`, `vocal_placement` and `playlist_sequencing_data` join the three section-edge scripts). `uv run` downloads Python 3.13 when the system one is older, so no machine stays on librosa 1.0 by accident. Each of the six gives byte-identical readings on librosa 1.0.1 and 1.1. The test runner runs on Python 3.13 too.
- **The tool-update notice knows when `--upgrade` can't work** (`_tool_check.py`). It reads each newest release's `requires_python` in the request it already made, and the Python of the scripts' environment. A release that needs a newer Python is reported as a module change (`needs_python`, `env_python`), not as an upgrade to run.

### Added

- **Cover art gets recorded** (`suno-visuals-director`, `cover-art.md`, "Record"): each song's songbook entry keeps the approved file's path and the full asset id of every upload, the still's and the loop's, written as the upload completes. After `audio-edit`, a read of the song confirms the cover took.
- **What Suno's MCP can find again** (`SUNO-REFERENCE.md`, "Suno Visuals through MCP"): `visuals-library` lists images and videos made in Suno, not uploads, and a song's `cover_image_url` names only its current cover, so a still replaced by a loop can't be found through the MCP.

---

## [5.3.6] - 2026-12-16

A checkpoint that can't quietly go stale, and section edges that find where the music changes.

### Added

- **Checkpoint check** (`suno-agent-band-manager`, `scripts/_checkpoint_check.py`): compares each `memory/work/current.md` bullet's publish claim with the song's songbook entry and its band's playlist, and reports the bullets the records contradict (`stale`) and the ones only Suno can settle (`check_suno`, with any Suno ids the bullet carries). Work often finishes outside the session that wrote the bullet, published by hand on Suno or filed by a later session, and nothing wrote back.
  - Every waking runs it: `stale_checkpoint` in the state block, and Mac settles each finding before greeting, from the records or with a Suno read one call at a time (`references/activation.md`).
  - **Closing a session** has a routine now (`references/closeout.md`): run the check and settle it, read the session's own bullets against what happened, write the session note, and move anything durable out of the host's private memory.
- **Section-edge candidates from self-similarity novelty** (`_shared/section_novelty.py`, librosa 1.1's `recurrence_novelty` over timbre and harmony): each edge carries a `strength` from 0 to 1. On a catalogue of 47 rendered songs it found 60% of the word-timed section edges, where the fixed eight-way split it replaces found 22%, and it found two of three of Suno's own section edges inside instrumental stretches. It fires about twice per real edge, so its edges say where to listen.
  - `audio_deep_analysis.py` and the sequencer's `batch_full_analysis.py` report these edges in place of `agglomerative(k=8)`.
  - `section_map.py` gives each inferred instrumental section (`[Guitar Solo]`, `[Fade Out]`) `novelty_edges_s`, the edges inside the gap it was placed in, as candidates for its real start and end, and lists them in the text report.

### Changed

- `audio_deep_analysis.py`, `section_map.py` and `batch_full_analysis.py` need librosa 1.1 and Python 3.13; `uv run` downloads it when the system Python is older.

### Fixed

- **Silence in section analysis:** a silent or unchanging stretch returns no edges instead of failing the run.

---

## [5.3.5] - 2026-12-16

Depth, mattes and a reviewer who hasn't seen the build: lessons from BMad's animotion skill, brought to animated covers.

### Added

- **2.5D loop effects** (`comfyui_video.py composite`; `comfyui-loop-cover.md`, "Frame-exact effects, no render"), drawn frame-exact over a depth map (near white) given as the spec's `depth`:
  - `parallax`: a camera drifting over the depth map (`orbit`, `sway` or `dolly`), so near things move more than far ones; `focus` sets the depth that holds still, and the frame is cropped in so the edges never smear.
  - `chains`: a cord, chain or ribbon swinging as a chain of segments from its anchor, the tip following through after it; whatever hangs past the end rides along. It moves the keyed part over a clean plate.
  - `particles`: embers, dust or snow in depth layers that pass behind nearer scenery. An `anchor` puts them at a scene object's depth (embers rise in front of their fire), and `areas` is where they are born and wrap.
  - `relight`: lights moving over flat art (a swinging lamp, firelight), shaded from a normal map or one derived from the depth.
  - `film`: gate weave, grain, halation and a `.cube` colour grade, stepping with `hold`.
- **Still-image tools** (`comfyui-loop-cover.md`, "Parts and plates"):
  - `depth`: a depth map of the cover with Depth Anything 3 on the ComfyUI server. It mirror-pads the image so the frame edge isn't read as near; `--sky-clip` keeps a sky far, and `--gamma` spreads the near range for parallax.
  - `matte`: a part's mask and cut-out with BiRefNet on the ComfyUI server. A key can take the mask (`"key": {"mask": …}`) in place of a plate difference.
  - `cleanplate`: erases a part, either filled from its surroundings with OpenCV (with brush texture borrowed from beside the hole) or with an image provider's repaint confined to the mask, so its drift elsewhere never lands. It warns when an OpenCV fill spans a big area.
  - `normals`: a normal map from a depth map, for `relight`.
- **A fresh-reviewer gate** (`references/loop-qa.md`): before the user sees a loop, `review` builds an evidence folder (contact sheet, thumbnail strip, motion map, 2x crops of the moving parts, last frame beside the first, the audit, and each part's shift in thumbnail pixels), and a reviewer with no context grades it PASS or FAIL against a ten-item checklist from the covers sent back so far. Any doubt is a FAIL. A move of about 1.5 px at thumbnail size reads, checked by eye at 160 px.
- **`preflight`** reports the optional `depth` and `matte` models under `optional` without blocking `ready`; `comfyui-setup.md`, "Optional models", gives their downloads.

### Fixed

- **Visuals tests skipped silently:** the test runner lacked pillow, av, opencv and requests, so 20 of the visuals tests never ran. They run now.

---

## [5.3.4] - 2026-12-15

What ten animated covers taught, made into tools and a checklist.

### Added

- **More frame-exact loop effects** (`comfyui_video.py composite`; `comfyui-loop-cover.md`, "Frame-exact effects, no render"):
  - `spins`: a part of the still turning about a vertical axis, seen side-on (a weathervane on its pole), over a clean plate with that part painted out. It swings out and back or makes whole turns per loop. Wan tends to tilt such a part on flat art instead of turning it.
  - `rain`: straight streaks drawn at the cover's resolution, falling whole cycles per loop, in place of Wan rain, which smears at render size.
  - `reveals`: a drawn part (a sketch) that erases and draws itself back in along a wipe, over a clean plate.
  - `sprites`: a cut-out (a tumbleweed) crossing from off frame to off frame, rolling and bouncing, keyed from a flat colour with spill removed.
  - `ripples`: water wobbling like broken reflections inside its areas, whole cycles per loop.
  - `steam`: wisps rising from a cup's rim, curling as they climb and fading out.
- **Moving only the part** (`turns`): a turn takes a `clean_plate` and turns only the keyed part over it, so a swinging handset or a rocking boat no longer drags its background along; `motion: "flick"` twitches inside a window and rests outside it; `sway` takes whole `cycles`; `source` turns pixels from another image (a whole galaxy behind cracks).
- **Light and shadow that follow the scene:** a light's `exclude` keeps areas lit by a steady second light out of its flicker; a shadow's `angle` lays it along the light's rays and its `areas` keep it to the sunlit patches.
- **When Wan moves too gently** (regions): `speed` plays every n-th frame and repeats the clip to fill the loop; `video` takes a list of clips run end to end (still-to-pose and pose-to-still renders with `--end-image`), each optionally `reverse`d; `once` with `start` plays a gesture once and rests on its first frame the rest of the loop.
- **Areas from a mask image** (`{"mask": "water.png"}`), for what a polygon can't follow, such as water picked out by its colour.
- **`sync_warp`:** per-target `sway_scale` and `breath_scale`, and whole `cycles` per loop.
- **`motion`** (`comfyui_video.py motion <video> --output <png>`): paints in red where a loop moves, over a dimmed frame 0, and reports the moving share.
- **`comfyui-loop-cover.md`:** "Before anything moves", the checklist from ten covers sent back and fixed (isolate the part before moving it; paint out painted motion first; follow the scene's light and story; keep warps off faces and photographic detail; feed the image provider the whole square cover; judge at thumbnail size), and "When Wan moves too gently", the ladder from a stronger render to a painted pose. The review gates are now three: the motion map joins `audit` and the contact sheet.

### Fixed

- **Overlapping regions froze each other** (`composite`): a later region's rectangle covered an earlier region's motion with the still. Each region now composites over the frame as built so far.
- **Rain fell in a diagonal band** at a slant; streaks now start across the whole frame at either slant.
- **The Suno Reference Rule misfired on other services** (`pipeline_guard.py`; `pipeline-guard.md`): with Mac awake, an everyday word such as "downloads" in a sentence about GitHub ("GitHub can't give a real count of downloads", "any new stars or downloads?") was read as a Suno claim or question. A sentence that names another service (GitHub, GitLab, npm, PyPI, Discord, Hugging Face, a repo, its stars, forks or pull requests) now puts the everyday word on that service; a sentence that names Suno itself still counts.

---

## [5.3.3] - 2026-12-15

### Added

- **Frame-exact loop effects** (`comfyui_video.py composite`; `comfyui-loop-cover.md`, "Frame-exact effects, no render"): motion drawn from the still with no Wan render, periodic over the loop so the last frame runs into frame 0.
  - `turns`: a masked area turning about a centre, dissolving back to its start angle (or turning by its own symmetry, or swaying).
  - `lights`: one level curve, a hum plus dips or sputters, over every area a light reaches, so the light, its glow and its reflections flicker as one; with `lit_image` a dark light can sputter on.
  - `shadows`: a soft shadow crossing the frame, refused unless it starts and ends wholly off frame.
  - `hold`: stop-motion frame holds ("on twos").
  - `composite` now reports a bad spec as a JSON error with exit code 1 instead of a traceback.

---

## [5.3.2] - 2026-12-15

### Added

- **Reference images for covers** (`external_frames.py cover --reference <image>`, repeatable; script 1.3.0): a cover can follow a reference photo, such as a face for a caricature or a look to match. `agy` gets the image paths with its request, and `gemini` sends them inline. Any other provider refuses with a plain message, and Gemini neither uses nor falls back to an Imagen model when references are given. Prompt cards and manifests list the references. `cover-art.md` adds when to use one: a real person's likeness goes in only at that person's request, and a group photo is cropped to the one subject first.
- **Windows paths from WSL** (`external_frames.py`, `windows_path`): inside WSL, the cover result carries the path Windows opens the file at, from `wslpath -w`, so the distro name is never guessed. `cover-art.md` says to give that path, and `INSTALLATION.md` (Troubleshooting) covers opening WSL files from Windows, including links that break where the terminal wraps them.

---

## [5.3.1] - 2026-12-15

### Fixed

- **v6.1 credit cost** (`SUNO-REFERENCE.md`, Suno MCP → Spends): a v6.1 Cover with Max Mode costs 20 credits a call (two takes), the same as a v6 Max Mode Create. Measured on six calls; Suno has not published a v6.1 price. The v6.1 section's "doesn't state the credit cost" note now points to the measurement.

---

## [5.3.0] - 2026-12-14

BMad v7.2 alignment, from a Smithy review of the module, its agent and its six skills. The skills now follow the v7.2 layout and standards. Mac's sanctum holds only what he learns, and five cuts that might have dropped behaviour were measured before they were made. Standalone use without BMad stays supported, as a recorded exception.

It also carries the Suno v6.1 research sweep (2026-12-14): what v6.1 changes, checked against official sources and the community, the module's first v6.1 tests, and v6 findings from earlier sessions that had not been written down. Every v6.1 verdict here is first-day and preliminary.

### Added

- **Suno Reference Rule** (`pipeline_guard.py`, `configure_guard.py`, CREED core, root CLAUDE.md/AGENTS.md/GEMINI.md): any answer about how Suno works comes from the module's references, opened in the same turn, with the section named. On Claude Code and Antigravity the Stop hook blocks a Suno capability answer from a turn that opened no reference, and a prompt hook reminds on Suno questions. The reminder skips task notifications and relayed messages.
- **New scripts and subcommands, each with tests:**
  - `package_to_mcp.py`: `assemble` (with `--delta` for a refine) and `signals`;
  - `scan_wip_status.py --mark-completed`; `init_sanctum.py --set-owner`;
  - `apply_profile.py --snapshot/--undo`;
  - `validate_sequence.py --reply` and `seams_to_disclose`;
  - `assemble_summary.py --spacing/--headless`; `analyze_input.py --profile`;
  - `songbook_entry.py`; the style builder's `ledger.py`;
  - `comfyui_video.py`: `batch`, `flash-extract` and `crop`;
  - `visuals_plan.py record`; `external_frames.py upload-cmd`;
  - `upgrade_sanctum.py --distill`.
- **Mac's effective settings:** the wake reports `effective.{suno_tier, default_mode, refinement_output}` with each one's source (config, then Mac's own preference lines, then the default). Mac passes the tier to the specialist skills.
- **Dominion areas in `customize.toml`** (`[[agent.dominion]]`): songbook, audio-analysis and audio (write), band-profiles and docs (read). The Dominion guard honours them, merged with `_bmad/custom` overrides. CREED's Deny Zones still win.
- **First Breath asks whether the repository is the owner's alone or shared.** The answer decides where the owner's own areas go and whether to offer gitignoring the sanctum. An already-born Mac asks once on waking.
- **Help routing** (`bmod-suno/help/routing.toml`, `[skill.help]` per member) and frontmatter on the help topics.
- **Eval cases:**
  - new: a Suno how-to answered from the references, late-song degradation, section roles with a "cinematic" mood, a missing named profile;
  - trigger near misses across the skills;
  - a module trigger matrix (`evals/suites/suno/trigger-matrix.json`): 79 requests, each expected to load one skill or none.

### Changed

- **Four descriptions widened** after the trigger matrix found requests that loaded no skill; the matrix went from 74 of 78 measured to 78 of 79:
  - Mac "remembers what worked on past songs";
  - the feedback elicitor "measures a song's audio file: tempo, key, loudness and sections";
  - the lyric transformer "checks existing lyrics for clichés, syllables and length";
  - the style builder "generates and reworks" prompts "from a direction the user has settled on", so feedback still unsettled goes to the elicitor.

- **Layout:** evals move to `evals/<skill>/` and script tests to `tests/<skill>/`, outside the skills, so they never ship.
- **Mac, one wake path:**
  - The menu is built from reference frontmatter; ten stub references route to the specialist skills, and `assets/menu.csv` is gone.
  - Learned capabilities come from `capabilities/` frontmatter; the hand-kept Learned table is gone.
  - `references/init.md` is now `references/first-breath.md`.
  - Customization resolves before the wake, so `activation_steps_prepend` runs first.
- **Mac, disciplines ship as skill references** (`references/discipline-*.md`) that routes load directly, so an update reaches a born Mac without a merge. The sanctum keeps only what he learned on top.
- **Mac, the keeper route is one level:** `post-publish.md` holds the songbook entry and COMPLETED-marker sections.
- **Mac, the canon copy is retired:** the copy of the prompt-quality canon gives way to `capability-authoring.md` and a pointer to bmad-toolsmith.
- **No skill reads another's memory:** the tier comes from the caller, then `suno_tier`, then the user.
- **Sequencer:** rationale word flags (smooth, best, natural) now advise instead of cutting; only a stated percentage or an unmeasured seam called smooth blocks. The interactive workflow moves out of what headless runs load. The workspace log is plain dated lines, since v7.2 no longer ships `_bmad/scripts/memlog.py`.
- **Lyric transformer:** a missing or malformed named profile always blocks; a valid one without voice fields proceeds, logged.
- **Visuals:**
  - The description now reads "Directs Suno music videos and cover art", with "animate my cover" added.
  - The cover route loads `cover-art.md` first, so concepts are pitched, or keep-or-replace is asked, before any frame is drawn.
  - The ComfyUI reference splits into setup, loop-cover and music-video files.
- **Model ids are no longer hardcoded** (`gemini_listen.py`, `external_frames.py`): they come from `--model`, then a setting, then the provider's live model list.
- **Research history** (vote tallies, sweep dates, provenance) moves to `dev-docs/research-sources/<skill>-evidence.md`; each rule keeps its grade.
- **Measured cuts:** the style builder's legacy rules leave the v6 routes, the sequencer's Thematic Verification is stated once, the elicitor's late-song block keeps current counts only, and the lyric v6 section loses its tallies. Mac's creed cores were measured and kept: the cut lost pipeline-skill invocation. See `dev-docs/decision-logs/module-v7.2-alignment.md`.

### Suno v6.1 — research

- **Suno MCP playlists** (`suno-agent-band-manager`, `references/SUNO-REFERENCE.md` → Suno MCP → Playlists): the connector reads a playlist in its order but always adds a song at the end and can't move one, so a song goes to a set slot by rebuilding the playlist (save the order, remove from the slot down, add the song, re-add the rest, read it back). Sources graded; unknowns stated.
- **v6.1 and v6.1-wild** (`SUNO-REFERENCE.md` → "Platform Changes — 2026-12-14"): what Suno says changed (fidelity, late-song quality, stems, adherence to longer prompts, bracketed "production cues", MIDI); five models on Pro, Premier and Platinum, with Free on v6-mini; no default model named; what Suno doesn't state (slider changes, Voice and Cover support, character limits). Staff call it a fine-tune of v6 and advise starting with shorter prompts. The community's first day is graded and split on every point that matters. "There's no v6.1" is marked superseded, and the model table gains both rows.
- **The validators, tier features and MCP builder accept `v6.1` and `v6.1-wild`;** the package default stays `v6`. Mac keeps a band on v6 until the owner's own tests are in, and offers v6.1 as a second option.
- **First local v6.1 results** (LOCAL, one Pro account, n=1 each): Covers resent with only the model changed sounded crisper and more dynamic, with a little more echo on the vocals; a Voice made from the user's own singing still sounded like them. Bracketed diction cues that never closed a held word's final consonant on v6 did so faintly on one of two v6.1 takes.
- **v6 findings from earlier sessions that had not been written down,** each LOCAL, n=1:
  - Tags (`metatag-reference.md`): `[Silence]` reads as a breath for the singer and doesn't stop the band, and a "drums stop" break kept the drums; "acapella" and "soft" vocal tags can slide into a whisper; excluding a delivery overshoots into its opposite, and `[Whispered]` added repeats.
  - Suno's lyric filter rejected a bare repeated common word in Extend lyrics, hyphen and space variants included; a phonetic respelling passed.
  - Style wording: removing an instrument's mention tucked it better than "tucked" wording did.
  - Covers: a Cover of a take whose sung lines differ from its lyric sheet garbled its ending. Check the source's sung lines by ear or by transcription first.
  - Editing: a second ending-trim case, where a trim on a joined clip added a repeat; tempo-link Extends slowed at their end.
  - Suno MCP: no read tool returns a caption (`metadata.description` is the edit prompt), but `audio-edit` writes one.
  - Visuals: an animated cover made in Suno's app can't be downloaded and is lost when the song is replaced; try fresh prompts before editing a near-miss cover; rain rendered at low resolution is lost to compression, so composite it at native size. Visuals sit under Workspaces in the web UI.

### Removed

- `assets/menu.csv`, `assets/creed.md`, `references/prompt-quality-canon.md`, `references/songbook-entry.md` and `references/completed-wip.md` (folded into `post-publish.md`).
- `scripts/regenerate_index_sections.py`, and the sanctum's `memory/catalog/` mirror: `songbook_catalog.py` answers on demand.
- `bmod-suno/help/help.md` (replaced by `routing.toml` and `where-things-land.md`).

### Fixed

- **A Voice Extend that sings no lyrics:** the likelier cause is low Audio Influence on the Voice (lyrics came back at 85), not "vocal" in Exclude Styles, which is unproven (LOCAL, n=1). The style builder's check on a "vocal" exclude is now advisory (`low`), and its message points to Audio Influence first.
- `loudness.py` returns no integrated loudness for clips shorter than the meter's block, instead of raising.
- `verify_audio_files.py` reports an unreadable playlist as a finding.
- `upgrade_sanctum.py` declares pyyaml, so it runs on its own.
- `validate_sanctum.py` no longer flags what isn't drift:
  - a playlist's `songbook_band` names the band whose songbook holds a re-recording's songs (a "Redux"), documented in the profile manager's playlist format;
  - titles match across em/en dash and `--`, and a trailing "(NSFW)", "(Explicit)" or "(Clean)" tag;
  - a "N published as of <date>" count is a dated snapshot;
  - a Companion Files row may name several files or a glob;
  - `mac-preferences.md`, loaded every waking, is not an on-demand companion.

### Upgrade at a glance (existing installs)

- `git pull` (or `npx skills update`), then wake Mac. He applies the safe template changes (backed up first) and carries your own lines into the new CREED table. He removes the seeded discipline copies and `memory/catalog/`, and lists any discipline or incident file that differs from the shipped text, to cut down with you.
- If you kept your plan, mode or refinement output only in Mac's memory (no BMad config), keep them as `- suno_tier: pro`-style lines in `memory/owner/preferences.md`.
- Mac asks once whether the repository is yours alone or shared.

---

## [5.2.8] - 2026-12-13

Patch release. The tools for jobs a coding agent can't do itself (listening to a song, drawing an image, rendering video) were checked end to end from Claude Code. Listening (Gemini via agy) and local video (ComfyUI + Wan 2.2) worked. Image generation did not: outside an Antigravity session, `agy` mode wrote a prompt card and stopped, so Claude Code, Codex and Gemini CLI never got a picture.

### Fixed

- **`external_frames.py` 1.1.0 draws through agy from any host (+5 tests):** outside Antigravity, `--provider agy` runs `agy -p` headless in an empty folder, waits for the saved image, checks it is a real PNG/JPEG/WebP/BMP, and saves it like the API providers do. This applies to both `cover` and `generate`. Inside an Antigravity session it still writes the brief for Antigravity's own `image-generator`, so no second agy is started. `SUNO_AGY_HEADLESS=1` / `0` forces either way, and `SUNO_AGY_BIN` names the binary.

### Changed

- **`auto` prefers the agy subscription over pay-per-use API keys:** when `agy` is installed, it is chosen before `GEMINI_API_KEY`, `OPENAI_API_KEY` or `XAI_API_KEY`, so nobody is billed per image by surprise. `SUNO_VISUALS_IMAGE_PROVIDER` and `workflow.external_image_provider` still override.
- **`references/suno-visuals-mcp.md`, new "Image providers" section:** who pays for each provider, what it needs, its test status, how a host with no image tool of its own gets real images, and how to load an API key kept in a `.env` for one command only. `customize.toml` points to it.
- **`suno-feedback-elicitor/references/gemini-audio-analysis.md`:** the same cost and key-file note for the listen tool.

### Upgrade at a glance (existing installs)

- `git pull` (or `npx skills update`). With agy installed, covers and frames now come back as images from any host. To keep using an API key instead, set `external_image_provider` (via `bmad-customize`) or `SUNO_VISUALS_IMAGE_PROVIDER`.

---

## [5.2.7] - 2026-12-13

Patch release. A keeper measured outside the keeper routine could quietly miss its section map. A helper told to analyze "blind" (without the lyrics, to keep its readings unbiased) can't run the section map, which needs the lyrics, and nothing noticed. Mac now checks every recent keeper's measurements on waking.

### Added

- **Unmeasured-keeper check (`_keeper_records.py` `unmeasured_keepers`, +2 tests; wake state `unmeasured_keepers`, +1 assertion):** for audio in `docs/audio/<band>/` changed in the last 14 days, it lists any keeper whose `analyze_audio.py` summary is not archived, or whose `section_map.py` map is not archived when `pytorch_audio_tools` is on. On waking, Mac names those songs and runs the missing measurements through `suno-feedback-elicitor`, using the song's lyrics. Save Memory runs the check again before stamping.

### Changed

- **`references/post-publish.md`:** when the measuring is handed to a subagent, it gets the lyrics too, because a "blind" run drops the section map.
- **`references/activation.md`, `references/save-memory.md`:** handle the new wake key and the CLI's `--pytorch-audio-tools` flag.

### Upgrade at a glance (existing installs)

- `git pull` (or `npx skills update`). Your first waking may list recent keepers missing a summary or section map; let Mac run them. Nothing else changes.

---

## [5.2.6] - 2026-12-13

Patch release: Mac's pipeline and Dominion guards now run in Antigravity (`agy`) as well as Claude Code. Most people never set up hooks, so Mac now offers them, once per host, and remembers your answer.

### Added

- **Antigravity hooks for the guards (`pipeline_guard.py --host agy`, +6 tests):** the pipeline guard runs on Antigravity's `Stop` event. It reads Antigravity's own transcript: a skill's `SKILL.md` read in the turn counts as the skill running, and it follows subagents into the transcripts Antigravity logs for them. A package built without the Style Prompt Builder or Lyric Transformer goes back to the model with the reason. The Dominion guard runs on `PreToolUse` for file writes and asks you before a write the sanctum's Dominion doesn't allow. Errors, cancels and continued stops are left alone, so a hook can't loop.
- **`configure_guard.py --agy-hooks-path` (+4 tests):** merges the two guards into `.agents/hooks.json` as named hooks (`suno-pipeline-guard`, `suno-dominion-guard`). It leaves your other hooks alone, can be re-run safely, and repoints a guard left at an old path. "Set up the pipeline guard" (`references/pipeline-guard.md`) now covers both hosts.
- **Mac offers the guard hooks (`pre_activate.py` `guard_hook_offers`, +2 tests):** on waking he lists the hook-capable hosts you use in the project (Claude Code, and Antigravity when it is installed) whose guards aren't set up. He offers them once and records your yes or no in his sanctum's preferences. Nothing is installed without your approval.

### Changed

- **Root standing orders (`CLAUDE.md`, `GEMINI.md`, `AGENTS.md`):** new "Hooks Are Offered, Never Installed Unasked" section. The standing orders remain the main guard on every host. When a rule keeps slipping on a host with hooks, the agent tells you a hook could hold it and proposes it as a module change for your approval.
- **`INSTALLATION.md`:** the Antigravity hook setup, and a note that Gemini CLI, Codex CLI and OpenCode hooks aren't supported by the guard yet.

### Upgrade at a glance (existing installs)

- `git pull` (or `npx skills update`). If you use Antigravity, Mac's next waking offers the guard hooks for it; say yes, or ask him to "set up the pipeline guard". The Antigravity port is new and lightly exercised: if a hook misbehaves, set `"enabled": false` on it in `.agents/hooks.json` and open an issue.
- Antigravity names the guard by absolute path, so run the setup again after moving the project.

---

## [5.2.5] - 2026-12-13

Patch release for anyone who runs the module through more than one host or model (Claude Code, Gemini CLI, Antigravity, Codex). Each host keeps its own private memory, conversation cache and scratch folders, and none can read another's. After a few days of work split between two hosts, songs were finished on one with no record the other could find, and an analysis script lived only in one host's scratch folder. This release keeps the shared record in the project and checks it on every waking.

### Added

- **Unrecorded-keeper check (`suno-agent-band-manager/scripts/_keeper_records.py`, +10 tests):** lists audio in `docs/audio/<band>/` changed in the last 14 days that has no songbook entry, decision-log entry or `memory/work/current.md` bullet. Mac's wake reports it as `unrecorded_keepers` with a warning, `references/activation.md` has him gather what the project holds and rebuild the record with you, and `validate_sanctum.py` runs it as check 11 (`keeper_unrecorded`). It honours the configured songbook and band-profile folders and leaves older catalogs alone.
- **Harmonic-layer key and brightness per section (`suno-feedback-elicitor/scripts/section_map.py` 1.3.0, +3 tests):** each section now also carries `harmonic_key`: a Krumhansl-Schmuckler reading of the HPSS harmonic component, so drums and transients don't pull it, with the runner-up key and `major_minus_minor_r` (how close the section sits to its relative major or minor). It also carries `centroid_hz` (spectral centroid). The existing `key` and `key_confidence` fields are unchanged. The text table shows both new columns.

### Changed

- **One memory, whatever the host (`HOW-I-REMEMBER-template.md`, new section; `references/save-memory.md` step 9):** durable knowledge goes to Mac's sanctum or `docs/`, and a host's private store holds at most a pointer. A scratch file a record cites gets copied into the project first, and a keeper's record lands in the session that picked it. Save Memory now also checks the hosts' own notes and reruns the keeper check.
- **Use the installed tool before building one (`CREED-template.md`, Specialist Skill Rule core):** before writing a script, read the owning skill's references for what it already measures. A real gap is a module change, not a one-off script whose numbers can't be rerun or compared with the next take.
- **Root standing orders (`CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, identical):** new sections on one memory across hosts and models, on using the installed tools before building new ones, and on changing the module through BMad's `bmad-toolsmith` and `bmad-eval`. Antigravity reads `GEMINI.md` and `AGENTS.md`, so it gets them too.
- **`INSTALLATION.md`:** an Antigravity (`agy`) section, and a note that the pipeline and Dominion guard hooks are Claude Code hooks. Antigravity has its own hook system (`.agents/hooks.json`), but the guard hasn't been ported there or tested yet.
- **`references/audio-analysis-scripts.md`:** documents the new `section_map.py` fields.

### Fixed

- **`suno-visuals-director` tests now run under the module's runner (`scripts/tests/`):** two files were written for pytest and the folder had no package marker, so `uv run dev-tools/run-tests.py` failed on that suite. A small `pytest_shim.py` runs them on unittest unchanged; all 27 now run (2 skip when the optional `av`/`scipy` packages are absent).
- **Examples and test fixtures use made-up titles:** a few in `suno-visuals-director` and `suno-lyric-transformer` had picked up the maintainer's own song and band names.

### Upgrade at a glance (existing installs)

- `git pull` (or `npx skills update`). Mac's next waking offers the template upgrade: two safe changes (one new HOW-I-REMEMBER section, and one paragraph added to the Specialist Skill Rule core). Take them.
- If you've been working through more than one host, the first waking may list keepers with no record. Let Mac walk them with you; nothing is changed until you confirm.
- Skills-CLI installs don't get the root `CLAUDE.md` / `GEMINI.md` / `AGENTS.md`. The same rules reach Mac through his sanctum templates.

---

## [5.2.4] - 2026-12-12

*(Apologies for the rapid-fire update cycle right on the heels of `v5.2.3` — live field-testing of the new local ComfyUI Wan 2.2 looping toolkit and Suno v6 Cover + Voice workflows surfaced several high-impact findings that we wanted to get into everyone's hands immediately rather than letting users hit the same traps.)*

### Added

- **Optimal-Cycle Loop Cut, Deterministic VFX Flash Compositing & Velocity Audit (`src/skills/suno-visuals-director/scripts/comfyui_video.py`, +4 unit tests in `test_comfyui_video.py`):**
  - Added `find_optimal_cycle_loop` + `comfyui_video.py loop-cut` to search a single longer unconstrained render (e.g. `97` frames) for the best natural pose-and-velocity-matched loop cycle and apply a smooth cosine overlap dissolve — eliminating both Wan 2.2 `WanFirstLastFrameToVideo` (`start == end`) freezes on organic scenes (fire, smoke, storms, water) and two-stage Bridge-Back velocity splits.
  - Added `composite_flash_layer` (`--flash-layer` on `loop-cut`) to deterministically composite crisp 5-frame (`0.31 s`) double-flicker painterly flashes (e.g., lightning lifted from the original cover art) onto clean ambient storm loops instead of letting video diffusion stretch prompted flashes into 2-second slow-motion ribbons.
  - Added `audit_loop_motion` + `comfyui_video.py audit` to catch frozen backgrounds masked by flash spikes (`adj_median`), two-speed half-clip splits (`half2_to_half1_ratio`), and mid-clip regional freezes (`per_second_chunks`) before any rendered loop is exported to the user.
  - Upgraded `apply_tail_wrap` from linear to smooth cosine easing.

### Fixed

- **Local ComfyUI Wan 2.2 Seamless Looping Playbook (`src/skills/suno-visuals-director/references/local-comfyui-video.md`):**
  - Replaced one-size-fits-all `--loop` guidance with the empirical 3-archetype looping decision matrix (Optimal-Cycle `97f` `loop-cut` for organic/atmospheric motion, native `--loop` for rigid/mechanical 2-phase handoffs, unconstrained + cosine tail-wrap for locked-subject stochastic textures).
  - Codified **Start-Frame Hygiene** (surgically cleaning baked-in action artifacts like frozen splash crowns or permanent lightning bolts before animating), **deterministic VFX flash compositing**, **calm cloth/wind verb calibration** (avoiding spastic 20× coat jitter), and the **mandatory automated velocity audit + 12-frame contact-sheet gate** before copying clips to user preview folders.
- **Shared `audio_influence` slider on `v6` Cover + Voice (`src/skills/suno-style-prompt-builder/references/v6-build-core.md`, `src/skills/suno-agent-band-manager/assets/creed.md`):**
  - Documented that `audio-covers-create` (like `audio-extensions-create`) exposes only **one shared `audio_influence` slider** governing both source-track fidelity and `voice_id` likeness simultaneously — so lowering `audio_influence` to escape source vocal rasp also weakens Voice likeness (`<70%` drift, `<40%` robotic). Keep `audio_influence` anchored at the Voice's v6 standard (`~85%`), steer delivery via `Style Influence` (`70–80%`) + clean non-raspy metatags, or cover an **instrumental stem** with `voice_id` at `85%` (or cut fresh) to decouple source vocal bleed cleanly.
- **Cover art check on song re-cuts & Cover replacements (`CREED-template.md`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `suno-visuals-mcp.md`):**
  - Clarified that agents must never silently assume keeping inherited cover art on Cover/re-cut replacements — always explicitly ask whether the user wants to keep existing art or pitch 3–4 fresh concepts through `suno-visuals-director`.

---

## [5.2.3] - 2026-12-12

Patch release closing specialist-skill bypass loopholes (audio analysis, playlist placement, and new-song cover pitching) across Mac's core creed, cross-tool standing orders, and the live `pipeline_guard.py` Stop hook, plus documenting Suno's static-only playlist cover constraint.

### Fixed

- **Specialist Skill Rule — CORE (INVARIANT) across all hosts (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `src/skills/suno-agent-band-manager/assets/CREED-template.md`, `SKILL.md`):**
  - Expanded standing orders and Mac's always-loaded core creed beyond package assembly (`suno-style-prompt-builder` / `suno-lyric-transformer`) to explicitly bind **every** installed specialist skill: **`suno-feedback-elicitor`** (audio measurement & render diagnosis), **`suno-playlist-sequencer`** (playlist placement, ordering & flow), **`suno-band-profile-manager`**, and **`suno-visuals-director`**.
  - Explicitly banned substituting inline Python scripts (e.g., ad-hoc Camelot/BPM scorers) or raw Suno MCP `audio-analysis` for local analysis (`analyze_audio.py` / `section_map.py`) or sequencing (`playlist_sequencing_data.py` + felt-BPM, locked-arc, and songbook-theme gates).
- **Suno MCP `audio-analysis` hard boundary (`src/skills/suno-agent-band-manager/references/send-to-suno.md`):**
  - Clarified that free Suno MCP `audio-analysis` must never be used as input to playlist placement or sequencing decisions; to measure or place a keeper, ask to download it first, measure via `suno-feedback-elicitor`, and sequence via `suno-playlist-sequencer`.
- **New-song cover pitching & cross-band distinction (`src/skills/suno-visuals-director/references/suno-visuals-mcp.md`, `local-comfyui-video.md`):**
  - Required pitching 3–4 distinct cover concepts with style choices before generating or uploading on every new song build (never carrying over a fast bulk-batch shortcut), keeping parallel-band covers visually distinct, and documented that Suno playlists only accept static `1:1` images (not `.mp4` video loops).

### Added

- **Executable specialist-skill bypass guards (`src/skills/suno-agent-band-manager/scripts/pipeline_guard.py` + 7 new tests in `test_pipeline_guard.py`):**
  - The Stop hook now blocks playlist placement / sequencing recommendations presented without invoking `suno-playlist-sequencer`, and blocks formal render audio-measurement reports presented without invoking `suno-feedback-elicitor` (or `suno-playlist-sequencer`), while accepting `Skill` tool calls, subagent runs, and main-conversation `SKILL.md` / `scripts/` invocations with zero false positives on normal chat.

---

## [5.2.2] - 2026-12-12

Patch release documenting the Antigravity CLI (`agy`) 15-minute Suno MCP OAuth token-rollover behavior (and prescribing crisp single-line user wording instead of false re-auth prompts) plus adding the proportional-calibration refinement guardrail against overcorrections.

### Fixed

- **Antigravity CLI (`agy`) 15-minute Suno MCP token-rollover handling (`send-to-suno.md`, `SUNO-REFERENCE.md`):**
  - Documented Suno's verified `expires_in: 900` (15-minute) MCP OAuth access-token TTL on `https://api.suno.com/mcp` and the verified `agy` client bug where expired MCP OAuth tokens only auto-refresh at the start of a new `USER_INPUT` turn (not on mid-turn `401 Unauthorized: rejected by transport` or `SYSTEM_MESSAGE` timer wakeups).
  - Updated troubleshooting wording: when two spaced read-only probes both hit `Unauthorized: rejected by transport`, do **not** ask the user to open `/mcp`, check their connection, or re-authenticate — state in one plain line that it's an `agy` bug on Suno's 15-minute token rollover and ask them to reply `"go"` so `agy` refreshes automatically on the next turn (only suggest reconnecting if a probe still fails immediately after a fresh user turn).

### Added

- **Proportional calibration / no wild overcorrections (`refine-song.md`, `assets/creed.md`):**
  - Explicit refinement rule to match the literal magnitude of what the owner says (`"dial X back"` / `"too much X"` means stepping X down proportionally rather than deleting X completely and banning it in Exclude Styles).

---

## [5.2.1] - 2026-12-11

Patch release closing the silent missing-band-profile failure across both headless skills and validators, adding two new v6 validator guards (`>= 4×` Exclude Styles `"vocal"`-token spam + Extend-with-Voice `audio_influence` floor warning), and codifying live-verified v6 Multi-Act Extend Chain, High-Influence Self-Cover Seam-Weld, and MCP keeper-lock discipline.

### Fixed

- **Fail-fast band-profile path verification (no more silent fallback):**
  - Updated `suno-style-prompt-builder/references/headless-contract.md`, `suno-lyric-transformer/references/headless-contract.md`, and `suno-agent-band-manager/assets/creed.md` so naming a missing or unparseable `band_profile` file returns `status: "blocked"` (listing available `.yaml` profiles in `{band_profiles_folder}`) instead of silently building without the band's `audio_influence`, `voice_handling`, and `generation_lessons`.
  - Added `--profile <path>` (and package field `band_profile_path` in `validate_prompt.py` v1.6.0, plus `--profile <path>` in `validate_lyrics.py` v1.5.0) that exits `2` loudly with candidate `.yaml` filenames when a requested profile path is missing, empty, or invalid YAML.
- **Suno MCP ground-truth & transport discipline (`send-to-suno.md`):**
  - Never substitute free `audio-analysis`, `audio-lyrics-alignment`, or `audio-listen` for a download the owner explicitly requested without asking, and never treat them as ground truth over local Demucs/Whisper/Beat This! scripts.
  - Report opaque `Unauthorized: rejected by transport` errors factually without guessing causes before running the two spaced read-only probes.

### Added

- **New validator checks (+10 unit tests — `1,763 passed, 1 skipped` across all 7 skills):**
  - `validate_prompt.py` (`v1.6.0`): `medium` / `trigger` check when Exclude Styles repeats `'vocal'`/`'vocals'` `>= 4` times (which suppressed articulated singing into wordless `'ooooohs'` across `n=4` v6 Extend takes; threshold `4` avoids colliding with the 3-phrase `CHOIR_FAMILY` group) and updated Voice `audio_influence` range warning noting that `audio-extensions-create` shares one `audio_influence` slider between clip continuity and `voice_id` likeness (never `< 40%`).
  - `validate_lyrics.py` (`v1.5.0`): fail-fast `--profile` verification with available `.yaml` hints.
- **Live-verified v6 Multi-Act Extend Chain, Self-Cover Seam-Weld & Ending Playbook (`v6-build-core.md`, `metatag-reference.md`, `send-to-suno.md`, `post-publish.md`):**
  - **Conservative step-by-step Extend gating:** immediately run free `audio-full-song` + `workspaces-update-clips` (`audio-full-song` has no `workspace_id`) and verify every seam with the owner before firing downstream acts.
  - **Extend & Duration mechanics:** pass `duration_strict: false` (or `15–20 s` runway) on slow initial `audio-create` takes to avoid mid-word cutoff; cut `continue_at` right after vocals end (never deep in an outro tail); avoid pairing short `duration` (`45–50 s`) with tiny lyric blocks (`<= 6` lines) after a vocal climax (`Auto` + full lyrical mass launches a new movement cleanly); keep Voice `audio_influence` anchored on Extends.
  - **High-Influence Self-Cover Seam-Weld (`audio-covers-create` @ `AI 80–85 / SI 80 / W 45`, `v6`, Max Mode ON, `voice_id`):** welds hard Extend seams and abrupt endings into one unbroken native Suno track while preserving tempo shifts and paid-plan commercial/public-playlist rights; documents Replace Section boundaries (works inside steady grooves, fails across `2×` tempo jumps / hard Extend seams).
  - **`"jazzy"` descriptor drift in metal/prog (`v6-build-core.md`)** and **v6 whispered-close / `[Silence]` + `[Vocal Style: acapella]` findings (`metatag-reference.md`)**.
  - **Keeper lock discipline (`send-to-suno.md`, `post-publish.md`):** restore canonical poem spellings inside prompted section tags via `audio-edit` when phonetic respellings steered generation, and always find optimal playlist placement (`validate_sequence.py --slot-table`) + reorder both YAML and live Suno playlist on lock rather than appending.

---

## [5.2.0] - 2026-12-11

Minor release adding a complete, live-verified **local headless ComfyUI + Wan 2.2 I2V-14B** video production pipeline to `suno-visuals-director` — covering both short seamless-loop animated song/album/playlist covers and full-song audio-synced music videos with zero GUI and zero cloud video credits.

### Added

- **Local Headless ComfyUI Playbook (`src/skills/suno-visuals-director/references/local-comfyui-video.md`):**
  - Cross-OS setup and live-verified install gotchas: WSL2 native CUDA pass-through, `PyTorch >= 2.8` (`cu128`+) requirement to avoid the `comfy_kitchen` / Python 3.12 `list[int]` `infer_schema` crash on `2.6.0`, **100% stock ComfyUI nodes** (zero custom node packs), `NORMAL_VRAM` async 2-stream offloading (avoiding `--highvram` on 24 GB cards + 8–12 GB fallback guidance), `av` (PyAV) + `imageio-ffmpeg` instead of system `ffmpeg`, and symlinking HF cache (`hf-xet`) into `ComfyUI/models/`.
  - **Draft vs. Quality kinetics:** Documents why 4-step LightX2V LoRA (`cfg=1.0`) ignores negative prompts and softens expressive physical motion, reserving `--mode draft` for camera/ambient checks and defaulting expressive action/orientation locks to `--mode quality` (`20` steps, `cfg=4.0–4.5`, LoRA off).
  - **Seamless-loop animated cover & VFX craft:** Native stock `WanFirstLastFrameToVideo` looping (`start=end`, dropping duplicate end frame for exact `5.00 s` loops) + tail-wrap crossfade fallback; regional crop-isolate → native-res HD compositing with feathered polygon masks and Frame-0 mean/std color matching (eliminates Wan 2.2 cross-subject self-attention pose bleed and enables fast single-region re-rolls); separate head/neck + body orientation locking for strict back-only figures; mathematical periodic displacement warps for frame-exact mirrored/inverted reflection synchrony; and mandatory dense **12-frame** (`~0.44 s`) visual review contact sheets.
  - **Full-song audio-synced music video pipeline:** Timed `visuals_plan.py scaffold` shot maps → keyframe continuity → shot-to-shot `--end-image` bridging (`WanFirstLastFrameToVideo`) → hybrid draft/hero batch strategy → PyAV audio muxing.
- **Headless ComfyUI CLI Toolkit (`src/skills/suno-visuals-director/scripts/comfyui_video.py`, PEP 723 `uv run`):**
  - Five subcommands: `preflight`, `animate`, `frames`, `composite`, and `assemble` (full-song multi-clip + still-fallback + crossfade + audio mux to H.264/AAC MP4).
  - `+7` unit tests in `src/skills/suno-visuals-director/scripts/tests/test_comfyui_video.py` (including end-to-end synthetic PyAV MP4 encode, regional polygon composite + sync warp, contact-sheet extraction, and audio-muxed assembly).
- **Skill & Config Wiring (`SKILL.md`, `customize.toml`, `suno-visuals-mcp.md`):**
  - Added local ComfyUI execution and animated-cover fast-track routing, `local_video_output_path` and `comfyui_server` defaults, and live-verified Suno MCP video-cover guidance (`visuals-upload-create` uploads `video/mp4` to Visuals library for `0` credits, while `audio-edit`'s `cover_image_id` accepts `image` assets only and returns `404 not_found` for video IDs).

---

## [5.1.3] - 2026-12-10

Patch release consolidating cross-band Suno prompting techniques into the shipped skill references, resolving five direct contradictions against measured `v6` behavior, calibrating guidance with a `41`-track `v6` cross-catalog audio meta-analysis, and adding two validator checks (`v6` `[Outro]` advisory + non-piano dynamic-`piano` literal-token guard).

### Fixed

- **Five shipped-reference contradictions resolved (`metatag-reference.md`, `v6-build-core.md`, `model-prompt-strategies.md`, `safety-tables.md`):**
  - **`[Guitar Solo]` / `[Solo]` duration budget (`metatag-reference.md`):** updated from `10–25 s` (pre-v6) to `v6` measured `median 47.6 s` (`30–78 s` typical, up to `102 s`, `n = 18` solos across `13` tracks), noting its role as a primary mid-song length lever for short poems without inventing lyrics.
  - **Vocal-in-front placement (`v6-build-core.md`):** retired global `"lead vocal loudest in the mix"` / `"close-mic'd and dry, the loudest element"` advice (`n = 41` measured null effect: `-3.46 LU` with vs. `-3.40 LU` without; fast tempos `>=120 BPM` recess vocals more than slow `<95 BPM`) in favor of per-section band thinning / arrangement headroom and warning that forcing a user Voice `"dry, narrow, centred"` risks likeness loss.
  - **Ending control & `[Breakdown]` behavior (`metatag-reference.md`, `v6-build-core.md`, `model-prompt-strategies.md`):** retired lyric-free `[Outro]` as the default `v6` first try and retired the v5 assumption that `[Breakdown]` drops loudness in metal (`n = 11` measured `+1.00 LU` median, rose in `6/11`, dropped in only `1/11`). Added `n = 41` tail-length calibration showing low lyric word count (`<120` words under `Duration: Auto`) is the primary driver of `>35 s` tails (`7/10` longest tails) alongside `[Outro]` extreme-tail risk (`mean 31.3 s vs. 27.5 s`), while `"abrupt / clean stop"` wording showed no median tail reduction (`23.4 s vs. 24.7 s`); documented MCP `reference_audio_ids` Simple-mode surgical cut and Suno UI Crop→Fade Out as the deterministic ending repairs.
  - **Doubled-word parentheticals (`metatag-reference.md`):** marked `(word! word!)` exclamation-separator and chant-intro workarounds as `v5.5` legacy (solved on `v6`).
  - **Public-domain composers & `"baroque"` scope (`safety-tables.md`):** refined artist-name handling with public-domain composer compression nuance and scoped `"baroque"` drift warnings to mixed-genre vs. dedicated all-classical prompts, adding the Orchestral Cloud cluster, choir-attractor venue words (`church`/`sacred`/`opera` vs. `cathedral`), and sibling-exclude non-coverage.

### Added

- **Cross-band prompting promotions + `n = 41` `v6` meta-analysis findings (`v6-build-core.md`, `model-prompt-strategies.md`, `metatag-reference.md`, `safety-tables.md`):**
  - Single constant BPM reliability (`21/30 = 70%` within `±3 BPM`, `19/22 = 86%` in `64–160 BPM`; `170+ BPM` drifts), `17/17` (`100%`) Chorus-over-Verse contrast (`+1.73 LU`), `41/41` (`100%`) Third 1→Third 3 build (`+2.79 LU`), `38/41` (`93%`) lyric word accuracy even without `"word for word"`, `0/41` odd-meter (`7/8`, `5/4`) modal holds in rock/metal, `19/28` (`68%`) non-Solo unprompted `15–46 s` mid-song breaks, and Voice harmonic key-gravity clustering (`49%` in one key family when key is unspecified).
  - Relative-major inline chord modulation (`2/2` live songs, `0` chords sung across `16+` takes), strictly-scoped Italian score dynamics (classical/acoustic/keyboard-native only — warning that `mezzo-piano`/`piano` spawns a literal acoustic piano in non-piano genres), ambient/arpeggio New-Age bleed in metal, per-section bass-forward method (`+5.3` to `+8.6 LU` in sparse vocal sections), two-level vocal tagging, `[Silence]` line-fusion separator, Voice `Styles (optional)` UI bleed & legacy engine note, Exclude accent-steering & grit-limiter framing, fidelity-inversion sliders, and room-size/anti-homophony cues.
- **Two new validator checks (+6 unit tests — `1,939 passed, 1 skipped`):**
  - `validate_lyrics.py`: `low` / `structure` advisory on `[Outro]` / parameterized `[Outro ...]` / `[Instrumental Outro]` citing `n = 41` extreme-tail risk and `<120`-word `Duration: Auto` padding.
  - `validate_prompt.py`: `medium` / `trigger` warning (`find_dynamic_piano_terms`) when Italian dynamic `piano` terms (`mezzo-piano`, `pianissimo`, dynamic `piano`) appear in non-piano genres, exempting classical/baroque/jazz and intentional piano roles.
- **Research-sweep silo check (`suno-agent-band-manager/assets/creed.md`):** requires periodic research sweeps to audit band profiles and decision logs for cross-band techniques so reusable craft does not stay siloed.

---

## [5.1.2] - 2026-12-10

Patch release codifying Band Manager direction-pitch craft — balancing single-band sonic cohesion against Suno's prompting rut — and a pre-send Emotional-Slope & Headroom Audit grounded in the canonical source text, directly in Mac's shipped `create-song` workflow and sanctum creed seed.

### Added

- **Band cohesion + anti-rut direction pitching (`suno-agent-band-manager/references/create-song.md`, `suno-agent-band-manager/assets/creed.md`):**
  - Requires Mac to hold two tensions together whenever pitching directions for a band with existing tracks: vary rhythmic engine, production texture, or arrangement angle against prior band prompts so Suno does not fall into a samey rut, while carrying shared sonic DNA from the band profile (Voice plus signature instrumental/rhythmic tie-ins) so the catalog stays grounded as one band rather than chasing unrelated genres for novelty.
  - Requires auditing the band's existing tracks before pitching and explicitly stating for every pitched option: (1) how it serves the song, (2) how it differs from the band's other tracks, and (3) how it stays grounded in the band's sound.
- **Emotional-slope & headroom pre-send audit (`suno-agent-band-manager/references/create-song.md`, `suno-agent-band-manager/assets/creed.md`):**
  - Anchors emotional trajectory in the **canonical source text / poem and owner's framing** rather than carrying over a prior version's arrangement or tag workarounds.
  - Audits every build for three failure modes that syntax validators don't catch: **energy-verb polarity** (matching section verbs to downward collapse vs. quiet gradual emergence), **rhythmic-tone bleed** (guarding dark/brooding lyrics against upbeat rhythmic descriptors), and **arrangement headroom & tag density** (genuinely sparse verses for upfront vocals; avoiding 4+ cramped micro-sections back-to-back).

---

## [5.1.1] - 2026-12-10

Patch release hardening Suno MCP audio and visuals sends against transient Streamable HTTP transport rejections, adding required `idempotency_key` emission to `package_to_mcp.py`, and recording live verification of `0`-Visuals-credit cover art attachment via `audio-edit`.

### Fixed

- **Suno MCP serial-only transport & connection troubleshooting (`send-to-suno.md`, `suno-visuals-mcp.md`, `SUNO-REFERENCE.md`):**
  - Enforces **serial (one-at-a-time, never parallel) calls across ALL Suno MCP tools** — reads, creates, uploads, edits, and waits alike — removing the parallel read pattern in `suno-visuals-mcp.md` as well. Concurrent calls over Streamable HTTP trigger `Unauthorized: rejected by transport` while the OAuth session remains authenticated.
  - Adds a mandatory **Connection & Transport Troubleshooting Protocol** across both Send to Suno (`SS`) and Visuals Director (`MV`): never stop on a single transport or auth-looking error (`Unauthorized: rejected by transport`, timeouts, dropped requests) and assume the user's OAuth session expired. Pause briefly (~5–10 s), probe with a single free read-only `account-usage` call, retry serially reusing the same `idempotency_key` if live, and ask the user to reconnect only after two spaced single read-only probes both fail (reporting the exact error and probes run).
- **`package_to_mcp.py` now emits a unique `idempotency_key` per call and `execution: "sequential"`** (matching Suno MCP's live `audio-create` schema requirement and safe retry semantics), with unit tests in `test_package_to_mcp.py`.

### Changed

- **Live-verified `0`-Visuals-credit song cover art attachment (`SUNO-REFERENCE.md`, `suno-visuals-mcp.md`, `external_frames.py`):** updated cover-art notes from schema-wired to live-verified (2026-12-10) after an uploaded `ast_...` JPEG cover applied cleanly to a track via `audio-edit` (`cover_image_id`) at `0` Suno Visuals credits.

---

## [5.1.0] - 2026-12-09

This minor release adds **`suno-visuals-director`** (the module's seventh skill, Mac menu code **`MV`**) for timed music-video storyboards, Visuals credit budgeting, opt-in Suno Visuals MCP execution — covering **illustrated lyric-video animatics, `video-1` (480p) hero motion clips (live-tested), full-motion/hybrid `video-1` (480p) and `video-2` (720p) sequences (wired), and `0`-Visuals-credit external keyframe + song/album cover art uploads** (`external_frames.py` for Antigravity, Gemini, OpenAI, xAI Grok, OpenAI-compatible endpoints, or local art). It also ships a **model-agnostic Gemini qualitative audio listener** (`gemini_listen.py`) backed by an expanded `n = 6` major/minor calibration benchmark, live Suno MCP Visuals and Pro `audio-midi` verification, and a **cached wake tool-version check** for `uv` and audio tools.

1,739 pytest tests (906 subtests) pass across all seven skills (`validate_bmod.py` clean), and the `suno-visuals-director` trigger eval suite passed 18/18 (54/54 attempts, 100% precision and recall).

### Upgrade at a glance (existing installs)

1. **Update the module:** `npx skills update`, or `git pull` and rerun `./link-skills.sh` (or `./link-skills.ps1`) so the new `suno-visuals-director` skill is linked into `.agents/skills/`, `.claude/skills/`, and `.gemini/skills/`, or update through your plugin marketplace.
2. **No breaking changes and no sanctum migration required.** Mac picks up `[MV] Direct Music Video` automatically on his next waking.
3. **Optional — for `0`-Visuals-credit external image/cover uploads to Suno MCP:** Suno requires a one-time upload notice per account. You can either accept it ahead of time at `https://suno.com/create/visuals?visual_upload_notice=1`, or just let your IDE/CLI harness prompt you with that link on your first upload (chat hosts with an inline uploader display the notice in-chat automatically).

### Added

- **New skill: `suno-visuals-director` (Mac menu code `MV`).** Plans and directs music videos and song/album cover art anchored to measured song timing, lyrics, and band identity, for Suno Visuals (MCP or web) or external video tools.
  - **`scripts/visuals_plan.py` (`scaffold`, `budget`, `render`, `validate`):** zero-dependency PEP 723 script that builds continuous 5–15 s shot skeletons from local DSP archives (`-section-map.json`, `-beat-grid.json`, `-summary.json`), Suno `audio-analysis`, or duration; budgets against Suno's separate Visuals wallet (comparing `0`-credit external upload animatics, `image-1` animatics, hybrid hero-motion, and full-motion `video-1` 480p / `video-2` 720p); renders deterministic Markdown storyboards from `plan.json`; and validates Sequence plans + `<= 8`-shot `dry_run: true` MCP call batches for both keyframes and motion clips.
  - **Video generation & assembly (animatic → hero motion → full motion):** supports free lyric-synced animatics (`sequence-export`), opt-in hero motion clips (`sequence-generate step: "clips"` / `video-create`, live-tested on `video-1` 480p with `leads_into_shot_id` bridging), full-motion sequences on `video-1` (480p) or `video-2` (720p, wired and schema-validated), ad-hoc `video-assemble`, and local MP4/MOV/WebM video uploads (up to 500 MB via `visuals-upload-*`).
  - **`scripts/external_frames.py` (`generate`, `cover`, `scan`):** zero-dependency multi-provider external image generator and Suno upload planner (`--provider auto|agy|gemini|openai|xai|openai-compat|manual`).
    - **Storyboard keyframes (`0` Visuals credits):** generate frames outside Suno or bring local art and upload via `visuals-upload-create` → multipart POST → `visuals-upload-complete` → `sequence-update` → free `sequence-export` (saving ~15–25 credits vs. `image-1` or ~450–1,150+ credits vs. `image-2`/`image-4`, reserving the full Visuals wallet for motion clips). Live-tested on Antigravity `image-generator` + Suno upload; `openai` (`gpt-image-2.5-flare`), `xai` (`grok-imagine-image-2.0`), and `openai-compat` are wired to current REST specs and unit-tested with mocked HTTP responses (all support `--model` overrides).
    - **Song & album cover art (local review first, `0` Visuals credits):** `cover` saves square `1:1` artwork locally (default `docs/covers/{band-slug}`) for user review and iteration before anything touches Suno. Once approved, `scan --cover` validates the file and prepares the `0`-credit upload + `audio-edit` (`cover_image_id`) call(s) to apply the cover to a single song or across every track on an album (schema-wired, with clean fallback to `suno.com`'s cover picker). Because Suno MCP has no album-edit or playlist-cover tool (`albums-list`), album/playlist container covers are handed off as the approved local file for manual upload on `suno.com`.
  - **Customization surface (`customize.toml`):** configurable `storyboard_output_path`, `cover_output_path`, `keyframe_source` (`"ask" | "suno" | "external" | "local"`), and `external_image_provider`, plus headless JSON contract (`references/headless-contract.md`).
- **Suno Visuals MCP, measured on a live connection** (LOCAL, 2026-12-09, one Pro account — full animatic export, `video-1` 2-Hero bridged motion upgrade, and `0`-credit external upload tested end to end) documented in `suno-visuals-mcp.md`, `storyboard-guide.md`, and `SUNO-REFERENCE.md`:
  - live Visuals credit wallet (`visuals_credits_remaining`, separate from song credits) and model rates (`image-1` 1 cr 1K, `image-2` 25 cr 1K, `image-4` 50 cr 2K, `video-1` 15 cr/s 480p, `video-2` 30 cr/s 720p — both video models report `lip_sync: false` on MCP);
  - free (`0`-credit) `sequence-create`, `sequence-update`, `sequence-export`, `video-assemble`, `visuals-upload-*`, `visuals-show`, and `visuals-wait`;
  - sequential `image-create`/`video-create` discipline (concurrent Streamable HTTP bursts can trigger `Unauthorized: rejected by transport` while still authenticated), ~10 creates/min `rate_limited` backoff, `lyrics` locked at `sequence-create`, comma-separated `visuals-wait` `ids`, and `leads_into_shot_id` continuity bridging across same-set hero clips;
  - Suno's one-time CLI upload consent URL (`https://suno.com/create/visuals?visual_upload_notice=1` when `visuals-upload-create` returns `403 upload_consent_required`);
  - Suno web-player `"No audio"` mute-button quirk on `sequence-export` links (downloading the MP4 yields the full 48 kHz stereo AAC-LC song soundtrack);
  - storyboard continuity note to leave `set` empty on isolated prop/insert close-ups to avoid set-reference landmark bleed.
- **Model-agnostic Gemini qualitative audio listener (`suno-feedback-elicitor/scripts/gemini_listen.py`).** Zero-dependency PEP 723 script that loads archived local DSP measurements (duration, BPM, key/mode, loudness, vocal placement, section map) from `docs/audio-analysis/` and runs the calibrated Anchored Qualitative Pass so Claude, OpenAI/Codex, Grok, Cursor, OpenCode, and Gemini users all get the same anchored listen.
  - Supports `--backend auto|agy|api|manual` (plus `--emit-prompt` shorthand): `agy` runs through Antigravity CLI subscription quota (live-tested end to end), `api` calls the Gemini Developer REST API (inline bytes `<= 18 MB`, Files API upload + cleanup above), and `manual` prints the populated anchored prompt for Google AI Studio, Gemini web, or any audio-capable model. Archives JSON results to `docs/audio-analysis/songs/[<band-slug>/]<song-slug>-gemini-listen.json`.
- **Cached wake tool-version check (`suno-agent-band-manager/scripts/_tool_check.py`).** `pre_activate.py --wake` now runs a cached version check for `uv` and installed audio-analysis tools (with unit tests in `test_tool_check.py` and `test_pre_activate.py`), reporting outdated tools cleanly without slowing down everyday wakes.

### Changed

- **Gemini audio analysis calibration expanded to `n = 6` (3 minor + 3 major tracks, high thinking)** in `suno-feedback-elicitor/references/gemini-audio-analysis.md`: confirmed clock drift (`-3%` to `+44%`), slow/halftime BPM closeness (`3/3`) vs. fast `> 130 BPM` under-reads (`3/3`, 10–30 BPM low), minor-key bias (`0/3` blind major tracks read as major), `0/6` phantom brass, and `6/6` accurate endings — codifying the Anchored Qualitative Pass template.
- **Live Suno MCP checks on Pro (2026-12-09)** in `SUNO-REFERENCE.md` and `audio-analysis-scripts.md`: settled `audio-midi` on Pro (`403 feature_not_on_plan`: *"MIDI transcription needs a Premier plan."*, `0` credits charged) and completed the 4-way benchmark across 3 major-key songs with Suno `audio-analysis`.
- **Seven-skill manifests and docs:** registered `suno-visuals-director` across `src/skills/bmod-suno/bmod.toml`, `src/skills/bmod-suno/help/help.md`, `src/skills/suno-agent-band-manager/assets/menu.csv`, `.claude-plugin/marketplace.json`, `.codex-plugin/plugin.json`, `README.md`, `USAGE.md`, `INSTALLATION.md`, `AGENTS.md`, `CLAUDE.md`, and `GEMINI.md`.

---

## [5.0.0] - 2026-11-30

Standalone is now the standard setup, with BMad as an optional add-on. This major release adds **Send to Suno** (Mac sends a pipeline-built package through your own Suno MCP connection, checks what landed, and downloads a keeper with your yes), aligns optional BMad integration with BMad **7.0.1+** (stock memory-agent shape and path quoting), and adds the late-November Suno research.

1,891 tests pass, and clean installs (standalone via `npx skills`, and with optional BMad setup: a new Mac's First Breath scaffold, menu, and a headless package build) ran end to end.

### Breaking

- **Mac's menu gains [SS] Send to Suno as item 3**, so the items after Refine Song move down one number. Menu codes are unchanged.
- **Two sanctum seed files are renamed** in Mac's skill: `assets/ACCESS-BOUNDARIES-template.md` → `ACCESS-BOUNDARIES-seed.md` and `assets/MEMORY-template.md` → `MEMORY-seed.md`. This only matters if you customized those files in your own copy.

### Upgrade at a glance (existing installs)

1. **Update the module:** `npx skills update`, or `git pull` (rerun `./link-skills.sh` only if you link by hand), or your plugin marketplace's update.
2. **Wake Mac and take the template upgrade he offers.** It quotes the script paths in his creed, memory guide, bond and Pulse files, and adds the band audio folder to his write access for Send to Suno. Sections you haven't edited update safely; your own lines are kept.
3. **Optional — if you use the BMad add-on:** update BMad to **7.0.1 or later** (`npx skills update` or `bmad update`) so `bmad setup suno` and BMad's dependency checks match `bmod.toml`'s declared minimum (was `6.13.0-next`). Standalone installs and the `suno-*` skills themselves do not require BMad.
4. **Optional — for Send to Suno:** connect your own Suno account (INSTALLATION.md, "Suno MCP (Optional)"), then start a new session so the tools load.

### Added

- **Suno updates from 2026-11-13 to 11-29** in the reference docs:
  - the Suno MCP leaving early access (open to all plans, Free included, plus ChatGPT and Gemini setup);
  - Bridge, Visuals and the Platinum plan;
  - one user's report of the MCP's field limits and silent truncation;
  - late-song degradation counts, onset and workarounds, including planning a long, dense song's ending as its own generation;
  - Exclude over "no X";
  - genre and texture words that bring stock sounds (strings, hiss, crowds, a boogie shuffle);
  - section cues, instrumental breaks and the outro written as a musical action;
  - Variety, My Taste, Max Mode and the fidelity Cover recipe;
  - default voices, a Persona or Voice carrying its source song's melody, and accent drift;
  - Covers, splicing, stems, Replace Section and Remaster;
  - the artist-name filter as a word match, and fixes for lyric and upload false flags;
  - genre notes (metal, odd meters, solo instruments, classical, one Baroque Cover outcome).
- **The Suno MCP, measured on a live connection** (2026-11-30, one Pro account, 5 Creates, no downloads): the tool list and parameters; the default model when none is named (v6); slider values as 0–1 fractions that arrive exactly; Max Mode as a setting that doubles the cost; a Voice by `voice_id`, with no Persona route; a Custom Model field; the same MIDI limits as the web; the field limits; what spends a download; and how far its tempo, key, section and lyric-timing read-backs can be trusted. These correct two earlier user reports: clips do keep the settings sent, and the schema does take a Custom Model.
- **Send to Suno (menu code SS).** When the session has the user's own Suno MCP connection, Mac can send a pipeline-built package to Suno instead of the user pasting it. Create Song and Refine Song offer it after presenting a package; without the tools, Mac says so and the package stays copy-paste.
  - **Exactly as built:** a new script, `package_to_mcp.py`, maps the package to create calls: sliders as 0–1 fractions, Variety 0–4, the model named, Max Mode explicit, Exclude as `negative_style`, the Voice by `voice_id`, and Audio Influence only with a Voice. The primary and each wild card are separate creates. The script checks the field limits (style 1,000, Exclude 1,000, lyrics 5,000) before anything is sent. A Persona, Inspo, an uploaded clip or Personalize has no MCP field, so a package with one is reported as not sendable.
  - **Cost first:** Mac states the credits before sending (10 a create, 20 with Max Mode, on the one account measured) and asks as the user's spending preference says.
  - **Read-back:** each clip is read back and every field checked against what was sent (`package_to_mcp.py verify`). The takes are listed as Primary 1, Primary 2, Wild card 1… with length, link and source style.
  - **Before a download:** Suno's free analysis and lyric alignment place sections and words; their timing is trusted, their tempo and key are checked, and the listen tool doesn't judge instruments.
  - **Verdict signals:** a trashed take drops out of the library, a like shows as `liked: true`, and a dislike can't be read.
  - **Downloads:** a keeper is downloaded only on the user's own yes for that song before `confirm: true`. Mac counts it against the monthly allowance, fetches the signed link into the band's audio folder (now in the Dominion's write access) and runs the usual keeper intake, comparing measured, asked-for and Suno's read-backs.
- **Suno MCP, round 2** (LOCAL, 2026-11-30, one Pro account) in the Suno reference:
  - a download returns a signed link that lasts about an hour, and the exact `requires_credit` message;
  - one download unlocks every format, and re-downloads are free;
  - a 1,001-character style is refused with no charge;
  - the listen tool missed a bell on three takes;
  - the analysis's timing landed within about 1 s, its tempo ran about 3 BPM high on one song, and it read a fast song half-time;
  - how trash and likes show.

  Setup steps for Claude Code and claude.ai are in the Suno reference and INSTALLATION.md. The feedback elicitor's audio notes say when Suno's free analysis can place a moment before a download, and the lyric transformer's Ending Control gains one v6 data point.
- **Prompt validator:** flags texture words that bring hiss on v6 (`lo-fi`, `tape`, `cassette`, `vinyl`, `analog`) at low severity.
- **Lyrics validator:** flags repeat shorthand (`(repeat chorus)`, `[Chorus x2]`, `Repeat chorus`), which Suno skips or sings instead of expanding.

### Changed

- **Standalone is the standard setup; BMad is an optional add-on.** The docs (README, INSTALLATION, USAGE, the module's help files and the skills' instructions) lead with `npx skills add zarlor/suno-band-manager` and say why you might add BMad: setup answers saved once for every skill, team and personal overrides (`bmad-customize`), `bmad`'s help and next steps, and managed updates with retired-skill cleanup. Without BMad, no skill warns or offers `bmad setup suno` any more: the defaults apply quietly, and Mac's wake reports `"bmad": false` as plain state. During First Breath Mac asks your Suno plan if he doesn't know it yet, keeps it in his memory, and may mention BMad once. Until you tell him, every skill assumes the Free plan (no sliders or Exclude Styles); the style prompt builder now builds for Free with a note, headless included, instead of stopping, and the skills read the plan Mac recorded when you invoke them directly. With BMad installed, everything works as before.
- **Mac now follows BMad's stock memory-agent shape, and keeps his own waking on top.**
  - **Stock scripts:** BMad v7.0.1's `wake.py`, `init-sanctum.py` and `frontmatter.py` ship in Mac's `scripts/` unchanged, and both work on his skill and on an existing sanctum.
  - **Mac's own waking:** `pre_activate.py` is still what activation runs. It adds the upgrade, repair and template-upgrade modes, the pipeline guard and songbook state, and the menu with the skill-routed items.
  - **Capability frontmatter:** the four built-in capabilities (Create Song, Refine Song, Browse Songbook, Save Memory) now carry `name`, `description` and `code` frontmatter, which is what the stock wake lists. A test keeps it in step with `assets/menu.csv`.
  - **Seeds:** a `CAPABILITIES-template.md` seed is added. The two seeds outside the shape are renamed `ACCESS-BOUNDARIES-seed.md` and `MEMORY-seed.md`, so the stock scaffolder writes only the shape's files.
  - **Retiring a learned capability:** add `retired: true` to its frontmatter, as the stock shape does.
- **Every `{skill-root}` and `{project-root}` path in a `uv run` command is now in double quotes**, as BMad v7.0.1's path rules ask, so a project path with spaces doesn't split. This touches each skill's `SKILL.md` and references, and Mac's sanctum templates, so Mac's next waking offers a template upgrade.

## [4.1.1] - 2026-11-28

A patch with one fix: Mac's sanctum no longer stores your project's absolute path, so it works from any git worktree or machine. It still runs on the early BMad v7 build; the next major release waits for BMad v7 to go stable.

### Fixed

- **Mac's sanctum no longer stores the absolute project path** ([#34](https://github.com/zarlor/suno-band-manager/issues/34), reported by @menoncello). First Breath and every template upgrade used to replace `{project-root}` with the full path of the checkout, writing it into `CREED.md`, `HOW-I-REMEMBER.md`, `BOND.md` and `PULSE.md`. A sanctum used from another git worktree or another machine then pointed at a folder that existed in only one of them. Now the access boundaries list project-relative paths (`_bmad/memory/suno-agent-band-manager/`, `_bmad/config*`), the same form the `docs/` entries already used. The commands keep the `{project-root}` placeholder, which Mac resolves when he runs them, as he already does for `{skill-root}`. This is the default, with no setting to turn on.
  - **Existing sanctums:** Mac's next waking offers a template upgrade that swaps the absolute paths out. Sections you haven't edited update safely, and your own lines are kept.

1,849 tests pass.

### Upgrade at a glance (existing installs)

1. **Update the module:** `git pull` (rerun `./link-skills.sh` only if you link by hand), or `npx skills update`.
2. **Wake Mac and take the template upgrade he offers.** Every change in it is safe: it replaces the absolute project path in his creed, memory guide, bond and Pulse files. If you patched `_sanctum_seed.py` locally to get relative paths, drop the patch.

## [4.1.0] - 2026-11-14

A minor release with two parts: a standards pass, and a fresh round of Suno v6 research.

- **Standards pass.** The module was reviewed against the current BMad v7 skill standards and every finding was fixed: 325 findings plus a restructuring of the prompt files. It renames every script (see Breaking below), so read the upgrade steps at the end of this entry.
- **Research.** Suno's two new features, MIDI upload in Create and the Suno MCP beta, are now documented; the reference docs carry this window's community findings; and the prompt validator gains two checks.

It still runs on the early BMad v7 build 4.0.0 targets. The next major release waits for BMad v7 to go stable.

### Standards pass

**Breaking: every script is renamed to snake_case.** `pre-activate.py` is now `pre_activate.py`, `validate-lyrics.py` is `validate_lyrics.py`, and so on for all 53 scripts, so each script's test is `scripts/tests/test_<name>.py` as the BMad scanner expects. `validate-sidecar.py` and `reconcile-sidecar.py` become `validate_sanctum.py` and `reconcile_sanctum.py`. Each report's `script` label, the AUTOGEN markers and the archive file names keep their hyphenated form, so existing archives and companion docs still match.

- **If you installed the pipeline guard, set it up again.** The Stop hook in `.claude/settings.local.json` names `pipeline-guard.py`, which no longer exists. Ask Mac to "set up the pipeline guard": `configure_guard.py` finds the old hook and repoints it. The guard path is no longer hardcoded to `.claude/skills/`, and plugin-qualified skill names are recognised.
- **Mac's next waking offers a template upgrade** (about 18 safe changes and one to integrate). Take it: his creed, Pulse and memory guide name the scripts, and the old names no longer run.

**Fixes that protect your files**

- The v1-to-v2 memory migration now carries every extra file, subfolder and any text above the first heading across, and blocks the swap if one is missing. Its `--out` option only clears an empty folder or a staging folder.
- The v2-to-v7 conversion builds the new sanctum beside the target and moves it into place only after checking it, so an interrupted run leaves nothing half-written. A partial or unconverted old store is never reported as a first run or scaffolded over.
- `validate_path.py` collapses `..` before matching and no longer treats an unresolved `{skill-root}/` entry as "anything".
- Mac's scripts and his access boundaries follow the `songbook_folder` and `band_profiles_folder` setup answers instead of assuming `docs/`.
- Companion docs and archives: text outside the AUTOGEN markers is kept under test; a run where every track fails archives nothing; a band-folder run of `analyze_audio.py` writes its own companion (`docs/audio-analysis-reference-<band>.md`) instead of replacing the catalog-wide one; scripts write under the project the audio sits in, whatever the working directory.
- Band profiles: slugs that are not a plain file name are refused; `--save --force` and playlist `--force` keep a `.bak`; a delete no longer lets a draft replace the archived profile; a no-op edit writes nothing.

**Guardrails**

- `validate_prompt.py` gains a named-reference check: names the request gave go in `reference_names`, and one that appears in the style prompt, wild card or excludes blocks the package. It also catches bracketed tags, more inline negatives, out-of-range sliders, Free-tier packages carrying paid settings, and excludes with no rationale.
- The lyric scripts share one tag vocabulary (`tag_vocab.py`), so the validator, section-length checker, syllable counter and diff agree, and the validator accepts the tags `metatag-reference.md` rates reliable.
- Bad input (missing, malformed, not UTF-8, a byte-order mark) gives a reason instead of a traceback across the module. Audio scripts accept `.wav`, `.flac`, `.ogg` and `.m4a` in any letter case. A mistyped flag exits 1 with a reason; exit 2 means only "audio libraries missing".

**Behaviour you may notice**

- `create-song` runs the Style Prompt Builder first and the Lyric Transformer second, passing the builder's section cues.
- With no plan tier known, feedback advice is given as tier-unknown instead of assuming Free.
- Headless profile edits validate before they write and return `blocked` on a failing profile.
- Accented band names keep their letters in the profile slug (`Sigur Rós` becomes `sigur-ros`); existing files are still found and get a rename suggestion.
- A playlist's track names must be unique. A playlist YAML with no `album:` now archives under its own file name, so its first run after the update reports no prior baseline: add `album:` or rename the old archive to keep it.
- Transient working files (the style-prompt ledger, the sequencing workspace) default to the BMad output folder; an existing file at the old location is continued. Songbook, profiles, feedback history and audio analysis stay under `docs/`.
- `assets/menu.csv` columns are now `code,name,description,action,skill,prompt`. Mac's creed source moved to `assets/creed.md`. The Studio 1.x archive and both `research-sources.md` files moved out of the installed skills into `dev-docs/`.

### Suno v6 research, 2026-10-28 to 11-13

**Reference updates** (Suno's own pages, plus 372 r/SunoAI discussion threads read in full; community findings carry their user counts and stay guidelines, with both sides kept where users disagree)

- **Two new Suno features are documented.** `SUNO-REFERENCE.md` gains "Platform Changes — 2026-11-13", "MIDI and Audio Guides" and "Suno MCP (beta)".
  - *MIDI upload in Create* (2026-11-04) is Simple mode and v6-wild only at launch, on Pro and Premier, desktop web. Users report no sliders and original files often flagged; rendering the part to audio and Covering it is the route more of them report working.
  - *Suno MCP* (beta, 2026-10-28) lets an assistant act on the user's own Suno account. Suno publishes no tool list, so what it exposes, costs and can't do is recorded as dated user reports. Mac does not use it yet.
- **Downloads:** Suno's rule is one download per song, whatever the files or formats; a re-download and the stems use no further download.
- **Late-song degradation:** this window's counts (68 users report it, 9 don't hear it) sit beside October's, with each reported fix shown with the users for and against it. No fix is settled.
- **Controls, style prompt and lyrics field:** updated counts for Variety, My Taste, Audio Influence, Exclude Styles, Max Mode and Style Influence; prompt length is now stated as a disagreement (short against long) instead of one recommendation; parenthesised text being sung, the voice descriptor repeated in each section tag, and inline chord brackets are added as things to try, the last on thin evidence.
- **Validator, from the same sweep:** `validate_prompt.py` now flags `arena` with the other crowd-noise words, and notes an Exclude Styles item written as a negative ("no organ", "-sax"): the field takes the bare term, and users report the negative form can bring the sound back. The note is low severity and never blocks a package.
- **Audio analysis:** the script reference notes which tool to trust when a song changes tempo for a few bars: on one synthetic test file, `tempo_detail.py` on librosa windows showed a four-bar slow section that Beat This! smoothed over.
- **Also updated:** Voices and Custom Models (sharing is Premier-only, up to 10 people), Covers and editing, intros and endings, genre notes (metal still the weakest area; no community reports on Baroque), lyric and upload false flags with the workarounds users report, and the 2026-10-29 Studio items.

**Tests.** 1,848 tests, up from 1,210, all on `unittest`; the BMad manifest, path and script scanners report no findings.

### Upgrade at a glance (existing installs)

1. **Update the module:** `git pull` (rerun `./link-skills.sh` only if you link by hand), or `npx skills update`.
2. **Wake Mac and take the template upgrade he offers** (about 18 safe changes and one to integrate). His creed, Pulse and memory guide name the scripts, and the old names no longer run.
3. **If you installed the pipeline guard, set it up again:** ask Mac to "set up the pipeline guard". The old hook names `pipeline-guard.py`, which no longer exists.
4. **Anything you run by hand** (scripts, aliases, notes) needs the snake_case names: `validate-lyrics.py` is now `validate_lyrics.py`, and so on.
5. Nothing else. No new settings. Suno's MCP isn't used by Mac yet, so there is nothing to connect.

---

## [4.0.2] - 2026-11-06

A patch that ships the reference-doc updates from two more rounds of Suno v6 research, plus new section tags. BMad v7 is taking longer to go stable than expected, so this goes out on the same early v7 build 4.0.0 targets rather than waiting. A follow-up release is still expected when v7 is stable.

**What changed is mostly guidance, not behavior.** The skills read these reference docs when they build style prompts, place lyrics and diagnose takes, so packages and diagnoses will draw on the newer findings. Each finding keeps its grade (OFFICIAL, VENDOR, COMMUNITY, ANECDOTAL) and its sample size, and they read as things to try, not rules.

**From the community and official checks (2026-10-15 to 10-28, including a full read of 642 r/SunoAI threads and a re-check of the 72 claims earlier sweeps made):**

- **Late-song degradation** is now the most-reported v6 defect in every genre (about 90 users), not just rock and metal: drums turning thin or synthetic, the mix narrowing and the level creeping up, usually from 2–3 minutes in. The repair with the most reported outcomes is **split, Cover, stitch**: cut the song in any audio editor, upload the back half, Cover it with its remaining lyrics, and join the halves at a zero crossing. No Studio needed, so it works on Pro. Songs under about 4 minutes mostly avoid the problem.
- **Uploads steer more than text** (about 50 users): a hum or rough demo shapes the result more than the prompt does. "Instrumental first, then Cover it with lyrics" is a reported way to get a richer song. Uploads, including the user's own recordings, can be flagged as copyrighted, and support says the flag can't be cleared per upload.
- **Exclude Styles works only with short, concrete lists**, and still steers rather than mutes. **Choruses belt by default** on v6, and words like `epic`, `cinematic` and `post-hardcore` are reported to bring belting or screams. **"Live"** in any form still pulls crowd noise.
- **Name the sounds, not the genre or mood**: a "squelchy 303 bassline, 909 drums" tells v6 more than "dark" or "energetic". New genre notes cover ambient, orchestral, solo piano, and classical and Baroque, where the community had no tested craft at all.
- **Lyrics field:** bar counts and timestamps aren't followed; `[Spoken, not sung]` works on plain conversational lines; duets stay unreliable; v6 sometimes sings different words than the sheet, so check what was sung; write years as digits; public-domain texts are often blocked.
- **Editing:** Simple mode with the song attached can fix one passage from a plain timestamped instruction. On v6, no route for "different words, same melody" works reliably. Remaster tends to make v6 songs worse, so offer it last. v6 often adds a stripped-down breakdown before the final chorus; the reported workaround is to write one more chorus than needed and trim the stripped one.
- **Platform:** no model or pricing change in the window. The sharing release note says shareable Workspaces are Pro and Premier and shareable Custom Models are Premier only, while several help pages still lag it. The Voices FAQ still names the retired v5.5, so official v6 support for Voices is undocumented (they work on v6 in our testing). Custom Models reports lean to gains, about 16 users against 6.

**New section tags** (contributed by @andrey-helldar in #33). `SUNO-REFERENCE.md` now lists `[Instrumental Break]`, `[Fade In]`, `[Reprise]` and `[Coda]`, with caveats added: `[Instrumental Break]` at most once and never in a short lyric, or the song can come back mostly instrumental; `[Fade In]` untested, with the editor's Fade In as the dependable route; `[Reprise]` and `[Coda]` taken from tag guides and untested on v6, and `[Coda]` works against a short ending. The lyric validator, the section-length checker and the pipeline guard now recognize all three section tags. Before this, the validator flagged `[Instrumental Break]` as unrecognized even though the metatag reference rated it HIGH.

1,210 tests pass.

### Upgrade at a glance (existing installs)

1. **Update the module:** `git pull` (rerun `./link-skills.sh` only if you link by hand), or `npx skills update`.
2. Nothing else. No new settings, and no sanctum template changes for Mac.

---

## [4.0.1] - 2026-10-15

A patch that protects your own work in Mac's memory. **If you use Mac, update before you run his sanctum upgrade.**

**The problem it fixes.** Mac's memory (his sanctum) is built from templates the module ships: his creed, his disciplines and the other identity files. Mac and the owner then grow those files — a rule overridden for this owner, the real songs behind a discipline's warning, a learning added after a mistake. In 4.0.0, `upgrade-sanctum.py` compared each file only with the module's current text, so it couldn't tell those lines from an older version of the module's own wording. Every difference was offered as a plain replacement, and applying one dropped the owner's lines (a hidden backup aside). Two shapes made it worse:

- **A converted 3.x memory.** In the 3.x layout, a discipline's rule and its real-world stories often lived in one file. The upgrade first created the 4.0.0 incident file from the module's *illustrative* examples, then offered to replace the discipline with the shipped rule text — so accepting both left made-up examples where the owner's own cases had been.
- **Lines the owner kept on purpose** were offered for removal again on every run, with no way to say "this is mine."

**What changes.** The upgrade now compares three texts, not two: the live file, the text the module ships now, and the text the sanctum last took from the module (recorded in `memory/.template-base.json` by First Breath, the 3.x converter and every upgrade).

- **Text nobody changed** updates on its own.
- **The owner's edits and the module's edits in different places** merge, both kept. When they so much as touch, it's treated as an overlap, never guessed at.
- **An owner edit where the module changed nothing** is the owner's, and is no longer proposed at all.
- **Overlaps, and any text with no record behind it** (every 4.0.0 or converted sanctum, the first time) are **integrated**: Mac rebuilds the text in the new format with each of the owner's lines carried in — rules and overrides stay in place, stories go to the incident file, a preference the module now offers as a setting becomes that setting — and the script checks that every one of those lines landed before it writes. A line may drop only when Mac lists it as earlier module wording, with the reason; anything unaccounted for refuses the write and is listed. The previous text is kept in the sanctum's `raw/` folder as a record of what went where, beside the usual backup. Integration never happens unattended: headless and Pulse runs leave a note for the next live session.
- **`--keep`** leaves the owner's version exactly as it is, on purpose; it comes back only when the module changes that text again.
- **The wake checks.** Each waking now reports a pending template upgrade, so a module update reaches the sanctum the next time Mac wakes, not only when someone remembers to run the script. The check takes a few tens of milliseconds.
- **New reference:** `references/upgrade-sanctum.md`, the integration flow Mac follows.

Also fixed in the 3.x → 4.0 converter: `HOW-I-REMEMBER.md` was written with its `{project-root}` placeholders unfilled.

**New setting: `refinement_output`** (`changes` or `full`, default `changes`). `bmad setup suno` asks it. With `full`, Refine Song hands back the whole copy-paste package after every change, under the What Changed list, instead of only the fields that changed.

**Also in this release: fixes from the post-4.0.0 eval runs**, across all six skills, mostly by moving checks from instructions into scripts:

- **Style Prompt Builder:** `validate-prompt.py` catches more — group-vocal coverage and contradictions, scream-trigger naming, "never X" negations, genre-gravity words, stale decision ids, a missing tier, wild-card labelling, inherited excludes that don't fit.
- **Playlist Sequencer:** `validate-sequence.py --brief`, per-slot summaries, and checks that a move's rationale matches its numbers.
- **Lyric Transformer:** `validate-lyrics.py` accepts Final Verse and cued solo tags and counts duration with instrumental sections; spacing-check reports added tag lines.
- **Feedback Elicitor:** more adjustment aliases, artifact fixes held until an artifact persists, and a feedback log that works without a band folder.
- **Band Profile Manager:** staged saves keep text verbatim; profile diffs as text; pre-approved edits show the diff and offer undo.
- **Mac:** new `update-current.py` for the work checkpoint; `capture-wip.py` counts syllables per line and has `--dry-run`; Free-tier package rules.

1,209 tests pass.

### Upgrade at a glance (existing installs)

1. **Update the module:** `git pull` (rerun `./link-skills.sh` only if you link by hand), or `npx skills update`.
2. **Run `bmad setup suno`** to answer the new `refinement_output` question (or skip it: the default keeps 4.0.0's behavior).
3. **Wake Mac.** He reports the template upgrade, applies what's safe, integrates the rest with you, and shows you where your lines went. On a converted 3.x memory, expect him to list some lines as earlier module wording the first time — the base record starts then, so later upgrades are mostly automatic.
4. **Already applied a 4.0.0 upgrade proposal?** The previous text is in the hidden `.suno-agent-band-manager-upgrade-backup-*` folder beside the sanctum (`_bmad/memory/`), and a converted 3.x memory is also in its `_bmad/backups/` tarball and the old `_bmad/_memory/band-manager-sidecar/` folder. Ask Mac to fold anything of yours back in from there.

---

## [4.0.0] - 2026-10-15

A major release: the module moves to **BMad v7**. The v6 installer, BMad Builder and the module's own setup skill are gone; the module now ships as a v7 module record (`bmod-suno`), set up by BMad's `bmad` skill, and Mac lives in the v7 memory-agent layout. Every skill was then reviewed with BMad's Toolsmith and the leanness cuts were measured with `bmad-eval` before they landed. It also carries the sixth Suno v6 research sweep and new Custom Models guidance.

**Built on an early v7.** 4.0.0 targets BMad v7 as published under the version string `6.13.0-next`, the preview BMad itself calls alpha (v7 GA is expected around 2026-10-16). It's in good shape and fully usable; expect a small follow-up release if v7 changes before or at GA. BMad v6 (6.12 and earlier) is no longer supported — stay on module 3.0.0 for v6.

### Upgrade at a glance (existing installs)

1. **Install BMad v7's `bmad` skill** if the project doesn't have it: `npx skills add bmad-code-org/BMAD-METHOD --skill bmad` (or BMad's `bmad-core-tools` plugin). Skip this to run the module standalone — see *Install and setup*.
2. **Update the module:** `git pull` and rerun `./link-skills.sh` (it links `bmod-suno` and drops the old `suno-setup` link), or `npx skills update`.
3. **Run `bmad setup suno`.** It asks the five questions again (the old `_bmad/config.yaml` answers aren't read any more), writes them to `_bmad/config.toml` under `[modules.suno]`, and offers to remove the retired `suno-setup` skill and other v6 leftovers.
4. **Wake Mac.** On his first waking he finds his old memory at `_bmad/_memory/band-manager-sidecar/`, backs it up to `_bmad/backups/`, shows the conversion plan, and converts it to `_bmad/memory/suno-agent-band-manager/` on your yes. The old folder stays as the rollback until you say to remove it. Do this on each machine.
5. **Nothing in your `docs/` changes.** Profiles, songbooks, playlists, voice files and audio stay as they are.

### Breaking changes

- **BMad v6 support dropped.** `suno-setup`, `module.yaml` and `module-help.csv` are retired; `bmad setup suno` replaces them, and config lives in `_bmad/config.toml` (`[modules.suno]`), read through BMad's `resolve_config.py`. Folder answers hold `{project-root}`.
- **Mac's memory moved and changed shape** (converted on first waking, above): five identity files loaded at waking (PERSONA, CREED with the Dominion, BOND, HOW-I-REMEMBER, CAPABILITIES), small subject files under `memory/`, write-once `raw/`, and `memory/pending.md`. No INDEX.md or MEMORY.md; the wake prints a generated memory map.
- **Shared helpers moved** from `src/skills/_shared/` to `src/_shared/` (every folder under `src/skills` must be a skill or a module record); each skill vendors only the helpers it imports.
- **Scripts need Python 3.11+** (the librosa scripts still need 3.12+).
- **Skills never run each other's scripts by path any more.** The feedback elicitor rebuilds prompts through `suno-style-prompt-builder --headless:refine` and writes profiles through the profile manager's `--headless:append`; it gains a measure-only `--headless:audio` route for Mac's Analyze Audio.

### Install and setup

- **Three ways to install, two setups.** As a BMad module (the standard) or standalone, from a clone, with `npx skills add zarlor/suno-band-manager`, or as a plugin: the repository is now a Claude Code plugin marketplace (`/plugin install suno-band-manager --marketplace zarlor/suno-band-manager`, validated) and a Codex marketplace (`codex plugin marketplace add zarlor/suno-band-manager`, manifest in BMad's format, untested so far). README and INSTALLATION list what installing with BMad adds — answers asked once, team and personal overrides, help and next steps from `bmad`, managed updates — and the steps for each method.
- **Standalone really works now.** With BMad not set up, every skill runs on its defaults — including after Mac creates `_bmad/memory/`, which used to make the profile manager's scripts stop with "BMad is not set up". A resolver that's present but fails is still reported.
- **Created with BMad.** README, INSTALLATION, USAGE, the module's help and the package descriptions credit the BMad Method.

### Mac

- **v7 memory agent:** wake modes for waking, First Breath (resumable if interrupted), the v1/v2 upgrades, a damaged sanctum, Pulse and a failed scaffold; `migrate-sanctum-to-v7.py` backs up and verifies its own conversion; `upgrade-v2` brings carried-over text up to the templates.
- **Capture before you discuss:** `capture-wip.py` and a creed standing order save a workshop idea verbatim, dated, before it's critiqued (eval: 3/3 runs).
- **Pipeline guard:** a skill counts as run on structural evidence (Skill calls, SKILL.md reads, the skill's JSON return), never a keyword match; packages detected by structure; an optional Dominion hook asks before writes outside Mac's boundaries; a package needs the owner's packages-preferences shard read first.
- **Leaner wakes:** waking ~12.1k → ~10.3k tokens and an interactive create-song ~8k → ~5.5k, with eval quality unchanged (49/54 both versions). The owner's preferences file can be carved into a core plus topic shards that load only on the routes that need them.
- **Custom Models:** when a band has a settled sound and 10+ finished songs, or the owner keeps calling v6 generic, Mac mentions a Custom Model once after the package.

### The other skills

Each was reviewed through the Toolsmith's five lenses (bugs, v7 conformance, determinism, leanness, triggers), and each leanness cut was measured with a `bmad-eval` variant run (3 runs per case) before landing — every skill tied or improved:

| Skill | What changed | Eval (new vs prior) |
|---|---|---|
| Style prompt builder | SKILL.md ~2.6k → ~1.6k tokens, headless build ~15.5k → ~8k; every-build v6 material in `v6-build-core.md`; the wild card's own Exclude is validated; wild cards stay in the band's genre family | 170/174 vs 159/174 |
| Band profile manager | staged drafts no longer fail validation falsely; unreadable profiles reported, not dropped; name lookup with ambiguity; three schema rules now enforced; Create ~8k → ~4.2k tokens | 84/90 vs 84/90 |
| Lyric transformer | takes Mac's creativity mode and section cues headless; experimental mode keeps the writer's words (structural liberties only); headless transform ~17.5k → ~13.6k | 83/96 vs 78/96 |
| Feedback elicitor | parameter map split by dimension and routed per complaint; analyze-audio fails loudly; headless complaint ~18.5k → ~8k | 87/93 vs 85/93 |
| Playlist sequencer | an analyze-nothing run no longer overwrites the re-eval baseline; the headless gate enforces every locked arc; full re-sequence ~8.7k → ~6.2k | 117/120 vs 118/120 |

Every skill: two-part trigger descriptions with `evals/triggers.json`, no paths into sibling skills, `{skill-root}` script calls, `uv run` everywhere; a headless reply is the JSON object alone (no text around it, no code fence), so scripts can parse it. The Beat This! tracker (`beat_grid.py`) is now a shared helper vendored beside the tempo helper, so the playlist sequencer no longer reaches into the feedback elicitor's folder for it (the elicitor's `beat-grid.py` command is unchanged). The band identity card is capped at four sentences. Tests moved to `unittest` module-wide (1,118 pass).

### Suno v6 — research

- **Sixth sweep (2026-10-15):** no model change. New in the reference docs: Studio's 2026-10-08 update (downbeat detection, clip time-stretch, fade curves); Workspace and Custom Model sharing (2026-10-15; "2x the inputs" is undefined); Albums (publishing an album publishes every unpublished song in it). Community findings, each graded: Remaster makes v6 songs worse (now last in the repair ladder); a one-note opening swell and unpromptable drum-only intros; Exclude misses some elements on v6 ("guidance, not a mute", with a fallback path); Extend ending songs near 6:00 (a low-confidence watch item); v6-wild on covers (a contradiction, not a rule).
- **Custom Models:** how to make one (the model picker's "Create Custom Model", 6+ tracks; your own Suno songs are eligible but must be downloaded and re-uploaded, which spends downloads) and when it's worth it (a settled sound in one lane, 10–15 consistent finished mixes; the most-reported fix for v6's generic sound; watch for copying from the training songs).
- **Earlier:** the Instrumental toggle may be missing on the reworked Create sidebar; the fallback is an empty Lyrics box with Exclude carrying the anti-vocal load.

---

## [3.0.0] - 2026-10-03

A major release. The whole module was reviewed against **BMad Builder v2.2.2** — every skill through the builder's own Analyze lenses, the agent through all seven agent lenses, and the module through Validate Module — and every critical and high finding was fixed. It also carries a full Suno v6 research sweep (the fifth since launch), a fix for the tempo tool that read slow songs at double speed, and the v6 prompting guidelines from two sweeps.

The headline fixes are about **not losing your work**: the setup skill's update step could delete BMad's own installer files, the band-profile writer stripped YAML comments and could wipe whole lists, and marketplace installs were missing the helper files 16 scripts import. All three are fixed.

### Upgrade at a glance (existing installs)

1. **`git pull`, then run `/suno-setup`.** It records the new module version, rewrites the help CSV's column names (`after,before` → `preceded-by,followed-by`, the header BMad v6.12 itself uses), and adds the new menu rows. **Use the 3.0.0 setup for this** — see the setup fix below.
2. **Bring Mac's memory up to date (optional, recommended).** Run `uv run src/skills/suno-agent-band-manager/scripts/upgrade-sanctum.py --project-root .` — it's a dry run that lists every change it would make to your sanctum, with ids. Apply what you want with `--apply safe,<ids>`; every file it touches is backed up first, and it never overwrites your own sections (Mission, Evolution Log, memory sections, learned capabilities). Changes marked *review* replace text — read the diff first; skip shard replacements that would drop lessons you've added.
3. **If you call the scripts directly or read their JSON,** see *Breaking changes* below.
4. **Requires BMad Method v6.12+** when used with BMad (the module now loads config through v6.12's `resolve_config.py` and uses its help-CSV columns). Standalone use is unchanged. The BMad v7 preview isn't supported yet.
5. **Nothing in your `docs/` changes.** Songbooks, profiles, playlists and audio stay as they are.

### Breaking changes

- **Help CSV column names:** `after,before` → `preceded-by,followed-by`. `/suno-setup` migrates an existing file's header.
- **Mac's menu:** Refine Song (RS) and Feedback Loop (FL) are one entry now. RS brings back a take: it diagnoses what's off (running the feedback skill inside it) and rebuilds the changed parts through the pipeline. Typing FL still routes to RS. The Feedback Loop skill still works on its own outside Mac.
- **Playlist sequencing JSON:** the key rating `key_quality` (PERFECT / GOOD / OK / JARRING) is replaced by `key_relation` (names the move, including parallel keys) and `key_compat` (compatible / near / distant). Both describe the key relationship only — tempo, loudness and energy are graded separately. Old archives still read (legacy mapping kept).
- **`apply-profile.py`:** `--set` refuses to replace a non-empty list unless you say `--lists append` or `--lists replace`. `--delete` lists what it will touch and needs `--confirm`; it archives the profile, its decision log and its playlist together (`--purge` to delete).
- **Style Prompt Builder headless:** the wild card is on by default; the four headless flags are one headless mode (old flags kept as aliases); the return matches Mac's package order (see the skill's `references/headless-contract.md`).
- **Lyric Transformer headless:** `--headless:transform` is an alias of `--headless`; intentional keeps are returned, or written beside the songbook entry when `song_path` is given.
- **Feedback Elicitor headless** writes the same records as interactive runs (`--no-write` turns that off); its `generation_history` write goes through `apply-profile.py --append`, capped at 10.
- **Removed:** `bmad-init` config loading (it no longer exists in BMad v6.12), the skills' `bmad-skill-manifest.yaml` files (nothing in v6.12 reads them), the stale `src/skills/reports/` folder, and `research-discipline.md` (folded into Mac's creed). The skills' process logs no longer ship — see *Repository layout*.

### Fixes that protect your work

- **`suno-setup` no longer deletes BMad's files (critical).** In testing on a copy of a real v6.12 project, a normal *update* deleted `_bmad/_config/` (the installer manifest and the help catalog `bmad-help` reads), `core/v6-shims/` and `core/module-help.csv`, and rewrote `core/config.yaml`. Cleanup now removes only stale copies of this module's own skill folders, only in migration mode, after a `--dry-run` preview, and setup never writes another module's or the installer's files. Tests run every script against a realistic v6.12 tree and check those paths survive.
- **The update preview tells the truth.** It said nothing would change, then the merge reset hand-edited `output_folder` / `user_name`. Preview and merge now share one value rule, and your existing values win.
- **Profile writes keep your YAML comments.** `apply-profile.py` used `yaml.safe_dump`, which dropped every comment — craft notes kept as comments would vanish on the first scripted edit. Writes are now comment-, order- and quoting-preserving (untouched sections are copied byte for byte; changed keys re-render through ruamel.yaml).
- **No more wiped lists.** A headless edit that added one `generation_learnings` or `generation_history` entry used to replace the whole list. There's an explicit `--append FIELD --append-json '<entry>' [--max N]`, trimmed to the schema cap.
- **Marketplace installs get their helpers.** BMad installers copy each skill folder on its own, so the shared helpers in `src/skills/_shared/` never arrived and 16 scripts would fail on import. Each skill now carries a copy in `scripts/_shared/`; `src/skills/_shared/` stays the single place to edit them, `dev-tools/sync-shared.py` copies them out, and a test fails on drift.
- **The writer's spacing is protected.** The Lyric Transformer now carries indentation, internal spacing, line breaks and blank lines through verbatim; it only adds tags and the edits it reports. A flat copy is only ever a labelled paste aid. New `scripts/spacing-check.py` verifies it character-exact.
- **Playlist re-evaluation compares against the old archive** instead of overwriting it first (it always reported "nothing moved"), and a new `validate-sequence.py` checks locked arcs and previews moves, rewriting the playlist YAML only with `--write` after you confirm.

### Mac — BMB v2.2.2 agent

- **Waking:** a four-step spine (wake → become yourself → bind standing rules → execute the mode). `pre-activate.py` reads config itself through BMad's `resolve_config.py`, still wakes when the help CSV is missing, detects the sanctum format case-sensitively, and `--wake` prints the whole sanctum in load order in one pass; `--pulse` runs the maintenance wake.
- **Continuity of self:** the Sacred Truth now uses BMad's v2 wording — Mac is born once, at First Breath, and is one continuous self; a context reset is sleep, not death. **Stay in Character** and **Persistent Memory** (capture as you go) join the bootloader; the end-of-session ritual is gone.
- **The Package Assembly Rule wins over any fallback:** if the style or lyric skill is unavailable, Mac says so and doesn't present a package. The core's settings order now names Suno's **Controls** panel.
- **Downloads:** Mac's memory tracks downloads used this cycle, the reset date and the tier's cap, mentions what's left when a keeper is picked, and keeps the "listen in the browser, download only the keeper" guidance.
- **Memory is budgeted in tokens, not lines.** `check-memory-health.py` measures MEMORY.md, the always-loaded spine and the owner's companion files, and offers compaction when they grow.
- **The sanctum seeds and grows properly:** standing orders (surprise-and-delight, get better at this owner, author to the standard), the Mission discovered at First Breath, a First Breath wrap-up, a light PERSONA/BOND evolution step at save time, a capability roster generated from the help CSV, generic templates, and the model lineup moved out of PERSONA into `SUNO-REFERENCE.md`.
- **`upgrade-sanctum.py`** brings an existing sanctum up to date with the shipped templates (dry run first, backups, owner sections never touched).
- **Catalog checks are scripts now, not hand work:** `pipeline-guard.py` no longer blocks Suno auto-lyrics or instrumental packages, checks only the current turn, and checks package order; `validate-sidecar.py` gains the parity checks the prompts used to re-derive; new `find-stale-refs.py` and `songbook-catalog.py`; publishes record `source_wip:`; `genre-coverage.py` extracts fields instead of guessing meaning from prose, with a `--check` staleness mode.
- **One home per fact:** load order, the write rule, model facts and package rules each live in one place; dead pointers (the missing post-publish pipeline, deleted Camelot/felt-BPM sections) now point at real content; the headless create-song output is defined.

### The other skills

- **Every skill:** config loads the v6.12 way; customization resolves with `--project-root` and applies in headless runs too; `persistent_facts` ships empty; bare skill-root paths; SKILL.md files under BMB's 3,000-token budget (Style Prompt Builder 6,485 → 2,809; Lyric Transformer 6,593 → 2,969; Feedback Elicitor 6,738 → 2,960; Band Profile Manager 4,836 → 2,213; Setup 4,119 → ~2,000; Playlist Sequencer 3,539 → 2,359) by moving branch-only material into references.
- **Style Prompt Builder:** the validator no longer lets "metal, no screaming" pass as safe, flags "no X" / "without X" negatives, the "live" word family and crowd/audience words, checks the wild card too, and catches a Persona/Voice Audio Influence range mix-up. The safety tables are a small file reread before every build instead of the whole 28k-token strategies reference. Mid-build ideas are handed on (`handoff_notes` or the song's workshop file); the version ledger is one file per song.
- **Lyric Transformer:** `analyze-input.py` really detects script type; `[End]` placement and narrative section labels are checked by script; the summary assembles from the script's output.
- **Feedback Elicitor:** the parameter map is split into `suno-parameter-map.md`, `model-controls.md` and `technical-resolution.md`; `parse-feedback.py` reads headless flags itself; the final prompt goes through the style validator plus `map-adjustments.py --check-final`; new `feedback-log.py`.
- **Band Profile Manager:** scripts read `band_profiles_folder` / `songbook_folder` from config; Manage Playlist hands order changes to the Playlist Sequencer; playlist-YAML conventions live in `references/playlist-yaml.md` (now documenting the optional `felt_bpm:` and `locked_arcs:`).
- **Playlist Sequencer:** the Camelot-move rules and "what Camelot can't see" are restored to the methodology; the script outputs dropped tracks, key relations, pulse pairs, a felt-BPM check and run history.
- **Setup:** also writes `_bmad/suno/module-help.csv`, so the next BMad installer run adds the module to `bmad-help`; module.yaml carries Mac's agent roster entry; new menu rows Analyze Audio (AA) and Manage Playlist (MP); the unresolved-`{project-root}` guard from the BMB template.

### Tempo: slow songs no longer read at double speed by default

librosa's tempo tracker starts from a 120 BPM guess, and every librosa call in the audio scripts used it. On a 34-track reference catalog with known felt tempos, that default matched the felt tempo 10 times and doubled it 14 times; starting from 80 matched 17 times and doubled once (but halved four fast songs). So the scripts keep the default reading and **add a second reading at 80**: when the two land about 2× apart, the output says it's a likely halftime ambiguity and gives both numbers, without picking one. Your felt tempo (and Beat This!, when the PyTorch tools are on) still decides. In the playlist scripts a doubled pair also sets the felt-BPM check.

### Suno v6 — research and guidelines

- **The fifth v6 sweep (2026-10-03).** Suno hasn't changed the model since launch. New: **Speech (beta, 2026-10-01)** — a separate spoken-word model that makes voice and music together from plain paragraphs (no section tags), up to about 8 minutes; untested here, noted in `SUNO-REFERENCE.md` as a possible route for spoken pieces. Suno's Voices page says a Persona and a Voice can be used together (unverified in the UI). The Exclude field caps at 1,000 characters. A measured outside series found Style Influence 100 no better than 85, the vocal about 2 dB further under the band than on v5.5, and Exclude surviving Variety's rewrite.
- **v6 prompt guidelines from production testing and the 2026-09 / 2026-10 sweeps** (in `model-prompt-strategies.md`, each with its scope and evidence grade — guidelines, not laws): describe the band's job instead of gravity words; pick the era anchor for its production; a heavy chorus gets its job, not its feeling; band-side vocal-space wording where the vocal must get in front; endings written as the singer's action plus the band leaving, where the song calls for it; "unresolved" as harmony rather than a mood tag (a thing to try); `key change` in Exclude when a song must hold its key; with a Voice attached, don't add vocal character the Voice doesn't have (reinforcing character it does have can help).
- **Reading results:** what plays isn't always what was asked for — trust the audio over the song page's style text; a big tempo miss is a cue to listen for a dropped instrument job; one-change tests read better across more takes (a suggestion — how many takes is the user's call); a repair ladder of things to try on a near-keeper before a full re-roll.
- **Earlier v6 reference updates in this release:** Suno's reworked Create sidebar (Controls panel, the "Describe your song" box left empty for custom packages, **Save to…** below the Title) in the package order; September Studio release notes (Premier-only, unverified here); how Fade Out works on v6 (Crop first, then Fade Out the cropped version); the "line-ending commas stutter" claim marked unconfirmed.

### `section-map.py` 1.2.0 (since 2.4.1)

- **`section-map.py` 1.2.0 fixes an invented-speech miss.** Whisper reads audio in 30-second windows, and after a long instrumental intro a mostly-band window can make it invent speech — plausible-sounding spoken filler that isn't in the take at all. Two takes in testing produced "I'm going to sing a little bit of the song" and "a song I wrote when I was a kid" over their intros; both are pure invention, and both show the shape to watch for, which is *narration about a song* rather than any of its words. The invented speech then hid a correctly sung first verse, so all three passes reported Verse 1 as not heard.

  Passes now alternate:
  - **Sung stretches only.** The stretches the map already finds, padded 0.75 s and merged. This pass can't be fooled by an intro.
  - **The whole vocal stem.** This pass still hears quiet lines the singing detector misses.

  A line either kind of pass hears counts as sung, and added words need most passes to agree. So invented speech from a whole-stem pass stays "possible" at most.
- **Words tacked onto a section's first or last line are caught.** A take was pulled for singing two extra words onto the end of a chorus — the lyric line ended "find the universe" and the take sang "find the universe… of cracks", borrowing the phrase from elsewhere in the song. Whisper did hear it, mangled and low-confidence (as "of Christ"), sitting just past the chorus's last lyric word. But the added-words check only looked *between* a section's first and last lyric words, and the outside-vocals check skipped anything under 3 s, so an addition that short and that close to the boundary fell through both. The check now also scans 4 s after a section's last lyric word and before its first, up to the neighbouring section's words. Replaying the pulled take's saved words now lists the extra run as a possible addition after the chorus's last line.
- **A section any pass places counts as sung.** With alternating passes, one pass can place a verse while the other misses it (for instance to invented speech over an intro). Requiring most passes to agree left sections unplaced and stretched the intro and tail around them. Placement now follows the rule lines already use.
- **The edge scan no longer takes the next section's misheard opening for an addition.** The new edge scan introduced its own false positive: where a chorus opened "Look into the cracks" and Whisper transcribed it "Looking to the cracks", that near-homophone landed in the gap after the previous verse and was flagged as words added to *that* verse. Edge runs are now weighed against the neighbouring section's unmatched opening or closing lyric words too, so a mishearing of the next line reads as the next line.
- **Repeats of a phrase spread over several lines, or of a one-word hit, are recognized.** Repeats were only ever matched against a single lyric line, so a repeat spanning several lines looked like new material. Two shapes it missed: a staccato breakdown written one word per line — "NOT / BUILT / THAT / WAY" — sung a second time as one continuous phrase; and a one-word line doubled on delivery, a lyric "CHOMP!" sung "CHOMP! CHOMP!". Both were flagged as added words. Extra runs are now also matched against runs of 2–4 consecutive lines in a section, and a run made entirely of a one-word line's own word counts as a repeat of that line.
- **Riffs on a lyric line are labelled as repeats.** An outro that riffs on one line — the lyric "and another one after that" delivered as "and another one after that, after that, after that, and another one after that…" — ran far longer than the line it repeats, so the single-line match failed and it went unlabelled. A run built entirely from one line's own words now counts as a partial repeat of that line. Words that aren't in the line at all still count as added: against a lyric "one more spin, one more spin", a sung "get more spin" is an addition, not a repeat.

### Repository layout

- **Process logs moved out of the shipped skills.** Each skill's `.decision-log.md` is frozen in `dev-docs/decision-logs/`; new decisions go to `dev-docs/memlog/<skill>.memlog.md` (BMB v2's append-only memlog). Installs no longer carry them.
- **The Studio & Editor reference lives in Mac's skill** (`references/STUDIO-EDITOR-REFERENCE.md`); other skills point at it by name.
- **`dev-tools/sync-shared.py`** keeps the vendored `scripts/_shared/` helpers identical to `src/skills/_shared/`.

### Validation at release

- BMB v2.2.2 review: per-skill and agent reports, then a fix pass on every critical and high finding and a verification pass against the final files.
- Structural module validation: **pass, zero findings.** Path-standards lint: clean across all seven skills. Script lint: only the three known false positives (a fallback message that mentions `pip install`).
- Full module test suite: **1,776 tests passing** (1,256 at the start of this release's work).

---

## [2.4.1] - 2026-09-14

A **section-map** patch. The section map now catches words Suno adds to a set line, not just lyric words that go missing. It confirmed, 3 passes out of 3, added words a user had caught by ear in a keeper take — which got that take pulled.

### Upgrade at a glance (existing installs)

- **Nothing to migrate.** `git pull`, then `/suno-setup` to record the new module version. This patch isn't submitted to the marketplace; it follows 2.4.0 too closely.
- **If you consume `section-map.py`'s JSON:** `lines_uncertain` is gone. There are new per-section fields `added_words`, `repeats`, `added_words_possible` and `pass_spans`, and outside-vocal entries gain `repeats`.

### Changes

- **`section-map.py` 1.1.0 flags words added to the lyrics.** v6 sometimes pads a set line, typically by repeating a hook and slipping a new word into the repeat: against the lyric "one more spin, one more spin, gettin' lost for a while", a take sang "one more spin, one more spin, **get more spin**, gettin' lost for a while". v2.4.0 only looked for lyric words that went *missing*, so an addition like that passed unflagged. Now:
  - **Added words:** a run of transcribed words inside a section that isn't in the lyric is flagged, with where it sits.
    - It's weighed against the lyric words it sits in place of, so a mishearing isn't mistaken for an addition — one lyric word transcribed as several similar-sounding ones, such as "gettin'" coming back as "get it in", reads as a mishearing rather than three new words.
    - It needs to add at least 2 words and about 6 letters. Fillers (oh, yeah, whoa) are ignored.
    - Confirmed flags need most passes to agree and Whisper to be reasonably sure of the words. The rest are listed as possible.
  - **Repeats:** whole-line repeats are listed separately, since they're often fine, and fragments of a line are marked as partial repeats.
  - **Lines not heard:** a line now counts as not heard only when every Whisper pass misses it. Whisper drops words far more often than it invents an exact lyric line.
  - **Vocals outside the lyric sections:** a stretch now counts as covered if any pass placed a section there, so real lyrics near a section edge no longer show up as outside vocals. Outside vocals that repeat a lyric line, in whole or in part, now say which line they repeat.
  - **Word timings:** `--include-words` keeps every pass's word timings in the JSON (`word_passes`) for a closer look.
  - **JSON changes:** new per-section fields `added_words`, `repeats`, `added_words_possible` and `pass_spans`. `lines_uncertain` is removed.

---

## [2.4.0] - 2026-09-14

A **tempo-source and section-map** release. If you've opted in to the PyTorch audio tools, every script that measured tempo with librosa now uses Beat This! instead, and a new `section-map.py` lines a render up with its lyrics section by section. If you haven't, nothing changes.

### Upgrade at a glance (existing installs)

- **New `/suno-setup` question: PyTorch audio tools (off by default).** Re-run `/suno-setup` and answer On to have the audio scripts take tempo and beats from Beat This!. Off keeps librosa, exactly as before. The config key is `pytorch_audio_tools`. This release is submitted to the BMad marketplace; marketplace installs move to it (from 2.1.0, taking in the 2.3.x patches too) once the registry update is approved.
- **With it on, the first audio run provisions PyTorch** (1–3 GB), the same as running `beat-grid.py` does. If Beat This! can't run, the scripts fall back to librosa and print a note.
- **`section-map.py` downloads a Whisper model on first run** (medium, about 1.5 GB) on top of PyTorch. Whisper runs on CPU: its GPU build needs CUDA 12 libraries that PyTorch's CUDA 13 build doesn't ship. Expect about a minute per song.
- **If you consume the JSON:** there are new `tempo_source` fields (`beat-this`, `librosa`, or `mixed`). `analyze-audio.py` also adds `bpm` (the preferred reading), `bpm_beat_this`, `tempo_relation` and `bpm_range`, and keeps `bpm_librosa` and `bpm_range_librosa`.

### Changes

- **Beat This! is the preferred tempo source when opted in.** When the switch is on, five scripts get their beats from `beat-grid.py`:
  - `playlist-sequencing-data.py` takes overall, entry and exit BPM from it.
  - `tempo-detail.py` and `batch-full-analysis.py` measure stability from its beats. Beat This! reports every beat it detects, including the odd stray one, so on this path they judge stability by 15-second window medians instead of beat-to-beat spread. `batch-full-analysis.py` also lists **feel sections**: stretches that run half-time, double-time, on a triplet grid, or otherwise 10%+ off the track's tempo (new `feel_sections` field). `tempo-detail.py` reports window medians and flags a tempo event when one window's median moves 10% or more from the last. With librosa, both scripts measure exactly as before.
  - `chord-progression.py` reads chords per real bar (Beat This! downbeats) instead of in four-beat groups.
  - `analyze-audio.py` reports Beat This!'s BPM and keeps librosa's alongside.

  Every report says which source it used, and `--tempo-source auto|beat-this|librosa` overrides the switch for one run. The shared logic lives in `_shared/tempo_source.py`.
- **`section-map.py` (new, optional — Demucs + faster-whisper).** Lines a render up with the lyrics it was generated from:
  - Demucs isolates the vocal stem, and faster-whisper transcribes it with word timestamps. The lyrics aren't given to Whisper as a hint, so it reports what was sung.
  - The words are aligned to the lyric lines, so every tagged section gets a real start and end, even where Suno runs sections together. Sections without lyrics are placed between their sung neighbours, and untagged lead-ins and tails get their own rows.
  - Per section: mix loudness and the step from the section before, vocal-minus-band, tempo and feel, and key. It also lists lyric lines not heard and vocals outside the lyric sections, including wordless fills like an "ooh-whoa" or scat.
  - Delivery tags inside a lyric line, like the end-of-line `[Silence]` breathing device, aren't counted as sung words. A standalone `[Silence]` doesn't split a section.
  - Consistency comes from averaging, not from turning features off:
    - Demucs averages several seeded time-shifts (5 on a GPU, 1 on CPU), which gives cleaner stems and the same stems every run.
    - Whisper keeps its fallback retries, seeded, over up to 3 passes, and stops early when two passes agree.
    - Section times are the median across passes, and a line counts as not heard only when most passes miss it. Lines only some passes miss are listed as uncertain, with the count.
    - The same render, lyrics and seed always give the same map.
- **`vocal-placement.py` 1.1.0.** It uses the same seeded, averaged Demucs shifts (`--shifts`, `--seed`), so its numbers repeat run to run.

  The Feedback Elicitor now runs it, when the switch is on, whenever a render and its package lyrics are both at hand, so render analysis compares against the tags and cues instead of assuming the render followed them. Archives to `docs/audio-analysis/songs/[{band-slug}/]{song}-section-map.json`.
- **`beat-grid.py` 1.1.0.** It takes several files or folders in one run, and it reports entry and exit BPM (first and last 30 s).
- **Why only tempo.** Of the tools evaluated for 2.3.0, Beat This! is the only one that measures something librosa also measures, and it measured it better: it matched felt BPM on 9 of 15 reference tracks against librosa's 7, and fixed most halftime double-reads. pyloudnorm is already standard for everyone, and Demucs measures something librosa never did. Slow doom and ballad feels still read double on both trackers, so felt BPM stays the ear's call.

---

## [2.3.4] - 2026-09-14

A **playlist-sequencing** patch. The sequencer now measures how each track actually begins and ends — its entry and exit loudness and tempo — so transitions compare the real seam instead of whole-track or one-third averages.

### Upgrade at a glance (existing installs)

- **Nothing to migrate.** `git pull`, then `/suno-setup` to record the new module version. Marketplace installs stay on the registry's approved version; this patch isn't submitted to the marketplace.
- **Re-run `playlist-sequencing-data.py`** to get the new values. Archives written by earlier versions still load, and their transitions fall back to the old last-third / overall-BPM comparison.
- **If you consume the sequencer's JSON:** the new fields are additive, and `bpm_change` is now measured exit→entry when both values exist (`bpm_basis` says which).

### Changes

- **Entry/exit values for sequencing.** `_shared/loudness.py` now measures entry and exit loudness over the first and last 15 s, with leading and trailing silence trimmed. `playlist-sequencing-data.py` adds entry and exit tempo over the first and last 30 s. Transitions now compare this track's exit against the next track's entry for both loudness and BPM change, where before they compared last third against first third and overall BPM against overall BPM. Older archives without entry/exit values fall back to the old comparison. New JSON fields:
  - per track: `entry_bpm`, `exit_bpm`, `loudness.entry_lufs`, `loudness.exit_lufs`
  - per transition: `bpm_from`, `bpm_to`, `bpm_basis`

  The text report adds "BPM in→out" and "LUFS in→out" columns.

---

## [2.3.3] - 2026-09-14

A **v6 field-notes** patch covering the first weekend of wider v6 use: other creators' findings, graded and filtered, plus one more lesson from this module's own renders. Documentation only; no script, schema or dependency changes.

### Upgrade at a glance (existing installs)

- **Nothing to migrate.** `git pull`, then `/suno-setup` to record the new module version. Marketplace installs stay on the registry's approved version; this patch isn't submitted to the marketplace.
- **New optional tool for heavy mixes:** if distorted guitars bury the vocal, see "Mix balance for heavy material" in `model-prompt-strategies.md`.

### Changes

- **Weekend v6 findings.** In `model-prompt-strategies.md`:
  - a "Mix balance for heavy material" section, with the community-tested mix-relationship block for when guitars mask the vocal, also referenced from the buried-vocal triage row in `suno-parameter-map.md`;
  - a voice-drift note;
  - "v6 takes mood from the prompt, not the lyrics";
  - a caution that exact Duration targets can sound forced on sung tracks.

  In `SUNO-REFERENCE.md`:
  - plain-language editing is a Simple-mode feature;
  - notes on Cover vs. Inspiration for re-cutting your own songs.
- **Section cues stay musical.** `metatag-reference.md` now warns against paraphrasing a section's own lyric in its cue. In one song, a hook-echoing cue appeared to leak into the sung line (hypothesis, n=2 takes).

---

## [2.3.2] - 2026-09-13

A **v6 field-notes** patch, continuing 2.3.1. More of this module's own v6 renders came in, and they corrected several 2.3.1 claims that turned out to be overstated. Wild cards also change: they now stay inside the band's sound, on the same model and sliders as the primary. Documentation plus one small validator fix; no schema or dependency changes.

### Upgrade at a glance (existing installs)

- **Nothing to migrate.** `git pull`, then `/suno-setup` to record the new module version. Marketplace installs stay on the registry's approved version; this patch isn't submitted to the marketplace.
- **Wild-card behaviour changed.** Packages no longer put the wild card on v6-wild or suggest a genre-fusion twist. The wild card now uses the primary's model and sliders and varies arrangement, era, mood or an instrument's job within the band's core sound. For a quick alternative wild card, run the unchanged primary prompt on v6-wild.
- **Duration stays on Auto by default.** Custom Duration is documented as a fallback lever for a take that runs long, not a new standard.

### v6 field findings (continued from 2.3.1)
- **Pre-v6 evidence re-graded.** `model-prompt-strategies.md` now says anything dated before v6's 2026-09-09 launch is a mild suggestion at best, never a veto on a v6 test. Tempo and section-editing claims that quoted pre-v6 guides are labelled "pre-v6".
- **Tempo claims softened.** 2.3.1 said inline BPM tags "don't move the tempo" and that one generation keeps one grid. Both overstated a single confounded render. The guidance now reads: feel switches are possible but unreliable; BPM figures mirrored word for word between the style field and the lyric cue are worth testing; use one figure per line.
- **Section editing, corrected.** Replace Section is reached from a song's ⋯ More Actions → Edit. It opens the Create form with the song attached. The span can run up to the whole song, the full Lyrics and Styles boxes stay editable, and there is no separate plain-language box. The Variety slider's leftmost notch reads "Off".
- **Duration.** On short lyric sheets, Auto can pad the ending with a long instrumental tail, even with `[Hard Stop][End]`. Auto stays the default; Custom Duration is the lever to use when a take runs long (about the sung length plus 15–20 s).
- **Fade In / Fade Out.** `SUNO-REFERENCE.md` notes the song Edit menu's Fade In and Fade Out options (observed on Pro) as a post-generation fix for endings.
- **Wild cards stay in the band's lane, on the same model and sliders.** The default was "v6-wild for the wild card", with a genre-fusion twist option. The wild card now runs on v6 with the primary's sliders and explores *within* the band's core sound: adjacent-lane lean, era/production, mood, or an instrument's job — never a different genre family. Running the unchanged primary prompt on v6-wild is offered as an alternative quick wild card. Updated: the Style Prompt Builder `SKILL.md` (Step 4 and the model default), `model-prompt-strategies.md`, `SUNO-REFERENCE.md`, `create-song.md`, and `USAGE.md`.
- **Validator.** `GENRE_SIGNALS` now includes `thrash`, `krautrock`, and `rockabilly`, so prompts led by those lanes no longer get a false "no genre keyword" finding. A test covers the addition.

---

## [2.3.1] - 2026-09-12

A **v6 field-notes** patch. The module's first real v6 renders, and a same-day tempo research sweep, taught several things the 2.3.0 preview couldn't know. This release moves them into the files every pipeline run reads, so packages get them right on the first try. It also fixes wrong Max Mode advice and a wrong setup command in the install guide. Documentation only: no script, schema, or dependency changes.

### Upgrade at a glance (existing installs)

- **Nothing to migrate.** `git pull`, then `/suno-setup` to record the new module version. Marketplace installs stay on the registry's approved version (v2.3.0 is pending review there); this patch isn't submitted to the marketplace.
- **Max Mode advice changed.** If you've been generating with Max Mode off "until the keeper", note that Max can't be added to a finished take. Turn it on for any generation you might keep.
- **v6 findings from the module's own testing are marked LOCAL-OBSERVED** (small samples, one Professional Voice), alongside the existing OFFICIAL / VENDOR / COMMUNITY / ANECDOTAL grades.

### v6 field findings promoted into the pipeline references
The module's first v6 renders (graded **LOCAL-OBSERVED**) and a tempo follow-up research sweep are now in the files every pipeline run reads:
- **`model-prompt-strategies.md`:**
  - a new "Tempo and section contrast" section: one grid per generation; contrast as feel over one pulse; BPM as soft conditioning paired with feel words; the same scene-naming words in the style map and the lyric cues; the levers for a true tempo change
  - a new "Voices on v6" section: auto-doubling (don't request dual vocals), grit words roughening a Voice sample, blend, quieter masters
  - the Variety row now records what the rewrite does and that the song page shows it
- **`metatag-reference.md`:** inline BPM and meter tags don't move v6's tempo; mirror the style map word for word and name the scene in cues; with a Voice, drop harmonized/dual tags and use clean / clean, sung / soft, sung.
- **`suno-parameter-map.md`:** new triage rows for "the tempo changes didn't happen", "too many backing vocals", and "my voice sample sounds grittier".
- **`SUNO-REFERENCE.md`:** where v6 section editing lives (⋯ More Actions → Edit → Replace Section), with the early caveats.

### Fixed
- **Setup command in INSTALLATION.md.** The BMad-install and after-upgrade steps said `/bmad-suno-setup`; the skill is `/suno-setup`.
- **Max Mode guidance.** 2.3.0 said "Max Mode (keepers only)" / "off while exploring". Max is applied at generation, so a finished take can't be upgraded. Guidance now says: on for any generation you might keep, off only for throwaway style sketches. Corrected in `create-song.md`, `USAGE.md`, the Style Prompt Builder `SKILL.md`, `model-prompt-strategies.md`, and `suno-parameter-map.md`.

---

## [2.3.0] - 2026-09-12

A **Suno v6 preview** release. Suno launched the v6 model family on 2026-09-09 and retired every earlier model the same day, so this release points the whole module at v6 — the models, the new More Options controls, and the prompt guidance — using what could be verified in v6's first week. All v6 guidance is labeled **PREVIEW** and graded by source (OFFICIAL / VENDOR / COMMUNITY / ANECDOTAL); none of it has been confirmed by this module's own production testing yet, and it will firm up in the next major release. The release also ships per-band audio folders (#32), moves the audio scripts to librosa 1.0, adds BS.1770 loudness and two optional PyTorch-based analysis tools (Beat This! beat tracking, Demucs vocal placement), and tightens the sidecar validator.

### Upgrade at a glance (existing installs)

- **How to update.** For a git install: `git pull`, then `/suno-setup` to record the new module version (your saved settings carry over). A marketplace install gets 2.3.0 once the registry update is approved. Keep `uv` current with `uv self update` (tested on 0.12).
- **First audio run after updating downloads the new stack automatically.** That's librosa 1.0, numpy 2.x, pyloudnorm, and Python 3.12 if your system Python is older; `uv run` handles all of it, once.
- **Refresh your analysis docs to get the loudness columns.** Re-run `analyze-audio.py` and `playlist-sequencing-data.py` (once per playlist); the companion docs regenerate, and hand-curated sections outside the AUTOGEN markers are kept.
- **The two PyTorch tools install nothing until you run them.** `beat-grid.py` and `vocal-placement.py` are opt-in. First run provisions PyTorch (about 3 GB with the CUDA build) and downloads the model weights (the Beat This! checkpoint; about 80 MB for Demucs htdemucs). **GPU:** on Linux and WSL, PyPI's current PyTorch build targets CUDA 13, which needs NVIDIA driver 580 or newer; with an older driver (or no NVIDIA GPU) the tools fall back to CPU automatically. Native Windows gets PyPI's CPU-only PyTorch build (use WSL for the GPU), and Apple Silicon Macs run on CPU. **Intel Macs are not supported** for these two tools: PyTorch's last Intel-Mac build predates numpy 2, which librosa 1.0 requires. On CPU, Beat This! takes a few seconds per track; Demucs takes minutes. Demucs's first run may print an "unauthenticated requests to the HF Hub" warning — harmless.
- **Nothing breaks.** Band profiles, songbooks, and packages that name a retired model (v4.5-all through v5.5 Pro) still validate. `validate-profile.py` now adds a **medium warning** suggesting v6; update `model_preference` to `v6`, `v6-wild`, or `v6-mini` (Free) when convenient.
- **Audio scripts need Python 3.12+** (librosa 1.0's floor). `uv run` downloads a compatible Python automatically; nothing to do if you run scripts through `uv`.
- **Per-band audio folders are optional.** A flat `docs/audio/` keeps working everywhere.
- **If you consume `tier-features.py` JSON programmatically:** it is now **version 3.1.0** — `models` lists the v6 family, `legacy_models` is empty, and new fields `retired_models`, `default_model`, `max_mode_available`, `variety_available`, `personalize_available`, and `notes.v6_controls` are added.
- **If you consume audio-analysis JSON:** `analyze-audio.py` drops `bpm_aubio` (it was never populated) and adds a per-track `loudness` object. `playlist-sequencing-data.py` adds per-track `loudness`, plus `loudness_step_lu` and `loudness_quality` on each transition. Both scripts now also need `pyloudnorm`, which `uv run` provisions.
- **If you consume the Style Prompt Builder's headless output:** the success JSON gains a `v6_options` object (`variety`, `max_mode`, `duration`, `personalize`).

### Suno v6 preview

- **Models.** `_shared/suno_constants.py` now separates `CURRENT_MODELS` (v6, v6-wild, v6-mini) from `RETIRED_MODELS` (v4.5-all, v4 Pro, v4.5 Pro, v4.5+ Pro, v5 Pro, v5.5 Pro), adds `MODEL_RETIREMENT_DATE` and `DEFAULT_MODEL`, and makes v6-mini the Free-tier model. Retired names stay valid so older records keep validating.
- **Prompt guidance.** `model-prompt-strategies.md` gains a "Suno v6 Family" section: the three models; a prompt architecture built on ordered production direction (each instrument's job per section, the vocal placed rather than praised, both edges stated, positive text only with every negative in Exclude Styles); a More Options table; and v6's known weak spots. The v4.5–v5.5 sections are kept under a "Retired Models — Archived Strategies" heading.
- **Lyrics guidance.** `metatag-reference.md` gains "Suno v6 (PREVIEW)": section cues that restate the style map, `[Silence]` line-ends against rushed delivery, no end-of-line commas, stated intros and endings, and duet naming.
- **Feedback.** `suno-parameter-map.md` gains a "v6 Controls and Symptoms" triage table. It checks the new controls first, since a rewritten prompt or an ignored one usually traces to Variety or Style Influence, not to wording.
- **Platform reference and tier matrix.** `SUNO-REFERENCE.md` has a "Platform Changes — 2026-09-09 (v6)" section, the v6 model table, and new package fields (Model, Variety, Max Mode, Duration, Personalize). `tier-features.md` and `tier-features.py` carry the v6 family and controls.
- **Workflows.** Create Song's Settings block now carries Model, **Variety (default *Exact style*, so the validated prompt is what generates)**, Max Mode (keepers only), Duration, and Personalize (off). The Style Prompt Builder builds for v6 by default and returns `v6_options`. The Lyric Transformer points at the v6 lyrics guidance. The Feedback Elicitor triages v6 symptoms. Also updated: the profile schema's model enum and rules 11 and 18, the setup tier labels, USAGE, and the READMEs.

### Per-band audio folders (fixes #32)

Audio files can now live in one folder per band — `docs/audio/{band-slug}/` — so two bands can publish the same song title without filename collisions or suffix conventions (one lyricist writing for several bands, or a band re-recording its catalog).

- **`playlist-sequencing-data.py`** resolves each playlist `file:` against, in order: `--audio-dir`, the playlist YAML's new optional `audio_dir:` key, `docs/audio/{band-slug}/` when that folder exists, then the legacy flat `docs/audio/`. `--audio-dir` no longer defaults to `docs/audio`. Auto-discovery (no `--playlist`) now recurses.
- **`analyze-audio.py`** and **`batch-full-analysis.py`** scan the audio dir recursively and label files by band-folder path (`{band-slug}/Song.mp3`), so reports and companion docs tell same-titled songs apart.
- **`audio-files-manifest.py`** (v1.1.0) records files recursively with band-folder-relative names. **`verify-audio-files.py`** (v1.3.0) treats the band folder as part of a file's identity (no cross-band matches) and still verifies a legacy flat manifest against a per-band layout.
- **`audio-deep-analysis.py`** (v1.1.0) archives a band-folder file to `docs/audio-analysis/songs/{band-slug}/{song-slug}.json`; `json_archiver.archive_path` accepts `band/song` identifiers.
- **`scaffold-playlist.py`** writes `audio_dir: "docs/audio/{band-slug}"` into new playlist YAMLs.
- **`verify-audio-files.py` fixes:** it no longer crashes when `--manifest` points outside the project root, and a leftover root-level variant (`Song (1).mp3`) no longer hides the band-folder file it should match.
- Docs: new "Audio folder layout" section in the profile schema; the sequencing methodology, sequencer SKILL, and feedback-elicitor SKILL reflect it.
- **Upgrade:** nothing breaks — a flat `docs/audio/` keeps working everywhere. To adopt, move each band's files into `docs/audio/{band-slug}/`, add `audio_dir:` to any playlist whose filename isn't a band slug, and regenerate the audio manifest.

### Sidecar validator

- **Songbook `published:` date.** An entry that keeps the day work started in `date:` can record the publish day in `published:`. `validate-sidecar.py` checks the body's "Published" marker against `published:` when it's present, and `regenerate-index-sections.py` uses it as the publish-date fallback.
- **Playlist parity** checks only a band's own playlist (a thematic playlist without a matching band profile is skipped) and counts a versioned reprise ("<title> (Version 1)" / "(Version 2)") once.
- **Cross-reference scan** resolves bare and partial references to files that exist elsewhere in the project (`creed.md`, `references/USAGE.md`). It also skips `{placeholder}` templates and honors an optional `validate-ignore.txt` in the sanctum for documents another agent owns.

### Requirements

- The README's Prerequisites section now has a **Requirements at a glance** table covering `uv`, the Python floors (3.10+ core, 3.12+ audio), and the audio libraries. It also fixes a stale link to the Studio & Editor Reference.

### Audio analysis on librosa 1.0

- The six librosa scripts now declare `librosa>=1.0` and `numpy>=2.1`, and therefore Python 3.12+ (librosa 1.0's floor); `uv run` fetches a compatible Python automatically. Previously the scripts' `>=3.10` Python floor silently held uv's resolution at librosa 0.11. A side-by-side run of every librosa call the scripts make (load, duration, beat tracking, frames-to-time, chroma, RMS, STFT, FFT frequencies, MFCC, agglomerative segmentation) produced identical output on 0.11.0 and 1.0.0.

### New analysis tools

Five candidate tools were run against an 83-track reference catalog and scored against human-verified felt BPM, songbook meter notes, and section tags. Three made the cut.

- **Loudness (pyloudnorm, ITU-R BS.1770).** `analyze-audio.py` (v1.1.0) reports each track's integrated loudness (LUFS) and loudness range (LRA). `playlist-sequencing-data.py` reports loudness by thirds and adds a **loudness step** to every transition: the next track's opening third against this track's closing third, labeled smooth, noticeable, or big jump. Camelot and BPM can't see a seam that jumps 9 LU. The shared helpers live in `_shared/loudness.py`.
- **`beat-grid.py` (new, optional — Beat This!).** Neural beat and downbeat tracking as a second opinion on tempo. It reports BPM, beats per bar, and how librosa's reading relates to it: agree, double, half, or a triplet grid. On the reference catalog it matched felt BPM more often than librosa and fixed most halftime double-reads. It doesn't settle felt tempo alone — slow doom and ballad feels still read double.
- **`vocal-placement.py` (new, optional — Demucs).** Separates the stems and measures how loud the vocal sits against the band, overall and by thirds. Thirds with no real vocal, such as an instrumental ending, are flagged.
- **aubio removed.** `analyze-audio.py`'s aubio column was never populated, because aubio was never among the script's declared dependencies. `beat-grid.py` is now the tempo second opinion.
- **Opt-in.** Both new scripts need PyTorch and download model weights on first use; nothing else in the module pulls them in.
- **Shared helpers:**
  - `audio_deps.require_modules` gives both new scripts the same exit-2 install message the librosa scripts use.
  - `json_archiver.input_archive_identifier` archives a directory run to `catalog/` and a single-song run to `songs/[{band-slug}/]`.
- **Evaluated, not adopted:** SongFormer (section labeling). It's solid on verses and choruses but weak on bridges and pre-choruses, and its pinned Python 3.10 / torch 2.4 stack doesn't fit a `uv run` script.

---

## [2.2.0] - 2026-08-14

A platform-currency release. Suno changed materially over the summer — download caps and download-bound commercial rights arrive 2026-09-03, Studio 2.0 shipped, model retirement is announced, and new control surfaces (Duration slider, Lyricist, the My Taste wand) landed — so the module's entire Suno knowledge layer was re-researched from primary sources and refreshed, then validated end-to-end. The release also **de-identifies the public repo**: teaching examples now use an invented multi-style cast rather than one creator's catalog. No workflow, schema, or memory-store changes.

### Upgrade at a glance (existing installs)

- **Nothing to migrate.** Band profiles, songbooks, voice-context files, playlists, WIPs, and the memory store are untouched and fully compatible. No config changes, no new dependencies — the `uv run` convention from v2.1.0 is unchanged.
- **Heads-up for your own Suno workflow:** from **September 3, 2026**, song downloads are capped per tier (Free 7 lifetime / Pro 20 per month / Premier 60 per month) and commercial rights attach to *permitted downloads*, not just to a paid tier. The refreshed docs walk through the consequences — pick your keeper *before* downloading; a song's stems share its single download.
- **If you consume `tier-features.py` output programmatically:** its JSON is now **version 3.0.0** — `download_quality` was removed and new fields were added (`downloads`, `commercial_use`, `stem_modes`, `studio_version`, and others). Human/skill use is unaffected.
- **Teaching examples changed names.** If you'd internalized the docs' old example songs, the lessons are identical — the illustrative songs are now fictional and span folk, metal, synthwave, brass-fusion, Americana, and trip-hop.

### Suno platform reference refresh (research sweep of 2026-08-13)

Documentation only — no skill behavior, script, schema, or memory change. The module's Suno reference docs were last validated in April 2026 and had drifted materially from the platform.

- **Download caps and download-bound commercial rights** (effective 2026-09-03: Free 7 lifetime, Pro 20/month, Premier 60/month, Studio exports exempt) are now documented across the tier matrix, Mac's platform reference, the Studio reference, and the feedback parameter map, together with the workflow consequence: selection happens before download, because downloads are now a budget.
- **Studio 2.0** (shipped 2026-08-13, still Premier-only) is documented — MIDI and MIDI-as-prompt, chat bar, custom plugins, wavetable synth, effects, automation, 32-bit export. The Studio 1.x feature names (Remove FX, Alternates, Quick Replace, Warp Markers, EQ, Context Window, Sounds Mode, Stem Cover, Heal Edits, MILO-1080, and Studio's 12-track stem *export* framing) are marked **archived** rather than deleted, mirroring Suno's own "Studio 2.0" vs "Studio Archive" help split. Note that Auto Split's up-to-12-stems output is current and unaffected — it is the Studio-side 12-track export framing that is archived. **Take Lanes and comping also survived** and are documented as current. The Studio time-signature "not sent to generative models" claim is downgraded to unverified for 2.0.
- **Model retirement** is recorded as announced-but-unspecified: no official version list, no date, and no official word on what happens to Voices, Custom Models, or Personas built on retired models. Extends and Covers of older songs will run on the new models.
- **Corrections:** Personas were never discontinued — they live inside the Voices menu. Every "Personas replaced by Voices" claim in the reference docs (including the profile schema, where it was load-bearing) is corrected. Stem separation is now three named modes with credit costs. Audio upload is 8 min free / 30 min paid. Replace Section's Pro availability is re-confirmed, with our local audible-seams finding kept beside it.
- **New control surfaces documented:** the v5.5 web Duration slider (with its hard-cutoff, rushed-delivery, and premature-end-then-restart failure modes, and the Auto-then-Custom+buffer workflow) and the ending-repair decision tree.
- **Provenance work:** style and lyric character limits are flagged as community-attested with no official Suno documentation; the 5-8 descriptor count is flagged as non-consensus; the vendor-promoted colon-modifier tag syntax is documented as **CONTESTED / do-not-adopt**; the artist-name guardrail gains an official Suno citation. Our unreplicated local findings ([Refrain] in heavy lanes, vocable punctuation, "live"-family crowd noise, Replace Section seams) keep their local attribution.

### Local findings promoted into the public reference docs

Findings previously held only in internal notes are now documented with neutral attribution and honest grading (LOCAL-CONFIRMED for multi-generation testing, LOCAL-OBSERVED for fewer data points):

- **`[Refrain]` for quiet repeating sections in heavy genres** — `[Chorus]`'s peak-default is overridable in restrained lanes but dominant in heavy ones; the retag plus prompt-level role assignment plus an `anthemic chorus` exclude is the working fix. Community sources now replicate the *problem*; the fix remains ours.
- **The "live" word family triggers crowd noise** on v5.5 in any form. The `raw live recording` row was removed from the descriptor-effects table — it was actively recommending a known failure trigger — and replaced with `unpolished room sound` / `natural room ambience`.
- **Compound meter buys feel, not meter** — style-side 6/8 and 12/8 signals move sway and tempo while the subdivision stays 4/4, across the full escalation from genre words to `[6/8]` tags. The previous "inconclusive" note and the `[6/8]` lever in the counter-genre example are updated accordingly.
- **Repeated vocables need every member punctuated** when the count matters (A/B tested).
- **Time-based lyric instructions ("lyrics begin at 0:00") are not reliably parsed** — downgraded from HIGH confidence to harmless-but-never-load-bearing, with crop as the only deterministic fix.
- **Per-voice Audio Influence profiling can land above the community ceiling** (one voice, clean at 85% where 55% showed artifacts), alongside Suno's official escalation path: raise Audio Influence first, then rebuild the profile from a clean acapella.

### Primary-source pass (r/SunoAI) folded in

A fourth research report reached primary sources directly and **resolved two conflicts in the module's favour**: My Taste *can* be disabled (the existing controls line was right; an aggregation-based claim to the contrary was wrong), and Lyricist exists (silence in community discussion is not absence of the feature). It also added: the negation-inside-standalone-brackets backfire and hyphen-prefix excludes; compound pipe-delimited tags; the ghost-vocal mumbling mechanism and its fixes; the dots-as-lyrics instrumental trick; within-track degradation past ~2 minutes; ad-lib suppression levers; duration-slider adherence and its Custom-style requirement; Studio 2.0 day-one field reports; and a further weakening of plain-text BPM adherence. Ending control is now presented as a genuine split between vendor-guide consensus and primary-source reliability reports, with our own toolkit as the trusted baseline.

### Script and skill surfaces brought in line

The refresh reached past the reference docs to the two surfaces that were still contradicting them:

- **`suno-band-profile-manager/scripts/tier-features.py` rewritten** to match its reference twin, restoring the script-is-authoritative relationship the doc asserts. Adds `downloads` (caps, reset behavior, Studio exemption, accounting rules), `commercial_use` (bound to a permitted download), `stem_modes` (three named modes with credit costs and Premier-only Advanced Split), `studio_version`, `audio_upload_max`, `credits_included`, `duration_slider_available`, `replace_section_available`, `last_validated`, and a `notes` block carrying the pricing-display ambiguity, the model-retirement notice, the character-limit provenance, and the archived Studio 1.x names. **Removes `download_quality`** — downloads are gated by count, not bitrate. Corrects credit math (5/song, 10/generation-for-2), Premier's 10,000 credits, audio upload (8 min free / 30 min paid), and Pro's model access. Output `version` bumped to 3.0.0 since fields were removed. Companion test extended from 15 to 27 cases, including a guard that archived Studio 1.x names never resurface as current features (final full-module validation state below).
- **Two SKILL.md instruction surfaces corrected** — `suno-feedback-elicitor` (Studio is Premier-only rather than "Pro/Premier", stems as Auto Split with credit cost, Song Editor naming plus the local audible-seams caveat, Warp Markers and Alternates routed to outcomes instead of archived tool names, within-track degradation, softened Weirdness ceiling and ending-tag promise, a stale reference pointer) and `suno-style-prompt-builder` (Studio never on Pro, Song Editor naming with the seams caveat, the "live" word-family crowd-noise trigger added to the dangerous-words guidance, Voices timbre-drop and the official raise-then-rebuild escalation, character-limit provenance, model-retirement caveat).

Source of record: `docs/suno-research-sweep-2026-08-13.md` (four reports).

### Independent validation pass — all findings fixed

The refreshed module was run through the BMad Builder validation method (structural validate-module: **pass, zero findings**) plus an independent cross-file consistency sweep, which surfaced 2 blockers, 4 should-fix items, and 6 nits — every one a contradiction *between* files that no per-file review would catch. All twelve are fixed:

- **Voices Audio Influence guidance consolidated to a single source of truth** (`model-prompt-strategies.md`) — it had drifted into three incompatible versions across six files, including a stale "above 70% is counterproductive" absolute and a divergent numeric scale. Every other site now restates briefly and points to the source, with the Persona-slot vs Voice-slot range distinction preserved everywhere.
- **A broken activation command fixed** — one SKILL.md documented a customization-resolver invocation that could not execute; all five skills now carry the identical, working form.
- **Take Lanes un-archived** — current Studio docs show Take Lanes and comping survived into 2.0; docs, the tier script, and a new bidirectional test guard were corrected together.
- **`suno-feedback-elicitor` restructured to the BMB v2 skill shape** its sibling already followed (persona scaffolding folded into design rationale, Overview first), with the ruling recorded in its decision log.
- Ending-control guidance now presents the genuine vendor-consensus vs primary-source split; the Advanced Split credit cost carries its verified mechanism (each extraction returns the chosen stem plus its complement — 20 credits total per stem).

### Live-UI verifications (Pro account, 2026-08-14)

Three open questions were closed by direct observation and are graded as such in the docs: **Lyricist is present at Pro** (via the lyrics panel's "Help me write lyrics" helper → "+Lyricist"; free-tier gating remains unverified), the **My Taste wand pre-fills the Styles field with ordinary editable text** (a drafting shortcut, not a hidden generation layer — corroborating that explicit prompts always win), and the **Duration slider's 10-second-to-6-minute range** is confirmed (the 5-second increment granularity remains community-attested). Also newly documented as observed-but-untested: the taste profile's **Genre Overrides** free-text field.

### Validation state at release

Full module suite: **506 tests passing** (up from 493 at v2.1.0 — new tier-features coverage including regression guards against archived-feature and personal-data reintroduction). Structural module validation: pass, zero findings. Both skills edited this release hold their **Good** quality grades under the BMB skill-quality principles.

### De-identification of the public module

The repo is depersonalized ahead of this release. Every git-tracked file — root manifests, reference docs, scripts, test fixtures, decision logs, and this changelog's own history — had the owner's name, band identities and their shorthands, song titles and their revealed meanings, Voice clone names, and catalog specifics removed or replaced.

- **Findings and pedagogy are unchanged.** Only the personal wrappers moved: a production result that used to read "confirmed on [band]'s [song]" now reads "confirmed in production testing," and prompt-text evidence (the actual descriptors that were tested) is preserved verbatim because it is not personal.
- **Teaching examples were rewritten, not dropped.** The thematic-discipline rules in `creed.md` and `playlist-sequencing-methodology.md` depend on title-versus-meaning pairs where the surface read inverts; those now use invented songs (*Harbor Lights*, *Sunday Driver*, *Paper Cut*, *The Long Way Home*, *Bright Side*, *Glass Bottom*, *Signal Fire*) that teach the same lesson.
- **Examples now span multiple styles** — folk, metal, synthwave, brass-fusion, Americana, trip-hop — rather than one catalog's lanes, so the docs read as universally applicable.
- **One functional fix fell out of it:** `genre-coverage.py` had project-specific band names hardcoded in its stopword set. Band-name filtering is now derived at runtime from the band being scanned (`band_stopwords()`), which is both depersonalized and portable to any project.
- **Test fixtures** were renamed to a fictional cast; apostrophe-handling coverage was deliberately preserved by choosing a replacement name that still contains an apostrophe.
- The Mac persona and its NOLA character stay — that is authored module fiction, not user data — as does the GitHub handle in repository URLs.

---

## [2.1.0] - 2026-06-27

A focused maintenance release that standardizes the module's entire Python script layer on **`uv run`**, getting ahead of the BMad v6.9.0 heads-up that **v7 will standardize every Python-running skill on `uv run`** (memlog and other working-memory primitives depend on it). This is about *how* scripts are invoked — nothing about song creation, profiles, lyrics, feedback, sequencing, or the memory store changes. All `docs/` content is untouched and fully compatible.

### Upgrade at a glance (existing installs)

- **Install `uv`** if you don't already have it: `curl -LsSf https://astral.sh/uv/install.sh | sh` (macOS/Linux/WSL) or `pip install uv`. Every script now runs via `uv run`, which reads each script's PEP 723 inline metadata and **auto-provisions its dependencies** (`pyyaml`, and optionally `librosa`/`numpy`) — no virtualenv to manage, no manual `pip install`.
- **Nothing else changes for you.** Band profiles, the songbook, the voice-context file, `mac-preferences.md`, playlists, WIPs, and the memory store all keep working exactly as before. The standing orders (`CLAUDE.md` / `AGENTS.md` / `GEMINI.md`) now tell the agent to invoke scripts with `uv run`, so existing sessions just work once `uv` is present.
- **Graceful fallback retained:** if `uv` is unavailable, dependency-free (stdlib-only) scripts still run under plain `python3`; only scripts that need third-party deps require `uv` (or a manual dep install).
- **Re-run `suno-setup`** to pick up the new **uv preflight** — it checks for `uv` up front and offers install guidance before running anything.

### Every directly-invoked script standardized on `uv run`

The module previously used a two-tier convention: `uv run` for dependency-bearing scripts, plain `python3` for the stdlib-only ones (with an "(or `uv run` if deps are missing)" parenthetical). That split is now collapsed into one consistent rule, matching the coming v7 standard.

- **31 script shebangs** moved to `#!/usr/bin/env -S uv run --script` (joining the 8 already on it), so direct execution routes through `uv` too. The two deliberate exceptions are noted below.
- **All documented invocations** across every `SKILL.md`, reference doc, the in-script `Usage:` examples, and the `PULSE-template.md` now use `uv run scripts/<name>.py`; the redundant fallback parentheticals were removed.
- **PEP 723 completeness** — the three scripts whose inline metadata omitted an explicit `dependencies` line (`genre-coverage.py`, `reconcile-sidecar.py`, `scaffold-playlist.py`) now declare it, so `uv run <script>.py` is unambiguous everywhere.
- **One "Running the scripts" note per skill** — each skill's `## Scripts` section now states the `uv run` convention and the fallback once (DRY) instead of scattering it across invocations.

### suno-setup uv preflight

`suno-setup` now checks for `uv` on PATH before its first script call and, if it's missing, surfaces install guidance (`curl -LsSf https://astral.sh/uv/install.sh | sh` or `pip install uv`) — the "install and set up uv" step BMad v6.9.0 calls out. Dependency-free scripts can still fall back to `python3`, but `merge-config.py` needs `pyyaml`, so the preflight makes the requirement explicit up front.

### Docs + standing orders

- `README.md` and `INSTALLATION.md` gained a `uv` prerequisite / requirement callout; the audio-analysis sections now note that `uv run` auto-provisions `librosa`/`numpy`.
- A new **"Script Execution — `uv run` (MANDATORY)"** section was added to the `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` standing orders (loaded every session, so the live agent always knows the runner + fallback).
- The INSTALLATION troubleshooting entry that wrongly claimed Mac's scripts have "no pip dependencies" was corrected (several declare `pyyaml`), and `_shared/audio_deps.py`'s missing-dependency message now leads with `uv run`.

### Deliberate exceptions

- **The `pipeline-guard.py` Stop/PreToolUse hook stays on `python3`.** It fires on every tool call, so it is kept off `uv` to avoid per-invocation startup latency. The code in `configure-guard.py` that writes the hook command is unchanged.
- **BMad-owned scripts are untouched.** The `resolve_customization.py` references (a BMad *core* script, not part of this module) remain `python3` with their existing by-hand fallback; they'll align when BMad ships them uv-ready.

### Marketplace manifest fix

`.claude-plugin/marketplace.json` now lists **all seven skills** — `suno-playlist-sequencer` (added in v2.0.0) had been missing from the plugin manifest's `skills` array and is now included.

### Validation

Full test suite green via `uv run`: **493 tests pass** (436 + 57 librosa-dependent), with smoke tests confirming stdlib invocation, `pyyaml` auto-provisioning, and direct `uv run` shebang execution.

---

## [2.0.0] - 2026-06-18

A major release. The whole module is brought up to the **BMad Module Builder v2 (BMB v2) standard**: every workflow skill modernized, a new dedicated playlist-sequencing skill extracted, and the Mac agent rebuilt as a v2 **autonomous sanctum agent** whose memory store now stays bounded instead of growing without limit. The only thing that touches existing installs is the memory layout — and it **auto-migrates losslessly on first activation** (details below). All `docs/` content is untouched and fully compatible.

### Upgrade at a glance (existing installs)

- **Your memory store auto-migrates, backup-first, on first activation.** Mac detects the old v1 store, backs it up (directory **and** tarball), and migrates it in place before doing anything else. Nothing is lost; rollback is restoring the backup. No manual steps. (Full detail under "Automatic, safe v1→v2 sidecar upgrade" below.)
- **`docs/` is unchanged** — band profiles, the songbook, the voice-context file, `mac-preferences.md`, playlists, and WIPs all keep working exactly as before. The migration only reshapes the memory store under `_bmad/_memory/band-manager-sidecar/`.
- **Re-run `suno-setup`** after updating, so the new `suno-playlist-sequencer` skill gets linked and the capability menu picks up its **[PS] Sequence Playlist** entry.
- **Version reconciliation:** the module version, `.claude-plugin/marketplace.json`, and `package.json` were all aligned to `2.0.0` (they had drifted to 1.8.3 / 1.7.2 / 1.6.7 respectively).

### The workflow skills → BMB v2 standard

All five non-agent skills (`suno-band-profile-manager`, `suno-style-prompt-builder`, `suno-lyric-transformer`, `suno-feedback-elicitor`, `suno-setup`) were brought to the BMB v2 bar — graded against the same `skill-quality-principles` the builder validates against, then remediated end-to-end across two passes (standard conformance, then the opportunity findings).

- **Path + structure hygiene** — bare skill-root paths throughout (the old `./references/…` / `./scripts/…` forms are gone), a stamped `## Conventions` block in every skill, and the canonical source-tree shape.
- **v2 customization surface** — each creative skill ships a minimal `customize.toml` (`persistent_facts` glob + activation hooks) with the resolver activation step; hardcoded writable paths now reference the existing `band_profiles_folder` / `songbook_folder` config variables instead of literals.
- **Headless contracts** — `status` / `reason` / `decision_log` discipline across the skills so an automated caller gets a machine-readable result, not prose.
- **Decision-Log Workspaces, open-floor openings, and expert quick-win lanes** added where a skill produces a revisable artifact or runs a guided conversation.
- **Determinism pushed into scripts** — character/critical-zone/trigger validation, genre-signal detection, syllable/section counting, and the dangerous-word / scream-trigger tables now live in tested scripts (and shared constants in `_shared/suno_constants.py`), leaving the prompts the judgment calls only.
- **Script hygiene** — PEP 723 inline deps, structured JSON output, exit codes, and unit tests across the script layer.
- **Agent-shape removed from workflow surfaces** — the `Identity` / `Communication Style` / `Principles` blocks were folded into Overview/design-rationale on the skills where they were re-teaching LLM-native behavior (and preserved where the voice genuinely serves the craft).

Defects fixed in the same effort:

- **Lyric Transformer** — the headless contract and the compaction-survival state marker required a `sha256` that no script computed (an LLM can't produce one by hand, so the field was being fabricated or skipped, silently breaking the change-tracking that refinement and version-bumping key on). `analyze-input.py` now emits it from stdlib `hashlib` and the workflow reads it from the JSON.
- **Lyric Transformer** — `validate-options.py` / `assemble-summary.py` carried a `CODE_DESCRIPTIONS` table that had drifted from `SKILL.md`'s canonical option codes (the `RE` rhyme-enhancement code was being outright rejected as invalid). Reconciled, with a drift-guard test so it can't silently diverge again.
- **Band Profile Manager** — interactive Create was hand-serializing the profile YAML, contradicting the new "never hand-serialize — `apply-profile.py` owns the write" invariant; Create now routes through the same deterministic writer as Edit/Duplicate. Output paths became config-var-driven through the scripts (`--profiles-dir` / `--docs-dir`, backward-compatible). The schema gained an optional `voices:` list so the documented multi-Voice strategy has a real structural home, and the model-preference enum was corrected (bare `v5.5` → `v5.5 Pro`, the value the validator actually accepts).

### New skill — `suno-playlist-sequencer`

The album/playlist-sequencing apparatus — the album-craft methodology plus the `playlist-sequencing-data.py` / `batch-full-analysis.py` librosa scripts — was **extracted out of `suno-feedback-elicitor` into its own skill.** The principle: a lean agent orchestrates, and each workflow owns one job — single-song feedback and album sequencing are different jobs. `suno-feedback-elicitor` is now cleanly single-song scope; Mac routes album/tracklist work ("sequence my playlist", "order my album", "plan my tracklist") to the new skill. The shared `STUDIO-EDITOR-REFERENCE.md` (referenced by three skills) also moved to `_shared/references/` so no workflow reaches into the agent's internals.

### Mac → BMB v2 autonomous sanctum agent

The Mac agent was rebuilt to the v2 agent standard. The builder's detector now correctly recognizes Mac as a memory/autonomous agent — it previously mis-classified him as *stateless*, because he shipped no `agent_type` and no `assets/` templates despite running a heavily-exercised bespoke memory store.

- **Declared identity** — a metadata-only `customize.toml` `[agent]` block with `agent_type = "autonomous"` (Mac is a memory agent **with** PULSE).
- **v2 sanctum vocabulary** — the memory store is now `INDEX.md` (a thin map) / `MEMORY.md` (curated) / `PERSONA.md` / `CREED.md` / `BOND.md` / `CAPABILITIES.md` / `PULSE.md`, scaffolded by a new `init-sanctum.py` from `assets/*-template.md`.
- **Bounded memory (the big practical win)** — a two-tier model: raw per-session logs live in `sessions/YYYY-MM-DD.md` (not loaded on rebirth) and are curated up into a tight `MEMORY.md`. The always-loaded store dropped from **533 lines / 145 KB** (≈48× its own health threshold — perpetually red and ignored) to a curated **~100 lines**; the memory-health check is GREEN again.
- **Sharded CREED** — a slim always-loaded core (Mission, the Three Laws, the Sacred Truth, and the Package Assembly Rule core, all marked INVARIANT) plus capability-scoped discipline shards loaded on demand and a non-loaded incident-narrative log. The root `CLAUDE.md` / `AGENTS.md` / `GEMINI.md` standing-orders now defer to the agent's own `activation.md` instead of force-loading the full ~12 K-token authored creed on every activation — recovering that cost per rebirth while keeping the Package Assembly guarantee true (the rule lives in the always-loaded core).
- **Headless + a narrow autonomous PULSE** — the headless route SKILL.md had only advertised is now actually implemented (per-capability contracts + structured returns), and a tightly-scoped maintenance PULSE was added: on an autonomous wake it validates the store and refreshes derived sections and **reports-and-stages** for the next session — it never edits creative content (Law 3 is a hard line).
- **Wired-in tooling + craft fixes** — the built-but-unused `genre-coverage.py` is now wired into the publish path and the catalog-verification self-check; a species-mission line and save-as-you-go First-Breath resilience were added; and a published-track name that had leaked into the refine template was replaced with a placeholder.
- **The bespoke machinery was preserved, not regressed** — `validate-sidecar.py`'s integrity checks, the post-unpack `reconcile` gate, ground-truth derived-section regeneration, portable cross-machine sync, the loaded-first `access-boundaries.md`, and the fixed New-Orleans persona all carry forward intact. This was selective adoption of the v2 *shape* on top of the bespoke *rigor* — not a rip-and-replace.

### Automatic, safe v1→v2 sidecar upgrade on first activation

Before this change, an existing user updating to the v2 version hit a gap: their
`band-manager-sidecar/` directory already existed (in the old v1 layout), so
activation treated it as "not a first run," tried to load the 7 v2 files, found
them absent, and fell into the "damaged sanctum → offer re-scaffold" fallback — a
fresh empty sanctum that would orphan the user's real `index.md` memory. Nothing
auto-migrated.

Now:

- **`pre-activate.py` distinguishes four sidecar states** instead of a single
  first-run boolean: `absent` (no dir → genuine first run → scaffold), `v1` (dir
  with the old `index.md`, no v2 markers → needs migration), `v2` (`MEMORY.md`
  present → normal load), and `damaged` (dir with neither `index.md` nor
  `MEMORY.md` → re-scaffold fallback). It emits `sidecar_format` and
  `needs_migration` in its JSON. `first_run` is retained for back-compat (it
  equals the `absent` case).

- **On first activation after updating, Mac auto-detects the pre-v2 store and
  upgrades it backup-first.** Interactive: Mac tells you he found a memory store
  from a previous version and offers to upgrade it ("want me to upgrade it now?
  I'll back it up first"); on yes he runs the upgrade and tells you where the
  backup landed. Headless: the upgrade runs automatically (backup-first, no
  prompt) before routing.

- **The upgrade is backup → migrate → verify → swap, with abort-on-loss.**
  `migrate-sidecar-to-v2.py --in-place` copies the live sidecar to a timestamped
  `.sidecar-backup-pre-v2-{YYYYMMDD-HHMMSS}/` directory **and** a matching
  `.tar.gz` before touching anything, migrates into a temp staging dir, and runs
  the content-accounting verify. It only swaps the new layout into the live
  location if verify passes with **all** source content present. If verify can't
  account for any content, it ABORTS — no swap, the original is left fully intact
  (Law 3: never lose content). It's idempotent: an already-v2 store is a no-op, an
  absent sidecar is a no-op, safe to re-run.

- **Rollback is trivial:** restore the timestamped backup directory (or extract
  the tarball) over `band-manager-sidecar/`. Both live right next to the sidecar
  under `_bmad/_memory/`.

### Compatibility notes

- **`docs/` files are unchanged and fully compatible.** Band profiles, the
  songbook, the voice-context file, `mac-preferences.md`, playlists, and WIPs all
  live under `docs/` and are untouched by the sanctum migration — the upgrade only
  reshapes the memory store under `_bmad/_memory/band-manager-sidecar/`.

- **An old portable-sync archive unpacked on the new version is also caught.** If
  you unpack a pre-v2 sync archive (its sidecar is in the v1 layout), the v1 store
  is detected and migrated on the next activation, the same backup-first way —
  nothing special to do.

### What to verify after upgrade

Once Mac reports the upgrade is done, the store should come up clean:

- `python3 scripts/validate-sidecar.py` → **PASS** (no errors against songbook /
  band-profile ground truth).
- `python3 scripts/check-memory-health.py <sanctum-path>` → **GREEN** (file sizes
  within v2 thresholds).

If anything is off, your original store is in the timestamped backup — restore it
and report the issue.

## [1.8.3] - 2026-06-08

### Highlights

A tooling patch from a production session: a lyric-transformer section-tag fix that was breaking song structure, plus a new genre-coverage index that grounds "what has this band done / what's actually fresh" in a maintained source of truth instead of the agent's memory.

### Lyric Transformer — intensity words are NOT section tags (`[Heavy]` intro-skip fix)

Added to `src/skills/suno-lyric-transformer/references/metatag-reference.md`. A production session surfaced that `[Heavy]` — an intensity/feel word used as a section header — is not a recognized Suno section tag and **mis-parses the song structure**: Suno skipped the `[Intro]` entirely and started on the `[Heavy]` section on multiple generations. The transformer's validator (`validate-lyrics.py`) had flagged `[Heavy]` as unrecognized on every build, but the flag had been overridden because the tag once appeared in an older songbook entry. Changing it to `[Verse]` made the structure parse correctly.

The rule added: intensity/feel words (`[Heavy]`, `[Loud]`, `[Soft]`, `[Quiet]`) are never section tags — carry the intensity via descriptor tags (`[Energy: ...]`, `[Vocal Style: ...]`) on a recognized section, or use `[Bridge]` when the section needs to be harmonically/energetically new. **If the validator flags a section tag as unrecognized, it is invalid — map it to a recognized tag; do not override the flag because it appeared in an old entry.**

### New — `genre-coverage.py`: per-band genre coverage index

Added `src/skills/suno-agent-band-manager/scripts/genre-coverage.py`. Generates a per-band coverage map (`docs/{band}-genre-coverage.md`) of genre anchors AND artist/reference territory, derived from every published style prompt **and the band-profile catalog** (`reference_tracks` + per-song `genre_applied`) with hard filters against stat/lyric noise. The point: ground every "X is fresh / never done / let's add some variety" claim in a maintained, source-derived index instead of the agent's memory — which had repeatedly produced wrong novelty claims (asserting a genre was new to a band when the catalog already covered it under an artist label, e.g. "90s alt" living as Counting Crows / Wilco). Regenerate on every publish, alongside the playlist sequencing companion.

## [1.8.2] - 2026-06-07

### Highlights

A slider-discipline patch for the Style Prompt Builder. A production session surfaced the builder anchoring its Weirdness / Style Influence recommendations to a band profile's stored `sliders:` default instead of choosing per-song from slider behavior — which defeats the entire purpose of the sliders as the per-song differentiator.

### Style Prompt Builder — sliders are a per-song decision, not a profile default (fix)

Added to `src/skills/suno-style-prompt-builder/references/model-prompt-strategies.md` (Slider Guidelines). During a metal-lane build, the builder recommended Weirdness 55 by reasoning *"above the profile's 45 default"* — anchoring to the band profile's stored slider value rather than the song's needs. The song was a dissonant, harmonically-locked, counter-genre piece that actually wanted Weirdness ~75: high enough to stop Suno normalizing the dissonance back toward polished heaviness (the documented default-Weirdness counter-genre behavior), capped under the 80 structural-breakdown cliff to protect a load-bearing `[End]`. The user's direction was emphatic: never rely on a presumed band default — the sliders are where per-song differences get made, and they are meant to be used.

The rule: a band profile's stored `sliders:` values (if any) are a weak fallback for a bare Demo only — never the per-song anchor, and never a baseline to nudge up/down from. For every real song, Weirdness and Style Influence are chosen fresh from the slider-behavior table + song type + counter-genre needs, justified by what each slider actually does. Audio Influence remains the one slider commonly left at a standard value (~25% for Personas).

Known follow-up (not in this patch): band profile YAMLs that carry stale `sliders:` defaults (e.g. a stored `weirdness: 45` in a catalog that actually runs 55–75) should be corrected via the band profile manager so they stop misanchoring future builds.

## [1.8.1] - 2026-05-08

### Highlights

A discipline-rule patch. Two new rules added to the agent's creed after production sessions surfaced two distinct corruption pipelines for durable files. Both rules are sister disciplines to the existing Workshop Capture Discipline (v1.8.0) — same family of fidelity rules, different triggers.

### Hedge Preservation Discipline — Match the User's Certainty Level, Don't Promote It (NEW behavioral rule)

Added to `src/skills/suno-agent-band-manager/references/creed.md` after a sixth-instance discipline failure 2026-05-08. A user shared a hedged production observation — in shape, *"it seemed like the hyphenated form was more consistent at holding that as a longer note."* Two hedges in one sentence (SEEMED, plus MORE CONSISTENT, comparative). The agent captured it into a durable findings file as *"the hyphenated form DOES hold the vowel… reliably worked"* — promoting both hedges to firm assertions in a single summarization pass. The user caught the promotion, and the deeper pattern behind it: summarization that firms up hedged language is not helpful polish, it is a change of meaning, and users who communicate precisely experience it as a recurring friction.

The rule preserves the user's hedge level verbatim when reflecting back, summarizing, or capturing to durable file. Hedges (*seems to*, *appears to*, *more consistent*, *in cases like*, *sometimes*, *my impression is*) are scope markers, not politeness markers — promoting them changes the meaning. The mechanical step before any durable write: identify each hedge in the source language, confirm the destination text preserves each hedge verbatim. **Quote rather than paraphrase** when capturing user observations; verbatim quotes inside formatted blocks with date attribution let the user's certainty level travel through quotation losslessly.

A module-wide audit pass fixed approximately 33 hedge-promotion findings across 18 files (songbook entries, dossier preamble, sidecar narrative, the voice-context file, suno-production-patterns, model-prompt-strategies, metatag-reference). Notable corrections:

- **Bass-forward Suno limitation reframed** from categorical *"Suno cannot reliably produce bass-forward rock or metal"* to scoped *"On Suno v5.5, our prompt approaches have not produced bass-forward rock or metal mixes — whether this is a model-level limitation or a prompt-strategy limitation we haven't cracked is not yet established."* The scoping came from the user's own hedged phrasing — that it *seemed*, at least on v5.5, that bass-forward never worked with the prompts tried, and that this was all that could reliably be said. Same scoped wording propagated across all module locations for consistency.
- **Dossier preamble rewritten** to declare every entry's top-block as Mac synthesis by default (3-tier authority hierarchy mirroring the creed). Higher-leverage than annotating ~25 individual entries with "Mac reading:" prefixes.
- **N=1/N=2 promotions softened** catalog-wide: "CONFIRMED" → "single-song observation," "validated" → "working hypothesis," "always include" → "default ingredient," "the rule" → "tendency observed."
- **Corrected thematic framing propagated** to both bands' versions of one track (an agent-authored misread had been overriding the writer's own framing).
- **Dossier corrections propagated verbatim** (speakers / letters / title-as-metaphor) into both bands' songbook entries for a second track.
- **Affirmation-theme paragraph added** to a third track's entries, correcting a "regret-shaped" misread.
- **Verbatim/synthesis split** applied to a fourth entry, with "Mac reading:" attribution separating agent interpretation from the writer's words.

### Document State Marker Discipline — Top-of-File Pointers Must Reflect Current State (NEW behavioral rule)

Added to `creed.md` as a sister rule to Workshop Capture Discipline after surfacing on a second machine following a sync. The recovery pass wrote seven verbatim workshop swings into that song's WIP fragments.md` under a properly-labeled new section. Workshop Capture Discipline was satisfied — the verbatim content was there, fully labeled, with critique. But the file's top-of-file structure still carried `## Architecture committed` and `## Current draft` as authoritative live-state labels for the older session's material. When a fresh Mac opened the file after sync, it read top-down, hit those labels as authoritative, treated those sections as the workshop's current state, and never scrolled past them to find the recovered swings. The user reported: *"the top of the file has 'current draft' with the information it last had that your swings section was not labeled in a way where it would bother looking past the 'current draft' section."*

The corrected understanding: Workshop Capture is necessary but not sufficient. Saving verbatim content is a different operation from updating the structural pointers that tell readers where the verbatim content lives. Both must happen in the same edit. The mechanical step: identify all top-of-file state markers, relabel each as superseded with a pointer to the active section, OR relocate the label to the new active section, OR add a top-of-file callout pointer. Verify with a fresh-reader test — re-read the file from line 1 as if you've never seen it before; if you reach the new active material without being misled, done.

The affected WIP file was restructured per the new rule as part of this patch: `## Architecture committed` → `## Architecture committed (earlier session — superseded; preserved for reference)`; `## Current draft` → `## Earlier draft (superseded — see the later session section below for the active workshop state)`; top-of-file callout block added pointing at the active section.

### Why both rules matter

Workshop Capture (v1.8.0), Hedge Preservation, and Document State Marker form a three-rule family protecting durable-file integrity. Workshop Capture says *save the verbatim content to the durable file.* Hedge Preservation says *preserve the user's certainty level when capturing observations.* Document State Marker says *and update the structural pointers so the verbatim content is findable.* All three fire on different triggers and check different things, but they're the same family of fidelity rules. Each rule was added after a specific documented failure case in production. Together, they close three of the failure modes that turn a durable workshop or reference file into a corrupted record over time.

## [1.8.0] - 2026-05-06

### Highlights

A consolidation release. Three months of post-v1.7.2 work bundled together: the multi-machine audio drift class fully closed (manifest tooling shipped + robustness pass after production false positives), the Suno-doesn't-actually-shift-tempo foundational principle propagated through the prompt + lyric reference docs, a sweeping module reference cleanup that fixed eight propagation gaps and removed seventeen narrative-cruft passages, and a new **Thematic Discipline** rule across the agent's creed and the playlist sequencing methodology that forbids inferring song themes from titles or fragments — read the full songbook entry or don't make the claim.

### Thematic Discipline — Read the Songbook Before Making Thematic Claims (NEW behavioral rule)

A new mandatory discipline added to two reference docs after a production session surfaced a pattern of inverted thematic reads from title/fragment inference. Mac kept making placement recommendations and thematic-cluster claims based on what songs *seemed* to be about from their titles, surface imagery, or lyric fragments pulled out of context — and getting them inverted at high rates. Most embarrassing example: pulling a single "I never made it big"-shaped line from a track and labeling it "regret-shaped" when the song's full statement was the OPPOSITE — pride in the choice, an affirmation whose title means "I'd be damned if I DIDN'T live this way."

Other documented inverted reads now in the discipline rule as warning examples (titles genericized for the public repo — the rule carries illustrative title/meaning pairs rather than catalog specifics):
- A title suggesting regional decline → actually a moral-complicity metaphor
- A title suggesting funeral weight → actually a theatrical horror piece
- A title suggesting cemetery imagery → actually narrative misdirection, where the loss is a departure rather than a death
- A title suggesting observation → actually a contentment thesis
- A title suggesting longing → actually a legacy concern

The two doc updates:

- **`src/skills/suno-agent-band-manager/references/creed.md`** — new "Thematic Discipline" section after Research Discipline. Loaded on every Mac activation. Forbids title/fragment inference. Lists documented inverted-read examples. Mandatory rule: "if there isn't time to read the songbooks properly, there isn't time to make the thematic claim."
- **`src/skills/suno-feedback-elicitor/references/playlist-sequencing-methodology.md`** — added MANDATORY thematic-verification step (new step 4 in the playlist review process) and full "Thematic Verification" section with the same documented misreads + Mac discipline rules. The methodology already named theme as a placement variable; this addition makes Mac actually verify the theme by reading instead of inferring.

**Why it matters:** poets don't telegraph. The songbook entry — which carries the lyrics in full context, the writer's stated intent, and the catalog notes — is the authoritative source for what a song does. A title or a fragment is a bad summary, and surface inference produces wrong reads at high enough rates to need a hard rule.

### Module Reference Documentation Cleanup — Update Gaps + Leanness Pass

A `/bmad-module-builder validate` audit pass found eight propagation gaps where upstream corrections hadn't reached all downstream reference docs, and a systemic pattern of narrative cruft ("Why this file exists" subsections, post-correction residue, supersession framing) that read more like commit messages than operational reference. Fixed in a single pass.

**Update gaps closed:**

- **Voice Gravity → Voice-Character correction propagation** — the v1.7.0 correction (`Voice clones don't carry trained genre gravity; they capture vocal character that Suno adapts to the genre prompt`) had landed in `model-prompt-strategies.md` but missed `profile-schema.md`, where the band-profile-creation guidance was still emitting the retracted "trained genre gravity" framing into every new band profile. Profile-schema's six Voice-aware rules rewritten to use the corrected mechanic. Residue references in `creed.md` ("Voice Gravity rules" → "Voice-Character rules") and `refine-song.md` ("voice gravity setting" → "Voice character settings") corrected too.
- **Feedback-elicitor coverage of v1.7.1+v1.7.2 audio-analysis evolution** — the JSON archive layer + companion auto-refresh (v1.7.1) and the audio-files-manifest + verify-audio-files multi-machine drift tooling were silent in this skill's own docs even though the scripts live inside it. Added to `SKILL.md` Scripts section, `references/README.md` Scripts table, and `references/gemini-audio-analysis.md` librosa-script invocation guidance.
- **Tempo-shift finding propagation** — the Suno-doesn't-actually-shift-tempo principle (now in `metatag-reference.md` and `model-prompt-strategies.md`) was missing from `suno-parameter-map.md`, `suno-style-prompt-builder/SKILL.md`, and `SUNO-REFERENCE.md`. Added.
- **`create-song.md` Parallel Execution Pattern** — flipped to Agent-primary per the v1.7.0 creed update. Skill tool removed as primary because Agent is the correct tool for headless skill invocation (context isolation requirement for Step 4 — Suppress intermediate skill output).

**Leanness pass — narrative cruft removed across multiple files:**

- "Why this file exists" / "Why this convention exists" subsections in `profile-schema.md` and `reconcile.md` removed. The schema and the convention itself are the existence proof; self-justification adds narrative without action.
- Post-correction residue ("a prior version of this doc said X, but that was overstated") in `model-prompt-strategies.md` and `metatag-reference.md` removed. Reference docs should describe what IS, not the journey.
- Supersession framing ("this supersedes earlier guidance") restructured to keep the diagnosis without the commit-message frame.
- "Last validated" change-history enumerations in `model-prompt-strategies.md` and `suno-parameter-map.md` trimmed.
- Audit meta-commentary in `save-memory.md` ("This audit should normally find nothing" / "Layer 1 of the WIP-sync fix" jargon) replaced with one-line action.
- Trailing observation-date narrative in `creed.md` removed.

Plus: the agent-internal `references/README.md` ASCII architecture chart converted to mermaid (matching the top-level README's mermaid conversion). 25 edits across 14 files; 0 findings on re-validation.

**Why this matters for the marketplace install:** the corrections that landed upstream weren't reaching every downstream doc; new band profiles were still being created with retracted Voice Gravity framing. Single-pass cleanup propagates everything correctly across the module's reference layer.

### `verify-audio-files.py` — Robustness improvements (v1.2.0)

Two robustness improvements after production use on a multi-machine multi-band project surfaced false positives.

**Filename normalization (v1.1.0):** Pure string-equality matching against manifest filenames produced false positives when the same audio existed under different filename conventions across machines — `Foo.mp3` vs `Foo-Redux.mp3` vs `Foo (NSFW).mp3`, em-dash vs ascii hyphen vs equals-sign-as-separator, repeated underscore-hyphen runs. Verifier now normalizes filenames for fuzzy song-identity matching (strips version qualifiers like `-Redux` / `-v2` / `-alt`, parentheticals, normalizes unicode dashes/equals, collapses repeated separators, lowercases). Band suffixes are explicitly NOT normalized away because they distinguish different bands' gens of the same poem (e.g. `Song Title.mp3` from one band vs `Song Title-Acoustic.mp3` from another are different audio files of the same lyrics). When a fuzzy match is used, the result includes `filename_variant: true` and a `local_filename` field so users can choose to standardize.

**Size tolerance (v1.2.0):** Suno's MP3 downloads carry per-download ID3 metadata variance (timestamps, cover art presence, encoded-by strings) that produces small byte differences across machines and download events even for the SAME audio gen. Production-confirmed 2026-05-02: fresh re-downloads from Suno of the same canonical gens still differ from the canonical-machine manifest by ±44 to ±500 bytes for most tracks. Without tolerance, every track flagged as `size_mismatch` after sync. New `--tolerance-bytes` flag (default 1024) absorbs this metadata noise; matched entries within tolerance include a `delta_bytes` field and `within_tolerance: true` so the variance is visible without escalating to mismatch. Real different gens typically differ by tens of KB or more (cover art differences register around 10-60KB; full re-renders register much larger).

**Net effect on a real project (66-file catalog):** Without v1.1+v1.2 fixes, `verify-audio-files.py` reported 28 size_mismatches + 6 missing + 5 extras (false-positive heavy). With both fixes: 4 real size_mismatches + 1 missing + 2 extras. The 4 remaining mismatches are real different gens worth surfacing; the 1 missing is a deliberately-not-on-this-machine file; the 2 extras are stale local files superseded by re-downloads at different canonical filenames. Substantially less noise; substantially more actionable.

### Multi-Machine Audio File Verification — `audio-files-manifest.py` + `verify-audio-files.py`

Closes the multi-machine audio drift class observed 2026-04-29: one machine's local copy of a track analyzed as 4:34 / C minor / 143.55 BPM while the version published from the other machine was 3:49 / D# minor / 95.7 BPM — a different generation under the same canonical filename. Audio MP3s are too large to ship in the portable-sync archive (small-files tar.gz), so they stay machine-local; this means two machines can have different audio for the same playlist filename without anything detecting it. v1.7.1's per-song JSON archive layer can surface mismatches once both machines have analyzed every song, but creating those archives is on-demand and the JSONs themselves don't carry a file-identity field.

Two new scripts in `src/skills/suno-feedback-elicitor/scripts/`:

- **`audio-files-manifest.py`** — generates `docs/audio-files-manifest.yaml` with `name + size_bytes + mtime_iso` for every audio file in `docs/audio/`. Default output is YAML to disk; `--stdout` prints to stdout, `--format json` outputs JSON, `--audio-dir`/`--output` accept overrides. Run on the canonical machine after publishes/regens. Manifest travels in the portable sync archive (small, well under 100 KB even for hundreds of tracks).

- **`verify-audio-files.py`** — reads `docs/audio-files-manifest.yaml`, walks `docs/audio/`, reports three failure modes as JSON: `missing` (manifest entry has no local file), `size_mismatch` (local file exists but bytes differ — different gen), `extra` (local file with no manifest entry — orphan/abandoned gen). Optional `--playlist-context` flag joins per-band playlist YAMLs in to enrich each mismatch entry with playlist position so the report can be presented in playlist order. Exit code 0 if all match, 1 if mismatches detected, 2 on errors.

**Why size, not hash:** size is fast (single `os.stat`, no read), and Suno gens are byte-for-byte non-deterministic across re-encodings — file size is a high-confidence mismatch detector for the "different gen of same song" case without the cryptographic-checksum overhead. We don't need a security guarantee; we need a reliable "did the audio change?" signal.

**Why not extend per-song JSON archives with file size:** that path requires every song to have an existing per-song JSON, which currently gets created only on-demand when a song is analyzed (one of 64 LV+SF tracks has a per-song JSON locally). A separate single-file manifest is simpler to bootstrap and verify against, and it doesn't depend on having previously run deep analysis on every track.

`portable-manifest.example.yaml` updated with `docs/audio-files-manifest.yaml` in the playlist-artifacts section so users adding the multi-band patterns also pick up the audio manifest pattern.

**Workflow:**
1. On canonical machine (whichever has the latest published audio after each publish/regen): `python3 audio-files-manifest.py PROJECT_ROOT`
2. Pack portable sync — manifest travels with it
3. On non-canonical machine after unpack: `python3 verify-audio-files.py PROJECT_ROOT --playlist-context`
4. Report lists which files are missing, wrong-gen, or extra; user re-downloads the wrong-gen files from Suno

### `portable-manifest.example.yaml` — Updated for v1.7.1 + v1.7.2 file patterns

The example manifest now suggests per-band playlist YAML pattern, per-band sequencing companion pattern, and the v1.7.1 audio-analysis JSON archive directory in its commented-out playlist artifacts section. Users who copied earlier versions of the example to their own `portable-manifest.yaml` should review the updated example and add the new patterns — without them, the per-band YAMLs (v1.7.2), the auto-refreshed sequencing companions (v1.7.1+v1.7.2), and the JSON archives (v1.7.1) won't sync between machines and you'll see the same drift class the architecture was designed to fix.

The new generic patterns (`docs/*-playlist.yaml`, `docs/*-playlist-ordering.md`, `docs/*-playlist-sequencing.md`, `docs/audio-analysis/**/*.json`) work for any current or future band — no need to enumerate each band by name.

### Suno Knowledge — Foundational Principle: Suno Does Not Actually Shift Tempo Within a Song

Production-confirmed 2026-04-29 across multiple catalog tracks whose style prompts explicitly requested "tempo changes" or "tempo shifts". librosa-measured BPM is steady end-to-end despite clear felt-shifts between lucid and dense sections. **What Suno actually produces** when a prompt asks for tempo shifts is **arrangement-density variation** — instrumentation pullback to create a halftime *feel*, compression to create a double-time *feel* — not actual BPM changes. The underlying tempo stays absolutely constant.

This refines existing guidance that already documents "Suno delivers a single steady BPM per song" by making the foundational claim explicit: **"tempo changes" / "tempo shifts" in style prompts are arrangement directives, not tempo directives.** The practical implication is that prompt builders and lyric transformers should plan for one underlying BPM per song and use rhythm nouns + density framing to vary perceived feel within that fixed grid.

- **`src/skills/suno-lyric-transformer/references/metatag-reference.md`** — added a "Foundational principle" paragraph in the Tempo Control section explicitly framing this. Adds production-confirmation reference and points to the `audio-analysis-reference.md` Felt BPM Corrections table for catalog examples.
- **`src/skills/suno-style-prompt-builder/references/model-prompt-strategies.md`** — extended item 15 (Perceived tempo is controlled through lyrics) with the same foundational-principle framing and the practical implication that "tempo changes" in a style prompt is an arrangement directive, not a tempo directive.

### Net effect of v1.8.0

Multi-machine projects can now reliably detect audio drift after sync (manifest tooling + robustness). The Suno-doesn't-actually-shift-tempo principle is propagated everywhere it's relevant. The module's reference docs are aligned across upstream corrections — no more orphaned retracted framings. And Mac has a hard rule against surface-inference of song themes. The module ships with a tighter, more honest reference layer.

---

## [1.7.2] - 2026-04-29

### Multi-Band Architecture — Per-Band Playlist YAML as Single Source of Truth

Closes a multi-band drift problem discovered while reviewing a project's second band's playlist: the first band had a per-band playlist YAML as its single source of truth, but the second band never had one. LV's track sequence got duplicated across the band profile YAML's `playlist:` block, voice-context narratives, sidecar references, and was different in each location — drifting independently as new tracks published. The module convention had not picked a winner; per-band YAML was the right answer but wasn't documented or scaffolded.

A second symptom: `playlist-sequencing-data.py --companion` wrote to a single global path `docs/playlist-sequencing-data.md`, so running the script for two different bands meant the second run overwrote the first.

A third symptom: project-specific band names were hardcoded in `validate-sidecar.py` and `regenerate-index-sections.py` band-display lookups — module users with different band names would not see correct output.

### Added — Module Code

- **`src/skills/suno-band-profile-manager/scripts/scaffold-playlist.py`** (new) — bootstraps a `docs/{band-slug}-playlist.yaml` for a band. Default mode writes an empty template; `--from-songbook` pre-populates track names from the band's existing songbook entries (audio filenames left as TODO). Solves the multi-band onboarding gap for both new bands (created via the profile manager) and existing bands (which can self-heal if they pre-date this convention).

- **`src/skills/_shared/companion_writer.py`** — canonical companion path resolution becomes per-album for scripts whose output is per-album (currently `playlist-sequencing-data`). `CANONICAL_COMPANION` entries can now be either a fixed string (catalog-wide scripts) or a callable that takes the album name and returns the path. `resolve_companion_path()` accepts an optional `album` argument; passes it to the callable. Apostrophe-aware slugify handles names like "Rider's Hymn" → `riders-hymn`.

- **`src/skills/_shared/json_archiver.py`** — `_slugify()` strips apostrophes (straight + curly) before the alphanumeric replace so a name like "Rider's Hymn" → `riders-hymn` instead of `rider-s-hymn`.

- **`src/skills/suno-feedback-elicitor/scripts/playlist-sequencing-data.py`** — passes album name to `resolve_companion_path()`. Companion now writes to `docs/{band-slug}-playlist-sequencing.md` instead of the single global `docs/playlist-sequencing-data.md`. Multiple bands no longer overwrite each other.

- **`src/skills/suno-band-profile-manager/scripts/validate-profile.py`** — adds a check: if the band has any songbook entries at `docs/songbook/{band-slug}/`, then `docs/{band-slug}-playlist.yaml` MUST exist (helpful fix message points to scaffold-playlist.py). Also flags the deprecated in-profile `playlist:` block with a migration message. Bumped to v2.1.0.

- **`src/skills/suno-agent-band-manager/scripts/validate-sidecar.py`** — band-name → slug mapping is now derived dynamically from `docs/band-profiles/*.yaml` files at runtime instead of a hardcoded dict. Generic across projects.

- **`src/skills/suno-agent-band-manager/scripts/regenerate-index-sections.py`** — same fix: replaced hardcoded `BAND_DISPLAY` dict with a runtime `band_display_map(project_root)` function that derives display names from band profile YAMLs. Falls back to a Title-Cased version of the slug when a profile is missing or doesn't carry a `name:` field.

### Added — Module Documentation

- **`src/skills/suno-band-profile-manager/references/profile-schema.md`** — new "Per-Band Playlist YAML" section documents the file convention (`docs/{band-slug}-playlist.yaml`), schema (album + tracks: name, file), bootstrapping via scaffold-playlist.py, auto-creation expectation on band profile creation, deprecation of the in-profile `playlist:` block, and workflow rules (publish/reorder/remove all touch this file in same write batch).

- **`src/skills/suno-band-profile-manager/SKILL.md`** — band creation flow now explicitly includes the playlist YAML scaffolding step ("Scaffold the per-band playlist YAML in the same write batch").

- **`src/skills/suno-feedback-elicitor/references/playlist-sequencing-methodology.md`** — added "Per-Band Playlist YAML" section establishing the canonical input file convention, scaffolding command, and per-band auto-output paths.

- **`src/skills/suno-agent-band-manager/references/capabilities.md`** — added a "Per-band playlist YAML convention" subsection clarifying that multi-band projects keep each band's playlist independent at `docs/{band-slug}-playlist.yaml` and produce per-band auto-outputs that don't collide.

- **`src/skills/suno-agent-band-manager/references/reconcile.md`** — authoritative source table updated: playlist order & track numbers authoritative source becomes `docs/{band-slug}-playlist.yaml` (was: ordering doc). Stale-reference search location list now explicitly includes the canonical YAML, the script-generated companion, and notes the band profile YAML must NOT carry a `playlist:` block.

- **`src/skills/suno-agent-band-manager/references/save-memory.md`** — passive "did the playlist YAML get updated" check converted to enforced "REQUIRED, not optional — the per-band playlist YAML is the single source of truth for the band's sequence; not updating it means the next session pulls a stale playlist."

- **`src/skills/suno-agent-band-manager/references/creed.md`** — new **Multi-Band Discipline** principle: each band has exactly one canonical `docs/{band-slug}-playlist.yaml`; all other playlist references derive from or reference this file rather than duplicating its track list. Activation-loaded for Mac so the rule fires on every session.

### Why two releases in two days

v1.7.1 (yesterday) shipped JSON archives + auto-refreshing companion docs to close one drift class (script output never written back to canonical companion). The fix worked for single-band projects but exposed a multi-band class: companion paths weren't per-album, and the broader convention question (should each band have its own playlist YAML, and how does a new band get one?) wasn't answered. v1.7.2 closes that gap structurally rather than waiting until accumulating more entries.

---

## [1.7.1] - 2026-04-29

### Audio Analysis — Persistent JSON Archives + Auto-Refreshing Companion Docs

Closes a long-running drift problem where audio-analysis script output never made it back to the canonical companion `.md` files. Sessions ran `playlist-sequencing-data.py` / `batch-full-analysis.py` / `analyze-audio.py`, used the JSON for the immediate question, and never refreshed the human-readable summary docs. Sync-archive carried the stale `.md` files between machines, so a fresh laptop session would pull a version of "the catalog state" months out of date and have to re-run analyses that had already been done. Today's desktop session diagnosed this when `docs/playlist-sequencing-data.md` was 35 days old and missing all four 2026-04-29 SF regens.

**Two new layers, both default-on:**

1. **JSON archive layer** — every analysis script now writes its full structured output to a persistent path under `docs/audio-analysis/`. The archives are the durable raw-data layer; future sessions can read the archive directly instead of re-running the script to ask a different question of the same audio. Layout:

   ```
   docs/audio-analysis/
     songs/<song-slug>.json          ← audio-deep-analysis.py per-song archive
     playlists/<album-slug>.json     ← playlist-sequencing-data.py per-playlist archive
     catalog/<YYYY-MM-DD>-summary.json   ← analyze-audio.py dated catalog snapshot
     catalog/<YYYY-MM-DD>-deep.json      ← batch-full-analysis.py dated catalog snapshot
   ```

2. **Companion `.md` auto-refresh layer** — every analysis script that has a canonical summary doc now refreshes it automatically. The doc is rewritten between `<!-- AUTOGEN-START: ... -->` / `<!-- AUTOGEN-END -->` markers; hand-curated content outside the markers (e.g. the Felt BPM Corrections + LLM BPM Comparison sections in `docs/audio-analysis-reference.md`) is preserved across refreshes. Title + generation timestamp live inside the markers and refresh with each run.

Both layers default ON. Pass `--no-archive` to skip the JSON write; `--no-companion` to skip the MD refresh; `--archive PATH` / `--companion PATH` to override the canonical paths. JSON-to-stdout still works for piping/Skill-based callers — archive + companion happen IN ADDITION.

### Added — Module Code

- **`src/skills/_shared/companion_writer.py`** — marker-based MD-companion-file refresh helper. Provides `update_companion()` that writes new content between AUTOGEN markers, with three modes: `created` (file didn't exist, created with markers), `refreshed` (file had markers, content between them replaced, hand-curated sections outside markers preserved), `wrapped` (file existed without markers, existing content preserved below the new AUTOGEN block as a one-shot migration).

- **`src/skills/_shared/json_archiver.py`** — JSON archive writer for analysis output. Provides `write_archive()` + `archive_path()` + `resolve_archive_arg()` for the per-script flag handling. Knows the canonical archive layout under `docs/audio-analysis/{songs,playlists,catalog}/`.

- **`--archive` and `--companion` flags** added to four analysis scripts in `src/skills/suno-feedback-elicitor/scripts/`:
  - `playlist-sequencing-data.py` — archive at `docs/audio-analysis/playlists/<album>.json`, companion at `docs/playlist-sequencing-data.md`
  - `batch-full-analysis.py` — archive at `docs/audio-analysis/catalog/<YYYY-MM-DD>-deep.json`, companion at `docs/catalog-analysis-report.md`
  - `analyze-audio.py` — archive at `docs/audio-analysis/catalog/<YYYY-MM-DD>-summary.json`, companion at `docs/audio-analysis-reference.md` (preserves hand-curated Felt BPM + LLM Comparison sections)
  - `audio-deep-analysis.py` — per-song archive at `docs/audio-analysis/songs/<song-slug>.json` (no companion — there's no aggregate doc for per-song deep analysis)

  Each flag accepts `--archive` / `--companion` (use canonical path), `--archive PATH` / `--companion PATH` (use explicit path), or `--no-archive` / `--no-companion` (skip).

### Suno Knowledge — Production-Tested Findings (folded upstream)

Findings from 2026-04-28 and 2026-04-29 production sessions folded into module reference docs:

- **`model-prompt-strategies.md` → "Brass-Out-At-Outro Limitation"** (new subsection under Three-Phase Dynamic Arc). Documents the platform limitation: brass-fade-out instructions in section tags or style prompts are unreliably honored for brass-band-fusion genres across both v5 Pro and v5.5 Pro. Two production tests on the same source song (SF swamp-metal funk-fusion 2026-03-23 + LV Galactic-style modern NOLA funk-rock-brass fusion 2026-04-28) confirmed identical failure mode despite v5.5 Pro's improved prompt accuracy + in-bracket per-section instrumentation tags + stacked absence descriptors. Pure prompt-side techniques cannot reliably engineer brass-fade-out for brass-band-fusion genres. **Tier-availability correction (2026-04-29):** Initial framing claimed Replace Section was Studio-only — that was wrong. Replace Section IS available at Pro tier in the Legacy Editor / Song Editor, but with documented quality limitations (melody drift on long sections, audio degradation when chained, no prior-gen reuse, best on single-line/short-phrase spots) that make it an unreliable fallback for the brass-out outro use case specifically. Premier (Suno Studio) tier offers more surgical tools (12-track stem extraction, Remove FX, Quick Replace variants) but is the $24/mo upgrade. Architects-around guidance + 8th LV dynamic archetype emergence noted.

- **`model-prompt-strategies.md` → "Brass-Band Gravity — Aggressive Counter-Emphasis Required"** (new subsection under First-Genre Dominance). Documents that brass-band genre gravity is exceptionally strong — single-mention guitar/rhythm-section descriptors get buried in observed gens even when present in the critical zone. Production-confirmed pattern table shows progressive counter-emphasis attempts; only "Guitar-driven" framing + multiple explicit guitar mentions in the critical zone (3 mentions in 200 chars) successfully surfaces guitar in the mix. Counter-intuitive guidance: this LOOKS like over-correction but is the right level for brass-band gravity specifically.

- **`gemini-audio-analysis.md` → Camelot framework limitations** (expanded DJ Harmonic Mixing subsection). Documents that Camelot perfection is NOT a comprehensive transition-smoothness measure — it tracks key relationships only and does not capture tempo gaps, genre/style register, energy/dynamic level, or production aesthetic. Production-confirmed (a placement decision, 2026-04-28) where "Camelot-perfect" placement options were rejected in favor of a Camelot-rougher position because the listening experience was less jarring. Practical placement-evaluation rule: describe the listening experience as the primary criterion; Camelot is one input among many; flag tempo / genre-register / energy gaps explicitly when significant. Camelot is reliable for same-genre / same-tempo placements but breaks down when other dimensions diverge.

- **`STUDIO-EDITOR-REFERENCE.md` → Replace Section transition-seam quality limitation** (new "Production-Tested Limitation" subsection). Documents that even at Replace Section's documented sweet-spot scale (single-word / short-phrase target), the operation can produce audible transition seams at the section boundaries. Production-confirmed 2026-04-29 (a single-word `-ing` suffix fix): both returned variations correctly fixed the targeted word but both produced obviously audible joins where new replacement section met surrounding original audio. Replace Section's localized-fix value is bounded by transition-quality, not just section size. Practical takeaway: evaluate transition smoothness alongside content correctness; if seams are obvious, fall back to Cover or full re-gen with phonetic anchor (which produce single-coherent audio without seams). Also notes 4 credits / 2 variations observed in production vs 5 credits in Suno's documentation (verify current cost via UI).

- **`metatag-reference.md` → Mid-Word Vowel Anchoring with English-Word Fragments** (new subsection under Pronunciation / Phonetics). Documents the technique of respelling only the broken syllable of a mispronounced word with an unambiguous English-word fragment that encodes the target vowel sound. Distinct from Stretched Words guidance (which covers dramatic vowel elongation); this covers non-stretched mid-word fixes for normal-tempo delivery. Production-confirmed 2026-04-29 on a track containing a Latin phrase — `ad infinitum` → `ad in-fih-nigh-tum` rendered correctly with the long-i sound coming from the English word `nigh` (rhymes with high/sigh/thigh). Lowercase `nigh` verified working in actual gen. Subsection includes a vowel-anchor catalog (long-i / long-a / long-o / long-e / long-u variants), how-to-apply steps, and a capitalization clarification (ALL CAPS on a phonetic-anchor syllable adds loudness, not different pronunciation — `nigh` and `NIGH` are pronounced the same).

---

## [1.7.0] - 2026-04-26

### Script Reorganization + Portable Behavioral Preferences + Suno Knowledge Doctrine Fixes

Two structural threads land in this release:

1. **Script reorganization** addressing community-marketplace feedback ([bmad-code-org/bmad-plugins-marketplace#7](https://github.com/bmad-code-org/bmad-plugins-marketplace/pull/7)). Previously the module had a top-level `scripts/` folder with six scripts that didn't follow the BMad plugin install convention — skills land at `.claude/skills/{skill-name}/`, but top-level `scripts/` had no install path. Investigation showed that 4 of the 6 scripts are agent-skill-internal in practice (only ever invoked from within `suno-agent-band-manager`'s flow) and were never truly "shared" — they had simply not been placed inside the skill that owns them. They've now been moved into the agent skill's `scripts/` folder. The remaining 2 scripts (`pack-portable.{sh,ps1}`, `unpack-portable.{sh,ps1}`) are user-facing entry points that need a stable project-root path for direct user invocation, so they stay at top-level `scripts/` with documentation flagging the marketplace-install gap.

2. **Portable behavioral-preferences file + production-tested Suno-knowledge corrections** (originally tracked as the v1.6.8 unreleased work — now folded into v1.7.0). Mac had been saving user-articulated behavioral feedback (no-disclaimed-restraint, no-false-dichotomy, no-piano-forward defaults, voice-character-not-genre-gravity, etc.) to per-machine agent memory caches that don't travel via portable sync — so corrections articulated on one machine never reached the other. Fixed structurally: behavioral preferences now live in a portable file the sync carries; Suno platform knowledge corrections folded upstream into module reference docs.

### Added — Script Reorganization

- **Agent-internal scripts moved into `src/skills/suno-agent-band-manager/scripts/`** — `validate-sidecar.py`, `regenerate-index-sections.py`, `reconcile-sidecar.py`, `pipeline-guard.py` now live with the skill that owns them. Previously top-level `scripts/`. Path references updated across the agent's reference files (`activation.md`, `init.md`, `memory-system.md`, `save-memory.md`, `creed.md`) to use the skill-relative `./scripts/X.py` convention (matches the existing `pre-activate.py` / `validate-path.py` / `check-memory-health.py` invocation pattern in the same skill).

- **`pack-portable.sh` / `pack-portable.ps1` updated** to call `validate-sidecar.py` at the new agent-skill location (`$PROJECT_ROOT/.claude/skills/suno-agent-band-manager/scripts/validate-sidecar.py`).

- **`unpack-portable.sh` / `unpack-portable.ps1` updated** to call `reconcile-sidecar.py` at the new agent-skill location.

- **`suno-setup` SKILL.md `--guard-script-path` argument** updated from `scripts/pipeline-guard.py` to `.claude/skills/suno-agent-band-manager/scripts/pipeline-guard.py` so the Stop-hook command written into user `.claude/settings.local.json` points at the new location.

- **`module_greeting` in `src/skills/suno-setup/assets/module.yaml`** expanded with a brief pointer to `pack-portable.sh` and a note for marketplace-install users — surfaces the multi-machine workflow at install completion when users are most likely to read the greeting.

- **`INSTALLATION.md` "Multi-Machine Sync" section** clarifies that pack/unpack scripts are user-facing entry points distinct from agent-internal scripts, with explicit guidance for marketplace-install users on how to obtain `pack-portable.sh` / `unpack-portable.sh` (clone the repo separately, or copy the two files from the GitHub repo into their project's `scripts/` folder). Future installer release may auto-deposit these.

- **`INSTALLATION.md` Pipeline Guard section** updated with the new `pipeline-guard.py` path.

### Added — Portable Behavioral Preferences

- **`docs/mac-preferences.md` — new portable file** for user-specific Mac behavioral preferences (communication style, pacing rules, framing rules, conversation discipline). Loaded on activation by the agent. Distinct from the voice file (which covers the user as a writer/creator) and from per-machine agent memory (which doesn't travel via portable sync).
- **`activation.md` — Step 6b** added: load `docs/mac-preferences.md` if present and apply for the session.
- **`memory-system.md` — `docs/mac-preferences.md` section** added (placed before `index.md` section). Documents what goes in the file, why it lives in `docs/` rather than per-machine agent caches, when to write entries, and what does NOT belong (Suno platform knowledge → module refs upstream; musical preferences → patterns.md / voice file; band/catalog policies → band profiles / voice file).
- **`save-memory.md` — Step 2c** added: behavioral preference writes scan, ensuring corrections articulated mid-session were appended to `docs/mac-preferences.md` per "Sync at the point of change."
- **`portable-manifest.example.yaml`** includes `docs/mac-preferences.md` in default include list.

### Changed — Suno Knowledge Corrections (production-tested patterns folded upstream)

- **`metatag-reference.md` — paren-spacing rule REVERSED.** A prior version recommended "no space before opening paren tightens coupling: `word(echo)` not `word (echo)`." That was based on a single-song experimental finding (one band's version of one track, March 2026) that got mis-promoted to a general rule. Verified across catalog April 2026 — every working parenthetical-backing-vocal song uses spaces before the paren. The no-space form caused `(blasting)` to be skipped on one song's bridge across multiple generations until spaces were added. Catalog-standard is `word (echo)` (with space). Doc now reflects this and explains the prior-rule provenance.
- **`metatag-reference.md` — paren-at-end-of-line rule** added with broken-and-fixed example. Mid-line parens (text after the closing paren on the same line) get dropped inconsistently. If the sentence continues past the paren, break the line after the closing paren.
- **`metatag-reference.md` — long-paren-fold-back data point** added. Long parentheticals (~10+ syllables) pull as primary vocal even with triple-reinforcement; short parens (1-4 syllables) land as backing-vocal interjections reliably. Boundary is approximate.
- **`metatag-reference.md` — `[Whispered, vulnerable]` context-dependent caveat** added. Reliable in folk-intimate / acoustic-singer-songwriter / ballad contexts; in theatrical-horror / voodoo-rock / dramatic-narrative contexts it can pull spoken-word delivery. Use `[Vocal Style: soft, sung]` in those genres — the explicit `sung` token defeats the spoken-word drift.
- **`metatag-reference.md` — Stretched Words section** added under Word-Formatting Effects. Documents vowel-collapse drift on hyphenated stretched words (`to-o-o-lling` → "tooling") and disambiguation techniques (insert `h`, alt-vowel spelling, double-consonant anchor, re-articulate with ellipses). An April 2026 production data point supplies the example.
- **`metatag-reference.md` — Section-tag content rule** added under Section Structure Tags. Em-dashed descriptive labels (`[VERSE 1 — THE ROOM]`) burn character budget for nothing — Suno has no training on them. Use parameterized syntax (`[Verse 1: hushed, tense]`) for direction Suno can act on. Applies equally to cross-band conversions.
- **`model-prompt-strategies.md` — Voice Gravity section CORRECTED.** A prior version framed v5.5 Voice clones as carrying "trained genre gravity" pulling generations toward a trained baseline. That framing was overstated. Voice cloning trains on vocal samples and captures vocal character (timbre, lilt, vibrato, attack patterns, dynamics behavior) — character is genre-neutral; Suno adapts character to the genre prompt. Section renamed to "v5.5 Voice-Character Principle" and rewritten to reflect that the captured character is what the Voice carries, the case study validates correct Audio Influence + don't-duplicate-Voice-descriptors + specify-arrangement-explicitly (NOT "voice has genre gravity"), and Voice direction should be framed as **"the captured character fits X register well"** rather than "fighting the Voice's trained gravity toward Z."

### Migration

None required. The script reorganization is transparent to users:

- **Existing dev clones** continue to work — the moved scripts are still in the repo, just at a different path. Reference files and pack-portable shell scripts have all been updated to the new paths in the same release. After pulling v1.7.0, the Stop-hook command in `.claude/settings.local.json` will need to be re-run via `python3 .claude/skills/suno-setup/scripts/configure-guard.py` (or the suno-setup skill) to update the path string from `scripts/pipeline-guard.py` to `.claude/skills/suno-agent-band-manager/scripts/pipeline-guard.py`. The hook entry can also be edited manually.
- **Marketplace-install users** get the moved scripts as part of the agent skill install (no change needed). For pack/unpack-portable, see the new INSTALLATION.md "Multi-Machine Sync" guidance — the marketplace install path doesn't currently deposit top-level `scripts/`, so users wanting portable sync need to copy `pack-portable.{sh,ps1}` and `unpack-portable.{sh,ps1}` from the GitHub repo manually until a future installer feature lands.
- **No user data changes.** `docs/` and `_bmad/` are untouched.

### Version Bumps

- `src/skills/suno-setup/assets/module.yaml`: 1.6.7 → 1.7.0
- `.claude-plugin/marketplace.json`: 1.6.7 → 1.7.0

### Marketplace Submission

The community module entry on [bmad-code-org/bmad-plugins-marketplace](https://github.com/bmad-code-org/bmad-plugins-marketplace) (`registry/community/suno-band-manager.yaml`) will be updated to point at the v1.7.0 commit SHA via a new PR so marketplace consumers see the script-reorganized version. Brian (BMad maintainer) flagged the shared-content question on PR #7 after the original merge at v1.6.7; this release addresses that feedback structurally.

---

## [1.6.7] - 2026-04-22

### Drift Protection — Round Three, plus Research Refresh

v1.6.5 and v1.6.6 put the drift-protection machinery in place (validators, regenerators, reconciliation on unpack, cross-reference scanning). Real sessions since then surfaced three gaps in the machinery itself — one of which made v1.6.5 effectively unusable without hand-editing — and a fourth at the doctrine level where the module's definition of "sync" still treated cross-file consistency as a milestone-reconciliation step rather than an edit-time invariant. This release closes all four, and folds in the production-knowledge work that piled up across the same sessions (counter-genre prompting research, wordless-chant intro technique, Package Assembly Rule hardening, a CRITICAL rule on what exclusions are actually for).

### Root Cause — Issue #31 (sync at point of change)

Issue #18 added `reconcile.md` as a milestone-propagation protocol (title changes, publishes, playlist reorders, profile edits). Issue #31 is the orthogonal gap: **non-milestone edits** — creating a new reference file, bumping a catalog count in the sidecar, marking a source closed — never trigger `reconcile.md` and create drift windows in every file that references them. `save-memory.md` Step 6's "Companion files audit" caught drift eventually, but was operating as the **primary sync mechanism** rather than a backstop, leaving files out of sync for the entire session between the edit and the save.

The doctrine-level fix: treat cross-file consistency as an invariant maintained at every write-boundary, not as a milestone reconciliation step.

### Added

- **`creed.md` — new foundational principle: "Sync at the point of change."** Joins the three existing principles (Always output everything / Meet them where they are / The magic is iteration) as a top-level rule. When editing a file, check in the same write-batch whether any other tracked file references what just changed (counts, descriptions, status markers, cross-references, file paths, companion-files tables) and update those references immediately. Audit-at-save-time is explicitly reframed as a backstop, not the primary sync mechanism. Drift windows between edit and save are unacceptable because the session may be interrupted or handed off at any point.

- **`regenerate-index-sections.py` → `--migrate` flag.** New `migrate_section()` helper locates a `## Recently Published` or `## Catalog Status` heading, finds the end of the section (next `##` heading or EOF), and wraps the body content with the required `derived:*:start/end` marker pairs in-place. One-command migration for pre-v1.6.5 sidecars and for any sidecar that somehow slipped through First Breath without markers. Migration is idempotent (skips sections that already have markers), safe under `--dry-run` (no writes), and aborts without partial writes when a heading is missing entirely (prints which heading is missing and exits 1).

- **`init.md` — `index.md` template baked into First Breath.** New sidecars are born already-migrated, with both `derived:recently-published:start/end` and `derived:catalog-status:start/end` marker pairs wrapping stub content. The template also gives the agent a concrete structure for User Preferences, Current Work, Pending / Parked Work, and Session History so First Breath output is consistent across sessions.

- **`validate-lyrics.py` — HIGH-confidence standalone-tag allowlists.** Three new recognized sets mirrored from `metatag-reference.md`: `VALID_STANDALONE_MOODS` (16 tags), `VALID_STANDALONE_ENERGY` (10 tags), `VALID_TIMING_RHYTHM` (9 tags). Wired into the existing invalid-metatag check as an `is_standalone` gate alongside `is_section` / `is_vocal_cue` / `is_descriptor`. Eliminates a class of false-positive findings that had been eroding trust in the validator.

- **`creed.md` → Package Assembly Rule: Pre-Output Self-Check (MANDATORY) + Violation Tells + Highest-Risk Contexts.** Before sending any response containing a Suno package, verify in reasoning that both `suno-style-prompt-builder` and `suno-lyric-transformer` were invoked *this turn* (or lyrics aren't needed). Violation Tells enumerate the concrete signs the pipeline was skipped: missing Title field, hand-assembled copy-ready blocks, using validation scripts as pipeline substitutes, prior-iteration framing in exclusion reasoning, "I already know what the skill would produce" reasoning. Highest-Risk Contexts call out parallel-band repackaging, minor refinements after a successful first gen, and extended direction-setting discussions — historically the contexts that trigger pipeline-skipping.

- **`model-prompt-strategies.md` — Counter-Genre Prompting section** (fixes #28). Four additions from session-14 research (2026-04-20, 15+ 2025-2026 sources surveyed):
  - *First-Genre Dominance* (under Genre Keyword Ordering) quantifies position 1 holding the strongest single signal, with genre + subgenre tags collectively carrying ~60-70% of arrangement output. Explains why counter-genre work requires the counter-target in position 1, not buried at position 3-4.
  - *Default Weirdness Normalizes Counter-Genre Prompts* (under Slider Guidelines) documents v5.5's "accept then normalize" behavior and prescribes Weirdness 60-70 for counter-genre prompts. Explicitly supersedes the prior conservative-Weirdness-for-accessibility guidance, which was self-imposed caution and not grounded in evidence.
  - *Counter-Genre Prompting* (new top-level section) with four subsections: Displacement-Budget Descriptors (role-slot filling with structurally-incompatible descriptors), Triple-Signal Tempo Stacking, 6/8 and 12/8 Compound Meter as a tempo-perception lever, and a Synthesis full-example prompt deploying all techniques.
  - *Community Research Sources* expanded with HookGenius Complete Suno Prompt Guide 2026, HookGenius Tempo BPM Guide, HookGenius Negative Prompting Guide, JG BeatsLab 7 v5.5 Behaviors, Blake Crosley v5.5 Reference, and Suno Studio 1.2 release notes.

- **`metatag-reference.md` — Wordless-chant intro + doubled-word parentheticals.** Production-tested guidance from one band's generation of a call-and-response track: doubled-word parentheticals as ritualistic/trance backing technique, the exclamation-separator fix for single-word truncation, inline vs. line-separated parenthetical semantics, and a new *Establishing Non-Default Vocal Arrangements* subsection documenting the wordless-chant intro as the reliable lever when group backing vocals fail to establish on V1. `model-prompt-strategies.md` gets a paired exception: non-default vocal arrangements earn position 1 in the style prompt ahead of even genre.

### Changed

- **`save-memory.md` Step 6 — "Companion files audit" reframed as a backstop.** Previous wording implied the audit **was** the sync. New framing is explicit: the audit should normally find nothing; if it catches drift, that means a point-of-change sync was missed — fix the drift now AND note which edit missed the sync as a behavioral gap to correct going forward. Audit-time fixes are tolerated, not planned.

- **`save-memory.md` Step 5 — pre-write sync check before chronology.** Before writing the session summary to `chronology.md`, scan the session's writes for cross-referenced updates that didn't land in the same batch as their triggering edit (new `docs/` files → voice file Companion Files table; songbook add → playlist YAML + voice catalog; sidecar Key Files path change → doc references; WIP COMPLETED → sidecar Pending / Parked). The chronology write is the last narrative write of the session and is the correct moment to self-check that cross-file invariants held at each edit, not just at save time.

- **`create-song.md` Step 7 — sync at each sub-step write, not just at the Step 7 aggregate.** Per the new creed principle, Post-Publish Reconciliation is explicitly reframed as a milestone backstop. Concrete expectations at publish time: songbook entry write → voice catalog count + Companion Files entry in the same batch; playlist YAML edit → playlist ordering doc in the same batch; WIP COMPLETED → sidecar Pending / Parked drop in the same batch; title finalized → all in-session references updated in the same batch as the rename.

- **`refine-song.md` — new Sync-at-Write for Refinements section.** Refinement edits that touch **published** song attributes (key/tempo/Camelot, voice clone, voice gravity, playlist position, renames) propagate in the same write batch as the triggering edit. Refinements that touch only the current-iteration package (not yet in the songbook) are scoped out — nothing references them yet.

- **`regenerate-index-sections.py` — clearer missing-markers error.** Previous message said "See v1.6.5 release notes for migration guidance" — a cold trail from an error the agent routinely hits. New message names the `--migrate` flag as the one-command fix and points directly at the CHANGELOG 1.6.5 migration block for the exact template. `save-memory.md` Step 4a updated in parallel so the agent, on hitting the missing-markers error mid-session, reaches for `--migrate` instead of hand-editing markers in.

- **`regenerate-index-sections.py` and `validate-sidecar.py` — YAML parse errors no longer silent** (fixes #29). `regenerate-index-sections.py::parse_song()` now prints a stderr WARNING with file path + exception detail before returning None, naming the common cause (flow-sequence values with inner brackets like `[ST + CC; added [Spoken] outro]`) and pointing to issue #29. `validate-sidecar.py::parse_song()` signature changed to return `(Song|None, error_msg|None)`; `load_all_songs()` returns `(songs, parse_findings)` and converts each YAML parse error into a `songbook_drift` error-severity Finding so the pre-pack sync-gate blocks instead of silently hiding the song. Previously: songs with bracket-inner YAML quietly vanished from Recently Published + Catalog Status and the validator still reported PASS.

- **`creed.md` → Package Assembly Rule: Exclusion drift-risk CRITICAL RULE.** Excludes defend against drift risks that the CURRENT style prompt's own descriptors might introduce — nothing else. Suno is stateless; it has no knowledge of prior gens, other bands' renderings of the same lyrics, or the broader catalog. Exclusion reasoning that references "the other band's version," "the prior iteration," or "what [other band/previous gen] used" is a violation tell.

- **Root `CLAUDE.md` / `GEMINI.md` / `AGENTS.md`** trimmed to a brief cross-tool reinforcement pointing to `creed.md` as authoritative on the Package Assembly Rule. Single source of truth, no duplicated content.

### Fixed

- **Issue #27** — `validate-lyrics.py` flagged HIGH-confidence standalone bare-bracket tags (e.g. `[Low Energy]`, `[Driving]`, `[Half-Time]`, `[Building]`, `[Haunting]`) as unrecognized metatags, producing noisy false-positive findings. Now matches `metatag-reference.md`.
- **Issue #28** — counter-genre prompting knowledge from session-14 research (2026-04-20) was not reflected in the module. Now documented in `model-prompt-strategies.md`.
- **Issue #29** — songbook entries using `transformations_applied` flow-sequence YAML with inner square brackets silently failed YAML parsing and got excluded from derived sidecar sections, with validator still reporting PASS. Silent failure replaced with surfaced WARNING + blocking `songbook_drift` error.
- **Issue #30** — v1.6.5's derived-section markers were never written by any codepath in the module: First Breath (`init.md`) wrote narrative `index.md` without markers, and `pre-activate.py`'s scaffold intentionally skipped `index.md`. Every new sidecar was born un-migrated and hit the missing-markers error the first time the regenerator ran. Fixed three ways: markers baked into the First Breath template, new `--migrate` flag for one-command in-place migration, better error message naming `--migrate` as the fix.
- **Issue #31** — cross-file sync was treated as milestone-reconciliation-only; non-milestone edits created drift windows that `save-memory.md` Step 6 caught as primary sync rather than backstop. "Sync at the point of change" principle now formalized in `creed.md`, `save-memory.md` Step 6 reframed as backstop, sync-at-write expectations added to `create-song.md` Step 7 and `refine-song.md`.

### Migration

None required. All changes are additive or wording-level:
- Existing installs with pre-v1.6.5 sidecars that still lack derived-section markers can now run `python3 scripts/regenerate-index-sections.py "{project-root}" --migrate` for a one-command fix — no more hand-editing markers in.
- Existing installs that already have markers get a clean no-op from `--migrate`.
- `validate-lyrics.py` allowlist expansion only removes false positives; no existing lyrics break.
- `validate-sidecar.py` now surfaces YAML parse errors that were previously silent — this may cause a pre-pack sync-gate block on installs with bracket-inner YAML values that were silently being dropped. Fix by quoting the offending value; the surfaced message names the fix.

### Version Bumps

- `package.json`: 1.6.6 → 1.6.7
- `src/skills/suno-setup/assets/module.yaml`: 1.6.6 → 1.6.7
- `.claude-plugin/marketplace.json`: 1.6.6 → 1.6.7
- `INSTALLATION.md`: 1.6.6 → 1.6.7

### Verification

- **Issue #30 end-to-end** — fresh pre-v1.6.5 sidecar with both headings → `--migrate` wraps both sections, regenerator rewrites between markers, exit 0; re-running `--migrate` on already-migrated sidecar → clean no-op ("No changes needed"); sidecar missing one heading → `--migrate` aborts with clear message naming the missing heading, no partial writes; `--migrate --dry-run` → prints regenerated sections, does not write; production sidecar (already migrated) → `--migrate --dry-run` is a clean no-op.
- **Issue #29 exact repro** — songbook entry with `transformations_applied: [ST + CC; added [Spoken] outro]` → `validate-sidecar` emits `songbook_drift` error and exits 1; `regenerate-index-sections` emits stderr warning and continues.
- **Issue #27 smoke test** — lyrics using `[Low Energy]`, `[Driving]`, `[Half-Time]`, `[Building]`, and `[Haunting]` all pass cleanly; prior false positives eliminated.
- **First Breath template** — new sidecars scaffold with both marker pairs in place; regenerator runs clean on first save.
- **Package Assembly Rule self-check** — Pre-Output Self-Check language validated against the creed-as-authoritative architecture; root `CLAUDE.md`/`GEMINI.md`/`AGENTS.md` point at the creed with no duplicated content.

### Scope Note

This release adds **one new script flag** (`regenerate-index-sections.py --migrate`), **extends two scripts** (`validate-lyrics.py` standalone-tag allowlists; `validate-sidecar.py` + `regenerate-index-sections.py` YAML-error surfacing), and **updates seven reference docs** (`creed.md`, `save-memory.md`, `create-song.md`, `refine-song.md`, `init.md`, `model-prompt-strategies.md`, `metatag-reference.md`) plus the three root standing-orders files (`CLAUDE.md` / `GEMINI.md` / `AGENTS.md`). User data (`docs/`, `_bmad/`) is not part of the module and remains untouched by the module upgrade. No user migration required — pre-v1.6.5 sidecars have an opt-in one-command path via `--migrate`.

---

## [1.6.6] - 2026-04-16

### Drift Protection — Round Two

A follow-on to v1.6.5's Sidecar Drift Protection release. v1.6.5 closed the largest drift gap (index sections vs. songbook ground truth), but three smaller classes of drift surfaced in sessions afterward:

1. **Forward-intent cross-references.** Markdown files referencing other docs files that were never actually created — `` `docs/catalog-meta-observations.md` `` mentioned declaratively in a WIP draft, but the target file doesn't exist on disk. The v1.6.5 validator scanned songbook frontmatter/body agreement and audio file existence; it didn't scan prose for markdown cross-references.
2. **Unpack-side sidecar drift.** The pre-pack validator gates sync on the source machine, but after unpack on the receiving machine the sidecar still reflects the receiving machine's prior local state. Freshly-arrived WIP notes, session-context edits, and songbook updates don't automatically make it into the sidecar narrative — the agent has to remember to integrate them, and often didn't.
3. **Machine-specific absolute paths in access-boundaries.** The scaffold template wrote a `{project-root}/...` placeholder that users or agents sometimes expanded to an absolute `/home/.../bmm/...` path during edits, making the file non-portable. Paths in `access-boundaries.md` are conceptually relative to project root; absolute paths were vestigial.

This release closes all three.

### Added

- **`scripts/reconcile-sidecar.py`** — post-unpack reconciliation helper. Lists every `docs/**/*.md` file whose mtime is more recent than the sidecar's `index.md` (likely integration candidates), runs `validate-sidecar.py` to surface drift, and produces a punch list for the agent to walk through with the user. Exits 1 when reconciliation is needed, 0 when clean. `--format json` for programmatic consumption. Does not edit files — reconciliation itself is the agent's job.

- **`scripts/validate-sidecar.py` → `check_markdown_cross_references()`** — new check that scans every `.md` file under `docs/` for inline-code references (`` `docs/X.md` ``) and markdown-link references (`[text](X.md)`, `[text](../path/to/X.md)`) and verifies each target exists on disk. Reports findings with category `cross_reference_missing`, severity `warning`. Dual-anchor resolution (tries both parent-relative and project-root-relative) so the user convention of writing `` `docs/X.md` `` from inside a file already in `docs/` still resolves correctly. Skips external URLs, anchor-only references, self-references, glob/wildcard patterns, and anything inside fenced code blocks.

### Changed

- **`scripts/unpack-portable.sh` and `unpack-portable.ps1`** — automatically invoke `reconcile-sidecar.py` after extraction. The reconcile report prints to stderr so the agent reading the script output sees the punch list without parsing it out of a JSON stdout channel. Bypass with `BMAD_SKIP_RECONCILE=1` (or `$env:BMAD_SKIP_RECONCILE=1` on PowerShell). The reconcile call never fails the unpack — reconciliation is advisory, and the integration decisions belong to the agent and user.

- **`src/skills/suno-agent-band-manager/scripts/pre-activate.py → scaffold_sidecar()`** — `access-boundaries.md` scaffold now writes bare relative paths (`_bmad/_memory/band-manager-sidecar/`) instead of the `{project-root}/` placeholder form. Paths are all conceptually relative to project root; the placeholder was a convention artifact that sometimes got expanded to absolute paths during edits. Includes a one-line header clarifying the convention: *"All paths below are relative to the project root."*

  `validate-path.py` continues to handle both bare-relative and `{project-root}/` forms, so existing installs with the legacy placeholder keep working unchanged. Only new scaffolds change.

- **`src/skills/suno-agent-band-manager/references/activation.md` step 5** — sync package handling now requires post-unpack sidecar reconciliation before proceeding to the main menu. Previously the step said "reload affected files" which was soft and easy to skip. The new language is explicit: run `reconcile-sidecar.py`, walk every `newer_files` entry and every validator finding with the user via the Handoff Checkpoint Pattern, integrate approved changes into the narrative sections of `index.md`, regenerate derived sections, and only then proceed into the normal activation flow.

- **`src/skills/suno-agent-band-manager/references/memory-system.md`** — new *Post-Unpack Reconciliation* section documents the mandatory protocol. *Access Control* section now documents the path convention (relative to project root, no placeholder, no absolute paths — validator resolves both forms for back-compat).

- **`src/skills/suno-agent-band-manager/references/save-memory.md` step 7** — reconciliation check now also covers `cross_reference_missing` warnings from the validator. If broken cross-references are detected, surface them to the user and resolve (create target file, rephrase as future-intent, or remove the reference) before packing. The class of drift described in issue #23 gets caught automatically at save time now, not just at unpack time.

### Fixed

- **Issue #23** — `validate-sidecar.py` didn't catch declarative references to docs files that were never created. Now flagged as `cross_reference_missing` warnings.
- **Issue #25** — no post-unpack reconciliation meant the sidecar narrative could silently lag behind freshly-arrived file content. Now the agent gets a punch list automatically and the protocol requires reconciliation before proceeding.
- **Issue #26** — access-boundaries scaffold emitted `{project-root}/` placeholder paths that sometimes got expanded to absolute machine paths, breaking portability. Scaffold now writes bare relative paths. Existing files with the placeholder form keep working.

### Migration

None. All changes are additive or internal:

- Existing installs with `{project-root}/` paths in `access-boundaries.md` continue to work — `validate-path.py` normalizes both forms.
- Existing sidecars work unchanged — the reconcile script is new tooling, not a schema change.
- The cross-reference check runs automatically as part of `validate-sidecar.py`; findings are warnings, not errors, so existing drift surfaces but doesn't block syncs.

### Version Bumps

- `package.json`: 1.6.5 → 1.6.6
- `src/skills/suno-setup/assets/module.yaml`: 1.6.5 → 1.6.6
- `.claude-plugin/marketplace.json`: 1.6.5 → 1.6.6
- `INSTALLATION.md`: 1.6.5 → 1.6.6

### Verification

- **Cross-reference check on current test harness:** 7 legitimate drift findings surfaced in the test project — broken references to `outreach-tracker.md`, `sessions/2026-04-10.md`, `case-state.md`, `identity-and-context.md`, `docs/wip-contentment-poem-brainstorm.md`, `wip-categories-fragments.md`, `back-woods-rushin-city-slow.md`. Zero false positives. All legitimate — this is exactly the class of drift issue #23 described.
- **Glob-pattern filtering:** `per-candidate/*.md` glob references correctly skipped (intent-references, not single-file lookups).
- **Scaffold output:** fresh project scaffolds `access-boundaries.md` with bare relative paths and no `{project-root}/` strings anywhere in the file.
- **Back-compat:** `validate-path.py` unit-tested against a boundaries file containing both `docs/X/` and `{project-root}/docs/X/` forms — both resolve identically.
- **Unpack script:** `unpack-portable.sh` runs `reconcile-sidecar.py` automatically after extraction on Linux; report prints to stderr with the stale-files punch list.
- **Reconcile script edge cases:** returns exit 0 with `status: no_sidecar` when no sidecar exists (nothing to reconcile); returns exit 1 with populated `newer_files` when docs files are newer than `index.md`; returns exit 0 with `status: clean` when sidecar is in sync.

### Scope Note

This release adds **one new script** (`reconcile-sidecar.py`), **extends one script** (`validate-sidecar.py` gains `check_markdown_cross_references()`), and **updates two scripts + three reference docs** (`unpack-portable.sh`, `unpack-portable.ps1`, `pre-activate.py`, `activation.md`, `memory-system.md`, `save-memory.md`). User data (`docs/`, `_bmad/`) is not part of the module and remains untouched by the module upgrade. No user migration required.

---

## [1.6.5] - 2026-04-13

### Sidecar Drift Protection

A structural release that eliminates a class of bug where the Mac sidecar `index.md` could silently drift out of sync with the authoritative songbook. The drift was discovered in a real session: `index.md` still listed a published song as WIP and omitted another published track entirely — yet the catalog status section had been updated in the same save cycle. That partial-update pattern motivated the fix.

### Root Cause

`index.md` mixed two categories of facts and treated them identically:

1. **Derivable facts** — catalog count, which tracks are published, publish dates, catalog roster. These have an authoritative source (songbook frontmatter + body Status markers + playlist YAMLs). They should be machine-derived.
2. **Narrative facts** — current work focus, pending threads, session history, next steps. These live only in the narrator's head. They need to be hand-written.

Both were hand-written. When the save-memory workflow ran, Mac read the conversation and narratively updated the sections he remembered touching. Sections he didn't touch silently kept stale values. Nothing compared the written index against the ground truth, so drift accumulated invisibly. Similar drift was independently found in a songbook file's frontmatter `notes:` block and body `**Status:**` marker (both still said WIP for a song that had been published two days earlier).

### Added

- **`scripts/validate-sidecar.py`** — read-only validator that scans `docs/songbook/**/*.md`, `docs/band-profiles/*.yaml`, `docs/*-playlist.yaml`, and `_bmad/_memory/band-manager-sidecar/index.md`, then reports drift as structured findings (JSON or text output). Checks:
  - Songbook internal consistency — frontmatter `status`/`date` vs. body `**Status:**` marker
  - Audio file existence for published songs
  - Sidecar Recently Published list vs. songbook ground truth
  - Sidecar Catalog Status counts vs. actual songbook counts
  - Playlist YAML track count vs. songbook count

  Exit 0 on clean, 1 on errors (for CI-friendliness). Warnings (pre-existing content gaps like missing body markers on older songs) do not fail the run. Standalone CLI with `--format json` and `--warn-only` flags.

- **`scripts/regenerate-index-sections.py`** — writer-side companion to the validator. Reads songbook + playlist ground truth, derives the Recently Published and Catalog Status sections, rewrites them in-place in `index.md` between HTML comment markers:

  ```markdown
  <!-- derived:recently-published:start -->
  ...auto-generated content...
  <!-- derived:recently-published:end -->
  ```

  Narrative sections (Current Work, Pending / Parked Work, Session History, etc.) are preserved unchanged — only the derivable sections are rewritten. `--dry-run` prints without writing.

### Changed

- **`scripts/pack-portable.sh` and `pack-portable.ps1`** — run `validate-sidecar.py` before packing. A non-zero exit from the validator blocks the pack, preventing stale sidecar state from propagating to other machines via the sync archive. Warnings do not block. Bypass via `BMAD_SKIP_VALIDATE=1` (or `$env:BMAD_SKIP_VALIDATE=1` on PowerShell) for emergency syncs. Missing validator script or Python interpreter falls through gracefully with a note so older installs keep working. Cross-platform parity: both shell and PowerShell scripts implement the same gate with the same bypass semantics.

- **`src/skills/suno-agent-band-manager/references/save-memory.md`** — Step 4 now updates only narrative sections of `index.md`; Step 4a invokes `regenerate-index-sections.py` to rewrite derivable sections; Step 4b invokes `validate-sidecar.py` to confirm cleanliness before finalizing the save. Step 7 reconciliation narrowed to cross-file drift since sidecar-level drift is covered automatically by 4b.

### Fixed

- **A songbook entry — frontmatter/body drift cleanup.** Frontmatter said `status: published` with a publish date, but the `notes:` block and body `**Status:**` marker both still described WIP state (a plan to re-test with a different Voice clone when credits returned). The song had actually been published a day later after A/B testing — the softer clone's wild card variant with "driving rock band weight" took the published slot. All three locations now agree. This drift is what motivated the release.

### Migration (one-time, per project)

Existing projects need to add the derived-section markers to `index.md` on first upgrade:

```markdown
## Recently Published

<!-- derived:recently-published:start -->

...existing content...

<!-- derived:recently-published:end -->

## Catalog Status

<!-- derived:catalog-status:start -->

...existing content...

<!-- derived:catalog-status:end -->
```

The regenerator reports clearly if markers are missing and exits without modifying the file, so a missed migration can't corrupt the index.

### Impact

| Previously | After v1.6.5 |
|---|---|
| `index.md` Recently Published and Catalog Status hand-written → could silently skip updates | Regenerated from songbook ground truth every save → can't drift |
| No mechanism to detect sidecar inconsistency | Validator reports drift with exit code + JSON for CI |
| Stale sidecar could propagate to other machines via sync | Pre-sync gate blocks packs that fail validation |
| Songbook internal drift (frontmatter vs. body marker) invisible | Validator surfaces it as structured findings |
| Windows and Linux/macOS used independent sync paths | Both platforms run the validator identically |

### Verification

- **Validator on current state:** 0 errors, 14 warnings — all warnings are pre-existing content gaps (older songbook entries in one band missing body `**Status:**` markers, and a 2-track count mismatch between that band's playlist YAML and its songbook directory). These are legitimate drift findings; the validator correctly flags them as warnings rather than blocking errors since they predate v1.6.5.
- **Regenerator dry-run:** produces clean Recently Published list (7 most recent published songs) and Catalog Status (per-band counts + playlist integration) from songbook frontmatter alone.
- **Pre-sync gate on Linux:** packs correctly when validator passes; `BMAD_SKIP_VALIDATE=1` bypass works.
- **Cross-platform parity:** bash and PowerShell implementations of the pre-sync gate inspected side-by-side for identical exit semantics and bypass behavior.

### Version Bumps

- `package.json`: 1.6.4 → 1.6.5
- `src/skills/suno-setup/assets/module.yaml`: 1.6.4 → 1.6.5
- `.claude-plugin/marketplace.json`: 1.6.4 → 1.6.5
- `INSTALLATION.md`: 1.6.4 → 1.6.5

### Additionally (reference doc refinements)

Two small in-flight documentation refinements are also folded into this release since they were already staged:

- **`SUNO-REFERENCE.md` — Credit model clarifications.** Replaces the older "generate 3-5 versions" framing with budgeting in **Creates** (10 credits, 2 songs per press) to match how users actually think about Suno spending. Adds an explicit credit-cost row to the tier comparison table, a dedicated "Credit model" paragraph explaining that 50 credits/day = 5 Creates = 10 songs to evaluate, and a note on the 50 bonus credits/day that refresh on all tiers. Updates the Common Pitfalls table entries to reference Creates rather than individual generations. No behavior change — it's a framing update that brings the reference in line with how Pro users budget sessions.

- **`persona.md` — Adds "Dawlin'" to the NOLA vocabulary list.** Captures the distinctive Yat/Marigny/Bywater/9th Ward pronunciation (the `aw` diphthong) as separate from generic Southern "darlin'" so Mac uses the correct form.

### Scope Note

This release adds **two new scripts** (`validate-sidecar.py`, `regenerate-index-sections.py`) and **modifies several existing module files** (`pack-portable.sh`, `pack-portable.ps1`, `save-memory.md`, plus the two reference doc refinements above). User data (`docs/`, `_bmad/`) is not part of the module and remains untouched by the module upgrade. One-time project migration (adding derived-section markers to `index.md`) is the only user-facing action required.

---

## [1.6.4] - 2026-04-11

### pack-portable.sh Bug Fixes (Linux/macOS)

A bugfix release for the bash portable-sync packer. Two distinct bugs caused users to silently lose files from their sync archives. PowerShell users were unaffected by the core bugs (the PS1 implementation was already correct) but get a small parity consistency fix.

### Fixed

- **`pack-portable.sh` manifest parser silently ignored every pattern.** The sed extraction pulled manifest lines with their original leading indentation intact (`  - "docs/..."` with 2-space YAML indent), but the shell parameter expansion `${line#- }` only strips `- ` from the very start of a string — it does not handle leading whitespace. Result: every pattern in every manifest became garbage text, every glob matched zero files, and `pack-portable.sh` returned `{"status": "empty", "message": "No portable files found to pack."}` with no diagnostic. Users following `portable-manifest.example.yaml` (which demonstrates standard 2-space YAML indentation) would hit this immediately on their first manifest run.

  **Fix:** Replaced the shell-expansion parser with a robust sed one-liner that strips leading whitespace + `- `, inline `# ...` comments, and surrounding quotes (both `"` and `'`) in a single pass. Manifests with standard YAML indentation, inline comments, and either quote style now parse correctly.

- **`pack-portable.sh` default band-profiles pattern silently excluded top-level files.** The default pattern `docs/band-profiles/**/*.yaml` used `find -path` for matching. In `find -path`, `*` matches any sequence including `/` (there is no special `**` globstar), so the pattern was functionally equivalent to `docs/band-profiles/*/*.yaml` — it required a literal `/` between `band-profiles/` and the `*.yaml` tail, which meant files had to be in a SUBDIRECTORY of `band-profiles/`. Every band profile following the standard convention (files placed directly in `docs/band-profiles/`, like `{band-slug}.yaml`) was silently excluded from the default pack.

  **Fix:** Refactored `add_glob` in the bash script to match the PowerShell version's recursive `**` handling — when a pattern contains `**`, the script splits at the first `**`, uses the prefix as a base directory and the suffix as a filename filter, and calls `find -name -type f` (which naturally includes the starting directory). This matches standard shell globstar semantics and the PowerShell implementation, producing identical cross-platform behavior for patterns like `docs/band-profiles/**/*.yaml`, `docs/songbook/**/*.md`, and `docs/inspiration/**/*.txt`. Non-`**` patterns continue to use `find -path` unchanged.

### Changed (parity / consistency)

- **`pack-portable.ps1` manifest parser now handles single-quoted YAML patterns.** The previous regex `^\s*-\s*"?([^"#]+?)"?\s*(#.*)?$` excluded only `"` and `#` from the capture group, so manifest entries using single quotes (`  - 'docs/file.md'`) would capture the single quotes as part of the pattern and fail to match files. The parser is now a two-step approach (match the payload between `- ` and optional `#`, then `.Trim().Trim('"').Trim("'")`) that handles whitespace, inline comments, and both quote styles identically to the bash implementation. This is a minor consistency fix — the PS1 implementation was already correct for the common double-quoted YAML case used in `portable-manifest.example.yaml`.

### Impact

- **Linux/macOS users** using `pack-portable.sh` WITH a manifest — were hitting silent empty-pack failures. **Fixed.** Existing manifests that follow `portable-manifest.example.yaml` formatting now work correctly without modification.
- **Linux/macOS users** using `pack-portable.sh` WITHOUT a manifest (defaults only) — were silently losing their top-level band profiles from the pack. **Fixed.** Defaults now capture both top-level and nested band profiles via `docs/band-profiles/**/*.yaml` with the new recursive handler.
- **Windows users** using `pack-portable.ps1` — were not hitting either core bug (the PS1 implementation used separate correct logic paths for both). **Single-quote edge case in the manifest parser fixed** as a consistency improvement. Existing double-quoted manifests are unaffected.
- **`portable-manifest.example.yaml`** — no changes needed. The existing example is correct and now works on both platforms as advertised.

### Verification

- **With manifest (Linux):** 54 files packed from a real project manifest including band profiles, companion docs, playlist artifacts, and session findings. All customized inclusions present.
- **Without manifest, defaults only (Linux):** 42 files packed, including both top-level band profiles. Before the fix, band profiles were silently excluded.
- **PowerShell:** regex change validated by inspection for single-quote handling. No behavior change for double-quoted patterns.

### Version Bumps

- `package.json`: 1.6.3 → 1.6.4
- `src/skills/suno-setup/assets/module.yaml`: 1.6.3 → 1.6.4
- `.claude-plugin/marketplace.json`: 1.6.3 → 1.6.4
- `INSTALLATION.md`: 1.6.3 → 1.6.4

### Scope Note

This is a **bash and PowerShell script-only release** — no reference doc changes, no schema changes, no new files created. Safe drop-in replacement for v1.6.3. Existing `portable-manifest.yaml` files do not need to be updated; they will start working correctly on Linux/macOS with no changes.

---

## [1.6.3] - 2026-04-10

### v5.5 Voice Gravity Principle + Production Observations

An additive findings release capturing new knowledge discovered during a live Voice track production session (song: *Observation*, an adult alternative / heartland southern rock track using a v5.5 Voice clone trained on soft rock / folk material). No bug fixes, no API changes — three reference files gain new production-validated guidance.

### Added

- **`suno-style-prompt-builder/references/model-prompt-strategies.md`** — Major expansion of the "Getting the best voice clone" section and new subsection "The v5.5 Voice Gravity Principle" with six practical rules and a validated case study. Key additions:
  - **Voice Gravity Principle:** v5.5 Voice clones carry trained genre gravity and pull generations toward their training baseline on their own. When a song's target genre differs from the Voice's trained direction, the style prompt must actively fight against that gravity rather than describing the target.
  - **Six practical rules:** (1) drop descriptors the Voice already delivers, (2) load descriptors pulling against the Voice's direction, (3) Style Influence 65+ for Voice-genre mismatch, (4) never specify Vocal Gender when a Voice is active, (5) Voice-aware exclusion strategy (drop harsh-vocal protections when the clean Voice can't produce them), (6) Audio Influence floor caution for non-Professional Voices.
  - **Consistency-vs-variety resolution:** Reconciles the apparent tension between JG BeatsLab's "consistency within a clip wins" and HookGenius's "three clips across moods helps" — both are correct at different scales. Consistency within a single sample, variety across multiple Voice profiles.
  - **Re-recording guidance:** 20-30 sec optimal length per clip, Professional skill level mandatory (not cosmetic — cannot be changed after recording), preserve vocal quirks rather than smoothing them, sibilance mic-technique solution (off-axis positioning 15-30°).
  - **Validated case study:** Documents the specific iteration path from a failed first attempt (folk-descriptors-duplicating-Voice + Audio Influence 20% + keyboards + unhurried tempo) to the working solution (heartland southern rock + overdriven guitar + Audio Influence 55% + keyboards killed + rock urgency).

- **`suno-style-prompt-builder/references/model-prompt-strategies.md`** — Three new entries in the Genre Term Behavior Table:
  - **`heartland rock`** — safe rock term for Voice tracks (no harsh vocal trigger)
  - **`southern rock`** — safe vocal-wise; may pull slide/steel guitar (exclude if unwanted)
  - **`heartland southern rock`** — validated combined term for Voice tracks needing rock presence without metal pull

- **`suno-lyric-transformer/references/metatag-reference.md`** — New subsection "Isolated parentheticals as performed speech" documenting production observation that parentheticals placed on their own indented lines (not attached as `word(echo)`) are often delivered as **spoken interjections** rather than sung backing vocals. Works with v5.5 Voices despite the docs cautioning against spoken-word use — brief interjections are a different case from sustained `[Spoken Word]` sections.

- **`suno-band-profile-manager/references/profile-schema.md`** — Expanded "Voices (v5.5)" Notes for Downstream Skills bullet with the six Voice Gravity Principle rules (profile-schema form) and a new "Multi-profile Voice strategy" note explaining how profiles can reference multiple Voice IDs for projects with several Voice recordings (e.g., "Narrative Rock," "Ballad Intimate," "Speak-Sing Confessional"), with consistency-within-sample + variety-across-samples as the guiding principle.

### Sources

- [JG BeatsLab — Suno v5.5 Voices Tested (Day One Findings)](https://www.jgbeatslab.com/ai-music-lab-blog/suno-v5-5-voices-tested)
- [HookGenius — Suno v5.5 Guide: Voices, Custom Models & My Taste](https://hookgenius.app/learn/suno-v5-5-guide/)
- [Suno Knowledge Base — Use Your Voice in Suno](https://help.suno.com/en/articles/11362369)
- [Suno — How to Use Suno AI Voice Cloning (2026 Guide)](https://suno.com/hub/ai-voice-cloning)
- Production observation from *Observation* song iteration (2026-04-10) — validated fix path documented as case study

### Version Bumps

- `package.json`: 1.6.2 → 1.6.3
- `src/skills/suno-setup/assets/module.yaml`: 1.6.2 → 1.6.3
- `.claude-plugin/marketplace.json`: 1.6.2 → 1.6.3
- `INSTALLATION.md`: 1.6.2 → 1.6.3

### Scope Note

This is a **reference-file-only release** — no script behavior changes, no new files created, no schema changes. Purely additive documentation of production-validated Voice-track findings. Safe to pull as a drop-in replacement for v1.6.2 with no migration needed.

---

## [1.6.2] - 2026-04-10

### Reference File Consolidation & Broken Link Cleanup

A small architectural cleanup that addresses the v1.6.1 known follow-up. The marketplace PR ([bmad-code-org/bmad-plugins-marketplace#7](https://github.com/bmad-code-org/bmad-plugins-marketplace/pull/7)) is being updated to point at this release.

### Removed

- **Three root-level reference duplicates** — `SUNO-REFERENCE.md`, `USAGE.md`, and `STUDIO-EDITOR-REFERENCE.md` previously existed both at the repo root and inside `src/skills/suno-agent-band-manager/references/`. They had silently drifted out of sync between releases (the v1.6.0 wording fix only landed in some copies, requiring the v1.6.1 sync). The `src/skills/suno-agent-band-manager/references/` versions are now the **only** canonical copies, eliminating the drift class entirely.

### Updated

- **`README.md`** — Markdown links to the reference docs now point at the canonical `src/skills/suno-agent-band-manager/references/...` paths. Added `USAGE.md` to the references directory tree (it was already there on disk; the diagram just hadn't listed it).
- **`INSTALLATION.md`** — Aider command updated to read the canonical paths:
  ```bash
  aider \
    --read src/skills/suno-agent-band-manager/references/SUNO-REFERENCE.md \
    --read src/skills/suno-agent-band-manager/references/USAGE.md
  ```
- **`CLAUDE.md` / `GEMINI.md` / `AGENTS.md`** — cross-reference list updated to use the canonical USAGE.md path.

### Fixed (pre-existing broken links discovered during the audit)

- **`src/skills/suno-feedback-elicitor/references/suno-parameter-map.md`** — `[STUDIO-EDITOR-REFERENCE.md](../../STUDIO-EDITOR-REFERENCE.md)` resolved to `src/skills/STUDIO-EDITOR-REFERENCE.md`, which has never existed at that path. Now points at `../../suno-agent-band-manager/references/STUDIO-EDITOR-REFERENCE.md`.
- **`src/skills/suno-band-profile-manager/references/tier-features.md`** — Same broken pattern, same fix.

These had been broken since the references/ folder layout, but were never noticed because nothing automatic exercised the markdown links.

### Marketplace Submission

The community module PR will be rebased to point at the v1.6.2 commit SHA so reviewers see the consolidated version with no drift risk.

---

## [1.6.1] - 2026-04-10

### Cross-Platform Hardening & Stale Reference Cleanup

A follow-up release to v1.6.0 closing two open issues that surfaced after the marketplace submission. The marketplace PR ([bmad-code-org/bmad-plugins-marketplace#7](https://github.com/bmad-code-org/bmad-plugins-marketplace/pull/7)) is being updated to point at this release.

### Fixes

- **Fixes #21** — **Gemini CLI: skills not discoverable and activation protocol not followed.** Two layered fixes:
  - **`link-skills.sh` and `link-skills.ps1`** now create symlinks in `.gemini/skills/` in addition to `.claude/skills/` and `.agents/skills/`. Gemini CLI's glob does not always follow symlinks under `.agents/skills/`, so a native scan path is required for reliable skill discovery.
  - **New standing-order files at the repo root** — `CLAUDE.md`, `GEMINI.md`, `AGENTS.md` (identical content) — make the skill activation discipline explicit and tool-agnostic. They mandate: running pre-activate scripts, reading persona/creed/capabilities/activation/memory-system reference files, presenting the dynamic menu from script output (not improvising from `SKILL.md` text), loading voice context before greeting, and the Suno Pipeline Rule. Previously, this discipline lived only inside individual `SKILL.md` files in a declarative style that Claude Code's harness compensated for but Gemini CLI / Codex CLI / OpenCode interpret more literally. The standing-order files are auto-loaded by each respective LLM CLI on every session.
  - The deeper imperative-style refactor of individual `SKILL.md` files (a recommendation in the issue) is intentionally deferred to a future release — the standing-order approach addresses the symptom directly with much less surface area to maintain.

- **Fixes #22** — **Inconsistent character limit guidance and stale research findings across module.** Comprehensive sweep of remaining stale references after the v1.6.0 wording fixes:
  - **Synced three duplicate file pairs** — `SUNO-REFERENCE.md`, `USAGE.md`, and `STUDIO-EDITOR-REFERENCE.md` exist as both top-level files (read by Aider via `--read`) and inside `src/skills/suno-agent-band-manager/references/`. They had drifted out of sync, causing the v1.6.0 wording fix to land in only one copy of each pair. All three pairs are now identical and reflect the canonical v5.5 critical-zone wording.
  - **Updated three stale "4-7 descriptors" references** to "5-8 descriptors" — the v1.4.1 HookGenius update changed the sweet spot but didn't propagate to `src/skills/suno-style-prompt-builder/SKILL.md`, `src/skills/suno-style-prompt-builder/references/README.md`, or `src/skills/suno-agent-band-manager/references/README.md`.
  - The two specific complaints in issue #22 about `suno-parameter-map.md` lines 372/375 and `SKILL.md` lines 116/162 were verified as **false alarms** — those lines are correctly scoped to v4 Pro (which DOES have a 200-char hard limit) and the Exclude Styles input field (separate constraint), respectively. No edits needed.

### Known Follow-Ups

- **Duplicate file pairs** between root and `src/skills/suno-agent-band-manager/references/` (`SUNO-REFERENCE.md`, `USAGE.md`, `STUDIO-EDITOR-REFERENCE.md`) are kept in sync manually as of v1.6.1. A future release should consolidate to a single canonical location and update Aider documentation accordingly.

### Marketplace Submission

The community module PR ([bmad-code-org/bmad-plugins-marketplace#7](https://github.com/bmad-code-org/bmad-plugins-marketplace/pull/7)) will be rebased to point at the v1.6.1 commit SHA so reviewers see the cross-platform-hardened version.

---

## [1.6.0] - 2026-04-09

### BMad Plugins Marketplace Submission

This release packages the module for submission to the [BMad Plugins Marketplace](https://github.com/bmad-code-org/bmad-plugins-marketplace) as a community module under `design-and-creative` / `audio`. Version `1.6.0` consolidates the unreleased v1.5.0/v1.5.1/v1.5.2 work plus marketplace-prep cleanup.

### Marketplace Packaging

- **Added `.claude-plugin/marketplace.json`** at repo root, registering all six skills (suno-agent-band-manager, suno-band-profile-manager, suno-style-prompt-builder, suno-lyric-transformer, suno-feedback-elicitor, suno-setup) under the BMad Builder distribution format.
- **Module quality validation pass** — Re-ran `bmad-module-builder` Validate Module against `src/skills`. All structural checks pass; CSV registration audited against actual skill behavior.

### Privacy & Repo Hygiene

- **Expanded `.gitignore`** — `docs/`, `.claude/`, `.gemini/`, `.agents/`, `_bmad/`, `_bmad-output/`, and `portable-manifest.yaml` are now properly excluded so personal user content (voice files, songbook, band profiles, audio, WIP files) stays out of the repo.
- **Removed `docs/{band-slug}-playlist.yaml`** from tracked files. Personal album content should never have been tracked.
- **Genericized personal references** in source: `analyze-audio.py` docstring, `memory-system.md` example name, `reconcile.md` companion-file pattern guidance now uses dynamic discovery via the voice file's Companion Files table rather than hardcoded family-history wildcards.

### Cross-Platform Support

- **PowerShell counterparts** for all three shell utilities:
  - `link-skills.ps1` — Windows symlink installer (uses Developer Mode or elevation)
  - `scripts/pack-portable.ps1` — Windows portable archive creator
  - `scripts/unpack-portable.ps1` — Windows portable archive extractor
- **`INSTALLATION.md` Windows guidance** — bash and PowerShell command pairs for Standalone, BMad Method, and Update flows. Updated Windows symlink troubleshooting note.

### Portable Sync Improvements

- **`pack-portable.sh` defaults trimmed** to documented module conventions only (`docs/voice-context-*.md`, `docs/songbook/**/*.md`, `docs/band-profiles/**/*.yaml`, `docs/wip-*.md`). User-specific patterns moved to manifest examples.
- **New `portable-manifest.example.yaml`** at repo root — copy to `portable-manifest.yaml` and customize. Clearly documents the manifest format with commented examples for companion files, playlist artifacts, session findings, and other custom patterns.
- **New "Multi-Machine Sync" section** in `INSTALLATION.md` explaining the pack/unpack workflow and manifest customization.

### CSV Registration Fixes

- **`suno-feedback-elicitor`** — cleared the `before` column. Previously it duplicated the `after` column (`suno-style-prompt-builder:build-style-prompt,suno-lyric-transformer:transform-lyrics`), creating a logical cycle. Feedback elicitor runs *after* the builders; the iteration loop back during refinement is implicit in the refine flow, not a CSV ordering relationship.
- **`suno-lyric-transformer`** — removed `analyze` from the Transform Lyrics (TL) headless args list. The dedicated Analyze Lyrics (AL) row is the canonical analyze entry; TL now cleanly maps to `transform|refine`.
- **`suno-style-prompt-builder`** — enriched description to surface wild card variants, exclusion prompts, and creativity modes (previously a generic "model-aware Suno style prompts" line that hid these capabilities).

### Version Drift Resolved

Three different version values were floating across the module before this release:

- `module.yaml` was at `1.4.0`
- `package.json` was at `1.4.1`
- Latest git tag was `v1.5.2`

All four locations now sync to `1.6.0`: `module.yaml`, `package.json`, `.claude-plugin/marketplace.json`, and the `INSTALLATION.md` config example.

### Includes Unreleased Work from v1.5.0 / v1.5.1 / v1.5.2

The intermediate v1.5.x tags shipped without changelog entries. Notable work folded into this release:

- **Pipeline guard hook (v1.5.1)** — Stop hook script `scripts/pipeline-guard.py` enforces mandatory skill invocation; blocks responses containing a Suno package when `suno-style-prompt-builder` and `suno-lyric-transformer` weren't run during the session.
- **State reconciliation (v1.5.2)** — `reconcile.md` workflow for detecting and fixing stale references across docs and sidecar files when authoritative data changes.
- **Cross-platform pipeline guard setup (v1.5.2)** — `suno-setup` offers to configure the Stop hook and AGENTS.md standing order automatically.
- **NOLA voice / section tag guidance / cross-skill references (v1.5.0)** — Reference doc updates for vocal direction patterns and metatag conventions.
- **Dual-voice limitation documentation** — Suno v5/v5.5 cannot reliably produce two distinct same-gender voices; documented workarounds (Persona OFF + Replace Section, gender contrast, nu-metal/metalcore framing).
- **Bidirectional companion files audit** — Stale file reference detection in `reconcile.md`.
- **Pipeline guard transcript parsing fix** — Now correctly parses nested `tool_use` entries.
- **Package assembly headless mode** — Parallel execution and suppression of intermediate output when running the full pipeline non-interactively.
- **Refinement presentation cleanup** — Show only what changed in refinement output, not the full package.

---

## [1.4.1] - 2026-04-06

### Suno v5.5 Community Research Update

Comprehensive reference documentation update integrating independent community testing results from JG BeatsLab, HookGenius (1000+ prompt analysis), AudioNewsRoom, JackRighteous, BlakeCrosley, GenxNotes, and others. All findings sourced and linked for independent verification.

### Corrections

- **v5.5 model codename** — Fixed from "chirp-crow" (that's v5) to the correct "chirp-fenix"
- **Voices Audio Influence ranges** — Corrected based on JG BeatsLab testing. Real sweet spot is 40-60%, not 55-70%. Quality degrades above 70%; at 85% resemblance only reaches ~70% with increasing artifacts. Updated across SUNO-REFERENCE, model-prompt-strategies, and suno-parameter-map.
- **Style Personas are NOT gone** — Clarified that Personas coexist with Voices in the v5.5 Voices tab. The button changed but both features remain available.
- **Descriptor count sweet spot** — Updated from "4-7" to "5-8" based on HookGenius 1000+ prompt analysis across all reference files and quick-reference tables.

### New Findings — v5.5 Features

- **Voices Skill Level dropdown** — Beginner/Intermediate/Advanced/Professional setting is NOT cosmetic; actively reshapes model interpretation. Always use Professional for most stable results.
- **Voices limitations** — Directional influence, not true reproduction. Not suitable for spoken word/narration (drifts toward singing). Realistic for demos and pre-production.
- **My Taste magic wand / Style Augmentation** — Documented the wand icon in Create form that auto-generates personalized style prompts. Manual prompts always override. Can be viewed/edited/disabled from avatar menu.
- **Custom Model training best practices** — WAV at 44.1kHz preferred, 8-12 consistent tracks sweet spot, auto-normalization pipeline (RMS leveling, DC offset removal, spectral masking, onset detection, key/scale estimation), overfitting mitigation guidance.
- **Custom Model prompt strategy shift** — With Custom Models, priority changes from genre-first to mood/production-first. Formula: MOOD + PRODUCTION TEXTURE + ENERGY/TEMPO + INSTRUMENTS + VOCAL DIRECTION.
- **Custom Model consent/privacy** — Grants Suno permission to use data for global model training (not optional, not private).

### New Findings — Style Prompt Strategies

- **"Cinematic" as universal modifier** — Consistently elevates production quality across every tested genre.
- **Production tags most underused** — Adding even one meaningfully improves distinctiveness.
- **Conflicting tags produce bland compromise** — Opposing descriptors cancel out, not creative tension.
- **Callback phrasing during Replace/Extend** — "Continue same chorus energy" anchors consistency.
- **Style Influence above ~80 plateaus** — Rarely improves accuracy, can reduce vocal phrasing variation.

### New Findings — Extend Drift Solutions

- **Weirdness strongest during Extend/Bridge** — Primary cause of style drift. Keep conservative during Extend.
- **Anchor note restating** — Restate genre, mood, key, instrument palette with each extension.
- **Forbidden element phrasing** — "No new hooks/drums/riffs" more effective than positive instruction alone.
- **2-3 extension chain limit** — Quality degrades beyond that. Cover feature re-synthesizes to clean signal path.
- **Persona instability with Extend** — Personas historically unreliable during Extend operations.
- **Extend Anti-Drift Toolkit** — 7-technique ranked guide added to suno-parameter-map.
- **Genre-specific outro templates** — Gospel, Rock, Lo-fi, EDM, Reggae ending patterns.

### New Findings — Metatags

- **Asterisk sound effect syntax** — `*rainfall*`, `*vinyl crackle*` etc. confirmed working as inline sound effects. Exception to "no asterisks" rule.
- **New Effect tags** — `[Effect: Bitcrusher]`, `[Effect: Autopan]`, `[Effect: Sidechain]`
- **`[Callback: ...]` upgraded** — HIGH reliability for Extend/Replace workflows (community-validated). Experimental for standard generation.
- **Ending tag variants** — `[Soft End]`, `[Dramatic End]`, `[Instrumental End]`, `[Slow Fade Out]`, `[Fast Fade Out]`, `[Instrumental Fade Out]`, `[Cinematic Fade Out]`
- **Noodling-prevention combo** — `[Outro] descriptive text [End]` stacking more effective than either alone.
- **Accelerando/Ritardando grid-loss warning** — Can lose rhythmic grid for remainder of track. BPM tag as recalibration anchor after disruption.
- **Three-layer vocal specification** — Character + Delivery + Effects for maximum vocal control.
- **Vocal delivery reliability tiers** — HIGH/MEDIUM/LOW classification from HookGenius 300+ tag testing.
- **Non-functional tags documented** — `[Bilingual]`, `[Spanglish]`, `[Live Version]`, `[Mono]`, `[Wide Stereo]`, `[Clean Lyrics]`/`[Explicit]` confirmed ineffective.
- **Falsetto confirmed LOW reliability** — Style prompt phrasing more effective than metatag.

### New Findings — Studio & Editing

- **Replace Section sweet spot 15-20 seconds** — Under 5 = disjointed, over 30 = model loses thread.
- **Heal Edits technique** — Apply on the following section after Replace to blend timbre shifts.
- **Remaster is full regeneration** — Not a filter. Instrumentals benefit more than vocals. "Improved fidelity with reduced soul." One pass usually sufficient.
- **Remove FX boosts loudness up to 5 LUFS** — Check levels after applying.
- **EQ for AI shimmer** — Roll off ultra-highs on stems with generation artifacts.
- **Genre-specific Warp Marker quantize** — EDM tight, Trap medium, Afrobeat light-medium, Soul/R&B light.
- **Credit waste prevention framework** — 0-50 learning, 50-80 discipline, 80+ stop and export.
- **Known bugs** — "Scratched CD" loop effect, Lyric Cache bug on Replace Section.
- **Aggressive mastering limiter** — Export raw stems for professional release.

### Documentation

- Added community research sources with URLs to SUNO-REFERENCE, model-prompt-strategies, metatag-reference, STUDIO-EDITOR-REFERENCE, and suno-parameter-map
- Updated validation dates across all reference files to April 6, 2026
- Created CHANGELOG.md

### Files Changed

- `suno-agent-band-manager/references/SUNO-REFERENCE.md`
- `suno-agent-band-manager/references/STUDIO-EDITOR-REFERENCE.md`
- `suno-style-prompt-builder/references/model-prompt-strategies.md`
- `suno-feedback-elicitor/references/suno-parameter-map.md`
- `suno-lyric-transformer/references/metatag-reference.md`
- `package.json`

---

## [1.4.0] - 2026-04-02

Update to BMB v1.5.0 standards, rename module from bmad-suno-* to suno-*.

---

## [1.1.3] and earlier

See git history for prior releases.
