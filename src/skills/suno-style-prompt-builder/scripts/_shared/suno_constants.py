#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Suno platform constants — single source of truth for all module scripts.

When Suno adds a new model or changes limits, update HERE ONLY.
"""

# Suno models. The v6 family launched 2026-09-09 and Suno retired every earlier
# model the same day: a retired model can no longer generate, but songs made on
# it stay playable, and older profiles, songbook entries, and feedback records
# still name it — so retired names stay VALID (recognized), just not CURRENT.
# v6.1 and v6.1-wild joined on 2026-12-14 beside the v6 three (Suno's help and
# pricing pages); the MCP's account-usage listed both labels that day.
CURRENT_MODELS = frozenset({"v6", "v6-wild", "v6-mini", "v6.1", "v6.1-wild"})
RETIRED_MODELS = frozenset({
    "v4.5-all", "v4 Pro", "v4.5 Pro", "v4.5+ Pro", "v5 Pro", "v5.5 Pro"
})
MODEL_RETIREMENT_DATE = "2026-09-09"
VALID_MODELS = CURRENT_MODELS | RETIRED_MODELS
DEFAULT_MODEL = "v6"  # Pro/Premier default; v6-wild is the exploratory sibling. Suno names no default since v6.1 (2026-12-14).

# Tier definitions
VALID_TIERS = frozenset({"free", "pro", "premier"})
PAID_TIERS = frozenset({"pro", "premier"})
FREE_TIER_MODEL = "v6-mini"

# Style prompt character limits per model. The v6 family keeps the 1,000-char
# style field (day-one vendor testing, 2026-09-09) — like every figure here,
# community-attested rather than documented by Suno. v6.1 and v6.1-wild are
# assumed to keep it (unverified, 2026-12-14).
STYLE_PROMPT_LIMITS = {
    "v6": 1000,
    "v6-wild": 1000,
    "v6-mini": 1000,
    "v6.1": 1000,
    "v6.1-wild": 1000,
    # retired models (still recognized for older records)
    "v4 Pro": 200,
    "v4.5-all": 1000,
    "v4.5 Pro": 1000,
    "v4.5+ Pro": 1000,
    "v5 Pro": 1000,
    "v5.5 Pro": 1000,
}
STYLE_PROMPT_DEFAULT_MAX = 1000

# Critical zone: first N chars have strongest influence on generation
CRITICAL_ZONE = 200

# Exclusion prompt limits
EXCLUSION_RECOMMENDED_MAX = 200
EXCLUSION_HARD_MAX = 300

# Lyrics character limits (v4.5+ through v6 — v6 unchanged per day-one testing)
# Hard limit: 5,000 chars — content beyond this is silently truncated
# Quality budget: ~3,000 chars — beyond this, Suno rushes through sections
SUNO_LYRICS_HARD_LIMIT = 5000
SUNO_LYRICS_QUALITY_BUDGET = 3000

# ---------------------------------------------------------------------------
# Style-prompt safety triggers — enumerable exact-string detection.
#
# These mirror the load-bearing tables in the suno-style-prompt-builder skill's
# references/safety-tables.md ("Scream/Harsh Vocal Triggers" and "Dangerous Words
# and Keyboard Triggers").
#
# DETECTION is deterministic and lives here / in the script; the SUBSTITUTION
# decision stays with the LLM (which safe alternative to use, whether the
# context already pairs a heavy genre with a positive vocal instruction, etc.).
# The reference file remains the source of truth for the *fix* guidance.
# ---------------------------------------------------------------------------

# Heavy-genre terms that pull screaming / harsh vocals unless paired with an
# explicit positive vocal instruction in the same prompt. Detection flags an
# UNPAIRED occurrence; the LLM decides the substitution or the pairing.
HEAVY_VOCAL_TRIGGERS = frozenset({
    "metal", "sludge", "death", "thrash", "black", "doom",
})

# Positive vocal phrases that, when present, "pair" a heavy genre term so it no
# longer reads as an unpaired scream trigger. Substrings, matched case-insensitively.
VOCAL_SAFE_PAIRINGS = (
    "raw melodic singing",
    "melodic singing",
    "clean singing",
    "clean vocals",
    "gritty male vocals",
    "gritty female vocals",
    "gritty vocals",
    "melodic vocals",
    "sung vocals",
    "soulful vocals",
)

# Words that reliably pull keyboard/synth-heavy, theatrical, or cinematic-light
# arrangements when guitars/bass should lead. Detection flags presence; the
# reference file carries the per-word rewrite (e.g. "cinematic" -> "dynamic
# shifts, building from gentle to crushing"; "rock opera" -> "power ballad,
# dynamic shifts, building from gentle to crushing").
#
# These are TEXTURE / PRODUCTION modifiers, not genres — deliberately kept OUT
# of GENRE_SIGNALS below so a prompt whose only "genre-ish" word is `cinematic`
# or `orchestral` still trips the "no genre front-loaded" check instead of being
# mistaken for a real genre. (A word must not both satisfy front-loading AND read
# as a dangerous keyboard pull — that is a self-contradicting validator signal.)
KEYBOARD_PULL_WORDS = frozenset({
    "baroque", "orchestral", "cinematic", "rock opera",
})

# Exclamation mark in lyrics/prompt pushes vocal delivery toward shouting.
SHOUT_TRIGGER_CHAR = "!"

# Genre / subgenre keywords for front-loading detection. Kept deliberately broad
# so the validator does not falsely report "no genre keyword" for the southern /
# heavy / atmospheric lanes this module works in. ADD here when a real genre term
# trips a false negative; this is a detection aid, not an exhaustive taxonomy.
#
# Deliberately EXCLUDES the KEYBOARD_PULL_WORDS texture modifiers (orchestral,
# cinematic, baroque, rock opera): those are production/texture flavor, not
# genres, and counting them as genres would let a textureless prompt pass
# front-loading while the same word is flagged as a dangerous keyboard pull —
# a self-contradicting signal. Keep the two sets disjoint.
GENRE_SIGNALS = frozenset({
    # broad families
    "rock", "pop", "folk", "jazz", "blues", "electronic", "hip hop", "hip-hop",
    "r&b", "country", "classical", "metal", "punk", "indie", "soul", "funk",
    "ambient", "lo-fi", "lofi", "dance", "edm", "house", "techno", "rap",
    "acoustic", "reggae", "latin", "alternative",
    "grunge", "shoegaze", "post-punk", "synth", "synthwave", "disco",
    # rock / metal subgenres and lanes this module actually uses
    "heartland", "southern rock", "heartland rock", "swamp metal", "swamp",
    "prog rock", "prog", "progressive", "groove metal", "doom", "sludge",
    "post-metal", "post-hardcore", "hardcore", "hard rock", "speed metal",
    "slowcore", "americana", "singer-songwriter", "stoner", "psychedelic",
    "psych", "garage", "emo", "darkwave", "dirge", "breakbeat", "second-line",
    "brass band", "new orleans", "nola", "gospel", "bluegrass", "ballad",
    "power ballad", "dark alternative",
    # added 2026-09-12: lanes whose genre word was missing
    "thrash", "krautrock", "rockabilly",
    # added 2026-10-15: roots, world and dance lanes that read as "no genre" (old-time string-band waltz)
    "old-time", "string band", "string-band", "appalachian", "waltz", "celtic", "cajun", "zydeco",
    "honky-tonk", "outlaw country", "western swing", "bossa nova", "samba", "flamenco", "tango",
    "afrobeat", "ska", "dub", "trap", "drill", "metalcore", "industrial rock", "chamber pop",
    "lullaby", "sea shanty", "shanty", "polka", "big band", "swing", "motown", "doo-wop",
})


# ---------------------------------------------------------------------------
# Crowd-noise words and Audio Influence ranges (validate_prompt.py).
# ---------------------------------------------------------------------------

# The "live" word family pulls "live album" crowd texture (live recording,
# live-band drums, live energy...); crowd/audience words invite group vocals
# and audience noise by association.
CROWD_NOISE_WORDS = frozenset({
    "live", "crowd", "audience", "concert", "festival", "stadium", "arena", "anthemic",
})

# Audio Influence effective ranges by slot. A Persona works at 15-25%; a Voice
# at 35-95% (55-70% balanced, 75-85% identity-focused). A value from one range
# in the other slot is a range error, not a tuning choice.
PERSONA_AUDIO_INFLUENCE_RANGE = (15, 25)
VOICE_AUDIO_INFLUENCE_RANGE = (35, 95)
