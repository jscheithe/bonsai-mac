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

Status: pending
Next: T0 - Break the goal into small tasks

## Acceptance criteria
- (T0: derive these from the goal)

## Tasks
- [ ] T0 - Break the goal into small tasks (planning only)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
