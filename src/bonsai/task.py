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
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import config as cfg
from . import events, kilo, server, ui
from .config import Profile, Settings
from .plan import MAX_PCT, Plan, PlanError, Task

HEARTBEAT_SECS = int(os.environ.get("BONSAI_HEARTBEAT_SECS", "300"))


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
             should_end=None, abort=None) -> RunResult:
    """Run kilo with --format json, tee raw events to `log_path`, render a live view.

    `should_end(event)` may return a reason to end the session early (the
    process is terminated and the run is not counted as failed). `abort(session_id)`
    is called first when the session runs inside a daemon, so it stops there too.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    err_path = log_path.with_suffix(".stderr.log")
    stats = events.Stats()
    lines: "queue.Queue[str | None]" = queue.Queue()
    start = time.monotonic()
    with open(log_path, "w", encoding="utf-8") as log, open(err_path, "w", encoding="utf-8") as err:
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
        last_beat = time.monotonic()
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
                    stats.add(ev)
                    for out in events.render(ev, root, verbose):
                        ui.say(out)
                    if should_end and not ended:
                        ended = should_end(ev) or ""
                        if ended:
                            ui.say(f"    {ui.warn_text('↳')} {ui.muted('ending the session: ' + ended)}")
                            if abort and stats.session_id:
                                abort(stats.session_id)
                            _terminate(proc)
                spinner.update(detail=events.live_detail(stats, context_limit))
                if not spinner.live and time.monotonic() - last_beat >= HEARTBEAT_SECS:
                    last_beat = time.monotonic()
                    ui.say(f"    {ui.faint('⏱ ' + ui.duration(spinner.elapsed))} "
                           f"{ui.muted(events.live_detail(stats, context_limit))}")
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
    if not server.is_up(settings):
        with ui.Spinner("starting the model server") as sp:
            try:
                server.start_detached(settings)
            except server.ServerError as exc:
                sp.failed(str(exc))
                raise SystemExit(1)
            sp.update(text=f"model server on {settings.base_url}")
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
            ui.hint(f"server log: {ui.home_path(server.log_file())}")
            ui.hint("free memory (close browsers), or try a smaller profile: --profile lite")
            raise SystemExit(1)
        sp.update(text=f"{profile.model_id} loaded", detail="")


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


def require_sandbox(k: Path, project: Path, unsafe: bool = False) -> bool:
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


def register_active(plan: Plan) -> None:
    path = active_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"project": str(plan.project), "pid": os.getpid(),
                                "started": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")


def unregister_active() -> None:
    try:
        if json.loads(active_file().read_text()).get("pid") == os.getpid():
            active_file().unlink()
    except (OSError, ValueError):
        pass


def active_project() -> Path | None:
    """Project of the task run in progress anywhere on this machine, if any."""
    try:
        info = json.loads(active_file().read_text())
        project = Path(info["project"])
        pid = int(info["pid"])
    except (OSError, ValueError, KeyError, TypeError):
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
    variant: str = "high"
    max_iter: int = 30
    max_minutes: int = 480
    commit: bool = False
    verbose: bool = False
    keep_failed: bool = False
    use_daemon: bool = True
    unsafe_no_sandbox: bool = False


def session_message(task: Task) -> str:
    if task.id == "T0":
        return ("Continue the plan in .bonsai/. This session's task: T0 — break the goal into small "
                "tasks (typically 8-20, each one function, one test group or one fix, with its own "
                "verify command). Plan only; do not edit source files. Read state.json and PLAN.md, "
                "write the tasks to both, mark T0 done with `bonsai checkpoint --task T0 --status done`, "
                "then stop.")
    return (f"Continue the plan in .bonsai/. This session's task: {task.id} — {task.title}. "
            "Read state.json, PLAN.md and the last 20 lines of JOURNAL.jsonl, then do only "
            f"{task.id}. Checkpoint with `bonsai checkpoint` as you go; mark it done only after its "
            "verify command passes, then stop.")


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


def next_iteration_number(plan: Plan) -> int:
    nums = []
    for p in plan.logs.glob("iter-*.jsonl"):
        try:
            nums.append(int(p.stem.split("-")[1]))
        except (IndexError, ValueError):
            pass
    return max(nums, default=0) + 1


def preflight_notes(task: Task, plan: Plan, profile: Profile) -> list[str]:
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
        pct = tok * 100 // max(1, profile.conversation_budget)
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


def task_header(task: Task, n: int) -> str:
    meta = []
    if task.effort:
        meta.append(task.effort)
    if task.estimate_pct is not None:
        meta.append(f"~{task.estimate_pct}%")
    left = f"{ui.style(f'#{n:02d}', 'trunk')}  {ui.style(task.id, 'leaf', 'bold')}  {ui.shorten(task.title, 70)}"
    return ui.rule(left, ui.muted(f' {ui.DOT} '.join(meta)) if meta else "")


def print_banner(plan: Plan, state: dict, profile: Profile, daemon: kilo.Daemon | None, opts: TaskOptions) -> None:
    done, total = Plan.counts(state)
    goal = ui.shorten(state.get("goal", ""), ui.width() - ui.TREE_WIDTH - 16)
    status = ui.muted(f"· status {state.get('status')}")
    lines = [
        f"{ui.style('bonsai task', 'leaf', 'bold')}  {ui.muted(ui.home_path(plan.project))}",
        "",
        f"{ui.muted('goal    ')}{goal}",
        f"{ui.muted('model   ')}{profile.model_id} {ui.muted('(' + profile.label + ')')}",
        f"{ui.muted('plan    ')}{ui.num(done)}/{ui.num(total)} tasks done {status}",
        f"{ui.muted('logs    ')}{ui.home_path(plan.logs)}",
        f"{ui.muted('watch   ')}bonsai watch" + (" [--tui]" if daemon else "")
        + ui.muted("   (from any other terminal)"),
    ]
    ui.logo(lines)


def record_iteration(plan: Plan, record: dict) -> None:
    plan.logs.mkdir(parents=True, exist_ok=True)
    with open(plan.logs / "iterations.jsonl", "a", encoding="utf-8") as fh:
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
    """Commit everything. Returns '' (nothing to do), 'ok', or an error message."""
    def git(*args):
        return subprocess.run(["git", "-C", str(project), *args], capture_output=True, text=True)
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


def run_task(opts: TaskOptions, settings: Settings) -> int:
    plan = Plan(opts.directory)
    project = plan.project.name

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
    check_dir = plan.project if plan.project.exists() else Path.cwd()
    if not require_sandbox(k, check_dir, opts.unsafe_no_sandbox):
        return 1
    profile = settings.profile(opts.profile or settings.task_profile)
    if profile.context < 90_000:
        ui.warn(f"{profile.name} has a {profile.context // 1024}K window; long tasks work best with "
                "`long` (96K) or `max` (128K)")

    # 2. Server and model.
    ensure_server(settings, profile)

    # 3. Plan creation / lock.
    if opts.goal:
        if opts.restart and plan.exists():
            dest = plan.archive()
            ui.info(f"previous plan archived to {ui.home_path(dest)}")
        plan.create(opts.goal)
    plan.ensure_gitignore()
    try:
        plan.acquire_lock()
    except PlanError as exc:
        ui.fail(str(exc))
        return 1
    register_active(plan)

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
        print_banner(plan, state, profile, daemon, opts)
        return _loop(opts, settings, plan, project, profile, k, daemon)
    finally:
        plan.release_lock()
        unregister_active()
        if caffeinate:
            caffeinate.terminate()


def _loop(opts: TaskOptions, settings: Settings, plan: Plan, project: str, profile: Profile,
          k: Path, daemon: kilo.Daemon | None) -> int:
    started = time.monotonic()
    identity = folder_identity(plan.project)
    iterations = stalls = fails = 0
    exit_code, reason = 1, ""
    env = daemon.env() if daemon else None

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
        for note in preflight_notes(task, plan, profile):
            ui.warn(note)

        if not server.is_up(settings):
            ui.warn("the model server stopped; starting it again")
            ensure_server(settings, profile)

        title = f"{project} #{n:02d} {task.id}: {task.title}"[:100]
        argv = [str(k), "run", "--auto", "--format", "json", "--thinking", "--agent", cfg.KILO_AGENT,
                "--model", profile.kilo_model, "--variant", opts.variant, "--dir", str(plan.project),
                "--title", title]
        if daemon:
            argv += ["--attach", daemon.url]
        argv.append(session_message(task))

        before = plan.fingerprint()
        log_path = plan.logs / f"iter-{n:02d}.jsonl"
        result = run_kilo(argv, log_path, env=env, root=str(plan.project), context_limit=profile.context,
                          verbose=opts.verbose, label=f"{task.id} · {ui.shorten(task.title, 40)}",
                          should_end=OneTaskGuard(plan, task.id),
                          abort=(lambda sid: kilo.abort_session(daemon, sid, str(plan.project))) if daemon else None)
        iterations += 1
        if folder_moved(plan.project, identity):
            ui.fail(f"{ui.home_path(plan.project)} was moved, replaced or deleted during this session")
            ui.hint("run `bonsai task` again from the folder's new location to resume")
            return 1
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
            "n": n, "task": task.id, "title": task.title, "profile": profile.name,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - result.seconds)),
            "seconds": round(result.seconds, 1), "rc": result.rc, "interrupted": result.interrupted,
            "ended_early": result.ended_early,
            "task_status": after_task.status if after_task else "split",
            "plan_status": after_state.get("status"), "next": nxt.id if nxt else None,
            **s.as_dict(),
        })

        if result.interrupted:
            ui.warn(f"interrupted after {ui.duration(result.seconds)}; the task stays where it was")
            ui.hint("resume with: bonsai task")
            return 130

        bits = [ui.duration(result.seconds), f"{s.tools} tool" + ("" if s.tools == 1 else "s")]
        if s.peak_context:
            bits.append(f"peak ctx {ui.tokens(s.peak_context)}/{ui.ctx(profile.context)}")
        if s.tok_per_s:
            bits.append(f"{s.tok_per_s:.1f} t/s")
        if s.compactions:
            bits.append(ui.warn_text(f"compacted ×{s.compactions}"))
        summary = ui.muted(f" {ui.DOT} ").join(bits)

        if result.failed:
            fails += 1
            why = s.errors[-1] if s.errors else (result.stderr_tail[-1] if result.stderr_tail else f"exit {result.rc}")
            ui.fail(f"{task.id} failed: {ui.shorten(why, 100)}  {ui.muted(summary)}")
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
        if after_task is None:
            outcome = ui.leaf(f"{task.id} split")
        elif done_now:
            outcome = ui.leaf(f"{ui.OK} {task.id} done")
        elif after_task.status == "blocked":
            outcome = ui.warn_text(f"{ui.WARN} {task.id} blocked")
        else:
            outcome = ui.style(f"… {task.id} continues", "trunk")
        following = f"next {nxt.id}" if nxt else "no tasks left"
        d, t = Plan.counts(after_state)
        ui.say(f"  {outcome}  {summary}  {ui.muted(f'· {following} · {d}/{t} done')}")

        if task.id == "T0" and done_now:
            for note in plan_quality_notes(after_state):
                ui.warn(note)

        if opts.commit:
            res = git_commit(plan.project, f"bonsai: #{n:02d} {task.id} {task.title}"[:72])
            if res == "ok":
                ui.hint("committed")
            elif res:
                ui.warn(f"--commit: {res}")

        if plan.fingerprint() == before:
            stalls += 1
            if stalls >= 2:
                exit_code, reason = 1, "no progress in the plan, journal or files for two sessions"
                break
            ui.warn("this session changed nothing in the plan or the files")
        else:
            stalls = 0

    _final(plan, started, iterations, exit_code, reason)
    return exit_code


def _final(plan: Plan, started: float, iterations: int, code: int, reason: str) -> None:
    try:
        state = plan.load()
    except PlanError:
        state = {}
    done, total = Plan.counts(state)
    ui.say("")
    color = "leaf" if code == 0 else ("warn" if code == 2 else "error")
    ui.say(ui.rule(ui.style(reason, color, "bold")))
    ui.kv([
        ("plan", f"{ui.num(done)}/{ui.num(total)} tasks done · status {state.get('status', '?')}"),
        ("this run", f"{iterations} session{'s' if iterations != 1 else ''} in "
                     f"{ui.duration(time.monotonic() - started)}"),
        ("logs", ui.home_path(plan.logs)),
    ])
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
        ui.ok(f"nothing to clean in {ui.home_path(plan.project)}")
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
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    return 0 if len(deleted) == len(candidates) else 1
