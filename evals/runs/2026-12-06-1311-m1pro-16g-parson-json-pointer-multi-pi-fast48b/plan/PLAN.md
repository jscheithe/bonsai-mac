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

Status: in_progress
Next: T3 - Static helper: parse decimal index token (no leading zeros, '-' invalid, overflow-safe via count)

## Acceptance criteria
- `json_value_get_pointer`/`json_value_set_pointer` declared in parson.h and implemented in parson.c
- Empty pointer "" resolves to root; non-empty pointers must start with '/'
- ~1 -> '/', ~0 -> '~', any other ~ escape is invalid
- Object traversal by exact key; empty token addresses empty key
- Array indices: decimal only, no leading zeros except "0", "-" invalid
- get returns borrowed pointer; NULL on missing/malformed path or scalar traversal
- set replaces + frees old value, never creates containers; returns 0 for "", malformed, missing path, or non-container parent; ownership: tree owns on success, caller keeps on failure
- C89/pedantic build passes; `make test`, `make testcpp`, `make test_hash_collisions` all pass with no regressions
- tests.c covers: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal, set success, set missing parent, set root, ownership on failure

## Implementation notes
- parson.h: prototypes after json_value_get_parent (parson.h:253)
- parson.c: static helpers before "JSON Value API" section (parson.c:1568); public fns after json_value_get_parent (parson.c:1609)
- Index parse is overflow-safe by early-failing when value >= array count
- set reuses json_object_set_value / json_array_replace_value

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare get/set pointer prototypes in parson.h
- [x] T2 - Static helper: decode pointer token (~1 -> /, ~0 -> ~, other ~ invalid)
- [ ] T3 - Static helper: parse decimal index token (no leading zeros, '-' invalid, overflow-safe via count)
- [ ] T4 - Implement json_value_get_pointer (empty -> root, walk objects/arrays)
- [ ] T5 - Implement json_value_set_pointer (replace, free old, ownership rules, returns 0 on fail)
- [ ] T6 - Tests: get pointer basic (root, nested object, empty key, ~0, ~1, invalid ~ escape); register suite
- [ ] T7 - Tests: get pointer arrays (index, leading zero, '-', out of range, scalar traversal)
- [ ] T8 - Tests: set pointer (success, missing parent, set root, ownership on failure)
- [ ] T9 - Final check: make test, make testcpp, make test_hash_collisions all pass

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
