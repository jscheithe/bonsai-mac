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

## Design notes

- New static helpers in parson.c (internal, not public):
  - pointer token iterator: splits a pointer into tokens, decodes ~1 -> '/',
    ~0 -> '~', rejects any other '~' escape.
  - array-index parser: decimal digits only, no leading zeros except "0",
    "-" rejected (used by pointer lookup and by array add).
  - array insert at index (shifts right; used by add and move).
- json_value_patch works on a deep copy of the document ("current"). Root-level
  ops (path "") rebind current. On any failure: free current, return NULL; the
  original document is never touched, so a failed patch has no effect.
- Existing API reused: json_value_deep_copy, json_value_equals,
  json_object_set_value, json_object_remove, json_array_replace_value,
  json_array_remove, json_array_append_value.
- New tests go in tests.c as a new suite function (test_pointer / test_patch),
  registered in main() next to the existing suites.

## Acceptance criteria
- parson.h declares both functions; parson.c implements them; only those three
  files change; `make test` passes (C89 -pedantic-errors build, all suites).
- get_pointer: "" -> root; object by exact key (incl. empty key); array indices
  without leading zeros; ~0/~1 decoding; NULL/missing/malformed/scalar -> NULL.
- patch: returns a new value with all ops applied in order; document unchanged;
  NULL on any invalid/failed op; add (object/array, insert, append, root),
  remove, replace (incl. root), move (no-op and prefix check), copy, test.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [ ] T1 - parson.h prototypes; pointer token helper (~0/~1 decode, invalid escapes); get_pointer for '' and object traversal; first tests - verify: make test
- [ ] T2 - get_pointer: array traversal (decimal index, no leading zeros except 0, '-' invalid, bounds, scalar traversal) + index/escape tests - verify: make test
- [ ] T3 - json_value_patch skeleton: validate (NULL, patch not array, op/path missing or not string, unknown op), deep copy document, op loop; implement 'test' op; first tests - verify: make test
- [ ] T4 - add op: object member add/replace; array insert helper (shift right), index 0..len, '-' append; root add replaces result; first tests - verify: make test
- [ ] T5 - add op error cases: index>len, leading zero, non-numeric token, parent missing/not object or array, root-add semantics; complete add tests - verify: make test
- [ ] T6 - remove op: object member, array element shift left, target must exist, '' fails; first tests - verify: make test
- [ ] T7 - replace op: object member, array element, root '', target must exist; first tests - verify: make test
- [ ] T8 - move op: remove from from + add at path; from==path no-op; proper token prefix of path fails; first tests - verify: make test
- [ ] T9 - copy op: deep copy of value at from, add at path; from must exist; first tests - verify: make test
- [ ] T10 - final: escapes in op paths, document unchanged, multi-op sequences, remaining error cases (missing value/from, non-string from); full make test - verify: make test

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: tests.c:104-150 (main/test registration), parson.h:118-124 (comparing section), parson.c:126-150 (structs), parson.c:1717+ (deep_copy), parson.c:1931-2035 (array remove/replace/append), parson.c:2291 (object_remove), parson.c:2092 (object_set_value)
- Last evidence: T0 planning complete; 10 tasks written
- Open questions: move with from "" and non-empty path fails via the proper-prefix rule (empty string is a proper prefix); copy with from "" into a child is allowed (spec has no prefix rule for copy).