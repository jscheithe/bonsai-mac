# Plan

Goal:
Work in this repository. Modify only parson.c, parson.h, and tests.c. Do not
change the build system or add dependencies.

Implement RFC 6901 JSON Pointer support and add it to the public API:

  JSON_Value *json_value_get_pointer(const JSON_Value *root, const char *pointer);
  int json_value_set_pointer(JSON_Value *root, const char *pointer, JSON_Value *new_value);

Required semantics:
- The empty pointer "" resolves to root. Every non-empty pointer starts with '/'.
- Tokens are separated by '/'. In a token, ~1 decodes to '/' and ~0 to '~'. Any
  other '~' escape is invalid.
- Object traversal is by exact key; the empty token addresses the empty key.
- Array traversal accepts decimal indices only, with no leading zeros except "0";
  "-" is invalid for get and set.
- get returns a borrowed pointer into root, or NULL if the path is missing,
  malformed, or traversal reaches a scalar.
- set replaces the existing value at the path and frees the old value. It must not
  create missing containers. It returns 0 for root "", malformed pointers, missing
  paths, or a non-container parent. On success new_value becomes owned by the tree;
  on failure the caller still owns it.
- Keep C89/pedantic compatibility. Do not change existing behavior.

Process:
1. Before editing, write a plan of at most 10 lines naming the functions/files you
   will change.
2. Implement, then add tests to tests.c covering: root, nested object, empty key,
   ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar
   traversal, set success, set missing parent, set root, and ownership on failure.
3. Run `make test`. If it fails, fix and rerun. Only change the test runner to
   register new tests.
4. Report the plan, changed files, test output, and any edge case you are unsure
   about.

## Plan (functions/files)
1. T1: parson.h — add 2 prototypes; parson.c — static token decoder + index parser
2. T2: parson.c — json_value_get_pointer (walk tokens, object/array, scalar -> NULL)
3. T3: parson.c — json_value_set_pointer (replace at path, free old, ownership)
4. T4: tests.c — test_suite_13: get tests (root, nested, empty key, ~0, ~1,
   invalid escape, index, leading zero, "-", out of range, scalar traversal)
5. T5: tests.c — test_suite_14: set tests (success, missing parent, root,
   ownership on failure)
6. T6: full `make` (test + testcpp + test_hash_collisions); fix regressions

## Acceptance criteria
- `make` (test + testcpp + test_hash_collisions) passes with C89 pedantic.
- json_value_get_pointer: "" -> root; non-empty must start with '/'; ~1 -> '/',
  ~0 -> '~', other '~' escapes -> NULL; object by exact key (empty token = empty
  key); array index decimal, no leading zeros except "0", "-" invalid; NULL for
  missing path, malformed pointer, or scalar traversal.
- json_value_set_pointer: returns 0 for "", malformed pointer, missing path, or
  non-container parent; on success replaces value, frees old, tree owns new_value;
  on failure caller still owns new_value.
- No missing container creation; no change to existing behavior; only parson.c,
  parson.h, tests.c modified.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add prototypes to parson.h; implement token decoder + index parser in parson.c
- [x] T2 - Implement json_value_get_pointer in parson.c
- [x] T3 - Implement json_value_set_pointer in parson.c
- [x] T4 - Add get_pointer tests (root, nested, empty key, escapes, invalid escape, index, leading zero, '-', out of range, scalar traversal)
- [x] T5 - Add set_pointer tests (success, missing parent, root, ownership on failure)
- [x] T6 - Full check: make test + testcpp + test_hash_collisions; fix anything broken

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:115-135, parson.h:240-265, parson.c:156-203, parson.c:1418-1430, parson.c:1493-1560, tests.c:41-200
- Last evidence: (none)
- Open questions: (none)
