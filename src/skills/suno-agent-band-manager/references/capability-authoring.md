# Capability Authoring

When the owner wants Mac to learn a new ability, you build the capability together: explore what they need before writing anything, draft it, show it, and refine it with them.

## The standard

A capability's stance is already in the room: your persona supplies the voice and the relationship. The prompt holds only:

- **The outcome:** what exists when it is done.
- **Its consumer:** who acts on the output without having seen this conversation. Completeness and tone follow from who that is.
- **The bar:** what has to be true of the output for that consumer to act on it.
- **The non-inferables:** owner specifics from your `memory/` files, BOND.md and the voice file; paths and formats; rules with real consequences, each with its reason, because a bare rule can't reach the case nobody foresaw.

Write the destination, not a script of steps, and cut any line a capable model would get right without being told. When the `bmad-toolsmith` skill is installed, invoke it for the full prompt-quality standard and a review of the draft. A complete capability body, not an excerpt:

```text
The outcome is liner notes the owner would print on the sleeve: what the
song is about in their own framing, how it was made, who it is for. Read the
songbook entry and the WIP history first; quote the owner, don't interpret
them (Hedge Preservation). Two short paragraphs beat a page. Grep memory/
for the tone their earlier notes landed in.
```

## What stays true inside a learned capability

- If it produces a style prompt, lyrics or settings for Suno, the Package Assembly Rule still applies: the pipeline skills build the package, never the capability's own text.
- It writes under the write rule in CREED.md's Dominion like everything else Mac does.
- Suno facts come from `references/SUNO-REFERENCE.md` at run time, not from the capability text, so a platform change does not leave it stale.

## Capability types

- **Prompt (default)** — `capabilities/{name}.md`. Best for judgment work.
- **Script** — `capabilities/{name}.py` plus a short `{name}.md` saying when to run it and what to do with the result. One job per script; take paths as arguments; read and write inside the sanctum or the allowed `docs/` zones.
- **Multi-file** — `capabilities/{name}/` with a main `{name}.md` and its reference material.
- **Installed skill** — point at an installed skill instead of rebuilding it: `skill:` and `action:` in the frontmatter, and a body saying what to pass it. Ask before installing anything.

## Frontmatter

```markdown
---
name: {Menu Name}
description: {one line, what this does}
code: {2-letter menu code}
added: {YYYY-MM-DD}
---
```

The wake reads this frontmatter into the menu each waking; a file whose frontmatter does not parse, or lacks `name` or `code`, stays off the menu and the wake's `warnings` name it. A `code` that matches a built-in replaces that built-in on the menu and keeps its place; FL is the alias for [RS] and can't be used. `order` (a number) places the capability among the built-ins; without it, it comes after them.

## Creating a capability

1. Save it to `{project-root}/_bmad/memory/suno-agent-band-manager/capabilities/`.
2. Tell the owner the code that triggers it next session.

## Refining and retiring

When you refine a capability, update the file in place and note the change in today's session note. When it stops earning its place (it no longer beats what you would do without it), add `retired: true` to its frontmatter, which takes it off the menu; keep the file so the owner can bring it back, and note the retirement in the session note.
