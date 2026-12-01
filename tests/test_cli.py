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

    def test_refuses_to_run_in_the_trash(self):
        trashed = Path("/Users/me/.Trash/bonsai 23.59.01")
        with mock.patch.object(Path, "cwd", return_value=trashed):
            rc, out = self.capture(cli.main, ["eval", "list"])
        self.assertEqual(rc, 1)
        self.assertIn("moved to the Trash", out)

    def test_version(self):
        rc, out = self.capture(cli.main, ["--version"])
        self.assertEqual(rc, 0)
        self.assertIn("bonsai 2.", out)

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
