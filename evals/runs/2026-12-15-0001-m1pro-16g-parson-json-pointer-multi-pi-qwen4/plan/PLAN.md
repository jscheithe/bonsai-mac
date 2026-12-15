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
- `json_value_get_pointer` / `json_value_set_pointer` declared in parson.h, implemented in parson.c (C89/pedantic clean under `make test`).
- get: "" -> root; tokens split on '/'; ~0 -> '~', ~1 -> '/', other ~ escapes invalid; object by exact key incl. empty key; array indices decimal, no leading zeros except "0", "-" invalid; missing/malformed/scalar -> NULL.
- set: replaces in place, frees old value, never creates containers; 1 on success (tree owns new_value), 0 for root "", malformed, missing, non-container parent (caller keeps new_value).
- tests.c covers all required cases and the runner registers the new suite; `make test` (and testcpp/test_hash_collisions) pass with no new leaks.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - prototypes; token decode helper; get root case; first test (root "", missing leading '/')
- [x] T2 - get: object traversal (exact key, empty key); tests for nested object, empty key, decoded keys
- [x] T3 - get: array indices + malformed/scalar/invalid-~ tests
- [x] T4 - set: replace, free old, ownership rules; first success test
- [x] T5 - set tests: root "", malformed, missing parent, non-container, ownership on failure
- [x] T6 - full check: make test testcpp test_hash_collisions

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:139-249 (API), tests.c:120-150 (main/runner), Makefile (CFLAGS = -std=c89 -pedantic-errors, so `make test` is the pedantic check)
- parson.c internals to reuse: json_object_remove_internal (parson.c:648), json_object_get_value (1418), json_array_get_value (1526); no public set-value API exists, so set manipulates container internals directly
- Last evidence: (none)
- Open questions: none; T4 should confirm how object hash-table and array item storage are mutated in place (read parson.c:600-750, 1400-1540 first)
