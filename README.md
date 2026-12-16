<p align="center">
  <img src="assets/hero.svg" alt="Loop Engineering v5: persistent, self-maintaining memory for AI coding agents" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-818cf8?style=flat-square"></a>
  <img alt="Version 5.0" src="https://img.shields.io/badge/version-5.0-38bdf8?style=flat-square">
  <a href="https://github.com/rehaan299/Loop_Engineering/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/rehaan299/Loop_Engineering/ci.yml?branch=main&style=flat-square&label=tests"></a>
  <img alt="Agent Skills standard" src="https://img.shields.io/badge/Agent%20Skills-compatible-e879f9?style=flat-square">
  <img alt="Claude Code plugin" src="https://img.shields.io/badge/Claude%20Code-plugin-f97316?style=flat-square">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-22c55e?style=flat-square">
</p>

<p align="center">
  <b>Your agent reads the codebase properly once, then never forgets it.</b><br>
  Every session boots from one small file. Instructions survive compaction.<br>
  Every claim comes with evidence. And a quiz proves the memory still works.
</p>

<p align="center">
  <a href="#just-talk-to-it">Just talk to it</a> ·
  <a href="#install">Install</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#whats-new-in-v5">What's new in v5</a> ·
  <a href="#the-cli">CLI</a> ·
  <a href="RESEARCH.md">The research behind it</a>
</p>

---

## Just talk to it

You don't need to learn any commands. Say these in plain words, in any order, and the agent does the rest.

| Say this | What happens |
|---|---|
| **"install loop engineering"** | The agent asks you five short questions, reads the whole codebase once, and writes its memory into `docs/loop/`. |
| **"start the session"** | It loads its memory, checks what changed since last time, and tells you where things stand and what to do first. Add your goal if you like: *"start the session, today I want to fix the login bug."* |
| **"where are we?"** | A plain-English summary: the mission, what's in progress, what's next, what's blocked, what's waiting on you. |
| **"what's next?"** | The one task to start with, and what comes after. |
| **"save progress"** | Saves everything mid-session. Safe to clear the chat afterwards. |
| **"remember this: ..."** | Files it as a rule, a corrected fact, or a decision, so every future session knows it. |
| **"never do that again"** | Records what went wrong and a standing order that stops it happening again. |
| **"forget that"** | Retires something that's no longer true. Nothing is ever silently deleted. |
| **"prove it"** | Runs your tests and checks and saves the result as evidence. |
| **"get a second opinion"** | Packages the work for a *different* AI model to review. |
| **"test your memory"** | A fresh agent answers a quiz using only the memory files. You get a score. |
| **"end the session"** | Runs the tests, updates every memory file, and won't let the session end until it's saved properly. |

That's the whole interface. Behind each phrase is a `loop` command, listed [below](#the-cli), if you ever want it.

---

## Install

Pick the line for the tool you use. Each takes under a minute.

### Claude Code (recommended: phrases, hooks and automatic boot)

```text
/plugin install loop-engineering --marketplace rehaan299/loop_engineering
```

On Claude Code versions before 2.1.275, use the two-step form:

```text
/plugin marketplace add rehaan299/Loop_Engineering
/plugin install loop-engineering@loop-engineering
```

Then open your project and say **"install loop engineering"**.

### Codex, Cursor, Copilot, Gemini CLI and 40+ other agents

```bash
npx skills add rehaan299/Loop_Engineering
```

Installs the `loop-engineering` skill through the open [Agent Skills](https://agentskills.io) standard. The same plain phrases work: your agent loads the skill when it hears them.

### The `loop` CLI (any terminal)

```bash
curl -fsSL https://raw.githubusercontent.com/rehaan299/Loop_Engineering/main/install.sh | bash
```

Installs a single-file, zero-dependency Python CLI as `loop` and, inside a git repository, sets up `docs/loop/`. Add `bash -s -- --local` to keep the memory out of git.

### Zero install

Paste [`LOOP_ENGINEERING.md`](LOOP_ENGINEERING.md) into a chat with any agent inside your codebase. That file is the entire protocol; everything above just automates it.

---

## A day with it

```text
Monday
you:    install loop engineering
agent:  asks 5 questions (what's this for, constraints, who else works on it...),
        reads the codebase once, writes docs/loop/, runs the tests, saves E-001

you:    remember this: we're on Postgres 16, never suggest MySQL
agent:  Filed as X-001. It's at the top of every session from now on.

you:    end the session
agent:  tests pass (E-002), memory updated, BOOT.md 5,912/8,000. Here's what we did...

Thursday, new chat, maybe a different model
you:    start the session, I want to add password reset
agent:  ACME-API: SESSION 2. Two commits landed since Monday (a teammate's hotfix
        in auth/). START HERE was T-014, rate limiting; password reset is T-019.
        Want me to do T-019 first? Q-003 is still waiting on you.

you:    where are we?
agent:  (eight plain lines: mission, now, next, blocked, waiting on you, last proof)
```

---

## The problem

Every new agent session starts with no memory. It doesn't know what shipped last time, why the small architectural decisions were made, or which config must be set before another one or everything silently fails. Mid-session, when the conversation gets long, the tool compacts it into a summary, and that summary drops things. Usually instructions.

This isn't a hunch. The Government of Alberta runs agent crews on real legacy systems and measured it in its [Velocity White Papers](https://thevelocitywhitepapers.com):

- About **half of all tokens** went to reminding agents what to do.
- One crew compacted **2,594 times in 30 days**, and the most repeated failure was **an order lost after a compaction**.
- On one project, **96% of 267 billion tokens** were re-reads of context that was already stored.
- Their memory structure scored 19.5/20 on day one, then **rotted**: 10 KB file caps grew to 279 KB, and a fix came undone in 36 hours because it "lived in a session" instead of a file or a check.

Stuffing everything into one giant instructions file makes it worse: research shows bloated context files *lower* agent success and raise cost. The answer isn't more memory. It's the right memory, kept honest by code.

---

## How it works

```mermaid
flowchart LR
    A["<b>Install</b><br/>read the codebase once"] --> B["docs/loop/<br/>small, indexed memory"]
    B --> C["<b>Start the session</b><br/>load BOOT.md only<br/>+ what changed in git"]
    C --> D["<b>Work</b><br/>pull detail by ID<br/>add memory as you go<br/>prove with evidence"]
    D --> E["<b>End the session</b><br/>update memory<br/>rebuild BOOT.md<br/>stamp + check"]
    E --> C
    D -. "compaction:<br/>orders carried through,<br/>then checked" .-> C
```

**Read once.** On install the agent reads the repo properly (manifests, entry points, the full schema, the API surface, the two or three flows that define the system, the traps) and runs the tests.

**Boot small.** Every session loads one file, `BOOT.md`, capped at 8,000 characters (about 2,000 tokens). It's laid out the same way every time: the mission, facts that beat training, standing orders, what's happening now, what happened last time, where to start, what's blocked, what's waiting on you.

**Pull by ID.** Everything else lives in indexed files. `D-014` is a decision, `TRAP-007` a landmine, `F-02` a flow, `T-031` a task. One search finds it; nothing gets re-read.

**Keep it honest in code.** The agent never rewrites memory wholesale. It adds small items (`loop add`), and a script rebuilds the lists in `BOOT.md` within budget, ranked by what actually helped. Checks catch rot: files over budget, files that stopped moving while the code changed, fixed bugs with nothing to stop them coming back, claims without evidence, a falling quiz score.

### What it remembers

| ID | What it is | Example |
|---|---|---|
| `O-003` | **Standing order**: survives every compaction | "Run the tests before every commit" |
| `X-001` | **Override**: a fact that beats training | "Privacy law is POPA and ATIA. Never: FOIP" |
| `D-014` | Decision, with context and what was rejected | "Use Postgres advisory locks for job claims" |
| `TRAP-007` | Landmine, with what prevents it now | "Login 500s when Redis is down. Prevented by: test_redis_down" |
| `T-031` / `T-031.2` | Task and subtask | "Add rate limiting" |
| `Q-004` | Question for you, ranked by what it blocks | "Which payment provider?" |
| `E-012` | Evidence: a saved test run | "142 passed, git 9f3c2ab" |
| `A-005` | Finding from a second-opinion review | "Handler swallows errors. FIXED, E-013" |
| `G-007` | Memory quiz question | "Which trap bites first in billing?" |

<p align="center">
  <img src="assets/status.svg" alt="loop status dashboard" width="760">
</p>

---

## What's new in v5

v4 gave agents a small, indexed memory. v5 makes that memory **maintain itself and prove it works**.

| | v4 | v5 |
|---|---|---|
| **How you talk to it** | Slash commands, a few phrases | Plain phrases for everything: "where are we?", "remember this", "prove it", "end the session" |
| **Instructions after compaction** | BOOT.md reloaded | Orders carried *into* the summary, then **checked**: any that were dropped are named and restored |
| **Facts that changed** | Nothing special | **Overrides** (`X-`) always load first, so old training doesn't win |
| **Writing memory** | Agent rewrites files at closeout | Small additions with `loop add`; BOOT.md's lists built by `loop compile`, ranked by usefulness, trimmed to budget |
| **Budgets** | BOOT.md only | Every hot and warm file, enforced by code |
| **Stale memory** | Stale map paths | Plus: files that stopped moving while code changed, duplicates, unused items (`loop prune`) |
| **Fixed bugs** | Marked FIXED | Must say what **prevents** them coming back, or the check fails |
| **"It works"** | A line the agent wrote | **Evidence files** written by `loop verify`, which the agent can't hand-edit |
| **Review** | Self-review | `loop audit`: a packet for a **different model**, findings tracked until fixed or refuted with evidence |
| **Is the memory any good?** | Unknown | **`loop eval`**: a fresh agent takes a quiz from the memory alone; the score is tracked over time |
| **Ending a session** | Advisory | The Stop hook keeps the session open until it's saved and checks are clean |
| **Teams** | Shared files | Inbox for notes from other agents, lanes for who writes what, commit trailers linking code to memory |
| **Across projects** | Nothing | Lessons you can carry from one project to the next |
| **Boot** | Static snapshot | Profiles (technical or strategic) and live probes you approve once |

Every one of these traces back to a measured failure or a published result. [RESEARCH.md](RESEARCH.md) lists each feature and its source.

---

## What you get

```text
docs/loop/
├── BOOT.md            HOT   the wake-up file: mission, overrides, orders, now, next, blocked, ask
├── progress.md        WARM  schema, API, env vars, what's verified (with evidence)
├── codebase-map.md    WARM  annotated tree, modules, F-## flows, change-impact index
├── next-steps.md      WARM  START HERE, the T-### queue, blockers
├── orders.md          COLD  O-### standing orders
├── overrides.md       COLD  X-### facts that beat training
├── decisions.md       COLD  D-### append-only: nobody re-argues a settled choice
├── traps.md           COLD  TRAP-### append-only, each with what prevents it
├── audits.md          COLD  A-### second-opinion findings
├── eval.md            COLD  G-### the memory quiz
├── chronicle.md       COLD  one dated line per event
├── system-design.md   COLD  vision, phases, session history
├── how-it-works.md    COLD  plain English, for you and your manager
├── inbox/                   notes from other agents: open, ack, resolved
├── evidence/                E-### test runs, written only by `loop verify`
├── PROTOCOL.md              the rules
├── loop.json                session, git anchor, budgets, verify commands
└── .runtime/                what the hooks measured (git-ignored)
```

---

## The CLI

Single file, Python 3.9+, standard library only. Installed as `loop`, or run from `skills/loop-engineering/scripts/loop.py`.

**Everyday**

| Command | Does |
|---|---|
| `loop init` | Set up `docs/loop/` and the `AGENTS.md` block. Never overwrites. |
| `loop where` | "Where are we?" in plain English |
| `loop next` | "What's next?" (`loop next D` prints the next free ID) |
| `loop status` | The full dashboard |
| `loop boot [--profile technical]` | The boot packet an agent starts from |
| `loop check [--strict]` | Budgets, wake contract, IDs, secrets, rot, evidence, quiz decay |

**Memory**

| Command | Does |
|---|---|
| `loop add O "Run tests before commit"` | Add one item (`D` `T` `TRAP` `F` `Q` `O` `X` `A` `G`), `--field Key=Value`, `--parent T-012` |
| `loop retire TRAP-004 --prevented-by "test_x"` | Retire without deleting (`--by D-020` to supersede) |
| `loop used TRAP-004+ D-012- O-001` | Record what helped (+) or misled (-) this session |
| `loop prune` | Suggest items that stopped earning their place. Changes nothing. |
| `loop compile` | Rebuild BOOT.md's automatic lists within budget |
| `loop stamp --agent NAME` | Record a closeout (`--mission-approved`, `--reviewed`) |

**Proof**

| Command | Does |
|---|---|
| `loop verify` | Run the checks in `loop.json` and save `evidence/E-###.md` |
| `loop audit packet` / `import` / `resolve` / `list --by-mode` | Second-opinion review by another model |
| `loop eval packet` / `grade` / `history` | The memory quiz |
| `loop task add` / `set` / `list` | `tasks.json`: only status changes, "done" needs evidence |
| `loop note add` / `ack` / `resolve` / `list` | The inbox |
| `loop heat` | Files that changed most since the last close, and whether the map covers them |
| `loop stats` | What the hooks measured: loads, compactions, orders kept, proof runs |

**Over time**

| Command | Does |
|---|---|
| `loop chronicle "text"` | One dated line in the story |
| `loop promote TRAP-007` / `loop lessons [words]` / `loop lessons pull L-003` | Carry lessons between projects |
| `loop trust` | Approve this project's boot probes |
| `loop migrate` | Upgrade from v3 or v4 |

---

## Claude Code plugin

**Slash commands**, for people who like them: `/loop-engineering:start`, `:end`, `:save`, `:where`, `:next`, `:remember`, `:verify`, `:audit`, `:quiz`, `:install`, `:status`, `:migrate`. The v4 names `:boot`, `:close` and `:checkpoint` still work.

**Six hooks**, which do the work you'd otherwise have to remember:

| When | What the hook does |
|---|---|
| Session starts, `/clear`, compaction, resume | Loads the compiled BOOT.md, what changed in git, and any probes you've approved |
| You send a message | Recognises the plain phrases and hands the agent live answers for "where are we?" and "what's next?" |
| Before compaction | Tells the summariser to copy every order, override and the current task word for word |
| After compaction | Checks the summary it actually wrote. Anything dropped is logged and restored on wake-up |
| The agent tries to stop | If you said "end the session" and it isn't saved, it keeps going (once per turn) |
| The agent edits a file | Blocks hand edits to evidence and the hooks' own logs; enforces lanes on teams |

The hooks run `python3`. On Windows without a `python3` command, use the CLI or the skill.

---

## Works with

| Tool | Best install | Memory loads by itself |
|---|---|---|
| Claude Code | Plugin | ✅ hooks at start, after `/clear`, after compaction |
| Codex CLI | Agent Skill + `AGENTS.md` block | Reads `AGENTS.md` |
| Cursor | Agent Skill + `AGENTS.md` block | Reads `AGENTS.md` |
| GitHub Copilot | Agent Skill + `AGENTS.md` block | Reads `AGENTS.md` |
| Gemini CLI | Agent Skill + `AGENTS.md` block | Reads `AGENTS.md` |
| ChatGPT, Claude.ai, any chat | Paste `LOOP_ENGINEERING.md`, then `loop boot` output | Paste `BOOT.md` |

---

## Upgrading

**From v4:** run `loop migrate`, then say **"migrate loop engineering"**. The script adds the new files and reshapes `BOOT.md` without deleting anything you wrote. The agent then sits down with you for the Mission, your standing orders and overrides, the verify commands, and a first quiz to set a baseline.

**From v3:** same two steps. It goes straight to v5.

---

## FAQ

**Do I need to remember any of the commands?** No. The phrases at the top are enough. The commands are there for agents, scripts and CI.

**Should I commit `docs/loop/`?** On a team, yes: every teammate's agent shares the same memory, and the evidence travels with the code. Solo, it's your call; `loop init --local` keeps it out of git. The hooks' logs in `.runtime/` are always ignored.

**Does this replace `AGENTS.md` or `CLAUDE.md`?** No. Those stay short and hold your team's rules. Loop adds a short block pointing agents at `BOOT.md` and keeps the project's changing state out of the always-loaded file.

**What does it cost?** The install session is deliberately expensive, once. After that, a boot is at most about 2,000 tokens. `loop stats` shows what it actually spent.

**Can the agent cheat the checks?** It can't edit evidence or the hooks' logs (the PreToolUse hook blocks it), it can't change a task's title or done-condition in `tasks.json`, and it shouldn't take its own memory quiz. Usage counts it reports only rank suggestions; you decide what gets retired.

**Isn't this a lot of gates?** Each one is cheap, deterministic and tied to a failure someone recorded. Strict mode is off by default. If a gate never fires, remove it.

**Monorepos?** One loop at the root, or `loop --root packages/api init` for one per package.

---

## The research behind it

v5 is built on two kinds of evidence: field reports from the Government of Alberta's [Velocity White Papers](https://thevelocitywhitepapers.com) (MIT-licensed, [GovAlta on GitHub](https://github.com/GovAlta)), and peer-reviewed research: [ACE](https://arxiv.org/abs/2510.04618) (ICLR 2026), [AMA-Bench](https://arxiv.org/abs/2602.22769) (ICML 2026), [MAST](https://arxiv.org/abs/2503.13657) (NeurIPS 2025), and the ETH Zurich study of [context files](https://arxiv.org/abs/2602.11988). [RESEARCH.md](RESEARCH.md) maps every feature to its source. Citing a source isn't a claim of endorsement by its authors.

---

## Contributing

Built to fix my own problem, shared because other people hit the same wall. Issues and PRs are welcome, especially reports of where an agent got lost after booting: those are memory-design bugs.

```bash
python3 -m unittest discover -s tests -v      # run the test suite
claude plugin validate .                      # validate the plugin and marketplace
```

`LOOP_ENGINEERING.md` must stay an exact copy of `skills/loop-engineering/PROTOCOL.md`; CI enforces it.

## License

[MIT](LICENSE) © Rehaan Sharma
