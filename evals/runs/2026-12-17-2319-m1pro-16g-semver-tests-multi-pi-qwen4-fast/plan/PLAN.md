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

## Design notes

- All tests live in one file, `tests/test_semver.py` (unittest classes, one
  area per class). `make test` runs `unittest discover -s tests -t .`, so a
  file named `tests/test_*.py` is registered automatically — no runner code
  to touch; each task adds its class(es) to that file.
- Baseline confirmed: `make test` currently passes with 0 tests.
- Every task's verify is `make test` (fast: semver.py is 316 lines).
- Tests are written from README.md only; semver.py's source is not read.
  Where README.md is silent or the behaviour is ambiguous, prefer exact
  boundary checks that follow the documented rules.
- Do not modify semver.py or README.md in any task.

## Acceptance criteria

- Tests live in tests/test_semver.py as unittest classes and pass with
  `make test` on the unmodified semver.py.
- Coverage of the README rules: parsing and rejection, constructor
  validation, str round-trip and identifier types, precedence incl. the
  prerelease chain, build metadata, string/other-object comparison, all four
  bump parts, every comparator form (=, >, >=, <, <=, bare) with partials
  and wildcards, ~, ^, hyphen ranges, || unions, empty sets, contains/in
  API, the prerelease rule, malformed-range errors, max_satisfying /
  min_satisfying incl. skipping invalid strings and first-wins ties.
- No test depends on semver.py's implementation details (no inspect, no
  source reading).
- The final task ran the full suite and reported any code-vs-README
  disagreements it noticed.

## Tasks

- [x] T0 - Break the goal into small tasks (planning only) — done
- [x] T1 - smoke: Version.parse accepts valid forms (spaces, v, prerelease, build, 0.0.0)
- [x] T2 - Version.parse rejects bad input (leading zeros, empty ids, non-str, missing parts)
- [x] T3 - Version constructor validation, str round-trip, identifier types (int vs str)
- [x] T4 - precedence: numbers, compare() sign, full prerelease ordering chain
- [x] T5 - build metadata ignored in ==/hash; comparison with strings and other objects
- [x] T6 - bump: major/minor/patch/prerelease, build dropped, ValueError on bad part
- [x] T7 - equality-style comparators and partial versions (=V, bare V, =1.2, =1, =1.x, =*)
- [x] T8 - relational comparators with partial versions and wildcards (>1.2, <=1, >=*, >*, ...)
- [x] T9 - tilde ranges (~1.2.3, ~1.2, ~1, ~*)
- [x] T10 - caret ranges: leftmost-non-zero rule (all README examples)
- [x] T11 - hyphen ranges A - B (complete/partial B, A - *)
- [x] T12 - range sets, || union, empty range, contains/in API
- [x] T13 - the prerelease rule inside comparator sets
- [x] T14 - malformed ranges raise ValueError
- [x] T15 - max_satisfying and min_satisfying (selection, skipping, ties, None)
- [x] T16 - full check and report

## Policy

- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff

- Read ranges: README.md:1-108 (T0)
- Last evidence: T0 — `make test` passes with 0 tests; bonsai on PATH; 17 tasks in state.json
- Open questions: none. If a task finds semver.py disagreeing with README.md:
  leave the test out and record the disagreement in the checkpoint report
  (final task T16 collects them).