"""`bonsai task`: finish a big job one small task per fresh Kilo session.

Each iteration starts a new `kilo run` with the bonsai-task agent and names
exactly one task from .bonsai/state.json. The plan, journal and git diff carry
everything between sessions, so no session ever needs the whole history.
"""
from __future__ import annotations

import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import config as cfg
from . import events, gitsafe, kilo, server, ui
from .config import Profile, Settings
from .plan import MAX_PCT, Plan, PlanError, Task, ensure_dir, open_for_write, write_text_safe

MEMORY_SAMPLE_SECS = 15   # how often run_kilo reads memory (macOS: vm_stat + sysctl, a few ms)


def status_interval(settings: Settings | None = None) -> float:
    """Seconds between status lines in a session; 0 = off.
    BONSAI_HEARTBEAT_SECS overrides "status_minutes" in config.json (default 10 minutes)."""
    env = os.environ.get("BONSAI_HEARTBEAT_SECS", "")
    if env.strip().isdigit():
        return float(env)
    return float((settings.status_minutes if settings else 10) * 60)
TIME_LIMIT = "the time limit was reached"
CONTEXT_MARGIN = 2048   # end sessions this many tokens before Kilo would compact
CONTEXT_FULL_STOP = 3   # the same task filling the context this often in a row stops the run


# --------------------------------------------------------------------------
# Running one `kilo run`

@dataclass
class RunResult:
    rc: int
    stats: events.Stats
    seconds: float
    stderr_tail: list = field(default_factory=list)
    interrupted: bool = False
    ended_early: str = ""     # why the runner ended the session itself (not a failure)

    @property
    def timed_out(self) -> bool:
        return self.ended_early == TIME_LIMIT

    @property
    def failed(self) -> bool:
        if self.ended_early:
            return False
        return self.interrupted or self.rc != 0 or (bool(self.stats.errors) and self.stats.steps == 0)


def _terminate(proc: subprocess.Popen) -> None:
    for sig, wait in ((signal.SIGTERM, 5), (signal.SIGKILL, 2)):
        if proc.poll() is not None:
            return
        try:
            os.killpg(proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            return
        try:
            proc.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            pass


def run_kilo(argv: list[str], log_path: Path, *, env: dict | None = None, root: str = "",
             context_limit: int = 0, verbose: bool = False, label: str = "working",
             should_end=None, abort=None, deadline: float | None = None,
             log_root: Path | None = None, status_every: float | None = None) -> RunResult:
    """Run kilo with --format json, tee raw events to `log_path`, render a live view.

    `should_end(event)` may return a reason to end the session early (the
    process is terminated and the run is not counted as failed). `abort(session_id)`
    is called first when the session runs inside a daemon, so it stops there too.
    `deadline` (a time.monotonic() value) ends the session the same way.
    `log_root`: a folder the agent can write to that contains the log; the logs are
    then opened without following links planted below it (see plan.open_for_write).
    `status_every`: seconds between status lines (speed, context, memory) that stay in
    the output, in a terminal too; default status_interval(), 0 = none.
    Memory is sampled every MEMORY_SAMPLE_SECS for the session's peaks (macOS).
    """
    if status_every is None:
        status_every = status_interval()
    if log_root is None:
        log_root = log_path.parent
        log_root.mkdir(parents=True, exist_ok=True)
    ensure_dir(log_root, log_path.parent)
    err_path = log_path.with_suffix(".stderr.log")
    stats = events.Stats()
    lines: "queue.Queue[str | None]" = queue.Queue()
    start = time.monotonic()
    trusted = log_root
    with open_for_write(log_path, trusted) as log, open_for_write(err_path, trusted) as err:
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=err, stdin=subprocess.DEVNULL,
                                text=True, encoding="utf-8", errors="replace", bufsize=1, env=env,
                                start_new_session=True)

        def reader():
            assert proc.stdout is not None
            for line in proc.stdout:
                log.write(line)
                log.flush()
                lines.put(line)
            lines.put(None)

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        spinner = ui.Spinner(label).begin()
        last_beat = last_mem = time.monotonic()
        mem = server.memory()
        baseline_swap = mem.swap_used if mem else 0
        if mem:
            stats.add_memory(mem.wired, mem.free, mem.swap_used, mem.pressure, baseline_swap)
        interrupted = False
        ended = ""
        try:
            while True:
                try:
                    line = lines.get(timeout=0.2)
                except queue.Empty:
                    line = ""
                if line is None:
                    break
                if line:
                    ev = events.parse(line)
                    if ev is None:
                        if verbose and line.strip():
                            ui.say("    " + ui.faint(line.rstrip()))
                        continue
                    stats.add(ev, after_end=bool(ended))
                    if ev.get("type") == "step_finish" and not stats.first_step_s:
                        stats.first_step_s = time.monotonic() - start
                    if ended and events.is_abort(ev):
                        continue   # our own abort, already announced ("ending the session: …")
                    for out in events.render(ev, root, verbose):
                        ui.say(out)
                    if should_end and not ended:
                        ended = should_end(ev) or ""
                        if ended:
                            ui.say(f"    {ui.warn_text('↳')} {ui.muted('ending the session: ' + ended)}")
                            if abort and stats.session_id:
                                abort(stats.session_id)
                            _terminate(proc)
                if deadline is not None and not ended and time.monotonic() >= deadline:
                    ended = TIME_LIMIT
                    ui.say(f"    {ui.warn_text('↳')} {ui.muted('ending the session: ' + ended)}")
                    if abort and stats.session_id:
                        abort(stats.session_id)
                    _terminate(proc)
                spinner.update(detail=events.live_detail(stats, context_limit))
                now = time.monotonic()
                if mem is not None and now - last_mem >= MEMORY_SAMPLE_SECS:
                    last_mem = now
                    mem = server.memory() or mem
                    stats.add_memory(mem.wired, mem.free, mem.swap_used, mem.pressure, baseline_swap)
                if status_every and now - last_beat >= status_every:
                    last_beat = now
                    ui.say(status_line(spinner.elapsed, stats, context_limit, mem, baseline_swap))
        except KeyboardInterrupt:
            interrupted = True
            # A second Ctrl-C must not cut the cleanup short: that would leave
            # kilo (in its own process group) running the agent unattended.
            previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
            try:
                spinner.update(text="stopping kilo (a few seconds)…")
                if abort and stats.session_id:
                    abort(stats.session_id)
                _terminate(proc)
            finally:
                signal.signal(signal.SIGINT, previous)
        finally:
            spinner.stop()
            if proc.poll() is None:  # never leave kilo behind, whatever happened above
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
        rc = proc.wait()
        t.join(timeout=2)
        if proc.stdout and not t.is_alive():
            proc.stdout.close()
    try:
        tail = [l for l in err_path.read_text(errors="replace").splitlines() if l.strip()][-3:]
    except OSError:
        tail = []
    if err_path.exists() and err_path.stat().st_size == 0:
        err_path.unlink()
    return RunResult(rc=rc, stats=stats, seconds=time.monotonic() - start, stderr_tail=tail,
                     interrupted=interrupted, ended_early=ended)


# --------------------------------------------------------------------------
# Server / environment checks shared by task, code, eval

def ensure_server(settings: Settings, profile: Profile, load: bool = True) -> None:
    """Make sure llama-swap answers and (optionally) the profile is loaded."""
    server.trim_log(server.log_file())
    gone = server.missing_files() if server.is_up(settings) and server.current_mode() else []
    if gone:
        _restart_for(settings, f"it refers to files that are gone (bonsai or llama.cpp reinstalled?): "
                               f"{ui.home_path(gone[0])}", "with the current files")
    if not server.is_up(settings):
        with ui.Spinner("starting the model server") as sp:
            try:
                server.start_detached(settings)
            except server.ServerError as exc:
                sp.failed(str(exc))
                raise SystemExit(1)
            sp.update(text=f"model server on {settings.base_url}")
    served = server.served_models(settings)
    if served and profile.model_id not in served:
        _serve_new_profile(settings, profile)
    if not load:
        return
    if any(r.get("model") == profile.model_id and r.get("state") == "ready"
           for r in server.running_models(settings)):
        return
    with ui.Spinner(f"loading {profile.model_id}") as sp:
        sp.update(detail="cold start can take ~40 s; swapping profiles ~6 s")
        try:
            server.load_model(settings, profile.model_id)
        except server.ServerError as exc:
            sp.failed(str(exc))
            explain_server_failure()
            raise SystemExit(1)
        sp.update(text=f"{profile.model_id} loaded", detail="")


SERVER_GONE = "upstream command exited prematurely"   # llama-swap: the model process ended while answering


def explain_server_failure() -> None:
    """The model process ended or wouldn't start: show why, as far as bonsai can tell."""
    others = [r for r in running_tasks() if r.get("local", True)]
    if others:
        o = others[0]
        ui.warn(f"another run uses the model server: {ui.home_path(o['project'])} "
                f"({o.get('profile') or 'local'}, pid {o['pid']}); a different profile there unloads this one")
    procs = server.model_processes()
    if procs:
        ui.hint("model processes running: " + ", ".join(f"{name} (pid {pid}, {gb:.1f} GB)" for pid, gb, name in procs))
        ui.hint("one left over from an earlier server holds memory (and maybe its port): bonsai stop ends it")
    tail = server.log_tail(10)
    if tail:
        ui.hint(f"the server log ends with ({ui.home_path(server.log_file())}):")
        for line in tail:
            ui.hint("  " + ui.shorten(line, ui.width() - 10))
    else:
        ui.hint(f"server log: {ui.home_path(server.log_file())}")
    users = server.memory_hogs(4)
    if users:
        ui.hint("most memory now: " + ", ".join(f"{name} {gb:.1f} GB" for name, gb in users))
    ui.hint("free memory (close browsers), or try a smaller profile: --profile lite")


def _restart_for(settings: Settings, problem: str, result: str) -> None:
    """Restart the model server because of `problem`, unless a run depends on it or bonsai
    didn't start it in its default mode."""
    mode = server.current_mode()
    other = next((Path(r["project"]) for r in running_tasks() if r.get("local", True)), None)
    why = ("it was not started by `bonsai start`" if mode is None else
           f"it is pinned to `{mode}` (bonsai start --only {mode})" if mode != "all" else
           f"another task run uses it ({ui.home_path(other)})" if other else "")
    if why:
        ui.fail(f"the model server needs a restart: {problem}; but {why}")
        ui.hint("restart it when that's done: bonsai start --restart")
        raise SystemExit(1)
    with ui.Spinner(f"restarting the model server: {problem}") as sp:
        try:
            server.stop(settings)
            server.start_detached(settings)
        except server.ServerError as exc:
            sp.failed(str(exc))
            raise SystemExit(1)
        sp.update(text=f"model server restarted {result} ({problem})")


def _serve_new_profile(settings: Settings, profile: Profile) -> None:
    """The running llama-swap was started before `profile` existed (a new entry in
    config.json, or a profile a suite defines). Restart it if nothing else depends on it."""
    mode = server.current_mode()
    other = next((Path(r["project"]) for r in running_tasks() if r.get("local", True)), None)
    why = ""
    if mode is None:
        why = "it was not started by `bonsai start`"
    elif mode != "all":
        why = f"it is pinned to `{mode}` (bonsai start --only {mode})"
    elif other:
        why = f"another task run uses it ({ui.home_path(other)})"
    if why:
        ui.fail(f"the model server doesn't serve profile `{profile.name}` yet, and {why}")
        ui.hint("restart it when that's done: bonsai start --restart")
        raise SystemExit(1)
    with ui.Spinner(f"restarting the model server to add profile {profile.name}") as sp:
        try:
            server.stop(settings)
            server.start_detached(settings)
        except server.ServerError as exc:
            sp.failed(str(exc))
            raise SystemExit(1)
        sp.update(text=f"model server restarted with profile {profile.name}")


@dataclass
class Target:
    """What a run talks to: a local bonsai profile, or any other model configured in Kilo."""
    kilo_model: str
    name: str                     # recorded in logs: profile name or provider/model
    label: str                    # shown in the banner
    context: int = 0              # 0 = unknown (other models)
    profile: Profile | None = None

    @classmethod
    def local(cls, p: Profile) -> "Target":
        return cls(p.kilo_model, p.name, f"{p.model_id} ({p.label})", p.context, p)

    @classmethod
    def other(cls, model: str) -> "Target":
        return cls(model, model, f"{model} (via Kilo; not a local model)")


def resolve_target(settings: Settings, k: Path, profile: str = "", model: str = "",
                   default_profile: str = "", announce: bool = True) -> Target:
    """--model wins (validated against `kilo models`), else a local profile."""
    if model and profile:
        ui.fail("use either --profile (local model) or --model (any Kilo model), not both")
        raise SystemExit(2)
    if not model:
        return Target.local(settings.profile(profile or default_profile or settings.task_profile))
    if settings.profile_for_model(model):
        return Target.local(settings.profile_for_model(model))
    known = kilo.list_models(k)
    if known and model not in known:
        ui.fail(f"Kilo has no model '{model}'")
        close = [m for m in sorted(known) if model.split("/")[-1] in m][:5]
        if close:
            ui.hint("did you mean: " + ", ".join(close))
        ui.hint("list them with: kilo models")
        raise SystemExit(1)
    if announce:
        ui.info(f"using {model}: prompts, code and command output go to that model's provider, "
                "and the run may cost money")
    return Target.other(model)


def ensure_target(settings: Settings, target: Target) -> None:
    if target.profile is not None:
        sync_kilo_profiles(settings)
        ensure_server(settings, target.profile)


def sync_kilo_profiles(settings: Settings) -> None:
    """Profiles added or changed in config.json reach Kilo without rerunning setup."""
    try:
        _, changed = kilo.write_provider(settings)
    except kilo.KiloError as exc:
        ui.warn(str(exc))
        return
    if changed:
        ui.ok("updated Kilo's bonsai models from your profiles")
        k = cfg.find_kilo()
        if k:
            restart_daemon_when_free(k, "so it sees them")


def require_kilo_setup() -> Path:
    try:
        k = kilo.require_kilo()
    except kilo.KiloError as exc:
        ui.fail(str(exc))
        raise SystemExit(1)
    if not kilo.provider_installed() or not kilo.agent_installed():
        ui.fail("Kilo is not configured for Bonsai yet")
        ui.hint("run: bonsai setup")
        raise SystemExit(1)
    return k


def require_sandbox(k: Path, project: Path, unsafe: bool = False, quiet: bool = False) -> bool:
    """Auto-approved runs need Kilo's sandbox (no writes outside the project, no network).

    Returns True if it is safe to continue. With `unsafe`, problems are only warned about.
    """
    sb = kilo.sandbox_config(k, project)
    problems = []
    if sb is None:
        problems.append("could not read Kilo's configuration (`kilo debug config`)")
    elif sb.get("enabled") is not True:
        problems.append("Kilo's sandbox is off")
    elif sb.get("network", "deny") != "deny":
        problems.append("Kilo's sandbox allows network access (sandbox.network is not \"deny\")")
    if not problems:
        if quiet:
            return True
        extra = sb.get("writable_paths") or []
        ui.ok("Kilo sandbox on: no network, writes only inside the project"
              + (f" and {', '.join(map(str, extra))}" if extra else ""))
        if kilo.remote_enabled(k, project):
            ui.info("Kilo remote mode is on: these sessions are relayed to the Kilo app, and anyone "
                    "signed in to your Kilo account can message this agent")
        return True
    if unsafe:
        for p in problems:
            ui.warn(f"{p}; running anyway (--unsafe-no-sandbox)")
        return True
    for p in problems:
        ui.fail(p)
    ui.hint("bonsai task approves every action of the agent automatically. Without the sandbox that")
    ui.hint("means full access to your files and the internet, steered by whatever text the model reads.")
    ui.hint("turn it on:  bonsai setup   (or \"sandbox\": {\"enabled\": true} in your Kilo config)")
    ui.hint("--unsafe-no-sandbox skips this check; only use it in a VM or a throwaway user account")
    return False


def keep_awake() -> subprocess.Popen | None:
    """Prevent idle sleep while this process runs (macOS)."""
    if not cfg.is_mac():
        return None
    try:
        return subprocess.Popen(["caffeinate", "-i", "-m", "-w", str(os.getpid())],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None


# --------------------------------------------------------------------------
# Active run registry: lets `bonsai watch` / `status` find the run from anywhere

def active_file() -> Path:
    return cfg.state_dir() / "active-task.json"


# What a session reports when the Kilo daemon it runs in went away (restarted or stopped)
DAEMON_LOST = ("ECONNRESET", "ECONNREFUSED", "socket connection was closed", "Session not found",
               "fetch failed", "Unable to connect")
DAEMON_RETRIES = 2   # sessions repeated in a row after losing the daemon, before it counts as failing


def lost_daemon(stats, result) -> bool:
    """Did the session fail because its daemon went away, not because of the agent or model?"""
    text = " ".join(map(str, [*stats.errors, *(result.stderr_tail or [])]))
    return any(marker in text for marker in DAEMON_LOST)


def runners_dir() -> Path:
    """One file per `bonsai task` loop running on this machine (several can: a local and a cloud suite)."""
    return cfg.state_dir() / "runners"


def register_runner(project: Path, local: bool, daemon: bool = False, profile: str = "",
                    kind: str = "task") -> dict:
    """Note this process as running sessions (kind "task": a `bonsai task` loop holding the
    plan lock; "single": a single-session eval run, which has no plan)."""
    info = {"project": str(project), "pid": os.getpid(), "local": local, "daemon": daemon, "profile": profile,
            "kind": kind, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    runners_dir().mkdir(parents=True, exist_ok=True)
    (runners_dir() / f"{os.getpid()}.json").write_text(json.dumps(info) + "\n")
    return info


def unregister_runner() -> None:
    try:
        (runners_dir() / f"{os.getpid()}.json").unlink()
    except OSError:
        pass


def register_active(plan: Plan, local: bool = True, daemon: bool = False, profile: str = "") -> None:
    info = register_runner(plan.project, local, daemon, profile)
    path = active_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(info) + "\n")


def unregister_active() -> None:
    try:
        if json.loads(active_file().read_text()).get("pid") == os.getpid():
            active_file().unlink()
    except (OSError, ValueError):
        pass
    unregister_runner()


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def running_tasks() -> list[dict]:
    """The `bonsai task` loops running now, other than this process (stale entries are dropped)."""
    found = []
    for path in sorted(runners_dir().glob("*.json")) if runners_dir().is_dir() else []:
        try:
            info = json.loads(path.read_text())
            pid = int(info["pid"])
            project = Path(info["project"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if pid == os.getpid():
            continue
        if Plan(project).lock_owner() == pid if info.get("kind", "task") == "task" else _alive(pid):
            found.append(info)
        else:
            try:
                path.unlink()
            except OSError:
                pass
    return found


def local_model_free(target: Target, exclusive: bool) -> bool:
    """Can this run use the local model server? Two runs that need different profiles load
    them in turn, and each load ends the other's request ("upstream command exited
    prematurely"). With `exclusive` (eval runs: they measure the model alone) any other
    local run is in the way."""
    if target.profile is None:
        return True
    others = [r for r in running_tasks() if r.get("local", True)]
    if not others:
        return True
    other = others[0]
    theirs = other.get("profile") or ""
    if not exclusive and theirs == target.profile.name:
        ui.warn(f"another run uses the same model ({ui.home_path(other['project'])}); both run, each slower")
        return True
    ui.fail(f"another run uses the local model: {ui.home_path(other['project'])} "
            f"({theirs or 'a local profile'}, pid {other['pid']})")
    if theirs and theirs != target.profile.name:
        ui.hint(f"with {target.profile.name} as well, the server would load the two models in turn and each load "
                "would cut off the other run's session")
    else:
        ui.hint("an eval run measures the model alone; sharing it would skew time and speed")
    ui.hint(f"wait for it to end, or stop it (Ctrl-C in its terminal, or: kill {other['pid']})")
    return False


def restart_daemon_when_free(k: Path, why: str) -> bool:
    """Restart Kilo's daemon so it reads the new config, unless a running task's sessions live
    in it: restarting kills them. Returns True if it was restarted."""
    users = [r for r in running_tasks() if r.get("daemon", True)]
    if users:
        where = ", ".join(ui.home_path(r["project"]) for r in users[:2]) + (" …" if len(users) > 2 else "")
        ui.warn(f"not restarting the Kilo daemon {why}: a running bonsai task uses it ({where})")
        ui.hint("its sessions would end; once the run is over: kilo daemon restart")
        ui.hint("until then, new runs use standalone sessions with the new config")
        return False
    if kilo.restart_daemon_if_running(k):
        ui.ok(f"restarted the Kilo daemon {why}")
        return True
    return False


def active_project(local_only: bool = False) -> Path | None:
    """Project of the task run in progress anywhere on this machine, if any
    (with local_only: only one that uses the local model server)."""
    try:
        info = json.loads(active_file().read_text())
        project = Path(info["project"])
        pid = int(info["pid"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if local_only and info.get("local") is False:
        return None
    return project if Plan(project).lock_owner() == pid else None


def resolve_task_dir(directory: str | None) -> Path:
    """--dir if given; else this directory if a run is active here; else the active run; else here."""
    if directory:
        return Path(directory).expanduser()
    here = Path.cwd()
    if Plan(here).exists() and Plan(here).lock_owner():
        return here
    return active_project() or here


# --------------------------------------------------------------------------
# The loop

@dataclass
class TaskOptions:
    directory: Path
    goal: str = ""
    restart: bool = False
    profile: str = ""
    model: str = ""         # any Kilo model instead of a local profile
    variant: str = "high"
    max_iter: int = 30
    max_minutes: float = cfg.TASK_MAX_MINUTES
    commit: bool = False
    verbose: bool = False
    keep_failed: bool = False
    use_daemon: bool = True
    unsafe_no_sandbox: bool = False
    quiet_preflight: bool = False   # the caller (bonsai eval) already showed these checks
    label: str = ""                 # names the sessions in Kilo (default: the project folder's name)


def session_message(task: Task, context_full: bool = False) -> str:
    if task.id == "T0":
        return ("Continue the plan in .bonsai/. This session's task: T0 — break the goal into small "
                "tasks (typically 8-20, each one function, one test group or one fix, with its own "
                "verify command). Plan only; do not edit source files. Read state.json and PLAN.md, "
                "write the tasks to both, mark T0 done with `bonsai checkpoint --task T0 --status done`, "
                "then stop.")
    return (f"Continue the plan in .bonsai/. This session's task: {task.id} — {task.title}. "
            "Read state.json, PLAN.md and the last 20 lines of JOURNAL.jsonl, then do only "
            f"{task.id}. Checkpoint with `bonsai checkpoint` as you go; mark it done only after its "
            "verify command passes, then stop."
            + (f" The previous session on {task.id} filled its context and was ended. Its file edits "
               "are kept: continue from the newest checkpoint, look at the current code with grep and "
               "small reads (or `git diff`), checkpoint after every step, and split the task if it "
               "still does not fit." if context_full else ""))


class OneTaskGuard:
    """Ends a session that keeps working after its task is finished.

    After the session's task is marked done or blocked, the agent gets
    `grace_steps` more steps for its summary. A checkpoint for a different task
    means it started the next one: the session is ended right away.
    """

    def __init__(self, plan: Plan, task_id: str, grace_steps: int = 2):
        self.plan, self.task_id, self.grace = plan, task_id, grace_steps
        self.finished_at: int | None = None
        self.steps = 0

    def _task_status(self) -> str:
        try:
            state = self.plan.load()
        except PlanError:
            return ""
        t = next((t for t in Plan.tasks(state) if t.id == self.task_id), None)
        return t.status if t else "split"

    def __call__(self, ev: dict) -> str:
        kind = ev.get("type")
        if kind == "tool_use":
            cmd = str(((ev.get("part") or {}).get("state") or {}).get("input", {}).get("command") or "")
            m = re.search(r"bonsai\s+checkpoint\b.*--task[ =]+(\S+)", cmd)
            other = m.group(1).strip("'\"") if m else ""
            if other and other != self.task_id and (
                    self.finished_at is not None or self._task_status() in ("done", "blocked")):
                return f"{self.task_id} is finished and the agent started {other}"
            return ""
        if kind != "step_finish":
            return ""
        self.steps += 1
        if self.finished_at is None:
            if self._task_status() in ("done", "blocked"):
                self.finished_at = self.steps
            return ""
        if self.steps - self.finished_at >= self.grace:
            return f"{self.task_id} is finished; the next task gets a fresh session"
        return ""


class ContextGuard:
    """Ends a session when its context is nearly full, instead of letting Kilo compact it.

    A compaction summary written by the local model is lossy and slow; the
    checkpoint in .bonsai/ is exact. So `bonsai task` never compacts: the
    session ends a little before Kilo's own threshold (context minus the output
    reserve), and the next session resumes the task from its newest checkpoint.
    A compaction that happens anyway (unknown window, one huge tool result) ends
    the session too.
    """

    def __init__(self, limit: int = 0):
        self.limit = limit      # tokens; 0 = window unknown, only compactions end the session
        self.fired = False

    @classmethod
    def for_profile(cls, profile: Profile | None) -> "ContextGuard":
        if profile is None:
            return cls(0)
        return cls(profile.context - profile.output - CONTEXT_MARGIN)

    def __call__(self, ev: dict) -> str:
        reason = ""
        if ev.get("type") == "step_finish" and self.limit:
            total = int(((ev.get("part") or {}).get("tokens") or {}).get("total") or 0)
            if total >= self.limit:
                reason = f"the context is nearly full ({ui.tokens(total)})"
        elif ev.get("type") == "text" and events.is_compaction(ev):
            reason = "Kilo compacted the context"
        if reason:
            self.fired = True
            return reason + "; the next session resumes from the checkpoint"
        return ""


def first_of(*guards):
    """Combine `should_end` callbacks: the first one that answers wins."""
    def check(ev: dict) -> str:
        for g in guards:
            why = g(ev)
            if why:
                return why
        return ""
    return check


def next_iteration_number(plan: Plan) -> int:
    nums = []
    for p in plan.logs.glob("iter-*.jsonl"):
        try:
            nums.append(int(p.stem.split("-")[1]))
        except (IndexError, ValueError):
            pass
    return max(nums, default=0) + 1


def preflight_notes(task: Task, plan: Plan, target: Target) -> list[str]:
    notes = []
    if task.id == "T0":
        return notes
    if task.effort in ("medium", "large"):
        notes.append(f"{task.id} is marked {task.effort}; the agent will split it first")
    if task.estimate_pct is not None and task.estimate_pct > MAX_PCT:
        notes.append(f"{task.id} is estimated at {task.estimate_pct}% of the window (ceiling {MAX_PCT}%)")
    size = 0
    for name in task.read_files:
        p = Path(name) if os.path.isabs(name) else plan.project / name
        try:
            size += p.stat().st_size
        except OSError:
            pass
    if size:
        tok = size // 3
        if target.profile is None:
            return notes  # window unknown for other models
        pct = tok * 100 // max(1, target.profile.conversation_budget)
        if pct >= MAX_PCT:
            notes.append(f"{task.id}'s read_files are ≈{ui.tokens(tok)} tokens ({pct}% of the window); "
                         "only line ranges should be read")
    return notes


def plan_quality_notes(state: dict) -> list[str]:
    """After T0: warn when the plan looks too coarse for a local model."""
    tasks = [t for t in Plan.tasks(state) if t.id != "T0"]
    notes = []
    if 0 < len(tasks) < 6:
        notes.append(f"T0 produced only {len(tasks)} task{'s' if len(tasks) != 1 else ''}; "
                     "big tasks tend to overflow the context. "
                     "If the goal is more than a small change, consider `bonsai task --restart` "
                     "with a more detailed goal.")
    big = [t.id for t in tasks if t.effort in ("medium", "large")
           or (t.estimate_pct or 0) > MAX_PCT]
    if big:
        notes.append(f"tasks marked big: {', '.join(big[:8])}; the agent will split them when it gets there")
    return notes


def _gb(n: int) -> str:
    return f"{n / 2**30:.1f} GB"


def memory_bits(stats: events.Stats) -> list[str]:
    """'wired peak 12.9 GB', 'available ≥ 1.1 GB', 'swap +0.4 GB', 'pressure warn' (macOS only)."""
    if not stats.peak_wired:
        return []
    bits = [f"wired peak {_gb(stats.peak_wired)}", f"available ≥ {_gb(stats.min_available)}"]
    if stats.swap_growth > 64 * 2**20:
        bits.append(ui.warn_text(f"swap +{_gb(stats.swap_growth)}"))
    if stats.pressure and stats.pressure != "normal":
        bits.append(ui.warn_text(f"pressure {stats.pressure}"))
    return bits


def status_line(elapsed: float, stats: events.Stats, window: int, mem, baseline_swap: int = 0) -> str:
    """The periodic line during a session: time, progress, context, speed and memory now."""
    bits = [f"step {stats.steps}"]
    if stats.context:
        ctx = f"ctx {ui.tokens(stats.context)}"
        if window:
            ctx += f"/{ui.ctx(window)} ({stats.context * 100 // window}%)"
        if stats.peak_context > stats.context + 1024:
            ctx += f", peak {ui.tokens(stats.peak_context)}"
        bits.append(ctx)
    if stats.tok_per_s:
        bits.append(f"{stats.tok_per_s:.1f} t/s (avg {stats.avg_tok_per_s:.1f})")
    if mem is not None:
        bits.append(f"{_gb(mem.wired)} wired, {_gb(mem.free)} available")
        if mem.swap_used - baseline_swap > 64 * 2**20:
            bits.append(ui.warn_text(f"swap +{_gb(mem.swap_used - baseline_swap)}"))
        if mem.pressure and mem.pressure != "normal":
            bits.append(ui.warn_text(f"pressure {mem.pressure}"))
    if stats.compactions:
        bits.append(ui.warn_text(f"compacted ×{stats.compactions}"))
    return f"    {ui.faint('⏱ ' + ui.duration(elapsed))}  " + ui.muted(f" {ui.DOT} ").join(
        ui.muted(b) if "\x1b" not in b else b for b in bits)


def session_details(stats: events.Stats, window: int) -> list[tuple[str, str]]:
    """The lines under a finished session's outcome: work, tokens, speed, memory."""
    work = [f"{stats.steps} step" + ("" if stats.steps == 1 else "s"),
            f"{stats.tools} tool call" + ("" if stats.tools == 1 else "s")
            + (f", {stats.tool_errors} failed" if stats.tool_errors else "")]
    if stats.first_step_s:
        work.append(f"start-up {ui.duration(stats.first_step_s)}")
    rows = [("work", " · ".join(work))]
    tok = []
    if stats.peak_context:
        tok.append(f"context peak {ui.tokens(stats.peak_context)}"
                   + (f" of {ui.ctx(window)} ({stats.peak_context * 100 // window}%)" if window else ""))
    if stats.input_tokens or stats.cache_read_tokens or stats.output_tokens:
        total_in = stats.input_tokens + stats.cache_read_tokens
        tok.append(f"{ui.tokens(total_in)} in" + (f" ({ui.tokens(stats.cache_read_tokens)} from cache)"
                                                  if stats.cache_read_tokens else ""))
        tok.append(f"{ui.tokens(stats.output_tokens)} out")
    if stats.compactions:
        tok.append(ui.warn_text(f"compacted ×{stats.compactions}"))
    if tok:
        rows.append(("tokens", " · ".join(tok)))
    if stats.avg_tok_per_s:
        rows.append(("speed", f"{stats.avg_tok_per_s:.1f} t/s average · {stats.tok_per_s:.1f} at the end"))
    mem = memory_bits(stats)
    if mem:
        rows.append(("memory", " · ".join(mem)))
    return [(k, ui.muted(v) if "\x1b" not in v else v) for k, v in rows]


def session_summary(seconds: float, compactions: int = 0, context_full: bool = False) -> str:
    """What goes on the outcome line itself: the time, and anything unusual."""
    bits = [ui.duration(seconds)]
    if compactions:
        bits.append(ui.warn_text(f"compacted ×{compactions}"))
    if context_full:
        bits.append(ui.warn_text("context full"))
    return ui.muted(f" {ui.DOT} ").join(bits)


def outcome_line(task_id: str, status: str, summary: str, next_id: str | None, done: int, total: int) -> str:
    if status == "split":
        outcome = ui.leaf(f"{task_id} split")
    elif status == "done":
        outcome = ui.leaf(f"{ui.OK} {task_id} done")
    elif status == "blocked":
        outcome = ui.warn_text(f"{ui.WARN} {task_id} blocked")
    else:
        outcome = ui.style(f"… {task_id} continues", "trunk")
    following = f"next {next_id}" if next_id else "no tasks left"
    return f"  {outcome}  {summary} {ui.muted(f'· {following} · {done}/{total} done')}"


def task_header(task: Task, n: int) -> str:
    meta = []
    if task.effort:
        meta.append(task.effort)
    if task.estimate_pct is not None:
        meta.append(f"~{task.estimate_pct}%")
    left = f"{ui.style(f'#{n:02d}', 'trunk')}  {ui.style(task.id, 'leaf', 'bold')}  {ui.shorten(task.title, 70)}"
    return ui.rule(left, ui.muted(f' {ui.DOT} '.join(meta)) if meta else "")


def print_banner(plan: Plan, state: dict, target: Target, daemon: kilo.Daemon | None, opts: TaskOptions) -> None:
    done, total = Plan.counts(state)
    goal = ui.shorten(state.get("goal", ""), ui.width() - ui.TREE_WIDTH - 16)
    status = ui.muted(f"· status {state.get('status')}")
    lines = [
        f"{ui.style('bonsai task', 'leaf', 'bold')}  {ui.muted(ui.home_path(plan.project))}",
        "",
        f"{ui.muted('goal    ')}{goal}",
        f"{ui.muted('model   ')}{target.label}",
        f"{ui.muted('plan    ')}{ui.num(done)}/{ui.num(total)} tasks done {status}",
        f"{ui.muted('limit   ')}{ui.time_limit(opts.max_minutes)}"
        + ui.muted(f"   (--max-minutes; {opts.max_iter} sessions max)"),
        f"{ui.muted('logs    ')}{ui.home_path(plan.logs)}",
        f"{ui.muted('watch   ')}bonsai watch" + (" [--tui]" if daemon else "")
        + ui.muted("   (from any other terminal)"),
    ]
    ui.logo(lines)


def record_iteration(plan: Plan, record: dict) -> None:
    ensure_dir(plan.project, plan.logs)
    with open_for_write(plan.logs / "iterations.jsonl", plan.project, append=True) as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def folder_identity(path: Path) -> tuple[int, int] | None:
    try:
        st = os.stat(path)
        return st.st_dev, st.st_ino
    except OSError:
        return None


def folder_moved(path: Path, identity: tuple[int, int] | None) -> bool:
    """True if `path` no longer is the folder we started in (moved, deleted or replaced)."""
    return identity is not None and folder_identity(path) != identity


def git_commit(project: Path, message: str) -> str:
    """Commit everything. Returns '' (nothing to do), 'ok', or an error message.

    Hooks don't run on these commits: the agent can write `.git/hooks` (see gitsafe)."""
    def git(*args):
        return gitsafe.run(project, *args)
    try:
        if git("rev-parse", "--git-dir").returncode != 0:
            return "not a git repository"
        if not git("status", "--porcelain").stdout.strip():
            return ""
        git("add", "-A")
        res = git("commit", "-q", "-m", message)
        if res.returncode != 0:
            return (res.stderr.strip().splitlines() or ["git commit failed"])[-1]
        return "ok"
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)


def _git_trust_file() -> Path:
    return cfg.state_dir() / "git-trust.json"


def trusted_git_config(project: Path) -> dict | None:
    """The program-running git settings this project had when bonsai last accepted them,
    kept outside the project (the agent can't edit it). None the first time."""
    try:
        data = json.loads(_git_trust_file().read_text())
        known = data.get(str(project))
        return known if isinstance(known, dict) else None
    except (OSError, ValueError, AttributeError):
        return None


def trust_git_config(project: Path, config: dict) -> None:
    path = _git_trust_file()
    try:
        data = json.loads(path.read_text())
        data = data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        data = {}
    data[str(project)] = config
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def check_git_config(project: Path) -> dict | None:
    """The project's program-running git settings, if it is fine to run git with them; None to stop.

    The first run in a project accepts what is there (the user's own setup). Later runs ask
    about anything new: it may have been planted by an earlier session (one that was
    stopped for exactly this reason, then resumed)."""
    current = gitsafe.snapshot(project)
    known = trusted_git_config(project)
    new = gitsafe.new_risky(known or {}, current) if known is not None else []
    if new:
        ui.warn("git settings that make git run programs appeared in this project since bonsai last ran here:")
        for key in new:
            ui.hint(f"{key} = {ui.shorten(current[key].encode('unicode_escape').decode(), 80)}")
        ui.hint("an agent session may have written them; bonsai runs git here outside the sandbox")
        if not ui.confirm("Trust them and continue?", default=False):
            ui.hint("remove them with `git config --unset <key>` (or edit .git/config), then resume")
            return None
    if known != current:
        trust_git_config(project, current)
    return current


def run_task(opts: TaskOptions, settings: Settings) -> int:
    plan = Plan(opts.directory)
    project = opts.label or plan.project.name

    # 1. Plan bookkeeping (cheap checks first, before touching the server).
    if opts.goal:
        if plan.exists() and not opts.restart:
            try:
                state = plan.normalize()
            except PlanError as exc:
                ui.fail(str(exc))
                return 1
            done, total = Plan.counts(state)
            ui.fail(f"this directory already has a plan ({state.get('status')}, {done}/{total} tasks done)")
            ui.hint("resume it:        bonsai task")
            ui.hint('or start over:    bonsai task --restart "new goal"')
            return 1
    elif opts.restart:
        ui.fail("--restart needs a goal: bonsai task --restart \"…\"")
        return 2
    elif not plan.exists():
        ui.fail("no plan in this directory")
        ui.hint('start one:  bonsai task "describe the goal and how to check it is done"')
        return 1

    owner = plan.lock_owner() if plan.dir.exists() else None
    if owner and owner != os.getpid():
        ui.fail(f"a task runner is already working here (pid {owner})")
        ui.hint("follow it with: bonsai watch")
        return 1

    k = require_kilo_setup()
    target = resolve_target(settings, k, opts.profile, opts.model, announce=not opts.quiet_preflight)
    profile = target.profile

    # Runs on other models don't touch the local server, so they can run alongside.
    other = active_project(local_only=True) if profile is not None else None
    if other and other != plan.project:
        ui.warn(f"another task is already running in {ui.home_path(other)}")
        ui.hint("Both would share the one model server: with the same profile each run gets slower;")
        ui.hint("with different profiles the server swaps models on every request. Plans in other")
        ui.hint("folders stay paused and resume with `bonsai task` there once this one is done.")
        if not ui.confirm("Start this one anyway?", default=False):
            return 1

    check_dir = plan.project if plan.project.exists() else Path.cwd()
    if not require_sandbox(k, check_dir, opts.unsafe_no_sandbox, quiet=opts.quiet_preflight):
        return 1
    if check_git_config(plan.project) is None:
        return 1
    if profile is not None and profile.context < 90_000:
        ui.info(f"{profile.name} has a {profile.context // 1024}K window: sessions that fill it end and "
                "resume from the checkpoint (`long` and `max` end less often)")

    # 2. Server and model.
    if not local_model_free(target, exclusive=False):
        return 1
    ensure_target(settings, target)

    # 3. Plan creation / lock.
    try:
        plan.check_links()
        if opts.goal:
            if opts.restart and plan.exists():
                dest = plan.archive()
                ui.info(f"previous plan archived to {ui.home_path(dest)}")
            plan.create(opts.goal)
        plan.ensure_gitignore()
        plan.acquire_lock()
    except PlanError as exc:
        ui.fail(str(exc))
        return 1
    register_active(plan, local=profile is not None, daemon=opts.use_daemon, profile=profile.name if profile else "")

    caffeinate = keep_awake()
    daemon = None
    if opts.use_daemon:
        with ui.Spinner("connecting to the Kilo daemon") as sp:
            daemon = kilo.ensure_daemon(k)
            if daemon and daemon.stale:
                sp.failed("the Kilo daemon started before your Kilo config last changed and may not "
                          "enforce the current sandbox settings; using standalone sessions")
                ui.hint("to watch in Kilo's TUI again, restart it when nothing uses it: kilo daemon restart")
                daemon = None
            elif daemon:
                sp.update(text=f"Kilo daemon {daemon.url}")
            else:
                sp.failed("Kilo daemon unavailable; running sessions standalone "
                          "(bonsai watch still works)")
    try:
        state = plan.normalize()
        print_banner(plan, state, target, daemon, opts)
        return _loop(opts, settings, plan, project, target, k, daemon)
    except PlanError as exc:
        ui.fail(str(exc))
        ui.hint("bonsai stopped without running git or writing there; inspect .bonsai/ before resuming")
        return 1
    finally:
        plan.release_lock()
        unregister_active()
        if caffeinate:
            caffeinate.terminate()


def _loop(opts: TaskOptions, settings: Settings, plan: Plan, project: str, target: Target,
          k: Path, daemon: kilo.Daemon | None) -> int:
    started = time.monotonic()
    identity = folder_identity(plan.project)
    iterations = stalls = fails = lost = 0
    full_task, full_count = "", 0   # the same task filling the context session after session
    exit_code, reason = 1, ""
    env = daemon.env() if daemon else None
    # The agent can edit the project's kilo.json and .git/config. Remember how they were
    # before it ran, and check again around every session (see gitsafe, kilo.safety_snapshot).
    safety = None if opts.unsafe_no_sandbox else kilo.safety_snapshot(k, plan.project)
    git_baseline = gitsafe.snapshot(plan.project)   # accepted by check_git_config in run_task

    while True:
        if folder_moved(plan.project, identity):
            ui.fail(f"{ui.home_path(plan.project)} was moved, replaced or deleted while the task ran")
            ui.hint("run `bonsai task` again from the folder's new location to resume")
            return 1
        state = plan.normalize()
        status = state.get("status")
        if status == "done":
            exit_code, reason = 0, "plan complete"
            break
        if status == "blocked":
            exit_code, reason = 2, "blocked — see the last journal entry and PLAN.md"
            break
        if iterations >= opts.max_iter:
            exit_code, reason = 2, f"reached --max-iter {opts.max_iter}"
            break
        if time.monotonic() - started >= opts.max_minutes * 60:
            exit_code, reason = 2, f"reached --max-minutes {opts.max_minutes}"
            break
        task = Plan.next_task(state)
        if task is None:  # only possible with a malformed plan
            exit_code, reason = 1, "no pending task, but the plan is not done"
            break

        n = next_iteration_number(plan)
        ui.say("")
        ui.say(task_header(task, n))
        for note in preflight_notes(task, plan, target):
            ui.warn(note)

        if safety is not None and kilo.safety_snapshot(k, plan.project) != safety:
            ui.fail("Kilo's sandbox or remote settings for this project changed since the run started")
            ui.hint("a project kilo.json(c) is inside the project, where the agent can write; check it, then resume")
            exit_code, reason = 1, "Kilo's sandbox settings changed during the run"
            break

        if target.profile is not None and not server.is_up(settings):
            ui.warn("the model server stopped; starting it again")
            ensure_server(settings, target.profile)

        if daemon:
            # Someone may have restarted the daemon (new address and password) or stopped it.
            fresh = kilo.ensure_daemon(k)
            if fresh is None or fresh.stale:
                ui.warn("the Kilo daemon is gone or runs an older Kilo config; sessions run standalone from here")
                daemon, env = None, None
            elif (fresh.url, fresh.password) != (daemon.url, daemon.password):
                ui.info(f"the Kilo daemon was restarted; reconnected {ui.muted(fresh.url)}")
                daemon, env = fresh, fresh.env()

        title = f"{project} #{n:02d} {task.id}: {task.title}"[:100]
        argv = [str(k), "run", "--auto", "--format", "json", "--thinking", "--agent", cfg.KILO_AGENT,
                "--model", target.kilo_model, "--variant", opts.variant, "--dir", str(plan.project),
                "--title", title]
        if daemon:
            argv += ["--attach", daemon.url]
        argv.append(session_message(task, context_full=full_task == task.id))

        before = plan.fingerprint()
        log_path = plan.logs / f"iter-{n:02d}.jsonl"
        cguard = ContextGuard.for_profile(target.profile)
        result = run_kilo(argv, log_path, env=env, root=str(plan.project), context_limit=target.context,
                          verbose=opts.verbose, label=f"{task.id} · {ui.shorten(task.title, 40)}",
                          should_end=first_of(OneTaskGuard(plan, task.id), cguard),
                          deadline=started + opts.max_minutes * 60,
                          abort=(lambda sid: kilo.abort_session(daemon, sid, str(plan.project))) if daemon else None,
                          log_root=plan.project, status_every=status_interval(settings))
        iterations += 1
        if folder_moved(plan.project, identity):
            ui.fail(f"{ui.home_path(plan.project)} was moved, replaced or deleted during this session")
            ui.hint("run `bonsai task` again from the folder's new location to resume")
            return 1
        planted = gitsafe.new_risky(git_baseline, gitsafe.snapshot(plan.project))
        if planted:
            ui.fail(f"this session changed git settings that make git run programs, or moved .git: "
                    f"{', '.join(planted)}")
            ui.hint("bonsai runs git outside the sandbox, so it stops here without running git again;")
            ui.hint("check .git/config (and files it includes) before you run git in this folder yourself")
            exit_code, reason = 1, "the agent changed the project's git configuration"
            break
        try:
            after_state = plan.normalize()
        except PlanError as exc:
            ui.fail(str(exc))
            exit_code, reason = 1, "the agent left an invalid state.json"
            break
        after_task = next((t for t in Plan.tasks(after_state) if t.id == task.id), None)
        nxt = Plan.next_task(after_state)
        s = result.stats

        record_iteration(plan, {
            "n": n, "task": task.id, "title": task.title, "profile": target.name,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - result.seconds)),
            "seconds": round(result.seconds, 1), "rc": result.rc, "interrupted": result.interrupted,
            "ended_early": result.ended_early, "timed_out": result.timed_out, "context_full": cguard.fired,
            "task_status": after_task.status if after_task else "split",
            "plan_status": after_state.get("status"), "next": nxt.id if nxt else None,
            **s.as_dict(),
        })

        if result.timed_out:
            exit_code, reason = 2, f"reached --max-minutes {opts.max_minutes:g} during {task.id}"
            break
        if result.interrupted:
            ui.warn(f"interrupted after {ui.duration(result.seconds)}; the task stays where it was")
            ui.hint("resume with: bonsai task")
            return 130

        summary = session_summary(result.seconds, s.compactions, cguard.fired)

        if result.failed and daemon and lost_daemon(s, result) and lost < DAEMON_RETRIES:
            lost += 1
            ui.warn(f"{task.id}: the session lost its Kilo daemon (restarted or stopped?) after "
                    f"{ui.duration(result.seconds)}; reconnecting and running {task.id} again")
            ui.hint(f"log: {ui.home_path(log_path)}")
            if s.session_id:
                kilo.delete_session(k, s.session_id)
            continue
        lost = 0 if not result.failed else lost
        if result.failed:
            fails += 1
            why = s.errors[-1] if s.errors else (result.stderr_tail[-1] if result.stderr_tail else f"exit {result.rc}")
            ui.fail(f"{task.id} failed: {ui.shorten(ui.safe(ui.strip_ansi(str(why))), 100)}  {ui.muted(summary)}")
            ui.kv(session_details(s, target.context))
            if target.profile is not None and SERVER_GONE in str(why):
                explain_server_failure()
            ui.hint(f"log: {ui.home_path(log_path)}")
            if s.session_id and not opts.keep_failed:
                if kilo.delete_session(k, s.session_id):
                    ui.hint("removed the failed Kilo session (--keep-failed keeps it)")
            if fails >= 2:
                exit_code, reason = 1, "two failed sessions in a row"
                break
            continue
        fails = 0

        done_now = after_task is not None and after_task.status == "done"
        d, t = Plan.counts(after_state)
        ui.say(outcome_line(task.id, after_task.status if after_task else "split", summary,
                            nxt.id if nxt else None, d, t))
        ui.kv(session_details(s, target.context))

        if task.id == "T0" and done_now:
            for note in plan_quality_notes(after_state):
                ui.warn(note)

        if opts.commit:
            res = git_commit(plan.project, f"bonsai: #{n:02d} {task.id} {task.title}"[:72])
            if res == "ok":
                ui.hint("committed")
            elif res:
                ui.warn(f"--commit: {res}")

        if cguard.fired and not done_now and after_task is not None:
            full_count = full_count + 1 if full_task == task.id else 1
            full_task = task.id
            if full_count >= CONTEXT_FULL_STOP:
                exit_code, reason = 1, (f"{task.id} filled the context {full_count} sessions in a row: split it "
                                        "in .bonsai/state.json or use a profile with a larger window")
                break
        else:
            full_task, full_count = "", 0

        if plan.fingerprint() == before:
            stalls += 1
            if stalls >= 2:
                exit_code, reason = 1, "no progress in the plan, journal or files for two sessions"
                break
            ui.warn("this session changed nothing in the plan or the files")
        else:
            stalls = 0

    _final(plan, started, iterations, exit_code, reason, target.context)
    return exit_code


def _span(values: list[float], fmt) -> str:
    """'5.4–6.1' for a range, a single value when they are all alike."""
    lo, hi = fmt(min(values)), fmt(max(values))
    return lo if lo == hi else f"{lo}–{hi}"


def run_summary(records: list[dict], window: int, seconds: float | None = None) -> list[tuple[str, str]]:
    """The lines under a finished run, like a session's (session_details) but over all its sessions:
    sessions and results, work, tokens, speed and memory."""
    if not records:
        return []
    n = len(records)
    took = seconds if seconds is not None else sum(float(r.get("seconds") or 0) for r in records)
    results: dict[str, int] = {}
    for r in records:
        res = session_result(r)
        results[res] = results.get(res, 0) + 1
    order = ["done", "context full", "time limit", "blocked", "interrupted", "failed"]
    res = ", ".join(f"{results[k]} {k}" for k in sorted(results, key=lambda k: order.index(k) if k in order else 99))
    rows = [("this run", f"{n} session{'s' if n != 1 else ''} in {ui.duration(took)} · {res}")]

    steps = sum(r.get("steps") or 0 for r in records)
    tools = sum(r.get("tools") or 0 for r in records)
    errors = sum(r.get("tool_errors") or 0 for r in records)
    work = [f"{steps} step" + ("" if steps == 1 else "s"),
            f"{tools} tool call" + ("" if tools == 1 else "s") + (f", {errors} failed" if errors else "")]
    starts = [r["first_step_s"] for r in records if r.get("first_step_s")]
    if starts:
        work.append(f"start-up {_span(starts, ui.duration)}")
    rows.append(("work", " · ".join(work)))

    tok = []
    peak = max((r.get("peak_context") or 0 for r in records), default=0)
    if peak:
        tok.append(f"context peak {ui.tokens(peak)}"
                   + (f" of {ui.ctx(window)} ({peak * 100 // window}%)" if window else ""))
    cached = sum(r.get("cache_read_tokens") or 0 for r in records)
    tin = sum(r.get("input_tokens") or 0 for r in records) + cached
    tout = sum(r.get("output_tokens") or 0 for r in records)
    if tin or tout:
        tok.append(f"{ui.tokens(tin)} in" + (f" ({ui.tokens(cached)} from cache)" if cached else ""))
        tok.append(f"{ui.tokens(tout)} out")
    compactions = sum(r.get("compactions") or 0 for r in records)
    if compactions:
        tok.append(ui.warn_text(f"compacted ×{compactions}"))
    if tok:
        rows.append(("tokens", " · ".join(tok)))

    speeds = [r["avg_tok_per_s"] for r in records if r.get("avg_tok_per_s")]
    if speeds:
        speed = f"{sum(speeds) / len(speeds):.1f} t/s average"
        if len(speeds) > 1:
            speed += f" · {_span(speeds, lambda v: f'{v:.1f}')} per session"
        rows.append(("speed", speed))

    wired = [r["peak_wired_gb"] for r in records if r.get("peak_wired_gb")]
    if wired:
        mem = [f"wired peak {max(wired):.1f} GB"]
        avail = [r["min_available_gb"] for r in records if r.get("min_available_gb") is not None]
        if avail:
            mem.append(f"available ≥ {min(avail):.1f} GB")
        swap = max((r.get("swap_growth_gb") or 0 for r in records), default=0)
        if swap >= 0.1:
            mem.append(ui.warn_text(f"swap +{swap:.1f} GB"))
        worst = {r.get("memory_pressure") for r in records}
        for level in ("critical", "warn"):
            if level in worst:
                mem.append(ui.warn_text(f"pressure {level}"))
                break
        rows.append(("memory", " · ".join(mem)))
    return [(k, ui.muted(v) if "\x1b" not in v else v) for k, v in rows]


REPORT_MAX_ROWS = 30   # longer runs show the newest sessions in the table; the trends cover all


def session_result(rec: dict) -> str:
    """How one session ended, from its iterations.jsonl record."""
    if rec.get("interrupted"):
        return "interrupted"
    if rec.get("timed_out"):
        return "time limit"
    if rec.get("rc") not in (0, None) and not rec.get("ended_early"):
        return "failed"
    if rec.get("context_full"):
        return "context full"
    return {"done": "done", "blocked": "blocked", "split": "split"}.get(rec.get("task_status"), "continues")


def session_table(records: list[dict], window: int) -> tuple[list[str], list[list[str]]]:
    """Header and plain-text rows, one per session: what it did, cost and needed."""
    head = ["#", "task", "result", "time", "tools", "peak ctx", "t/s", "wired", "swap", "start-up"]
    rows = []
    for r in records:
        peak = r.get("peak_context") or 0
        ctx = ui.tokens(peak) + (f" {peak * 100 // window:>3}%" if window and peak else "")
        tools = str(r.get("tools") or 0) + (f" ({r['tool_errors']}✗)" if r.get("tool_errors") else "")
        rows.append([f"{r.get('n', 0):02d}", str(r.get("task") or ""), session_result(r),
                     ui.duration(r.get("seconds") or 0), tools, ctx,
                     f"{r['avg_tok_per_s']:.1f}" if r.get("avg_tok_per_s") else "",
                     f"{r['peak_wired_gb']:.1f} GB" if r.get("peak_wired_gb") else "",
                     f"+{r['swap_growth_gb']:.1f}" if (r.get("swap_growth_gb") or 0) >= 0.1 else "",
                     ui.duration(r["first_step_s"]) if r.get("first_step_s") else ""])
    return head, rows


TREND_MIN_BARS = 8
TREND_MAX_BARS = 60
TREND_HEAD = ["", "", "min", "avg", "max"]


def trend_bars(n_sessions: int, numbers_width: int, label_width: int, columns: int) -> int:
    """How many bars fit beside the numbers: indent, label, gaps and the numbers take the rest.
    One column stays free, since some terminals wrap a line that ends exactly at the edge."""
    room = columns - 1 - 4 - label_width - 2 - 2 - numbers_width
    return max(1, min(n_sessions, TREND_MAX_BARS, max(TREND_MIN_BARS, room)))


def trend_rows(records: list[dict], columns: int | None = None) -> tuple[list[list[str]], int]:
    """Table rows (measure, sparkline, min, avg, max), oldest session first, and the number of bars.

    Each sparkline is scaled to the run's own range, so a flat-looking line means the sessions were alike.
    The bars are capped so a row fits the terminal; with more sessions than bars, neighbouring sessions
    are averaged into one bar.
    """
    def spark(key, fmt, lo=None, zero_is_data=True):
        vals = [float(r.get(key) or 0) for r in records]
        seen = vals if zero_is_data else [v for v in vals if v]
        if not any(vals) or not seen:
            return None
        if not zero_is_data and lo is None:
            lo = min(seen)
        return vals, lo, [fmt(min(seen)), fmt(sum(seen) / len(seen)), fmt(max(seen))]
    measures = [("time", spark("seconds", ui.duration, lo=0)),
                ("peak ctx", spark("peak_context", lambda v: ui.tokens(v), zero_is_data=False)),
                ("speed", spark("avg_tok_per_s", lambda v: f"{v:.1f} t/s", zero_is_data=False)),
                ("wired", spark("peak_wired_gb", lambda v: f"{v:.1f} GB", zero_is_data=False)),
                ("swap", spark("swap_growth_gb", lambda v: f"+{v:.1f} GB", lo=0))]
    measures = [(k, v) for k, v in measures if v]
    if not measures:
        return [], 0
    numbers = sum(max(len(v[2][i]) for _, v in measures) for i in range(3)) + 2 * 2
    label = max(len(k) for k, _ in measures)
    bars = trend_bars(len(records), numbers, label, columns or ui.width())
    return [[ui.muted(name), ui.sparkline(vals, lo, width=bars), *nums]
            for name, (vals, lo, nums) in measures], bars


def print_run_report(records: list[dict], window: int, columns: int | None = None) -> None:
    """The per-session table and trends at the end of a task run (two sessions or more)."""
    if len(records) < 2:
        return
    shown = records[-REPORT_MAX_ROWS:]
    head, rows = session_table(shown, window)
    colour = {"done": ui.leaf, "failed": ui.error_text, "context full": ui.warn_text,
              "time limit": ui.warn_text, "blocked": ui.warn_text, "interrupted": ui.warn_text}
    for row in rows:
        row[2] = colour.get(row[2], ui.muted)(row[2])
    ui.say("")
    ui.say("    " + ui.muted("sessions" + (f" (newest {len(shown)} of {len(records)})" if len(shown) < len(records)
                                            else "")))
    ui.table(head, rows, align="rllrrrrrrr", indent=4)
    if len(records) < 3:
        return
    trends, bars = trend_rows(records, columns)
    if trends:
        per_bar = ("one bar per session" if bars >= len(records)
                   else f"{len(records)} sessions in {bars} bars")
        ui.say("")
        ui.say("    " + ui.muted(f"trends, oldest first ({per_bar})"))
        ui.table(TREND_HEAD, trends, align="llrrr", indent=4)


def _final(plan: Plan, started: float, iterations: int, code: int, reason: str, window: int = 0) -> None:
    """The end of a run: the sessions table and trends, then the reason and a summary of the run."""
    try:
        state = plan.load()
    except PlanError:
        state = {}
    done, total = Plan.counts(state)
    all_seconds, all_sessions, records = 0.0, 0, []
    try:
        for line in (plan.logs / "iterations.jsonl").read_text().splitlines():
            rec = json.loads(line)
            records.append(rec)
            all_seconds += float(rec.get("seconds") or 0)
            all_sessions += 1
    except (OSError, ValueError):
        pass
    this_run = records[-iterations:] if iterations else []
    print_run_report(this_run, window)
    ui.say("")
    color = "leaf" if code == 0 else ("warn" if code == 2 else "error")
    ui.say(ui.rule(ui.style(reason, color, "bold")))
    rows = [("plan", f"{ui.num(done)}/{ui.num(total)} tasks done · status {state.get('status', '?')}")]
    summary = run_summary(this_run, window, time.monotonic() - started)
    rows += summary or [("this run", f"no sessions · {ui.duration(time.monotonic() - started)}")]
    if all_sessions > iterations:
        rows.append(("all runs", f"{all_sessions} sessions, {ui.duration(all_seconds)} of agent time"))
    rows.append(("logs", ui.home_path(plan.logs)))
    ui.kv(rows)
    if code != 0:
        ui.hint("continue with: bonsai task")
    ui.say("")


# --------------------------------------------------------------------------
# watch

def newest_log(plan: Plan) -> Path | None:
    logs = sorted(plan.logs.glob("iter-*.jsonl"), key=lambda p: p.stat().st_mtime)
    return logs[-1] if logs else None


def watch(directory: Path, settings: Settings, tui: bool = False, replay: int = 30) -> int:
    plan = Plan(directory)
    if tui:
        return watch_tui(plan, settings)
    if not plan.logs.exists():
        ui.fail(f"no task logs in {ui.home_path(plan.dir)}")
        ui.hint("start a task with: bonsai task \"…\"")
        return 1
    current = newest_log(plan)
    if current is None:
        ui.fail("no iteration logs yet")
        return 1
    root = str(plan.project)
    ui.say(ui.rule(ui.style("watching", "leaf", "bold") + " " + ui.muted(ui.home_path(plan.project)),
                   ui.muted("Ctrl-C to stop")))
    stats = events.Stats()
    pos = 0

    def show_header(path: Path):
        ui.say("")
        ui.say(f"  {ui.style(path.stem, 'trunk')}")

    def replay_lines(path: Path) -> int:
        evs, st = events.read_log(path)
        nonlocal stats
        stats = st
        shown = [line for ev in evs for line in events.render(ev, root)]
        for line in shown[-replay:]:
            ui.say(line)
        return path.stat().st_size

    if not plan.lock_owner():
        ui.hint("no task is running; showing the latest session of this project")
    show_header(current)
    pos = replay_lines(current)
    sp = ui.Spinner(current.stem).begin()
    try:
        while True:
            time.sleep(0.5)
            newest = newest_log(plan)
            if newest and newest != current:
                current, pos, stats = newest, 0, events.Stats()
                show_header(current)
            try:
                size = current.stat().st_size
            except OSError:
                continue
            if size > pos:
                with open(current, encoding="utf-8", errors="replace") as fh:
                    fh.seek(pos)
                    chunk = fh.read()
                # Only consume complete lines.
                cut = chunk.rfind("\n") + 1
                pos += len(chunk[:cut].encode("utf-8"))
                for line in chunk[:cut].splitlines():
                    ev = events.parse(line)
                    if ev:
                        stats.add(ev)
                        for out in events.render(ev, root):
                            ui.say(out)
            running = plan.lock_owner()
            sp.update(text=f"{current.stem}" + ("" if running else " (runner not active)"),
                      detail=events.live_detail(stats))
    except KeyboardInterrupt:
        sp.stop()
        ui.say("")
        return 0


def watch_tui(plan: Plan, settings: Settings) -> int:
    k = require_kilo_setup()
    daemon = kilo.ensure_daemon(k)
    if not daemon:
        ui.fail("could not start the Kilo daemon (`kilo daemon start`)")
        return 1
    ui.info(f"attaching Kilo to the shared daemon {daemon.url}")
    ui.hint("task sessions appear live in the session list (ctrl+x l); closing the TUI does not stop the task")
    return subprocess.call([str(k), "attach", daemon.url, "--dir", str(plan.project)], env=daemon.env())


# --------------------------------------------------------------------------
# clean

# Titles bonsai gives its sessions: `<project or run> #03 T2: <task>` (task loop, also from
# older versions) and `eval <run id>` (eval runs in single mode).
BONSAI_TITLE = re.compile(r"^(.+ #\d{2,} T\d+: |eval \d{4}-\d{2}-\d{2}-)")


def clean_all(assume_yes: bool = False) -> int:
    """`bonsai clean --all`: every session bonsai left in Kilo, in any project or eval run.

    bonsai's own logs keep every session's events, so its Kilo sessions are only
    needed while they run. Kilo groups sessions by repository, which can't tell eval
    runs apart (they are all clones of one project), so bonsai's sessions are found
    by the titles it gives them. Sessions that are not idle are left alone."""
    k = kilo.require_kilo()
    with ui.Spinner("asking Kilo for its sessions") as sp:
        sessions = kilo.list_sessions(k)
        if sessions is None:
            sp.failed("`kilo session list` did not answer")
            return 1
        ours = [x for x in sessions if BONSAI_TITLE.match(x.title)]
        busy = [x for x in ours if x.running]
        ours = [x for x in ours if x not in busy]
        sp.update(text=f"{len(sessions)} sessions in Kilo, {len(ours) + len(busy)} from bonsai")
    if busy:
        ui.hint(f"leaving {len(busy)} that {'is' if len(busy) == 1 else 'are'} still running")
    if not ours:
        ui.ok("no bonsai sessions to delete")
        return 0
    ui.heading(f"{len(ours)} Kilo session{'s' if len(ours) != 1 else ''} from bonsai")
    ui.table(["session", "title"], [[x.id, ui.shorten(x.title, 80)] for x in ours], indent=4)
    ui.hint("bonsai's logs (.bonsai/logs/, evals/runs/<run>/logs/) keep what happened in them")
    if not ui.confirm("delete them?", assume_yes=assume_yes):
        ui.info("nothing deleted" + ("" if sys.stdin.isatty() else " (-y deletes without asking)"))
        return 0
    with ui.Spinner("deleting sessions") as sp:
        deleted = sum(1 for x in ours if kilo.delete_session(k, x.id))
        sp.update(text=f"deleted {deleted} of {len(ours)} sessions")
    return 0 if deleted == len(ours) else 1


def clean(directory: Path, keep: int = 1, assume_yes: bool = False) -> int:
    """Delete the Kilo sessions created by task runs (they clutter Kilo's session list)."""
    plan = Plan(directory)
    path = plan.logs / "iterations.jsonl"
    records = []
    try:
        for line in path.read_text().splitlines():
            try:
                records.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    sessions = [r for r in records if r.get("session_id") and not r.get("session_deleted")]
    candidates = sessions[:-keep] if keep > 0 else sessions
    if not candidates:
        ui.ok(f"nothing to clean in {ui.home_path(plan.project)}"
              + (f" (keeping the newest {keep} of {len(sessions)})" if sessions else ""))
        ui.hint("sessions of other projects and of eval runs: bonsai clean --all")
        return 0
    k = kilo.require_kilo()
    ui.heading(f"{len(candidates)} Kilo session{'s' if len(candidates) != 1 else ''} from task runs")
    ui.table(["#", "task", "title", "when"],
             [[f"{r.get('n', 0):02d}", r.get("task", "?"), ui.shorten(r.get("title", ""), 50),
               str(r.get("started", ""))[:16].replace("T", " ")] for r in candidates], indent=4)
    if keep:
        ui.hint(f"keeping the newest {keep} (--keep N to change)")
    if not ui.confirm("delete them?", assume_yes=assume_yes):
        ui.info("nothing deleted")
        return 0
    deleted = set()
    with ui.Spinner("deleting sessions") as sp:
        for r in candidates:
            if kilo.delete_session(k, r["session_id"]):
                deleted.add(r["session_id"])
        sp.update(text=f"deleted {len(deleted)} of {len(candidates)} sessions")
    for r in records:
        if r.get("session_id") in deleted:
            r["session_deleted"] = True
    write_text_safe(path, plan.project, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    return 0 if len(deleted) == len(candidates) else 1
