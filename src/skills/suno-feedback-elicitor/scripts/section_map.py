#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"  # librosa>=1.1 requires Python 3.13
# dependencies = ["demucs>=4.0.1", "torch>=2.1", "faster-whisper>=1.1", "librosa>=1.1", "numpy>=2.3", "pyloudnorm>=0.2"]
# ///
"""Section map — where each tagged section of the lyrics landed in a render, and how it sounds.

Compares a render with the lyrics it was generated from, section by section:

1. Demucs (htdemucs) separates the vocal stem from the band.
2. faster-whisper transcribes the vocal stem with word timestamps. Passes
   alternate between only the stretches where the stem is singing (so Whisper
   can't invent speech over a long instrumental intro) and the whole stem (so
   quiet lines the singing detector missed are still heard). The isolated
   vocal transcribes far better than the full mix. The lyrics are NOT given to
   Whisper as a hint, so it reports what was sung, not what was expected.
   Consistency comes from averaging, not from switching features off: Demucs
   averages several seeded time-shifts (cleaner stems, same stems every run),
   and Whisper keeps its fallback retries, seeded, over several passes. Section
   times are the median across passes. Whisper drops words far more often
   than it invents an exact lyric line, so a line counts as not heard only
   when every pass misses it. Added words need most passes to agree, since
   Whisper can invent words; the rest are listed as possible.
3. The transcript is aligned to the lyric lines (fuzzy word matching), which
   gives every tagged section a start and end time. It works even where Suno
   runs sections together, because the words mark the boundaries, not gaps.
   Sections with no lyrics ([Guitar Solo], [Intro]) are placed in the space
   between their sung neighbours and marked as inferred; each carries
   `novelty_edges_s`, the self-similarity novelty edges inside that space
   (`_shared/section_novelty.py`), as candidates for where it really starts
   and ends. About half such candidates are real edges, so the ear decides. An untagged lead-in
   or tail of 5 s or more gets its own row.
4. Each section gets: mix loudness and the step from the section before,
   vocal-minus-band loudness (LU), tempo and feel (Beat This! when the PyTorch
   audio tools are on, else librosa), key, and the harmonic-layer key
   (`harmonic_key`: Krumhansl-Schmuckler over the chroma of the HPSS harmonic
   component, so drums and transients don't pull the reading; with the
   runner-up key and the best-major minus best-minor correlation, which says
   how close a section sits to its relative major or minor) and spectral
   centroid (brightness, Hz). With librosa, a second
   overall reading at a slow starting tempo (start_bpm=80) is reported too;
   ~2x apart from the default reading flags a likely halftime ambiguity.

Also reports words added to the lyrics: a run of words inside a section that
isn't in the lyric. The usual shape is a hook repeated with an extra word
slipped into the repeat — e.g. against a lyric line "one more spin, one more
spin" a take sang "one more spin, one more spin, get more spin", and the
"get more spin" run is what gets flagged. Whole-line repeats are listed
separately (often fine, judged by ear); fragments of a line are marked as
partial repeats. A run that only shares a line's words, without repeating
itself, stays an addition with a `looks_like_riff_of` hint naming the line, so
the ear decides. Fillers (oh, yeah, whoa) are ignored.

It also reports lyric lines that weren't heard (dropped or changed words) and
vocals outside any lyric section: ad-libs, repeats, invented lines, and
wordless vocalizing (an "ooh-whoa" fill, scat, a held vowel), which Whisper
leaves untranscribed. v5.5-era renders scatted a lot; v6 seems to do it less.

Descriptive, not a verdict: transcription of sung vocals is imperfect, so a
"not heard" line is a prompt to listen, not proof of a change.

Lyrics: a plain text file, or a Markdown package/songbook doc. From Markdown,
the fenced block with the most section tags is used (--lyrics-block picks
another). With no fenced block that carries section tags, the whole text is
read as lyrics minus Markdown headings, table rows, quotes and bold label
lines. The word matcher reads Latin letters and digits only, so lyrics in
another script (Cyrillic, Japanese, Greek) fail with a reason rather than
reporting every section as instrumental.

Optional and heavy: PyTorch, the htdemucs weights (~80 MB) and a Whisper model,
downloaded on first use. Demucs uses a CUDA GPU when present. Whisper runs on
CPU by default (int8); `--whisper-device cuda` needs CUDA 12 cuBLAS/cuDNN
libraries, which the PyTorch CUDA 13 build doesn't provide, and falls back to
CPU when they're missing.

Usage:
    uv run section_map.py <audio-file> --lyrics <lyrics-or-package-file> [options]

    uv run section_map.py "docs/audio/my-band/Song.mp3" --lyrics docs/songbook/my-band/song.md --format text

Writes: the JSON archive (default ON) under the project that holds the audio
(the nearest folder above it with `_bmad/`), or under the working directory
when there is none.

Exit codes:
  0 = success
  1 = usage error, audio or lyrics not found, no section tags, lyrics with no
      Latin-script words, audio that could not be read or analyzed, or an -o
      file that could not be written. The reason is the JSON failure object on
      stdout and one line on stderr.
  2 = missing dependencies
"""

import argparse
import difflib
import json
import os
import re
import statistics
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from audio_deps import require_modules
from gpu_turn import heavy_turn
from json_archiver import find_project_root, input_archive_identifier, resolve_archive_arg, write_archive
from section_novelty import edges_between, novelty_edges
from tempo_source import (SOURCE_LABELS, SHIFT_THRESHOLD, add_tempo_source_arg, beat_this_readings, feel_name,
                          slow_prior_fields, resolve_tempo_source, usable)

SCRIPT_NAME = "section-map"
VERSION = "1.3.1"
INSTALL_CMD = f"uv run {Path(__file__).resolve()}  (provisions every dependency from the PEP 723 header)"
DEMUCS_MODEL = "htdemucs"
WHISPER_MODEL = "medium"
WHISPER_PASSES = 3
GPU_SHIFTS = 5  # averaged Demucs time-shifts on a GPU; CPU default is 1 (each shift is a full separation)
# A section whose vocal stem sits this far below the band is residual bleed, not singing.
VOCAL_ABSENT_LU = -15.0
# Matched words further apart than this belong to different passes (a repeated chorus line matched out of place).
CLUSTER_GAP_S = 12.0
MIN_MATCHED_WORDS = 3
SUNG_COVERAGE = 0.5
PARTLY_COVERAGE = 0.25
LINE_HEARD_SHARE = 0.34
# Added words: a run of unmatched heard words must add at least this many words and letters beyond
# the lyric words it sits in place of. Below that it's a mishearing ("runnin'" heard as "run at"),
# not an addition.
MIN_ADDED_TOKENS = 2
MIN_ADDED_LETTERS = 6
# A run that sounds like the lyric words it replaces (letter similarity) is a mishearing.
MISHEARD_SIMILARITY = 0.6
# Words tacked onto a section's first or last line ("find the universe… of cracks") sit just outside
# its matched span; look this far past the last lyric word and before the first for them.
EDGE_ADD_S = 4.0
# Share of an added run's tokens found, in order, in a lyric line for it to count as a repeat of it.
REPEAT_MATCH = 0.8
FILLERS = frozenset({"oh", "ohh", "ooh", "oooh", "ah", "ahh", "yeah", "yeh", "yea", "hey", "whoa", "woah", "wo",
                     "uh", "na", "la", "mm", "hmm", "ha"})
FRAME_S = 0.5
# An untagged lead-in or tail at least this long gets its own row.
EDGE_MIN_S = 5.0
# Whisper invents words over quiet or bleed-only stretches; below this mean word probability, say so.
LOW_CONFIDENCE = 0.5
# Whisper transcribes only where the vocal stem is singing, padded by this much each side.
CLIP_PAD_S = 0.75

SECTION_HEAD_RE = re.compile(
    r"^(?:final\s+|last\s+)?(intro|verse|pre-?chorus|chorus|post-?chorus|hook|refrain|bridge|breakdown|build-?up|"
    r"build|drop|bass\s+drop|strings\s+rise|interlude|instrumental|(?:[\w-]+\s+)?solo|"
    r"(?:drum\s+|percussion\s+)?break|big\s+finish|reprise|outro|coda|end|fade\s*(?:out|in))\b",
    re.IGNORECASE,
)
TAG_LINE_RE = re.compile(r"^\s*\[([^\]]+)\]\s*$")
# Delivery tags inside a lyric line ("...the storm [Silence]") aren't sung words.
INLINE_TAG_RE = re.compile(r"\[([^\]]*)\]")
FENCE_RE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)

MARKDOWN_NON_LYRIC = ("#", "|", ">", "**")

PITCH_CLASSES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
MAJOR_PROFILE = (6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88)
MINOR_PROFILE = (6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17)


def fail(message):
    """Exit 1 with the JSON failure object on stdout and the reason on stderr.

    Usage errors come here too: exit 2 is kept for missing dependencies, which is
    how the skill's prompts read it.
    """
    print(json.dumps({"script": SCRIPT_NAME, "status": "fail", "error": message}))
    print(message, file=sys.stderr)
    sys.exit(1)


def write_output(text, path):
    """Print the report, or write it to -o (creating its folder); an unwritable path fails with a reason."""
    if not path:
        print(text)
        return
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text + "\n", encoding="utf-8")
    except OSError as exc:
        fail(f"Cannot write {path}: {exc.strerror or exc}; nothing archived")


# ---------------------------------------------------------------- lyrics

def tag_head(tag):
    """A tag's name before its cue: "Verse 1 - tight lockstep" -> "Verse 1"."""
    return re.split(r"\s+[-–—]\s+", tag.strip(), maxsplit=1)[0].strip()


def is_section_tag(line):
    m = TAG_LINE_RE.match(line)
    return bool(m) and bool(SECTION_HEAD_RE.match(tag_head(m.group(1))))


def fenced_blocks(text):
    """Fenced blocks that carry at least one section tag, in document order."""
    return [b for b in FENCE_RE.findall(text) if any(is_section_tag(l) for l in b.splitlines())]


def extract_lyrics(text, block=None):
    """The lyric text: the fenced block with the most section tags (or the Nth tagged block), else the whole text.

    With no tagged fenced block the whole text is the lyrics, minus the lines a
    Markdown doc wraps around them (headings, table rows, quotes, bold labels),
    which would otherwise be read as lyric lines and reported as not heard.
    """
    blocks = fenced_blocks(text)
    if block is not None:
        if not 1 <= block <= len(blocks):
            raise ValueError(f"--lyrics-block {block}: the file has {len(blocks)} tagged block(s)")
        return blocks[block - 1]
    if not blocks:
        return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith(MARKDOWN_NON_LYRIC))
    return max(blocks, key=lambda b: sum(1 for l in b.splitlines() if is_section_tag(l)))


def parse_sections(text):
    """(sections, song_modifiers). Each section: {tag, name, cue, modifiers, inline_tags, lines}.

    Section tags open a section; other bracket tags ([Vocal Style: clean], a
    standalone [Silence]) are modifiers of the current section, or of the whole
    song before the first section. Tags inside a lyric line (the end-of-line
    [Silence] breathing device) are stripped from the sung text and listed in
    inline_tags. [End] stops parsing. Untagged lines before any section form an
    "(untagged)" section.
    """
    sections, song_modifiers = [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = TAG_LINE_RE.match(line)
        if m:
            tag = m.group(1).strip()
            head = tag_head(tag)
            if SECTION_HEAD_RE.match(head):
                if head.lower() == "end":
                    break
                cue = tag[len(head):].strip(" -–—") or None
                sections.append({"tag": tag, "name": head, "cue": cue, "modifiers": [], "inline_tags": [],
                                 "lines": []})
            elif sections:
                sections[-1]["modifiers"].append(tag)
            else:
                song_modifiers.append(tag)
            continue
        inline = [t.strip() for t in INLINE_TAG_RE.findall(line)]
        line = INLINE_TAG_RE.sub(" ", line)
        line = re.sub(r"\s+", " ", line).strip()
        if not sections:
            sections.append({"tag": "(untagged)", "name": "(untagged)", "cue": None, "modifiers": [],
                             "inline_tags": [], "lines": []})
        for t in inline:
            if t and t not in sections[-1]["inline_tags"]:
                sections[-1]["inline_tags"].append(t)
        if line:
            sections[-1]["lines"].append(line)
    return sections, song_modifiers


def tokenize(text):
    """Lower-case ASCII word tokens; apostrophes dropped (don't -> dont), other punctuation splits."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().replace("'", "")
    return re.findall(r"[a-z0-9]+", text)


def unalignable(sections):
    """True when the lyrics have lines but none yields a word the matcher can read (a non-Latin script)."""
    lines = [l for s in sections for l in s["lines"]]
    return bool(lines) and not any(tokenize(l) for l in lines)


# ---------------------------------------------------------------- alignment

def similar(a, b):
    if a == b:
        return True
    if min(len(a), len(b)) < 3:
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


def align(lyric, heard, match=2, mismatch=-1, gap=-1):
    """Global alignment of lyric tokens to heard tokens -> [(lyric_index, heard_index)] for matched pairs."""
    n, m = len(lyric), len(heard)
    cache = {}
    prev = [j * gap for j in range(m + 1)]
    trace = [bytearray(m + 1) for _ in range(n + 1)]
    for j in range(1, m + 1):
        trace[0][j] = 2
    for i in range(1, n + 1):
        cur = [i * gap] + [0] * m
        trace[i][0] = 1
        a = lyric[i - 1]
        for j in range(1, m + 1):
            key = (a, heard[j - 1])
            s = cache.get(key)
            if s is None:
                s = cache[key] = match if similar(*key) else mismatch
            d, u, left = prev[j - 1] + s, prev[j] + gap, cur[j - 1] + gap
            # On ties, skip a heard word before taking the diagonal: extra words then land after
            # the lyric they follow, not inside it. E.g. heard "one more spin, one more spin,
            # get more spin" against the line "one more spin, one more spin" reports the extra
            # "get more spin" as following that line rather than splitting it.
            if left >= d and left >= u:
                cur[j], trace[i][j] = left, 2
            elif d >= u:
                cur[j] = d
            else:
                cur[j], trace[i][j] = u, 1
        prev = cur
    pairs, i, j = [], n, m
    while i > 0 and j > 0:
        t = trace[i][j]
        if t == 0:
            if cache[(lyric[i - 1], heard[j - 1])] == match:
                pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif t == 1:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]


def main_cluster(items, max_gap=CLUSTER_GAP_S):
    """The largest run of (time, payload) items whose neighbours sit within max_gap seconds."""
    items = sorted(items)
    if not items:
        return []
    runs, run = [], [items[0]]
    for it in items[1:]:
        if it[0] - run[-1][0] > max_gap:
            runs.append(run)
            run = []
        run.append(it)
    runs.append(run)
    return max(runs, key=len)


def repeat_candidates(sections, max_window=4):
    """What an extra run may repeat: every lyric line, plus runs of 2-4 consecutive lines in a section.

    A phrase can span lines ("NOT / BUILT / THAT / WAY" sung again as one phrase), so a repeat of it
    should match the lines together, not one at a time.
    """
    out = []
    for sec in sections:
        lines = sec["lines"]
        out.extend(lines)
        for n in range(2, max_window + 1):
            out.extend(" / ".join(lines[i:i + n]) for i in range(len(lines) - n + 1))
    return out


def _canonical(tokens, all_lines):
    """Map near-spellings onto the lyric's own words ("doing" -> "doin", "root" -> "roo")."""
    vocab = {t for line in all_lines for t in tokenize(line)}
    out = []
    for t in tokens:
        if t not in vocab:
            t = next((v for v in vocab if similar(t, v)), t)
        out.append(t)
    return out


def _classify_added(tokens, all_lines):
    """repeat (a whole lyric line again), partial repeat (a fragment of one), or added, plus the line it repeats."""
    tokens = _canonical(tokens, all_lines)
    best_frac, best_line, best_len = 0.0, None, 0
    for line in all_lines:
        lt = tokenize(line)
        if not lt:
            continue
        found = sum(b.size for b in difflib.SequenceMatcher(None, tokens, lt, autojunk=False).get_matching_blocks())
        frac = found / len(tokens)
        if frac > best_frac or (frac == best_frac and abs(len(lt) - len(tokens)) < abs(best_len - len(tokens))):
            best_frac, best_line, best_len = frac, line, len(lt)
    if best_frac >= REPEAT_MATCH:
        return ("repeat" if len(tokens) >= REPEAT_MATCH * best_len else "partial repeat"), best_line
    # Riffing: a run built from one line's words over and over ("and another one after that / after
    # that, after that ...", or "CHOMP! CHOMP!") repeats that line even though it's longer than it.
    # "Over and over" is required: a run that merely shares a line's common words ("I know you"
    # against "I don't know if you ...") is new material, so it stays added (see riff_of).
    line = _shared_words_line(tokens, all_lines)
    if line is not None and len(set(tokens)) < len(tokens):
        return "partial repeat", line
    return "added", None


def _shared_words_line(tokens, all_lines):
    """The first lyric line whose words make up REPEAT_MATCH of the (canonical) tokens, else None."""
    for line in all_lines:
        vocab = set(tokenize(line))
        if vocab and sum(t in vocab for t in tokens) >= REPEAT_MATCH * len(tokens):
            return line
    return None


def riff_of(tokens, all_lines):
    """For a run classified as added: the line it shares most of its words with, else None.

    A hint, not a verdict -- whether the run riffs on that line or adds new words is the ear's call.
    """
    return _shared_words_line(_canonical(tokens, all_lines), all_lines)


def _run_entry(words, run, gap, anchor, position, after_line, all_lines):
    """An added-words entry for a run of unmatched heard words, or None when it doesn't add to the lyric.

    The run is weighed against `gap`, the lyric words it sits in place of: it counts only when it
    adds MIN_ADDED_TOKENS words and MIN_ADDED_LETTERS letters beyond them and doesn't sound like them.
    """
    tokens = [t for wi in run for t in tokenize(words[wi]["word"])]
    if not tokens or all(t in FILLERS for t in tokens):
        return None
    heard_letters, gap_letters = "".join(tokens), "".join(gap)
    if len(tokens) - len(gap) < MIN_ADDED_TOKENS or len(heard_letters) - len(gap_letters) < MIN_ADDED_LETTERS:
        return None
    if gap and difflib.SequenceMatcher(None, heard_letters, gap_letters).ratio() >= MISHEARD_SIMILARITY:
        return None
    kind, repeat_of = _classify_added(tokens, all_lines)
    probs = [words[wi].get("probability", 1.0) for wi in run]
    entry = {"anchor": anchor, "start_s": round(words[run[0]]["start"], 2),
             "text": " ".join(words[wi]["word"].strip() for wi in run), "kind": kind, "repeat_of": repeat_of,
             "replaces": " ".join(gap) or None, "probability": round(statistics.mean(probs), 2),
             "position": position, "after_line": after_line}
    if kind == "added":
        hint = riff_of(tokens, all_lines)
        if hint:
            entry["looks_like_riff_of"] = hint
    return entry


def _added_runs(words, matched_lt, first_w, last_w, owner, lyric_tokens, sec_lines, all_lines,
                sec_lt_range=None, free_before=None, free_after=None, prev_trail=(), next_lead=()):
    """Runs of heard words that add to the section's lyric.

    Inside the section: unmatched words between its first and last matched words. At its edges:
    unmatched words within EDGE_ADD_S of the first or last lyric word, up to the neighbouring
    sections' words (free_before / free_after are the word indices the edges may reach). Edge runs
    are also weighed against the neighbour's unmatched opening (next_lead) or closing (prev_trail)
    lyric words, so the next section's misheard first words ("Looking to" for "Look into") aren't
    taken for an addition.
    """
    out, run, prev_lt = [], [], None
    for wi in range(first_w, last_w + 1):
        if wi in matched_lt:
            if run and prev_lt is not None:
                li_before, li_after = owner[prev_lt][1], owner[matched_lt[wi]][1]
                e = _run_entry(words, run, lyric_tokens[prev_lt + 1:matched_lt[wi]], prev_lt,
                               "inside a line" if li_before == li_after else "between lines",
                               sec_lines[li_before], all_lines)
                if e:
                    out.append(e)
            run = []
            prev_lt = matched_lt[wi]
        elif tokenize(words[wi]["word"]):
            run.append(wi)
    if sec_lt_range is None:
        return out
    lo_lt, hi_lt = sec_lt_range
    last_lt, first_lt = matched_lt[last_w], matched_lt[first_w]
    # After the last lyric word ("…find the universe, of cracks").
    tail = [wi for wi in (free_after or []) if words[wi]["start"] <= words[last_w]["end"] + EDGE_ADD_S]
    tail = [wi for wi in tail if tokenize(words[wi]["word"])]
    if tail:
        e = _run_entry(words, tail, lyric_tokens[last_lt + 1:hi_lt + 1] + list(next_lead), last_lt,
                       "after the last line",
                       sec_lines[owner[last_lt][1]], all_lines)
        if e:
            out.append(e)
    # Before the first lyric word.
    head = [wi for wi in (free_before or []) if words[wi]["start"] >= words[first_w]["start"] - EDGE_ADD_S]
    head = [wi for wi in head if tokenize(words[wi]["word"])]
    if head:
        e = _run_entry(words, head, list(prev_trail) + lyric_tokens[lo_lt:first_lt], first_lt - 1,
                       "before the first line", None, all_lines)
        if e:
            out.append(e)
    return out


def _locate_core(sections, words):
    """One transcription pass: each section's coverage, span, heard text, per-line not-heard flags and added words."""
    lyric_tokens, owner = [], []  # owner: (section index, line index) per lyric token
    for si, sec in enumerate(sections):
        for li, line in enumerate(sec["lines"]):
            for tok in tokenize(line):
                lyric_tokens.append(tok)
                owner.append((si, li))
    all_lines = repeat_candidates(sections)
    heard_tokens, heard_word = [], []
    for wi, w in enumerate(words):
        for tok in tokenize(w["word"]):
            heard_tokens.append(tok)
            heard_word.append(wi)
    pairs = align(lyric_tokens, heard_tokens)

    by_section = {}
    for lt, ht in pairs:
        si, li = owner[lt]
        wi = heard_word[ht]
        by_section.setdefault(si, []).append((words[wi]["start"], (lt, wi, li)))

    lt_range = {}
    for lt, (si, _) in enumerate(owner):
        lo, hi = lt_range.get(si, (lt, lt))
        lt_range[si] = (min(lo, lt), max(hi, lt))
    matched_any = {heard_word[ht] for _, ht in pairs}

    out, spans = [], {}
    for si, sec in enumerate(sections):
        n_tokens = sum(len(tokenize(l)) for l in sec["lines"])
        entry = {"n_tokens": n_tokens, "matched_words": 0, "coverage": None, "start_s": None, "end_s": None,
                 "heard": "", "line_flags": [False] * len(sec["lines"]), "added": []}
        if n_tokens:
            cluster = main_cluster(by_section.get(si, []))
            matched_lyric = {p[1][0] for p in cluster}
            entry["matched_words"] = len(matched_lyric)
            entry["coverage"] = round(len(matched_lyric) / n_tokens, 2)
            if len(matched_lyric) >= MIN_MATCHED_WORDS and entry["coverage"] >= PARTLY_COVERAGE:
                first_w = min(p[1][1] for p in cluster)
                last_w = max(p[1][1] for p in cluster)
                entry["start_s"] = round(words[first_w]["start"], 2)
                entry["end_s"] = round(words[last_w]["end"], 2)
                entry["heard"] = " ".join(w["word"].strip() for w in words[first_w:last_w + 1])
                matched_lt = {}
                for _, (lt, wi, _) in cluster:
                    matched_lt[wi] = max(lt, matched_lt.get(wi, -1))
                spans[si] = (first_w, last_w, matched_lt)
            line_hits = {}
            for _, (_, _, li) in cluster:
                line_hits[li] = line_hits.get(li, 0) + 1
            for li, line in enumerate(sec["lines"]):
                n = len(tokenize(line))
                entry["line_flags"][li] = n >= 2 and line_hits.get(li, 0) / n < LINE_HEARD_SHARE
        out.append(entry)

    order = sorted(spans, key=lambda si: spans[si][0])
    for k, si in enumerate(order):
        first_w, last_w, matched_lt = spans[si]
        prev_last = spans[order[k - 1]][1] if k else -1
        next_first = spans[order[k + 1]][0] if k + 1 < len(order) else len(words)
        free_after = []
        for wi in range(last_w + 1, next_first):
            if wi in matched_any:
                break
            free_after.append(wi)
        free_before = []
        for wi in range(first_w - 1, prev_last, -1):
            if wi in matched_any:
                break
            free_before.insert(0, wi)
        nxt = order[k + 1] if k + 1 < len(order) else None
        prv = order[k - 1] if k else None
        next_lead = lyric_tokens[lt_range[nxt][0]:spans[nxt][2][spans[nxt][0]]] if nxt is not None else []
        prev_trail = lyric_tokens[spans[prv][2][spans[prv][1]] + 1:lt_range[prv][1] + 1] if prv is not None else []
        out[si]["added"] = _added_runs(words, matched_lt, first_w, last_w, owner, lyric_tokens, sections[si]["lines"],
                                       all_lines, lt_range[si], free_before, free_after, prev_trail, next_lead)
    return out


def _group_added(per, k, tolerance=2):
    """Group added-word runs from all passes by where they sit (lyric anchor ± tolerance) -> (confirmed, possible).

    Confirmed needs most passes to show the run and Whisper to be reasonably sure of the words
    (mean probability of LOW_CONFIDENCE or more); anything else is possible.
    """
    items = sorted((a["anchor"], pi, a) for pi, p in enumerate(per) for a in p["added"])
    groups = []
    for anchor, pi, a in items:
        if groups and anchor - groups[-1]["last"] <= tolerance:
            groups[-1]["runs"].append((pi, a))
            groups[-1]["last"] = anchor
        else:
            groups.append({"last": anchor, "runs": [(pi, a)]})
    confirmed, possible = [], []
    for g in groups:
        passes = len({pi for pi, _ in g["runs"]})
        a = dict(g["runs"][0][1])
        kinds = [r["kind"] for _, r in g["runs"]]
        a["kind"] = max(set(kinds), key=kinds.count)
        if a["kind"] != "added":
            a.pop("looks_like_riff_of", None)
        a.pop("anchor")
        a["passes"] = f"{passes}/{k}"
        sure = statistics.mean(r["probability"] for _, r in g["runs"]) >= LOW_CONFIDENCE
        (confirmed if passes * 2 > k and sure else possible).append(a)
    return confirmed, possible


def merge_passes(sections, cores):
    """Consensus across transcription passes, one entry per section.

    A section is placed when any pass places it (Whisper drops lines far more often
    than it invents exact lyrics), at the median start and end of the passes that
    placed it; coverage is the median. A line is not heard only when every pass misses it
    (Whisper drops words; it rarely invents an exact lyric line). Added words
    count when most passes show them and are listed as possible otherwise.
    """
    k = len(cores)
    merged = []
    for si, sec in enumerate(sections):
        per = [c[si] for c in cores]
        e = {"tag": sec["tag"], "name": sec["name"], "cue": sec["cue"], "modifiers": sec["modifiers"],
             "inline_tags": sec.get("inline_tags", []), "lyric_words": per[0]["n_tokens"], "matched_words": 0,
             "coverage": None, "status": None, "start_s": None, "end_s": None, "located_passes": None,
             "heard": "", "lines_not_heard": [], "added_words": [], "repeats": [], "added_words_possible": []}
        if per[0]["n_tokens"] == 0:
            e["status"] = "instrumental"
            merged.append(e)
            continue
        located = [p for p in per if p["start_s"] is not None]
        e["pass_spans"] = [[p["start_s"], p["end_s"]] for p in located]
        e["coverage"] = round(statistics.median(p["coverage"] for p in per), 2)
        e["matched_words"] = int(statistics.median(p["matched_words"] for p in per))
        e["located_passes"] = f"{len(located)}/{k}"
        if located:
            e["start_s"] = round(statistics.median(p["start_s"] for p in located), 2)
            e["end_s"] = round(statistics.median(p["end_s"] for p in located), 2)
            e["heard"] = min(located, key=lambda p: abs(p["start_s"] - e["start_s"]))["heard"]
            e["status"] = "sung" if e["coverage"] >= SUNG_COVERAGE else "partly sung"
        else:
            e["status"] = "not heard"
        for li, line in enumerate(sec["lines"]):
            if all(p["line_flags"][li] for p in per):
                e["lines_not_heard"].append(line)
        confirmed, possible = _group_added(per, k)
        e["repeats"] = [a for a in confirmed if a["kind"] == "repeat"]
        e["added_words"] = [a for a in confirmed if a["kind"] != "repeat"]
        e["added_words_possible"] = [a for a in possible if a["kind"] != "repeat"]
        merged.append(e)
    return merged


def locate_consensus(sections, word_passes, duration):
    """Place each section in time from one or more transcription passes (see merge_passes)."""
    out = merge_passes(sections, [_locate_core(sections, words) for words in word_passes])
    _place_instrumentals(out, duration)
    _add_untagged_edges(out, duration)
    return out


def locate_sections(sections, words, duration):
    """Place each section in time from a single transcript.

    words: [{"word", "start", "end"}] from the transcriber. Returns one dict per
    section with status (sung / partly sung / not heard / instrumental), start_s,
    end_s, coverage, heard text and lyric lines not heard.
    """
    return locate_consensus(sections, [words], duration)


def _add_untagged_edges(entries, duration, min_s=EDGE_MIN_S):
    """Suno often plays a lead-in or a tail nobody tagged; give each its own row when it's min_s or longer."""
    placed = [e for e in entries if e["start_s"] is not None]
    if not placed:
        return

    def row(tag, a, b):
        return {"tag": tag, "name": tag, "cue": None, "modifiers": [], "inline_tags": [], "lyric_words": 0,
                "matched_words": 0, "located_passes": None, "added_words": [], "repeats": [],
                "added_words_possible": [],
                "coverage": None, "status": "untagged", "start_s": round(a, 2), "end_s": round(b, 2),
                "heard": "", "lines_not_heard": []}

    first, last = min(e["start_s"] for e in placed), max(e["end_s"] for e in placed)
    if first >= min_s:
        entries.insert(0, row("(lead-in)", 0.0, first))
    if duration - last >= min_s:
        entries.append(row("(tail)", last, duration))


def _place_instrumentals(entries, duration):
    """Give sections without lyrics the space between their located neighbours (split evenly), marked inferred."""
    i = 0
    while i < len(entries):
        if entries[i]["status"] != "instrumental":
            i += 1
            continue
        j = i
        while j < len(entries) and entries[j]["status"] == "instrumental":
            j += 1
        before = next((e["end_s"] for e in reversed(entries[:i]) if e["end_s"] is not None), 0.0)
        after = next((e["start_s"] for e in entries[j:] if e["start_s"] is not None), duration)
        if after > before:
            step = (after - before) / (j - i)
            for k in range(i, j):
                entries[k]["start_s"] = round(before + (k - i) * step, 2)
                entries[k]["end_s"] = round(before + (k - i + 1) * step, 2)
                entries[k]["status"] = "instrumental (inferred)"
        i = j


def attach_novelty_edges(entries, edges):
    """Give each inferred instrumental section the novelty edges inside the gap its run fills.

    A run of inferred sections shares one gap (it was split evenly), so every
    section in the run gets all of the gap's edges: they say where the run's
    real boundaries probably are, not which section owns them.
    """
    i = 0
    while i < len(entries):
        if entries[i]["status"] != "instrumental (inferred)":
            i += 1
            continue
        j = i
        while j < len(entries) and entries[j]["status"] == "instrumental (inferred)":
            j += 1
        inside = edges_between(edges, entries[i]["start_s"], entries[j - 1]["end_s"])
        for k in range(i, j):
            entries[k]["novelty_edges_s"] = [{"time_s": e["time_s"], "strength": e["strength"]} for e in inside]
        i = j


# ---------------------------------------------------------------- vocal activity

def blocks_from_activity(active, frame_s=FRAME_S, bridge_frames=3, min_s=2.0):
    """[(start_s, end_s)] runs of active frames, bridging gaps up to bridge_frames, dropping runs under min_s."""
    blocks, i, n = [], 0, len(active)
    while i < n:
        if not active[i]:
            i += 1
            continue
        j = i
        while j < n and (active[j] or any(active[j + 1:j + 1 + bridge_frames])):
            j += 1
        if (j - i) * frame_s >= min_s:
            blocks.append((round(i * frame_s, 1), round(j * frame_s, 1)))
        i = j
    return blocks


def label_outside(heard, all_lines):
    """For vocals outside the lyric sections: the lyric line they repeat (whole or in part), else None."""
    tokens = [t for t in tokenize(heard) if t not in FILLERS]
    if len(tokens) < 2:
        return None
    kind, line = _classify_added(tokens, all_lines)
    if line:
        return {"kind": kind, "line": line}
    hint = riff_of(tokens, all_lines)
    return {"kind": "added", "line": None, "looks_like_riff_of": hint} if hint else None


def clip_ranges(blocks, duration, pad=CLIP_PAD_S):
    """Sung blocks padded, merged where they touch, and clamped to the song -> flat [start, end, ...] list.

    Handing Whisper only the sung stretches keeps it from inventing speech over a long
    instrumental intro (it reads 30 s windows, and a window that is mostly band makes it guess).
    """
    out = []
    for a, b in sorted(blocks):
        a, b = max(0.0, a - pad), min(duration, b + pad)
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [round(x, 2) for pair in out for x in pair]


def outside_spans(blocks, spans, min_s=3.0):
    """Parts of the sung blocks not covered by any section span, at least min_s long."""
    spans = sorted((a, b) for a, b in spans if a is not None and b is not None)
    left = []
    for a, b in blocks:
        cur = a
        for s, e in spans:
            if e <= cur or s >= b:
                continue
            if s > cur:
                left.append((cur, min(s, b)))
            cur = max(cur, e)
        if cur < b:
            left.append((cur, b))
    return [(round(a, 1), round(b, 1)) for a, b in left if b - a >= min_s]


# ---------------------------------------------------------------- audio

def key_ranking(chroma_mean):
    """All 24 keys by Krumhansl-Schmuckler correlation, best first, plus how far
    the best major reading sits above the best minor one."""
    import numpy as np

    scored = []
    for i in range(12):
        rolled = np.roll(chroma_mean, -i)
        for profile, mode in ((MAJOR_PROFILE, "major"), (MINOR_PROFILE, "minor")):
            c = float(np.corrcoef(rolled, profile)[0, 1])
            scored.append((round(c, 3) if np.isfinite(c) else -1.0, f"{PITCH_CLASSES[i]} {mode}", mode))
    scored.sort(key=lambda item: -item[0])
    best_major = next(r for r, _, mode in scored if mode == "major")
    best_minor = next(r for r, _, mode in scored if mode == "minor")
    return {
        "key": scored[0][1],
        "r": scored[0][0],
        "runner_up": scored[1][1],
        "runner_up_r": scored[1][0],
        "major_minus_minor_r": round(best_major - best_minor, 3),
    }


def key_of(chroma_mean):
    import numpy as np

    best, name = -2.0, None
    for i in range(12):
        rolled = np.roll(chroma_mean, -i)
        for profile, mode in ((MAJOR_PROFILE, "major"), (MINOR_PROFILE, "minor")):
            c = float(np.corrcoef(rolled, profile)[0, 1])
            if c > best:
                best, name = c, f"{PITCH_CLASSES[i]} {mode}"
    return name, round(best, 3)


def resolve_device(requested):
    import torch

    if requested != "auto":
        return requested
    return "cuda" if torch.cuda.is_available() else "cpu"


def separate(model, wav, device, shifts=1, seed=0):
    """Demucs stems, averaged over `shifts` seeded time-shifts (the same stems every run for a given seed)."""
    import random

    import torch
    from demucs.apply import apply_model

    random.seed(seed)
    torch.manual_seed(seed)
    mix = torch.tensor(wav, dtype=torch.float32)
    ref = mix.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    with torch.no_grad():
        stems = apply_model(model, ((mix - mean) / std)[None], shifts=shifts, split=True, overlap=0.25,
                            progress=False, device=device)[0]
    stems = (stems * std + mean).cpu().numpy()
    return dict(zip(model.sources, stems))


def _same_words(a, b):
    return [(w["word"], round(w["start"], 2)) for w in a] == [(w["word"], round(w["start"], 2)) for w in b]


def transcribe_passes(vocal_16k, model_name, device, language, passes=WHISPER_PASSES, seed=0, clips=None):
    """Word-timestamped transcripts of the vocal stem -> (distinct transcripts, device used, passes run).

    Whisper keeps its fallback retries (higher-temperature re-decodes of passages
    it can't read at first); each pass seeds them differently, so the passes can
    disagree exactly where the audio is hard.

    With `clips` (the sung stretches), passes alternate: sung stretches only, then
    the whole vocal stem. The sung-only pass can't be fooled into inventing speech
    over a long instrumental intro; the whole-stem pass still hears quiet lines the
    singing detector missed. A pass that matches the last pass of the same kind
    adds nothing, and the rest are skipped.
    """
    import ctranslate2
    from faster_whisper import WhisperModel

    attempts = [("cuda", "float16"), ("cpu", "int8")] if device == "cuda" else [("cpu", "int8")]
    last_exc = None
    for dev, compute in attempts:
        try:
            model = WhisperModel(model_name, device=dev, compute_type=compute)
            runs, modes, done = [], [], 0
            cycle = ["sung", "whole"] if clips else ["whole"]
            for p in range(max(1, passes)):
                mode = cycle[p % len(cycle)]
                ctranslate2.set_random_seed(seed + p)
                segments, _ = model.transcribe(vocal_16k, word_timestamps=True, vad_filter=False, beam_size=5,
                                               condition_on_previous_text=False, language=language,
                                               clip_timestamps=clips if mode == "sung" else "0")
                words = [{"word": w.word, "start": float(w.start), "end": float(w.end),
                          "probability": round(float(w.probability), 3)}
                         for seg in segments for w in (seg.words or [])]
                done += 1
                same_kind = [r for r, m in zip(runs, modes) if m == mode]
                if same_kind and _same_words(words, same_kind[-1]):
                    break
                runs.append(words)
                modes.append(mode)
            return runs, dev, done
        except Exception as exc:  # CUDA 12 libraries missing, etc.
            last_exc = exc
            print(f"  NOTE: Whisper on {dev} failed ({type(exc).__name__}); trying the next device.", file=sys.stderr)
    raise RuntimeError(f"Whisper could not run: {last_exc}")


def beat_times_for(path, y_mono_22k, source):
    """(beat times, overall BPM, source used)."""
    import librosa
    import numpy as np

    if source == "beat-this":
        readings = beat_this_readings([path], include_beats=True)
        reading = readings[0] if readings else None
        if usable(reading) and reading.get("beats_s"):
            return np.array(reading["beats_s"]), float(reading["bpm"]), "beat-this"
    tempo, beats = librosa.beat.beat_track(y=y_mono_22k, sr=22050)
    return librosa.frames_to_time(beats, sr=22050), float(np.atleast_1d(tempo)[0]), "librosa"


def measure_sections(entries, y, stems, sr, meter, chroma, beat_times, overall_bpm, harmonic_chroma=None,
                     centroid=None):
    """Add mix/vocal loudness, step, tempo/feel, key, harmonic-layer key and
    centroid to every placed section. The chroma and centroid frames are
    hop 512 at 22050 Hz."""
    import numpy as np

    from loudness import integrated

    vocals = stems["vocals"]
    band = sum(v for k, v in stems.items() if k != "vocals")
    prev_lufs = None
    for e in entries:
        for k in ("mix_lufs", "step_lu", "vocal_minus_band_lu", "vocal_present", "bpm", "feel", "key",
                  "key_confidence", "harmonic_key", "centroid_hz"):
            e.setdefault(k, None)
        if e["start_s"] is None or e["end_s"] is None or e["end_s"] - e["start_s"] < 1.0:
            continue
        a, b = int(e["start_s"] * sr), int(e["end_s"] * sr)
        mix = integrated(meter, y[:, a:b].T)
        voc, bnd = integrated(meter, vocals[:, a:b].T), integrated(meter, band[:, a:b].T)
        e["mix_lufs"] = mix
        e["step_lu"] = None if mix is None or prev_lufs is None else round(mix - prev_lufs, 1)
        prev_lufs = mix if mix is not None else prev_lufs
        if voc is not None and bnd is not None:
            e["vocal_minus_band_lu"] = round(voc - bnd, 1)
            e["vocal_present"] = e["vocal_minus_band_lu"] > VOCAL_ABSENT_LU
        else:
            e["vocal_present"] = False
        inside = beat_times[(beat_times >= e["start_s"]) & (beat_times < e["end_s"])]
        if len(inside) >= 5:
            bpm = 60.0 / float(np.median(np.diff(inside)))
            e["bpm"] = round(bpm, 1)
            ratio = bpm / overall_bpm if overall_bpm else 1.0
            e["feel"] = feel_name(ratio) if abs(ratio - 1) >= SHIFT_THRESHOLD else None
        fa, fb = int(e["start_s"] * 22050 / 512), int(e["end_s"] * 22050 / 512)
        if fb - fa >= 10:
            e["key"], e["key_confidence"] = key_of(chroma[:, fa:fb].mean(axis=1))
            if harmonic_chroma is not None:
                e["harmonic_key"] = key_ranking(harmonic_chroma[:, fa:fb].mean(axis=1))
            if centroid is not None:
                e["centroid_hz"] = round(float(np.mean(centroid[fa:fb])), 0)


def vocal_blocks(stems, sr):
    """Where the vocal stem is actually singing (0.5 s frames), as (start_s, end_s) runs."""
    import numpy as np

    vocals = stems["vocals"].mean(0)
    band = sum(v for k, v in stems.items() if k != "vocals").mean(0)
    hop = int(FRAME_S * sr)
    n = len(vocals) // hop
    if n == 0:
        return []
    power = lambda x: (x[: n * hop].reshape(n, hop) ** 2).mean(1)  # noqa: E731
    vdb = 10 * np.log10(np.maximum(power(vocals), 1e-12))
    bdb = 10 * np.log10(np.maximum(power(band), 1e-12))
    active = (vdb > vdb.max() - 25) & (vdb - bdb > -18)
    return blocks_from_activity(list(map(bool, active)))


# ---------------------------------------------------------------- output

def _t(s):
    return "-" if s is None else f"{int(s // 60)}:{int(s % 60):02d}"


def _v(v, fmt="{:+.1f}"):
    return "-" if v is None else fmt.format(v)


def format_text_novelty(m):
    """Text lines for the novelty edges inside inferred instrumental stretches, one line per gap; [] when none."""
    gaps, seen = [], set()
    for e in m["sections"]:
        edges = e.get("novelty_edges_s")
        if e["status"] == "instrumental (inferred)" and edges is not None:
            key = (e.get("start_s"), tuple(x["time_s"] for x in edges)) if not edges else tuple(x["time_s"] for x in edges)
            if key not in seen:
                seen.add(key)
                gaps.append((e["tag"], edges))
    if not gaps:
        return []
    lines = ["Where the music changes inside inferred instrumental stretches (novelty edges, strength 0-1; "
             "about half are real section edges, so listen):"]
    for tag, edges in gaps:
        listed = ", ".join(f"{_t(x['time_s'])} ({x['strength']:.2f})" for x in edges) or "no clear change"
        lines.append(f"  from [{tag}]: {listed}")
    return lines


def format_text(m):
    lines = [
        f"# Section map: {m['file']}",
        f"Lyrics: {m['lyrics_source']} | Whisper {m['whisper_model']} ({m['whisper_device']}, "
        f"{m.get('whisper_passes_run', 1)} pass(es), {m.get('whisper_distinct_transcripts', 1)} distinct) | "
        f"Demucs x{m.get('demucs_shifts', 1)} | "
        f"Tempo: {SOURCE_LABELS.get(m['tempo_source'], m['tempo_source'])} {m['overall_bpm']} BPM"
        + (f" (slow-prior reading {m['bpm_librosa_slow_prior']}, {m['librosa_prior_relation']})"
           if m.get("bpm_librosa_slow_prior") is not None else ""),
        *([m["tempo_note"]] if m.get("tempo_note") else []),
        "",
        f"{'Section':<34} {'Time':<11} {'Status':<24} {'Cov':>4} {'LUFS':>6} {'Step':>5} {'Voc-band':>8} "
        f"{'BPM':>6} {'Feel':<12} {'Key':<10} {'Harmonic key (runner-up, maj-min)':<36} {'Bright':>6}",
        "-" * 182,
    ]
    for e in m["sections"]:
        span = f"{_t(e['start_s'])}-{_t(e['end_s'])}" if e["start_s"] is not None else "-"
        cov = "-" if e["coverage"] is None else f"{e['coverage']:.0%}"
        vocal = _v(e.get("vocal_minus_band_lu")) + ("" if e.get("vocal_present") in (None, True) else "*")
        key = e.get("key") or "-"
        hk = e.get("harmonic_key")
        harm = (f"{hk['key']} {hk['r']:.2f} ({hk['runner_up']} {hk['runner_up_r']:.2f}, "
                f"{hk['major_minus_minor_r']:+.2f})") if hk else "-"
        bright = "-" if e.get("centroid_hz") is None else f"{e['centroid_hz']:.0f}"
        lines.append(
            f"{e['tag'][:34]:<34} {span:<11} {e['status']:<24} {cov:>4} {_v(e.get('mix_lufs'), '{:.1f}'):>6} "
            f"{_v(e.get('step_lu')):>5} {vocal:>8} {_v(e.get('bpm'), '{:.1f}'):>6} {(e.get('feel') or ''):<12} {key:<10} {harm:<36} {bright:>6}"
        )
    lines.append("")
    lines.append("* = no real vocal in that section. Instrumental times are inferred from the sung sections around them; "
                 "(lead-in) and (tail) are stretches nobody tagged.")
    lines.extend(format_text_novelty(m))
    unheard = [(e["tag"], l) for e in m["sections"] for l in e["lines_not_heard"]]
    if unheard:
        lines.append("")
        lines.append("Lyric lines not heard (dropped, changed, or just mis-transcribed: listen before concluding):")
        lines.extend(f"  [{tag}] {line}" for tag, line in unheard)
    def added_line(tag, a):
        partial = "  (partial repeat)" if a["kind"] == "partial repeat" else ""
        partial += f"  in place of \"{a['replaces']}\"" if a.get("replaces") else ""
        partial += f"  (may riff on \"{a['looks_like_riff_of']}\")" if a.get("looks_like_riff_of") else ""
        partial += f"  p={a['probability']}" if a.get("probability") is not None else ""
        where = a["position"] + (f", after \"{a['after_line']}\"" if a.get("after_line") else "")
        return f"  [{tag}] {_t(a['start_s'])}  \"{a['text']}\"  {where}{partial}  ({a['passes']} passes)"

    added = [(e["tag"], a) for e in m["sections"] for a in e.get("added_words", [])]
    if added:
        lines.append("")
        lines.append("Words added to the lyrics (a set line changed or padded; listen, this can rule out a take):")
        lines.extend(added_line(tag, a) for tag, a in added)
    repeats = [(e["tag"], a) for e in m["sections"] for a in e.get("repeats", [])]
    if repeats:
        lines.append("")
        lines.append("Whole-line repeats (often fine; judge by ear):")
        lines.extend(f"  [{tag}] {_t(a['start_s'])}  \"{a['text']}\"  repeats \"{a['repeat_of']}\"  ({a['passes']} passes)"
                     for tag, a in repeats)
    possible = [(e["tag"], a) for e in m["sections"] for a in e.get("added_words_possible", [])]
    if possible:
        lines.append("")
        lines.append("Possible added words (only some passes heard them; may be a transcription artifact):")
        lines.extend(added_line(tag, a) for tag, a in possible)
    if m["vocals_outside_sections"]:
        lines.append("")
        lines.append("Vocals outside the lyric sections (ad-libs, repeats, invented lines, wordless fills):")
        for v in m["vocals_outside_sections"]:
            low = v.get("mean_probability") is not None and v["mean_probability"] < LOW_CONFIDENCE
            rpt = v.get("repeats")
            note = (f"  (repeats lyric \"{rpt['line']}\"" + (", in part" if rpt["kind"] == "partial repeat" else "")
                    + ")") if rpt and rpt.get("line") else ""
            if rpt and rpt.get("looks_like_riff_of"):
                note = f"  (may riff on lyric \"{rpt['looks_like_riff_of']}\")"
            lines.append(f"  {_t(v['start_s'])}-{_t(v['end_s'])}  {v['heard'] or '(wordless: vocalizing, scat, or a held vowel)'}"
                         + note + ("  (low confidence: may be a transcription artifact)" if low else ""))
    return "\n".join(lines)


def build_json(metrics):
    return {
        "script": SCRIPT_NAME,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "pass",
        "metrics": metrics,
        "findings": [],
        "summary": {"total": 0},
    }


# ---------------------------------------------------------------- main

def main():
    parser = argparse.ArgumentParser(
        description="Map a render's sections against its lyrics: timing, vocal placement, loudness, tempo, key.",
    )
    parser.add_argument("audio", help="The render (audio file)")
    parser.add_argument("--lyrics", required=True,
                        help="Lyrics file: plain text, or a Markdown package/songbook doc (the fenced block with "
                             "the most section tags is used)")
    parser.add_argument("--lyrics-block", type=int, default=None,
                        help="Use the Nth fenced block that carries section tags (1-based) instead of the richest")
    parser.add_argument("--device", default="auto", help="Torch device for Demucs: auto, cpu, cuda, cuda:1 ...")
    parser.add_argument("--whisper-model", default=WHISPER_MODEL,
                        help=f"faster-whisper model: tiny, base, small, medium, large-v3 ... (default: {WHISPER_MODEL})")
    parser.add_argument("--whisper-device", choices=["cpu", "cuda"], default="cpu",
                        help="Whisper device (default: cpu; cuda needs CUDA 12 cuBLAS/cuDNN and falls back to cpu)")
    parser.add_argument("--language", default=None, help="Lyric language code (e.g. en). Default: auto-detect")
    parser.add_argument("--passes", type=int, default=WHISPER_PASSES,
                        help=f"Whisper passes to take a consensus over (default: {WHISPER_PASSES}; stops early when "
                             "two passes agree)")
    parser.add_argument("--shifts", type=int, default=None,
                        help=f"Demucs time-shifts to average (default: {GPU_SHIFTS} on a GPU, 1 on CPU)")
    parser.add_argument("--include-words", action="store_true",
                        help="Keep every pass's word timings in the JSON (word_passes) for a closer look")
    parser.add_argument("--seed", type=int, default=0,
                        help="Seed for the Demucs shifts and Whisper retries; the same seed gives the same map")
    add_tempo_source_arg(parser)
    parser.add_argument("--format", choices=["json", "text"], default="json", dest="output_format",
                        help="Output format (default: json)")
    parser.add_argument("-o", "--output", default=None, help="Output file path (default: stdout)")
    parser.add_argument("--archive", nargs="?", const="", default="",
                        help=("Persist the JSON to the analysis archive. With no path: "
                              "docs/audio-analysis/songs/[{band-slug}/]{song}-section-map.json. Default: ON."))
    parser.add_argument("--no-archive", dest="archive", action="store_const", const=None,
                        help="Skip writing the JSON archive.")
    parser.error = lambda message: fail(f"usage: {message}")
    args = parser.parse_args()
    if args.shifts is not None and args.shifts < 1:
        parser.error("--shifts must be 1 or more")

    if not os.path.isfile(args.audio):
        fail(f"Audio file not found: {args.audio}")
    if not os.path.isfile(args.lyrics):
        fail(f"Lyrics file not found: {args.lyrics}")
    try:
        lyric_text = extract_lyrics(Path(args.lyrics).read_text(encoding="utf-8"), args.lyrics_block)
    except UnicodeDecodeError:
        fail(f"Lyrics file is not UTF-8 text: {args.lyrics}")
    except (OSError, ValueError) as exc:
        fail(str(exc))
    sections, song_modifiers = parse_sections(lyric_text)
    if not any(s["name"] != "(untagged)" for s in sections):
        fail(f"No section tags ([Verse 1], [Chorus] ...) found in {args.lyrics}")
    if unalignable(sections):
        fail(f"The lyrics in {args.lyrics} have no Latin-script words to align: the word matcher reads Latin "
             "letters and digits only, so no section could be placed")

    require_modules(["torch", "demucs", "faster_whisper", "librosa", "numpy", "pyloudnorm"], INSTALL_CMD,
                    "Section map")
    import librosa
    import numpy as np
    import pyloudnorm as pyln
    from demucs.pretrained import get_model

    with heavy_turn(SCRIPT_NAME):
        device = resolve_device(args.device)
        try:
            model = get_model(DEMUCS_MODEL)
            model.to(device).eval()
        except Exception as exc:
            fail(f"Could not load Demucs {DEMUCS_MODEL} on {device}: {exc}")
        sr = model.samplerate

        shifts = args.shifts if args.shifts is not None else (GPU_SHIFTS if str(device).startswith("cuda") else 1)
        print(f"  separating stems (Demucs, {shifts} averaged shift(s))...", file=sys.stderr, flush=True)
        try:
            y, _ = librosa.load(args.audio, sr=sr, mono=False)
            if y.ndim == 1:
                y = np.stack([y, y])
            y = y[: model.audio_channels]
            stems = separate(model, y, device, shifts, args.seed)
        except Exception as exc:  # corrupt, empty or too-short audio: a reason, not a traceback
            fail(f"Could not read or separate {args.audio}: {type(exc).__name__}: {exc}")
        duration = y.shape[1] / sr

        print(f"  transcribing the vocal stem (Whisper {args.whisper_model}, up to {args.passes} passes)...",
              file=sys.stderr, flush=True)
        vocal_16k = librosa.resample(stems["vocals"].mean(0), orig_sr=sr, target_sr=16000).astype(np.float32)
        blocks = vocal_blocks(stems, sr)
        clips = clip_ranges(blocks, duration)
        try:
            runs, whisper_device, passes_run = transcribe_passes(vocal_16k, args.whisper_model, args.whisper_device,
                                                                 args.language, args.passes, args.seed, clips)
        except RuntimeError as exc:
            fail(str(exc))

    print("  aligning the transcript to the lyrics...", file=sys.stderr, flush=True)
    words = runs[0]
    entries = locate_consensus(sections, runs, duration)

    try:
        mono_22k = librosa.resample(y.mean(0), orig_sr=sr, target_sr=22050)
        beat_times, overall_bpm, tempo_used = beat_times_for(args.audio, mono_22k,
                                                             resolve_tempo_source(args.tempo_source))
        chroma = librosa.feature.chroma_cqt(y=mono_22k, sr=22050)
        harmonic_chroma = librosa.feature.chroma_cqt(y=librosa.effects.harmonic(mono_22k), sr=22050)
        centroid = librosa.feature.spectral_centroid(y=mono_22k, sr=22050, hop_length=512)[0]
        measure_sections(entries, y, stems, sr, pyln.Meter(sr), chroma, beat_times, overall_bpm,
                         harmonic_chroma, centroid)
        attach_novelty_edges(entries, novelty_edges(mono_22k, 22050))
    except Exception as exc:  # a track too short for beat or chroma analysis
        fail(f"Could not measure {args.audio}: {type(exc).__name__}: {exc}")

    outside = []
    # A stretch counts as inside a section if any pass placed that section there.
    covered = [(e["start_s"], e["end_s"]) for e in entries if e["status"] in ("sung", "partly sung")]
    covered += [tuple(span) for e in entries for span in e.get("pass_spans", [])]
    for a, b in outside_spans(blocks, covered):
        inside = [w for w in words if a <= w["start"] < b]
        heard = " ".join(w["word"].strip() for w in inside)
        outside.append({"start_s": a, "end_s": b, "heard": heard,
                        "mean_probability": round(statistics.mean(w["probability"] for w in inside), 2)
                        if inside else None,
                        "repeats": label_outside(heard, repeat_candidates(sections))})

    metrics = {
        "file": os.path.basename(args.audio),
        "lyrics_source": os.path.basename(args.lyrics),
        "duration_s": round(duration, 1),
        "demucs_device": device,
        "whisper_model": args.whisper_model,
        "whisper_device": whisper_device,
        "whisper_passes_run": passes_run,
        "whisper_distinct_transcripts": len(runs),
        "demucs_shifts": shifts,
        "seed": args.seed,
        "tempo_source": tempo_used,
        "overall_bpm": round(overall_bpm, 1),
        **(slow_prior_fields(mono_22k, 22050, overall_bpm) if tempo_used == "librosa" else {}),
        "song_modifiers": song_modifiers,
        "sections": entries,
        "sung_blocks": [{"start_s": a, "end_s": b} for a, b in blocks],
        "vocals_outside_sections": outside,
        "counts": {
            status: sum(1 for e in entries if e["status"] == status)
            for status in ("sung", "partly sung", "not heard", "instrumental (inferred)", "instrumental", "untagged")
        },
        "transcript": " ".join(w["word"].strip() for w in words),
    }
    if args.include_words:
        metrics["word_passes"] = runs
    json_data = build_json(metrics)
    output = format_text(metrics) if args.output_format == "text" else json.dumps(json_data, indent=2)
    write_output(output, args.output)

    category, identifier = input_archive_identifier(args.audio, SCRIPT_NAME)
    target = resolve_archive_arg(category, identifier, args.archive, find_project_root(args.audio))
    if target is not None:
        res = write_archive(target, json_data)
        print(f"  ARCHIVED: {res['path']} ({res['bytes_written']} bytes)", file=sys.stderr)


if __name__ == "__main__":
    main()
