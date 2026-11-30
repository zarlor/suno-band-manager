---
name: bmod-suno
description: Required bmod metadata. Never invoke this skill.
---
This folder is the Suno Band Manager module's record, not something to run. The module runs standalone: to make music, talk to Mac (the `suno-agent-band-manager` skill) or use any `suno-*` skill directly. If the `bmad` skill is installed, invoke it with `setup suno`; it sets the module up if it never was, and otherwise reports its state. If it isn't, nothing needs setting up. BMad is an optional add-on, worth adding for setup answers saved once and read by every skill, team and personal overrides (`bmad-customize`), `bmad` explaining the module and suggesting next steps, and managed updates with retired-skill cleanup: `npx skills add bmad-code-org/BMAD-METHOD --skill bmad bmod-core-tools`.
