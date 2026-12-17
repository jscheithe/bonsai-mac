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
- `json_array_find` declared in parson.h next to the other `json_array_*` functions (parson.h:203-211).
- `json_array_find` implemented in parson.c (after `json_array_get_count`, parson.c:1557-1560):
  - returns 1 if the array contains an element equal to `value` per `json_value_equals`, else 0;
  - on success with non-NULL `index`, writes the position of the first match; on no match, `*index` unchanged;
  - returns 0 if `array` or `value` is NULL; `index` may be NULL;
  - does not modify the array or the value; C89/pedantic compatible (Makefile: -std=c89 -pedantic-errors).
- tests.c contains `test_array_find` covering: match at first position, match in middle, first of several matches, no match, empty array, NULL array, NULL value, NULL index, equal nested objects and arrays; registered in `tests_main`.
- `make` (test, testcpp, test_hash_collisions) passes; no changes to the build system or other files.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - implement json_array_find in parson.c, declare in parson.h next to json_array_* functions; first test in tests.c: match at first position, match in middle, no match; register in tests_main (verify: `make test`) (read: parson.c:1526-1565, parson.h:200-240, tests.c:54-152, tests.c:779-791)
- [x] T2 - extend test_array_find: first of several matches, empty array, NULL array, NULL value, NULL index, equal nested objects and arrays; then full check: make (test, testcpp, test_hash_collisions) (verify: `make`) (read: tests.c:518-533, tests.c:779-830)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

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
