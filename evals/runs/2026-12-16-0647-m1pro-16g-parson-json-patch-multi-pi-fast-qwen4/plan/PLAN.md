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
Next: T4 - json_value_patch skeleton: NULL checks, patch must be array, deep copy document, per-op validation of string op/path, dispatch; implement test op (target exists, json_value_equals); first test (invalid patch, test pass/fail)

## Acceptance criteria
- `json_value_get_pointer`: "" -> root; "/"-separated tokens; ~1 -> '/', ~0 -> '~', other '~' invalid;
  object by exact key (empty token = empty key); array indices decimal only, no leading zeros
  except "0", "-" invalid; NULL or malformed/missing path or scalar reached -> NULL. Borrowed pointer.
- `json_value_patch`: new deep copy with ops applied in order; document untouched; NULL on any
  failure with no effect. Per-op rules exactly as in the goal (add/remove/replace/move/copy/test),
  op/path must be strings, unknown op or missing value/from -> NULL.
- C89 pedantic build clean; `make test` passes (includes testcpp target unchanged).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only) — done
- [x] T1 - parson.h: declare `json_value_get_pointer` + `json_value_patch`; implement
  `json_value_get_pointer`: NULL checks, "" -> root, non-"/" start rejected, token unescape
  (~1/~0, other ~ invalid), object traversal by exact key; first smoke test `test_pointer_smoke`
  registered in tests_main. verify: `make test`. Read: parson.c:1624-1720, parson.h:240-274, tests.c:60-150.
- [x] T2 - get_pointer: array traversal — decimal index only, no leading zeros except "0",
  "-" invalid, range check, scalar traversal -> NULL; extend smoke test with array cases.
  verify: `make test`.
- [x] T3 - tests for get_pointer: escapes in keys, empty token, missing path, malformed escape,
  out of range, nested paths, NULL args. verify: `make test`.
- [ ] T4 - `json_value_patch` skeleton: NULL checks, patch must be an array, deep copy document,
  per-op string validation of op/path, dispatch; implement `test` op (target exists,
  `json_value_equals`); first test (invalid patch, test pass/fail). verify: `make test`.
- [ ] T5 - op `add`: path "" -> root becomes copy of value; object member add/replace; array
  insert with shift, index 0..len and "-" append; index validation; tests. verify: `make test`.
- [ ] T6 - ops `remove` and `replace`: target must exist, arrays shift left, removing "" fails,
  path "" replaces whole document; tests. verify: `make test`.
- [ ] T7 - ops `move` and `copy`: from must exist, remove+add / deep copy+add, from==path no-op,
  from proper prefix of path fails; tests. verify: `make test`.
- [ ] T8 - remaining edge tests: document unchanged, failed patch has no effect, unknown op,
  missing value/from members; run full suite. verify: `make test`.

Each task: small effort, estimate_pct <= 10, verify `make test` (Makefile builds tests.c+parson.c
with `-std=c89 -pedantic-errors -DTESTS_MAIN` and runs the binary). Tests are plain functions in
tests.c registered in `tests_main` (tests.c:104-150); pattern: `test_object_clear` (tests.c:779).

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: parson.h (full), parson.c:1624-1720 (value init/deep copy), parson.c:1931-2100
  (array ops), parson.c:2291-2300 (object_remove), parson.c:2378-2400 (json_value_equals),
  tests.c:60-150 (runner registration), tests.c:779-800 (test style)
- Last evidence: T0 planning only, no source edits
- Open questions: none; helpers needed all exist (json_object_get_value/set_value/remove,
  json_array_get_value/replace_value/append_value/remove, json_value_deep_copy, json_value_equals,
  json_value_init_*)
