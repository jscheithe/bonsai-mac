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

## Changes (files and functions)
- parson.h: declare json_value_get_pointer, json_value_set_pointer.
- parson.c: static json_pointer_decode_token (escape decoding, ~1/~0, reject other).
- parson.c: static json_pointer_parse_index (decimal, no leading zeros, overflow-safe).
- parson.c: json_value_get_pointer + static json_pointer_resolve (object/array walk).
- parson.c: json_value_set_pointer (replace + free old, no container creation).
- tests.c: test groups for get (root/nested/empty key/~0/~1/invalid ~/index/leading
  zero/-/out of range/scalar) and set (success/missing parent/root/non-container/
  ownership on failure).

Status: done
Next: (none)

## Acceptance criteria
- json_value_get_pointer returns a borrowed pointer for valid paths (root, nested,
  empty key, ~0, ~1, array index) and NULL for missing paths, malformed pointers,
  invalid ~ escapes, leading-zero indices, "-", out-of-range indices, and scalar
  traversal.
- json_value_set_pointer replaces the value at a valid path, frees the old value,
  and returns non-zero on success; returns 0 for root "", malformed pointers,
  missing paths, and non-container parents without creating containers.
- On set failure the caller still owns new_value; on success the tree owns it.
- All required test groups are registered in tests.c and pass.
- `make test` and `make testcpp` pass with -std=c89 -pedantic-errors; no build
  system or dependency changes; only parson.c, parson.h, and tests.c modified.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_value_get_pointer and json_value_set_pointer in parson.h
- [x] T2 - Add static json_pointer_decode_token: decode ~1 -> /, ~0 -> ~, reject other ~ escapes
- [x] T3 - Add static json_pointer_parse_index: decimal only, no leading zeros, overflow-safe
- [x] T4 - Implement json_value_get_pointer with static json_pointer_resolve walker
- [x] T5 - Implement json_value_set_pointer: replace, free old, no container creation, ownership rules
- [x] T6 - Tests: get root, nested object, empty key, ~0, ~1
- [x] T7 - Tests: get invalid ~ escape and malformed pointers (no leading /, trailing /)
- [x] T8 - Tests: get array index, leading zero, "-", out of range, scalar traversal
- [x] T9 - Tests: set success (object, array), missing parent, root "", non-container parent
- [x] T10 - Tests: set ownership on failure (caller keeps value) and old value freed on success
- [x] T11 - Full check: make test and make testcpp (C89 pedantic, all targets)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:115-125 (public API block); parson.c:152-175 (static proto declarations); parson.c:274-288 (parson_strndup/strdup); parson.c:412-426 (is_decimal); parson.c:1418-1535 (json_object_get_value / json_array_get_value); parson.c:594-648 (json_object_add/remove); parson.c:741-772 (json_array_add/free); tests.c:185-310 (object/array test groups)
- Last evidence: (none)
- Open questions: (none)
