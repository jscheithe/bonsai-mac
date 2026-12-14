"""Terminal output: one palette, a few building blocks, and a small bonsai.

Everything that prints to the user goes through here, so colours and symbols
stay consistent across commands, and every line fits the terminal: `_emit` wraps
what is too long with `wrap`, the one wrapping function. Colour is used only on a
TTY and honours NO_COLOR / FORCE_COLOR.
"""
from __future__ import annotations

import itertools
import os
import re
import shutil
import sys
import threading
import time
from typing import Iterable, Sequence

# --------------------------------------------------------------------------
# Colour

def _want_color(stream) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR") or os.environ.get("BONSAI_COLOR") == "1":
        return True
    if os.environ.get("TERM") == "dumb":
        return False
    return hasattr(stream, "isatty") and stream.isatty()


COLOR = _want_color(sys.stdout)
TTY = hasattr(sys.stdout, "isatty") and sys.stdout.isatty()

# 256-colour codes: works in Terminal.app, iTerm2, Ghostty, VS Code, tmux.
#
# One look everywhere, as in `bonsai --help`:
#   title()      leaf, bold   what this output is about: `bonsai`, a command, a run, a suite
#   heading()    trunk        a section within it: "Start here", "Options", "Runs"
#   accent()     accent       anything you can type: commands, problem, suite, profile and run names
#   plain                     what things do or are
#   muted()      muted        notes, hints, table headers, units, paths shown in passing
#   ok/warn/fail leaf/warn/error  outcomes, with ✓ ! ✗
PALETTE = {
    "leaf": "38;5;114",     # canopy, success, brand
    "moss": "38;5;71",      # canopy shadow
    "trunk": "38;5;137",    # trunk, highlights
    "pot": "38;5;173",      # pot, numbers
    "accent": "38;5;110",   # commands, names
    "warn": "38;5;179",
    "error": "38;5;167",
    "muted": "38;5;245",
    "faint": "38;5;240",
    "bold": "1",
}


def style(text: str, *roles: str) -> str:
    if not COLOR or not roles:
        return text
    codes = ";".join(PALETTE[r] for r in roles if r in PALETTE)
    return f"\033[{codes}m{text}\033[0m"


def leaf(t: str) -> str: return style(t, "leaf")
def accent(t: str) -> str: return style(t, "accent")
def muted(t: str) -> str: return style(t, "muted")
def faint(t: str) -> str: return style(t, "faint")
def warn_text(t: str) -> str: return style(t, "warn")
def error_text(t: str) -> str: return style(t, "error")
def num(t) -> str: return style(str(t), "pot")
def bold(t: str) -> str: return style(t, "bold")


def strip_ansi(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)


_UNSAFE = None


def safe(text) -> str:
    """Text from the model, tools or files, made safe to print: no escape sequences or other
    control characters (they could move the cursor, set the clipboard, retitle the window or
    hide text), and no bidirectional overrides that make a command read differently."""
    global _UNSAFE
    if _UNSAFE is None:
        _UNSAFE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
    return _UNSAFE.sub("", str(text).replace("\t", " "))


def visible_len(text: str) -> int:
    return len(strip_ansi(text))


def width() -> int:
    """Columns to fill: the terminal's, but at least 60 (narrower terminals wrap what
    bonsai prints a second time) and at most 120 (longer lines are hard to read)."""
    return max(60, min(shutil.get_terminal_size((100, 24)).columns, 120))


# --------------------------------------------------------------------------
# Wrapping

_SGR = re.compile(r"\x1b\[[0-9;]*m")
# What a line can start with before its text: a status symbol, a bar or a list marker.
# Continuation lines start under the text after it.
_MARKER = re.compile(r"^(?:[^\w\s]{1,2}|\d{1,2}[.)])$")
SEP = "·"     # between items of a line ("8.5 t/s · 8.1 at the end"): a line breaks there first


def _marker_indent(tokens: list[str]) -> int:
    """Columns before a line's text: its leading spaces and up to two markers ("│ - item")."""
    col, i = 0, 0
    if tokens and tokens[0].isspace():
        col, i = len(tokens[0]), 1
    for _ in range(2):
        if i + 1 < len(tokens) and _MARKER.match(strip_ansi(tokens[i])) and strip_ansi(tokens[i]) != SEP:
            col += visible_len(tokens[i]) + len(tokens[i + 1])
            i += 2
        else:
            break
    return col


def _open_codes(text: str, active: list[str]) -> list[str]:
    """The colour codes still in effect after `text`, starting from `active`."""
    for code in _SGR.findall(text):
        active = [] if code in ("\x1b[0m", "\x1b[m") else active + [code]
    return active


def _cut(text: str, n: int) -> tuple[str, str]:
    """`text` split after `n` visible characters; escape codes are never cut in half."""
    seen, pos = 0, 0
    while pos < len(text) and seen < n:
        m = _ANSI.match(text, pos)
        if m:
            pos = m.end()
            continue
        seen, pos = seen + 1, pos + 1
    while pos < len(text) and _ANSI.match(text, pos):     # codes right after the cut stay with it
        pos = _ANSI.match(text, pos).end()
    return text[:pos], text[pos:]


def wrap(text: str, limit: int | None = None, indent: int | str | None = None,
         exact: bool = False) -> list[str]:
    """`text` as lines of at most `limit` visible columns (default: `width()`).

    Lines that fit stay as they are. A longer one breaks at spaces, between items first
    (parts set apart by " · " or two or more spaces), and goes on under its text: after
    `indent` columns or the prefix `indent` (e.g. a coloured bar), by default after its
    leading spaces and markers ("  ! ", "    │ - "). A word longer than the room is never
    split: a path or command stays whole on a line of its own, so that it can be copied.
    With `exact`, lines break at exactly the room without changing a character (commands,
    tool output, diffs). Colours carry over the breaks."""
    limit = width() if limit is None else limit
    out = []
    for line in str(text).split("\n"):
        if visible_len(line) <= limit:
            out.append(line)
            continue
        tokens = [t for t in re.split(r"( +)", line) if t]
        lead = indent if indent is not None else _marker_indent(tokens)
        lead = " " * lead if isinstance(lead, int) else lead
        if visible_len(lead) > limit // 2:
            lead = " " * (limit // 2)
        room = limit - visible_len(lead)
        out += _wrap_exact(line, limit, lead) if exact else _wrap_words(tokens, limit, lead, room)
    return out


def _wrap_exact(line: str, limit: int, lead: str) -> list[str]:
    out, active, first = [], [], True
    while line:
        piece, line = _cut(line, limit if first else limit - visible_len(lead))
        start = "" if first else lead + "".join(active)
        active = _open_codes(piece, active)
        out.append(start + piece + ("\x1b[0m" if active and line else ""))
        first = False
    return out


def _wrap_words(tokens: list[str], limit: int, lead: str, room: int) -> list[str]:
    out: list[str] = []
    cur, used, empty, gap, active = "", 0, True, "", []

    def brk():
        nonlocal cur, used, empty, gap
        out.append(cur.rstrip() + ("\x1b[0m" if active else ""))
        cur, used, empty, gap = lead + "".join(active), visible_len(lead), True, ""

    def put(tok):
        nonlocal cur, used, empty, gap, active
        cur, used, empty, gap = cur + gap + tok, used + len(gap) + visible_len(tok), False, ""
        active = _open_codes(tok, active)

    def item_after(i: int) -> int:
        """Columns of the item that starts after token i: up to the next " · " or wide gap."""
        j = i + 1
        while j < len(tokens) and tokens[j].startswith(" "):
            j += 1
        k = j
        while k < len(tokens) and strip_ansi(tokens[k]) != SEP and not tokens[k].startswith("  "):
            k += 1
        return visible_len("".join(tokens[j:k]).rstrip(" "))

    for i, tok in enumerate(tokens):
        if tok.startswith(" "):
            if empty and not out:                  # the line's own leading spaces
                cur, used = cur + tok, used + len(tok)
            elif not empty:
                gap = tok
                # a wide gap ends an item ("resume it:  bonsai task"): the next one goes whole
                # on the next line if it doesn't fit here
                item = item_after(i)
                if len(tok) >= 2 and used + len(tok) + item > limit and item <= room:
                    brk()
            continue
        w = visible_len(tok)
        if not empty and strip_ansi(tok) == SEP and used + len(gap) + w <= limit:
            # an item ends here; if the next one doesn't fit on this line, it starts the next
            item = item_after(i)
            after = len(tokens[i + 1]) if i + 1 < len(tokens) and tokens[i + 1].startswith(" ") else 0
            if used + len(gap) + w + after + item > limit and item <= room:
                put(tok)
                brk()
                continue
        if not empty and used + len(gap) + w > limit:
            brk()
        put(tok)
    if not empty:
        out.append(cur.rstrip())
    return out


# --------------------------------------------------------------------------
# Symbols

OK = "✓"
FAIL = "✗"
WARN = "!"
DOT = "·"
BULLET = "•"


def _emit(line: str, stream=None, indent: int | str | None = None) -> None:
    """Print `line`, wrapped to the terminal (see `wrap`)."""
    stream = stream or sys.stdout
    Spinner.clear_active()
    print("\n".join(wrap(line, indent=indent)), file=stream, flush=True)


def say(text: str = "") -> None:
    _emit(text)


def ok(text: str) -> None:
    _emit(f"  {leaf(OK)} {text}")


def info(text: str) -> None:
    _emit(f"  {muted(BULLET)} {text}")


def warn(text: str) -> None:
    _emit(f"  {warn_text(WARN)} {text}", sys.stderr)


def fail(text: str) -> None:
    _emit(f"  {error_text(FAIL)} {text}", sys.stderr)


# A hint that ends in a command: "start or continue:  bonsai eval run local"
_HINT_COMMAND = re.compile(r"^(.*?:\s+|\s*)((?:bonsai|kilo|uv|git|brew|npm)\s.*)$")


def hint(text: str) -> None:
    """A grey note; a command at its end (after a colon) is shown like a command."""
    m = _HINT_COMMAND.match(text) if "\033" not in text else None
    if m:
        # the command ends at two spaces or a " · ": what follows explains it
        cmd, gap, tail = (re.split(r"(\s{2,}|\s·\s)", m.group(2), maxsplit=1) + ["", ""])[:3]
        _emit(f"    {muted(m.group(1)) if m.group(1).strip() else m.group(1)}{accent(cmd)}{gap}{muted(tail)}".rstrip())
        return
    _emit(f"    {muted(text)}")


def title(text: str) -> None:
    """What the output is about (once, at the top): the command, run or suite."""
    _emit("")
    _emit(f"  {style(text, 'leaf', 'bold')}")


def heading(text: str) -> None:
    """A section, like "Start here" in `bonsai --help`."""
    _emit("")
    _emit(f"  {style(text, 'trunk')}")


def rule(left: str = "", right: str = "", color: str = "faint") -> str:
    """A full-width line: `── left ──────── right ──`."""
    w = width() - 2
    left_part = f"── {left} " if left else "──"
    right_part = f" {right} ──" if right else "──"
    fill = max(2, w - visible_len(left_part) - visible_len(right_part))
    return "  " + style("── ", color) + left + (" " if left else "") + style("─" * fill, color) + (
        (" " + right + style(" ──", color)) if right else style("──", color))


def kv(rows: Sequence[tuple[str, str]], indent: int = 4) -> None:
    """Aligned `label  value` lines."""
    if not rows:
        return
    pad = max(len(k) for k, _ in rows)
    for k, v in rows:
        _emit(" " * indent + muted(k.ljust(pad)) + "  " + v, indent=indent + pad + 2)


def kv_items(label: str, items: Sequence[str], pad: int, indent: int = 4,
             empty: str = "nothing") -> list[tuple[str, str]]:
    """kv rows for a list: one row, comma-separated, if it fits the line next to a label
    `pad` wide; otherwise one item per row, the label on the first, so none breaks in two."""
    one = ", ".join(items) or empty
    if len(items) < 2 or indent + max(pad, len(label)) + 2 + visible_len(one) <= width():
        return [(label, one)]
    return [(label, items[0])] + [("", item) for item in items[1:]]


def table(headers: Sequence[str], rows: Iterable[Sequence[str]], align: str = "", indent: int = 2,
          shrink: Sequence[int] = (), keep_start: int = 0) -> None:
    """Simple table; `align` holds one of l/r per column (default left).

    If it is wider than the terminal, the columns in `shrink` (in that order) give up width:
    their cells lose their middle, keeping at least `keep_start` characters at the start
    (e.g. a run name's date and time). Whatever still doesn't fit is cut at the end.
    A row that is a plain string is a heading over the rows after it: printed as it is, it
    takes no part in the column widths."""
    rows = [r if isinstance(r, str) else list(map(str, r)) for r in rows]
    cols = len(headers)
    rows = [r if isinstance(r, str) else r + [""] * (cols - len(r)) for r in rows]
    widths = [visible_len(h) for h in headers]
    for r in rows:
        if isinstance(r, str):
            continue
        for i, cell in enumerate(r):
            widths[i] = max(widths[i], visible_len(cell))
    total = indent + sum(widths) + 2 * (cols - 1)
    for col in shrink:
        over = total - width()
        if over <= 0:
            break
        floor = max(visible_len(headers[col]), min(widths[col], max(keep_start + 4, 12)))
        new = max(floor, widths[col] - over)
        if new < widths[col]:
            for r in rows:
                if not isinstance(r, str) and visible_len(r[col]) > new:
                    plain = strip_ansi(r[col])
                    cut = middle(plain, new, keep_start)
                    r[col] = r[col].replace(plain, cut) if plain in r[col] else cut
            total -= widths[col] - new
            widths[col] = new

    def fmt(cells, head=False):
        out = []
        for i, cell in enumerate(cells):
            gap = widths[i] - visible_len(cell)
            a = align[i] if i < len(align) else "l"
            cell = (" " * gap + cell) if a == "r" else (cell + " " * gap)
            out.append(cell)
        line = "  ".join(out).rstrip()
        return clip(" " * indent + (muted(line) if head else line))

    _emit(fmt(headers, head=True))
    for r in rows:
        _emit(clip(" " * indent + r) if isinstance(r, str) else fmt(r))


def confirm(question: str, default: bool = False, assume_yes: bool = False) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        return default
    suffix = "[Y/n]" if default else "[y/N]"
    Spinner.clear_active()
    try:
        answer = input(f"  {accent('?')} {question} {muted(suffix)} ").strip().lower()
    except EOFError:
        return default
    if not answer:
        return default
    return answer in ("y", "yes")


def choose(question: str, options: Sequence[str], default: str, assume_yes: bool = False) -> str:
    """One of `options` (typed in full or by its first letters); `default` on Enter, with -y,
    or without a terminal. Asks again on an answer that matches none."""
    if assume_yes or not sys.stdin.isatty():
        return default
    shown = "/".join(options)
    Spinner.clear_active()
    while True:
        try:
            answer = input(f"  {accent('?')} {question} {muted(f'[{shown}] ({default})')} ").strip().lower()
        except EOFError:
            return default
        if not answer:
            return default
        found = [o for o in options if o.lower().startswith(answer)]
        if len(found) == 1:
            return found[0]
        say(f"    {muted('one of: ' + ', '.join(options))}")


# --------------------------------------------------------------------------
# Formatting helpers

SPARKS = "▁▂▃▄▅▆▇█"


def sparkline(values: Sequence[float], lo: float | None = None, hi: float | None = None, width: int = 60) -> str:
    """One bar per value, scaled between lo and hi (default: the values' own range).
    More values than `width` are averaged into `width` bars."""
    vals = [float(v or 0) for v in values]
    if len(vals) > width:
        step = len(vals) / width
        vals = [sum(vals[int(i * step):max(int((i + 1) * step), int(i * step) + 1)])
                / len(vals[int(i * step):max(int((i + 1) * step), int(i * step) + 1)]) for i in range(width)]
    if not vals:
        return ""
    lo = min(vals) if lo is None else lo
    hi = max(vals) if hi is None else hi
    if hi - lo < 1e-9:
        return SPARKS[3] * len(vals)
    top = len(SPARKS) - 1
    return "".join(SPARKS[max(0, min(top, round((v - lo) / (hi - lo) * top)))] for v in vals)


def duration(seconds: float) -> str:
    seconds = int(max(0, seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h{m:02d}m"
    if m:
        return f"{m}m{s:02d}s"
    return f"{s}s"


def clock(when, now=None) -> str:
    """'14:08' today, 'Wed 23:50' on another day."""
    from datetime import datetime
    now = now or datetime.now()
    return f"{when:%H:%M}" if when.date() == now.date() else f"{when:%a %H:%M}"


def clock_span(start, end, now=None) -> str:
    """When something ran: '14:08–14:20', 'Wed 14:08–14:20', or 'Wed 23:50–Thu 00:12'."""
    if start.date() == end.date():
        return f"{clock(start, now)}–{end:%H:%M}"
    return f"{clock(start, now)}–{clock(end, now)}"


def time_limit(minutes: float, now=None) -> str:
    """'12 h, until 19:31' (or 'until Thu 07:31' when that is another day)."""
    from datetime import datetime, timedelta
    now = now or datetime.now()
    end = now + timedelta(minutes=minutes)
    span = f"{minutes / 60:g} h" if minutes >= 60 and minutes % 60 == 0 else duration(minutes * 60)
    when = f"{end:%H:%M}" if end.date() == now.date() else f"{end:%a %H:%M}"
    return f"{span}, until {when}"


def tokens(n) -> str:
    n = int(n or 0)
    if n >= 999_950:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1000:
        return f"{n / 1000:.1f}K"
    return str(n)


def ctx(n) -> str:
    """Context sizes the way people say them: 49152 → 48K."""
    n = int(n or 0)
    return f"{n // 1024}K" if n >= 1024 and n % 1024 == 0 else tokens(n)


def gib(n_bytes: float) -> str:
    return f"{n_bytes / 2**30:.1f} GB"


def size(n_bytes: float) -> str:
    """Human-readable size: 812 KB, 34 MB, 7.1 GB."""
    if n_bytes >= 2**30:
        return f"{n_bytes / 2**30:.1f} GB"
    if n_bytes >= 2**20:
        return f"{n_bytes / 2**20:.0f} MB"
    return f"{max(1, round(n_bytes / 2**10))} KB"


def shorten(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: max(1, limit - 1)] + "…"


def middle(text: str, limit: int, keep_start: int = 0) -> str:
    """Shorten by cutting out the middle: '2026-12-03-1014-pars…single-max'. The start (at
    least `keep_start` characters, e.g. a run's date and time) and the end stay readable."""
    text = str(text)
    if len(text) <= limit:
        return text
    if limit <= 1:
        return "…"[:limit]
    head = max(min(keep_start, limit - 1), limit // 2)
    tail = max(0, limit - 1 - head)
    return text[:head] + "…" + (text[-tail:] if tail else "")


def short_path(path, limit: int) -> str:
    """A path shown under $HOME as ~/…, with its middle cut out if it is longer than `limit`."""
    p = home_path(path)
    if len(p) <= limit:
        return p
    # keep the last folder whole if possible, and as much of the start as fits
    tail = p[p.rstrip("/").rfind("/", 0, len(p) - 1):] if "/" in p else ""
    if tail and len(tail) < limit - 4:
        return p[: limit - len(tail) - 1] + "…" + tail
    return middle(p, limit)


_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def clip(text: str, limit: int | None = None) -> str:
    """Cut a (possibly coloured) line to `limit` visible characters (default: the terminal
    width), ending in '…'. Escape codes are never cut in half."""
    limit = width() if limit is None else limit
    if visible_len(text) <= limit:
        return text
    out, seen, pos, coloured = [], 0, 0, False
    for m in itertools.chain(_ANSI.finditer(text), [None]):
        end = m.start() if m else len(text)
        chunk = text[pos:end]
        if seen + len(chunk) >= limit:
            out.append(chunk[: max(0, limit - 1 - seen)])
            seen = limit
            break
        out.append(chunk)
        seen += len(chunk)
        if m:
            out.append(m.group(0))
            coloured = True
            pos = m.end()
    return "".join(out) + "…" + ("\033[0m" if coloured and COLOR else "")


def fit_list(items: Sequence[str], limit: int, sep: str = ", ") -> str:
    """Join items while they fit in `limit` visible characters; the rest become '+N more'."""
    items = list(items)
    out = ""
    for i, item in enumerate(items):
        candidate = out + (sep if out else "") + item
        rest = len(items) - i - 1
        more = f"{sep}+{rest} more" if rest else ""
        if visible_len(candidate) + len(strip_ansi(more)) > limit:
            left = len(items) - i
            return (out + sep if out else "") + muted(f"+{left} more")
        out = candidate
    return out


def home_path(path) -> str:
    """Show paths under $HOME as ~/…"""
    p = str(path)
    home = os.path.expanduser("~")
    return "~" + p[len(home):] if p == home or p.startswith(home + os.sep) else p


# --------------------------------------------------------------------------
# Spinner / live status line

class Spinner:
    """A single live status line at the bottom of the output.

    Lines printed through this module while the spinner runs appear above it.
    On a non-TTY nothing animates; `done()`/`fail()` still print a final line.
    """

    FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
    _active: "Spinner | None" = None
    _lock = threading.Lock()

    def __init__(self, text: str, live: bool | None = None):
        self.text = text
        self.detail = ""
        self.start = time.monotonic()
        self.live = TTY if live is None else live
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- class helpers
    @classmethod
    def clear_active(cls) -> None:
        sp = cls._active
        if sp is not None and sp.live:
            with cls._lock:
                sys.stdout.write("\r\033[2K")
                sys.stdout.flush()

    # -- lifecycle
    def __enter__(self) -> "Spinner":
        self.begin()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._thread is not None or Spinner._active is self:
            if exc_type is None:
                self.done()
            else:
                self.stop()

    def begin(self) -> "Spinner":
        Spinner._active = self
        if self.live:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return self

    def update(self, text: str | None = None, detail: str | None = None) -> None:
        if text is not None:
            self.text = text
        if detail is not None:
            self.detail = detail

    @property
    def elapsed(self) -> float:
        return time.monotonic() - self.start

    def set_elapsed(self, seconds: float) -> None:
        """Show this much time as already elapsed (e.g. a session watch attaches to)."""
        self.start = time.monotonic() - max(0.0, seconds)

    def _line(self, frame: str) -> str:
        extra = f" {muted(DOT)} {muted(self.detail)}" if self.detail else ""
        line = f"  {leaf(frame)} {self.text}{extra} {faint(duration(self.elapsed))}"
        cols = shutil.get_terminal_size((100, 24)).columns
        if visible_len(line) >= cols:
            # Keep it on one line; drop colour rather than cut an escape code.
            line = shorten(strip_ansi(line), cols - 2)
        return line

    def _run(self) -> None:
        for frame in itertools.cycle(self.FRAMES):
            if self._stop.wait(0.1):
                break
            with Spinner._lock:
                sys.stdout.write("\r\033[2K" + self._line(frame))
                sys.stdout.flush()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1)
            self._thread = None
        if Spinner._active is self:
            Spinner.clear_active()
            Spinner._active = None

    def done(self, text: str | None = None, show_time: bool = True) -> None:
        self.stop()
        t = f" {faint(duration(self.elapsed))}" if show_time and self.elapsed >= 1 else ""
        _emit(f"  {leaf(OK)} {text or self.text}{t}")

    def failed(self, text: str | None = None) -> None:
        self.stop()
        _emit(f"  {error_text(FAIL)} {text or self.text}", sys.stderr)


def progress_bar(fraction: float, size: int = 24) -> str:
    fraction = max(0.0, min(1.0, fraction))
    full = int(fraction * size)
    return leaf("━" * full) + faint("━" * (size - full))


# --------------------------------------------------------------------------
# The bonsai

_TREE = [
    "         ▄▄█████▄▄",
    "     ▄▄▄█████████████▄",
    "      ▀▀▀█▀▀██▀▀███▀▀   ▄▄▄",
    "            ▀█▄ ▄  ▄▄███████▄",
    "  ▄▄████▄     ███▀  ▀▀▀▀▀▀",
    " ▀▀▀█████▀▄▄▄██▀",
    "             ██",
    "     ▄▄▄▄▄▄▄▄██▄▄▄▄▄▄▄",
    "      ▀▀███████████▀▀",
]
# Per row: (end column exclusive, colour role) segments.
_TREE_COLORS = [
    [(99, "leaf")],
    [(99, "leaf")],
    [(21, "moss"), (99, "leaf")],
    [(17, "trunk"), (99, "leaf")],
    [(10, "leaf"), (18, "trunk"), (99, "moss")],
    [(10, "moss"), (99, "trunk")],
    [(99, "trunk")],
    [(13, "pot"), (15, "trunk"), (99, "pot")],
    [(99, "pot")],
]
TREE_WIDTH = max(len(r) for r in _TREE)


def tree() -> list[str]:
    out = []
    for row, segs in zip(_TREE, _TREE_COLORS):
        line, start = "", 0
        for end, role in segs:
            piece = row[start:end]
            if piece:
                line += style(piece, role)
            start = end
        out.append(line + " " * (TREE_WIDTH - len(row)))
    return out


def logo_room() -> int:
    """Columns left for text beside the tree; longer lines are cut at the terminal's edge."""
    return max(20, width() - 2 - TREE_WIDTH - 4)


def logo(lines: Sequence[str] = ()) -> None:
    """The tree with up to nine lines of text beside it (vertically centred)."""
    art = tree()
    text = list(lines)
    top = max(0, (len(art) - len(text)) // 2)
    padded = [""] * top + text + [""] * len(art)
    room = logo_room()
    _emit("")
    for i, row in enumerate(art):
        _emit(f"  {row}    {clip(padded[i], room) if padded[i] else ''}".rstrip())
    blank = " " * TREE_WIDTH
    for extra in text[len(art) - top:] if len(text) > len(art) - top else []:   # more lines than tree
        _emit(f"  {blank}    {clip(extra, room)}".rstrip())
    _emit("")
