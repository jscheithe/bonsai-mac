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
- `int json_array_find(const JSON_Array *array, const JSON_Value *value, size_t *index);`
  declared in parson.h among the other json_array_* declarations (after
  json_array_get_count, parson.h:210).
- Implemented in parson.c among the json_array_get_* implementations (near
  parson.c:1557-1561). Returns 1 on match (first match position written to
  *index when index != NULL), 0 otherwise; returns 0 for NULL array or value;
  leaves *index unchanged on no match; does not modify array or value;
  comparison via json_value_equals (parson.c:2378).
- Builds clean with `make` (-std=c89 -pedantic-errors) and all existing tests
  still pass.
- New test suite in tests.c registered in tests_main (tests.c:133-145) covers:
  match at first position, match in middle, first of several matches, no match,
  empty array, NULL array, NULL value, NULL index, equal nested objects and
  arrays.
- `make test` passes with the new tests counted.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_array_find in parson.h and implement it in parson.c (verify: make)
- [x] T2 - Add test_suite_13 for json_array_find in tests.c, register it in tests_main (verify: make test)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:203-237 (json_array_* declarations); parson.c:1526-1570 (json_array_get_* implementations); parson.c:2378-2425 (json_value_equals); tests.c:54-72 (forward decls); tests.c:107-150 (tests_main); tests.c:518-532 (test_suite_6 style); tests.c:430-470 (array test style)
- Last evidence: (none)
- Open questions: (none)
