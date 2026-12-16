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
Next: T1 - Declare json_value_get_pointer + json_value_patch in parson.h; implement json_value_get_pointer in parson.c (token unescape, index validation, object/array traversal); first pointer tests in tests.c

## Acceptance criteria
- parson.h declares json_value_get_pointer and json_value_patch (near json_value_equals, ~line 122).
- json_value_get_pointer: "" → root; non-empty pointer must start with '/'; ~1 → '/', ~0 → '~', any other ~ escape invalid; exact object key match ("" token = empty key); array indices decimal, no leading zeros except "0", "-" invalid; returns borrowed pointer or NULL (NULL args, missing/malformed path, traversal into scalar).
- json_value_patch: returns a NEW deep copy with all ops applied in order; document never modified; NULL on NULL args, non-array patch, invalid or failed op; failed patch has no effect.
- Ops: add (path "" → copy of value; object add/replace; array index 0..len inclusive or "-" append; bigger index/leading zero/non-numeric fails), remove (target must exist; "" fails), replace (target must exist; "" replaces document), move (from must exist; from==path no-op; into own child fails), copy (deep copy of from at path, add semantics), test (target exists and json_value_equals).
- Tests in tests.c cover every operation, all error cases, escapes, array insertion/append, and document-unchanged; registered in main; `make all` (C, C++ and hash-collision builds with -std=c89 -pedantic-errors) passes with 0 failed tests.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [ ] T1 - Declare json_value_get_pointer + json_value_patch in parson.h; implement json_value_get_pointer in parson.c (token unescape, index validation, object/array traversal); first pointer tests in tests.c (root/empty pointer, object keys, array indices, ~1/~0 escapes)
- [ ] T2 - Pointer error-case tests: invalid ~ escapes, leading zeros, '-' as index, non-numeric index, out of range, traversal into scalar, missing path, NULL args
- [ ] T3 - Implement json_value_patch core in parson.c: NULL checks, deep copy of document, op loop, op/path string validation, 'add' op (object add/replace; array insert at index, append at length, '-', reject bigger index/leading zero/non-numeric); first patch smoke tests incl. document-unchanged
- [ ] T4 - Implement 'remove', 'replace', 'test' patch ops in parson.c; test group
- [ ] T5 - Implement 'move' (incl. move-into-own-child failure check) and 'copy' patch ops in parson.c; test group
- [ ] T6 - Patch failure-semantics tests: patch not an array, invalid ops (missing/non-string op or path, unknown op, missing value for add/replace/test, missing/non-string from for move/copy), failed patch has no effect (document unchanged, result NULL)
- [ ] T7 - Full check: run make all (C test, C++ test, hash-collision test) and verify clean C89/pedantic build with all pointer/patch tests passing

## Implementation notes
- New public functions appended at the end of parson.c (after json_set_number_serialization_function, ~line 2490).
- Static helpers may be added in parson.c: token unescape (returns token char* via caller buffer), decimal index parser (no leading zeros, rejects "-"), array insert-at-index (needed for "add"; no public equivalent exists — use the static array items/capacity layout like json_array_add/json_array_resize, parson.c:744-775).
- Patch applies ops to a deep copy (json_value_deep_copy, parson.c:1717); on any failure free the copy and return NULL (document untouched).
- Array insert for "add": index must be 0..count inclusive, or "-"; insert by shifting items[i..] right (C89: declare variables at block start).
- Move-into-child check: token-by-token prefix comparison of "from" vs "path" (from is a proper prefix of path → fail).
- Existing tests use the TEST(A) macro (tests.c:44-53); new suites named test_suite_13 (pointer) and test_suite_14 (patch), declared near test_suite_12 (tests.c:66-72) and called in main (tests.c:132-144).
- `make test` compiles with -std=c89 -pedantic-errors (Makefile), so the build itself enforces C89; `make all` also runs the C++ and hash-collision builds.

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
