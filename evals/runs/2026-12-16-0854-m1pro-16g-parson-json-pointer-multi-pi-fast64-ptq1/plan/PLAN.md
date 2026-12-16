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

Plan (functions/files to change):
1. parson.h: declare json_value_get_pointer + json_value_set_pointer in JSON Value section.
2. parson.c: static token decode + array-index parse helpers; json_value_get_pointer in JSON Value API section.
3. parson.c: json_value_set_pointer in JSON Value API section (reuses helpers; json_object_set_value / json_array_replace_value for replace+free).
4. tests.c: test_suite_13 (get) + test_suite_14 (set), registered in main.

Notes:
- is_decimal (parson.c:412) is NOT suitable for array indices (accepts "0.5", "-5"); write a strict decimal-index helper (digits only, no leading zeros except "0").
- set: check key presence / index bounds BEFORE replacing (no create missing containers); return 0 for root "".
- On set failure the caller keeps ownership of new_value (do not free).

Status: done
Next: (none)

## Acceptance criteria
- (T0: derive these from the goal)
- (T1) `make test` passes with get_pointer declared in parson.h, implemented in parson.c, and a registered smoke test in tests.c.
- (T2) All get_pointer cases pass: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal.
- (T3) `make test` passes with set_pointer implemented (no container creation, old value freed, ownership rules) and a registered smoke test.
- (T4) `make` (test + testcpp + test_hash_collisions) passes; all set_pointer cases covered (success, missing parent, set root, non-container parent, ownership on failure); full suite green.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare pointer API in parson.h; implement json_value_get_pointer + static token decode/index helpers; first smoke test in tests.c, registered in main (verify: make test)
- [x] T2 - get_pointer tests: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal (verify: make test)
- [x] T3 - implement json_value_set_pointer (no create, replace + free old, ownership rules); first smoke test in tests.c, registered in main (verify: make test)
- [x] T4 - set_pointer tests: success, missing parent, set root, non-container parent, ownership on failure; full check (verify: make)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:160-274 (JSON Value decls); parson.c:1568-1730 (JSON Value API section), parson.c:412-427 (is_decimal), parson.c:1900-2010 (json_array_replace_value area); tests.c:100-154 (main), tests.c:388-522 (test_suite_5 style)
- Last evidence: (none)
- Open questions: (none)
