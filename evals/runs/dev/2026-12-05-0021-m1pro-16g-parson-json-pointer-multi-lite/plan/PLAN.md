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

## Plan (functions/files to change)
1. parson.h: add prototypes for json_value_get_pointer / json_value_set_pointer
2. parson.c: add static token decoder + json_value_get_pointer
3. parson.c: add json_value_set_pointer (no new containers, ownership rules)
4. tests.c: new test_suite_13 (get: root/nested/empty key/escapes/arrays/scalar)
5. tests.c: test_suite_13 (set: success/missing parent/root/ownership)
6. tests.c: register test_suite_13 in main
7. Verify: make test, make testcpp, make test_hash_collisions

Status: in_progress
Next: T7 - Add set tests: set success, set missing parent, set root, ownership on failure

## Acceptance criteria
- json_value_get_pointer("") returns root; "/a" resolves by exact key (incl. empty key).
- "~0" decodes to "~", "~1" to "/"; any other "~" escape makes the pointer invalid.
- Array indices: decimal only, no leading zeros except "0", "-" invalid.
- get returns borrowed pointer, NULL on missing path, malformed pointer, or
  traversal into a scalar.
- set replaces in place, frees the old value, never creates missing containers;
  returns 0 on "" (root path), malformed pointer, missing path, or non-container
  parent; on success new_value is owned by the tree, on failure the caller keeps it.
- All existing tests still pass; build stays C89/pedantic (make test, make testcpp,
  make test_hash_collisions clean).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add json_value_get_pointer / json_value_set_pointer prototypes to parson.h
- [x] T2 - Implement json_value_get_pointer in parson.c with static token decoder helper
- [x] T3 - Implement json_value_set_pointer in parson.c (no new containers, ownership rules)
- [x] T4 - Add test_suite_13 to tests.c: get pointer root, nested object, empty key
- [x] T5 - Add get tests: ~0, ~1, invalid ~ escape, missing key, missing index
- [x] T6 - Add get tests: array index, leading zero, "-", out of range, scalar traversal
- [ ] T7 - Add set tests: set success, set missing parent, set root, ownership on failure
- [ ] T8 - Register test_suite_13 in tests.c main and run full suite
- [ ] T9 - Final verification: make test, make testcpp, make test_hash_collisions clean

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
