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
- `json_value_get_pointer` and `json_value_set_pointer` declared in parson.h and
  implemented in parson.c (C89/pedantic, no new deps).
- `make test` passes with new tests covering: root, nested object, empty key, ~0,
  ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar
  traversal, set success, set missing parent, set root, ownership on failure.
- No existing behavior changed; only parson.c, parson.h, tests.c modified.

## 10-line implementation outline
1. parson.h:259 - add prototypes after json_value_get_parent
2. parson.c:~2455 - static helpers: escape-decode token, validate decimal index
3. parson.c:~2455 - json_value_get_pointer (walk root, object/array, scalar -> NULL)
4. parson.c:~2455 - json_value_set_pointer (walk to parent, replace, free old)
5. tests.c - test_suite_13: get tests (escapes, keys, indices, malformed)
6. tests.c - test_suite_14: set tests (success, failure, ownership)
7. tests.c main: register test_suite_13/14
8. Use json_object_set_value / json_array_replace_value for replacement (own the
   pattern; they free old value and take ownership of new_value)
9. Empty pointer "" -> get returns root; set returns 0
10. "-" and leading-zero indices invalid; empty token -> empty object key

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add prototypes for json_value_get_pointer and json_value_set_pointer to parson.h
- [x] T2 - Add static pointer-parsing helpers to parson.c (escape decoding, decimal index validation)
- [x] T3 - Implement json_value_get_pointer in parson.c
- [x] T4 - Implement json_value_set_pointer in parson.c
- [x] T5 - Tests (test_suite_13 part 1): get pointer — root, nested object, empty key, ~0, ~1, invalid ~ escape
- [x] T6 - Tests (test_suite_13 part 2): get pointer — array index, leading zero, "-", out of range, scalar traversal, malformed pointer
- [x] T7 - Tests (test_suite_14 part 1): set pointer success — object, array, nested, old value freed
- [x] T8 - Tests (test_suite_14 part 2): set pointer failure — root "", malformed pointer, missing parent, non-container parent, ownership on failure
- [x] T9 - Register test_suite_13 and test_suite_14 in main, run full make test

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:239-274 (API tail); parson.c:2455-2494 (file end, insert
  point); parson.c:1931-1951 (json_array_replace_value pattern); parson.c:2092-2133
  (json_object_set_value pattern); tests.c:54-150 (suite decls + main registration),
  tests.c:628-660 (test_suite_12, insert point for new suites).
- Last evidence: (none)
- Open questions: (none)
