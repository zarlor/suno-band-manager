# Map: Production, Mix and Mood

Production character, mix space, era, and mood or vibe. `map_adjustments.py` maps production that is too polished, too rough, too wet or too dry, and a mood that is too happy, too dark, too generic or too weird; these rows are the rest.

## Production and mix

| Feedback | Add to style prompt | Slider |
|---|---|---|
| "Sounds compressed" | "dynamic range, open mix, breathing room" | — |
| "Stereo feels narrow" | "wide stereo field, panoramic, expansive" | — |
| "Sounds dated" | "modern production, contemporary sound" | — |

For "too rough", production-quality words such as "punchy drums, wide stereo field, crisp high-end, warm bass" sit well beside what the script adds. More descriptors with predictable effects: "airy" puts reverb and space on the vocals; "gated drums" gives 80s drum processing; "vintage Rhodes" is more specific and effective than "piano".

## Production pairs

When the user is between two production characters, offer only the pairs that fit and ask where the take sits now and where they want it; the gap sets the size of the change.

| Pair | Toward the first → Suno | Toward the second → Suno |
|------|----------------|-----------------|
| Atmospheric ↔ Punchy | "atmospheric": reverb, space, ambient pads | "punchy": low-end presence, tight transients |
| Lo-fi warmth ↔ Polished radio-ready | "lo-fi warmth": vintage character, low-pass filtering | "polished radio-ready": clean, modern, commercial mix |
| Driving ↔ Lush | "driving": forward momentum, energetic basslines | "lush": layered pads, dense production |
| Unpolished ↔ Produced | "unpolished room sound", "natural room ambience", "single-take band performance": less processed | "wide stereo", spatial separation, processed |

## Descriptor families in the lyrics

Placed before the section they should affect, these give more targeted control than style-prompt words: `[Atmosphere: Dreamy]` (the vibe or setting feels wrong), `[Texture: Grainy]` / `[Texture: Velvet]` (too smooth or too rough), `[Effect: Lo-fi]`, `[Effect: Reverb: Hall]`, `[Effect: Delay: Ping-pong]`, `[Effect: Distortion]`, `[Effect: Radio Filter]` (too dry, too wet, needs an effect).

## Mood and vibe

| Feedback | Add to style prompt | Slider |
|---|---|---|
| "Not emotional enough" | "emotional, yearning, deeply felt, passionate" | Style Influence ↑ |
| "Too dramatic" | "understated, subtle, restrained, casual" | — |
| "Too modern / wrong era" with a Persona loaded | Personas anchor the sound to their source song's era | Audio Influence 10–15%, or generate without the Persona |
| "A genre element is too dominant" / "genre fusion went wrong" | Front-loaded terms dominate; the first ~200 characters are the critical zone | Move that keyword later rather than removing it, softened as "with [genre] accents" or "[genre] undertones"; for a fusion gone wrong, one dominant genre first |
