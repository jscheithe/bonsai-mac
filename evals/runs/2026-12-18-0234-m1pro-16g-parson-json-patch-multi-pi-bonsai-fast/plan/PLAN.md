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
Next: T4 - patch "add" operation (impl): object member add/replace; array insert at index (0..len, len appends, "-" appends, shift right) via static json_array_insert_at; path "" makes result a copy of value; failing index (larger, leading zero, non-numeric) -> NULL

## Acceptance criteria
- `json_value_get_pointer` and `json_value_patch` are declared in parson.h and
  implemented in parson.c; no other source files or build files changed.
- Empty pointer resolves to root; non-empty pointer starts with '/'; `~1` -> '/',
  `~0` -> '~'; any other `~` escape is invalid (NULL result).
- Object traversal by exact key (empty token addresses empty key); array
  traversal decimal indices only, no leading zeros except "0", "-" invalid.
- Returns borrowed pointer or NULL for NULL args, missing path, malformed pointer,
  or traversal reaching a scalar.
- `json_value_patch` returns a new deep copy with all ops applied in order;
  document never modified; NULL on NULL args, non-array patch, invalid op, or any
  failing op (atomic: failed patch has no effect).
- All six ops (add, remove, replace, move, copy, test) behave per the spec above,
  including path "" semantics, array insert/append/"-", from==path no-op, and
  move-into-own-child failure.
- C89/-pedantic-errors build passes; `make` (test + testcpp + hash collisions)
  fully green.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_value_get_pointer + json_value_patch in parson.h; implement json_value_get_pointer (token splitting, ~0/~1 escapes, object traversal, array index rules); first test group test_suite_13, registered in main
- [x] T2 - Complete pointer tests: nested paths, empty key, ~0/~1 escapes, invalid escapes, leading zeros, "-" index, out-of-range, scalar traversal, NULL args
- [x] T3 - Implement json_value_patch core: deep copy of document, operation validation (NULL args, patch not an array, missing/non-string op or path, unknown op, missing value for add/replace/test, missing/non-string from for move/copy), atomic failure (NULL + freed copy, document untouched); first test group test_suite_14, registered in main
- [ ] T4 - Patch "add" operation (impl): object member add/replace; array insert at index (0..len, len appends, "-" appends, shift right) via static json_array_insert_at; path "" makes result a copy of value; failing index (larger, leading zero, non-numeric) -> NULL (impl verified correct standalone; test assertions were broken, moved to T4b)
- [ ] T4b - Fix broken test_suite_14 add-op assertions: array blocks call json_value_get_array on the object result (lines 847-851, 857-861, 867-868, 874-875, 881-883, 936-938) -> traverse via json_object_get_value(result, "b"/"d"); "k" checks at 927/929 must go through "d"; then make test
- [ ] T5 - Patch "remove" operation: target must exist (object via json_object_dotremove, array via json_array_remove, shift left), removing "" fails; tests
- [ ] T6 - Patch "replace" operation: target must exist (object member, array element via json_array_replace_value), path "" replaces whole document with copy of value; tests
- [ ] T7 - Patch "move" operation: from must exist, remove from there and add at path (add semantics), from == path no-op, moving into own child (from proper prefix of path) fails; tests
- [ ] T8 - Patch "copy" operation: from must exist, deep copy of it added at path (add semantics); tests
- [ ] T9 - Patch "test" operation: target must exist and equal value per json_value_equals, else whole patch fails; tests
- [ ] T10 - Final pass: verify every op and edge case from the goal is covered (escapes in patch paths, array insertion/append, document unchanged across all ops, NULL handling), fix any gaps, run full check (make)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
