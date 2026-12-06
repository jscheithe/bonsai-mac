"""`bonsai watch`: follow the running task from any terminal, in bonsai's view or Kilo's TUI.

What it follows: a `bonsai task` loop, or a single-session eval run (its log is in the run
folder, next to repo/). With nothing running, it shows where the last session stopped.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from . import config as cfg
from . import events, kilo, preflight, runners, session, ui
from .config import Settings
from .plan import Plan, PlanError


def log_dirs(project: Path) -> list[Path]:
    """Where a project's session logs can be: its .bonsai/logs, or for an eval run (project =
    the run's repo/, or the run folder itself) the run folder's logs/."""
    out = [project / ".bonsai" / "logs"]
    if (project.parent / "run.json").exists():
        out.append(project.parent / "logs")
    if (project / "run.json").exists():
        out += [project / "repo" / ".bonsai" / "logs", project / "logs"]
    return out


def newest_log(project: Path) -> Path | None:
    logs = [p for d in log_dirs(project) if d.is_dir() for p in d.glob("iter-*.jsonl")]
    return max(logs, key=lambda p: p.stat().st_mtime) if logs else None


def runner_of(project: Path) -> dict | None:
    """The live bonsai run working in `project` (a task loop or a single-session eval run)."""
    want = {project.resolve(), (project / "repo").resolve()}
    for r in runners.running_tasks():
        if Path(r["project"]).resolve() in want:
            return r
    pid = Plan(project).lock_owner()
    return {"project": str(project), "pid": pid, "kind": "task"} if pid else None


def watch_target(directory: str | None) -> Path:
    """--dir if given; else this directory if a run is going on here; else the newest run going on
    anywhere on this Mac (task loops and single-session eval runs); else this directory."""
    if directory:
        return Path(directory).expanduser().resolve()
    here = Path.cwd().resolve()
    if runner_of(here):
        return here
    live = runners.running_tasks()
    newest = max(live, key=lambda r: str(r.get("started", "")), default=None)
    return Path(newest["project"]) if newest else here


def _iteration(path: Path, project: Path, running: bool) -> tuple[int, str, str, str]:
    """(session number, task id, title, profile) for this log, from iterations.jsonl."""
    m = re.search(r"iter-(\d+)", path.stem)
    n = int(m.group(1)) if m else 0
    task = title = profile = ""
    last_profile = ""
    try:
        for line in (path.parent / "iterations.jsonl").read_text().splitlines():
            rec = json.loads(line)
            last_profile = str(rec.get("profile") or last_profile)
            if rec.get("n") == n:
                task, title = str(rec.get("task") or ""), str(rec.get("title") or "")
                profile = str(rec.get("profile") or "")
    except (OSError, ValueError):
        pass
    profile = profile or last_profile
    if not task and running:
        try:
            nxt = Plan.next_task(Plan(project).load())
            task, title = (nxt.id, nxt.title) if nxt else ("", "")
        except PlanError:
            pass
    return n, task, title, profile


def _single_log(path: Path) -> bool:
    return path.parent.name == "logs" and path.parent.parent.joinpath("run.json").exists()


def session_label(path: Path, project: Path, running: bool) -> str:
    """'session 3 · T2 Parse the pointer' for iter-03.jsonl (or 'single session' in an eval run)."""
    n, task, title, _ = _iteration(path, project, running)
    if task == "single" or (not task and _single_log(path)):
        return "single session" + (f" {n}" if n > 1 else "")
    return f"session {n}" + (f" {ui.DOT} {task}" if task else "") + (f" {title}" if title else "")


def spinner_label(path: Path, project: Path, running: bool) -> str:
    """What `bonsai task` puts on its spinner: 'T2 · Parse the pointer' (not 'iter-03')."""
    n, task, title, _ = _iteration(path, project, running)
    if task == "single" or (not task and _single_log(path)):
        return "single session" + (f" {n}" if n > 1 else "")
    return f"{task} · {ui.shorten(title, 40)}" if task and title else f"{task or path.stem}"


def context_limit(path: Path, project: Path, settings: Settings) -> int:
    """The session's context window, from run.json (eval) or its profile (task)."""
    for base in (project, project.parent):
        try:
            info = json.loads((base / "run.json").read_text())
        except (OSError, ValueError):
            continue
        try:
            return int(info.get("context") or 0)
        except (TypeError, ValueError):
            return 0
    _, _, _, profile = _iteration(path, project, False)
    if profile:
        try:
            return int(settings.profile(profile).context or 0)
        except (cfg.ConfigError, TypeError, ValueError):
            pass
    return 0


def _memory_log(path: Path) -> Path:
    """memory-03.jsonl next to iter-03.jsonl."""
    return path.with_name(path.name.replace("iter-", "memory-"))


def _read_memory(path: Path, pos: int = 0) -> tuple[list[dict], int]:
    """New complete readings from a memory log, and the byte offset after them."""
    try:
        if path.stat().st_size <= pos:
            return [], pos
        with open(path, encoding="utf-8", errors="replace") as fh:
            fh.seek(pos)
            chunk = fh.read()
    except OSError:
        return [], pos
    cut = chunk.rfind("\n") + 1
    readings = []
    for line in chunk[:cut].splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and isinstance(rec.get("s"), (int, float)):
            readings.append(rec)
    return readings, pos + len(chunk[:cut].encode("utf-8"))


def _step_speeds(path: Path) -> list[tuple[int, float]]:
    """(timestamp, t/s) for each finished step, for old logs without status events."""
    speeds = []
    try:
        for line in path.read_text(errors="replace").splitlines():
            ev = events.parse(line)
            if ev and ev.get("type") == "step_finish":
                ts = ev.get("timestamp")
                gen = ((ev.get("part") or {}).get("metrics") or {}).get("generation")
                if isinstance(ts, (int, float)) and isinstance(gen, (int, float)) and gen > 0:
                    speeds.append((int(ts), float(gen)))
    except OSError:
        pass
    return speeds


def _speed_at(speeds: list[tuple[int, float]], ms: int) -> float:
    value = 0.0
    for ts, gen in speeds:
        if ts <= ms:
            value = gen
        else:
            break
    return value


def _memory_status_line(mark: float, readings: list[dict], started_ms: int,
                        speeds: list[tuple[int, float]], window: int) -> str:
    """A status line at `mark` seconds, built from the memory log of an older run."""
    if not readings:
        return ""
    reading = next((r for r in readings if float(r.get("s") or 0) >= mark), readings[-1])
    speed = _speed_at(speeds, started_ms + int(mark * 1000)) if started_ms else 0.0
    context = int(reading.get("context") or 0)
    st = events.Stats(steps=int(reading.get("step") or 0), context=context, peak_context=context,
                      tok_per_s=speed, speed_sum=speed, speed_n=1 if speed else 0)
    mem = SimpleNamespace(wired=int(float(reading.get("wired_gb") or 0) * 2**30),
                          free=int(float(reading.get("available_gb") or 0) * 2**30),
                          swap_used=0, pressure=str(reading.get("pressure") or ""), stored=0)
    return session.status_line(mark, st, window, mem, 0)


def _header(path: Path, project: Path, running: bool) -> None:
    label = session_label(path, project, running)
    ui.say("")
    ui.say(ui.clip(f"  {ui.style(label, 'trunk')}"))


NEXT_RUN_WAIT = 15 * 60    # an eval suite's next run starts after the checks and report of the last


def watch(directory: Path, settings: Settings, tui: bool = False, replay: int = 30, follow: bool = False,
          verbose: bool = False) -> int:
    """`follow`: when the run ends, wait for the next one (e.g. in an eval suite) and watch that.
    `verbose`: every thought line, the whole tool command, its output and diffs."""
    project = Path(directory).resolve()
    if tui:
        return watch_tui(project, settings)
    current = newest_log(project)
    if current is None:
        ui.fail(f"no bonsai sessions in {ui.home_path(project)}")
        ui.hint("start a task here with: bonsai task \"…\"")
        ui.hint("or watch another folder: bonsai watch --dir <project>")
        return 1
    root = str(project if not (project / "run.json").exists() else project / "repo")
    running = runner_of(project) is not None
    if not running:
        return show_last(project, current, root, replay, verbose)

    ui.say(ui.rule(ui.style("watching", "leaf", "bold") + " " + ui.muted(ui.short_path(project, ui.width() - 40)),
                   ui.muted("Ctrl-C to stop")))
    stats = events.Stats()

    def replay_lines(path: Path) -> int:
        nonlocal stats
        shown, stats = events.render_log(path, root, verbose)
        if len(shown) > replay:
            ui.say(f"    {ui.faint(f'… {len(shown) - replay} earlier lines')}")
        for line in shown[-replay:]:
            ui.say(line)
        return path.stat().st_size

    def pump(path: Path, pos: int, st: events.Stats) -> int:
        """Render complete new lines from `path` into the terminal, updating `st`."""
        try:
            if path.stat().st_size <= pos:
                return pos
            with open(path, encoding="utf-8", errors="replace") as fh:
                fh.seek(pos)
                chunk = fh.read()
        except OSError:
            return pos
        # Only consume complete lines.
        cut = chunk.rfind("\n") + 1
        pos += len(chunk[:cut].encode("utf-8"))
        for line in chunk[:cut].splitlines():
            ev = events.parse(line)
            if ev:
                st.add(ev)
                if ev.get("type") == "step_finish":
                    ts = ev.get("timestamp")
                    gen = ((ev.get("part") or {}).get("metrics") or {}).get("generation")
                    if isinstance(ts, (int, float)) and isinstance(gen, (int, float)) and gen > 0:
                        speeds.append((int(ts), float(gen)))
                for out in events.render(ev, root, verbose):
                    ui.say(out)
            elif verbose and line.strip():
                ui.say(f"{events.PAD}{ui.faint(ui.safe(line.rstrip()))}")
        return pos

    def start_fallback(path: Path, st: events.Stats, window: int,
                       speed_points: list[tuple[int, float]]):
        """Old run with no status events: use its memory log for the 10-minute lines."""
        mem = _memory_log(path)
        pos = 0
        nxt = status_every
        active = False
        if not verbose or not status_every or st.meta_seen or st.status_seen:
            return active, mem, pos, nxt
        active = mem.exists()
        readings, pos = _read_memory(mem)
        if not readings:
            return active, mem, pos, nxt
        active = True
        latest = max(float(r.get("s") or 0) for r in readings)
        mark = int(latest // status_every) * status_every
        if mark >= status_every:
            line = _memory_status_line(mark, readings, st.started_ms, speed_points, window)
            if line:
                ui.say(line)
            nxt = mark + status_every
        return active, mem, pos, nxt

    _header(current, project, True)
    pos = replay_lines(current)
    label_hint = spinner_label(current, project, True)
    window_hint = context_limit(current, project, settings)
    status_every = session.status_interval(settings)
    speeds = _step_speeds(current)
    fallback_ready = False
    fallback, mem_path, mem_pos, next_mark = start_fallback(
        current, stats, stats.context_limit or window_hint, speeds)
    fallback_ready = True
    sp = ui.Spinner(stats.label or label_hint).begin()
    if stats.started_ms:
        sp.set_elapsed(max(0.0, time.time() - stats.started_ms / 1000))
    try:
        while True:
            time.sleep(0.5)
            newest = newest_log(project)
            if newest and newest != current:
                pos = pump(current, pos, stats)   # the session summary is the last line of the old log
                current, pos, stats = newest, 0, events.Stats()
                label_hint = spinner_label(current, project, True)
                window_hint = context_limit(current, project, settings)
                speeds = []
                fallback_ready = False
                _header(current, project, True)
            pos = pump(current, pos, stats)
            if not fallback_ready:
                fallback, mem_path, mem_pos, next_mark = start_fallback(
                    current, stats, stats.context_limit or window_hint, speeds)
                fallback_ready = True
            if not fallback and verbose and not (stats.meta_seen or stats.status_seen) and status_every and mem_path.exists():
                fallback, mem_path, mem_pos, next_mark = start_fallback(
                    current, stats, stats.context_limit or window_hint, speeds)
            if fallback and not (stats.meta_seen or stats.status_seen):
                readings, mem_pos = _read_memory(mem_path, mem_pos)
                if readings:
                    latest = max(float(r.get("s") or 0) for r in readings)
                    while next_mark and latest >= next_mark:
                        window = stats.context_limit or window_hint
                        line = _memory_status_line(next_mark, readings, stats.started_ms, speeds, window)
                        if line:
                            ui.say(line)
                        next_mark += status_every
            if runner_of(project) is None:
                sp.stop()
                ui.say("")
                ui.info(f"the run in {ui.short_path(project, ui.width() - 30)} ended")
                if not follow:
                    return 0
                nxt = wait_for_next_run(project)
                if nxt is None:
                    return 0
                return watch(nxt, settings, replay=replay, follow=True, verbose=verbose)
            if stats.started_ms:
                sp.set_elapsed(max(0.0, time.time() - stats.started_ms / 1000))
            window = stats.context_limit or window_hint
            sp.update(text=stats.label or label_hint, detail=events.live_detail(stats, window))
    except KeyboardInterrupt:
        sp.stop()
        ui.say("")
        return 0


def wait_for_next_run(previous: Path) -> Path | None:
    """The project of the next bonsai run to start (within NEXT_RUN_WAIT), else None."""
    sp = ui.Spinner("waiting for the next run (an eval suite goes on with its next line)").begin()
    end = time.monotonic() + NEXT_RUN_WAIT
    try:
        while time.monotonic() < end:
            live = runners.running_tasks()
            if live:
                sp.stop()
                return Path(max(live, key=lambda r: str(r.get("started", "")))["project"])
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    sp.stop()
    return None


def show_last(project: Path, log: Path, root: str, replay: int, verbose: bool = False) -> int:
    """Nothing runs: say so, and show the end of the last session."""
    ui.say(ui.rule(ui.style("last session", "leaf", "bold") + " " + ui.muted(ui.short_path(project, ui.width() - 30))))
    ui.hint("no bonsai task is running here or anywhere else on this Mac; this is where the last one stopped")
    _header(log, project, False)
    shown, stats = events.render_log(log, root, verbose)
    if not shown:
        ui.say(f"    {ui.faint('(nothing was logged in this session)')}")
    else:
        if len(shown) > replay:
            ui.say(f"    {ui.faint(f'… {len(shown) - replay} earlier lines')}")
        for line in shown[-replay:]:
            ui.say(line)
    try:
        ended = datetime.fromtimestamp(log.stat().st_mtime)
        ago = ui.duration((datetime.now() - ended).total_seconds())
        ui.say("")
        steps = f"{stats.steps} step" + ("" if stats.steps == 1 else "s")
        ui.say(f"  {ui.muted('ended')} {ui.clock(ended)} {ui.muted(f'({ago} ago) · {steps}')}")
    except OSError:
        pass
    if Plan(project).exists():
        ui.hint("the plan and its progress:  bonsai status        resume it:  bonsai task")
    ui.say("")
    return 0


# --------------------------------------------------------------------------
# Kilo's TUI

def _attach_has_session(k: Path) -> bool:
    try:
        res = subprocess.run([str(k), "attach", "--help"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return False
    return "--session" in res.stdout + res.stderr


def watch_tui(project: Path, settings: Settings) -> int:
    k = preflight.require_kilo_setup()
    daemon = kilo.ensure_daemon(k)
    if not daemon:
        ui.fail("could not start the Kilo daemon (`kilo daemon start`)")
        return 1
    workdir = project / "repo" if (project / "run.json").exists() else project
    argv = [str(k), "attach", daemon.url, "--dir", str(workdir)]
    log = newest_log(project)
    running = runner_of(project) is not None
    label = session_label(log, project, running) if log else ""
    sid = events.read_log(log)[1].session_id if log else ""
    known = {s.id for s in kilo.list_sessions(k) or []} if sid else set()
    if sid and sid in known and _attach_has_session(k):
        argv += ["--session", sid]
        ui.info(f"opening {'the running' if running else 'the last'} {label} in Kilo's TUI "
                f"{ui.muted(f'(attached to the daemon at {daemon.url})')}")
        if running:
            ui.hint("the task's next session appears in the session list (ctrl+x l); closing the TUI doesn't stop it")
    else:
        ui.info(f"opening Kilo's TUI {ui.muted(f'(attached to the daemon at {daemon.url})')}")
        if not log:
            ui.hint(f"no bonsai session in {ui.home_path(project)}; pick one in the session list (ctrl+x l)")
        else:
            why = ("Kilo doesn't have it (failed sessions are deleted)" if sid and known
                   else "the log names no session yet" if not sid
                   else "this Kilo can't open a session directly (kilo attach has no --session)")
            ui.hint(f"couldn't open {label} by itself: {why}")
            ui.hint("pick it in the session list: ctrl+x l")
        if running:
            ui.hint("closing the TUI doesn't stop the task")
    # Kilo prints an AbortError and its stack when the TUI is closed with Ctrl-D: keep its
    # stderr in a file and show it only if something else went wrong.
    err_path = cfg.log_dir() / "kilo-attach.log"
    try:
        err_path.parent.mkdir(parents=True, exist_ok=True)
        with open(err_path, "w") as err:
            rc = subprocess.call(argv, env=daemon.env(), stderr=err)
    except KeyboardInterrupt:
        return 130
    try:
        text = err_path.read_text(errors="replace")
    except OSError:
        text = ""
    noise = not text.strip() or "AbortError" in text or "The operation was aborted" in text
    if rc not in (0, 130) and not noise:
        tail = [ui.safe(l) for l in text.splitlines() if l.strip()][-3:]
        ui.warn(f"Kilo's TUI ended with exit code {rc}")
        for line in tail:
            ui.hint(ui.shorten(line, ui.width() - 4))
        ui.hint(f"all of it: {ui.home_path(err_path)}")
    return 0 if noise else rc
