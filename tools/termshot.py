#!/usr/bin/env python3
"""Render colored terminal output as an SVG "screenshot" (stdlib only).

    tools/termshot.py OUT.svg -- bonsai profiles           # run a command and capture it
    bonsai profiles | tools/termshot.py OUT.svg -          # or read stdin (set FORCE_COLOR=1)
    tools/termshot.py OUT.svg --animate --type "bonsai profiles" -- bonsai profiles

--animate types the command (if --type is given), then shows the output line by
line, holds the finished picture (--hold, 12 s: time to read it), and loops. GitHub plays these SVG animations in a README.

Block characters (▀ ▄ █, and ▁ … ▇ in sparklines) are drawn as rectangles, so the
bonsai logo tiles without gaps and trends look the same whatever the viewer's font.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import unicodedata
from html import escape

FONT = "ui-monospace, 'SF Mono', Menlo, Monaco, 'Cascadia Mono', 'DejaVu Sans Mono', monospace"
SIZE = 13            # font size, px
CW = SIZE * 0.6      # cell width
LH = 17              # line height (cell height)
PAD = 16
BAR = 30             # title bar
BG, FG, BAR_BG = "#1e1f22", "#d4d4d4", "#2b2d31"
BLOCKS = {"█": (0.0, 1.0), "▀": (0.0, 0.5), "▄": (0.5, 1.0)}
# Sparklines (▁ … █ in a row): eighths of a cell, with room above and below so rows stay apart
SPARK = {ch: (0.95 - (i + 1) / 8 * 0.85, 0.95) for i, ch in enumerate("▁▂▃▄▅▆▇█")}
SGR = re.compile(r"\x1b\[([0-9;]*)m")
OTHER_ESC = re.compile(r"\x1b\[[0-9;?]*[A-Za-ln-z]|\x1b\][^\x07]*\x07")


def xterm(n: int) -> str:
    base = ["#000000", "#cd3131", "#0dbc79", "#e5e510", "#2472c8", "#bc3fbc", "#11a8cd", "#e5e5e5",
            "#666666", "#f14c4c", "#23d18b", "#f5f543", "#3b8eea", "#d670d6", "#29b8db", "#ffffff"]
    if n < 16:
        return base[n]
    if n < 232:
        n -= 16
        lv = [0, 95, 135, 175, 215, 255]
        return "#%02x%02x%02x" % (lv[n // 36], lv[n // 6 % 6], lv[n % 6])
    g = 8 + 10 * (n - 232)
    return "#%02x%02x%02x" % (g, g, g)


def char_width(ch: str) -> int:
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def parse_line(line: str) -> list[tuple[str, str | None, bool]]:
    """Split one line into (text, colour, bold) runs."""
    line = OTHER_ESC.sub("", line).replace("\t", "    ")
    if "\r" in line:
        line = line.split("\r")[-1]
    runs, fg, bold, pos = [], None, False, 0
    for m in SGR.finditer(line + "\x1b[0m"):
        if m.start() > pos:
            runs.append((line[pos:m.start()], fg, bold))
        pos = m.end()
        codes = [int(c) if c else 0 for c in m.group(1).split(";")]
        i = 0
        while i < len(codes):
            c = codes[i]
            if c == 0:
                fg, bold = None, False
            elif c == 1:
                bold = True
            elif c == 22:
                bold = False
            elif c == 39:
                fg = None
            elif c == 38 and i + 2 < len(codes) and codes[i + 1] == 5:
                fg = xterm(codes[i + 2])
                i += 2
            elif 30 <= c <= 37:
                fg = xterm(c - 30)
            elif 90 <= c <= 97:
                fg = xterm(c - 90 + 8)
            i += 1
    return [r for r in runs if r[0]]


def line_svg(runs, y: float) -> tuple[str, int]:
    """SVG for one line at row top `y`; returns (markup, columns used)."""
    out, col = [], 0
    for text, fg, bold in runs:
        color = fg or FG
        buf, start = [], col
        spark = any(c in SPARK and c not in BLOCKS for c in text)   # a sparkline, not the logo
        for ch in text:
            if ch in BLOCKS or (spark and ch in SPARK):
                top, bottom = SPARK[ch] if spark else BLOCKS[ch]
                out.append(f'<rect x="{PAD + col * CW:.1f}" y="{y + top * LH:.1f}" width="{CW + 0.6:.1f}" '
                           f'height="{(bottom - top) * LH + 0.6:.1f}" fill="{color}" shape-rendering="crispEdges"/>')
                buf.append(" ")
                col += 1
            else:
                buf.append(ch)
                col += char_width(ch)
        s = "".join(buf)
        if s.strip():
            weight = ' font-weight="bold"' if bold else ""
            out.append(f'<text x="{PAD + start * CW:.1f}" y="{y + LH * 0.76:.1f}" fill="{color}"{weight}>'
                       f'{escape(s, quote=False)}</text>')
    return "".join(out), col


def frame(width_px: float, height_px: float, title: str, body: str, style: str = "") -> str:
    dots = "".join(f'<circle cx="{18 + i * 18}" cy="{BAR / 2}" r="5.5" fill="{c}"/>'
                   for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")))
    head = (f'<text x="{width_px / 2:.0f}" y="{BAR / 2 + 4}" fill="#8b8d91" text-anchor="middle" '
            f'font-size="12">{escape(title)}</text>' if title else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width_px:.0f}" height="{height_px:.0f}" '
            f'viewBox="0 0 {width_px:.0f} {height_px:.0f}" font-family="{FONT}" font-size="{SIZE}" '
            f'xml:space="preserve"><style>text{{white-space:pre}}</style>'
            f'{style}<rect width="100%" height="100%" rx="9" fill="{BG}"/>'
            f'<path d="M0 9 a9 9 0 0 1 9 -9 h{width_px - 18:.0f} a9 9 0 0 1 9 9 v{BAR - 9} h-{width_px:.0f} z" '
            f'fill="{BAR_BG}"/>{dots}{head}{body}</svg>\n')


def static_svg(lines: list[str], title: str, cols: int) -> str:
    while lines and not lines[-1].strip():
        lines.pop()
    parts, used = [], 0
    for i, line in enumerate(lines):
        markup, c = line_svg(parse_line(line), BAR + PAD / 2 + i * LH)
        parts.append(markup)
        used = max(used, c)
    w = PAD * 2 + max(cols, used) * CW
    h = BAR + PAD + len(lines) * LH
    return frame(w, h, title, "".join(parts))


HOLD = 12.0   # seconds the finished picture stays before the loop starts again


def animated_svg(lines: list[str], title: str, cols: int, typed: str = "", delay: float = 0.12,
                 hold: float = HOLD) -> str:
    while lines and not lines[-1].strip():
        lines.pop()
    top = BAR + PAD / 2
    rows = ([f"\x1b[38;5;110m$\x1b[0m {typed}", ""] if typed else []) + lines
    type_time = 0.07 * len(typed) if typed else 0.0
    start = type_time + (0.6 if typed else 0.3)
    total = start + delay * len(lines) + hold

    def pct(t: float) -> str:
        return f"{100 * t / total:.3f}%"

    anim = f"animation-duration:{total:.2f}s;animation-iteration-count:infinite"
    css = [f".l{{opacity:0;{anim};animation-timing-function:step-end;animation-fill-mode:both}}"]
    parts, used = [], 0
    for i, line in enumerate(rows):
        markup, c = line_svg(parse_line(line), top + i * LH)
        used = max(used, c)
        k = i - (len(rows) - len(lines))          # index among the output lines
        if k < 0:
            parts.append(markup)
            continue
        css.append(f"@keyframes a{i}{{0%{{opacity:0}}{pct(start + k * delay)}{{opacity:1}}100%{{opacity:1}}}}")
        parts.append(f'<g class="l" style="animation-name:a{i}">{markup}</g>')
    w = PAD * 2 + max(cols, used) * CW
    if typed:   # a cover over the command that slides away one character at a time
        x0 = PAD + 2 * CW
        span = len(typed) * CW
        css.append(f"#cover{{{anim};animation-name:typing;animation-timing-function:steps({len(typed)},end)}}"
                   f"@keyframes typing{{0%{{transform:translateX(0)}}{pct(type_time)}{{transform:translateX({span:.1f}px)}}"
                   f"100%{{transform:translateX({span:.1f}px)}}}}")
        parts.append(f'<rect id="cover" x="{x0:.1f}" y="{top:.1f}" width="{w - x0:.1f}" height="{LH}" fill="{BG}"/>')
    h = BAR + PAD + len(rows) * LH
    return frame(w, h, title, "".join(parts), f"<style>{''.join(css)}</style>")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", help="SVG file to write")
    ap.add_argument("source", nargs="?", default="", help="'-' for stdin; otherwise give a command after --")
    ap.add_argument("--title", default="", help="window title (default: the command)")
    ap.add_argument("--cols", type=int, default=100, help="terminal width (default 100)")
    ap.add_argument("--animate", action="store_true", help="show the output line by line, in a loop")
    ap.add_argument("--type", default="", help="with --animate: type this command first")
    ap.add_argument("--delay", type=float, default=0.12, help="with --animate: seconds per line (default 0.12)")
    ap.add_argument("--hold", type=float, default=HOLD,
                    help=f"with --animate: seconds the finished output stays (default {HOLD:g})")
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[argv.index("--") + 1:] if "--" in argv else []
    a = ap.parse_args(argv[:argv.index("--")] if "--" in argv else argv)
    if cmd:
        env = dict(os.environ, FORCE_COLOR="1", COLUMNS=str(a.cols))
        env.pop("NO_COLOR", None)
        res = subprocess.run(cmd, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
        text = res.stdout + res.stderr
        title = a.title or "$ " + " ".join(cmd)
    elif a.source == "-":
        text, title = sys.stdin.read(), a.title
    else:
        ap.error("give '-' (stdin) or a command after --")
    if a.animate:
        svg = animated_svg(text.splitlines(), title, a.cols, a.type, a.delay, a.hold)
    else:
        svg = static_svg(text.splitlines(), title, a.cols)
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
