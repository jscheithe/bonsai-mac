"""`bonsai eval run`: clone the problem, let the agent work, then collect everything.

In multi mode the run is the `bonsai task` loop (task.run_task); in single mode one
long agent session (session.run_session). Afterwards finalize() commits what's left,
exports the patch, logs and plan without machine-specific paths, and writes the report.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

from .. import __version__, runners, server, ui
from .. import config as cfg
from .. import harness as harnesses
from ..config import Settings
from ..preflight import ensure_target, is_local, memory_notes, resolve_target
from ..proc import keep_awake
from ..session import log_event, run_session, status_interval, tool_limit
from ..summary import session_details, session_summary
from ..task import ContextGuard, MemoryGuard, TaskOptions, run_task
from .collection import BUILD_NOISE, BUILD_NOISE_FILES, EvalError, _write_info, git, load_problem
from .report import finalize


MODEL_SLUG_MAX = 28   # run ids stay readable: <date>-<time>-<machine>-<problem>-<mode>-<model>[-<profile>]


def run(root: Path, problem: str, settings: Settings, mode: str = "multi", profile_name: str = "",
        variant: str = "high", dry_run: bool = False, model: str = "", max_minutes: float = 0,
        suite: str = "", suite_entry: str = "", suite_run: str = "", unsafe: bool = False,
        harness: str = "", verbose: bool = False, no_compact: bool = False) -> int:
    """One run of `problem`. `unsafe`: without the harness sandbox and the check sandbox.
    `no_compact` (single mode): end the session at a full context instead of compacting, so a
    run stops for its window and the time limit can be generous."""
    pdir, spec = load_problem(root, problem)
    if mode not in ("single", "multi"):
        raise EvalError("--mode must be single or multi")
    if no_compact and mode != "single":
        raise EvalError("--no-compact is for --mode single: task sessions never compact")
    try:
        h = harnesses.choose(harness, settings, local=is_local(settings, model))
    except harnesses.HarnessError as exc:
        raise EvalError(str(exc)) from None
    harness = h.name
    h.require()
    k = cfg.find_kilo()
    target = resolve_target(settings, k, profile_name, model,
                            default_profile=spec.get("profile") or settings.task_profile_for(harness))
    if h.supports(target):
        raise EvalError(h.supports(target))
    prompt = (pdir / spec.get("prompt", "PROMPT.md")).read_text()
    # A local run: model and profile ("qwen4-fast", "bonsai-fast"); else the cloud model's id.
    slug = target.profile.slug if target.profile else re.sub(r"[^a-z0-9.]+", "-", target.name.lower()).strip("-")
    if len(slug) > MODEL_SLUG_MAX and not target.profile:   # openrouter/vendor/model-…: the model's own name
        slug = re.sub(r"[^a-z0-9.]+", "-", target.name.lower().rsplit("/", 1)[-1]).strip("-")
    slug = slug[:MODEL_SLUG_MAX].rstrip("-.")
    tag = cfg.machine_tag()
    if harness != "kilo":      # runs of both harnesses sit side by side; Kilo's ids predate Pi
        slug = f"{harness}-{slug}"
    run_id = f"{datetime.now():%Y-%m-%d-%H%M}-{tag}-{problem}-{mode}-{slug}"
    rdir = root / "runs" / run_id
    n = 2
    while rdir.exists():  # two runs of the same setup within a minute (e.g. one failed right away)
        rdir = root / "runs" / f"{run_id}-{n}"
        n += 1
    run_id = rdir.name
    repo = rdir / "repo"

    limit = float(max_minutes or spec.get("max_minutes") or cfg.EVAL_MAX_MINUTES)
    ui.title(f"eval {problem}")
    ui.kv([("run", run_id), ("mode", mode), ("harness", harness), *target.banner_rows(),
           ("time limit", ui.time_limit(limit) + " for the whole run (--max-minutes)"),
           ("source", f"{spec['repo']} @ {spec['commit']}"),
           ("checks", ", ".join(c["name"] for c in spec.get("checks", [])) or "none")])
    if dry_run:
        ui.hint("dry run: nothing cloned or started")
        return 0
    if not h.check_sandbox(root, settings, unsafe):
        return 1
    if not runners.local_model_free(target, exclusive=True):
        return 1

    memory_notes(target.profile, harness)
    rdir.mkdir(parents=True, exist_ok=False)
    try:
        baseline = clone_problem(spec, pdir, repo)
    except EvalError as exc:
        ui.fail(str(exc))
        return 1

    (rdir / "prompt.md").write_text(prompt)
    info = {
        "id": run_id, "problem": problem, "mode": mode, "harness": harness,
        # model: short ("bonsai", "qwen4"; a cloud model's provider/model), model_name in full,
        # quant the file's quantization ("PTQ1_0"), profile without the model ("fast"). Before 0.7, model was the harness's provider/model
        # (bonsai/bonsai-qwen4-fast) and profile the full name (qwen4-fast): evals/info.py reads both.
        "model": target.model, "model_name": target.profile.family_name if target.profile else None,
        "quant": target.profile.quant if target.profile else None,
        "profile": target.profile.short if target.profile else None, "local": target.profile is not None,
        "context": target.context or None, "kv": target.profile.kv if target.profile else None,
        "kv_v": (target.profile.kv_v or None) if target.profile else None,
        "ubatch": target.profile.ubatch if target.profile else None,
        "variant": variant, "max_minutes": limit,
        "repo": spec["repo"], "commit": spec["commit"], "baseline": baseline,
        "started": datetime.now().isoformat(timespec="seconds"), "status": "running",
        "pid": os.getpid(), "bonsai": __version__,
        "kilo": _tool_version([str(k), "--version"]) if harness == "kilo" and k else None,
        "pi": h.version() if harness == "pi" else None,
        "machine": _machine(), "machine_tag": tag, "macos": cfg.macos_version() or None,
        "llama_server": llama_version(settings, target.profile) if target.profile else None,
    }
    if target.profile and target.profile.runs_on:
        info.update(weights=target.profile.model, spec=target.profile.spec or None)
        if target.profile.spec_draft:
            info["spec_draft"] = target.profile.spec_draft
        if not target.profile.attn_rot:
            info["attn_rot"] = False
    if target.profile and target.profile.cpu_moe:
        info["cpu_moe"] = target.profile.cpu_moe
    if no_compact:
        info["no_compact"] = True
    if suite:
        info.update(suite=suite, suite_entry=suite_entry)
        if suite_run:
            info["suite_run"] = suite_run
    _write_info(rdir, info)

    start = time.monotonic()
    status = "complete"
    log_mark = server_log_mark() if target.profile is not None else None
    try:
        if mode == "multi":
            opts = TaskOptions(directory=repo, goal=prompt, variant=variant,
                               profile=target.profile.name if target.profile else "",
                               model="" if target.profile else target.model_ref,
                               harness=harness, commit=True, max_iter=int(spec.get("max_iter", 30)),
                               max_minutes=limit, verbose=verbose,
                               unsafe_no_sandbox=unsafe, quiet_preflight=True,
                               label=run_id)   # every working copy is called repo/
            rc = run_task(opts, settings)
            status = {0: "complete", 2: "stopped", 130: "interrupted"}.get(rc, "failed")
            if rc == 2 and time.monotonic() - start >= limit * 60:
                status = "timeout"
            if opts.stop_reason and status != "complete":
                info["stop_reason"] = opts.stop_reason
        else:
            if not h.check_sandbox(repo, settings, unsafe, quiet=True):   # the clone's own kilo.json too
                raise EvalError(f"{h.title}'s sandbox is required for auto-approved runs")
            runners.register(repo, local=target.profile is not None,
                             profile=target.profile.name if target.profile else "", kind="single",
                             harness=harness)
            ensure_target(settings, target, sync_kilo=harness == "kilo")
            log = rdir / "logs" / "iter-01.jsonl"
            launch = h.single_session(repo, settings, target, variant=variant, title=f"eval {run_id}",
                                      prompt=prompt, agent=spec.get("agent", "code"), unsafe=unsafe,
                                      compact=not no_compact)
            cguard = ContextGuard.for_profile(target.profile, h, resume=False) if no_compact else None
            caffeinate = keep_awake()
            mguard = MemoryGuard(resume=False) if target.profile is not None else None
            try:
                result = run_session(launch, log, root=str(repo), context_limit=target.context,
                                  label="single session", deadline=start + limit * 60,
                                  status_every=status_interval(settings), verbose=verbose,
                                  memory_log=log.with_name("memory-01.jsonl"),
                                  harness=harness, memory_guard=mguard, should_end=cguard,
                                  tool_limit=tool_limit(settings))
            finally:
                if caffeinate:
                    caffeinate.terminate()
            status = ("timeout" if result.timed_out else "interrupted" if result.interrupted
                      else "failed" if result.failed else "complete")
            if cguard and cguard.fired:     # --no-compact: the window, not the clock, ended it
                status, info["stop_reason"] = "stopped", result.ended_early.split(";")[0]
            if result.hung_tool:            # one session: the call was stopped, and the run with it
                status, info["stop_reason"] = "stopped", result.ended_early
            if mguard and mguard.fired:     # one session: nothing to resume, so the run ends there
                status, info["stop_reason"] = "stopped", result.ended_early.split(";")[0]
                server.stop(settings)       # give the memory back before the next run loads a model
            st = result.stats
            summary_text = session_summary(result.seconds, st.compactions, ended=datetime.now())
            ui.say(f"  {ui.muted('session ended')}  " + summary_text)
            details = session_details(st, target.context)
            ui.kv(details)
            log_event(log, {
                "type": "session_end", "timestamp": int(time.time() * 1000),
                "outcome": ui.strip_ansi(f"session ended  {summary_text}").lstrip(),
                "rows": [[k, ui.strip_ansi(v)] for k, v in details],
                "seconds": round(result.seconds, 1)})
            _append_iteration(rdir, 1, result, target.name)
    except KeyboardInterrupt:
        status = "interrupted"
    finally:
        runners.unregister()
    info.pop("pid", None)   # only a run that is going on keeps it
    info.update(status=status, finished=datetime.now().isoformat(timespec="seconds"),
                seconds=round(time.monotonic() - start))
    if not (rdir / "run.json").exists():
        ui.fail(f"the run folder {ui.home_path(rdir)} is gone (moved or deleted during the run)")
        ui.hint("if you moved the evals folder, run `bonsai eval report <run>` from its new location")
        return 1
    _write_info(rdir, info)
    if log_mark is not None:
        save_server_log(rdir / "logs" / "server.log", log_mark)
    try:
        finalize(rdir, root, unsafe)
    except (OSError, EvalError) as exc:
        ui.fail(f"collecting the results failed: {exc}")
        ui.hint(f"retry with: bonsai eval report {rdir.name}")
        return 1
    if status in ("complete", "timeout", "stopped") and not suite:
        ui.hint(f"to add it to the shared results (a pull request): bonsai eval share {rdir.name}")
    return 0 if status == "complete" else 130 if status == "interrupted" else 1


# A problem whose `repo` is a plain folder in the problem (no .git) is committed with these
# fixed names and dates, so the same files always give the same commit and `commit` pins it.
SOURCE_COMMIT_ENV = {"GIT_AUTHOR_NAME": "bonsai-eval", "GIT_AUTHOR_EMAIL": "bonsai-eval@localhost",
                     "GIT_COMMITTER_NAME": "bonsai-eval", "GIT_COMMITTER_EMAIL": "bonsai-eval@localhost",
                     "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+0000",
                     "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+0000"}


def source_commit(source: Path, dest: Path) -> str:
    """Copy a plain source folder to `dest` and commit it as one deterministic commit
    (no global git config, hooks or signing). Returns the full sha."""
    shutil.copytree(source, dest, ignore=shutil.ignore_patterns(*BUILD_NOISE_FILES))
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", **SOURCE_COMMIT_ENV)
    for args in (["init", "-q"], ["add", "-A"],
                 ["-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "commit", "-q",
                  "--no-verify", "-m", "problem source"]):
        res = subprocess.run(["git", "-C", str(dest), *args], capture_output=True, text=True, env=env)
        if res.returncode != 0:
            raise EvalError(f"git {args[-1] if args[0] != '-c' else 'commit'} in the problem source: "
                            f"{res.stderr.strip()}")
    return git(dest, "rev-parse", "HEAD").strip()


def clone_problem(spec: dict, pdir: Path, dest: Path) -> str:
    """Clone the problem's repo at its pinned commit into `dest`. Returns the full sha.
    `repo` is a git URL, a repository relative to the problem, or a plain folder there
    (committed by source_commit: no network, and `commit` still pins its content)."""
    with ui.Spinner(f"cloning {spec['repo']} @ {spec['commit']}") as sp:
        source = spec["repo"]
        if not re.match(r"^[a-z]+://|^git@", source):
            source = str((pdir / source).resolve())
        if Path(source).is_dir() and not (Path(source) / ".git").exists():
            sha = source_commit(Path(source), dest)
            if not sha.startswith(spec["commit"]):
                sp.failed(f"{spec['repo']} is commit {sha[:7]}, problem.json pins {spec['commit']}")
                raise EvalError(f"the files in {spec['repo']} changed: if that is intended, set "
                                f"\"commit\": \"{sha[:7]}\" in problem.json")
        else:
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


# What the model server logged during a run, for later analysis: llama-server's own lines
# (per request: how much of the prompt it reused, prefill and decode timings; cache and
# checkpoint warnings) and llama-swap's warnings. Not its per-request access lines, and
# not the decode progress lines, which make up most of the log.
SERVER_LINE = re.compile(r"^\d+\.\d\d\.\d{3}\.\d{3} [IWE] ")
SERVER_NOISE = re.compile(r"graphs reused|graph reallocs|n_gen =|accepted +\d+/ *\d+ draft tokens")
SWAP_LINE = re.compile(r"^\[(WARN|ERROR)\]|Health check|exited|^=== bonsai")


def server_log_mark() -> tuple[int, int]:
    """Where the server log ends now: (inode, size), to copy what a run adds to it."""
    try:
        st = server.log_file().stat()
        return st.st_ino, st.st_size
    except OSError:
        return 0, 0


def save_server_log(dest: Path, mark: tuple[int, int]) -> None:
    """Write the server log's lines since `mark`, filtered, to `dest` (home folder as ~)."""
    path = server.log_file()
    try:
        st = path.stat()
        text = ""
        if st.st_size < mark[1]:     # trimmed during the run (server.trim_log): the rest is in .1
            old = path.with_name(path.name + ".1")
            with open(old, "rb") as fh:
                fh.seek(mark[1] if old.stat().st_size >= mark[1] else 0)
                text = fh.read().decode("utf-8", "replace")
            mark = (st.st_ino, 0)
        with open(path, "rb") as fh:
            fh.seek(mark[1])
            text += fh.read().decode("utf-8", "replace")
    except OSError:
        return
    home = str(Path.home())
    keep = [ui.strip_ansi(line).replace(home, "~") for line in text.splitlines()]
    keep = [line for line in keep if (SERVER_LINE.match(line) and not SERVER_NOISE.search(line))
            or SWAP_LINE.search(line)]
    if keep:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("\n".join(keep) + "\n")


def _machine() -> str:
    chip, mem = cfg.machine_summary()
    return f"{chip} · {mem:.0f} GB" if mem else str(chip)


def llama_version(settings: Settings, profile=None) -> str:
    """'12720 (33aeb17)': the build number and commit of the llama-server that runs
    `profile` (the default one without), 'prismml 12368 (cefef7c9d)' for PrismML's."""
    from ..install import parse_llama_version
    runtime = profile.server_runtime if profile else "upstream"
    path = cfg.find_llama_server(settings, runtime)
    if path is None:
        return ""
    try:
        res = subprocess.run([str(path), "--version"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    build, commit = parse_llama_version(res.stdout + res.stderr)
    text = f"{build or '?'} ({commit})" if commit else (str(build) if build else "")
    return f"{runtime} {text}".strip() if runtime != "upstream" else text


def _tool_version(cmd: list[str]) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
        m = re.search(r"\d+\.\d+\.\d+", out)
        return m.group(0) if m else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _append_iteration(rdir: Path, n: int, result, profile: str) -> None:
    (rdir / "logs").mkdir(parents=True, exist_ok=True)
    rec = {"n": n, "task": "single", "profile": profile, "seconds": round(result.seconds, 1),
           "rc": result.rc, "interrupted": result.interrupted, **result.stats.as_dict()}
    with open(rdir / "logs" / "iterations.jsonl", "a") as fh:
        fh.write(json.dumps(rec) + "\n")
