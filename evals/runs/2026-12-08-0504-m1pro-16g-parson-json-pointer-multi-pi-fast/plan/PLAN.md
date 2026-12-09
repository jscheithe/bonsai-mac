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

## 10-line plan (functions / files changed)
1. parson.h: declare json_value_get_pointer, json_value_set_pointer (after json_value_get_parent).
2. parson.c: static helper json_pointer_decode_token (in-place ~1->/, ~0->~, bad ~ fails).
3. parson.c: json_value_get_pointer — validate pointer, walk objects (exact key) / arrays (decimal index, no leading zero, "-" invalid); NULL on missing/malformed/scalar.
4. parson.c: json_value_set_pointer — same walk; replace via json_object_set_value / json_array_replace_value, free old; return 0 on "" / malformed / missing / non-container parent.
5. tests.c: new test function for get (root, nested object, empty key, ~0, ~1, invalid ~).
6. tests.c: new test function for get (array index, leading zero, "-", out of range, scalar traversal).
7. tests.c: new test function for set (success, missing parent, set root, ownership on failure).
8. tests.c: register all three new test functions in tests_main.
9. No changes to Makefile, CMakeLists.txt, meson.build or test data.
10. Final check: full `make` (test, testcpp, test_hash_collisions; -std=c89 -pedantic-errors).

Status: in_progress
Next: T6 - tests: set_pointer success, missing parent, set root, ownership on failure; register in tests_main; full check

## Acceptance criteria
- `json_value_get_pointer` returns root for "", NULL for malformed pointers (non-empty not starting with '/', bad ~ escape), missing paths, and when traversal reaches a scalar; correct values for nested objects, empty key, ~0, ~1, decimal array indices.
- `json_value_set_pointer` replaces the value at the path (old freed), returns 0 for "", malformed pointers, missing paths, and non-container parents; on failure the caller keeps ownership of new_value; on success the tree owns it.
- No leading zeros in array indices ("0" ok, "01" invalid), "-" invalid for both get and set.
- C89/pedantic build passes; all existing tests still pass.
- Tests cover: root, nested object, empty key, ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar traversal, set success, set missing parent, set root, ownership on failure.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - add two prototypes to parson.h; implement static token decoder in parson.c (~1->/, ~0->~, invalid ~ -> fail) [verify: make]
- [x] T2 - implement json_value_get_pointer: validate pointer, walk objects by exact key and arrays by decimal index [verify: make]
- [x] T3 - implement json_value_set_pointer: replace + free old, ownership rules, return 0 on root/malformed/missing/non-container [verify: make]
- [x] T4 - tests: get_pointer root, nested object, empty key, ~0, ~1, invalid ~ escape; register test function in tests_main [verify: make test]
- [x] T5 - tests: get_pointer array index, leading zero, "-", out of range, scalar traversal; register in tests_main [verify: make test]
- [ ] T6 - tests: set_pointer success, missing parent, set root, ownership on failure; register in tests_main; full check [verify: make]

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:240-274 (new prototypes), parson.c:170-200 (static decls), parson.c:1418-1530 (object/array getters), parson.c:1569-1630 (value type/free), parson.c:1943-2000 (json_array_replace_value), parson.c:2092-2140 (json_object_set_value), parson.c:2440-2494 (append at EOF), tests.c:103-152 (tests_main), tests.c:388-518 (test_suite_5 style)
- Last evidence: (none)
- Open questions: (none)
