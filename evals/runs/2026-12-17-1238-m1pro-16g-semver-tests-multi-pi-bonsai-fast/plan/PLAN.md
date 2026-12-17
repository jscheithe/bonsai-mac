# Plan

Goal:
Work in this repository. semver.py (semantic versions and npm-style ranges,
described in README.md) is used in production but has no tests at all.
Write its test suite.

- Put the tests in tests/, as unittest test files named tests/test_*.py;
  `make test` runs them. Python 3.9, standard library only.
- Test the behaviour README.md describes, through the module's public API
  (Version, Range, max_satisfying, min_satisfying): parsing and what it
  rejects, precedence, bump, every kind of range and comparator, the
  prerelease rule, and picking versions.
- The suite must pass on semver.py as it is now. Do not change semver.py or
  README.md. If you think the code disagrees with README.md, note it in
  your report and leave the test out.
- Don't read semver.py's source from the tests (no inspect, no opening the
  file): test what the code does.

How good the suite is will be measured by how many deliberately introduced
bugs in semver.py it catches: small changes such as a wrong comparison, an
off-by-one bound or a missing rule, each of which breaks a rule written in
README.md. Tests that fail on the unchanged module don't count.

Status: done
Next: (none)

## Acceptance criteria
- tests/ contains unittest files tests/test_*.py covering every README rule
  through the public API (Version, Range, max_satisfying, min_satisfying).
- `make test` (python3 -m unittest discover -s tests -t .) passes cleanly
  on the unmodified semver.py.
- semver.py and README.md are not modified.
- No test reads semver.py's source (no inspect, no open()).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - tests/test_version.py: Version.parse accepts/rejects, constructor, str/repr (read README.md:15-40, semver.py:39-101)
- [x] T2 - tests/test_precedence.py: comparison, compare(), string compare, hash (read README.md:41-60, semver.py:75-124)
- [x] T3 - tests/test_bump.py: bump major/minor/patch/prerelease, invalid part (read README.md:61-74, semver.py:125-157)
- [x] T4 - tests/test_range_comparators.py: =,>,>=,<=,<,bare, partials, wildcards (read README.md:84-96, semver.py:188-245)
- [x] T5 - tests/test_range_tilde_caret.py: ~ and ^ ranges (read README.md:97-100, semver.py:219-237)
- [x] T6 - tests/test_range_hyphen.py: hyphen ranges A - B (read README.md:101-103, semver.py:238-245)
- [x] T7 - tests/test_range_prerelease.py: prerelease rule in ranges; malformed ranges (read README.md:104-108, semver.py:247-316)
- [x] T8 - tests/test_satisfying.py: max_satisfying, min_satisfying (read README.md:109-115, semver.py:296-316)
- [x] T9 - Full check: run complete suite, fix test-side issues only

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Notes (from T0 code review)
- semver.py is 316 lines; public API: Version (parse, __init__, str, repr,
  compare, __eq__/__lt__/__le__/__gt__/__ge__/__hash__, bump), Range
  (__init__, repr, contains, __contains__), max_satisfying, min_satisfying.
- make test = `python3 -m unittest discover -s tests -t .`; tests/__init__.py
  already exists, so `from semver import ...` works from test files.
- README rules were cross-checked against semver.py: all match, with one
  intentional nuance — in Range, a prerelease attached to a partial version
  (e.g. `1.2-alpha`) is dropped (semver.py:184): it only counts when all
  three parts are present (README: "A prerelease only counts on a version
  with all three parts"). Test the documented behaviour, not the nuance.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
