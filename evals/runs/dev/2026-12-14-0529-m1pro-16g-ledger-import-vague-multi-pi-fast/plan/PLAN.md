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
- `python3 ledger.py import <file>` works without options on real exports,
  in particular on `samples/bank.csv` and `samples/spreadsheet.csv`.
- `samples/bank.csv` (UTF-8 with BOM, semicolon-separated, German dates
  `DD.MM.YYYY`, German amounts like `-1.234,56`, no category column)
  imports with correct dates, amounts and descriptions; missing category
  is stored as `''`.
- `samples/spreadsheet.csv` (latin-1, CRLF, header order
  `Description,Date,Amount,Category`, quoted fields containing commas)
  imports with correct dates, amounts, descriptions (accents intact) and
  categories.
- The documented plain format (`date,amount,description,category`, ISO
  dates, dot-decimal amounts, UTF-8) still imports exactly as before
  (existing tests unchanged and passing).
- `make test` passes.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - parse_date: also accept German DD.MM.YYYY; a first test of parse_date
  (ledger.py:38-40; test_parse_date: ISO, DD.MM.YYYY, invalid)
- [x] T2 - parse_amount: accept German format (comma decimal, dot thousands) and US dot-decimal; a first test
  (ledger.py:33-35; test_parse_amount: 12.50, -1.234,56, 2.450,00, -4,80, -0,29)
- [x] T3 - import_csv: map header columns by name (any order, case-insensitive), category optional; a first test
  (ledger.py:43-56; test_import_reordered_columns: Description,Date,Amount,Category header, missing category -> '')
- [x] T4 - import_csv: detect delimiter (semicolon vs comma) from the header; a first test
  (ledger.py:43-56; test_import_semicolon: bank.csv-style file)
- [x] T5 - import_csv: read with utf-8-sig, fall back to latin-1; a first test
  (ledger.py:43-56; test_import_latin1: latin-1-encoded file with CRLF, accented description)
- [x] T6 - end-to-end: import both sample files via the CLI, verify rows; full check
  (no source edits; run import on both samples against a throwaway db, check list output; then make test)

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: ledger.py:33-56 (parse_amount, parse_date, import_csv);
  samples/bank.csv and samples/spreadsheet.csv inspected with xxd (encodings,
  delimiters, header order).
- Last evidence: (none)
- Open questions: (none)
