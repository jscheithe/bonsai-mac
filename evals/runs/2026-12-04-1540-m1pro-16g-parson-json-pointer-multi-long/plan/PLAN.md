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
- parson.h: add prototypes for json_value_get_pointer and json_value_set_pointer.
- parson.c: static helper parse_pointer_token (~0/~1, invalid escapes).
- parson.c: static helper parse_array_index (digits, no leading zeros, "-" invalid).
- parson.c: implement json_value_get_pointer (object keys, array indices, scalar -> NULL).
- parson.c: implement json_value_set_pointer (replace, free old, ownership rules).
- tests.c: new suites test_suite_13 (get: objects/escapes), test_suite_14 (get: arrays),
  test_suite_15 (set); register them in main.

Status: done
Next: (none)

## Acceptance criteria
- `json_value_get_pointer` and `json_value_set_pointer` declared in parson.h and implemented in parson.c.
- get("") returns root; non-empty pointer not starting with '/' returns NULL.
- ~1 -> '/', ~0 -> '~' decoding; any other '~' escape makes the pointer malformed (NULL).
- Object keys matched exactly, including empty key ""; array indices decimal only, no leading zeros except "0", "-" invalid.
- get returns NULL for missing keys/indices, out-of-range indices, and paths whose parent is a scalar.
- set("") returns 0 and does not modify the tree; set of a missing path or non-container parent returns 0 and leaves new_value owned by the caller.
- set success frees the old value and adopts ownership of new_value.
- `make test` and `make testcpp` pass; all existing suites unchanged; C89 pedantic build clean.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add json_value_get_pointer / json_value_set_pointer prototypes to parson.h
- [x] T2 - Write static pointer token decoder in parson.c (~1 -> /, ~0 -> ~, other ~ invalid)
- [x] T3 - Write static array index parser in parson.c (decimal digits, no leading zeros except 0, '-' invalid, overflow-safe)
- [x] T4 - Implement json_value_get_pointer: root, token walk, object keys, array indices, scalar -> NULL
- [x] T5 - Implement json_value_set_pointer: root "" -> 0, walk, replace via set_value/replace_value, ownership rules
- [x] T6 - Test get pointer: root, nested object, empty key, ~0, ~1, invalid ~ escape
- [x] T7 - Test get pointer: array index, leading zero, "-", out of range, scalar traversal
- [x] T8 - Test set pointer: success, missing parent, root "", ownership on failure
- [x] T9 - Full check: make test and make testcpp pass with all suites registered

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:242-260 (value accessor block), parson.c:1418-1440 (json_object_get_value), parson.c:1526-1560 (json_array_get_value), parson.c:1943-1951 (json_array_replace_value), parson.c:2092-2133 (json_object_set_value), tests.c:100-150 (main/test registration)
- Last evidence: (none)
- Open questions: (none)
