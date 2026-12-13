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

Implementation plan (functions / files):
1. parson.h:259 — add prototypes for json_value_get_pointer / json_value_set_pointer.
2. parson.c:1566 — static json_pointer_decode_token (unescape ~1/~0, reject other ~).
3. parson.c:1566 — static index parse (digits only, no leading zeros, reject "-").
4. parson.c:1605 — json_value_get_pointer (walk object/array, NULL on bad path).
5. parson.c:1605 — json_value_set_pointer (replace, free old, ownership rules).
6. tests.c:150 — test_pointer_get (root, nested, empty key, ~0, ~1, bad escape).
7. tests.c:150 — test_pointer_get_index (index, leading zero, "-", range, scalar).
8. tests.c:150 — test_pointer_set (success, missing parent, root, ownership).
9. main() — register the three new test suites.

Status: done
Next: (none)

## Acceptance criteria
- json_value_get_pointer("") returns root (borrowed); NULL for missing/malformed path or scalar traversal.
- Token unescaping: ~1 -> "/", ~0 -> "~"; any other "~" escape is malformed.
- Object traversal by exact key (empty token = empty key); array traversal decimal index, no leading zeros except "0", "-" invalid.
- json_value_set_pointer replaces value at path, frees old value, returns 0 on "" / malformed / missing path / non-container parent; on failure caller keeps ownership of new_value.
- No changes to build system, dependencies, or existing behavior; C89/pedantic clean.
- `make test`, `make testcpp`, `make test_hash_collisions` all pass.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare pointer API in parson.h
- [x] T2 - Add static token decode helper in parson.c
- [x] T3 - Implement json_value_get_pointer
- [x] T4 - Implement json_value_set_pointer
- [x] T5 - Tests: get root, nested, empty key, ~0, ~1, invalid ~
- [x] T6 - Tests: get array index, leading zero, "-", out of range, scalar
- [x] T7 - Tests: set success, missing parent, set root, ownership on failure
- [x] T8 - Full check: all make targets

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:248-274; parson.c:1418-1566, 1557-1605, 1930-1960, 2092-2110; tests.c:104-150, 152-230
- Last evidence: (none)
- Open questions: (none)
