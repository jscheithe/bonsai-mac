"""`bonsai clean`: delete the agent sessions bonsai's runs left behind.

bonsai's own logs keep every event of a session, so the harness's own copy is
only needed while it runs; afterwards it clutters Kilo's session list, or Pi's
session folder in .bonsai/harness/pi/.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from . import kilo, ui
from . import harness as harnesses
from .plan import Plan, write_text_safe

# Titles bonsai gives its sessions: `<project or run> #03 T2: <task>` (task loop) and
# `eval <run id>` (eval runs in single mode).
BONSAI_TITLE = re.compile(r"^(.+ #\d{2,} T\d+: |eval \d{4}-\d{2}-\d{2}-)")


def clean_all(assume_yes: bool = False) -> int:
    """`bonsai clean --all`: every session bonsai left in Kilo, in any project or eval run.

    bonsai's own logs keep every session's events, so its Kilo sessions are only
    needed while they run. Kilo groups sessions by repository, which can't tell eval
    runs apart (they are all clones of one project), so bonsai's sessions are found
    by the titles it gives them. Sessions that are not idle are left alone. Pi keeps a
    task's sessions in its project, where `bonsai clean` finds them; here only the Pi
    settings folders of projects that no longer exist go."""
    pruned = harnesses.prune_config_roots()
    if pruned:
        ui.ok(f"removed Pi's settings folders of {pruned} project{'s' if pruned != 1 else ''} "
              "that no longer exist")
    try:
        k = kilo.require_kilo()
    except kilo.KiloError:
        ui.ok("Kilo is not installed, so it holds no sessions")
        ui.hint("Pi keeps a task's sessions in its project: bonsai clean -d <project>")
        return 0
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
    ui.title(f"{len(ours)} Kilo session{'s' if len(ours) != 1 else ''} from bonsai")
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
    """Delete the agent sessions of this project's task runs but the newest `keep`."""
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
    ui.title(f"{len(candidates)} agent session{'s' if len(candidates) != 1 else ''} from task runs")
    ui.table(["#", "task", "harness", "title", "when"],
             [[f"{r.get('n', 0):02d}", r.get("task", "?"), r.get("harness", "kilo"),
               ui.shorten(r.get("title", ""), 50),
               str(r.get("started", ""))[:16].replace("T", " ")] for r in candidates], indent=4)
    if keep:
        ui.hint(f"keeping the newest {keep} (--keep N to change)")
    if not ui.confirm("delete them?", assume_yes=assume_yes):
        ui.info("nothing deleted")
        return 0
    deleted = set()
    with ui.Spinner("deleting sessions") as sp:
        for r in candidates:
            if harnesses.get(r.get("harness") or "kilo").delete_session(plan.project, r["session_id"]):
                deleted.add(r["session_id"])
        sp.update(text=f"deleted {len(deleted)} of {len(candidates)} sessions")
    for r in records:
        if r.get("session_id") in deleted:
            r["session_deleted"] = True
    write_text_safe(path, plan.project, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    return 0 if len(deleted) == len(candidates) else 1
