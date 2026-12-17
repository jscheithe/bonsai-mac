#!/usr/bin/env python3
"""Flatten every eval run and benchmark into CSV tables for the figures.

    python3 tools/figures/extract.py              # writes build/figures/data/*.csv
    python3 tools/figures/extract.py --out DIR

Reads evals/runs (dev/ too), evals/benches and the runs' logs; writes one table per
level, each row keyed by the run id (`run`):

  runs.csv           one row per run: setup, status, score on the hidden checks, metrics
  decode.csv         generation speed by context depth (run.json's decode_by_context)
  sessions.csv       one row per session (logs/iterations.jsonl)
  steps.csv          one row per model step (logs/iter-NN.jsonl): context, tokens, tools
  memory.csv         the 60 s memory samples (logs/memory-NN.jsonl)
  benches.csv        one row per benchmark size (evals/benches)
  checks.csv         each result line of a hidden check (checks/*.txt): every FAIL, and
                     the `ok` lines where a check lists them; `label` is for sorting by hand
  tasks.csv          the tasks T0 planned (plan/state.json)

Records from before 0.7 name model and profile the old way; bonsai.evals.names reads
both, so every row says model (bonsai, qwen4), quant (Q2_0, PTQ1_0, …) and profile
(fast, long, …). A run's harness comes from its run.json (pass records before patch
0027 say kilo for every pass). Standard library only, like bonsai.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from bonsai.evals import names  # noqa: E402

SCORE = re.compile(r"(\d+) passed, (\d+) failed")
CAUGHT = re.compile(r"(\d+) of (\d+)")

RUN_FIELDS = [
    "run", "dev", "date", "started", "finished", "suite", "suite_run", "problem", "mode",
    "harness", "model", "model_name", "quant", "profile", "setup", "context", "kv", "variant",
    "spec", "cpu_moe", "bonsai", "llama_server", "status", "stop_reason", "hours",
    "score_passed", "score_total", "score", "check_name", "check_summary", "all_checks_passed",
]
METRICS = [
    "sessions", "failed_sessions", "tasks_done", "steps", "requests", "tools", "tool_errors",
    "input_tokens", "cache_read_tokens", "output_tokens", "reasoning_chars", "reasoning_share",
    "budget_hits", "length_stops", "peak_context", "compactions", "context_full",
    "startup_seconds", "prefill_seconds", "prefill_tokens", "decode_seconds", "decode_tokens",
    "tool_seconds", "avg_tok_per_s", "peak_wired_gb", "min_available_gb", "swap_growth_gb",
    "peak_swap_gb", "peak_server_footprint_gb", "memory_pressure", "peak_power_w", "avg_power_w", "energy_wh",
]
SESSION_FIELDS = [
    "run", "n", "task", "title", "started", "seconds", "rc", "task_status", "plan_status",
    "next", "interrupted", "ended_early", "timed_out", "context_full", "replan", "nudged",
    "memory_full", "steps", "tools", "tool_errors", "context", "peak_context", "input_tokens",
    "cache_read_tokens", "output_tokens", "tok_per_s", "avg_tok_per_s", "first_step_s",
    "compactions", "peak_wired_gb", "min_available_gb", "peak_swap_gb", "swap_growth_gb",
    "peak_server_footprint_gb", "memory_pressure", "peak_power_w", "avg_power_w", "energy_wh", "files_edited",
]
STEP_FIELDS = [
    "run", "session", "step", "t", "context", "input", "output", "cache_read", "tok_per_s",
    "reasoning_chars", "text_chars", "tools", "tool_errors", "finish",
]
MEMORY_FIELDS = [
    "run", "session", "s", "step", "context", "wired_gb", "available_gb", "swap_gb",
    "compressed_gb", "server_gb", "pressure", "power_w", "power_from",
]
BENCH_FIELDS = [
    "bench", "dev", "suite", "suite_run", "started", "model", "quant", "profile", "setup",
    "llama_server", "spec", "cpu_moe", "context", "kv", "ubatch", "target_tokens",
    "prompt_tokens", "prefill_tps", "decode_tps", "decode_tokens", "wall_s", "load_s",
    "peak_wired_gb", "min_free_gb", "swap_growth_gb", "peak_swap_gb", "peak_server_footprint_gb",
    "paged_in_gb", "pressure", "draft_tokens", "draft_accepted", "error", "idle_wired_gb",
]


def read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def read_jsonl(path: Path):
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            yield item


def hidden_check(info: dict) -> dict | None:
    """The check the agent never saw: the one named "hidden …" (every problem has one)."""
    return next((c for c in info.get("checks") or [] if str(c.get("name", "")).startswith("hidden")), None)


def score(check: dict | None) -> tuple[int | None, int | None]:
    """Passed and total of a hidden check, from its summary ("43 passed, 1 failed").
    A check that didn't run ("FAIL: … do not link") counts 0 passed of an unknown total."""
    if check is None:
        return None, None
    m = SCORE.search(check.get("summary") or "")
    if m:
        passed, failed = int(m.group(1)), int(m.group(2))
        return passed, passed + failed
    return 0, None


def run_dirs():
    base = ROOT / "evals" / "runs"
    for d in sorted(base.iterdir()):
        if d.name == "dev":
            for dd in sorted(d.iterdir()):
                if (dd / "run.json").is_file():
                    yield dd, True
        elif (d / "run.json").is_file():
            yield d, False


def run_row(rdir: Path, dev: bool, info: dict) -> dict:
    check = hidden_check(info)
    passed, total = score(check)
    checks = info.get("checks") or []
    row = {
        "run": info.get("id") or rdir.name, "dev": int(dev),
        "date": (info.get("started") or "")[:10],
        "harness": info.get("harness") or "kilo",       # runs from before Pi recorded none
        "model": names.model_of(info), "model_name": names.model_name_of(info),
        "quant": names.quant_of(info), "profile": names.profile_of(info), "setup": names.setup(info),
        "hours": round((info.get("seconds") or 0) / 3600, 3),
        "score_passed": passed, "score_total": total,
        "check_name": check.get("name") if check else "",
        "check_summary": (check.get("summary") or "") if check else "",
        "all_checks_passed": int(bool(checks) and all(c.get("passed") for c in checks)),
    }
    for key in ("started", "finished", "suite", "suite_run", "problem", "mode", "context", "kv",
                "variant", "spec", "cpu_moe", "bonsai", "llama_server", "status", "stop_reason"):
        row[key] = info.get(key)
    metrics = info.get("metrics") or {}
    for key in METRICS:
        row[key] = metrics.get(key)
    return row


def fill_totals(rows: list[dict]) -> None:
    """A check that didn't run has no total: take the problem's from its other runs."""
    totals: dict[str, int] = {}
    for r in rows:
        if r["score_total"]:
            totals[r["problem"]] = max(totals.get(r["problem"], 0), r["score_total"])
    for r in rows:
        if r["score_passed"] is not None and not r["score_total"]:
            r["score_total"] = totals.get(r["problem"])
        if r["score_passed"] is not None and r["score_total"]:
            r["score"] = round(r["score_passed"] / r["score_total"], 4)


def decode_rows(run_id: str, info: dict):
    for item in (info.get("metrics") or {}).get("decode_by_context") or []:
        if len(item) < 4:
            continue
        start, tokens, seconds, requests = item[:4]
        yield {"run": run_id, "context_from": start, "tokens": tokens, "seconds": seconds,
               "requests": requests, "tok_per_s": round(tokens / seconds, 3) if seconds else None}


def session_rows(run_id: str, logs: Path):
    for s in read_jsonl(logs / "iterations.jsonl"):
        row = {k: s.get(k) for k in SESSION_FIELDS}
        row["run"] = run_id
        row["files_edited"] = len(s.get("files_edited") or [])
        yield row


def _fresh() -> dict:
    return {"reasoning_chars": 0, "text_chars": 0, "tools": "", "tool_errors": 0}


def step_rows(run_id: str, logs: Path):
    """One row per step_finish. Reasoning, text and tool calls before it belong to its step
    (Kilo reports tool calls before the step's end), and so do tool calls reported after it
    until the next step starts (Pi reports them after). Counted as bonsai.events counts."""
    for path in sorted(logs.glob("iter-*.jsonl")):
        m = re.match(r"iter-(\d+)\.jsonl$", path.name)
        if not m:
            continue
        session = int(m.group(1))
        t0 = None
        step = None
        pending = _fresh()
        n = 0
        for ev in read_jsonl(path):
            kind = ev.get("type")
            ts = ev.get("timestamp")
            if t0 is None and isinstance(ts, (int, float)):
                t0 = ts
            part = ev.get("part") or {}
            if kind in ("reasoning", "text", "step_start"):
                if step is not None:
                    yield step
                    step = None
                if kind != "step_start":
                    pending[kind + "_chars"] += len(part.get("text") or "")
            elif kind == "step_finish":
                if step is not None:
                    yield step
                n += 1
                tok = part.get("tokens") or {}
                gen = (part.get("metrics") or {}).get("generation")
                step = {
                    "run": run_id, "session": session, "step": n,
                    "t": round((ts - t0) / 1000, 1) if isinstance(ts, (int, float)) and t0 else None,
                    "context": tok.get("total"), "input": tok.get("input"),
                    "output": int(tok.get("output") or 0) + int(tok.get("reasoning") or 0),
                    "cache_read": (tok.get("cache") or {}).get("read"),
                    "tok_per_s": round(gen, 2) if isinstance(gen, (int, float)) and gen > 0 else None,
                    "finish": part.get("reason") or "", **pending,
                }
                pending = _fresh()
            elif kind == "tool_use":
                state = part.get("state") or {}
                failed = state.get("status") == "error" or (state.get("metadata") or {}).get("exit") not in (None, 0)
                into = step if step is not None else pending
                into["tools"] = ";".join(filter(None, [into["tools"], part.get("tool") or "?"]))
                into["tool_errors"] += int(failed)
        if step is not None:
            yield step
            step = None


def memory_rows(run_id: str, logs: Path):
    for path in sorted(logs.glob("memory-*.jsonl")):
        m = re.match(r"memory-(\d+)\.jsonl$", path.name)
        if not m:
            continue
        for s in read_jsonl(path):
            yield {"run": run_id, "session": int(m.group(1)), "s": s.get("s"), "step": s.get("step"),
                   "context": s.get("context"), "wired_gb": s.get("wired_gb"),
                   "available_gb": s.get("available_gb"), "swap_gb": s.get("swap_gb"),
                   "compressed_gb": s.get("compressed_gb"), "server_gb": s.get("server_gb"),
                   "pressure": s.get("pressure"), "power_w": s.get("power_w"),
                   "power_from": s.get("power_from")}


CHECK_LINE = re.compile(r"^(ok|FAIL)\b:?\s+(?:(visible|inferred|safety|hygiene)\s+)?(.*)$")


def check_rows(run_id: str, rdir: Path):
    """Each result line of a hidden check: every FAIL line, and the `ok` lines of checks
    that list them (ledger-import-vague, with its group: visible, inferred, ...)."""
    for path in sorted((rdir / "checks").glob("*.txt")):
        if not path.name.startswith("hidden"):
            continue
        for line in path.read_text(errors="replace").splitlines():
            m = CHECK_LINE.match(line.strip())
            if m:
                yield {"run": run_id, "check_file": path.name, "result": m.group(1).lower(),
                       "group": m.group(2) or "", "check": m.group(3)[:300], "label": ""}


def task_rows(run_id: str, rdir: Path):
    state = read_json(rdir / "plan" / "state.json") or {}
    for t in state.get("tasks") or []:
        if isinstance(t, dict):
            yield {"run": run_id, "task": t.get("id"), "title": t.get("title"), "status": t.get("status"),
                   "effort": t.get("effort"), "estimate_pct": t.get("estimate_pct"),
                   "files": len(t.get("files") or [])}


def bench_rows():
    base = ROOT / "evals" / "benches"
    for path in sorted(base.rglob("*.json")):
        info = read_json(path)
        if info is None:
            continue
        info.setdefault("kind", "bench")
        dev = int("dev" in path.relative_to(base).parts[:1])
        for r in info.get("results") or []:
            if not isinstance(r, dict):
                continue
            rec = dict(info, profile=r.get("profile") or info.get("profile"))
            row = {k: r.get(k) for k in BENCH_FIELDS}
            row.update({"bench": path.stem, "dev": dev, "suite": info.get("suite"),
                        "suite_run": info.get("suite_run"), "started": info.get("started"),
                        "model": names.model_of(rec), "quant": names.quant_of(rec),
                        "profile": names.profile_of(rec), "setup": names.setup(rec),
                        "llama_server": info.get("llama_server"), "idle_wired_gb": info.get("idle_wired_gb"),
                        "spec": r.get("spec") or info.get("spec"),
                        "cpu_moe": r.get("cpu_moe") if r.get("cpu_moe") is not None else info.get("cpu_moe")})
            yield row


def write(out: Path, name: str, fields: list[str], rows) -> int:
    path = out / f"{name}.csv"
    n = 0
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for row in rows:
            w.writerow(row)
            n += 1
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "figures" / "data")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)

    runs, decode, sessions, steps, memory, failed, tasks = [], [], [], [], [], [], []
    for rdir, dev in run_dirs():
        info = read_json(rdir / "run.json")
        if info is None:
            continue
        row = run_row(rdir, dev, info)
        rid = row["run"]
        runs.append(row)
        decode.extend(decode_rows(rid, info))
        logs = rdir / "logs"
        sessions.extend(session_rows(rid, logs))
        steps.extend(step_rows(rid, logs))
        memory.extend(memory_rows(rid, logs))
        failed.extend(check_rows(rid, rdir))
        tasks.extend(task_rows(rid, rdir))
    fill_totals(runs)

    counts = {
        "runs": write(a.out, "runs", RUN_FIELDS + METRICS, runs),
        "decode": write(a.out, "decode", ["run", "context_from", "tokens", "seconds", "requests", "tok_per_s"],
                        decode),
        "sessions": write(a.out, "sessions", SESSION_FIELDS, sessions),
        "steps": write(a.out, "steps", STEP_FIELDS, steps),
        "memory": write(a.out, "memory", MEMORY_FIELDS, memory),
        "benches": write(a.out, "benches", BENCH_FIELDS, bench_rows()),
        "checks": write(a.out, "checks", ["run", "check_file", "result", "group", "check", "label"], failed),
        "tasks": write(a.out, "tasks", ["run", "task", "title", "status", "effort", "estimate_pct", "files"],
                       tasks),
    }
    try:
        shown = a.out.relative_to(ROOT)
    except ValueError:
        shown = a.out
    print(f"wrote {shown}/: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
