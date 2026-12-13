"""Deleting the agent sessions a task run leaves behind.

bonsai's own logs keep every event of a session, so the harness's own copy (Pi's
session folder in .bonsai/harness/pi/, or Kilo's session list) is only needed while
it runs. A task run deletes a failed session right away and the others when it ends,
but the newest, which `bonsai watch --tui` can still show. Eval runs delete all of
theirs when they are collected (evals.report.drop_sessions).
"""
from __future__ import annotations

import json

from . import harness as harnesses
from .plan import Plan, write_text_safe


def tidy(plan: Plan, keep: int = 1) -> int:
    """Delete the sessions of this project's task runs but the newest `keep`, quietly:
    one that can't be deleted stays for the next run's turn. Returns how many went.
    Pi's settings folders of projects that no longer exist go too."""
    harnesses.prune_config_roots()
    path = plan.logs / "iterations.jsonl"
    records = []
    try:
        for line in path.read_text().splitlines():
            try:
                records.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        return 0
    sessions = [r for r in records if r.get("session_id") and not r.get("session_deleted")]
    deleted = set()
    for r in sessions[:-keep] if keep > 0 else sessions:
        if harnesses.get(r.get("harness") or "kilo").delete_session(plan.project, r["session_id"]):
            deleted.add(r["session_id"])
    if deleted:
        for r in records:
            if r.get("session_id") in deleted:
                r["session_deleted"] = True
        write_text_safe(path, plan.project, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records))
    return len(deleted)
