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
- All 12 report files exist in reports/ and each contains exactly one query
  (SELECT, WITH allowed), runnable as `sqlite3 velo.db < reports/<file>`;
  column names, column order, row order and rounding match the spec exactly.
- No use of string_agg, concat, unixepoch or ->>; results depend only on the
  schema, not on specific seed ids/names/dates.
- migrations/002_member_names.sql can be run once on a fresh `make db` database
  and adds members.first_name / members.last_name (split at first space; '' if
  no space), keeps full_name and all other rows/columns untouched, and creates
  idx_rentals_member (rentals.member_id) and idx_rentals_started
  (rentals.started_at).
- No changes to schema.sql, seed.sql or the Makefile; only files added under
  reports/ and migrations/.
- Every report output inspected on velo.db (final task T14 runs the whole
  suite on a fresh database and applies the migration).

## Tasks
- [x] T0 - Break the goal into small tasks (planning only)
- [x] T1 - report 01_stations_by_district.sql: count of stations per district, most first then district
- [x] T2 - report 02_open_rentals.sql: rentals with NULL ended_at, oldest started_at first then rental_id
- [x] T3 - report 03_revenue_by_month.sql: monthly finished-rental revenue, all months incl. gaps as 0/0
- [x] T4 - report 04_top_members.sql: top 5 members by revenue, tie by lower member_id
- [x] T5 - report 05_duration_by_kind.sql: per bike kind, finished rentals and avg minutes (round 1), 0/NULL when none
- [x] T6 - report 06_station_balance.sql: departures/arrivals/net per station, lowest net first then station
- [x] T7 - report 07_members_without_rentals.sql: members with no rentals, by joined_on then member_id
- [x] T8 - report 08_busiest_hours.sql: per weekday the busiest start hour and count, tie earliest hour, by weekday
- [x] T9 - report 09_daily_revenue.sql: per end-day revenue and running total, oldest first
- [x] T10 - report 10_frequent_routes.sql: station pairs with >=3 finished rentals, most trips first, then from, then to
- [x] T11 - report 11_bike_usage.sql: per bike rentals, minutes, last_started_at, repairs, open_repair, most minutes first
- [x] T12 - report 12_retention.sql: cohorts by join month, active within 30 days, active_pct, oldest first
- [x] T13 - migration 002_member_names.sql: add first_name/last_name to members, two indexes on rentals
- [x] T14 - final full check: fresh db, run all 12 reports, apply migration, verify outputs

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: schema.sql:1-50 (schema for all report tasks)
- Last evidence: (none)
- Open questions: (none)
