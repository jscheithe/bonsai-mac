"""`bonsai eval suite`: a list of eval runs to work through, unattended and resumable.

    evals/suites/<name>.txt     one run per line, written like the arguments of
                                `bonsai eval run`, e.g.  parson-json-pointer -p fast

A suite run skips entries that already have a finished run from this suite, so
it can be stopped (Ctrl-C) and started again; it continues with the next entry.
Listing a line twice asks for two runs of it.
"""
from __future__ import annotations

import argparse
import json
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from . import evals, ui
from .config import Settings
from .task import keep_awake

DONE = ("complete", "timeout", "stopped")


class _LineParser(argparse.ArgumentParser):
    def error(self, message):
        raise evals.EvalError(message)


def _parser() -> argparse.ArgumentParser:
    p = _LineParser(prog="suite line", add_help=False)
    p.add_argument("task")
    p.add_argument("--mode", choices=("multi", "single"), default="multi")
    p.add_argument("-p", "--profile", default="")
    p.add_argument("-m", "--model", default="")
    p.add_argument("--variant", default="high")
    p.add_argument("--max-minutes", type=float, default=0)
    return p


@dataclass
class Entry:
    line: int
    text: str = ""
    task: str = ""
    mode: str = "multi"
    profile: str = ""
    model: str = ""
    variant: str = "high"
    max_minutes: float = 0
    problem: str = ""
    runs: list = field(default_factory=list)   # finished runs that count for this entry
    attempts: list = field(default_factory=list)

    @property
    def key(self) -> str:
        """Canonical form; how runs are matched to entries."""
        parts = [self.task, "--mode", self.mode]
        if self.model:
            parts += ["-m", self.model]
        else:
            parts += ["-p", self.profile or "(default)"]
        if self.variant != "high":
            parts += ["--variant", self.variant]
        if self.max_minutes:
            parts += ["--max-minutes", f"{self.max_minutes:g}"]
        return " ".join(parts)

    @property
    def who(self) -> str:
        return self.model or self.profile or "default"


def suites_dir(root: Path) -> Path:
    return root / "suites"


def names(root: Path) -> list[str]:
    d = suites_dir(root)
    return sorted(p.stem for p in d.glob("*.txt")) if d.is_dir() else []


def load(root: Path, name: str, settings: Settings) -> list[Entry]:
    path = suites_dir(root) / f"{name}.txt"
    if not path.exists():
        have = ", ".join(names(root)) or "none"
        raise evals.EvalError(f"no suite `{name}` in {ui.home_path(suites_dir(root))} (have: {have})")
    entries: list[Entry] = []
    parser = _parser()
    for n, raw in enumerate(path.read_text().splitlines(), 1):
        text = raw.split("#", 1)[0].strip()
        if not text:
            continue
        e = Entry(line=n, text=text)
        try:
            a = parser.parse_args(shlex.split(text))
            e.task, e.mode, e.profile, e.model = a.task, a.mode, a.profile, a.model
            e.variant, e.max_minutes = a.variant, a.max_minutes
            if e.profile and e.model:
                e.problem = "use either -p or -m"
            evals.load_task(root, e.task)
            if e.profile and e.profile not in settings.profiles:
                e.problem = (f"unknown profile `{e.profile}` (add it under \"profiles\" in "
                             f"{ui.home_path(Settings.path())})")
        except (evals.EvalError, ValueError) as exc:
            e.problem = str(exc)
        entries.append(e)
    _match_runs(root, name, entries)
    return entries


def _match_runs(root: Path, name: str, entries: list[Entry]) -> None:
    runs_dir = root / "runs"
    infos = []
    if runs_dir.is_dir():
        for r in sorted(runs_dir.iterdir()):
            try:
                info = json.loads((r / "run.json").read_text())
            except (OSError, ValueError):
                continue
            if info.get("suite") == name:
                infos.append((r.name, info))
    for e in entries:   # duplicates: the first entry takes the first finished run, and so on
        for rid, info in infos:
            if info.get("suite_entry") != e.key or any(rid == x for x, _ in e.runs):
                continue
            taken = any(rid == x for other in entries for x, _ in other.runs)
            if taken:
                continue
            if info.get("status") in DONE:
                e.runs.append((rid, info))
                break
            e.attempts.append((rid, info))


def _checks(info: dict) -> str:
    checks = info.get("checks") or []
    if not checks:
        return ui.muted("not checked")
    passed = sum(1 for c in checks if c.get("passed"))
    text = f"{passed}/{len(checks)} pass"
    return ui.leaf(text) if passed == len(checks) else ui.error_text(text)


def show(name: str, entries: list[Entry]) -> None:
    done = sum(1 for e in entries if e.runs)
    ui.heading(f"suite {name}  {ui.muted(f'{done}/{len(entries)} done')}")
    rows = []
    for i, e in enumerate(entries, 1):
        if e.problem:
            state, detail = ui.error_text("invalid"), e.problem
        elif e.runs:
            rid, info = e.runs[0]
            secs = (info.get("metrics") or {}).get("seconds") or info.get("seconds")
            state = ui.leaf(info.get("status", "done"))
            detail = f"{_checks(info)}  {ui.duration(secs) if secs else ''}  {ui.muted(rid)}"
        else:
            tried = len(e.attempts)
            state = ui.muted("pending")
            detail = ui.muted(f"{tried} unfinished attempt" + ("s" if tried != 1 else "")) if tried else ""
        if e.problem and not e.task:
            rows.append([str(i), e.text, "", "", state, detail])
        else:
            rows.append([str(i), e.task, e.mode, e.who, state, detail])
    ui.table(["#", "task", "mode", "model", "state", ""], rows, align="rlllll", indent=4)
    ui.say("")


def list_all(root: Path, settings: Settings) -> int:
    found = names(root)
    ui.heading("Suites")
    if not found:
        ui.hint(f"none yet: put run lines in {ui.home_path(suites_dir(root))}/<name>.txt")
        return 0
    rows = []
    for name in found:
        try:
            entries = load(root, name, settings)
        except evals.EvalError as exc:
            rows.append([name, ui.error_text(str(exc)), ""])
            continue
        done = sum(1 for e in entries if e.runs)
        first = _first_comment(suites_dir(root) / f"{name}.txt")
        rows.append([name, f"{done}/{len(entries)} done", ui.muted(first)])
    ui.table(["suite", "progress", ""], rows, align="lll", indent=4)
    ui.hint("details: bonsai eval suite <name> --list     start or continue: bonsai eval suite <name>")
    ui.say("")
    return 0


def _first_comment(path: Path) -> str:
    for line in path.read_text().splitlines():
        if line.startswith("#"):
            return ui.shorten(line.lstrip("# ").strip(), 60)
    return ""


def run(root: Path, name: str, settings: Settings, list_only: bool = False) -> int:
    entries = load(root, name, settings)
    show(name, entries)
    todo = [e for e in entries if not e.runs and not e.problem]
    if list_only:
        if todo:
            ui.hint(f"start or continue: bonsai eval suite {name}")
        return 0
    if not todo:
        ui.ok("nothing left to run" + (" (fix the invalid lines first)" if any(e.problem for e in entries) else ""))
        return 0
    ui.hint(f"{len(todo)} run{'s' if len(todo) != 1 else ''} to go, one after another; "
            "Ctrl-C stops, and the same command continues with the next one")
    caffeinate = keep_awake()
    failed = 0
    try:
        for i, e in enumerate(todo, 1):
            ui.say("")
            ui.say(ui.rule(f"{ui.style(f'suite {name}', 'leaf', 'bold')}  {i}/{len(todo)}  {e.key}"))
            try:
                rc = evals.run(root, e.task, settings, mode=e.mode, profile_name=e.profile, variant=e.variant,
                               model=e.model, max_minutes=e.max_minutes, suite=name, suite_entry=e.key)
            except evals.EvalError as exc:
                ui.fail(str(exc))
                rc = 1
            except SystemExit as exc:      # e.g. an unknown --model: skip that entry
                rc = exc.code if isinstance(exc.code, int) else 1
            if rc == 130:
                ui.warn(f"suite {name} stopped; run `bonsai eval suite {name}` to continue")
                return 130
            if rc != 0:
                failed += 1
    except KeyboardInterrupt:
        ui.warn(f"suite {name} stopped; run `bonsai eval suite {name}` to continue")
        return 130
    finally:
        if caffeinate:
            caffeinate.terminate()
    ui.say("")
    show(name, load(root, name, settings))
    return 1 if failed else 0
