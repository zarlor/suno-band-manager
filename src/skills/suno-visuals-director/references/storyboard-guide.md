# Storyboard & Shot-List Guide

Standalone guide for turning a song's measured structure, lyrics, and band identity into a coherent music-video storyboard usable in Suno Visuals (web or MCP) or external video tools.

## 1. Anchor to the song before inventing shots

Read the song's lyrics (or songbook entry) and its timing scaffold from `uv run "{skill-root}/scripts/visuals_plan.py" scaffold` before writing a single shot prompt:
- **Section energy drives visual pacing:** use `mix_lufs` and `step_lu` from the archived `-section-map.json` (produced by the `suno-feedback-elicitor` skill when available) so loud lifts (`+2 LU` or more) get wider movement, lighting shifts, or hero motion shots, while sparse drops (`-2 LU` or more) hold stillness, close framing, or negative space.
- **Honour the song's real meaning:** read the full songbook entry or lyrics before pitching a concept — song titles alone invert themes reliably.
- **Respect band visual DNA:** check the band profile (if one exists) for mood, atmosphere, setting, and what to avoid.

## 2. Style Bible (keep short and concrete)

Lock four anchors once and carry them across every shot so cuts read as one film: **Medium & Lens**, **Palette & Lighting** (2–3 dominant tones plus one climax accent), **Camera Grammar** (movement shifts across verse, chorus, and breakdown), and **Avoids** (text/watermarks, anatomical glitches, or polish that fights the song's texture).

## 3. Characters & Sets (continuity without lip-sync traps)

- **Name every recurring character and set consistently.** Suno Sequences inject `"Image 1, Image 2: <Name> — <description>"` when a shot cites `characters` or `set`, so reuse the exact same name in the shot prompt.
- **Leave `set` empty on unrelated prop/insert shots.** Attaching a set whose reference image has a prominent hero landmark (e.g., a colossal bell) to a close-up of a different object (e.g., a music box) bleeds the landmark into the frame — and describing the landmark again in the prompt can double it.
- **Reference budget:** 1 to 3 reference images per character or set in Suno Visuals (generated, preset via `characters-list` with `presets: true`, or uploaded).
- **Avoid real-person / copyrighted IP prompts:** Suno's visual safety filters block named real artists, public figures, and copyrighted characters.
- **Direct around lip-sync limits:** when the target model lacks reliable lip sync (`lip_sync: false`), avoid tight frontal singing close-ups and lean on non-lip-sync framing plus synced on-screen lyrics (`lyrics: true`) or a dedicated lip-sync tool for explicit singing shots.

## 4. Single Source of Truth (`plan.json` -> `storyboard-{song-slug}.md`)

Store the structured plan in `plan.json` (Style Bible, `characters`, `sets`, `shots`, aspect, `lyrics`, optional `song_id` and `wallet_credits`), then render the Markdown storyboard deterministically:

```bash
uv run "{skill-root}/scripts/visuals_plan.py" render --plan <plan.json> -o <storyboard-{song-slug}.md>
```

Platform handoff notes to attach beside the rendered storyboard:
- **Suno Visuals (web or MCP):** start with a low-cost keyframe animatic + free `sequence-export` (`lyrics: true`) before animating hero shots.
- **External video generators:** test one 10–15 s chorus chunk first to lock look and wardrobe; reserve dedicated lip-sync tools for explicit singing close-ups; assemble on the beat in an NLE using the exact `time_range` column.
