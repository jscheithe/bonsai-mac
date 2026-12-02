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
        self.assertIn(["start", "start the server (and load a profile)"], self.complete("st"))
        self.assertIn("suite", self.names("eval", ""))
        self.assertIn("suite", self.names("help", "eval", ""))       # `bonsai help eval …` too

    def test_names_bonsai_knows(self):
        ev = ["eval", "--evals", str(self.root)]
        self.assertEqual(self.complete(*ev, "run", ""), [["demo-one", "the first"]])
        self.assertEqual(self.names(*ev, "suite", ""), ["list", "nightly"])
        self.assertIn(["nightly", "Every night"], self.complete(*ev, "suite", "n"))
        self.assertEqual(self.names(*ev, "report", "2026"), ["2026-01-02-0304-demo-one-single-long"])
        self.assertIn("long", self.names("start", ""))
        self.assertIn("max", self.names("task", "-p", ""))

    def test_options_and_their_values(self):
        self.assertIn("--mode", self.names("eval", "run", "x", "--mo"))
        self.assertEqual(self.names("eval", "run", "x", "--mode", ""), ["multi", "single"])
        self.assertEqual(self.names("code", ""), ["__dirs__"])        # the shell completes folders
        self.assertEqual(self.names("autostart", ""), ["on", "off", "status"])
        self.assertEqual(self.names("completion", ""), ["zsh", "bash"])

    def test_install_and_uninstall(self):
        rc = self.home / ".zshrc"
        rc.write_text("export A=1")                                  # no newline at the end
        with mock.patch("bonsai.ui.confirm", return_value=True):
            completion.install("zsh")
            completion.install("zsh")                                # a second setup adds nothing
        text = rc.read_text()
        self.assertEqual(text.count(completion.MARKER), 1)
        self.assertTrue(text.startswith("export A=1\n"))
        self.assertTrue(completion.script_path("zsh").exists())
        self.assertEqual(completion.installed_in(), [rc])
        completion.uninstall()
        self.assertEqual(rc.read_text(), "export A=1\n")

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
