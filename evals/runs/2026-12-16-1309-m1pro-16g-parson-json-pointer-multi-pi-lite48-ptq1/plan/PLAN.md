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
  create missing containers. It returns 1 on success and 0 for root "", malformed
  pointers, missing paths, or a non-container parent. On success new_value becomes
  owned by the tree; on failure the caller still owns it.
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

Status: done
Next: (none)

## Acceptance criteria
- get: "" -> root; non-empty pointers start with '/'; ~1 -> '/', ~0 -> '~', other ~ escapes invalid; object traversal by exact key (empty token = empty key); array indices decimal, no leading zeros except "0", "-" invalid; returns borrowed pointer or NULL if path missing/malformed/scalar.
- set: "" and malformed pointers return 0; missing path or non-container parent returns 0; on success replaces value, frees old value, returns 1, new_value becomes owned by the tree; on failure caller keeps ownership of new_value; never creates missing containers.
- C89/pedantic (make builds with -std=c89 -pedantic-errors), no changes to existing behavior, only parson.c/parson.h/tests.c touched, `make` (all targets: test, testcpp, test_hash_collisions) green.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Prototypes in parson.h; implement json_value_get_pointer (token decode, object keys, array indices) with static helpers; first test test_json_pointer_get (root, nested object), registered in tests_main — verify: make test
- [x] T2 - Edge-case tests for json_value_get_pointer: empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal — verify: make test
- [x] T3 - Implement json_value_set_pointer (reuse traversal, json_object_set_value / json_array_replace_value, free old, ownership rules); first test test_json_pointer_set (success object key + array index, root "" returns 0), registered in tests_main — verify: make test
- [x] T4 - Failure-mode tests for json_value_set_pointer: missing parent, non-container parent, ownership on failure; final full check — verify: make (all targets)

## Notes
- Insertion anchors: parson.c end of file (after json_set_number_serialization_function, ~line 2494); prototypes after json_value_get_parent in parson.h:259; new test functions after test_object_clear (tests.c:779-789), registration after test_object_clear() in tests_main (tests.c:144).
- json_array_replace_value(array, i, value) and json_object_set_value(object, name, value) both free the old value and return JSONFailure if the target is missing — reuse them for set.
- Set semantics: pointer "" returns 0 (root is owned by the caller, not replaceable in place).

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
