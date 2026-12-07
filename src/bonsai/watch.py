"""`bonsai watch`: follow the running task from any terminal, in bonsai's view or Kilo's TUI.

The terminal view works for both harnesses (it reads bonsai's own logs); --tui
attaches Kilo's TUI to its daemon, which only Kilo runs have.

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

from . import config as cfg
from . import events, harness as harnesses, kilo, runners, ui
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


def _iteration(path: Path, project: Path, running: bool) -> tuple[int, str, str]:
    """(session number, task id, title) for this log, from iterations.jsonl."""
    m = re.search(r"iter-(\d+)", path.stem)
    n = int(m.group(1)) if m else 0
    task = title = ""
    try:
        for line in (path.parent / "iterations.jsonl").read_text().splitlines():
            rec = json.loads(line)
            if rec.get("n") == n:
                task, title = str(rec.get("task") or ""), str(rec.get("title") or "")
    except (OSError, ValueError):
        pass
    if not task and running:
        try:
            nxt = Plan.next_task(Plan(project).load())
            task, title = (nxt.id, nxt.title) if nxt else ("", "")
        except PlanError:
            pass
    return n, task, title


def _single_log(path: Path) -> bool:
    return path.parent.name == "logs" and path.parent.parent.joinpath("run.json").exists()


def session_label(path: Path, project: Path, running: bool) -> str:
    """'session 3 · T2 Parse the pointer' for iter-03.jsonl (or 'single session' in an eval run)."""
    n, task, title = _iteration(path, project, running)
    if task == "single" or (not task and _single_log(path)):
        return "single session" + (f" {n}" if n > 1 else "")
    return f"session {n}" + (f" {ui.DOT} {task}" if task else "") + (f" {title}" if title else "")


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
                for out in events.render(ev, root, verbose):
                    ui.say(out)
            elif verbose and line.strip():
                ui.say(f"{events.PAD}{ui.faint(ui.safe(line.rstrip()))}")
        return pos

    _header(current, project, True)
    pos = replay_lines(current)
    sp = ui.Spinner(stats.label or current.stem).begin()
    if stats.started_ms:
        sp.set_elapsed(max(0.0, time.time() - stats.started_ms / 1000))
    try:
        while True:
            time.sleep(0.5)
            newest = newest_log(project)
            if newest and newest != current:
                pos = pump(current, pos, stats)   # the session summary is the last line of the old log
                current, pos, stats = newest, 0, events.Stats()
                _header(current, project, True)
            pos = pump(current, pos, stats)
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
            sp.update(text=stats.label or current.stem, detail=events.live_detail(stats))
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


def harness_of(project: Path) -> str:
    """Which harness the run in `project` uses: its run.json, else its newest session record."""
    for info in (project / "run.json", project.parent / "run.json"):
        try:
            return json.loads(info.read_text()).get("harness") or "kilo"
        except (OSError, ValueError, AttributeError):
            continue
    for d in log_dirs(project):
        try:
            lines = (d / "iterations.jsonl").read_text().splitlines()
            return json.loads(lines[-1]).get("harness") or "kilo"
        except (OSError, ValueError, IndexError, AttributeError):
            continue
    return ""


def watch_tui(project: Path, settings: Settings) -> int:
    if harness_of(project) == "pi":
        ui.fail("--tui attaches Kilo's TUI to its daemon; this run uses Pi, which has none")
        ui.hint("bonsai watch --verbose shows every thought, command, output and diff of a Pi session")
        return 1
    k = harnesses.get("kilo").require()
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
