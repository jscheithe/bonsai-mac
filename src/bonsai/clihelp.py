"""`--help` for every command, in the style of `bonsai --help`, and what an incomplete
command shows instead of an error: its help, with the problems or runs it can be given."""
from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

from . import ui


ARGV: list[str] = []   # the command line being parsed, for `--evals DIR` in an incomplete eval command


def _evals_root() -> Path | None:
    from .evals import collection
    if "--evals" in ARGV[:-1]:
        return Path(ARGV[ARGV.index("--evals") + 1]).expanduser().resolve()
    try:
        return collection.find_root()
    except collection.EvalError:
        return None


def _problem_choices(parser) -> list[str]:
    from .evals import collection
    root = _evals_root()
    names = collection.problem_names(root) if root else []
    if not names:
        return []
    rows = []
    for name in names:
        try:
            rows.append((ui.accent(name), collection.load_problem(root, name)[1].get("description", "")))
        except collection.EvalError as exc:
            rows.append((ui.accent(name), ui.error_text(str(exc))))
    first = "parson-array-find" if "parson-array-find" in names else names[0]
    example = f"{parser.prog} {first}" + (" --dry-run" if parser.prog.endswith(" run") else "")
    return ["", f"  {ui.style('Problems', 'trunk')}", *_rows(rows, col=max(len(n) for n in names) + 2),
            "", f"    {ui.muted('for example:')} {ui.accent(example)}"]


def _run_choices(parser, newest: int = 6) -> list[str]:
    from .evals import collection
    root = _evals_root()
    runs = collection.run_dirs(root) if root else []
    if not runs:
        return []
    rows = []
    for r in runs[:newest]:
        try:
            info = collection.effective_info(r)
        except (OSError, ValueError):
            continue
        checks = info.get("checks") or []
        passed = sum(1 for c in checks if c.get("passed"))
        verdict = f"{passed}/{len(checks)} pass" if checks else "not checked"
        rows.append((ui.accent(r.name), f"{info.get('status', '?')} · {verdict}"))
    lines = ["", f"  {ui.style('Recent runs', 'trunk')}" + (f"  {ui.muted(f'newest {newest} of {len(runs)}')}"
                                                           if len(runs) > newest else ""),
             *_rows(rows, col=max(ui.visible_len(n) for n, _ in rows) + 2)]
    stamp = "-".join(runs[0].name.split("-")[:4])   # date and time: unique enough
    lines += ["", f"    {ui.muted('for example:')} {ui.accent(f'{parser.prog} {stamp}')}"
              f"  {ui.muted('(any unique part of a run id)')}"]
    if parser.prog.endswith(" report"):
        lines.append(f"    {ui.muted('or every run without a report:')} {ui.accent(f'{parser.prog} --all')}")
    if parser.prog.endswith(" analyze"):
        lines.append(f"    {ui.muted('or several:')} {ui.accent(f'{parser.prog} <part> <part> …')}  "
                     f"{ui.muted('or every finished run:')} {ui.accent(f'{parser.prog} --all')}")
    return lines


CHOICES = {"bonsai eval run": _problem_choices, "bonsai eval check": _problem_choices,
           "bonsai eval report": _run_choices, "bonsai eval analyze": _run_choices}


def incomplete_lines(parser) -> list[str]:
    """The command's help, with the things it can be given (problems, runs) right after its description."""
    lines = help_lines(parser)
    extra = CHOICES[parser.prog](parser) if parser.prog in CHOICES else []
    if extra:
        at = next(i for i, line in enumerate(lines) if ui.strip_ansi(line).strip() == "Usage") - 1
        lines[at:at] = extra
    return lines


HELP_COL = 31   # width of the name column, as in the top-level help
# Placeholders for option values where the option's own name would just repeat itself
PLACEHOLDERS = {"model_dir": "dir", "variant": "level", "task": "id", "next": "text", "done": "items",
                "remaining": "items", "command": "cmd", "result": "text", "read_ranges": "ranges",
                "sizes": "list", "repo": "url", "commit": "sha", "description": "text"}


def _metavar(a: argparse.Action) -> str:
    if a.choices and not isinstance(a, argparse._SubParsersAction):
        return "|".join(map(str, a.choices))
    if a.metavar:
        return str(a.metavar).lower()
    if a.type in (int, float):
        return "N"
    if a.option_strings and a.dest in PLACEHOLDERS:
        return PLACEHOLDERS[a.dest]
    return a.dest.replace("_", "-")


def _positional(a: argparse.Action) -> str:
    if isinstance(a, argparse._SubParsersAction):
        return "<command>"
    name = _metavar(a)
    return {"?": f"[{name}]", "*": f"[{name} …]", "+": f"{name} …"}.get(a.nargs, name)


def _visible(parser: argparse.ArgumentParser) -> list:
    return [a for a in parser._actions
            if a.help != argparse.SUPPRESS and not isinstance(a, argparse._HelpAction)]


def usage_line(parser: argparse.ArgumentParser) -> str:
    acts = _visible(parser)
    parts = [parser.prog] + (["[options]"] if any(a.option_strings for a in acts) else [])
    return " ".join(parts + [_positional(a) for a in acts if not a.option_strings])


def _rows(rows: list, indent: int = 4, col: int = HELP_COL) -> list[str]:
    """Name/description rows like the top-level help, descriptions wrapped to the terminal."""
    width, col = col, indent + col
    room = max(30, ui.width() - col)
    out = []
    for name, desc in rows:
        wrapped = textwrap.wrap(desc, room) or [""]
        pad = width - ui.visible_len(name)
        if pad < 2:                       # a long name gets the description on the next line
            out.append(" " * indent + name)
            out += [" " * col + w for w in wrapped]
            continue
        out.append(" " * indent + name + " " * pad + wrapped[0])
        out += [" " * col + w for w in wrapped[1:]]
    return out


def _epilog(text: str) -> list[str]:
    """`examples:` followed by commands with `# comments`, or a plain note."""
    lines = text.strip("\n").splitlines()
    head = lines[0].strip()
    if head.endswith(":") and len(lines) > 1:
        out = ["", f"  {ui.style(head[:-1].capitalize(), 'trunk')}"]
        body = [l.strip() for l in lines[1:] if l.strip()]
        cmds = [l.split("#", 1)[0].rstrip() for l in body]
        # align the comments, but not behind an outlier: long commands without one don't count
        pad = max([len(c) for c, l in zip(cmds, body) if "#" in l and len(c) <= 44] or [0])
        for cmd, line in zip(cmds, body):
            note = line[len(cmd):].strip()
            out.append(f"    {ui.accent(cmd.ljust(pad) if note else cmd)}" + (f"  {ui.muted(note)}" if note else ""))
        return out
    return [""] + [f"  {ui.muted(w)}" for w in textwrap.wrap(" ".join(lines), ui.width() - 4)]


def help_lines(parser: argparse.ArgumentParser) -> list[str]:
    acts = _visible(parser)
    out = ["", f"  {ui.style(parser.prog, 'leaf', 'bold')}"]
    if parser.description:
        desc = parser.description[:1].upper() + parser.description[1:]
        out += [f"    {w}" for w in textwrap.wrap(desc, ui.width() - 6)]
    out += ["", f"  {ui.style('Usage', 'trunk')}", f"    {ui.accent(usage_line(parser))}"]
    for a in acts:
        if isinstance(a, argparse._SubParsersAction):
            out += ["", f"  {ui.style('Commands', 'trunk')}"]
            out += _rows([(ui.accent(c.dest), c.help or "") for c in a._choices_actions])
    args = [a for a in acts if not a.option_strings and not isinstance(a, argparse._SubParsersAction)]
    if args:
        out += ["", f"  {ui.style('Arguments', 'trunk')}"]
        out += _rows([(ui.accent(_positional(a)), a.help or "") for a in args])
    opts = [a for a in acts if a.option_strings]
    if opts:
        out += ["", f"  {ui.style('Options', 'trunk')}"]
        out += _rows([(ui.accent(", ".join(a.option_strings))
                       + (" " + ui.muted(_metavar(a)) if a.nargs != 0 else ""), a.help or "") for a in opts])
    if parser.epilog:
        out += _epilog(parser.epilog)
    tail = "  " + ui.muted("Details:") + " " + ui.accent(f"{parser.prog} <command> --help") \
        if any(isinstance(a, argparse._SubParsersAction) for a in acts) else ""
    out += ["", tail] if tail else []
    return out + [""]
