# Hidden checks for orderdesk-refactor

`run.sh` runs `run_tests.py`, which loads every `hidden_*.py` here and prints
one `FAIL <test>: <last line>` per failing test, then
`shop tests: N passed, M failed` (71 tests). It exits 0 only if all pass.

- Every test imports the modules it needs itself (`shopcheck.mod`), so a
  missing or broken module fails only the tests that use it and the total
  stays 71: a run that built half the package scores about half.
- `hidden_orderdesk.py` is a copy of the source's `tests/test_orderdesk.py`
  (which the agent could change) plus two tests. Its tests count only once
  orderdesk.py imports from `shop`, so the untouched source scores 0 of 71.
- `hidden_structure.py` reads the source with `ast`: imports between the
  modules, file and clock modules, and arithmetic in orderdesk.py. The other
  files test behaviour, with a pricing rule and a repository written in the
  tests, so only the interfaces named in PROMPT.md are used.
- Python 3.9 (macOS's `/usr/bin/python3`) or later; standard library only;
  the JSON tests write to `$TMPDIR`.

Validated (`bonsai eval check orderdesk-refactor`, Python 3.9 and 3.13):
the baseline passes `make test` and 0 of 71; `reference.patch` passes 71 of 71.
Broken references fail the tests meant for them: an import of storage from
orders, `isinstance` dispatch instead of `rule.discount`, history read back as
lists, a transition not saved, a non-atomic reserve, `round()` instead of
`//`, arithmetic in orderdesk.py, ids by count instead of the highest number,
`import time` in orders, no clamping, a bool accepted as a price, a class-level
product dict, `json` imported in pricing, cancel without release, lines sorted
instead of in first order, orderdesk's own exception classes, and a bulk price
that ignores a higher unit price.
