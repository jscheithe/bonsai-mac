# Plan

Goal:
Work in this repository. Modify only parson.c, parson.h, and tests.c. Do not
change the build system or add dependencies.

Add one function to the public API. Declare it in parson.h next to the other
json_array_* functions and implement it in parson.c:

  int json_array_find(const JSON_Array *array, const JSON_Value *value, size_t *index);

Required semantics:
- Returns 1 if the array contains an element equal to value according to
  json_value_equals, otherwise 0.
- On success, if index is not NULL, writes the position of the first matching
  element to *index. If nothing matches, *index is left unchanged.
- Returns 0 if array or value is NULL. index may be NULL.
- Does not modify the array or the value. The caller keeps ownership of value.
- Keep C89/pedantic compatibility. Do not change existing behavior.

Process:
1. Implement the function.
2. Add tests to tests.c covering: a match at the first position, a match in the
   middle, the first of several matches, no match, an empty array, NULL array,
   NULL value, a NULL index, and equal nested objects and arrays.
3. Run `make test`. If it fails, fix and rerun. Only change the test runner to
   register new tests.
4. Report the changed files and the test output.

Status: done
Next: (none)

## Acceptance criteria
- `make test` exits 0 (C89 -pedantic-errors build of the full test suite).
- parson.h declares `json_array_find` next to the other `json_array_*` functions;
  parson.c implements it with the required semantics (NULL-safe, first match,
  index untouched on no match, no mutation, C89-compatible).
- tests.c covers: first-position match, middle match, first of several matches,
  no match, empty array, NULL array, NULL value, NULL index, equal nested
  objects and arrays; new tests are registered with the runner.
- No other files changed; no build-system changes.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare json_array_find in parson.h; implement it in parson.c; first
      smoke test (match at first position) registered in the runner
      - files: parson.h (near parson.h:203-211), parson.c (near parson.c:1526-1566,
        uses json_value_equals at parson.c:2378), tests.c (suite declared ~54-72,
        runner ~127-139)
      - verify: make test
      - estimate: 8%
- [x] T2 - complete tests for json_array_find: middle match, first of several
      matches, no match leaves index unchanged, empty array, NULL array, NULL
      value, NULL index, nested objects/arrays
      - files: tests.c (one suite; runner already registers it from T1)
      - verify: make test (full check, C89 -pedantic-errors)
      - estimate: 6%

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:195-238 (json_array_* declarations), parson.c:1520-1570
  (array getters), parson.c:2370-2425 (json_value_equals), tests.c:50-150
  (suite declarations + runner)
- Last evidence: T0 plan written (2 work tasks, verify `make test`)
- Open questions: none