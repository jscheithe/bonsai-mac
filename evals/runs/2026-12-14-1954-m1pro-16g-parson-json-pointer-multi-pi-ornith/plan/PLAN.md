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

Status: in_progress
Next: T1 - prototypes in the header; implement json_value_get_pointer: empty pointer -> root, token split, ~0 -> ~ and ~1 -> / decoding, invalid ~ escape, object by exact key (empty token -> empty key); a first smoke test of get in tests.c, registered in main

## Plan (5 tasks, one per session)
- T1 - prototypes in the header; implement json_value_get_pointer: empty pointer -> root, token split, ~0 -> ~ and ~1 -> / decoding, invalid ~ escape, object by exact key (empty token -> empty key); a first smoke test of get in tests.c, registered in main. verify: make test.
- T2 - get: array indices (decimal, no leading zeros except 0, "-" invalid for get); a test. verify: make test.
- T3 - tests for get: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal. verify: make test.
- T4 - implement json_value_set_pointer: replace value, free old, ownership rules; a first test. verify: make test.
- T5 - tests for set: success, missing parent, root, ownership on failure; then the full check: pedantic C89 build and every test target. verify: make test testcpp test_hash_collisions.

## Acceptance criteria
- (T1) Parson.h gains get_pointer prototype; parson.c implements json_value_get_pointer; tests.c gains a smoke test registered in test_main. `make test` passes.
- (T2) Array index traversal with decimal, no-leading-zero, "-" rejection; a test. `make test` passes.
- (T3) get covers root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal. `make test` passes.
- (T4) Parson.c implements json_value_set_pointer (replace + free old + ownership); a first test. `make test` passes.
- (T5) set covers success, missing parent, root, ownership on failure. `make test testcpp test_hash_collisions` passes with 0 failures and no leaks.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [ ] T1 - prototypes + json_value_get_pointer + first smoke test
- [ ] T2 - get: array indices
- [ ] T3 - tests for get
- [ ] T4 - implement json_value_set_pointer + first test
- [ ] T5 - tests for set + full check

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.c:126-167 (structures), parson.c:1410-1570 (object & array API), parson.c:1555-1720 (JSON value API), parson.c:1943-2135 (array replace + object set), parson.c:2291-2420 (remove, validate, equals), parson.h:135-255 (public API), tests.c:100-160 (tests_main), tests.c:661-720 (memory leaks), tests.c:900-945 (counted alloc).
- Last evidence: `make test` -> Tests failed: 0, Tests passed: 362.
- Open questions: (none)
