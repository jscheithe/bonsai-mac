import contextlib
import unittest
from pathlib import Path
from unittest import mock

from helpers import IsolatedTest

from bonsai import cli, clihelp
from bonsai.plan import Plan


class CliTests(IsolatedTest):
    def test_help_lists_every_command_section(self):
        rc, out = self.capture(cli.main, [])
        self.assertEqual(rc, 0)
        for word in ("setup", "code", "task", "start", "stop", "status", "watch", "bench", "eval"):
            self.assertIn(word, out)

    def test_every_command_help_looks_like_the_main_help(self):
        import argparse

        def walk(parser, words):
            yield words
            for a in parser._actions:
                if isinstance(a, argparse._SubParsersAction):
                    for name, sub in a.choices.items():
                        yield from walk(sub, words + [name])
        for words in list(walk(cli.build_parser(), []))[1:]:
            with self.assertRaises(SystemExit):
                rc, out = self.capture(cli.main, words + ["--help"])
            out = "\n".join(clihelp.help_lines(self._parser(words)))
            self.assertIn("Usage", out, words)
            self.assertNotIn("usage:", out, words)                  # not argparse's own layout
            self.assertNotIn("positional arguments", out, words)
            self.assertIn(f"bonsai {' '.join(words)}", out, words)
            undocumented = [a.option_strings or a.dest for a in self._parser(words)._actions
                            if not a.help and not isinstance(a, (argparse._HelpAction, argparse._SubParsersAction))]
            self.assertEqual(undocumented, [], words)                # every argument says what it does

    def _parser(self, words):
        import argparse
        parser = cli.build_parser()
        for w in words:
            parser = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction)).choices[w]
        return parser

    def test_command_help(self):
        with self.assertRaises(SystemExit):
            self.capture(cli.main, ["eval", "report", "--help"])
        out = "\n".join(clihelp.help_lines(self._parser(["eval", "report"])))
        self.assertIn("Rerun the checks and rewrite report.md.", out)
        self.assertIn("bonsai eval report [options] [run]", out)
        self.assertIn("Examples", out)
        out = "\n".join(clihelp.help_lines(self._parser(["eval"])))
        self.assertIn("Commands", out)
        self.assertIn("clean", out)
        self.assertIn("--evals dir", out)
        out = "\n".join(clihelp.help_lines(self._parser(["checkpoint"])))
        self.assertIn("--next text", out)                            # a placeholder, not the option again

    def test_help_word_for_a_command(self):
        with mock.patch.object(cli._Parser, "print_help") as shown:
            with self.assertRaises(SystemExit):
                self.capture(cli.main, ["help", "eval", "clean"])
        shown.assert_called_once()

    def test_stale_checkout_is_detected(self):
        import shutil
        running = Path(cli.__file__).resolve().parent
        checkout = self.tmp / "bonsai-mac"
        shutil.copytree(running, checkout / "src" / "bonsai", ignore=shutil.ignore_patterns("__pycache__"))
        (checkout / "pyproject.toml").write_text('[project]\nname = "bonsai-mac"\n')
        inner = checkout / "evals" / "runs" / "x"
        inner.mkdir(parents=True)
        self.assertIsNone(cli.stale_checkout(inner))                   # same code: nothing to say
        (checkout / "src" / "bonsai" / "suites.py").write_text("# newer\n")
        self.assertEqual(cli.stale_checkout(inner), checkout)
        (checkout / "pyproject.toml").write_text('[project]\nname = "something-else"\n')
        self.assertIsNone(cli.stale_checkout(inner))                   # not a bonsai-mac checkout
        self.assertIsNone(cli.stale_checkout(Path(cli.__file__).resolve().parents[2]))  # the running code

    def test_colours_follow_one_set_of_rules(self):
        from bonsai import ui
        with mock.patch.object(ui, "COLOR", True):
            for text, cmd, rest in (("retry with: bonsai eval report x", "bonsai eval report x", ""),
                                    ("run:  bonsai eval run <p>   multi-session", "bonsai eval run <p>", "multi-session"),
                                    ("measure: bonsai bench · change defaults", "bonsai bench", "change defaults")):
                rc, out = self.capture(ui.hint, text)
                self.assertIn(ui.accent(cmd), out, text)
                if rest:
                    self.assertIn(ui.muted(rest), out, text)
            rc, out = self.capture(ui.hint, "nothing to type here")
            self.assertEqual(out.strip(), ui.muted("nothing to type here"))
            rc, title = self.capture(ui.title, "bonsai eval")
            rc, section = self.capture(ui.heading, "Runs")
        self.assertIn(ui.PALETTE["leaf"], title)
        self.assertIn(ui.PALETTE["trunk"], section)
        self.assertNotIn(ui.PALETTE["bold"] + "m", section)

    def test_a_missing_argument_shows_what_to_give(self):
        import json
        root = self.tmp / "evals"
        (root / "problems" / "demo").mkdir(parents=True)
        (root / "problems" / "demo" / "problem.json").write_text(json.dumps({"description": "a demo problem"}))
        run = root / "runs" / "2026-01-02-0304-demo-single-long"
        run.mkdir(parents=True)
        (run / "run.json").write_text(json.dumps({"id": run.name, "problem": "demo", "status": "complete"}))
        for words, expect in ((["run"], ["Problems", "a demo problem", "bonsai eval run demo --dry-run", "Options"]),
                              (["check"], ["Problems", "bonsai eval check demo"]),
                              (["analyze"], ["Recent runs", run.name, "bonsai eval analyze 2026-01-02-0304"]),
                              (["report"], ["Recent runs", "bonsai eval report --all"])):
            given = words in (["report"], ["analyze"])     # optional run names: the command shows these itself
            with self.assertRaises(SystemExit) if not given else contextlib.nullcontext():
                rc, out = self.capture(cli.main, ["eval", "--evals", str(root), *words])
            out = "\n".join(clihelp.incomplete_lines(self._parser(["eval", *words]))) if not given else out
            for text in expect:
                self.assertIn(text, out, words)
            self.assertNotIn("required", out, words)
        with self.assertRaises(SystemExit) as stop:
            self.capture(cli.main, ["eval", "new"])
        self.assertEqual(stop.exception.code, 2)

    def test_autostart_alone_shows_the_status(self):
        with mock.patch.object(cli.server, "autostart_enabled", return_value=False):
            rc, out = self.capture(cli.main, ["autostart"])
        self.assertEqual(rc, 0)
        self.assertIn("autostart is off", out)
        self.assertIn("bonsai autostart on", out)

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
