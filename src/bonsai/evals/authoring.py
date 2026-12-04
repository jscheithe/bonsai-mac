"""`bonsai eval new` and `bonsai eval check`: write a problem and validate its checks."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from .. import ui
from .. import config as cfg
from .checks import run_checks
from .collection import EvalError, PROBLEM_NAME, load_problem
from .run import clone_problem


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


def _run_check_set(root: Path, name: str, repo: Path, out: Path, label: str, unsafe: bool) -> list[dict]:
    ui.heading(f"checks of {name} on {label}")
    results = run_checks(out, root, {"problem": name}, repo=repo, unsafe=unsafe)
    for r in results:
        if not r["passed"]:
            tail = (out / r["output"]).read_text(errors="replace").strip().splitlines()[-3:]
            for line in tail:
                ui.hint(ui.shorten(line, ui.width() - 4))
    return results


def check_problem(root: Path, name: str, against: str = "", unsafe: bool = False) -> int:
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
            results = _run_check_set(root, name, repo, out / "against", ui.home_path(repo), unsafe)
            failing = [r for r in results if not r["passed"]]
            ui.say("")
            if failing:
                ui.warn("a good solution should pass every check")
            else:
                ui.ok("every check passes")
            return 1 if failing else 0

        base = out / "baseline"
        clone_problem(spec, pdir, base)
        base_results = _run_check_set(root, name, base, out / "base-out", "the untouched baseline", unsafe)
        ref_results = None
        if reference.exists():
            ref = out / "reference"
            clone_problem(spec, pdir, ref)
            res = subprocess.run(["git", "-C", str(ref), "apply", str(reference)], capture_output=True, text=True)
            if res.returncode != 0:
                ui.fail(f"check/reference.patch does not apply: {res.stderr.strip()[:200]}")
                return 1
            ref_results = _run_check_set(root, name, ref, out / "ref-out", "baseline + check/reference.patch", unsafe)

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
