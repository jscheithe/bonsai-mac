import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (puts src/ on the path)
from bonsai import config as cfg
from bonsai.evals import collection, share


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout


class MachineTagTests(unittest.TestCase):
    def test_tags(self):
        self.assertEqual(cfg.machine_tag("Apple M1 Pro", 16.0), "m1pro-16g")
        self.assertEqual(cfg.machine_tag("Apple M4", 24.0), "m4-24g")
        self.assertEqual(cfg.machine_tag("Apple M3 Max", 63.9), "m3max-64g")
        self.assertEqual(cfg.machine_tag_of("Apple M1 Pro · 16 GB"), "m1pro-16g")
        self.assertEqual(cfg.machine_tag("", None), "unknown")


class ShareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t"}
        patcher = mock.patch.dict("os.environ", env)
        patcher.start()
        self.addCleanup(patcher.stop)
        # "upstream": a bare repository with one commit on main
        self.upstream = self.tmp / "upstream.git"
        seed = self.tmp / "seed"
        (seed / "evals" / "problems").mkdir(parents=True)
        (seed / "evals" / "problems" / ".keep").write_text("")
        git(self.tmp, "init", "-q", "-b", "main", str(seed))
        git(seed, "add", "-A")
        git(seed, "commit", "-qm", "seed")
        git(self.tmp, "clone", "-q", "--bare", str(seed), str(self.upstream))
        # your clone, with one finished run and one still running
        self.clone = self.tmp / "clone"
        git(self.tmp, "clone", "-q", str(self.upstream), str(self.clone))
        (self.clone / ".gitignore").write_text("evals/runs/*/repo/\nevals/runs/*/analysis.log.jsonl\n")
        self.root = self.clone / "evals"
        self.done = self.run_folder("2026-12-03-1014-m1pro-16g-hello-multi-long", "complete")
        (self.done / "logs" / "iter-01.jsonl").write_text(
            '{"output": "drwxr-xr-x  alice  staff  512 . on alice-mbp"}\n')
        self.run_folder("2026-12-03-1100-m1pro-16g-hello-multi-long", "running")
        bench = self.root / "benches" / "debug"
        bench.mkdir(parents=True)
        (bench / "2026-12-03-1300-m1pro-16g-lite.json").write_text(json.dumps(
            {"kind": "bench", "status": "complete", "profile": "lite", "machine": "Apple M1 Pro · 16 GB",
             "results": [{"decode_tps": 8.4, "peak_wired_gb": 10.6}, {"decode_tps": 4.5, "peak_wired_gb": 10.5}]}))
        self.patches = [mock.patch.object(collection.getpass, "getuser", return_value="alice"),
                        mock.patch.object(collection.socket, "gethostname", return_value="alice-mbp.local"),
                        mock.patch.object(collection.cfg, "is_mac", return_value=False),
                        mock.patch.object(share.server, "api_key", return_value=""),
                        mock.patch.object(share, "_url", return_value=str(self.upstream)),
                        mock.patch.object(share.shutil, "which", return_value=None)]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def run_folder(self, name, status):
        rdir = self.root / "runs" / name
        (rdir / "logs").mkdir(parents=True)
        (rdir / "repo").mkdir()
        (rdir / "repo" / "secret.c").write_text("never shared\n")
        (rdir / "run.json").write_text(json.dumps({"id": name, "problem": "hello", "mode": "multi",
                                                    "profile": "long", "status": status, "seconds": 7200,
                                                    "machine": "Apple M1 Pro · 16 GB", "machine_tag": "m1pro-16g"}))
        (rdir / "report.md").write_text("# report\n")
        (rdir / "analysis.log.jsonl").write_text("{}\n")      # ignored: left out, not an error
        return rdir

    def test_dry_run_changes_nothing(self):
        with mock.patch.object(share.ui, "ok") as ok, mock.patch.object(share.ui, "hint") as hint:
            rc = share.share(self.root, [], dry_run=True)
        self.assertEqual(rc, 0)
        said = " ".join(str(c) for c in ok.call_args_list + hint.call_args_list)
        self.assertIn("no keys in the formats bonsai knows", said)
        self.assertIn("a pull request is public", said)
        self.assertIn("alice", (self.done / "logs" / "iter-01.jsonl").read_text())
        self.assertEqual(git(self.clone, "branch", "--list", "results/*"), "")

    def test_share_without_gh_makes_a_local_branch(self):
        head = git(self.clone, "rev-parse", "HEAD")
        rc = share.share(self.root, [], assume_yes=True)
        self.assertEqual(rc, 0)
        log = (self.done / "logs" / "iter-01.jsonl").read_text()
        self.assertNotIn("alice", log)
        self.assertIn("<user>  staff", log)
        self.assertIn("on <computer>", log)
        branch = git(self.clone, "branch", "--list", "--format=%(refname:short)", "results/*").strip()
        self.assertTrue(branch.startswith("results/"), branch)
        files = git(self.clone, "ls-tree", "-r", "--name-only", branch).split()
        self.assertIn("evals/runs/2026-12-03-1014-m1pro-16g-hello-multi-long/run.json", files)
        self.assertIn("evals/benches/debug/2026-12-03-1300-m1pro-16g-lite.json", files)
        self.assertIn("evals/problems/.keep", files)                       # on top of upstream main
        self.assertFalse(any("1100" in f for f in files))                  # still running: not shared
        self.assertFalse(any("/repo/" in f for f in files))                # working copies never
        self.assertFalse(any("analysis.log" in f for f in files))          # nor what .gitignore keeps out
        message = git(self.clone, "log", "-1", "--format=%B", branch)
        self.assertIn("Results from m1pro-16g: 1 run, 1 benchmark", message)
        self.assertIn("| hello (multi) | bonsai Q2_0 · long | complete | 2.0 h |", message)
        # your working copy and branch are as they were
        self.assertEqual(git(self.clone, "rev-parse", "HEAD"), head)
        self.assertEqual(git(self.clone, "rev-parse", "--abbrev-ref", "HEAD").strip(), "main")
        self.assertIn("?? evals/", git(self.clone, "status", "--porcelain"))

    def test_possible_secret_stops_it(self):
        (self.done / "logs" / "iter-02.jsonl").write_text('{"k": "sk-ant-' + "a" * 40 + '"}\n')
        rc = share.share(self.root, ["1014"], assume_yes=True)
        self.assertEqual(rc, 1)
        self.assertEqual(git(self.clone, "branch", "--list", "results/*"), "")

    def test_unfinished_run_named_explicitly(self):
        rc = share.share(self.root, ["1100"], assume_yes=True)
        self.assertEqual(rc, 1)
