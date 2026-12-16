---
description: Remember something for every future session
argument-hint: "<what to remember>"
---

The operator wants this remembered: "$ARGUMENTS"

Decide what it is and file it with one command (Section 6.2 of `${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/PROTOCOL.md`):
- A rule to follow from now on: `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" add O "<the rule>"`
- A fact that corrects what models usually believe: `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" add X "<correct fact>" --field Never="<old fact>"`
- A decision with a reason: `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" add D "<title>" --field Decision="..." --field Context="..."`
- Something that must never happen again: a TRAP plus an O, linked with `Prevented by: O-###`

Confirm in one line with the new ID.
