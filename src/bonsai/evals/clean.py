"""`bonsai eval clean`: delete failed and interrupted runs (or the ones you name)."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from .. import kilo, ui
from .. import config as cfg
from .collection import EvalError, _tracked, effective_info, read_info, resolve_run
from .report import _run_sessions


CLEAN_STATUSES = ("failed", "interrupted")   # what `bonsai eval clean` removes without being told


def _folder_size(path: Path) -> int:
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):   # does not follow links
        for name in filenames:
            try:
                total += os.lstat(os.path.join(dirpath, name)).st_size
            except OSError:
                pass
    return total


def _remove_tree(path: Path) -> None:
    """Delete a run folder. The agent wrote parts of it: links are removed, never followed,
    and folders it made read-only are made writable again (but never through a link)."""
    import stat as st

    def retry(func, p, _exc):
        parent = os.path.dirname(p)
        os.chmod(parent, os.lstat(parent).st_mode | st.S_IRWXU)
        if not os.path.islink(p) and os.path.isdir(p):
            os.chmod(p, os.lstat(p).st_mode | st.S_IRWXU)
        func(p)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=retry)


def clean(root: Path, refs: list[str], force: bool = False, assume_yes: bool = False) -> int:
    """`bonsai eval clean`: delete failed and interrupted runs and leftover run folders,
    or the runs named, with their working copies and their Kilo sessions."""
    runs_dir = root / "runs"
    found = []    # (folder, status)
    if refs:
        for ref in refs:
            folder = runs_dir / ref
            if folder.is_dir() and not (folder / "run.json").exists():
                found.append((folder, "no run.json"))
                continue
            rdir = resolve_run(root, ref)
            try:
                status = effective_info(rdir).get("status", "?")
            except (OSError, ValueError):
                status = "unreadable run.json"
            if status == "running" and not force:
                raise EvalError(f"{rdir.name} is marked running. If no run is going on any more "
                                "(it stopped without finishing), delete it with --force")
            found.append((rdir, status))
    elif runs_dir.is_dir():
        for folder in sorted(runs_dir.iterdir(), key=lambda f: f.name, reverse=True):   # newest first
            if not folder.is_dir() or folder.is_symlink():
                continue
            if not (folder / "run.json").exists():
                found.append((folder, "no run.json"))    # e.g. the clone failed
                continue
            try:
                status = effective_info(folder).get("status", "?")
            except (OSError, ValueError):
                found.append((folder, "unreadable run.json"))
                continue
            if status in CLEAN_STATUSES:
                found.append((folder, status))
    found = list(dict.fromkeys(found))
    if not found:
        ui.ok("no failed or interrupted runs to delete")
        ui.hint("a finished run is deleted only by name: bonsai eval clean <run>")
        return 0
    for folder, _ in found:
        if folder.is_symlink() or folder.resolve().parent != runs_dir.resolve():
            raise EvalError(f"{folder} is not a folder in {ui.home_path(runs_dir)}; not deleting it")

    sizes = {f: _folder_size(f) for f, _ in found}
    sessions = {f: _run_sessions(f) for f, _ in found}
    ui.title(f"{len(found)} run{'s' if len(found) != 1 else ''} to delete")
    rows = [[ui.accent(f.name), ui.error_text(status) if status != "complete" else status, ui.size(sizes[f]),
             str(len(sessions[f]) or "")] for f, status in found]
    ui.table(["run", "status", "size", "sessions"], rows, align="llrr", indent=4)
    ui.hint("the run folders, their working copies and their agent sessions go; nothing else")
    if not ui.confirm(f"Delete {'them' if len(found) != 1 else 'it'}?", assume_yes=assume_yes):
        ui.info("nothing deleted" + ("" if sys.stdin.isatty() else " (-y deletes without asking)"))
        return 0
    tracked = _tracked(root, [f for f, _ in found])
    k = cfg.find_kilo()
    gone = failed = 0
    with ui.Spinner("deleting runs") as sp:
        for folder, _ in found:
            try:
                harness = read_info(folder).get("harness") or "kilo"
            except (OSError, ValueError):
                harness = "kilo"
            if k and harness == "kilo":
                for sid in sessions[folder]:
                    kilo.delete_session(k, sid)   # a Pi run's sessions are in its repo/ and go with it
            try:
                _remove_tree(folder)
                gone += 1
            except OSError as exc:
                failed += 1
                ui.warn(f"{folder.name}: {exc}")
        sp.update(text=f"deleted {gone} run{'s' if gone != 1 else ''}, {ui.size(sum(sizes.values()))}")
    from .. import harness as harnesses
    harnesses.prune_config_roots()      # the Pi settings folders of the clones just deleted
    if not k and any(sessions.values()):
        ui.hint("Kilo isn't installed here, so the runs' Kilo sessions were left alone")
    if tracked:
        ui.hint(f"{tracked} of them were committed to git; commit the deletion too: "
                f"git add -A {ui.home_path(runs_dir)}")
    return 1 if failed else 0
