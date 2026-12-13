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
- json_array_find declared in parson.h next to the other json_array_* functions
  (after json_array_get_count, parson.h:210).
- Implemented in parson.c after json_array_get_count (parson.c:1557-1561).
- Returns 1 iff an element equals value per json_value_equals; first matching
  index written to *index when index is non-NULL; left unchanged on no match.
- Returns 0 for NULL array or NULL value; index may be NULL.
- Array and value not modified; caller keeps ownership of value.
- Builds clean under -std=c89 -pedantic-errors and g++; all existing tests pass
  (no behavior change); new tests registered in main and pass.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_array_find in parson.h and implement in parson.c
- [x] T2 - Add test_array_find to tests.c and register it in main
- [x] T3 - Full check: all make targets pass and report results

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:195-240 (array API declarations), parson.c:1520-1570
  (json_array_get_value/get_count block, insertion point), tests.c:50-150
  (test declarations + main registration), tests.c:775-840 (test_object_clear
  template for a standalone test function).
- Last evidence: (none)
- Open questions: (none)
