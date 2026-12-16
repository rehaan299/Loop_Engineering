---
description: Get a second opinion from a different model
---

You can't audit your own work. Run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" audit packet`, then tell the operator in two lines:
1. Give `docs/loop/.runtime/audit-packet.md` to a different model (or a colleague) and save the reply.
2. Import it with `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" audit import REPLY.md --by <who>`.

When findings come back, fix or refute each one with evidence: `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" audit resolve A-### fixed --evidence E-###` or `refuted --evidence D-###` (Section 11.2 of `${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/PROTOCOL.md`).
