---
description: Prove it. Run the declared checks and save evidence
---

Run `python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" verify`. It runs the commands in loop.json "verify" and saves an E- evidence file. If nothing is declared yet, propose the right commands for this project (tests, lint, types, build), add them to docs/loop/loop.json under "verify", then run it. Report PASS or FAIL with the E- ID, and for a failure, the first real error.
