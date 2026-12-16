---
name: loop-engineering
description: Persistent project memory for coding agents that survives sessions, models and compaction. Use when the user says "start the session", "end the session", "save progress", "where are we?", "what's next?", "remember this", "never do that again", "prove it", "get a second opinion", "test your memory" or "install loop engineering", when a project contains docs/loop/, or when work must resume without re-reading the codebase.
license: MIT
metadata:
  version: "5.0.0"
  homepage: https://github.com/rehaan299/Loop_Engineering
---

# Loop Engineering

Loop Engineering keeps a project's working memory in `docs/loop/`. One small file, `BOOT.md` (8,000 characters at most), loads every session. Everything else is pulled by stable ID only when a task needs it: `D-` decisions, `T-` tasks, `TRAP-` traps, `F-` flows, `Q-` questions, `O-` standing orders, `X-` overrides, `A-` audit findings, `G-` quiz questions, `N-` notes, `E-` evidence.

The full protocol is `PROTOCOL.md` in this skill's folder. Read the section named below for what you're doing; read the whole file the first time you install on a project.

## The plain phrases

People talk to you in plain phrases. When a message starts with one of these, do the matching operation.

| They say | You do | Protocol section |
|---|---|---|
| "install loop engineering" | Install | 2 |
| "start the session" (plus today's goal, maybe) | Boot, then the boot report | 9 |
| "where are we?" | Plain-English summary from `loop where` | 9.5 |
| "what's next?" | From `loop next` | 9.5 |
| "save progress" | Checkpoint | 7 |
| "remember this: ..." / "always ..." | `loop add O` (rule), `X` (corrected fact) or `D` (decision) | 6.2 |
| "never do that again" | A TRAP and an O, linked by `Prevented by:` | 6.2 |
| "forget that" | Find it, confirm, `loop retire` | 6.2 |
| "prove it" | `loop verify`, cite the E- ID | 11.1 |
| "get a second opinion" | `loop audit packet` for a different model | 11.2 |
| "test your memory" | The quiz, answered by a fresh subagent, never by you | 11.3 |
| "end the session" / "wrap up" | Full closeout | 8 |
| `docs/loop/prompt.md` exists, no `BOOT.md`, or loop.json says 4.0 | Migrate | 14 |

## The CLI

`scripts/loop.py` in this skill's folder: Python 3.9+, standard library only. Run it from the project root. If a global `loop` command exists, it's the same tool.

```bash
python3 <this-skill-dir>/scripts/loop.py init        # set up docs/loop/
python3 <this-skill-dir>/scripts/loop.py where       # where are we, in plain English
python3 <this-skill-dir>/scripts/loop.py next        # what's next
python3 <this-skill-dir>/scripts/loop.py add O "Run the tests before every commit"
python3 <this-skill-dir>/scripts/loop.py verify      # run declared checks, save evidence
python3 <this-skill-dir>/scripts/loop.py compile     # rebuild BOOT.md's automatic lists
python3 <this-skill-dir>/scripts/loop.py stamp --agent "<model name>"
python3 <this-skill-dir>/scripts/loop.py check       # budgets, IDs, secrets, rot
```

Run `loop --help` for the rest: `retire`, `used`, `prune`, `audit`, `note`, `eval`, `task`, `heat`, `stats`, `promote`, `lessons`, `trust`, `migrate`.

## Non-negotiables

1. **Boot small.** At session start read only `BOOT.md`. Overrides and standing orders beat anything else you remember.
2. **Pull by ID.** Search `docs/loop/` for an ID or heading and read only that section.
3. **Add, don't rewrite.** Grow memory with `loop add` and `loop retire`. Never edit inside `<!-- loop:auto -->` blocks; `loop compile` builds them.
4. **Prove, then claim.** Cite an `E-###` from `loop verify`. You are an unreliable witness of your own work.
5. **Blocking questions become `Q-###`,** not chat messages that scroll away.
6. **Close out completely:** `loop used`, `loop compile`, `loop stamp`, and a clean `loop check`.
7. **Never write secret values** into any memory file.
