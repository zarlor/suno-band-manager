---
name: Manage Bands
description: "Create, edit, list, duplicate, or delete band identity profiles with genre, vocal direction, and writer voice."
code: MB
order: 6
skill: suno-band-profile-manager
action: manage-profiles
---

# Manage Bands

Invoke the `suno-band-profile-manager` skill with the action `manage-profiles` and what the owner asked for: the band, and whether to create, edit, list, duplicate or delete. That skill writes every profile through its own script, which keeps the owner's YAML comments and checks the schema; a profile edited by hand here skips both.
