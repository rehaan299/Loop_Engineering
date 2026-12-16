---
description: Upgrade Loop Engineering from v3 or v4 to v5
---

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" migrate` from the project root.
2. Follow Section 14 of `${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/PROTOCOL.md` to do the content work with the operator: the Mission, standing orders, overrides, verify commands, a first quiz, and Prevented by lines for fixed traps.
3. `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" compile` and `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" check`, fix everything, and give the one-line migration report.
