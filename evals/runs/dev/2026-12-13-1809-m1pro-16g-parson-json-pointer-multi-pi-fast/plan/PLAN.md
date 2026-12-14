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

## 10-line implementation plan
1. parson.h: declare json_value_get_pointer / json_value_set_pointer after json_value_get_parent (L259).
2. parson.c: implement json_value_get_pointer after json_value_get_parent (L1603):
   empty pointer -> root; non-empty must start with '/'; walk tokens.
3. Token decode: ~1 -> '/', ~0 -> '~'; any other '~' escape -> NULL.
4. Object step: json_object_get_value (exact key, empty token = empty key).
5. Array step: decimal digits only, no leading zeros except "0", "-" invalid;
   use json_array_get_value (parson.c:1526), out of range -> NULL.
6. Scalar traversal -> NULL.
7. parson.c: implement json_value_set_pointer after get_pointer: traverse,
   replace via json_object_set_value / json_array_replace_value, free old,
   attach new_value as owned; return 0 for ""/malformed/missing/non-container.
8. tests.c: new test suite (test_suite_13) registered in tests_main after test_object_clear.
9. C89/pedantic: no // comments, declare locals at block start, no mixed declarations.
10. Verify with `make test` (and final full check: test, testcpp, test_hash_collisions).

Status: done
Next: (none)

## Acceptance criteria
- (T0: derive these from the goal)
- get: "" returns root; non-empty pointer must start with '/'; ~1 -> '/', ~0 -> '~', other ~ escapes invalid; object keys exact (empty token = empty key); array indices decimal, no leading zeros except "0", "-" invalid; NULL for missing path, malformed pointer, or scalar traversal.
- set: replaces value at path and frees old; does not create missing containers; returns 1 on success, 0 for root "", malformed pointer, missing path, or non-container parent; ownership transferred on success, caller keeps ownership on failure.
- Tests in tests.c cover: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal, set success, set missing parent, set root, ownership on failure; registered in the test runner.
- `make test`, `make testcpp`, `make test_hash_collisions` all pass; C89/-pedantic-errors build clean; no other files or build system changed.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare new API in parson.h; implement json_value_get_pointer (token decoding, object key lookup, array index validation); first smoke tests (root, nested object) in tests.c
- [x] T2 - get tests: empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal
- [x] T3 - implement json_value_set_pointer (replace, free old, no container creation, ownership rules); first set success test
- [x] T4 - set tests: missing parent, root "", malformed pointer, non-container parent, ownership on failure
- [x] T5 - final full check: make test, make testcpp, make test_hash_collisions; confirm no regressions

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
