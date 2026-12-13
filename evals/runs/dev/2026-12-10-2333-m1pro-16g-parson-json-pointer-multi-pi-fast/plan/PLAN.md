# Plan

Goal:
Work in this repository. Modify only parson.c, parson.h, and tests.c. Do not
change the build system or add dependencies.

Implement RFC 6901 JSON Pointer support and add it to the public API:

  JSON_Value *json_value_get_pointer(const JSON_Value *root, const char *pointer);
  int json_value_set_pointer(JSON_Value *root, const char *pointer, JSON_Value *new_value);

Required semantics:
- The empty pointer "" resolves to root. Every non-empty pointer starts with '/'.
- Tokens are separated by '/'. In a token, ~1 decodes to '/' and ~0 to '~'. Any
  other '~' escape is invalid.
- Object traversal is by exact key; the empty token addresses the empty key.
- Array traversal accepts decimal indices only, with no leading zeros except "0";
  "-" is invalid for get and set.
- get returns a borrowed pointer into root, or NULL if the path is missing,
  malformed, or traversal reaches a scalar.
- set replaces the existing value at the path and frees the old value. It must not
  create missing containers. It returns 1 on success and 0 for root "", malformed
  pointers, missing paths, or a non-container parent. On success new_value becomes
  owned by the tree; on failure the caller still owns it.
- Keep C89/pedantic compatibility. Do not change existing behavior.

Process:
1. Before editing, write a plan of at most 10 lines naming the functions/files you
   will change.
2. Implement, then add tests to tests.c covering: root, nested object, empty key,
   ~0, ~1, invalid ~ escape, array index, leading zero, "-", out of range, scalar
   traversal, set success, set missing parent, set root, and ownership on failure.
3. Run `make test`. If it fails, fix and rerun. Only change the test runner to
   register new tests.
4. Report the plan, changed files, test output, and any edge case you are unsure
   about.

Status: done
Next: (none)

## Acceptance criteria
- `json_value_get_pointer`/`json_value_set_pointer` in public API (parson.h + parson.c), C89/pedantic, no build changes.
- "" resolves to root; non-empty pointers start with '/'; ~1 -> '/', ~0 -> '~', other '~' escapes invalid.
- Objects traversed by exact key (empty token = empty key); arrays by decimal index, no leading zeros except "0", "-" invalid.
- get returns borrowed pointer, NULL on missing/malformed/scalar path. set returns 1 on success, 0 for root "", malformed, missing path, or non-container parent; frees old value, does not create missing containers; ownership transferred only on success.
- All listed test cases pass in `make test` (plus testcpp and hash-collision build).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - Add both prototypes to parson.h public API (verify: make)
- [x] T2 - Add static token decoder: ~0 -> ~, ~1 -> /, invalid escapes rejected (verify: make)
- [x] T3 - Add static array index parser: decimal, no leading zeros except "0", reject "-" and empty (verify: make)
- [x] T4 - Implement json_value_get_pointer: walk objects and arrays (verify: make)
- [x] T5 - Implement json_value_set_pointer: replace existing only, ownership rules (verify: make)
- [x] T6 - Add test_suite_13: get tests (root, nested, empty key, ~0, ~1, invalid ~, index, leading zero, "-", out of range, scalar); register in main (verify: make test)
- [x] T7 - Add test_suite_14: set tests (success, missing parent, root "", ownership on failure); register in main (verify: make test)
- [x] T8 - Full check: C89/pedantic build, all test targets (verify: make && make test && make testcpp && make test_hash_collisions)

### Implementation notes (from code inspection)
- parson.c:167-175 — static object helpers: `json_object_getn_value` (line 630) for exact key lookup without creating.
- parson.c:1943 — `json_array_replace_value` (checks parent NULL, index in range, frees old, sets parent).
- parson.c:2092 — `json_object_set_value` (replaces if key exists, else creates — so for set_pointer: check existence with `json_object_getn_value` first, then call it; existence guarantees the replace path).
- parson.c:1607 — `json_value_free` for freeing the old value.
- New static helpers go after `is_decimal` (~line 427); declarations in the static block ~line 163-176.
- New public functions go after `json_value_get_parent` (~line 1603-1624).
- tests.c:133-147 — main() calls each suite; new suites registered there (only the runner is changed, per goal).

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
