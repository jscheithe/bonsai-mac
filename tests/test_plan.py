import json
import os
import subprocess
import unittest

from helpers import IsolatedTest

from bonsai.plan import Plan, PlanError


def add_tasks(plan, *tasks, t0_status="done"):
    state = plan.load()
    state["tasks"][0]["status"] = t0_status
    for tid, status in tasks:
        state["tasks"].append({"id": tid, "title": f"task {tid}", "status": status, "effort": "small",
                               "estimate_pct": 8, "verify": "true"})
    plan.state_path.write_text(json.dumps(state))
    return state


class PlanTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.plan = Plan(self.tmp / "proj")
        self.plan.create("Build the thing.\nVerify with make test.")

    def test_create_writes_state_plan_journal_and_gitignore(self):
        state = self.plan.load()
        self.assertEqual(state["next_task_id"], "T0")
        self.assertEqual([t["id"] for t in state["tasks"]], ["T0"])
        self.assertIn("Verify with make test.", self.plan.plan_path.read_text())
        self.assertEqual(self.plan.journal_path.read_text(), "")
        self.assertIn("logs/", (self.plan.dir / ".gitignore").read_text())

    def test_next_task_prefers_in_progress_then_first_pending(self):
        state = add_tasks(self.plan, ("T1", "done"), ("T2", "pending"), ("T3", "in_progress"))
        self.assertEqual(Plan.next_task(state).id, "T3")
        state["tasks"][3]["status"] = "done"
        self.assertEqual(Plan.next_task(state).id, "T2")

    def test_a_task_that_hands_over_waits_for_that_task(self):
        # json-patch 2026-12-18-0234: T4 stayed in progress with "T4b: fix the tests" as its
        # next step, and every session went to T4 again, which would not do T4b's work.
        state = add_tasks(self.plan, ("T4", "in_progress"), ("T4b", "pending"), ("T5", "pending"))
        state["tasks"][1]["next_action"] = "T4b: fix the broken add-op assertions, then make test"
        self.assertEqual(Plan.next_task(state).id, "T4b")
        state["tasks"][2]["status"] = "in_progress"      # T4b filled its context: still T4b
        self.assertEqual(Plan.next_task(state).id, "T4b")
        state["tasks"][2]["status"] = "done"             # T4b done: back to T4 for its verify
        self.assertEqual(Plan.next_task(state).id, "T4")
        for own in ("T4: rerun make test", "rerun make test after T4b", "Tidy up"):
            state["tasks"][2]["status"] = "pending"
            state["tasks"][1]["next_action"] = own
            self.assertEqual(Plan.next_task(state).id, "T4", own)

    def test_normalize_fixes_stale_next_task_id(self):
        # A bug in earlier versions: T0 finished but next_task_id still said T0,
        # so the next session was named after T0 again.
        add_tasks(self.plan, ("T1", "pending"), ("T2", "pending"))
        state = self.plan.load()
        state["next_task_id"] = "T0"
        state["status"] = "pending"
        self.plan.state_path.write_text(json.dumps(state))
        fixed = self.plan.normalize()
        self.assertEqual(fixed["next_task_id"], "T1")
        self.assertEqual(fixed["status"], "in_progress")
        self.assertEqual(self.plan.load()["next_task_id"], "T1")

    def test_overall_status(self):
        state = add_tasks(self.plan, ("T1", "done"))
        self.assertEqual(Plan.overall_status(state), "done")
        state["tasks"][1]["status"] = "blocked"
        self.assertEqual(Plan.overall_status(state), "blocked")
        state["tasks"][1]["status"] = "pending"
        self.assertEqual(Plan.overall_status(state), "in_progress")

    def test_checkpoint_progress_then_done(self):
        add_tasks(self.plan, ("T1", "pending"), ("T2", "pending"))
        msg = self.plan.checkpoint(task_id="T1", next_action="write helper", files="a.c,b.c",
                                   read_ranges="a.c:1-40")
        self.assertIn("T1", msg)
        t1 = self.plan.load()["tasks"][1]
        self.assertEqual(t1["status"], "in_progress")
        self.assertEqual(t1["progress"]["files_changed"], ["a.c", "b.c"])
        self.assertEqual(t1["read_ranges"], ["a.c:1-40"])

        msg = self.plan.checkpoint(task_id="T1", status="done", command="make", result="ok")
        state = self.plan.load()
        self.assertEqual(state["tasks"][1]["status"], "done")
        self.assertIsNone(state["tasks"][1]["progress"])
        self.assertEqual(state["next_task_id"], "T2")
        self.assertIn("starts T2 in a fresh session", msg)
        self.assertIn("STOP NOW", msg)
        events = [json.loads(line) for line in self.plan.journal_path.read_text().splitlines()]
        self.assertEqual([e["event"] for e in events], ["progress", "task_done"])

    def test_checkpoint_drops_placeholder_items(self):
        add_tasks(self.plan, ("T1", "pending"))
        self.plan.checkpoint(task_id="T1", next_action="run make", done="[]", files="none",
                             remaining="full test run; n/a")
        last = json.loads(self.plan.journal_path.read_text().splitlines()[-1])
        self.assertEqual(last["done"], [])
        self.assertEqual(last["files_changed"], [])
        self.assertEqual(last["remaining"], ["full test run"])

    def test_checkpoint_defaults_to_current_task_and_requires_next(self):
        add_tasks(self.plan, ("T1", "in_progress"))
        with self.assertRaises(PlanError):
            self.plan.checkpoint()
        self.plan.checkpoint(next_action="run tests")
        self.assertEqual(self.plan.load()["tasks"][1]["next_action"], "run tests")

    def test_checkpoint_blocked_stops_the_plan(self):
        add_tasks(self.plan, ("T1", "pending"))
        self.plan.checkpoint(task_id="T1", status="blocked", result="which API version?")
        state = self.plan.load()
        self.assertEqual(state["status"], "blocked")
        self.assertEqual(Plan.overall_status(state), "blocked")

    def test_last_checkpoint_completes_plan_and_updates_plan_md(self):
        self.plan.checkpoint(task_id="T0", status="done", result="0 tasks")
        state = self.plan.load()
        self.assertEqual(state["status"], "done")
        text = self.plan.plan_path.read_text()
        self.assertIn("Status: done", text)
        self.assertIn("- [x] T0", text)

    def test_unknown_task(self):
        with self.assertRaises(PlanError):
            self.plan.checkpoint(task_id="T9", next_action="x")

    def test_invalid_json_is_reported(self):
        self.plan.state_path.write_text("{oops")
        with self.assertRaises(PlanError):
            self.plan.load()

    def test_lock_detects_stale_owner(self):
        self.plan.acquire_lock()
        self.assertEqual(self.plan.lock_owner(), os.getpid())
        self.plan.release_lock()
        self.assertIsNone(self.plan.lock_owner())
        # a lock left by a dead process is ignored and replaced
        dead = subprocess.Popen(["true"])
        dead.wait()
        self.plan.lock_path.write_text(str(dead.pid))
        self.assertIsNone(self.plan.lock_owner())
        self.plan.acquire_lock()
        self.assertEqual(self.plan.lock_owner(), os.getpid())

    def test_lock_held_by_live_process(self):
        sleeper = subprocess.Popen(["sleep", "30"])
        try:
            self.plan.lock_path.write_text(str(sleeper.pid))
            with self.assertRaises(PlanError):
                self.plan.acquire_lock()
        finally:
            sleeper.kill()
            sleeper.wait()

    def test_archive_moves_plan_aside(self):
        dest = self.plan.archive()
        self.assertFalse(self.plan.exists())
        self.assertTrue((dest / "state.json").exists())

    def test_fingerprint_changes_with_files(self):
        before = self.plan.fingerprint()
        self.plan.journal_path.write_text('{"event":"progress"}\n')
        self.assertNotEqual(before, self.plan.fingerprint())

    def test_fingerprint_sees_work_the_runner_committed(self):
        # bonsai task --commit (every eval run) commits after each session, before the stall
        # check: a session that only changed code must still count as progress.
        from bonsai.task import git_commit
        proj = self.plan.project
        for args in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
            subprocess.run(["git", "-C", str(proj), *args], check=True)
        (proj / "lib.c").write_text("int f(void);\n")
        self.assertEqual(git_commit(proj, "start"), "ok")
        before = self.plan.fingerprint()
        (proj / "lib.c").write_text("int f(void) { return 1; }\n")
        self.assertEqual(git_commit(proj, "session 2"), "ok")
        self.assertNotEqual(before, self.plan.fingerprint())


if __name__ == "__main__":
    unittest.main()
