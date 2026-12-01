"""`bonsai eval`: repeatable agent runs, kept as a collection for later analysis.

    evals/tasks/<task>/task.json     what to do (repo + commit, prompt, checks)
    evals/runs/<run-id>/             one run: run.json, report.md, changes.patch,
                                     logs/, plan/, checks/  (all path-free text)
    evals/runs/<run-id>/repo/        the working copy with its own git history
                                     (the agent commits there; ignored by the
                                     outer repo because it is a nested repo)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path

from . import __version__, events, kilo, ui
from . import config as cfg
from .config import Settings
from .plan import Plan
from .sandbox import Sandbox
from .secrets import scan_tree
from .task import TaskOptions, ensure_server, require_kilo_setup, require_sandbox, run_kilo, run_task

CHECK_OUTPUT_LIMIT = 20_000
# Checks run code the agent wrote; they only run unsandboxed when the user says so
# (--unsafe-no-sandbox), e.g. inside a VM.
ALLOW_UNSANDBOXED = False
PATCH_LIMIT = 80_000


class EvalError(RuntimeError):
    pass


def find_root(start: Path | None = None) -> Path:
    here = (start or Path.cwd()).resolve()
    for d in (here, *here.parents):
        if d.name == "evals" and (d / "tasks").is_dir():
            return d
        if (d / "evals" / "tasks").is_dir():
            return d / "evals"
    raise EvalError("no evals/ directory found here or above; pass --evals DIR")


def load_task(root: Path, name: str) -> tuple[Path, dict]:
    tdir = root / "tasks" / name
    try:
        spec = json.loads((tdir / "task.json").read_text())
    except FileNotFoundError:
        names = ", ".join(sorted(p.name for p in (root / "tasks").iterdir() if (p / "task.json").exists()))
        raise EvalError(f"unknown task '{name}' (available: {names or 'none'})") from None
    except ValueError as exc:
        raise EvalError(f"{tdir / 'task.json'}: {exc}") from None
    return tdir, spec


def git(repo: Path, *args: str, check: bool = True) -> str:
    res = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and res.returncode != 0:
        raise EvalError(f"git {' '.join(args)}: {res.stderr.strip()}")
    return res.stdout


def scrub(text: str, repo: Path) -> str:
    """Remove machine-specific absolute paths from text that gets committed."""
    for real, alias in ((str(repo.resolve()), "<repo>"), (str(repo), "<repo>"),
                        (str(Path.home()), "~")):
        text = text.replace(real, alias)
    return text


# --------------------------------------------------------------------------
# list

def list_runs(root: Path) -> int:
    tasks = sorted(p.name for p in (root / "tasks").iterdir() if (p / "task.json").exists())
    ui.heading("Tasks")
    for t in tasks:
        _, spec = load_task(root, t)
        ui.say(f"    {ui.accent(t)}  {spec.get('description', '')}")
    if tasks:
        ui.hint("run:  bonsai eval run <task>                  multi-session (bonsai task loop)")
        ui.hint("      bonsai eval run <task> --mode single    one long Kilo session")
    runs = sorted(p for p in (root / "runs").iterdir() if (p / "run.json").exists()) if (root / "runs").exists() else []
    ui.heading("Runs")
    if not runs:
        ui.hint("none yet: bonsai eval run <task>")
        return 0
    rows = []
    for r in runs:
        info = json.loads((r / "run.json").read_text())
        checks = info.get("checks") or []
        passed = sum(1 for c in checks if c.get("passed"))
        verdict = (ui.leaf(f"{passed}/{len(checks)} pass") if checks and passed == len(checks)
                   else ui.error_text(f"{passed}/{len(checks)} pass") if checks else ui.muted("not checked"))
        m = info.get("metrics") or {}
        rows.append([r.name, info.get("mode", "?"), info.get("profile", "?"), info.get("status", "?"),
                     verdict, ui.duration(m["seconds"]) if m.get("seconds") else "–", str(m.get("sessions", "")),
                     str(m.get("compactions", ""))])
    ui.table(["run", "mode", "profile", "status", "checks", "time", "sessions", "compactions"], rows,
             align="lllllrrr", indent=4)
    ui.say("")
    return 0


# --------------------------------------------------------------------------
# run

def run(root: Path, task_name: str, settings: Settings, mode: str = "multi", profile_name: str = "",
        variant: str = "high", dry_run: bool = False) -> int:
    tdir, spec = load_task(root, task_name)
    if mode not in ("single", "multi"):
        raise EvalError("--mode must be single or multi")
    profile = settings.profile(profile_name or spec.get("profile") or settings.task_profile)
    prompt = (tdir / spec.get("prompt", "PROMPT.md")).read_text()
    run_id = f"{datetime.now():%Y-%m-%d-%H%M}-{task_name}-{mode}-{profile.name}"
    rdir = root / "runs" / run_id
    repo = rdir / "repo"

    ui.heading(f"eval {task_name}")
    ui.kv([("run", run_id), ("mode", mode), ("model", f"{profile.model_id} ({profile.label})"),
           ("source", f"{spec['repo']} @ {spec['commit']}"),
           ("checks", ", ".join(c["name"] for c in spec.get("checks", [])) or "none")])
    if dry_run:
        ui.hint("dry run: nothing cloned or started")
        return 0
    k = require_kilo_setup()
    if not require_sandbox(k, root, ALLOW_UNSANDBOXED):
        return 1

    rdir.mkdir(parents=True, exist_ok=False)
    try:
        baseline = clone_task(spec, tdir, repo)
    except EvalError as exc:
        ui.fail(str(exc))
        return 1

    (rdir / "prompt.md").write_text(prompt)
    info = {
        "id": run_id, "task": task_name, "mode": mode, "profile": profile.name,
        "model": profile.kilo_model, "context": profile.context, "kv": profile.kv, "variant": variant,
        "repo": spec["repo"], "commit": spec["commit"], "baseline": baseline,
        "started": datetime.now().isoformat(timespec="seconds"), "status": "running",
        "bonsai": __version__, "kilo": _tool_version([str(k), "--version"]),
        "machine": _machine(),
    }
    _write_info(rdir, info)

    start = time.monotonic()
    status = "complete"
    try:
        if mode == "multi":
            opts = TaskOptions(directory=repo, goal=prompt, profile=profile.name, variant=variant,
                               commit=True, max_iter=int(spec.get("max_iter", 30)),
                               max_minutes=int(spec.get("max_minutes", 600)),
                               unsafe_no_sandbox=ALLOW_UNSANDBOXED)
            rc = run_task(opts, settings)
            status = {0: "complete", 2: "stopped", 130: "interrupted"}.get(rc, "failed")
        else:
            if not require_sandbox(k, repo, ALLOW_UNSANDBOXED):
                raise EvalError("Kilo's sandbox is required for auto-approved runs")
            ensure_server(settings, profile)
            log = rdir / "logs" / "iter-01.jsonl"
            argv = [str(k), "run", "--auto", "--format", "json", "--thinking", "--agent", spec.get("agent", "code"),
                    "--model", profile.kilo_model, "--variant", variant, "--dir", str(repo),
                    "--title", f"eval {run_id}", prompt]
            result = run_kilo(argv, log, root=str(repo), context_limit=profile.context, label="single session")
            status = "interrupted" if result.interrupted else ("failed" if result.failed else "complete")
            _append_iteration(rdir, 1, result, profile.name)
    except KeyboardInterrupt:
        status = "interrupted"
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
    return 0 if status == "complete" else 1


def clone_task(spec: dict, tdir: Path, dest: Path) -> str:
    """Clone the task's repo at its pinned commit into `dest`. Returns the full sha."""
    with ui.Spinner(f"cloning {spec['repo']} @ {spec['commit']}") as sp:
        source = spec["repo"]
        if not re.match(r"^[a-z]+://|^git@", source):
            source = str((tdir / source).resolve())
        res = subprocess.run(["git", "clone", "-q", source, str(dest)], capture_output=True, text=True)
        if res.returncode != 0:
            sp.failed(f"clone failed: {res.stderr.strip()}")
            raise EvalError(f"could not clone {spec['repo']}")
        git(dest, "checkout", "-q", "-B", "eval", spec["commit"])
        git(dest, "remote", "remove", "origin", check=False)
        git(dest, "config", "user.name", "bonsai-eval")
        git(dest, "config", "user.email", "bonsai-eval@localhost")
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
    info = json.loads((rdir / "run.json").read_text())
    repo = rdir / "repo"
    if repo.is_dir():
        with ui.Spinner("collecting results") as sp:
            if git(repo, "status", "--porcelain", check=False).strip():
                git(repo, "add", "-A", check=False)
                git(repo, "commit", "-q", "-m", "eval: final working tree", check=False)
            base = info["baseline"]
            pathspec = ["--", ".", ":(exclude).bonsai"]
            patch = git(repo, "diff", base, "HEAD", *pathspec, check=False)
            (rdir / "changes.patch").write_text(scrub(patch, repo))
            log = git(repo, "log", "--reverse", "--format=%h %ad %s", "--date=format:%H:%M", "--stat",
                      f"{base}..HEAD", check=False)
            (rdir / "commits.txt").write_text(scrub(log, repo))
            changed = [f for f in git(repo, "diff", "--name-only", base, "HEAD", *pathspec,
                                      check=False).split() if f]
            info["changed_files"] = changed
            # Logs and plan from a multi-session run live inside the repo.
            bon = repo / ".bonsai"
            if bon.is_dir():
                (rdir / "logs").mkdir(exist_ok=True)
                for p in (bon / "logs").glob("*"):
                    if p.is_file():
                        (rdir / "logs" / p.name).write_text(scrub(p.read_text(errors="replace"), repo))
                (rdir / "plan").mkdir(exist_ok=True)
                for name in ("state.json", "PLAN.md", "JOURNAL.jsonl"):
                    if (bon / name).exists():
                        (rdir / "plan" / name).write_text(scrub((bon / name).read_text(errors="replace"), repo))
            else:
                for p in (rdir / "logs").glob("*"):
                    if p.is_file():
                        p.write_text(scrub(p.read_text(errors="replace"), repo))
            sp.update(text=f"{len(changed)} files changed")
    info["metrics"] = metrics(rdir)
    _write_info(rdir, info)
    report(rdir, root)


def metrics(rdir: Path) -> dict:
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
        "output_tokens": sum(r.get("output_tokens", 0) for r in recs),
        "peak_context": max((r.get("peak_context", 0) for r in recs), default=0),
        "compactions": sum(r.get("compactions", 0) for r in recs),
        "tasks_done": tasks_done,
    }


def run_checks(rdir: Path, root: Path, info: dict, repo: Path | None = None) -> list[dict]:
    """Run the task's checks in `repo` (default: the run's working copy); output goes to rdir/checks."""
    _, spec = load_task(root, info["task"])
    tdir = root / "tasks" / info["task"]
    repo = (repo or rdir / "repo").resolve()
    results = []
    (rdir / "checks").mkdir(parents=True, exist_ok=True)
    task_env = {"TASK_DIR": str(tdir.resolve())}
    tmp = Path(tempfile.mkdtemp(prefix="bonsai-check-"))
    try:
        sb = Sandbox(writable=[repo], readable=[tdir.resolve()], tmp=tmp)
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
                raise EvalError("checks not run: no working sandbox")
            ui.warn("running checks WITHOUT a sandbox (--unsafe-no-sandbox)")
        sandboxed = not problems
        for check in spec.get("checks", []):
            slug = re.sub(r"[^a-z0-9]+", "-", check["name"].lower()).strip("-")
            timeout = int(check.get("timeout", 600))
            with ui.Spinner(f"check: {check['name']}") as sp:
                start = time.monotonic()
                if sandboxed:
                    rc, out = sb.run(check["run"], repo, timeout, task_env)
                else:
                    try:
                        res = subprocess.run(check["run"], shell=True, cwd=repo, env=dict(os.environ, **task_env),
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
                    r"\bFAIL"):
        for line in reversed(lines):
            if re.search(pattern, line):
                return ui.shorten(line, 80)
    return ui.shorten(lines[-1], 80) if lines else ""


def report(rdir: Path, root: Path) -> int:
    info = json.loads((rdir / "run.json").read_text())
    repo = rdir / "repo"
    if repo.is_dir():
        info["checks"] = run_checks(rdir, root, info)
    _, spec = load_task(root, info["task"])
    allowed = spec.get("allowed_files")
    outside = [f for f in info.get("changed_files", []) if allowed and f not in allowed]
    info["outside_allowed"] = outside
    findings = [f for f in scan_tree(rdir) if f["file"] not in ("run.json", "report.md")]
    info["secret_findings"] = findings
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
        f"- task: `{info['task']}` ({info['mode']}-session), model `{info['model']}` "
        f"({info['context'] // 1024}K, {info['kv']} KV, variant {info.get('variant')})",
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
            f"- tokens processed: {m.get('input_tokens', 0):,} in, {m.get('output_tokens', 0):,} out; "
            f"peak context {m.get('peak_context', 0):,}",
            f"- compactions: {m.get('compactions', 0)}",
        ]
    else:
        lines.append("- no session logs were recorded for this run")
    lines.append(f"- files changed: {', '.join(info.get('changed_files', [])) or 'none'}")
    if outside:
        lines.append(f"- **outside the allowed files:** {', '.join(outside)}")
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

1. **Verdict**: does the result meet the task? One paragraph, then a table that
   scores correctness, test quality, constraint adherence and process (1-5 each)
   with one-line reasons.
2. **Correctness**: compare the patch against every requirement in the task.
   List requirements that are met, missed, or wrong, citing patch lines. Use the
   check outputs as evidence; note anything the checks do not cover.
3. **Process**: how the agent spent its time. Planning and task sizing, wasted
   or repeated steps, reads of whole files, compactions, failed sessions, loops.
   Point at iteration numbers.
4. **What to change in bonsai**: concrete, small changes to the agent prompt,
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
    info = json.loads((rdir / "run.json").read_text())
    findings = [f for f in scan_tree(rdir) if f["file"] not in ("run.json", "report.md", "analysis-prompt.md")]
    if findings:
        for f in findings[:10]:
            ui.warn(f"possible secret: {f['file']} line {f['line']} ({f['kind']})")
        if model and not force:
            ui.fail("not sending this run to a model: it may contain secrets")
            ui.hint("check and remove them, or pass --force")
            return 1
    _, spec = load_task(root, info["task"])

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
        "---", "## Task prompt", read("prompt.md"),
        "## Run metadata (run.json)", "```json", json.dumps(info, indent=2), "```",
        "## Check outputs", "```", checks, "```",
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
    rdir = resolve_run(root, ref)
    info = json.loads((rdir / "run.json").read_text())
    if (rdir / "repo").is_dir() and info.get("status") != "running":
        finalize(rdir, root)
        return 0
    return report(rdir, root)


# --------------------------------------------------------------------------
# new / check: authoring tasks

PROMPT_TEMPLATE = """Work in this repository. <Say which files may change and what must not change.>

<Describe the change precisely: API signatures, required behaviour, edge cases.
Everything a hidden test checks must be stated here; the agent never sees check/.>

Process:
1. <Optional process requirements, e.g. write a short plan first.>
2. Add tests for: <list the cases>.
3. Run `<verify command>`; fix failures and rerun.
"""

CHECK_README = """# Hidden checks for {name}

Files here are used by the checks in task.json and are never shown to the agent.
Checks run inside the run's working copy with $TASK_DIR set to the task directory,
and pass when they exit 0. Print a summary line such as `12 passed, 0 failed`
last: it is shown in the report.

Validate before the first real run:

    bonsai eval check {name}                    # on the untouched baseline
    bonsai eval check {name} --against <dir>    # on a known-good solution

On the baseline, regression checks (the project's own tests) should pass and
checks for the new feature must fail. On a good solution, everything passes.
"""


def new_task(root: Path, name: str, repo: str, commit: str = "", description: str = "") -> int:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        raise EvalError("task names use lowercase letters, digits and dashes")
    tdir = root / "tasks" / name
    if tdir.exists():
        raise EvalError(f"{tdir} already exists")
    if not commit:
        with ui.Spinner(f"looking up the current commit of {repo}") as sp:
            res = subprocess.run(["git", "ls-remote", repo, "HEAD"], capture_output=True, text=True, timeout=60)
            if res.returncode != 0 or not res.stdout.split():
                sp.failed(f"git ls-remote failed: {res.stderr.strip() or 'no HEAD'}")
                raise EvalError("pass --commit explicitly")
            commit = res.stdout.split()[0][:7]
            sp.update(text=f"pinned {repo} @ {commit}")
    (tdir / "check").mkdir(parents=True)
    (root / "runs").mkdir(exist_ok=True)
    spec = {
        "description": description or "<one line for `bonsai eval list`>",
        "repo": repo,
        "commit": commit,
        "prompt": "PROMPT.md",
        "profile": "long",
        "allowed_files": [],
        "max_iter": 40,
        "max_minutes": 600,
        "checks": [
            {"name": "project tests", "run": "make test", "timeout": 600},
            {"name": "hidden tests", "run": "sh \"$TASK_DIR/check/run.sh\"", "timeout": 300},
        ],
    }
    (tdir / "task.json").write_text(json.dumps(spec, indent=2) + "\n")
    (tdir / "PROMPT.md").write_text(PROMPT_TEMPLATE)
    (tdir / "check" / "README.md").write_text(CHECK_README.format(name=name))
    (tdir / "check" / "run.sh").write_text(
        "#!/bin/sh\n# Hidden acceptance tests; runs in the working copy, $TASK_DIR = task directory.\n"
        "echo 'FAIL: hidden tests not written yet'\nexit 1\n")
    ui.ok(f"created {ui.home_path(tdir)}")
    ui.say("")
    ui.say(f"  {ui.style('Next', 'trunk')}")
    for line in (
        "1. PROMPT.md: the exact task. Everything a check tests must be stated there.",
        "2. task.json: description, allowed_files, the project's own test command.",
        "3. check/run.sh: hidden acceptance tests (see check/README.md).",
        f"4. bonsai eval check {name}: feature checks must fail on the baseline.",
        f"5. bonsai eval run {name} --dry-run, then for real.",
    ):
        ui.say(f"    {line}")
    ui.say("")
    ui.hint("An AI coding agent is good at steps 1-3: give it the repo, the goal and check/README.md.")
    ui.say("")
    return 0


def check_task(root: Path, name: str, against: str = "") -> int:
    """Run a task's checks on its pristine baseline (or on a given working copy)."""
    import tempfile
    tdir, spec = load_task(root, name)
    with tempfile.TemporaryDirectory(prefix="bonsai-check-") as tmp:
        out = Path(tmp)
        if against:
            repo = Path(against).expanduser().resolve()
            label = ui.home_path(repo)
        else:
            repo = out / "repo"
            clone_task(spec, tdir, repo)
            label = "the untouched baseline"
        ui.heading(f"checks of {name} on {label}")
        results = run_checks(out, root, {"task": name}, repo=repo)
        failing = [r for r in results if not r["passed"]]
        for r in failing:
            tail = (out / r["output"]).read_text(errors="replace").strip().splitlines()[-3:]
            for line in tail:
                ui.hint(ui.shorten(line, 100))
    ui.say("")
    if against:
        if failing:
            ui.warn("a good solution should pass every check")
        else:
            ui.ok("every check passes")
        return 1 if failing else 0
    passing = [r["name"] for r in results if r["passed"]]
    ui.hint(f"passing on the baseline: {', '.join(passing) or 'none'}")
    ui.hint("that is right for regression checks (the project's own tests); checks for the new")
    ui.hint("feature must fail here, or they do not test the task.")
    return 0
