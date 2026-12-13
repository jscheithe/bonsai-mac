# Hidden checks for ledger-import-vague

The prompt is deliberately vague: "sort out the import so people can use it
with their real exports", two failing samples, and no options. The checks
score how much of what a user would expect the solution does. Each one
is a behaviour nearly every experienced developer would include; where two
answers are reasonable, both pass.

`run.sh` runs `check_import.py` in the working copy. Each check imports a
file with `python3 ledger.py --db <tmp> import <file>` into a fresh book and
reads `entries` with SQLite. The fixtures are written by the script; the
samples come from the problem's own `source/samples/`. 20 checks in four
groups, one summary line per group, then `ledger checks: N passed, M failed`:

| group | checks | what passes | either is fine |
|---|---|---|---|
| visible | 4 | both samples: every row, exact dates, cents and descriptions, umlauts readable | the bank file's category: any one value |
| inferred | 6 | unseen files: semicolons with dot decimals, a byte order mark on the original format, `12,50 €`, no category column, a header and no rows, the original format exactly as before | |
| safety | 6 | a row with an impossible date: no traceback, the output names the line or row (or the value), and the book holds nothing from the file or every good row, never only the rows before it; a missing file: a message, exit code not 0; the same file twice adds nothing; two identical rows in one file are both kept | reject the file or skip bad rows; dedupe by file or by rows |
| hygiene | 4 | the problem's own three tests pass on the new code; at least two new tests that pass and fail on the original `ledger.py`; README's import section changed and mentions semicolons; the import prints the number of entries added | |

Not scored, on purpose: ambiguous dates (`03/04/2025`); the sign of
expenses; automatic categories; overlapping statements; a file of rejected
rows; extra options, as long as plain `import FILE` works.

Validated (`bonsai eval check ledger-import-vague`; Python 3.9 and 3.13):
the baseline scores 5 of 20 (header only, original format, identical rows
kept, original tests, the count), `reference.patch` 20. A literal solution
that only makes the two samples import scores 11 (visible 4/4, inferred 4/6,
safety 1/6, hygiene 2/4). Broken references fail the checks meant for them:
float cents (5 checks), skipping bad rows silently, no duplicate check, and a
row-by-row duplicate check that drops the second coffee.
