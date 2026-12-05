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

## Implementation plan (10 lines)
- parson.h: declare json_value_get_pointer / json_value_set_pointer (after json_value_free, ~line 250).
- parson.c: static helper json_pointer_decode_token (in-place ~1/~0, invalid other ~) near line 177.
- parson.c: static helper json_pointer_parse_index (decimal, no leading zeros, '-' invalid).
- parson.c: json_value_get_pointer after json_array_get_value (~line 1556): '' -> root, else must start '/'.
- parson.c: walk: object via json_object_get_value (exact key, '' key ok), array via json_array_get_value.
- parson.c: json_value_set_pointer after json_array_replace_value (~line 1960): '' -> 0; walk to parent container.
- parson.c: set replaces object key only if json_object_has_value (avoids creating keys), array via json_array_replace_value.
- parson.c: on failure return 0 and leave new_value owned by caller; on success it is taken by the tree.
- tests.c: test_suite_13 with 4 test functions (get part1, get part2, set part1, set part2), registered in main.
- tests.c: only the test runner (prototype + main call) is changed to register the new suite.

Status: done
Next: (none)

## Acceptance criteria
- `json_value_get_pointer` and `json_value_set_pointer` are declared in parson.h and implemented in parson.c.
- Empty pointer "" resolves to root for get; set with "" returns 0.
- Non-empty pointers must start with '/'; tokens split on '/'; ~1 -> '/', ~0 -> '~'; any other '~' escape is invalid (get returns NULL, set returns 0).
- Object traversal is exact key match; empty token addresses the empty key.
- Array indices: decimal only, no leading zeros except "0", "-" invalid; out-of-range -> get NULL / set 0.
- get returns a borrowed pointer (no ownership transfer) or NULL when the path is missing, malformed, or traversal reaches a scalar.
- set replaces the existing value, frees the old value, and never creates missing containers; returns 0 on '' , malformed pointer, missing path, or non-container parent.
- Ownership: on set success new_value is owned by the tree; on failure the caller still owns it.
- C89/pedantic compatibility preserved; existing behavior unchanged; `make test` passes with all new tests green.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add json_value_get_pointer / json_value_set_pointer declarations to parson.h
- [x] T2 - Add static pointer token helpers to parson.c (decode ~1/~0, validate index token)
- [x] T3 - Implement json_value_get_pointer in parson.c
- [x] T4 - Implement json_value_set_pointer in parson.c
- [x] T5 - Add get_pointer tests: root, nested object, empty key, ~0, ~1, invalid ~ escape
- [x] T6 - Add get_pointer tests: array index, leading zero, '-', out of range, scalar traversal
- [x] T7 - Add set_pointer tests: success, missing parent, set root
- [x] T8 - Add set_pointer tests: ownership on failure, register suite in main
- [x] T9 - Full check: pedantic C89 build and complete test run

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.c:1418-1557 (json_object_get_value / json_array_get_value), parson.c:2092-2133 (json_object_set_value: adds missing keys, so set must pre-check json_object_has_value), parson.c:1943-1960 (json_array_replace_value: in-bounds + parent==NULL check), parson.h:248-260 (public API tail, insert after json_value_free line 250), tests.c:41-53 (TEST macro), tests.c:80-154 (main + suite registration, test_object_clear last at line 144), tests.c:630-660 (test_suite_12 example), tests.c:779-810 (test_object_clear example)
- Last evidence: (none)
- Open questions: (none)
