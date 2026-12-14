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
- T1: `json_array_find` declared in parson.h among the json_array_* functions;
  implemented in parson.c (C89/pedantic, returns 1 on match, writes first match
  position to *index when not NULL, returns 0 for NULL array/value, no
  modification of array/value); first smoke test in tests.c (match + no match)
  registered in main; `make test` passes.
- T2: tests cover match at first position, match in the middle, first of
  several matches, no match (index left unchanged), empty array, NULL array,
  NULL value, NULL index, and equal nested objects and arrays; `make test`
  passes.
- T3: full `make` (test, testcpp, test_hash_collisions) passes; no behavior
  changes to existing functions.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare json_array_find in parson.h; implement in parson.c; first smoke test in tests.c registered in main
- [x] T2 - complete json_array_find tests: match middle, first of several, no match, empty array, NULL array, NULL value, NULL index, nested objects/arrays
- [x] T3 - full check: make (test, testcpp, test_hash_collisions) to verify C89/pedantic and no regressions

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
