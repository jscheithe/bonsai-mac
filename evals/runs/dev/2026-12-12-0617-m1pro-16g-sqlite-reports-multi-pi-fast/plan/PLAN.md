# Plan

Goal:
Work in this repository: the SQLite database of Velo, a small bike rental
(schema.sql, last year's data in seed.sql; `make db` builds velo.db). The
owner wants the twelve reports below and one schema change. Add only files in
reports/ and migrations/; don't change schema.sql, seed.sql or the Makefile.

Each report is one query (SELECT, WITH allowed) in its own file, run as
`sqlite3 velo.db < reports/<file>`. Column names, column order, row order and
rounding must be exactly as written: the reports will be compared row by row,
on this data and on other data with the same schema, so nothing may depend on
particular ids, names or dates in seed.sql. SQLite 3.39 (macOS 13) or later:
no string_agg, concat, unixepoch or ->>.

Definitions used below:
- A finished rental has an ended_at; a rental still out has none.
- Minutes of a finished rental:
  (strftime('%s', ended_at) - strftime('%s', started_at)) / 60
- Revenue is the price_cents of finished rentals, counted on the day (or in
  the month) of ended_at.
- A member's name is full_name; a station's name is stations.name.

Reports:
01_stations_by_district.sql: district, stations
   The number of stations per district; most stations first, then district.
02_open_rentals.sql: rental_id, member_name, bike_id, start_station, started_at
   Rentals still out, oldest started_at first, then rental_id.
03_revenue_by_month.sql: month, rentals, revenue_cents
   Finished rentals and revenue per month of ended_at ('YYYY-MM'). Every month
   from the first to the last month with a finished rental appears, with 0
   and 0 for a month without any; oldest first.
04_top_members.sql: member_id, member_name, rentals, spent_cents
   The five members with the highest revenue; rentals counts their finished
   rentals. Highest first; on a tie the lower member_id first.
05_duration_by_kind.sql: kind, rentals, avg_minutes
   For each kind that at least one bike has: its finished rentals and their
   average minutes, round(..., 1); 0 and NULL for a kind without finished
   rentals. By kind.
06_station_balance.sql: station, departures, arrivals, net
   Every station: rentals that started there (finished or not), finished
   rentals that ended there, and net = arrivals - departures. Lowest net
   first, then station.
07_members_without_rentals.sql: member_id, member_name, plan, joined_on
   Members who never rented. By joined_on, then member_id.
08_busiest_hours.sql: weekday, hour, rentals
   For each weekday (strftime('%w', started_at) as an integer, 0 = Sunday),
   the hour of the day (0-23, an integer) in which the most rentals started,
   finished or not, and that number. On a tie the earliest hour. Weekdays
   without rentals are left out. By weekday.
09_daily_revenue.sql: day, revenue_cents, running_cents
   Each day ('YYYY-MM-DD') on which a finished rental ended: the revenue of
   that day and the total of all days up to and including it. Oldest first.
10_frequent_routes.sql: from_station, to_station, trips, avg_price_cents
   Pairs of two different stations with at least 3 finished rentals from the
   first to the second; avg_price_cents is
   CAST(round(avg(price_cents)) AS INTEGER). Most trips first, then
   from_station, then to_station.
11_bike_usage.sql: bike_id, kind, rentals, minutes, last_started_at, repairs, open_repair
   Every bike: its rentals (finished or not), the total minutes of its
   finished rentals (0 if none), its latest started_at (NULL if never
   rented), its number of repairs, and open_repair 'yes' if one of its
   repairs has no fixed_at, else 'no'. Most minutes first, then bike_id.
12_retention.sql: cohort, members, active, active_pct
   Members grouped by the month they joined ('YYYY-MM'). active counts those
   who started a rental before date(joined_on, '+30 days');
   active_pct = round(100.0 * active / members, 1). Oldest cohort first.

Schema change, migrations/002_member_names.sql, run once with
`sqlite3 velo.db < migrations/002_member_names.sql` on a database built from
schema.sql with its data in it:
- members gets two TEXT columns, first_name and last_name, filled from
  full_name: first_name is the part before the first space, last_name the
  rest after it; a name without a space is all first_name, with last_name ''.
  full_name stays as it is, and so do all other rows and columns.
- Two indexes: idx_rentals_member on rentals (member_id) and
  idx_rentals_started on rentals (started_at).

Check each report's result on velo.db before moving on.

Status: done
Next: (none)

## Acceptance criteria
- reports/ contains 12 files, one per report listed in the goal; each file
  holds a single query (SELECT, WITH allowed; no string_agg, concat, unixepoch
  or ->>) and runs via `sqlite3 velo.db < reports/<file>` without error.
- Column names, column order, row order and rounding exactly as specified
  per report (verified on velo.db built with `make db` from schema.sql + seed.sql).
- No data-dependent values: results must not depend on particular ids, names
  or dates from seed.sql.
- migrations/002_member_names.sql exists, is idempotency-safe for one run, and
  when applied to a DB built from schema.sql + seed.sql: members gains TEXT
  first_name (part before first space) and last_name (rest after first space;
  name without space -> all first_name, last_name ''), full_name and all other
  rows/columns unchanged; indexes idx_rentals_member (rentals.member_id) and
  idx_rentals_started (rentals.started_at) exist.
- schema.sql, seed.sql and Makefile unmodified; only files added under
  reports/ and migrations/.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - report 01_stations_by_district.sql (build DB once via `make db` as part of this task)
- [x] T2 - report 02_open_rentals.sql
- [x] T3 - report 03_revenue_by_month.sql (recursive CTE month series, zero-filled)
- [x] T4 - report 04_top_members.sql
- [x] T5 - report 05_duration_by_kind.sql
- [x] T6 - report 06_station_balance.sql
- [x] T7 - report 07_members_without_rentals.sql
- [x] T8 - report 08_busiest_hours.sql (ROW_NUMBER tie-break to earliest hour)
- [x] T9 - report 09_daily_revenue.sql (running total via SUM() OVER)
- [x] T10 - report 10_frequent_routes.sql
- [x] T11 - report 11_bike_usage.sql
- [x] T12 - report 12_retention.sql
- [x] T13 - migration 002_member_names.sql
- [x] T14 - final check: rebuild DB, apply migration, run all 12 reports

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
