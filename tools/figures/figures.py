#!/usr/bin/env python3
"""Draw the write-up's figures as Vega-Lite specs, and a page that shows them all.

    python3 tools/figures/figures.py          # extract, then build/figures/site/
    python3 tools/figures/figures.py --no-extract

Writes build/figures/site/index.html (every figure, with tooltips; open it in a browser
or publish the folder on GitHub Pages) and specs/NN-name.vl.json, each spec with its data
inline, so one file is one figure. A spec renders anywhere Vega-Lite 6 does: the page,
the Vega editor, or `vl2svg` for a static image.

Each figure is one function below, `figNN_name(data) -> spec`; FIGURES lists them in
order. They read the tables extract.py writes. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = ROOT / "build" / "figures" / "data"
SITE = ROOT / "build" / "figures" / "site"
SCHEMA = "https://vega.github.io/schema/vega-lite/v6.json"

# -- look ---------------------------------------------------------------------------
# The reference palette of the dataviz method: categorical slots in a fixed order,
# hairline grid, secondary ink for axes and legends. Bonsai is always slot 1 (blue),
# Qwen4 slot 2 (orange); Bonsai's older Q2_0 file a lighter step of its blue.
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BONSAI, QWEN4, BONSAI_OLD = "#257de0", "#f47230", "#84b9f3"
GOOD, BAD, NEUTRAL = "#0aac23", "#dc3c3d", "#efefef"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
TZ = timezone(timedelta(hours=1))      # Vienna in December: run times are local, commits not

CONFIG = {
    "font": FONT,
    "background": "#ffffff",
    "padding": 12,
    "view": {"stroke": None, "continuousWidth": 560, "continuousHeight": 300},
    "title": {"anchor": "start", "color": INK, "fontSize": 15, "fontWeight": 600,
              "subtitleColor": INK2, "subtitleFontSize": 12, "subtitlePadding": 6, "offset": 14},
    "axis": {"gridColor": GRID, "domainColor": AXIS, "tickColor": AXIS, "labelColor": INK2,
             "titleColor": INK2, "labelFontSize": 11, "titleFontSize": 11, "titleFontWeight": "normal",
             "labelFlush": False},
    "axisX": {"grid": False},
    "axisBand": {"domain": False, "ticks": False},
    "legend": {"labelColor": INK2, "titleColor": INK2, "labelFontSize": 11, "titleFontSize": 11,
               "titleFontWeight": "normal", "orient": "top", "direction": "horizontal",
               "symbolStrokeWidth": 2, "labelLimit": 0},
    "header": {"labelColor": INK, "labelFontSize": 12, "labelFontWeight": 600, "titleColor": INK2,
               "labelAngle": 0, "labelOrient": "top", "labelAnchor": "start", "labelAlign": "left"},
    "line": {"strokeWidth": 2, "strokeCap": "round", "strokeJoin": "round"},
    "point": {"size": 70, "filled": True, "stroke": "#ffffff", "strokeWidth": 2, "opacity": 1},
    "bar": {"cornerRadiusEnd": 4, "maxBandSize": 24},
    "rule": {"color": INK2},
    "text": {"color": INK2, "fontSize": 11},
    "range": {"category": SLOTS},
    "concat": {"spacing": 28},
    "facet": {"spacing": 18},
}

MODEL_SCALE = {"domain": ["Bonsai", "Qwen4"], "range": [BONSAI, QWEN4]}
ENGINE_SCALE = {"domain": ["Bonsai Q2_0 (Homebrew llama.cpp)", "Bonsai PTQ1_0/PQ2_0 (PrismML build)", "Qwen4"],
                "range": [BONSAI_OLD, BONSAI, QWEN4]}
SHOWDOWN_SUITES = ("16g-defaults", "16g-vague-prompt", "16g-single-session", "16g-variety", "16g-hard")
NEW_QUANTS = ("PTQ1_0", "UD-IQ2_XXS")
MODEL_NAMES = {"bonsai": "Bonsai", "qwen4": "Qwen4"}
SHORT_PROBLEM = {
    "parson-array-find": "array-find (C)", "parson-json-pointer": "json-pointer (C)",
    "parson-json-patch": "json-patch (C)", "orderdesk-refactor": "orderdesk (Python)",
    "sqlite-reports": "sqlite-reports (SQL)", "signup-a11y": "signup-a11y (HTML/JS)",
    "semver-tests": "semver-tests (tests)", "sales-report": "sales-report (data)",
    "ledger-import-vague": "ledger, vague prompt",
}


# -- data ---------------------------------------------------------------------------
def load(name: str) -> list[dict]:
    with (DATA / f"{name}.csv").open(newline="") as f:
        return list(csv.DictReader(f))


def num(v, default=None):
    if v in (None, "", "None"):
        return default
    try:
        x = float(v)
    except ValueError:
        return default
    return int(x) if x.is_integer() else x


class Data:
    def __init__(self):
        self.runs = load("runs")
        self.by_id = {r["run"]: r for r in self.runs}
        self.decode = load("decode")
        self.sessions = load("sessions")
        self.steps = load("steps")
        self.memory = load("memory")
        self.benches = load("benches")
        self.checks = load("checks")
        self.tasks = load("tasks")

    def showdown(self) -> list[dict]:
        """The head-to-head: each problem, mode and profile on each model, the latest run
        that wasn't cut off (an interrupted one only if nothing else exists)."""
        cells: dict[tuple, list[dict]] = defaultdict(list)
        for r in self.runs:
            if (r["dev"] == "0" and r["suite"] in SHOWDOWN_SUITES and r["model"] in MODEL_NAMES
                    and r["quant"] in NEW_QUANTS and r["status"] != "running"):
                cells[(r["problem"], r["mode"], r["profile"], r["model"])].append(r)
        out = []
        for runs in cells.values():
            runs.sort(key=lambda r: (r["status"] != "interrupted", r["started"]))
            out.append(runs[-1])
        return out

    def sessions_of(self, run_id: str) -> list[dict]:
        return [s for s in self.sessions if s["run"] == run_id]


def engine(r: dict) -> str:
    if r["model"] == "qwen4":
        return "Qwen4"
    return ENGINE_SCALE["domain"][0] if r["quant"] == "Q2_0" else ENGINE_SCALE["domain"][1]


def cell_label(r: dict) -> str:
    mode = "one session" if r["mode"] == "single" else "task loop"
    extra = f", {r['profile']}" if r["profile"] not in ("fast", "") else ""
    return f"{SHORT_PROBLEM.get(r['problem'], r['problem'])} · {mode}{extra}"


def tip(*fields) -> list[dict]:
    return [{"field": f, "type": t} if isinstance(f, str) else f for f, t in fields]


def base(title: str, subtitle: str | list[str], **kw) -> dict:
    spec = {"$schema": SCHEMA, "title": {"text": title, "subtitle": subtitle}, "config": CONFIG}
    spec.update(kw)
    return spec


# -- 1 story ------------------------------------------------------------------------
def fig01_reference_job(d: Data) -> dict:
    rows = []
    for r in d.runs:
        if r["problem"] != "parson-json-pointer" or r["mode"] != "multi" or r["status"] not in (
                "complete", "stopped", "failed"):
            continue
        rows.append({"started": r["started"], "hours": num(r["hours"]), "engine": engine(r),
                     "passed": "all 44 passed" if num(r["score_passed"]) == 44 else "some failed",
                     "score": f"{r['score_passed']}/{r['score_total']}", "setup": r["setup"],
                     "harness": r["harness"], "bonsai": r["bonsai"], "run": r["run"]})
    marks = [
        {"date": "2026-12-06T00:00", "label": "Pi harness", "row": 0},
        {"date": "2026-12-08T00:00", "label": "fast (48K, f16) as default", "row": 0},
        {"date": "2026-12-14T12:00", "label": "Qwen4", "row": 1},
        {"date": "2026-12-15T09:00", "label": "PrismML build, PTQ1_0", "row": 0},
    ]
    return base(
        "From 14 hours to under one",
        ["Wall time of the reference job (parson-json-pointer, 44 hidden tests, task loop) for every finished run",
         "on one M1 Pro 16 GB. Filled: all 44 passed; hollow: one to four failed"],
        width=620, height=320,
        layer=[
            {"data": {"values": marks}, "mark": {"type": "rule", "strokeDash": [6, 4], "strokeWidth": 1.5},
             "encoding": {"x": {"field": "date", "type": "temporal"}}},
            *({"data": {"values": [m for m in marks if m["row"] == row]},
               "mark": {"type": "text", "align": "left", "dx": 4, "baseline": "top", "color": "#666666"},
               "encoding": {"x": {"field": "date", "type": "temporal"}, "y": {"value": 4 + 16 * row},
                            "text": {"field": "label"}}} for row in (0, 1)),
            {"data": {"values": rows},
             "mark": {"type": "point", "size": 90, "filled": False, "strokeWidth": 2},
             "encoding": {
                 "x": {"field": "started", "type": "temporal", "title": None,
                       "axis": {"format": "%-d %b", "tickCount": "day", "labelAngle": 0}},
                 "y": {"field": "hours", "type": "quantitative", "scale": {"type": "log", "domain": [0.5, 16]},
                       "title": "hours (log scale)", "axis": {"values": [0.5, 1, 2, 4, 8, 16]}},
                 "color": {"field": "engine", "type": "nominal", "scale": ENGINE_SCALE, "title": None},
                 "tooltip": tip(("run", "nominal"), ("setup", "nominal"), ("harness", "nominal"),
                                ("hours", "quantitative"), ("score", "nominal"), ("bonsai", "nominal")),
             }},
            {"data": {"values": rows}, "transform": [{"filter": "datum.passed == 'all 44 passed'"}],
             "mark": {"type": "point", "size": 90, "filled": True, "strokeWidth": 2},
             "encoding": {
                 "x": {"field": "started", "type": "temporal"},
                 "y": {"field": "hours", "type": "quantitative", "scale": {"type": "log", "domain": [0.5, 16]}},
                 "color": {"field": "engine", "type": "nominal", "scale": ENGINE_SCALE, "title": None},
                 "tooltip": tip(("run", "nominal"), ("setup", "nominal"), ("harness", "nominal"),
                                ("hours", "quantitative"), ("score", "nominal"), ("bonsai", "nominal")),
             }},
        ])


def fig02_decode_over_time(d: Data) -> dict:
    rows = [{"started": r["started"], "tok_s": num(r["avg_tok_per_s"]), "engine": engine(r), "kv": r["kv"],
             "setup": r["setup"], "run": r["run"], "problem": r["problem"]}
            for r in d.runs if num(r["avg_tok_per_s"]) and r["model"] in MODEL_NAMES]
    return base(
        "Generation speed, step by step",
        "Average tokens per second of each run's generation: f16 cache, then PrismML's kernels and the 1.6-bit file, then Qwen4",
        width=620, height=280, data={"values": rows},
        mark={"type": "point", "size": 60},
        encoding={
            "x": {"field": "started", "type": "temporal", "title": None,
                  "axis": {"format": "%-d %b", "tickCount": "day"}},
            "y": {"field": "tok_s", "type": "quantitative", "title": "tokens per second", "scale": {"zero": True}},
            "color": {"field": "engine", "type": "nominal", "scale": ENGINE_SCALE, "title": None},
            "shape": {"field": "kv", "type": "nominal", "title": "KV cache",
                      "scale": {"domain": ["f16", "q4_0"], "range": ["circle", "triangle-up"]}},
            "tooltip": tip(("run", "nominal"), ("setup", "nominal"), ("tok_s", "quantitative"), ("kv", "nominal")),
        })


def fig03_night_shift(d: Data) -> dict:
    bars = []
    for r in d.runs:
        secs = num(r["hours"], 0) * 3600
        if not r["started"] or secs < 120:
            continue
        start = datetime.fromisoformat(r["started"])
        end = start + timedelta(seconds=secs)
        cur = start
        while cur < end:
            day_end = datetime(cur.year, cur.month, cur.day) + timedelta(days=1)
            stop = min(end, day_end)
            bars.append({"day": cur.strftime("%Y-%m-%d"), "from": cur.hour + cur.minute / 60,
                         "to": (stop - datetime(cur.year, cur.month, cur.day)).total_seconds() / 3600,
                         "engine": engine(r) if r["model"] in MODEL_NAMES else "Qwen4",
                         "run": r["run"], "status": r["status"]})
            cur = stop
    commits = []
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%aI"], capture_output=True, text=True,
                             check=True).stdout
        for line in out.split():
            t = datetime.fromisoformat(line).astimezone(TZ)
            commits.append({"day": t.strftime("%Y-%m-%d"), "hour": t.hour + t.minute / 60})
    except (OSError, subprocess.CalledProcessError, ValueError):
        pass
    days = sorted({b["day"] for b in bars} | {c["day"] for c in commits})
    hours = sum(b["to"] - b["from"] for b in bars)
    y = {"field": "day", "type": "ordinal", "title": None, "sort": days,
         "axis": {"labelExpr": "timeFormat(toDate(datum.value + 'T12:00'), '%a %-d %b')"}}
    return base(
        "The Mac's night shift",
        f"Every eval run ({round(hours)} machine-hours) and every commit ({len(commits)}), by day and hour",
        width=620, height={"step": 22},
        layer=[
            {"data": {"values": bars}, "mark": {"type": "bar", "cornerRadius": 2, "height": 12},
             "encoding": {"y": y, "x": {"field": "from", "type": "quantitative", "title": "hour of day",
                                        "scale": {"domain": [0, 24]}, "axis": {"values": list(range(0, 25, 3))}},
                          "x2": {"field": "to"},
                          "color": {"field": "engine", "type": "nominal", "scale": ENGINE_SCALE, "title": None},
                          "tooltip": tip(("run", "nominal"), ("status", "nominal"))}},
            {"data": {"values": commits}, "mark": {"type": "tick", "color": INK, "thickness": 1, "size": 18,
                                                   "opacity": 0.7},
             "encoding": {"y": y, "x": {"field": "hour", "type": "quantitative"}}},
        ])


# -- 2 speed and memory --------------------------------------------------------------
def _bench_series(d: Data, picks: list[tuple[str, str, str]]) -> list[dict]:
    """picks: (bench file prefix, profile, series name)."""
    rows = []
    for prefix, profile, name in picks:
        for b in d.benches:
            if b["bench"].startswith(prefix) and b["profile"] == profile and num(b["decode_tps"]):
                rows.append({"series": name, "tokens": num(b["prompt_tokens"]), "tok_s": num(b["decode_tps"]),
                             "wired": num(b["peak_wired_gb"]), "bench": b["bench"]})
    return rows


def fig04_speed_by_context(d: Data) -> dict:
    panels = [
        ("Cache type (Bonsai Q2_0, Dec 3)", [
            ("2026-12-03-1329", "fast", "f16"), ("2026-12-03-1813", "long", "q4_0"),
            ("2026-12-03-1358", "q8-64k", "q8_0")]),
        ("Weights and build (48K, f16, Dec 15)", [
            ("2026-12-15-1833", "fast", "Q2_0, Homebrew"), ("2026-12-15-0900", "fast-prism", "Q2_0, PrismML"),
            ("2026-12-15-0956", "fast-pq2", "PQ2_0, PrismML"), ("2026-12-15-0914", "fast-ptq1", "PTQ1_0, PrismML")]),
        ("Model (Bonsai PTQ1_0 against Qwen4)", [
            ("2026-12-16-0006", "fast64-ptq1", "Bonsai, 64K f16"), ("2026-12-16-0113", "max-ptq1", "Bonsai, 192K q4_0"),
            ("2026-12-14-2320", "qwen4", "Qwen4, 48K f16"), ("2026-12-16-0830", "max192-qwen4", "Qwen4, 192K q4_0")]),
    ]
    charts = []
    for title, picks in panels:
        rows = _bench_series(d, picks)
        names = [p[2] for p in picks]
        colors = SLOTS[:len(names)]
        if title.startswith("Model"):
            colors = [BONSAI, BONSAI_OLD, QWEN4, "#f8b48f"]
        charts.append({
            "title": {"text": title, "fontSize": 12, "fontWeight": 600, "subtitle": ""},
            "data": {"values": rows}, "width": 300, "height": 220,
            "mark": {"type": "line", "point": {"size": 50}},
            "encoding": {
                "x": {"field": "tokens", "type": "quantitative", "title": "prompt tokens",
                      "axis": {"format": "~s"}},
                "y": {"field": "tok_s", "type": "quantitative", "title": "decode tokens per second",
                      "scale": {"domain": [0, 25]}},
                "color": {"field": "series", "type": "nominal", "title": None,
                          "scale": {"domain": names, "range": colors},
                          "legend": {"orient": "bottom", "direction": "vertical"}},
                "tooltip": tip(("series", "nominal"), ("tokens", "quantitative"), ("tok_s", "quantitative"),
                               ("wired", "quantitative"), ("bench", "nominal")),
            }})
    return base("Speed falls with context, unless the cache is f16",
                "Decode speed after one cold prompt of each size (bonsai bench, 128 tokens decoded)",
                hconcat=charts, resolve={"scale": {"color": "independent"}})


def fig05_memory_budget(d: Data) -> dict:
    gib = 2 ** 30
    weights = {"bonsai": 5993834848 / gib, "qwen4": 11876524128 / gib}
    kv_kib = {"bonsai": 64, "qwen4": 20}
    profiles = [   # (label, model, bench prefix, profile, context, kv, layers of experts on the CPU)
        ("Bonsai lite (48K q4_0)", "bonsai", "2026-12-16-2046", "lite", 49152, "q4_0", 0),
        ("Bonsai fast (48K f16)", "bonsai", "2026-12-16-2058", "fast", 49152, "f16", 0),
        ("Bonsai long (128K q4_0)", "bonsai", "2026-12-16-0047", "long-ptq1", 131072, "q4_0", 0),
        ("Bonsai max (192K q4_0)", "bonsai", "2026-12-16-0113", "max-ptq1", 196608, "q4_0", 0),
        ("Qwen4 lite (48K f16)", "qwen4", "2026-12-16-2319", "lite", 49152, "f16", 18),
        ("Qwen4 fast (48K f16)", "qwen4", "2026-12-16-2322", "fast", 49152, "f16", 10),
        ("Qwen4 long (96K q4_0)", "qwen4", "2026-12-16-1913", "long", 98304, "q4_0", 14),
        ("Qwen4 max (192K q4_0)", "qwen4", "2026-12-16-0830", "max192-qwen4", 196608, "q4_0", 18),
    ]
    parts = ["macOS (idle)", "weights on the GPU", "KV cache", "compute buffers, other", "not wired"]
    rows = []
    for label, model, prefix, profile, ctx, kv, cpu in profiles:
        bench = [b for b in d.benches if b["bench"].startswith(prefix) and b["profile"] == profile]
        if not bench:
            continue
        wired = max(num(b["peak_wired_gb"], 0) for b in bench)
        idle = num(bench[0]["idle_wired_gb"], 2.0) or 2.0
        if idle > 3:      # measured with another model still loaded: take a typical idle Mac
            idle = 2.0
        w = weights[model] - cpu * 0.23
        cache = ctx * kv_kib[model] / (4 if kv == "q4_0" else 1) / 2 ** 20
        other = max(wired - idle - w - cache, 0)
        values = [idle, w, cache, other, 16 - wired]
        for i, (part, v) in enumerate(zip(parts, values)):
            rows.append({"profile": label, "part": part, "order": i, "gb": round(v, 2), "wired": wired})
    return base(
        "Fitting into 16 GB",
        ["Peak wired memory per profile, split by estimate: weights from the file size (less the experts Qwen4",
         "keeps on the CPU), KV cache from its size per token; the rest is what the benchmark measured beyond"],
        width=560, height={"step": 30},
        layer=[
            {"data": {"values": rows}, "mark": {"type": "bar", "cornerRadius": 0, "stroke": "#ffffff",
                                                "strokeWidth": 2},
             "encoding": {
                 "y": {"field": "profile", "type": "nominal", "title": None, "sort": None},
                 "x": {"field": "gb", "type": "quantitative", "stack": "zero", "title": "GB",
                       "scale": {"domain": [0, 16]}, "axis": {"values": [0, 2, 4, 6, 8, 10, 12, 14, 16]}},
                 "color": {"field": "part", "type": "nominal", "title": None,
                           "scale": {"domain": parts, "range": ["#9c9c9c", BONSAI, SLOTS[2], SLOTS[6], NEUTRAL]}},
                 "order": {"field": "order"},
                 "tooltip": tip(("profile", "nominal"), ("part", "nominal"), ("gb", "quantitative"),
                                ("wired", "quantitative")),
             }},
            {"data": {"values": [{"x": 13.3}]}, "mark": {"type": "rule", "strokeDash": [6, 4], "strokeWidth": 1.5},
             "encoding": {"x": {"field": "x", "type": "quantitative"}}},
            {"data": {"values": [{"x": 13.3, "t": "slows sharply past ~13.3 GB wired"}]},
             "mark": {"type": "text", "align": "left", "dx": 4, "baseline": "bottom"},
             "encoding": {"x": {"field": "x", "type": "quantitative"}, "y": {"value": -4}, "text": {"field": "t"}}},
        ])


def _timeline(d: Data, run_id: str):
    """(start of each session in hours since the run began, by session number)."""
    sess = d.sessions_of(run_id)
    if not sess:
        return {}
    t0 = datetime.fromisoformat(sess[0]["started"])
    return {int(s["n"]): (datetime.fromisoformat(s["started"]) - t0).total_seconds() / 3600 for s in sess}


def fig06_memory_night(d: Data) -> dict:
    picks = [("2026-12-11-1919-m1pro-16g-parson-json-patch-multi-pi-fast", "Bonsai Q2_0 · fast, 7.2 h (11 Dec)"),
             ("2026-12-15-0059-m1pro-16g-parson-json-patch-multi-pi-qwen4", "Qwen4 · fast, 1.8 h (15 Dec)")]
    rows = []
    for run_id, label in picks:
        starts = _timeline(d, run_id)
        for m in d.memory:
            if m["run"] != run_id or int(m["session"]) not in starts:
                continue
            h = starts[int(m["session"])] + num(m["s"], 0) / 3600
            for key, name in (("wired_gb", "wired"), ("available_gb", "available"), ("swap_gb", "swap")):
                if num(m[key]) is not None:
                    rows.append({"run": label, "hours": round(h, 3), "measure": name, "gb": num(m[key]),
                                 "session": int(m["session"])})
    measures = ["wired", "available", "swap"]
    return base(
        "A night of memory",
        "The same hard problem (parson-json-patch, task loop): memory sampled every minute, sessions back to back",
        data={"values": rows},
        facet={"row": {"field": "run", "type": "nominal", "title": None, "sort": [p[1] for p in picks]}},
        resolve={"scale": {"x": "independent"}},
        spec={"width": 600, "height": 150, "layer": [
            {"mark": {"type": "line", "strokeWidth": 1.5},
             "encoding": {"x": {"field": "hours", "type": "quantitative", "title": "hours since the run started"},
                          "y": {"field": "gb", "type": "quantitative", "title": "GB", "scale": {"domain": [0, 16]}},
                          "color": {"field": "measure", "type": "nominal", "title": None,
                                    "scale": {"domain": measures, "range": [SLOTS[6], SLOTS[2], SLOTS[7]]}},
                          "detail": {"field": "session"},
                          "tooltip": tip(("measure", "nominal"), ("gb", "quantitative"), ("hours", "quantitative"),
                                         ("session", "quantitative"))}},
            {"mark": {"type": "rule", "strokeDash": [6, 4], "strokeWidth": 1.5},
             "encoding": {"y": {"datum": 13.3}}},
        ]})


def fig07_where_time_goes(d: Data) -> dict:
    tot = defaultdict(lambda: defaultdict(float))
    for r in d.showdown():
        secs = num(r["hours"], 0) * 3600
        dec, pre = num(r["decode_seconds"], 0), num(r["prefill_seconds"], 0)
        share = num(r["reasoning_share"], 0)
        m = MODEL_NAMES[r["model"]]
        tot[m]["thinking (reasoning tokens)"] += dec * share
        tot[m]["writing (answer and tool calls)"] += dec * (1 - share)
        tot[m]["reading prompts"] += pre
        tot[m]["tools, start-up, other"] += max(secs - dec - pre, 0)
    parts = list(next(iter(tot.values())).keys()) if tot else []
    rows = []
    for m, parts_ in tot.items():
        whole = sum(parts_.values())
        for i, (p, v) in enumerate(parts_.items()):
            rows.append({"model": m, "part": p, "order": i, "share": v / whole, "hours": round(v / 3600, 1)})
    return base(
        "Where an hour goes",
        "Share of wall time over all showdown runs so far: generating (split into thinking and writing), reading prompts, the rest",
        width=560, height={"step": 34}, data={"values": rows},
        mark={"type": "bar", "cornerRadius": 0, "stroke": "#ffffff", "strokeWidth": 2},
        encoding={"y": {"field": "model", "type": "nominal", "title": None},
                  "x": {"field": "share", "type": "quantitative", "stack": "normalize", "title": None,
                        "axis": {"format": "%"}},
                  "color": {"field": "part", "type": "nominal", "title": None,
                            "scale": {"domain": parts, "range": [SLOTS[6], SLOTS[2], SLOTS[3], "#c2c2c2"]}},
                  "order": {"field": "order"},
                  "tooltip": tip(("model", "nominal"), ("part", "nominal"),
                                 ({"field": "share", "type": "quantitative", "format": ".0%"}, None),
                                 ("hours", "quantitative"))})


def fig08_tricks(d: Data) -> dict:
    drafts = _bench_series(d, [
        ("2026-12-15-0914", "fast-ptq1", "Bonsai, no drafts"), ("2026-12-15-1852", "fast-mtp", "Bonsai, MTP drafts"),
        ("2026-12-15-0931", "fast-ngram", "Bonsai, n-gram drafts"),
        ("2026-12-16-1834", "fast", "Qwen4, no drafts"), ("2026-12-16-1839", "mtp-qwen4", "Qwen4, MTP 2 tokens"),
        ("2026-12-16-1844", "mtp1-qwen4", "Qwen4, MTP 1 token")])
    for r in drafts:
        r["model"] = r["series"].split(",")[0]
        v = r["series"].split(", ")[1]
        r["variant"] = "no drafts" if v == "no drafts" else ("n-gram drafts" if "n-gram" in v else "MTP drafts")
    cpu = []
    for prefix, profile, layers in (("2026-12-14-2334", "qwen4-cpu6", 6), ("2026-12-16-0407", "fast-qwen4", 8),
                                    ("2026-12-14-2320", "qwen4", 10), ("2026-12-14-2327", "lite", 18)):
        for b in d.benches:
            if b["bench"].startswith(prefix) and b["profile"] == profile and num(b["decode_tps"]):
                cpu.append({"layers": layers, "tokens": num(b["prompt_tokens"]), "tok_s": num(b["decode_tps"]),
                            "wired": num(b["peak_wired_gb"]), "paged_in": num(b["paged_in_gb"])})
    left = {
        "title": {"text": "Speculative drafts", "fontSize": 12, "subtitle": "decode tokens per second by prompt size"},
        "data": {"values": drafts}, "width": 300, "height": 220,
        "mark": {"type": "line", "point": {"size": 50}},
        "encoding": {"x": {"field": "tokens", "type": "quantitative", "title": "prompt tokens", "axis": {"format": "~s"}},
                     "y": {"field": "tok_s", "type": "quantitative", "title": "tokens per second",
                           "scale": {"domain": [0, 25]}},
                     "color": {"field": "model", "type": "nominal", "scale": MODEL_SCALE, "title": None,
                               "legend": {"orient": "bottom", "direction": "vertical"}},
                     "strokeDash": {"field": "variant", "type": "nominal", "title": None,
                                    "scale": {"domain": ["no drafts", "MTP drafts", "n-gram drafts"],
                                              "range": [[1, 0], [6, 3], [2, 2]]},
                                    "legend": {"orient": "bottom", "direction": "vertical", "symbolType": "stroke",
                                               "symbolStrokeWidth": 2, "symbolSize": 400}},
                     "detail": {"field": "series"},
                     "tooltip": tip(("series", "nominal"), ("tokens", "quantitative"), ("tok_s", "quantitative"),
                                    ("wired", "quantitative"))}}
    right = {
        "title": {"text": "Qwen4: experts kept on the CPU", "fontSize": 12,
                  "subtitle": "decode at a 4K prompt; label: GB read back from the SSD"},
        "data": {"values": cpu}, "width": 260, "height": 220,
        "transform": [{"filter": "datum.tokens < 5000"}],
        "layer": [{"mark": {"type": "bar", "color": QWEN4}}, {
            "mark": {"type": "text", "dy": -8},
            "encoding": {"text": {"field": "paged_in", "type": "quantitative", "format": ".1f"}}}],
        "encoding": {"x": {"field": "layers", "type": "ordinal", "title": "layers of experts on the CPU",
                           "axis": {"labelAngle": 0}},
                     "y": {"field": "tok_s", "type": "quantitative", "title": "tokens per second",
                           "scale": {"domain": [0, 30]}},
                     "tooltip": tip(("layers", "ordinal"), ("tokens", "quantitative"), ("tok_s", "quantitative"),
                                    ("wired", "quantitative"), ("paged_in", "quantitative"))}}
    return base("Tricks that didn't pay",
                "Drafting tokens made both models slower on the M1 Pro; for Qwen4, more experts on the GPU help only while memory lasts",
                hconcat=[left, right], resolve={"scale": {"color": "independent"}})


# -- 3 showdown --------------------------------------------------------------------
def _pairs(d: Data):
    """Problem cells with a finished (or stopped) run on both models."""
    cells = defaultdict(dict)
    for r in d.showdown():
        if r["status"] != "interrupted":
            cells[cell_label(r)][r["model"]] = r
    return {k: v for k, v in cells.items() if len(v) == 2}


def fig09_scoreboard(d: Data) -> dict:
    rows = []
    order = []
    for r in sorted(d.showdown(), key=lambda r: (r["mode"] != "single", r["problem"], r["profile"])):
        label = cell_label(r)
        if label not in order:
            order.append(label)
        score = num(r["score"])
        done = r["status"] == "complete"
        rows.append({"cell": label, "model": MODEL_NAMES[r["model"]], "score": score,
                     "text": f"{r['score_passed']}/{r['score_total']} · {float(r['hours']):.1f} h"
                             + ("" if done else f" ({r['status']})"),
                     "run": r["run"], "status": r["status"]})
    for label in order:
        have = {x["model"] for x in rows if x["cell"] == label}
        for m in ("Bonsai", "Qwen4"):
            if m not in have:
                rows.append({"cell": label, "model": m, "score": None, "text": "pending", "run": "", "status": ""})
    return base(
        "The scoreboard",
        "Hidden checks passed, and wall time, for each problem on each model (one run each; pending cells are still to run)",
        data={"values": rows}, width=360, height={"step": 30},
        encoding={"y": {"field": "cell", "type": "nominal", "title": None, "sort": order},
                  "x": {"field": "model", "type": "nominal", "title": None, "axis": {"orient": "top", "labelAngle": 0}}},
        layer=[
            {"mark": {"type": "rect", "cornerRadius": 4, "stroke": "#ffffff", "strokeWidth": 3},
             "encoding": {"color": {"field": "score", "type": "quantitative", "title": "share passed",
                                    "scale": {"domain": [0, 1], "range": [NEUTRAL, SEQ[4]]},
                                    "legend": {"format": "%", "direction": "horizontal", "gradientLength": 160}},
                          "tooltip": tip(("run", "nominal"), ("text", "nominal"), ("status", "nominal"))}},
            {"mark": {"type": "text", "fontSize": 11},
             "encoding": {"text": {"field": "text"},
                          "color": {"condition": {"test": "datum.score > 0.6", "value": "#ffffff"}, "value": INK}}},
        ])


def fig10_faster_not_better(d: Data) -> dict:
    rows = []
    for label, pair in _pairs(d).items():
        b, q = pair["bonsai"], pair["qwen4"]
        rows.append({"cell": label, "sooner": round(num(b["hours"]) / num(q["hours"]), 2),
                     "diff": round(100 * (num(q["score"]) - num(b["score"])), 1),
                     "better": "Qwen4" if num(q["score"]) > num(b["score"]) else (
                         "Bonsai" if num(q["score"]) < num(b["score"]) else "same"),
                     "scores": f"Bonsai {b['score_passed']}/{b['score_total']}, "
                               f"Qwen4 {q['score_passed']}/{q['score_total']}",
                     "hours": f"Bonsai {float(b['hours']):.1f} h, Qwen4 {float(q['hours']):.1f} h"})
    order = [r["cell"] for r in sorted(rows, key=lambda r: -r["sooner"])]
    y = {"field": "cell", "type": "nominal", "title": None, "sort": order}
    left = {"title": {"text": "Qwen4 finished … times sooner", "fontSize": 12, "subtitle": ""},
            "width": 240, "height": {"step": 26}, "data": {"values": rows},
            "layer": [{"mark": {"type": "bar", "color": QWEN4},
                       "encoding": {"y": y, "x2": {"datum": 1},
                                    "x": {"field": "sooner", "type": "quantitative", "title": "times sooner",
                                                  "scale": {"type": "log", "domain": [0.5, 8]},
                                                  "axis": {"values": [0.5, 1, 2, 4, 8]}},
                                    "tooltip": tip(("cell", "nominal"), ("hours", "nominal"),
                                                   ("sooner", "quantitative"))}},
                      {"mark": {"type": "rule", "strokeDash": [6, 4], "strokeWidth": 1.5},
                       "encoding": {"x": {"datum": 1}}}]}
    right = {"title": {"text": "Hidden checks passed, Qwen4 minus Bonsai", "fontSize": 12, "subtitle": ""},
             "width": 240, "height": {"step": 26}, "data": {"values": rows},
             "layer": [{"mark": {"type": "bar"},
                        "encoding": {"y": dict(y, axis=None),
                                     "x": {"field": "diff", "type": "quantitative", "title": "percentage points",
                                           "scale": {"domain": [-100, 100]}},
                                     "color": {"field": "better", "type": "nominal", "title": "better",
                                               "scale": {"domain": ["Bonsai", "Qwen4", "same"],
                                                         "range": [BONSAI, QWEN4, AXIS]}},
                                     "tooltip": tip(("cell", "nominal"), ("scores", "nominal"),
                                                    ("diff", "quantitative"))}},
                       {"mark": {"type": "rule", "color": AXIS}, "encoding": {"x": {"datum": 0}}}]}
    return base("Faster, not always better",
                "Each problem both models have finished (one run each): how much sooner Qwen4 was, and how its score compares",
                hconcat=[left, right], spacing=12)


def fig11_speed_or_tokens(d: Data) -> dict:
    rows = []
    for label, pair in _pairs(d).items():
        b, q = pair["bonsai"], pair["qwen4"]
        if not (num(b["output_tokens"]) and num(q["output_tokens"]) and num(b["avg_tok_per_s"])
                and num(q["avg_tok_per_s"])):
            continue
        speed = num(q["avg_tok_per_s"]) / num(b["avg_tok_per_s"])
        tokens = num(b["output_tokens"]) / num(q["output_tokens"])
        rows.append({"cell": label, "speed": round(speed, 2), "tokens": round(tokens, 2),
                     "time": round(num(b["hours"]) / num(q["hours"]), 2)})
    iso = [{"k": k, "x": x, "y": k / x,
            "label": ("same time" if k == 1 else f"{k:g}× sooner") if x == 2.5 else ""}
           for k in (1, 2, 4) for x in (0.5, 1, 1.5, 2, 2.5)]
    return base(
        "Faster decoding, or fewer tokens?",
        ["Qwen4 against Bonsai on each problem: how much faster it generates, and how many fewer tokens it needs.",
         "Their product is roughly how much sooner it finishes (grey curves)"],
        width=440, height=380,
        layer=[
            {"data": {"values": iso}, "mark": {"type": "line", "color": AXIS, "strokeWidth": 1},
             "encoding": {"x": {"field": "x", "type": "quantitative"}, "y": {"field": "y", "type": "quantitative"},
                          "detail": {"field": "k"}}},
            {"data": {"values": [i for i in iso if i["label"]]},
             "mark": {"type": "text", "align": "left", "dx": 4},
             "encoding": {"x": {"field": "x", "type": "quantitative"}, "y": {"field": "y", "type": "quantitative"},
                          "text": {"field": "label"}}},
            {"data": {"values": rows}, "mark": {"type": "point", "size": 80, "color": QWEN4},
             "encoding": {"x": {"field": "speed", "type": "quantitative", "title": "Qwen4's generation speed, × Bonsai's",
                                "scale": {"type": "log", "domain": [0.5, 3]}},
                          "y": {"field": "tokens", "type": "quantitative",
                                "title": "Bonsai's output tokens ÷ Qwen4's (log)",
                                "scale": {"type": "log", "domain": [0.25, 8]}},
                          "tooltip": tip(("cell", "nominal"), ("speed", "quantitative"), ("tokens", "quantitative"),
                                         ("time", "quantitative"))}},
            {"data": {"values": [r for r in rows if abs(r["tokens"] - 1) > 0.35]},
             "mark": {"type": "text", "align": "left", "dx": 7, "fontSize": 10},
             "encoding": {"x": {"field": "speed", "type": "quantitative"}, "y": {"field": "tokens", "type": "quantitative"},
                          "text": {"field": "cell"}}},
        ])


def fig12_single_or_loop(d: Data) -> dict:
    rows = []
    for r in d.showdown():
        if r["profile"] != "fast" or r["problem"] in ("parson-json-pointer", "parson-json-patch", "orderdesk-refactor",
                                                      "ledger-import-vague"):
            continue
        rows.append({"problem": SHORT_PROBLEM.get(r["problem"], r["problem"]), "model": MODEL_NAMES[r["model"]],
                     "mode": "one session" if r["mode"] == "single" else "task loop",
                     "hours": num(r["hours"]), "score": num(r["score"]),
                     "text": f"{r['score_passed']}/{r['score_total']}", "status": r["status"], "run": r["run"]})
    return base(
        "One session or the task loop",
        "The same problems in one session and in the task loop (fast profile). Hollow: some hidden checks failed",
        data={"values": rows},
        facet={"column": {"field": "model", "type": "nominal", "title": None}},
        spec={"width": 300, "height": {"step": 40}, "layer": [
            {"mark": {"type": "line", "color": AXIS, "strokeWidth": 2},
             "encoding": {"y": {"field": "problem", "type": "nominal", "title": None},
                          "x": {"field": "hours", "type": "quantitative", "title": "hours"},
                          "detail": {"field": "problem"}}},
            {"mark": {"type": "point", "size": 90},
             "encoding": {"y": {"field": "problem", "type": "nominal"},
                          "x": {"field": "hours", "type": "quantitative"},
                          "color": {"field": "model", "type": "nominal", "scale": MODEL_SCALE, "legend": None},
                          "shape": {"field": "mode", "type": "nominal", "title": None,
                                    "scale": {"domain": ["one session", "task loop"], "range": ["circle", "square"]}},
                          "fillOpacity": {"condition": {"test": "datum.score == 1", "value": 1}, "value": 0},
                          "stroke": {"field": "model", "type": "nominal", "scale": MODEL_SCALE, "legend": None},
                          "tooltip": tip(("problem", "nominal"), ("mode", "nominal"), ("hours", "quantitative"),
                                         ("text", "nominal"), ("status", "nominal"), ("run", "nominal"))}},
            *({"transform": [{"filter": f"datum.mode == '{mode}'"}],
               "mark": {"type": "text", "fontSize": 10, "baseline": "middle", "dy": dy, "color": INK2},
               "encoding": {"y": {"field": "problem", "type": "nominal"},
                            "x": {"field": "hours", "type": "quantitative"}, "text": {"field": "text"}}}
              for mode, dy in (("one session", -13), ("task loop", 13))),
        ]})


def fig13_vague(d: Data) -> dict:
    runs = [r for r in d.runs if r["problem"] == "ledger-import-vague" and r["status"] == "complete"]
    runs.sort(key=lambda r: r["started"])
    names = {}
    for r in runs:
        names[r["run"]] = f"{MODEL_NAMES.get(r['model'], r['model'])} ({datetime.fromisoformat(r['started']):%-d %b})" \
                          f" {r['score_passed']}/{r['score_total']}"
    rows, order = [], []
    for c in d.checks:
        if c["run"] in names and c["group"]:
            key = f"{c['group']}: {c['check']}"
            if key not in order:
                order.append(key)
            rows.append({"run": names[c["run"]], "check": key, "group": c["group"],
                         "result": "passed" if c["result"] == "ok" else "failed"})
    return base(
        "What a vague request gets",
        ["ledger-import-vague asks only to make two bank exports import. 4 checks test that; 16 test what a careful",
         "developer would also do: formats it implies, bad input, and tests and docs"],
        data={"values": rows}, width={"step": 110}, height={"step": 18},
        encoding={"y": {"field": "check", "type": "nominal", "title": None, "sort": order,
                        "axis": {"labelLimit": 420}},
                  "x": {"field": "run", "type": "nominal", "title": None, "sort": list(names.values()),
                        "axis": {"orient": "top", "labelAngle": 0, "labelLimit": 160}}},
        layer=[
            {"mark": {"type": "rect", "cornerRadius": 3, "stroke": "#ffffff", "strokeWidth": 2},
             "encoding": {"color": {"field": "result", "type": "nominal", "title": None,
                                    "scale": {"domain": ["passed", "failed"], "range": ["#cfeed4", "#f8cfcf"]}},
                          "tooltip": tip(("run", "nominal"), ("check", "nominal"), ("result", "nominal"))}},
            {"mark": {"type": "text", "fontSize": 12},
             "encoding": {"text": {"condition": {"test": "datum.result == 'passed'", "value": "✓"}, "value": "✗"},
                          "color": {"condition": {"test": "datum.result == 'passed'", "value": "#006c10"},
                                    "value": BAD}}},
        ])


FAIL_KINDS = [
    ("doesn't build or link", re.compile(r"do not link|does not compile|not compile|missing or misdeclared", re.I)),
    ("crashes, leaks or overflows", re.compile(r"leak|double free|overflow|crash|abort|segfault|traceback", re.I)),
    ("check not met", re.compile(r".")),
]


def fig14_how_they_fail(d: Data) -> dict:
    picked = {r["run"]: r for r in d.showdown()}
    counts = Counter()
    for c in d.checks:
        r = picked.get(c["run"])
        if r is None or c["result"] != "fail" or r["status"] == "interrupted":
            continue
        kind = c["label"] or next(k for k, rx in FAIL_KINDS if rx.search(c["check"]))
        counts[(MODEL_NAMES[r["model"]], cell_label(r), kind)] += 1
    rows = [{"model": m, "problem": p, "kind": k, "failed": n} for (m, p, k), n in counts.items()]
    kinds = [k for k, _ in FAIL_KINDS]
    return base(
        "How they fail",
        "Failed hidden checks in the showdown runs, sorted by a rough keyword rule until each is labelled by hand",
        data={"values": rows}, width=520, height={"step": 26},
        facet={"row": {"field": "model", "type": "nominal", "title": None}},
        spec={"width": 520, "height": {"step": 24},
              "mark": {"type": "bar", "cornerRadius": 0, "stroke": "#ffffff", "strokeWidth": 2},
              "encoding": {"y": {"field": "problem", "type": "nominal", "title": None},
                           "x": {"field": "failed", "type": "quantitative", "stack": "zero",
                                 "title": "failed hidden checks"},
                           "color": {"field": "kind", "type": "nominal", "title": None,
                                     "scale": {"domain": kinds, "range": [SLOTS[6], SLOTS[7], "#9c9c9c"]}},
                           "tooltip": tip(("problem", "nominal"), ("kind", "nominal"), ("failed", "quantitative"))}},
        resolve={"scale": {"y": "independent"}})


# -- 4 agent behaviour ---------------------------------------------------------------
def fig15_anatomy(d: Data) -> dict:
    picks = [r for r in d.showdown() if r["problem"] == "parson-json-pointer" and r["mode"] == "multi"]
    picks.sort(key=lambda r: r["model"])
    rows, labels = [], []
    for r in picks:
        name = f"{MODEL_NAMES[r['model']]}: {r['score_passed']}/{r['score_total']} in {float(r['hours']):.1f} h"
        starts = _timeline(d, r["run"])
        for s in d.sessions_of(r["run"]):
            n = int(s["n"])
            labels.append({"run": name, "h": starts[n], "task": s["task"],
                           "full": s["context_full"] == "True", "nudged": s["nudged"] == "True",
                           "title": s["title"], "minutes": round(num(s["seconds"], 0) / 60)})
        for st in d.steps:
            if st["run"] == r["run"] and num(st["context"]) and int(st["session"]) in starts:
                rows.append({"run": name, "h": round(starts[int(st["session"])] + num(st["t"], 0) / 3600, 4),
                             "context": num(st["context"]), "session": int(st["session"]), "model": MODEL_NAMES[r["model"]]})
    order = sorted({x["run"] for x in rows})
    return base(
        "Anatomy of a task run",
        "The medium problem on both models: each session's context as it grows, a fresh session per task (labels: the task)",
        facet={"row": {"field": "run", "type": "nominal", "title": None, "sort": order}},
        data={"values": rows + [dict(lb, kind="label") for lb in labels]},
        resolve={"scale": {"x": "shared"}},
        spec={"width": 620, "height": 150, "layer": [
            {"transform": [{"filter": "datum.kind != 'label'"}],
             "mark": {"type": "area", "opacity": 0.12, "line": {"strokeWidth": 1.5}},
             "encoding": {"x": {"field": "h", "type": "quantitative", "title": "hours since the run started"},
                          "y": {"field": "context", "type": "quantitative", "title": "context tokens",
                                "scale": {"domain": [0, 49152]}, "axis": {"format": "~s", "values": [0, 16384, 32768, 49152]}},
                          "color": {"field": "model", "type": "nominal", "scale": MODEL_SCALE, "legend": None},
                          "detail": {"field": "session"}}},
            {"mark": {"type": "rule", "strokeDash": [6, 4], "strokeWidth": 1.5},
             "encoding": {"y": {"datum": 0.8 * 49152}}},
            {"transform": [{"filter": "datum.kind == 'label' && datum.task == 'T0'"}],
             "mark": {"type": "text", "align": "right", "baseline": "bottom", "dy": -2, "fontSize": 10},
             "encoding": {"x": {"value": 620}, "y": {"datum": 0.8 * 49152},
                          "text": {"value": "80%: bonsai nudges the agent to wrap up"}}},
            {"transform": [{"filter": "datum.kind == 'label'"}],
             "mark": {"type": "text", "align": "left", "dx": 2, "baseline": "top", "fontSize": 10},
             "encoding": {"x": {"field": "h", "type": "quantitative"}, "y": {"datum": 49152},
                          "text": {"field": "task"},
                          "tooltip": tip(("task", "nominal"), ("title", "nominal"), ("minutes", "quantitative"),
                                         ("nudged", "nominal"), ("full", "nominal"))}},
        ]})


def fig16_plans(d: Data) -> dict:
    picked = {r["run"]: r for r in d.showdown() if r["mode"] == "multi"}
    counts = Counter(t["run"] for t in d.tasks if t["run"] in picked and t["task"] != "T0")
    rows = [{"problem": SHORT_PROBLEM.get(picked[k]["problem"], picked[k]["problem"]),
             "model": MODEL_NAMES[picked[k]["model"]], "tasks": n, "run": k} for k, n in counts.items()]
    return base(
        "How each model plans",
        "Tasks the planning session (T0) wrote for each problem in the task loop",
        data={"values": rows}, width=420, height=240,
        mark={"type": "point", "size": 90},
        encoding={"y": {"field": "problem", "type": "nominal", "title": None},
                  "x": {"field": "tasks", "type": "quantitative", "title": "tasks planned", "scale": {"zero": True}},
                  "yOffset": {"field": "model", "type": "nominal", "scale": {"paddingInner": 0.4}},
                  "color": {"field": "model", "type": "nominal", "scale": MODEL_SCALE, "title": None},
                  "tooltip": tip(("run", "nominal"), ("tasks", "quantitative"))})


def fig17_tools(d: Data) -> dict:
    picked = {r["run"]: MODEL_NAMES[r["model"]] for r in d.showdown()}
    counts = Counter()
    errors = Counter()
    for st in d.steps:
        m = picked.get(st["run"])
        if m is None or not st["tools"]:
            continue
        for tool in st["tools"].split(";"):
            tool = tool if tool in ("bash", "read", "edit", "write") else "other"
            counts[(m, tool)] += 1
        errors[m] += int(st["tool_errors"] or 0)
    tools = ["read", "bash", "edit", "write", "other"]
    totals = Counter()
    for (m, _), n in counts.items():
        totals[m] += n
    rows = [{"model": f"{m} ({totals[m]} calls, {errors[m] / totals[m]:.0%} errors)", "tool": t, "calls": n,
             "order": tools.index(t)} for (m, t), n in counts.items()]
    return base(
        "What the agent does with its tools",
        "Tool calls in all showdown runs so far, by kind",
        data={"values": rows}, width=560, height={"step": 34},
        mark={"type": "bar", "cornerRadius": 0, "stroke": "#ffffff", "strokeWidth": 2},
        encoding={"y": {"field": "model", "type": "nominal", "title": None, "axis": {"labelLimit": 300}},
                  "x": {"field": "calls", "type": "quantitative", "stack": "normalize", "title": None,
                        "axis": {"format": "%"}},
                  "color": {"field": "tool", "type": "nominal", "title": None,
                            "scale": {"domain": tools, "range": [SLOTS[2], SLOTS[6], SLOTS[3], SLOTS[4], "#c2c2c2"]}},
                  "order": {"field": "order"},
                  "tooltip": tip(("model", "nominal"), ("tool", "nominal"), ("calls", "quantitative"))})


def fig18_thinking(d: Data) -> dict:
    picked = {r["run"]: MODEL_NAMES[r["model"]] for r in d.showdown()}
    agg = defaultdict(lambda: [0, 0, 0])
    for st in d.steps:
        m = picked.get(st["run"])
        ctx = num(st["context"])
        if m is None or not ctx:
            continue
        b = min(int(ctx // 8192) * 8, 40)
        a = agg[(m, b)]
        a[0] += num(st["reasoning_chars"], 0)
        a[1] += num(st["text_chars"], 0)
        a[2] += 1
    rows = [{"model": m, "depth": f"{b}-{b + 8}K", "from": b,
             "share": round(r / (r + t), 3) if r + t else None, "steps": n}
            for (m, b), (r, t, n) in agg.items() if n >= 20]
    return base(
        "Thinking at depth",
        "Share of each step's generated text that is reasoning, by how full the context was (showdown runs; buckets with 20+ steps)",
        data={"values": rows}, width=520, height=260,
        mark={"type": "line", "point": {"size": 60}},
        encoding={"x": {"field": "from", "type": "quantitative", "title": "context when the step started (K tokens)"},
                  "y": {"field": "share", "type": "quantitative", "title": "reasoning share of generated text",
                        "axis": {"format": "%"}, "scale": {"domain": [0, 1]}},
                  "color": {"field": "model", "type": "nominal", "scale": MODEL_SCALE, "title": None},
                  "tooltip": tip(("model", "nominal"), ("depth", "nominal"), ("share", "quantitative"),
                                 ("steps", "quantitative"))})


FIGURES = [fig01_reference_job, fig02_decode_over_time, fig03_night_shift, fig04_speed_by_context,
           fig05_memory_budget, fig06_memory_night, fig07_where_time_goes, fig08_tricks, fig09_scoreboard,
           fig10_faster_not_better, fig11_speed_or_tokens, fig12_single_or_loop, fig13_vague, fig14_how_they_fail,
           fig15_anatomy, fig16_plans, fig17_tools, fig18_thinking]

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>bonsai-mac: figures</title>
<script src="https://cdn.jsdelivr.net/npm/vega@6"></script>
<script src="https://cdn.jsdelivr.net/npm/vega-lite@6"></script>
<script src="https://cdn.jsdelivr.net/npm/vega-embed@7"></script>
<style>
 body {{ font-family: {font}; color: {ink}; background: #f9f9f9; margin: 0; padding: 32px; }}
 h1 {{ font-size: 20px; font-weight: 600; margin: 0 0 4px; }}
 p.lead {{ color: {ink2}; margin: 0 0 24px; }}
 figure {{ background: #fff; border: 1px solid rgba(11,11,11,.1); border-radius: 8px; margin: 0 0 24px;
          padding: 16px; overflow-x: auto; }}
 figcaption {{ color: {ink2}; font-size: 12px; margin-top: 8px; }}
</style></head><body>
<h1>Ternary Bonsai 2.5 and Qwen4 on a 16 GB Mac</h1>
<p class="lead">{count} figures from {runs} runs and {benches} benchmark rows, built {built}. Hover for details.</p>
{figures}
<script>
for (const el of document.querySelectorAll("[data-spec]")) {{
  vegaEmbed(el, el.dataset.spec, {{actions: {{export: true, source: true, compiled: false, editor: true}}, renderer: "svg"}});
}}
</script></body></html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-extract", action="store_true", help="use build/figures/data as it is")
    ap.add_argument("only", nargs="*", help="figure numbers to build (default: all)")
    a = ap.parse_args(argv)
    if not a.no_extract:
        subprocess.run([sys.executable, str(HERE / "extract.py")], check=True)
    d = Data()
    specs_dir = SITE / "specs"
    specs_dir.mkdir(parents=True, exist_ok=True)
    blocks = []
    for i, fn in enumerate(FIGURES, 1):
        if a.only and str(i) not in a.only and f"{i:02d}" not in a.only:
            continue
        spec = fn(d)
        name = f"{i:02d}-{fn.__name__.split('_', 1)[1].replace('_', '-')}.vl.json"
        (specs_dir / name).write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n")
        blocks.append(f'<figure><div data-spec="specs/{name}"></div>'
                      f'<figcaption>{i}. <a href="specs/{name}">{html.escape(name)}</a></figcaption></figure>')
    page = PAGE.format(font=html.escape(FONT, quote=False), ink=INK, ink2=INK2, count=len(blocks),
                       runs=len(d.runs), benches=len(d.benches), built=datetime.now().strftime("%-d %b %Y %H:%M"),
                       figures="\n".join(blocks))
    (SITE / "index.html").write_text(page)
    try:
        shown = SITE.relative_to(ROOT)
    except ValueError:
        shown = SITE
    print(f"wrote {shown}/index.html and {len(blocks)} specs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
