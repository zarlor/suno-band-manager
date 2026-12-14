# Load, Delete, Duplicate

## Load

Show the output of `uv run "{skill-root}/scripts/apply_profile.py" {slug} --load --project-root "{project-root}"` grouped by section, with `uv run "{skill-root}/scripts/validate_profile.py" {slug} --project-root "{project-root}"` run alongside without blocking the display. Mention stale findings gently (a deprecated `playlist:` block, a retired model), since stale state otherwise persists because nobody looked.

Compare the profile's stored `tier` with the user's plan: the `tier` the caller passed, else `{suno_tier}` from config, else ask the user. When they differ, run `uv run "{skill-root}/scripts/tier_features.py" <tier>` and offer the field changes the Tier gates in `references/profile-schema.md` imply.

## Delete

Run `uv run "{skill-root}/scripts/apply_profile.py" {slug} --delete --project-root "{project-root}"` first: it changes nothing and lists what would go (profile, decision log, any draft, undo snapshot or `.bak` backup, the band's playlist YAML). Show that list with a short profile summary and get explicit confirmation, since these are the owner's records; then rerun with `--confirm`.

- The files are archived to `{band_profiles_folder}/archive/`, which keeps them recoverable and stops a future band with the same slug inheriting this log. Add `--purge` only when the user asks for permanent deletion.
- Songbook entries are left alone.
- A result that lists `failed` stopped partway: tell the user which files moved (`removed`) and which are still in place (`failed`, each with its reason).

## Duplicate

Ask for the new name, or propose `{original} v{N+1}` / `{original} {variant}`. Run `uv run "{skill-root}/scripts/apply_profile.py" {slug} --duplicate "{New Name}" --project-root "{project-root}"` (`--bump-version` for a new version); the copy keeps every comment. Start a fresh decision log for the new slug that notes its source. If the user wants changes, continue into Edit: read `references/edit-profile.md` and `references/profile-schema.md`.
