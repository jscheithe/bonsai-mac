"""Suites: a list of eval runs to work through, unattended and resumable.

    evals/suites/<name>.txt          one run per line, written like the arguments of
                                     `bonsai eval run`, e.g.  parson-json-pointer -p fast
    evals/suites/legacy/<name>.txt   a retired suite, kept because runs and passes name it
    evals/passes/<name>/<id>.json    one pass through it: when, its status, how many lines

`bonsai eval run <suite>` works through a pass, `bonsai eval list <suite>` shows
its lines and passes, `bonsai eval report <suite>` writes a pass's report.

A line `profile <name> {json}` defines a profile for this suite's runs, with the
same keys as "profiles" in config.json, so a suite that compares a custom window
needs no setup. A line `price <model> {"input": 0.3, "output": 1.2, "cache_read": 0.01}`
gives a cloud model's price in US dollars per million tokens; with it, the suite
estimates what its runs will cost from earlier runs of the same problem and mode. The comment lines at the top describe the suite; they are shown
before it starts.

A line `bench -p <profile> --sizes 4000,32000` measures that profile the way
`bonsai bench` does: one cold prompt per size, prefill and decode speed, wired
memory, swap and the model server's footprint. Its result goes to
benches/<suite>/<date>-<profile>.json beside runs/. Minutes per profile instead
of hours per run, and no agent in the loop: the numbers to choose a window and a
KV cache type from.

Every invocation works through one *pass*: a collection of eval runs with its
own id, so the same suite can be repeated and its passes compared (eval runs
name theirs as `suite_run` in run.json). A pass skips entries that already have
a finished run in it, so it can be stopped (Ctrl-C) and started again; it
continues with the next entry. Running the command after the last pass finished
starts a new pass (`--new` starts one early, `--pass` selects one). Listing a
line twice asks for two runs of it. A failed eval run ends its entry for that
pass: `bonsai eval run <suite>` after the pass finished starts a new pass, which
tries it again.

Runs and passes record their suite's name, so a suite that has runs is never renamed
or deleted: it moves to suites/legacy/, where `bonsai eval list` and `report`
still find it and an unfinished pass can be finished, but no new pass starts.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shlex
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from .. import __version__, bench, kilo, runners, server, ui
from .. import config as cfg
from .. import harness as harnesses
from ..config import Settings
from ..proc import keep_awake
from . import run as eval_run
from .collection import EvalError, effective_info, is_live, load_problem, read_info, short_ref
from .report import token_volume

DONE = ("complete", "timeout", "stopped")   # a run that took the entry
FAILED = ("failed",)                        # a terminal failure: attempted, not done
LEGACY = "legacy"                           # runs from before passes had ids
QUICK_FAIL_SECONDS = 120   # a run failing this fast points at the setup, not the problem


class _LineParser(argparse.ArgumentParser):
    def error(self, message):
        raise EvalError(message)


BENCH_SIZES = "4000,16000,32000"
BENCH_MAX_TOKENS = 128


def _bench_parser() -> argparse.ArgumentParser:
    p = _LineParser(prog="suite bench line", add_help=False)
    p.add_argument("-p", "--profile", required=True)
    p.add_argument("--sizes", default=BENCH_SIZES)
    p.add_argument("--max-tokens", type=int, default=BENCH_MAX_TOKENS)
    return p


def line_harness(harness: str, settings: Settings, local: bool = True) -> str:
    """The harness a new pass gives lines without --harness: --harness, config.json, else
    the installed one, Pi first (Kilo for a cloud model); Kilo where none is installed, so
    a suite can still be listed. A pass records it (Pass.harness), and lines of an existing
    pass keep it: see pass_harness."""
    try:
        return harnesses.choose(harness, settings, local=local).name
    except harnesses.HarnessError:
        return "kilo"


def pass_harness(p: "Pass | None", harness: str, settings: Settings) -> str:
    """The harness of lines without --harness in pass `p`: the one it recorded when it
    started; Kilo for passes from before Pi (their runs were Kilo's); for a pass not yet
    started, line_harness. An entry only counts runs of its own harness, so this keeps old
    passes matching their runs whatever the default is today."""
    if p is None or p.new:
        return line_harness(harness, settings)
    return p.harness if p.id != LEGACY and p.harness else "kilo"


def _parser(default_harness: str = "") -> argparse.ArgumentParser:
    p = _LineParser(prog="suite line", add_help=False)
    p.add_argument("problem")
    p.add_argument("--mode", choices=("multi", "single"), default="multi")
    p.add_argument("-p", "--profile", default="")
    p.add_argument("-m", "--model", default="")
    p.add_argument("--effort", dest="variant", default="high")
    p.add_argument("--max-minutes", type=float, default=0)
    p.add_argument("--harness", choices=harnesses.NAMES, default=None)
    p.add_argument("--no-compact", action="store_true")
    return p


@dataclass
class Entry:
    line: int
    text: str = ""
    problem: str = ""
    mode: str = "multi"
    profile: str = ""
    model: str = ""
    variant: str = "high"
    max_minutes: float = 0
    harness: str = "kilo"
    no_compact: bool = False                   # single mode: stop at a full context
    error: str = ""                            # why this line can't run
    kind: str = "run"                          # "run" (an eval run) or "bench"
    sizes: str = ""                            # bench: prompt sizes in tokens
    max_tokens: int = 0                        # bench: tokens generated per prompt
    runs: list = field(default_factory=list)   # finished runs that count for this entry
    failed: list = field(default_factory=list) # terminal failures in this pass
    attempts: list = field(default_factory=list)   # interrupted or still-running attempts
    live: bool = False                          # an attempt is going on right now

    @property
    def key(self) -> str:
        """Canonical form; how runs are matched to entries."""
        if self.kind == "bench":
            return f"bench -p {self.profile} --sizes {self.sizes} --max-tokens {self.max_tokens}"
        parts = [self.problem, "--mode", self.mode]
        if self.model:
            parts += ["-m", self.model]
        else:
            parts += ["-p", self.profile or "(default)"]
        if self.variant != "high":          # spelled as run.json files record it
            parts += ["--variant", self.variant]
        if self.max_minutes:
            parts += ["--max-minutes", f"{self.max_minutes:g}"]
        if self.no_compact:
            parts += ["--no-compact"]
        if self.harness != "kilo":
            parts += ["--harness", self.harness]
        return " ".join(parts)

    @property
    def who(self) -> str:
        who = self.model or self.profile or "default"
        return f"{who} · {self.harness}" if self.kind != "bench" else who

    @property
    def size_list(self) -> list[int]:
        return [int(x) for x in self.sizes.split(",") if x.strip()]


FIRST = "16g-defaults"     # the one to start with: one night, bonsai's defaults, to share
RETIRED_DIR = "legacy"


def suites_dir(root: Path) -> Path:
    return root / "suites"


def names(root: Path) -> list[str]:
    """The suites to run, the first choice first."""
    d = suites_dir(root)
    found = sorted(p.stem for p in d.glob("*.txt")) if d.is_dir() else []
    return sorted(found, key=lambda n: n != FIRST)


def retired_names(root: Path) -> list[str]:
    """Suites moved to suites/legacy/: their runs and passes keep a definition."""
    d = suites_dir(root) / RETIRED_DIR
    active = set(names(root))
    return sorted(p.stem for p in d.glob("*.txt") if p.stem not in active) if d.is_dir() else []


def is_retired(root: Path, name: str) -> bool:
    return name in retired_names(root)


def exists(root: Path, name: str) -> bool:
    return name in names(root) or is_retired(root, name)


def suite_file(root: Path, name: str) -> Path:
    """suites/<name>.txt, or suites/legacy/<name>.txt for a retired suite."""
    path = suites_dir(root) / f"{name}.txt"
    retired = suites_dir(root) / RETIRED_DIR / f"{name}.txt"
    return retired if not path.exists() and retired.exists() else path


@dataclass
class Pass:
    """One pass through a suite: a collection of eval runs, kept so passes can be compared."""
    id: str
    suite: str
    started: str = ""
    finished: str = ""
    status: str = "running"        # running, stopped (more to do), complete
    harness: str = ""
    entries: int = 0
    model: str = ""                # the model (FAMILIES) its `-p fast` lines ran on; "" if none do
    path: Path | None = None       # its .json, once written
    new: bool = False              # made by new_pass, not started yet


def passes_dir(root: Path, name: str) -> Path:
    return root / "passes" / name


def pass_path(root: Path, name: str, run_id: str) -> Path:
    return passes_dir(root, name) / f"{run_id}.json"


def _pass_ids(root: Path, name: str) -> dict[str, str]:
    """The pass ids that the runs and benchmarks name, with their earliest start. A
    collection cloned from someone else may have the runs but not the pass files."""
    found: dict[str, str] = {}

    def note(info) -> None:
        if not isinstance(info, dict) or info.get("suite") != name:
            return
        rid = info.get("suite_run") or LEGACY
        started = info.get("started") or ""
        if rid not in found or (started and started < found[rid]):
            found[rid] = started
    runs_dir = root / "runs"
    for r in runs_dir.iterdir() if runs_dir.is_dir() else []:
        try:
            note(read_info(r))
        except (OSError, ValueError):
            continue
    bdir = benches_dir(root, name)
    for p in bdir.glob("*.json") if bdir.is_dir() else []:
        try:
            note(json.loads(p.read_text()))
        except (OSError, ValueError):
            continue
    return found


def read_passes(root: Path, name: str) -> list[Pass]:
    """A suite's passes, newest first (the legacy pass, if any, is the oldest)."""
    d = passes_dir(root, name)
    found = []
    known = set()
    for p in d.glob("*.json") if d.is_dir() else []:
        try:
            raw = json.loads(p.read_text())
            entries = int(raw.get("entries") or 0)
        except (OSError, ValueError, TypeError, AttributeError):
            continue
        run = Pass(
            id=raw.get("id") or p.stem, suite=raw.get("suite") or name,
            started=raw.get("started") or "", finished=raw.get("finished") or "",
            status=raw.get("status") or "running", harness=raw.get("harness") or "",
            entries=entries, model=raw.get("model") or "", path=p)
        found.append(run)
        known.add(run.id)
    for rid, started in _pass_ids(root, name).items():
        if rid == LEGACY or rid in known:
            continue
        # No record: a collection from elsewhere. Assume it is complete so it is not
        # resumed silently; `--pass` still selects it.
        found.append(Pass(rid, name, started=started, status="complete"))
    found.sort(key=lambda r: "" if r.id == LEGACY else r.id, reverse=True)
    return found


def write_pass(root: Path, run: Pass) -> None:
    path = pass_path(root, run.suite, run.id)
    path.parent.mkdir(parents=True, exist_ok=True)
    run.path = path
    path.write_text(json.dumps({
        "id": run.id, "suite": run.suite, "started": run.started, "finished": run.finished,
        "status": run.status, "harness": run.harness, "entries": run.entries,
        **({"model": run.model} if run.model else {}),
    }, indent=2) + "\n")


def _legacy_runs(root: Path, name: str) -> bool:
    """Are there runs from before passes had ids?"""
    return LEGACY in _pass_ids(root, name)


def resolve_pass(root: Path, name: str, ref: str = "", fresh: bool = False,
                 model: str = "") -> tuple[Pass, bool]:
    """The pass to work on, and whether it is new. No ref and no unfinished pass: a new one.
    A suite with runs from before passes had ids keeps them as the `legacy` pass first, so an
    upgrade does not rerun everything. `model`: a suite whose lines follow the chosen model
    keeps a pass for each, so `-p fast` never mixes two models in one pass (passes from
    before there were models ran on Bonsai)."""
    runs = read_passes(root, name)
    if model and not ref:
        runs = [r for r in runs if (r.model or cfg.DEFAULT_FAMILY) == model]
    if ref:
        if ref == LEGACY:
            return Pass(LEGACY, name), False
        matches = [r for r in runs if r.id == ref] or [r for r in runs if ref in r.id]
        if not matches:
            raise EvalError(f"suite {name} has no pass `{ref}`; see `bonsai eval list {name}`")
        if len(matches) > 1:
            raise EvalError(f"`{ref}` names {len(matches)} passes: {', '.join(r.id for r in matches[:5])}")
        return matches[0], False
    if fresh:
        return new_pass(root, name, model), True
    if runs:
        latest = runs[0]
        return (latest, False) if latest.status != "complete" else (new_pass(root, name, model), True)
    if _legacy_runs(root, name) and model in ("", cfg.DEFAULT_FAMILY):
        return Pass(LEGACY, name), False
    return new_pass(root, name, model), True


def new_pass(root: Path, name: str, model: str = "") -> Pass:
    """A pass id: when it started, on which machine, and the model its lines follow, if any
    (`2026-12-17-0256-m1pro-16g-bonsai`; before 0.7 a Bonsai pass had none)."""
    stem = f"{datetime.now():%Y-%m-%d-%H%M}-{cfg.machine_tag()}"
    stem += f"-{model}" if model else ""
    run_id, n = stem, 2
    while pass_path(root, name, run_id).exists():
        run_id, n = f"{stem}-{n}", n + 1
    return Pass(run_id, name, started=datetime.now().isoformat(timespec="seconds"), model=model, new=True)


def live_pass(root: Path, name: str) -> str:
    """The pass that has an eval run going on right now ("" if none)."""
    live = runners.live_projects()
    runs_dir = root / "runs"
    for r in runs_dir.iterdir() if runs_dir.is_dir() else []:
        try:
            info = read_info(r)
        except (OSError, ValueError):
            continue
        if info.get("status") != "running" or effective_info(r, info, live).get("status") != "running":
            continue
        if info.get("suite") == name:
            return info.get("suite_run") or LEGACY
    return ""


def pass_status(root: Path, p: Pass) -> str:
    """A pass's recorded status, but `stopped` for one marked running with no run going on
    (its process was killed)."""
    if p.status == "running" and live_pass(root, p.suite) != p.id:
        return "stopped"
    return p.status


@dataclass
class Suite:
    name: str
    entries: list
    settings: Settings            # the caller's settings plus this suite's profiles
    about: list                   # the comment lines at the top
    profiles: dict = field(default_factory=dict)   # defined in the suite file
    errors: list = field(default_factory=list)     # bad `profile` and `price` lines
    prices: dict = field(default_factory=dict)     # model -> Price, from `price` lines
    root: Path | None = None                         # the eval collection it belongs to
    run: Pass | None = None                       # the pass these entries are matched in
    line_harness: str = "kilo"                    # for lines without --harness (pass_harness)
    retired: bool = False                         # in suites/legacy/: no new passes

    @property
    def todo(self) -> list:
        """Entries this pass still has to run (failed ones are terminal for the pass)."""
        return [e for e in self.entries if not e.runs and not e.failed and not e.error]

    @property
    def done(self) -> int:
        return sum(1 for e in self.entries if e.runs)

    @property
    def failed(self) -> int:
        return sum(1 for e in self.entries if e.failed)


@dataclass
class Price:
    """US dollars per million tokens. cache_read None: the provider bills cached prompt
    tokens like any other (or the suite doesn't say)."""
    input: float
    output: float
    cache_read: float | None = None

    @classmethod
    def parse(cls, body: str) -> "Price":
        try:
            raw = json.loads(body or "null")
        except ValueError as exc:
            raise ValueError(f"not JSON: {exc}") from None
        if not isinstance(raw, dict):
            raise ValueError('write it as {"input": 0.3, "output": 1.2}, in dollars per million tokens')
        unknown = sorted(set(raw) - {"input", "output", "cache_read"})
        if unknown:
            raise ValueError(f"unknown key `{unknown[0]}` (input, output, cache_read)")
        for key in ("input", "output"):
            if key not in raw:
                raise ValueError(f"`{key}` is missing")
        for key, value in raw.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise ValueError(f"`{key}` must be a number of dollars per million tokens")
        return cls(float(raw["input"]), float(raw["output"]),
                   float(raw["cache_read"]) if "cache_read" in raw else None)


_KILO_MODELS: set | None = None


def _kilo_models(missing: str = "") -> set | None:
    """Models Kilo knows (Kilo keeps the list for an hour; asked again once if `missing` isn't
    in it); None if Kilo can't be asked."""
    global _KILO_MODELS
    k = cfg.find_kilo()
    if _KILO_MODELS is None:
        _KILO_MODELS = kilo.list_models(k) if k else set()
    if k and missing and _KILO_MODELS and missing not in _KILO_MODELS and not _FRESH:
        _FRESH.append(True)
        _KILO_MODELS = kilo.list_models(k, fresh=True)
    return _KILO_MODELS or None


_FRESH: list = []


def parse(root: Path, name: str, settings: Settings, check_models: bool = True,
          harness: str = "", suite_run: str = "") -> Suite:
    path = suite_file(root, name)
    if not path.exists():
        have = ", ".join(names(root)) or "none"
        raise EvalError(f"no suite `{name}` in {ui.home_path(suites_dir(root))} (have: {have})")
    lines = path.read_text().splitlines()
    suite = Suite(name, [], copy.copy(settings), _about(lines), root=root, retired=is_retired(root, name))
    runs = read_passes(root, name)
    if suite_run:   # not recorded yet: a pass about to start, whose lines take today's harness
        suite.run = next((r for r in runs if r.id == suite_run), None) or Pass(suite_run, name, new=True)
    else:   # the latest pass, the chosen model's if it has one
        mine = [r for r in runs if (r.model or cfg.DEFAULT_FAMILY) == settings.model]
        suite.run = (mine or runs)[0] if runs else Pass(LEGACY, name)
    if suite.run.model in cfg.FAMILIES:
        suite.settings.model = suite.run.model     # `-p fast` means what it meant when the pass started
    suite.settings.profiles = dict(settings.profiles)
    suite.line_harness = pass_harness(suite.run, harness, settings)
    parser, bench_parser = _parser(), _bench_parser()
    # Profiles and prices first, so a line may use one defined further down.
    for n, raw in enumerate(lines, 1):
        text = raw.split("#", 1)[0].strip()
        if text.startswith("price "):
            model, _, body = text[len("price "):].strip().partition(" ")
            try:
                suite.prices[model] = Price.parse(body)
            except ValueError as exc:
                suite.errors.append(f"line {n}: price for {model}: {exc}")
            continue
        if not text.startswith("profile "):
            continue
        pname, _, body = text[len("profile "):].strip().partition(" ")
        try:
            if pname in cfg.PROFILES:
                raise ValueError(f"`{pname}` is a built-in profile; give the suite's variant its own name")
            prof = cfg.profile_override({}, pname, json.loads(body or "null"), use=f"defined in suite {name}",
                                        strict=True)
        except ValueError as exc:
            suite.errors.append(f"line {n}: {exc}")
            continue
        suite.profiles[pname] = prof
        suite.settings.profiles[pname] = prof
    for n, raw in enumerate(lines, 1):
        text = raw.split("#", 1)[0].strip()
        if not text or text.startswith(("profile ", "price ")):
            continue
        e = Entry(line=n, text=text)
        if text.split()[0] == "bench":
            _parse_bench(e, bench_parser, text, suite)
            suite.entries.append(e)
            continue
        try:
            a = parser.parse_args(shlex.split(text))
            e.problem, e.mode, e.profile, e.model = a.problem, a.mode, a.profile, a.model
            e.variant, e.max_minutes, e.no_compact = a.variant, a.max_minutes, a.no_compact
            if e.no_compact and e.mode != "single":
                e.error = "--no-compact is for --mode single"
            local = not e.model or bool(suite.settings.profile_for_model(e.model))
            e.harness = a.harness or (suite.line_harness if local else "kilo")
            if e.profile and e.model:
                e.error = "use either -p or -m"
            if e.harness == "pi" and e.model and not settings.profile_for_model(e.model):
                e.error = harnesses.LOCAL_ONLY
            load_problem(root, e.problem)
            if e.profile and not _known(suite, e.profile):
                e.error = (f"unknown profile `{e.profile}`: define it in the suite with "
                             f"`profile {e.profile} {{...}}`, or under \"profiles\" in "
                             f"{ui.home_path(Settings.path())}")
            elif e.model and check_models and not settings.profile_for_model(e.model):
                known = _kilo_models(e.model)
                if known is None:
                    e.error = "needs Kilo's model list (is Kilo installed? `bonsai setup`)"
                elif e.model not in known:
                    e.error = f"Kilo has no model `{e.model}` (sign in or add the provider; see `kilo models`)"
            if e.model in cfg.FAMILIES:
                e.error = (f"-m {e.model}: a line names a model's profile, e.g. -p {e.model}:fast; "
                           f"`bonsai eval run SUITE -m {e.model}` runs the lines without one on it")
        except (EvalError, ValueError) as exc:
            e.error = str(exc)
        suite.entries.append(e)
    suite.run.entries = len(suite.entries)
    _match_runs(root, name, suite.run.id, suite.entries)
    return suite


def _parse_bench(e: Entry, parser: argparse.ArgumentParser, text: str, suite: Suite) -> None:
    e.kind, e.problem, e.mode = "bench", "bench", ""
    try:
        a = parser.parse_args(shlex.split(text)[1:])
        e.profile, e.max_tokens = a.profile, a.max_tokens
        sizes = sorted({int(x) for x in a.sizes.split(",") if x.strip()})
        e.sizes = ",".join(str(x) for x in sizes)
    except (EvalError, ValueError) as exc:
        e.error = f"bench line: {exc}"
        return
    if not _known(suite, e.profile):
        e.error = f"unknown profile `{e.profile}`: define it in the suite with `profile {e.profile} {{...}}`"
    elif not sizes or sizes[0] < 100 or e.max_tokens < 1:
        e.error = "bench line: --sizes needs token counts of 100 or more, --max-tokens at least 1"
    elif not any(s <= bench.usable(suite.settings.profile(e.profile), e.max_tokens) for s in sizes):
        e.error = f"bench line: no size fits in {e.profile}'s window"


def _known(suite: Suite, name: str) -> bool:
    try:
        suite.settings.profile(name)
        return True
    except cfg.ConfigError:
        return False


def follows_model(suite: Suite) -> bool:
    """Do some of its local lines mean the chosen model's profiles (`-p fast`, or none)?"""
    return any(not e.model and (not e.profile or e.profile in cfg.CATEGORIES) for e in suite.entries)


def benches_dir(root: Path, suite: str) -> Path:
    return root / "benches" / suite


def _about(lines: list[str]) -> list[str]:
    """The comment block at the top of a suite file, without the '#'."""
    about = []
    for line in lines:
        if not line.startswith("#"):
            break
        about.append(line[1:][1:] if line[1:2] == " " else line[1:])
    while about and not about[-1].strip():
        about.pop()
    return about


def _match_runs(root: Path, name: str, run_id: str, entries: list[Entry]) -> None:
    runs_dir = root / "runs"
    infos = []
    live = runners.live_projects()
    if runs_dir.is_dir():
        for r in sorted(runs_dir.iterdir()):
            try:
                info = json.loads((r / "run.json").read_text())
            except (OSError, ValueError):
                continue
            if info.get("suite") != name or (info.get("suite_run") or LEGACY) != run_id:
                continue
            infos.append((r.name, effective_info(r, info, live), r))
    bdir = benches_dir(root, name)
    if bdir.is_dir():
        for r in sorted(bdir.glob("*.json")):
            try:
                info = json.loads(r.read_text())
            except (OSError, ValueError):
                continue
            if isinstance(info, dict) and (info.get("suite_run") or LEGACY) == run_id:
                infos.append((r.stem, info, None))
    taken = set()

    def assign(entries_field: str, statuses: tuple) -> None:
        # duplicates: the first entry takes the first finished run in the pass, and so on
        for e in entries:
            if getattr(e, entries_field) or (entries_field == "failed" and e.runs):
                continue
            for rid, info, _ in infos:
                if (rid in taken or info.get("suite_entry") != e.key
                        or (info.get("harness") or "kilo") != e.harness
                        or info.get("status") not in statuses):
                    continue
                getattr(e, entries_field).append((rid, info))
                taken.add(rid)
                break

    assign("runs", DONE)
    assign("failed", FAILED)
    for e in entries:
        if e.runs or e.failed:
            continue
        for rid, info, rdir in infos:
            if (rid in taken or info.get("suite_entry") != e.key
                    or (info.get("harness") or "kilo") != e.harness):
                continue
            e.attempts.append((rid, info))
            if info.get("status") == "running" and rdir is not None and is_live(rdir, live):
                e.live = True


def _checks(info: dict) -> str:
    checks = info.get("checks") or []
    if not checks:
        return ui.muted("not checked")
    passed = sum(1 for c in checks if c.get("passed"))
    text = f"{passed}/{len(checks)} pass"
    return ui.leaf(text) if passed == len(checks) else ui.error_text(text)


def _k(n: int) -> str:
    """Prompt sizes as people say them: 4000 → 4K, 46000 → 46K, 1500 → 1.5K."""
    return f"{n / 1000:g}K" if n >= 1000 else str(n)


def first_sentence(lines: list[str], limit: int = 90) -> str:
    """The first sentence of a comment block (its lines up to the first blank one), cut at a
    word with '…' past `limit` characters."""
    block = []
    for line in lines:
        if not line.strip():
            break
        block.append(line.strip())
    text = " ".join(block)
    m = re.search(r"[.?!](\s|$)", text)
    text = text[:m.start() + 1] if m else text
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    if text[limit - 1] != " ":       # mid-word: drop the partial word
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(",;: ") + " …"


def _heading(block: list[str]) -> str:
    """A comment block above suite lines as a heading: its first sentence, without its number."""
    return first_sentence([re.sub(r"^\(?\d+[.)]\s*", "", block[0]), *block[1:]], 100)


def _sections(path: Path) -> dict[int, str]:
    """The heading of each line: the first line of the comment block above it, without its
    number ('# 1. Speed and memory …' → 'Speed and memory …'). The block at the top of the file
    is the suite's description, not a heading."""
    lines = path.read_text().splitlines()
    out, heading, block, top = {}, "", [], True
    for n, raw in enumerate(lines, 1):
        text = raw.strip()
        if text.startswith("#"):
            block.append(text.lstrip("#").strip())
            continue
        if not text:
            if top and block:
                top = False         # the description ends at the first blank line after it
            elif block:
                heading = _heading(block)
            block = []
            continue
        if block and not top:
            heading = _heading(block)
        top, block = False, []
        if not text.startswith(("profile ", "price ")):
            out[n] = heading
    return out


def _span(minutes: float) -> str:
    """90 → '1.5 h', 26 → '26 min'."""
    return f"{minutes / 60:.3g} h" if minutes >= 60 else f"{minutes:.0f} min"


START = "start here"


def show(suite: Suite, about: bool = False, est: dict | None = None) -> None:
    """A suite's lines in one pass: the comment above each group of lines as its heading,
    each line's state, time and result, and for a line still to run its time limit."""
    entries = suite.entries
    done = suite.done
    bits = [f"{done}/{len(entries)} done"]
    if follows_model(suite):    # its lite, fast, long and max are this model's
        model = (suite.run.model if suite.run else "") or suite.settings.model
        if model in cfg.FAMILIES:
            bits.insert(0, cfg.FAMILIES[model].name)
    if suite.failed:
        bits.append(f"{suite.failed} failed")
    if suite.run is not None and suite.run.id != LEGACY:
        bits.append(suite.run.id)
    tags = [ui.warn_text("retired")] if suite.retired else []
    if suite.name == FIRST:
        tags.append(ui.leaf(START))
    ui.title(f"suite {suite.name}  " + "  ".join(tags + [ui.muted(' · '.join(bits))]))
    if about and suite.about:
        # The suite file's own "Start or continue: bonsai eval …" lines: bonsai shows
        # the command at the end, so they would only repeat it.
        text = [l for l in suite.about
                if not re.match(r"(Start or continue|Progress|Share the results):\s+bonsai eval\b", l)]
        text = [l for i, l in enumerate(text) if l.strip() or (i and text[i - 1].strip())]
        while text and not text[-1].strip():
            text.pop()
        for line in text:
            ui.say(ui.clip("    " + ui.muted(line)))
        ui.say("")
    # A finished entry's run, by the shortest unique part of its id: the columns already show
    # its problem, mode and model.
    names = {rid for e in entries for rid, _ in e.runs + e.failed + e.attempts}
    if suite.root is not None:
        from .collection import run_dirs
        names |= {r.name for r in run_dirs(suite.root)}
    sections = {}
    if suite.root is not None:
        try:
            sections = _sections(suite_file(suite.root, suite.name))
        except OSError:
            pass
    rows, heading = [], ""
    for i, e in enumerate(entries, 1):
        if sections.get(e.line, "") != heading:
            heading = sections.get(e.line, "")
            if rows:
                rows.append("")
            if heading:
                rows.append(ui.style(heading, "trunk"))
        took = ""
        if e.error:
            state, detail = ui.error_text("invalid"), ui.muted("see below")
        elif e.runs:
            rid, info = e.runs[0]
            secs = (info.get("metrics") or {}).get("seconds") or info.get("seconds")
            state = ui.leaf(info.get("status", "done"))
            # a run's id after its checks (benchmarks are not runs: their results are the point)
            detail = (_bench_detail(info, sizes=False) if e.kind == "bench"
                      else f"{_checks(info)}  {ui.muted(short_ref(rid, sorted(names)))}")
            took = ui.duration(secs) if secs else ""
        elif e.failed:
            rid, info = e.failed[0]
            secs = (info.get("metrics") or {}).get("seconds") or info.get("seconds")
            state = ui.error_text("failed")
            detail = (_bench_detail(info, sizes=False) if e.kind == "bench"
                      else f"{_checks(info)}  {ui.muted(short_ref(rid, sorted(names)))}")
            full = (info.get("metrics") or {}).get("context_full") or 0
            if full:
                detail += ui.muted(f"  {ui.DOT} context full ×{full}")
            took = ui.duration(secs) if secs else ""
        elif e.live:
            state = ui.warn_text("running")
            detail = ui.muted("a run is going on now")
        else:
            tried = len(e.attempts)
            state = ui.warn_text("interrupted") if tried else ui.muted("pending")
            detail = ui.muted(f"{tried} unfinished attempt" + ("s" if tried != 1 else "")) if tried else ""
            if e.profile in suite.profiles:
                detail = (detail + "  " if detail else "") + ui.muted(f"{e.profile}: defined in this suite")
            if e.kind != "bench" and suite.root is not None:
                detail = (detail + "  " if detail else "") + ui.muted("≤ " + _span(_limit_minutes(suite.root, e)))
            if est and est.get(e.line):
                detail = (detail + "  " if detail else "") + ui.warn_text("≈ " + money(est[e.line]))
        if e.error and not e.problem:
            rows.append([str(i), e.text, "", "", state, took, detail])
        elif e.kind == "bench":
            sz = e.size_list
            sizes = (f"{_k(sz[0])}–{_k(sz[-1])}, {len(sz)} sizes" if len(sz) > 1 else _k(sz[0]) if sz else "")
            rows.append([str(i), ui.accent("bench"), sizes, e.who, state, took, detail])
        else:
            how = [e.who] + ([f"effort {e.variant}"] if e.variant != "high" else [])
            mode = e.mode + (" · no compaction" if e.no_compact else "")
            rows.append([str(i), ui.accent(e.problem), mode, " · ".join(how), state, took, detail])
    headers = ["#", "problem", "mode", "profile or model" if any(e.model for e in entries) else "profile",
               "state", "time", "result"]
    if not any(r[5] for r in rows if not isinstance(r, str)):
        del headers[5]
        rows = [r if isinstance(r, str) else r[:5] + r[6:] for r in rows]
    ui.table(headers, rows, align="rllllll", indent=4, shrink=[1])
    for i, e in enumerate(entries, 1):
        if e.error:
            ui.warn(f"#{i}: {e.error}")
    for error in suite.errors:
        ui.warn(error)
    ui.say("")


def _bench_detail(info: dict, sizes: bool = True) -> str:
    """'3 sizes · decode 6.5–4.0 tok/s · wired ≤ 12.4 GB' for a finished bench line (without
    the sizes where they are shown next to it)."""
    res = [r for r in info.get("results") or [] if not r.get("error")]
    failed = len(info.get("results") or []) - len(res)
    if not res:
        return ui.error_text("failed")
    decode = [r["decode_tps"] for r in res if r.get("decode_tps")]
    wired = max((r.get("peak_wired_gb") or 0 for r in res), default=0)
    bits = [f"{len(res)} size" + ("s" if len(res) != 1 else "")] if sizes else []
    if decode:
        bits.append(f"{decode[0]:.1f}" + (f"–{decode[-1]:.1f}" if len(decode) > 1 else "") + " t/s")
    if wired:
        bits.append(f"wired ≤ {wired:.1f} GB")
    text = f" {ui.DOT} ".join(bits)
    return text + (ui.error_text(f" {ui.DOT} {failed} failed") if failed else "")


def suites_table(root: Path, settings: Settings) -> None:
    """The suites of a collection with the progress of their latest pass (`bonsai eval list`).
    The pass's id and dates are in `bonsai eval list <suite>`; here the description gets the room."""
    rows = []
    for name in names(root):
        try:
            suite = parse(root, name, settings)
        except EvalError as exc:
            rows.append([ui.accent(name), ui.error_text(str(exc)), ""])
            continue
        bad = sum(1 for e in suite.entries if e.error) + len(suite.errors)
        progress = f"{suite.done}/{len(suite.entries)} done"
        if suite.failed:
            progress += f" · {suite.failed} failed"
        if bad:
            progress += f" · {bad} invalid"
        if suite.run is not None and suite.run.id != LEGACY:
            status = pass_status(root, suite.run)
            if status != "complete":                     # a complete pass: its count says so
                progress += f" · {status}"
        about = suite.about[0] if suite.about else ""
        rows.append([ui.accent(name) + (ui.leaf(" ←") if name == FIRST else ""), progress, about])
    if rows:
        used = 4 + sum(max(ui.visible_len(r[i]) for r in rows + [["suite", "latest pass"]]) + 2 for i in (0, 1))
        room = max(24, ui.width() - used)
        rows = [r[:2] + [ui.muted(ui.shorten(r[2], room))] for r in rows]
        ui.table(["suite", "latest pass", ""], rows, align="lll", indent=4)
        if FIRST in names(root):
            ui.hint(f"start with {FIRST}: one night of bonsai's defaults, the numbers to share")
        ui.hint("one suite, what it compares, its lines and passes:  bonsai eval list <suite>")
    else:
        ui.hint(f"none yet: put run lines in {ui.home_path(suites_dir(root))}/<name>.txt")
    retired = retired_names(root)
    if retired:
        ui.hint(f"retired, for their runs and passes ({ui.home_path(suites_dir(root) / RETIRED_DIR)}): "
                + ", ".join(retired))


def list_suite(root: Path, name: str, settings: Settings, pass_ref: str = "") -> int:
    """`bonsai eval list <suite>`: what the suite compares, its lines in the latest pass (or
    `pass_ref`) with their runs and estimates, then every pass, newest first."""
    if not exists(root, name):
        raise EvalError(f"no suite `{name}` in {ui.home_path(suites_dir(root))} "
                        f"(have: {', '.join(names(root)) or 'none'})")
    run(root, name, settings, list_only=True, run_ref=pass_ref)
    passes = read_passes(root, name)
    if _legacy_runs(root, name) and not any(r.id == LEGACY for r in passes):
        passes.append(Pass(LEGACY, name))
    _about_suite(root, name, settings, passes)
    if not passes:
        ui.say("")
        return 0
    rows = []
    for r in passes:
        suite = parse(root, name, settings, check_models=False, suite_run=r.id)
        seconds = sum(((info.get("metrics") or {}).get("seconds") or info.get("seconds") or 0)
                      for e in suite.entries for _, info in e.runs + e.failed)
        progress = f"{suite.done}/{len(suite.entries)} done"
        if suite.failed:
            progress += f" · {suite.failed} failed"
        status = "before passes had ids" if r.id == LEGACY else pass_status(root, r)
        rows.append([ui.accent(r.id), r.started or "", status, progress,
                     ui.duration(seconds) if seconds else ""])
    ui.heading("Passes" + (f"  {ui.muted('newest first')}" if len(rows) > 1 else ""))
    ui.table(["pass", "started", "status", "progress", "agent time"], rows, align="lllrl", indent=4)
    ui.hint(f"another pass's lines:  bonsai eval list {name} --pass <pass>      "
            f"its report:  bonsai eval report {name} --pass <pass>")
    ui.say("")
    return 0


def _about_suite(root: Path, name: str, settings: Settings, passes: list[Pass]) -> None:
    """What a whole pass of the suite takes, what it defines, and where it is written up."""
    suite = parse(root, name, settings, check_models=False)
    facts = []
    runs = [e for e in suite.entries if e.kind != "bench" and not e.error]
    benches = [e for e in suite.entries if e.kind == "bench" and not e.error]
    if benches:
        facts.append(("benchmarks", f"{len(benches)}, about "
                      + _span(sum(bench_minutes(suite, e) for e in benches))))
    if runs:
        facts.append(("agent runs", f"{len(runs)}, at most {_span(sum(_limit_minutes(root, e) for e in runs))} "
                      "together (their time limits)"))
    for pname, p in suite.profiles.items():
        facts.append((f"profile {pname}", f"{ui.ctx(p.context)} · {p.kv} KV · ~{p.wired_gb:g} GB wired"
                      + (f" · -ub {p.ubatch}" if p.ubatch else "") + (f" · {p.runs_on}" if p.runs_on else "")))
    for model, price in suite.prices.items():
        cache = f", cached ${price.cache_read:g}" if price.cache_read is not None else ""
        facts.append(("price", f"{model}: ${price.input:g} in, ${price.output:g} out{cache} per million tokens"))
    for r in passes:        # the newest pass that is written up
        docs = [passes_dir(root, name) / r.id / f for f in ("analysis.md", "report.md")]
        doc = next((d for d in docs if d.is_file()), None)
        if doc is not None:
            facts.append(("written up" if doc.name == "analysis.md" else "report", ui.home_path(doc)))
            break
    facts.append(("file", ui.home_path(suite_file(root, name))))
    ui.heading("About")
    ui.kv(facts)


def _limit_minutes(root: Path, e: Entry) -> float:
    try:
        spec = load_problem(root, e.problem)[1]
    except EvalError:
        spec = {}
    return float(e.max_minutes or spec.get("max_minutes") or cfg.EVAL_MAX_MINUTES)


@dataclass
class Estimate:
    low: float                 # US dollars
    high: float
    measured: bool             # from what earlier runs on the same model actually cost
    refs: list                 # the run ids it is based on


def is_cloud(suite: Suite, e: Entry) -> bool:
    return bool(e.model) and not suite.settings.profile_for_model(e.model)


def has_cloud_lines(root: Path, name: str, settings: Settings) -> bool:
    """Whether some line of the suite runs on a cloud model, which costs money."""
    suite = parse(root, name, settings, check_models=False)
    return any(is_cloud(suite, e) for e in suite.entries)


def money(est: Estimate) -> str:
    def one(x: float) -> str:
        return f"${x:.2f}" if x < 10 else f"${x:,.0f}"
    lo, hi = one(est.low), one(est.high)
    return lo if lo == hi else f"{lo}–{hi}"


def estimates(root: Path, suite: Suite) -> dict:
    """A cost estimate for each pending cloud entry, by line; None where there is no basis.

    Best: what finished runs of the same problem, mode and model cost (Kilo reports it).
    Else: the tokens of finished runs of the same problem and mode on any model, local
    ones included, at the model's `price`. The high end bills every prompt token as
    input; the low end assumes the provider caches everything but each session's new
    context. Another model can need far more or fewer steps: an order of magnitude.
    """
    refs = []
    runs_dir = root / "runs"
    if not any(is_cloud(suite, e) for e in suite.todo):
        return {}
    if runs_dir.is_dir():
        for r in sorted(runs_dir.iterdir()):
            try:
                info = read_info(r)
            except (OSError, ValueError):
                continue
            if info.get("status") not in DONE:
                continue
            vol = token_volume(r)
            cost = (info.get("metrics") or {}).get("cost") or 0
            if vol or cost:
                refs.append((r.name, info, vol, cost))
    out = {}
    for e in suite.todo:
        if not is_cloud(suite, e):
            continue
        same = [x for x in refs if x[1].get("problem") == e.problem and x[1].get("mode") == e.mode]
        paid = [x for x in same if x[1].get("model") == e.model and x[3]]
        if paid:
            c = sum(x[3] for x in paid) / len(paid)
            out[e.line] = Estimate(c, c, True, [x[0] for x in paid])
            continue
        price = suite.prices.get(e.model)
        vols = [x[2] for x in same if x[2]]
        if not price or not vols:
            out[e.line] = None
            continue
        n = len(vols)
        prompt, fresh, output = (sum(v[k] for v in vols) / n for k in ("prompt", "fresh", "output"))
        high = (prompt * price.input + output * price.output) / 1e6
        low = high if price.cache_read is None else \
            (fresh * price.input + (prompt - fresh) * price.cache_read + output * price.output) / 1e6
        out[e.line] = Estimate(low, high, False, [x[0] for x in same if x[2]])
    return out


def cost_lines(suite: Suite, est: dict) -> list[str]:
    """What the cloud runs still to go may cost, and how sure that is."""
    cloud = [e for e in suite.todo if is_cloud(suite, e)]
    if not cloud:
        return []
    known = [est[e.line] for e in cloud if est.get(e.line)]
    lines = []
    if known:
        total = Estimate(sum(x.low for x in known), sum(x.high for x in known), False, [])
        rest = len(cloud) - len(known)
        lines.append(f"estimated cost of {'the' if not rest else len(known)} cloud run"
                     f"{'s' if len(known) != 1 else ''}: {money(total)}"
                     + (f"; {rest} more without an estimate" if rest else ""))
        if any(not x.measured for x in known):
            lines.append("  from the tokens of earlier runs of the same problem and mode at the suite's prices")
            if any(x.low != x.high for x in known):
                lines.append("  (low: the provider caches the repeated prompt; high: it bills all of it)")
            lines.append("  another model can need far more steps, and single-mode sessions on a bigger window")
            lines.append("  compact later, so take it as an order of magnitude, not a quote")
    no_price = sorted({e.model for e in cloud if not est.get(e.line) and e.model not in suite.prices})
    no_run = [e for e in cloud if not est.get(e.line) and e.model in suite.prices]
    if no_price:
        lines.append(f"no price line for {', '.join(no_price)}, so no estimate (see `kilo models` for prices)")
    if no_run:
        pairs = sorted({f"{e.problem} {e.mode}" for e in no_run})
        lines.append(f"no finished run to estimate from for: {', '.join(pairs)}")
    return lines


def plan_summary(root: Path, suite: Suite, est: dict | None = None) -> list[str]:
    """What starting the suite will do, in a few lines (shown before it starts)."""
    todo = suite.todo
    benches = [e for e in todo if e.kind == "bench"]
    runs = [e for e in todo if e.kind != "bench"]
    cloud = [e for e in runs if is_cloud(suite, e)]
    local = [e for e in runs if e not in cloud]
    limits = sorted({_limit_minutes(root, e) for e in runs})
    lines = []
    if benches:
        hours = sum(bench_minutes(suite, e) for e in benches) / 60
        lines.append(f"{len(benches)} benchmark{'s' if len(benches) != 1 else ''} (about {hours:.1f} h; "
                     "one cold prompt per size, no agent)")
    if runs:
        lines.append(f"{len(runs)} run{'s' if len(runs) != 1 else ''} to go, one after another"
                     + (f" ({len(local)} on this Mac, {len(cloud)} on cloud models)" if local and cloud else ""))
    if limits:
        each = " or ".join(f"{m / 60:.3g} h" if m >= 60 else f"{m:g} min" for m in limits)
        lines.append(f"each run stops when the agent is done, or at its time limit ({each})")
    if local or benches:
        lines.append("local runs use the model server; close big apps (profiles wire 10-13 GB)")
    if cloud:
        lines.append("cloud runs send prompts, code and command output to the provider, and cost money")
        lines += cost_lines(suite, estimates(root, suite) if est is None else est)
    lines.append("Ctrl-C stops; the same command continues with the next unfinished run")
    return lines


PREFILL_TPS = 50   # for time estimates: cold prefill on an M1 Pro, slower past 60K tokens


def bench_minutes(suite: Suite, e: Entry) -> float:
    if not _known(suite, e.profile):
        return 0.0
    profile = suite.settings.profile(e.profile)
    tokens = sum(s for s in e.size_list if s <= bench.usable(profile, e.max_tokens))
    return 1 + tokens / PREFILL_TPS / 60


def run_bench(root: Path, suite: Suite, e: Entry) -> int:
    """One `bench` line: measure the profile, write benches/<suite>/<date>-<model>-<profile>.json."""
    from ..preflight import ensure_server
    profile = suite.settings.profile(e.profile)
    ensure_server(suite.settings, profile, load=False)   # serves a profile defined in the suite too
    idle = server.memory()
    started = datetime.now()
    t0 = time.monotonic()
    results = bench.bench_profile(suite.settings, profile, e.size_list, e.max_tokens)
    server.unload_all(suite.settings)
    out = benches_dir(root, suite.name)
    out.mkdir(parents=True, exist_ok=True)
    tag = cfg.machine_tag()
    stem = f"{started:%Y-%m-%d-%H%M}-{tag}-{profile.slug}"
    path, n = out / f"{stem}.json", 2
    while path.exists():
        path, n = out / f"{stem}-{n}.json", n + 1
    ok = bool(results) and not all(r.error for r in results)
    chip, mem = cfg.machine_summary()
    info = {
        "kind": "bench", "suite": suite.name, "suite_run": suite.run.id if suite.run else LEGACY,
        "suite_entry": e.key, "status": "complete" if ok else "failed",
        "model": profile.family, "model_name": profile.family_name, "quant": profile.quant,
        "profile": profile.short,
        "context": profile.context, "kv": bench.kv_text(profile), "ubatch": profile.ubatch,
        "sizes": e.size_list, "max_tokens": e.max_tokens,
        "started": started.isoformat(timespec="seconds"), "seconds": round(time.monotonic() - t0),
        "bonsai": __version__, "machine": f"{chip} · {mem:.0f} GB" if mem else str(chip),
        "machine_tag": tag, "macos": cfg.macos_version() or None,
        "llama_server": eval_run.llama_version(suite.settings, profile) or None,
        "weights": profile.model, "spec": profile.spec or None, "cpu_moe": profile.cpu_moe or None,
        "spec_draft": profile.spec_draft or None, "attn_rot": None if profile.attn_rot else False,
        "server_flags": cfg.SERVER_FLAGS,
        "idle_wired_gb": round(idle.wired / 2**30, 2) if idle else None,
        "idle_swap_gb": round(idle.swap_used / 2**30, 2) if idle else None,
        "results": [asdict(r) for r in results],
    }
    path.write_text(json.dumps(info, indent=2) + "\n")
    drafts = bool(profile.spec)
    rows = [[ui.tokens(r.prompt_tokens or r.target_tokens), f"{r.prefill_tps:.0f}", f"{r.decode_tps:.1f}",
             *([bench.accepted(r)] if drafts else []),
             f"{r.peak_wired_gb:.1f} GB", f"{r.peak_server_footprint_gb:.1f} GB", f"{r.peak_swap_gb:.1f} GB",
             ui.error_text(ui.shorten(r.error, 40)) if r.error else (r.pressure or "")] for r in results]
    if rows:
        ui.table(["prompt", "prefill t/s", "decode t/s", *(["drafts kept"] if drafts else []),
                  "wired", "server", "swap", ""], rows, align="rrr" + ("r" if drafts else "") + "rrrl", indent=4)
    ui.hint(f"saved {ui.home_path(path)}")
    return 0 if ok else 1


def run(root: Path, name: str, settings: Settings, list_only: bool = False, assume_yes: bool = False,
        unsafe: bool = False, harness: str = "", fresh: bool = False,
        run_ref: str = "", verbose: bool = False, model_flag: str = "") -> int:
    """`bonsai eval run <suite>`: work through the latest unfinished pass, else a new one
    (`fresh`: a new one anyway; `run_ref`: that pass). `list_only`: show it, start nothing.
    `model_flag`: the -m it was given (already in settings.model), to say when it changes nothing."""
    wanted = harness
    harness = line_harness(harness, settings)
    if list_only:   # show the latest pass (or --pass), never start one
        # --pass takes any unique part of a pass id; entries match the full one
        full = resolve_pass(root, name, ref=run_ref)[0].id if run_ref else ""
        suite = parse(root, name, settings, harness=harness, suite_run=full)
        est = estimates(root, suite)
        show(suite, about=True, est=est)
        for line in cost_lines(suite, est):
            ui.hint(line.strip())
        if suite.retired:
            ui.hint(f"retired ({ui.home_path(suite_file(root, name))}): kept for its runs and passes; "
                    "an unfinished pass can be finished, no new one starts")
        if suite.todo and not (suite.retired and (suite.run is None or suite.run.status == "complete")):
            again = f" --pass {suite.run.id}" if run_ref and suite.run else ""
            again += f" -m {model_flag}" if model_flag and not run_ref and follows_model(suite) else ""
            ui.hint(f"start or continue:  bonsai eval run {name}{again}"
                    + f"   (lines without --harness run on {suite.line_harness})")
        return 0
    probe = parse(root, name, settings, check_models=False, harness=harness)
    model = settings.model if follows_model(probe) else ""
    if model_flag and not model:
        ui.warn(f"-m {model_flag}: every line of {name} names its profile or model, so it runs as written")
    target, is_new = resolve_pass(root, name, ref=run_ref, fresh=fresh, model=model)
    if is_new and is_retired(root, name):
        note = _about(suite_file(root, name).read_text().splitlines())[:1]
        raise EvalError(f"suite {name} is retired, so no new pass starts"
                        + (f" ({note[0].rstrip('.')})" if note else "") + "; the current suites: bonsai eval list")
    suite = parse(root, name, settings, harness=harness, suite_run=target.id)
    if wanted and not is_new and suite.line_harness != harness:
        ui.warn(f"pass {target.id} runs lines without --harness on {suite.line_harness}, as it started; "
                f"--new starts a pass on {harness}")
    entries = suite.entries
    est = estimates(root, suite)
    show(suite, about=True, est=est)
    todo = suite.todo

    def finish(status: str = "") -> None:
        """Write the pass's record; `complete` if nothing is left to do in it."""
        try:
            left = parse(root, name, settings, check_models=False, harness=harness, suite_run=target.id).todo
        except EvalError:
            left = []
        target.status = status or ("complete" if not left else "stopped")
        target.finished = datetime.now().isoformat(timespec="seconds")
        target.entries = len(entries)
        write_pass(root, target)

    cloud = [e for e in todo if is_cloud(suite, e)]
    busy = live_pass(root, name)
    if busy:
        ui.fail(f"suite {name} is already going on (pass {busy}); `bonsai eval list {name}` shows it")
        return 1
    if not todo:
        if suite.failed:
            ui.warn(f"{suite.failed} run{'s' if suite.failed != 1 else ''} failed; "
                    f"the wording or setup can be fixed, then `bonsai eval run {name}` tries them in a new pass")
        else:
            ui.ok("nothing left to run" + (" (fix the invalid lines first)" if any(e.error for e in entries) else ""))
        if suite.done or suite.failed or not is_new:
            already = (suite.run is not None and suite.run.path is not None
                       and suite.run.status == "complete" and suite.run.finished)
            if not already:
                finish("complete")
        return 0
    # Problems every run would hit: report them once instead of failing each run.
    for used in sorted({e.harness for e in todo if e.kind != "bench"}):
        h = harnesses.get(used)
        h.require()
        if not h.check_sandbox(root, settings, unsafe):
            return 1
    for line in plan_summary(root, suite, est):
        if line.startswith("  "):
            ui.hint(line.strip())
        elif line.startswith(("estimated cost", "no price", "no finished run")):
            ui.warn(line)
        else:
            ui.info(line)
    if any(e.error for e in entries):
        ui.warn("invalid lines are skipped (see above)")
    if any(not is_cloud(suite, e) for e in todo):
        from ..runners import local_runs
        others = local_runs()
        if others:
            o = others[0]
            ui.fail(f"another run uses the local model: {ui.home_path(o['project'])} "
                    f"({o.get('profile') or 'local'}, pid {o['pid']}), perhaps an earlier start of this suite")
            ui.hint("two at once load their models in turn and cut each other's sessions off")
            ui.hint(f"wait for it to end, or stop it (Ctrl-C in its terminal, or: kill {o['pid']})")
            return 1
    if cloud and not assume_yes and not sys.stdin.isatty():
        ui.fail(f"suite {name} has cloud runs that cost money; start it with -y to confirm")
        return 1
    on = suite.settings.model if model or target.model else ""
    if on:
        other = " or ".join(k for k in cfg.FAMILIES if k != on)
        ui.info(f"-p lite … max run on {cfg.FAMILIES[on].name} in this pass "
                + ui.muted(f"(another model has passes of its own: bonsai eval run {name} -m {other})"))
    question = f"Start suite {name}" + (" in a new pass" if is_new else "") + \
               ("? Its cloud runs cost money." if cloud else "?")
    if sys.stdin.isatty() and not ui.confirm(question, default=not cloud, assume_yes=assume_yes):
        return 0
    target.status, target.finished = "running", ""
    target.harness = suite.line_harness
    target.entries = len(entries)
    target.started = target.started or datetime.now().isoformat(timespec="seconds")
    write_pass(root, target)
    suite.run = target
    caffeinate = keep_awake()
    failed = quick_fails = 0
    try:
        for i, e in enumerate(todo, 1):
            started = time.monotonic()
            ui.say("")
            ui.say(ui.rule(f"{ui.style(f'suite {name}', 'leaf', 'bold')}  {i}/{len(todo)}  {e.key}"))
            try:
                if e.kind == "bench":
                    rc = run_bench(root, suite, e)
                else:
                    rc = eval_run.run(root, e.problem, suite.settings, mode=e.mode, profile_name=e.profile,
                                      variant=e.variant, model=e.model, max_minutes=e.max_minutes, suite=name,
                                      suite_entry=e.key, suite_run=target.id, unsafe=unsafe, harness=e.harness,
                                      verbose=verbose, no_compact=e.no_compact)
            except (EvalError, cfg.ConfigError) as exc:
                ui.fail(str(exc))
                rc = 1
            except SystemExit as exc:      # e.g. an unknown --model: skip that entry
                rc = exc.code if isinstance(exc.code, int) else 1
            if rc == 130:
                finish("stopped")
                ui.warn(f"suite {name} stopped; `bonsai eval run {name}` continues it")
                return 130
            if rc != 0:
                failed += 1
                quick_fails = quick_fails + 1 if time.monotonic() - started < QUICK_FAIL_SECONDS else 0
                if quick_fails >= 2:
                    finish("stopped")
                    ui.fail(f"two runs in a row failed within {QUICK_FAIL_SECONDS // 60} minutes; "
                            f"suite {name} stopped")
                    ui.hint("fix what failed above, then run the same command to continue")
                    return 1
            else:
                quick_fails = 0
    except KeyboardInterrupt:
        finish("stopped")
        ui.warn(f"suite {name} stopped; `bonsai eval run {name}` continues it")
        return 130
    finally:
        if caffeinate:
            caffeinate.terminate()
    finish()
    ui.say("")
    show(parse(root, name, settings, harness=harness, suite_run=target.id))
    if target.status == "complete":
        ui.hint(f"its report:  bonsai eval report {name}      again (a new pass):  bonsai eval run {name}")
    ui.hint("to add the results to the shared ones (a pull request): bonsai eval share")
    return 1 if failed else 0
