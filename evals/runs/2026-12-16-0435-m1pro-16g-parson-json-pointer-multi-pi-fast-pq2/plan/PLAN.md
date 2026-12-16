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
- `json_value_get_pointer` / `json_value_set_pointer` declared in parson.h, implemented in parson.c, C89/pedantic clean; no build-system or dependency changes.
- "" resolves to root; non-empty pointers must start with '/'; tokens split on '/'; ~0 -> '~', ~1 -> '/', any other '~' escape is invalid.
- Object traversal by exact key (empty token addresses empty key); array traversal decimal index only, no leading zeros except "0", "-" invalid for get and set.
- get returns a borrowed pointer or NULL (missing path, malformed pointer, scalar traversal).
- set replaces and frees the old value, never creates missing containers; returns 1 on success, 0 for root "", malformed pointer, missing path, or non-container parent; on success the tree owns new_value, on failure the caller keeps it.
- tests.c covers: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal, set success, set missing parent, set root, ownership on failure.
- `make test`, `make testcpp`, `make test_hash_collisions` all report "Tests failed: 0".

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Header prototypes; implement json_value_get_pointer; first tests (root, nested object, array index), registered in main
- [x] T2 - get tests: empty key, ~0, ~1, invalid ~ escape, leading zero, "-", out of range, scalar traversal, missing '/' prefix
- [x] T3 - Implement json_value_set_pointer (replace, free old, no container creation, ownership); first set tests (success on object and array)
- [x] T4 - set tests: root, missing parent, non-container parent, malformed pointer, ownership on failure; final full check (test, testcpp, test_hash_collisions)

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
