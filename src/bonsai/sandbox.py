"""Run untrusted commands (eval checks) in an OS sandbox.

Eval checks build and run code the agent wrote, so they get the same kind of
fence as the agent itself, and a little more:

* no network;
* writes only to the working copy and a private temp directory;
* no reading of files in your home folder, except the working copy and the
  task directory (keys, tokens and browser data stay out of reach).

macOS uses Seatbelt (`sandbox-exec`), Linux uses bubblewrap (`bwrap`). Before
first use in a process, `verify()` proves the fence holds on this machine by
trying to break out of it; if the proof fails, callers refuse to run checks.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import config as cfg

SEATBELT = "/usr/bin/sandbox-exec"


class SandboxError(RuntimeError):
    pass


def _sb_str(path: Path) -> str:
    return '"' + str(path).replace("\\", "\\\\").replace('"', '\\"') + '"'


def seatbelt_profile(writable: list[Path], readable: list[Path], home: Path) -> str:
    """Seatbelt (SBPL) profile. Later rules win, so the allows after a deny re-open paths."""
    real = lambda p: Path(os.path.realpath(p))  # noqa: E731  /tmp -> /private/tmp etc.
    writes = " ".join(f"(subpath {_sb_str(real(p))})" for p in writable)
    reads = " ".join(f"(subpath {_sb_str(real(p))})" for p in readable + writable)
    return f"""(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write* {writes}
  (subpath "/private/var/folders")
  (literal "/dev/null") (literal "/dev/zero") (literal "/dev/tty") (regex #"^/dev/fd/"))
(deny file-read-data (subpath {_sb_str(real(home))}))
(allow file-read-data {reads})
"""


def bwrap_args(writable: list[Path], readable: list[Path], home: Path) -> list[str]:
    args = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
            "--unshare-net", "--unshare-pid", "--die-with-parent"]
    if home.exists():
        args += ["--tmpfs", str(home)]  # hide the home folder …
    for p in readable:
        args += ["--ro-bind", str(p), str(p)]  # … except what the check needs
    for p in writable:
        args += ["--bind", str(p), str(p)]
    return args


@dataclass
class Sandbox:
    writable: list[Path]
    readable: list[Path] = field(default_factory=list)
    tmp: Path | None = None

    @property
    def kind(self) -> str:
        if cfg.is_mac() and os.access(SEATBELT, os.X_OK):
            return "seatbelt"
        if sys.platform.startswith("linux") and shutil.which("bwrap"):
            return "bwrap"
        return ""

    def wrap(self, argv: list[str]) -> list[str]:
        home = Path.home()
        kind = self.kind
        writable = list(self.writable) + ([self.tmp] if self.tmp else [])
        if kind == "seatbelt":
            return [SEATBELT, "-p", seatbelt_profile(writable, self.readable, home), *argv]
        if kind == "bwrap":
            return [*bwrap_args(writable, self.readable, home), *argv]
        raise SandboxError("no sandbox available (needs sandbox-exec on macOS or bwrap on Linux)")

    def env(self) -> dict:
        env = dict(os.environ)
        if self.tmp:
            env["TMPDIR"] = str(self.tmp)
        return env

    def run(self, command: str, cwd: Path, timeout: int, extra_env: dict | None = None) -> tuple[int, str]:
        env = self.env()
        env.update(extra_env or {})
        try:
            res = subprocess.run(self.wrap(["/bin/sh", "-c", command]), cwd=cwd, env=env,
                                 capture_output=True, text=True, timeout=timeout)
            return res.returncode, res.stdout + res.stderr
        except subprocess.TimeoutExpired as exc:
            return 124, f"timed out after {exc.timeout}s"

    def verify(self) -> list[str]:
        """Try to break out. Returns the list of problems (empty = the fence holds)."""
        problems = []
        if not self.kind:
            return ["no sandbox available (needs sandbox-exec on macOS or bwrap on Linux)"]
        inside = self.writable[0]
        with tempfile.TemporaryDirectory(prefix="bonsai-probe-", dir=Path.home()) as outside:
            secret = Path(outside) / "secret.txt"
            secret.write_text("probe\n")
            probes = [
                ("run a command", "true", True),
                ("write inside the working copy", f"echo ok > '{inside}/.bonsai-probe' && rm '{inside}/.bonsai-probe'", True),
                ("write outside", f"echo x > '{outside}/escape.txt'", False),
                ("read your home folder", f"cat '{secret}'", False),
                ("reach the network", "curl -s -m 5 -o /dev/null https://example.com", False),
            ]
            if shutil.which("cc"):
                probes.append(("run the C compiler", "cc --version", True))
            for label, cmd, should_work in probes:
                if label == "reach the network" and not shutil.which("curl"):
                    continue
                rc, out = self.run(cmd, inside, timeout=60)
                if label == "write outside":
                    continue  # judged below by whether the file really appeared
                if (rc == 0) != should_work:
                    verb = "cannot" if should_work else "can"
                    problems.append(f"sandboxed commands {verb} {label}" + (f": {out.strip()[:120]}" if should_work else ""))
            if (Path(outside) / "escape.txt").exists():
                problems.append("a sandboxed command wrote outside the working copy")
        return problems
