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

## Functions and files to change (10 lines)
1. parson.h: declare json_value_get_pointer + json_value_set_pointer (after json_value_get_parent, ~line 259).
2. parson.c: static helper token_decoder (unescape ~1->/, ~0->~, invalid ~ -> NULL).
3. parson.c: static helper array index parser (decimal, no leading zeros except "0", "-" invalid).
4. parson.c: json_value_get_pointer — "" -> root; non-empty must start with '/';
5.   walk objects by exact key (empty token = empty key), arrays by index;
6.   scalar/missing/malformed -> NULL (borrowed pointer, no ownership).
7. parson.c: json_value_set_pointer — replace via json_object_set_value / json_array_replace_value.
8.   No container creation; ""/malformed/missing/non-container parent -> 0; NULL args or
9.   already-owned new_value (parent != NULL) -> 1, caller keeps ownership.
10. tests.c: test_suite_13, test_suite_14 (get), test_suite_15 (set); register all in main.

## Acceptance criteria
- T0: derive these from the goal
- T1: `make` compiles clean (C89 -pedantic-errors); prototypes in parson.h; helpers static in parson.c.
- T2: `make` compiles; get_pointer semantics per goal (root, empty key, ~0, ~1, invalid escape, index rules, scalar traversal -> NULL).
- T3: `make` compiles; set_pointer semantics per goal (replace + free old, no creation, return codes, ownership).
- T4: `make test` passes; suite 13 covers root, nested object, empty key, ~0, ~1, invalid ~ escape.
- T5: `make test` passes; suite 14 covers array index, leading zero, "-", out of range, scalar traversal.
- T6: `make test` passes; suite 15 covers set success, set missing parent, set root, ownership on failure.

## Design decisions / interpretation (edge cases)
- set return code: 0 = OK (including all no-op cases: "", malformed, missing path,
  non-container parent, and successful replacement); 1 = failure (NULL root/pointer/
  new_value, or new_value->parent != NULL). Rationale: the goal explicitly lists the
  no-op cases as returning 0 and only "failure" is left for invalid input; matches
  existing API convention (json_object_set_value/json_array_replace_value reject
  values with a parent). "Set root" ("" pointer) is a no-op returning 0; caller keeps
  ownership of new_value and must free it (root cannot be replaced through a pointer
  argument). Reported as the one open edge case.
- get returns a borrowed pointer (no free) — never frees or takes ownership.
- "Missing path" for set means: any ancestor missing, or parent exists but is a scalar
  (non-container parent) — both return 0 without touching new_value.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - add prototypes to parson.h; write token decoder + array index parser helpers in parson.c (verify: make)
- [x] T2 - implement json_value_get_pointer in parson.c (verify: make)
- [x] T3 - implement json_value_set_pointer in parson.c (verify: make)
- [x] T4 - tests: get_suite_13 (root, nested object, empty key, ~0, ~1, invalid ~ escape) (verify: make test)
- [x] T5 - tests: get_suite_14 (array index, leading zero, '-', out of range, scalar traversal) (verify: make test)
- [x] T6 - tests: set_suite_15 (set success, missing parent, set root, ownership on failure); full make test (verify: make test)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:240-274 (API decls), parson.c:1418-1561 (object/array getters), parson.c:1943-1960 (json_array_replace_value), parson.c:2092-2161 (json_object_set_value), tests.c:1-210 (runner + suites), tests.c:800-945 (end of file)
- Last evidence: (none; planning only)
- Open questions: (none — set "" semantics documented above as interpretation)
