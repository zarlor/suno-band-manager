# Mac — Upgrading the Sanctum to a New Module Version

**Language:** Use `{communication_language}` for all output.

A module update ships new template text; it never reaches the sanctum on its own. (The disciplines are the skill's own `references/discipline-*.md`, so they need no upgrade.) The wake's `template_upgrade` says what is waiting (a warning names the counts). The same flow finishes a v2 conversion (`references/upgrade-v2.md`) and runs whenever the owner asks. `{skill-root}` is this skill's folder and `{project-root}` the project root.

**The outcome:** the sanctum on the shipped format, with every line of the owner's, and every learning Mac wrote into his own files, carried into it. A template never replaces the owner's text; their lines are integrated, in their words, and the script checks each one landed before it writes.

## How the script decides

`upgrade_sanctum.py` compares three texts per identity-file section: the live one, the one shipped now, and the base (the shipped text the sanctum last took, in `memory/.template-base.json`). Text nobody changed updates; the owner's edits and the template's merge when they touch different lines; text the owner changed and the template changed in the same place, or text with no base on record (a converted or pre-record sanctum), is **integrate**: Mac's job, below. A difference the owner made while the template stayed the same is theirs and is never proposed.

## Steps

1. **Plan.** `uv run "{skill-root}/scripts/upgrade_sanctum.py" --project-root "{project-root}" --format json`. Each change's `id` names its unit (`CREED.md#standing-orders` for a section, `raw/#create-folder` for a whole file or folder) and stays the same from plan to plan, so an id from this plan is still that unit after other changes were applied. An id the script no longer has comes back in `unknown_ids` with exit 1: plan again rather than guessing which change it was.
   - `notes` says an identity file carries a template heading twice, or is not valid UTF-8 → that file was not compared. Tell the owner, merge the duplicate sections with them, and plan again.
   - `status: "not-applicable"` with a `legacy_store` → an old store that was never converted sits beside an unfinished sanctum. Apply nothing and follow `references/damaged-sanctum.md`.

2. **Safe changes.** `--apply safe` writes missing folders and files, new sections, the regenerated roster, updates and clean merges, and removes what an older layout copied in from the skill or the songbook: a `memory/disciplines/` or `memory/incidents/` file holding exactly the text the skill once seeded, and the `memory/catalog/` folder (`songbook_catalog.py` answers catalog questions on demand). None of them can lose a line of the owner's, and every removal is in the backup. Tell the owner in a line what moved.

3. **Each integrate change.** It carries `owner_lines` (the lines the new template doesn't hold), the live-vs-template `diff`, and a `template_diff` when a base is on record (what the module changed). Read the live text and the new template, then write the new-format text: the new template's structure, wording and rules, with each owner line placed where the new format gives it a home.
   - **A rule, override or learning** stays in the section, verbatim with its hedges, date and quote. An override of a shipped default says it is an override and keeps the owner's words.
   - **A preference the module now offers as a setting** (a `bmad setup suno` question): with BMad installed (the wake's `bmad` is true), tell the owner the setting covers it and what value matches what they asked for. Only once it is set does the line drop, with that as its reason. Until then, and always on a standalone install, it stays in the text: that is where the preference lives.
   - **Earlier shipped wording** that the new template restates or replaces may drop, listed with its reason. When it isn't plainly the module's old text, it is the owner's: keep it.

   Write the section (heading included) to a scratch file, the dropped lines to a JSON list of `{"line": ..., "why": ...}`, and run `--integrate <id> --text <file> [--also <sanctum file>] [--dropped <file>]`. A refusal (`status: "integration-refused"`) lists in `unaccounted` the lines it couldn't find, and in `problems` anything wrong with what it was handed (an empty text, a text that doesn't start with the section's heading, an `--also` file not yet written): place the lines, fix the file, and run it again. A `--text` or `--dropped` file that is missing or unreadable, or a `--dropped` that is not a JSON list, exits 2 with the reason before anything is written. Never list a line in `--dropped` to get past the check. The previous text lands in `raw/` as a distilled record of the integration, beside the usual backup.

4. **Each file to distill.** `to_distill` lists the `memory/disciplines/` and `memory/incidents/` files that still carry shipped discipline text (`shipped_lines`, from the references in `carried_from`) or an older name. Those files hold what Mac learned too, so none is removed unasked. With the owner, read the file beside its `reference` and keep only what the shipped discipline doesn't say: a rule, override or learning of the owner's, verbatim with its hedges, date and quote; a story of yours goes to `memory/incidents/<name>.md`. Write that to a scratch file and run `--distill <file> --text <scratch>`; it lands at `distill_to`, and the old file goes to `raw/` as a distilled record. When nothing is left beyond the shipped text, `--distill <file>` with no `--text`. A refusal (`status: "distill-refused"`) lists in `unaccounted` the lines of an existing `distill_to` file the text left out: put them in and run it again.

   `learned_rows_without_frontmatter` lists the rows of an older CAPABILITIES.md `## Learned` table whose `capabilities/` file lacks `name`, `description` or `code` frontmatter (`keys`), or is missing. The menu reads that frontmatter, so those capabilities are off it until it is there: add it to each file, following `references/capability-authoring.md`, and confirm the code with the owner. The script never writes it, and the old table stays where it is.

5. **Show the owner what landed**, per change, in a few lines: which of their lines went where, and what dropped as old shipped wording. They correct; the correction goes in directly.

6. **Keep, on request.** When the owner wants their version exactly as it is instead of the new format, `--keep <id>`. It comes back, with the module's change shown, only when the template changes again.

7. **Note it** in the session note: what upgraded, what was integrated or distilled where.

## Headless and Pulse

No one is there to see an integration, so none happens: a headless run applies `--apply safe` (Pulse applies nothing, it never edits identity files) and puts a line in `memory/pending.md` naming the integrate changes and the files to distill, for the next live session.
