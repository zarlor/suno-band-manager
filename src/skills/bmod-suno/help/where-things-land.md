---
title: Where the suno module keeps things
when: the user asks where songs, profiles, playlists or analysis are saved, or what the setup answers change
tags: [folders, setup, config, docs]
related: [suno/suno-agent-band-manager, suno/suno-band-profile-manager]
---

# Where things land

The creative catalog lives under `docs/`, because it is the user's durable work and travels with the project: band profiles in the folder chosen at setup as `modules.suno.band_profiles_folder` (default `{project-root}/docs/band-profiles`), with each band's playlist file beside that folder; saved songs and lyrics in `modules.suno.songbook_folder` (default `{project-root}/docs/songbook`); work-in-progress fragments, feedback history and audio analysis in `docs/` too. Transient working files (the style prompt builder's ledger, the playlist sequencer's working notes) go under the BMad output folder instead. Mac's memory lives in `_bmad/memory/suno-agent-band-manager/`.

The other answers are `modules.suno.suno_tier` (which models and features Mac recommends), `modules.suno.default_mode` (demo, studio or jam), `modules.suno.refinement_output` (changes or full) and `modules.suno.pytorch_audio_tools` (on or off). `bmad setup suno` shows and changes the answers.
