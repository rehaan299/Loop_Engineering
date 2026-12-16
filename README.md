<p align="center">
  <img src="assets/hero.svg" alt="Loop Engineering v5: persistent, self-maintaining memory for AI coding agents" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-818cf8?style=flat-square"></a>
  <img alt="Version 5.0" src="https://img.shields.io/badge/version-5.0-38bdf8?style=flat-square">
  <a href="https://github.com/rehaan299/Loop_Engineering/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/rehaan299/Loop_Engineering/ci.yml?branch=main&style=flat-square&label=tests"></a>
  <img alt="Claude Code plugin" src="https://img.shields.io/badge/Claude%20Code-plugin-f97316?style=flat-square">
  <img alt="Agent Skills standard" src="https://img.shields.io/badge/Agent%20Skills-compatible-e879f9?style=flat-square">
  <img alt="Zero dependencies" src="https://img.shields.io/badge/dependencies-0-22c55e?style=flat-square">
</p>

<h3 align="center">Not another prompt file. A memory for your AI coding agent that's enforced by code.</h3>

<p align="center">
  Most agent harnesses are more English telling the agent to follow more English.<br>
  Loop Engineering checks, measures and proves. The agent reads your codebase once,<br>
  boots every session from one small file, and never quietly forgets what you told it.
</p>

<p align="center">
  <a href="#-install-in-two-minutes"><b>Install</b></a> ·
  <a href="#-how-to-use-it"><b>How to use it</b></a> ·
  <a href="#-see-it-on-a-real-project">See it working</a> ·
  <a href="#-why-it-helps">Why it helps</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-built-on-research">The research</a>
</p>

---

## ⟳ Prompts ask. Code makes sure.

Every AI coding tool hits the same wall. The agent forgets everything between sessions, and when a long chat gets compacted, the summary quietly drops your instructions. The usual fix is to write a longer instructions file and hope the agent follows it. It doesn't, not reliably. Agents skip steps, rewrite their own notes until the detail is gone, and report "all tests pass" whether they ran or not.

**You can't vibe-code a harness.** So Loop Engineering doesn't ask nicely. It enforces:

| Most harnesses *ask* the agent to... | Loop Engineering *makes sure*, in code |
|---|---|
| "Keep your notes short" | A script rebuilds the boot file and **trims it to a hard 8,000-character budget**. It can't bloat. |
| "Remember my instructions" | Before every compaction, orders are carried into the summary. Afterwards, the summary is **checked**, and anything dropped is **restored**. |
| "Make sure the tests pass" | `loop verify` writes an **evidence file** with the commit, exit codes and output. The agent **can't edit it**. |
| "Don't make that mistake again" | A fixed bug must name **what prevents it**: an order, a test or a check. If it doesn't, **the check fails**. |
| "Use what's important" | Every item has a **stable ID** and a **helpful/harmful score**. A ranking formula decides what makes the boot file, not the agent's mood. |
| "Find the right context" | **Exact lookup by ID**, not similarity search. One search, the right entry, and broken references fail the check. |
| "Trust me, the memory works" | A **memory quiz**: a fresh agent answers from the memory alone, and the score is tracked so you can see if it rots. |

The agent still does the thinking. Loop handles the bookkeeping, the limits and the proof, so nothing depends on the agent promising to behave.

**And you drive it in plain English:** "start the session", "where are we?", "remember this", "prove it", "end the session".

| | |
|---|---|
| 🧠 **Remembers across sessions and models** | Start a new chat tomorrow, or switch models, and it picks up exactly where you left off. |
| 📌 **Keeps your instructions** | Standing orders survive compaction, and Loop checks that they did. |
| 🧾 **Proof, not promises** | "Done" means evidence, not the agent's word. |
| 📏 **Can't bloat or rot quietly** | Budgets, freshness checks and a quiz catch it early. |
| 🔬 **Built on research** | Every feature traces to the Government of Alberta's [Velocity White Papers](https://thevelocitywhitepapers.com) or peer-reviewed work from ICLR, ICML and NeurIPS. |

<p align="center"><b>Install takes two minutes. Full details below.</b> ↓</p>

---

## 📦 Install in two minutes

### Claude Code (recommended)

Loop Engineering is a Claude Code plugin. Pick **one** of these three ways. All of them do the same thing.

**Option 1: Terminal**

```bash
claude plugin marketplace add rehaan299/Loop_Engineering
claude plugin install loop-engineering@loop-engineering
```

<sub>On recent Claude Code versions, this also works as one line: <code>claude plugin install loop-engineering --marketplace rehaan299/Loop_Engineering</code>. If it says "unknown option", use the two lines above.</sub>

**Option 2: Inside Claude Code**, in the Claude desktop app's **Code** tab or the `claude` terminal app. Send these as **two separate messages**, because `/plugin` takes one line at a time:

```text
/plugin marketplace add rehaan299/Loop_Engineering
```
```text
/plugin install loop-engineering@loop-engineering
```

**Option 3: Desktop app menus.** Open **Settings → Plugins → Add → Add marketplace**, enter `rehaan299/Loop_Engineering`, click **Sync**, then install **loop-engineering**.

**Then:**

1. **Restart the Claude app** (or start a new session). Plugins load when a session starts.
2. Check it's there: `claude plugin list` should show `loop-engineering@loop-engineering`, version **5.0.0**.
3. Open your project and say **"install loop engineering"**. That's it.

<details>
<summary><b>Already using Loop v4?</b> Upgrade in three steps</summary>

```bash
claude plugin marketplace update loop-engineering
claude plugin update loop-engineering@loop-engineering
```

Restart the app, open your project, and say **"migrate loop engineering"**. Nothing you wrote is deleted: the agent adds the new v5 files, reshapes `BOOT.md`, and asks you for a one-line Mission, your standing orders and anything a model tends to get wrong.

If the update says the marketplace already exists or can't be found, remove it and add it again:

```bash
claude plugin marketplace remove loop-engineering
claude plugin marketplace add rehaan299/Loop_Engineering
claude plugin install loop-engineering@loop-engineering
```
</details>

<details>
<summary><b>Optional:</b> the <code>loop</code> command for your terminal (dashboards and checks)</summary>

```bash
curl -fsSL https://raw.githubusercontent.com/rehaan299/Loop_Engineering/main/install.sh | bash -s -- --no-init
```

Gives you `loop status`, `loop where`, `loop check` and `loop stats` in any terminal. One Python file, standard library only. If `loop` isn't found afterwards, add `~/.local/bin` to your `PATH`.
</details>

### Other agents: Codex, Cursor, Copilot, Gemini CLI and 40+ more

```bash
npx skills add rehaan299/Loop_Engineering
```

This installs the `loop-engineering` skill through the open [Agent Skills](https://agentskills.io) standard. The same plain phrases work.

### No install at all

Paste [`LOOP_ENGINEERING.md`](LOOP_ENGINEERING.md) into a chat with any AI agent that can see your code. That file is the whole protocol; everything above just automates it.

---

## 🗣️ How to use it

You don't need to learn any commands. Just say these:

| Say this | What happens |
|---|---|
| **"install loop engineering"** | Asks you five short questions, reads the whole codebase once, and writes its memory into `docs/loop/`. |
| **"start the session"** | Loads its memory, checks what changed since last time, tells you where things stand, and waits. Add your goal: *"start the session, today I want to fix the login bug."* |
| **"where are we?"** | A plain-English update: what's done, what's next, what's blocked, what's waiting on you. |
| **"what's next?"** | The one task to start with, and what comes after. |
| **"save progress"** | Saves everything mid-session. Safe to clear the chat afterwards. |
| **"remember this: ..."** | Saves a rule or a fact for every future session. |
| **"never do that again"** | Records the mistake and a rule that stops it coming back. |
| **"forget that"** | Retires something that's no longer true. Nothing is silently deleted. |
| **"prove it"** | Runs your tests and saves the result as evidence. |
| **"get a second opinion"** | Packages the work for a *different* AI model to review. |
| **"test your memory"** | A fresh agent takes a quiz using only the memory files. You get a score. |
| **"end the session"** | Runs the checks, updates every memory file, and won't stop until everything is saved. |

### Your first day

1. Open your project in Claude Code and say **"install loop engineering"**.
2. Answer its five questions (or say "you decide"). The first one becomes your **Mission**: one or two lines on what the project is for. Only you can change it.
3. Let it read the code. This is the one expensive session, and it only happens once.
4. Work as normal. When something matters, say **"remember this: ..."**.
5. Say **"end the session"** when you're done.

**Every day after:** say **"start the session"**, work, then **"end the session"**.

---

## 📸 See it on a real project

These screenshots are from a real project being migrated from v4 to v5: a Next.js and Supabase app with 29 decisions, 26 traps and 15 standing orders in its memory.

<table>
<tr>
<td width="50%" valign="top">

**"where are we?" and "remember this"**<br>
<sub>A plain-English status from the files and git, not from the model's memory. Then a new rule, saved as standing order O-015 and shown at the top of every future session.</sub>

<img src="assets/screenshots/1-where-are-we-and-remember.png" alt="Asking 'where are we?' and saving a new standing order">

</td>
<td width="50%" valign="top">

**After compacting 207K tokens, the orders are still there**<br>
<sub>The conversation was squashed into a summary. Asked straight afterwards, the agent still lists all 15 standing orders, because the hooks carry them through compaction and check they survived.</sub>

<img src="assets/screenshots/2-compaction-orders-survive.png" alt="After /compact, the agent still lists all 15 standing orders">

</td>
</tr>
<tr>
<td width="50%" valign="top">

**"end the session" is a real closeout**<br>
<sub>Proof first, then the memory files, then a stamp and a check. The session can't end halfway.</sub>

<img src="assets/screenshots/3-end-the-session.png" alt="The closeout checklist after saying 'close the session'">

</td>
<td width="50%" valign="top">

**And a paragraph a human can read**<br>
<sub>What happened, in plain English, with the evidence file (E-003) and the chronicle saved alongside.</sub>

<img src="assets/screenshots/4-closeout-report.png" alt="The plain-English closeout report">

</td>
</tr>
</table>

<p align="center">
  <img src="assets/screenshots/5-loop-status.png" alt="loop status dashboard on a real project" width="760"><br>
  <sub><code>loop status</code> on the same project: memory size against budget, what it remembers, the last proof, and the quiz score.</sub>
</p>

> During that migration, the first test run **failed**. A known trap had come back (macOS had left 579 duplicate files in `node_modules`). Because "it works" has to come with evidence, the agent saw the failure in E-001, fixed it, and proved the fix in E-002 instead of declaring success. That's the point.

---

## 💡 Why it helps

**The problem is measured, not guessed.** The Government of Alberta runs AI agent crews on real legacy systems and published what happened in the [Velocity White Papers](https://thevelocitywhitepapers.com):

- About **half of all tokens** went to reminding agents what they were doing.
- One crew's conversations were compacted **2,594 times in 30 days**. The failure recorded most often was **an instruction lost after a compaction**.
- On one project, **96% of 267 billion tokens** were re-reads of context that was already stored.
- A carefully designed memory scored **19.5 out of 20** on day one, then **rotted** within a month. Size caps written as instructions grew from 10 KB to 279 KB, and a fix came undone in 36 hours because it "lived in a session" instead of a file or a check.

And the obvious fix, one giant instructions file, makes things worse: [research](https://arxiv.org/abs/2602.11988) shows bloated context files lower agent success and raise cost by over 20%.

**What Loop changes for you:**

| Without Loop | With Loop |
|---|---|
| Every session re-explains the project, or the agent guesses | Every session starts from a 2,000-token file and knows the project |
| Instructions vanish when the chat gets long | Standing orders survive compaction, and are checked when they do |
| "It works" is the agent's opinion | "It works" is an evidence file with the git commit, exit codes and output |
| Memory files grow until nobody reads them | Budgets are enforced by code; the lists in `BOOT.md` are rebuilt to fit |
| A bug fixed today comes back next month | A fixed trap must say what prevents it, or the check fails |
| Switching models means starting over | Any model, any tool, picks up from the same files |
| You can't tell if the memory is any good | A quiz scores it, and warns you when the score drops |

It started at Citi, on a codebase of over a million lines, where it cut token spend by over 60%. It's in use on projects at the City of Edmonton, on a university client project, and on a small clinic's booking system.

---

## ⚙️ How it works

```mermaid
flowchart LR
    A["<b>Install</b><br/>read the codebase once"] --> B["docs/loop/<br/>small, indexed memory"]
    B --> C["<b>Start the session</b><br/>load BOOT.md only<br/>+ what changed in git"]
    C --> D["<b>Work</b><br/>look things up by ID<br/>add memory as you go<br/>prove with evidence"]
    D --> E["<b>End the session</b><br/>update memory<br/>rebuild BOOT.md<br/>stamp + check"]
    E --> C
    D -. "compaction:<br/>orders carried through,<br/>then checked" .-> C
```

### 1. Memory in three tiers

| Tier | Files | When the agent reads them |
|---|---|---|
| 🔥 **Hot** | `BOOT.md` | Every session. Hard limit: 8,000 characters (about 2,000 tokens). |
| 🌤 **Warm** | `progress.md`, `codebase-map.md`, `next-steps.md` | Only the section the current task needs. |
| 🧊 **Cold** | decisions, traps, orders, overrides, audits, quiz, chronicle... | Only by ID, when a question comes up. |

### 2. Everything has an ID

| ID | What it is | Example |
|---|---|---|
| `O-003` | **Standing order**: survives every compaction | "Run the tests before every commit" |
| `X-001` | **Override**: a fact that beats old training | "Privacy law is POPA and ATIA. Never: FOIP" |
| `D-014` | Decision, with the reason and what was rejected | "Use Postgres advisory locks for job claims" |
| `TRAP-007` | Landmine, with what now prevents it | "Login 500s when Redis is down. Prevented by: test_redis_down" |
| `T-031` / `T-031.2` | Task and subtask | "Add rate limiting" |
| `Q-004` | A question for you, ranked by what it blocks | "Which payment provider?" |
| `E-012` | Evidence: a saved test run | "142 passed, git 9f3c2ab" |
| `A-005` | A finding from a second-opinion review | "Handler swallows errors. FIXED, E-013" |
| `G-007` | A memory quiz question | "Which trap bites first in billing?" |

One search finds any of them. Nothing gets re-read from scratch.

### 3. Three guarantees, enforced in code

**Survives compaction.** Before a compaction, a hook tells the summariser to copy every standing order and override word for word. Afterwards, another hook checks the summary the model actually wrote. When the agent wakes up, anything that was dropped is named and restored. `loop stats` reports how many orders survived, measured by the harness, not reported by the agent.

**Looks after itself.** The agent never rewrites memory wholesale (that's how detail erodes). It adds small items with one command, and a script rebuilds the lists in `BOOT.md`, ranked by what actually helped and trimmed to fit the budget. Checks catch rot: files over budget, files that stopped changing while the code kept moving, duplicates, unused items, and fixed bugs with nothing to stop them coming back.

**Proves it works.** `loop verify` writes evidence files the agent can't edit by hand. A second-opinion review goes to a different model, and findings stay open until fixed or refuted with evidence. And the memory quiz has a fresh agent answer questions from `BOOT.md` alone, with the score tracked over time.

### What's in `docs/loop/`

```text
docs/loop/
├── BOOT.md            HOT   the wake-up file: mission, overrides, orders, now, next, blocked, questions
├── progress.md        WARM  schema, API, env vars, what's verified (with evidence)
├── codebase-map.md    WARM  annotated tree, modules, flows, change-impact index
├── next-steps.md      WARM  START HERE, the task queue, blockers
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
├── PROTOCOL.md              the rules every agent follows
├── loop.json                session, git anchor, budgets, verify commands
└── .runtime/                what the hooks measured (never committed)
```

---

## 🆕 What's new in v5

v4 gave agents a small, indexed memory. **v5 makes that memory maintain itself and prove it works.**

| | v4 | v5 |
|---|---|---|
| **Talking to it** | Slash commands | Plain phrases for everything |
| **After compaction** | Memory reloaded | Orders carried *into* the summary, **checked**, and restored if dropped |
| **Facts that changed** | Nothing special | **Overrides** load first, so old training doesn't win |
| **Writing memory** | Agent rewrites files | Small additions; BOOT.md's lists built by code, ranked, trimmed to budget |
| **Size limits** | BOOT.md only | Every hot and warm file, enforced by code |
| **Stale memory** | Missing paths | Plus files that stopped moving, duplicates, unused items |
| **Fixed bugs** | Marked FIXED | Must say what **prevents** them, or the check fails |
| **"It works"** | A line the agent wrote | **Evidence files** the agent can't edit |
| **Review** | Self-review | A packet for a **different model**; findings closed only with evidence |
| **Is the memory good?** | Unknown | **Memory quiz**, scored and tracked over time |
| **Ending a session** | Advisory | The session stays open until it's saved and checks are clean |
| **Teams** | Shared files | Inbox, lanes, commit trailers linking code to memory |
| **Across projects** | Nothing | Lessons you carry from one project to the next |

Full list: [CHANGELOG.md](CHANGELOG.md).

---

## 🔬 Built on research

Every v5 feature answers a failure someone measured or a result someone published. Two kinds of sources:

**Field reports.** The Government of Alberta's [Velocity White Papers](https://thevelocitywhitepapers.com) ([GovAlta on GitHub](https://github.com/GovAlta/the-velocity-white-papers), MIT) describe agent crews working on real legacy systems for weeks, with numbers. Paper 30, *It's All About Memory*, ends with an open challenge: "Proving a memory structure is a meaningful challenge." Loop v5 is an attempt to answer it in the open.

**Peer-reviewed research:**

| Paper | What it found | What Loop took from it |
|---|---|---|
| **ACE: Agentic Context Engineering**<br><sub>Zhang et al., ICLR 2026 · [paper](https://arxiv.org/abs/2510.04618) · [code](https://github.com/ace-agent/ace)</sub> | When models rewrite their own memory, detail erodes ("context collapse") and drifts toward generic advice. Small, itemised additions work better: +10.6% on agent tasks. | `loop add` instead of rewrites; helpful and harmful counts that rank what goes into BOOT.md. One step further: ACE's released code passes its size budget to the model as text, so nothing enforces it. Loop enforces it in code. |
| **AMA-Bench**<br><sub>Zhao et al., ICML 2026 · [paper](https://arxiv.org/abs/2602.22769)</sub> | For agent memory, the design of the memory system matters more than the model. Similarity search loses information; even GPT 5.2 scored only 72%. | Exact lookup by ID instead of similarity search, and a way to **measure** memory: the memory quiz. |
| **MAST: Why Do Multi-Agent LLM Systems Fail?**<br><sub>Cemri et al., NeurIPS 2025 · [paper](https://arxiv.org/abs/2503.13657)</sub> | 1,600+ traces, 14 failure modes in 3 groups: specification, coordination, and verification. | Second-opinion findings can be tagged with MAST failure modes, so teams can compare failure patterns. |
| **Context files for coding agents**<br><sub>Gloaguen et al., ETH Zurich, 2026 · [paper](https://arxiv.org/abs/2602.11988)</sub> | Long context files lower agent success and raise cost by over 20%. | A hard 8,000-character limit on the one file that loads every session. |
| **Long-running agent harnesses**<br><sub>Anthropic, [Nov 2025](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) and [Mar 2026](https://www.anthropic.com/engineering/harness-design-long-running-apps)</sub> | Agents overrate their own work; keep state where only the status can change; check the app works at the start of every session. | Evidence files, `tasks.json` where "done" needs proof, live probes at boot, a separate reviewer. |

**From the Velocity White Papers:**

| Their finding | Loop's answer |
|---|---|
| Orders lost after compaction, the most repeated failure (papers 29, 30) | Standing orders, carried through compaction and checked afterwards |
| Size caps written as instructions get ignored (paper 30) | Budgets enforced in code |
| "The fix lived in a session" (paper 30) | A fixed trap must say what prevents it |
| Old facts keep coming back, FOIP instead of POPA (paper 30) | Overrides, loaded first every time |
| Agents are "unreliable witnesses of their own activities" (paper 29) | Evidence written by tools, not by the agent |
| Different models catch different mistakes (paper 29) | Second opinions from a different model |
| "Every agent needs the same short answers each time it wakes" (paper 24) | A fixed layout for BOOT.md that `loop check` enforces |
| Watchers, "air traffic control, not the pilot" (paper 18) | An inbox for notes from other agents and tools |
| "Proving a memory structure is a meaningful challenge" (paper 30) | The memory quiz and harness-measured compaction numbers |

📖 **[RESEARCH.md](RESEARCH.md) maps every feature to its source**, with every quote checked word for word. Citing a source means Loop learned from it, not that its authors endorse Loop.

---

## 🧰 Reference

<details>
<summary><b>The <code>loop</code> CLI</b>: every command</summary>

**Everyday**

| Command | Does |
|---|---|
| `loop init` | Set up `docs/loop/` and the `AGENTS.md` block. Never overwrites. |
| `loop where` | "Where are we?" in plain English |
| `loop next` | "What's next?" (`loop next D` prints the next free ID) |
| `loop status` | The full dashboard |
| `loop boot [--profile technical]` | The packet an agent starts from |
| `loop check [--strict]` | Budgets, layout, IDs, secrets, rot, evidence, quiz decay |

**Memory**

| Command | Does |
|---|---|
| `loop add O "Run tests before commit"` | Add one item (`D` `T` `TRAP` `F` `Q` `O` `X` `A` `G`), with `--field Key=Value` or `--parent T-012` |
| `loop retire TRAP-004 --prevented-by "test_x"` | Retire without deleting (`--by D-020` to supersede) |
| `loop used TRAP-004+ D-012- O-001` | Record what helped (+) or misled (-) |
| `loop prune` | Suggest items that stopped earning their place. Changes nothing. |
| `loop compile` | Rebuild BOOT.md's automatic lists within budget |
| `loop stamp --agent NAME` | Record a closeout (`--mission-approved`, `--reviewed`) |

**Proof**

| Command | Does |
|---|---|
| `loop verify` | Run the checks in `loop.json` and save `evidence/E-###.md` |
| `loop audit packet` / `import` / `resolve` / `list --by-mode` | Second opinion from another model |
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
| `loop trust` | Approve this project's startup probes |
| `loop migrate` | Upgrade from v3 or v4 |

</details>

<details>
<summary><b>Claude Code plugin</b>: slash commands and hooks</summary>

**Slash commands**, for people who like them: `/loop-engineering:start`, `:end`, `:save`, `:where`, `:next`, `:remember`, `:verify`, `:audit`, `:quiz`, `:install`, `:status`, `:migrate`. The v4 names `:boot`, `:close` and `:checkpoint` still work.

**Six hooks** do the work you'd otherwise have to remember:

| When | What the hook does |
|---|---|
| Session start, `/clear`, compaction, resume | Loads BOOT.md, what changed in git, and any probes you've approved |
| You send a message | Recognises the plain phrases and gives the agent live answers |
| Before compaction | Tells the summariser to copy every order, override and the current task word for word |
| After compaction | Checks the summary it actually wrote; anything dropped is logged and restored |
| The agent tries to stop | If you said "end the session" and it isn't saved, it keeps going |
| The agent edits a file | Blocks hand edits to evidence and the hooks' logs; enforces lanes on teams |

The hooks run `python3`. On Windows without a `python3` command, use the CLI or the skill.

</details>

<details>
<summary><b>Works with</b>: every tool</summary>

| Tool | Best install | Memory loads by itself |
|---|---|---|
| Claude Code | Plugin | ✅ at start, after `/clear`, after compaction |
| Codex CLI | Agent Skill + `AGENTS.md` | Reads `AGENTS.md` |
| Cursor | Agent Skill + `AGENTS.md` | Reads `AGENTS.md` |
| GitHub Copilot | Agent Skill + `AGENTS.md` | Reads `AGENTS.md` |
| Gemini CLI | Agent Skill + `AGENTS.md` | Reads `AGENTS.md` |
| ChatGPT, Claude.ai, any chat | Paste `LOOP_ENGINEERING.md`, then `BOOT.md` | Paste `BOOT.md` |

</details>

---

## ❓ FAQ

**Do I need to remember any commands?** No. The phrases are enough. The commands exist for agents, scripts and CI.

**Should I commit `docs/loop/`?** On a team, yes: every teammate's agent shares the same memory, and the evidence travels with the code. Solo, it's your call. The hooks' logs in `.runtime/` are never committed.

**Does this replace `AGENTS.md` or `CLAUDE.md`?** No. Those stay short and hold your team's rules. Loop adds a short block that points agents at `BOOT.md`.

**What does it cost?** The install session is expensive, once. After that, starting a session costs about 2,000 tokens. `loop stats` shows what it actually spent.

**Can the agent cheat the checks?** It can't edit evidence or the hooks' logs, can't change a task's title or "done when" condition, and shouldn't take its own memory quiz. Usage counts only rank suggestions; you decide what's retired.

**Isn't that a lot of rules?** Each one is cheap, automatic, and tied to a failure someone recorded. The strictest mode is off by default.

**Monorepos?** One loop at the root, or `loop --root packages/api init` for one per package.

---

## 🤝 Contributing

Built to fix my own problem, shared because everyone working with AI agents hits the same wall. Issues and pull requests are welcome, especially reports of where an agent got lost after starting a session: those are memory-design bugs.

```bash
python3 -m unittest discover -s tests -v      # 64 tests
claude plugin validate .                      # check the plugin and marketplace
```

`LOOP_ENGINEERING.md` must stay an exact copy of `skills/loop-engineering/PROTOCOL.md`; CI enforces it.

## 📄 License

[MIT](LICENSE) © Rehaan Sharma
