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
- `json_value_get_pointer` and `json_value_set_pointer` declared in parson.h and implemented in parson.c; only parson.c, parson.h, tests.c changed.
- Empty pointer "" resolves to root; every non-empty pointer must start with '/'.
- Tokens: ~1 -> '/', ~0 -> '~'; any other '~' escape is malformed.
- Object traversal by exact key; empty token addresses empty key.
- Array indices decimal only, no leading zeros except "0"; "-" invalid for get and set.
- get returns borrowed pointer, NULL on missing/malformed path or scalar traversal.
- set replaces existing value, frees old, never creates missing containers; returns 0 for root "", malformed pointer, missing path, non-container parent; on success new_value is owned by tree, on failure caller keeps ownership.
- C89/pedantic build passes (make, make test, make testcpp, make test_hash_collisions); existing tests still pass.
- tests.c covers: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal, set success, set missing parent, set root, ownership on failure.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add json_value_get_pointer / json_value_set_pointer prototypes to parson.h (parson.h:239-260)
- [x] T2 - parson.c: static token decoder (unescape ~1->/, ~0->~, invalid ~ escape rejected) (parson.c:1418-1460)
- [x] T3 - parson.c: static array index parser (decimal, no leading zeros, "-" invalid) (parson.c:1526-1560)
- [x] T4 - parson.c: implement json_value_get_pointer (walk, borrowed pointer, NULL on missing/malformed/scalar) (parson.c:1418-1640)
- [x] T5 - parson.c: implement json_value_set_pointer (replace, free old, ownership rules) (parson.c:1943-2130)
- [x] T6 - tests.c: test_json_pointer_get (root, nested object, empty key, ~0, ~1, bad escape, index, leading zero, "-", out of range, scalar traversal) (tests.c:41-945)
- [x] T7 - tests.c: test_json_pointer_set (success, missing parent, set root, ownership on failure) (tests.c:41-945)
- [x] T8 - Full check: make (test, testcpp, test_hash_collisions) all pass

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
