---
description: End the session (prove it, save memory, stamp, check)
---

Close this Loop Engineering session. Follow Section 8 of `${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/PROTOCOL.md` completely and in order:

1. `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" verify` and cite the E- ID under "Verified this session".
2. Update progress.md, codebase-map.md and next-steps.md. Add new items with `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" add`; retire old ones with `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" retire` (fixed traps need `--prevented-by`).
3. `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" used` with every ID you relied on this session (+ helped, - misled).
4. Rewrite BOOT.md's hand-written sections (Now, Last session, START HERE, Blocked by), then `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" compile`.
5. `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" stamp --agent "<your model name>"`, then `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" check`. Fix every error.
6. Show anything `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" prune` suggests, without retiring it.
7. Finish with one plain-English paragraph for the operator.
