import unittest
from pathlib import Path
from unittest import mock

from helpers import IsolatedTest

from bonsai import cli
from bonsai.plan import Plan


class CliTests(IsolatedTest):
    def test_help_lists_every_command_section(self):
        rc, out = self.capture(cli.main, [])
        self.assertEqual(rc, 0)
        for word in ("setup", "code", "task", "start", "stop", "status", "watch", "bench", "eval"):
            self.assertIn(word, out)

    def test_unknown_command(self):
        rc, out = self.capture(cli.main, ["serve"])
        self.assertEqual(rc, 2)
        self.assertIn("unknown command 'serve'", out)

    def test_task_with_a_command_word_is_not_a_goal(self):
        with mock.patch("bonsai.task.run_task") as run:
            rc, out = self.capture(cli.main, ["task", "list", "-d", str(self.tmp)])
        self.assertEqual(rc, 2)
        self.assertIn("looks like a command", out)
        run.assert_not_called()
        self.assertFalse(Plan(self.tmp).exists())
        with mock.patch("bonsai.task.run_task", return_value=0) as run:
            rc, _ = self.capture(cli.main, ["task", "list", "the", "files", "-d", str(self.tmp)])
        self.assertEqual(rc, 0)
        self.assertEqual(run.call_args[0][0].goal, "list the files")

    def test_refuses_to_run_in_the_trash(self):
        trashed = Path("/Users/me/.Trash/bonsai 23.59.01")
        with mock.patch.object(Path, "cwd", return_value=trashed):
            rc, out = self.capture(cli.main, ["eval", "list"])
        self.assertEqual(rc, 1)
        self.assertIn("moved to the Trash", out)

    def test_time_limit_defaults(self):
        from datetime import datetime
        from bonsai import cli, ui
        self.assertEqual(cli.build_parser().parse_args(["task"]).max_minutes, 720)
        self.assertIsNone(cli.build_parser().parse_args(["eval", "run", "x"]).max_minutes)
        now = datetime(2026, 12, 2, 19, 30)
        self.assertEqual(ui.time_limit(720, now), "12 h, until Thu 07:30")
        self.assertEqual(ui.time_limit(90, now), "1h30m, until 21:00")

    def test_version(self):
        rc, out = self.capture(cli.main, ["--version"])
        self.assertEqual(rc, 0)
        from bonsai import __version__
        self.assertIn(f"bonsai {__version__}", out)

    def test_profiles(self):
        rc, out = self.capture(cli.main, ["profiles"])
        self.assertEqual(rc, 0)
        self.assertIn("lite", out)
        self.assertIn("96K", out)

    def test_checkpoint_command(self):
        proj = self.tmp / "p"
        Plan(proj).create("goal")
        rc, out = self.capture(cli.main, ["checkpoint", "-d", str(proj), "--task", "T0", "--status", "done",
                                          "--result", "3 tasks"])
        self.assertEqual(rc, 0, out)
        self.assertIn("T0 is done", out)
        rc, out = self.capture(cli.main, ["checkpoint", "-d", str(proj), "--task", "T7", "--next", "x"])
        self.assertEqual(rc, 1)

    def test_task_without_plan(self):
        rc, out = self.capture(cli.main, ["task", "-d", str(self.tmp)])
        self.assertEqual(rc, 1)
        self.assertIn("no plan", out)


if __name__ == "__main__":
    unittest.main()
