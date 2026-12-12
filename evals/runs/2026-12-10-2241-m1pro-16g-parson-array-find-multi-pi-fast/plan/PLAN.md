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
- `json_array_find` declared in parson.h among the json_array_* functions (after
  json_array_get_wrapping_value, parson.h:211) and implemented in parson.c
  (after json_array_get_count, parson.c:1557-1559).
- Returns 1 if any element equals `value` per json_value_equals, else 0.
- Writes the first matching position to *index when index != NULL; leaves
  *index unchanged on no match; returns 0 for NULL array or NULL value.
- Never modifies the array or value; caller keeps ownership of value.
- Builds clean with `make` (-std=c89 -pedantic-errors, C, C++ and
  -DPARSON_FORCE_HASH_COLLISIONS variants); no existing behavior changed.
- New tests in tests.c cover: match at first position, match in the middle,
  first of several matches, no match, empty array, NULL array, NULL value,
  NULL index, and equal nested objects and arrays.
- `make` (full: test, testcpp, test_hash_collisions) passes; test count rises.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_array_find in parson.h and implement it in parson.c (verify: make)
- [x] T2 - Tests: find semantics (first, middle, first of several, no match, empty array) (verify: make test)
- [x] T3 - Tests: edge cases (NULL array, NULL value, NULL index, nested equals) + full check (verify: make)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:203-211 (json_array_* declarations); parson.c:1557-1565
  (json_array_get_count / json_array_get_wrapping_value implementations, where
  json_array_find goes); parson.c:2378-2430 (json_value_equals); tests.c:55-140
  (test suite prototypes and main registration at tests.c:122-136); tests.c:612-660
  (test_suite_11/12 style).
- Last evidence: (none)
- Open questions: (none)
