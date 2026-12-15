# Plan

Goal:
Add RFC 6901 JSON Pointer lookup (`json_value_get_pointer`) and RFC 6902 JSON
Patch (`json_value_patch`) to parson's public API. Only parson.c, parson.h and
tests.c may change; no build changes, no new dependencies; C89/pedantic clean;
existing behavior unchanged.

Full spec is in `.bonsai/state.json` (`goal`). New API:

  JSON_Value *json_value_get_pointer(const JSON_Value *root, const char *pointer);
  JSON_Value *json_value_patch(const JSON_Value *document, const JSON_Value *patch);

## Functions to add

- `json_value_get_pointer` (parson.c): tokenizes a JSON pointer (`/`-separated,
  `~1` -> `/`, `~0` -> `~`, other `~` invalid), resolves against root; arrays
  accept decimal indices only (no leading zeros except `0`, `-` invalid);
  returns a borrowed pointer or NULL.
- `json_value_patch` (parson.c): deep-copies the document, applies each patch
  op in order, returns a new owned value or NULL (failed patch has no effect).
  Internal static helpers expected: patch validation loop, `patch_apply_add`,
  `patch_apply_remove`, `patch_apply_replace`, `patch_apply_move`,
  `patch_apply_copy`, `patch_apply_test`, plus pointer navigation helpers
  shared with `json_value_get_pointer` (parent resolution, token decode).
- Declarations for both in parson.h.
- New test suite(s) in tests.c, registered in `tests_main`.

## Acceptance criteria

- `make test` passes (gcc -std=c89 -pedantic-errors, all suites green, 0 failed).
- Pointer: `""` -> root; exact-key object lookup incl. empty key; escapes
  decoded; `~x` invalid; array indices decimal, no leading zeros except `0`,
  `-` invalid; missing/malformed/scalar-descending paths -> NULL.
- Patch: returns deep copy with ops applied; document untouched; NULL on
  NULL args, non-array patch, invalid op, or failed op (no partial effect).
  add: root replace on `""`, object set, array insert 0..len / `-` append with
  shift right. remove/replace/move/copy/test per RFC 6902 incl. move no-op and
  move-into-own-descendant failure, copy deep-copies, test uses
  `json_value_equals`.
- Only tests.c test runner changes allowed besides the two source files.

## Tasks

- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Declare both functions in parson.h; pointer skeleton: NULL args and `""` resolve to root; first test — verify: `make test`
- [x] T2 - Pointer: token parsing with `~1`/`~0` escapes; object traversal by exact key incl. empty key; tests — verify: `make test`
- [x] T3 - Pointer: array traversal (decimal index, no leading zeros except `0`, `-` invalid, out of range / scalar descent fail); tests — verify: `make test`
- [x] T4 - Patch skeleton: validate patch array of op/path objects, deep-copy document, dispatch stub; first tests — verify: `make test`
- [x] T5 - Patch: add op (`""` replaces result, object add/replace, array insert/append, shift right); first tests — verify: `make test`
- [x] T6 - Patch: add op error cases; tests — verify: `make test`
- [x] T7 - Patch: remove and replace ops; tests — verify: `make test`
- [x] T8 - Patch: move and copy ops; tests — verify: `make test`
- [x] T9 - Patch: test op via `json_value_equals`; failure propagation (no effect on failure); final full run — verify: `make test`

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: state.json goal; parson.c structs 125-160; object accessors
  1390-1500; array accessors/remove 1526-1560, 1931-1950; object_set_value
  2092-2135; object_remove_internal 648-708; deep_copy 1717-1770;
  json_value_equals 2378-2425; parson.h API block 100-125; tests.c
  main/TEST macro 40-150.
- Last evidence: (none)
- Open questions: build target `testcpp` (g++) also compiles tests.c; keep it
  C89-clean so both pass. `make test` is the single verify command for every
  task.