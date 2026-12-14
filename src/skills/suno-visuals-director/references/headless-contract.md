# Headless Contract (`suno-visuals-director`)

Used when invoked with `--headless` / `-H` or clearly non-interactive intent. Run `{workflow.on_complete}` (when set) before the final reply, then emit **only** one valid JSON object — no greeting, no commentary before `{` or after `}`.

## Safety boundary

Headless mode plans, scaffolds, budgets, and validates — **it never spends Visuals credits or song download credits** (`image-create`, `video-create`, `sequence-generate` without `dry_run: true`, or `audio-download` with `confirm: true` are never executed headless). Read-only MCP calls (`visuals-models`, `account-usage`, `audio-analysis`) and `dry_run: true` previews are permitted when MCP is mounted.

## Modes

- `--headless` / `--headless:storyboard`: load `references/storyboard-guide.md`, run `uv run "{skill-root}/scripts/visuals_plan.py" scaffold` and `budget`, draft `style_bible`, `characters`, `sets`, and timed `shots`, and return the full storyboard payload.
- `--headless:budget`: run `uv run "{skill-root}/scripts/visuals_plan.py" budget` only (`style_bible`, `characters`, `sets`, `shots`, and `mcp_plan` may be omitted).
- `--headless:validate`: run `uv run "{skill-root}/scripts/visuals_plan.py" validate --plan <plan.json>` and return `status: "ready"` or `"blocked"`, `mcp_plan`, `budget`, `warnings`, and `blocked`.

With MCP mounted, pass a live `visuals-models` result as `--models-json` to every `visuals_plan.py` call; otherwise the budget carries `rates_source: "builtin"`, and its warning goes into `warnings`.

## Output Schema

```json
{
  "skill": "suno-visuals-director",
  "mode": "storyboard | budget | validate",
  "status": "pass | ready | blocked | fail",
  "title": "Song Title",
  "aspect": "16:9",
  "timing_sources": ["summary", "beat_grid", "section_map"],
  "style_bible": {
    "medium": "...",
    "palette": "...",
    "camera_grammar": "...",
    "avoid": "..."
  },
  "characters": [],
  "sets": [],
  "shots": [
    {
      "shot_id": "shot-01",
      "time_range": "0:00-0:10",
      "duration_s": 10,
      "section": "Intro (1/2)",
      "mode": "still",
      "characters": [],
      "set": null,
      "prompt": "..."
    }
  ],
  "budget": {
    "mode": "animatic",
    "total_credits": 18,
    "rates_source": "builtin | live",
    "comparison": {}
  },
  "mcp_plan": null,
  "mcp_connected": false,
  "warnings": [],
  "blocked": []
}
```
