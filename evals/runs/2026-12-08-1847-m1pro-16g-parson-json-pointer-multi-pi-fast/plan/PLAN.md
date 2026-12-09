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

Status: done
Next: (none)

## Acceptance criteria
- `make` (targets: test, testcpp, test_hash_collisions) succeeds: C89 pedantic build, no new warnings, all tests pass.
- `json_value_get_pointer` and `json_value_set_pointer` are declared in parson.h and implemented in parson.c with the required RFC 6901 semantics (root "", token splits, ~0/~1, invalid escapes, decimal indices without leading zeros, "-" invalid, no creation of missing containers, borrowed pointer for get, ownership transfer for set).
- tests.c contains registered tests covering: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal, set success, set missing parent, set root, ownership on failure.
- Only parson.c, parson.h, and tests.c are modified; build system untouched.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add prototypes of json_value_get_pointer / json_value_set_pointer to parson.h (verify: make)
- [x] T2 - Implement json_value_get_pointer in parson.c with token decode and index parse helpers (verify: make)
- [x] T3 - Implement json_value_set_pointer in parson.c (verify: make)
- [x] T4 - Add json pointer get tests to tests.c and register the suite (verify: make test)
- [x] T5 - Add json pointer set tests to tests.c and register the suite (verify: make test)
- [x] T6 - Full check: C89 pedantic build of all targets and complete test run (verify: make)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
