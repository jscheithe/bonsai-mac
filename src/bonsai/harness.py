"""Agent harnesses: Pi and Kilo, behind one interface.

bonsai needs four things from a harness: whether it is installed, how to fence
it in (its sandbox), the command for a session, and that session's events in
the shape events.py reads. Kilo emits that shape itself; Pi's JSON mode is
translated by PiAdapter below. Everything else (the task loop, guards,
statistics, logs, `bonsai watch`, eval runs) does not care which one runs.

`choose()` picks the harness: --harness, else BONSAI_HARNESS or "harness" in
config.json, else "auto": Pi if it is installed (a ~4K-token prompt instead of
Kilo's ~15K, which leaves a 48K window twice the room), otherwise Kilo.

Pi sessions are deliberately lean: one local model, a small tool set, no MCP
servers, extensions, skills, prompt templates or project context files, and an
agent directory outside the project that bonsai rebuilds before every start.
The worker prompt is the same one Kilo's bonsai-task agent uses.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import config as cfg
from . import sandbox, server, ui

AUTO = "auto"
PREFERENCE = ("pi", "kilo")   # what "auto" picks: the first one installed
CONTEXT_MARGIN = 2048         # tokens: end a session this far before its limit

PI_PACKAGE = "@earendil-works/pi-coding-agent"
PI_MIN_NODE = (22, 19)
PI_TOOLS = "bash,read,grep,find,ls,edit,write"
PI_THINKING = ("off", "minimal", "low", "medium", "high", "xhigh", "max")
PI_SESSION_PREFIX = "bonsai-"
PI_STATE = Path(".bonsai") / "harness" / "pi"     # task sessions, in the project (clean.tidy)
# Pi's own prompt (~1K), its seven tool definitions and the worker prompt, measured as the
# cached part of the first request of a session (harness-16g: 3.5K plus the session's prompt).
PI_PROMPT_TOKENS = 4_000
# Room a Pi step needs after the reasoning budget: the answer or tool call. The largest
# step of the harness-16g Pi runs (output plus the tool result after it) added 6.5K.
PI_ANSWER_RESERVE = 2048
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
# What a project's .git holds that git, run by bonsai or by you outside the sandbox,
# would execute. The agent may commit; it may not change these.
GIT_PROTECTED = (".git/config", ".git/hooks")
# What git reads from ~/.config/git (and nothing else there: `credentials` holds tokens)
GIT_SETTINGS = ("config", "ignore", "attributes")
# How a model server says a request no longer fits (llama-server and the usual providers)
OVERFLOW = re.compile(r"exceeds? the available context size|context[_ ]length[_ ]exceeded"
                      r"|maximum context length|prompt is too long", re.I)

LOCAL_ONLY = "Pi runs bonsai's local profiles only; use --harness kilo for other models"
TUI_ENV = ("COLORTERM", "TERM_PROGRAM", "TERM_PROGRAM_VERSION", "TERMINFO", "EDITOR", "VISUAL",
           "ITERM_SESSION_ID", "KITTY_WINDOW_ID", "WEZTERM_PANE", "GHOSTTY_RESOURCES_DIR")


class HarnessError(RuntimeError):
    pass


@dataclass
class Launch:
    """How to start one session: the command, its environment (None: bonsai's own) and folder.

    `prompt`: for a harness in RPC mode (Pi), the first message goes in on stdin instead of
    argv, and stdin stays open for steering messages from `steer_inbox` (steer.py) until the
    agent has settled."""
    argv: list[str]
    env: dict | None = None
    cwd: Path | None = None
    prompt: str | None = None
    session_id: str = ""
    steer_inbox: Path | None = None


def _local(target) -> bool:
    return getattr(target, "profile", None) is not None


class Harness:
    name = ""
    title = ""
    prompt_tokens = 0          # its prompt and tool definitions at the start of a session
    date_in_prompt = False     # the prompt carries today's date (see task.DateGuard)
    has_daemon = False         # sessions can run in a shared daemon (`bonsai watch --tui`)
    install_command: tuple[str, ...] = ()
    homepage = ""

    def executable(self) -> Path | None:
        raise NotImplementedError

    def installed(self) -> bool:
        return self.executable() is not None

    def version(self) -> str | None:
        exe = self.executable()
        if not exe:
            return None
        try:
            out = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return None
        m = re.search(r"\d+\.\d+\.\d+", out.stdout + out.stderr)
        return m.group(0) if m else None

    def problem(self) -> str:
        """Why bonsai can't run this harness here ('' if it can), with what to do."""
        if not self.installed():
            return f"{self.title} is not installed: {' '.join(self.install_command)}"
        return ""

    def require(self) -> Path:
        """The executable, or stop (exit 1) with what to do."""
        why = self.problem()
        if why:
            ui.fail(why)
            other = next((h for h in all_harnesses() if h is not self and h.installed()), None)
            if other:
                ui.hint(f"or use {other.title}, which is installed: --harness {other.name}")
            raise SystemExit(1)
        exe = self.executable()
        assert exe is not None
        return exe

    def supports(self, target) -> str:
        """Why this harness can't run `target` ('' if it can)."""
        return ""

    def check_sandbox(self, project: Path, settings: cfg.Settings, unsafe: bool = False,
                      quiet: bool = False) -> bool:
        raise NotImplementedError

    def context_limit(self, profile: cfg.Profile) -> int:
        """Tokens at which a task session ends and the next resumes from the checkpoint."""
        raise NotImplementedError

    def room(self, profile: cfg.Profile) -> int:
        """Tokens a session has for the conversation: its limit less the harness's own prompt."""
        return self.context_limit(profile) - self.prompt_tokens

    def task_session(self, project: Path, settings: cfg.Settings, target, *, variant: str, title: str,
                     message: str, n: int, daemon=None, unsafe: bool = False) -> Launch:
        raise NotImplementedError

    def single_session(self, project: Path, settings: cfg.Settings, target, *, variant: str,
                       title: str, prompt: str, agent: str = "", unsafe: bool = False,
                       compact: bool = True) -> Launch:
        """One eval session. `compact=False`: the harness doesn't compact (Pi), so the caller can
        end the session at a full context instead (Kilo can't turn it off; ContextGuard ends a
        Kilo session before it would compact)."""
        raise NotImplementedError

    def analysis_session(self, model: str, bundle: Path, folder: Path, title: str) -> Launch:
        raise NotImplementedError

    def code(self, project: Path, settings: cfg.Settings, target, *, variant: str = "",
             unsafe: bool = False, extra: list[str] | None = None) -> Launch:
        raise NotImplementedError

    def delete_session(self, project: Path, sid: str) -> bool:
        raise NotImplementedError


# --------------------------------------------------------------------------
# Kilo

class Kilo(Harness):
    name, title = "kilo", "Kilo"
    prompt_tokens = cfg.KILO_PROMPT_TOKENS
    date_in_prompt = True
    has_daemon = True
    install_command = ("npm", "install", "-g", "@kilocode/cli")
    homepage = "https://kilo.ai"

    def executable(self) -> Path | None:
        return cfg.find_kilo()

    def problem(self) -> str:
        why = super().problem()
        if why:
            return why
        from . import kilo
        if not kilo.provider_installed() or not kilo.agent_installed():
            return "Kilo is not configured for bonsai yet: bonsai setup"
        return ""

    def require(self) -> Path:
        from .preflight import require_kilo_setup
        return require_kilo_setup()

    def check_sandbox(self, project, settings, unsafe=False, quiet=False) -> bool:
        from .preflight import require_sandbox
        return require_sandbox(self.require(), project, unsafe, quiet=quiet)

    def context_limit(self, profile) -> int:
        # Kilo compacts at the window less the output reserve; end a little before.
        return profile.context - profile.output - CONTEXT_MARGIN

    def _run(self, target, variant: str, project: Path, title: str, agent: str) -> list[str]:
        return [str(self.require()), "run", "--auto", "--format", "json", "--thinking", "--agent", agent,
                "--model", target.model_ref, "--variant", variant, "--dir", str(project), "--title", title]

    def task_session(self, project, settings, target, *, variant, title, message, n, daemon=None,
                     unsafe=False) -> Launch:
        argv = self._run(target, variant, project, title, cfg.KILO_AGENT)
        if daemon:
            argv += ["--attach", daemon.url]
        return Launch(argv + [message], daemon.env() if daemon else None)

    def single_session(self, project, settings, target, *, variant, title, prompt, agent="",
                       unsafe=False, compact=True) -> Launch:
        return Launch(self._run(target, variant, project, title, agent or "code") + [prompt])

    def analysis_session(self, model, bundle, folder, title) -> Launch:
        return Launch([str(self.require()), "run", "--format", "json", "--agent", "ask", "--model", model,
                       "--dir", str(folder), "--title", title,
                       "Follow the instructions in the attached evaluation bundle and reply with the report only.",
                       "-f", str(bundle)])

    def code(self, project, settings, target, *, variant="", unsafe=False, extra=None) -> Launch:
        return Launch([str(self.require()), str(project), "--model", target.model_ref, *(extra or [])])

    def delete_session(self, project, sid) -> bool:
        from . import kilo
        try:
            k = kilo.require_kilo()
        except kilo.KiloError:
            return False
        return bool(sid) and kilo.delete_session(k, sid)


# --------------------------------------------------------------------------
# Pi

class Pi(Harness):
    name, title = "pi", "Pi"
    prompt_tokens = PI_PROMPT_TOKENS
    install_command = ("npm", "install", "-g", "--ignore-scripts", PI_PACKAGE)
    homepage = "https://pi.dev"

    def executable(self) -> Path | None:
        found = shutil.which("pi")
        return Path(found) if found else None

    def version(self) -> str | None:
        try:
            return (Path.home() / ".pi/agent/install/current-version").read_text().strip() or None
        except OSError:
            return super().version()

    def supports(self, target) -> str:
        return "" if _local(target) else LOCAL_ONLY

    def check_sandbox(self, project, settings, unsafe=False, quiet=False) -> bool:
        return require_pi_sandbox(project, settings, unsafe, quiet=quiet)

    def context_limit(self, profile) -> int:
        # bonsai turns Pi's compaction off for tasks, so only the next step has to fit:
        # its reasoning (capped by the server) and an answer or tool call. A step that
        # overflows anyway fails with a context error, which ends the session the same way.
        step = min(profile.output, profile.reasoning_budget + PI_ANSWER_RESERVE)
        return profile.context - step - CONTEXT_MARGIN

    def task_session(self, project, settings, target, *, variant, title, message, n, daemon=None,
                     unsafe=False) -> Launch:
        from . import steer
        sid = session_id(n)
        argv, env, cwd, _ = build_argv(project, settings, target, variant, title, sid, message,
                                       unsafe=unsafe, rpc=True)
        return Launch(argv, env, cwd, prompt=message, session_id=sid, steer_inbox=steer.inbox(project))

    def single_session(self, project, settings, target, *, variant, title, prompt, agent="",
                       unsafe=False, compact=True) -> Launch:
        from . import steer
        sid = session_id(1)
        argv, env, cwd, _ = build_argv(project, settings, target, variant, title, sid, prompt,
                                       worker_prompt=False, unsafe=unsafe, rpc=True, compact=compact)
        return Launch(argv, env, cwd, prompt=prompt, session_id=sid, steer_inbox=steer.inbox(project))

    def analysis_session(self, model, bundle, folder, title) -> Launch:
        # Your own Pi with your own providers and sign-ins, and no tools: it only reads the
        # bundle and answers, so it needs no sandbox.
        return Launch([str(self.require()), "--mode", "json", "--no-session", "--no-tools",
                       "--no-extensions", "--no-mcp", "--no-skills", "--no-prompt-templates",
                       "--no-context-files", "--no-approve", "--model", model, "--name", title,
                       f"@{bundle}",
                       "Follow the instructions in the attached evaluation bundle and reply with the report only."],
                      cwd=folder)

    def code(self, project, settings, target, *, variant="", unsafe=False, extra=None) -> Launch:
        argv, env, cwd = code_argv(project, settings, target, variant or "high", unsafe=unsafe, extra=extra)
        return Launch(argv, env, cwd)

    def delete_session(self, project, sid) -> bool:
        return delete_session(project, sid)


_HARNESSES = {h.name: h for h in (Pi(), Kilo())}
NAMES = tuple(_HARNESSES)


def all_harnesses() -> list[Harness]:
    return [_HARNESSES[n] for n in PREFERENCE]


def get(name: str) -> Harness:
    """The harness called `name` (installed or not)."""
    h = _HARNESSES.get((name or "").strip().lower())
    if h is None:
        raise HarnessError(f"unknown harness `{name}` (choose from: {', '.join((AUTO, *NAMES))})")
    return h


def installed() -> list[Harness]:
    return [h for h in all_harnesses() if h.installed()]


def choose(name: str | None = None, settings: cfg.Settings | None = None, local: bool = True) -> Harness:
    """The harness to use: `name` (--harness), else the setting, else the first installed one
    that can run the model (`local`: a bonsai profile; Pi runs only those). Raises
    HarnessError when none is installed or the name is unknown."""
    name = (name or (settings.harness if settings else "") or AUTO).strip().lower()
    if name != AUTO:
        return get(name)
    found = installed()
    if not local:
        found = [h for h in found if h.name != "pi"] or found
    if not found:
        raise HarnessError("no agent harness is installed: bonsai needs Pi or Kilo (bonsai setup installs one)")
    return found[0]


def normalize(name: str | None, settings: cfg.Settings | None = None) -> str:
    """The name `choose()` resolves to."""
    return choose(name, settings).name


def find_pi() -> str | None:
    exe = _HARNESSES["pi"].executable()
    return str(exe) if exe else None


def pi_version() -> str | None:
    return _HARNESSES["pi"].version()


def require_pi() -> str:
    return str(_HARNESSES["pi"].require())


def node_version() -> tuple[int, ...] | None:
    node = shutil.which("node")
    if not node:
        return None
    try:
        out = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.match(r"v?(\d+)\.(\d+)", out.strip())
    return (int(m.group(1)), int(m.group(2))) if m else None


def is_overflow(message: str) -> bool:
    """Does an error say the request no longer fits in the context window?"""
    return bool(OVERFLOW.search(message or ""))


# --------------------------------------------------------------------------
# Pi: per-project agent directory, sandbox, command lines

def config_root(project: Path) -> Path:
    """bonsai's Pi folders for one project, outside it: ~/.local/state/bonsai/pi/<name>-<hash>.

    Pi loads extensions, MCP servers, skills and a SYSTEM.md from its agent directory.
    Inside the project, a cloned repository could ship them and the agent could plant
    them for its next session; out here neither can, and bonsai rebuilds the folder
    before every start (reset_agent_dir)."""
    real = Path(os.path.realpath(project))
    key = hashlib.sha256(str(real).encode()).hexdigest()[:12]
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", real.name)[:40].strip("-.") or "project"
    return cfg.state_dir() / "pi" / f"{name}-{key}"


PROJECT_FILE = "project"   # in a config root: the project it belongs to (prune_config_roots)


def forget_project(project: Path) -> bool:
    """Delete a project's Pi folders (its config and `bonsai code` sessions). True if any."""
    root = config_root(project)
    if not root.is_dir() or root.is_symlink():
        return False
    shutil.rmtree(root, ignore_errors=True)
    return True


def prune_config_roots() -> int:
    """Delete the Pi folders of projects that no longer exist (finished eval runs' clones,
    deleted folders). Returns how many went."""
    base = cfg.state_dir() / "pi"
    gone = 0
    try:
        entries = list(os.scandir(base))
    except OSError:
        return 0
    for entry in entries:
        if not entry.is_dir(follow_symlinks=False):
            continue
        try:
            project = Path((Path(entry.path) / PROJECT_FILE).read_text().strip())
        except OSError:
            continue        # not ours, or from before this file: leave it
        if project.is_absolute() and not project.exists():
            shutil.rmtree(entry.path, ignore_errors=True)
            gone += 1
    return gone


def agent_dir(project: Path, kind: str = "task") -> Path:
    """Pi's --agent-dir: models.json, settings.json, the worker prompt; Pi writes its
    auth store and locks here too."""
    return config_root(project) / kind


def session_dir(project: Path, kind: str = "task") -> Path:
    """Task sessions stay with the project (a run deletes them when it ends); `bonsai code`
    keeps its sessions with its config, so `--continue` works and the project stays clean."""
    return project / PI_STATE / "sessions" if kind == "task" else agent_dir(project, kind) / "sessions"


def tmp_dir(project: Path, kind: str = "task") -> Path:
    return agent_dir(project, kind) / "tmp"


def _write(project: Path, path: Path, text: str) -> None:
    # Pi can write its agent directory: do not write through links planted there
    # (the same rule as plan.write_text_safe). The config root itself is not writable to it.
    from .plan import ensure_dir, open_for_write
    root = config_root(project)
    ensure_dir(root, path.parent)
    with open_for_write(path, root) as fh:
        fh.write(text)


def reset_agent_dir(project: Path, kind: str = "task") -> Path:
    """Empty Pi's agent directory except its sessions: whatever a session left there
    (an extension, a SYSTEM.md, a link) is gone before the next one starts."""
    from .plan import ensure_dir
    root = config_root(project)
    cfg.state_dir().mkdir(parents=True, exist_ok=True)
    ensure_dir(cfg.state_dir(), root)
    from .plan import open_for_write
    with open_for_write(root / PROJECT_FILE, cfg.state_dir()) as fh:
        fh.write(os.path.realpath(project) + "\n")
    directory = agent_dir(project, kind)
    if directory.is_symlink():
        directory.unlink()
    ensure_dir(root, directory)
    for entry in os.scandir(directory):
        if entry.name == "sessions" and entry.is_dir(follow_symlinks=False):
            continue
        path = Path(entry.path)
        if entry.is_dir(follow_symlinks=False):
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                path.unlink()
            except OSError:
                pass
    return directory


def ensure_pi_config(project: Path, settings: cfg.Settings, target, worker_prompt: bool = True,
                     kind: str = "task", compact: bool = True) -> Path:
    """Rebuild Pi's agent directory for this project: one local model, lean settings and,
    for tasks, the worker prompt."""
    profile = target.profile
    if profile is None:
        raise HarnessError("the pi harness currently supports bonsai's local profiles only")
    reset_agent_dir(project, kind)
    base = f"{settings.base_url}/v1"
    models = {
        "$schema": "https://pi.dev/schemas/models.schema.json",
        "providers": {
            cfg.KILO_PROVIDER: {
                "baseUrl": base,
                "api": "openai-completions",
                "apiKey": "${BONSAI_PI_API_KEY}",
                "models": [{
                    "id": profile.model_id,
                    "name": profile.model_id,
                    "reasoning": True,
                    "contextWindow": profile.context,
                    "maxTokens": profile.output,
                    "samplingParams": {
                        "temperature": profile.temp,
                        "top_p": profile.top_p,
                        "top_k": profile.top_k,
                        "min_p": profile.min_p,
                        "presence_penalty": profile.presence_penalty,
                        "repeat_penalty": profile.repeat_penalty,
                    },
                }],
            },
        },
    }
    lean = {
        "$schema": "https://pi.dev/schemas/settings.schema.json",
        "quietStartup": True,
        "defaultTools": PI_TOOLS.split(","),
    }
    if kind == "task":
        lean["defaultProjectTrust"] = "never"
    # Task sessions never compact: bonsai ends them first (Pi.context_limit) and the next
    # resumes from the checkpoint; so does a single eval session with --no-compact (it is ended
    # at a full context instead). Other single eval sessions and `bonsai code` compact where
    # Kilo would, at the window less the output reserve; Pi's default (16K) would start
    # at 32K of a 48K window. The kept tail shrinks with the window.
    lean["compaction"] = ({"enabled": False} if kind == "task" and (worker_prompt or not compact) else
                          {"enabled": True, "reserveTokens": profile.output + CONTEXT_MARGIN,
                           "keepRecentTokens": min(20_000, profile.context // 4)})
    _write(project, agent_dir(project, kind) / "models.json", json.dumps(models, indent=2) + "\n")
    _write(project, agent_dir(project, kind) / "settings.json", json.dumps(lean, indent=2) + "\n")
    scratch = str(tmp_dir(project, kind))
    _write(project, agent_dir(project, kind) / "APPEND_SYSTEM.md",
           worker_system_prompt(target, scratch=scratch) if worker_prompt else session_rules(profile, scratch))
    from .plan import ensure_dir
    ensure_dir(config_root(project), tmp_dir(project, kind))
    if kind == "task":
        ensure_dir(project, session_dir(project, kind))
    else:
        ensure_dir(config_root(project), session_dir(project, kind))
    return agent_dir(project, kind)


SCRATCH_ANY = "`$TMPDIR` (the write tool needs the full path: `echo $TMPDIR`)"


def session_rules(profile: cfg.Profile, scratch: str) -> str:
    """A few lines for Pi's APPEND_SYSTEM.md in `bonsai code` and single eval sessions, which
    don't get the worker prompt. A single sqlite-reports session read a 60 KB data file whole
    (Pi's read returns up to 50 KB) and had 10K of its 48K left before writing anything; task
    sessions, whose prompt asks for a file's size first and reads of at most 250 lines,
    didn't."""
    return (f"You run on a local model with a context window of {profile.context // 1024}K tokens, and "
            "everything you read stays in it.\n\n"
            "- Check a file's size (`wc -l`) before reading it. Find code with grep, then read large "
            "files in parts with offset and limit, at most 250 lines at a time.\n"
            f"- Throwaway files go in `{scratch}`: `/tmp` is not writable.\n"
            "- This is macOS: `sed -i` needs an empty suffix (`sed -i '' …`).\n")


def worker_system_prompt(target, scratch: str = "") -> str:
    """The worker rules without the Markdown frontmatter, for Pi's APPEND_SYSTEM.md.
    `scratch`: the folder for throwaway files, the session's private $TMPDIR (tmp_dir).
    The sandbox refuses /tmp, and the agent's own write tool can't expand $TMPDIR, so
    the prompt names the folder itself."""
    from .plan import TARGET_PCT
    text = cfg.package_data("kilo-agent.md").read_text()
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            text = text[end + 4:].lstrip("\n")
    return (text.replace("{{TASK_MODEL}}", target.model_ref).replace("{{TARGET_PCT}}", str(TARGET_PCT))
            .replace("{{SCRATCH_DIR}}", f"`{scratch}`" if scratch else SCRATCH_ANY))


def session_id(n: int) -> str:
    return f"{PI_SESSION_PREFIX}{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}-{n:02d}"


def _pi_paths() -> list[Path]:
    """Read-only paths Pi needs when $HOME is hidden by the sandbox.

    Besides its own install and Node runtime, the agent's `bonsai checkpoint`
    needs the bonsai package, its Python environment and its config, and git
    its settings. Not bonsai's state folder, which holds every project's `bonsai
    code` sessions and steering inboxes (Pi's own folder is writable, so readable),
    and of ~/.config/git not `credentials`, where git's store helper keeps tokens.
    """
    home = Path.home()
    package = Path(__file__).resolve().parent
    # An editable install's .pth names the directory that *contains* the
    # package, and Python lists that entry to find it. The sandbox hides
    # $HOME, so the package's parent must be readable too; otherwise
    # `bonsai checkpoint` dies with ModuleNotFoundError.
    paths = [home / ".pi/agent/bin", home / ".pi/agent/install", home / ".local/share/pi-node",
             home / ".local/bin", package, package.parent,
             Path(sys.prefix), Path(sys.base_prefix), Path(sys.executable).resolve().parent,
             cfg.config_dir(), package / "data",
             home / ".gitconfig", *(home / ".config/git" / f for f in GIT_SETTINGS)]
    return [p for p in paths if p.exists()]


def sandbox_for(project: Path, settings: cfg.Settings, kind: str = "task") -> sandbox.Sandbox | None:
    """Best-effort fence for the whole Pi process.

    Pi has no sandbox of its own. On macOS we wrap the process in Seatbelt with
    writes only inside the project and the model server's localhost port open.
    Elsewhere there is no safe loopback-only fence, so callers must opt in with
    --unsafe-no-sandbox.
    """
    sb = sandbox.Sandbox(writable=[project, agent_dir(project, kind)], readable=_pi_paths(),
                         tmp=tmp_dir(project, kind),
                         # Loopback only: "*:<port>" would be that port on every host.
                         network=(f"localhost:{settings.port}",),
                         protected=[project / p for p in GIT_PROTECTED])
    return sb if sb.kind == "seatbelt" else None


def require_pi_sandbox(project: Path, settings: cfg.Settings, unsafe: bool = False,
                       quiet: bool = False, kind: str = "task") -> bool:
    sb = sandbox_for(project, settings, kind)
    if sb is not None:
        try:
            probe = subprocess.run(sb.wrap(["/usr/bin/true"]), capture_output=True, text=True, timeout=15)
            error = "" if probe.returncode == 0 else (probe.stderr or probe.stdout).strip()
        except (OSError, subprocess.SubprocessError) as exc:
            error = str(exc)
        if not error:
            if not quiet:
                ui.ok("Pi sandbox on: writes only inside the project, network only to the local model")
            return True
        if not unsafe:
            ui.fail(f"Pi's sandbox could not start: {ui.shorten(error, 100)}")
            ui.hint("run bonsai from a normal terminal (not inside another sandbox), in a VM, or "
                    "use --unsafe-no-sandbox")
            return False
        if not quiet:
            ui.warn("Pi's sandbox could not start; running without it (--unsafe-no-sandbox)")
        return True
    if unsafe:
        if not quiet:
            ui.warn("no Pi sandbox available here; running anyway (--unsafe-no-sandbox)")
        return True
    ui.fail("Pi has no sandbox this system can use (Seatbelt on macOS with loopback only)")
    ui.hint("bonsai approves every action automatically; without the fence Pi has full access")
    ui.hint("run in a VM or a throwaway account and add --unsafe-no-sandbox to continue")
    return False


def build_argv(project: Path, settings: cfg.Settings, target, variant: str, title: str,
               sid: str, message: str, *, worker_prompt: bool = True, unsafe: bool = False,
               rpc: bool = False, compact: bool = True) -> tuple[list[str], dict, Path, sandbox.Sandbox | None]:
    """(argv, env, cwd, sandbox) for one Pi session. `rpc`: RPC mode, where the message goes
    in on stdin (Launch.prompt) and steering messages can follow; else JSON mode with the
    message as the last argument."""
    exe = str(Path(require_pi()).resolve())
    profile = target.profile
    if profile is None:
        raise HarnessError("the pi harness currently supports bonsai's local profiles only")
    ensure_pi_config(project, settings, target, worker_prompt=worker_prompt, compact=compact)
    argv = [exe, "--mode", "rpc" if rpc else "json", "--offline", "--no-approve",
            "--no-extensions", "--no-mcp", "--no-skills", "--no-prompt-templates",
            "--no-context-files", "--tools", PI_TOOLS,
            "--agent-dir", str(agent_dir(project)),
            "--session-dir", str(session_dir(project)),
            "--session-id", sid,
            "--name", title[:100],
            "--model", target.model_ref,
            "--thinking", variant if variant in PI_THINKING else "high"]
    if not rpc:
        argv.append(message)
    env = sandbox.check_env()
    cache = tmp_dir(project) / "cache"
    env.update({"BONSAI_PI_API_KEY": server.api_key(), "TMPDIR": str(tmp_dir(project)),
                "XDG_CACHE_HOME": str(cache), "NODE_COMPILE_CACHE": str(cache / "node"),
                "PYTHONDONTWRITEBYTECODE": "1", "PI_OFFLINE": "1"})
    sb = None if unsafe else sandbox_for(project, settings)
    if sb is not None:
        argv = sb.wrap(argv)
    elif not unsafe:
        raise HarnessError("no Pi sandbox available; run with --unsafe-no-sandbox in a VM or throwaway account")
    return argv, env, project, sb


def code_argv(project: Path, settings: cfg.Settings, target, variant: str = "high",
              *, unsafe: bool = False, extra: list[str] | None = None) -> tuple[list[str], dict, Path]:
    """(argv, env, cwd) for Pi's interactive TUI on a local profile. Its own config dir
    (`pi-code`) keeps the task worker's models/settings/prompt untouched."""
    exe = str(Path(require_pi()).resolve())
    if target.profile is None:
        raise HarnessError("the pi harness currently supports bonsai's local profiles only")
    ensure_pi_config(project, settings, target, worker_prompt=False, kind="code")
    argv = [exe, "--offline",
            "--agent-dir", str(agent_dir(project, "code")),
            "--session-dir", str(session_dir(project, "code")),
            "--model", target.model_ref,
            "--thinking", variant if variant in PI_THINKING else "high",
            *(extra or [])]
    # Your shell's tokens and keys stay out, as for tasks; the terminal settings the TUI needs go in.
    env = sandbox.check_env()
    env.update({k: v for k, v in os.environ.items() if k in TUI_ENV})
    tmp = tmp_dir(project, "code")
    cache = tmp / "cache"
    env.update({"BONSAI_PI_API_KEY": server.api_key(), "TMPDIR": str(tmp),
                "XDG_CACHE_HOME": str(cache), "NODE_COMPILE_CACHE": str(cache / "node"),
                "PYTHONDONTWRITEBYTECODE": "1", "PI_OFFLINE": "1"})
    sb = None if unsafe else sandbox_for(project, settings, kind="code")
    if sb is not None:
        argv = sb.wrap(argv)
    elif not unsafe:
        raise HarnessError("no Pi sandbox available; run with --unsafe-no-sandbox in a VM or throwaway account")
    return argv, env, project


def delete_session(project: Path, sid: str) -> bool:
    """Remove a session's JSONL files. True if at least one was removed. The id comes
    from logs the agent can write, so it must look like one (no globs, no `..`)."""
    if not sid or not SESSION_ID.fullmatch(sid) or ".." in sid:
        return False
    root = session_dir(project)
    found = False
    try:
        for p in root.rglob(f"*{sid}*.jsonl"):
            try:
                p.unlink()
                found = True
            except OSError:
                pass
    except OSError:
        pass
    return found


# --------------------------------------------------------------------------
# Pi JSON events -> the Kilo-shaped events the rest of bonsai reads

class PiAdapter:
    """Translate Pi's JSON and RPC modes into Kilo-like step_finish/tool_use/text events.

    RPC mode has no session header, so `session_id` (the id bonsai chose) stands in for
    it; a user message after the first is a steering message (type "steer")."""

    def __init__(self, clock=time.monotonic, session_id: str = ""):
        self._clock = clock
        self._assistant_start: float | None = None
        self._first_token: float | None = None
        self._tool_calls: dict[str, tuple[str, dict]] = {}
        self._session_id = session_id
        self._announced = False
        self._user_messages = 0

    def feed(self, ev: dict) -> list[dict]:
        kind = ev.get("type")
        if kind == "session":
            self._announced = True
            return [{"type": "session", "sessionID": ev.get("id"),
                     "timestamp": _iso_ms(ev.get("timestamp"))}]
        out = []
        if not self._announced and self._session_id:
            self._announced = True
            out.append({"type": "session", "sessionID": self._session_id,
                        "timestamp": int(time.time() * 1000)})
        return out + self._feed(kind, ev)

    def _feed(self, kind, ev: dict) -> list[dict]:
        if kind == "response":
            if ev.get("success") is False:
                return [_error(f"Pi refused `{ev.get('command')}`: {ev.get('error') or 'no reason given'}", None)]
            return []
        if kind == "message_start":
            msg = ev.get("message") or {}
            if msg.get("role") == "assistant":
                self._assistant_start = self._clock()
                self._first_token = None
            return []
        if kind == "message_update":
            # Pi's assistant message timestamp stays at the start, so measure
            # decode speed from the first streamed token to the message end.
            if self._first_token is None:
                delta = (ev.get("assistantMessageEvent") or {}).get("type") or ""
                if str(delta).endswith("_delta"):
                    self._first_token = self._clock()
            return []
        if kind == "message_end":
            msg = ev.get("message") or {}
            if msg.get("role") == "user":
                self._user_messages += 1
                if self._user_messages > 1:
                    text = "\n".join(str(b.get("text") or "") for b in msg.get("content") or []
                                     if isinstance(b, dict) and b.get("type") == "text")
                    return [{"type": "steer", "timestamp": _ms(msg.get("timestamp")),
                             "part": {"type": "steer", "text": text.strip()}}]
                return []
            if msg.get("role") != "assistant":
                return []
            return self._assistant(msg)
        if kind in ("tool_execution_start", "tool_execution_update"):
            # tool_execution_end has the result but not the arguments.
            call_id = str(ev.get("toolCallId") or "")
            if call_id and call_id not in self._tool_calls:
                args = ev.get("args") if isinstance(ev.get("args"), dict) else {}
                self._tool_calls[call_id] = (ev.get("toolName") or "?", args)
                # The runner times running tools (session.tool_limit): a command that never
                # ends sends nothing else, and Pi's bash has no timeout of its own.
                name = _tool_name(ev.get("toolName") or "?")
                return [{"type": "tool_start", "timestamp": int(time.time() * 1000),
                         "part": {"tool": name, "callID": call_id,
                                  "state": {"status": "running", "input": _tool_input(name, args)}}}]
            return []
        if kind == "tool_execution_end":
            return [self._tool(ev)]
        if kind == "compaction_end":
            if ev.get("result"):
                return [{"type": "text", "part": {"type": "compaction"},
                         "timestamp": _ms(ev.get("timestamp"))}]
            if ev.get("errorMessage"):
                return [_error(ev["errorMessage"], ev.get("timestamp"))]
            return []
        if kind == "auto_retry_end" and ev.get("success") is False:
            return [_error(ev.get("finalError") or "the request failed after retries", ev.get("timestamp"))]
        return []

    def _assistant(self, msg: dict) -> list[dict]:
        ts = _ms(msg.get("timestamp"))
        out = []
        for block in msg.get("content") or []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and block.get("text"):
                out.append({"type": "text", "part": {"type": "text", "text": block["text"]},
                            "timestamp": ts})
            elif block.get("type") == "thinking" and block.get("thinking"):
                out.append({"type": "reasoning", "part": {"type": "reasoning", "text": block["thinking"]},
                            "timestamp": ts})
        usage = msg.get("usage") or {}
        input_tokens = int(usage.get("input") or 0)
        output_tokens = int(usage.get("output") or 0)
        cache = int(usage.get("cacheRead") or 0) + int(usage.get("cacheWrite") or 0)
        total = int(usage.get("totalTokens") or (input_tokens + cache + output_tokens))
        generation = 0.0
        ended = self._clock()
        started = self._first_token if self._first_token is not None else self._assistant_start
        if started is not None and ended > started and output_tokens:
            generation = output_tokens / (ended - started)
        self._assistant_start = None
        self._first_token = None
        cost = (usage.get("cost") or {}).get("total") or 0
        out.append({"type": "step_finish", "timestamp": ts, "part": {
            "tokens": {"total": total, "input": input_tokens, "output": output_tokens,
                       "cache": {"read": int(usage.get("cacheRead") or 0),
                                 "write": int(usage.get("cacheWrite") or 0)}},
            "cost": cost, "metrics": {"generation": round(generation, 2)}}})
        reason = msg.get("stopReason")
        if reason in ("error", "aborted"):
            out.append(_error(msg.get("errorMessage") or reason, ts))
        return out

    def _tool(self, ev: dict) -> dict:
        call_id = str(ev.get("toolCallId") or "")
        started_name, started_args = self._tool_calls.pop(call_id, (None, {}))
        raw_name = ev.get("toolName") or started_name or "?"
        name = _tool_name(raw_name)
        args = ev.get("args") if isinstance(ev.get("args"), dict) else started_args
        result = ev.get("result") or {}
        content = result.get("content") if isinstance(result, dict) else None
        output = ""
        if isinstance(content, list):
            output = "\n".join(str(b.get("text") or "") for b in content if isinstance(b, dict))
        elif content:
            output = str(content)
        details = result.get("details") if isinstance(result, dict) else None
        structured = result.get("structuredContent") if isinstance(result, dict) else None
        meta = {}
        code = None
        if isinstance(structured, dict) and "exit_code" in structured:
            code = structured.get("exit_code")
        elif isinstance(details, dict) and "exitCode" in details:
            code = details.get("exitCode")
        try:
            if code is not None:
                meta["exit"] = int(code)
        except (TypeError, ValueError):
            pass
        if isinstance(details, dict):
            diff = details.get("diff") or details.get("patch")
            if diff:
                meta["diff"] = str(diff)
        try:
            if ev.get("durationMs") is not None:
                meta["duration_ms"] = max(0, int(ev["durationMs"]))
        except (TypeError, ValueError):
            pass
        state = {"status": "error" if ev.get("isError") else "completed",
                 "input": _tool_input(name, args),
                 "output": output,
                 "metadata": meta}
        if ev.get("isError"):
            first = next((l for l in output.splitlines() if l.strip()), "failed")
            state["error"] = first
        return {"type": "tool_use", "timestamp": _ms(ev.get("timestamp")),
                "part": {"tool": name, "callID": call_id, "state": state}}


def _tool_name(name: str) -> str:
    return {"find": "glob", "ls": "list"}.get(name, name)


def _tool_input(name: str, args: dict) -> dict:
    path = args.get("path") or args.get("file_path") or args.get("filePath")
    if name in ("read", "edit", "write") and path:
        out = dict(args)
        out["filePath"] = path
        return out
    if name == "glob":
        return {"pattern": args.get("pattern") or args.get("glob") or "",
                "path": path or args.get("path")}
    if name == "list":
        return {"path": path or "."}
    return args


def _error(message, timestamp=None) -> dict:
    return {"type": "error", "timestamp": _ms(timestamp) if timestamp else int(time.time() * 1000),
            "error": {"data": {"message": str(message)}}}


def _ms(value) -> int:
    if isinstance(value, (int, float)):
        return int(value)
    return int(time.time() * 1000)


def _iso_ms(value) -> int | None:
    if not value:
        return None
    try:
        return int(datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return None
