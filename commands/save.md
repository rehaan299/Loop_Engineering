---
description: Save progress mid-session (safe to /clear or compact afterwards)
---

Run a checkpoint (Section 7 of `${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/PROTOCOL.md`): overwrite progress.md and next-steps.md, add any new items with `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" add`, update `## Now` in BOOT.md, then `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" compile` and `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" check`. Fix any errors. Reply in one line: `Saved. BOOT.md N/8000. Safe to clear or compact.`
