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

## Code layout (found by grep)
- Array API declarations: parson.h:203-211 (json_array_get_* block); put the
  new declaration right after `json_array_get_count` (parson.h:210).
- Array API implementation: parson.c:1526-1565 (json_array_get_value..count);
  add json_array_find after json_array_get_wrapping_value (~parson.c:1565).
- json_value_equals: parson.c:2378-2420; parson.h:122.
- Test runner: tests.c:104-150 (tests_main calls each suite); add a call to the
  new test function; suites are plain void functions registered by name.
- Build: Makefile `test` target compiles tests.c + parson.c with
  -std=c89 -pedantic-errors -DTESTS_MAIN.

## Acceptance criteria
- (T0: derive these from the goal)
- json_array_find returns 1 and writes the first matching index when an equal
  element exists; 0 and leaves *index untouched otherwise.
- NULL array or value yields 0; index may be NULL.
- Equal nested objects/arrays count as matches (json_value_equals semantics).
- `make test` passes with all new tests registered; `make all` (C + C++) passes.
- Only parson.c, parson.h, tests.c changed; no build-system or dependency changes.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare json_array_find in parson.h; implement it in parson.c; first smoke test
- [x] T2 - tests: match at first position, middle, first of several matches, no match, empty array
- [x] T3 - tests: NULL array, NULL value, NULL index, equal nested objects and arrays
- [x] T4 - full check: make test and make testcpp

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:195-240, parson.c:1520-1575, parson.c:2370-2425, tests.c:40-150, Makefile:1-22 (T0 grep only, T1 reads in full)
- Last evidence: (none)
- Open questions: (none)