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

## Plan (10 lines)
- T1: parson.h — add prototypes after json_value_get_parent (line 259).
- T2: parson.c — static token decoder (~0, ~1, invalid ~).
- T3: parson.c — static array index parser (decimal, no leading zeros, no "-").
- T4: parson.c — json_value_get_pointer (borrowed result, NULL on failure).
- T5: parson.c — json_value_set_pointer (replace, free old, 0 on failure).
- T6-T11: tests.c — test_suite_13, one group of cases per task.
- T12: make test full run.

## Acceptance criteria
- `json_value_get_pointer` and `json_value_set_pointer` declared in parson.h and
  defined in parson.c; C89/pedantic build passes (`make`).
- Empty pointer resolves to root; non-empty pointers must start with '/'; tokens
  split on '/', ~0 decodes to '~', ~1 to '/', any other ~ escape is invalid.
- Object keys matched exactly; empty token addresses empty key.
- Array indices: decimal digits only, no leading zeros except "0", "-" invalid.
- get returns borrowed value or NULL (missing path, malformed pointer, scalar parent).
- set replaces and frees old value, never creates containers; returns 0 for root "",
  malformed pointers, missing paths, non-container parents; ownership of new_value
  transfers only on success.
- tests.c covers: root, nested object, empty key, ~0, ~1, invalid ~ escape,
  array index, leading zero, "-", out of range, scalar traversal, set success,
  set missing parent, set root, ownership on failure.
- `make test` passes with 0 failures; existing tests unchanged in behavior.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_value_get_pointer and json_value_set_pointer in parson.h
- [x] T2 - Implement token decoder helper: ~0 -> '~', ~1 -> '/', invalid ~ is error
- [x] T3 - Implement array index parser: digits only, no leading zeros except "0", "-" invalid
- [x] T4 - Implement json_value_get_pointer: walk objects/arrays, return borrowed value or NULL
- [x] T5 - Implement json_value_set_pointer: replace via json_object_set_value / json_array_replace_value
- [x] T6 - Tests: get — root "", nested object, empty key
- [x] T7 - Tests: get — escapes ~0, ~1, invalid ~ escape
- [x] T8 - Tests: get — array index, leading zero, "-", out of range
- [x] T9 - Tests: get — scalar traversal, malformed pointer (no leading /)
- [x] T10 - Tests: set — success (object and array), missing parent, root ""
- [x] T11 - Tests: set — ownership on failure (caller still owns new_value)
- [x] T12 - Full check: make test clean run, all suites pass

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:250-274 (new prototypes); parson.c:150-205 (static decls),
  405-445 (static helpers), 630-660 (json_object_getn_value), 1520-1560
  (json_array_get_value), 1600-1615 (json_value_get_parent/free), 1944-1956
  (json_array_replace_value), 2092-2130 (json_object_set_value);
  tests.c:54-150 (suite decls + main), 779-945 (end of file, last suites).
- Last evidence: (none)
- Open questions: (none)
