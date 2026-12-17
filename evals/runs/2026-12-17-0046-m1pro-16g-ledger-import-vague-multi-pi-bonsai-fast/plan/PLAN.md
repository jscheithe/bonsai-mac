# Plan

Goal:
Work in this repository. Since we told people they can bring their bank
statements into ledger, the import has become the main complaint: it falls
over on most of the files people actually have. Two of them are in samples/.
Please sort out the import so people can use it with their real exports.
They should be able to just run `python3 ledger.py import <file>`, without
options.

Status: done
Next: (none)

## Acceptance criteria
- `python3 ledger.py import samples/bank.csv` succeeds (UTF-8 BOM, `;`
  delimiter, DD.MM.YYYY dates, German amounts `-4,80` / `-1.234,56`, no
  `category` column -> empty category).
- `python3 ledger.py import samples/spreadsheet.csv` succeeds (Latin-1
  encoding, CRLF, different column order, quoted fields).
- `python3 ledger.py list` and `python3 ledger.py summary` show the imported
  entries correctly.
- Existing behavior unchanged: plain `date,amount,description,category` CSVs
  with ISO dates and `12.50`-style amounts still import (existing tests pass).
- All tasks verified with `make test`; the last task runs the full suite.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - read_csv_rows(path): handle UTF-8 BOM (utf-8-sig), fall back to
  latin-1, sniff delimiter (`,` or `;`) from the header row; returns
  (fieldnames, rows). First test: reading both samples.
- [x] T2 - parse_date: accept DD.MM.YYYY (02.01.2025 -> 2025-01-02) in
  addition to YYYY-MM-DD; anything else raises ValueError. Test group.
- [x] T3 - parse_amount: accept German style (comma = decimal, dot =
  thousands: -4,80 -> -480, -1.234,56 -> -123456) in addition to 12.50.
  Test group.
- [x] T4 - import_csv: use read_csv_rows, normalize column names (strip,
  lowercase), default category to '' when missing. First test: importing
  both samples into an in-memory db.
- [x] T5 - end-to-end: test main() running `import <file>` with no options
  on both samples (asserts "imported N entries" and list output); then the
  full check: make test.

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none yet)
- Last evidence: (none)
- Open questions: (none)

## Known failure modes (verified in this session)
- bank.csv: `KeyError: 'date'` (BOM mangles the header name + `;` delimiter
  makes the whole row one field).
- spreadsheet.csv: `UnicodeDecodeError` on byte 0xe9 (Latin-1 file).
- DD.MM.YYYY dates and German amounts would fail `fromisoformat`/`Decimal`
  once the file is read; missing `category` column is a KeyError in
  import_csv.
