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

## Implementation sketch (<=10 lines)
- parson.h:259: declare json_value_get_pointer / json_value_set_pointer.
- parson.c:1603 (after json_value_get_parent): static json_pointer_decode_token
  (~1->/, ~0->~, other ~ invalid) and json_pointer_parse_index (digits only,
  no leading zero except "0", "-" invalid).
- parson.c: json_value_get_pointer walks tokens: object via json_object_get_value
  on decoded key, array via json_array_get_value on parsed index; NULL on scalar.
- parson.c: json_value_set_pointer walks to parent, verifies existence, replaces:
  object via json_object_set_value, array via items[index] + json_value_free(old);
  returns 0 on ""/malformed/missing/non-container, keeps new_value ownership.
- tests.c: new test_suite_13 registered in tests_main (line ~145).

Status: done (T10)
Next: (all tasks complete)

## Acceptance criteria
- `json_value_get_pointer(root, "")` returns root; non-empty pointer must start
  with '/' else NULL.
- ~1 -> '/', ~0 -> '~' in tokens; any other ~ escape (incl. trailing ~) => NULL.
- Object traversal by exact key; empty token addresses empty key.
- Array traversal: decimal indices only; "0" ok, "01" invalid; "-" invalid;
  out-of-range => NULL.
- get returns borrowed pointer; NULL if path missing/malformed or traversal
  reaches a scalar.
- set replaces existing value, frees old value, never creates missing keys;
  returns 0 for root "", malformed pointers, missing paths, non-container parent.
- On set success new_value owned by tree; on failure caller still owns it.
- Build stays C89/pedantic; `make test`, `make testcpp`,
  `make test_hash_collisions` all pass with no existing-test regressions.
- Only parson.c, parson.h, tests.c changed; build system untouched.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add prototypes for json_value_get_pointer/set_pointer to parson.h (verify: make)
- [x] T2 - Add static helpers: token decoder + index parser in parson.c (verify: make)
- [x] T3 - Implement json_value_get_pointer in parson.c (verify: make)
- [x] T4 - Implement json_value_set_pointer in parson.c (verify: make)
- [x] T5 - Tests part 1: root, nested object, empty key, malformed pointer, missing path; register test_suite_13 (verify: make test)
- [x] T6 - Tests part 2: ~0, ~1, invalid ~ escapes (verify: make test)
- [x] T7 - Tests part 3: array index, leading zero, "-", out of range (verify: make test)
- [x] T8 - Tests part 4: scalar traversal + set success (object and array) (verify: make test)
- [x] T9 - Tests part 5: set missing parent, set root "", non-container parent, ownership on failure (verify: make test)
- [x] T10 - Final verification: full build and all test targets (verify: make test && make testcpp && make test_hash_collisions)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- Most features need 8-20 tasks; split anything that touches more than one function or test group.
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:252-260 (public API), parson.c:1603-1607 (insert after json_value_get_parent), parson.c:2092-2132 (json_object_set_value ownership/creates-if-missing), parson.c:729-779 (json_array_make/add/resize fields), tests.c:54-72 (suite prototypes), tests.c:107-145 (tests_main registration), tests.c:~700-760 (append test_suite_13)
- Last evidence: (none)
- Open questions: (none)
