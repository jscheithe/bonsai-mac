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
  is declared in parson.h next to the other json_array_* functions.
- json_array_find is implemented in parson.c, C89/pedantic-clean
  (built with `-std=c89 -pedantic-errors`).
- Returns 1 when an element equals `value` per json_value_equals, else 0.
- *index receives the first matching position; on no match *index is unchanged;
  index may be NULL.
- Returns 0 for NULL array or NULL value; array and value are never modified.
- tests.c covers: match at first position, match in the middle, first of several
  matches, no match, empty array, NULL array, NULL value, NULL index, and equal
  nested objects and arrays.
- `make` (test, testcpp, test_hash_collisions) passes with 0 failed tests and no
  new warnings.
- Only parson.c, parson.h, and tests.c are changed; build system untouched.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_array_find in parson.h next to json_array_* functions (parson.h:201-237)
- [x] T2 - Implement json_array_find in parson.c after json_array_get_wrapping_value (parson.c:1550-1566; see json_value_equals at parson.c:2378)
- [x] T3 - Tests: match at first position, middle, first of several matches (new test_json_array_find in tests.c after test_object_clear, tests.c:779-790)
- [x] T4 - Tests: no match leaves index unchanged, empty array
- [x] T5 - Tests: NULL array, NULL value, NULL index
- [x] T6 - Tests: equal nested objects and arrays
- [x] T7 - Register test_json_array_find in main() (tests.c:54-150)
- [x] T8 - Full check: make (test, testcpp, test_hash_collisions)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:201-237, parson.c:1550-1566, parson.c:2378-2405, tests.c:100-150, tests.c:762-790
- Last evidence: (none)
- Open questions: (none)
