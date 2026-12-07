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

## Functions / files to change (10-line plan)
- parson.h:259+ add prototypes json_value_get_pointer, json_value_set_pointer.
- parson.c: add static json_pointer_decode_token (handles ~1 ~0 escapes).
- parson.c: add static json_pointer_parse_index (decimal, no leading zeros).
- parson.c: add json_value_get_pointer (walk root via object keys / array indices).
- parson.c: add json_value_set_pointer (reuse json_object_set_value / json_array_replace_value).
- tests.c: register test_pointer_get_1..4, test_pointer_set_1..3 in main.
- tests.c: cover root, nested, empty key, ~0, ~1, invalid escape, indices.
- tests.c: cover leading zero, "-", out of range, scalar traversal, missing path.
- tests.c: cover set success, set root, set missing parent, ownership.
- Makefile/CMakeLists.txt: unchanged (verify via `make test`).

Status: done
Next: (none)

## Acceptance criteria
- `make test` passes with new tests (test binary, C89 + pedantic-errors, no new warnings).
- json_value_get_pointer: "" -> root; "/a/b" walks objects by exact key (empty key allowed);
  ~1 -> '/', ~0 -> '~', any other ~ escape -> NULL; arrays accept only decimal indices,
  no leading zeros except "0", "-" invalid; NULL on missing path, malformed pointer, or
  traversal through a scalar.
- json_value_set_pointer: returns 0 for root "", malformed pointer, missing path, or
  non-container parent; replaces (and frees) the old value; does not create missing
  containers; new_value owned by tree on success, still owned by caller on failure.
- All required test cases present in tests.c and executed by `make test`.
- No changes to build system or other files; existing behavior unchanged.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add json_value_get_pointer / json_value_set_pointer prototypes to parson.h
- [x] T2 - Implement static helper json_pointer_decode_token in parson.c (~1 -> /, ~0 -> ~, invalid escape -> NULL)
- [x] T3 - Implement static helper json_pointer_parse_index in parson.c (decimal, no leading zeros except "0", reject "-" and overflow)
- [x] T4 - Implement json_value_get_pointer in parson.c (empty pointer -> root, walk objects/arrays, NULL on missing/malformed/scalar)
- [x] T5 - Implement json_value_set_pointer in parson.c (root "" = replace root, free old value, no container creation, ownership rules)
- [x] T5b - Fix NULL deref in json_value_get_pointer (p set to NULL after last token, loop condition derefs p; crashes on any pointer not ending with '/')
- [x] T5c - Fix json_pointer_decode_token off-by-one (escape consumes 2 input chars, output index advances 1) and get_pointer "/" (single empty token should address empty key, not root)
- [x] T6 - Tests: get root (""), nested object, empty key
- [x] T7 - Tests: get ~0, ~1, invalid ~ escape, key containing '~' or '/'
- [x] T8 - Tests: get array index, leading zero, "-", out of range
- [x] T9 - Tests: get scalar traversal, pointer not starting with '/', NULL root
- [x] T10 - Tests: set success (object key, array index), set root ""
- [x] T11 - Tests: set missing parent, set non-container parent, set malformed pointer
- [x] T12 - Tests: ownership on failure (caller keeps new_value) and on success (tree owns it)
- [x] T13 - Final full check: make test, make testcpp, make test_hash_collisions; no new warnings

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:240-265; parson.c:1569-1625, 1943-1950, 2092-2100; tests.c:60-145, 779-810
- Last evidence: (none)
- Open questions: none
