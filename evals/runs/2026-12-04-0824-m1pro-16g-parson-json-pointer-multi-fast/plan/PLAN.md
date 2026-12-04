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
Next: T8 - Tests: get — ~0, ~1, invalid ~ escape

## Plan (files/functions to change)
- parson.h:259: add prototypes for json_value_get_pointer / json_value_set_pointer
- parson.c:166-186: declare static helpers (token decode, index parser)
- parson.c:1607: implement json_value_get_pointer (walk, borrowed pointer)
- parson.c:1607: implement json_value_set_pointer (replace, free old, ownership)
- tests.c:127-144: register new test functions; new tests at end of file
- Only parson.c, parson.h, tests.c are touched; build system untouched

## Acceptance criteria
- `json_value_get_pointer` returns root for "", follows /-separated tokens,
  decodes ~1 -> '/' and ~0 -> '~', rejects other ~ escapes,
  looks up objects by exact key (empty token = empty key),
  arrays by decimal index without leading zeros, rejects "-",
  returns NULL for missing paths, malformed pointers, or scalar traversal.
- `json_value_set_pointer` replaces the value at the path, frees the old value,
  never creates missing containers, returns 0 for "", malformed pointers,
  missing paths, or non-container parent; on success new_value is owned by the
  tree, on failure the caller still owns it.
- C89/pedantic build (`make test`) passes with no new warnings; all existing
  tests still pass.
- New tests cover: root, nested object, empty key, ~0, ~1, invalid ~ escape,
  array index, leading zero, "-", out of range, scalar traversal,
  set success, set missing parent, set root, ownership on failure.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add the two public prototypes to parson.h
- [x] T2 - Add static forward declarations in parson.c
- [x] T3 - Implement token decoder helper (escape ~1/~0, reject other ~)
- [x] T4 - Implement array index parser (decimal, no leading zeros, reject -)
- [x] T5 - Implement json_value_get_pointer: walk objects and arrays
- [x] T6 - Implement json_value_set_pointer: replace, free old, ownership
- [x] T7 - Tests: get — root, nested object, empty key
- [ ] T8 - Tests: get — ~0, ~1, invalid ~ escape
- [ ] T9 - Tests: get — array index, leading zero, -, out of range
- [ ] T10 - Tests: get — scalar traversal, malformed pointers
- [ ] T11 - Tests: set — success (object/array), missing parent
- [ ] T12 - Tests: set — root "", malformed, ownership on failure
- [ ] T13 - Full check: C89 pedantic build + complete test run

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
