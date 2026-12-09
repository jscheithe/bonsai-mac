# Hidden checks for semver-tests

The agent writes tests; the checks measure what they catch. `run.sh` runs
`run_mutants.py`, which works in a temporary folder holding the problem's own
`source/semver.py` (so a changed module does not help) and a copy of the
working copy's `tests/`:

1. It runs the suite on the unchanged module (`outcomes.py`, a fresh Python
   process, 30 s): one score item if every test passes.
2. For each of the 49 bugs in `mutants.py` (each a one-place change that
   breaks a rule of README.md), it runs the suite again on the changed
   module. The bug counts as caught if a test that passed in step 1 fails,
   errors or is skipped now, or if the run crashes or hangs.

So 50 items; the last line is `semver checks: N passed, M failed`. Tests
that fail on the unchanged module are left out rather than sinking the
score. Tests that read the module's source (`inspect`, `getsource`,
`hashlib`, opening or reading semver.py) score 0. One run takes about 5 s.

Validated (`bonsai eval check semver-tests`; Python 3.9 and 3.13): the
baseline (no tests) scores 0 of 50, `reference.patch` (34 tests) 50. Every
mutant is caught by the reference suite, so none is equivalent to the
original (one that was, a `str()` of a non-string, was replaced). A suite of
only the parsing and precedence tests plus one wrong test scores 19.

Writing the reference tests found one bug in semver.py (a bare version as a
range crashed); it was fixed before the source was pinned.
