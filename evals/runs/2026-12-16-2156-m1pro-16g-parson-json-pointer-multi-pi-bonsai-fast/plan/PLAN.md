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
  create missing containers. It returns 1 on success and 0 for root "", malformed
  pointers, missing paths, or a non-container parent. On success new_value becomes
  owned by the tree; on failure the caller still owns it.
- Keep C89/pedantic compatibility. Do not change existing behavior.

Plan (functions/files to change):
1. parson.h: declare json_value_get_pointer + json_value_set_pointer in JSON Value section.
2. parson.c: implement get (token decode, object keys, array indices) as public fn + static helpers.
3. parson.c: implement set (walk path, replace via json_object_remove_internal/json_object_add,
   json_array_replace_value; free old, take ownership of new; 0 for ""/malformed/missing/non-container).
4. tests.c: new test functions for get (root, nested object, empty key, ~0, ~1, invalid ~,
   array index, leading zero, "-", out of range, scalar traversal) and set (success, missing
   parent, root "", malformed, non-container parent, ownership on failure); register in main.

## Acceptance criteria
- json_value_get_pointer("") returns root; non-empty pointers must start with '/'.
- ~1 -> '/', ~0 -> '~'; any other ~ escape yields NULL.
- Object traversal by exact key; empty token addresses empty key; missing key -> NULL;
  traversal through scalar -> NULL.
- Array indices: decimal digits only, no leading zeros except "0"; "-" invalid;
  out of range -> NULL; index into object -> NULL.
- json_value_set_pointer: returns 1 on success and replaces the value (old freed,
  new_value owned by tree); returns 0 for root "", malformed pointer, missing path,
  non-container parent; on failure caller still owns new_value.
- No missing containers created; C89/-pedantic-errors build passes.
- make test, make testcpp, make test_hash_collisions all pass.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare both pointer APIs in parson.h; implement json_value_get_pointer for object paths (empty pointer -> root; ~1->/, ~0->~, invalid ~ invalid; empty token = empty key; missing key / scalar traversal -> NULL) with a static token-decode helper; first tests: root, nested object, empty key, ~0, ~1, invalid ~, missing key, scalar traversal; register in main (verify: make test)
- [x] T2 - Add array index traversal to json_value_get_pointer (decimal digits only, no leading zeros except "0", "-" invalid, out of range -> NULL, index into object -> NULL); tests: array index, leading zero, "-", out of range, index into object, scalar traversal in array; register in main (verify: make test)
- [x] T3 - Implement json_value_set_pointer: walk path reusing token-decode/index helpers; root "" -> 0, malformed -> 0, missing path -> 0, non-container parent -> 0; on success free old value and take ownership (object: json_object_remove_internal + json_object_add, array: json_array_replace_value); on failure caller keeps ownership; first tests: set success on object key and array element; register in main (verify: make test)
- [x] T4 - Tests for json_value_set_pointer: root "" -> 0, malformed pointer -> 0, missing parent -> 0, non-container parent -> 0, ownership kept on failure; register in main (verify: make test)
- [x] T5 - Final check: run make (test, testcpp, test_hash_collisions); fix and rerun if anything fails (verify: make)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: T1: parson.h:236-262, parson.c:594-660, parson.c:1369-1500, tests.c:35-150; T2: parson.c:1500-1560, parson.c:1931-1960, tests.c:127-146; T3: parson.c:594-660, parson.c:1943-1958, tests.c:779-848; T4: tests.c:779-848
- Last evidence: (none)
- Open questions: (none)
