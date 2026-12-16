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

    def test_a_login_item_from_before_0_6_removes_itself(self):
        # `bonsai autostart on` made a launchd item running `bonsai start --foreground`, an
        # option that is gone; failing, launchd would restart it every 10 seconds.
        from bonsai import server
        item = server.launch_agent_path()
        item.parent.mkdir(parents=True)
        item.write_text("<plist/>")
        with mock.patch.object(server, "_launchctl"):
            rc, _ = self.capture(cli.main, ["start", "--foreground"])
        self.assertEqual(rc, 0)
        self.assertFalse(item.exists())

    def test_hints_and_docs_name_commands_that_exist(self):
        # 0.6.0 renamed and dropped commands; a hint naming an old one sends people nowhere.
        import re
        root = Path(__file__).resolve().parents[1]
        known = {n.split()[0] for _, rows in cli.COMMANDS for n, _ in rows} | {"checkpoint", "version", "help"}
        gone = {"autostart"}            # named only to say what happened to it
        files = [*(root / "src").rglob("*.py"), *(root / "docs/src").glob("*.html"),
                 *(root / p for p in ("README.md", "evals/README.md", "docs/measurements.md"))]
        wrong = [f"{f.relative_to(root)}: {m.group(0)}" for f in files
                 for m in re.finditer(r"(?:`|<code>)bonsai ([a-z][a-z-]*)", f.read_text())
                 if m.group(1) not in known | gone]
        self.assertEqual(wrong, [])

    def test_each_example_has_its_note_above_it(self):
        rc, out = self.capture(cli.main, [])
        for cmd, note in cli.EXAMPLES:
            self.assertIn(f"    # {note}\n    {cmd}\n", out)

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

    def test_code_takes_the_task_model_and_harness_options(self):
        parser = self._parser(["code"])
        options = {o for a in parser._actions for o in a.option_strings}
        for option in ("--harness", "--model", "--effort", "--unsafe-no-sandbox"):
            self.assertIn(option, options)

    def test_code_kilo_gets_the_model_and_extra_args(self):
        from types import SimpleNamespace as N
        target = N(profile=None, model_ref="kilo/deepseek/x")
        a = N(dir=".", profile=None, model="kilo/deepseek/x", harness="kilo", variant=None,
              unsafe_no_sandbox=False, extra_args=["--continue"])
        with mock.patch("bonsai.preflight.require_kilo_setup", return_value=Path("/bin/kilo")), \
                mock.patch("bonsai.preflight.resolve_target", return_value=target), \
                mock.patch("bonsai.preflight.ensure_target"), \
                mock.patch.object(cli.os, "execv") as run:
            self.capture(cli.cmd_code, a, cli.Settings.load())
        argv = run.call_args.args[1]
        self.assertEqual(argv[:3], ["/bin/kilo", str(Path(".").resolve()), "--model"])
        self.assertEqual(argv[3], "kilo/deepseek/x")
        self.assertEqual(argv[-1], "--continue")

    def test_code_pi_uses_the_pi_tui_and_its_own_config(self):
        from types import SimpleNamespace as N
        target = N(profile=mock.Mock(), model_ref="bonsai/bonsai-lite")
        a = N(dir=".", profile=None, model="", harness="pi", variant="low",
              unsafe_no_sandbox=False, extra_args=[])
        cwd = Path(".").resolve()
        with mock.patch("bonsai.harness.Pi.require", return_value=Path("/bin/pi")), \
                mock.patch("bonsai.config.find_kilo", return_value=None), \
                mock.patch("bonsai.preflight.resolve_target", return_value=target), \
                mock.patch("bonsai.harness.require_pi_sandbox", return_value=True) as sandbox, \
                mock.patch("bonsai.preflight.ensure_target") as ensure, \
                mock.patch("bonsai.harness.code_argv", return_value=(["/bin/pi"], {"X": "1"}, cwd)) as code, \
                mock.patch.object(cli.os, "chdir") as chdir, \
                mock.patch.object(cli.os, "execve") as run:
            self.capture(cli.cmd_code, a, cli.Settings.load())
        code.assert_called_once()
        sandbox.assert_called_once_with(cwd, cli.Settings.load(), False, kind="code")
        ensure.assert_called_once()
        chdir.assert_called_once_with(cwd)
        self.assertEqual(run.call_args.args[0], "/bin/pi")

    def test_command_help(self):
        with self.assertRaises(SystemExit):
            self.capture(cli.main, ["eval", "report", "--help"])
        out = "\n".join(clihelp.help_lines(self._parser(["eval", "report"])))
        self.assertIn("Rerun a run's checks and rewrite its report.md, or report a suite's pass.", out)
        self.assertIn("bonsai eval report [options] [run|suite]", out)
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
                              ):
            given = words == ["analyze"]     # optional run names: the command shows these itself
            with self.assertRaises(SystemExit) if not given else contextlib.nullcontext():
                rc, out = self.capture(cli.main, ["eval", "--evals", str(root), *words])
            out = "\n".join(clihelp.incomplete_lines(self._parser(["eval", *words]))) if not given else out
            for text in expect:
                self.assertIn(text, out, words)
            self.assertNotIn("required", out, words)
        with self.assertRaises(SystemExit) as stop:
            self.capture(cli.main, ["eval", "new"])
        self.assertEqual(stop.exception.code, 2)

    def test_profile_alone_lists_the_profiles(self):
        rc, out = self.capture(cli.main, ["profile"])
        self.assertEqual(rc, 0)
        self.assertIn("128K", out)                 # long
        self.assertNotIn("qwen4-fast", out)        # another model's
        from bonsai import ui
        for cols in (100, 70):                     # the "use" text wraps once, or gets its own line
            with mock.patch.object(ui, "width", return_value=cols):
                rc, out = self.capture(cli.main, ["profile"])
            lines = [ui.strip_ansi(line) for line in out.splitlines()]
            self.assertLessEqual(max(map(len, lines)), cols, cols)
            self.assertIn("← code", out)            # the tag is never split
            self.assertIn("16 GB Mac", out)         # nothing cut off

    def test_a_single_dash_long_option_says_to_use_two(self):
        rc, out = self.capture(cli.main, ["code", "-harness", "pi"])
        self.assertEqual(rc, 2)
        self.assertIn("unknown option '-harness'", out)
        self.assertIn("did you mean:  --harness", out)
        rc, out = self.capture(cli.main, ["code", "-model", "kilo/deepseek/x"])
        self.assertEqual(rc, 2)
        self.assertIn("did you mean:  --model", out)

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

    def test_dash_m_takes_a_local_model_or_a_cloud_one(self):
        import os
        with mock.patch("bonsai.task.run_task", return_value=0) as run:
            rc, out = self.capture(cli.main, ["task", "add a test", "-m", "qwen4", "-d", str(self.tmp)])
        self.assertEqual(rc, 0, out)
        opts, settings = run.call_args[0]
        self.assertEqual((opts.model, settings.model), ("", "qwen4"))
        self.assertEqual(settings.profile("fast").name, "qwen4-fast")
        self.assertEqual(os.environ.pop("BONSAI_MODEL"), "qwen4")   # what its sessions inherit
        with mock.patch("bonsai.task.run_task", return_value=0) as run:
            self.capture(cli.main, ["task", "add a test", "-m", "openai/gpt-x", "-d", str(self.tmp)])
        opts, settings = run.call_args[0]
        self.assertEqual((opts.model, settings.model), ("openai/gpt-x", "bonsai"))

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

    def test_status_fits_the_terminal(self):
        from types import SimpleNamespace as N
        from bonsai import runners, server
        proj = self.home / "s/bonsai/evals/runs/2026-12-04-1102-m1pro-16g-parson-json-pointer-multi-long/repo"
        Plan(proj).create("goal")
        mem = N(wired=int(11.6 * 2**30), free=2**30, swap_used=3 * 2**30, pressure="warn")
        with mock.patch.object(server, "is_up", return_value=True), \
                mock.patch.object(server, "current_mode", return_value="all"), \
                mock.patch.object(server, "server_pid", return_value=5123), \
                mock.patch.object(server, "missing_files", return_value=[]), \
                mock.patch.object(server, "running_models", return_value=[{"model": "bonsai-long", "state": "ready"}]), \
                mock.patch.object(server, "memory", return_value=mem), \
                mock.patch.object(server, "autostart_enabled", return_value=False), \
                mock.patch.object(cli.cfg, "is_mac", return_value=True), \
                mock.patch.object(cli.cfg, "find_kilo", return_value=None), \
                mock.patch.object(runners, "active_project", return_value=proj):
            for cols in ("120", "100", "80"):
                with mock.patch.dict("os.environ", {"COLUMNS": cols}):
                    rc, out = self.capture(cli.main, ["status"])
                self.assertEqual(rc, 0)
                lines = out.splitlines()
                self.assertTrue(all(len(l) <= int(cols) for l in lines), "\n".join(lines))
                i = next(i for i, l in enumerate(lines) if "running" in l)
                self.assertIn("next T0", lines[i + 1])       # the progress has its own line
                if cols != "80":
                    self.assertIn("2026-12-04-1102", lines[i])   # the run's date and time stay
        from bonsai import ui
        out = __import__("io").StringIO()
        with __import__("contextlib").redirect_stdout(out):
            ui.logo([f"line {i}" for i in range(12)])
        self.assertIn("line 11", out.getvalue())             # more lines than the tree: none lost


if __name__ == "__main__":
    unittest.main()


class SteerTests(IsolatedTest):
    def run_steer(self, *argv):
        return self.capture(cli.main, ["steer", *argv])

    def test_no_run_here(self):
        rc, out = self.run_steer("-d", str(self.tmp), "hello")
        self.assertEqual(rc, 1)
        self.assertIn("no task or eval run is going on", out)

    def test_a_kilo_run_points_to_its_tui(self):
        run = {"project": str(self.tmp), "pid": 1, "kind": "task", "harness": "kilo", "daemon": True}
        with mock.patch("bonsai.watch.runner_of", return_value=run):
            rc, out = self.run_steer("-d", str(self.tmp), "hello")
        self.assertEqual(rc, 1)
        self.assertIn("bonsai watch --tui", out)

    def test_a_pi_run_gets_the_message(self):
        from bonsai import steer
        project = self.tmp / "proj"
        project.mkdir()
        run = {"project": str(project), "pid": 1, "kind": "task", "harness": "pi"}
        with mock.patch("bonsai.watch.runner_of", return_value=run):
            rc, out = self.run_steer("-d", str(project), "use", "util.c")
        self.assertEqual(rc, 0, out)
        inbox = steer.inbox(project)
        self.assertNotIn(project, inbox.parents)           # the agent can't write it
        self.assertEqual(steer.take(inbox), ["use util.c"])
        self.assertEqual(steer.take(inbox), [])
