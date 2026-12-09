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
Next: T5 - Implement json_value_patch in parson.c: deep copy, op validation, move/copy/test

## Acceptance criteria
- `json_value_get_pointer` declared in parson.h and implemented in parson.c:
  empty pointer resolves to root; tokens split on '/'; ~1 -> '/', ~0 -> '~', any
  other '~' escape invalid; exact object key lookup (empty token = empty key);
  array indices decimal only, no leading zeros except "0", "-" invalid; returns
  borrowed pointer or NULL (NULL root/pointer, missing path, malformed path,
  traversal reaches a scalar).
- `json_value_patch` declared in parson.h and implemented in parson.c: returns a
  new deep copy of document with all ops applied in order; document never
  modified; returns NULL on NULL args, non-array patch, any invalid op
  (op/path missing or non-string, unknown op, missing "value" for add/replace/
  test, missing or non-string "from" for move/copy) or any failed op; failed
  patch has no effect at all.
- All ops behave per spec: add (path "" -> copy of value; object add/replace;
  array index 0..len inclusive, len appends, "-" appends, larger index /
  leading zero / non-numeric token fails), remove (target must exist, "" fails),
  replace (target must exist, "" replaces whole document), move (from must
  exist, from==path no-op, from proper prefix of path fails), copy (deep copy of
  from added at path), test (target must exist and json_value_equals to value).
- Tests in tests.c cover every operation, the error cases, escapes, array
  insertion and append, and that document is unchanged; registered with the
  runner in the same task that writes them.
- `make test` passes (and `make` builds clean under -std=c89 -pedantic-errors).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare both APIs in parson.h; implement json_value_get_pointer in parson.c (token decode + walk)
- [x] T2 - Tests: json_value_get_pointer — root, nested objects, escapes, malformed pointers
- [x] T3 - Tests: json_value_get_pointer — array indices, leading zeros, '-', out of range, scalars
- [x] T4 - Implement patch op helpers in parson.c: apply_add (object + array insert), apply_remove, apply_replace
- [ ] T5 - Implement json_value_patch in parson.c: deep copy, op validation, move/copy/test
- [ ] T6 - Tests: json_value_patch — add (object, array insert/append, root), remove, replace
- [ ] T7 - Tests: json_value_patch — move (no-op, into-own-child, missing from), copy, test op
- [ ] T8 - Tests: json_value_patch — error cases (NULL, non-array, bad op/path/value/from), document unchanged, no effect on failure

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Notes (context for later sessions)
- Build: `make` compiles tests.c + parson.c with `-std=c89 -pedantic-errors`; `make test` builds and runs.
- New public functions go at the end of parson.c (after `json_set_number_serialization_function`, ~line 2494); declarations in parson.h near other json_value_* declarations (~line 249).
- Existing building blocks (public unless noted): json_value_deep_copy (parson.c:1717), json_value_equals (header line 122), json_array_remove (parson.c:1931, frees value), json_array_replace_value (parson.c:1941, takes ownership), json_object_set_value (parson.c:2092, takes ownership), json_object_remove_internal (parson.c:648, static, frees value), json_array_get_value (1526), json_array_get_count (1557), json_array_get_wrapping_value (1561), json_object_get_value (139 header), json_value_get_type/object/array (1569-1578).
- No public "insert into array at index" exists; T4 adds a static json_array_insert helper using json_array_resize (parson.c:754) + memmove.
- Tests: add `test_json_pointer*` / `test_json_patch*` functions to tests.c and call them from main() after `test_object_clear();` (tests.c:144); use the TEST() macro.

## Handoff
- Read ranges: parson.c:1520-1610, parson.c:1717-1790, parson.c:1925-1960, parson.c:2090-2110, parson.c:2285-2300, parson.c:2440-2494, parson.h:120-145, tests.c:54-150
- Last evidence: (none yet — T0 planning only)
- Open questions: (none)
