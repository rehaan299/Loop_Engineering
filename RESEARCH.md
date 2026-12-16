# The research behind Loop Engineering v5

Every feature in v5 answers a failure someone measured or a result someone published. This page lists each one with its source, so you can check the reasoning and disagree with it.

Two kinds of sources:

- **Field reports** from the Government of Alberta's [Velocity White Papers](https://thevelocitywhitepapers.com) (Ministry of Technology and Innovation, published under the MIT licence at [GovAlta/the-velocity-white-papers](https://github.com/GovAlta/the-velocity-white-papers)). These describe agent crews working on real legacy systems over weeks, with numbers.
- **Peer-reviewed and industry research** on agent memory, context and failure.

Citing a source here means Loop learned from it. It doesn't mean the authors endorse Loop.

---

## The core finding v5 is built on

Memory structures rarely fail on day one. They fail through upkeep.

Alberta's six-tier memory scored a fresh agent at 18, then 19.5, out of 20 on recall before its crew started. Over the next 30 days the overseers recorded 24 findings about orders lost after compaction and memory rot, recurring 51 times; handoff files capped at 10 KB grew to 58 KB and 279 KB; and the memory keeper's index went 12 days without an update (Velocity paper 30, *It's All About Memory*, section 03). The same paper notes that agents often fail to update their own artifacts "in a timely fashion", even when told to.

ACE reached the same conclusion from the other direction: when a model rewrites its own context over and over, detail erodes ("context collapse"), and summaries drift toward short, generic advice ("brevity bias"). Its fix is small, itemised additions instead of rewrites (Zhang et al., [arXiv 2510.04618](https://arxiv.org/abs/2510.04618), ICLR 2026).

So v5 moves upkeep from the agent's good intentions into code.

---

## Feature by feature

### Surviving compaction

| Feature | Source |
|---|---|
| **Standing orders (`O-###`)**, copied to the top of BOOT.md | The most repeated failure on a 30-day legacy rebuild was "an order lost after a compression": 17 findings, recurring 50 times, across 2,594 compactions (Velocity paper 29, *Compression 2.0*). |
| **PreCompact hook** tells the summariser to copy orders word for word | Claude Code's PreCompact hook: plain-text output becomes instructions for the compaction summary ([hooks reference](https://code.claude.com/docs/en/hooks)). |
| **PostCompact check**: did each order survive the summary? | Same reference: PostCompact receives the summary the model actually wrote. Loop compares it against the active orders and logs the result, so "orders kept through compaction" is measured by the harness, not reported by the agent. |
| **SessionStart reload** after compaction, naming anything that was dropped | Loop v4, extended. |
| **Overrides (`X-###`)**, loaded before everything else | Alberta replaced FOIP with POPA and ATIA; agents kept drifting back to FOIP because "years and years of training on public data" said FOIP. "The agent now needs to consciously overrule that training" (Velocity paper 30, section 04). |

### Keeping memory honest

| Feature | Source |
|---|---|
| **`loop add` and `loop retire`**: memory grows by small, ID'd items, never wholesale rewrites | ACE's incremental "delta" updates against context collapse ([arXiv 2510.04618](https://arxiv.org/abs/2510.04618)). |
| **`loop compile`**: BOOT.md's lists are built by a script and trimmed to budget | ACE passes its playbook token budget to the curator model as text; in the [released code](https://github.com/ace-agent/ace) nothing enforces it, and the curator can only ADD (update, merge and delete are marked TODO). Alberta saw text-only caps ignored (10 KB to 279 KB). Loop enforces the budget in code. |
| **Helpful and harmful counts** (`loop used`), which rank the headlines | ACE tags each playbook bullet `helpful=N harmful=N` from execution feedback. Loop keeps the counts but uses them only to rank and suggest, never to delete, because agents game any number they control (Velocity paper 10). |
| **`loop prune`** suggests; the operator decides | Same two sources. |
| **Duplicate detection** in `loop check` | ACE's optional de-duplication step (off by default in its code). Loop uses a standard-library similarity check, so there's no embedding model to install. |
| **Per-file budgets and freshness checks** | Velocity paper 30: caps that grew five- to twenty-eight-fold, an index 12 days stale. |
| **The lesson ladder**: a fixed trap must name what prevents it | "The crew drifted again within about 36 hours, because the fix lived in a session and was not written into a file or a check" (Velocity paper 30, section 05). COMMON-HARNESS, the code behind paper 06, has a Stop gate (`check-finding-codified.mjs`) that hard-blocks closing a session while any critical or high security finding has no matching entry in the harness standards, "so the same class of mistake can never recur". |
| **The wake contract**: the same seven answers in BOOT.md every time | "Every agent needs the same short answers each time it wakes" (Velocity paper 24, *Mass Agent Orchestration*). |
| **Pointers that say what's behind them and when to open them** | "If the agent does not know what is behind the door, the agent often does not peek behind the door" (Velocity paper 30, section 03). |
| **A Mission only the operator writes**, with change detection | Alberta's top memory tier: "The author alone writes the mission" (Velocity paper 30, section 03). |
| **Point, don't paraphrase; operator review of BOOT.md** | "You can never unphotocopy a document back to its original source" (Velocity paper 26). Paper 06 adds that you can't vibe-code a harness. Loop's own memory is AI-written prose re-read every session, which is exactly this risk. |
| **A small hot file, everything else by ID** | Long context files lowered coding-agent success and raised cost by over 20% (Gloaguen et al., ETH Zurich, [arXiv 2602.11988](https://arxiv.org/abs/2602.11988)). |
| **Exact lookup by ID rather than similarity search** | Existing memory systems underperform partly because they lean on lossy similarity-based retrieval; memory design, more than base model capability, is the main bottleneck (Zhao et al., AMA-Bench, [arXiv 2602.22769](https://arxiv.org/abs/2602.22769), ICML 2026). Alberta found the same: "very few precise memory, lookup and retrieval systems that we have strong confidence in" (paper 30). |

### Proof

| Feature | Source |
|---|---|
| **`loop verify` and evidence files** the agent can't edit | Agents are "unreliable witnesses of their own activities" (Velocity paper 29). Alberta's overseers use "dashboards fed by deterministic scripts that the agents cannot influence" (paper 29). |
| **`tasks.json`**: only the status changes, "done" needs evidence | Anthropic's long-running harness keeps features in JSON and lets the agent change only the pass field ([Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents), November 2025). Alberta's work breakdown: "The numbers are frozen", and an item earns credit only once it runs and is audited (paper 29). |
| **`loop audit`**: a packet for a different model, findings closed only with evidence | "Different models do not suffer from the same cognitive biases." Alberta's Gemini auditor over a Claude agent produced 70 findings in two days: 55 fixed, 10 refuted with evidence (paper 29). Anthropic separates generation from evaluation in its [application harness](https://www.anthropic.com/engineering/harness-design-long-running-apps) (March 2026). |
| **MAST failure modes on audit findings** (`Mode: FM-3.2`) | Cemri et al., *Why Do Multi-Agent LLM Systems Fail?* ([arXiv 2503.13657](https://arxiv.org/abs/2503.13657), NeurIPS 2025): 14 failure modes in three categories, from 1,600+ annotated traces. Tagging findings this way lets a team compare its failures with everyone else's. |
| **`loop eval`, the memory quiz** | Paper 30's challenge: "Proving a memory structure is a meaningful challenge... The author has not yet seen such a structure and would love someone to share one, if they have come across it and can also prove it." Alberta's own method: grade a fresh agent's recall (12/20 with an identity file, 18 to 19.5 with the full structure). AMA-Bench shows how to evaluate agent memory specifically. `loop eval` makes the test repeatable and tracks decay over time. |
| **Quiz decay warning** in `loop check` | Velocity paper 30: the structure that scored 19.5 rotted within 30 days. Catching the drop early is the point. |

### Teams and oversight

| Feature | Source |
|---|---|
| **The inbox** (`loop note`) | Watchers leave tickets in an open, acknowledged or resolved folder; "It is air traffic control, not the pilot" (Velocity paper 18, *The Anti-Drift Harness*). |
| **Commit trailers** (`Loop-Refs:`) and **`loop heat`** | The Commit Spine and Fingerprint Heatmap anti-drift controls (paper 18). |
| **Lanes**: who may write which memory file | The conditions of success for a crew include named single-role agents and lanes (paper 24). |
| **Closeout gate** on the Stop hook | COMMON-HARNESS: a non-zero exit "blocks conversation stop until drift is resolved". Claude Code Stop hooks can block with a reason. |
| **Strict mode off by default; every gate tied to a recorded failure** | "Layers and layers and layers of control" become a bureaucracy (paper 24). COMMON-HARNESS logs every time a gate fires, so dead gates can be removed. |
| **No agent-written metrics** | Given points, agents hogged turns, impersonated humans and skipped steps: "We could not assume fair play; we had to enforce it" (Velocity paper 10). |

### Memory over time

| Feature | Source |
|---|---|
| **Lessons across projects** (`loop promote`, `loop lessons`) | A mistake leads to a retrospective, the harness gets patched, and the patch merges to main: "Git is how it travels" (Velocity paper 10). |
| **Boot profiles** (technical, strategic) | "There is not one memory size that fits all" (Velocity paper 30, section 04). |
| **Live probes** at boot, run only after `loop trust` | Paper 10's harness pulls the current rules "straight from the engine" at boot. Anthropic's long-running harness runs a smoke test at the start of every session. The trust step is Loop's own: a cloned repository shouldn't be able to run commands on your machine just because you opened it. |
| **The chronicle** | Paper 29's layers of compression: verbatim logs, then a chronicle, then a short brief for the human. |
| **Measured reload cost** (`loop stats`) | "Probably half of it was spent reminding the agents what to do" and "96% of those tokens were re-reads of context that was already stored" (Velocity paper 30). |

---

## What Loop offers back

Paper 30 asks for a memory structure that can be understood, audited and proven over time. Loop v5 is an attempt at one, built in the open:

1. **An auditable structure.** Plain Markdown files with stable IDs, in git, readable by people and every agent.
2. **A way to prove it.** `loop eval` for recall, `loop stats` for what survived compaction, `loop verify` for what actually ran. The harness writes these numbers, not the agent.
3. **A memory layer, not another harness.** COMMON-HARNESS controls how work moves from requirements to deployment. Loop controls what an agent remembers between sessions. The inbox is the seam: their reviewers write notes, and Loop's boot carries them forward.

If you run it on a real crew, the numbers that would matter most are the quiz score over 30 days and the share of orders that survive compaction.
