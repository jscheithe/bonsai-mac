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
- parson.h declares json_value_get_pointer and json_value_patch; parson.c implements both (C89/pedantic, no new dependencies, no other behavior changes)
- get_pointer: "" -> root; non-empty pointer must start with '/'; ~1 decodes to '/', ~0 to '~', any other '~' escape invalid; object traversal by exact key ("" addresses the empty key); array indices decimal, no leading zeros except "0", "-" invalid; returns borrowed pointer or NULL on NULL root/pointer, missing path, malformed pointer, or scalar traversal
- json_value_patch: returns NEW value = deep copy of document with every op applied in order; caller owns result; document never modified; NULL if document/patch NULL, patch not array, any op invalid, or any op fails (atomic failure, no partial effect)
- All ops: add (path "" -> result becomes copy of value; object set; array insert 0..len inclusive, "-" appends; larger index / leading zero / non-numeric fails), remove ("" fails), replace ("" replaces whole document), move (from==path no-op; from proper prefix of path fails), copy, test (json_value_equals)
- ops validated: op/path missing or non-string, unknown op, missing value for add/replace/test, missing/non-string from for move/copy
- tests.c registers new test suites in main (no other runner changes); make test passes

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - declare both functions in parson.h; implement json_value_get_pointer (root, object keys, array indices, ~0/~1 escapes, malformed, scalar); first test group test_suite_13, registered in main (verify: make test)
- [x] T2 - implement json_value_patch scaffold (deep-copy document, op validation) + add op (root replace, object set, array insert 0..len and '-' via new static json_array_insert; leading zero / out-of-range fail); first patch test group test_suite_14, registered in main (verify: make test)
- [x] T3 - implement remove and replace operations; their tests (verify: make test)
- [x] T4 - implement move and copy operations (from==path no-op, move into own child fails); their tests (verify: make test)
- [x] T5 - implement test operation; error-case tests (NULL args, non-array patch, invalid ops, missing value/from) + document-unchanged test (verify: make test)
- [x] T6 - full check: pedantic C89 build + make test, all suites pass (verify: make test)

## Implementation notes
- Header insertion point: parson.h:230-240 ("JSON Value" section, after json_value_deep_copy declaration)
- parson.c insertion point: after json_value_deep_copy (parson.c:1717); static helpers declared in the forward-declaration block parson.c:150-205
- JSON_Array struct (parson.c:144-149): { wrapping_value, items, count, capacity }; json_array_resize exists at parson.c:181, so a static json_array_insert helper is feasible
- json_value_deep_copy (parson.c:1717) and json_value_equals (parson.c:2378) already exist; patch must pass deep copies of op values to json_object_set_value / array insert (set_value does not copy)
- tests.c: forward declarations at tests.c:55-72, suite calls in main at tests.c:137-144, last suite test_object_clear at tests.c:779, file ends at tests.c:945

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
