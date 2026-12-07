"""Which bonsai runs are going on right now, on this machine.

Every `bonsai task` loop and every single-session eval run keeps a small file in
~/.local/state/bonsai/runners/<pid>.json while it runs. Whatever could cut a run
off (restarting the model server or Kilo's daemon, another run on a different
profile) asks here first, and `bonsai watch` and `bonsai status` find the running
task from any folder. Entries whose process is gone are dropped when read.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import config as cfg
from . import kilo, ui
from .plan import Plan
from .proc import pid_alive

def runners_dir() -> Path:
    return cfg.state_dir() / "runners"


def register(project: Path, local: bool, daemon: bool = False, profile: str = "", kind: str = "task",
             harness: str = "") -> dict:
    """Note this process as running sessions in `project`.

    kind "task": a `bonsai task` loop, which holds the plan lock; "single": a single-session
    eval run, which has no plan. `local`: it uses the local model server; `daemon`: its
    sessions live in Kilo's daemon; `harness`: pi or kilo (`bonsai steer` needs to know)."""
    info = {"project": str(project), "pid": os.getpid(), "local": local, "daemon": daemon, "profile": profile,
            "kind": kind, "harness": harness, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    runners_dir().mkdir(parents=True, exist_ok=True)
    (runners_dir() / f"{os.getpid()}.json").write_text(json.dumps(info) + "\n")
    return info


def unregister() -> None:
    try:
        (runners_dir() / f"{os.getpid()}.json").unlink()
    except OSError:
        pass


def _live(include_self: bool) -> list[dict]:
    found = []
    for path in sorted(runners_dir().glob("*.json")) if runners_dir().is_dir() else []:
        try:
            info = json.loads(path.read_text())
            pid = int(info["pid"])
            project = Path(info["project"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if pid == os.getpid() and not include_self:
            continue
        alive = Plan(project).lock_owner() == pid if info.get("kind", "task") == "task" else pid_alive(pid)
        if alive:
            found.append(info)
            continue
        try:
            path.unlink()               # its process is gone
        except OSError:
            pass
    return found


def running_tasks() -> list[dict]:
    """The runs going on now in other processes (stale entries are dropped)."""
    return _live(include_self=False)


def live_projects() -> set[Path]:
    """The working copies that have a run going on right now, in any process."""
    return {Path(r["project"]).resolve() for r in _live(include_self=True)}


def local_runs() -> list[dict]:
    """The runs of other processes that use the local model server."""
    return [r for r in running_tasks() if r.get("local", True)]


def active_project(local_only: bool = False) -> Path | None:
    """Project of the newest `bonsai task` loop on this machine, this process's included
    (with local_only: only one that uses the local model server)."""
    loops = [r for r in _live(include_self=True) if r.get("kind", "task") == "task"
             and not (local_only and r.get("local") is False)]
    newest = max(loops, key=lambda r: str(r.get("started", "")), default=None)
    return Path(newest["project"]) if newest else None


def resolve_task_dir(directory: str | None) -> Path:
    """--dir if given; else this directory if a run is active here; else the active run; else here."""
    if directory:
        return Path(directory).expanduser()
    here = Path.cwd()
    if Plan(here).exists() and Plan(here).lock_owner():
        return here
    return active_project() or here


def local_model_free(target, exclusive: bool) -> bool:
    """Can this run use the local model server? Two runs that need different profiles load
    them in turn, and each load ends the other's request ("upstream command exited
    prematurely"). With `exclusive` (eval runs: they measure the model alone) any other
    local run is in the way."""
    if target.profile is None:
        return True
    others = local_runs()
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
