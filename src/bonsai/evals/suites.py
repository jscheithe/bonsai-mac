"""`bonsai eval suite`: a list of eval runs to work through, unattended and resumable.

    evals/suites/<name>.txt     one run per line, written like the arguments of
                                `bonsai eval run`, e.g.  parson-json-pointer -p fast

A line `profile <name> {json}` defines a profile for this suite's runs, with the
same keys as "profiles" in config.json, so a suite that compares a custom window
needs no setup. A line `price <model> {"input": 0.3, "output": 1.2, "cache_read": 0.01}`
gives a cloud model's price in US dollars per million tokens; with it, the suite
estimates what its runs will cost from earlier runs of the same problem and mode. The comment lines at the top describe the suite; they are shown
before it starts.

A suite run skips entries that already have a finished run from this suite, so
it can be stopped (Ctrl-C) and started again; it continues with the next entry.
Listing a line twice asks for two runs of it.
"""
from __future__ import annotations

import argparse
import copy
import json
import shlex
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from .. import config as cfg
from .. import kilo, ui
from ..config import Settings
from ..preflight import require_kilo_setup, require_sandbox
from ..proc import keep_awake
from . import run as eval_run
from .collection import EvalError, load_problem, read_info
from .report import token_volume

DONE = ("complete", "timeout", "stopped")
QUICK_FAIL_SECONDS = 120   # a run failing this fast points at the setup, not the problem


class _LineParser(argparse.ArgumentParser):
    def error(self, message):
        raise EvalError(message)


def _parser() -> argparse.ArgumentParser:
    p = _LineParser(prog="suite line", add_help=False)
    p.add_argument("problem")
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
    problem: str = ""
    mode: str = "multi"
    profile: str = ""
    model: str = ""
    variant: str = "high"
    max_minutes: float = 0
    error: str = ""                            # why this line can't run
    runs: list = field(default_factory=list)   # finished runs that count for this entry
    attempts: list = field(default_factory=list)

    @property
    def key(self) -> str:
        """Canonical form; how runs are matched to entries."""
        parts = [self.problem, "--mode", self.mode]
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


RESERVED = ("list",)   # `bonsai eval suite list` lists the suites, so no suite can have that name


def names(root: Path) -> list[str]:
    d = suites_dir(root)
    return sorted(p.stem for p in d.glob("*.txt") if p.stem not in RESERVED) if d.is_dir() else []


@dataclass
class Suite:
    name: str
    entries: list
    settings: Settings            # the caller's settings plus this suite's profiles
    about: list                   # the comment lines at the top
    profiles: dict = field(default_factory=dict)   # defined in the suite file
    errors: list = field(default_factory=list)     # bad `profile` and `price` lines
    prices: dict = field(default_factory=dict)     # model -> Price, from `price` lines

    @property
    def todo(self) -> list:
        return [e for e in self.entries if not e.runs and not e.error]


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


def _kilo_models() -> set | None:
    """Models Kilo knows (read once per process); None if Kilo can't be asked."""
    global _KILO_MODELS
    if _KILO_MODELS is None:
        k = cfg.find_kilo()
        _KILO_MODELS = kilo.list_models(k) if k else set()
    return _KILO_MODELS or None


def parse(root: Path, name: str, settings: Settings, check_models: bool = True) -> Suite:
    path = suites_dir(root) / f"{name}.txt"
    if not path.exists():
        have = ", ".join(names(root)) or "none"
        raise EvalError(f"no suite `{name}` in {ui.home_path(suites_dir(root))} (have: {have})")
    lines = path.read_text().splitlines()
    suite = Suite(name, [], copy.copy(settings), _about(lines))
    suite.settings.profiles = dict(settings.profiles)
    parser = _parser()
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
        try:
            a = parser.parse_args(shlex.split(text))
            e.problem, e.mode, e.profile, e.model = a.problem, a.mode, a.profile, a.model
            e.variant, e.max_minutes = a.variant, a.max_minutes
            if e.profile and e.model:
                e.error = "use either -p or -m"
            load_problem(root, e.problem)
            if e.profile and e.profile not in suite.settings.profiles:
                e.error = (f"unknown profile `{e.profile}`: define it in the suite with "
                             f"`profile {e.profile} {{...}}`, or under \"profiles\" in "
                             f"{ui.home_path(Settings.path())}")
            elif e.model and check_models and not settings.profile_for_model(e.model):
                known = _kilo_models()
                if known is None:
                    e.error = "needs Kilo's model list (is Kilo installed? `bonsai setup`)"
                elif e.model not in known:
                    e.error = f"Kilo has no model `{e.model}` (sign in or add the provider; see `kilo models`)"
        except (EvalError, ValueError) as exc:
            e.error = str(exc)
        suite.entries.append(e)
    _match_runs(root, name, suite.entries)
    return suite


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


def show(suite: Suite, about: bool = False, est: dict | None = None) -> None:
    entries = suite.entries
    done = sum(1 for e in entries if e.runs)
    ui.title(f"suite {suite.name}  {ui.muted(f'{done}/{len(entries)} done')}")
    if about and suite.about:
        for line in suite.about:
            ui.say("    " + ui.muted(line))
        ui.say("")
    rows = []
    for i, e in enumerate(entries, 1):
        if e.error:
            state, detail = ui.error_text("invalid"), e.error
        elif e.runs:
            rid, info = e.runs[0]
            secs = (info.get("metrics") or {}).get("seconds") or info.get("seconds")
            state = ui.leaf(info.get("status", "done"))
            detail = f"{_checks(info)}  {ui.duration(secs) if secs else ''}  {ui.muted(rid)}"
        else:
            tried = len(e.attempts)
            state = ui.muted("pending")
            detail = ui.muted(f"{tried} unfinished attempt" + ("s" if tried != 1 else "")) if tried else ""
            if e.profile in suite.profiles:
                detail = (detail + "  " if detail else "") + ui.muted(f"{e.profile}: defined in this suite")
            if est and est.get(e.line):
                detail = (detail + "  " if detail else "") + ui.warn_text("≈ " + money(est[e.line]))
        if e.error and not e.problem:
            rows.append([str(i), e.text, "", "", state, detail])
        else:
            rows.append([str(i), ui.accent(e.problem), e.mode, e.who, state, detail])
    ui.table(["#", "problem", "mode", "model", "state", ""], rows, align="rlllll", indent=4)
    for error in suite.errors:
        ui.warn(error)
    ui.say("")


def list_all(root: Path, settings: Settings) -> int:
    found = names(root)
    ui.title("Suites")
    if not found:
        ui.hint(f"none yet: put run lines in {ui.home_path(suites_dir(root))}/<name>.txt")
        return 0
    rows = []
    for name in found:
        try:
            suite = parse(root, name, settings)
        except EvalError as exc:
            rows.append([ui.accent(name), ui.error_text(str(exc)), "", ""])
            continue
        done = sum(1 for e in suite.entries if e.runs)
        bad = sum(1 for e in suite.entries if e.error) + len(suite.errors)
        rows.append([ui.accent(name), f"{done}/{len(suite.entries)} done",
                     ui.error_text(f"{bad} invalid") if bad else "",
                     ui.muted(ui.shorten(suite.about[0], 60) if suite.about else "")])
    ui.table(["suite", "progress", "", ""], rows, align="llll", indent=4)
    ui.hint("what a suite does and its runs:  bonsai eval suite <name> --list")
    ui.hint("start, or continue where it stopped:  bonsai eval suite <name>")
    ui.say("")
    return 0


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
    cloud = [e for e in todo if is_cloud(suite, e)]
    local = [e for e in todo if e not in cloud]
    limits = sorted({_limit_minutes(root, e) for e in todo})
    lines = [f"{len(todo)} run{'s' if len(todo) != 1 else ''} to go, one after another"
             + (f" ({len(local)} on this Mac, {len(cloud)} on cloud models)" if local and cloud else "")]
    if limits:
        each = " or ".join(f"{m / 60:.3g} h" if m >= 60 else f"{m:g} min" for m in limits)
        lines.append(f"each run stops when the agent is done, or at its time limit ({each})")
    if local:
        lines.append("local runs use the model server; close big apps (profiles wire 10-13 GB)")
    if cloud:
        lines.append("cloud runs send prompts, code and command output to the provider, and cost money")
        lines += cost_lines(suite, estimates(root, suite) if est is None else est)
    lines.append("Ctrl-C stops; the same command continues with the next unfinished run")
    return lines


def run(root: Path, name: str, settings: Settings, list_only: bool = False, assume_yes: bool = False,
        unsafe: bool = False) -> int:
    suite = parse(root, name, settings)
    entries = suite.entries
    est = estimates(root, suite)
    show(suite, about=True, est=est)
    todo = suite.todo
    cloud = [e for e in todo if is_cloud(suite, e)]
    if list_only:
        for line in cost_lines(suite, est):
            ui.hint(line.strip())
        if todo:
            ui.hint(f"start or continue: bonsai eval suite {name}")
        return 0
    if not todo:
        ui.ok("nothing left to run" + (" (fix the invalid lines first)" if any(e.error for e in entries) else ""))
        return 0
    # Problems every run would hit: report them once instead of failing each run.
    k = require_kilo_setup()
    if not require_sandbox(k, root, unsafe):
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
    question = f"Start suite {name}?" + (" Its cloud runs cost money." if cloud else "")
    if sys.stdin.isatty() and not ui.confirm(question, default=not cloud, assume_yes=assume_yes):
        return 0
    caffeinate = keep_awake()
    failed = quick_fails = 0
    try:
        for i, e in enumerate(todo, 1):
            started = time.monotonic()
            ui.say("")
            ui.say(ui.rule(f"{ui.style(f'suite {name}', 'leaf', 'bold')}  {i}/{len(todo)}  {e.key}"))
            try:
                rc = eval_run.run(root, e.problem, suite.settings, mode=e.mode, profile_name=e.profile, variant=e.variant,
                                  model=e.model, max_minutes=e.max_minutes, suite=name, suite_entry=e.key,
                                  unsafe=unsafe)
            except (EvalError, cfg.ConfigError) as exc:
                ui.fail(str(exc))
                rc = 1
            except SystemExit as exc:      # e.g. an unknown --model: skip that entry
                rc = exc.code if isinstance(exc.code, int) else 1
            if rc == 130:
                ui.warn(f"suite {name} stopped; run `bonsai eval suite {name}` to continue")
                return 130
            if rc != 0:
                failed += 1
                quick_fails = quick_fails + 1 if time.monotonic() - started < QUICK_FAIL_SECONDS else 0
                if quick_fails >= 2:
                    ui.fail(f"two runs in a row failed within {QUICK_FAIL_SECONDS // 60} minutes; "
                            f"suite {name} stopped")
                    ui.hint("fix what failed above, then run the same command to continue")
                    return 1
            else:
                quick_fails = 0
    except KeyboardInterrupt:
        ui.warn(f"suite {name} stopped; run `bonsai eval suite {name}` to continue")
        return 130
    finally:
        if caffeinate:
            caffeinate.terminate()
    ui.say("")
    show(parse(root, name, settings))
    return 1 if failed else 0
