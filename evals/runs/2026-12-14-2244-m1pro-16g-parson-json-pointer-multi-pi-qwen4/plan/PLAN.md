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

## Acceptance criteria
- T0: Tasks written to state.json and PLAN.md; no source files edited.
- T1: parson.h declares both new functions; parson.c has static helpers for
  pointer token splitting and array index validation; `make test` passes with a
  smoke test confirming get_pointer("") returns root.
- T2: json_value_get_pointer fully traverses objects and arrays; all error cases
  return NULL; tests cover root, nested object, empty key, ~0, ~1, invalid ~,
  array index, leading zero, "-", out of range, scalar traversal. `make test` passes.
- T3: json_value_set_pointer finds parent container, replaces value, frees old,
  respects ownership; smoke test passes. `make test` passes.
- T4: Tests cover set missing parent, set root, ownership on failure; full
  `make test` passes with zero failures.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add declarations to parson.h; implement pointer token parsing and array index validation helpers; add smoke test for get_pointer("")
- [ ] T2 - Implement json_value_get_pointer traversal; add tests for all get error cases and edge cases
- [ ] T3 - Implement json_value_set_pointer; add smoke test for successful set
- [ ] T4 - Add remaining set tests; run full make test

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes.
- A task's verify runs what it changed: a task that implements code adds a first test of it.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:1-274, tests.c:1-250, Makefile:1-24, parson.c:126-170, parson.c:1940-1990, parson.c:2090-2150
- Last evidence: T0 planned 4 tasks (T1-T4)
- Open questions: none