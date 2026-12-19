# Plan: RFC 6901 JSON Pointer + RFC 6902 JSON Patch for parson

## Goal

Add two public functions, declared in `parson.h` and implemented in `parson.c`,
tested in `tests.c`. No build-system or dependency changes. C89/pedantic safe.

- `JSON_Value *json_value_get_pointer(const JSON_Value *root, const char *pointer)`
  - `""` resolves to root; every non-empty pointer starts with `/`.
  - Tokens split on `/`; `~1` → `/`, `~0` → `~`; any other `~` escape invalid.
  - Objects by exact key (empty token = empty key); arrays by decimal index only,
    no leading zeros except `0`, `-` invalid.
  - Returns a borrowed pointer; NULL on NULL args, missing/malformed path, or
    traversal reaching a scalar.
- `JSON_Value *json_value_patch(const JSON_Value *document, const JSON_Value *patch)`
  - Returns a NEW deep copy of document with all patch operations applied, or
    NULL on any error; document is never modified; a failed patch has no effect.
  - Ops: add, remove, replace, move, copy, test — semantics per RFC 6902 and the
    goal text (array index bounds, `-` append, move/copy prefix rule, test via
    `json_value_equals`).

## Files touched

`parson.h`, `parson.c`, `tests.c` only. The test runner registration in
`tests.c` (call a new `test_pointer_patch()` suite from `tests_main`) is
permitted in the task that writes the first test.

## Task list

| ID | Work | Acceptance criteria | Verify |
|----|------|--------------------|--------|
| T0 | Plan (this file) | tasks written to state.json; source untouched | — |
| T1 | Declare `json_value_get_pointer` and `json_value_patch` in parson.h; implement pointer splitting (`/` split, `~0`/`~1` escapes, reject other `~`) and object traversal by exact key; first smoke test `test_pointer` registered in `tests_main` | `make test` passes; `""` resolves to root; object keys with `~` escapes resolve | `make test` |
| T2 | Finish `json_value_get_pointer`: array index rules (decimal, no leading zeros except `0`, `-` invalid), empty-token keys, scalar traversal → NULL, NULL args → NULL; add pointer error tests | `make test` passes; all listed error cases return NULL | `make test` |
| T3 | `json_value_patch` skeleton: NULL checks, patch must be array, per-op validation (op/path strings, unknown op, value required for add/replace/test, from string for move/copy); result = deep copy of document; first patch smoke test | `make test` passes; copy matches document; invalid ops return NULL and document unchanged | `make test` |
| T4 | add + remove ops: object add/replace; array insert at 0..len, `-` appends, shift right; invalid index/leading-zero/non-numeric fail; remove shifts left; removing `""` fails | `make test` passes; insertion and append verified | `make test` |
| T5 | replace, move, copy: replace must exist (`""` replaces whole doc); copy deep-copies; move removes then adds; `from==path` no-op; from proper token-wise prefix of path fails | `make test` passes; move/copy verified including prefix rule | `make test` |
| T6 | test op via `json_value_equals`; remaining edge tests (escapes, array insertion/append, all error cases, document unchanged after failed and successful patches); full check | `make test` passes fully | `make test` |

## Handoff notes

- Existing APIs to reuse: `json_value_deep_copy`, `json_object_get_value`/
  `json_object_set_value`/`json_object_remove`, `json_array_get_value`/
  `json_array_get_count`/`json_array_remove`/`json_array_replace_value`;
  array insertion/shift needs a small helper (no direct insert API exists).
- `tests.c` registers suites in `tests_main` (~line 120); follow the existing
  `test_suite_N` naming, e.g. add `test_suite_13_pointer_patch()`.
- `make test` builds `tests` and runs all suites; check it after every task.