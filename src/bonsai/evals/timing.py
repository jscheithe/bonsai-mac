"""Where a run's time went, and how the model thought, from what a run keeps anyway.

- logs/server.log (local runs): llama-server prints one timing block per request:
  prompt tokens and seconds (prefill), generated tokens and seconds (decode), and
  the slot's size when the request ends (the context the decode ran at).
- logs/iter-NN.jsonl: the harness's events. A step's reasoning text, its tool calls
  with their start and end times, how the step finished (`length`: the output limit
  cut it off) and its context.

Decode speed falls as the context fills (and much faster with a quantized KV
cache), so the run's average speed says little; `decode_by_context` keeps the
speed per context band. A step whose reasoning carries the server's budget message
was cut off by `--reasoning-budget` and told to answer.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .. import config as cfg

_PROMPT = re.compile(r"task (\d+) \|\s+prompt eval time =\s+([\d.]+) ms /\s+(\d+) tokens")
_EVAL = re.compile(r"task (\d+) \|\s+eval time =\s+([\d.]+) ms /\s+(\d+) tokens")
_RELEASE = re.compile(r"task (\d+) \| stop processing: n_tokens = (\d+)")

# Context bands for decode speed and per-step signals (tokens; the last band is open).
BANDS = (0, 16_000, 24_000, 32_000, 40_000, 48_000, 64_000, 96_000, 128_000)


@dataclass
class Request:
    prompt_tokens: int = 0
    prompt_s: float = 0.0
    gen_tokens: int = 0
    gen_s: float = 0.0
    context: int = 0       # the slot's tokens when the request ended


def server_requests(path: Path) -> list[Request]:
    """The finished requests in a llama-server log, in order (empty if there is no log)."""
    found: dict[str, Request] = {}
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        m = _PROMPT.search(line)
        if m:
            r = found.setdefault(m[1], Request())
            r.prompt_s, r.prompt_tokens = float(m[2]) / 1000, int(m[3])
            continue
        m = _EVAL.search(line)
        if m:
            r = found.setdefault(m[1], Request())
            r.gen_s, r.gen_tokens = float(m[2]) / 1000, int(m[3])
            continue
        m = _RELEASE.search(line)
        if m and m[1] in found:
            found[m[1]].context = int(m[2])
    return [r for r in found.values() if r.gen_s > 0 and r.context]


def band(tokens: int) -> int:
    """The lower edge of the context band `tokens` falls in."""
    lo = 0
    for edge in BANDS:
        if tokens >= edge:
            lo = edge
    return lo


def band_label(lo: int) -> str:
    i = BANDS.index(lo)
    hi = BANDS[i + 1] if i + 1 < len(BANDS) else None
    return f"{lo // 1000}–{hi // 1000}K" if hi else f"≥{lo // 1000}K"


def steps(rdir: Path) -> list[dict]:
    """One record per model step over all sessions: context, reasoning characters, whether the
    reasoning budget cut it off, how it finished, and its tool calls (count, errors, seconds)."""
    out = []
    for p in sorted((rdir / "logs").glob("iter-*.jsonl")):
        cur = None
        try:
            lines = p.read_text(errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if not isinstance(ev, dict):
                continue
            kind, part = ev.get("type"), ev.get("part") or {}
            if kind not in ("step_start", "reasoning", "text", "tool_use", "step_finish"):
                continue
            if cur is not None and cur.get("reopened") and kind != "tool_use":
                out.append(cur)         # a reopened step ends at the next non-tool event
                cur = None
            if kind == "tool_use" and cur is None and out and out[-1]["session"] == p.stem:
                cur = out.pop()         # Pi reports a step's tool calls after its step_finish
                cur["reopened"] = True
            elif kind == "step_start" or cur is None:
                # Kilo opens each step with step_start; Pi's translated events have none
                cur = {"session": p.stem, "reasoning": 0, "text": 0, "budget": False, "tools": 0,
                       "tool_errors": 0, "tool_s": 0.0}
                if kind == "step_start":
                    continue
            if kind == "reasoning":
                text = str(part.get("text") or "")
                cur["reasoning"] += len(text)
                cur["budget"] = cur["budget"] or cfg.REASONING_BUDGET_MESSAGE in text
            elif kind == "text":
                cur["text"] += len(str(part.get("text") or ""))
            elif kind == "tool_use":
                state = part.get("state") or {}
                cur["tools"] += 1
                cur["tool_errors"] += state.get("status") == "error"
                t = state.get("time") or {}
                if isinstance(t.get("start"), (int, float)) and isinstance(t.get("end"), (int, float)):
                    cur["tool_s"] += max(0.0, (t["end"] - t["start"]) / 1000)
            elif kind == "step_finish":
                tok = part.get("tokens") or {}
                cache = tok.get("cache") or {}
                cur["context"] = int((tok.get("input") or 0) + (cache.get("read") or 0))
                cur["output"] = int(tok.get("output") or 0)
                cur["finish"] = part.get("reason") or ""
                out.append(cur)
                cur = None
        if cur is not None and cur.get("reopened"):
            out.append(cur)
            cur = None
        elif cur is not None:
            cur = None          # a step the session ended in the middle of
    return out


def run_stats(rdir: Path) -> dict:
    """Time and thinking statistics of a run; {} without session logs. Times in seconds."""
    st = steps(rdir)
    reqs = server_requests(rdir / "logs" / "server.log")
    if not st and not reqs:
        return {}
    out: dict = {}
    if st:
        reasoning = sum(s["reasoning"] for s in st)
        text = sum(s["text"] for s in st)
        out.update({
            "steps": len(st),
            "budget_hits": sum(1 for s in st if s["budget"]),
            "length_stops": sum(1 for s in st if s["finish"] == "length"),
            "reasoning_share": round(reasoning / (reasoning + text), 3) if reasoning + text else None,
            "reasoning_chars": reasoning,
            "tool_seconds": round(sum(s["tool_s"] for s in st)),
        })
    if reqs:
        by: dict[int, list] = {}
        for r in reqs:
            b = by.setdefault(band(r.context), [0, 0.0, 0])
            b[0] += r.gen_tokens
            b[1] += r.gen_s
            b[2] += 1
        out.update({
            "requests": len(reqs),
            "prefill_seconds": round(sum(r.prompt_s for r in reqs)),
            "prefill_tokens": sum(r.prompt_tokens for r in reqs),
            "decode_seconds": round(sum(r.gen_s for r in reqs)),
            "decode_tokens": sum(r.gen_tokens for r in reqs),
            # [band start, tokens, seconds, requests]
            "decode_by_context": [[lo, v[0], round(v[1], 1), v[2]] for lo, v in sorted(by.items())],
        })
    return out


def step_bands(rdir: Path) -> list[dict]:
    """Per context band: steps, mean reasoning characters, budget hits and output-limit stops."""
    by: dict[int, list[dict]] = {}
    for s in steps(rdir):
        by.setdefault(band(s["context"]), []).append(s)
    return [{"band": lo, "steps": len(ss),
             "reasoning": round(sum(s["reasoning"] for s in ss) / len(ss)),
             "budget_hits": sum(1 for s in ss if s["budget"]),
             "length_stops": sum(1 for s in ss if s["finish"] == "length")}
            for lo, ss in sorted(by.items())]


def hours(seconds: float) -> str:
    return f"{seconds / 3600:.1f} h" if seconds >= 3600 else f"{seconds / 60:.0f} min"


def time_lines(stats: dict) -> list[str]:
    """Markdown bullet lines: where the time went and how the model thought."""
    lines = []
    if stats.get("decode_seconds"):
        dec, pre = stats["decode_seconds"], stats.get("prefill_seconds") or 0
        tps = stats["decode_tokens"] / dec if dec else 0
        line = (f"- model time: {hours(dec)} generating ({stats['decode_tokens']:,} tokens at {tps:.1f} t/s), "
                f"{hours(pre)} reading prompts ({stats.get('prefill_tokens', 0):,} tokens) "
                f"over {stats.get('requests', 0)} requests")
        if stats.get("tool_seconds") is not None:
            line += f"; tools ran {hours(stats['tool_seconds'])}"
        lines.append(line)
        bands = [f"{band_label(lo)} {tok / s:.1f}" for lo, tok, s, _ in stats.get("decode_by_context") or []
                 if s >= 30]
        if bands:
            lines.append("- generation speed by context (t/s): " + ", ".join(bands))
    if stats.get("steps"):
        share = stats.get("reasoning_share")
        lines.append(f"- thinking: {share:.0%} of the generated text was reasoning; " if share is not None else
                     "- thinking: ")
        lines[-1] += (f"{stats.get('budget_hits', 0)} of {stats['steps']} steps hit the reasoning budget, "
                      f"{stats.get('length_stops', 0)} stopped at the output limit")
    return lines
