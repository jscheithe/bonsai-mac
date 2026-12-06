"""Read `kilo run --format json` event streams: render them and collect stats.

Kilo prints one JSON object per line:
  step_start / step_finish (tokens, tok/s) / tool_use / text / error
A compaction shows up as a synthetic text part with metadata.compaction_continue.
The same renderer drives the live view in `bonsai task` and `bonsai watch`.
"""
from __future__ import annotations

import json
import os
import re
import textwrap
from dataclasses import dataclass, field

from . import ui
from .config import REASONING_BUDGET_MESSAGE

COMPACTION_TEXT = "Continue if you have next steps"

ICONS = {
    "read": "→", "grep": "✱", "glob": "✱", "list": "✱", "codesearch": "✱",
    "bash": "$", "edit": "✎", "write": "✎", "multiedit": "✎", "patch": "✎", "apply_patch": "✎",
    "todowrite": "☐", "todoread": "☐", "webfetch": "⇣", "websearch": "⇣", "task": "◆",
}


def parse(line: str) -> dict | None:
    line = line.strip()
    if not line.startswith("{"):
        return None
    try:
        ev = json.loads(line)
    except ValueError:
        return None
    return ev if isinstance(ev, dict) and "type" in ev else None


def is_abort(ev: dict) -> bool:
    """An error event that only reports that the session was aborted."""
    return ev.get("type") == "error" and "abort" in error_message(ev).lower()


def is_compaction(ev: dict) -> bool:
    part = ev.get("part") or {}
    meta = part.get("metadata") or {}
    if meta.get("compaction_continue") or part.get("type") == "compaction" or ev.get("type") == "compaction":
        return True
    return bool(part.get("synthetic")) and COMPACTION_TEXT in str(part.get("text") or "")


def error_message(ev: dict) -> str:
    err = ev.get("error") or {}
    if isinstance(err, str):
        return ui.safe(ui.strip_ansi(err))
    data = err.get("data") or {}
    # Kilo colours some messages ("\x1b[91mError: …"); the codes go before printing
    return ui.safe(ui.strip_ansi(str(data.get("message") or err.get("message") or err.get("name") or "unknown error")))


@dataclass
class Stats:
    """Aggregates for one `kilo run` (one iteration)."""
    session_id: str = ""
    label: str = ""            # what the runner called this session (task title, "single session")
    context_limit: int = 0     # the session's context window, from the runner
    meta_seen: bool = False    # the log came from a runner that writes session_meta/status events
    status_seen: bool = False  # at least one periodic status line was logged
    steps: int = 0
    tools: int = 0
    tool_errors: int = 0
    context: int = 0          # tokens in the last request (≈ current context size)
    peak_context: int = 0
    input_tokens: int = 0     # summed over requests (what the server had to process)
    output_tokens: int = 0
    tok_per_s: float = 0.0
    compactions: int = 0
    errors: list = field(default_factory=list)
    files_edited: set = field(default_factory=set)
    started_ms: int = 0
    first_compaction: dict | None = None   # where the session was when context first overflowed
    first_step_s: float = 0.0  # session start to the first finished step: mostly the cold prefill
    cache_read_tokens: int = 0  # prompt tokens served from the server's cache (not prefilled again)
    cost: float = 0.0          # US dollars as Kilo prices the steps (0 for local models)
    speed_sum: float = 0.0     # sum and count of per-step generation speeds, for the average
    speed_n: int = 0
    # Memory, sampled by the runner while the session runs (macOS; 0 / "" elsewhere)
    peak_wired: int = 0        # bytes, system-wide wired (model + KV cache + what macOS pins)
    min_available: int = 0     # bytes apps could still get (free + inactive + purgeable)
    swap_growth: int = 0       # bytes of swap added since the session started
    pressure: str = ""         # worst kernel memory pressure seen: normal | warn | critical
    peak_swap: int = 0         # bytes of swap in use, system-wide
    peak_stored: int = 0       # bytes held compressed (in RAM or swap), system-wide
    peak_server: int = 0       # bytes: the model server's footprint (server.model_footprint)
    memory_users: dict = field(default_factory=dict)   # GB by program at the start (server.memory_hogs)

    @property
    def avg_tok_per_s(self) -> float:
        return self.speed_sum / self.speed_n if self.speed_n else 0.0

    def add_memory(self, wired: int, available: int, swap_used: int, pressure: str, baseline_swap: int,
                   stored: int = 0, server: int = 0) -> None:
        self.peak_wired = max(self.peak_wired, wired)
        self.peak_swap = max(self.peak_swap, swap_used)
        self.peak_stored = max(self.peak_stored, stored)
        self.peak_server = max(self.peak_server, server)
        self.min_available = min(self.min_available, available) if self.min_available else available
        self.swap_growth = max(self.swap_growth, swap_used - baseline_swap)
        order = {"": 0, "normal": 1, "warn": 2, "critical": 3}
        if order.get(pressure, 0) > order.get(self.pressure, 0):
            self.pressure = pressure

    def add(self, ev: dict, after_end: bool = False) -> None:
        """Count one event. `after_end`: the runner already ended this session, so an
        "Aborted" error and tool calls cut off by it are the runner's doing, not failures."""
        self.session_id = self.session_id or str(ev.get("sessionID") or "")
        ts = ev.get("timestamp")
        if isinstance(ts, (int, float)) and not self.started_ms:
            self.started_ms = int(ts)
        kind = ev.get("type")
        part = ev.get("part") or {}
        if kind == "session_meta":
            self.meta_seen = True
            if ev.get("label"):
                self.label = str(ev["label"])
            try:
                self.context_limit = int(ev.get("context_limit") or self.context_limit or 0)
            except (TypeError, ValueError):
                pass
            return
        if kind == "status":
            self.status_seen = True
            return
        if kind == "step_finish":
            self.steps += 1
            tok = part.get("tokens") or {}
            total = int(tok.get("total") or 0)
            if total:
                self.context = total
                self.peak_context = max(self.peak_context, total)
            self.input_tokens += int(tok.get("input") or 0)
            self.cache_read_tokens += int((tok.get("cache") or {}).get("read") or 0)
            self.output_tokens += int(tok.get("output") or 0) + int(tok.get("reasoning") or 0)
            cost = part.get("cost")
            if isinstance(cost, (int, float)) and cost > 0:
                self.cost += float(cost)
            gen = (part.get("metrics") or {}).get("generation")
            if isinstance(gen, (int, float)) and gen > 0:
                self.tok_per_s = float(gen)
                self.speed_sum += float(gen)
                self.speed_n += 1
        elif kind == "tool_use":
            self.tools += 1
            state = part.get("state") or {}
            failed = state.get("status") == "error" or (state.get("metadata") or {}).get("exit") not in (None, 0)
            if failed and not after_end:   # a call cut off because the runner ended the session isn't a failure
                self.tool_errors += 1
            tool = part.get("tool") or ""
            if tool in ("edit", "write", "multiedit", "patch", "apply_patch"):
                fp = (state.get("input") or {}).get("filePath")
                if fp:
                    self.files_edited.add(fp)
        elif kind == "text" and is_compaction(ev):
            self.compactions += 1
            if self.first_compaction is None:
                self.first_compaction = {
                    "step": self.steps, "tools": self.tools, "context": self.peak_context,
                    "minutes": round((ts - self.started_ms) / 60000, 1)
                    if isinstance(ts, (int, float)) and self.started_ms else None,
                }
        elif kind == "error":
            if not (after_end and is_abort(ev)):
                self.errors.append(error_message(ev))

    def as_dict(self) -> dict:
        return {
            "session_id": self.session_id, "steps": self.steps, "tools": self.tools,
            "tool_errors": self.tool_errors, "context": self.context, "peak_context": self.peak_context,
            "input_tokens": self.input_tokens, "output_tokens": self.output_tokens,
            "cache_read_tokens": self.cache_read_tokens, "cost": round(self.cost, 4),
            "tok_per_s": round(self.tok_per_s, 2), "compactions": self.compactions,
            "first_compaction": self.first_compaction, "first_step_s": round(self.first_step_s, 1),
            "errors": self.errors, "files_edited": sorted(self.files_edited),
            "avg_tok_per_s": round(self.avg_tok_per_s, 2),
            "peak_wired_gb": round(self.peak_wired / 2**30, 2) if self.peak_wired else None,
            "min_available_gb": round(self.min_available / 2**30, 2) if self.peak_wired else None,
            "swap_growth_gb": round(max(0, self.swap_growth) / 2**30, 2) if self.peak_wired else None,
            "memory_pressure": self.pressure or None,
            "peak_swap_gb": round(self.peak_swap / 2**30, 2) if self.peak_wired else None,
            "peak_compressed_gb": round(self.peak_stored / 2**30, 2) if self.peak_stored else None,
            "peak_server_footprint_gb": round(self.peak_server / 2**30, 2) if self.peak_server else None,
            "memory_users_gb": self.memory_users or None,
        }


# --------------------------------------------------------------------------
# Rendering

def _rel(path: str, root: str) -> str:
    path = ui.safe(path)
    if root and path.rstrip("/") == root.rstrip("/"):
        return "."
    if root and path.startswith(root.rstrip("/") + "/"):
        return path[len(root.rstrip("/")) + 1:]
    return ui.home_path(path)


def _first_line(text: str) -> str:
    for line in str(text).splitlines():
        if line.strip():
            return ui.safe(line).strip()
    return ""


def _tool_seconds(part: dict) -> float | None:
    """How long the tool took, from Kilo's state.time or a harness's duration."""
    state = part.get("state") or {}
    t = state.get("time") or {}
    try:
        start, end = float(t.get("start")), float(t.get("end"))
        if end >= start:
            return (end - start) / 1000
    except (TypeError, ValueError):
        pass
    try:
        ms = (state.get("metadata") or {}).get("duration_ms")
        if ms is not None:
            return max(0.0, float(ms) / 1000)
    except (TypeError, ValueError):
        pass
    return None


def tool_summary(part: dict, root: str = "", verbose: bool = False) -> tuple[str, str]:
    """(detail, suffix) for a tool_use part. `verbose` keeps commands, patterns and
    titles whole instead of fitting them to one short line."""
    tool = part.get("tool") or "?"
    state = part.get("state") or {}
    inp = state.get("input") or {}
    meta = state.get("metadata") or {}
    detail, suffix = "", ""
    if tool == "read":
        detail = _rel(str(inp.get("filePath", "")), root)
        off, lim = inp.get("offset"), inp.get("limit")
        if off or lim:
            start = int(off or 1)
            detail += ui.muted(f":{start}-{start + int(lim or 0) - 1}" if lim else f":{start}-")
    elif tool in ("grep", "glob"):
        pattern = ui.safe(inp.get("pattern", ""))
        detail = f'"{pattern if verbose else ui.shorten(pattern, 60)}"'
        where = inp.get("path") or inp.get("include")
        if where:
            detail += ui.muted(f" in {_rel(str(where), root)}")
        count = meta.get("matches", meta.get("count"))
        if isinstance(count, int):
            suffix = ui.muted(f"{count} match" + ("" if count == 1 else "es"))
    elif tool == "list":
        detail = _rel(str(inp.get("path") or "."), root)
    elif tool == "bash":
        command = ui.safe(inp.get("command", ""))
        detail = command if verbose else _first_line(command)   # render() fits it to the line
        code = meta.get("exit")
        if isinstance(code, int):
            suffix = ui.leaf(ui.OK) if code == 0 else ui.error_text(f"exit {code}")
            if code != 0 and not verbose:
                tail = [ui.safe(l) for l in str(state.get("output") or meta.get("output") or "").splitlines()
                        if ui.safe(l).strip()]
                if tail:
                    suffix += ui.muted(f"  {ui.shorten(tail[-1], 40)}")
    elif tool in ("edit", "write", "multiedit", "patch", "apply_patch"):
        detail = _rel(str(inp.get("filePath") or inp.get("path") or part.get("state", {}).get("title", "")), root)
    elif tool == "todowrite":
        todos = inp.get("todos") or []
        done = sum(1 for t in todos if isinstance(t, dict) and t.get("status") == "completed")
        detail = f"{len(todos)} todos" + (ui.muted(f", {done} done") if done else "")
    elif tool in ("webfetch",):
        detail = ui.safe(inp.get("url", ""))
    else:
        title = ui.safe(state.get("title") or "")
        raw = title or json.dumps(inp)
        detail = ui.safe(raw if verbose else raw[:200])
    if state.get("status") == "error":
        code = meta.get("exit")
        if verbose:
            # The full error text is in the output block below; keep the line short.
            suffix = ui.error_text(ui.FAIL + (f" exit {code}" if isinstance(code, int) else ""))
        else:
            msg = _first_line(state.get("error") or "failed")
            suffix = ui.error_text(f"{ui.FAIL} {ui.shorten(msg, 70)}")
    if verbose:
        seconds = _tool_seconds(part)
        if seconds is not None:
            suffix += ui.muted(("  " if suffix else "") + (ui.duration(seconds) if seconds >= 60
                                                           else f"{seconds:.1f}s"))
    return detail, suffix


def head_tail(lines: list[str], head: int = 2, tail: int = 2) -> tuple[list[str], int, list[str]]:
    """Split lines into (first, hidden count, last) for a short overview."""
    if len(lines) <= head + tail + 1:
        return lines, 0, []
    return lines[:head], len(lines) - head - tail, lines[-tail:]


BUDGET_NOTE = "(reasoning budget reached: told to answer now)"


# Lines of thinking and tool calls are cut where the terminal ends, so every
# shortened line ends in the same column ("    ∴ " and "    $ bash " both count).
PAD = "    "


def _lines(text) -> list[str]:
    text = str(text or "")
    if REASONING_BUDGET_MESSAGE in text:     # llama.cpp appends it mid-sentence: its own line
        text = text.replace(REASONING_BUDGET_MESSAGE, "\n" + BUDGET_NOTE + "\n")
    return [l for l in (ui.safe(l).rstrip() for l in text.splitlines()) if l.strip()]


_LIST_ITEM = re.compile(r"^(\s*(?:[-*•]|\d+[.)])\s+)")


def _wrap(line: str, room: int) -> list[str]:
    """One line of the agent's message, wrapped to `room` columns; a list item's
    continuation lines start under its text."""
    m = _LIST_ITEM.match(line)
    indent = " " * (len(m.group(1)) if m else len(line) - len(line.lstrip()))
    return textwrap.wrap(line, max(20, room), subsequent_indent=indent, break_on_hyphens=False,
                         drop_whitespace=True) or [line]


def _hard_wrap(line: str, room: int) -> list[str]:
    """Break one line at exactly `room` columns without changing a character of it."""
    room = max(1, room)
    return [line[i:i + room] for i in range(0, len(line), room)] or [""]


def _message(text) -> list[str]:
    """The agent's text: every line, wrapped, never shortened. It is what the agent tells
    you (its report, an edge case it is unsure about), so none of it is left out."""
    bar = ui.leaf("│")
    room = ui.width() - len(PAD) - 2
    return [f"{PAD}{bar} {w}" for l in _lines(text) for w in _wrap(l, room)]


def _thinking(text, verbose: bool) -> list[str]:
    """Reasoning: the first and last two lines, the middle elided (all of them with
    `verbose`); each line cut at the end of the terminal unless `verbose` wraps it."""
    lines = [l.strip() for l in _lines(text)]
    if not lines:
        return []
    bar, room = ui.faint("∴"), ui.width() - len(PAD) - 2
    if verbose:
        return [f"{PAD}{bar} {ui.muted(w)}" for l in lines for w in _wrap(l, room)]
    first, hidden, last = head_tail(lines)
    out = [f"{PAD}{bar} {ui.muted(ui.shorten(l, room))}" for l in first]
    if hidden:
        out.append(f"{PAD}{bar} {ui.faint(f'… {hidden} more line' + ('s' if hidden != 1 else ''))}")
    out += [f"{PAD}{bar} {ui.muted(ui.shorten(l, room))}" for l in last]
    return out


def _tool_lines(part: dict, root: str, verbose: bool) -> list[str]:
    tool = ui.safe(part.get("tool") or "?")
    detail, suffix = tool_summary(part, root, verbose)
    icon = ICONS.get(tool, "•")
    name = {"todowrite": "todo", "multiedit": "edit", "apply_patch": "patch"}.get(tool, tool)
    head = f"{PAD}{ui.accent(icon)} {ui.muted(name.ljust(5))} "
    tail = f"  {suffix}" if suffix else ""
    if not verbose:
        room = ui.width() - ui.visible_len(head) - ui.visible_len(tail)
        if ui.visible_len(detail) > room and tail and ui.visible_len(detail) > 24:
            # a long command and its exit status: the command gives way first
            if "\x1b" in detail:
                detail = ui.clip(detail, max(24, room))
            else:
                detail = ui.shorten(detail, max(24, room))
        return [ui.clip(head + detail + tail)]
    # Verbose: every line of a multi-line command, pattern or title, whole; long
    # lines wrap instead of being shortened, with the status on the last line.
    detail = ui.strip_ansi(str(detail))
    raw = detail.splitlines() or [""]
    room = max(20, ui.width() - ui.visible_len(head))
    tail_room = ui.visible_len(tail)
    indent = " " * ui.visible_len(head)
    out = []
    for i, line in enumerate(raw):
        limit = max(20, room - (tail_room if i == len(raw) - 1 else 0))
        for piece in _hard_wrap(line, limit):
            out.append((head if not out else indent) + piece)
    out[-1] += tail
    return out


def _tool_output(part: dict) -> list[str]:
    """A tool's full output, diff and (for old logs without metadata) its edit input."""
    state = part.get("state") or {}
    meta = state.get("metadata") or {}
    out = state.get("output")
    if out is None:
        out = meta.get("output")
    output = str(out) if out and str(out).strip() else ""
    diff = meta.get("diff")
    if not diff and isinstance(meta.get("filediff"), dict):
        diff = meta["filediff"].get("patch")
    diff = str(diff) if diff and str(diff).strip() and str(diff).strip() not in output else ""
    if not diff:
        diff = _input_diff(part)
    if not output and not diff:
        return []
    bar = ui.faint("│")
    room = max(20, ui.width() - len(PAD) - 2)
    lines = []
    if output:
        raw = [ui.safe(l).rstrip() for l in output.splitlines()]
        while raw and not raw[-1].strip():
            raw.pop()
        while raw and not raw[0].strip():
            raw.pop(0)
        lines += [f"{PAD}{bar} {ui.muted(piece)}" for l in raw for piece in _hard_wrap(l, room)]
    if diff:
        if lines:
            lines.append(f"{PAD}{bar}")
        raw = [ui.safe(l).rstrip() for l in diff.splitlines()]
        while raw and not raw[-1].strip():
            raw.pop()
        lines += [f"{PAD}{bar} {_diff_line(l)}" for l in raw]
    return lines


def _input_diff(part: dict) -> str:
    """A diff built from the edit tool's input, for logs that carry no metadata.diff
    (older Pi logs, and harnesses that only log the call)."""
    tool = part.get("tool") or ""
    if tool not in ("edit", "multiedit", "apply_patch", "patch"):
        return ""
    inp = (part.get("state") or {}).get("input") or {}
    chunks: list[str] = []

    def edit(old, new, more: bool) -> None:
        old, new = str(old or ""), str(new or "")
        if not old.strip() and not new.strip():
            return
        if chunks:
            chunks.append("@@")
        else:
            chunks.append("@@ edit" if not more else "@@")
        chunks.extend("-" + line for line in old.splitlines())
        chunks.extend("+" + line for line in new.splitlines())

    if tool in ("apply_patch", "patch"):
        patch = inp.get("patch") or inp.get("text") or ""
        return str(patch) if str(patch).strip() else ""
    edits = inp.get("edits")
    if isinstance(edits, list) and edits:
        for e in edits:
            if isinstance(e, dict):
                edit(e.get("oldText") or e.get("oldString") or "",
                     e.get("newText") or e.get("newString") or "", len(edits) > 1)
    else:
        edit(inp.get("oldString") or inp.get("oldText") or "",
             inp.get("newString") or inp.get("newText") or "", False)
    return "\n".join(chunks)


def _diff_line(line: str) -> str:
    if line.startswith(("+++", "---", "Index:", "===")):
        return ui.muted(line)
    if line.startswith("+"):
        return ui.leaf(line)
    if line.startswith("-"):
        return ui.error_text(line)
    if line.startswith("@@"):
        return ui.accent(line)
    return ui.muted(line)


def _session_end(ev: dict) -> list[str]:
    """The summary `bonsai task` prints under a session, replayed in `watch --verbose`."""
    out = []
    outcome = ui.safe(ev.get("outcome") or "").strip()
    if outcome:
        if ev.get("failed"):
            prefix = f"{PAD}{ui.error_text(ui.FAIL)} "
            pieces = _wrap(outcome, ui.width() - ui.visible_len(prefix))
            out.append(prefix + ui.safe(pieces[0]))
            out += [" " * ui.visible_len(prefix) + ui.safe(p) for p in pieces[1:]]
        else:
            pieces = _wrap(outcome, ui.width() - len(PAD))
            out += [f"{PAD}{ui.safe(p)}" for p in pieces]
    rows = ev.get("rows") or []
    rows = [r for r in rows if isinstance(r, (list, tuple)) and len(r) >= 2]
    if rows:
        pad = max(len(str(r[0])) for r in rows)
        room = max(20, ui.width() - len(PAD) - pad - 2)
        for key, value in rows:
            pieces = _wrap(str(value), room)
            out.append(f"{PAD}{ui.muted(str(key).ljust(pad))}  {ui.safe(pieces[0])}")
            out += [" " * (len(PAD) + pad + 2) + ui.safe(p) for p in pieces[1:]]
    for line in ev.get("lines") or []:
        text = ui.safe(str(line)).strip()
        if text:
            out.append(f"{PAD}{ui.muted(text)}")
    return out


def render(ev: dict, root: str = "", verbose: bool = False) -> list[str]:
    """Lines to print for one event (often none)."""
    kind = ev.get("type")
    part = ev.get("part") or {}
    pad = PAD
    if kind == "tool_use":
        out = _tool_lines(part, root, verbose)
        if verbose:
            out += _tool_output(part)
        return out
    if kind == "status":
        if not verbose:
            return []
        text = ui.safe(ev.get("text") or "").strip()
        if not text:
            return []
        return [f"{PAD}{ui.muted(w)}" for w in _wrap(text, ui.width() - len(PAD))]
    if kind == "session_end":
        return _session_end(ev) if verbose else []
    if kind == "text":
        if is_compaction(ev):
            note = ("context compacted — the summary may be lossy; "
                    "the plan in .bonsai/ is the source of truth")
            if verbose:
                room = ui.width() - len(PAD) - 2
                pieces = _wrap(note, room)
                return [f"{pad}{ui.warn_text('⟳')} {ui.warn_text(pieces[0])}"] + \
                       [f"{pad}  {ui.warn_text(p)}" for p in pieces[1:]]
            return [f"{pad}{ui.warn_text('⟳')} {ui.warn_text('context compacted')} "
                    f"{ui.muted('— the summary may be lossy; the plan in .bonsai/ is the source of truth')}"]
        return _message(part.get("text"))
    if kind == "reasoning":
        return _thinking(part.get("text"), verbose)
    if kind == "error":
        msg = error_message(ev)
        if verbose:
            prefix = f"{pad}{ui.error_text(ui.FAIL)} {ui.error_text('error:')} "
            pieces = _wrap(msg, ui.width() - ui.visible_len(prefix))
            return [prefix + pieces[0]] + \
                   [" " * ui.visible_len(prefix) + p for p in pieces[1:]]
        return [f"{pad}{ui.error_text(ui.FAIL)} {ui.error_text('error:')} {msg}"]
    return []


def live_detail(stats: Stats, context_limit: int = 0) -> str:
    """Spinner detail: 'step 4 · ctx 21.9K/96K (22%) · 6.0 t/s'."""
    context_limit = context_limit or stats.context_limit
    bits = [f"step {stats.steps + 1}"]
    if stats.context:
        ctx = f"ctx {ui.tokens(stats.context)}"
        if context_limit:
            ctx += f"/{ui.ctx(context_limit)} ({stats.context * 100 // context_limit}%)"
        bits.append(ctx)
    if stats.tok_per_s:
        bits.append(f"{stats.tok_per_s:.1f} t/s")
    if stats.compactions:
        bits.append(f"compacted ×{stats.compactions}")
    return f" {ui.DOT} ".join(bits)


def read_log(path: str | os.PathLike) -> tuple[list[dict], Stats]:
    events, stats = [], Stats()
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                ev = parse(line)
                if ev:
                    events.append(ev)
                    stats.add(ev)
    except OSError:
        pass
    return events, stats


def render_log(path: str | os.PathLike, root: str = "",
               verbose: bool = False) -> tuple[list[str], Stats]:
    """Render a whole session log in order. With `verbose`, non-JSON diagnostics from
    the harness are kept too instead of being skipped like noise."""
    lines, stats = [], Stats()
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                ev = parse(raw)
                if ev:
                    stats.add(ev)
                    lines += render(ev, root, verbose)
                elif verbose and raw.strip():
                    lines.append(f"{PAD}{ui.faint(ui.safe(raw.rstrip()))}")
    except OSError:
        pass
    return lines, stats
