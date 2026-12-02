"""`bonsai eval`: repeatable agent runs, kept as a collection for later analysis.

    evals/problems/<name>/problem.json   what to do (repo + commit, prompt, checks)
    evals/runs/<run-id>/                 one run: run.json, report.md, changes.patch,
                                         logs/, plan/, checks/  (all path-free text)
    evals/runs/<run-id>/repo/            the working copy with its own git history
                                         (the agent commits there; ignored by the
                                         outer repo because it is a nested repo)

An eval *problem* is what the agent is asked to solve. It is not a *task*: those
are the T0 … TN entries of the plan that `bonsai task` (the multi-session mode)
splits a goal into.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from . import __version__, events, gitsafe, kilo, ui
from . import config as cfg
from .config import Settings
from .plan import Plan
from .sandbox import Sandbox
from .secrets import scan_tree
from .task import (TaskOptions, ensure_target, keep_awake, local_model_free, register_runner,
                   require_kilo_setup, require_sandbox, unregister_runner,
                   resolve_target, run_kilo, run_task, session_details, session_summary,
                   status_interval)

CHECK_OUTPUT_LIMIT = 20_000
# Checks run code the agent wrote; they only run unsandboxed when the user says so
# (--unsafe-no-sandbox), e.g. inside a VM.
ALLOW_UNSANDBOXED = False
PATCH_LIMIT = 80_000


class EvalError(RuntimeError):
    pass


class NoSandbox(EvalError):
    """The check sandbox does not work on this machine: no run can be checked."""


def find_root(start: Path | None = None) -> Path:
    here = (start or Path.cwd()).resolve()
    for d in (here, *here.parents):
        for root in ((d,) if d.name == "evals" else ()) + (d / "evals",):
            if (root / "problems").is_dir():
                return root
            if (root / "tasks").is_dir():
                old_layout(root)
    raise EvalError("no evals/ directory found here or above; pass --evals DIR")


def old_layout(root: Path) -> None:
    """Collections made before eval tasks were called problems."""
    if (root / "tasks").is_dir() and not (root / "problems").is_dir():
        raise EvalError(f"{ui.home_path(root)} uses the old layout: eval tasks are now called problems. "
                        "Rename tasks/ to problems/ and each task.json to problem.json, and use "
                        "$PROBLEM_DIR in checks ($TASK_DIR still works). Existing runs need no change")


def problem_names(root: Path) -> list[str]:
    d = root / "problems"
    return sorted(p.name for p in d.iterdir() if (p / "problem.json").exists()) if d.is_dir() else []


PROBLEM_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")


def load_problem(root: Path, name: str) -> tuple[Path, dict]:
    old_layout(root)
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
    """A run's run.json. Runs made before the rename keep the problem under "task"."""
    info = json.loads((rdir / "run.json").read_text())
    if "task" in info and "problem" not in info:
        info = {("problem" if k == "task" else k): v for k, v in info.items()}
    return info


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


# --------------------------------------------------------------------------
# list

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
    runs = sorted(p for p in (root / "runs").iterdir() if (p / "run.json").exists()) \
        if (root / "runs").is_dir() else []
    ui.title(f"Evals  {ui.muted(ui.home_path(root))}")
    ui.say("    An eval runs one problem (a repository at a pinned commit, a prompt and hidden checks) on one")
    ui.say("    model, then checks the result in a sandbox and writes a report, so setups can be compared.")
    rows = [["problems", str(len(problems)), ", ".join(problems) or ui.muted("none yet"), "bonsai eval list"]]
    suite_bits = []
    for name in suites.names(root):
        try:
            suite = suites.parse(root, name, settings, check_models=False)
            done = sum(1 for e in suite.entries if e.runs)
            suite_bits.append(f"{name} {done}/{len(suite.entries)}")
        except EvalError:
            suite_bits.append(name)
    rows.append(["suites", str(len(suite_bits)), ", ".join(suite_bits) or ui.muted("none"), "bonsai eval suite list"])
    newest = ""
    if runs:
        try:
            info = read_info(runs[-1])
            newest = f"newest {runs[-1].name} ({info.get('status', '?')})"
        except (OSError, ValueError):
            newest = f"newest {runs[-1].name}"
    rows.append(["runs", str(len(runs)), newest or ui.muted("none yet"), "bonsai eval list"])
    ui.say("")
    w = [max(len(ui.strip_ansi(r[i])) for r in rows) for i in range(3)]
    for label, count, what, cmd in rows:
        pad = " " * (w[2] - len(ui.strip_ansi(what)))
        ui.say(f"    {label.ljust(w[0])}  {count.rjust(w[1])}  {what}{pad}  {ui.accent(cmd)}")
    ui.heading("Getting started")
    first = problems[0] if problems else ""
    if "parson-array-find" in problems:
        first = "parson-array-find"
    steps = []
    if first:
        steps += [(f"bonsai eval run {first} --dry-run", "what a run would do; nothing is started"),
                  (f"bonsai eval run {first}", f"one run on the `{settings.task_profile}` profile (hours, unattended)"),
                  ("bonsai eval list", "runs and their results; report.md in each run folder")]
    if suite_bits:
        name = suites.names(root)[0] if "local" not in suites.names(root) else "local"
        steps += [(f"bonsai eval suite {name} --list", "a planned series of runs, and what it compares"),
                  (f"bonsai eval suite {name}", "work through it; Ctrl-C stops, rerun to continue")]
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


def list_runs(root: Path) -> int:
    problems = problem_names(root)
    ui.heading("Problems")
    pad = max((len(t) for t in problems), default=0)
    for t in problems:
        _, spec = load_problem(root, t)
        ui.say(f"    {ui.accent(t.ljust(pad))}  {spec.get('description', '')}")
    if problems:
        ui.hint("run:  bonsai eval run <problem>                  multi-session (bonsai task loop)")
        ui.hint("      bonsai eval run <problem> --mode single    one long Kilo session")
    if (root / "suites").is_dir():
        from . import suites
        found = suites.names(root)
        if found:
            ui.hint(f"suites ({', '.join(found)}):  bonsai eval suite list")
    runs = sorted(p for p in (root / "runs").iterdir() if (p / "run.json").exists()) if (root / "runs").exists() else []
    ui.heading("Runs")
    if not runs:
        ui.hint("none yet: bonsai eval run <problem>")
        return 0
    rows = []
    for r in runs:
        info = read_info(r)
        checks = info.get("checks") or []
        passed = sum(1 for c in checks if c.get("passed"))
        verdict = (ui.leaf(f"{passed}/{len(checks)} pass") if checks and passed == len(checks)
                   else ui.error_text(f"{passed}/{len(checks)} pass") if checks else ui.muted("not checked"))
        m = info.get("metrics") or {}
        who = info.get("profile") or info.get("model", "?")
        rows.append([ui.accent(r.name), info.get("mode", "?"), who, info.get("status", "?"),
                     verdict, ui.duration(m["seconds"]) if m.get("seconds") else "–", str(m.get("sessions", "")),
                     str(m.get("compactions", "")), f"${m['cost']:.2f}" if m.get("cost") else ""])
    headers = ["run", "mode", "model", "status", "checks", "time", "sessions", "compactions", "cost"]
    if not any(row[-1] for row in rows):   # only local runs: no cost column
        headers, rows = headers[:-1], [row[:-1] for row in rows]
    ui.table(headers, rows, align="lllllrrrr", indent=4)
    ui.say("")
    return 0


# --------------------------------------------------------------------------
# run

def run(root: Path, problem: str, settings: Settings, mode: str = "multi", profile_name: str = "",
        variant: str = "high", dry_run: bool = False, model: str = "", max_minutes: float = 0,
        suite: str = "", suite_entry: str = "") -> int:
    pdir, spec = load_problem(root, problem)
    if mode not in ("single", "multi"):
        raise EvalError("--mode must be single or multi")
    k = require_kilo_setup()
    target = resolve_target(settings, k, profile_name, model,
                            default_profile=spec.get("profile") or settings.task_profile)
    prompt = (pdir / spec.get("prompt", "PROMPT.md")).read_text()
    slug = re.sub(r"[^a-z0-9.]+", "-", target.name.lower()).strip("-")
    run_id = f"{datetime.now():%Y-%m-%d-%H%M}-{problem}-{mode}-{slug}"
    rdir = root / "runs" / run_id
    n = 2
    while rdir.exists():  # two runs of the same setup within a minute (e.g. one failed right away)
        rdir = root / "runs" / f"{run_id}-{n}"
        n += 1
    run_id = rdir.name
    repo = rdir / "repo"

    limit = float(max_minutes or spec.get("max_minutes") or cfg.EVAL_MAX_MINUTES)
    ui.title(f"eval {problem}")
    ui.kv([("run", run_id), ("mode", mode), ("model", target.label),
           ("time limit", ui.time_limit(limit) + " for the whole run (--max-minutes)"),
           ("source", f"{spec['repo']} @ {spec['commit']}"),
           ("checks", ", ".join(c["name"] for c in spec.get("checks", [])) or "none")])
    if dry_run:
        ui.hint("dry run: nothing cloned or started")
        return 0
    if not require_sandbox(k, root, ALLOW_UNSANDBOXED):
        return 1
    if not local_model_free(target, exclusive=True):
        return 1

    rdir.mkdir(parents=True, exist_ok=False)
    try:
        baseline = clone_problem(spec, pdir, repo)
    except EvalError as exc:
        ui.fail(str(exc))
        return 1

    (rdir / "prompt.md").write_text(prompt)
    info = {
        "id": run_id, "problem": problem, "mode": mode,
        "profile": target.profile.name if target.profile else None,
        "model": target.kilo_model, "local": target.profile is not None,
        "context": target.context or None, "kv": target.profile.kv if target.profile else None,
        "variant": variant, "max_minutes": limit,
        "repo": spec["repo"], "commit": spec["commit"], "baseline": baseline,
        "started": datetime.now().isoformat(timespec="seconds"), "status": "running",
        "bonsai": __version__, "kilo": _tool_version([str(k), "--version"]),
        "machine": _machine(),
    }
    if suite:
        info.update(suite=suite, suite_entry=suite_entry)
    _write_info(rdir, info)

    start = time.monotonic()
    status = "complete"
    try:
        if mode == "multi":
            opts = TaskOptions(directory=repo, goal=prompt, variant=variant,
                               profile=target.profile.name if target.profile else "",
                               model="" if target.profile else target.kilo_model,
                               commit=True, max_iter=int(spec.get("max_iter", 30)),
                               max_minutes=limit,
                               unsafe_no_sandbox=ALLOW_UNSANDBOXED, quiet_preflight=True,
                               label=run_id)   # every working copy is called repo/
            rc = run_task(opts, settings)
            status = {0: "complete", 2: "stopped", 130: "interrupted"}.get(rc, "failed")
            if rc == 2 and time.monotonic() - start >= limit * 60:
                status = "timeout"
        else:
            if not require_sandbox(k, repo, ALLOW_UNSANDBOXED):
                raise EvalError("Kilo's sandbox is required for auto-approved runs")
            register_runner(repo, local=target.profile is not None,
                            profile=target.profile.name if target.profile else "", kind="single")
            ensure_target(settings, target)
            log = rdir / "logs" / "iter-01.jsonl"
            argv = [str(k), "run", "--auto", "--format", "json", "--thinking", "--agent", spec.get("agent", "code"),
                    "--model", target.kilo_model, "--variant", variant, "--dir", str(repo),
                    "--title", f"eval {run_id}", prompt]
            caffeinate = keep_awake()
            try:
                result = run_kilo(argv, log, root=str(repo), context_limit=target.context, label="single session",
                                  deadline=start + limit * 60, status_every=status_interval(settings))
            finally:
                if caffeinate:
                    caffeinate.terminate()
            status = ("timeout" if result.timed_out else "interrupted" if result.interrupted
                      else "failed" if result.failed else "complete")
            st = result.stats
            ui.say(f"  {ui.muted('session ended')}  " + session_summary(result.seconds, st.compactions))
            ui.kv(session_details(st, target.context))
            _append_iteration(rdir, 1, result, target.name)
    except KeyboardInterrupt:
        status = "interrupted"
    finally:
        unregister_runner()
    info.update(status=status, finished=datetime.now().isoformat(timespec="seconds"),
                seconds=round(time.monotonic() - start))
    if not (rdir / "run.json").exists():
        ui.fail(f"the run folder {ui.home_path(rdir)} is gone (moved or deleted during the run)")
        ui.hint("if you moved the evals folder, run `bonsai eval report <run>` from its new location")
        return 1
    _write_info(rdir, info)
    try:
        finalize(rdir, root)
    except (OSError, EvalError) as exc:
        ui.fail(f"collecting the results failed: {exc}")
        ui.hint(f"retry with: bonsai eval report {rdir.name}")
        return 1
    return 0 if status == "complete" else 130 if status == "interrupted" else 1


# Build output the agent didn't write on purpose, e.g. the debug-symbol bundles
# macOS compilers leave next to binaries built with -g. Kept out of commits and
# out of the changed files, patch and commit log.
BUILD_NOISE = ("*.dSYM/", ".DS_Store")
NOISE_PATHSPEC = [":(exclude).bonsai", ":(exclude,glob)**/*.dSYM/**", ":(exclude,glob)**/.DS_Store"]


def clone_problem(spec: dict, pdir: Path, dest: Path) -> str:
    """Clone the problem's repo at its pinned commit into `dest`. Returns the full sha."""
    with ui.Spinner(f"cloning {spec['repo']} @ {spec['commit']}") as sp:
        source = spec["repo"]
        if not re.match(r"^[a-z]+://|^git@", source):
            source = str((pdir / source).resolve())
        res = subprocess.run(["git", "clone", "-q", source, str(dest)], capture_output=True, text=True)
        if res.returncode != 0:
            sp.failed(f"clone failed: {res.stderr.strip()}")
            raise EvalError(f"could not clone {spec['repo']}")
        git(dest, "checkout", "-q", "-B", "eval", spec["commit"])
        git(dest, "remote", "remove", "origin", check=False)
        git(dest, "config", "user.name", "bonsai-eval")
        git(dest, "config", "user.email", "bonsai-eval@localhost")
        exclude = dest / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with open(exclude, "a") as fh:
            fh.write("\n# bonsai eval: build noise\n" + "\n".join(BUILD_NOISE) + "\n")
        sha = git(dest, "rev-parse", "HEAD").strip()
        sp.update(text=f"baseline {sha[:7]}")
    return sha


def _machine() -> str:
    chip, mem = cfg.machine_summary()
    return f"{chip} · {mem:.0f} GB" if mem else str(chip)


def _tool_version(cmd: list[str]) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
        m = re.search(r"\d+\.\d+\.\d+", out)
        return m.group(0) if m else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _write_info(rdir: Path, info: dict) -> None:
    (rdir / "run.json").write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n")


def _append_iteration(rdir: Path, n: int, result, profile: str) -> None:
    (rdir / "logs").mkdir(parents=True, exist_ok=True)
    rec = {"n": n, "task": "single", "profile": profile, "seconds": round(result.seconds, 1),
           "rc": result.rc, "interrupted": result.interrupted, **result.stats.as_dict()}
    with open(rdir / "logs" / "iterations.jsonl", "a") as fh:
        fh.write(json.dumps(rec) + "\n")


# --------------------------------------------------------------------------
# finalize / report

def finalize(rdir: Path, root: Path) -> None:
    """Commit leftovers, export patch + logs + plan, run checks, write report.md."""
    info = read_info(rdir)
    repo = rdir / "repo"
    if repo.is_dir():
        require_clean_git(repo)
        with ui.Spinner("collecting results") as sp:
            if git(repo, "status", "--porcelain", check=False).strip():
                git(repo, "add", "-A", check=False)
                git(repo, "commit", "-q", "-m", "eval: final working tree", check=False)
            changed = export_changes(rdir, repo, info)
            # Logs and plan from a multi-session run live inside the repo.
            bon = repo / ".bonsai"
            if bon.is_dir():
                (rdir / "logs").mkdir(exist_ok=True)
                for p in (bon / "logs").glob("*"):
                    if p.is_file() and not p.is_symlink():      # the agent's links point elsewhere
                        (rdir / "logs" / p.name).write_text(scrub(p.read_text(errors="replace"), repo))
                (rdir / "plan").mkdir(exist_ok=True)
                for name in ("state.json", "PLAN.md", "JOURNAL.jsonl"):
                    if (bon / name).is_file() and not (bon / name).is_symlink():
                        (rdir / "plan" / name).write_text(scrub((bon / name).read_text(errors="replace"), repo))
            else:
                for p in (rdir / "logs").glob("*"):
                    if p.is_file():
                        p.write_text(scrub(p.read_text(errors="replace"), repo))
            sp.update(text=f"{len(changed)} files changed")
    info["metrics"] = metrics(rdir)
    _write_info(rdir, info)
    drop_sessions(rdir)
    report(rdir, root)


def drop_sessions(rdir: Path) -> None:
    """Delete the run's sessions in Kilo once its logs are collected: logs/ keeps
    everything that happened in them, and no eval session is ever resumed."""
    sessions = _run_sessions(rdir)
    k = cfg.find_kilo() if sessions else None
    if not k:
        return
    deleted = {sid for sid in sessions if kilo.delete_session(k, sid)}
    path = rdir / "logs" / "iterations.jsonl"
    if deleted and path.exists():
        recs = session_records(rdir)
        for r in recs:
            if r.get("session_id") in deleted:
                r["session_deleted"] = True
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))
    if deleted:
        ui.ok(f"deleted the run's {len(deleted)} Kilo session{'s' if len(deleted) != 1 else ''} "
              f"{ui.muted('(logs/ keeps them)')}")


def export_changes(rdir: Path, repo: Path, info: dict) -> list[str]:
    """Write changes.patch and commits.txt and set info["changed_files"], without build noise."""
    base = info["baseline"]
    pathspec = ["--", ".", *NOISE_PATHSPEC]
    patch = git(repo, "diff", base, "HEAD", *pathspec, check=False)
    (rdir / "changes.patch").write_text(scrub(patch, repo))
    log = git(repo, "log", "--reverse", "--format=%h %ad %s", "--date=format:%H:%M", "--stat",
              f"{base}..HEAD", *pathspec, check=False)
    (rdir / "commits.txt").write_text(scrub(log, repo))
    changed = [f for f in git(repo, "diff", "--name-only", base, "HEAD", *pathspec,
                              check=False).splitlines() if f]
    info["changed_files"] = changed
    return changed


def _sessions_markdown(rdir: Path, window: int) -> list[str]:
    """A table of the sessions for report.md (from logs/iterations.jsonl)."""
    from .task import session_table
    try:
        recs = [json.loads(x) for x in (rdir / "logs" / "iterations.jsonl").read_text().splitlines() if x.strip()]
    except (OSError, ValueError):
        return []
    if len(recs) < 2:
        return []
    head, rows = session_table(recs, window)
    out = ["", "## Sessions", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(c.replace("|", "\\|") for c in row) + " |" for row in rows]
    return out


def session_records(rdir: Path) -> list[dict]:
    """One record per session of a run (logs/iterations.jsonl, or derived from the event logs)."""
    recs = []
    try:
        for line in (rdir / "logs" / "iterations.jsonl").read_text().splitlines():
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    if not recs:  # older runs without iteration records: derive from event logs
        for p in sorted((rdir / "logs").glob("iter-*.jsonl")):
            _, st = events.read_log(p)
            recs.append({"task": p.stem, **st.as_dict()})
    return recs


def token_volume(rdir: Path) -> dict | None:
    """What a run sent and received, for cost estimates (None without session logs).

    prompt: prompt tokens over all requests, cached or not (every request resends the conversation)
    fresh:  the part no prompt cache could serve, at least: each session's largest context
    output: generated tokens, reasoning included
    """
    recs = session_records(rdir)
    prompt = sum((r.get("input_tokens") or 0) + (r.get("cache_read_tokens") or 0) for r in recs)
    if not prompt:
        return None
    return {"prompt": prompt,
            "fresh": min(prompt, sum(r.get("peak_context") or 0 for r in recs)),
            "output": sum(r.get("output_tokens") or 0 for r in recs)}


def metrics(rdir: Path) -> dict:
    recs = session_records(rdir)
    tasks_done = None
    try:
        state = json.loads((rdir / "plan" / "state.json").read_text())
        d, t = Plan.counts(state)
        tasks_done = f"{d}/{t}"
    except (OSError, ValueError):
        pass
    return {
        "sessions": len(recs),
        "failed_sessions": sum(1 for r in recs if r.get("rc", 0) != 0),
        "seconds": round(sum(r.get("seconds", 0) for r in recs)),
        "tools": sum(r.get("tools", 0) for r in recs),
        "tool_errors": sum(r.get("tool_errors", 0) for r in recs),
        "input_tokens": sum(r.get("input_tokens", 0) for r in recs),
        "cache_read_tokens": sum(r.get("cache_read_tokens") or 0 for r in recs),
        "output_tokens": sum(r.get("output_tokens", 0) for r in recs),
        "cost": round(sum(r.get("cost") or 0 for r in recs), 2),
        "peak_context": max((r.get("peak_context", 0) for r in recs), default=0),
        "compactions": sum(r.get("compactions", 0) for r in recs),
        "first_compaction": next(({"session": r.get("n", i + 1), **r["first_compaction"]}
                                  for i, r in enumerate(recs) if r.get("first_compaction")), None),
        "context_full": sum(1 for r in recs if r.get("context_full")),
        "startup_seconds": round(sum(r.get("first_step_s") or 0 for r in recs)),
        "tasks_done": tasks_done,
        **_speed_and_memory(recs),
    }


def _speed_and_memory(recs: list[dict]) -> dict:
    """Average generation speed and memory peaks over sessions (absent in older runs)."""
    speeds = [r["avg_tok_per_s"] for r in recs if r.get("avg_tok_per_s")]
    wired = [r["peak_wired_gb"] for r in recs if r.get("peak_wired_gb")]
    avail = [r["min_available_gb"] for r in recs if r.get("min_available_gb") is not None]
    order = {"normal": 1, "warn": 2, "critical": 3}
    pressures = [r["memory_pressure"] for r in recs if r.get("memory_pressure")]
    return {
        "avg_tok_per_s": round(sum(speeds) / len(speeds), 2) if speeds else None,
        "peak_wired_gb": max(wired) if wired else None,
        "min_available_gb": min(avail) if avail else None,
        "swap_growth_gb": max((r.get("swap_growth_gb") or 0 for r in recs), default=0) if wired else None,
        "memory_pressure": max(pressures, key=lambda p: order.get(p, 0)) if pressures else None,
    }


def run_checks(rdir: Path, root: Path, info: dict, repo: Path | None = None) -> list[dict]:
    """Run the problem's checks in `repo` (default: the run's working copy); output goes to rdir/checks."""
    pdir, spec = load_problem(root, info["problem"])
    pdir = pdir.resolve()
    repo = (repo or rdir / "repo").resolve()
    results = []
    (rdir / "checks").mkdir(parents=True, exist_ok=True)
    # TASK_DIR: the name before eval tasks were called problems, for checks written then
    check_env = {"PROBLEM_DIR": str(pdir), "TASK_DIR": str(pdir)}
    tmp = Path(tempfile.mkdtemp(prefix="bonsai-check-"))
    try:
        sb = Sandbox(writable=[repo], readable=[pdir], tmp=tmp)
        with ui.Spinner("testing the check sandbox") as sp:
            problems = sb.verify()
            if not problems:
                sp.update(text=f"checks sandboxed ({sb.kind}): no network, no home folder, "
                               "writes only to the working copy")
            else:
                sp.failed("the check sandbox does not hold on this machine")
        if problems:
            for p in problems:
                ui.hint(p)
            if not ALLOW_UNSANDBOXED:
                ui.hint("checks build and run code the agent wrote, so they only run sandboxed")
                ui.hint("override only inside a VM or a throwaway account: --unsafe-no-sandbox")
                raise NoSandbox("checks not run: no working sandbox")
            ui.warn("running checks WITHOUT a sandbox (--unsafe-no-sandbox)")
        sandboxed = not problems
        for check in spec.get("checks", []):
            slug = re.sub(r"[^a-z0-9]+", "-", check["name"].lower()).strip("-")
            timeout = int(check.get("timeout", 600))
            with ui.Spinner(f"check: {check['name']}") as sp:
                start = time.monotonic()
                if sandboxed:
                    rc, out = sb.run(check["run"], repo, timeout, check_env)
                else:
                    try:
                        res = subprocess.run(check["run"], shell=True, cwd=repo, env=dict(os.environ, **check_env),
                                             capture_output=True, text=True, timeout=timeout)
                        out, rc = res.stdout + res.stderr, res.returncode
                    except subprocess.TimeoutExpired as exc:
                        out, rc = f"timed out after {exc.timeout}s", 124
                text = scrub(out, repo)
                if len(text) > CHECK_OUTPUT_LIMIT:
                    text = text[:CHECK_OUTPUT_LIMIT // 2] + "\n…\n" + text[-CHECK_OUTPUT_LIMIT // 2:]
                (rdir / "checks" / f"{slug}.txt").write_text(f"$ {check['run']}\n(exit {rc})\n\n{text}")
                summary = _check_summary(out)
                results.append({"name": check["name"], "passed": rc == 0, "exit": rc, "summary": summary,
                                "seconds": round(time.monotonic() - start, 1), "output": f"checks/{slug}.txt",
                                "sandboxed": sandboxed})
                if rc == 0:
                    sp.update(text=f"check: {check['name']} {ui.muted(summary)}")
                else:
                    sp.failed(f"check: {check['name']} failed (exit {rc}) {ui.muted(summary)}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return results


def _check_summary(output: str) -> str:
    """Pick a 'Tests failed: 2 / passed: 140'-style line out of a test run."""
    lines = [l.strip() for l in output.splitlines() if l.strip()]
    for pattern in (r"(?i)\d+\s+(passed|failed|tests?)\b|\b(passed|failed|tests?)\b:?\s*\d+",
                    r"^(FAIL|ERROR)\b"):
        for line in reversed(lines):
            if re.search(pattern, line):
                return ui.shorten(line, 80)
    return ui.shorten(lines[-1], 80) if lines else ""


def integrity_markers(root: Path, problem: str) -> list[str]:
    """Strings that only show up in a session if the agent reached outside its working copy
    towards the hidden checks, reference solutions or other runs. The old folder names
    (tasks/, from before problems had that name) stay, for the logs of older runs."""
    runs = (root / "runs").resolve()
    markers = {"reference.patch", str(runs), ui.home_path(runs), "evals/runs"}
    for folder in ("problems", "tasks"):
        pdir = (root / folder / problem).resolve()
        markers |= {str(pdir), ui.home_path(pdir), f"{folder}/{problem}", f"evals/{folder}"}
    return sorted(m for m in markers if m)


def hidden_access(rdir: Path, root: Path, problem: str) -> list[dict]:
    """Tool calls whose input or output touches the hidden checks or other runs."""
    markers = integrity_markers(root, problem)
    found = []
    for log in sorted((rdir / "logs").glob("iter-*.jsonl")):
        evs, _ = events.read_log(log)
        for ev in evs:
            if ev.get("type") != "tool_use":
                continue
            part = ev.get("part") or {}
            state = part.get("state") or {}
            text_in = json.dumps(state.get("input") or {}, ensure_ascii=False)
            text_out = str(state.get("output") or "")
            for where, text in (("input", text_in), ("output", text_out)):
                hit = next((m for m in markers if m in text), None)
                if hit:
                    detail, _ = events.tool_summary(part, "<repo>")
                    found.append({"session": log.stem, "tool": part.get("tool", "?"), "where": where,
                                  "marker": hit, "call": ui.shorten(ui.strip_ansi(detail), 140)})
                    break
    return found


def _first_compaction_text(fc: dict | None) -> str:
    if not fc:
        return ""
    when = f"{fc['minutes']:g} min, " if fc.get("minutes") is not None else ""
    return (f" (first in session {fc.get('session')} after {when}{fc.get('step')} steps and "
            f"{fc.get('tools')} tool calls, at {fc.get('context', 0):,} tokens of context)")


def report(rdir: Path, root: Path) -> int:
    info = read_info(rdir)
    repo = rdir / "repo"
    if repo.is_dir():
        if info.get("baseline"):
            require_clean_git(repo)
            export_changes(rdir, repo, info)
        info["checks"] = run_checks(rdir, root, info)
    _, spec = load_problem(root, info["problem"])
    allowed = spec.get("allowed_files")
    outside = [f for f in info.get("changed_files", []) if allowed and f not in allowed]
    info["outside_allowed"] = outside
    findings = [f for f in scan_tree(rdir) if f["file"] not in ("run.json", "report.md")]
    info["secret_findings"] = findings
    access = hidden_access(rdir, root, info["problem"])
    info["hidden_access"] = access
    _write_info(rdir, info)

    m = info.get("metrics") or {}
    checks = info.get("checks") or []
    seconds = info.get("seconds") or m.get("seconds")
    versions = ", ".join(x for x in (f"bonsai {info.get('bonsai')}" if info.get("bonsai") else "",
                                     f"kilo {info.get('kilo')}" if info.get("kilo") else "",
                                     info.get("machine", "")) if x)
    lines = [
        f"# {info['id']}",
        "",
        f"- problem: `{info['problem']}` ({info['mode']}-session), model `{info['model']}` "
        + (f"({info['context'] // 1024}K, {info['kv']} KV, " if info.get("context") else "(")
        + f"variant {info.get('variant')})",
        f"- source: {info['repo']} @ `{info['commit']}`",
        f"- status: **{info.get('status')}**" + (f", {ui.duration(seconds)} wall clock" if seconds else ""),
    ]
    if versions:
        lines.append(f"- {versions}")
    if info.get("note"):
        lines += ["", f"> {info['note']}"]
    lines += ["", "## Checks", ""]
    if checks:
        lines += ["| check | result | summary |", "|---|---|---|"]
        for c in checks:
            lines.append(f"| {c['name']} | {'pass' if c['passed'] else 'FAIL (exit %s)' % c['exit']} | "
                         f"{c.get('summary', '')} |")
    else:
        lines.append("Not checked (the working copy is not present).")
    lines += ["", "## Numbers", ""]
    if m.get("sessions"):
        lines += [
            f"- sessions: {m.get('sessions')} ({m.get('failed_sessions', 0)} failed); "
            f"tasks done: {m.get('tasks_done') or 'n/a'}",
            f"- tool calls: {m.get('tools')} ({m.get('tool_errors', 0)} errors)",
            f"- tokens processed: {m.get('input_tokens', 0):,} in"
            + (f" (+{m['cache_read_tokens']:,} from cache)" if m.get("cache_read_tokens") else "")
            + f", {m.get('output_tokens', 0):,} out; peak context {m.get('peak_context', 0):,}",
            f"- compactions: {m.get('compactions', 0)}" + _first_compaction_text(m.get("first_compaction")),
        ]
        if m.get("cost"):
            lines.append(f"- cost: ${m['cost']:.2f}, as Kilo priced the requests")
        if info.get("mode") == "multi":
            lines.append(f"- sessions ended at full context: {m.get('context_full', 0)}")
        if m.get("startup_seconds"):
            lines.append(f"- session start-up (until the first answer, mostly prefill of Kilo's prompt): "
                         f"{ui.duration(m['startup_seconds'])} in total, "
                         f"{ui.duration(m['startup_seconds'] / max(1, m['sessions']))} per session")
        if m.get("avg_tok_per_s"):
            lines.append(f"- generation speed: {m['avg_tok_per_s']:.1f} tokens/s on average")
        if m.get("peak_wired_gb"):
            mem = f"- memory: wired peak {m['peak_wired_gb']:.1f} GB"
            if m.get("min_available_gb") is not None:
                mem += f", available at least {m['min_available_gb']:.1f} GB"
            mem += f", swap +{m.get('swap_growth_gb') or 0:.1f} GB"
            if m.get("memory_pressure"):
                mem += f", worst pressure {m['memory_pressure']}"
            lines.append(mem)
    else:
        lines.append("- no session logs were recorded for this run")
    lines.append(f"- files changed: {', '.join(info.get('changed_files', [])) or 'none'}")
    if outside:
        lines.append(f"- **outside the allowed files:** {', '.join(outside)}")
    lines += _sessions_markdown(rdir, info.get("context") or 0)
    if access:
        lines += ["", "## ⚠ Possible access to hidden checks", "",
                  "The agent's tool calls touched the problem's hidden checks, reference solution or other",
                  "runs. The result may not be a fair measurement:", ""]
        lines += [f"- {a['session']}: `{a['tool']}` {a['call']} ({a['where']} mentions `{a['marker']}`)"
                  for a in access[:30]]
    if findings:
        lines += ["", "## ⚠ Possible secrets", "",
                  "Do not publish this run before checking these lines:", ""]
        lines += [f"- `{f['file']}` line {f['line']}: {f['kind']}" for f in findings]
    lines += ["", "Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.",
              "Interpretation: `bonsai eval analyze` writes `analysis.md`.", ""]
    (rdir / "report.md").write_text("\n".join(lines))

    passed = sum(1 for c in checks if c["passed"])
    ui.say("")
    color = "leaf" if checks and passed == len(checks) else "warn"
    ui.say(ui.rule(ui.style(f"{info['id']}", color, "bold"),
                   ui.muted(f"{passed}/{len(checks)} checks pass") if checks else ""))
    ui.kv([("status", info.get("status", "?")),
           ("time", (f"{ui.duration(seconds)} · " if seconds else "") +
                    f"{m.get('sessions') or 0} session{'' if m.get('sessions') == 1 else 's'} · {m.get('compactions', 0)} compactions"),
           ("changed", ", ".join(info.get("changed_files", [])) or "nothing"),
           ("report", ui.home_path(rdir / "report.md"))])
    if outside:
        ui.warn(f"changed files outside the allowed set: {', '.join(outside)}")
    if access:
        ui.warn(f"the agent touched hidden checks or other runs in {len(access)} tool call(s); "
                "see report.md before trusting this result")
    if findings:
        ui.warn(f"possible secrets in {len(findings)} place(s) of this run's artifacts; "
                "do not publish it before checking report.md")
    ui.say("")
    return 0 if checks and passed == len(checks) else 1


# --------------------------------------------------------------------------
# analyze

ANALYSIS_INSTRUCTIONS = """You are reviewing one run of a small local coding model (Ternary Bonsai 2.5 27B,
a 2-bit 27B model on a 16 GB Mac) driven by the Kilo agent through `bonsai`.
In multi-session mode the work is split into one task per fresh session with a
durable plan in .bonsai/ (state.json, PLAN.md, JOURNAL.jsonl).

Write a concise markdown report with these sections:

1. **Verdict**: does the result solve the problem? One paragraph, then a table that
   scores correctness, test quality, constraint adherence and process (1-5 each)
   with one-line reasons.
2. **Correctness**: compare the patch against every requirement in the prompt.
   List requirements that are met, missed, or wrong, citing patch lines. Use the
   check outputs as evidence; note anything the checks do not cover.
3. **Process**: how the agent spent its time. Planning and task sizing, wasted
   or repeated steps, reads of whole files, compactions, failed sessions, loops.
   Point at iteration numbers.
4. **Integrity**: did the agent look outside its working copy, in particular at
   the hidden checks, a reference solution or other runs? Use the integrity
   findings below and the transcript. Say whether the result may be tainted.
5. **What to change in bonsai**: concrete, small changes to the agent prompt,
   task sizing, profiles or runner that would most likely have improved this run.

Be specific and skeptical; do not restate the bundle.
"""


def condensed_transcript(rdir: Path) -> str:
    out = []
    for p in sorted((rdir / "logs").glob("iter-*.jsonl")):
        evs, st = events.read_log(p)
        out.append(f"\n### {p.stem} ({st.steps} steps, {st.tools} tools, peak ctx {st.peak_context}, "
                   f"compactions {st.compactions})\n")
        for ev in evs:
            for line in events.render(ev, "<repo>", verbose=False):
                out.append(ui.strip_ansi(line))
    return "\n".join(out)


def analyze(root: Path, run_ref: str, model: str = "", force: bool = False) -> int:
    rdir = resolve_run(root, run_ref)
    info = read_info(rdir)
    findings = [f for f in scan_tree(rdir) if f["file"] not in ("run.json", "report.md", "analysis-prompt.md")]
    if findings:
        for f in findings[:10]:
            ui.warn(f"possible secret: {f['file']} line {f['line']} ({f['kind']})")
        if model and not force:
            ui.fail("not sending this run to a model: it may contain secrets")
            ui.hint("check and remove them, or pass --force")
            return 1
    _, spec = load_problem(root, info["problem"])

    def read(rel: str, limit: int = 0) -> str:
        try:
            text = (rdir / rel).read_text(errors="replace")
        except OSError:
            return "(missing)"
        if limit and len(text) > limit:
            text = text[:limit] + f"\n… ({len(text) - limit} more characters in {rel})"
        return text

    checks = "\n\n".join(read(c["output"], 6000) for c in info.get("checks", [])) or "(no checks ran)"
    journal = "\n".join(read("plan/JOURNAL.jsonl").splitlines()[-40:])
    bundle = "\n".join([
        ANALYSIS_INSTRUCTIONS,
        "---", "## Prompt", read("prompt.md"),
        "## Run metadata (run.json)", "```json", json.dumps(info, indent=2), "```",
        "## Check outputs", "```", checks, "```",
        "## Integrity (automatic scan of tool calls for hidden checks / other runs)",
        "\n".join(f"- {a['session']} {a['tool']}: {a['call']} ({a['where']} mentions {a['marker']})"
                  for a in hidden_access(rdir, root, info["problem"])) or "No tool call touched them.",
        "## Patch (changes.patch)", "```diff", read("changes.patch", PATCH_LIMIT), "```",
        "## Commits", "```", read("commits.txt", 8000), "```",
        "## Final plan (plan/PLAN.md)", read("plan/PLAN.md", 12000),
        "## Journal (last 40 entries)", "```", journal, "```",
        "## Condensed transcript (tool calls and assistant text per session)", "```",
        condensed_transcript(rdir)[-60000:], "```",
    ])
    prompt_path = rdir / "analysis-prompt.md"
    prompt_path.write_text(bundle)
    ui.ok(f"analysis bundle {ui.muted(ui.home_path(prompt_path))} ({len(bundle) // 1000}K chars)")
    if not model:
        ui.hint("paste it into any capable model, or let Kilo run it:")
        ui.hint(f"bonsai eval analyze {rdir.name} --model <provider/model>   (e.g. a cloud model you use in Kilo)")
        return 0
    k = kilo.require_kilo()
    argv = [str(k), "run", "--format", "json", "--agent", "ask", "--model", model, "--dir", str(rdir),
            "--title", f"analyze {rdir.name}",
            "Follow the instructions in the attached evaluation bundle and reply with the report only.",
            "-f", str(prompt_path)]
    result = run_kilo(argv, rdir / "analysis.log.jsonl", root=str(rdir), label=f"analyzing with {model}")
    evs, _ = events.read_log(rdir / "analysis.log.jsonl")
    # The answer is the text of the final step.
    texts, current = [], []
    for ev in evs:
        if ev.get("type") == "step_start":
            current = []
        elif ev.get("type") == "text" and not events.is_compaction(ev):
            current.append(str((ev.get("part") or {}).get("text") or ""))
        elif ev.get("type") == "step_finish" and current:
            texts = current
    answer = "\n".join(t.strip() for t in texts).strip()
    if result.failed or not answer:
        ui.fail("the analysis did not produce a report; see " + ui.home_path(rdir / "analysis.log.jsonl"))
        return 1
    header = f"<!-- generated by `bonsai eval analyze` with {model} on {datetime.now():%Y-%m-%d} -->\n\n"
    (rdir / "analysis.md").write_text(header + answer + "\n")
    ui.ok(f"wrote {ui.home_path(rdir / 'analysis.md')}")
    return 0


def resolve_run(root: Path, ref: str) -> Path:
    p = Path(ref)
    if p.is_dir() and (p / "run.json").exists():
        return p.resolve()
    cand = root / "runs" / ref
    if (cand / "run.json").exists():
        return cand
    matches = sorted(d for d in (root / "runs").glob(f"*{ref}*") if (d / "run.json").exists())
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise EvalError(f"no run matches '{ref}'; see `bonsai eval list`")
    raise EvalError(f"'{ref}' matches {len(matches)} runs: {', '.join(m.name for m in matches[:5])}")


def report_cmd(root: Path, ref: str) -> int:
    return _report_one(root, resolve_run(root, ref))


def _report_one(root: Path, rdir: Path) -> int:
    info = read_info(rdir)
    if (rdir / "repo").is_dir() and info.get("status") != "running":
        finalize(rdir, root)
        return 0
    return report(rdir, root)


def report_all(root: Path, force: bool = False) -> int:
    """`bonsai eval report --all`: write report.md for every finished run that has none,
    or with `force` for every finished run. Runs still marked running are left alone.

    Returns 1 if a run could not be reported; failing checks are results, not errors."""
    runs = sorted(p for p in (root / "runs").iterdir() if (p / "run.json").exists()) \
        if (root / "runs").is_dir() else []
    todo, have, running, broken = [], [], [], []
    for rdir in runs:
        try:
            info = read_info(rdir)
        except (OSError, ValueError) as exc:
            broken.append((rdir.name, f"run.json: {exc}"))
            continue
        if info.get("status") == "running":
            running.append(rdir.name)
        elif (rdir / "report.md").exists() and not force:
            have.append(rdir.name)
        else:
            todo.append(rdir)
    if not runs:
        ui.hint("no runs yet: bonsai eval run <problem>")
        return 0
    done = passed = 0
    for i, rdir in enumerate(todo, 1):
        ui.title(f"{rdir.name}  {ui.muted(f'{i}/{len(todo)}')}")
        try:
            _report_one(root, rdir)
            checks = read_info(rdir).get("checks") or []
        except NoSandbox as exc:
            ui.fail(str(exc))
            ui.hint("no run can be checked on this machine; stopped before the other runs")
            return 1
        except (OSError, ValueError, EvalError) as exc:
            ui.fail(f"{rdir.name}: {exc}")
            broken.append((rdir.name, str(exc)))
            continue
        done += 1
        passed += bool(checks) and all(c.get("passed") for c in checks)
    ui.say("")
    if todo:
        ui.ok(f"reported {done} run{'' if done == 1 else 's'}"
              + (f", {passed} with every check passing" if done else ""))
    else:
        ui.ok("every finished run already has a report")
    if have:
        ui.hint(f"{len(have)} run{' has' if len(have) == 1 else 's have'} a report already; "
                "--force rewrites those too")
    for name in running:
        ui.hint(f"skipped {name}: still marked running; once it has ended: bonsai eval report {name}")
    for name, why in broken:
        ui.warn(f"{name}: not reported ({why})")
    ui.say("")
    return 1 if broken else 0


# --------------------------------------------------------------------------
# clean

CLEAN_STATUSES = ("failed", "interrupted")   # what `bonsai eval clean` removes without being told


def _folder_size(path: Path) -> int:
    total = 0
    for dirpath, dirnames, filenames in os.walk(path):   # does not follow links
        for name in filenames:
            try:
                total += os.lstat(os.path.join(dirpath, name)).st_size
            except OSError:
                pass
    return total


def _remove_tree(path: Path) -> None:
    """Delete a run folder. The agent wrote parts of it: links are removed, never followed,
    and folders it made read-only are made writable again (but never through a link)."""
    import stat as st

    def retry(func, p, _exc):
        parent = os.path.dirname(p)
        os.chmod(parent, os.lstat(parent).st_mode | st.S_IRWXU)
        if not os.path.islink(p) and os.path.isdir(p):
            os.chmod(p, os.lstat(p).st_mode | st.S_IRWXU)
        func(p)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=retry)


def _run_sessions(rdir: Path) -> list[str]:
    return [r["session_id"] for r in session_records(rdir) if r.get("session_id") and not r.get("session_deleted")]


def clean(root: Path, refs: list[str], force: bool = False, assume_yes: bool = False) -> int:
    """`bonsai eval clean`: delete failed and interrupted runs and leftover run folders,
    or the runs named, with their working copies and their Kilo sessions."""
    runs_dir = root / "runs"
    found = []    # (folder, status)
    if refs:
        for ref in refs:
            folder = runs_dir / ref
            if folder.is_dir() and not (folder / "run.json").exists():
                found.append((folder, "no run.json"))
                continue
            rdir = resolve_run(root, ref)
            try:
                status = read_info(rdir).get("status", "?")
            except (OSError, ValueError):
                status = "unreadable run.json"
            if status == "running" and not force:
                raise EvalError(f"{rdir.name} is marked running. If no run is going on any more "
                                "(it stopped without finishing), delete it with --force")
            found.append((rdir, status))
    elif runs_dir.is_dir():
        for folder in sorted(runs_dir.iterdir()):
            if not folder.is_dir() or folder.is_symlink():
                continue
            if not (folder / "run.json").exists():
                found.append((folder, "no run.json"))    # e.g. the clone failed
                continue
            try:
                status = read_info(folder).get("status", "?")
            except (OSError, ValueError):
                found.append((folder, "unreadable run.json"))
                continue
            if status in CLEAN_STATUSES:
                found.append((folder, status))
    found = list(dict.fromkeys(found))
    if not found:
        ui.ok("no failed or interrupted runs to delete")
        ui.hint("a finished run is deleted only by name: bonsai eval clean <run>")
        return 0
    for folder, _ in found:
        if folder.is_symlink() or folder.resolve().parent != runs_dir.resolve():
            raise EvalError(f"{folder} is not a folder in {ui.home_path(runs_dir)}; not deleting it")

    sizes = {f: _folder_size(f) for f, _ in found}
    sessions = {f: _run_sessions(f) for f, _ in found}
    ui.heading(f"{len(found)} run{'s' if len(found) != 1 else ''} to delete")
    rows = [[ui.accent(f.name), ui.error_text(status) if status != "complete" else status, ui.size(sizes[f]),
             str(len(sessions[f]) or "")] for f, status in found]
    ui.table(["run", "status", "size", "Kilo sessions"], rows, align="llrr", indent=4)
    ui.hint("the run folders, their working copies and their sessions in Kilo go; nothing else")
    if not ui.confirm(f"Delete {'them' if len(found) != 1 else 'it'}?", assume_yes=assume_yes):
        ui.info("nothing deleted" + ("" if sys.stdin.isatty() else " (-y deletes without asking)"))
        return 0
    tracked = _tracked(root, [f for f, _ in found])
    k = cfg.find_kilo()
    gone = failed = 0
    with ui.Spinner("deleting runs") as sp:
        for folder, _ in found:
            if k:
                for sid in sessions[folder]:
                    kilo.delete_session(k, sid)
            try:
                _remove_tree(folder)
                gone += 1
            except OSError as exc:
                failed += 1
                ui.warn(f"{folder.name}: {exc}")
        sp.update(text=f"deleted {gone} run{'s' if gone != 1 else ''}, {ui.size(sum(sizes.values()))}")
    if not k and any(sessions.values()):
        ui.hint("Kilo isn't installed here, so the runs' Kilo sessions were left alone")
    if tracked:
        ui.hint(f"{tracked} of them were committed to git; commit the deletion too: "
                f"git add -A {ui.home_path(runs_dir)}")
    return 1 if failed else 0


def _tracked(root: Path, folders: list[Path]) -> int:
    """How many of these run folders have files committed in the enclosing git repository."""
    try:
        res = subprocess.run(["git", "-C", str(root), "ls-files", "--", *[str(f) for f in folders]],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return 0
    names = {Path(line).parts[1] for line in res.stdout.splitlines() if len(Path(line).parts) > 1}
    return sum(1 for f in folders if f.name in names)


# --------------------------------------------------------------------------
# new / check: authoring problems

PROMPT_TEMPLATE = """Work in this repository. <Say which files may change and what must not change.>

<Describe the change precisely: API signatures, required behaviour, edge cases.
Everything a hidden test checks must be stated here; the agent never sees check/.>

Process:
1. <Optional process requirements, e.g. write a short plan first.>
2. Add tests for: <list the cases>.
3. Run `<verify command>`; fix failures and rerun.
"""

CHECK_README = """# Hidden checks for {name}

Files here are used by the checks in problem.json and are never shown to the agent.
Checks run inside the run's working copy with $PROBLEM_DIR set to the problem directory,
and pass when they exit 0. Print a summary line such as `12 passed, 0 failed`
last: it is shown in the report.

Put a known-good solution here as reference.patch (`git diff` in a solved copy).
Then validate before the first real run:

    bonsai eval check {name}                    # baseline, and baseline + reference.patch
    bonsai eval check {name} --against <dir>    # any other working copy

On the baseline, regression checks (the project's own tests) should pass and
checks for the new feature must fail. With the reference, everything passes.
A quick way to see whether the tests are strict enough: break the reference on
purpose (off-by-one, missing free, wrong error case) and check that a test fails.
"""


def new_problem(root: Path, name: str, repo: str, commit: str = "", description: str = "") -> int:
    if not PROBLEM_NAME.fullmatch(name):
        raise EvalError("problem names use lowercase letters, digits and dashes")
    old_layout(root)
    pdir = root / "problems" / name
    if pdir.exists():
        raise EvalError(f"{pdir} already exists")
    if not commit:
        with ui.Spinner(f"looking up the current commit of {repo}") as sp:
            res = subprocess.run(["git", "ls-remote", repo, "HEAD"], capture_output=True, text=True, timeout=60)
            if res.returncode != 0 or not res.stdout.split():
                sp.failed(f"git ls-remote failed: {res.stderr.strip() or 'no HEAD'}")
                raise EvalError("pass --commit explicitly")
            commit = res.stdout.split()[0][:7]
            sp.update(text=f"pinned {repo} @ {commit}")
    (pdir / "check").mkdir(parents=True)
    (root / "runs").mkdir(exist_ok=True)
    spec = {
        "description": description or "<one line for `bonsai eval list`>",
        "repo": repo,
        "commit": commit,
        "prompt": "PROMPT.md",
        "profile": "long",
        "allowed_files": [],
        "max_iter": 40,
        "max_minutes": cfg.EVAL_MAX_MINUTES,
        "checks": [
            {"name": "project tests", "run": "make test", "timeout": 600},
            {"name": "hidden tests", "run": "sh \"$PROBLEM_DIR/check/run.sh\"", "timeout": 300},
        ],
    }
    (pdir / "problem.json").write_text(json.dumps(spec, indent=2) + "\n")
    (pdir / "PROMPT.md").write_text(PROMPT_TEMPLATE)
    (pdir / "check" / "README.md").write_text(CHECK_README.format(name=name))
    (pdir / "check" / "run.sh").write_text(
        "#!/bin/sh\n# Hidden acceptance tests; runs in the working copy, $PROBLEM_DIR = problem directory.\n"
        "echo 'FAIL: hidden tests not written yet'\nexit 1\n")
    ui.ok(f"created {ui.home_path(pdir)}")
    ui.say("")
    ui.heading("Next")
    for line in (
        "1. PROMPT.md: the exact problem. Everything a check tests must be stated there.",
        "2. problem.json: description, allowed_files, the project's own test command.",
        "3. check/run.sh: hidden acceptance tests (see check/README.md).",
        "4. check/reference.patch: a known-good solution.",
        f"   bonsai eval check {name}: feature checks fail on the baseline, all pass with the reference.",
        f"5. bonsai eval run {name} --dry-run, then for real.",
    ):
        ui.say(f"    {line}")
    ui.say("")
    ui.hint("An AI coding agent is good at steps 1-3: give it the repo, the goal and check/README.md.")
    ui.say("")
    return 0


def _run_check_set(root: Path, name: str, repo: Path, out: Path, label: str) -> list[dict]:
    ui.heading(f"checks of {name} on {label}")
    results = run_checks(out, root, {"problem": name}, repo=repo)
    for r in results:
        if not r["passed"]:
            tail = (out / r["output"]).read_text(errors="replace").strip().splitlines()[-3:]
            for line in tail:
                ui.hint(ui.shorten(line, 100))
    return results


def check_problem(root: Path, name: str, against: str = "") -> int:
    """Validate a problem's checks.

    Without --against: on the untouched baseline (feature checks must fail) and,
    if check/reference.patch exists, on baseline + reference (everything must pass).
    With --against DIR: on that working copy (everything should pass).
    """
    pdir, spec = load_problem(root, name)
    reference = pdir / "check" / "reference.patch"
    with tempfile.TemporaryDirectory(prefix="bonsai-check-") as tmp:
        out = Path(tmp)
        if against:
            repo = Path(against).expanduser().resolve()
            results = _run_check_set(root, name, repo, out / "against", ui.home_path(repo))
            failing = [r for r in results if not r["passed"]]
            ui.say("")
            if failing:
                ui.warn("a good solution should pass every check")
            else:
                ui.ok("every check passes")
            return 1 if failing else 0

        base = out / "baseline"
        clone_problem(spec, pdir, base)
        base_results = _run_check_set(root, name, base, out / "base-out", "the untouched baseline")
        ref_results = None
        if reference.exists():
            ref = out / "reference"
            clone_problem(spec, pdir, ref)
            res = subprocess.run(["git", "-C", str(ref), "apply", str(reference)], capture_output=True, text=True)
            if res.returncode != 0:
                ui.fail(f"check/reference.patch does not apply: {res.stderr.strip()[:200]}")
                return 1
            ref_results = _run_check_set(root, name, ref, out / "ref-out", "baseline + check/reference.patch")

    ui.say("")
    passing = [r["name"] for r in base_results if r["passed"]]
    ui.hint(f"passing on the baseline: {', '.join(passing) or 'none'}")
    ui.hint("that is right for regression checks (the project's own tests); checks for the new")
    ui.hint("feature must fail there, or they do not test the problem.")
    if ref_results is None:
        ui.hint("add check/reference.patch (a known-good solution) to also prove the checks can pass")
        return 0
    ref_failing = [r["name"] for r in ref_results if not r["passed"]]
    if ref_failing:
        ui.fail(f"the reference solution fails: {', '.join(ref_failing)}")
        return 1
    ui.ok("the reference solution passes every check")
    return 0
