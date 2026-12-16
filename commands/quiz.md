---
description: Test the memory. A fresh agent answers questions from BOOT.md alone
---

Run the memory quiz (Section 11.3 of `${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/PROTOCOL.md`).

1. If docs/loop/eval.md has no questions, write 10 with the operator first: `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" add G "question" --field Answer=... --field Match=contains`.
2. `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" eval packet`.
3. Start a fresh subagent with no other context. Give it only the contents of `docs/loop/.runtime/eval-packet.md` and ask it to reply exactly in the packet's format. Don't answer the quiz yourself.
4. Save its reply to `docs/loop/.runtime/eval-answers.md` and run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" eval grade docs/loop/.runtime/eval-answers.md --by <subagent model>`. Ask the operator to score any judge questions (`--judge G-004=1`).
5. Report the score, compare it with `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" eval history`, and for each miss say which memory file should have answered it. Fix those gaps.
