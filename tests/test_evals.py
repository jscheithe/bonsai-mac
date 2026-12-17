import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import FAKE_KILO, IsolatedTest, flat

import bonsai.evals.analyze  # noqa: F401  (loads each part of the package)
import bonsai.evals.authoring  # noqa: F401
import bonsai.evals.clean  # noqa: F401
import bonsai.evals.collection  # noqa: F401
import bonsai.evals.report  # noqa: F401
import bonsai.evals.run  # noqa: F401
from bonsai import evals, kilo, preflight
from bonsai.config import Settings
from bonsai.sandbox import Sandbox


def run_plain(self, command, cwd, timeout, extra_env=None):
    """Stand-in for Sandbox.run in tests that are not about the sandbox itself."""
    res = subprocess.run(command, shell=True, cwd=cwd, env=dict(os.environ, **(extra_env or {})),
                         capture_output=True, text=True, timeout=timeout)
    return res.returncode, res.stdout + res.stderr


class _EvalBase(IsolatedTest):
    def setUp(self):
        super().setUp()
        src = self.tmp / "src"
        src.mkdir()
        git = ["git", "-C", str(src), "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run(["git", "init", "-q", str(src)], check=True)
        (src / "README").write_text("base\n")
        subprocess.run(git + ["add", "-A"], check=True)
        subprocess.run(git + ["commit", "-qm", "base"], check=True)
        commit = subprocess.run(git + ["rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True).stdout.strip()
        self.root = self.tmp / "evals"
        problem = self.root / "problems" / "hello"
        problem.mkdir(parents=True)
        (self.root / "runs").mkdir()
        (problem / "PROMPT.md").write_text("Write hello.txt\n")
        (problem / "problem.json").write_text(json.dumps({
            "description": "test", "repo": str(src), "commit": commit, "allowed_files": ["hello.txt"],
            "checks": [{"name": "has hello", "run": "grep -q hello hello.txt"},
                       {"name": "problem dir visible",
                        "run": "test -f \"$PROBLEM_DIR/PROMPT.md\""}],
        }))
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "kilo").symlink_to(FAKE_KILO)
        FAKE_KILO.chmod(0o755)
        self._path = os.environ["PATH"]
        os.environ["PATH"] = f"{bin_dir}:{self._path}"
        os.environ["FAKE_KILO_SCRIPT"] = str(self.tmp / "script.json")
        (self.tmp / "script.json").write_text(json.dumps([{
            "shell": [f"echo hello > hello.txt && echo {self.home}/secret > notes.txt"],
            "events": [{"type": "text", "part": {"type": "text", "text": f"wrote {self.home}/x"}},
                       {"type": "step_finish", "part": {"tokens": {"total": 900, "input": 800, "output": 100}}}],
        }]))
        settings = Settings.load()
        kilo.write_provider(settings)
        kilo.install_agent_files(settings)
        for p in (mock.patch.object(preflight, "ensure_server"),
                  mock.patch.object(Sandbox, "verify", return_value=[]),
                  mock.patch.object(Sandbox, "kind", new_callable=mock.PropertyMock, return_value="test"),
                  mock.patch.object(Sandbox, "run", run_plain)):
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        os.environ["PATH"] = self._path
        os.environ.pop("FAKE_KILO_SCRIPT", None)
        super().tearDown()


class EvalTests(_EvalBase):
    def test_single_run_collects_scrubbed_artifacts(self):
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        self.assertEqual(rc, 0, out)
        rdir = next((self.root / "runs").iterdir())
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual(info["status"], "complete")
        self.assertEqual(info["changed_files"], ["hello.txt", "notes.txt"])
        self.assertEqual(info["outside_allowed"], ["notes.txt"])
        self.assertTrue(all(c["passed"] for c in info["checks"]))
        self.assertEqual(info["metrics"]["sessions"], 1)
        self.assertEqual(info["metrics"]["context_full"], 0)
        self.assertGreaterEqual(info["metrics"]["startup_seconds"], 0)
        self.assertEqual(info["hidden_access"], [])
        patch = (rdir / "changes.patch").read_text()
        self.assertIn("+hello", patch)
        self.assertIn("~/secret", patch)              # $HOME scrubbed
        self.assertNotIn(str(self.home), patch)
        self.assertNotIn(str(self.home), (rdir / "logs/iter-01.jsonl").read_text())
        report = (rdir / "report.md").read_text()
        self.assertIn("| has hello | pass |", report)
        self.assertNotIn("ended at full context", report)   # single mode: compaction is the measurement
        self.assertIn("outside the allowed files", report)
        # the working copy keeps its own history for the agent's commits
        log = subprocess.run(["git", "-C", str(rdir / "repo"), "log", "--format=%s"], capture_output=True,
                             text=True).stdout
        self.assertIn("eval: final working tree", log)

        # list / resolve / analyze bundle
        rc, out = self.capture(evals.collection.list_runs, self.root)
        self.assertIn("2/2 pass", out)
        self.assertEqual(evals.collection.resolve_run(self.root, "single"), rdir)
        rc, out = self.capture(evals.analyze.analyze, self.root, rdir.name)
        bundle = (rdir / "analysis-prompt.md").read_text()
        self.assertIn("## Patch", bundle)
        self.assertIn("Write hello.txt", bundle)
        self.assertIn("## Session facts", bundle)
        self.assertIn("- iter-01 · single · ", bundle)
        self.assertIn("general (it would help on any project)", bundle)

    def test_session_facts_count_checkpoints_refusals_and_stray_files(self):
        rdir = self.tmp / "run"
        (rdir / "logs").mkdir(parents=True)
        tool = lambda tool, inp, out="": {"type": "tool_use", "part": {"tool": tool, "state": {
            "status": "completed", "input": inp, "output": out}}}
        finish = lambda total: {"type": "step_finish", "part": {"tokens": {"total": total}}}
        evs = [finish(9000), tool("bash", {"command": "bonsai checkpoint --task T1 --next go"}),
               finish(20000), tool("write", {"path": "/tmp/x.c"}, "EPERM: operation not permitted"),
               tool("write", {"path": "smoke.c"}), tool("edit", {"path": "parson.c"}),
               {"type": "reasoning", "part": {"text": "draft … Enough planning. Produce the final answer now."}},
               finish(43000)]
        (rdir / "logs" / "iter-02.jsonl").write_text("".join(json.dumps(e) + "\n" for e in evs))
        (rdir / "logs" / "iterations.jsonl").write_text(json.dumps(
            {"n": 2, "task": "T1", "context_full": True, "nudged": True}) + "\n")
        facts = evals.analyze.session_facts(rdir, ["parson.c", "tests.c"])
        self.assertIn("iter-02 · T1 · ended: context full", facts)
        self.assertIn("in-progress checkpoints at 9.0K", facts)
        self.assertIn("not marked done", facts)
        self.assertIn("budget cut-offs 1", facts)
        self.assertIn("refused tool calls 1", facts)
        self.assertIn("told the context was nearly full", facts)
        self.assertIn("wrote outside the allowed files: smoke.c", facts)
        self.assertNotIn("x.c", facts)

    def test_report_all_writes_missing_reports(self):
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        self.assertEqual(rc, 0, out)
        done = next((self.root / "runs").iterdir())
        live = self.root / "runs" / "2026-01-01-hello-multi-long"     # status running: left alone
        live.mkdir()
        (live / "run.json").write_text(json.dumps({"id": live.name, "problem": "hello", "status": "running",
                                                   "pid": os.getpid()}))   # its process lives
        bad = self.root / "runs" / "2026-01-02-hello-broken"
        bad.mkdir()
        (bad / "run.json").write_text("{not json")

        rc, out = self.capture(evals.report.report_all, self.root)          # done has a report: nothing to do
        self.assertEqual(rc, 1, out)                                  # the broken run.json is reported
        self.assertIn("every finished run already has a report", out)
        self.assertIn("--force rewrites", out)
        self.assertIn(f"bonsai eval report {live.name}", flat(out))
        self.assertIn(bad.name, out)

        bad.joinpath("run.json").unlink()                             # not a run any more
        (done / "report.md").unlink()
        rc, out = self.capture(evals.report.report_all, self.root)
        self.assertEqual(rc, 0, out)
        self.assertIn("reported 1 run, 1 with every check passing", out)
        self.assertTrue((done / "report.md").exists())
        self.assertFalse((live / "report.md").exists())

        (done / "report.md").write_text("stale")
        rc, out = self.capture(evals.report.report_all, self.root, force=True)
        self.assertEqual(rc, 0, out)
        self.assertIn("| has hello | pass |", (done / "report.md").read_text())

        with mock.patch.object(Sandbox, "verify", return_value=["no sandbox here"]):
            rc, out = self.capture(evals.report.report_all, self.root, force=True)
        self.assertEqual(rc, 1)
        self.assertIn("stopped before the other runs", out)

    def test_report_arguments(self):
        from bonsai import cli
        rc, out = self.capture(cli.main, ["eval", "--evals", str(self.root), "report"])
        self.assertEqual(rc, 0, out)                                  # nothing named: every run, and the page
        self.assertTrue((self.root / "runs" / "README.md").exists())
        for argv, msg in ((["eval", "--evals", str(self.root), "report", "x", "--force"],
                           "--force goes with reporting every run"),):
            rc, out = self.capture(cli.main, argv)
            self.assertEqual(rc, 1, argv)
            self.assertIn(msg, out)

    def test_clean_deletes_failed_runs_only(self):
        runs = self.root / "runs"

        def fake_run(name, status, sessions=()):
            rdir = runs / name
            (rdir / "logs").mkdir(parents=True)
            # a running run's process is alive; without a live pid it counts as failed
            (rdir / "run.json").write_text(json.dumps({"id": name, "problem": "hello", "status": status,
                                                       **({"pid": os.getpid()} if status == "running" else {})}))
            (rdir / "logs" / "iterations.jsonl").write_text(
                "".join(json.dumps({"n": i + 1, "session_id": sid}) + "\n" for i, sid in enumerate(sessions)))
            return rdir

        outside = self.tmp / "outside.txt"
        outside.write_text("keep me")
        failed = fake_run("2026-01-01-hello-multi-long", "failed", ["ses_a", "ses_b"])
        locked = failed / "repo" / "locked"
        (locked / "inner").mkdir(parents=True)
        (locked / "inner" / "f.c").write_text("x")
        (failed / "repo" / "link").symlink_to(outside)        # planted by the agent: removed, not followed
        os.chmod(locked, 0o500)                               # and a folder it made read-only
        interrupted = fake_run("2026-01-02-hello-single-long", "interrupted")
        leftover = runs / "2026-01-03-hello-single-long"      # the clone failed: no run.json
        leftover.mkdir()
        done = fake_run("2026-01-04-hello-single-long", "complete")
        live = fake_run("2026-01-05-hello-multi-long", "running")
        dev = fake_run("dev/2025-12-01-hello-multi-long", "failed")   # results from development stay

        rc, out = self.capture(evals.clean.clean, self.root, [])  # no terminal, no -y: only shows them
        self.assertEqual(rc, 0)
        self.assertIn("3 runs to delete", out)
        self.assertIn("nothing deleted (-y deletes without asking)", out)
        self.assertTrue(failed.exists())

        deleted = []
        with mock.patch.object(evals.clean.cfg, "find_kilo", return_value=Path("/bin/kilo")), \
                mock.patch.object(evals.clean.kilo, "delete_session", side_effect=lambda k, sid: deleted.append(sid)):
            rc, out = self.capture(evals.clean.clean, self.root, [], assume_yes=True)
        self.assertEqual(rc, 0, out)
        self.assertEqual([p.name for p in sorted(runs.iterdir())], [done.name, live.name, "dev"])
        self.assertTrue(dev.exists())
        self.assertEqual(deleted, ["ses_a", "ses_b"])
        self.assertEqual(outside.read_text(), "keep me")
        self.assertFalse(interrupted.exists() or leftover.exists())

        rc, out = self.capture(evals.clean.clean, self.root, [])
        self.assertIn("no failed or interrupted runs", out)

        with self.assertRaisesRegex(evals.collection.EvalError, "marked running"):
            evals.clean.clean(self.root, ["2026-01-05"], assume_yes=True)
        rc, out = self.capture(evals.clean.clean, self.root, ["2026-01-05"], force=True, assume_yes=True)
        self.assertFalse(live.exists())
        rc, out = self.capture(evals.clean.clean, self.root, ["2026-01-04"], assume_yes=True)  # named: any status
        self.assertFalse(done.exists())

    def test_collected_run_deletes_its_kilo_sessions(self):
        rdir = self.root / "runs" / "2026-01-01-hello-multi-long"
        (rdir / "logs").mkdir(parents=True)
        (rdir / "logs" / "iterations.jsonl").write_text(
            json.dumps({"n": 1, "session_id": "ses_one"}) + "\n" + json.dumps({"n": 2, "session_id": "ses_two"}) + "\n")
        log = self.tmp / "kilo-calls.jsonl"
        os.environ["FAKE_KILO_LOG"] = str(log)
        self.addCleanup(os.environ.pop, "FAKE_KILO_LOG", None)
        rc, out = self.capture(evals.report.drop_sessions, rdir)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual([c for c in calls if c[:2] == ["session", "delete"]],
                         [["session", "delete", "ses_one"], ["session", "delete", "ses_two"]])
        self.assertIn("deleted the run's 2 Kilo sessions", out)
        self.assertEqual(evals.report._run_sessions(rdir), [])                # marked, so nothing tries again

    def test_build_noise_is_not_a_change(self):
        script = json.loads((self.tmp / "script.json").read_text())
        script[0]["shell"].append("mkdir -p test.dSYM/Contents && touch test.dSYM/Contents/Info.plist .DS_Store")
        (self.tmp / "script.json").write_text(json.dumps(script))
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        self.assertEqual(rc, 0, out)
        rdir = next((self.root / "runs").iterdir())
        repo = rdir / "repo"
        tracked = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True).stdout
        self.assertNotIn("dSYM", tracked)                   # never committed
        self.assertNotIn(".DS_Store", tracked)
        self.assertEqual(json.loads((rdir / "run.json").read_text())["changed_files"], ["hello.txt", "notes.txt"])

        # a run made before the exclude existed: noise already committed; `report` filters it
        g = ["git", "-C", str(repo)]
        subprocess.run(g + ["add", "-f", "test.dSYM"], check=True)
        subprocess.run(g + ["commit", "-qm", "noise"], check=True)
        rc, out = self.capture(evals.report.report, rdir, self.root)
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual(info["changed_files"], ["hello.txt", "notes.txt"])
        self.assertEqual(info["outside_allowed"], ["notes.txt"])
        self.assertNotIn("dSYM", (rdir / "changes.patch").read_text())
        self.assertNotIn("dSYM", (rdir / "commits.txt").read_text())

    def test_git_settings_planted_by_the_agent_are_not_run(self):
        marker = self.home / "ran"
        script = json.loads((self.tmp / "script.json").read_text())
        script[0]["shell"] += [f"git config core.fsmonitor 'touch {marker}; false'",
                               f"printf '#!/bin/sh\\ntouch {marker}\\n' > .git/hooks/pre-commit",
                               "chmod +x .git/hooks/pre-commit"]
        (self.tmp / "script.json").write_text(json.dumps(script))
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        self.assertEqual(rc, 1, out)
        self.assertIn("git options that run programs (core.fsmonitor)", out)
        self.assertFalse(marker.exists())

    def test_hooks_alone_do_not_run_when_collecting(self):
        marker = self.home / "ran"
        script = json.loads((self.tmp / "script.json").read_text())
        script[0]["shell"] += [f"printf '#!/bin/sh\\ntouch {marker}\\n' > .git/hooks/pre-commit",
                               "chmod +x .git/hooks/pre-commit"]
        (self.tmp / "script.json").write_text(json.dumps(script))
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        self.assertEqual(rc, 0, out)
        self.assertFalse(marker.exists())

    def test_run_folder_removed_during_the_run(self):
        script = json.loads((self.tmp / "script.json").read_text())
        script[0]["shell"] = [f"cd / && rm -rf {self.root}/runs/*"]   # the run folder disappears mid-run
        (self.tmp / "script.json").write_text(json.dumps(script))
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        self.assertEqual(rc, 1)
        self.assertIn("is gone", flat(out))      # wrapped after a long run path (CI: m2provirtual-14g)

    def test_a_local_run_names_its_model_and_profile_apart(self):
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single",
                               profile_name="qwen4:long")
        self.assertEqual(rc, 0, out)
        rdir = next((self.root / "runs").iterdir())
        self.assertTrue(rdir.name.endswith("-hello-single-qwen4-long"), rdir.name)
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual((info["model"], info["model_name"], info["quant"], info["profile"], info["local"]),
                         ("qwen4", "Qwen4 35B-A3B", "UD-IQ2_XXS", "long", True))
        self.assertIn("- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `long` (96K",
                      (rdir / "report.md").read_text())
        self.assertIn("Qwen4 35B-A3B · UD-IQ2_XXS", flat(out))      # the banner: model, then profile
        self.assertIn("long (96K", flat(out))

    def test_run_with_any_kilo_model(self):
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single",
                               model="cloud/big-model")
        self.assertEqual(rc, 0, out)
        rdir = next((self.root / "runs").iterdir())
        self.assertTrue(rdir.name.endswith("-hello-single-cloud-big-model"))
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual((info["model"], info["local"], info["profile"], info["context"]),
                         ("cloud/big-model", False, None, None))
        preflight.ensure_server.assert_not_called()
        self.assertIn("- model: `cloud/big-model` (variant high)", (rdir / "report.md").read_text())
        rc, out = self.capture(evals.collection.list_runs, self.root)
        self.assertIn("-single-cloud-big-model", out)     # the run id names the model

    def test_peeking_at_hidden_checks_is_flagged(self):
        check_file = self.root / "problems/hello/check/secret_test.c"
        check_file.parent.mkdir(parents=True, exist_ok=True)
        check_file.write_text("/* hidden */\n")
        script = json.loads((self.tmp / "script.json").read_text())
        script[0]["events"] = [
            {"type": "tool_use", "part": {"tool": "read", "state": {
                "status": "completed", "input": {"filePath": str(check_file)}, "output": "/* hidden */"}}},
            {"type": "tool_use", "part": {"tool": "bash", "state": {
                "status": "completed", "input": {"command": "grep -rl json_value ~ | head"},
                "output": "../../problems/hello/check/secret_test.c\n", "metadata": {"exit": 0}}}},
            {"type": "tool_use", "part": {"tool": "read", "state": {
                "status": "completed", "input": {"filePath": "pointer_test.c"}, "output": "own test file"}}},
        ]
        (self.tmp / "script.json").write_text(json.dumps(script))
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        rdir = next((self.root / "runs").iterdir())
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual([(a["tool"], a["where"]) for a in info["hidden_access"]], [("read", "input"), ("bash", "output")])
        self.assertIn("touched hidden checks", out)
        self.assertIn("Possible access to hidden checks", (rdir / "report.md").read_text())
        rc, out = self.capture(evals.analyze.analyze, self.root, rdir.name)
        self.assertIn("secret_test.c", (rdir / "analysis-prompt.md").read_text())

    def test_single_run_with_a_harness_folder_is_scrubbed(self):
        # A Pi single run leaves .bonsai/harness/ in the working copy, but no task logs.
        script = json.loads((self.tmp / "script.json").read_text())
        script[0]["shell"] = ["mkdir -p .bonsai/harness/pi && echo hello > hello.txt"]
        (self.tmp / "script.json").write_text(json.dumps(script))
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        rdir = next((self.root / "runs").iterdir())
        self.assertNotIn(str(self.home), (rdir / "logs/iter-01.jsonl").read_text())
        self.assertIn("~/x", (rdir / "logs/iter-01.jsonl").read_text())
        self.assertFalse((rdir / "plan").exists())

    def test_own_working_copy_is_not_hidden_access(self):
        rdir = self.root / "runs" / "2026-01-01-0000-x-hello-single-m"
        (rdir / "logs").mkdir(parents=True)
        (rdir / "repo").mkdir()
        own = rdir.resolve() / "repo" / "schema.sql"
        other = self.root.resolve() / "runs" / "another-run" / "repo" / "a.c"
        events = [{"type": "tool_use", "part": {"tool": "read", "state": {
                      "status": "completed", "input": {"filePath": str(own)}, "output": "x"}}},
                  {"type": "tool_use", "part": {"tool": "read", "state": {
                      "status": "completed", "input": {"filePath": str(other)}, "output": "x"}}}]
        (rdir / "logs" / "iter-01.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
        found = evals.checks.hidden_access(rdir, self.root, "hello")
        self.assertEqual(len(found), 1)
        self.assertIn("another-run", found[0]["call"])

    def test_own_working_copy_by_a_relative_path_or_its_old_id_is_not_hidden_access(self):
        rdir = self.root / "runs" / "2026-01-01-0000-x-hello-multi-pi-bonsai-fast"
        (rdir / "logs").mkdir(parents=True)
        (rdir / "repo").mkdir()
        # Node suggests the run's own file by a path relative to the session's temp folder,
        # under the id the run had before tools/migrate_names.py renamed it
        hint = ('Did you mean to import "../../../../s/bonsai/evals/runs/'
                '2026-01-01-0000-x-hello-multi-pi-fast/repo/validate.js"?')
        other = 'cat ../../evals/runs/2026-01-01-0001-x-hello-multi-pi-fast/repo/a.c'
        events = [{"type": "tool_use", "part": {"tool": "bash", "state": {
                      "status": "completed", "input": {"command": "node tmp/v.mjs"}, "output": hint}}},
                  {"type": "tool_use", "part": {"tool": "bash", "state": {
                      "status": "completed", "input": {"command": other}, "output": ""}}}]
        (rdir / "logs" / "iter-01.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
        found = evals.checks.hidden_access(rdir, self.root, "hello")
        self.assertEqual([(a["tool"], a["where"]) for a in found], [("bash", "input")])   # the other run

    def test_single_mode_time_limit(self):
        import time as _time
        script = json.loads((self.tmp / "script.json").read_text())
        script[0]["sleep"] = 60
        (self.tmp / "script.json").write_text(json.dumps(script))
        start = _time.monotonic()
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single", max_minutes=0.03)
        self.assertLess(_time.monotonic() - start, 30)
        rdir = next((self.root / "runs").iterdir())
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual(info["status"], "timeout")
        self.assertEqual(info["max_minutes"], 0.03)
        self.assertTrue(info["checks"])                       # checks still ran on what was there
        self.assertIn("status: **timeout**", (rdir / "report.md").read_text())

    def test_dry_run_and_unknown_problem(self):
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), dry_run=True)
        self.assertEqual(rc, 0)
        self.assertIn("24 h, until", out)  # default limit, shown up front
        self.assertEqual(list((self.root / "runs").iterdir()), [])
        with self.assertRaises(evals.collection.EvalError):
            evals.collection.load_problem(self.root, "nope")

    def test_find_root(self):
        # find_root resolves symlinks (/var -> /private/var on macOS)
        self.assertEqual(evals.collection.find_root(self.tmp), self.root.resolve())
        self.assertEqual(evals.collection.find_root(self.root / "problems" / "hello"), self.root.resolve())
        with self.assertRaises(evals.collection.EvalError):
            evals.collection.find_root(Path("/"))

    def test_no_file_of_a_run_names_the_user_in_any_mode(self):
        """`ls -l` output carries the user name: finalize replaces it in every file the run
        wrote, whatever the mode or harness, as `bonsai eval share` would."""
        ls = "drwxr-xr-x  12 alice  staff  384 10 Dez 00:23 ."
        (self.tmp / "script.json").write_text(json.dumps([{
            "shell": [f"echo hello > hello.txt && echo '{ls}' > notes.txt"],
            "events": [{"type": "text", "part": {"type": "text", "text": f"{ls} in {self.home}/x"}},
                       {"type": "step_finish", "part": {"tokens": {"total": 900, "input": 800, "output": 100}}}],
        }]))

        def multi(opts, settings):
            (opts.directory / "hello.txt").write_text("hello\n")
            logs = opts.directory / ".bonsai" / "logs"
            logs.mkdir(parents=True)
            (logs / "iter-01.jsonl").write_text(json.dumps({"output": ls}) + "\n")
            return 0
        with mock.patch.object(evals.collection.getpass, "getuser", return_value="alice"), \
                mock.patch.object(evals.run, "run_task", side_effect=multi):
            for mode in ("single", "multi"):
                rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode=mode)
                self.assertEqual(rc, 0, out)
        rdirs = sorted((self.root / "runs").iterdir())
        self.assertEqual(len(rdirs), 2)
        for rdir in rdirs:
            files = evals.collection.run_files(rdir)
            self.assertTrue(any(f.parent.name == "logs" for f in files), rdir.name)
            for f in files:
                text = f.read_text()
                self.assertNotIn("alice", text, f)
                self.assertNotIn(str(self.home), text, f)
        self.assertIn("12 <user>  staff", (rdirs[0] / "changes.patch").read_text()
                      + (rdirs[1] / "changes.patch").read_text())
        # the agent's working copy is left as it was
        self.assertTrue(any("alice" in (r / "repo" / "notes.txt").read_text()
                            for r in rdirs if (r / "repo" / "notes.txt").exists()))

    def test_personal_names_are_whole_words(self):
        with mock.patch.object(evals.collection.getpass, "getuser", return_value="alice"), \
                mock.patch.object(evals.collection.socket, "gethostname", return_value="alices-mbp.local"), \
                mock.patch.object(evals.collection.cfg, "is_mac", return_value=False):
            f = self.tmp / "log.txt"
            f.write_text(f"alice staff {self.home}/a malice alices-mbp Alice\n")
            self.assertEqual(evals.collection.scrub_personal([f]), 1)
            self.assertEqual(f.read_text(), "<user> staff ~/a malice <computer> <user>\n")

    def test_integrity_markers(self):
        markers = evals.checks.integrity_markers(self.root, "hello")
        self.assertIn("problems/hello", markers)
        self.assertIn("reference.patch", markers)
        self.assertNotIn("evals/tasks", markers)

    def test_scrub(self):
        repo = self.tmp / "r"
        text = f"{repo}/a.c and {self.home}/x"
        self.assertEqual(evals.collection.scrub(text, repo), "<repo>/a.c and ~/x")


class CleanReposTests(_EvalBase):
    def test_only_the_working_copies_of_finished_runs_go(self):
        from bonsai.evals import clean
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single", profile_name="long")
        rdir = next((self.root / "runs").iterdir())
        self.assertTrue((rdir / "repo").is_dir(), out)
        count, size = clean.repo_space(self.root)
        self.assertEqual(count, 1)
        self.assertGreater(size, 0)
        rc, out = self.capture(clean.clean, self.root, [], assume_yes=True)   # nothing failed to delete
        self.assertIn("bonsai eval clean --repos", out)
        rc, out = self.capture(clean.clean_repos, self.root, [], assume_yes=False)   # no terminal: asks, no
        self.assertTrue((rdir / "repo").is_dir())
        rc, out = self.capture(clean.clean_repos, self.root, [], assume_yes=True)
        self.assertEqual(rc, 0, out)
        self.assertFalse((rdir / "repo").exists())
        for kept in ("run.json", "report.md", "changes.patch"):
            self.assertTrue((rdir / kept).exists(), kept)
        rc, out = self.capture(clean.clean_repos, self.root, [], assume_yes=True)
        self.assertIn("no finished run has a working copy left", out)

    def test_a_run_without_its_report_keeps_its_working_copy(self):
        from bonsai.evals import clean
        self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single", profile_name="long")
        rdir = next((self.root / "runs").iterdir())
        (rdir / "report.md").unlink()
        self.assertEqual(clean.repo_space(self.root)[0], 0)


class AnalyzeManyTests(_EvalBase):
    def no_model_check(self):
        """Whether Kilo knows the model depends on the machine's Kilo; these tests are about batching."""
        for patcher in (mock.patch.object(evals.analyze, "_check_model", return_value=""),
                        mock.patch.object(evals.analyze, "analysis_harness",
                                          return_value=evals.analyze.harnesses.get("kilo"))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _run(self, name, status="complete"):
        rdir = self.root / "runs" / name
        (rdir / "logs").mkdir(parents=True)
        (rdir / "run.json").write_text(json.dumps({"id": name, "problem": "hello", "status": status,
                                                   **({"pid": os.getpid()} if status == "running" else {})}))
        (rdir / "prompt.md").write_text("Write hello.txt")
        return rdir

    def test_several_runs_newest_first(self):
        old = self._run("2026-01-01-0900-hello-single-long")
        new = self._run("2026-01-02-0900-hello-multi-long")
        live = self._run("2026-01-03-0900-hello-multi-fast", status="running")
        self.assertEqual([r.name for r in evals.collection.run_dirs(self.root)], [live.name, new.name, old.name])
        # one part that matches several runs: all of them, newest first; a running one is skipped
        rc, out = self.capture(evals.analyze.analyze_many, self.root, ["hello"])
        self.assertEqual(rc, 0, out)
        self.assertIn("analyze 2 of 3 runs", out)
        self.assertIn("still running", out)
        self.assertLess(out.index(new.name), out.index(old.name))
        self.assertTrue((old / "analysis-prompt.md").exists() and (new / "analysis-prompt.md").exists())
        self.assertFalse((live / "analysis-prompt.md").exists())
        self.assertIn("bundles for 2 of 2 runs", out)
        # several names, each once
        (old / "analysis-prompt.md").unlink()
        rc, out = self.capture(evals.analyze.analyze_many, self.root, ["0900-hello-single", old.name])
        self.assertEqual(rc, 0, out)
        self.assertTrue((old / "analysis-prompt.md").exists())
        # --all
        rc, out = self.capture(evals.analyze.analyze_many, self.root, [], every=True)
        self.assertIn("analyze 2 of 3 runs", out)
        with self.assertRaises(evals.collection.EvalError):
            evals.analyze.analyze_many(self.root, ["no-such-run"])
        with self.assertRaises(evals.collection.EvalError):
            evals.analyze.analyze_many(self.root, ["hello"], every=True)
        # one running run named on its own is still analyzed, as before
        rc, out = self.capture(evals.analyze.analyze_many, self.root, ["0900-hello-multi-fast"])
        self.assertTrue((live / "analysis-prompt.md").exists())

    def test_with_a_model_skips_runs_already_analyzed(self):
        a = self._run("2026-01-01-0900-hello-single-long")
        b = self._run("2026-01-02-0900-hello-single-long")
        (b / "analysis.md").write_text("done")
        self.no_model_check()
        with mock.patch.object(evals.analyze, "analyze", return_value=0) as one:
            rc, out = self.capture(evals.analyze.analyze_many, self.root, ["hello"], model="cloud/model",
                                   assume_yes=True)
        self.assertEqual(rc, 0, out)
        self.assertEqual([c.args[1] for c in one.call_args_list], [a])
        self.assertIn("has analysis.md", out)
        with mock.patch.object(evals.analyze, "analyze", return_value=0) as one:
            self.capture(evals.analyze.analyze_many, self.root, ["hello"], model="cloud/model", redo=True,
                         assume_yes=True)
        self.assertEqual(one.call_count, 2)

    def test_an_unknown_model_stops_before_any_bundle(self):
        old = self._run("2026-01-01-0900-hello-single-long")
        new = self._run("2026-01-02-0900-hello-single-long")
        with mock.patch.object(evals.analyze.cfg, "find_kilo", return_value=Path("/bin/kilo")), \
                mock.patch.object(evals.analyze.kilo, "list_models",
                                  return_value={"kilo/deepseek/deepseek-v4.1-flash-1017"}):
            rc, out = self.capture(evals.analyze.analyze_many, self.root, ["hello"],
                                   model="deepseek/deepseek-v4.1-flash-1017")
        self.assertEqual(rc, 1)
        self.assertIn("did you mean: kilo/deepseek/deepseek-v4.1-flash-1017", flat(out))
        self.assertFalse((old / "analysis-prompt.md").exists())
        self.assertFalse((new / "analysis-prompt.md").exists())

    def test_one_ctrl_c_stops_the_batch(self):
        self._run("2026-01-01-0900-hello-single-long")
        self._run("2026-01-02-0900-hello-single-long")
        self.no_model_check()
        with mock.patch.object(evals.analyze, "analyze", return_value=130) as one:
            rc, out = self.capture(evals.analyze.analyze_many, self.root, ["hello"], model="cloud/model",
                                   assume_yes=True)
        self.assertEqual(rc, 130)
        self.assertEqual(one.call_count, 1)
        self.assertIn("stopped at run 1 of 2", out)

    def test_an_interrupted_analysis_reports_130(self):
        rdir = self._run("2026-01-01-0900-hello-single-long")
        self.no_model_check()
        with mock.patch.object(evals.analyze.harnesses.Kilo, "require", return_value=Path("/bin/kilo")), \
                mock.patch.object(evals.analyze, "run_session",
                                  return_value=mock.Mock(interrupted=True)):
            rc = evals.analyze.analyze(self.root, rdir, model="cloud/model")
        self.assertEqual(rc, 130)

    def test_a_finished_analysis_shows_cost_and_tokens(self):
        rdir = self._run("2026-01-01-0900-hello-single-long")
        stats = mock.Mock(cost=0.0123, input_tokens=60_000, cache_read_tokens=1_000, output_tokens=4_000)
        result = mock.Mock(interrupted=False, failed=False, stats=stats)

        def fake_run(argv, log, **kw):
            log.write_text(json.dumps({"type": "step_start"}) + "\n"
                           + json.dumps({"type": "text", "part": {"text": "report"}}) + "\n"
                           + json.dumps({"type": "step_finish"}) + "\n")
            return result
        self.no_model_check()
        with mock.patch.object(evals.analyze.harnesses.Kilo, "require", return_value=Path("/bin/kilo")), \
                mock.patch.object(evals.analyze, "run_session", side_effect=fake_run):
            rc, out = self.capture(evals.analyze.analyze, self.root, rdir, model="cloud/model")
        self.assertEqual(rc, 0, out)
        self.assertIn("$0.0123", out)
        self.assertIn("61.0K in (1.0K from cache)", out)
        self.assertIn("4.0K out", out)
        self.assertTrue((rdir / "analysis.md").exists())

    def test_analysis_costs_come_from_earlier_reports_of_the_same_model(self):
        model = "kilo/deepseek/deepseek-v4.1-flash-1017"
        a = self._run("2026-01-01-0900-hello-single-long")
        b = self._run("2026-01-02-0900-hello-single-long")
        other = self._run("2026-01-03-0900-hello-single-long")
        for rdir, cost, m in ((a, 0.011, model), (b, 0.029, model), (other, 5.0, "kilo/other/model")):
            (rdir / "analysis.md").write_text(
                f"<!-- generated by `bonsai eval analyze` with {m} on 2026-01-01 -->\n\nreport\n")
            (rdir / "analysis.log.jsonl").write_text(json.dumps(
                {"type": "step_finish", "part": {"cost": cost, "tokens": {"input": 1000, "output": 100}}}) + "\n")
        self.assertEqual(sorted(evals.analyze._analysis_costs(self.root, model)), [0.011, 0.029])

    def test_the_estimate_and_one_run_advice_come_before_the_question(self):
        self._run("2026-01-01-0900-hello-single-long")
        self._run("2026-01-02-0900-hello-single-long")
        with mock.patch.object(evals.analyze, "_check_model", return_value=""), \
                mock.patch.object(evals.analyze, "_analysis_costs", return_value=[0.011, 0.029]), \
                mock.patch.object(evals.analyze, "analyze", return_value=0):
            rc, out = self.capture(evals.analyze.analyze_many, self.root, ["hello"], model="kilo/deepseek/x",
                                   assume_yes=True)
        self.assertEqual(rc, 0, out)
        self.assertIn("median $0.020, 2 runs", out)
        self.assertIn("2 runs ≈ $0.04 (range $0.02–$0.06)", out)
        self.assertIn("try one first to see the actual cost", out)
        self.assertIn("--model kilo/deepseek/x", out)

    def test_short_ref(self):
        names = ["2026-01-02-0900-a-single-long", "2026-01-02-0900-a-multi-long", "2026-01-03-1000-a-multi-long"]
        self.assertEqual(evals.collection.short_ref(names[2], names), "2026-01-03-1000")
        self.assertEqual(evals.collection.short_ref(names[0], names), names[0])     # shares its minute


class AuthoringTests(_EvalBase):
    def test_new_problem_scaffold_and_check(self):
        src = json.loads((self.root / "problems/hello/problem.json").read_text())["repo"]
        rc, out = self.capture(evals.authoring.new_problem, self.root, "feature-x", src, description="demo")
        self.assertEqual(rc, 0, out)
        tdir = self.root / "problems/feature-x"
        spec = json.loads((tdir / "problem.json").read_text())
        self.assertEqual(len(spec["commit"]), 7)          # pinned to the repo's HEAD
        self.assertTrue((tdir / "PROMPT.md").exists())
        self.assertTrue((tdir / "check/README.md").exists())
        with self.assertRaises(evals.collection.EvalError):
            evals.authoring.new_problem(self.root, "feature-x", src)
        with self.assertRaises(evals.collection.EvalError):
            evals.authoring.new_problem(self.root, "Feature X", src)
        # the scaffolded hidden test fails on the baseline until it is written
        rc, out = self.capture(evals.authoring.check_problem, self.root, "feature-x")
        self.assertIn("hidden tests failed", out)
        self.assertIn("hidden tests not written yet", out)

    def test_check_validates_reference_patch(self):
        ref = self.root / "problems/hello/check"
        ref.mkdir(parents=True, exist_ok=True)
        (ref / "reference.patch").write_text(
            "diff --git a/hello.txt b/hello.txt\nnew file mode 100644\nindex 0000000..ce01362\n"
            "--- /dev/null\n+++ b/hello.txt\n@@ -0,0 +1 @@\n+hello\n")
        rc, out = self.capture(evals.authoring.check_problem, self.root, "hello")
        self.assertEqual(rc, 0, out)
        self.assertIn("the reference solution passes every check", out)
        (ref / "reference.patch").write_text(
            "diff --git a/hello.txt b/hello.txt\nnew file mode 100644\nindex 0000000..e3a4b3f\n"
            "--- /dev/null\n+++ b/hello.txt\n@@ -0,0 +1 @@\n+bye\n")
        rc, out = self.capture(evals.authoring.check_problem, self.root, "hello")
        self.assertEqual(rc, 1)
        self.assertIn("the reference solution fails", out)

    def test_check_against_a_solution(self):
        sol = self.tmp / "solution"
        sol.mkdir()
        (sol / "hello.txt").write_text("hello\n")
        rc, out = self.capture(evals.authoring.check_problem, self.root, "hello", str(sol))
        self.assertEqual(rc, 0, out)
        self.assertIn("every check passes", out)
        (sol / "hello.txt").write_text("bye\n")
        rc, out = self.capture(evals.authoring.check_problem, self.root, "hello", str(sol))
        self.assertEqual(rc, 1)

    def test_a_plain_source_folder_is_pinned_by_its_commit(self):
        pdir = self.root / "problems/hello"
        (pdir / "source/pkg").mkdir(parents=True)
        (pdir / "source/pkg/a.py").write_text("x = 1\n")
        (pdir / "source/README").write_text("base\n")
        (pdir / "source/pkg/__pycache__").mkdir()
        (pdir / "source/pkg/__pycache__/a.cpython-39.pyc").write_bytes(b"\0")
        spec = {"repo": "source", "commit": "0000000"}
        with self.assertRaises(evals.collection.EvalError) as err:
            evals.run.clone_problem(spec, pdir, self.tmp / "first")
        sha = evals.collection.git(self.tmp / "first", "rev-parse", "HEAD").strip()
        self.assertIn(f'"commit": "{sha[:7]}"', str(err.exception))
        spec["commit"] = sha[:7]
        self.assertEqual(evals.run.clone_problem(spec, pdir, self.tmp / "second"), sha)   # same files, same commit
        files = evals.collection.git(self.tmp / "second", "ls-files").split()
        self.assertEqual(files, ["README", "pkg/a.py"])                                 # no bytecode
        self.assertEqual(evals.collection.git(self.tmp / "second", "branch", "--show-current").strip(), "eval")
        (pdir / "source/pkg/a.py").write_text("x = 2\n")
        with self.assertRaises(evals.collection.EvalError):
            evals.run.clone_problem(spec, pdir, self.tmp / "third")

    def test_allowed_files_take_glob_patterns(self):
        allowed = ["parson.c", "shop/*.py", "tests/test_*.py"]
        for path in ("parson.c", "/x/repo/parson.c", "shop/orders.py", "/x/repo/shop/orders.py",
                     "tests/test_shop.py"):
            self.assertTrue(evals.collection.is_allowed(path, allowed), path)
        for path in ("parson.h", "smoke.c", "orders.py", "tests/helper.py", "shop/orders.pyc"):
            self.assertFalse(evals.collection.is_allowed(path, allowed), path)

    def test_check_summary_shows_failures_before_passes(self):
        # parson prints the failures first, and its ./test exits 0 either way
        self.assertEqual(evals.checks._check_summary("a - FAILED\nTests failed: 8\nTests passed: 467\n"),
                         "Tests failed: 8")
        self.assertEqual(evals.checks._check_summary("Tests failed: 0\nTests passed: 467\n"),
                         "Tests passed: 467")

    def test_parson_make_test_checks_need_zero_failures(self):
        for problem in ("parson-array-find", "parson-json-pointer", "parson-json-patch"):
            spec = json.loads((Path(evals.__file__).resolve().parents[3] / "evals/problems" / problem /
                               "problem.json").read_text())
            check = next(c for c in spec["checks"] if c["name"] == "make test")
            self.assertIn("grep -q '^Tests failed: 0$'", check["run"], problem)

    def test_check_summary_prefers_test_counts(self):
        self.assertEqual(evals.checks._check_summary("ok: compiles with -std=c89\npointer tests: 3 passed, 1 failed\n"),
                         "pointer tests: 3 passed, 1 failed")
        self.assertEqual(evals.checks._check_summary("building\nFAIL: missing symbol\nld: error\n"),
                         "FAIL: missing symbol")
        self.assertEqual(evals.checks._check_summary('FAIL: does not link\n13 | printf("FAIL: %s", x);\nld: error\n'),
                         "FAIL: does not link")


class SandboxGateTests(_EvalBase):
    def test_checks_refuse_to_run_without_a_working_sandbox(self):
        with mock.patch.object(Sandbox, "verify", return_value=["sandboxed commands can reach the network"]):
            with self.assertRaises(evals.collection.EvalError):
                self.capture(evals.authoring.check_problem, self.root, "hello")
            rc, out = self.capture(evals.authoring.check_problem, self.root, "hello", unsafe=True)
        self.assertIn("WITHOUT a sandbox", out)

    def test_secrets_in_artifacts_are_flagged_and_block_analysis(self):
        rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="single")
        rdir = next((self.root / "runs").iterdir())
        key = "-----BEGIN OPENSSH " + "PRIVATE KEY-----"
        (rdir / "logs" / "iter-01.jsonl").write_text(json.dumps({"type": "text", "part": {"text": key}}) + "\n")
        rc, out = self.capture(evals.report.report, rdir, self.root)
        self.assertIn("possible secrets", out)
        self.assertIn("Possible secrets", (rdir / "report.md").read_text())
        rc, out = self.capture(evals.analyze.analyze, self.root, rdir.name, model="cloud/model")
        self.assertEqual(rc, 1)
        self.assertIn("may contain secrets", out)


class SuiteTests(_EvalBase):
    def setUp(self):
        super().setUp()
        from bonsai.evals import suites
        self.suites = suites
        script = json.loads((self.tmp / "script.json").read_text())
        (self.tmp / "script.json").write_text(json.dumps(script * 5))
        (self.root / "suites").mkdir()
        (self.root / "suites" / "nightly.txt").write_text(
            "# A test suite\n"
            "hello --mode single -p long\n"
            "hello --mode single -p long   # the same twice: two runs\n"
            "hello --mode single -p nope\n"
            "missing-problem\n"
            "hello --bogus\n")

    def _reference_run(self, rid, model, mode="single", cost=0.0):
        """A finished run of `hello` with two sessions' token counts."""
        rdir = self.root / "runs" / rid
        (rdir / "logs").mkdir(parents=True)
        recs = [{"n": 1, "input_tokens": 500_000, "cache_read_tokens": 100_000, "peak_context": 60_000,
                 "output_tokens": 30_000, "cost": cost / 2},
                {"n": 2, "input_tokens": 300_000, "cache_read_tokens": 100_000, "peak_context": 40_000,
                 "output_tokens": 20_000, "cost": cost / 2}]
        (rdir / "logs" / "iterations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
        info = {"id": rid, "problem": "hello", "mode": mode, "model": model, "status": "complete"}
        info["metrics"] = evals.report.metrics(rdir)
        (rdir / "run.json").write_text(json.dumps(info))
        return rdir

    def test_each_model_gets_its_own_passes(self):
        from bonsai.config import Settings
        (self.root / "suites" / "m.txt").write_text("hello --mode single -p long --harness pi\n")
        (self.root / "suites" / "own.txt").write_text(
            'profile mine {"context": 32768, "kv": "f16"}\nhello --mode single -p mine --harness pi\n')
        bonsai = self.suites.Pass("2026-12-01-1000-x", "m", started="2026-12-01T10:00:00", status="stopped")
        self.suites.write_pass(self.root, bonsai)           # before models: Bonsai's
        self.assertEqual(self.suites.resolve_pass(self.root, "m", model="bonsai")[0].id, bonsai.id)
        qwen, new = self.suites.resolve_pass(self.root, "m", model="qwen4")
        self.assertTrue(new)
        self.assertTrue(qwen.id.endswith("-qwen4"), qwen.id)
        self.suites.write_pass(self.root, qwen)
        s = Settings.load()
        suite = self.suites.parse(self.root, "m", s, suite_run=qwen.id)
        self.assertEqual(suite.settings.profile("long").name, "qwen4-long")   # the pass's model
        self.assertTrue(self.suites.follows_model(suite))
        self.assertEqual(self.suites.parse(self.root, "m", s).run.id, bonsai.id)   # listing: the chosen model's
        self.assertFalse(self.suites.follows_model(self.suites.parse(self.root, "own", s)))

    def test_a_pass_id_names_the_model_its_lines_follow(self):
        bonsai, _ = self.suites.resolve_pass(self.root, "x", model="bonsai")
        self.assertTrue(bonsai.id.endswith("-bonsai"), bonsai.id)
        plain = self.suites.new_pass(self.root, "x")        # lines that name their own profiles
        self.assertFalse(plain.id.endswith(("-bonsai", "-qwen4")), plain.id)

    def test_lines_without_harness_keep_the_harness_their_pass_started_with(self):
        from bonsai.config import Settings
        (self.root / "suites" / "h.txt").write_text("hello --mode single -p long\n"
                                                     "hello --mode single -p long --harness kilo\n")
        old = self.suites.Pass("p-old", "h", started="2026-12-05T15:32:36", status="stopped", harness="kilo")
        self.suites.write_pass(self.root, old)
        with mock.patch.object(self.suites, "line_harness", return_value="pi"):   # today: Pi first
            suite = self.suites.parse(self.root, "h", Settings.load(), suite_run="p-old")
            self.assertEqual([e.harness for e in suite.entries], ["kilo", "kilo"])
            new = self.suites.new_pass(self.root, "h")
            self.assertEqual(self.suites.pass_harness(new, "", Settings.load()), "pi")
            # How `eval run` starts a pass: by its id, before its record is written
            suite = self.suites.parse(self.root, "h", Settings.load(), suite_run=new.id)
            self.assertEqual(suite.line_harness, "pi")
            self.assertEqual([e.harness for e in suite.entries], ["pi", "kilo"])
        legacy = self.suites.Pass(self.suites.LEGACY, "h")
        self.assertEqual(self.suites.pass_harness(legacy, "pi", Settings.load()), "kilo")

    def test_no_compact_stops_a_single_session_at_a_full_context(self):
        (self.tmp / "script.json").write_text(json.dumps([{
            "shell": ["echo hello > hello.txt"],
            "events": [{"type": "step_finish", "part": {"tokens": {"total": 95000, "input": 94000,
                                                                    "output": 1000}}},
                       {"type": "step_finish", "part": {"tokens": {"total": 96000, "input": 95000,
                                                                    "output": 1000}}}],
        }]))
        s = Settings.load()
        from dataclasses import replace
        s.profiles["long"] = replace(s.profiles["long"], context=98304)    # 96K: full at 95K
        rc, out = self.capture(evals.run.run, self.root, "hello", s, mode="single",
                               profile_name="long", no_compact=True)
        rdir = next((self.root / "runs").iterdir())
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual(info["status"], "stopped", out)
        self.assertTrue(info["no_compact"])
        self.assertIn("the context is nearly full", info["stop_reason"])
        self.assertTrue(all(c["passed"] for c in info["checks"]))     # checked all the same
        with self.assertRaises(evals.collection.EvalError):
            evals.run.run(self.root, "hello", Settings.load(), mode="multi", no_compact=True)

    def test_a_task_run_the_loop_stopped_says_why_next_to_its_checks(self):
        from bonsai.evals import suitereport

        def stopped(opts, settings):
            (opts.directory / "hello.txt").write_text("hello\n")
            opts.stop_reason = "T5 filled the context 2 sessions in a row after it was re-planned"
            return 2
        with mock.patch.object(evals.run, "run_task", side_effect=stopped):
            rc, out = self.capture(evals.run.run, self.root, "hello", Settings.load(), mode="multi")
        rdir = next((self.root / "runs").iterdir())
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual(info["status"], "stopped", out)
        self.assertIn("re-planned", info["stop_reason"])
        self.assertIn("- status: **stopped** (T5 filled the context", (rdir / "report.md").read_text())
        self.assertEqual(suitereport._run_and_checks(info), "run stopped; pass")
        self.assertEqual(suitereport._run_and_checks({**info, "status": "complete"}), "pass")

    def test_a_retired_suite_keeps_its_runs_and_finishes_but_starts_no_pass(self):
        from bonsai.config import Settings
        legacy = self.root / "suites" / "legacy"
        legacy.mkdir()
        (legacy / "old.txt").write_text("# Retired: now nightly\nhello --mode single -p long\n")
        self.assertEqual(self.suites.retired_names(self.root), ["old"])
        self.assertNotIn("old", self.suites.names(self.root))
        self.assertTrue(self.suites.exists(self.root, "old"))
        rdir = self._reference_run("2026-01-01-0900-hello-single-long", "bonsai/bonsai-long")
        info = json.loads((rdir / "run.json").read_text())
        info.update({"suite": "old", "suite_entry": "hello --mode single -p long", "suite_run": "p1",
                     "harness": "kilo"})
        (rdir / "run.json").write_text(json.dumps(info))
        self.suites.write_pass(self.root, self.suites.Pass("p1", "old", status="complete", harness="kilo"))
        suite = self.suites.parse(self.root, "old", Settings.load())
        self.assertTrue(suite.retired)
        self.assertEqual(suite.done, 1)                               # its run still counts
        rc, out = self.capture(self.suites.list_suite, self.root, "old", Settings.load())
        self.assertEqual(rc, 0, out)
        self.assertIn("retired", out)
        with self.assertRaises(evals.collection.EvalError) as caught:   # the pass is complete: no new one
            self.suites.run(self.root, "old", Settings.load(), assume_yes=True)
        self.assertIn("Retired: now nightly", str(caught.exception))
        rc, out = self.capture(evals.collection.list_runs, self.root, Settings.load())
        self.assertIn("retired, for their runs and passes", out)
        # an active suite of the same name wins over the retired one
        (self.root / "suites" / "old.txt").write_text("hello --mode single -p lite\n")
        self.assertEqual(self.suites.retired_names(self.root), [])
        self.assertFalse(self.suites.parse(self.root, "old", Settings.load()).retired)

    def test_the_first_choice_is_listed_first(self):
        (self.root / "suites" / "16g-defaults.txt").write_text("hello --mode single -p long\n")
        (self.root / "suites" / "16g-all.txt").write_text("hello --mode single -p long\n")
        self.assertEqual(self.suites.names(self.root)[0], self.suites.FIRST)

    def test_report_of_a_pass(self):
        from bonsai.evals import suitereport
        (self.root / "suites" / "small.txt").write_text("# two lines\nhello --mode single -p long\n"
                                                         "hello --mode single -p lite\n")
        rdir = self._reference_run("2026-01-01-0900-hello-single-long", "bonsai/bonsai-long")
        info = json.loads((rdir / "run.json").read_text())
        info.update({"suite": "small", "suite_entry": "hello --mode single -p long", "suite_run": "p1",
                     "harness": "kilo", "seconds": 3600, "bonsai": "0.3.0", "kilo": "7.8",
                     "checks": [{"name": "hidden", "passed": False,
                                 "summary": "/Users/someone/evals/problems/hello/check/run.sh: 2 failed"}]})
        (rdir / "run.json").write_text(json.dumps(info))
        self.suites.write_pass(self.root, self.suites.Pass("p1", "small", status="stopped"))
        self.assertEqual(suitereport.write(self.root, "small", Settings.load()), 0)
        text = (self.root / "passes" / "small" / "p1" / "report.md").read_text()
        self.assertIn("# small, pass `p1`", text)
        self.assertIn("| 1 | hello | single | long · kilo · high | FAIL: hidden (~/evals/problems/", text)
        self.assertNotIn("/Users/someone", text)
        self.assertIn("line 2 (hello single lite · kilo · high): not run", text)
        self.assertFalse((self.root / "passes" / "small" / "p1" / "analysis.md").exists())
        # --run takes part of a pass id; the runs are matched by the full id
        self.suites.write_pass(self.root, self.suites.Pass("2026-01-02-0800-m1-16g", "small"))
        (self.root / "passes" / "small" / "p1" / "report.md").unlink()
        self.assertEqual(suitereport.write(self.root, "small", Settings.load(), run_ref="p1"), 0)
        self.assertIn("| 1 | hello |", (self.root / "passes" / "small" / "p1" / "report.md").read_text())
        info["suite_run"] = "2026-01-02-0800-m1-16g"
        (rdir / "run.json").write_text(json.dumps(info))
        with mock.patch.object(self.suites, "show") as show:
            self.assertEqual(self.suites.run(self.root, "small", Settings.load(), list_only=True,
                                             run_ref="2026-01-02"), 0)
        suite = show.call_args[0][0]
        self.assertEqual(suite.run.id, "2026-01-02-0800-m1-16g")
        self.assertEqual(suite.done, 1)

    def test_cost_estimate_from_earlier_runs(self):
        self._reference_run("2026-01-01-hello-single-long", "bonsai/bonsai-long")
        (self.root / "suites" / "paid.txt").write_text(
            'price prov/cached {"input": 1.0, "output": 4.0, "cache_read": 0.1}\n'
            'price prov/plain {"input": 1.0, "output": 4.0}\n'
            "hello --mode single -m prov/cached\n"
            "hello --mode single -m prov/plain\n"
            "hello -m prov/plain            # multi: no earlier run\n"
            "hello --mode single -m prov/unpriced\n"
            "hello --mode single -p long    # local: free\n")
        models = {"prov/cached", "prov/plain", "prov/unpriced"}
        with mock.patch.object(self.suites, "_kilo_models", return_value=models):
            suite = self.suites.parse(self.root, "paid", Settings.load())
        self.assertEqual(suite.errors, [])
        est = self.suites.estimates(self.root, suite)
        by_model = {e.model or e.profile: est.get(e.line) for e in suite.entries if e.mode == "single"}
        # 1M prompt tokens (100K of them new context), 50K out
        self.assertAlmostEqual(by_model["prov/cached"].low, 0.39)       # 0.1 + 0.9 * 0.1 + 0.2
        self.assertAlmostEqual(by_model["prov/cached"].high, 1.2)       # 1.0 + 0.2
        self.assertAlmostEqual(by_model["prov/plain"].low, 1.2)         # no cache price: one figure
        self.assertIsNone(by_model["prov/unpriced"])
        local = next(e for e in suite.entries if e.profile == "long")
        self.assertNotIn(local.line, est)                               # local runs aren't estimated
        text = "\n".join(self.suites.plan_summary(self.root, suite, est))
        self.assertIn("estimated cost of 2 cloud runs: $1.59–$2.40; 2 more without an estimate", text)
        self.assertIn("no price line for prov/unpriced", text)
        self.assertIn("no finished run to estimate from for: hello multi", text)
        self.assertIn("order of magnitude", text)

        # once the model itself has run, what it cost is the estimate
        self._reference_run("2026-01-02-hello-single-prov-plain", "prov/plain", cost=3.0)
        est = self.suites.estimates(self.root, suite)
        plain = next(e for e in suite.entries if e.model == "prov/plain" and e.mode == "single")
        self.assertEqual((est[plain.line].low, est[plain.line].high, est[plain.line].measured), (3.0, 3.0, True))
        with mock.patch.object(self.suites, "_kilo_models", return_value=models):
            rc, out = self.capture(self.suites.run, self.root, "paid", Settings.load(), list_only=True)
        self.assertIn("≈ $3.00", out)
        self.assertIn("estimated cost of 2 cloud runs: $3.39–$4.20", out)   # 3.00 + the cached estimate
        rc, out = self.capture(evals.collection.list_runs, self.root)
        self.assertIn("cost", out)
        self.assertIn("$3.00", out)                                     # what the cloud run cost

    def test_no_compact_lines(self):
        (self.root / "suites" / "nc.txt").write_text("hello --mode single -p lite --no-compact --max-minutes 240\n"
                                                      "hello -p lite --no-compact\n")
        suite = self.suites.parse(self.root, "nc", Settings.load())
        one, two = suite.entries
        self.assertTrue(one.no_compact)
        self.assertEqual(one.key, "hello --mode single -p lite --max-minutes 240 --no-compact")
        self.assertEqual(one.error, "")
        self.assertIn("--no-compact is for --mode single", two.error)

    def test_bad_price_lines(self):
        for body, msg in (('{"input": 1}', "`output` is missing"), ('{"input": 1, "output": -2}', "must be a number"),
                          ('{"input": 1, "output": 2, "cached": 1}', "unknown key `cached`"), ("1.5", "write it as")):
            (self.root / "suites" / "bad.txt").write_text(f"price prov/x {body}\nhello -p long\n")
            suite = self.suites.parse(self.root, "bad", Settings.load())
            self.assertIn(msg, " ".join(suite.errors), body)

    def test_cloud_suite_needs_a_yes(self):
        (self.root / "suites" / "paid.txt").write_text("hello --mode single -m prov/x\n")
        with mock.patch.object(self.suites, "_kilo_models", return_value={"prov/x"}), \
                mock.patch.object(evals.run, "run") as fake, mock.patch("sys.stdin.isatty", return_value=False):
            rc, out = self.capture(self.suites.run, self.root, "paid", Settings.load())
            self.assertEqual(rc, 1)
            self.assertIn("start it with -y", out)
            fake.assert_not_called()
            fake.return_value = 0
            rc, out = self.capture(self.suites.run, self.root, "paid", Settings.load(), assume_yes=True)
            fake.assert_called_once()

    def test_runs_pending_entries_once_and_resumes(self):
        rc, out = self.capture(self.suites.run, self.root, "nightly", Settings.load())
        self.assertEqual(rc, 0, out)
        runs = sorted((self.root / "runs").iterdir())
        self.assertEqual(len(runs), 2)                       # invalid lines are skipped
        info = json.loads((runs[0] / "run.json").read_text())
        self.assertEqual((info["suite"], info["suite_entry"]), ("nightly", "hello --mode single -p long"))
        self.assertTrue(info["suite_run"] and info["suite_run"] != "legacy")
        self.assertIn("unknown profile `nope`", out)
        self.assertIn("unknown problem 'missing-problem'", out)
        self.assertIn("hello --bogus", out)                  # an unparsable line is shown as written
        self.assertIn("2/5 done", out)

        # the pass is complete: the next invocation starts a new pass, not "nothing left"
        first_pass = info["suite_run"]
        rc, out = self.capture(self.suites.run, self.root, "nightly", Settings.load())
        runs = sorted((self.root / "runs").iterdir())
        self.assertEqual(len(runs), 4)
        self.assertNotEqual(json.loads((runs[-1] / "run.json").read_text())["suite_run"], first_pass)
        self.assertEqual(len(self.suites.read_passes(self.root, "nightly")), 2)
        self.assertIn("again (a new pass):  bonsai eval run nightly", out)

        rc, out = self.capture(self.suites.suites_table, self.root, Settings.load())
        self.assertIn("2/5 done", out)
        self.assertIn("A test suite", out)
        self.assertIn("latest pass", out)
        latest = self.suites.read_passes(self.root, "nightly")[-1].id
        self.assertNotIn(latest, out)                        # the id is in `eval list nightly`; the
        self.assertNotIn("complete", out)                    # description gets the room

        rc, out = self.capture(self.suites.list_suite, self.root, "nightly", Settings.load())
        self.assertIn("Passes", out)
        self.assertEqual(out.split("Passes")[1].count(" complete "), 2)
        self.assertIn("bonsai eval list nightly --pass <pass>", out)

    def _made_run(self, runs: list):
        """A stand-in for evals.run.run that records a finished run for the suite entry."""
        def made(root, problem, settings, **kw):
            rid = f"made-{len(runs) + 1}"
            rdir = self.root / "runs" / rid
            rdir.mkdir(parents=True, exist_ok=True)
            (rdir / "run.json").write_text(json.dumps({
                "id": rid, "problem": problem, "mode": kw.get("mode", "multi"),
                "suite": kw["suite"], "suite_run": kw["suite_run"], "suite_entry": kw["suite_entry"],
                "harness": kw.get("harness", "kilo"), "status": "complete"}))
            runs.append(rid)
            return 0
        return made

    def test_each_pass_is_its_own_collection_of_runs(self):
        (self.root / "suites" / "twice.txt").write_text("hello -p long\nhello -m prov/x\n")
        made = self._made_run([])
        with mock.patch.object(self.suites, "_kilo_models", return_value={"prov/x"}), \
                mock.patch.object(evals.run, "run", side_effect=made) as fake:
            rc, out = self.capture(self.suites.run, self.root, "twice", Settings.load(), assume_yes=True)
            self.assertEqual(rc, 0, out)
            self.assertEqual(fake.call_count, 2)
            self.assertEqual([r.status for r in self.suites.read_passes(self.root, "twice")], ["complete"])
            # the pass is complete, so this starts a second pass rather than doing nothing
            rc, out = self.capture(self.suites.run, self.root, "twice", Settings.load(), assume_yes=True)
            self.assertEqual(rc, 0, out)
            self.assertEqual(fake.call_count, 4)
        passes = self.suites.read_passes(self.root, "twice")
        self.assertEqual([r.status for r in passes], ["complete", "complete"])
        by_pass = {}
        for p in (self.root / "runs").iterdir():
            info = json.loads((p / "run.json").read_text())
            by_pass.setdefault(info["suite_run"], []).append(p.name)
        self.assertEqual(sorted(len(v) for v in by_pass.values()), [2, 2])
        self.assertEqual(len(by_pass), 2)

    def test_failed_run_ends_its_entry_for_the_pass(self):
        record = self.suites.Pass("2026-01-01-1200-m1", "nightly", started="2026-01-01T12:00:00",
                                      status="complete", harness="kilo")
        self.suites.write_pass(self.root, record)
        rdir = self.root / "runs" / "failed-one"
        rdir.mkdir()
        (rdir / "run.json").write_text(json.dumps({
            "id": "failed-one", "suite": "nightly", "suite_run": record.id,
            "suite_entry": "hello --mode single -p long", "harness": "kilo", "status": "failed",
            "metrics": {"context_full": 3}}))
        suite = self.suites.parse(self.root, "nightly", Settings.load())
        self.assertEqual(len(suite.entries[0].failed), 1)
        self.assertNotIn(suite.entries[0], suite.todo)
        rc, out = self.capture(self.suites.show, suite)
        self.assertIn("failed", out)
        self.assertIn("context full ×3", out)
        # a rerun (the pass has nothing left) starts a new pass and tries it again
        with mock.patch.object(evals.run, "run", side_effect=self._made_run([])) as fake:
            rc, out = self.capture(self.suites.run, self.root, "nightly", Settings.load(), assume_yes=True)
        self.assertEqual(rc, 0, out)
        self.assertEqual(fake.call_count, 2)

    def test_leftover_running_is_failed_not_in_progress(self):
        record = self.suites.Pass("2026-01-01-1200-m1", "nightly", started="2026-01-01T12:00:00",
                                      status="running", harness="kilo")
        self.suites.write_pass(self.root, record)
        rdir = self.root / "runs" / "killed-one"
        (rdir / "repo").mkdir(parents=True)
        (rdir / "run.json").write_text(json.dumps({
            "id": "killed-one", "suite": "nightly", "suite_run": record.id,
            "suite_entry": "hello --mode single -p long", "harness": "kilo", "status": "running"}))
        suite = self.suites.parse(self.root, "nightly", Settings.load())
        self.assertEqual(len(suite.entries[0].failed), 1)
        self.assertEqual(suite.entries[0].failed[0][1]["status"], "failed")
        self.assertTrue(suite.entries[0].failed[0][1]["stale"])
        rc, out = self.capture(evals.collection.list_runs, self.root)
        self.assertIn("failed", out)
        self.assertNotIn("running", out)

    def test_interrupted_run_stops_the_suite_and_is_retried(self):
        with mock.patch.object(evals.run, "run", return_value=130) as fake:
            rc, out = self.capture(self.suites.run, self.root, "nightly", Settings.load())
        self.assertEqual(rc, 130)
        self.assertEqual(fake.call_count, 1)
        self.assertIn("`bonsai eval run nightly` continues it", out)
        # an interrupted run belongs to the pass that was stopped: the next call resumes that pass
        run_id = self.suites.read_passes(self.root, "nightly")[0].id
        rdir = self.root / "runs" / "x"
        rdir.mkdir()
        (rdir / "run.json").write_text(json.dumps({"suite": "nightly", "suite_run": run_id,
                                                   "suite_entry": "hello --mode single -p long",
                                                   "status": "interrupted"}))
        entries = self.suites.parse(self.root, "nightly", Settings.load()).entries
        self.assertEqual([len(e.runs) for e in entries[:2]], [0, 0])
        self.assertEqual(len(entries[0].attempts), 1)

    def test_unknown_suite(self):
        with self.assertRaises(evals.collection.EvalError):
            self.suites.parse(self.root, "nope", Settings.load())

    def test_profiles_defined_in_the_suite(self):
        (self.root / "suites" / "window.txt").write_text(
            "# Window sizes\n"
            "hello --mode single -p wide        # may come before its definition\n"
            'profile wide {"context": 65536, "kv": "f16", "wired_gb": 12.0}\n'
            'profile long {"context": 1}\n'
            'profile bad {"context": "big"}\n'
            'profile typo {"contxt": 1}\n'
            "hello --mode single -p typo\n")
        with mock.patch.object(evals.run, "run", return_value=0) as fake:
            rc, out = self.capture(self.suites.run, self.root, "window", Settings.load())
        self.assertEqual(rc, 0, out)
        self.assertEqual(fake.call_count, 1)
        used = fake.call_args[0][2]
        self.assertEqual((used.profiles["wide"].context, used.profiles["wide"].kv), (65536, "f16"))
        self.assertNotIn("wide", Settings.load().profiles)          # only for this suite's runs
        self.assertEqual(used.profiles["long"].context, Settings.load().profiles["long"].context)
        self.assertIn("wide: defined in this suite", out)
        self.assertIn("`long` is a built-in profile", out)
        self.assertIn("`context` must be int", out)
        self.assertIn("unknown key `contxt`", out)
        self.assertIn("unknown profile `typo`: define it in the suite", out)
        self.assertIn("Window sizes", out)                           # the suite's description

    def test_unknown_cloud_models_are_invalid_before_anything_runs(self):
        (self.root / "suites" / "cloud.txt").write_text("hello -m prov/known\nhello -m prov/gone\n")
        with mock.patch.object(self.suites, "_kilo_models", return_value={"prov/known"}):
            suite = self.suites.parse(self.root, "cloud", Settings.load())
        self.assertEqual(suite.entries[0].error, "")
        self.assertIn("Kilo has no model `prov/gone`", suite.entries[1].error)
        with mock.patch.object(self.suites, "_kilo_models", return_value=None):
            suite = self.suites.parse(self.root, "cloud", Settings.load())
        self.assertIn("needs Kilo's model list", suite.entries[0].error)

    def test_summary_before_start(self):
        (self.root / "suites" / "mix.txt").write_text("hello -p long --max-minutes 90\nhello -m prov/x\n")
        with mock.patch.object(self.suites, "_kilo_models", return_value={"prov/x"}):
            suite = self.suites.parse(self.root, "mix", Settings.load())
        text = "\n".join(self.suites.plan_summary(self.root, suite))
        self.assertIn("2 runs to go, one after another (1 on this Mac, 1 on cloud models)", text)
        self.assertIn("1.5 h or 24 h", text)
        self.assertIn("cost money", text)

    def test_quick_failures_stop_the_suite(self):
        (self.root / "suites" / "three.txt").write_text("hello -p long\nhello -p lite\nhello -p fast\n")
        with mock.patch.object(evals.run, "run", return_value=1) as fake:
            rc, out = self.capture(self.suites.run, self.root, "three", Settings.load())
        self.assertEqual(rc, 1)
        self.assertEqual(fake.call_count, 2)
        self.assertIn("two runs in a row failed", out)

    def test_setup_problems_stop_before_the_first_run(self):
        with mock.patch("bonsai.preflight.require_kilo_setup", side_effect=SystemExit(1)), \
                mock.patch.object(evals.run, "run") as fake:
            with self.assertRaises(SystemExit):
                self.capture(self.suites.run, self.root, "nightly", Settings.load())
        fake.assert_not_called()

    def test_eval_list_shows_suites_and_a_suite_its_lines_and_passes(self):
        from bonsai import cli
        ev = ["eval", "--evals", str(self.root)]
        rc, out = self.capture(cli.main, [*ev, "list"])
        self.assertEqual(rc, 0, out)
        self.assertIn("Suites", out)
        self.assertIn("nightly", out)
        rc, out = self.capture(cli.main, [*ev, "list", "nightly"])
        self.assertEqual(rc, 0, out)
        self.assertIn("suite nightly", out)
        self.assertIn("start or continue:  bonsai eval run nightly", out)

    def test_eval_run_takes_a_suite_and_keeps_problem_options_for_problems(self):
        from bonsai import cli
        ev = ["eval", "--evals", str(self.root)]
        with mock.patch.object(self.suites, "run", return_value=0) as suite_run:
            rc, out = self.capture(cli.main, [*ev, "run", "nightly", "--new", "-y"])
        self.assertEqual(rc, 0, out)
        self.assertTrue(suite_run.call_args.kwargs["fresh"])
        rc, out = self.capture(cli.main, [*ev, "run", "nightly", "-p", "long"])
        self.assertEqual(rc, 1)
        self.assertIn("a suite's lines set these", out)
        rc, out = self.capture(cli.main, [*ev, "run", "hello", "--new"])
        self.assertEqual(rc, 1)
        self.assertIn("--new and --pass are for suites", out)
        with mock.patch.object(self.suites, "run", return_value=0) as suite_run:
            rc, out = self.capture(cli.main, [*ev, "run", "nightly", "--dry-run"])
        self.assertTrue(suite_run.call_args.kwargs["list_only"])

    def test_dash_m_names_the_local_model_of_a_suite_or_problem(self):
        from bonsai import cli
        ev = ["eval", "--evals", str(self.root)]
        with mock.patch.object(self.suites, "run", return_value=0) as suite_run:
            rc, out = self.capture(cli.main, [*ev, "run", "nightly", "-m", "qwen4", "-y"])
        self.assertEqual(rc, 0, out)                   # the one option a suite takes
        self.assertEqual(suite_run.call_args.args[2].model, "qwen4")
        self.assertEqual(suite_run.call_args.kwargs["model_flag"], "qwen4")
        self.assertEqual(Settings.load().model, "qwen4")     # for this command (and its runs) …
        os.environ.pop("BONSAI_MODEL")
        self.assertNotIn('"qwen4"', Settings.path().read_text() if Settings.path().exists() else "")
        with mock.patch.object(evals.run, "run", return_value=0) as problem_run:
            rc, out = self.capture(cli.main, [*ev, "run", "hello", "-m", "qwen4", "-p", "fast"])
        self.assertEqual(rc, 0, out)
        self.assertEqual(problem_run.call_args.kwargs["model"], "")      # not a cloud model
        self.assertEqual(problem_run.call_args.args[2].profile("fast").name, "qwen4-fast")
        os.environ.pop("BONSAI_MODEL")
        with mock.patch.object(evals.run, "run", return_value=0) as problem_run:
            rc, out = self.capture(cli.main, [*ev, "run", "hello", "-m", "anthropic/claude-x"])
        self.assertEqual(problem_run.call_args.kwargs["model"], "anthropic/claude-x")
        self.assertNotIn("BONSAI_MODEL", os.environ)

        (self.root / "suites" / "fixed.txt").write_text("hello --mode single -p long --harness pi\n"
                                                         "hello --mode single -m qwen4 --harness pi\n")
        suite = self.suites.parse(self.root, "fixed", Settings.load(), check_models=False)
        self.assertIn("-p qwen4:fast", suite.entries[1].error)

    def test_eval_run_takes_several_names_and_runs_them_in_order(self):
        from bonsai import cli
        ev = ["eval", "--evals", str(self.root)]
        (self.root / "suites" / "later.txt").write_text("# Later\nhello -p long --harness pi --max-minutes 30\n")
        order = []
        with mock.patch.object(self.suites, "run", side_effect=lambda r, n, *x, **k: order.append(n) or 0) as s_run, \
                mock.patch.object(evals.run, "run", side_effect=lambda r, n, *x, **k: order.append(n) or 1):
            rc, out = self.capture(cli.main, [*ev, "run", "nightly", "hello", "later", "nightly", "-y"])
        self.assertEqual(order, ["nightly", "hello", "later"])      # in order, a repeated name once
        self.assertEqual(rc, 1, out)                                # hello failed; later still ran
        self.assertTrue(all(c.kwargs["assume_yes"] for c in s_run.call_args_list))
        self.assertIn("problem hello: exit 1", out)
        self.assertIn("suite later: done", out)

        # One caffeinate for the whole queue: a Mac idle for hours slept between two suites
        events = []

        class Awake:
            def terminate(self):
                events.append("released")
        with mock.patch("bonsai.proc.keep_awake", side_effect=lambda: events.append("held") or Awake()), \
                mock.patch.object(self.suites, "run", side_effect=lambda r, n, *x, **k: events.append(n) or 0), \
                mock.patch.object(evals.run, "run", side_effect=lambda r, n, *x, **k: events.append(n) or 0):
            rc, out = self.capture(cli.main, [*ev, "run", "nightly", "later", "-y"])
        self.assertEqual(events, ["held", "nightly", "later", "released"])

        order.clear()
        with mock.patch.object(self.suites, "run", side_effect=lambda r, n, *x, **k: order.append(n) or 130), \
                mock.patch.object(evals.run, "run", side_effect=AssertionError("ran after Ctrl-C")):
            rc, out = self.capture(cli.main, [*ev, "run", "nightly", "hello", "-y"])
        self.assertEqual((rc, order), (130, ["nightly"]))
        self.assertIn("not started: problem hello", out)

        with mock.patch.object(self.suites, "run", side_effect=AssertionError("started")), \
                mock.patch.object(evals.run, "run", side_effect=AssertionError("started")):
            for words, why in ((["nightly", "nope"], "no problem or suite `nope`"),
                               (["hello", "nightly", "-p", "long"], "a suite's lines set these"),
                               (["nightly", "later", "--pass", "x"], "--pass names one suite's pass"),
                               (["nightly", "hello", "--new"], "--new and --pass are for suites")):
                rc, out = self.capture(cli.main, [*ev, "run", *words, "-y"])
                self.assertEqual(rc, 1, words)
                self.assertIn(why, flat(out), words)

    def test_a_suite_waits_for_another_local_run(self):
        other = [{"project": str(self.tmp / "x"), "pid": 4242, "local": True, "profile": "max"}]
        with mock.patch("bonsai.runners.running_tasks", return_value=other), mock.patch.object(evals.run, "run") as run:
            rc, out = self.capture(self.suites.run, self.root, "nightly", Settings.load(), assume_yes=True)
        self.assertEqual(rc, 1)
        run.assert_not_called()
        self.assertIn("perhaps an earlier start of this suite", flat(out))

    def test_bench_lines(self):
        from bonsai import bench
        (self.root / "suites" / "speed.txt").write_text(
            "# Speed\n"
            'profile wide {"context": 65536, "kv": "q8_0", "ubatch": 256}\n'
            "bench -p wide --sizes 32000,4000\n"
            "bench -p lite --sizes 100000          # does not fit 48K\n"
            "bench -p nope\n"
            "bench --sizes 4000\n"
            "hello --mode single -p long\n")
        suite = self.suites.parse(self.root, "speed", Settings.load())
        first = suite.entries[0]
        self.assertEqual((first.kind, first.profile, first.size_list, first.error), ("bench", "wide", [4000, 32000], ""))
        self.assertEqual(first.key, "bench -p wide --sizes 4000,32000 --max-tokens 128")
        self.assertIn("no size fits", suite.entries[1].error)
        self.assertIn("unknown profile `nope`", suite.entries[2].error)
        self.assertIn("bench line", suite.entries[3].error)

        def fake_bench(settings, profile, sizes, max_tokens):
            self.assertEqual((profile.name, profile.ubatch, sizes, max_tokens), ("wide", 256, [4000, 32000], 128))
            return [bench.Sample("wide", 65536, "q8_0", s, prompt_tokens=s, decode_tps=6.0 - s / 10000,
                                 peak_wired_gb=12.1) for s in sizes]

        with mock.patch.object(bench, "bench_profile", side_effect=fake_bench), \
                mock.patch("bonsai.preflight.ensure_server") as ensure, \
                mock.patch.object(evals.run, "run", return_value=0) as run:
            rc, out = self.capture(self.suites.run, self.root, "speed", Settings.load())
        self.assertEqual(rc, 0, out)
        ensure.assert_called_once()
        self.assertEqual(run.call_count, 1)                    # the eval run line, after the bench
        files = list((self.root / "benches" / "speed").glob("*-wide.json"))
        self.assertEqual(len(files), 1)
        info = json.loads(files[0].read_text())
        self.assertEqual((info["kind"], info["status"], info["suite_entry"]), ("bench", "complete", first.key))
        self.assertEqual([r["target_tokens"] for r in info["results"]], [4000, 32000])
        self.assertIn("--cache-ram", info["server_flags"])
        # finished: shown as done, not run again
        suite = self.suites.parse(self.root, "speed", Settings.load())
        self.assertEqual(len(suite.entries[0].runs), 1)
        self.assertNotIn(suite.entries[0], suite.todo)
        rc, out = self.capture(self.suites.show, suite)
        self.assertIn("4K–32K, 2 sizes", out)
        self.assertIn("5.6–2.8 t/s · wired ≤ 12.1 GB", out)

    def test_server_log_of_a_run(self):
        log = self.tmp / "server.log"
        log.write_text("before the run\n")
        with mock.patch.object(evals.run.server, "log_file", return_value=log):
            mark = evals.run.server_log_mark()
            with open(log, "a") as fh:
                fh.write('[INFO] Request 127.0.0.1 "POST /v1/chat/completions HTTP/1.1" 200\n'
                         "5.30.188.777 I slot print_timing: id  0 | task 3 | n_gen =    100, tg =   6.13 t/s\n"
                         "5.38.850.056 I slot print_timing: id  0 | task 3 |    graphs reused =        151\n"
                         "5.38.850.000 I slot print_timing: id  0 | task 3 | prompt eval time =  1.0 ms\n"
                         f"0.00.176.344 I srv    load_model: loading model '{Path.home()}/m.gguf'\n"
                         "[WARN] group: starting bonsai-long failed: upstream command exited prematurely\n")
            dest = self.tmp / "out" / "server.log"
            evals.run.save_server_log(dest, mark)
        lines = dest.read_text().splitlines()
        self.assertEqual(len(lines), 3, lines)
        self.assertIn("prompt eval time", lines[0])
        self.assertIn("'~/m.gguf'", lines[1])
        self.assertIn("exited prematurely", lines[2])

    def test_shipped_suites_are_valid(self):
        """The suites in this repository's evals/ must run without extra setup."""
        repo_evals = Path(__file__).resolve().parents[1] / "evals"
        for name in self.suites.names(repo_evals):
            suite = self.suites.parse(repo_evals, name, Settings.load(), check_models=False)
            self.assertEqual(suite.errors, [], name)
            self.assertEqual([e.text for e in suite.entries if e.error], [], name)

    def test_shipped_problem_sources_match_their_commit(self):
        """A problem that ships its source folder pins it: editing a file needs a new commit."""
        repo_evals = Path(__file__).resolve().parents[1] / "evals"
        for name in evals.collection.problem_names(repo_evals):     # not Finder's .DS_Store
            pdir = repo_evals / "problems" / name
            spec = json.loads((pdir / "problem.json").read_text())
            source = pdir / spec["repo"]
            if "://" in spec["repo"] or not source.is_dir() or (source / ".git").exists():
                continue
            sha = evals.run.source_commit(source, self.tmp / pdir.name)
            self.assertTrue(sha.startswith(spec["commit"]), f"{pdir.name}: source is commit {sha[:7]}")


class ReportSessionsTests(unittest.TestCase):
    def test_sessions_table_in_report(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "logs").mkdir()
        recs = [{"n": 1, "task": "T0", "seconds": 600, "tools": 4, "peak_context": 20000, "task_status": "done",
                 "rc": 0, "avg_tok_per_s": 6.0},
                {"n": 2, "task": "T1", "started": "2026-12-02T20:30:00", "seconds": 900, "tools": 7, "tool_errors": 1, "peak_context": 30000,
                 "task_status": "done", "rc": 0, "avg_tok_per_s": 5.5, "peak_wired_gb": 12.1}]
        (tmp / "logs" / "iterations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
        lines = evals.report._sessions_markdown(tmp, 98304)
        self.assertIn("## Sessions", lines)
        self.assertIn("| 02 | 20:30 | T1 | done | 15m00s | 7 (1✗) | 30.0K  30% | 5.5 | 12.1 GB |  |  |", lines)
        (tmp / "logs" / "iterations.jsonl").write_text(json.dumps(recs[0]) + "\n")
        self.assertEqual(evals.report._sessions_markdown(tmp, 98304), [])     # one session: nothing to compare


class EvalOverviewTests(_EvalBase):
    def test_bare_eval_shows_overview(self):
        from bonsai import cli
        rc, out = self.capture(cli.main, ["eval", "--evals", str(self.root)])
        self.assertEqual(rc, 0, out)
        self.assertIn("problems", out)
        self.assertIn("Getting started", out)
        self.assertIn("bonsai eval run hello --dry-run", out)

    def test_no_collection_explains_where_to_get_one(self):
        from bonsai import cli
        empty = Path(tempfile.mkdtemp())        # outside self.tmp, which holds evals/
        self.addCleanup(shutil.rmtree, empty, True)
        old = os.getcwd()
        os.chdir(empty)
        try:
            rc, out = self.capture(cli.main, ["eval"])
            self.assertEqual(rc, 0, out)
            self.assertIn("git clone https://github.com/jscheithe/bonsai-mac", out)
            rc, out = self.capture(cli.main, ["eval", "list"])
            self.assertEqual(rc, 1)
        finally:
            os.chdir(old)


class CollectionInRepoTests(IsolatedTest):
    """The repository's own evals/: every suite parses, and every run keeps its suite's definition."""
    ROOT = Path(__file__).resolve().parents[1] / "evals"

    def test_every_run_and_benchmark_names_a_suite_that_exists(self):
        from bonsai.evals import suites
        named = set()
        for p in list(self.ROOT.glob("runs/*/run.json")) + list(self.ROOT.glob("benches/*/*.json")):
            suite = json.loads(p.read_text()).get("suite")
            if suite:
                named.add(suite)
        missing = sorted(n for n in named if not suites.exists(self.ROOT, n))
        self.assertEqual(missing, [], "rename or remove a suite with runs by moving it to suites/legacy/")

    def test_every_suite_parses(self):
        from bonsai.evals import suites
        settings = Settings.load()
        for name in suites.names(self.ROOT) + suites.retired_names(self.ROOT):
            suite = suites.parse(self.ROOT, name, settings, check_models=False)
            self.assertEqual(suite.errors, [], name)
            local = [e for e in suite.entries if not e.model]
            self.assertEqual([(e.line, e.error) for e in local if e.error], [], name)
        self.assertEqual(suites.names(self.ROOT)[0], suites.FIRST)
        self.assertTrue(all(n.startswith(("16g-", "cloud-")) for n in suites.names(self.ROOT)))

    def test_local_suite_lines_name_their_harness_and_time_limit_and_appear_once(self):
        # A pass takes the harness bonsai picks for lines without --harness, and a line
        # without --max-minutes gets 24 hours; a line in two suites runs twice in a clean
        # round. A -debug suite reruns lines of another suite, to see whether a result repeats.
        from bonsai.evals import suites
        settings = Settings.load()
        repeats = tuple(n for n in suites.names(self.ROOT) if n.endswith("-debug"))
        seen = {}
        for name in sorted(suites.names(self.ROOT), key=lambda n: n in repeats):
            for e in suites.parse(self.ROOT, name, settings, check_models=False).entries:
                if e.kind != "run" or e.model:
                    continue
                self.assertRegex(e.text, r"--harness \w+", f"{name}: {e.text}")
                self.assertGreater(e.max_minutes, 0, f"{name}: {e.text}")
                if name not in repeats:
                    self.assertNotIn(e.key, seen, f"{name} and {seen.get(e.key)}: {e.text}")
                    seen[e.key] = name
                else:     # so its runs compare with the other suite's
                    self.assertIn(e.key, seen, f"{name} only repeats lines of other suites: {e.text}")

    def test_list_on_every_problem_and_suite(self):
        from bonsai.evals import collection, info, suites
        settings = Settings.load()
        rc, out = self.capture(collection.list_runs, self.ROOT, settings)
        self.assertEqual(rc, 0, out)
        self.assertIn("16g-defaults", out)
        for name in collection.problem_names(self.ROOT):
            rc, out = self.capture(info.problem_info, self.ROOT, name, settings)
            self.assertEqual(rc, 0, out)
            self.assertIn("The prompt", out, name)
        for name in suites.names(self.ROOT) + suites.retired_names(self.ROOT):
            rc, out = self.capture(suites.list_suite, self.ROOT, name, settings)
            self.assertEqual(rc, 0, out)
            self.assertIn("About", out, name)
        rc, out = self.capture(suites.list_suite, self.ROOT, "16g-defaults", settings)
        self.assertIn("start here", out)
        self.assertIn("Speed and memory of the two defaults (~30 min): one cold prompt per size, so decode", out)
        self.assertNotIn("Start or continue", out)        # the command is shown at the end instead
        self.assertIn("agent runs", out)                   # the sum of the time limits
        rc, out = self.capture(info.problem_info, self.ROOT, "parson-json-pointer", settings)
        self.assertIn("hidden pointer tests (44)", out)    # counted from a run's check summary


class SuiteSectionTests(unittest.TestCase):
    def test_first_sentence(self):
        from bonsai.evals.suites import first_sentence
        self.assertEqual(first_sentence(["One night: the", "defaults. More here.", "", "Other"]),
                         "One night: the defaults.")
        self.assertEqual(first_sentence(["word " * 40], 30), "word word word word word word …")

    def test_sections_take_the_comment_above_each_group(self):
        from bonsai.evals.suites import _sections
        path = Path(tempfile.mkdtemp()) / "s.txt"
        self.addCleanup(shutil.rmtree, path.parent, True)
        path.write_text("# The suite.\n# More.\n\nprofile x {}\n# 1. First group. Details.\na\nb\n\n"
                        "# 2) Second\n# group\nc\n")
        self.assertEqual(_sections(path), {6: "First group.", 7: "First group.", 11: "Second group"})


class SummaryTests(IsolatedTest):
    def _run(self, rid, machine, tag, problem="hello", status="complete", hidden=(3, 3), seconds=3600, **extra):
        rdir = self.root / "runs" / rid
        rdir.mkdir(parents=True)
        checks = [{"name": "make test", "passed": True, "summary": "Tests passed: 10"}]
        if hidden:
            checks.append({"name": "hidden tests", "passed": hidden[0] == hidden[1],
                           "summary": f"tests: {hidden[0]} passed, {hidden[1] - hidden[0]} failed"})
        info = {"id": rid, "problem": problem, "mode": "multi", "profile": "fast", "harness": "pi",
                "status": status, "machine": machine, "seconds": seconds, "checks": checks,
                "metrics": {"seconds": seconds, "sessions": 4, "avg_tok_per_s": 8.0, "peak_wired_gb": 12.5},
                **({"machine_tag": tag} if tag else {}), **extra}
        (rdir / "run.json").write_text(json.dumps(info))
        (rdir / "report.md").write_text("# report\n")

    def setUp(self):
        super().setUp()
        self.root = self.tmp / "evals"
        self._run("2026-12-01-0900-m4-24g-hello-multi-pi-fast", "Apple M4 · 24 GB", "m4-24g")
        self._run("2026-12-02-0900-m1pro-16g-hello-multi-pi-fast", "Apple M1 Pro · 16 GB", "m1pro-16g",
                  hidden=(2, 3), seconds=7200)
        self._run("2026-12-03-0900-m1pro-16g-hello-multi-pi-fast", "Apple M1 Pro · 16 GB", None)
        self._run("2026-12-04-0900-m1pro-16g-hello-multi-pi-fast", "Apple M1 Pro · 16 GB", "m1pro-16g",
                  status="interrupted", hidden=None)
        bench = self.root / "benches" / "16g-profiles"
        bench.mkdir(parents=True)
        (bench / "2026-12-05-0900-m1pro-16g-fast.json").write_text(json.dumps({
            "kind": "bench", "profile": "fast", "context": 49152, "kv": "f16", "machine": "Apple M1 Pro · 16 GB",
            "machine_tag": "m1pro-16g", "results": [
                {"target_tokens": 4000, "decode_tps": 8.9, "prefill_tps": 64.8, "peak_wired_gb": 12.3},
                {"target_tokens": 32000, "decode_tps": 7.6, "prefill_tps": 56.0, "peak_wired_gb": 12.7}]}))

    def test_grouped_by_machine_m1_pro_first_then_every_run(self):
        from bonsai.evals import summary
        text = summary.render(self.root)
        self.assertLess(text.index("### Apple M1 Pro · 16 GB (`m1pro-16g`)"), text.index("### Apple M4 · 24 GB"))
        # two finished runs on the M1 Pro (one without a machine tag), one interrupted
        self.assertIn("| hello | multi | bonsai Q2_0 · fast · pi | 2 | 1/2 | 2.5/3 | 1.5 h | 4 | 8.0 | 12.5 | 1 |", text)
        self.assertIn("| bonsai Q2_0 · fast | 48K | f16 | 1 | 8.9 | 7.6 | 65 | 12.7 |", text)
        self.assertIn("[2026-12-01-0900](2026-12-01-0900-m4-24g-hello-multi-pi-fast/report.md)", text)
        self.assertIn("| interrupted | 1/1 | – |", text)
        all_runs = text[text.index("## All runs"):]
        self.assertLess(all_runs.index("2026-12-04"), all_runs.index("2026-12-01"))     # newest first

    def test_runs_from_development_have_their_own_page_and_are_found_last(self):
        from bonsai.evals import summary
        from bonsai.evals.collection import resolve_run, run_dirs
        self.assertNotIn("runs/dev", summary.render(self.root))
        rid = "2026-11-20-0900-m1pro-16g-hello-multi-pi-fast"
        self._run(f"dev/{rid}", "Apple M1 Pro · 16 GB", "m1pro-16g")
        (self.root / "runs" / "dev" / rid / "run.json").write_text(
            (self.root / "runs" / "dev" / rid / "run.json").read_text().replace(f"dev/{rid}", rid))
        self.assertEqual(len(run_dirs(self.root)), 4)
        self.assertEqual([r.name for r in run_dirs(self.root, dev=True)], [rid])
        self.assertEqual(resolve_run(self.root, "2026-11-20").name, rid)
        self.assertEqual(resolve_run(self.root, rid).parent.name, "dev")
        with self.assertRaises(evals.collection.EvalError):        # four in runs/ match: the dev run doesn't count
            resolve_run(self.root, "hello-multi")
        main, dev = summary.render(self.root), summary.render(self.root, dev=True)
        self.assertIn("[runs/dev/README.md](dev/README.md)", main)
        self.assertNotIn(rid[:15], main)
        self.assertIn("# Eval runs from development", dev)
        self.assertIn(f"[{rid[:15]}]({rid}/report.md)", dev)
        self.assertIn("[evals/README.md](../../README.md)", dev)
        self.assertIn("1 runs and 0 benchmarks", dev)
        self.assertEqual(self.capture(summary.write, self.root)[0], 0)
        self.assertEqual(summary.path(self.root, dev=True).read_text(), dev)
        self.assertEqual(self.capture(summary.write, self.root, check=True)[0], 0)

    def test_written_unchanged_and_checked(self):
        from bonsai.evals import summary
        rc, out = self.capture(summary.write, self.root, check=True)
        self.assertEqual(rc, 1)
        self.assertEqual(self.capture(summary.write, self.root)[0], 0)
        first = summary.path(self.root).read_text()
        self.assertEqual(summary.render(self.root), first)       # no date in it: the same files, the same page
        rc, out = self.capture(summary.write, self.root, check=True)
        self.assertEqual(rc, 0, out)
        # the page sits among the runs without being taken for one
        self.assertEqual(len(evals.collection.run_dirs(self.root)), 4)
