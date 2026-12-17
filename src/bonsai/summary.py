"""Numbers after a session and at the end of a run: the lines under each session,
and the table and trend lines over all sessions of a run (also used in eval reports)."""
from __future__ import annotations

from datetime import datetime, timedelta

from . import events, ui

def memory_bits(stats: events.Stats) -> list[str]:
    """'wired peak 12.9 GB', 'available ≥ 1.1 GB', 'swap +0.4 GB', 'model server 1.2 GB',
    'pressure warn' (macOS only)."""
    if not stats.peak_wired:
        return []
    bits = [f"wired peak {ui.gib(stats.peak_wired)}", f"available ≥ {ui.gib(stats.min_available)}"]
    if stats.swap_growth > 64 * 2**20:
        bits.append(ui.warn_text(f"swap +{ui.gib(stats.swap_growth)}"))
    if stats.peak_server:
        bits.append(f"model server {ui.gib(stats.peak_server)}")
    if stats.pressure and stats.pressure != "normal":
        bits.append(ui.warn_text(f"pressure {stats.pressure}"))
    return bits


def power_text(peak_w: float | None, avg_w: float | None, wh: float | None) -> str:
    """'peak 38 W · average 31 W · 0.52 Wh', or '' with nothing measured."""
    if not peak_w:
        return ""
    bits = [f"peak {peak_w:.0f} W"]
    if avg_w:
        bits.append(f"average {avg_w:.0f} W")
    if wh:
        bits.append(f"{wh:.2f} Wh" if wh < 10 else f"{wh:.0f} Wh")
    return " · ".join(bits)


def power_totals(records: list[dict]) -> tuple[float | None, float | None, float | None]:
    """Peak W, average W and Wh over sessions' records (None in older runs and off macOS)."""
    measured = [r for r in records if r.get("energy_wh") and r.get("avg_power_w")]
    peak = max((r.get("peak_power_w") or 0 for r in records), default=0)
    if not peak:
        return None, None, None
    wh = sum(r["energy_wh"] for r in measured)
    hours = sum(r["energy_wh"] / r["avg_power_w"] for r in measured)
    return peak, (round(wh / hours, 1) if hours else None), (round(wh, 3) if measured else None)


def session_details(stats: events.Stats, window: int) -> list[tuple[str, str]]:
    """The lines under a finished session's outcome: work, tokens, speed, memory."""
    work = [f"{stats.steps} step" + ("" if stats.steps == 1 else "s"),
            f"{stats.tools} tool call" + ("" if stats.tools == 1 else "s")
            + (f", {stats.tool_errors} failed" if stats.tool_errors else "")]
    if stats.first_step_s:
        work.append(f"start-up {ui.duration(stats.first_step_s)}")
    rows = [("work", " · ".join(work))]
    tok = []
    if stats.peak_context:
        tok.append(f"context peak {ui.tokens(stats.peak_context)}"
                   + (f" of {ui.ctx(window)} ({stats.peak_context * 100 // window}%)" if window else ""))
    if stats.input_tokens or stats.cache_read_tokens or stats.output_tokens:
        total_in = stats.input_tokens + stats.cache_read_tokens
        tok.append(f"{ui.tokens(total_in)} in" + (f" ({ui.tokens(stats.cache_read_tokens)} from cache)"
                                                  if stats.cache_read_tokens else ""))
        tok.append(f"{ui.tokens(stats.output_tokens)} out")
    if stats.compactions:
        tok.append(ui.warn_text(f"compacted ×{stats.compactions}"))
    if tok:
        rows.append(("tokens", " · ".join(tok)))
    if stats.avg_tok_per_s:
        rows.append(("speed", f"{stats.avg_tok_per_s:.1f} t/s average · {stats.tok_per_s:.1f} at the end"))
    mem = memory_bits(stats)
    if mem:
        rows.append(("memory", " · ".join(mem)))
    d = stats.as_dict()
    power = power_text(d["peak_power_w"], d["avg_power_w"], d["energy_wh"])
    if power:
        rows.append(("power", power))
    return [(k, ui.muted(v) if "\x1b" not in v else v) for k, v in rows]


def session_summary(seconds: float, compactions: int = 0, context_full: bool = False,
                    ended: datetime | None = None, midnight: bool = False) -> str:
    """What goes on the outcome line itself: how long and when (if `ended` is given), and anything unusual."""
    bits = [ui.duration(seconds)]
    if ended is not None:
        bits.append(ui.muted(ui.clock_span(ended - timedelta(seconds=seconds), ended)))
    if compactions:
        bits.append(ui.warn_text(f"compacted ×{compactions}"))
    if context_full:
        bits.append(ui.warn_text("context full"))
    if midnight:
        bits.append(ui.warn_text("ended at midnight"))
    return ui.muted(f" {ui.DOT} ").join(bits)


def _span(values: list[float], fmt) -> str:
    """'5.4–6.1' for a range, a single value when they are all alike."""
    lo, hi = fmt(min(values)), fmt(max(values))
    return lo if lo == hi else f"{lo}–{hi}"


def run_summary(records: list[dict], window: int, seconds: float | None = None) -> list[tuple[str, str]]:
    """The lines under a finished run, like a session's (session_details) but over all its sessions:
    sessions and results, work, tokens, speed and memory."""
    if not records:
        return []
    n = len(records)
    took = seconds if seconds is not None else sum(float(r.get("seconds") or 0) for r in records)
    results: dict[str, int] = {}
    for r in records:
        res = session_result(r)
        results[res] = results.get(res, 0) + 1
    order = ["done", "context full", "midnight", "time limit", "blocked", "interrupted", "failed"]
    res = ", ".join(f"{results[k]} {k}" for k in sorted(results, key=lambda k: order.index(k) if k in order else 99))
    rows = [("this run", f"{n} session{'s' if n != 1 else ''} in {ui.duration(took)} · {res}")]

    steps = sum(r.get("steps") or 0 for r in records)
    tools = sum(r.get("tools") or 0 for r in records)
    errors = sum(r.get("tool_errors") or 0 for r in records)
    work = [f"{steps} step" + ("" if steps == 1 else "s"),
            f"{tools} tool call" + ("" if tools == 1 else "s") + (f", {errors} failed" if errors else "")]
    starts = [r["first_step_s"] for r in records if r.get("first_step_s")]
    if starts:
        work.append(f"start-up {_span(starts, ui.duration)}")
    rows.append(("work", " · ".join(work)))

    tok = []
    peak = max((r.get("peak_context") or 0 for r in records), default=0)
    if peak:
        tok.append(f"context peak {ui.tokens(peak)}"
                   + (f" of {ui.ctx(window)} ({peak * 100 // window}%)" if window else ""))
    cached = sum(r.get("cache_read_tokens") or 0 for r in records)
    tin = sum(r.get("input_tokens") or 0 for r in records) + cached
    tout = sum(r.get("output_tokens") or 0 for r in records)
    if tin or tout:
        tok.append(f"{ui.tokens(tin)} in" + (f" ({ui.tokens(cached)} from cache)" if cached else ""))
        tok.append(f"{ui.tokens(tout)} out")
    compactions = sum(r.get("compactions") or 0 for r in records)
    if compactions:
        tok.append(ui.warn_text(f"compacted ×{compactions}"))
    if tok:
        rows.append(("tokens", " · ".join(tok)))

    speeds = [r["avg_tok_per_s"] for r in records if r.get("avg_tok_per_s")]
    if speeds:
        speed = f"{sum(speeds) / len(speeds):.1f} t/s average"
        if len(speeds) > 1:
            speed += f" · {_span(speeds, lambda v: f'{v:.1f}')} per session"
        rows.append(("speed", speed))

    wired = [r["peak_wired_gb"] for r in records if r.get("peak_wired_gb")]
    if wired:
        mem = [f"wired peak {max(wired):.1f} GB"]
        avail = [r["min_available_gb"] for r in records if r.get("min_available_gb") is not None]
        if avail:
            mem.append(f"available ≥ {min(avail):.1f} GB")
        swap = max((r.get("swap_growth_gb") or 0 for r in records), default=0)
        if swap >= 0.1:
            mem.append(ui.warn_text(f"swap +{swap:.1f} GB"))
        srv = max((r.get("peak_server_footprint_gb") or 0 for r in records), default=0)
        if srv:
            mem.append(f"model server {srv:.1f} GB")
        worst = {r.get("memory_pressure") for r in records}
        for level in ("critical", "warn"):
            if level in worst:
                mem.append(ui.warn_text(f"pressure {level}"))
                break
        rows.append(("memory", " · ".join(mem)))
    power = power_text(*power_totals(records))
    if power:
        rows.append(("power", power))
    return [(k, ui.muted(v) if "\x1b" not in v else v) for k, v in rows]


REPORT_MAX_ROWS = 30   # longer runs show the newest sessions in the table; the trends cover all


def session_result(rec: dict) -> str:
    """How one session ended, from its iterations.jsonl record."""
    if rec.get("interrupted"):
        return "interrupted"
    if rec.get("timed_out"):
        return "time limit"
    if rec.get("rc") not in (0, None) and not rec.get("ended_early"):
        return "failed"
    if rec.get("context_full"):
        return "context full"
    if rec.get("date_changed"):
        return "midnight"
    return {"done": "done", "blocked": "blocked", "split": "split"}.get(rec.get("task_status"), "continues")


def _started(record: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(str(record.get("started") or ""))
    except ValueError:
        return None


def session_table(records: list[dict], window: int) -> tuple[list[str], list[list[str]]]:
    """Header and plain-text rows, one per session: when it started, what it did, cost and needed.
    Start times show the weekday when the sessions span more than one day."""
    head = ["#", "started", "task", "result", "time", "tools", "peak ctx", "t/s", "wired", "swap", "start-up"]
    starts = [_started(r) for r in records]
    one_day = len({s.date() for s in starts if s}) <= 1
    rows = []
    for r, start in zip(records, starts):
        peak = r.get("peak_context") or 0
        ctx = ui.tokens(peak) + (f" {peak * 100 // window:>3}%" if window and peak else "")
        tools = str(r.get("tools") or 0) + (f" ({r['tool_errors']}✗)" if r.get("tool_errors") else "")
        when = "" if start is None else f"{start:%H:%M}" if one_day else f"{start:%a %H:%M}"
        rows.append([f"{r.get('n', 0):02d}", when, str(r.get("task") or ""), session_result(r),
                     ui.duration(r.get("seconds") or 0), tools, ctx,
                     f"{r['avg_tok_per_s']:.1f}" if r.get("avg_tok_per_s") else "",
                     f"{r['peak_wired_gb']:.1f} GB" if r.get("peak_wired_gb") else "",
                     f"+{r['swap_growth_gb']:.1f}" if (r.get("swap_growth_gb") or 0) >= 0.1 else "",
                     ui.duration(r["first_step_s"]) if r.get("first_step_s") else ""])
    return head, rows


TREND_MIN_BARS = 8
TREND_MAX_BARS = 60
TREND_HEAD = ["", "", "min", "avg", "max"]


def trend_bars(n_sessions: int, numbers_width: int, label_width: int, columns: int) -> int:
    """How many bars fit beside the numbers: indent, label, gaps and the numbers take the rest.
    One column stays free, since some terminals wrap a line that ends exactly at the edge."""
    room = columns - 1 - 4 - label_width - 2 - 2 - numbers_width
    return max(1, min(n_sessions, TREND_MAX_BARS, max(TREND_MIN_BARS, room)))


def trend_rows(records: list[dict], columns: int | None = None) -> tuple[list[list[str]], int]:
    """Table rows (measure, sparkline, min, avg, max), oldest session first, and the number of bars.

    Each sparkline is scaled to the run's own range, so a flat-looking line means the sessions were alike.
    The bars are capped so a row fits the terminal; with more sessions than bars, neighbouring sessions
    are averaged into one bar.
    """
    def spark(key, fmt, lo=None, zero_is_data=True):
        vals = [float(r.get(key) or 0) for r in records]
        seen = vals if zero_is_data else [v for v in vals if v]
        if not any(vals) or not seen:
            return None
        if not zero_is_data and lo is None:
            lo = min(seen)
        return vals, lo, [fmt(min(seen)), fmt(sum(seen) / len(seen)), fmt(max(seen))]
    measures = [("time", spark("seconds", ui.duration, lo=0)),
                ("peak ctx", spark("peak_context", lambda v: ui.tokens(v), zero_is_data=False)),
                ("speed", spark("avg_tok_per_s", lambda v: f"{v:.1f} t/s", zero_is_data=False)),
                ("wired", spark("peak_wired_gb", lambda v: f"{v:.1f} GB", zero_is_data=False)),
                ("swap", spark("swap_growth_gb", lambda v: f"+{v:.1f} GB", lo=0))]
    measures = [(k, v) for k, v in measures if v]
    if not measures:
        return [], 0
    numbers = sum(max(len(v[2][i]) for _, v in measures) for i in range(3)) + 2 * 2
    label = max(len(k) for k, _ in measures)
    bars = trend_bars(len(records), numbers, label, columns or ui.width())
    return [[ui.muted(name), ui.sparkline(vals, lo, width=bars), *nums]
            for name, (vals, lo, nums) in measures], bars


def print_run_report(records: list[dict], window: int, columns: int | None = None) -> None:
    """The per-session table and trends at the end of a task run (two sessions or more)."""
    if len(records) < 2:
        return
    shown = records[-REPORT_MAX_ROWS:]
    head, rows = session_table(shown, window)
    colour = {"done": ui.leaf, "failed": ui.error_text, "context full": ui.warn_text, "midnight": ui.warn_text,
              "time limit": ui.warn_text, "blocked": ui.warn_text, "interrupted": ui.warn_text}
    for row in rows:
        row[1] = ui.muted(row[1])
        row[3] = colour.get(row[3], ui.muted)(row[3])
    ui.say("")
    ui.say("    " + ui.muted("sessions" + (f" (newest {len(shown)} of {len(records)})" if len(shown) < len(records)
                                            else "")))
    ui.table(head, rows, align="rlllrrrrrrr", indent=4)
    if len(records) < 3:
        return
    trends, bars = trend_rows(records, columns)
    if trends:
        per_bar = ("one bar per session" if bars >= len(records)
                   else f"{len(records)} sessions in {bars} bars")
        ui.say("")
        ui.say("    " + ui.muted(f"trends, oldest first ({per_bar})"))
        ui.table(TREND_HEAD, trends, align="llrrr", indent=4)
