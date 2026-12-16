---
description: Show the Loop Engineering dashboard and lint results
---

Run these from the project root and show the operator the output, then add one plain sentence on anything that needs attention:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" status
python3 "${CLAUDE_PLUGIN_ROOT}/skills/loop-engineering/scripts/loop.py" check
```
