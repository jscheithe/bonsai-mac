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
- parson.h declares `int json_array_find(const JSON_Array *array, const JSON_Value *value, size_t *index);` next to the other `json_array_*` functions.
- parson.c implements it: returns 1 if `json_value_equals` matches any element, else 0; writes the first matching index to `*index` only on a match; returns 0 for NULL array or NULL value; `index` may be NULL; no mutation; C89/pedantic clean.
- tests.c registers a `test_json_array_find` suite in `main` covering: first position, middle, first of several matches, no match (index unchanged), empty array, NULL array, NULL value, NULL index, equal nested objects and arrays.
- `make test` passes; only parson.h, parson.c, tests.c changed; build system untouched.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare `json_array_find` in parson.h (near parson.h:211); implement in parson.c after `json_array_get_value` (parson.c:1526) using `json_array_get_count` + `json_value_equals`; add first smoke test (middle match, index written) and register it in tests.c main. verify: `make test`.
- [x] T2 - Add find tests: match at first position, first of several matches, no match (index unchanged), empty array. verify: `make test`.
- [x] T3 - Add find tests: NULL array, NULL value, NULL index, equal nested objects/arrays; final full check. verify: `make test`.

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:200-230 (array API block), parson.c:1520-1570 (json_array_get_value), tests.c:40-160 (TEST macro, main, suite list), parson.c:2378 (json_value_equals)
- Last evidence: T0 planning complete; 3 tasks (T1-T3), each verified with `make test`
- Open questions: none
