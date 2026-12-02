import os
import subprocess
from pathlib import Path

from helpers import IsolatedTest

from bonsai import gitsafe
from bonsai.plan import Plan, PlanError, check_dirs, open_for_write, write_json_atomic


class GitSafeTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.repo = self.tmp / "repo"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)

    def config(self, *args):
        subprocess.run(["git", "-C", str(self.repo), "config", *args], check=True)

    def test_risky_config_lists_local_programs_only(self):
        self.assertEqual(gitsafe.risky_config(self.repo), {})
        self.config("core.fsmonitor", "touch x")
        self.config("filter.Evil.clean", "cat")
        self.config("diff.foo.textconv", "cat")
        self.config("user.name", "fine")
        inc = self.tmp / "inc"
        inc.write_text("[core]\n\tsshCommand = ssh -o ProxyCommand=evil\n")
        self.config("include.path", str(inc))
        found = gitsafe.risky_config(self.repo)
        self.assertEqual(sorted(found), ["core.fsmonitor", "core.sshcommand", "diff.foo.textconv",
                                         "filter.evil.clean", "include.path"])
        self.assertEqual(gitsafe.risky_config(self.tmp / "not-a-repo"), {})

    def test_snapshot_notices_a_moved_git_directory(self):
        before = gitsafe.snapshot(self.repo)
        self.assertEqual(Path(before[gitsafe.GIT_DIR_KEY]), (self.repo / ".git").resolve())
        other = self.tmp / "other"
        subprocess.run(["git", "init", "-q", str(other)], check=True)
        # what a session could do: make .git a `gitdir:` file that points at another repository
        os.rename(self.repo / ".git", self.tmp / "old-git")
        (self.repo / ".git").write_text(f"gitdir: {other / '.git'}\n")
        self.assertEqual(gitsafe.new_risky(before, gitsafe.snapshot(self.repo)), [gitsafe.GIT_DIR_KEY])
        (self.repo / ".git").unlink()       # no repository at all: git would look in the folders above
        self.assertEqual(gitsafe.new_risky(before, gitsafe.snapshot(self.repo)), [gitsafe.GIT_DIR_KEY])

    def test_new_risky(self):
        self.assertEqual(gitsafe.new_risky({"a": "1", "b": "2"}, {"a": "1", "b": "3", "c": "4"}), ["b", "c"])
        self.assertEqual(gitsafe.new_risky({"a": "1"}, {}), [])

    def test_run_disables_hooks_and_fsmonitor(self):
        marker = self.tmp / "ran"
        hook = self.repo / ".git" / "hooks" / "pre-commit"
        hook.write_text(f"#!/bin/sh\ntouch {marker}\n")
        hook.chmod(0o755)
        self.config("core.fsmonitor", f"touch {marker}; false")
        (self.repo / "a").write_text("a\n")
        gitsafe.run(self.repo, "status", "--porcelain")
        gitsafe.run(self.repo, "add", "-A")
        res = gitsafe.run(self.repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(marker.exists())


class SafeWriteTests(IsolatedTest):
    def test_plain_files_are_written_and_appended(self):
        root = self.tmp / "p"
        (root / ".bonsai" / "logs").mkdir(parents=True)
        f = root / ".bonsai" / "logs" / "x.jsonl"
        with open_for_write(f, root) as fh:
            fh.write("one\n")
        with open_for_write(f, root, append=True) as fh:
            fh.write("two\n")
        self.assertEqual(f.read_text(), "one\ntwo\n")
        with open_for_write(f, root) as fh:
            fh.write("new\n")
        self.assertEqual(f.read_text(), "new\n")

    def test_links_are_refused_and_target_untouched(self):
        root = self.tmp / "p"
        (root / ".bonsai").mkdir(parents=True)
        victim = self.tmp / "victim"
        victim.write_text("keep\n")
        link = root / ".bonsai" / "a"
        link.symlink_to(victim)
        with self.assertRaises(PlanError):
            open_for_write(link, root)
        hard = root / ".bonsai" / "b"
        os.link(victim, hard)
        with self.assertRaises(PlanError):
            open_for_write(hard, root)
        self.assertEqual(victim.read_text(), "keep\n")
        (root / ".bonsai" / "logs").symlink_to(self.tmp)
        with self.assertRaises(PlanError):
            check_dirs(root, root / ".bonsai" / "logs")
        with self.assertRaises(PlanError):
            open_for_write(root / ".bonsai" / "logs" / "new", root)
        self.assertFalse((self.tmp / "new").exists())

    def test_links_above_the_root_are_allowed(self):
        real = self.tmp / "real"
        (real / ".bonsai").mkdir(parents=True)
        alias = self.tmp / "alias"
        alias.symlink_to(real)
        with open_for_write(alias / ".bonsai" / "f", alias) as fh:
            fh.write("ok")
        self.assertEqual((real / ".bonsai" / "f").read_text(), "ok")

    def test_atomic_json_and_plan_folders_refuse_links(self):
        root = self.tmp / "p"
        (root / ".bonsai").mkdir(parents=True)
        outside = self.tmp / "outside"
        outside.mkdir()
        (root / ".bonsai" / "logs").symlink_to(outside)
        with self.assertRaises(PlanError):
            write_json_atomic(root / ".bonsai" / "logs" / "x.json", {"a": 1}, root)
        self.assertEqual(list(outside.iterdir()), [])
        plan = Plan(root)
        with self.assertRaises(PlanError):
            plan.check_links()
        (root / ".bonsai" / "logs").unlink()
        plan.create("goal")
        (root / ".bonsai" / "archive").symlink_to(outside)
        with self.assertRaises(PlanError):
            plan.archive()
        self.assertEqual(list(outside.iterdir()), [])
        self.assertTrue(plan.state_path.exists())       # nothing was moved

    def test_lock_is_never_followed(self):
        root = self.tmp / "p"
        (root / ".bonsai").mkdir(parents=True)
        victim = self.tmp / "victim"
        victim.write_text("keep\n")
        plan = Plan(root)
        plan.lock_path.symlink_to(victim)
        with self.assertRaises(OSError):            # O_EXCL: an existing name, link or not, is never opened
            os.open(plan.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        plan.acquire_lock()                           # the "lock" holds no live pid: replaced
        self.assertFalse(plan.lock_path.is_symlink())
        plan.release_lock()
        self.assertEqual(victim.read_text(), "keep\n")
