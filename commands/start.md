---
description: Start the session (load memory, check drift, give the boot report)
argument-hint: "[what you want to do today]"
---

Start a Loop Engineering session, following Section 9 of `${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/PROTOCOL.md`.

1. If BOOT.md isn't already in your context from the session-start hook, run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" boot` and read its output. If `docs/loop/` holds a v3 install, or loop.json says version 4.0, offer to migrate instead (`/loop-engineering:migrate`).
2. Overrides and standing orders come first and beat anything else you remember.
3. Read nothing else from `docs/loop/` yet. Look at any drift the report shows.
4. Today's goal from the operator, if they gave one: "$ARGUMENTS". Check it against START HERE and say if they conflict.
5. Give the boot report exactly as Section 9 shows it, then stop and wait.
