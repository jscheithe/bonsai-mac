import json
import os
import subprocess
from pathlib import Path
from unittest import mock

from helpers import FAKE_KILO, IsolatedTest

from bonsai import evals, kilo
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
        task = self.root / "tasks" / "hello"
        task.mkdir(parents=True)
        (self.root / "runs").mkdir()
        (task / "PROMPT.md").write_text("Write hello.txt\n")
        (task / "task.json").write_text(json.dumps({
            "description": "test", "repo": str(src), "commit": commit, "allowed_files": ["hello.txt"],
            "checks": [{"name": "has hello", "run": "grep -q hello hello.txt"},
                       {"name": "task dir visible", "run": "test -f \"$TASK_DIR/PROMPT.md\""}],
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
        for p in (mock.patch.object(evals, "ensure_server"),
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
        rc, out = self.capture(evals.run, self.root, "hello", Settings.load(), mode="single")
        self.assertEqual(rc, 0, out)
        rdir = next((self.root / "runs").iterdir())
        info = json.loads((rdir / "run.json").read_text())
        self.assertEqual(info["status"], "complete")
        self.assertEqual(info["changed_files"], ["hello.txt", "notes.txt"])
        self.assertEqual(info["outside_allowed"], ["notes.txt"])
        self.assertTrue(all(c["passed"] for c in info["checks"]))
        self.assertEqual(info["metrics"]["sessions"], 1)
        patch = (rdir / "changes.patch").read_text()
        self.assertIn("+hello", patch)
        self.assertIn("~/secret", patch)              # $HOME scrubbed
        self.assertNotIn(str(self.home), patch)
        self.assertNotIn(str(self.home), (rdir / "logs/iter-01.jsonl").read_text())
        report = (rdir / "report.md").read_text()
        self.assertIn("| has hello | pass |", report)
        self.assertIn("outside the allowed files", report)
        # the working copy keeps its own history for the agent's commits
        log = subprocess.run(["git", "-C", str(rdir / "repo"), "log", "--format=%s"], capture_output=True,
                             text=True).stdout
        self.assertIn("eval: final working tree", log)

        # list / resolve / analyze bundle
        rc, out = self.capture(evals.list_runs, self.root)
        self.assertIn("2/2 pass", out)
        self.assertEqual(evals.resolve_run(self.root, "single"), rdir)
        rc, out = self.capture(evals.analyze, self.root, rdir.name)
        bundle = (rdir / "analysis-prompt.md").read_text()
        self.assertIn("## Patch", bundle)
        self.assertIn("Write hello.txt", bundle)

    def test_run_folder_removed_during_the_run(self):
        script = json.loads((self.tmp / "script.json").read_text())
        script[0]["shell"] = [f"cd / && rm -rf {self.root}/runs/*"]   # the run folder disappears mid-run
        (self.tmp / "script.json").write_text(json.dumps(script))
        rc, out = self.capture(evals.run, self.root, "hello", Settings.load(), mode="single")
        self.assertEqual(rc, 1)
        self.assertIn("is gone", out)

    def test_dry_run_and_unknown_task(self):
        rc, _ = self.capture(evals.run, self.root, "hello", Settings.load(), dry_run=True)
        self.assertEqual(rc, 0)
        self.assertEqual(list((self.root / "runs").iterdir()), [])
        with self.assertRaises(evals.EvalError):
            evals.load_task(self.root, "nope")

    def test_find_root(self):
        self.assertEqual(evals.find_root(self.tmp), self.root)
        self.assertEqual(evals.find_root(self.root / "tasks" / "hello"), self.root)
        with self.assertRaises(evals.EvalError):
            evals.find_root(Path("/"))

    def test_scrub(self):
        repo = self.tmp / "r"
        text = f"{repo}/a.c and {self.home}/x"
        self.assertEqual(evals.scrub(text, repo), "<repo>/a.c and ~/x")


class AuthoringTests(_EvalBase):
    def test_new_task_scaffold_and_check(self):
        src = json.loads((self.root / "tasks/hello/task.json").read_text())["repo"]
        rc, out = self.capture(evals.new_task, self.root, "feature-x", src, description="demo")
        self.assertEqual(rc, 0, out)
        tdir = self.root / "tasks/feature-x"
        spec = json.loads((tdir / "task.json").read_text())
        self.assertEqual(len(spec["commit"]), 7)          # pinned to the repo's HEAD
        self.assertTrue((tdir / "PROMPT.md").exists())
        self.assertTrue((tdir / "check/README.md").exists())
        with self.assertRaises(evals.EvalError):
            evals.new_task(self.root, "feature-x", src)
        with self.assertRaises(evals.EvalError):
            evals.new_task(self.root, "Feature X", src)
        # the scaffolded hidden test fails on the baseline until it is written
        rc, out = self.capture(evals.check_task, self.root, "feature-x")
        self.assertIn("hidden tests failed", out)
        self.assertIn("hidden tests not written yet", out)

    def test_check_against_a_solution(self):
        sol = self.tmp / "solution"
        sol.mkdir()
        (sol / "hello.txt").write_text("hello\n")
        rc, out = self.capture(evals.check_task, self.root, "hello", str(sol))
        self.assertEqual(rc, 0, out)
        self.assertIn("every check passes", out)
        (sol / "hello.txt").write_text("bye\n")
        rc, out = self.capture(evals.check_task, self.root, "hello", str(sol))
        self.assertEqual(rc, 1)

    def test_check_summary_prefers_test_counts(self):
        self.assertEqual(evals._check_summary("ok: compiles with -std=c89\npointer tests: 3 passed, 1 failed\n"),
                         "pointer tests: 3 passed, 1 failed")
        self.assertEqual(evals._check_summary("building\nFAIL: missing symbol\nld: error\n"),
                         "FAIL: missing symbol")


class SandboxGateTests(_EvalBase):
    def test_checks_refuse_to_run_without_a_working_sandbox(self):
        with mock.patch.object(Sandbox, "verify", return_value=["sandboxed commands can reach the network"]):
            with self.assertRaises(evals.EvalError):
                self.capture(evals.check_task, self.root, "hello")
            evals.ALLOW_UNSANDBOXED = True
            try:
                rc, out = self.capture(evals.check_task, self.root, "hello")
            finally:
                evals.ALLOW_UNSANDBOXED = False
        self.assertIn("WITHOUT a sandbox", out)

    def test_secrets_in_artifacts_are_flagged_and_block_analysis(self):
        rc, out = self.capture(evals.run, self.root, "hello", Settings.load(), mode="single")
        rdir = next((self.root / "runs").iterdir())
        key = "-----BEGIN OPENSSH " + "PRIVATE KEY-----"
        (rdir / "logs" / "iter-01.jsonl").write_text(json.dumps({"type": "text", "part": {"text": key}}) + "\n")
        rc, out = self.capture(evals.report, rdir, self.root)
        self.assertIn("possible secrets", out)
        self.assertIn("Possible secrets", (rdir / "report.md").read_text())
        rc, out = self.capture(evals.analyze, self.root, rdir.name, model="cloud/model")
        self.assertEqual(rc, 1)
        self.assertIn("may contain secrets", out)
