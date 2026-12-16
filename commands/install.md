---
description: Install Loop Engineering on this project (one deep read, then the memory files)
argument-hint: "[--local to keep docs/loop/ out of git]"
---

Install Loop Engineering v5 on this project.

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" init --claude $ARGUMENTS` from the project root.
2. Read `${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/PROTOCOL.md` in full.
3. Follow Section 2 exactly, starting with the five questions in 2.1. Use the Explore subagent for the broad reading in 2.2 so your own context stays clean.
4. Fill every file marked `loop:unfilled`, record the Mission, orders and overrides, declare "verify" commands and run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" verify`, write the first quiz, then `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" compile`, `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" stamp --agent "<your model name>"` and `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" check`. Fix everything before the installed report.
