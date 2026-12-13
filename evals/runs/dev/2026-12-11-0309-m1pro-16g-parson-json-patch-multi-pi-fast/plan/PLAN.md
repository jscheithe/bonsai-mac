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
Next: T9 - Implement json_value_patch_copy in parson.c (deep copy of from, add semantics)

## Functions to add
- parson.h: prototypes for `json_value_get_pointer` and `json_value_patch`
  (next to `json_value_deep_copy`, parson.h:249).
- parson.c (static helpers):
  - `static int json_pointer_parse_index(const char *token, size_t *out)` —
    decimal index, no leading zeros except "0", "-" invalid.
  - `static JSON_Status json_value_patch_add(JSON_Value *doc, const char *path, const JSON_Value *value)`
  - `static JSON_Status json_value_patch_remove(JSON_Value *doc, const char *path)`
  - `static JSON_Status json_value_patch_replace(JSON_Value *doc, const char *path, const JSON_Value *value)`
  - `static JSON_Status json_value_patch_move(JSON_Value *doc, const char *path, const char *from)`
  - `static JSON_Status json_value_patch_copy(JSON_Value *doc, const char *path, const char *from)`
  - `static JSON_Status json_value_patch_test(JSON_Value *doc, const char *path, const JSON_Value *value)`
- tests.c: `test_suite_13` (JSON pointer), `test_suite_14` (JSON patch), both
  registered in main (tests.c:104-150).

## Acceptance criteria
- `json_value_get_pointer`: "" -> root; "/" prefix for non-empty; ~1 -> "/" and
  ~0 -> "~" (other ~ escapes invalid); exact object key match (empty token =
  empty key); decimal array indices, no leading zeros except "0", "-" invalid;
  NULL returned for NULL root/pointer, missing path, malformed path, or traversal
  through a scalar. Returns a borrowed pointer.
- `json_value_patch`: returns a deep copy of document with all ops applied in
  order; document itself is never modified; NULL on NULL args, non-array patch,
  invalid op (missing/non-string op or path, unknown op, missing value for
  add/replace/test, missing/non-string from for move/copy) or failed op — with
  no partial effect.
- All six ops behave per RFC 6902 as specified (add incl. path "" and array
  append, remove, replace incl. path "", move incl. no-op and child-move failure,
  copy, test via json_value_equals).
- C89/pedantic build (`make`) passes; `make test`, `make testcpp`,
  `make test_hash_collisions` all pass; existing behavior unchanged.
- New tests registered in tests.c main within the same task that writes them.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare json_value_get_pointer and json_value_patch in parson.h (verify: make)
- [x] T2 - Implement json_value_get_pointer in parson.c with static index parser (verify: make)
- [x] T3 - Add test_suite_13 (JSON pointer tests) to tests.c and register in main (verify: make test)
- [x] T4 - Implement json_value_patch core in parson.c (deep copy, op iteration, op/path validation, dispatch) (verify: make)
- [x] T5 - Implement json_value_patch_add in parson.c (path "", object/array insert, append, index validation) (verify: make)
- [x] T6 - Implement json_value_patch_remove in parson.c (verify: make)
- [x] T7 - Implement json_value_patch_replace in parson.c (verify: make)
- [x] T8 - Implement json_value_patch_move in parson.c (from existence, no-op, prefix-of-child check) (verify: make)
- [ ] T9 - Implement json_value_patch_copy in parson.c (deep copy of from, add semantics) (verify: make)
- [ ] T10 - Implement json_value_patch_test in parson.c (target exists and json_value_equals) (verify: make)
- [ ] T11 - Add test_suite_14 (JSON patch tests) to tests.c and register in main (verify: make test)
- [ ] T12 - Full check: clean rebuild and run all test targets (test, testcpp, test_hash_collisions) (verify: make)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h:240-274 (value API decls); parson.c:171-180 (static
  helper decls), parson.c:594-760 (object/array add/remove internals),
  parson.c:990-1080 (deep copy); tests.c:104-150 (main + suite registration),
  tests.c:589-660 (test suite bodies for style).
- Last evidence: (none)
- Open questions: (none)
