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

## Plan (<= 10 lines)
Files: parson.h, parson.c, tests.c only; no build/dependency changes.
1. parson.h: prototypes for json_value_get_pointer / json_value_set_pointer.
2. parson.c: static pointer-token decoder (split on '/', ~1->'/', ~0->'~',
   reject other '~'); get: ""->root, object traversal by exact key, empty key.
3. get: array indices only (decimal, no leading zeros except "0", "-" invalid);
   missing path / scalar / malformed -> NULL; borrowed pointer otherwise.
4. set: resolve parent + last token; object parent -> json_object_set_value
   (frees old value); root "", malformed, missing path, non-container -> 0;
   array parent -> in-place item replace; ownership transfers only on success.
5. tests.c: register test_json_pointer in tests_main; cover root, nested object,
   empty key, ~0, ~1, invalid ~, index, leading zero, "-", out of range, scalar,
   set success, missing parent, root set, ownership on failure.
6. Full check: make test (C89/pedantic-errors build is the gate).

## Acceptance criteria
- json_value_get_pointer: ""->root; every non-empty pointer starts with '/';
  tokens split on '/'; ~1->'/', ~0->'~'; any other '~' escape is malformed.
- Object traversal by exact key; empty token addresses the empty key.
- Array traversal: decimal indices only, no leading zeros except "0"; "-" invalid.
- get returns borrowed pointer or NULL (missing, malformed, scalar reached).
- set replaces existing value, frees old; creates no containers; returns 1 on
  success, 0 for root "", malformed, missing path, non-container parent; on
  success new_value is owned by the tree, on failure caller still owns it.
- Only parson.c, parson.h, tests.c change; existing behavior unchanged.
- `make test` passes (compiles with -std=c89 -pedantic-errors); new tests
  registered in tests_main and leak-free (suite counts allocations).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - prototypes in parson.h; token decoding + get: root, object traversal, ~0/~1, empty key; first test (verify: make test)
- [x] T2 - get: array indices, leading zeros, "-", out of range, scalar -> NULL; tests (verify: make test)
- [x] T3 - implement set: object replace via json_object_set_value; root/malformed/missing -> 0; first tests (verify: make test)
- [x] T4 - set: array parents in-place; tests for missing parent, non-container, root, ownership on failure (verify: make test)
- [x] T5 - edge-case test sweep (invalid ~ escape, empty key in set, leaks) + full check (verify: make test)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.c:2085-2115 (json_object_set_value frees old value on replace),
  parson.c:740-780 & 1940-1960 (array items replace/free pattern), tests.c:104-152 (tests_main registration)
- Last evidence: T0 planning done; task list written to state.json (6 tasks)
- Open questions: none; note parson has no public array-set API, so set on array
  parents needs a static in-place helper in parson.c
