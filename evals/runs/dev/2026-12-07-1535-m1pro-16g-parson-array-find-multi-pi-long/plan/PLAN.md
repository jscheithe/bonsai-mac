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

## Key locations (from T0 exploration)
- parson.h:203-237 — json_array_* API block; prototype goes after
  json_array_get_wrapping_value (line 211).
- parson.c:31 — includes "parson.h", so json_value_equals (parson.h:122,
  defined parson.c:2378) is already declared; no forward declaration needed.
- parson.c:1526-1565 — json_array_get_* implementations; implementation goes
  after json_array_get_wrapping_value (line 1565).
- tests.c:41-48 — TEST(A) macro; tests.c:54-72 — test function declarations;
  tests.c:127-144 — main call list; tests.c:612+ — test_suite_11 style.
- Makefile: test/testcpp/test_hash_collisions all compile tests.c + parson.c
  with -std=c89 -pedantic-errors.

## Acceptance criteria
- json_array_find declared in parson.h next to the other json_array_* functions.
- json_array_find implemented in parson.c: returns 1/0 per json_value_equals;
  writes *index only on first match and only when index != NULL; returns 0 for
  NULL array or NULL value; index may be NULL; does not modify array or value;
  caller keeps ownership.
- C89/pedantic build passes with no new warnings (make: test, testcpp,
  test_hash_collisions).
- tests.c contains test_array_find covering all 9 required scenarios, declared
  and registered in main (no other runner changes).
- `make test` passes with a higher passed count than before.
- Only parson.c, parson.h, and tests.c are changed.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_array_find prototype in parson.h next to json_array_* functions
- [x] T2 - Implement json_array_find in parson.c after json_array_get_wrapping_value
- [x] T3 - Add test_array_find: first/middle/first-of-several matches and no match; declare and register in main
- [x] T4 - Add test_array_find cases: empty array, NULL array, NULL value, NULL index (unchanged)
- [x] T5 - Add test_array_find cases: equal nested objects, equal nested arrays, array not modified after find
- [x] T6 - Full build: make (test, testcpp, test_hash_collisions) with C89 pedantic flags; confirm no new warnings and tests pass
- [x] T7 - Report changed files and test output

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:203-237; parson.c:1520-1585, parson.c:2378-2430; tests.c:41-150, tests.c:612-700
- Last evidence: (none yet)
- Open questions: (none)
