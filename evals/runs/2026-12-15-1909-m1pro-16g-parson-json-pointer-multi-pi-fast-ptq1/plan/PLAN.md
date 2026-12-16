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

## Plan (files/functions to change)
1. parson.h: declare json_value_get_pointer / json_value_set_pointer in the
   "JSON Value" section (after json_value_get_parent, ~line 256).
2. parson.c: static prototypes near line 167; json_value_get_pointer after
   json_object_getn_value (~line 660) with token decode + object traversal.
3. parson.c: array traversal for get (decimal index, no leading zeros, "-"
   invalid, out-of-range, scalar traversal -> NULL).
4. parson.c: json_value_set_pointer using json_object_set_value (2092) and
   json_array_replace_value (1943); free old value, ownership rules.
5. tests.c: new test functions (test_pointer_get, test_pointer_set) registered
   in tests_main (~line 104) — only the runner is changed.

Status: in_progress
Next: T4 - set tests: success, missing parent, set root "", ownership on failure; full check: make test + make testcpp + make test_hash_collisions (C89/pedantic build clean, all suites pass)

## Acceptance criteria
- `json_value_get_pointer` / `json_value_set_pointer` declared in parson.h and
  implemented in parson.c, C89/pedantic clean (`make test`, `make testcpp`,
  `make test_hash_collisions` compile with no warnings).
- get: "" returns root; tokens split on '/'; ~1 -> '/', ~0 -> '~', other '~' -> NULL;
  object keys exact (empty token = empty key); array indices decimal, no leading
  zeros except "0", "-" invalid, out-of-range -> NULL; traversal reaching a scalar
  -> NULL; missing key/index -> NULL; result is a borrowed pointer.
- set: replaces value at path, frees old value, returns 1; returns 0 for root "",
  malformed pointer, missing path, non-container parent; does not create missing
  containers; on success new_value is owned by the tree, on failure caller owns it.
- tests.c covers: root, nested object, empty key, ~0, ~1, invalid ~ escape, array
  index, leading zero, "-", out of range, scalar traversal, set success, set missing
  parent, set root, ownership on failure; new tests registered in tests_main.
- `make test` passes; existing test suites unchanged and passing; no changes to
  build system or other files.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare API in parson.h; implement get: root/"" pointer, token decoding (~0, ~1, invalid ~), object traversal by exact key incl. empty key; first get tests (root, nested object, empty key, ~0, ~1, invalid ~) registered in tests_main (verify: make test)
- [x] T2 - get: array traversal — decimal indices, no leading zeros except "0", "-" invalid, out-of-range, scalar traversal returns NULL; tests (verify: make test)
- [x] T3 - Implement json_value_set_pointer: replace value, free old, ownership rules, no missing-container creation, return 1/0; first set test (success) (verify: make test)
- [ ] T4 - set tests: success, missing parent, set root "", ownership on failure; full check: make test + make testcpp + make test_hash_collisions (verify: make test && make testcpp && make test_hash_collisions)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:240-274, parson.c:160-210, parson.c:630-660, parson.c:1943-1960, parson.c:2092-2110, tests.c:104-150, tests.c:840-945
- Last evidence: (none)
- Open questions: (none)
