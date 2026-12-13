"""Real sandbox tests; skipped where no sandbox tool exists (macOS has sandbox-exec, Linux needs bwrap)."""
import os
import tempfile
import unittest
from pathlib import Path

from helpers import IsolatedTest

from bonsai.sandbox import Sandbox, bwrap_args, check_env, seatbelt_profile


class ProfileTests(unittest.TestCase):
    def test_seatbelt_profile_shape(self):
        prof = seatbelt_profile([Path("/w/repo")], [Path("/w/task")], Path("/Users/me"))
        self.assertIn("(deny network*)", prof)
        self.assertIn('(deny file-read-data (subpath "/Users/me"))', prof)
        self.assertIn('(subpath "/w/repo")', prof)
        # the allows come after the denies (later rules win in SBPL)
        self.assertLess(prof.index("(deny file-write*)"), prof.index("(allow file-write*"))

    def test_seatbelt_blocks_handing_work_to_launchd_and_apps(self):
        prof = seatbelt_profile([Path("/w/repo")], [], Path("/Users/me"))
        for rule in ("(deny job-creation)", "(deny lsopen)", "(deny appleevent-send)",
                     '(deny mach-lookup (global-name "com.apple.coreservices.launchservicesd"))',
                     '(deny mach-lookup (global-name "com.apple.pasteboard.1"))',
                     '(global-name "com.apple.SecurityServer")', '(global-name "com.apple.securityd.xpc")'):
            self.assertIn(rule, prof)

    def test_bwrap_hides_home_then_binds_back(self):
        args = bwrap_args([Path("/h/me/repo")], [Path("/h/me/task")], Path("/tmp"))
        self.assertIn("--unshare-net", args)
        self.assertIn("--new-session", args)  # no TIOCSTI into the user's terminal
        self.assertLess(args.index("--tmpfs"), args.index("--bind"))
        if os.path.isdir("/tmp"):
            self.assertEqual(args[args.index("--tmpfs") + 1], "/tmp")

    def test_environment_is_filtered(self):
        env = check_env({"PATH": "/bin", "LC_ALL": "C", "GH_TOKEN": "ghp_x", "AWS_SECRET_ACCESS_KEY": "y",
                         "SSH_AUTH_SOCK": "/tmp/agent", "OPENAI_API_KEY": "sk-z", "CC": "clang"})
        self.assertEqual(env, {"PATH": "/bin", "LC_ALL": "C", "CC": "clang"})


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

    def test_home_is_outside_what_the_sandbox_may_write(self):
        """The probes above only mean something if the test home isn't in an allowed folder."""
        if self.sb.kind == "seatbelt":
            self.assertFalse(str(self.home).startswith("/private/var/folders"), self.home)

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

    def test_tokens_in_the_environment_stay_outside(self):
        os.environ["GH_TOKEN"] = "ghp_not_for_checks"
        try:
            rc, out = self.sb.run("env", self.repo, 30)
        finally:
            del os.environ["GH_TOKEN"]
        self.assertEqual(rc, 0, out)
        self.assertNotIn("ghp_not_for_checks", out)
        self.assertIn("PATH=", out)

    def test_no_terminal_and_private_tmp(self):
        rc, out = self.sb.run("test -t 0 || echo no-tty", self.repo, 30)
        self.assertIn("no-tty", out)
        marker = Path(tempfile.gettempdir()) / f"bonsai-visible-{os.getpid()}"
        marker.write_text("x")
        try:
            rc, out = self.sb.run(f"cat {marker}", self.repo, 30)
            if self.sb.kind == "bwrap":
                self.assertNotEqual(rc, 0, out)
        finally:
            marker.unlink()
        rc, out = self.sb.run('echo ok > "$TMPDIR/t" && cat "$TMPDIR/t"', self.repo, 30)
        self.assertEqual((rc, out.strip()), (0, "ok"))
