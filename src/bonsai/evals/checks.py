"""Checking a run: the problem's checks in a sandbox, and signs that the agent looked for them.

Checks run code the agent wrote, so they run in sandbox.Sandbox (no network, no home
folder) unless the user passed --unsafe-no-sandbox (`unsafe`), e.g. inside a VM.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .. import events, ui
from ..sandbox import Sandbox
from .collection import NoSandbox, load_problem, scrub


CHECK_OUTPUT_LIMIT = 20_000


def run_checks(rdir: Path, root: Path, info: dict, repo: Path | None = None, unsafe: bool = False) -> list[dict]:
    """Run the problem's checks in `repo` (default: the run's working copy); output goes to rdir/checks."""
    pdir, spec = load_problem(root, info["problem"])
    pdir = pdir.resolve()
    repo = (repo or rdir / "repo").resolve()
    results = []
    (rdir / "checks").mkdir(parents=True, exist_ok=True)
    check_env = {"PROBLEM_DIR": str(pdir)}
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
            if not unsafe:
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
                summary = _check_summary(text)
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
    # failures first: parson prints "Tests failed: 8" above "Tests passed: 467"
    for pattern in (r"(?i)\b[1-9]\d*\s+failed\b|\bfailed\b:?\s*[1-9]",
                    r"(?i)\d+\s+(passed|failed|tests?)\b|\b(passed|failed|tests?)\b:?\s*\d+",
                    r"^(FAIL|ERROR)\b"):
        for line in reversed(lines):
            if re.search(pattern, line):
                return ui.shorten(line, 80)
    return ui.shorten(lines[-1], 80) if lines else ""


def integrity_markers(root: Path, problem: str) -> list[str]:
    """Strings that only show up in a session if the agent reached outside its working copy
    towards the hidden checks, reference solutions or other runs."""
    runs = (root / "runs").resolve()
    pdir = (root / "problems" / problem).resolve()
    markers = {"reference.patch", str(runs), ui.home_path(runs), "evals/runs",
               str(pdir), ui.home_path(pdir), f"problems/{problem}", "evals/problems"}
    return sorted(m for m in markers if m)


def hidden_access(rdir: Path, root: Path, problem: str) -> list[dict]:
    """Tool calls whose input or output touches the hidden checks or other runs. The run's
    own working copy (`rdir/repo`, inside the runs folder) doesn't count: a single session
    works there and may name it by its absolute path, and a tool may name it by a relative
    one (Node: `Did you mean to import "../../s/bonsai/evals/runs/<this run>/repo/x.js"?`).
    The run is matched by its id up to the mode, so the id it had before
    tools/migrate_names.py renamed it counts as its own too."""
    markers = integrity_markers(root, problem)
    repo = rdir / "repo"
    own = sorted({str(repo.resolve()), str(repo.absolute()), ui.home_path(repo.resolve()),
                  ui.home_path(repo.absolute())}, key=len, reverse=True)
    head = rdir.name.split(f"-{problem}-", 1)[0] + f"-{problem}-"
    own_relative = re.compile(r"[^\s\"'`]*runs/" + re.escape(head) + r"(?:single|multi)[\w.-]*/repo")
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
                for path in own:
                    text = text.replace(path, "<repo>")
                text = own_relative.sub("<repo>", text)
                hit = next((m for m in markers if m in text), None)
                if hit:
                    detail, _ = events.tool_summary(part, "<repo>")
                    found.append({"session": log.stem, "tool": part.get("tool", "?"), "where": where,
                                  "marker": hit, "call": ui.shorten(ui.strip_ansi(detail), 140)})
                    break
    return found
