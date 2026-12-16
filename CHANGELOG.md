# Changelog

## 5.0.0 (2026-12-16)

v4 gave agents a small, indexed memory. v5 makes that memory maintain itself and prove that it works. Every change traces to a measured failure or a published result; see [RESEARCH.md](RESEARCH.md).

### Added
- **Plain phrases** for everything: "start the session", "where are we?", "what's next?", "save progress", "remember this", "never do that again", "forget that", "prove it", "get a second opinion", "test your memory", "end the session". A UserPromptSubmit hook recognises them in Claude Code and hands the agent live answers.
- **Standing orders** (`O-###`, `orders.md`) and **overrides** (`X-###`, `overrides.md`, facts that beat training), always at the top of BOOT.md.
- **Compaction handling**: a PreCompact hook tells the summariser to carry orders and overrides word for word; a PostCompact hook checks the summary it actually wrote; SessionStart names anything that was dropped and restores it.
- **Small additions instead of rewrites**: `loop add`, `loop retire`, `loop used` (helpful and harmful counts), `loop prune` (suggestions only), and `loop compile`, which builds BOOT.md's lists from the items and trims them to budget.
- **The wake contract**: BOOT.md always answers the same seven questions (Mission, What this is, Now, Last session, START HERE, Blocked by, Ask the operator). The Mission is the operator's, and `loop check` notices if it changes after approval.
- **Evidence**: `loop verify` runs the commands declared in `loop.json` and writes `evidence/E-###.md`, with secrets scrubbed. The PreToolUse hook blocks hand edits.
- **Second opinions**: `loop audit packet | import | resolve | list`, with findings (`A-###`) closed only with evidence and optionally tagged with MAST failure modes.
- **The memory quiz**: `loop eval packet | grade | history`, questions in `eval.md` (`G-###`), scores tracked over time, with a warning when they drop.
- **The inbox** (`inbox/open|ack|resolved`, `N-###`) for notes from other agents and tools.
- **`tasks.json`**: hierarchical task IDs (`T-012.1`), only the status may change, "done" needs evidence.
- **Teams**: lanes (who may write which memory file), strict mode, `Loop-Refs:` commit trailers checked against real IDs.
- **Over time**: `loop chronicle`, `loop promote` and `loop lessons` to carry lessons between projects, boot profiles (technical, strategic), and live probes approved once with `loop trust`.
- **Seeing it**: `loop where` (plain-English status), `loop next`, `loop heat` (hottest files since the anchor), `loop stats` (what the hooks measured), and a redesigned `loop status`.
- **A closeout gate**: after "end the session", the Stop hook keeps the agent working until the session is stamped and `loop check` is clean, once per turn.
- New slash commands: `/loop-engineering:start`, `:end`, `:save`, `:where`, `:next`, `:remember`, `:verify`, `:audit`, `:quiz`.
- [RESEARCH.md](RESEARCH.md), crediting each feature to the Velocity White Papers or the research it came from.
- 63 tests (up from 19).

### Changed
- `loop check` now enforces budgets on every hot and warm file, and checks the wake contract, the lesson ladder (a fixed trap must say what prevents it), duplicates, freshness, unproven "verified" lines, audit evidence, task fingerprints and quiz decay.
- `loop next` with no prefix shows what to work on; `loop next D` still prints the next free ID.
- The boot packet strips the file's internal markers before it reaches the model.
- `loop migrate` upgrades v4 installs in place (and v3 installs straight to v5) without deleting anything.
- The `AGENTS.md` block lists the plain phrases, so agents in every tool know them.

### Compatibility
- v4 installs keep working; `loop check` suggests `loop migrate`.
- `/loop-engineering:boot`, `:close` and `:checkpoint` still work.

## 4.0.0 (2026-11-11)

### Added
- Tiered context: `BOOT.md` is the only file loaded every session (8,000 character cap); warm and cold files are read by section or ID.
- Stable IDs across all docs: `D-###` decisions, `T-###` tasks, `TRAP-###` traps, `F-##` flows, `Q-###` open questions.
- `traps.md`, split out of `progress.md`, with headlines surfaced in `BOOT.md`.
- `loop.json` with session number, last closeout, agent, and git anchor.
- Drift detection: boot reports commits and uncommitted changes since the last closeout.
- Checkpoint operation for mid-session saves before `/clear` or compaction.
- Verification-first closeout: tests run and evidence recorded before the docs are rewritten.
- Managed `AGENTS.md` block and `CLAUDE.md` import so every agent on the team finds the loop.
- `loop` CLI (Python 3.9+, standard library only): `init`, `status`, `boot`, `check`, `next`, `stamp`, `migrate`, `hook`.
- Claude Code plugin and marketplace with six commands and a SessionStart hook that loads `BOOT.md` on startup, after `/clear`, and after compaction.
- Agent Skill (`skills/loop-engineering/`) for any tool supporting the Agent Skills standard.
- One-line installer (`install.sh`), test suite, and CI.
- Secret scanning and stale-path detection in `loop check`.

### Changed
- `prompt.md` is replaced by `BOOT.md`. `loop migrate` scaffolds the upgrade; existing files are kept.
- Decision headings use `### D-NNN: Title`. Existing numbers are preserved.
- Protocol file renamed from `LOOP_ENGINEERING.MD` to `LOOP_ENGINEERING.md`.

## 3.0

- Seven-file `docs/loop/` layout, install, boot, and closeout protocol.
