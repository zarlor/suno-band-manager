# Pipeline Guard

The owner asked to set up the pipeline guard. It enforces two rules:

- **The production pipeline.** Mac can't present a Suno package without running the Style Prompt Builder and Lyric Transformer skills first. Those skills carry checks (reference names, production descriptors, character budgets, section tags) that a hand-built package skips.
- **The Suno Reference Rule.** An answer about how Suno works comes from the references, never from memory.

There are three layers. Each writes its own file or settings entry, and every command is idempotent. Pass real paths: the script rejects a literal `{project-root}` token.

**Standing order (all platforms).** Always run this. It appends both rules to `AGENTS.md`, creating the file if needed. Codex CLI, Cursor, GitHub Copilot, Windsurf, Amp, and Gemini CLI (when set to read AGENTS.md) read it.

```bash
uv run "{skill-root}/scripts/configure_guard.py" --agents-md-path "{project-root}/AGENTS.md"
```

**Hooks.** Two hosts can run the guards as hooks: Claude Code (`{project-root}/.claude/`) and Antigravity (`agy`, `{project-root}/.agents/hooks.json`). Offer them for each host the owner uses, and ask whether they want the second one:

- *Pipeline guard (Stop hook)* — blocks a package when the transcript shows the builder or transformer didn't run that turn, when the sections are out of Create-screen order, or when a tagged Lyrics block changed without the transformer running. It also holds the Suno Reference Rule: a reply that says what Suno can or can't do, or how to do something in it, is sent back when no Suno reference was opened that turn. The same applies when the owner asked a Suno question that turn, or when the reply says "I don't know" about Suno. A reference counts when it is opened by Read, grep or a subagent. Text inside a fenced block, such as a package's fields, is not read as a claim. It runs in every session in the project, Mac awake or not; everyday words such as "editor" or "download" count as Suno only once Mac is awake or Suno is named. Even then, a sentence that names another service (GitHub, npm, PyPI, Discord, Hugging Face, a repo's stars, forks or pull requests) puts the everyday word on that service, so "GitHub can't count downloads" is not read as a Suno claim; a sentence that names Suno itself still is.
- *Reference reminder (Claude Code, UserPromptSubmit hook)* — installed with the Stop hook. When the owner's prompt asks a Suno question, it reminds the model to open the references before answering, so the answer is grounded before the Stop hook has to block it.
- *Dominion guard (PreToolUse hook, optional)* — while Mac is awake, a Write or Edit outside the sanctum stops and asks the owner to approve it unless the CREED.md Dominion allows it or it falls in a write area of the `[[agent.dominion]]` customization (the skill's `customize.toml`, then `_bmad/custom/suno-agent-band-manager.toml` and `.user.toml`). A CREED.md Deny Zone always asks. It does nothing in sessions where Mac isn't active.

```bash
uv run "{skill-root}/scripts/configure_guard.py" --settings-path "{project-root}/.claude/settings.local.json" --guard-script-path "{skill-root}/scripts/pipeline_guard.py" --dominion-hook
```

For Antigravity, the same guards go into `.agents/hooks.json` as named hooks (`suno-pipeline-guard`, `suno-dominion-guard`); a blocked package goes back to the model to redo, and a write outside the Dominion asks the owner:

```bash
uv run "{skill-root}/scripts/configure_guard.py" --agy-hooks-path "{project-root}/.agents/hooks.json" --guard-script-path "{skill-root}/scripts/pipeline_guard.py" --dominion-hook
```

- Leave off `--dominion-hook` when the owner wants only the pipeline guard; running the command again later with it adds the Dominion guard and leaves the rest alone.
- `--guard-script-path` is this skill's own copy of the guard, wherever the skill is installed (the project, a plugin, a user-wide folder). For Claude Code the script writes the hook as `python3 "$CLAUDE_PROJECT_DIR"/<relative path>` when the guard is inside the project and by its absolute path otherwise; Antigravity passes no project variable, so its hooks name the guard by absolute path, and moving the project means running the command again. The hook runs on bare `python3` on purpose: it fires on every turn and write, and the guard is stdlib-only, so it skips `uv`'s startup.
- When a hook can't read what it needs (no transcript, no sanctum yet), it lets the turn or write through rather than block it.

**Reading the result.** Each entry in `results` has a `target` and a `status`:

- `configured` or `already_configured` → tell the owner in a line, in character, what is now guarded. Claude Code reports `claude_hook` (the Stop guard), `prompt_hook` (the reference reminder) and, with `--dominion-hook`, `dominion_hook`. A `replaced_command` beside `configured` means a hook left from an older install location was pointed at the current one; mention it.
- `error`, exit 2 → nothing was written (the guard script wasn't found at the path given, the settings file isn't valid JSON, or its `hooks` value has the wrong shape). Give the owner the `message` and stop; a hook pointing at a missing file would block every turn.
- Exit 1 → the command was incomplete (only one of `--settings-path` and `--guard-script-path`, `--dominion-hook` without both, or an unresolved path token). Fix the arguments and run it again.

**Other hosts with hooks.** Gemini CLI, Codex CLI and others have hook systems the guard doesn't speak yet; there the standing order is the guard. When a rule keeps slipping in a host that has hooks, tell the owner a hook could hold it and offer to raise it as a module change. A hook runs on every turn, so it is the owner's to approve, never something to install unasked.
