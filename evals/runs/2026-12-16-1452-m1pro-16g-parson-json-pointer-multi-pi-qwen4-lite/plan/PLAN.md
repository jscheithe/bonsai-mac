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

## Acceptance criteria
- `make test` passes with the new pointer tests registered in tests.c; existing
  suites keep passing (no behavior changes).
- Build stays C89 with `-Wall -Wextra -std=c89 -pedantic-errors`.
- get: "" -> root; "/a/b" object traversal; ~0/~1 decoding; empty key ""-> key "";
  array indices (no leading zeros except "0"); "-" invalid; NULL on missing,
  malformed, or scalar traversal.
- set: returns 1 and replaces (frees old) when the path exists under a container
  parent; 0 for "", malformed, missing path, non-container parent; new_value owned
  by tree on success, caller-owned on failure.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare both functions in parson.h; implement json_value_get_pointer
      (token decoding ~0/~1, object keys, array indices) with a first smoke test
      (root "", nested object, one array index) registered in tests.c main
      - files: parson.h, parson.c, tests.c
      - read: parson.h:130-270, parson.c:2092-2134, tests.c:50-70, tests.c:110-150
      - verify: make test
- [x] T2 - tests for get: empty key, invalid ~ escape, leading zero, "-",
      out of range, scalar traversal, pointer not starting with '/', NULL pointer
      - files: tests.c (test_suite_pointer_get)
      - verify: make test
- [x] T3 - implement json_value_set_pointer: replace existing value at path, free
      old, ownership rules, 1/0 returns; first set tests (replace object key,
      replace array index, success return)
      - files: parson.c, tests.c
      - verify: make test
- [x] T4 - tests for set: root "", malformed pointer, missing parent path,
      non-container parent, ownership on failure (caller keeps new_value)
      - files: tests.c (test_suite_pointer_set)
      - verify: make test
- [x] T5 - final check: make test (full suite, C89 -pedantic-errors build),
      confirm no regressions
      - verify: make test

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: state.json per-task read_ranges (parson.h:130-270, parson.c:2092-2134, tests.c:50-150)
- Existing helpers: json_object_get_value, json_array_get_value,
  json_object_set_value (parson.c:2092, frees old value on replace),
  json_array_append_value; tests.c registers suites in main (~line 127) and uses
  counted_malloc/counted_free + g_tests_failed for leak-aware runs.
- Last evidence: planning only
- Open questions: none; test data files under tests/ available if needed