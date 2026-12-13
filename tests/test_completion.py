import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from helpers import IsolatedTest

from bonsai import cli, completion

SRC = Path(__file__).resolve().parents[1] / "src"


class CompletionTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.root = self.tmp / "evals"
        (self.root / "problems" / "demo-one").mkdir(parents=True)
        (self.root / "problems" / "demo-one" / "problem.json").write_text(json.dumps({"description": "the first"}))
        (self.root / "suites").mkdir()
        (self.root / "suites" / "nightly.txt").write_text("# Every night\ndemo-one -p long\n")
        run = self.root / "runs" / "2026-01-02-0304-demo-one-single-long"
        run.mkdir(parents=True)
        (run / "run.json").write_text(json.dumps({"id": run.name, "problem": "demo-one", "status": "complete"}))

    def complete(self, *words):
        """What `bonsai __complete` prints for these words (the last one is being typed)."""
        rc, out = self.capture(cli.main, ["__complete", str(len(words)), *words])
        self.assertEqual(rc, 0)
        return [line.split("\t") for line in out.splitlines()]

    def names(self, *words):
        return [c[0] for c in self.complete(*words)]

    def test_commands_and_subcommands(self):
        self.assertIn("eval", self.names(""))
        self.assertNotIn("checkpoint", self.names(""))               # the agent's command
        self.assertEqual(self.names("ev"), ["eval"])
        self.assertIn(["stop", "stop the server and free the memory"], self.complete("st"))
        self.assertNotIn("autostart", self.names(""))
        self.assertNotIn("summary", self.names("eval", ""))         # now part of `eval report`
        self.assertIn("run", self.names("eval", ""))
        self.assertIn("report", self.names("help", "eval", ""))      # `bonsai help eval …` too
        self.assertNotIn("suite", self.names("eval", ""))

    def test_names_bonsai_knows(self):
        ev = ["eval", "--evals", str(self.root)]
        self.assertEqual(self.complete(*ev, "run", ""), [["nightly", "Every night"], ["demo-one", "the first"]])
        self.assertEqual(self.names(*ev, "list", ""), ["nightly", "demo-one"])   # suites and problems
        self.assertIn(["nightly", "Every night"], self.complete(*ev, "report", "n"))
        self.assertEqual(self.names(*ev, "report", "2026"), ["2026-01-02-0304-demo-one-single-long"])
        self.assertIn("long", self.names("start", ""))
        self.assertIn("max", self.names("task", "-p", ""))

    def test_options_and_their_values(self):
        self.assertIn("--mode", self.names("eval", "run", "x", "--mo"))
        self.assertEqual(self.names("eval", "run", "x", "--mode", ""), ["multi", "single"])
        self.assertEqual(self.names("code", ""), ["__dirs__"])        # the shell completes folders
        self.assertEqual(self.names("profile", ""), ["add", "edit", "remove", "reset"])
        self.assertIn("--effort", self.names("task", "--e"))
        self.assertNotIn("--variant", self.names("task", "--"))      # the old name works, unlisted
        self.assertEqual(self.names("completion", ""), ["zsh", "bash"])

    def test_setup_shows_how_and_uninstall_cleans_up(self):
        rc = self.home / ".zshrc"
        rc.write_text("export A=1\n")
        self.assertFalse(completion.install("zsh"))                  # writes the script, not .zshrc
        self.assertEqual(rc.read_text(), "export A=1\n")
        self.assertTrue(completion.script_path("zsh").exists())
        shown = "\n".join(completion.how_to_turn_on("zsh"))
        self.assertIn(completion.rc_line("zsh"), shown)
        self.assertIn(">> ~/.zshrc", shown)
        # the user adds it (the line shown, or their own); setup then reports it as on
        rc.write_text("export A=1\n" + completion.rc_line("zsh") + "\neval \"$(bonsai completion zsh)\"\n")
        self.assertTrue(completion.install("zsh"))
        self.assertEqual(completion.installed_in(), [rc])
        self.assertEqual(completion.uninstall(), [rc])
        self.assertEqual(rc.read_text(), "export A=1\n")

    def test_uninstall_lists_and_removes_it(self):
        from bonsai import install, server
        rc = self.home / ".zshrc"
        rc.write_text(completion.rc_line("zsh") + "\n")
        completion.install("zsh")
        with mock.patch.object(server, "is_up", return_value=False), \
                mock.patch.object(server, "autostart_enabled", return_value=False), \
                mock.patch.object(server, "server_pid", return_value=None):
            rc_code, out = self.capture(install.uninstall, assume_yes=True)
        self.assertIn("the tab-completion line in ~/.zshrc", out)
        self.assertIn("removed the tab-completion line from ~/.zshrc", out)
        self.assertEqual(rc.read_text(), "")
        self.assertFalse(completion.script_path("zsh").exists())     # it lived in ~/.config/bonsai

    def test_scripts_in_real_shells(self):
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "bonsai").write_text(f"#!/bin/sh\nPYTHONPATH={SRC} exec {sys.executable} -m bonsai \"$@\"\n")
        (bin_dir / "bonsai").chmod(0o755)
        env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}")
        script = self.tmp / "c.bash"
        script.write_text(completion.BASH)
        probe = (f'. {script}; COMP_WORDS=(bonsai eval --evals {self.root} run de); COMP_CWORD=5; '
                 '_bonsai; printf "%s\\n" "${COMPREPLY[@]}"')
        res = subprocess.run(["bash", "-c", probe], capture_output=True, text=True, env=env, cwd=self.tmp)
        self.assertEqual(res.stdout.split(), ["demo-one"], res.stderr)
        if shutil.which("zsh"):
            zscript = self.tmp / "c.zsh"
            zscript.write_text(completion.ZSH)
            res = subprocess.run(["zsh", "-n", str(zscript)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
