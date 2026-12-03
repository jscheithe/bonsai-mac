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
- `json_value_get_pointer` / `json_value_set_pointer` declared in parson.h and
  implemented in parson.c; no other files touched (except tests.c).
- Empty pointer resolves to root; non-empty pointers must start with '/';
  ~1 -> '/', ~0 -> '~'; any other '~' escape makes the pointer malformed.
- Object traversal by exact key (empty token = empty key); array traversal by
  decimal index only, no leading zeros except "0", "-" invalid.
- get returns borrowed pointer or NULL (missing path, malformed pointer, scalar
  traversal). set replaces value, frees old value, never creates containers,
  returns 0 for ""/malformed/missing/non-container parent; ownership transferred
  only on success.
- Tests cover: root, nested object, empty key, ~0, ~1, invalid ~ escape, array
  index, leading zero, "-", out of range, scalar traversal, set success, set
  missing parent, set root, ownership on failure.
- `make test`, `make testcpp`, and `make test_hash_collisions` all pass
  (C89 -pedantic-errors build, no new dependencies).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add the two pointer prototypes to parson.h
- [x] T2 - Implement static pointer token decoder helper in parson.c
- [x] T3 - Implement json_value_get_pointer in parson.c
- [x] T4 - Implement json_value_set_pointer in parson.c
- [x] T5 - Add get tests: root, nested object, empty key, ~0, ~1, invalid ~ escape; register in main
- [x] T6 - Add get tests: array index, leading zero, "-", out of range
- [x] T7 - Add get tests: scalar traversal and malformed pointers
- [x] T8 - Add set tests: success (object key, array index), missing parent, set root, non-container parent
- [x] T9 - Add set tests: ownership on failure and old value freed on success
- [x] T10 - Full check: make test, make testcpp, make test_hash_collisions

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:1-274, Makefile:1-24, tests.c:1-150, tests.c:780-945
- Last evidence: (none)
- Open questions: (none)
