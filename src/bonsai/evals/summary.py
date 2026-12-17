"""The page every `bonsai eval report` rewrites: every run and benchmark in one page, evals/runs/README.md, and
the results from development (runs/dev/, benches/dev/) in another, evals/runs/dev/README.md.

    ## By machine                        one section per Mac (M1 Pro 16 GB first):
       ### Apple M1 Pro · 16 GB            agent runs aggregated by problem, mode and setup,
                                          benchmarks by profile and prompt size
    ## All runs                          one row per run, newest first, linked to its report

Mechanical, like a pass's report.md: counted from run.json and the benchmark files, no
model involved, and the same files always give the same page (no date of writing), so
it only changes when the results do. It lives in runs/ as README.md because GitHub shows
a folder's README under its file list: whoever opens the runs sees the summary first.
`bonsai eval share` doesn't send it (contributions would conflict over it); run
`bonsai eval report` after merging results. `write(check=True)` says whether the page is
up to date.
"""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

from .. import ui
from ..config import machine_tag_of
from . import names
from .collection import DEV, effective_info, run_dirs
from .suites import DONE

FILE = "README.md"
FIRST_MACHINE = "m1pro-16g"   # ours: the reference the others compare with
COUNTS = re.compile(r"(\d+) passed(?:, (\d+) failed)?")


def path(root: Path, dev: bool = False) -> Path:
    return root / "runs" / (DEV if dev else "") / FILE


# --------------------------------------------------------------------------
# Reading

def _machine(info: dict) -> tuple[str, str]:
    """(tag, name): ('m1pro-16g', 'Apple M1 Pro · 16 GB')."""
    name = info.get("machine") or ""
    tag = info.get("machine_tag") or (machine_tag_of(name) if name else "unknown")
    return tag, name or "unknown machine"


def _machine_order(tag: str) -> tuple:
    """M1 Pro 16 GB first, then by memory, then by name; unknown last."""
    m = re.search(r"-(\d+)g$", tag)
    return (tag != FIRST_MACHINE, tag == "unknown", int(m.group(1)) if m else 0, tag)


def _setup(info: dict) -> str:
    """'bonsai · fast · pi', 'kilo/qwen/qwen3.8-27b · kilo', with the effort when it isn't high."""
    bits = [names.setup(info), info.get("harness") or "kilo"]
    if info.get("variant") and info.get("variant") != "high":
        bits.append(f"effort {info['variant']}")
    if info.get("no_compact"):
        bits.append("no compaction")
    return " · ".join(bits)


def _hidden(info: dict) -> tuple[int, int] | None:
    """(passed, total) of the problem's own tests: the last check that counts them."""
    for c in reversed(info.get("checks") or []):
        m = COUNTS.search(c.get("summary") or "")
        if m and c.get("name") != "make test":
            return int(m.group(1)), int(m.group(1)) + int(m.group(2) or 0)
    return None


def _seconds(info: dict) -> float:
    return (info.get("metrics") or {}).get("seconds") or info.get("seconds") or 0


def load_runs(root: Path, dev: bool = False) -> list[tuple[str, dict]]:
    out = []
    for rdir in run_dirs(root, dev):
        try:
            out.append((rdir.name, effective_info(rdir)))    # a killed run's `running` reads failed
        except (OSError, ValueError):
            continue
    return out


def load_benches(root: Path, dev: bool = False) -> list[tuple[str, dict]]:
    out = []
    d = root / "benches" / (DEV if dev else "")
    for p in sorted(d.glob("*/*.json")) if d.is_dir() else []:
        try:
            info = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(info, dict) and info.get("kind") == "bench":
            out.append((p.relative_to(root).as_posix(), info))
    return out


# --------------------------------------------------------------------------
# Writing

def _md(text) -> str:
    return str(text).replace("|", "\\|")


def _table(headers: list[str], rows: list[list], align: str = "") -> list[str]:
    marks = ["---:" if (align[i:i + 1] == "r") else "---" for i in range(len(headers))]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(marks) + " |"]
    lines += ["| " + " | ".join(_md(c) for c in row) + " |" for row in rows]
    return lines


def _hours(seconds: float) -> str:
    return f"{seconds / 3600:.1f} h" if seconds >= 3600 else f"{seconds / 60:.0f} min" if seconds else "–"


def _median(values: list) -> float | None:
    values = [v for v in values if isinstance(v, (int, float))]
    return statistics.median(values) if values else None


def _num(x, fmt: str = "{:.1f}") -> str:
    return fmt.format(x) if isinstance(x, (int, float)) else "–"


def _k(n: int) -> str:
    """Prompt sizes as people say them: 4000 → 4K."""
    return f"{round(n / 1000)}K" if n >= 1000 else str(n)


def _window(n: int) -> str:
    """Context windows in K of 1024 tokens: 49152 → 48K."""
    return f"{n // 1024}K" if n else "?"


def _totals(runs: list[tuple[str, dict]]) -> dict[str, int]:
    """Each problem's number of hidden tests, from any run that counted them."""
    out: dict[str, int] = {}
    for _, info in runs:
        h = _hidden(info)
        if h:
            out[info.get("problem", "")] = max(out.get(info.get("problem", ""), 0), h[1])
    return out


def _hidden_text(info: dict, totals: dict[str, int]) -> str:
    if info.get("status") not in DONE:
        return "–"
    h = _hidden(info)
    if h:
        return f"{h[0]}/{h[1]}"
    total = totals.get(info.get("problem", ""))
    checks = info.get("checks") or []
    if not checks:
        return "–"
    return f"0/{total}" if total and not all(c.get("passed") for c in checks) else "–"


def _passed_all(info: dict) -> bool:
    checks = info.get("checks") or []
    return bool(checks) and all(c.get("passed") for c in checks)


def _agg_rows(runs: list[tuple[str, dict]], totals: dict[str, int]) -> list[list]:
    groups: dict[tuple, list[dict]] = {}
    for _, info in runs:
        key = (info.get("problem") or "?", info.get("mode") or "?", _setup(info))
        groups.setdefault(key, []).append(info)
    rows = []
    for (problem, mode, setup), infos in sorted(groups.items()):
        done = [i for i in infos if i.get("status") in DONE]
        ok = sum(1 for i in done if _passed_all(i))
        hidden = [_hidden(i) for i in done]
        frac = _median([h[0] for h in hidden if h])
        total = totals.get(problem)
        rows.append([
            problem, mode, setup, len(done),
            f"{ok}/{len(done)}" if done else "–",
            (f"{frac:g}/{total}" if frac is not None and total else "–"),
            _hours(_median([_seconds(i) for i in done]) or 0),
            _num(_median([(i.get("metrics") or {}).get("sessions") for i in done]), "{:g}"),
            _num(_median([(i.get("metrics") or {}).get("avg_tok_per_s") for i in done])),
            _num(max([(i.get("metrics") or {}).get("peak_wired_gb") or 0 for i in done] or [0]) or None),
            len(infos) - len(done) or "",
        ])
    return rows


def _bench_rows(benches: list[tuple[str, dict]]) -> tuple[list[str], list[list]]:
    """One row per profile: median decode speed at each prompt size, prefill at the smallest,
    peak wired memory."""
    by_profile: dict[str, list[dict]] = {}
    for _, info in benches:
        by_profile.setdefault(names.setup(info), []).append(info)
    sizes = sorted({r.get("target_tokens") for _, i in benches for r in i.get("results") or []
                    if r.get("target_tokens") and not r.get("error")})
    headers = ["model · profile", "window", "KV", "benchmarks"] + [f"decode {_k(s)}" for s in sizes] + \
              ["prefill (smallest)", "peak wired GB"]
    rows = []
    for profile, infos in sorted(by_profile.items(), key=lambda kv: (kv[1][0].get("context") or 0, kv[0])):
        results = [r for i in infos for r in i.get("results") or [] if not r.get("error")]
        row = [profile, _window(infos[0].get("context") or 0), infos[0].get("kv") or "?", len(infos)]
        for s in sizes:
            row.append(_num(_median([r.get("decode_tps") for r in results if r.get("target_tokens") == s])))
        small = min((r.get("target_tokens") for r in results), default=None)
        row.append(_num(_median([r.get("prefill_tps") for r in results if r.get("target_tokens") == small]), "{:.0f}"))
        row.append(_num(max((r.get("peak_wired_gb") or 0 for r in results), default=0) or None))
        rows.append(row)
    return headers, rows


def render(root: Path, dev: bool = False) -> str:
    runs = load_runs(root, dev)
    benches = load_benches(root, dev)
    up = "../../" if dev else "../"
    totals = _totals(runs)
    machines: dict[str, dict] = {}
    for rid, info in runs:
        tag, name = _machine(info)
        machines.setdefault(tag, {"name": name, "runs": [], "benches": []})["runs"].append((rid, info))
    for rel, info in benches:
        tag, name = _machine(info)
        machines.setdefault(tag, {"name": name, "runs": [], "benches": []})["benches"].append((rel, info))
    dates = sorted(rid[:10] for rid, _ in runs)
    lines = [
        "# Eval runs" + (" from development" if dev else ""),
        "",
        "<!-- Generated by `bonsai eval report` from every run.json and benchmark file; don't edit it,",
        "     run the command again. -->",
        "",
        f"{len(runs)} runs and {len(benches)} benchmarks on {len(machines)} "
        f"machine{'s' if len(machines) != 1 else ''}"
        + (f", {dates[0]} to {dates[-1]}" if dates else "") + ". Written by `bonsai eval report` "
        f"from the files here; what a run is and how to make one: [evals/README.md]({up}README.md). "
        f"What the passes through a suite found: `{up}passes/{DEV + '/' if dev else ''}<suite>/<pass>/analysis.md`.",
        "",
    ]
    if dev:
        lines += ["Made while bonsai and the suites were still changing, so a setup's runs may differ in more "
                  "than the setup. The runs since: [runs/README.md](../README.md).", ""]
    elif has_dev(root):
        lines += ["Results from development, from before these: [runs/dev/README.md](dev/README.md).", ""]
    lines += [
        "*all checks*: runs that passed every check, of the finished ones (complete, timeout or stopped). "
        "*hidden tests*: the median count of the problem's hidden tests passed. *setup*: model and "
        "profile (bonsai · fast) or a cloud model, harness, and the reasoning effort when it isn't high. Times, sessions, speed "
        "(output tokens per second over the whole run) and wired memory are medians, except the peak. "
        "*unfinished*: failed or interrupted runs, left out of the other columns.",
        "",
        "## By machine",
    ]
    for tag in sorted(machines, key=_machine_order):
        m = machines[tag]
        lines += ["", f"### {m['name']} (`{tag}`)", ""]
        versions = sorted({i.get("macos") for _, i in m["runs"] + m["benches"] if i.get("macos")})
        bonsai = sorted({i.get("bonsai") for _, i in m["runs"] + m["benches"] if i.get("bonsai")})
        facts = [f"{len(m['runs'])} runs, {len(m['benches'])} benchmarks"]
        if versions:
            facts.append("macOS " + ", ".join(versions))
        if bonsai:
            facts.append("bonsai " + ", ".join(bonsai))
        lines += [" · ".join(facts) + ".", ""]
        if m["runs"]:
            lines += ["**Agent runs** by problem, mode and setup", ""]
            lines += _table(["problem", "mode", "setup", "runs", "all checks", "hidden tests", "time",
                             "sessions", "tok/s", "peak wired GB", "unfinished"],
                            _agg_rows(m["runs"], totals), "lllrrrrrrrr")
            lines.append("")
        if m["benches"]:
            headers, rows = _bench_rows(m["benches"])
            lines += ["**Benchmarks** by model and profile: decode speed (tokens per second, median) at each prompt "
                      "size, prefill at the smallest", ""]
            lines += _table(headers, rows, "lllr" + "r" * (len(headers) - 4))
            lines.append("")
    lines += ["", "## All runs", "", "Newest first; the run links to its report.md.", ""]
    rows = []
    for rid, info in runs:
        tag, _ = _machine(info)
        rdir = path(root, dev).parent / rid
        report = f"[{rid[:15]}]({rid}/report.md)" if (rdir / "report.md").exists() else rid[:15]
        suite = info.get("suite") or ""
        checks = info.get("checks") or []
        rows.append([report, tag, info.get("problem") or "?", info.get("mode") or "?", _setup(info),
                     suite, info.get("status") or "?",
                     f"{sum(1 for c in checks if c.get('passed'))}/{len(checks)}" if checks else "–",
                     _hidden_text(info, totals), _hours(_seconds(info)),
                     (info.get("metrics") or {}).get("sessions") or "–"])
    lines += _table(["run", "machine", "problem", "mode", "setup", "suite", "status", "checks", "hidden tests",
                     "time", "sessions"], rows, "lllllllrrrr")
    lines.append("")
    return "\n".join(lines)


def has_dev(root: Path) -> bool:
    return bool(run_dirs(root, dev=True) or load_benches(root, dev=True))


def write(root: Path, check: bool = False) -> int:
    """Write runs/README.md (and runs/dev/README.md if there are results from development),
    or with `check` say whether they are up to date (exit 1 if not)."""
    rc = 0
    for dev in (False, True) if has_dev(root) else (False,):
        out = path(root, dev)
        text = render(root, dev)
        if check:
            current = out.read_text() if out.exists() else ""
            if current == text:
                ui.ok(f"{ui.home_path(out)} is up to date")
            else:
                ui.fail(f"{ui.home_path(out)} is out of date")
                ui.hint("rewrite it: bonsai eval report")
                rc = 1
            continue
        changed = not out.exists() or out.read_text() != text
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
        runs, benches = load_runs(root, dev), load_benches(root, dev)
        ui.ok(f"{'wrote' if changed else 'unchanged:'} {ui.home_path(out)}  "
              f"{ui.muted(f'{len(runs)} runs, {len(benches)} benchmarks')}")
    return rc
