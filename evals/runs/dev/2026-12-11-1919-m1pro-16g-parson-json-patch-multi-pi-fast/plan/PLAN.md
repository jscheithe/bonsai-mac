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

Status: done
Next: (none)

## Acceptance criteria
- `json_value_get_pointer` and `json_value_patch` declared in parson.h and
  implemented in parson.c, C89/pedantic compatible.
- get_pointer: "" -> root; token escaping (~1, ~0, other ~ invalid); exact object
  keys incl. empty key; array indices (no leading zeros, "-" invalid); NULL/missing/
  scalar traversal -> NULL.
- patch: new deep-copied result; document never modified; all 6 ops work;
  invalid op (missing/non-string op|path, unknown op, missing value/from) -> NULL;
  failed op -> whole patch NULL, no effect; move into own child fails.
- New tests registered in tests.c main; `make test`, `make testcpp`,
  `make test_hash_collisions` all pass.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare both functions in parson.h and implement json_value_get_pointer with static token decoder (verify: make)
- [x] T2 - tests for json_value_get_pointer: root, objects, escapes, array indices, error cases (verify: make test)
- [x] T3 - implement static json_value_patch_add_at_path helper (add semantics: root, object, array index/append) (verify: make)
- [x] T4 - implement json_value_patch entry: op validation, op dispatch (add/remove/replace/move/copy/test), atomicity (verify: make)
- [x] T5 - tests for json_value_patch: add (object/array/append/"-"), remove, replace, document unchanged (verify: make test)
- [x] T6 - tests for json_value_patch: move, copy, test, invalid operations, atomicity (verify: make test)
- [x] T7 - full check: all make targets (test, testcpp, test_hash_collisions) (verify: make test && make testcpp && make test_hash_collisions)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:120-260, parson.c:594-760,1526-1600,1600-1780, tests.c:41-153,210-310
- Last evidence: (none)
- Open questions: (none)
