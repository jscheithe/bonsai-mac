"""Real sandbox tests; skipped where no sandbox tool exists (macOS has sandbox-exec, Linux needs bwrap)."""
import os
import tempfile
import unittest
from pathlib import Path

from helpers import IsolatedTest

from bonsai.sandbox import Sandbox, bwrap_args, seatbelt_profile


class ProfileTests(unittest.TestCase):
    def test_seatbelt_profile_shape(self):
        prof = seatbelt_profile([Path("/w/repo")], [Path("/w/task")], Path("/Users/me"))
        self.assertIn("(deny network*)", prof)
        self.assertIn('(deny file-read-data (subpath "/Users/me"))', prof)
        self.assertIn('(subpath "/w/repo")', prof)
        # the allows come after the denies (later rules win in SBPL)
        self.assertLess(prof.index("(deny file-write*)"), prof.index("(allow file-write*"))

    def test_bwrap_hides_home_then_binds_back(self):
        args = bwrap_args([Path("/h/me/repo")], [Path("/h/me/task")], Path("/tmp"))
        self.assertIn("--unshare-net", args)
        self.assertLess(args.index("--tmpfs"), args.index("--bind"))


class RealSandboxTests(IsolatedTest):
    def setUp(self):
        super().setUp()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.sb = Sandbox(writable=[self.repo], tmp=Path(tempfile.mkdtemp(dir=self.tmp)))
        if not self.sb.kind:
            self.skipTest("no sandbox tool on this machine")

    def test_fence_holds(self):
        self.assertEqual(self.sb.verify(), [])

    def test_secret_in_home_is_invisible(self):
        (self.home / ".ssh").mkdir()
        (self.home / ".ssh" / "id_x").write_text("secret\n")
        rc, out = self.sb.run(f"cat {self.home}/.ssh/id_x", self.repo, 30)
        self.assertNotEqual(rc, 0)
        self.assertNotIn("secret", out)
        rc, _ = self.sb.run(f"echo hi > {self.home}/planted", self.repo, 30)
        self.assertFalse((self.home / "planted").exists())
        rc, _ = self.sb.run("echo ok > inside.txt", self.repo, 30)
        self.assertEqual((self.repo / "inside.txt").read_text(), "ok\n")
        self.assertEqual(os.environ.get("TMPDIR") != str(self.sb.tmp), True)
