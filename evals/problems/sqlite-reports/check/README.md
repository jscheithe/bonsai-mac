# Hidden checks for sqlite-reports

`run.sh` runs `run_reports.py` with Python's `sqlite3` (macOS's SQLite with
the Command Line Tools' python3). For two datasets it builds an in-memory
database from the problem's own `source/schema.sql`, then:

- runs each of the twelve `reports/*.sql` and `answers/<same name>.sql`, and
  compares column names, row count and every value (floats to 1e-9);
- applies `migrations/002_member_names.sql` to a fresh copy and tests that it
  runs and keeps every row, adds TEXT `first_name`/`last_name`, splits every
  name as the prompt says, and creates both indexes.

That is 16 tests per dataset, 32 in all; the last line is
`report tests: N passed, M failed`. A query gets 10 seconds.

The datasets: `source/seed.sql`, which the agent has, and `data2.sql`, which
it doesn't. `make_data.py` writes both (`python3 check/make_data.py` in the
problem folder; seed.sql must not change, or the source commit changes). data2
has the gap in August instead of February, never rents its cargo bikes, and
ties fifth and sixth place in spending, so a report that hard-codes values,
drops empty kinds or breaks ties by name fails there.

Validated (`bonsai eval check sqlite-reports`; Python 3.9 and 3.13, SQLite
3.45-3.53): the baseline passes 0 of 32, `reference.patch` (the queries in
`answers/`) 32. Wrong queries fail where they should: no gap filling, an
inner join for 05, departures without open rentals, the latest hour on a
tie, an unrounded average, minutes from julianday, `<=` for retention, ties
by name, a running total per month, a wrong column name, NULL instead of ''
for one-word names, and one missing index.
