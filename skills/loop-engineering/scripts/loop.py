#!/usr/bin/env python3
"""
loop: the Loop Engineering CLI.

One file, Python 3.9+, standard library only. It sets up, checks and maintains
the docs/loop/ memory described in PROTOCOL.md, and it runs the Claude Code hooks.

Everyday commands (the plain phrases in the README map onto these):

    loop init                       set up docs/loop/ in this project
    loop where                      plain-English "where are we?"
    loop next                       what to work on next
    loop boot [--profile NAME]      print the boot packet an agent starts from
    loop check [--strict]           lint the memory: budgets, IDs, secrets, rot
    loop status                     the full dashboard

Writing memory (small additions, never full rewrites):

    loop add PREFIX "title"         add a D, T, TRAP, F, Q, O, X, A or G item
    loop retire ID                  retire an item without deleting it
    loop used ID+ ID- ID            record which memory helped (+) or hurt (-)
    loop prune                      suggest items that have stopped earning their place
    loop compile                    rebuild the auto sections of BOOT.md
    loop stamp                      record a closeout

Proof and oversight:

    loop verify                     run the declared checks and save evidence
    loop audit packet|import|resolve|list
    loop note add|ack|resolve|list
    loop eval packet|grade|history
    loop task add|set|list
    loop heat                       which files changed most since the anchor
    loop stats                      what the hooks measured

Memory over time:

    loop chronicle "text"           append a dated line to the chronicle
    loop promote TRAP-007           copy a lesson to your personal lessons file
    loop lessons [words] | pull L-001
    loop trust                      allow this project's probes to run at boot
    loop migrate                    upgrade a v3 or v4 install to v5
    loop hook EVENT                 Claude Code hooks (JSON in, JSON out)

Global option: --root PATH (default: the git root of the current directory).
"""
from __future__ import annotations

import argparse
import difflib
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

VERSION = "5.0.0"
LOOP_VERSION = "5.0"
DOCS_DIR = Path("docs") / "loop"
RUNTIME = ".runtime"
BOOT_BUDGET = 8000
HOOK_CONTEXT_CAP = 9500  # Claude Code caps injected context at 10,000 characters
UNFILLED = "<!-- loop:unfilled -->"
SCRIPT = Path(__file__).resolve()

# Every file in docs/loop/, the tier it lives in, and its default size budget.
# Hot and warm budgets are hard limits. Cold files are pulled by ID, so they only warn.
FILES = [
    ("BOOT.md", "hot", 8000),
    ("progress.md", "warm", 24000),
    ("codebase-map.md", "warm", 24000),
    ("next-steps.md", "warm", 12000),
    ("orders.md", "cold", 6000),
    ("overrides.md", "cold", 4000),
    ("decisions.md", "cold", 0),
    ("traps.md", "cold", 0),
    ("audits.md", "cold", 0),
    ("eval.md", "cold", 0),
    ("chronicle.md", "cold", 0),
    ("system-design.md", "cold", 0),
    ("how-it-works.md", "cold", 0),
]
V4_FILES = {"BOOT.md", "progress.md", "codebase-map.md", "next-steps.md", "decisions.md",
            "traps.md", "system-design.md", "how-it-works.md"}
WARM = ("progress.md", "codebase-map.md", "next-steps.md")
COLD_SOFT_LIMIT = 80000

# Where each kind of ID is defined, and how many digits it gets.
ID_HOME = {
    "D": ("decisions.md", 3),
    "T": ("next-steps.md", 3),
    "TRAP": ("traps.md", 3),
    "F": ("codebase-map.md", 2),
    "Q": ("progress.md", 3),
    "O": ("orders.md", 3),
    "X": ("overrides.md", 3),
    "A": ("audits.md", 3),
    "G": ("eval.md", 3),
}
# These live as files rather than headings: notes in inbox/, evidence in evidence/.
# L- lessons live in your personal lessons file, outside the project.
FILE_IDS = {"N": 3, "E": 3, "L": 3}

DEF_RE = re.compile(r"^(#{2,4})\s+(TRAP|D|T|F|Q|O|X|A|G)-(\d+(?:\.\d+)*)\b[:\s]*(.*)$", re.MULTILINE)
REF_RE = re.compile(r"(?<![A-Za-z0-9_-])(TRAP|D|T|F|Q|O|X|A|G|N|E|L)-(\d{2,4}(?:\.\d+)*)(?![A-Za-z0-9_])")
HEADING_RE = re.compile(r"^(#{1,6})\s")
FIELD_RE = re.compile(r"^\s*[-*]?\s*([A-Za-z][A-Za-z /-]{0,30}?):\s*(.*)$")
RETIRED_WORDS = ("SUPERSEDED", "RETIRED", "DONE", "FIXED", "ANSWERED", "RESOLVED", "REFUTED", "CLOSED", "DROPPED")

# The seven things a waking agent needs, every time (Velocity paper 24, "Coherence at Scale").
WAKE_SECTIONS = ["Mission", "What this is", "Now", "Last session", "START HERE", "Blocked by", "Ask the operator"]

SEVERITIES = ("critical", "high", "medium", "low")
# MAST failure modes (Cemri et al., NeurIPS 2025). Optional tags on audit findings.
MAST_MODES = {
    "FM-1.1": "Disobey task specification",
    "FM-1.2": "Disobey role specification",
    "FM-1.3": "Step repetition",
    "FM-1.4": "Loss of conversation history",
    "FM-1.5": "Unaware of termination conditions",
    "FM-2.1": "Conversation reset",
    "FM-2.2": "Fail to ask for clarification",
    "FM-2.3": "Task derailment",
    "FM-2.4": "Information withholding",
    "FM-2.5": "Ignored other agent's input",
    "FM-2.6": "Reasoning-action mismatch",
    "FM-3.1": "Premature termination",
    "FM-3.2": "No or incomplete verification",
    "FM-3.3": "Incorrect verification",
}

DEFAULT_PROBES = [{"name": "branch", "cmd": "git branch --show-current"}]
DEFAULT_PROFILES = {
    "technical": {"drop": [], "extra": ["codebase-map.md#Core flows", "progress.md#What's broken or incomplete"]},
    "strategic": {"drop": ["Stack and commands"], "extra": ["system-design.md#Current position", "system-design.md#Phases"]},
}

SECRET_PATTERNS = [
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("Anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("credentials in URL", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:[^\s@/]{3,}@[^\s]+", re.IGNORECASE)),
    ("assigned secret", re.compile(
        r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]")),
]

AGENTS_BLOCK = """<!-- loop-engineering:start -->
## Loop Engineering
This project keeps its agent memory in `docs/loop/`. At the start of every session, read `docs/loop/BOOT.md` and nothing else from docs/loop/ until a task needs it. Look up any ID (D-, T-, TRAP-, O-, X-, Q-, F-) by searching docs/loop/.
Standing orders (O-) and overrides (X-) in BOOT.md beat anything else you remember.
The operator talks in plain phrases: "start the session", "save progress", "where are we?", "what's next?", "remember this: ...", "never do that again", "prove it", "end the session". Section 0 of docs/loop/PROTOCOL.md says what each one means.
<!-- loop-engineering:end -->"""
AGENTS_BLOCK_RE = re.compile(r"<!-- loop-engineering:start -->.*?<!-- loop-engineering:end -->", re.DOTALL)

# --------------------------------------------------------------------------- terminal UI

def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return sys.stdout.isatty()


COLOR = _supports_color()


def c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def bold(t: str) -> str: return c(t, "1")
def dim(t: str) -> str: return c(t, "2")
def green(t: str) -> str: return c(t, "32")
def yellow(t: str) -> str: return c(t, "33")
def red(t: str) -> str: return c(t, "31")
def cyan(t: str) -> str: return c(t, "36")


def bar(used: int, total: int, width: int = 24) -> str:
    frac = 0.0 if total <= 0 else min(used / total, 1.0)
    filled = int(round(frac * width))
    color = green if frac < 0.85 else (yellow if frac <= 1.0 else red)
    if used > total:
        color = red
    return color("█" * filled) + dim("░" * (width - filled))


def panel(title: str, rows: list[tuple[str, str]]) -> str:
    label_w = max((len(k) for k, _ in rows), default=0)
    lines = [f"  {cyan('◆')} {bold(title)}"]
    for k, v in rows:
        lines.append(f"    {dim(k.ljust(label_w))}  {v}")
    return "\n".join(lines)


def ok(msg: str) -> None: print(f"  {green('✔')} {msg}")
def warn(msg: str) -> None: print(f"  {yellow('▲')} {msg}")
def fail(msg: str) -> None: print(f"  {red('✖')} {msg}", file=sys.stderr)


BANNER = r"""
   ╭─────────────────────────────────────────────╮
   │   ⟳  L O O P   E N G I N E E R I N G   v5   │
   │   boot small · pull by ID · prove it works  │
   ╰─────────────────────────────────────────────╯"""

# --------------------------------------------------------------------------- small helpers

def run_git(root: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def find_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).resolve()
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env).resolve()
    cwd = Path.cwd()
    top = run_git(cwd, "rev-parse", "--show-toplevel")
    return Path(top).resolve() if top else cwd.resolve()


def docs(root: Path) -> Path:
    return root / DOCS_DIR


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def write(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def sha(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def today() -> str:
    return datetime.now().date().isoformat()


def parse_time(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def project_name(root: Path) -> str:
    return root.name


def load_state(root: Path) -> dict:
    p = docs(root) / "loop.json"
    if not p.exists():
        return {}
    try:
        return json.loads(read(p))
    except json.JSONDecodeError:
        return {"_invalid": True}


def save_state(root: Path, state: dict) -> None:
    write(docs(root) / "loop.json", json.dumps(state, indent=2) + "\n")


def is_v5(state: dict) -> bool:
    try:
        return float(str(state.get("loop_version", "0")).split(".")[0]) >= 5
    except ValueError:
        return False


def session_no(state: dict) -> int:
    return int(state.get("session", 0) or 0)


def user_dir() -> Path:
    # Your personal Loop folder: lessons and trusted probes. Tests point this somewhere temporary.
    return Path(os.environ.get("LOOP_USER_DIR") or (Path.home() / ".loop"))


def protocol_source() -> Path | None:
    here = SCRIPT.parent
    for cand in (here.parent / "PROTOCOL.md", here / "PROTOCOL.md",
                 here.parent / "LOOP_ENGINEERING.md", here / "LOOP_ENGINEERING.md"):
        if cand.exists():
            return cand
    return None


def cli() -> str:
    # How an agent should call this script, written out in full so it works from any folder.
    return f'python3 "{SCRIPT}"'


def scrub(text: str) -> str:
    # Never let a secret leak into evidence or packets, even from a command's own output.
    for _label, pat in SECRET_PATTERNS:
        text = pat.sub("[redacted]", text)
    return text


# --------------------------------------------------------------------------- runtime log
# The hooks write what they observe into docs/loop/.runtime/. Agents don't write here,
# which is the point: these numbers come from the harness, not from the agent's own story.

def runtime(root: Path) -> Path:
    rt = docs(root) / RUNTIME
    if not rt.exists():
        rt.mkdir(parents=True, exist_ok=True)
    gi = rt / ".gitignore"
    if not gi.exists():
        write(gi, "*\n")
    return rt


def log_event(root: Path, kind: str, **data) -> None:
    if not docs(root).exists():
        return
    rec = {"t": now_iso(), "type": kind, **data}
    try:
        with open(runtime(root) / "events.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
    except OSError:
        pass


def events(root: Path) -> list[dict]:
    out = []
    for line in read(docs(root) / RUNTIME / "events.jsonl").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def session_rt(root: Path) -> dict:
    try:
        return json.loads(read(docs(root) / RUNTIME / "session.json") or "{}")
    except json.JSONDecodeError:
        return {}


def save_session_rt(root: Path, data: dict) -> None:
    write(runtime(root) / "session.json", json.dumps(data, indent=2) + "\n")


def loop_docs_hash(root: Path) -> str:
    d = docs(root)
    parts = []
    for p in sorted(d.rglob("*")):
        if p.is_file() and RUNTIME not in p.parts:
            parts.append(p.relative_to(d).as_posix() + "\n" + read(p))
    return sha("\n".join(parts))


def code_signature(root: Path) -> str:
    # A fingerprint of the code outside docs/loop/: HEAD plus whatever is uncommitted.
    head = run_git(root, "rev-parse", "HEAD") or ""
    status = run_git(root, "status", "--porcelain") or ""
    lines = [l for l in status.splitlines() if DOCS_DIR.as_posix() not in l]
    diff = run_git(root, "diff", "--", ".", f":(exclude){DOCS_DIR.as_posix()}") or ""
    return sha(head + "\n" + "\n".join(lines) + "\n" + diff)

# --------------------------------------------------------------------------- reading markdown

def section(text: str, name: str) -> str | None:
    """Body of the '## name' section, up to the next level-2 heading. None if missing."""
    pat = re.compile(r"^##[ \t]+" + re.escape(name) + r"(?=[ \t(]|$)[^\n]*\n?", re.MULTILINE | re.IGNORECASE)
    m = pat.search(text)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^##[ \t]", rest, re.MULTILINE)
    return rest[: nxt.start()] if nxt else rest


def meaningful(body: str | None) -> str:
    if not body:
        return ""
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    return body.strip()


def first_line(body: str | None, width: int = 110) -> str:
    text = " ".join(l.strip() for l in meaningful(body).splitlines() if l.strip() and not l.lstrip().startswith("#"))
    return (text[:width] + "…") if len(text) > width else text


def parse_fields(lines: list[str]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in lines:
        for part in line.split(" | "):
            m = FIELD_RE.match(part)
            if m:
                key = m.group(1).strip().lower()
                fields.setdefault(key, m.group(2).strip())
    return fields


def parse_items(text: str, fname: str = "") -> list[dict]:
    """Every ID heading in a file, with its title, body and 'Key: value' fields."""
    lines = text.splitlines()
    items: list[dict] = []
    cur: dict | None = None
    for i, line in enumerate(lines):
        m = re.match(r"^(#{2,4})\s+(TRAP|D|T|F|Q|O|X|A|G)-(\d+(?:\.\d+)*)\b[:\s]*(.*)$", line)
        h = HEADING_RE.match(line)
        if cur is not None and h and len(h.group(1)) <= cur["level"]:
            cur["end"] = i
            items.append(cur)
            cur = None
        if m:
            cur = {"id": f"{m.group(2)}-{m.group(3)}", "prefix": m.group(2), "num": m.group(3),
                   "title": m.group(4).strip(), "level": len(m.group(1)), "start": i, "file": fname}
    if cur is not None:
        cur["end"] = len(lines)
        items.append(cur)
    for it in items:
        body = lines[it["start"] + 1: it["end"]]
        it["body"] = "\n".join(body).strip()
        it["fields"] = parse_fields(body)
    return items


def status_of(item: dict) -> str:
    return (item.get("fields", {}).get("status") or "ACTIVE").upper()


def is_active(item: dict) -> bool:
    st = status_of(item)
    return not any(w in st for w in RETIRED_WORDS)


def all_items(root: Path) -> dict[str, dict]:
    d = docs(root)
    out: dict[str, dict] = {}
    for p in sorted(d.glob("*.md")):
        if p.name == "PROTOCOL.md":
            continue
        for it in parse_items(read(p), p.name):
            out.setdefault(it["id"], it)
    return out


def items_of(root: Path, prefix: str) -> list[dict]:
    return [it for it in all_items(root).values() if it["prefix"] == prefix]


def id_sort_key(id_: str) -> tuple:
    prefix, _, num = id_.partition("-")
    return (prefix, tuple(int(x) for x in num.split(".") if x.isdigit()))


def file_ids(root: Path) -> dict[str, str]:
    """IDs that are defined by files on disk: notes (N-) and evidence (E-)."""
    d = docs(root)
    found = {}
    for p in (d / "inbox").glob("*/N-*.md"):
        found[p.stem] = f"inbox/{p.parent.name}/{p.name}"
    for p in (d / "evidence").glob("E-*.md"):
        found[p.stem] = f"evidence/{p.name}"
    return found


def collect_ids(d: Path) -> tuple[dict[str, list[str]], dict[str, set[str]]]:
    defs: dict[str, list[str]] = {}
    refs: dict[str, set[str]] = {}
    for p in sorted(d.glob("*.md")):
        if p.name == "PROTOCOL.md":
            continue
        text = read(p)
        for m in DEF_RE.finditer(text):
            defs.setdefault(f"{m.group(2)}-{m.group(3)}", []).append(p.name)
        for m in REF_RE.finditer(text):
            refs.setdefault(f"{m.group(1)}-{m.group(2)}", set()).add(p.name)
    tj = d / "tasks.json"
    for t in load_tasks_file(tj).get("tasks", []):
        if t.get("id"):
            defs.setdefault(t["id"], []).append("tasks.json")
    return defs, refs

# --------------------------------------------------------------------------- git helpers

def drift(root: Path, anchor: str | None) -> dict:
    info = {"git": False, "anchor": anchor, "commits": [], "stat": "", "dirty": 0, "anchor_missing": False}
    if run_git(root, "rev-parse", "--git-dir") is None:
        return info
    info["git"] = True
    status = run_git(root, "status", "--porcelain")
    info["dirty"] = len([l for l in (status or "").splitlines() if l.strip() and DOCS_DIR.as_posix() not in l])
    if not anchor:
        return info
    if run_git(root, "cat-file", "-e", f"{anchor}^{{commit}}") is None:
        info["anchor_missing"] = True
        return info
    log = run_git(root, "log", "--oneline", f"{anchor}..HEAD")
    info["commits"] = [l for l in (log or "").splitlines() if l.strip()]
    info["stat"] = run_git(root, "diff", "--stat", f"{anchor}..HEAD", "--", ".", f":(exclude){DOCS_DIR.as_posix()}") or ""
    return info


def drift_text(d: dict, max_commits: int = 15) -> str:
    if not d["git"]:
        return "Drift: not a git repository, so drift detection is off."
    if not d["anchor"]:
        return "Drift: no git anchor yet (it's set by `loop stamp` at closeout)."
    if d["anchor_missing"]:
        return f"Drift: anchor {d['anchor']} isn't in this clone (shallow clone or rewritten history). Treat the map as possibly stale."
    lines = []
    n = len(d["commits"])
    if n == 0:
        lines.append(f"Drift: none. HEAD matches anchor {d['anchor']}.")
    else:
        lines.append(f"Drift: {n} commit(s) since anchor {d['anchor']}. Check whether they touch mapped areas:")
        lines += [f"  {cmt}" for cmt in d["commits"][:max_commits]]
        if n > max_commits:
            lines.append(f"  ... and {n - max_commits} more")
        if d["stat"]:
            lines.append("Changed files since anchor (summary):")
            lines += [f"  {s.strip()}" for s in d["stat"].splitlines()[-12:]]
    if d["dirty"]:
        lines.append(f"Working tree: {d['dirty']} uncommitted change(s) outside docs/loop/.")
    return "\n".join(lines)


def commit_trailer_refs(root: Path, anchor: str | None) -> list[tuple[str, list[str]]]:
    """(short sha, [IDs]) for each commit since the anchor, read from 'Loop-Refs:' trailers."""
    if not anchor or run_git(root, "cat-file", "-e", f"{anchor}^{{commit}}") is None:
        return []
    raw = run_git(root, "log", "--format=%h%x00%B%x1e", f"{anchor}..HEAD") or ""
    out = []
    for rec in raw.split("\x1e"):
        rec = rec.strip()
        if not rec or "\x00" not in rec:
            continue
        h, body = rec.split("\x00", 1)
        ids: list[str] = []
        for line in body.splitlines():
            if line.lower().startswith("loop-refs:"):
                ids += [f"{m.group(1)}-{m.group(2)}" for m in REF_RE.finditer(line)]
        out.append((h, ids))
    return out


def heat(root: Path, anchor: str | None, limit: int = 10) -> list[tuple[str, int, int]]:
    """Files ranked by how many commits touched them since the anchor, with lines changed."""
    if run_git(root, "rev-parse", "--git-dir") is None:
        return []
    if anchor and run_git(root, "cat-file", "-e", f"{anchor}^{{commit}}") is not None:
        rng = [f"{anchor}..HEAD"]
    else:
        rng = ["--since=30 days ago"]
    raw = run_git(root, "log", "--numstat", "--format=format:@@", *rng) or ""
    touches: dict[str, int] = {}
    churn: dict[str, int] = {}
    for line in raw.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        added, removed, path = parts
        if path.startswith(DOCS_DIR.as_posix()):
            continue
        touches[path] = touches.get(path, 0) + 1
        try:
            churn[path] = churn.get(path, 0) + int(added) + int(removed)
        except ValueError:
            churn.setdefault(path, 0)
    ranked = sorted(touches, key=lambda p: (-touches[p], -churn.get(p, 0), p))
    return [(p, touches[p], churn.get(p, 0)) for p in ranked[:limit]]

# --------------------------------------------------------------------------- templates

BOOT_TEMPLATE = """{u}# BOOT: {name}

Session {session} | Updated {today} | Loop v{ver} | Anchor (set at closeout)

## Mission
<!-- loop:human  The operator writes this section, nobody else. One or two lines: what this project is for and what done means. -->

## Overrides (these beat anything you remember)
<!-- loop:auto:overrides -->
<!-- /loop:auto:overrides -->

## Standing orders
<!-- loop:auto:orders -->
<!-- /loop:auto:orders -->

## What this is
## Now
## Last session
## START HERE
## Blocked by
## Ask the operator
<!-- loop:auto:ask -->
<!-- /loop:auto:ask -->

## Stack and commands

## Traps (headlines)
<!-- loop:auto:traps -->
<!-- /loop:auto:traps -->

## Key decisions (headlines)
<!-- loop:auto:decisions -->
<!-- /loop:auto:decisions -->

## Inbox and audits
<!-- loop:auto:inbox -->
<!-- /loop:auto:inbox -->

## Where things are
- Schema, API surface, env vars, verified state: progress.md. Open it before touching the database or an endpoint.
- Tree, modules, flows, change-impact index: codebase-map.md. Open it before editing a file you haven't seen this session.
- Full task queue: next-steps.md. Proof of what ran: evidence/. Look up any ID by searching docs/loop/.

## Rules for this session
- Open source files only when you're about to change them, guided by codebase-map.md.
- Nothing counts as verified until `loop verify` has saved evidence for it.
- Add memory with `loop add`. Don't rewrite whole files.
- Plain phrases: "save progress", "where are we?", "end the session".
"""


def templates(name: str, session: int, day: str) -> dict[str, str]:
    u = UNFILLED + "\n"
    return {
        "BOOT.md": BOOT_TEMPLATE.format(u=u, name=name, session=session, today=day, ver=LOOP_VERSION),
        "progress.md": f"""{u}# progress.md

Project: {name} | Session: {session} | {day} | Agent:
Status:

## System summary
## Stack
## Runtime
## Schema
## Interface surface
## Integrations
## Environment variables
## Verified this session
## What's broken or incomplete
## Open questions
## Changed this session
""",
        "codebase-map.md": f"""{u}# codebase-map.md

Updated: session {session} | Anchor:

## Tree
## Entry points
## Modules
## Core flows
## Change-impact index
## Dead zones (do not read)
""",
        "next-steps.md": f"""{u}# next-steps.md

Updated: session {session}

## START HERE
## Queue
## Parked
## Done this session
""",
        "decisions.md": """# decisions.md

Append-only. Each decision is a `### D-NNN: Title` heading. Never delete; supersede.
""",
        "traps.md": """# traps.md

Append-only. Each trap is a `### TRAP-NNN: Title` heading with Symptom, Cause, Avoid, Where.
When a trap is fixed, say what stops it coming back: `Prevented by:` an order, a test, a hook or a check.
""",
        "orders.md": """# orders.md

Standing orders: instructions that must survive every compaction and every new session.
Each one is `### O-NNN: the order, in one line`. Retire them, never delete them.
Active orders are copied into BOOT.md and carried through compaction by the hooks.
""",
        "overrides.md": """# overrides.md

Facts that contradict what a model learned in training. These beat memory, every time.
Each one is `### X-NNN: the correct fact` with `Never:` (the old fact) under it.
Example: a heading `X-NNN: Alberta privacy law is POPA and ATIA` with `Never: cite FOIP` under it.
""",
        "audits.md": """# audits.md

Findings from an independent reviewer, ideally a different model. Each is `### A-NNN: title`
with `Status: OPEN | Severity: high | Mode: FM-3.2` and `Where`, `Evidence`, `Fix` lines.
A finding is closed as FIXED or REFUTED with a `Closed with:` line (E-, D- or a commit). Never deleted.
""",
        "eval.md": """# eval.md

The memory quiz. Questions a fresh agent should answer from BOOT.md alone.
Each is `### G-NNN: the question` with `Answer:` and `Match: exact | contains | any | judge`.
For `any`, separate acceptable answers with ` | `. `judge` means a person or another model scores it.
""",
        "chronicle.md": """# chronicle.md

Append-only, one dated line per event. The story of the project, in order.
""",
        "system-design.md": f"""{u}# system-design.md

## Vision
## Success criteria
## Current position
## Architecture
## Phases
## Constraints
## Session history
| # | Date | Model | Focus | Outcome |
| - | ---- | ----- | ----- | ------- |
""",
        "how-it-works.md": """# how-it-works.md

Plain English, append-only. The one file written for the human.
""",
    }


def default_state(root: Path, session: int = 0, anchor: str | None = None) -> dict:
    return {
        "loop_version": LOOP_VERSION,
        "project": project_name(root),
        "session": session,
        "last_closeout": None,
        "agent": None,
        "git_anchor": anchor,
        "boot_char_budget": BOOT_BUDGET,
        "budgets": {},
        "verify": {},
        "probes": list(DEFAULT_PROBES),
        "profile": None,
        "profiles": json.loads(json.dumps(DEFAULT_PROFILES)),
        "lanes": {},
        "strict": False,
        "require_commit_refs": False,
        "mission_hash": None,
        "boot_review": None,
        "usage": {},
        "freshness": {},
        "task_prints": {},
        "eval_history": [],
    }

# --------------------------------------------------------------------------- setup

def ensure_agents_block(root: Path, want_claude: bool) -> list[str]:
    actions = []
    agents = root / "AGENTS.md"
    text = read(agents)
    if AGENTS_BLOCK_RE.search(text):
        new = AGENTS_BLOCK_RE.sub(lambda _m: AGENTS_BLOCK, text)
        if new != text:
            write(agents, new)
            actions.append("updated the Loop Engineering block in AGENTS.md")
    else:
        sep = "" if not text else ("\n" if text.endswith("\n") else "\n\n")
        write(agents, text + sep + AGENTS_BLOCK + "\n")
        actions.append("added the Loop Engineering block to AGENTS.md" if text else "created AGENTS.md")
    claude = root / "CLAUDE.md"
    ctext = read(claude)
    if claude.exists():
        if "@AGENTS.md" not in ctext and "loop-engineering:start" not in ctext:
            write(claude, "@AGENTS.md\n\n" + ctext)
            actions.append("added an @AGENTS.md import to CLAUDE.md")
    elif want_claude:
        write(claude, "@AGENTS.md\n")
        actions.append("created CLAUDE.md importing AGENTS.md")
    return actions


def ensure_gitignore(root: Path) -> str | None:
    gi = root / ".gitignore"
    text = read(gi)
    if any(line.strip().rstrip("/") == DOCS_DIR.as_posix() for line in text.splitlines()):
        return None
    sep = "" if not text or text.endswith("\n") else "\n"
    write(gi, text + sep + "\n# Loop Engineering context docs (local agent memory)\ndocs/loop/\n")
    return "added docs/loop/ to .gitignore"


def copy_protocol(root: Path) -> str | None:
    src = protocol_source()
    if not src:
        return None
    dst = docs(root) / "PROTOCOL.md"
    if dst.exists() and read(dst) == read(src):
        return None
    shutil.copyfile(src, dst)
    return "installed docs/loop/PROTOCOL.md"


def ensure_dirs(root: Path) -> list[str]:
    made = []
    d = docs(root)
    for sub in ("inbox/open", "inbox/ack", "inbox/resolved", "evidence"):
        p = d / sub
        if not p.exists():
            p.mkdir(parents=True, exist_ok=True)
            write(p / ".gitkeep", "")
            made.append(f"created docs/loop/{sub}/")
    runtime(root)
    return made


def cmd_init(root: Path, args) -> int:
    d = docs(root)
    d.mkdir(parents=True, exist_ok=True)
    state = load_state(root)
    session = session_no(state) or 1
    created = []
    for fname, content in templates(project_name(root), session, today()).items():
        p = d / fname
        if not p.exists():
            write(p, content)
            created.append(fname)
    if not (d / "loop.json").exists():
        save_state(root, default_state(root))
        created.append("loop.json")
    actions = [f"created docs/loop/{f}" for f in created] + ensure_dirs(root)
    pa = copy_protocol(root)
    if pa:
        actions.append(pa)
    actions += ensure_agents_block(root, args.claude)
    if args.local:
        g = ensure_gitignore(root)
        if g:
            actions.append(g)
    compile_boot(root, write_file=True)
    print(BANNER)
    print()
    for a in actions or ["already set up, nothing to change"]:
        ok(a)
    lessons = parse_items(read(user_dir() / "lessons.md"))
    if lessons:
        print(f"\n  {cyan('◆')} You have {len(lessons)} lesson(s) from other projects. See them with {cyan('loop lessons')}.")
    print()
    print(f"  {bold('Next:')} tell your agent {cyan('install loop engineering')}.")
    print(f"  It reads the codebase once and fills every file marked {dim('loop:unfilled')}.")
    return 0

# --------------------------------------------------------------------------- compiling BOOT.md
# The agent writes small items (orders, traps, decisions...). The script builds the
# lists in BOOT.md from those items and keeps BOOT under budget. The agent never has to
# rewrite the whole file, which is how memory rots (ACE's "context collapse").

AUTO_RE = r"(<!-- loop:auto:{name} -->)(.*?)(<!-- /loop:auto:{name} -->)"


def usage_score(state: dict, id_: str) -> float:
    u = state.get("usage", {}).get(id_, {})
    helpful, harmful = int(u.get("h", 0)), int(u.get("x", 0))
    recent = 1 if u.get("last") and session_no(state) - int(u["last"]) <= 3 else 0
    return helpful - 2 * harmful + recent


def ranked(state: dict, items: list[dict]) -> list[dict]:
    return sorted(items, key=lambda it: (-usage_score(state, it["id"]), [-x for x in id_sort_key(it["id"])[1]]))


def open_notes(root: Path) -> list[tuple[str, str]]:
    out = []
    for p in sorted((docs(root) / "inbox" / "open").glob("N-*.md")):
        title = read(p).splitlines()[0] if read(p) else p.stem
        title = re.sub(r"^#\s*N-\d+:\s*", "", title).strip()
        out.append((p.stem, title))
    return out


def open_audits(root: Path) -> list[dict]:
    return [a for a in items_of(root, "A") if "OPEN" in status_of(a)]


def latest_evidence(root: Path) -> dict | None:
    files = sorted((docs(root) / "evidence").glob("E-*.md"), key=lambda p: id_sort_key(p.stem))
    if not files:
        return None
    p = files[-1]
    text = read(p)
    m = re.search(r"Result:\s*(PASS|FAIL)", text)
    dm = re.search(r"Date:\s*([^|\n]+)", text)
    return {"id": p.stem, "result": m.group(1) if m else "?", "date": (dm.group(1).strip() if dm else "")}


def auto_blocks(root: Path, state: dict, k: int = 6) -> dict[str, str]:
    every = all_items(root)
    by = lambda prefix: [it for it in every.values() if it["prefix"] == prefix]
    blocks: dict[str, str] = {}

    xs = [x for x in by("X") if is_active(x)]
    blocks["overrides"] = "\n".join(
        f"- {x['id']}: {x['title']}" + (f" (never: {x['fields']['never']})" if x["fields"].get("never") else "")
        for x in sorted(xs, key=lambda i: id_sort_key(i["id"]))) or "None yet."

    os_ = [o for o in by("O") if is_active(o)]
    blocks["orders"] = "\n".join(f"- {o['id']}: {o['title']}" for o in sorted(os_, key=lambda i: id_sort_key(i["id"]))) or "None yet."

    qs = [q for q in by("Q") if is_active(q) or "OPEN" in status_of(q)]
    def blocks_count(q: dict) -> int:
        return len(REF_RE.findall(q["fields"].get("blocks", "")))
    qs.sort(key=lambda q: (-blocks_count(q), id_sort_key(q["id"])))
    lines = []
    for q in qs[:5]:
        b = q["fields"].get("blocks", "")
        tail = f" (blocks {b})" if b and REF_RE.search(b) else ""
        lines.append(f"- {q['id']}: {q['title']}{tail}")
    if len(qs) > 5:
        lines.append(f"- ...and {len(qs) - 5} more in progress.md")
    blocks["ask"] = "\n".join(lines) or "Nothing is waiting on you."

    traps = ranked(state, [t for t in by("TRAP") if is_active(t)])
    lines = [f"- {t['id']}: {t['title']}" for t in traps[:k]]
    if len(traps) > k:
        lines.append(f"- ...{len(traps) - k} more in traps.md")
    blocks["traps"] = "\n".join(lines) or "None recorded yet."

    ds = ranked(state, [x for x in by("D") if is_active(x)])
    lines = [f"- {x['id']}: {x['title']}" for x in ds[:k]]
    if len(ds) > k:
        lines.append(f"- ...{len(ds) - k} more in decisions.md")
    blocks["decisions"] = "\n".join(lines) or "None recorded yet."

    notes = open_notes(root)
    audits = open_audits(root)
    lines = []
    if notes:
        lines.append(f"- {len(notes)} open note(s): " + "; ".join(f"{i} {t}" for i, t in notes[:3]))
    serious = [a for a in audits if a["fields"].get("severity", "").lower() in ("critical", "high")]
    if audits:
        lines.append(f"- {len(audits)} open audit finding(s), {len(serious)} critical or high: "
                     + "; ".join(f"{a['id']} {a['title']}" for a in (serious or audits)[:3]))
    ev = latest_evidence(root)
    if ev:
        lines.append(f"- Last proof: {ev['id']} {ev['result']} ({ev['date']})")
    blocks["inbox"] = "\n".join(lines) or "Inbox empty. No open audit findings. No proof recorded yet."

    tasks = load_tasks(root).get("tasks", [])
    if tasks:
        order = {"doing": 0, "blocked": 1, "todo": 2, "done": 3}
        lines = []
        for t in sorted(tasks, key=lambda t: (order.get(t.get("status", "todo"), 9), id_sort_key(t["id"]))):
            if t.get("status") == "done":
                continue
            lines.append(f"- {t['id']} [{t.get('status', 'todo')}]: {t['title']}. Done when: {t.get('done_when', '?')}")
        blocks["tasks"] = "\n".join(lines) or "Every task in tasks.json is done."
    return blocks


def apply_blocks(text: str, blocks: dict[str, str]) -> str:
    for name, body in blocks.items():
        pat = re.compile(AUTO_RE.format(name=re.escape(name)), re.DOTALL)
        text = pat.sub(lambda m, b=body: f"{m.group(1)}\n{b}\n{m.group(3)}", text)
    return text


def compile_boot(root: Path, write_file: bool = False, state: dict | None = None) -> tuple[str, bool, int]:
    """Returns (compiled BOOT text, whether it differs from disk, budget)."""
    boot_p = docs(root) / "BOOT.md"
    state = state if state is not None else load_state(root)
    budget = int(state.get("boot_char_budget", BOOT_BUDGET) or BOOT_BUDGET)
    original = read(boot_p)
    if not original:
        return "", False, budget
    text = original
    # Shrink the ranked lists until BOOT fits. Orders and overrides are never trimmed.
    for k in (6, 5, 4, 3, 2):
        text = apply_blocks(original, auto_blocks(root, state, k))
        if len(text) <= budget:
            break
    changed = text != original
    if write_file and changed:
        write(boot_p, text)
    if write_file:
        ns = docs(root) / "next-steps.md"
        nt = read(ns)
        if "loop:auto:tasks" in nt:
            new_nt = apply_blocks(nt, {"tasks": auto_blocks(root, state).get("tasks", "No tasks.json yet.")})
            if new_nt != nt:
                write(ns, new_nt)
    return text, changed, budget


def cmd_compile(root: Path, args) -> int:
    if not (docs(root) / "BOOT.md").exists():
        fail("No docs/loop/BOOT.md here. Run `loop init` first.")
        return 1
    text, changed, budget = compile_boot(root, write_file=True)
    msg = f"BOOT.md rebuilt, {len(text):,} / {budget:,} chars" if changed else f"BOOT.md already up to date, {len(text):,} / {budget:,} chars"
    (ok if len(text) <= budget else warn)(msg)
    if len(text) > budget:
        warn("Still over budget after trimming the lists. Shorten the hand-written sections.")
        return 1
    return 0

# --------------------------------------------------------------------------- profiles

def apply_profile(root: Path, text: str, state: dict, name: str | None) -> str:
    if not name:
        return text
    prof = (state.get("profiles") or {}).get(name)
    if not prof:
        return text + f"\n\n(Profile '{name}' isn't defined in loop.json, so nothing was changed.)"
    for heading in prof.get("drop", []):
        if heading.strip().lower() == "mission":
            continue  # the mission always stays
        body = section(text, heading)
        if body is not None:
            pat = re.compile(r"^##[ \t]+" + re.escape(heading) + r"(?=[ \t(]|$)[^\n]*\n?", re.MULTILINE | re.IGNORECASE)
            m = pat.search(text)
            text = text[: m.start()] + text[m.end() + len(body):]
    extras = []
    for ref in prof.get("extra", []):
        fname, _, heading = ref.partition("#")
        src = read(docs(root) / fname)
        body = meaningful(section(src, heading)) if heading else meaningful(src)
        if body:
            extras.append(f"## From {fname}{' > ' + heading if heading else ''}\n{body[:2500]}")
    if extras:
        text = text.rstrip() + f"\n\n<!-- profile: {name} -->\n" + "\n\n".join(extras) + "\n"
    return text

# --------------------------------------------------------------------------- probes and trust
# Probes are short commands whose output joins the boot packet (branch, test status...).
# A cloned repo could put anything in loop.json, so hooks only run probes you've trusted.

def probes_signature(state: dict) -> str:
    return sha(json.dumps(state.get("probes", []), sort_keys=True))


def trusted(root: Path, state: dict) -> bool:
    probes = state.get("probes") or []
    if not probes:
        return True
    if probes == DEFAULT_PROBES:
        return True
    try:
        data = json.loads(read(user_dir() / "trusted.json") or "{}")
    except json.JSONDecodeError:
        return False
    return data.get(str(root.resolve())) == probes_signature(state)


def cmd_trust(root: Path, args) -> int:
    state = load_state(root)
    probes = state.get("probes") or []
    if not probes:
        ok("This project has no probes, so there's nothing to trust.")
        return 0
    print(f"\n  {bold('These commands will run at the start of every session:')}")
    for p in probes:
        print(f"    {cyan(p.get('name', '?'))}: {p.get('cmd', '')}")
    f = user_dir() / "trusted.json"
    try:
        data = json.loads(read(f) or "{}")
    except json.JSONDecodeError:
        data = {}
    data[str(root.resolve())] = probes_signature(state)
    write(f, json.dumps(data, indent=2) + "\n")
    print()
    ok(f"Trusted. If loop.json's probes change, you'll be asked again. ({f})")
    return 0


def run_probes(root: Path, state: dict, budget_s: float = 8.0) -> str:
    probes = state.get("probes") or []
    if not probes:
        return ""
    if not trusted(root, state):
        return "Live probes: skipped, because loop.json's probes changed and nobody has run `loop trust` yet."
    lines = ["Live probes:"]
    start = time.time()
    for p in probes:
        left = budget_s - (time.time() - start)
        if left <= 0.5:
            lines.append(f"  {p.get('name')}: skipped (out of time)")
            continue
        try:
            r = subprocess.run(p.get("cmd", ""), shell=True, cwd=root, capture_output=True, text=True,
                               timeout=min(5.0, left))
            out = scrub((r.stdout or r.stderr).strip().replace("\n", " "))[:240]
            mark = "" if r.returncode == 0 else f" (exit {r.returncode})"
            lines.append(f"  {p.get('name')}: {out or '(no output)'}{mark}")
        except subprocess.TimeoutExpired:
            lines.append(f"  {p.get('name')}: timed out")
        except OSError as e:
            lines.append(f"  {p.get('name')}: couldn't run ({e})")
    return "\n".join(lines)

# --------------------------------------------------------------------------- boot

def boot_packet(root: Path, state: dict, profile: str | None, probes: bool, source: str = "manual") -> str:
    text, _changed, _budget = compile_boot(root, state=state)
    # Markers and notes-to-self are for the files, not for the model. Drop them to save tokens.
    text = re.sub(r"[ \t]*<!--.*?-->[ \t]*\n?", "", text, flags=re.DOTALL).strip()
    text = apply_profile(root, text, state, profile)
    parts = [text, "---", drift_text(drift(root, state.get("git_anchor")), max_commits=8)]
    if source == "compact":
        lost = last_lost_orders(root)
        if lost:
            parts.insert(0, "Heads up: the last compaction summary dropped these, and they're restored here: "
                         + ", ".join(lost) + ". Follow them.")
    if probes:
        pr = run_probes(root, state)
        if pr:
            parts.append(pr)
    return "\n\n".join(p for p in parts if p)


def cmd_boot(root: Path, args) -> int:
    if not (docs(root) / "BOOT.md").exists():
        fail("No docs/loop/BOOT.md found. Run `loop init`, then tell your agent to install.")
        return 1
    state = load_state(root)
    print(boot_packet(root, state, args.profile or state.get("profile"), probes=not args.no_probes))
    return 0

# --------------------------------------------------------------------------- checks

PATH_TOKEN = re.compile(r"`([A-Za-z0-9_.\-/]+/[A-Za-z0-9_.\-/]*|[A-Za-z0-9_\-/]+\.[A-Za-z][A-Za-z0-9]{0,5})(?::[\w.\-]+)?`")


def stale_map_paths(root: Path, d: Path) -> list[str]:
    text = read(d / "codebase-map.md")
    missing = []
    for m in PATH_TOKEN.finditer(text):
        token = m.group(1).rstrip("/")
        if not token or "*" in token or token.startswith(("http", "-")):
            continue
        if token.startswith("/") or ".." in token:
            continue
        if not (root / token).exists() and token not in missing:
            missing.append(token)
    return missing


def near_duplicates(items: list[dict], threshold: float = 0.85) -> list[tuple[str, str]]:
    pairs = []
    norm = [(it["id"], re.sub(r"[^a-z0-9 ]", "", it["title"].lower()).strip()) for it in items if is_active(it)]
    for i in range(len(norm)):
        for j in range(i + 1, len(norm)):
            a, b = norm[i][1], norm[j][1]
            if a and b and difflib.SequenceMatcher(None, a, b).ratio() >= threshold:
                pairs.append((norm[i][0], norm[j][0]))
    return pairs


def mission_text(root: Path) -> str:
    return meaningful(section(read(docs(root) / "BOOT.md"), "Mission"))


def budgets(state: dict) -> dict[str, int]:
    out = {f: b for f, _t, b in FILES}
    out["BOOT.md"] = int(state.get("boot_char_budget", BOOT_BUDGET) or BOOT_BUDGET)
    out.update({k: int(v) for k, v in (state.get("budgets") or {}).items()})
    return out


def run_checks(root: Path) -> tuple[list[str], list[str], dict]:
    d = docs(root)
    errors: list[str] = []
    warnings: list[str] = []
    info: dict = {}
    if not d.exists():
        errors.append("docs/loop/ doesn't exist (run `loop init`)")
        return errors, warnings, info

    state = load_state(root)
    v5 = is_v5(state)
    if state.get("_invalid"):
        errors.append("loop.json isn't valid JSON")
    elif not state:
        errors.append("docs/loop/loop.json is missing")

    # Files and budgets. Caps written as instructions get ignored (Velocity paper 30), so check them here.
    limits = budgets(state)
    for fname, tier, _b in FILES:
        p = d / fname
        if not p.exists():
            if v5 or fname in V4_FILES:
                errors.append(f"docs/loop/{fname} is missing")
            continue
        text = read(p)
        if UNFILLED in text:
            warnings.append(f"{fname} is still a blank scaffold (marked loop:unfilled)")
        size, cap = len(text), limits.get(fname, 0)
        if fname == "BOOT.md":
            info["boot_len"], info["budget"] = size, cap
        if cap and size > cap:
            errors.append(f"{fname} is {size:,} chars, over its {cap:,} budget. Distill it and link IDs instead of copying")
        elif cap and size > 0.85 * cap and tier == "hot":
            warnings.append(f"{fname} is at {size / cap:.0%} of its budget")
        elif not cap and size > COLD_SOFT_LIMIT:
            warnings.append(f"{fname} is {size:,} chars. It's pulled by ID so that's allowed, but consider archiving old entries")
    if not (d / "PROTOCOL.md").exists():
        warnings.append("docs/loop/PROTOCOL.md is missing, so agents without the skill can't find the rules")

    boot = read(d / "BOOT.md")
    if v5 and boot:
        # The wake contract: seven answers a fresh agent needs every time.
        for name in WAKE_SECTIONS:
            body = section(boot, name)
            if body is None:
                errors.append(f"BOOT.md has no '## {name}' section (part of the wake contract)")
            elif not meaningful(body) and UNFILLED not in boot:
                warnings.append(f"BOOT.md's '{name}' section is empty")
        mission = mission_text(root)
        if not mission:
            if UNFILLED not in boot:
                warnings.append("The Mission is empty. The operator writes it, in one or two lines")
        elif not state.get("mission_hash"):
            warnings.append("The operator hasn't approved the Mission yet (`loop stamp --mission-approved`)")
        elif state.get("mission_hash") != sha(mission):
            warnings.append("The Mission changed since the operator approved it. Only the operator edits it")
        compiled, changed, _ = compile_boot(root, state=state)
        if changed:
            warnings.append("BOOT.md's automatic sections are out of date (run `loop compile`)")
        active_orders = [o for o in items_of(root, "O") if is_active(o)]
        size = sum(len(o["title"]) + 10 for o in active_orders)
        if size > 2500:
            warnings.append(f"Active standing orders total {size:,} chars. Keep them short; retire old ones")

    # IDs: defined once, in the right file, and every reference resolves.
    defs, refs = collect_ids(d)
    disk = file_ids(root)
    info["ids"] = len(defs) + len(disk)
    for key, files in sorted(defs.items()):
        if len(files) > 1:
            errors.append(f"{key} is defined {len(files)} times ({', '.join(files)})")
        prefix = key.split("-")[0]
        home = ID_HOME[prefix][0]
        if files and files[0] not in (home, "tasks.json"):
            warnings.append(f"{key} is defined in {files[0]}, expected {home}")
    for key, files in sorted(refs.items()):
        prefix = key.split("-")[0]
        if prefix == "L":
            continue  # lessons live outside the project
        if prefix in ("N", "E"):
            if key not in disk:
                errors.append(f"{key} is mentioned in {', '.join(sorted(files))} but there's no such file")
            continue
        if key not in defs:
            errors.append(f"{key} is mentioned in {', '.join(sorted(files))} but never defined")

    items = all_items(root)
    # The lesson ladder: a fixed trap has to say what stops it coming back (paper 30, "the fix lived in a session").
    for t in (i for i in items.values() if i["prefix"] == "TRAP"):
        if "FIXED" in status_of(t) and not t["fields"].get("prevented by", "").strip():
            # Before migrating, this is advice. After, it's a rule.
            (errors if v5 else warnings).append(f"{t['id']} is FIXED but has no 'Prevented by:' line, so it can come back")
    # Audit findings get closed with evidence, not with a shrug.
    for a in (i for i in items.values() if i["prefix"] == "A"):
        st = status_of(a)
        closed = a["fields"].get("closed with", "")
        if ("REFUTED" in st or "FIXED" in st) and not REF_RE.search(closed) \
                and not re.search(r"\b[0-9a-f]{7,40}\b", closed):
            errors.append(f"{a['id']} is {st.split()[0]} without evidence (an E-, D- or commit reference)")
    serious = [a for a in open_audits(root) if a["fields"].get("severity", "").lower() in ("critical", "high")]
    if serious:
        warnings.append(f"{len(serious)} critical or high audit finding(s) still open: {', '.join(a['id'] for a in serious[:5])}")
    for a_id, b_id in near_duplicates([i for i in items.values() if i["prefix"] in ("D", "TRAP", "O", "X")]):
        warnings.append(f"{a_id} and {b_id} look like duplicates. Merge them or retire one")

    # Provenance: anything marked verified should point at evidence or a command.
    verified = section(read(d / "progress.md"), "Verified this session")
    if verified:
        bare = [l for l in verified.splitlines() if l.strip().startswith(("-", "*"))
                and not REF_RE.search(l) and "`" not in l]
        if bare:
            warnings.append(f"{len(bare)} line(s) under 'Verified this session' cite no evidence (E-###) or command")

    # tasks.json: titles and done-when conditions only change through `loop task`.
    tasks = load_tasks(root)
    if tasks.get("_invalid"):
        errors.append("tasks.json isn't valid JSON")
    prints = state.get("task_prints") or {}
    for t in tasks.get("tasks", []):
        tid = t.get("id", "?")
        if tid in prints and prints[tid] != task_print(t):
            errors.append(f"{tid}'s title or 'done when' was edited by hand. Only its status may change")
        if t.get("status") == "done":
            ev = t.get("evidence")
            if not ev:
                errors.append(f"{tid} is done but cites no evidence")
            elif ev not in disk:
                errors.append(f"{tid} cites {ev}, which doesn't exist")

    # Memory quiz trend: catch rot early.
    hist = state.get("eval_history") or []
    if len(hist) >= 2:
        pct = lambda h: (h["score"] / h["max"]) if h.get("max") else 0
        best = max(pct(h) for h in hist)
        if pct(hist[-1]) < best - 0.15:
            warnings.append(f"Memory quiz score dropped to {hist[-1]['score']:g}/{hist[-1]['max']} (best was {best:.0%}). Memory may be rotting")

    # Freshness: warm files that haven't moved while the code kept changing.
    for fname, f in (state.get("freshness") or {}).items():
        if fname in WARM and int(f.get("unchanged_sessions", 0)) >= 3:
            warnings.append(f"{fname} hasn't changed in {f['unchanged_sessions']} sessions while the code did. It's probably stale")

    # Commit trailers: IDs in 'Loop-Refs:' must exist.
    anchor = state.get("git_anchor")
    for h, ids in commit_trailer_refs(root, anchor):
        for i in ids:
            if i.split("-")[0] not in ("N", "E", "L") and i not in defs:
                errors.append(f"commit {h} has Loop-Refs: {i}, which isn't defined")
        if not ids and state.get("require_commit_refs"):
            warnings.append(f"commit {h} has no Loop-Refs: trailer")

    # Secrets never go into memory.
    for p in sorted(d.rglob("*")):
        if not p.is_file() or p.name == "PROTOCOL.md" or RUNTIME in p.parts:
            continue
        for lineno, line in enumerate(read(p).splitlines(), 1):
            for label, pat in SECRET_PATTERNS:
                if pat.search(line):
                    errors.append(f"possible {label} in {p.relative_to(d).as_posix()}:{lineno}")

    missing = stale_map_paths(root, d)
    if missing:
        shown = ", ".join(missing[:8]) + (" ..." if len(missing) > 8 else "")
        warnings.append(f"codebase-map.md mentions {len(missing)} path(s) that don't exist: {shown}")
    if anchor and run_git(root, "rev-parse", "--git-dir") is not None:
        if run_git(root, "cat-file", "-e", f"{anchor}^{{commit}}") is None:
            warnings.append(f"git_anchor {anchor} isn't in this repository")
    if not v5 and state and not state.get("_invalid"):
        warnings.append("This is a v4 install. Run `loop migrate` to get standing orders, evidence and the memory quiz")
    return errors, warnings, info


def cmd_check(root: Path, args) -> int:
    errors, warnings, _info = run_checks(root)
    print(f"\n  {cyan('◆')} {bold('loop check')}  {dim(str(docs(root)))}\n")
    for e in errors:
        print(f"    {red('✖')} {e}")
    for w in warnings:
        print(f"    {yellow('▲')} {w}")
    if not errors and not warnings:
        print(f"    {green('✔')} all checks passed")
    print()
    summary = f"{len(errors)} error(s), {len(warnings)} warning(s)"
    print(f"  {red(summary) if errors else (yellow(summary) if warnings else green(summary))}\n")
    if errors or (args.strict and warnings):
        return 1
    return 0

# --------------------------------------------------------------------------- IDs and small additions

def next_id(root: Path, prefix: str) -> str:
    raw = prefix.strip().upper()
    if re.fullmatch(r"T-\d+(?:\.\d+)*", raw):
        # A child of an existing task: T-012 -> T-012.1, T-012.2, ...
        defs, refs = collect_ids(docs(root))
        kids = [k for k in list(defs) + list(refs) if k.startswith(raw + ".") and k.count(".") == raw.count(".") + 1]
        n = max((int(k.rsplit(".", 1)[1]) for k in kids), default=0) + 1
        return f"{raw}.{n}"
    if raw in FILE_IDS:
        if raw == "L":
            nums = [int(m.group(1)) for m in re.finditer(r"^###\s+L-(\d+)", read(user_dir() / "lessons.md"), re.MULTILINE)]
        else:
            nums = [int(k.split("-")[1]) for k in file_ids(root) if k.startswith(raw + "-")]
        return f"{raw}-{str(max(nums, default=0) + 1).zfill(FILE_IDS[raw])}"
    if raw not in ID_HOME:
        raise SystemExit(f"unknown prefix {raw}; use one of {', '.join(list(ID_HOME) + list(FILE_IDS))}")
    defs, refs = collect_ids(docs(root))
    nums = [int(k.split("-")[1].split(".")[0]) for k in list(defs) + list(refs) if k.split("-")[0] == raw]
    return f"{raw}-{str(max(nums, default=0) + 1).zfill(ID_HOME[raw][1])}"


def insert_into_section(text: str, heading: str, block: str) -> str:
    """Put a block at the end of '## heading', creating the section if it's missing."""
    pat = re.compile(r"^##[ \t]+" + re.escape(heading) + r"(?=[ \t(]|$)[^\n]*\n?", re.MULTILINE | re.IGNORECASE)
    m = pat.search(text)
    if not m:
        return text.rstrip() + f"\n\n## {heading}\n\n{block}\n"
    rest = text[m.end():]
    nxt = re.search(r"^##[ \t]", rest, re.MULTILINE)
    cut = m.end() + (nxt.start() if nxt else len(rest))
    before = text[:cut].rstrip()
    after = text[cut:]
    return before + "\n\n" + block.rstrip() + "\n\n" + after.lstrip("\n")


# Where `loop add` puts each kind of item. None means "append to the end of the file".
ADD_SECTION = {"Q": "Open questions", "T": "Queue", "F": "Core flows"}


def touch_usage(state: dict, id_: str) -> None:
    u = state.setdefault("usage", {}).setdefault(id_, {})
    u.setdefault("born", session_no(state))


def cmd_add(root: Path, args) -> int:
    d = docs(root)
    if not d.exists():
        fail("docs/loop/ isn't set up here. Run `loop init` first.")
        return 1
    prefix = args.prefix.upper()
    if prefix not in ID_HOME:
        fail(f"`loop add` takes one of {', '.join(ID_HOME)}")
        return 1
    if args.parent and prefix != "T":
        fail("--parent only works for tasks (T)")
        return 1
    state = load_state(root)
    new = next_id(root, args.parent) if args.parent else next_id(root, prefix)
    s = session_no(state) or 1
    head = {
        "D": f"Date: {today()} | Session: {s} | Status: ACTIVE",
        "TRAP": f"Status: ACTIVE | Found: session {s}",
        "O": f"Status: ACTIVE | Since: session {s}",
        "X": f"Status: ACTIVE | Since: session {s}",
        "Q": f"Status: OPEN | Raised: session {s}",
        "T": f"Status: READY | Since: session {s}",
        "A": f"Status: OPEN | Raised: session {s}",
        "G": "",
        "F": "",
    }[prefix]
    lines = [f"### {new}: {args.title.strip()}"]
    if head:
        lines.append(head)
    for kv in args.field or []:
        k, _, v = kv.partition("=")
        if k and v:
            lines.append(f"{k.strip()}: {v.strip()}")
    if args.body:
        lines += ["", args.body.strip()]
    block = "\n".join(lines)
    fname = ID_HOME[prefix][0]
    p = d / fname
    text = read(p) or f"# {fname}\n"
    if prefix in ADD_SECTION:
        text = insert_into_section(text, ADD_SECTION[prefix], block)
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    write(p, text)
    touch_usage(state, new)
    save_state(root, state)
    compile_boot(root, write_file=True)
    if args.quiet:
        print(new)
    else:
        ok(f"added {new} to {fname}")
    return 0


def cmd_retire(root: Path, args) -> int:
    id_ = args.id.upper()
    it = all_items(root).get(id_)
    if not it:
        fail(f"{id_} isn't defined anywhere in docs/loop/")
        return 1
    state = load_state(root)
    s = session_no(state)
    if args.status:
        new_status = args.status
    elif args.by:
        new_status = f"SUPERSEDED BY {args.by.upper()} (session {s})"
    elif it["prefix"] == "TRAP":
        new_status = f"FIXED in session {s}"
    elif it["prefix"] == "Q":
        new_status = f"ANSWERED in session {s}"
    else:
        new_status = f"RETIRED in session {s}"
    if args.reason:
        new_status += f": {args.reason}"
    p = docs(root) / it["file"]
    lines = read(p).splitlines()
    body = range(it["start"] + 1, it["end"])
    done = False
    for i in body:
        if re.search(r"(?i)\bstatus:\s*", lines[i]):
            lines[i] = re.sub(r"(?i)(status:\s*)([^|]*)", lambda m: m.group(1) + new_status + " ", lines[i], count=1).rstrip()
            done = True
            break
    if not done:
        lines.insert(it["start"] + 1, f"Status: {new_status}")
    if args.prevented_by:
        at = it["start"] + 2 if not done else it["end"]
        lines.insert(min(at, len(lines)), f"Prevented by: {args.prevented_by}")
    write(p, "\n".join(lines) + "\n")
    compile_boot(root, write_file=True)
    ok(f"{id_} is now {new_status}")
    if it["prefix"] == "TRAP" and "FIXED" in new_status.upper() and not args.prevented_by \
            and not it["fields"].get("prevented by"):
        warn("A fixed trap needs a 'Prevented by:' line (an order, test, hook or check), or `loop check` will flag it.")
    return 0


def cmd_used(root: Path, args) -> int:
    state = load_state(root)
    known = all_items(root)
    s = session_no(state)
    marks = []
    for raw in args.ids:
        raw = raw.strip().upper()
        sign = raw[-1] if raw[-1:] in "+-" else ""
        id_ = raw.rstrip("+-")
        if id_ not in known:
            warn(f"{id_} isn't defined, skipped")
            continue
        u = state.setdefault("usage", {}).setdefault(id_, {"born": s})
        u["seen"] = int(u.get("seen", 0)) + 1
        u["last"] = s
        if sign == "+":
            u["h"] = int(u.get("h", 0)) + 1
        elif sign == "-":
            u["x"] = int(u.get("x", 0)) + 1
        marks.append(id_ + sign)
    save_state(root, state)
    compile_boot(root, write_file=True)
    ok("recorded: " + (", ".join(marks) if marks else "nothing"))
    return 0


def prune_candidates(root: Path, state: dict, idle: int = 10) -> list[tuple[str, str]]:
    s = session_no(state)
    out = []
    for it in all_items(root).values():
        if it["prefix"] not in ("D", "TRAP", "O", "X") or not is_active(it):
            continue
        u = (state.get("usage") or {}).get(it["id"], {})
        h, x = int(u.get("h", 0)), int(u.get("x", 0))
        if x and x >= h:
            out.append((it["id"], f"marked harmful {x} time(s), helpful {h}"))
            continue
        born = u.get("born")
        last = u.get("last")
        if born is not None and not last and s - int(born) >= idle:
            out.append((it["id"], f"never used in {s - int(born)} sessions"))
        elif last and s - int(last) >= idle * 2:
            out.append((it["id"], f"last used {s - int(last)} sessions ago"))
    return sorted(out, key=lambda t: id_sort_key(t[0]))


def cmd_prune(root: Path, args) -> int:
    state = load_state(root)
    cands = prune_candidates(root, state, args.idle)
    if not cands:
        ok("Nothing to prune. Every active item is either useful or too new to judge.")
        return 0
    print(f"\n  {bold('These might have stopped earning their place:')}\n")
    for id_, why in cands:
        it = all_items(root)[id_]
        print(f"    {cyan(id_)} {it['title'][:70]}  {dim(why)}")
    print(f"\n  Nothing was changed. Ask the operator, then {cyan('loop retire ID')} the ones they agree with.\n")
    return 0

# --------------------------------------------------------------------------- stamp

def task_print(t: dict) -> str:
    return sha(f"{t.get('title', '')}\n{t.get('done_when', '')}")


def cmd_stamp(root: Path, args) -> int:
    if not docs(root).exists():
        fail("docs/loop/ not found; run `loop init` first")
        return 1
    state = load_state(root)
    if state.get("_invalid"):
        fail("loop.json isn't valid JSON; fix it before stamping")
        return 1
    if args.mission_approved:
        m = mission_text(root)
        if not m:
            fail("The Mission section is empty, so there's nothing to approve yet")
            return 1
        state["mission_hash"] = sha(m)
        save_state(root, state)
        ok("Mission approved by the operator")
        if not args.close:
            return 0
    if args.reviewed:
        state["boot_review"] = {"session": session_no(state), "hash": sha(read(docs(root) / "BOOT.md")), "at": now_iso()}
        save_state(root, state)
        ok("Recorded that the operator reviewed BOOT.md")
        if not args.close:
            return 0
    for k, v in default_state(root).items():
        state.setdefault(k, v)
    prev_anchor = state.get("git_anchor")
    code_moved = bool(drift(root, prev_anchor)["commits"]) or drift(root, prev_anchor)["dirty"] > 0
    state["session"] = args.session if args.session is not None else session_no(state) + 1
    state["last_closeout"] = now_iso()
    if args.agent:
        state["agent"] = args.agent
    head = run_git(root, "rev-parse", "--short", "HEAD")
    if head:
        state["git_anchor"] = head
    # Freshness: count sessions where the code moved but a warm file didn't.
    fresh = state.setdefault("freshness", {})
    for fname in WARM:
        h = sha(read(docs(root) / fname))
        if fname not in fresh:
            fresh[fname] = {"hash": h, "unchanged_sessions": 0}
            continue
        f = fresh[fname]
        if f.get("hash") == h and code_moved:
            f["unchanged_sessions"] = int(f.get("unchanged_sessions", 0)) + 1
        elif f.get("hash") != h:
            f["unchanged_sessions"] = 0
        f["hash"] = h
    for id_ in all_items(root):
        state.setdefault("usage", {}).setdefault(id_, {"born": state["session"]})
    save_state(root, state)
    chron = docs(root) / "chronicle.md"
    if chron.exists():
        write(chron, read(chron).rstrip() + f"\n- {datetime.now():%Y-%m-%d %H:%M} · s{state['session']} · "
              f"Session closed{(' by ' + args.agent) if args.agent else ''}{(', anchor ' + head) if head else ''}.\n")
    compile_boot(root, write_file=True)
    log_event(root, "stamp", session=state["session"])
    ok(f"stamped session {state['session']}" + (f", anchor {head}" if head else ", no git anchor (not a git repo)"))
    return 0

# --------------------------------------------------------------------------- where / next / status

def ago(dt: datetime | None) -> str:
    if not dt:
        return "never"
    secs = (datetime.now().astimezone() - dt).total_seconds()
    if secs < 3600:
        return f"{int(secs // 60)} min ago"
    if secs < 86400:
        return f"{int(secs // 3600)} h ago"
    return f"{int(secs // 86400)} day(s) ago"


def brief(root: Path) -> str:
    d = docs(root)
    state = load_state(root)
    boot = read(d / "BOOT.md")
    dr = drift(root, state.get("git_anchor"))
    errors, warnings, _ = run_checks(root)
    qs = [q for q in items_of(root, "Q") if is_active(q) or "OPEN" in status_of(q)]
    notes = open_notes(root)
    audits = open_audits(root)
    ev = latest_evidence(root)
    hist = state.get("eval_history") or []
    who = f" by {state['agent']}" if state.get("agent") else ""
    lines = [
        f"Project {state.get('project', project_name(root))}, session {session_no(state)} "
        f"(last closed {ago(parse_time(state.get('last_closeout')))}{who}).",
        f"Mission: {first_line(section(boot, 'Mission')) or 'not written yet'}",
        f"Now: {first_line(section(boot, 'Now')) or first_line(section(boot, 'Status')) or 'not recorded'}",
        f"Next: {first_line(section(boot, 'START HERE')) or 'nothing set'}",
        f"Blocked: {first_line(section(boot, 'Blocked by')) or 'nothing recorded'}",
        "Waiting on you: " + (", ".join(q["id"] for q in qs[:5]) if qs else "nothing"),
        f"Inbox: {len(notes)} open note(s). Audits: {len(audits)} open finding(s).",
    ]
    if dr["git"]:
        lines.append(f"Code since last close: {len(dr['commits'])} commit(s), {dr['dirty']} uncommitted file(s).")
    lines.append(f"Last proof: {ev['id']} {ev['result']} ({ev['date']})" if ev else "Last proof: none yet (run `loop verify`).")
    if hist:
        best = max(h["score"] for h in hist)
        lines.append(f"Memory quiz: {hist[-1]['score']:g}/{hist[-1]['max']} last time (best {best:g}).")
    lines.append("Health: " + ("OK" if not errors else f"{len(errors)} problem(s)") +
                 (f", {len(warnings)} warning(s)" if warnings else "") + " (details: `loop check`).")
    return "\n".join(lines)


def cmd_where(root: Path, args) -> int:
    if not docs(root).exists():
        print("Loop Engineering isn't set up in this project yet. Run `loop init`.")
        return 0
    print(brief(root))
    return 0


def whats_next(root: Path) -> str:
    d = docs(root)
    ns = read(d / "next-steps.md")
    out = []
    start = meaningful(section(ns, "START HERE")) or meaningful(section(read(d / "BOOT.md"), "START HERE"))
    out.append("START HERE\n" + (start or "Nothing set yet."))
    tasks = load_tasks(root).get("tasks", [])
    pending = [t for t in tasks if t.get("status") != "done"]
    if pending:
        out.append("From tasks.json\n" + "\n".join(f"- {t['id']} [{t.get('status', 'todo')}] {t['title']}" for t in pending[:5]))
    else:
        queue = [it for it in parse_items(section(ns, "Queue") or "") if it["prefix"] == "T" and is_active(it)]
        if queue:
            out.append("Then\n" + "\n".join(f"- {t['id']}: {t['title']} ({status_of(t).title()})" for t in queue[:5]))
    qs = [q for q in items_of(root, "Q") if is_active(q) or "OPEN" in status_of(q)]
    if qs:
        out.append("Waiting on the operator\n" + "\n".join(f"- {q['id']}: {q['title']}" for q in qs[:3]))
    return "\n\n".join(out)


def cmd_next(root: Path, args) -> int:
    if args.prefix:
        print(next_id(root, args.prefix))
        return 0
    print(whats_next(root))
    return 0


def cmd_status(root: Path, args) -> int:
    d = docs(root)
    print(BANNER)
    print()
    if not d.exists():
        print(f"  {dim('Not set up here.')} Run {cyan('loop init')}, then tell your agent {cyan('install loop engineering')}.")
        return 0
    if (d / "prompt.md").exists() and not (d / "BOOT.md").exists():
        print(f"  {yellow('▲')} v3 install found (prompt.md, no BOOT.md). Run {cyan('loop migrate')}.\n")
    state = load_state(root)
    dr = drift(root, state.get("git_anchor"))
    errors, warnings, info = run_checks(root)
    if not dr["git"]:
        drift_val = dim("not a git repo")
    elif not dr["anchor"]:
        drift_val = yellow("no anchor yet")
    elif dr["anchor_missing"]:
        drift_val = yellow(f"anchor {dr['anchor']} not in clone")
    elif dr["commits"]:
        drift_val = yellow(f"{len(dr['commits'])} commit(s) since {dr['anchor']}")
    else:
        drift_val = green(f"in sync with {dr['anchor']}")
    if dr["git"] and dr["dirty"]:
        drift_val += dim(f"  ·  {dr['dirty']} uncommitted")
    review = state.get("boot_review") or {}
    print(panel(state.get("project", project_name(root)), [
        ("session", bold(str(session_no(state)))),
        ("last close", f"{state.get('last_closeout') or dim('never')}"),
        ("agent", str(state.get("agent") or dim("unknown"))),
        ("drift", drift_val),
        ("BOOT review", f"session {review['session']}" if review else dim("operator hasn't reviewed BOOT.md yet")),
    ]))
    print()
    limits = budgets(state)
    rows = []
    for fname, tier, _b in FILES:
        p = d / fname
        label = {"hot": red("HOT "), "warm": yellow("WARM"), "cold": cyan("COLD")}[tier]
        if not p.exists():
            rows.append((fname, f"{label}  {dim('missing')}"))
            continue
        text = read(p)
        cap = limits.get(fname, 0)
        flag = yellow("  scaffold") if UNFILLED in text else ""
        if cap and tier in ("hot", "warm"):
            rows.append((fname, f"{label}  {bar(len(text), cap, 16)} {len(text):>6,}/{cap:,}{flag}"))
        else:
            rows.append((fname, f"{label}  {len(text):>7,} chars  {dim('≈ ' + str(len(text) // 4) + ' tok')}{flag}"))
    print(panel("memory files", rows))
    print()
    every = all_items(root)
    count = lambda p, active=True: len([i for i in every.values() if i["prefix"] == p and (is_active(i) or not active)])
    print(panel("what it remembers", [
        ("orders", f"{count('O')} standing order(s), {count('X')} override(s)"),
        ("traps", f"{count('TRAP')} active, {count('TRAP', False) - count('TRAP')} fixed"),
        ("decisions", f"{count('D')} active"),
        ("questions", f"{len([q for q in every.values() if q['prefix'] == 'Q' and (is_active(q) or 'OPEN' in status_of(q))])} waiting on the operator"),
        ("IDs indexed", str(info.get("ids", 0))),
    ]))
    print()
    ev = latest_evidence(root)
    hist = state.get("eval_history") or []
    print(panel("proof", [
        ("last verify", f"{ev['id']} {green(ev['result']) if ev['result'] == 'PASS' else red(ev['result'])}  {dim(ev['date'])}" if ev else dim("none yet (loop verify)")),
        ("audits", f"{len(open_audits(root))} open finding(s)"),
        ("inbox", f"{len(open_notes(root))} open note(s)"),
        ("memory quiz", f"{hist[-1]['score']:g}/{hist[-1]['max']} last, best {max(h['score'] for h in hist):g}" if hist else dim("not run yet (loop eval)")),
    ]))
    print()
    s = compute_stats(root)
    if s["compactions"]:
        print(panel("compaction", [
            ("compactions", str(s["compactions"])),
            ("orders kept", f"{s['orders_kept']}/{s['orders_checked']}" + (f"  {red('lost: ' + ', '.join(s['lost_ids'][:4]))}" if s["lost_ids"] else "")),
        ]))
        print()
    print(panel("next", [("START HERE", first_line(section(read(d / "next-steps.md"), "START HERE")) or "(none)")]))
    print()
    health = (red(f"✖ {len(errors)} error(s)") if errors else green("✔ healthy")) + \
        (yellow(f"  ▲ {len(warnings)} warning(s)") if warnings else "")
    print(f"  {cyan('◆')} {bold('health')}  {health}  {dim('(loop check for details)')}\n")
    return 0

# --------------------------------------------------------------------------- evidence

def cmd_verify(root: Path, args) -> int:
    d = docs(root)
    if not d.exists():
        fail("docs/loop/ isn't set up here. Run `loop init` first.")
        return 1
    state = load_state(root)
    declared = state.get("verify") or {}
    if args.run_cmd:
        todo = [("custom", args.run_cmd)]
    elif args.names:
        missing = [n for n in args.names if n not in declared]
        if missing:
            fail(f"not declared in loop.json 'verify': {', '.join(missing)}")
            return 1
        todo = [(n, declared[n]) for n in args.names]
    else:
        todo = list(declared.items())
    if not todo:
        fail('Nothing to run. Add commands to loop.json, e.g. "verify": {"tests": "pytest -q"}, or pass --cmd.')
        return 1
    ensure_dirs(root)
    eid = next_id(root, "E")
    head = run_git(root, "rev-parse", "--short", "HEAD") or "no git"
    dirty = drift(root, None)["dirty"]
    sections = []
    all_ok = True
    for name, cmd in todo:
        t0 = time.time()
        try:
            r = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=args.timeout)
            code, out = r.returncode, (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
        except subprocess.TimeoutExpired:
            code, out = 124, f"timed out after {args.timeout}s"
        took = time.time() - t0
        all_ok = all_ok and code == 0
        tail = "\n".join(out.strip().splitlines()[-40:])[-4000:]
        sections.append(f"## {name}: `{scrub(cmd)}`\nExit: {code} | Took: {took:.1f}s | {'PASS' if code == 0 else 'FAIL'}\n\n```text\n{scrub(tail)}\n```")
        print(f"  {green('✔') if code == 0 else red('✖')} {name}: exit {code} in {took:.1f}s")
    result = "PASS" if all_ok else "FAIL"
    label = args.label or ", ".join(n for n, _ in todo)
    text = (f"# {eid}: {label} {'passed' if all_ok else 'failed'}\n\n"
            f"Date: {now_iso()} | Session: {session_no(state)} | Git: {head}" + (f" (+{dirty} uncommitted)" if dirty else "")
            + f" | Result: {result}\nMade by: loop verify. Don't edit this file by hand; run `loop verify` again instead.\n\n"
            + "\n\n".join(sections) + "\n")
    write(d / "evidence" / f"{eid}.md", text)
    log_event(root, "verify", id=eid, ok=all_ok)
    compile_boot(root, write_file=True)
    print(f"\n  Saved {bold(eid)} ({result}). Cite it as proof: \"verified by {eid}\".")
    return 0 if all_ok else 1

# --------------------------------------------------------------------------- audit

AUDIT_BRIEF = """You are an independent auditor. You did not write this code and you have no stake in it.
Read the project memory and the change below. Find real problems: bugs, broken promises in the
memory, missing verification, security issues, places where the code contradicts a decision or a trap.
Do not edit anything. Report only what you can point to. For each finding write exactly:

### A-NEW: short title
Severity: critical | high | medium | low | Mode: FM-x.y (optional, from the list below) | Where: path:line
Evidence: what you saw, quoted or cited
Fix: what should change

If you find nothing serious, say so plainly. Don't pad the list.

Failure modes you can tag (MAST, Cemri et al. 2025):
{modes}
"""


def cmd_audit(root: Path, args) -> int:
    d = docs(root)
    if not d.exists():
        fail("docs/loop/ isn't set up here. Run `loop init` first.")
        return 1
    state = load_state(root)
    rest = list(args.rest or [])
    args.file = rest[0] if args.action == "import" and rest else None
    args.id = rest[0] if args.action == "resolve" and rest else None
    args.outcome = rest[1].lower() if args.action == "resolve" and len(rest) > 1 else None
    if args.action == "packet":
        anchor = args.since or state.get("git_anchor")
        if anchor and run_git(root, "cat-file", "-e", f"{anchor}^{{commit}}") is not None:
            diff = run_git(root, "diff", f"{anchor}", "--", ".", f":(exclude){DOCS_DIR.as_posix()}") or ""
            files = (run_git(root, "diff", "--name-only", f"{anchor}", "--", ".", f":(exclude){DOCS_DIR.as_posix()}") or "").split()
        else:
            diff = run_git(root, "diff", "HEAD", "--", ".", f":(exclude){DOCS_DIR.as_posix()}") or ""
            files = (run_git(root, "diff", "--name-only", "HEAD") or "").split()
        related = []
        for it in all_items(root).values():
            if it["prefix"] in ("D", "TRAP") and any(f and f in it["body"] for f in files):
                related.append(f"### {it['id']}: {it['title']}\n{it['body']}")
        modes = "\n".join(f"- {k}: {v}" for k, v in MAST_MODES.items())
        boot, _, _ = compile_boot(root, state=state)
        body = (f"# Audit packet: {state.get('project', project_name(root))}\n\nMade {now_iso()} from "
                f"{'changes since ' + anchor if anchor else 'uncommitted changes'}.\n\n"
                + AUDIT_BRIEF.format(modes=modes)
                + "\n## Project memory (BOOT.md)\n\n" + boot.replace(UNFILLED, "").strip()
                + "\n\n## Decisions and traps that mention the changed files\n\n" + ("\n\n".join(related) or "None.")
                + f"\n\n## The change ({len(files)} file(s))\n\n```diff\n" + scrub(diff[:80000])
                + ("\n[diff cut at 80,000 chars]" if len(diff) > 80000 else "") + "\n```\n")
        out = runtime(root) / "audit-packet.md"
        write(out, body)
        log_event(root, "audit_packet", files=len(files))
        print(f"  Audit packet ready: {out}")
        print("  Give it to a different model (or a colleague), save their reply to a file, then run")
        print(f"  {cyan('loop audit import REPLY.md --by NAME')}")
        return 0
    if args.action == "import":
        if not args.file:
            fail("Tell me which file holds the auditor's reply: loop audit import REPLY.md")
            return 1
        text = read(Path(args.file))
        blocks = re.split(r"^###\s+A-(?:NEW|\d+)\b[:\s]*", text, flags=re.MULTILINE)
        found = 0
        base = int(next_id(root, "A").split("-")[1])
        s = session_no(state)
        audits = d / "audits.md"
        current = read(audits) or "# audits.md\n"
        for blk in blocks[1:]:
            title, _, rest = blk.partition("\n")
            rest = rest.strip()
            if not title.strip():
                continue
            nid = f"A-{str(base + found).zfill(3)}"
            sev = parse_fields(rest.splitlines()).get("severity", "medium").split()[0].lower()
            current = current.rstrip() + f"\n\n### {nid}: {title.strip()}\nStatus: OPEN | Raised: session {s} | By: {args.by or 'auditor'}\n{rest}\n"
            found += 1
            if sev not in SEVERITIES:
                warn(f"{nid}: severity '{sev}' isn't one of {', '.join(SEVERITIES)}")
        write(audits, current)
        compile_boot(root, write_file=True)
        log_event(root, "audit_import", count=found, by=args.by or "auditor")
        ok(f"imported {found} finding(s) into audits.md" if found else "no findings in that file (look for '### A-NEW:' headings)")
        return 0
    if args.action == "resolve":
        if not args.id or args.outcome not in ("fixed", "refuted"):
            fail("Usage: loop audit resolve A-003 fixed|refuted --evidence E-005 [--note '...']")
            return 1
        if not args.evidence:
            fail("A finding is closed with evidence: an E- file, a D- decision or a commit SHA (--evidence)")
            return 1
        ns = argparse.Namespace(id=args.id, status=f"{args.outcome.upper()} in session {session_no(state)}",
                                by=None, reason=args.note, prevented_by=None)
        rc = cmd_retire(root, ns)
        if rc:
            return rc
        it = all_items(root)[args.id.upper()]
        p = d / it["file"]
        lines = read(p).splitlines()
        lines.insert(it["end"], f"Closed with: {args.evidence}")
        write(p, "\n".join(lines) + "\n")
        log_event(root, "audit_resolve", id=args.id.upper(), outcome=args.outcome)
        return 0
    # list
    items = items_of(root, "A")
    if not items:
        ok("No audit findings yet.")
        return 0
    if args.by_mode:
        counts: dict[str, int] = {}
        for a in items:
            m = re.search(r"FM-\d\.\d", a["fields"].get("mode", "") + " " + a["body"])
            k = m.group(0) if m else "untagged"
            counts[k] = counts.get(k, 0) + 1
        for k in sorted(counts):
            print(f"  {k:<9} {counts[k]:>3}  {dim(MAST_MODES.get(k, ''))}")
        return 0
    for a in sorted(items, key=lambda i: id_sort_key(i["id"])):
        st = status_of(a).split()[0]
        col = red if st == "OPEN" else green
        print(f"  {cyan(a['id'])} {col(st):<8} {a['fields'].get('severity', '?'):<8} {a['title'][:70]}")
    return 0

# --------------------------------------------------------------------------- inbox notes
# Watchers (other agents, other tools, people) leave notes here. The builder reads open
# notes when it wakes. Air traffic control, not the pilot (Velocity paper 18).

def cmd_note(root: Path, args) -> int:
    d = docs(root)
    if not d.exists():
        fail("docs/loop/ isn't set up here. Run `loop init` first.")
        return 1
    ensure_dirs(root)
    state = load_state(root)
    if args.action == "add":
        if not args.text:
            fail('Usage: loop note add "what you noticed" [--by NAME] [--evidence ...] [--fix ...]')
            return 1
        nid = next_id(root, "N")
        body = [f"# {nid}: {args.text.strip()}", "",
                f"Raised: {now_iso()} | Session: {session_no(state)} | By: {args.by or 'unknown'}"]
        if args.evidence:
            body.append(f"Evidence: {args.evidence}")
        if args.fix:
            body.append(f"Suggested fix: {args.fix}")
        write(d / "inbox" / "open" / f"{nid}.md", "\n".join(body) + "\n")
        compile_boot(root, write_file=True)
        log_event(root, "note", id=nid, by=args.by or "unknown")
        ok(f"left {nid} in the inbox")
        return 0
    if args.action in ("ack", "resolve"):
        if not args.text:
            fail(f"Usage: loop note {args.action} N-001")
            return 1
        nid = args.text.strip().upper()
        src = next((p for p in (d / "inbox").glob(f"*/{nid}.md")), None)
        if not src:
            fail(f"{nid} isn't in the inbox")
            return 1
        dest = d / "inbox" / ("ack" if args.action == "ack" else "resolved") / src.name
        text = read(src).rstrip() + f"\n{'Acknowledged' if args.action == 'ack' else 'Resolved'}: {now_iso()}" \
            + (f" | {args.note}" if args.note else "") + "\n"
        write(dest, text)
        if dest != src:
            src.unlink()
        compile_boot(root, write_file=True)
        ok(f"{nid} moved to {dest.parent.name}/")
        return 0
    for folder in ("open", "ack"):
        for p in sorted((d / "inbox" / folder).glob("N-*.md")):
            title = re.sub(r"^#\s*", "", read(p).splitlines()[0]) if read(p) else p.stem
            print(f"  {yellow(folder.upper()) if folder == 'open' else dim(folder.upper())}  {title}")
    return 0

# --------------------------------------------------------------------------- memory quiz
# The answer to "prove a memory structure" (Velocity paper 30): ask a fresh agent the
# questions that matter, from BOOT.md alone, and keep the scores over time.

def normalize(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9.\- ]", " ", s.lower())).strip()


def grade_one(expected: str, match: str, given: str) -> float | None:
    e, g = normalize(expected), normalize(given)
    match = (match or "contains").split()[0].lower()
    if match == "judge":
        return None
    if match == "exact":
        return 1.0 if e == g else 0.0
    if match == "any":
        return 1.0 if any(normalize(opt) and normalize(opt) in g for opt in expected.split("|")) else 0.0
    return 1.0 if e and e in g else 0.0


def cmd_eval(root: Path, args) -> int:
    d = docs(root)
    state = load_state(root)
    qs = [q for q in items_of(root, "G") if is_active(q)]
    if args.action == "history":
        hist = state.get("eval_history") or []
        if not hist:
            ok("No quiz results yet. Run `loop eval packet` to start.")
            return 0
        for h in hist[-15:]:
            pct = h["score"] / h["max"] if h.get("max") else 0
            print(f"  s{h.get('session', '?'):<4} {h.get('date', '')[:10]}  {bar(int(pct * 100), 100, 20)} "
                  f"{h['score']:g}/{h['max']}  {dim(h.get('mode', ''))}  {dim(h.get('by', ''))}")
        return 0
    if not qs:
        fail("eval.md has no questions yet. Add 10 to 20 with `loop add G \"question\" --field Answer=... --field Match=contains`.")
        return 1
    if args.action == "packet":
        boot, _, _ = compile_boot(root, state=state)
        mode = args.mode
        rules = ("Answer only from the project memory below. If it doesn't say, answer 'unknown'. Don't guess."
                 if mode == "boot" else
                 "Start from the project memory below. You may also search docs/loop/ by ID or heading, "
                 "but don't read the source code.")
        packet = (f"# Memory quiz: {state.get('project', project_name(root))} ({mode} mode)\n\n"
                  f"You are a brand-new agent who has never seen this project. {rules}\n"
                  f"Reply with one line per question, exactly like `G-001: your answer`.\n\n"
                  f"## Questions\n\n" + "\n".join(f"{q['id']}: {q['title']}" for q in sorted(qs, key=lambda i: id_sort_key(i["id"])))
                  + ("\n\n## Project memory\n\n" + boot.replace(UNFILLED, "").strip() if mode == "boot" else
                     "\n\n## Project memory\n\nRead docs/loop/BOOT.md first.")
                  + "\n")
        out = runtime(root) / "eval-packet.md"
        write(out, packet)
        print(f"  Quiz ready: {out}  ({len(qs)} question(s), {mode} mode)")
        print("  Give it to a fresh agent with no other context (a new subagent or another model).")
        print(f"  Save its reply, then run {cyan('loop eval grade REPLY.md --by NAME')}")
        return 0
    # grade
    if not args.file:
        fail("Tell me which file holds the answers: loop eval grade ANSWERS.md")
        return 1
    answers = {}
    for line in read(Path(args.file)).splitlines():
        m = re.match(r"^\s*[-*]?\s*(?:#+\s*)?(G-\d+)\s*[:.)-]\s*(.*)$", line)
        if m:
            answers[m.group(1).upper()] = m.group(2).strip()
    judged = {}
    for j in args.judge or []:
        k, _, v = j.partition("=")
        try:
            judged[k.strip().upper()] = max(0.0, min(1.0, float(v)))
        except ValueError:
            warn(f"couldn't read judge score '{j}', expected G-003=1 or G-003=0.5")
    score, total, pending = 0.0, 0, []
    rows = []
    for q in sorted(qs, key=lambda i: id_sort_key(i["id"])):
        total += 1
        given = answers.get(q["id"], "")
        got = grade_one(q["fields"].get("answer", ""), q["fields"].get("match", "contains"), given)
        if got is None:
            got = judged.get(q["id"])
            if got is None:
                pending.append(q["id"])
                got = 0.0
        score += got
        rows.append((q["id"], got, given))
    for qid, got, given in rows:
        mark = green("✔") if got >= 1 else (yellow("½") if got > 0 else red("✖"))
        print(f"  {mark} {qid}  {dim((given or '(no answer)')[:80])}")
    score = round(score, 2)
    print(f"\n  Score: {bold(f'{score:g}/{total}')}" + (f"  ({len(pending)} need a judge: {', '.join(pending)})" if pending else ""))
    hist = state.setdefault("eval_history", [])
    hist.append({"date": now_iso(), "session": session_no(state), "score": score, "max": total,
                 "mode": args.mode, "by": args.by or "", "pending": pending})
    state["eval_history"] = hist[-50:]
    save_state(root, state)
    log_event(root, "eval", score=score, max=total, mode=args.mode)
    return 0

# --------------------------------------------------------------------------- tasks.json
# Optional. Models rewrite markdown freely but tend to leave JSON fields alone, so a task
# registry where only the status may change keeps "done" honest (Anthropic, Nov 2025).

def load_tasks_file(p: Path) -> dict:
    if not p.exists():
        return {}
    try:
        data = json.loads(read(p))
        return data if isinstance(data, dict) else {"_invalid": True}
    except json.JSONDecodeError:
        return {"_invalid": True}


def load_tasks(root: Path) -> dict:
    return load_tasks_file(docs(root) / "tasks.json")


def cmd_task(root: Path, args) -> int:
    d = docs(root)
    p = d / "tasks.json"
    data = load_tasks(root)
    if data.get("_invalid"):
        fail("tasks.json isn't valid JSON")
        return 1
    data.setdefault("tasks", [])
    state = load_state(root)
    if args.action == "add":
        if not args.text or not args.done_when:
            fail('Usage: loop task add "title" --done-when "a check that proves it" [--parent T-012]')
            return 1
        tid = next_id(root, args.parent) if args.parent else next_id(root, "T")
        t = {"id": tid, "title": args.text.strip(), "done_when": args.done_when.strip(), "status": "todo",
             "evidence": None, "parent": args.parent.upper() if args.parent else None, "session": session_no(state)}
        data["tasks"].append(t)
        write(p, json.dumps(data, indent=2) + "\n")
        state.setdefault("task_prints", {})[tid] = task_print(t)
        touch_usage(state, tid)
        save_state(root, state)
        compile_boot(root, write_file=True)
        ok(f"added {tid}")
        return 0
    if args.action == "set":
        if not args.text or args.status not in ("todo", "doing", "blocked", "done"):
            fail("Usage: loop task set T-012 todo|doing|blocked|done [--evidence E-004]")
            return 1
        tid = args.text.strip().upper()
        t = next((x for x in data["tasks"] if x.get("id") == tid), None)
        if not t:
            fail(f"{tid} isn't in tasks.json")
            return 1
        if args.status == "done":
            ev = (args.evidence or "").upper()
            if not ev or ev not in file_ids(root):
                fail("A task is done only with proof. Run `loop verify`, then pass --evidence E-###.")
                return 1
            t["evidence"] = ev
        t["status"] = args.status
        if args.note:
            t["note"] = args.note
        write(p, json.dumps(data, indent=2) + "\n")
        compile_boot(root, write_file=True)
        ok(f"{tid} is now {args.status}")
        return 0
    if not data["tasks"]:
        ok("No tasks.json tasks yet.")
        return 0
    for t in sorted(data["tasks"], key=lambda t: id_sort_key(t["id"])):
        indent = "  " * t["id"].count(".")
        st = t.get("status", "todo")
        col = {"done": green, "doing": cyan, "blocked": red}.get(st, lambda x: x)
        print(f"  {indent}{t['id']} {col(st):<8} {t['title']}" + (f"  {dim(t['evidence'])}" if t.get("evidence") else ""))
    return 0

# --------------------------------------------------------------------------- chronicle, heat, stats

def cmd_chronicle(root: Path, args) -> int:
    p = docs(root) / "chronicle.md"
    if not docs(root).exists():
        fail("docs/loop/ isn't set up here. Run `loop init` first.")
        return 1
    state = load_state(root)
    text = read(p) or "# chronicle.md\n"
    write(p, text.rstrip() + f"\n- {datetime.now():%Y-%m-%d %H:%M} · s{session_no(state)} · {args.text.strip()}\n")
    ok("added to the chronicle")
    return 0


def cmd_heat(root: Path, args) -> int:
    state = load_state(root)
    rows = heat(root, state.get("git_anchor"), args.limit)
    if not rows:
        ok("No commits to measure yet.")
        return 0
    mapped = read(docs(root) / "codebase-map.md")
    top = max(r[1] for r in rows)
    print(f"\n  {bold('Hottest files')} {dim('since the anchor' if state.get('git_anchor') else 'in the last 30 days')}\n")
    for path, n, churn in rows:
        tag = dim("mapped") if path in mapped else yellow("not in codebase-map.md")
        print(f"    {bar(n, top, 12)} {n:>3} commit(s) {churn:>6} lines  {path}  {tag}")
    print()
    return 0


def last_lost_orders(root: Path) -> list[str]:
    for e in reversed(events(root)):
        if e.get("type") == "post_compact":
            return e.get("lost", [])
    return []


def compute_stats(root: Path) -> dict:
    ev = events(root)
    state = load_state(root)
    boot_len = len(read(docs(root) / "BOOT.md"))
    starts = [e for e in ev if e.get("type") == "session_start"]
    comps = [e for e in ev if e.get("type") == "post_compact"]
    kept = sum(len(e.get("kept", [])) for e in comps)
    lost_ids: list[str] = []
    for e in comps:
        lost_ids += e.get("lost", [])
    verifies = [e for e in ev if e.get("type") == "verify"]
    return {
        "starts": len(starts),
        "starts_by": {s: len([e for e in starts if e.get("source") == s]) for s in ("startup", "clear", "compact", "resume")},
        "compactions": len(comps),
        "orders_checked": kept + len(lost_ids),
        "orders_kept": kept,
        "lost_ids": lost_ids,
        "reload_tokens": (boot_len // 4) * len(starts),
        "phrases": {k: len([e for e in ev if e.get("type") == "phrase" and e.get("intent") == k])
                    for k in sorted({e.get("intent") for e in ev if e.get("type") == "phrase"})},
        "verifies": len(verifies), "verifies_ok": len([e for e in verifies if e.get("ok")]),
        "stop_blocks": len([e for e in ev if e.get("type") == "stop_block"]),
        "eval": state.get("eval_history") or [],
    }


def cmd_stats(root: Path, args) -> int:
    if not docs(root).exists():
        fail("docs/loop/ isn't set up here. Run `loop init` first.")
        return 1
    s = compute_stats(root)
    state = load_state(root)
    if args.json:
        print(json.dumps(s, indent=2))
        return 0
    print(f"\n  {bold('What the hooks measured')} {dim('(written by the harness, not by the agent)')}\n")
    by = s["starts_by"]
    print(f"    Memory loads     {s['starts']} ({by['startup']} new, {by['clear']} after /clear, {by['compact']} after compaction, {by['resume']} resumed)")
    print(f"    Reload cost      about {s['reload_tokens']:,} tokens spent loading BOOT.md")
    if s["orders_checked"]:
        pct = s["orders_kept"] / s["orders_checked"]
        print(f"    Compactions      {s['compactions']}. Orders that survived the summary: {s['orders_kept']}/{s['orders_checked']} ({pct:.0%})")
        if s["lost_ids"]:
            print(f"    Lost, then restored by the hook: {', '.join(sorted(set(s['lost_ids'])))}")
    else:
        print(f"    Compactions      {s['compactions']}")
    print(f"    Proof runs       {s['verifies']} ({s['verifies_ok']} passed)")
    print(f"    Closeout blocks  {s['stop_blocks']} (times the Stop hook held a session open until it was saved)")
    if s["phrases"]:
        print("    Phrases used     " + ", ".join(f"{k} {v}" for k, v in s["phrases"].items()))
    if s["eval"]:
        h = s["eval"][-1]
        print(f"    Memory quiz      {h['score']:g}/{h['max']} last time, {len(s['eval'])} run(s) total")
    usage = state.get("usage") or {}
    best = sorted(((k, int(v.get("h", 0)) - int(v.get("x", 0))) for k, v in usage.items()), key=lambda t: -t[1])[:5]
    best = [b for b in best if b[1] > 0]
    if best:
        print("    Most useful      " + ", ".join(f"{k} (+{v})" for k, v in best))
    print()
    return 0

# --------------------------------------------------------------------------- lessons across projects
# A mistake in one project should make the next project better (Velocity paper 10:
# "Git is how it travels"). Your lessons live in ~/.loop/lessons.md.

def cmd_promote(root: Path, args) -> int:
    id_ = args.id.upper()
    it = all_items(root).get(id_)
    if not it:
        fail(f"{id_} isn't defined in this project")
        return 1
    f = user_dir() / "lessons.md"
    text = read(f) or "# lessons.md\n\nLessons carried between projects. Pull one into a project with `loop lessons pull L-###`.\n"
    lid = next_id(root, "L")
    title = args.title or it["title"]
    block = (f"### {lid}: {title}\nFrom: {project_name(root)} {id_} | {today()}\n\n"
             + (args.note.strip() + "\n\n" if args.note else "") + it["body"].strip() + "\n")
    write(f, text.rstrip() + "\n\n" + block)
    ok(f"saved as {lid} in {f}")
    return 0


def cmd_lessons(root: Path, args) -> int:
    f = user_dir() / "lessons.md"
    text = read(f)
    lessons = [m for m in re.finditer(r"^###\s+(L-\d+):\s*(.*)$", text, re.MULTILINE)]
    if args.words and args.words[0].lower() == "pull":
        if len(args.words) < 2:
            fail("Usage: loop lessons pull L-003")
            return 1
        lid = args.words[1].upper()
        m = re.search(r"^###\s+" + re.escape(lid) + r":\s*(.*)$\n(.*?)(?=^###\s|\Z)", text, re.MULTILINE | re.DOTALL)
        if not m:
            fail(f"{lid} isn't in {f}")
            return 1
        ns = argparse.Namespace(prefix="TRAP", title=m.group(1).strip(), field=[f"From lesson={lid}"],
                                body=m.group(2).strip(), parent=None, quiet=False)
        return cmd_add(root, ns)
    words = [w.lower() for w in (args.words or [])]
    shown = 0
    for m in lessons:
        if words and not all(w in m.group(0).lower() for w in words):
            continue
        print(f"  {cyan(m.group(1))} {m.group(2)}")
        shown += 1
    if not shown:
        ok("No lessons match." if lessons else f"No lessons yet. Save one with `loop promote TRAP-###` ({f}).")
    return 0

# --------------------------------------------------------------------------- migrate

def migrate_boot_v4(text: str) -> str:
    """Turn a v4 BOOT.md into the v5 shape without losing anything the agent wrote."""
    text = text.replace("Loop v4.0", f"Loop v{LOOP_VERSION}")
    if section(text, "Status") is not None and section(text, "Now") is None:
        text = re.sub(r"^##[ \t]+Status\b[^\n]*", "## Now", text, count=1, flags=re.MULTILINE)
    head_end = re.search(r"^##[ \t]", text, re.MULTILINE)
    top = ""
    if section(text, "Mission") is None:
        top += "## Mission\n<!-- loop:human  The operator writes this section, nobody else. -->\n\n"
    if section(text, "Overrides") is None:
        top += "## Overrides (these beat anything you remember)\n<!-- loop:auto:overrides -->\n<!-- /loop:auto:overrides -->\n\n"
    if section(text, "Standing orders") is None:
        top += "## Standing orders\n<!-- loop:auto:orders -->\n<!-- /loop:auto:orders -->\n\n"
    if top:
        at = head_end.start() if head_end else len(text)
        text = text[:at] + top + text[at:]
    if section(text, "Last session") is None:
        text = insert_before(text, "START HERE", "## Last session\n\n")
    if section(text, "Blocked by") is None:
        text = insert_after_section(text, "START HERE", "## Blocked by\n\n")
    if section(text, "Ask the operator") is None:
        text = insert_after_section(text, "Blocked by", "## Ask the operator\n<!-- loop:auto:ask -->\n<!-- /loop:auto:ask -->\n\n")
    for name, auto in (("Traps", "traps"), ("Key decisions", "decisions")):
        body = section(text, name)
        if body is not None and f"loop:auto:{auto}" not in body:
            pat = re.compile(r"(^##[ \t]+" + re.escape(name) + r"[^\n]*\n)" + re.escape(body), re.MULTILINE)
            text = pat.sub(lambda m, a=auto: m.group(1) + f"<!-- loop:auto:{a} -->\n<!-- /loop:auto:{a} -->\n\n", text, count=1)
    if section(text, "Inbox and audits") is None:
        text = insert_before(text, "Where things are", "## Inbox and audits\n<!-- loop:auto:inbox -->\n<!-- /loop:auto:inbox -->\n\n")
    return text


def insert_before(text: str, heading: str, block: str) -> str:
    m = re.search(r"^##[ \t]+" + re.escape(heading) + r"\b", text, re.MULTILINE)
    if not m:
        return text.rstrip() + "\n\n" + block
    return text[: m.start()] + block + text[m.start():]


def insert_after_section(text: str, heading: str, block: str) -> str:
    m = re.search(r"^##[ \t]+" + re.escape(heading) + r"\b[^\n]*\n", text, re.MULTILINE)
    if not m:
        return text.rstrip() + "\n\n" + block
    rest = text[m.end():]
    nxt = re.search(r"^##[ \t]", rest, re.MULTILINE)
    at = m.end() + (nxt.start() if nxt else len(rest))
    return text[:at].rstrip() + "\n\n" + block + text[at:]


def cmd_migrate(root: Path, args) -> int:
    d = docs(root)
    state = load_state(root)
    if (d / "prompt.md").exists() and not (d / "BOOT.md").exists():
        # v3 goes straight to v5.
        sess = 0
        m = re.findall(r"^\|\s*(\d+)\s*\|", read(d / "system-design.md"), re.MULTILINE)
        if m:
            sess = max(int(x) for x in m)
        created = []
        t = templates(project_name(root), sess or 1, today())
        for fname in ("BOOT.md", "traps.md", "orders.md", "overrides.md", "audits.md", "eval.md", "chronicle.md"):
            if not (d / fname).exists():
                write(d / fname, t[fname])
                created.append(fname)
        if not state:
            save_state(root, default_state(root, sess, run_git(root, "rev-parse", "--short", "HEAD")))
            created.append("loop.json")
        actions = [f"created docs/loop/{f}" for f in created] + ensure_dirs(root)
        pa = copy_protocol(root)
        actions += ([pa] if pa else []) + ensure_agents_block(root, False)
        compile_boot(root, write_file=True)
        print(BANNER)
        print()
        for a in actions:
            ok(a)
        print(f"\n  {bold('Now tell your agent:')} {cyan('migrate loop engineering')}")
        print("  It moves the v3 content into the v5 files (PROTOCOL.md section 14).")
        return 0
    if not (d / "BOOT.md").exists():
        print("No Loop Engineering install found here. Run `loop init` to start fresh.")
        return 0
    if is_v5(state):
        ok("Already on v5. Run `loop check` to see if anything needs attention.")
        return 0
    # v4 -> v5
    actions = []
    t = templates(project_name(root), session_no(state) or 1, today())
    for fname in ("orders.md", "overrides.md", "audits.md", "eval.md", "chronicle.md"):
        if not (d / fname).exists():
            write(d / fname, t[fname])
            actions.append(f"created docs/loop/{fname}")
    actions += ensure_dirs(root)
    boot = read(d / "BOOT.md")
    new_boot = migrate_boot_v4(boot)
    if new_boot != boot:
        write(d / "BOOT.md", new_boot)
        actions.append("reshaped BOOT.md for v5 (Mission, Overrides, Standing orders, wake sections, auto lists)")
    base = default_state(root, session_no(state), state.get("git_anchor"))
    for k, v in base.items():
        if k not in state:
            state[k] = v
    state["loop_version"] = LOOP_VERSION
    save_state(root, state)
    actions.append("updated loop.json to v5")
    pa = copy_protocol(root)
    if pa:
        actions.append(pa)
    actions += ensure_agents_block(root, False)
    chron = d / "chronicle.md"
    write(chron, read(chron).rstrip() + f"\n- {datetime.now():%Y-%m-%d %H:%M} · s{session_no(state)} · Upgraded to Loop Engineering v5.\n")
    compile_boot(root, write_file=True)
    print(BANNER)
    print()
    for a in actions:
        ok(a)
    print(f"\n  {bold('Now tell your agent:')} {cyan('migrate loop engineering')}")
    print("  It fills the new sections with you: the Mission, standing orders, overrides,")
    print("  the verify commands and a first memory quiz (PROTOCOL.md section 14).")
    return 0

# --------------------------------------------------------------------------- hooks

def read_payload() -> dict:
    try:
        if not sys.stdin.isatty():
            raw = sys.stdin.read()
            return json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, OSError):
        pass
    return {}


def emit(event: str, context: str | None = None, **top) -> None:
    out = dict(top)
    if context:
        out["hookSpecificOutput"] = {"hookEventName": event, "additionalContext": context[:HOOK_CONTEXT_CAP]}
    if out:
        print(json.dumps(out))


def hook_session_start(root: Path, payload: dict) -> int:
    d = docs(root)
    if not (d / "BOOT.md").exists():
        if (d / "prompt.md").exists():
            emit("SessionStart", "This project has a Loop Engineering v3 install in docs/loop/. Loop Engineering v5 is "
                 "available: the operator can say 'migrate loop engineering'.")
        return 0
    state = load_state(root)
    source = payload.get("source", "startup")
    if source in ("startup", "clear"):
        save_session_rt(root, {"started": now_iso(), "source": source, "code": code_signature(root),
                               "docs": loop_docs_hash(root), "closing": None, "nudged": False})
    log_event(root, "session_start", source=source)
    header = (f"Loop Engineering v{LOOP_VERSION} memory for this project, from docs/loop/BOOT.md (loaded on: {source}). "
              f"Overrides and standing orders come first and beat anything else you remember. Everything else in docs/loop/ "
              f"is pulled by ID when a task needs it. The rules are in docs/loop/PROTOCOL.md. CLI: {cli()}\n\n")
    body = boot_packet(root, state, state.get("profile"), probes=True, source=source)
    room = HOOK_CONTEXT_CAP - len(header)
    if len(body) > room:
        body = body[: max(room - 90, 0)] + "\n[cut to fit: BOOT.md is over budget, distill it at closeout]"
    emit("SessionStart", header + body)
    return 0


def hook_pre_compact(root: Path, payload: dict) -> int:
    # Plain text here becomes instructions for the compaction summary. This is where
    # "an order lost after a compression" (Velocity papers 29 and 30) gets stopped.
    if not (docs(root) / "BOOT.md").exists():
        return 0
    state = load_state(root)
    orders = [o for o in items_of(root, "O") if is_active(o)]
    overrides = [x for x in items_of(root, "X") if is_active(x)]
    boot = read(docs(root) / "BOOT.md")
    lines = ["Loop Engineering: when you write this summary, copy these word for word, with their IDs. Do not paraphrase them."]
    if overrides:
        lines.append("Overrides (facts that beat training):")
        lines += [f"- {x['id']}: {x['title']}" for x in overrides]
    if orders:
        lines.append("Standing orders:")
        lines += [f"- {o['id']}: {o['title']}" for o in orders]
    start = first_line(section(boot, "START HERE"), 300)
    if start:
        lines.append(f"Current task (START HERE): {start}")
    lines.append("Also keep: every D-, T-, TRAP-, Q- and A- ID mentioned in this session, what was verified (with E- IDs), "
                 "and anything the operator asked for that isn't done yet.")
    log_event(root, "pre_compact", trigger=payload.get("trigger", "?"), orders=len(orders), overrides=len(overrides))
    sys.stdout.write("\n".join(lines)[:9500] + "\n")
    return 0


def hook_post_compact(root: Path, payload: dict) -> int:
    # Check the summary the model actually wrote. Did each order make it through?
    if not docs(root).exists():
        return 0
    summary = (payload.get("compact_summary") or "").lower()
    kept, lost = [], []
    for it in [i for i in items_of(root, "O") + items_of(root, "X") if is_active(i)]:
        title = normalize(it["title"])
        present = it["id"].lower() in summary or (title and title[:60] in normalize(summary))
        (kept if present else lost).append(it["id"])
    log_event(root, "post_compact", trigger=payload.get("trigger", "?"), kept=kept, lost=lost)
    return 0


# Plain phrases people actually say. Matched only at the start of a message, so a
# sentence that merely mentions "the session" doesn't trigger anything.
LEAD = r"^(?:(?:hey|hi|ok|okay|alright|so|please|claude|loop)[\s,!.:]+)*"
INTENTS = [
    ("install", r"(?:install|set up|setup|add)\s+loop(?:\s+engineering)?\b"),
    ("start", r"(?:let'?s\s+)?(?:start|begin|open|kick off|resume)\s+(?:the\s+|a\s+|our\s+|my\s+|this\s+)?(?:session|loop|work)\b"),
    ("end", r"(?:(?:let'?s\s+)?(?:end|close|finish|wrap up|stop)\s+(?:the\s+|this\s+|our\s+|my\s+)?(?:session|loop|day)\b"
            r"|wrap(?:\s+it)?\s+up\b|done for (?:today|the day|now)\b|that'?s it for today\b|close ?out\b)"),
    ("save", r"(?:save (?:progress|the session|our progress|everything|this)|checkpoint)\b"),
    ("where", r"(?:where are we|where were we|where we at|what'?s the status|status check|status\??$|catch me up|what happened last time)"),
    ("next", r"(?:what'?s next|what next|what now|what should (?:we|i) (?:do|work on)(?: next)?)"),
    ("remember", r"(?:remember (?:this|that)|from now on|always remember|always)\b"),
    ("never", r"(?:never|don'?t ever|do not ever|stop doing)\b"),
    ("forget", r"(?:forget (?:this|that|about)|that'?s no longer true|that is no longer true)\b"),
    ("prove", r"(?:prove it|verify (?:it|this|that|everything)|run the checks)\b"),
    ("audit", r"(?:audit (?:this|it|the work|the session)|get a second opinion|second opinion)\b"),
    ("quiz", r"(?:test (?:your|the) memory|quiz (?:yourself|the memory)|memory quiz)\b"),
    ("note", r"(?:leave a note|note for later|add a note)\b"),
]


def detect_intent(prompt: str) -> tuple[str | None, str]:
    text = prompt.strip()
    low = text.lower()
    for name, pat in INTENTS:
        m = re.match(LEAD + "(?:" + pat + ")", low)
        if m:
            rest = text[m.end():].strip(" \t\n,.;:!-")
            return name, rest
    return None, ""


def intent_context(root: Path, intent: str, rest: str, full: str = "") -> str:
    L = cli()
    said = (full or rest).strip()
    extra = f"\nThey also said: \"{rest}\"" if rest else ""
    if intent == "install":
        return (f"The operator wants Loop Engineering installed. Run `{L} init --claude`, read docs/loop/PROTOCOL.md in full, "
                f"then follow section 2 (start with the four questions in 2.1).{extra}")
    if intent == "start":
        goal = f"\nTheir goal for today: \"{rest}\". Check it against START HERE and say if they conflict." if rest else ""
        return ("The operator said \"start the session\". Run the boot (PROTOCOL.md section 9). BOOT.md is already above "
                f"from the session-start hook; if it isn't, run `{L} boot`. Read nothing else from docs/loop/ yet. "
                f"Give the boot report, then stop and wait.{goal}")
    if intent == "end":
        return ("The operator said \"end the session\". Do the full closeout in PROTOCOL.md section 8, in order. "
                f"Finish with `{L} stamp --agent \"<your model name>\"` and a clean `{L} check`. A check runs when you finish "
                "this turn: the session only counts as closed once it's stamped and `loop check` has no errors. "
                f"End with one plain-English paragraph for the operator.{extra}")
    if intent == "save":
        return (f"The operator said \"save progress\". Run a checkpoint (PROTOCOL.md section 7): update progress.md and next-steps.md, "
                f"add any new items with `{L} add`, then `{L} compile` and `{L} check`. Reply in one line.{extra}")
    if intent == "where":
        return ("The operator asked where things stand. Answer in plain English, under eight short lines, from this live summary "
                "(it comes from the files and git, not from memory):\n\n" + brief(root) + extra)
    if intent == "next":
        return ("The operator asked what's next. Answer from this, in plain English, and offer to start the first item:\n\n"
                + whats_next(root) + extra)
    if intent == "remember":
        return ("The operator wants something remembered: \"" + said + "\". Decide what it is and file it with one command:\n"
                f"- a rule to follow from now on: `{L} add O \"<the rule>\"`\n"
                f"- a fact that corrects what models usually believe: `{L} add X \"<correct fact>\" --field Never=\"<old fact>\"`\n"
                f"- a decision with a reason: `{L} add D \"<title>\" --field Decision=\"...\" --field Context=\"...\"`\n"
                "Then confirm in one line, quoting the new ID.")
    if intent == "never":
        return ("The operator wants something never to happen again: \"" + said + "\". Record it so it can't come back:\n"
                f"1. `{L} add TRAP \"<what went wrong>\" --field Symptom=... --field Cause=... --field Avoid=...`\n"
                f"2. `{L} add O \"Never <the thing>\"` so it survives compaction.\n"
                "3. Add `Prevented by: O-###` to the trap. If a test or check could catch it, say so and offer to write it.\n"
                "Confirm in one line with both IDs.")
    if intent == "forget":
        return ("The operator says something is no longer true: \"" + said + "\". Find the item (search docs/loop/), show it, and "
                f"once they confirm, run `{L} retire ID --reason \"...\"`. Nothing gets deleted; it's marked retired.")
    if intent == "prove":
        return (f"The operator wants proof. Run `{L} verify` (it runs the commands in loop.json 'verify' and saves an E- evidence file). "
                f"If nothing is declared, propose the right commands, add them to loop.json, then run it. Report PASS or FAIL with the E- ID.{extra}")
    if intent == "audit":
        return (f"The operator wants a second opinion. Run `{L} audit packet`, then explain in two lines how to hand the packet to a "
                f"different model or a colleague and import the reply with `{L} audit import REPLY.md --by NAME`. Don't audit your own work.{extra}")
    if intent == "quiz":
        return (f"The operator wants the memory tested. Run `{L} eval packet`. If you can start a fresh subagent with no other context, "
                "give it only the packet, save its reply to docs/loop/.runtime/eval-answers.md, then run "
                f"`{L} eval grade docs/loop/.runtime/eval-answers.md --by <subagent>`. Don't answer the quiz yourself; you've seen too much. "
                f"If eval.md has no questions, write 10 with the operator first (`{L} add G ...`).{extra}")
    if intent == "note":
        return (f"The operator wants a note left for later: \"{rest}\". Run `{L} note add \"<the note>\" --by operator` and confirm the N- ID.")
    return ""


def hook_prompt(root: Path, payload: dict) -> int:
    intent, rest = detect_intent(payload.get("prompt", ""))
    if not intent:
        return 0
    if intent != "install" and not (docs(root) / "BOOT.md").exists():
        if intent in ("start", "where", "end", "save"):
            emit("UserPromptSubmit", "Loop Engineering isn't installed in this project yet. If the operator wants it, they can say "
                 "\"install loop engineering\".")
        return 0
    if intent == "end":
        rt = session_rt(root)
        rt["closing"] = now_iso()
        save_session_rt(root, rt)
    log_event(root, "phrase", intent=intent)
    emit("UserPromptSubmit", intent_context(root, intent, rest, payload.get("prompt", "")))
    return 0


def hook_stop(root: Path, payload: dict) -> int:
    # Fires at the end of every turn, not only at the end of a session, so this stays quiet
    # unless there's a real reason: the operator asked to close and it isn't closed yet,
    # or strict mode is on and code changed without the memory changing.
    if payload.get("stop_hook_active") or not (docs(root) / "BOOT.md").exists():
        return 0
    rt = session_rt(root)
    state = load_state(root)
    if rt.get("closing"):
        asked = parse_time(rt["closing"])
        stamped = parse_time(state.get("last_closeout"))
        errors, _w, _i = run_checks(root)
        missing = []
        if not stamped or (asked and stamped < asked):
            missing.append("the session isn't stamped yet (`loop stamp --agent ...`)")
        if errors:
            missing.append(f"`loop check` still reports {len(errors)} error(s), first: {errors[0]}")
        if missing:
            log_event(root, "stop_block", reason="closeout")
            print(json.dumps({"decision": "block", "reason":
                              "The operator asked to end the session, but the closeout isn't finished: " + "; ".join(missing)
                              + ". Finish it now. If you're waiting on the operator for something, say so in one line and stop; "
                                "this check won't hold you twice in one turn."}))
            return 0
        rt["closing"] = None
        save_session_rt(root, rt)
        return 0
    if state.get("strict") and not rt.get("nudged") and rt.get("code"):
        if code_signature(root) != rt.get("code") and loop_docs_hash(root) == rt.get("docs"):
            rt["nudged"] = True
            save_session_rt(root, rt)
            log_event(root, "stop_block", reason="strict")
            print(json.dumps({"decision": "block", "reason":
                              "Strict mode: code changed this session but nothing in docs/loop/ did. Save what changed now "
                              "(a checkpoint: progress.md, next-steps.md, any new D-/TRAP- items via `loop add`). "
                              "This only fires once per session."}))
    return 0


def hook_pre_tool(root: Path, payload: dict) -> int:
    tool = payload.get("tool_name", "")
    if tool not in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return 0
    ti = payload.get("tool_input") or {}
    raw = ti.get("file_path") or ti.get("notebook_path") or ""
    if not raw:
        return 0
    try:
        target = (Path(payload.get("cwd") or root) / raw).resolve()
        rel = target.relative_to(docs(root).resolve()).as_posix()
    except (ValueError, OSError):
        return 0
    def deny(why: str) -> int:
        log_event(root, "pre_tool_deny", path=rel)
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": why}}))
        return 0
    if rel.startswith(RUNTIME + "/"):
        return deny("docs/loop/.runtime/ is written by the hooks, so its numbers can be trusted. Don't edit it.")
    if rel.startswith("evidence/"):
        return deny(f"Evidence is written by `loop verify`, never by hand. Run `{cli()} verify` instead.")
    lanes = load_state(root).get("lanes") or {}
    me = os.environ.get("LOOP_LANE")
    if lanes and me and me in lanes:
        allowed = lanes[me]
        if not any(fnmatch.fnmatch(rel, pat) for pat in allowed):
            return deny(f"Your lane '{me}' can write only {', '.join(allowed)} in docs/loop/. Leave a note instead: "
                        f"`{cli()} note add \"...\" --by {me}`.")
    return 0


def cmd_hook(root: Path, args) -> int:
    payload = read_payload()
    if not os.environ.get("CLAUDE_PROJECT_DIR") and payload.get("cwd") and not args.root:
        root = find_root(payload["cwd"])
    handler = {
        "session-start": hook_session_start,
        "pre-compact": hook_pre_compact,
        "post-compact": hook_post_compact,
        "prompt": hook_prompt,
        "stop": hook_stop,
        "pre-tool": hook_pre_tool,
    }[args.event]
    try:
        return handler(root, payload)
    except Exception as e:  # a broken hook must never break the person's session
        print(f"loop hook {args.event}: {e}", file=sys.stderr)
        return 0

# --------------------------------------------------------------------------- entry

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="loop", description="Loop Engineering CLI")
    p.add_argument("--root", help="project root (default: git root of the current directory)")
    sub = p.add_subparsers(dest="cmd")
    i = sub.add_parser("init", help="set up docs/loop/ in this project")
    i.add_argument("--local", action="store_true", help="add docs/loop/ to .gitignore")
    i.add_argument("--claude", action="store_true", help="create CLAUDE.md importing AGENTS.md if missing")
    sub.add_parser("status", help="the full dashboard")
    sub.add_parser("where", help="plain-English summary of where things stand")
    sub.add_parser("brief", help="same as where")
    b = sub.add_parser("boot", help="print the boot packet")
    b.add_argument("--profile", help="boot profile from loop.json (e.g. technical, strategic)")
    b.add_argument("--no-probes", action="store_true", help="don't run live probes")
    ch = sub.add_parser("check", help="lint the memory")
    ch.add_argument("--strict", action="store_true", help="treat warnings as errors")
    n = sub.add_parser("next", help="what's next, or the next free ID for a prefix")
    n.add_argument("prefix", nargs="?", help="D, T, TRAP, F, Q, O, X, A, G, N, E, L, or a task like T-012 for its next child")
    a = sub.add_parser("add", help="add one memory item")
    a.add_argument("prefix", help="D, T, TRAP, F, Q, O, X, A or G")
    a.add_argument("title")
    a.add_argument("--field", action="append", help="Key=Value line under the heading (repeatable)")
    a.add_argument("--body", help="free text under the fields")
    a.add_argument("--parent", help="parent task for a subtask, e.g. T-012")
    a.add_argument("--quiet", action="store_true", help="print only the new ID")
    r = sub.add_parser("retire", help="retire an item without deleting it")
    r.add_argument("id")
    r.add_argument("--reason")
    r.add_argument("--by", help="the item that replaces it, e.g. D-020")
    r.add_argument("--status", help="custom status text")
    r.add_argument("--prevented-by", help="for traps: the order, test, hook or check that stops it coming back")
    u = sub.add_parser("used", help="record which items helped (+) or hurt (-) this session")
    u.add_argument("ids", nargs="+")
    pr = sub.add_parser("prune", help="suggest items that stopped earning their place")
    pr.add_argument("--idle", type=int, default=10, help="sessions without use before an item is suggested")
    sub.add_parser("compile", help="rebuild the automatic sections of BOOT.md")
    s = sub.add_parser("stamp", help="record a closeout in loop.json")
    s.add_argument("--agent", help="model or agent name to record")
    s.add_argument("--session", type=int, help="set the session number explicitly")
    s.add_argument("--mission-approved", action="store_true", help="the operator approves the current Mission")
    s.add_argument("--reviewed", action="store_true", help="the operator reviewed BOOT.md")
    s.add_argument("--close", action="store_true", help="with --mission-approved or --reviewed, also stamp the closeout")
    v = sub.add_parser("verify", help="run the declared checks and save evidence")
    v.add_argument("names", nargs="*", help="which entries of loop.json 'verify' to run (default: all)")
    v.add_argument("--cmd", dest="run_cmd", help="run this command instead")
    v.add_argument("--label", help="short label for the evidence file")
    v.add_argument("--timeout", type=int, default=900)
    au = sub.add_parser("audit", help="cross-model audit: packet, import, resolve, list")
    au.add_argument("action", choices=["packet", "import", "resolve", "list"])
    au.add_argument("rest", nargs="*", help="import: REPLY.md  |  resolve: A-003 fixed|refuted")
    au.add_argument("--since", help="for packet: git ref to diff from (default: the anchor)")
    au.add_argument("--by", help="who audited")
    au.add_argument("--evidence", help="for resolve: E-###, D-### or a commit SHA")
    au.add_argument("--note")
    au.add_argument("--by-mode", action="store_true", help="for list: count findings by MAST failure mode")
    nt = sub.add_parser("note", help="the inbox: add, ack, resolve, list")
    nt.add_argument("action", choices=["add", "ack", "resolve", "list"])
    nt.add_argument("text", nargs="?")
    nt.add_argument("--by")
    nt.add_argument("--evidence")
    nt.add_argument("--fix")
    nt.add_argument("--note")
    ev = sub.add_parser("eval", help="the memory quiz: packet, grade, history")
    ev.add_argument("action", choices=["packet", "grade", "history"])
    ev.add_argument("file", nargs="?", help="for grade: the answers file")
    ev.add_argument("--mode", choices=["boot", "pull"], default="boot")
    ev.add_argument("--judge", action="append", help="score for a judge question, e.g. G-004=1 or G-004=0.5")
    ev.add_argument("--by", help="who answered (model or subagent name)")
    tk = sub.add_parser("task", help="tasks.json: add, set, list")
    tk.add_argument("action", choices=["add", "set", "list"])
    tk.add_argument("text", nargs="?", help="title (add) or task ID (set)")
    tk.add_argument("status", nargs="?", help="for set: todo, doing, blocked or done")
    tk.add_argument("--done-when")
    tk.add_argument("--parent")
    tk.add_argument("--evidence")
    tk.add_argument("--note")
    cr = sub.add_parser("chronicle", help="append a dated line to chronicle.md")
    cr.add_argument("text")
    ht = sub.add_parser("heat", help="files that changed most since the anchor")
    ht.add_argument("--limit", type=int, default=10)
    st = sub.add_parser("stats", help="what the hooks measured")
    st.add_argument("--json", action="store_true")
    pm = sub.add_parser("promote", help="copy an item into your personal lessons file")
    pm.add_argument("id")
    pm.add_argument("--title", help="a more general title for other projects")
    pm.add_argument("--note", help="a line of context to add")
    ls = sub.add_parser("lessons", help="list lessons, or 'pull L-###' into this project")
    ls.add_argument("words", nargs="*")
    sub.add_parser("trust", help="allow this project's probes to run at session start")
    sub.add_parser("migrate", help="upgrade a v3 or v4 install to v5")
    h = sub.add_parser("hook", help="Claude Code hooks")
    h.add_argument("event", choices=["session-start", "pre-compact", "post-compact", "prompt", "stop", "pre-tool"])
    sub.add_parser("version")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd is None:
        parser.print_help()
        return 0
    if args.cmd == "version":
        print(f"loop {VERSION} (protocol v{LOOP_VERSION})")
        return 0
    root = find_root(args.root)
    handlers = {
        "init": cmd_init, "status": cmd_status, "where": cmd_where, "brief": cmd_where, "boot": cmd_boot,
        "check": cmd_check, "next": cmd_next, "add": cmd_add, "retire": cmd_retire, "used": cmd_used,
        "prune": cmd_prune, "compile": cmd_compile, "stamp": cmd_stamp, "verify": cmd_verify,
        "audit": cmd_audit, "note": cmd_note, "eval": cmd_eval, "task": cmd_task, "chronicle": cmd_chronicle,
        "heat": cmd_heat, "stats": cmd_stats, "promote": cmd_promote, "lessons": cmd_lessons,
        "trust": cmd_trust, "migrate": cmd_migrate, "hook": cmd_hook,
    }
    return handlers[args.cmd](root, args)


if __name__ == "__main__":
    sys.exit(main())
