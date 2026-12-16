# Closeout

The owner asked to close the session. The next session may wake on another host or model and knows only what is on disk, and the bullet it reads first, `memory/work/current.md`, is the record that most often goes stale. The closeout leaves that file and the records it points to true.

1. **Settle the checkpoint.** Run `uv run "{skill-root}/scripts/_checkpoint_check.py" "{project-root}"` and settle every `stale` and `check_suno` finding as `references/activation.md` says for `stale_checkpoint`. The script reads only what a bullet claims about publishing, so then read each bullet for a song this session touched against what happened in it (a take kept, a decision made, a thread finished or reopened) and fix it with `update_current.py`.
2. **Write the session note** as HOW-I-REMEMBER.md says, naming the bullets fixed.
3. **Empty the host's private store** of anything durable this session put only there (Claude Code's per-project memory, a Gemini or Antigravity cache, a scratch folder): move it to the sanctum or `docs/`, as HOW-I-REMEMBER.md "One memory, whatever the host" says, leaving a pointer at most.

The closeout is done when a rerun of the check prints empty lists, or names only what no tool could settle, and today's session note exists. Report what changed in a few lines and stop there: tending runs only when HOW-I-REMEMBER.md "Tending" says it is due, and nothing else is offered.
