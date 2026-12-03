#!/usr/bin/env python3
"""Print an example of the end of a `bonsai task` run for the README: the sessions table,
the trends and the "plan complete" summary.

The run is made up: the numbers resemble overnight runs of the parson-json-pointer
eval on the `long` profile, but no run had exactly these sessions. Every line is
rendered by bonsai's own code (task._final), so it looks exactly like the real thing.
"""
import atexit
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("FORCE_COLOR", "1")
HOME = Path(tempfile.mkdtemp(prefix="bonsai-example-"))
atexit.register(shutil.rmtree, HOME, True)
os.environ["HOME"] = str(HOME)            # paths print as ~/code/parson
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bonsai import task  # noqa: E402
from bonsai.plan import Plan  # noqa: E402

WINDOW = 98_304   # the `long` profile

# n, task, title, minutes, result, tools, peak context, t/s, wired GB, start-up s
SESSIONS = [
    ("T0", "plan the work", 21, "done", 14, 24_100, 6.4, 12.0, 41),
    ("T1", "find the JSON value API to build on", 34, "done", 19, 31_800, 6.1, 12.1, 38),
    ("T2", "write the token decoder helper", 26, "done", 11, 29_300, 6.2, 12.1, 37),
    ("T3", "write the array index parser", 41, "done", 17, 36_900, 5.8, 12.2, 39),
    ("T4", "add json_pointer_get", 78, "context full", 31, 71_200, 4.6, 12.6, 40),
    ("T4", "add json_pointer_get", 52, "done", 22, 48_400, 5.3, 12.4, 44),
    ("T5", "tests for json_pointer_get", 47, "done", 20, 42_700, 5.5, 12.3, 39),
    ("T6", "add json_pointer_set for objects", 66, "done", 26, 55_100, 5.0, 12.5, 42),
    ("T7", "json_pointer_set for arrays and \"-\"", 58, "done", 24, 51_600, 5.1, 12.4, 40),
    ("T8", "tests for json_pointer_set", 44, "done", 18, 45_900, 5.4, 12.3, 38),
    ("T9", "error cases and ownership on failure", 39, "done", 15, 40_200, 5.6, 12.3, 39),
    ("T10", "final check: make test and the headers", 18, "done", 9, 27_500, 6.3, 12.1, 36),
]


def main() -> None:
    project = HOME / "code" / "parson"
    plan = Plan(project)
    plan.create("Add JSON Pointer (RFC 6901) get/set to parson.c with tests; make test must pass")
    state = plan.load()
    state["status"] = "done"
    state["tasks"] = [{"id": f"T{i}", "title": "", "status": "done"} for i in range(11)]
    plan.state_path.write_text(json.dumps(state))
    plan.logs.mkdir(parents=True, exist_ok=True)

    start = datetime.now().replace(hour=21, minute=4, second=0) - timedelta(days=1)
    records, when = [], start
    for n, (tid, title, minutes, result, tools, peak, tps, wired, startup) in enumerate(SESSIONS, 1):
        records.append({
            "n": n, "task": tid, "title": title, "started": when.isoformat(timespec="seconds"),
            "seconds": minutes * 60 + 17 * n % 50, "rc": 0, "steps": tools + 3, "tools": tools,
            "tool_errors": 1 if n in (4, 8) else 0,
            "task_status": "in_progress" if result == "context full" else "done",
            "context_full": result == "context full", "peak_context": peak, "avg_tok_per_s": tps,
            "input_tokens": peak // 3, "cache_read_tokens": peak * tools // 2, "output_tokens": 2_000 + tools * 140,
            "peak_wired_gb": wired, "min_available_gb": round(15.6 - wired - 1.1, 1), "swap_growth_gb": 0.0,
            "memory_pressure": "normal", "first_step_s": startup, "peak_server_footprint_gb": round(wired - 0.4, 1),
        })
        when += timedelta(minutes=minutes + 1)
    (plan.logs / "iterations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))

    total = sum(r["seconds"] for r in records) + 60 * len(records)
    task._final(plan, time.monotonic() - total, len(records), 0, "plan complete", WINDOW)


if __name__ == "__main__":
    main()
