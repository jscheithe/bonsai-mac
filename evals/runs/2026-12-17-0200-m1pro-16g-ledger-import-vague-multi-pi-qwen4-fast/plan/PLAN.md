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

## Findings (what's broken today)

`import_csv` (ledger.py:46-58) assumes UTF-8, comma delimiter, fixed column
order `date,amount,description,category`, ISO dates and dot decimals. The two
samples break it:

- `samples/bank.csv`: UTF-8 **with BOM**, **semicolon** separator, German
  dates (`02.01.2025`), German amounts (`-4,80`, `-1.234,56`), no category
  column. -> UnicodeDecodeError (BOM), wrong delimiter, date/amount ValueErrors.
- `samples/spreadsheet.csv`: **Latin-1** encoding, CRLF, reordered columns
  (`Description,Date,Amount,Category`). -> UnicodeDecodeError (0xe9), missing
  keys.

## Acceptance criteria

- `python3 ledger.py import samples/bank.csv` succeeds, no options, and stores
  all 6 entries with correct dates (ISO), amounts in cents and descriptions.
- `python3 ledger.py import samples/spreadsheet.csv` succeeds, no options, and
  stores all 5 entries with correct category and correctly decoded
  non-ASCII descriptions (e.g. "Café Sperl").
- The existing canonical format still imports (old test stays green).
- Malformed rows produce a clear error naming the line, not a traceback dump.
- `make test` passes.

## Tasks

- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - detect_encoding(raw bytes): BOM -> utf-8-sig, valid UTF-8 -> utf-8,
      else latin-1; first tests (BOM, latin-1 bytes, plain UTF-8)
- [x] T2 - detect_delimiter(header_line): comma/semicolon/tab, default comma;
      first tests
- [x] T3 - map_columns(fieldnames): case-insensitive, any order, category
      optional; first tests
- [x] T4 - parse_date: ISO plus DD.MM.YYYY / DD/MM/YYYY; tests
- [x] T5 - parse_amount: '1.234,56', '-4,80', '1,234.56'; tests
- [x] T6 - rewrite import_csv to use the helpers; first e2e test importing both
      samples; clear errors with line numbers for bad rows
- [x] T7 - CLI e2e test via subprocess, README section on supported formats,
      full check (`make test`)

Dependencies: T6 needs T1-T5. T7 needs T6.

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: ledger.py:1-99 (full), tests/test_ledger.py:1-45 (full), README.md, both samples (hexdumped for encodings)
- Last evidence: current importer fails on both samples (UnicodeDecodeError; BOM/semicolon confusion)
- Open questions: none