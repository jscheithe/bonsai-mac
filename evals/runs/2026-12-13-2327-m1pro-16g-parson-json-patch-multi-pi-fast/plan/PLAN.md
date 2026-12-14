# Plan

Goal:
Work in this repository. Modify only parson.c, parson.h, and tests.c. Do not
change the build system or add dependencies.

Add RFC 6901 JSON Pointer lookup and RFC 6902 JSON Patch to the public API.
Declare both in parson.h and implement them in parson.c:

  JSON_Value *json_value_get_pointer(const JSON_Value *root, const char *pointer);
  JSON_Value *json_value_patch(const JSON_Value *document, const JSON_Value *patch);

JSON Pointer (json_value_get_pointer):
- The empty pointer "" resolves to root. Every non-empty pointer starts with '/'.
- Tokens are separated by '/'. In a token, ~1 decodes to '/' and ~0 to '~'. Any
  other '~' escape is invalid.
- Object traversal is by exact key; the empty token addresses the empty key.
- Array traversal accepts decimal indices only, with no leading zeros except "0".
  "-" is invalid here.
- Returns a borrowed pointer into root, or NULL if root or pointer is NULL, or the
  path is missing, malformed, or traversal reaches a scalar.

JSON Patch (json_value_patch):
- Returns a NEW value: a deep copy of document with every operation of patch
  applied in order. The caller owns the result. document is never modified.
- Returns NULL if document or patch is NULL, patch is not an array, any operation
  is invalid, or any operation fails. A failed patch has no effect at all.
- Each operation is an object with string members "op" and "path". Members that
  are not used by the operation are ignored. An operation is invalid if "op" or
  "path" is missing or not a string, if op is unknown, if "value" is missing for
  add/replace/test, or if "from" is missing or not a string for move/copy.
- "add": if path is "", the result becomes a copy of value.
  Otherwise the parent of the target must exist and be an object or an array.
  For an object, the member is added or replaced. For an array, the last token is
  an index from 0 to the array length (inclusive; equal to the length appends) or
  "-" (appends); the value is inserted there and later elements shift right.
  A larger index, a leading zero or a non-numeric token fails.
- "remove": the target must exist; it is removed (array elements shift left).
  Removing "" fails.
- "replace": the target must exist; its value is replaced. path ""
  replaces the whole document.
- "move": the value at from must exist. It is removed from there and
  added at path (with "add" semantics). from equal to path is a no-op. Moving a
  value into one of its own children (from is a proper prefix of path, token by
  token) fails.
- "copy": the value at from must exist; a deep copy of it is added
  at path (with "add" semantics).
- "test": the target must exist and be equal to value according to
  json_value_equals; otherwise the whole patch fails.
- Keep C89/pedantic compatibility. Do not change existing behavior.

Process:
1. Before editing, write a plan naming the functions you will add.
2. Implement, then add tests to tests.c covering every operation, the error cases
   above, escapes, array insertion and append, and that document is unchanged.
3. Run `make test`. If it fails, fix and rerun. Only change the test runner to
   register new tests.
4. Report the plan, changed files, test output, and any edge case you are unsure
   about.

Status: in_progress
Next: T3 - implement json_value_patch: deep copy, op validation, add and test ops; first patch tests

## Acceptance criteria
- T1: `json_value_get_pointer` resolves "", nested object keys, array indices,
  and ~0/~1 escapes; `json_value_get_pointer` and `json_value_patch` are declared
  in parson.h; `test_suite_13` exists and is registered in main; `make test` passes.
- T2: pointer error cases all return NULL: NULL root/pointer, non-empty pointer
  not starting with '/', invalid escapes (~2, trailing ~), leading-zero indices,
  "-", out-of-range index, traversal through a scalar, missing key, empty key.
- T3: `json_value_patch` deep-copies the document and applies "add" (object
  add/replace, array insert 0..len, "-" append; rejects leading zero /
  non-numeric / too-large index) and "test" ops; invalid ops (missing/non-string
  op or path, unknown op, missing value) return NULL; `test_suite_14` exists and
  is registered; `make test` passes.
- T4: "remove" (target must exist; removing "" fails; arrays shift left) and
  "replace" (target must exist; path "" replaces the document) work; tests pass.
- T5: "move" (from must exist; from == path is a no-op; moving into one's own
  children fails) and "copy" (deep copy of from added at path) work; tests pass.
- T6: full patch error coverage: invalid op structure, unknown op, missing
  value/from, move into child, failing test op, atomicity (failed patch leaves
  the copy untouched), document is never modified, patch not an array;
  `make test` passes.
- T7: `make test && make testcpp && make test_hash_collisions` all pass.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare json_value_get_pointer + json_value_patch in parson.h; implement json_value_get_pointer; first pointer tests (verify: make test)
- [x] T2 - pointer error-case tests: bad tokens, escapes, indices, missing keys, scalar traversal (verify: make test)
- [ ] T3 - implement json_value_patch: deep copy, op validation, add and test ops; first patch tests (verify: make test)
- [ ] T4 - patch remove and replace ops; their tests (verify: make test)
- [ ] T5 - patch move and copy ops; their tests (verify: make test)
- [ ] T6 - patch error-case tests: invalid ops, move into child, test failure, atomicity, document unchanged (verify: make test)
- [ ] T7 - final full check: make test, make testcpp, make test_hash_collisions (verify: make test && make testcpp && make test_hash_collisions)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Notes
- parson.h: declare the two functions in the "JSON Value" section (after
  `json_value_get_parent`, ~line 259).
- parson.c: append implementations after `json_value_equals` (~line 2441, at end
  of file). Existing helpers available: `json_value_deep_copy` (1717),
  `json_value_equals` (2378), `json_object_add` (594), `json_object_getn_value`
  (630), `json_object_remove_internal` (648), `json_array_add` (741),
  `json_array_remove` (1931), `json_array_append_value` (~2029),
  `json_array_get_value` / `json_array_get_count`.
- tests.c: new suites `test_suite_13` (pointer) and `test_suite_14` (patch)
  appended after `test_object_clear` (~line 779); register them in main after
  `test_suite_12()` (line 139).
- C89/pedantic: no `//` comments in new code, declare all locals at block start,
  no `long long` needed (use `unsigned long` like `hash_string` does).

## Handoff
- Read ranges: parson.h:230-260, parson.c:1717-1790, parson.c:2378-2441,
  parson.c:594-680, parson.c:1931-2030, tests.c:104-150, tests.c:612-700,
  tests.c:930-945
- Last evidence: (none)
- Open questions: (none)
