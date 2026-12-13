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

## 10-line implementation outline
- parson.h: declare json_value_get_pointer / json_value_set_pointer in JSON Value section.
- parson.c (JSON Value API section): static helpers json_pointer_validate +
  json_pointer_decode_token (~0 -> ~, ~1 -> /, other ~ invalid, require leading /).
- parson.c: json_value_get_pointer walks objects (exact key) and arrays (decimal
  indices, no leading zeros, "-" invalid); NULL for missing/malformed/scalar.
- parson.c: json_value_set_pointer reuses helpers; replaces via
  json_object_set_value / json_array_replace_value; frees old; no container creation.
- tests.c: new test functions test_json_pointer_get_1..3 and test_json_pointer_set_1..2,
  registered in main (declaration + call only).
- Build with `make test` (C89 pedantic); final check `make` runs all three suites.

## Acceptance criteria
- Both prototypes declared in parson.h, defined in parson.c, C89 -pedantic-errors clean.
- get: "" returns root; non-empty pointer must start with '/'; ~0 decodes to ~, ~1 to /,
  any other ~ escape invalid; object keys exact (empty token = empty key); array indices
  decimal only, no leading zeros except "0", "-" invalid; NULL on missing/malformed/scalar.
- set: returns 0 for "" root, malformed pointer, missing path, non-container parent;
  on success frees old value and takes ownership of new_value; on failure caller keeps
  ownership; never creates missing containers.
- tests.c covers: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index,
  leading zero, "-", out of range, scalar traversal, set success, set missing parent,
  set root, ownership on failure.
- `make` passes (test, testcpp, test_hash_collisions) with all tests passing; existing
  behavior unchanged.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add prototypes of json_value_get_pointer and json_value_set_pointer to parson.h
- [x] T2 - Implement json_value_get_pointer in parson.c with static pointer/token helpers
- [x] T3 - Implement json_value_set_pointer in parson.c
- [x] T4 - Tests: get pointer root, nested object, empty key, ~0, ~1; register in test runner
- [x] T5 - Tests: get pointer invalid ~ escape, array index, leading zero, "-", out of range
- [x] T6 - Tests: get pointer scalar traversal and NULL inputs
- [x] T7 - Tests: set pointer success, missing parent, root "", non-container parent
- [x] T8 - Tests: set pointer ownership on failure and freeing of old value
- [x] T9 - Full build and test run: make (test, testcpp, test_hash_collisions)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:1-274, parson.c:1410-1700, parson.c:1935-2120, tests.c:30-160
- Last evidence: (none)
- Open questions: (none)
