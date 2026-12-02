"""`bonsai watch`: follow the running task from any terminal, in bonsai's view or Kilo's TUI."""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

from . import events, kilo, preflight, ui
from .config import Settings
from .plan import Plan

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
    k = preflight.require_kilo_setup()
    daemon = kilo.ensure_daemon(k)
    if not daemon:
        ui.fail("could not start the Kilo daemon (`kilo daemon start`)")
        return 1
    ui.info(f"attaching Kilo to the shared daemon {daemon.url}")
    ui.hint("task sessions appear live in the session list (ctrl+x l); closing the TUI does not stop the task")
    return subprocess.call([str(k), "attach", daemon.url, "--dir", str(plan.project)], env=daemon.env())
