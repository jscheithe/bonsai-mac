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
- `json_value_get_pointer` and `json_value_patch` declared in parson.h, implemented in parson.c; only parson.c, parson.h, tests.c modified.
- Pointer: "" -> root; non-empty pointer starts with '/'; ~1 -> '/', ~0 -> '~', other '~' escapes invalid; object by exact key (empty key allowed); array by decimal index, no leading zeros except "0", "-" invalid; NULL on NULL args, missing path, malformed path, or reaching a scalar; returns borrowed pointer.
- Patch: returns new deep copy with all ops applied in order; document never modified; NULL on NULL args, non-array patch, invalid or failing op (failed patch has no effect). Op objects need string "op"/"path"; "value" for add/replace/test; "from" for move/copy; unknown op invalid.
- add: "" -> copy of value; object add/replace; array index 0..len (len appends) or "-" appends; larger index, leading zero, non-numeric fail. remove: target must exist; "" fails. replace: target must exist; "" replaces whole document. move: from must exist; from==path no-op; moving into own child fails. copy: deep copy of from added per add semantics. test: target exists and json_value_equals.
- C89/-pedantic-errors clean; all existing tests still pass (make: test, testcpp, test_hash_collisions).
- tests.c covers every operation, all listed error cases, escapes, array insertion and append, and that document is unchanged.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare both functions in parson.h; add static pointer token decoder to parson.c (verify: make)
- [x] T2 - Implement json_value_get_pointer in parson.c (verify: make)
- [x] T3 - Pointer tests: test_suite_13 in tests.c, registered in main (verify: make test)
- [x] T4 - Implement json_value_patch core + patch_op_test + patch_op_remove in parson.c (verify: make)
- [x] T5 - Implement patch_op_add in parson.c (verify: make)
- [x] T6 - Implement patch_op_replace + patch_op_move + patch_op_copy in parson.c (verify: make)
- [x] T7 - Patch tests: test_suite_14 in tests.c, registered in main (verify: make test)
- [x] T8 - Full check: make (test, testcpp, test_hash_collisions) (verify: make)

## Handoff
- Read ranges: parson.h:242-274 (JSON_Value API section); parson.c:1717-1806 (json_value_deep_copy ends at 1806, new code goes right after it); parson.c:1418-1530 (json_object_get_value/has_value/remove); parson.c:1500-1560 (json_array helpers); tests.c:104-145 (main + suite decls), tests.c:630-660 (suite_12 style)
- Last evidence: (none)
- Open questions: (none)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.
