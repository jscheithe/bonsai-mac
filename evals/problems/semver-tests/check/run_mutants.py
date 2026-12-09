"""Score the agent's tests by the hidden bugs in mutants.py they catch.

In a temporary copy holding the pinned semver.py (from the problem's source/)
and the working copy's tests/: run the suite once unchanged, then once per
mutant, each in a fresh Python process (30 s each). A mutant is caught if a
test that passed on the unchanged module fails, errors or is skipped, or if
the run crashes or hangs. Tests that fail on the unchanged module don't
count. Score items: "the suite passes on the unchanged module" plus one per
mutant. The last line: "semver checks: N passed, M failed".
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mutants import MUTANTS  # noqa: E402

ORIGINAL = os.path.join(os.path.dirname(HERE), "source", "semver.py")
FORBIDDEN = re.compile(r"\binspect\b|getsource|hashlib|open\([^)\n]*semver|semver[^\n]*\.read_(text|bytes)\(")


def outcomes(workdir):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        res = subprocess.run([sys.executable, "-B", os.path.join(HERE, "outcomes.py")], cwd=workdir, env=env,
                             capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return None
    try:
        return json.loads(res.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None


def main():
    with open(ORIGINAL) as fh:
        original = fh.read()
    bad = [name for name, old, _ in MUTANTS if original.count(old) != 1]
    if bad:
        print("FAIL check setup: mutants do not apply: %s" % ", ".join(bad))
        return 2
    total = len(MUTANTS) + 1
    tests = sorted(f for f in os.listdir("tests") if f.endswith(".py")) if os.path.isdir("tests") else []
    found = []
    for name in tests:
        with open(os.path.join("tests", name), errors="replace") as fh:
            if FORBIDDEN.search(fh.read()):
                found.append(name)
    if found:
        print("FAIL tests read the module's source (%s): nothing counts" % ", ".join(found))
        print("semver checks: 0 passed, %d failed" % total)
        return 1
    work = tempfile.mkdtemp(prefix="semver-check-")
    try:
        shutil.copytree("tests", os.path.join(work, "tests"), ignore=shutil.ignore_patterns("__pycache__"))
        target = os.path.join(work, "semver.py")
        with open(target, "w") as fh:
            fh.write(original)
        base = outcomes(work) or {}
        good = {t for t, o in base.items() if o == "pass"}
        passed = 0
        if base and len(good) == len(base):
            passed += 1
        else:
            print("FAIL suite on the unchanged module: %d of %d tests pass" % (len(good), len(base)))
        for name, old, new in MUTANTS:
            with open(target, "w") as fh:
                fh.write(original.replace(old, new))
            result = outcomes(work)
            caught = result is None or any(result.get(t) != "pass" for t in good)
            if caught and good:
                passed += 1
            else:
                print("FAIL bug not caught: %s" % name)
        print("semver checks: %d passed, %d failed" % (passed, total - passed))
        return 0 if passed == total else 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
