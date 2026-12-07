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

Status: in_progress
Next: T3 - Tests: match at first, middle, and first of several matches

## Acceptance criteria
- `json_array_find` declared in parson.h in the JSON Array section (next to
  the other json_array_* functions) and implemented in parson.c.
- Returns 1 when the array contains an element equal to `value` per
  `json_value_equals`; 0 otherwise.
- On a match, `*index` is set to the position of the first matching element;
  on no match, `*index` is left unchanged.
- Returns 0 for NULL array or NULL value; a NULL index pointer is accepted.
- The array and value are not modified; caller keeps ownership of value.
- Build stays C89/pedantic (`make` compiles clean, no new warnings).
- New tests registered in the test runner in the same task that writes them;
  `make test` passes with a higher test count than before.
- Only parson.c, parson.h, and tests.c are modified; build system untouched.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_array_find in parson.h (parson.h:230-240, after json_array_append_null)
- [x] T2 - Implement json_array_find in parson.c (after json_array_append_null, ~parson.c:2090)
- [ ] T3 - Tests: match at first, middle, and first of several matches (new test_array_find, register in tests_main)
- [ ] T4 - Tests: no match and empty array (*index left unchanged on no match)
- [ ] T5 - Tests: NULL array, NULL value, NULL index
- [ ] T6 - Tests: equal nested objects and arrays
- [ ] T7 - Full verification and report (make: C, C++, hash collision targets)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:201-237 (array declarations), parson.c:1527-1560 (json_array_get_value/count), parson.c:2075-2095 (json_array_append_null end), parson.c:2378-2390 (json_value_equals), tests.c:54-79 (test prototypes), tests.c:107-145 (tests_main registration), tests.c:779-792 (last test function).
- json_value_equals is public (parson.h:122), so parson.c can call it directly.
- Test convention: `TEST(...)` macro, one function per group, registered in tests_main; `make` builds and runs C, C++ and hash-collision test binaries.
- Last evidence: (none)
- Open questions: (none)
