"""Tests for the loop CLI. Run: python3 -m unittest discover -s tests -v"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "loop-engineering" / "scripts"))
import loop  # noqa: E402


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


class LoopTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "proj"
        self.root.mkdir()
        self.user = Path(self.tmp.name) / "user"
        os.environ["LOOP_USER_DIR"] = str(self.user)
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
        os.environ.pop("LOOP_LANE", None)
        os.environ["NO_COLOR"] = "1"
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "t@example.com")
        git(self.root, "config", "user.name", "Test")
        (self.root / "src").mkdir()
        (self.root / "src" / "app.py").write_text("print('hi')\n")
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "initial")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv: str, stdin: str = None) -> tuple:
        buf, err = io.StringIO(), io.StringIO()
        old_stdin = sys.stdin
        if stdin is not None:
            sys.stdin = io.StringIO(stdin)
        try:
            with redirect_stdout(buf), redirect_stderr(err):
                code = loop.main(["--root", str(self.root), *argv])
        finally:
            sys.stdin = old_stdin
        return code, buf.getvalue() + err.getvalue()

    def hook(self, event: str, payload: dict) -> str:
        _code, out = self.run_cli("hook", event, stdin=json.dumps(payload))
        return out.strip()

    @property
    def d(self) -> Path:
        return self.root / "docs" / "loop"

    def state(self) -> dict:
        return json.loads((self.d / "loop.json").read_text())

    def set_state(self, **kw):
        s = self.state()
        s.update(kw)
        (self.d / "loop.json").write_text(json.dumps(s, indent=2))

    def fill_minimal(self):
        """A small, valid v5 install."""
        self.run_cli("init")
        for p in self.d.glob("*.md"):
            if p.name != "PROTOCOL.md":
                p.write_text(p.read_text().replace(loop.UNFILLED + "\n", ""))
        boot = (self.d / "BOOT.md").read_text()
        fills = {
            "## Mission\n": "Ship a tiny demo app that says hi.\n",
            "## What this is\n": "A Python script.\n",
            "## Now\n": "Login works locally.\n",
            "## Last session\n": "Set up the project.\n",
            "## START HERE\n": "T-001: Add login. See D-001, watch TRAP-001.\n",
            "## Blocked by\n": "Nothing.\n",
        }
        for head, body in fills.items():
            boot = boot.replace(head, head + body, 1)
        (self.d / "BOOT.md").write_text(boot)
        (self.d / "decisions.md").write_text("# decisions.md\n\n### D-001: Use SQLite\n\nStatus: ACTIVE\n")
        (self.d / "traps.md").write_text("# traps.md\n\n### TRAP-001: Tests need TZ=UTC\n\nStatus: ACTIVE\n")
        (self.d / "next-steps.md").write_text(
            "# next-steps.md\n\n## START HERE\n\nT-001: Add login. See D-001, watch TRAP-001.\n\n## Queue\n\n### T-001: Add login\nStatus: READY\n")
        (self.d / "codebase-map.md").write_text("# codebase-map.md\n\n## Tree\n\n- `src/app.py`: entry\n\n## Core flows\n\n### F-01: Startup\n")
        self.run_cli("compile")
        self.run_cli("stamp", "--mission-approved")


# --------------------------------------------------------------------------- setup

class TestInit(LoopTestCase):
    def test_init_scaffolds_everything(self):
        code, out = self.run_cli("init", "--local", "--claude")
        self.assertEqual(code, 0)
        for fname, _tier, _b in loop.FILES:
            self.assertTrue((self.d / fname).exists(), fname)
        for sub in ("inbox/open", "inbox/ack", "inbox/resolved", "evidence", ".runtime"):
            self.assertTrue((self.d / sub).is_dir(), sub)
        self.assertEqual((self.d / ".runtime" / ".gitignore").read_text(), "*\n")
        self.assertTrue((self.d / "PROTOCOL.md").exists())
        agents = (self.root / "AGENTS.md").read_text()
        self.assertIn("loop-engineering:start", agents)
        self.assertIn("start the session", agents)
        self.assertIn("@AGENTS.md", (self.root / "CLAUDE.md").read_text())
        self.assertIn("docs/loop/", (self.root / ".gitignore").read_text())
        self.assertEqual(self.state()["loop_version"], "5.0")

    def test_init_is_idempotent_and_never_overwrites(self):
        self.run_cli("init")
        (self.d / "BOOT.md").write_text("custom boot\n")
        (self.root / "AGENTS.md").write_text((self.root / "AGENTS.md").read_text() + "\nTeam rule.\n")
        self.run_cli("init", "--local")
        self.run_cli("init", "--local")
        self.assertEqual((self.d / "BOOT.md").read_text(), "custom boot\n")
        agents = (self.root / "AGENTS.md").read_text()
        self.assertEqual(agents.count("loop-engineering:start"), 1)
        self.assertIn("Team rule.", agents)
        self.assertEqual((self.root / ".gitignore").read_text().count("docs/loop/"), 1)

    def test_existing_claude_md_gets_import(self):
        (self.root / "CLAUDE.md").write_text("# House rules\n")
        self.run_cli("init")
        text = (self.root / "CLAUDE.md").read_text()
        self.assertTrue(text.startswith("@AGENTS.md"))
        self.assertIn("# House rules", text)


# --------------------------------------------------------------------------- checks

class TestCheck(LoopTestCase):
    def test_scaffold_has_warnings_but_no_errors(self):
        self.run_cli("init")
        errors, warnings, _ = loop.run_checks(self.root)
        self.assertEqual(errors, [])
        self.assertTrue(any("scaffold" in w for w in warnings))

    def test_valid_install_passes(self):
        self.fill_minimal()
        code, out = self.run_cli("check")
        self.assertEqual(code, 0, out)
        errors, warnings, _ = loop.run_checks(self.root)
        self.assertEqual(warnings, [], warnings)

    def test_dangling_and_duplicate_ids(self):
        self.fill_minimal()
        with open(self.d / "BOOT.md", "a") as f:
            f.write("\n- D-099: does not exist\n")
        with open(self.d / "decisions.md", "a") as f:
            f.write("\n### D-001: Duplicate\n")
        errors, _, _ = loop.run_checks(self.root)
        self.assertTrue(any("D-099" in e and "never defined" in e for e in errors), errors)
        self.assertTrue(any("D-001 is defined 2 times" in e for e in errors), errors)

    def test_boot_budget(self):
        self.fill_minimal()
        (self.d / "BOOT.md").write_text("x" * (loop.BOOT_BUDGET + 1))
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("over its", out)

    def test_warm_file_budget_is_enforced(self):
        self.fill_minimal()
        (self.d / "progress.md").write_text("# progress.md\n" + "p" * 25000)
        errors, _, _ = loop.run_checks(self.root)
        self.assertTrue(any("progress.md is" in e and "budget" in e for e in errors), errors)
        self.set_state(budgets={"progress.md": 30000})
        errors, _, _ = loop.run_checks(self.root)
        self.assertFalse(any("progress.md is" in e for e in errors), errors)

    def test_secret_detection(self):
        self.fill_minimal()
        fake = "ghp_" + "a1B2" * 9
        with open(self.d / "progress.md", "a") as f:
            f.write(f"\nGITHUB_TOKEN={fake}\n")
        errors, _, _ = loop.run_checks(self.root)
        self.assertTrue(any("GitHub token" in e for e in errors), errors)

    def test_stale_map_path_warning(self):
        self.fill_minimal()
        with open(self.d / "codebase-map.md", "a") as f:
            f.write("\n- `src/removed.py`: gone\n- `src/app.py:main`: still here\n")
        _, warnings, _ = loop.run_checks(self.root)
        joined = " ".join(warnings)
        self.assertIn("src/removed.py", joined)
        self.assertNotIn("src/app.py", joined)

    def test_strict_fails_on_warnings(self):
        self.run_cli("init")
        code, _ = self.run_cli("check", "--strict")
        self.assertEqual(code, 1)

    def test_wake_contract(self):
        self.fill_minimal()
        boot = (self.d / "BOOT.md").read_text().replace("## Blocked by\nNothing.\n", "")
        (self.d / "BOOT.md").write_text(boot)
        errors, _, _ = loop.run_checks(self.root)
        self.assertTrue(any("'## Blocked by'" in e for e in errors), errors)

    def test_mission_approval_and_tampering(self):
        self.fill_minimal()
        _, warnings, _ = loop.run_checks(self.root)
        self.assertFalse(any("Mission" in w for w in warnings), warnings)
        boot = (self.d / "BOOT.md").read_text().replace("says hi", "says hello to everyone")
        (self.d / "BOOT.md").write_text(boot)
        _, warnings, _ = loop.run_checks(self.root)
        self.assertTrue(any("Mission changed" in w for w in warnings), warnings)

    def test_lesson_ladder(self):
        self.fill_minimal()
        self.run_cli("retire", "TRAP-001")
        errors, _, _ = loop.run_checks(self.root)
        self.assertTrue(any("TRAP-001 is FIXED" in e for e in errors), errors)
        self.run_cli("add", "O", "Always export TZ=UTC before running tests")
        (self.d / "traps.md").write_text((self.d / "traps.md").read_text() + "Prevented by: O-001\n")
        errors, _, _ = loop.run_checks(self.root)
        self.assertFalse(any("TRAP-001 is FIXED" in e for e in errors), errors)

    def test_retire_with_prevented_by_passes_the_ladder(self):
        self.fill_minimal()
        self.run_cli("retire", "TRAP-001", "--prevented-by", "test tests/test_tz.py")
        errors, _, _ = loop.run_checks(self.root)
        self.assertFalse(any("TRAP-001" in e for e in errors), errors)

    def test_near_duplicate_warning(self):
        self.fill_minimal()
        self.run_cli("add", "TRAP", "Tests need TZ=UTC set")
        _, warnings, _ = loop.run_checks(self.root)
        self.assertTrue(any("look like duplicates" in w for w in warnings), warnings)

    def test_unproven_verified_lines(self):
        self.fill_minimal()
        (self.d / "progress.md").write_text("# progress.md\n\n## Verified this session\n\n- login works\n- `pytest` -> 3 passed\n")
        _, warnings, _ = loop.run_checks(self.root)
        self.assertTrue(any("1 line(s) under 'Verified" in w for w in warnings), warnings)

    def test_stale_auto_sections_warn(self):
        self.fill_minimal()
        with open(self.d / "orders.md", "a") as f:
            f.write("\n### O-001: Hand-added order\nStatus: ACTIVE\n")
        _, warnings, _ = loop.run_checks(self.root)
        self.assertTrue(any("out of date" in w for w in warnings), warnings)

    def test_commit_trailer_refs(self):
        self.fill_minimal()
        self.run_cli("stamp")
        (self.root / "src" / "x.py").write_text("x = 1\n")
        git(self.root, "add", "src/x.py")
        git(self.root, "commit", "-qm", "work", "-m", "Loop-Refs: T-001, D-404")
        errors, _, _ = loop.run_checks(self.root)
        self.assertTrue(any("D-404" in e and "Loop-Refs" in e for e in errors), errors)
        self.assertFalse(any("T-001" in e and "Loop-Refs" in e for e in errors), errors)

    def test_v5_rules_are_only_warnings_before_migrating(self):
        self.fill_minimal()
        self.run_cli("retire", "TRAP-001")
        self.set_state(loop_version="4.0")
        errors, warnings, _ = loop.run_checks(self.root)
        self.assertFalse(any("TRAP-001" in e for e in errors), errors)
        self.assertTrue(any("TRAP-001 is FIXED" in w for w in warnings), warnings)

    def test_v4_install_is_told_to_migrate(self):
        self.fill_minimal()
        self.set_state(loop_version="4.0")
        _, warnings, _ = loop.run_checks(self.root)
        self.assertTrue(any("loop migrate" in w for w in warnings), warnings)


# --------------------------------------------------------------------------- adding and compiling memory

class TestAddAndCompile(LoopTestCase):
    def test_next_ids(self):
        self.fill_minimal()
        self.assertEqual(loop.next_id(self.root, "D"), "D-002")
        self.assertEqual(loop.next_id(self.root, "trap"), "TRAP-002")
        self.assertEqual(loop.next_id(self.root, "F"), "F-02")
        self.assertEqual(loop.next_id(self.root, "Q"), "Q-001")
        self.assertEqual(loop.next_id(self.root, "O"), "O-001")
        self.assertEqual(loop.next_id(self.root, "E"), "E-001")
        self.assertEqual(loop.next_id(self.root, "T-001"), "T-001.1")

    def test_add_puts_items_where_they_belong_and_compiles_boot(self):
        self.fill_minimal()
        code, out = self.run_cli("add", "O", "Run the tests before every commit")
        self.assertEqual(code, 0, out)
        self.run_cli("add", "X", "Alberta privacy law is POPA and ATIA", "--field", "Never=cite FOIP")
        self.run_cli("add", "Q", "Which payment provider?", "--field", "Blocks=T-001")
        self.run_cli("add", "T", "Login form", "--parent", "T-001")
        boot = (self.d / "BOOT.md").read_text()
        self.assertIn("- O-001: Run the tests before every commit", boot)
        self.assertIn("X-001: Alberta privacy law is POPA and ATIA (never: cite FOIP)", boot)
        self.assertIn("Q-001: Which payment provider? (blocks T-001)", boot)
        progress = (self.d / "progress.md").read_text()
        self.assertLess(progress.index("## Open questions"), progress.index("### Q-001"))
        self.assertLess(progress.index("### Q-001"), progress.index("## Changed this session"))
        self.assertIn("### T-001.1: Login form", (self.d / "next-steps.md").read_text())
        errors, _, _ = loop.run_checks(self.root)
        self.assertEqual(errors, [])

    def test_overrides_and_orders_come_before_everything_else(self):
        self.fill_minimal()
        self.run_cli("add", "O", "Never push to main")
        boot = (self.d / "BOOT.md").read_text()
        self.assertLess(boot.index("## Overrides"), boot.index("## What this is"))
        self.assertLess(boot.index("## Standing orders"), boot.index("## What this is"))

    def test_used_counts_rank_the_trap_headlines(self):
        self.fill_minimal()
        for i in range(8):
            self.run_cli("add", "TRAP", f"Distinct trap number {i} about subsystem {chr(65 + i)}{i * 7}")
        self.run_cli("used", "TRAP-002+", "TRAP-002+", "TRAP-003-")
        block = (self.d / "BOOT.md").read_text().split("<!-- loop:auto:traps -->")[1].split("<!-- /loop:auto:traps -->")[0]
        lines = [l for l in block.strip().splitlines() if l.startswith("- TRAP")]
        self.assertEqual(lines[0][:10], "- TRAP-002")
        self.assertEqual(len(lines), 6)
        self.assertIn("more in traps.md", block)
        self.assertNotIn("TRAP-003:", block)

    def test_compile_trims_lists_to_fit_the_budget(self):
        self.fill_minimal()
        for i in range(12):
            self.run_cli("add", "D", f"Decision {i} " + "with a long explanation " * 6 + str(i))
        self.set_state(boot_char_budget=len((self.d / "BOOT.md").read_text()) + 400)
        self.run_cli("compile")
        self.assertLessEqual(len((self.d / "BOOT.md").read_text()), self.state()["boot_char_budget"])

    def test_retire_and_supersede(self):
        self.fill_minimal()
        self.run_cli("add", "D", "Use Postgres")
        self.run_cli("retire", "D-001", "--by", "D-002", "--reason", "needed concurrency")
        text = (self.d / "decisions.md").read_text()
        self.assertIn("SUPERSEDED BY D-002", text)
        self.assertIn("### D-001: Use SQLite", text, "retiring never deletes")
        self.assertNotIn("D-001: Use SQLite", (self.d / "BOOT.md").read_text())

    def test_prune_suggests_harmful_and_idle_items(self):
        self.fill_minimal()
        self.run_cli("add", "O", "Old rule nobody uses")
        self.run_cli("used", "D-001-")
        self.set_state(session=20)
        cands = dict(loop.prune_candidates(self.root, self.state()))
        self.assertIn("D-001", cands)
        self.assertIn("O-001", cands)
        self.assertIn("never used", cands["O-001"])


# --------------------------------------------------------------------------- stamp, drift, where, next

class TestStampAndStatus(LoopTestCase):
    def test_stamp_and_drift(self):
        self.fill_minimal()
        code, _ = self.run_cli("stamp", "--agent", "test-model")
        self.assertEqual(code, 0)
        state = self.state()
        self.assertEqual(state["session"], 1)
        self.assertEqual(state["agent"], "test-model")
        self.assertEqual(state["git_anchor"], git(self.root, "rev-parse", "--short", "HEAD"))
        self.assertIn("Session closed by test-model", (self.d / "chronicle.md").read_text())
        (self.root / "src" / "new.py").write_text("x = 1\n")
        git(self.root, "add", "src/new.py")
        git(self.root, "commit", "-qm", "teammate change")
        dr = loop.drift(self.root, state["git_anchor"])
        self.assertEqual(len(dr["commits"]), 1)
        self.assertIn("teammate change", loop.drift_text(dr))

    def test_freshness_tracks_warm_files_that_stop_moving(self):
        self.fill_minimal()
        self.run_cli("stamp")
        for i in range(3):
            (self.root / "src" / f"f{i}.py").write_text("x = 1\n")
            git(self.root, "add", ".")
            git(self.root, "commit", "-qm", f"change {i}")
            self.run_cli("stamp")
        _, warnings, _ = loop.run_checks(self.root)
        self.assertTrue(any("codebase-map.md hasn't changed in 3 sessions" in w for w in warnings), warnings)

    def test_where_is_plain_english(self):
        self.fill_minimal()
        code, out = self.run_cli("where")
        self.assertEqual(code, 0)
        self.assertIn("Mission: Ship a tiny demo app", out)
        self.assertIn("Next: T-001: Add login", out)
        self.assertIn("Waiting on you: nothing", out)

    def test_next_without_prefix_shows_the_work(self):
        self.fill_minimal()
        code, out = self.run_cli("next")
        self.assertIn("START HERE", out)
        self.assertIn("T-001", out)
        code, out = self.run_cli("next", "D")
        self.assertEqual(out.strip(), "D-002")

    def test_status_dashboard_runs(self):
        self.fill_minimal()
        code, out = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("what it remembers", out)
        self.assertIn("proof", out)

    def test_chronicle(self):
        self.fill_minimal()
        self.run_cli("chronicle", "Shipped the login page")
        self.assertIn("Shipped the login page", (self.d / "chronicle.md").read_text())


# --------------------------------------------------------------------------- proof: verify, tasks, audit, notes, eval

class TestProof(LoopTestCase):
    def test_verify_writes_evidence_and_scrubs_secrets(self):
        self.fill_minimal()
        fake = "ghp_" + "Z9y8" * 9
        self.set_state(verify={"tests": f"{sys.executable} -c \"print('3 passed {fake}')\""})
        code, out = self.run_cli("verify")
        self.assertEqual(code, 0, out)
        ev = (self.d / "evidence" / "E-001.md").read_text()
        self.assertIn("Result: PASS", ev)
        self.assertIn("3 passed", ev)
        self.assertNotIn(fake, ev)
        self.assertIn("Last proof: E-001 PASS", (self.d / "BOOT.md").read_text())

    def test_verify_failure_exits_nonzero(self):
        self.fill_minimal()
        code, _ = self.run_cli("verify", "--cmd", f"{sys.executable} -c \"import sys; sys.exit(3)\"")
        self.assertEqual(code, 1)
        self.assertIn("Result: FAIL", (self.d / "evidence" / "E-001.md").read_text())

    def test_verify_with_nothing_declared(self):
        self.fill_minimal()
        code, out = self.run_cli("verify")
        self.assertEqual(code, 1)
        self.assertIn("Nothing to run", out)

    def test_tasks_need_evidence_and_keep_their_titles(self):
        self.fill_minimal()
        self.run_cli("task", "add", "Wire login", "--done-when", "pytest tests/test_login.py passes")
        code, out = self.run_cli("task", "set", "T-002", "done")
        self.assertEqual(code, 1)
        self.run_cli("verify", "--cmd", "true")
        code, _ = self.run_cli("task", "set", "T-002", "done", "--evidence", "E-001")
        self.assertEqual(code, 0)
        data = json.loads((self.d / "tasks.json").read_text())
        data["tasks"][0]["done_when"] = "it compiles"
        (self.d / "tasks.json").write_text(json.dumps(data))
        errors, _, _ = loop.run_checks(self.root)
        self.assertTrue(any("edited by hand" in e for e in errors), errors)

    def test_audit_round_trip(self):
        self.fill_minimal()
        code, out = self.run_cli("audit", "packet")
        self.assertEqual(code, 0)
        packet = (self.d / ".runtime" / "audit-packet.md").read_text()
        self.assertIn("independent auditor", packet)
        self.assertIn("FM-3.2", packet)
        reply = self.root / "reply.md"
        reply.write_text("Notes first.\n### A-NEW: Handler swallows errors\nSeverity: high | Mode: FM-3.2 | Where: src/app.py:1\n"
                         "Evidence: bare except\nFix: re-raise\n\n### A-NEW: No logout test\nSeverity: low\nEvidence: none\nFix: add\n")
        self.run_cli("audit", "import", str(reply), "--by", "gemini")
        audits = (self.d / "audits.md").read_text()
        self.assertIn("### A-001: Handler swallows errors", audits)
        self.assertIn("### A-002: No logout test", audits)
        _, warnings, _ = loop.run_checks(self.root)
        self.assertTrue(any("critical or high audit" in w for w in warnings), warnings)
        code, out = self.run_cli("audit", "resolve", "A-001", "refuted")
        self.assertEqual(code, 1, "refuting needs evidence")
        self.run_cli("verify", "--cmd", "true")
        code, out = self.run_cli("audit", "resolve", "A-001", "fixed", "--evidence", "E-001")
        self.assertEqual(code, 0, out)
        errors, warnings, _ = loop.run_checks(self.root)
        self.assertEqual(errors, [])
        self.assertFalse(any("critical or high audit" in w for w in warnings), warnings)
        code, out = self.run_cli("audit", "list", "--by-mode")
        self.assertIn("FM-3.2", out)

    def test_hand_closed_finding_without_evidence_is_an_error(self):
        self.fill_minimal()
        (self.d / "audits.md").write_text("# audits.md\n\n### A-001: Thing\nStatus: REFUTED | Severity: low\nEvidence: it was fine\n")
        errors, _, _ = loop.run_checks(self.root)
        self.assertTrue(any("A-001 is REFUTED without evidence" in e for e in errors), errors)

    def test_notes_lifecycle(self):
        self.fill_minimal()
        self.run_cli("note", "add", "Map misses payments", "--by", "watcher")
        self.assertTrue((self.d / "inbox" / "open" / "N-001.md").exists())
        self.assertIn("1 open note(s)", (self.d / "BOOT.md").read_text())
        self.run_cli("note", "ack", "N-001")
        self.assertTrue((self.d / "inbox" / "ack" / "N-001.md").exists())
        self.run_cli("note", "resolve", "N-001", "--note", "added F-02")
        self.assertTrue((self.d / "inbox" / "resolved" / "N-001.md").exists())
        self.assertFalse((self.d / "inbox" / "ack" / "N-001.md").exists())
        self.assertNotIn("open note", (self.d / "BOOT.md").read_text())

    def test_eval_packet_grade_and_decay_warning(self):
        self.fill_minimal()
        self.run_cli("add", "G", "What is the first task?", "--field", "Answer=T-001", "--field", "Match=contains")
        self.run_cli("add", "G", "Which database?", "--field", "Answer=SQLite | sqlite3", "--field", "Match=any")
        self.run_cli("add", "G", "Why SQLite?", "--field", "Answer=simple", "--field", "Match=judge")
        self.run_cli("eval", "packet")
        packet = (self.d / ".runtime" / "eval-packet.md").read_text()
        self.assertIn("G-001: What is the first task?", packet)
        self.assertNotIn("Answer=", packet)
        self.assertNotIn("T-001: Add login. See", packet.split("## Project memory")[0])
        good = self.root / "a1.md"
        good.write_text("G-001: Start with T-001\nG-002: sqlite\nG-003: it's simple\n")
        self.run_cli("eval", "grade", str(good), "--judge", "G-003=1", "--by", "haiku")
        bad = self.root / "a2.md"
        bad.write_text("G-001: unknown\nG-002: postgres\n")
        self.run_cli("eval", "grade", str(bad), "--by", "haiku")
        hist = self.state()["eval_history"]
        self.assertEqual(hist[0]["score"], 3.0)
        self.assertEqual(hist[1]["score"], 0.0)
        self.assertEqual(hist[1]["pending"], ["G-003"])
        _, warnings, _ = loop.run_checks(self.root)
        self.assertTrue(any("quiz score dropped" in w for w in warnings), warnings)


# --------------------------------------------------------------------------- lessons, probes, profiles, heat

class TestAcrossProjects(LoopTestCase):
    def test_promote_and_pull_a_lesson(self):
        self.fill_minimal()
        self.run_cli("promote", "TRAP-001", "--title", "Pin the timezone in tests")
        lessons = (self.user / "lessons.md").read_text()
        self.assertIn("### L-001: Pin the timezone in tests", lessons)
        code, out = self.run_cli("lessons", "timezone")
        self.assertIn("L-001", out)
        self.run_cli("lessons", "pull", "L-001")
        traps = (self.d / "traps.md").read_text()
        self.assertIn("### TRAP-002: Pin the timezone in tests", traps)
        self.assertIn("From lesson: L-001", traps)
        errors, _, _ = loop.run_checks(self.root)
        self.assertEqual(errors, [])

    def test_probes_need_trust(self):
        self.fill_minimal()
        self.set_state(probes=[{"name": "echo", "cmd": "echo hello-from-probe"}])
        packet = loop.boot_packet(self.root, self.state(), None, probes=True)
        self.assertIn("skipped", packet)
        self.assertNotIn("hello-from-probe", packet)
        self.run_cli("trust")
        packet = loop.boot_packet(self.root, self.state(), None, probes=True)
        self.assertIn("hello-from-probe", packet)
        self.set_state(probes=[{"name": "echo", "cmd": "echo changed"}])
        packet = loop.boot_packet(self.root, self.state(), None, probes=True)
        self.assertNotIn("changed", packet.split("Live probes")[-1].replace("probes changed", ""))

    def test_profiles_drop_and_add_sections(self):
        self.fill_minimal()
        boot = (self.d / "BOOT.md").read_text().replace("## Stack and commands\n", "## Stack and commands\nPython 3.12\n")
        (self.d / "BOOT.md").write_text(boot)
        (self.d / "system-design.md").write_text("# s\n\n## Current position\nPhase 2 of 3.\n\n## Phases\n- [x] one\n")
        code, out = self.run_cli("boot", "--profile", "strategic", "--no-probes")
        self.assertNotIn("Python 3.12", out)
        self.assertIn("Phase 2 of 3.", out)
        self.assertIn("Ship a tiny demo app", out, "the mission is never dropped")

    def test_heat_ranks_files(self):
        self.fill_minimal()
        self.run_cli("stamp")
        for i in range(3):
            (self.root / "src" / "app.py").write_text(f"print({i})\n")
            git(self.root, "commit", "-qam", f"edit {i}")
        rows = loop.heat(self.root, self.state()["git_anchor"])
        self.assertEqual(rows[0][0], "src/app.py")
        self.assertEqual(rows[0][1], 3)


# --------------------------------------------------------------------------- hooks

class TestHooks(LoopTestCase):
    def test_session_start_injects_compiled_boot_without_markers(self):
        self.fill_minimal()
        self.run_cli("add", "O", "Never push to main")
        data = json.loads(self.hook("session-start", {"source": "startup"}))
        ctx = data["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(data["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("O-001: Never push to main", ctx)
        self.assertNotIn("<!--", ctx)
        self.assertIn("loaded on: startup", ctx)
        self.assertTrue((self.d / ".runtime" / "session.json").exists())

    def test_session_start_stays_under_the_cap(self):
        self.fill_minimal()
        (self.d / "BOOT.md").write_text("# BOOT\n" + "y" * 20000)
        ctx = json.loads(self.hook("session-start", {"source": "compact"}))["hookSpecificOutput"]["additionalContext"]
        self.assertLessEqual(len(ctx), 10000)
        self.assertIn("cut to fit", ctx)

    def test_hooks_are_silent_when_not_installed(self):
        for event, payload in (("session-start", {}), ("pre-compact", {}), ("stop", {}),
                               ("post-compact", {"compact_summary": "x"}),
                               ("prompt", {"prompt": "please refactor the parser"})):
            self.assertEqual(self.hook(event, payload), "", event)

    def test_compaction_keeps_orders_and_reports_losses(self):
        self.fill_minimal()
        self.run_cli("add", "O", "Run the tests before every commit")
        self.run_cli("add", "X", "Use POPA, not FOIP")
        out = self.hook("pre-compact", {"trigger": "auto"})
        self.assertIn("O-001: Run the tests before every commit", out)
        self.assertIn("X-001: Use POPA, not FOIP", out)
        self.assertIn("word for word", out)
        self.hook("post-compact", {"trigger": "auto", "compact_summary": "Kept X-001 about POPA. Working on login."})
        self.assertEqual(loop.last_lost_orders(self.root), ["O-001"])
        ctx = json.loads(self.hook("session-start", {"source": "compact"}))["hookSpecificOutput"]["additionalContext"]
        self.assertIn("restored here: O-001", ctx)
        s = loop.compute_stats(self.root)
        self.assertEqual((s["orders_kept"], s["orders_checked"], s["compactions"]), (1, 2, 1))

    def test_title_match_counts_as_kept(self):
        self.fill_minimal()
        self.run_cli("add", "O", "Run the tests before every commit")
        self.hook("post-compact", {"compact_summary": "Remember: run the tests before every commit."})
        self.assertEqual(loop.last_lost_orders(self.root), [])

    def test_phrases(self):
        cases = {
            "start the session": ("start", ""),
            "Start the session. Today I want to fix the login bug": ("start", "Today I want to fix the login bug"),
            "ok let's begin the session": ("start", ""),
            "end the session": ("end", ""),
            "close the session please": ("end", "please"),
            "wrap up": ("end", ""),
            "done for today": ("end", ""),
            "save progress": ("save", ""),
            "where are we?": ("where", "?"),
            "what's next": ("next", ""),
            "remember this: deploys happen on Fridays": ("remember", "deploys happen on Fridays"),
            "never use FOIP": ("never", "use FOIP"),
            "prove it": ("prove", ""),
            "get a second opinion": ("audit", ""),
            "test your memory": ("quiz", ""),
            "install loop engineering": ("install", ""),
        }
        for text, (intent, rest) in cases.items():
            got = loop.detect_intent(text)
            self.assertEqual(got[0], intent, text)
            self.assertEqual(got[1].strip("?"), rest.strip("?"), text)
        for text in ("please start a new feature for sessions", "Can you explain how the session cookie works?",
                     "I think we should never have used Redis here", "the status page is broken"):
            self.assertIsNone(loop.detect_intent(text)[0], text)

    def test_prompt_hook_adds_live_context(self):
        self.fill_minimal()
        out = json.loads(self.hook("prompt", {"prompt": "where are we?"}))
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("Mission: Ship a tiny demo app", ctx)
        out = json.loads(self.hook("prompt", {"prompt": "Start the session, I want to add logout today"}))
        self.assertIn("I want to add logout today", out["hookSpecificOutput"]["additionalContext"])
        out = json.loads(self.hook("prompt", {"prompt": "never push on Fridays"}))
        self.assertIn("never push on Fridays", out["hookSpecificOutput"]["additionalContext"])

    def test_stop_holds_an_unfinished_closeout_once_per_turn(self):
        self.fill_minimal()
        self.hook("session-start", {"source": "startup"})
        self.assertEqual(self.hook("stop", {}), "", "no close requested, nothing to do")
        self.hook("prompt", {"prompt": "end the session"})
        out = json.loads(self.hook("stop", {}))
        self.assertEqual(out["decision"], "block")
        self.assertIn("isn't stamped", out["reason"])
        self.assertEqual(self.hook("stop", {"stop_hook_active": True}), "")
        self.run_cli("stamp", "--agent", "test")
        self.assertEqual(self.hook("stop", {}), "")
        self.assertIsNone(loop.session_rt(self.root).get("closing"))

    def test_strict_mode_nudges_once_when_code_moves_but_memory_doesnt(self):
        self.fill_minimal()
        self.set_state(strict=True)
        self.hook("session-start", {"source": "startup"})
        (self.root / "src" / "app.py").write_text("print('changed')\n")
        out = json.loads(self.hook("stop", {}))
        self.assertEqual(out["decision"], "block")
        self.assertIn("Strict mode", out["reason"])
        self.assertEqual(self.hook("stop", {}), "", "only once per session")

    def test_strict_mode_off_by_default(self):
        self.fill_minimal()
        self.hook("session-start", {"source": "startup"})
        (self.root / "src" / "app.py").write_text("print('changed')\n")
        self.assertEqual(self.hook("stop", {}), "")

    def test_pre_tool_protects_evidence_runtime_and_lanes(self):
        self.fill_minimal()
        deny = lambda p: json.loads(self.hook("pre-tool", {"tool_name": "Write", "tool_input": {"file_path": p},
                                                           "cwd": str(self.root)}))
        self.assertEqual(deny("docs/loop/evidence/E-009.md")["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(deny("docs/loop/.runtime/events.jsonl")["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(self.hook("pre-tool", {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "src/app.py")}}), "")
        self.assertEqual(self.hook("pre-tool", {"tool_name": "Bash", "tool_input": {"command": "ls"}}), "")
        self.set_state(lanes={"auditor": ["audits.md", "inbox/**"]})
        os.environ["LOOP_LANE"] = "auditor"
        try:
            self.assertEqual(deny("docs/loop/BOOT.md")["hookSpecificOutput"]["permissionDecision"], "deny")
            self.assertEqual(self.hook("pre-tool", {"tool_name": "Edit", "tool_input": {"file_path": "docs/loop/audits.md"},
                                                    "cwd": str(self.root)}), "")
        finally:
            os.environ.pop("LOOP_LANE", None)

    def test_a_broken_hook_never_breaks_the_session(self):
        self.fill_minimal()
        (self.d / "loop.json").write_text("{not json")
        code, _ = self.run_cli("hook", "stop", stdin="{}")
        self.assertEqual(code, 0)


# --------------------------------------------------------------------------- migration

class TestMigrate(LoopTestCase):
    def test_v3_migration_goes_straight_to_v5(self):
        self.d.mkdir(parents=True)
        for name in ("prompt.md", "progress.md", "codebase-map.md", "decisions.md", "next-steps.md", "how-it-works.md"):
            (self.d / name).write_text(f"# {name}\n")
        (self.d / "system-design.md").write_text("| # | Date |\n| 1 | x |\n| 4 | y |\n")
        code, out = self.run_cli("migrate")
        self.assertEqual(code, 0)
        for f in ("BOOT.md", "traps.md", "orders.md", "overrides.md", "eval.md"):
            self.assertTrue((self.d / f).exists(), f)
        state = self.state()
        self.assertEqual(state["session"], 4)
        self.assertEqual(state["loop_version"], "5.0")
        self.assertTrue((self.d / "prompt.md").exists(), "migration must not delete prompt.md")

    def test_v4_migration_keeps_content_and_adds_v5_sections(self):
        self.d.mkdir(parents=True)
        v4_boot = ("# BOOT: demo\n\nSession 7 | Updated 2026-11-11 | Loop v4.0 | Anchor abc1234\n\n"
                   "## What this is\nA demo.\n\n## Operator\nRehaan.\n\n## Stack and commands\nPython.\n\n"
                   "## Status\nLogin works.\n\n## START HERE\nT-001: Add logout.\n\n## Traps (headlines)\n- TRAP-001: TZ\n\n"
                   "## Key decisions (headlines)\n- D-001: SQLite\n\n## Where things are\n- progress.md\n\n## Rules for this session\n- Verify.\n")
        (self.d / "BOOT.md").write_text(v4_boot)
        for name in ("progress.md", "codebase-map.md", "system-design.md", "how-it-works.md"):
            (self.d / name).write_text(f"# {name}\n")
        (self.d / "next-steps.md").write_text("# n\n\n## START HERE\nT-001: Add logout.\n\n## Queue\n\n### T-001: Add logout\n")
        (self.d / "decisions.md").write_text("# d\n\n### D-001: Use SQLite\nStatus: ACTIVE\n")
        (self.d / "traps.md").write_text("# t\n\n### TRAP-001: Tests need TZ=UTC\nStatus: ACTIVE\n")
        (self.d / "loop.json").write_text(json.dumps({"loop_version": "4.0", "project": "demo", "session": 7,
                                                      "git_anchor": None, "boot_char_budget": 8000}))
        code, out = self.run_cli("migrate")
        self.assertEqual(code, 0, out)
        boot = (self.d / "BOOT.md").read_text()
        for name in loop.WAKE_SECTIONS:
            self.assertIsNotNone(loop.section(boot, name), name)
        self.assertIn("Loop v5.0", boot)
        self.assertIn("## Now\nLogin works.", boot)
        self.assertIn("A demo.", boot)
        self.assertIn("- TRAP-001: Tests need TZ=UTC", boot)
        self.assertIn("<!-- loop:auto:orders -->", boot)
        self.assertLess(boot.index("## Mission"), boot.index("## What this is"))
        state = self.state()
        self.assertEqual((state["loop_version"], state["session"]), ("5.0", 7))
        self.assertIn("usage", state)
        errors, _, _ = loop.run_checks(self.root)
        self.assertEqual(errors, [])
        code, out = self.run_cli("migrate")
        self.assertIn("Already on v5", out)


# --------------------------------------------------------------------------- repo hygiene

class TestRepo(unittest.TestCase):
    def test_root_copy_matches_skill_protocol(self):
        root_copy = (ROOT / "LOOP_ENGINEERING.md").read_text(encoding="utf-8")
        skill_copy = (ROOT / "skills" / "loop-engineering" / "PROTOCOL.md").read_text(encoding="utf-8")
        self.assertEqual(root_copy, skill_copy, "LOOP_ENGINEERING.md must be an exact copy of skills/loop-engineering/PROTOCOL.md")

    def test_no_em_dashes_anywhere_we_write(self):
        for p in list(ROOT.glob("*.md")) + list((ROOT / "skills").rglob("*")) + list((ROOT / "commands").glob("*.md")) + [ROOT / "install.sh"]:
            if p.is_file() and p.suffix in (".md", ".py", ".json", ".sh"):
                self.assertNotIn(chr(0x2014), p.read_text(encoding="utf-8"), p.name)

    def test_hooks_file_wires_every_event(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
        for event in ("SessionStart", "PreCompact", "PostCompact", "UserPromptSubmit", "Stop", "PreToolUse"):
            self.assertIn(event, hooks, event)

    def test_versions_agree(self):
        plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(plugin["version"], loop.VERSION)
        self.assertIn(f'version: "{loop.VERSION}"', (ROOT / "skills" / "loop-engineering" / "SKILL.md").read_text())


if __name__ == "__main__":
    unittest.main()
