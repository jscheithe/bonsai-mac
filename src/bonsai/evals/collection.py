"""The eval collection: where it is, its problems and runs, and helpers every eval command uses.

    evals/problems/<name>/problem.json   what to do (repo + commit, prompt, checks)
    evals/runs/<run-id>/                 one run: run.json, report.md, changes.patch,
                                         logs/, plan/, checks/  (all path-free text)
    evals/runs/<run-id>/repo/            the working copy with its own git history
    evals/{runs,passes,benches}/dev/     results from developing bonsai and the suites:
                                         read like the others, but outside every pass

`bonsai eval` with no subcommand (overview) and `bonsai eval list` live here too.
"""
from __future__ import annotations

import fnmatch
import getpass
import json
import os
import re
import socket
import subprocess
import textwrap
from pathlib import Path, PurePosixPath

from .. import config as cfg
from .. import gitsafe, ui
from ..config import Settings
from ..proc import pid_alive


class EvalError(RuntimeError):
    pass


class NoSandbox(EvalError):
    """The check sandbox does not work on this machine: no run can be checked."""


# Build output the checks leave behind: never part of a run's changes
# Build output the agent didn't write on purpose, e.g. the debug-symbol bundles
# macOS compilers leave next to binaries built with -g. Kept out of commits and
# out of the changed files, patch and commit log.
BUILD_NOISE = ("*.dSYM/", ".DS_Store")
BUILD_NOISE_FILES = ("*.dSYM", ".DS_Store", "__pycache__", "*.pyc")   # never copied from a source folder
NOISE_PATHSPEC = [":(exclude).bonsai", ":(exclude,glob)**/*.dSYM/**", ":(exclude,glob)**/.DS_Store"]


def find_root(start: Path | None = None) -> Path:
    here = (start or Path.cwd()).resolve()
    for d in (here, *here.parents):
        for root in ((d,) if d.name == "evals" else ()) + (d / "evals",):
            if (root / "problems").is_dir():
                return root
    raise EvalError("no evals/ directory found here or above; pass --evals DIR")


def problem_names(root: Path) -> list[str]:
    d = root / "problems"
    return sorted(p.name for p in d.iterdir() if (p / "problem.json").exists()) if d.is_dir() else []


PROBLEM_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")


def is_allowed(path: str, patterns: list[str]) -> bool:
    """Is `path` one of a problem's `allowed_files`? Entries are paths in the working copy or
    glob patterns (`shop/*.py`, `tests/test_*.py`); `path` may be absolute or relative, so each
    entry is matched against as many trailing parts of it as the entry has."""
    parts = Path(path).parts
    for pattern in patterns:
        n = len(PurePosixPath(pattern).parts)
        if len(parts) >= n and fnmatch.fnmatchcase("/".join(parts[-n:]), pattern):
            return True
    return False


def load_problem(root: Path, name: str) -> tuple[Path, dict]:
    if not PROBLEM_NAME.fullmatch(name or ""):      # it becomes part of a folder name
        raise EvalError(f"'{name}' is not a problem name (lowercase letters, digits and dashes)")
    pdir = root / "problems" / name
    try:
        spec = json.loads((pdir / "problem.json").read_text())
    except FileNotFoundError:
        names = ", ".join(problem_names(root))
        raise EvalError(f"unknown problem '{name}' (available: {names or 'none'})") from None
    except ValueError as exc:
        raise EvalError(f"{pdir / 'problem.json'}: {exc}") from None
    return pdir, spec


def read_info(rdir: Path) -> dict:
    """A run's run.json."""
    return json.loads((rdir / "run.json").read_text())


def is_live(rdir: Path, live: set[Path] | None = None) -> bool:
    """Is a process still working on this run? Every eval run keeps a runner entry
    for its working copy while it runs (see runners.py)."""
    from .. import runners
    try:
        project = (rdir / "repo").resolve()
    except OSError:
        project = rdir / "repo"
    live = runners.live_projects() if live is None else live
    return project in live


def effective_info(rdir: Path, info: dict | None = None, live: set[Path] | None = None) -> dict:
    """run.json's info, with a leftover `running` marked failed: its process is gone,
    since nothing registers the working copy any more. (A run is only ever `running`
    while its process lives; a killed process cannot correct its own run.json.)"""
    info = read_info(rdir) if info is None else info
    if info.get("status") == "running" and not is_live(rdir, live):
        # Before it registers its working copy (model load, sandbox checks), a run records its pid.
        pid = info.get("pid")
        if not (isinstance(pid, int) and pid_alive(pid)):
            info = {**info, "status": "failed", "stale": True}
    return info


DEV = "dev"   # runs/dev/, passes/dev/, benches/dev/: results from before the clean passes


def run_dirs(root: Path, dev: bool = False) -> list[Path]:
    """Every run folder with a run.json, newest first: those in runs/, or with `dev` those in
    runs/dev/. Run ids start with the date and time they started (YYYY-MM-DD-HHMM), so their
    names sort by age."""
    d = root / "runs" / DEV if dev else root / "runs"
    return sorted((p for p in d.iterdir() if (p / "run.json").exists()), key=lambda p: p.name,
                  reverse=True) if d.is_dir() else []


def _match(root: Path, ref: str) -> list[Path]:
    """The runs `ref` names: a run folder, a run id, or any part of run ids (newest first).
    A run in runs/dev/ only when no run in runs/ matches."""
    p = Path(ref)
    if p.is_dir() and (p / "run.json").exists():
        return [p.resolve()]
    for d in (root / "runs", root / "runs" / DEV):
        if (d / ref / "run.json").exists():
            return [d / ref]
    return ([d for d in run_dirs(root) if ref in d.name]
            or [d for d in run_dirs(root, dev=True) if ref in d.name])


def resolve_run(root: Path, ref: str) -> Path:
    matches = _match(root, ref)
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise EvalError(f"no run matches '{ref}'; see `bonsai eval list`")
    raise EvalError(f"'{ref}' matches {len(matches)} runs: {', '.join(m.name for m in matches[:5])}")


def resolve_runs(root: Path, refs: list[str]) -> list[Path]:
    """Every run any of `refs` matches, each once, newest first."""
    found, missing = {}, []
    for ref in refs:
        matches = _match(root, ref)
        if not matches:
            missing.append(ref)
        for m in matches:
            found[m.resolve()] = m
    if missing:
        raise EvalError(f"no run matches {', '.join(repr(m) for m in missing)}; see `bonsai eval list`")
    return sorted(found.values(), key=lambda p: p.name, reverse=True)


STAMP = re.compile(r"\d{4}-\d{2}-\d{2}(-\d{4})?")


def short_ref(name: str, names: list[str]) -> str:
    """The shortest way to name a run: its date and time if no other run shares them, else its id.
    (The rest of a run id repeats its problem, mode and model.)"""
    m = STAMP.match(name)
    if m and sum(1 for n in names if m.group(0) in n) == 1:
        return m.group(0)
    return name


def git(repo: Path, *args: str, check: bool = True) -> str:
    """git in a working copy; with gitsafe's overrides, since the agent can write its .git/."""
    res = gitsafe.run(repo, *args)
    if check and res.returncode != 0:
        raise EvalError(f"git {' '.join(args)}: {res.stderr.strip()}")
    return res.stdout


def require_clean_git(repo: Path) -> None:
    """The working copy was cloned with no such settings and its own .git, so any change came from the agent."""
    planted = sorted(gitsafe.risky_config(repo))
    if planted:
        raise EvalError(f"the agent set git options that run programs ({', '.join(planted)}) in "
                        f"{ui.home_path(repo)}; bonsai does not run git there. Inspect .git/config")
    where = gitsafe.git_dir(repo)
    if where and Path(where).resolve() != (repo / ".git").resolve():
        raise EvalError(f"{ui.home_path(repo)}/.git now points to {where}; bonsai does not run git there")


def scrub(text: str, repo: Path) -> str:
    """Remove machine-specific absolute paths from text that gets committed."""
    for real, alias in ((str(repo.resolve()), "<repo>"), (str(repo), "<repo>"),
                        (str(Path.home()), "~")):
        text = text.replace(real, alias)
    return text


def personal() -> list[tuple[str, re.Pattern, str]]:
    """(kind, pattern, replacement) for what names you or your Mac: the home folder,
    and the user and computer names as whole words (`ls -l` output carries the user name)."""
    out = [("home folder", re.compile(re.escape(str(Path.home()))), "~")]
    host = socket.gethostname()
    hosts = {host, host.split(".")[0]}
    if cfg.is_mac():
        for key in ("ComputerName", "LocalHostName"):
            try:
                hosts.add(subprocess.run(["scutil", "--get", key], capture_output=True, text=True,
                                         timeout=5).stdout.strip())
            except (OSError, subprocess.SubprocessError):
                pass
    generic = {"localhost", "mac", "macbook", "admin", "user", "root", "runner", "staff"}
    words = [(getpass.getuser(), "user name", "<user>")] + [(h, "computer name", "<computer>") for h in sorted(hosts)]
    for word, kind, alias in sorted(words, key=lambda w: -len(w[0])):   # the longest first: "MBP-von-Anna" before "anna"
        if len(word) >= 4 and word.lower() not in generic:
            out.append((kind, re.compile(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", re.I), alias))
    return out


def run_files(rdir: Path) -> list[Path]:
    """A run's own files: everything but its working copy (repo/) and links."""
    return sorted(p for p in rdir.rglob("*") if p.is_file() and not p.is_symlink()
                  and p.relative_to(rdir).parts[0] != "repo")


def scrub_personal(paths: list[Path], patterns: list | None = None) -> int:
    """Replace the home folder, user and computer names in these run folders or files
    with ~, <user> and <computer>; returns the number of files changed."""
    patterns = personal() if patterns is None else patterns
    changed = 0
    for path in paths:
        for f in run_files(path) if path.is_dir() else [path]:
            try:
                text = f.read_text()
            except (OSError, UnicodeDecodeError):
                continue
            new = text
            for _, rx, alias in patterns:
                new = rx.sub(alias, new)
            if new != text:
                f.write_text(new)
                changed += 1
    return changed


REPO_URL = "https://github.com/jscheithe/bonsai-mac"


def no_collection() -> None:
    """What to do when there is no evals/ folder (e.g. after installing with uv)."""
    ui.fail("no evals/ folder here or in a folder above")
    ui.hint("evals live next to your projects, not in the installed tool. The example problems and suites")
    ui.hint("are in the bonsai-mac repository:")
    ui.say(f"      git clone {REPO_URL} && cd bonsai-mac && bonsai eval")
    ui.hint("or start your own collection in this folder:  bonsai eval new <name> --repo <git url>")
    ui.hint("or point at one:  bonsai eval --evals DIR …")


def overview(root: Path, settings: Settings) -> int:
    """`bonsai eval` without a subcommand: what is here and how to start."""
    from . import suites
    problems = problem_names(root)
    runs = run_dirs(root)
    ui.title(f"Evals  {ui.muted(ui.home_path(root))}")
    for line in textwrap.wrap("An eval runs one problem (a repository at a pinned commit, a prompt and hidden checks) "
                              "on one model, then checks the result in a sandbox and writes a report, so setups can "
                              "be compared.", min(96, ui.width() - 6)):
        ui.say("    " + line)
    suite_bits = []
    for name in suites.names(root):
        try:
            suite = suites.parse(root, name, settings, check_models=False)
            suite_bits.append(f"{name} {ui.muted(f'{suite.done}/{len(suite.entries)}')}")
        except EvalError:
            suite_bits.append(name)
    newest = ""
    if runs:
        try:
            status = effective_info(runs[0]).get("status", "?")
        except (OSError, ValueError):
            status = ""
        newest = (runs[0].name, f" {ui.muted(f'({status})')}" if status else "")
    rows = [["problems", str(len(problems)), problems, "bonsai eval list"],
            ["suites", str(len(suite_bits)), suite_bits, "bonsai eval list"],
            ["runs", str(len(runs)), newest, "bonsai eval list"]]
    ui.say("")
    w0 = max(len(r[0]) for r in rows)
    w1 = max(len(r[1]) for r in rows)
    wcmd = max(len(r[3]) for r in rows)
    # what's there gets the room the terminal has left; lists end in "+N more"
    room = max(24, min(ui.width(), 104) - 4 - w0 - 2 - w1 - 2 - 2 - wcmd)
    fitted = []
    for label, count, items, cmd in rows:
        if not items:
            what = ui.muted("none yet" if label != "suites" else "none")
        elif label == "runs":
            name, status = items
            what = "newest " + ui.middle(name, max(15, room - 7 - ui.visible_len(status)), 15) + status
        else:
            what = ui.fit_list(items, room)
        fitted.append((label, count, what, cmd))
    wwhat = max(ui.visible_len(f[2]) for f in fitted)
    for label, count, what, cmd in fitted:
        pad = " " * (wwhat - ui.visible_len(what))
        ui.say(f"    {label.ljust(w0)}  {count.rjust(w1)}  {what}{pad}  {ui.accent(cmd)}")
    ui.heading("Getting started")
    first = problems[0] if problems else ""
    if "parson-array-find" in problems:
        first = "parson-array-find"
    steps = []
    if first:
        steps += [(f"bonsai eval run {first} --dry-run", "what a run would do; nothing is started"),
                  (f"bonsai eval run {first}", "one run of the task loop, unattended (about an hour)"),
                  ("bonsai eval list", "runs and their results; report.md in each run folder")]
    if suite_bits:
        name = suites.names(root)[0]    # the first choice first
        steps += [(f"bonsai eval list {name}", "a planned series of runs, and what it compares"),
                  (f"bonsai eval run {name}", "work through it; Ctrl-C stops, the same command continues")]
    if not problems:
        steps += [("bonsai eval new <name> --repo <git url>", "create the first problem")]
    pad = max(len(c) for c, _ in steps)
    for cmd, what in steps:
        ui.say(f"    {ui.accent(cmd.ljust(pad))}  {ui.muted(what)}")
    guide = root / "README.md"
    ui.say("")
    ui.hint(f"guide: {ui.home_path(guide)}" if guide.exists() else "guide: evals/README.md in the bonsai-mac repository")
    ui.hint("all commands: bonsai eval --help")
    ui.say("")
    return 0


def list_runs(root: Path, settings: Settings | None = None) -> int:
    """`bonsai eval list`: problems, suites (with their latest pass) and runs."""
    problems = problem_names(root)
    ui.title(f"Evals  {ui.muted(ui.home_path(root))}")
    ui.heading("Problems")
    pad = max((len(t) for t in problems), default=0)
    room = max(30, min(ui.width(), 140) - 4 - pad - 2)
    for t in problems:
        _, spec = load_problem(root, t)
        ui.say(f"    {ui.accent(t.ljust(pad))}  {ui.shorten(spec.get('description', ''), room)}")
    if problems:
        ui.hint("one problem, its checks, prompt and results:  bonsai eval list <problem>")
        ui.hint("run:  bonsai eval run <problem>                  multi-session (bonsai task loop)")
        ui.hint("      bonsai eval run <problem> --mode single    one long agent session")
    from . import suites
    if suites.names(root):
        ui.heading("Suites")
        suites.suites_table(root, settings or Settings.load())
    runs = run_dirs(root)
    ui.heading("Runs" + (f"  {ui.muted('newest first')}" if len(runs) > 1 else ""))
    dev = len(run_dirs(root, dev=True))
    if dev:
        ui.hint(f"and {dev} from development in {ui.home_path(root / 'runs' / DEV)}: summed up in its README.md, "
                "found by id like the others")
    if not runs:
        ui.hint("none yet: bonsai eval run <problem>")
        return 0
    rows = []
    for r in runs:
        try:
            info = effective_info(r)
        except (OSError, ValueError):
            rows.append([ui.accent(r.name), ui.error_text("unreadable run.json")])
            continue
        checks = info.get("checks") or []
        passed = sum(1 for c in checks if c.get("passed"))
        verdict = (ui.leaf(f"{passed}/{len(checks)} pass") if checks and passed == len(checks)
                   else ui.error_text(f"{passed}/{len(checks)} pass") if checks else ui.muted("not checked"))
        m = info.get("metrics") or {}
        # The run id already names the machine, problem, mode and model: <date>-<time>-<machine>-<problem>-<mode>-<model>
        rows.append([ui.accent(r.name), info.get("status", "?"),
                     verdict, ui.duration(m["seconds"]) if m.get("seconds") else "–", str(m.get("sessions", "")),
                     str(m.get("compactions", "")), f"${m['cost']:.2f}" if m.get("cost") else ""])
    headers = ["run", "status", "checks", "time", "sessions", "compactions", "cost"]
    if not any(len(row) > 6 and row[-1] for row in rows):   # only local runs: no cost column
        headers, rows = headers[:-1], [row[:6] for row in rows]
    ui.table(headers, rows, align="lllrrrr", indent=4, shrink=[0], keep_start=15)
    example = short_ref(runs[0].name, [r.name for r in runs])
    ui.hint("a run id is date-time-machine-problem-mode-model; any unique part of it names the run")
    ui.hint(f"for example:  bonsai eval analyze {example}")
    ui.say("")
    return 0


def _tracked(root: Path, folders: list[Path]) -> int:
    """How many of these run folders have files committed in the enclosing git repository."""
    try:
        res = subprocess.run(["git", "-C", str(root), "ls-files", "--", *[str(f) for f in folders]],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return 0
    files = {Path(line) for line in res.stdout.splitlines()}
    parents = {p for f in files for p in f.parents}
    return sum(1 for f in folders if Path(os.path.relpath(f.resolve(), root.resolve())) in parents)


def _write_info(rdir: Path, info: dict) -> None:
    (rdir / "run.json").write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n")
