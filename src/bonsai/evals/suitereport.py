"""`bonsai eval report <suite>`: one page for a pass through a suite.

Writes evals/passes/<suite>/<pass>/report.md from the pass's runs and
benchmarks: outcomes, where the time went, generation speed per context band,
thinking (reasoning budget and output-limit stops) and memory. It is mechanical
and can be rewritten at any time; what the pass *means* goes in analysis.md next
to it, written by a person or a model, which this command never touches.
"""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

from .. import ui
from .. import config as cfg
from ..config import Settings
from . import report as run_report
from . import names
from .collection import EvalError
from .timing import BANDS, band_label, hours

DOC = "passes/<suite>/<pass>/"


def _memory(rdir: Path) -> dict:
    """Median and peak wired memory, least available memory over all samples of a run."""
    wired, avail = [], []
    for p in sorted((rdir / "logs").glob("memory-*.jsonl")):
        for line in p.read_text(errors="replace").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row.get("wired_gb"), (int, float)):
                wired.append(row["wired_gb"])
            if isinstance(row.get("available_gb"), (int, float)):
                avail.append(row["available_gb"])
    return {"wired_p50": statistics.median(wired) if wired else None,
            "wired_max": max(wired) if wired else None,
            "avail_min": min(avail) if avail else None}


def _gb(x) -> str:
    return f"{x:.1f}" if isinstance(x, (int, float)) else "–"


def _checks(info: dict) -> str:
    checks = info.get("checks") or []
    if not checks:
        return "not checked"
    bad = [c for c in checks if not c.get("passed")]
    if not bad:
        return "pass"
    def short(text: str) -> str:   # summaries can carry the author's home path; this page is shared
        text = re.sub(r"(/Users|/home)/[^/\s]+", "~", text or "failed")
        return text if len(text) <= 60 else text[:59] + "…"
    return "FAIL: " + "; ".join(f"{c.get('name')} ({short(c.get('summary'))})" for c in bad)


def _run_and_checks(info: dict) -> str:
    """The checks, after how the run ended unless it completed: a run the loop stopped can
    still pass every check (hard-16g: 124/124 after a task filled its context three times)."""
    status = info.get("status")
    if status in ("failed", "stopped", "timeout", "interrupted"):
        return f"run {status}; {_checks(info)}"
    return _checks(info)


def _who(e) -> str:
    who = e.model or e.profile or "default"
    return f"{who} · {e.harness}" + (f" · {e.variant}" if getattr(e, "variant", "") else "")


def build(root: Path, suite) -> str:
    """The markdown for the suite's pass `suite.run`."""
    run = suite.run
    pass_id = run.id if run else "?"
    lines = [f"# {suite.name}, pass `{pass_id}`", ""]
    if run:
        lines.append(f"- status: {run.status}; started {run.started or '?'}"
                     + (f", finished {run.finished}" if run.finished else ""))
    from .suites import follows_model
    model = (run.model if run else "") or (cfg.DEFAULT_FAMILY if follows_model(suite) else "")
    if model in cfg.FAMILIES:
        lines.append(f"- model: {cfg.FAMILIES[model].name} (`{model}`): the lines' lite, fast, long and max "
                     "are its profiles")
    column = "profile" if not any(e.model for e in suite.entries) else "profile or model"
    rows, speed_rows, notes, versions, machines = [], [], [], set(), set()
    benches = []
    for i, e in enumerate(suite.entries, 1):
        if e.kind == "bench":
            for rid, info in e.runs:
                benches.append((i, info))
            if not e.runs:
                notes.append(f"- line {i} (bench {e.profile}): not run")
            continue
        # a failed run that has session logs ran: it belongs in the tables
        ran = e.runs or [(rid, info) for rid, info in e.failed
                         if (root / "runs" / rid / "logs" / "iterations.jsonl").exists()]
        if not ran:
            state = "failed" if e.failed else ("attempted" if e.attempts else "not run")
            notes.append(f"- line {i} ({e.problem} {e.mode} {_who(e)}): {state}"
                         + (f" ({', '.join(rid for rid, _ in (e.failed or e.attempts))})"
                            if (e.failed or e.attempts) else ""))
            continue
        for rid, info in ran:
            rdir = root / "runs" / rid
            m = run_report.metrics(rdir) if (rdir / "logs" / "iterations.jsonl").exists() else (
                info.get("metrics") or {})
            mem = _memory(rdir)
            versions.add(f"bonsai {info.get('bonsai')}, {info.get('harness') or 'kilo'} "
                         f"{info.get(info.get('harness') or 'kilo') or '?'}")
            if info.get("machine"):
                machines.add(info["machine"])
            dec, pre = m.get("decode_seconds") or 0, m.get("prefill_seconds") or 0
            tps = f"{m['decode_tokens'] / dec:.1f}" if dec else "–"
            steps = m.get("steps") or 0
            rows.append([
                str(i), e.problem, e.mode, _who(e),
                _run_and_checks(info),
                ui.duration(info.get("seconds") or m.get("seconds") or 0),
                f"{m.get('sessions', 0)}" + (f" ({m['failed_sessions']} failed)" if m.get("failed_sessions") else ""),
                str(m.get("context_full", 0)) + (f" +{m['compactions']}c" if m.get("compactions") else ""),
                f"{(m.get('output_tokens') or 0) / 1000:.0f}K",
                hours(dec) if dec else "–", tps, hours(pre) if pre else "–",
                f"{m.get('budget_hits', 0)}/{steps}" if steps else "–",
                f"{_gb(mem['wired_p50'])} / {_gb(mem['wired_max'])}", _gb(mem["avail_min"]),
                f"`{rid}`",
            ])
            by = {lo: (tok, s) for lo, tok, s, _ in m.get("decode_by_context") or []}
            speed_rows.append([str(i), _who(e)] + [
                f"{by[lo][0] / by[lo][1]:.1f}" if lo in by and by[lo][1] >= 30 else "" for lo in BANDS])
    if machines:
        lines.append(f"- machine: {', '.join(sorted(machines))}")
    if versions:
        lines.append(f"- versions: {'; '.join(sorted(versions))}")
    lines += ["- written by `bonsai eval report " + suite.name + "`; interpretation goes in "
              "`analysis.md` next to this file", ""]
    if rows:
        head = ["#", "problem", "mode", column, "checks", "wall", "sessions", "ctx-full", "out",
                "generating", "t/s", "prompts", "budget hits", "wired p50 / max", "avail min", "run"]
        lines += ["## Runs", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        lines += ["| " + " | ".join(c.replace("|", "\\|") for c in r) + " |" for r in rows]
        lines += ["", "ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens "
                  "generated. generating / prompts: hours of decode and prefill from the server log. "
                  "budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.", ""]
        used = [j for j in range(len(BANDS)) if any(r[2 + j] for r in speed_rows)]
        if used:
            head = ["#", column] + [band_label(BANDS[j]) for j in used]
            lines += ["## Generation speed by context (tokens/s)", "",
                      "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
            lines += ["| " + " | ".join([r[0], r[1]] + [r[2 + j] for j in used]) + " |" for r in speed_rows]
            lines.append("")
    if benches:
        head = ["#", "model · profile", "KV", "ub", "prompt", "prefill t/s", "decode t/s", "wired", "server",
                "pressure", "note"]
        lines += ["## Benchmarks", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        for i, info in benches:
            for s in info.get("results") or []:
                lines.append("| " + " | ".join([
                    str(i), names.setup(info), str(info.get("kv")), str(info.get("ubatch") or 512),
                    f"{(s.get('prompt_tokens') or s.get('target_tokens') or 0) / 1000:.0f}K",
                    str(s.get("prefill_tps") or "–"), str(s.get("decode_tps") or "–"),
                    _gb(s.get("peak_wired_gb")), _gb(s.get("peak_server_footprint_gb")),
                    str(s.get("pressure") or ""), (s.get("error") or "")[:60].replace("|", "/"),
                ]) + " |")
        lines.append("")
    if notes:
        lines += ["## Not in the tables", ""] + notes + [""]
    return "\n".join(lines)


def write(root: Path, name: str, settings: Settings, run_ref: str = "") -> int:
    from . import suites   # suites imports this module's caller; avoid a cycle at import time
    try:
        full = suites.resolve_pass(root, name, ref=run_ref)[0].id if run_ref else ""
        suite = suites.parse(root, name, settings, check_models=False, suite_run=full)
    except EvalError as exc:
        ui.fail(str(exc))
        return 1
    if suite.run is None:
        ui.fail(f"suite {name} has no pass yet")
        return 1
    out = suites.passes_dir(root, name) / suite.run.id / "report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(root, suite))
    ui.ok(f"wrote {ui.home_path(out)}")
    analysis = out.parent / "analysis.md"
    if not analysis.exists():
        ui.hint(f"what the pass found and which defaults it supports goes in {ui.home_path(analysis)}")
    return 0
