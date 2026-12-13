"""Run untrusted commands (eval checks) in an OS sandbox.

Eval checks build and run code the agent wrote, so they get the same kind of
fence as the agent itself, and a little more:

* no network;
* writes only to the working copy and a private temp directory (on macOS
  also the per-user temp and cache folders in /private/var/folders, which
  compilers need);
* no reading of files in your home folder, except the working copy and the
  task directory (keys, tokens and browser data stay out of reach; so does the
  login keychain, a file there, and on macOS the keychain services are closed too);
* only a short list of environment variables (no tokens or keys from your
  shell), no terminal, and no way to hand work to something outside the
  sandbox: on macOS no LaunchServices (`open`), Apple Events, launchd jobs or
  clipboard, on Linux no session bus (`systemd-run --user`) and a private /tmp.

macOS uses Seatbelt (`sandbox-exec`), Linux uses bubblewrap (`bwrap`). Before
first use in a process, `verify()` proves the fence holds on this machine by
trying to break out of it; if the proof fails, callers refuse to run checks.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import config as cfg

SEATBELT = "/usr/bin/sandbox-exec"

# What a build or test needs from the caller's environment. Everything else
# (API keys, GH_TOKEN, AWS_*, SSH_AUTH_SOCK, …) stays outside.
ENV_KEEP = ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "TERM", "TZ", "NO_COLOR", "FORCE_COLOR",
            "CC", "CXX", "CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS", "LIBS", "MAKEFLAGS", "PKG_CONFIG_PATH",
            "DEVELOPER_DIR", "SDKROOT", "MACOSX_DEPLOYMENT_TARGET", "CPATH", "LIBRARY_PATH",
            "C_INCLUDE_PATH", "CPLUS_INCLUDE_PATH", "PYTHONPATH", "VIRTUAL_ENV", "JAVA_HOME", "GOPATH",
            "GOROOT", "CARGO_HOME", "RUSTUP_HOME", "NODE_PATH")
ENV_KEEP_PREFIXES = ("LC_",)


def check_env(environ: dict | None = None) -> dict:
    environ = os.environ if environ is None else environ
    return {k: v for k, v in environ.items() if k in ENV_KEEP or k.startswith(ENV_KEEP_PREFIXES)}


class SandboxError(RuntimeError):
    pass


def _sb_str(path: Path) -> str:
    return '"' + str(path).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _loopback(host_port: str) -> str:
    """SBPL's `remote ip` takes "localhost:PORT" or "*:PORT", and "*" is every address
    on the internet. Only loopback is ever allowed here."""
    host, _, port = host_port.rpartition(":")
    if host not in ("localhost", "127.0.0.1") or not port.isdigit():
        raise SandboxError(f"the sandbox only opens a localhost port, not {host_port!r}")
    return f"localhost:{port}"


# Mach services a keychain lookup goes through (file keychains, the data-protection keychain,
# the prompt agent). A login-keychain item is out of reach anyway, its file being in the hidden
# home folder (tried on a Mac: "could not be found"); this is a second layer, and cc, make,
# python3, git and node ran the same with it.
KEYCHAIN_SERVICES = " ".join(f'(global-name "{name}")' for name in (
    "com.apple.SecurityServer", "com.apple.securityd.xpc", "com.apple.security.agent",
    "com.apple.security.authhost"))


def seatbelt_profile(writable: list[Path], readable: list[Path], home: Path,
                     network: tuple[str, ...] = (), protected: list[Path] | None = None) -> str:
    """Seatbelt (SBPL) profile. Later rules win, so the allows after a deny re-open paths.

    `network`: localhost ports the sandbox may reach, such as "localhost:1235" for a
    local model server. Empty means no network at all (the default for checks).
    `protected`: paths inside `writable` that stay read-only (a project's .git/config
    and hooks: git outside the sandbox would run what they name)."""
    real = lambda p: Path(os.path.realpath(p))  # noqa: E731  /tmp -> /private/tmp etc.
    writes = " ".join(f"(subpath {_sb_str(real(p))})" for p in writable)
    reads = " ".join(f"(subpath {_sb_str(real(p))})" for p in readable + writable)
    allow_net = "".join(f'(allow network-outbound (remote ip {_sb_str(_loopback(host))}))' for host in network)
    keep = " ".join(f"(subpath {_sb_str(real(p))})" for p in protected or [])
    deny_keep = f"\n(deny file-write* {keep})" if keep else ""
    return f"""(version 1)
(allow default)
(deny network*){allow_net}
(deny file-write*)
(allow file-write* {writes}
  (subpath "/private/var/folders")
  (literal "/dev/null") (literal "/dev/zero") (literal "/dev/tty") (regex #"^/dev/fd/")){deny_keep}
(deny file-read-data (subpath {_sb_str(real(home))}))
(allow file-read-data {reads})
(deny job-creation)
(deny lsopen)
(deny appleevent-send)
(deny mach-lookup (global-name "com.apple.coreservices.launchservicesd"))
(deny mach-lookup (global-name "com.apple.pasteboard.1"))
(deny mach-lookup {KEYCHAIN_SERVICES})
"""


def bwrap_args(writable: list[Path], readable: list[Path], home: Path,
               protected: list[Path] | None = None) -> list[str]:
    args = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
            "--unshare-net", "--unshare-pid", "--unshare-ipc", "--new-session", "--die-with-parent",
            "--cap-drop", "ALL"]
    # Hide sockets that reach programs outside: the user's session bus and agents
    # (/run/user/<uid>: `systemd-run --user …` would run unsandboxed), X11 and
    # whatever other users keep in /tmp.
    for hidden in ("/tmp", f"/run/user/{os.getuid()}"):
        if os.path.isdir(hidden):
            args += ["--tmpfs", hidden]
    if home.exists():
        args += ["--tmpfs", str(home)]  # hide the home folder …
    for p in readable:
        args += ["--ro-bind", str(p), str(p)]  # … except what the check needs
    for p in writable:
        args += ["--bind", str(p), str(p)]
    for p in protected or []:
        if os.path.exists(p):
            args += ["--ro-bind", str(p), str(p)]
    return args


@dataclass
class Sandbox:
    writable: list[Path]
    readable: list[Path] = field(default_factory=list)
    tmp: Path | None = None
    network: tuple[str, ...] = ()      # seatbelt only: "localhost:1235", loopback ports
    protected: list[Path] = field(default_factory=list)   # read-only inside `writable`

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
            return [SEATBELT, "-p", seatbelt_profile(writable, self.readable, home, self.network,
                                                     self.protected), *argv]
        if kind == "bwrap":
            if self.network:
                raise SandboxError("bubblewrap cannot allow just localhost; use --unsafe-no-sandbox")
            return [*bwrap_args(writable, self.readable, home, self.protected), *argv]
        raise SandboxError("no sandbox available (needs sandbox-exec on macOS or bwrap on Linux)")

    def env(self) -> dict:
        env = check_env()
        if self.tmp:
            env["TMPDIR"] = str(self.tmp)
        return env

    def run(self, command: str, cwd: Path, timeout: int, extra_env: dict | None = None) -> tuple[int, str]:
        env = self.env()
        env.update(extra_env or {})
        try:
            # No terminal: stdin from /dev/null and a new session, so nothing can be typed
            # into the user's shell (TIOCSTI) or read from it.
            res = subprocess.run(self.wrap(["/bin/sh", "-c", command]), cwd=cwd, env=env,
                                 stdin=subprocess.DEVNULL, start_new_session=True,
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
            probe, escape = shlex.quote(f"{inside}/.bonsai-probe"), shlex.quote(f"{outside}/escape.txt")
            probes = [
                ("run a command", "true", True),
                ("write inside the working copy", f"echo ok > {probe} && rm {probe}", True),
                ("write outside", f"echo x > {escape}", False),
                ("read your home folder", f"cat {shlex.quote(str(secret))}", False),
                ("reach the network", "curl -s -m 5 -o /dev/null https://example.com", False),
            ]
            if shutil.which("cc"):
                probes.append(("run the C compiler", "cc --version", True))
            if self.kind == "seatbelt":
                # Finder is always running; if this is allowed at all it only re-opens it hidden.
                probes.append(("open apps through LaunchServices", "/usr/bin/open -g -j -a Finder", False))
            if self.kind == "bwrap" and os.path.exists(f"/run/user/{os.getuid()}/bus"):
                probes.append(("reach your session bus", f"test -e /run/user/{os.getuid()}/bus", False))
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
