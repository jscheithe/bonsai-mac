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

Status: in_progress
Next: T3 - report 03_revenue_by_month.sql: finished rentals and revenue per month, all months in range incl. empty ones

## Acceptance criteria
- Files exist only in reports/ and migrations/; schema.sql, seed.sql and the
  Makefile are untouched.
- Every report runs as `sqlite3 velo.db < reports/<file>` on a fresh `make db`
  database, after the migration, and outputs exactly the required column
  names, order, row order and rounding.
- Reports are generic: no literal ids, names or dates from seed.sql in the
  queries; they use only SQLite 3.39 features (no string_agg, concat,
  unixepoch or ->>).
- 03_revenue_by_month.sql shows every month in the span with 0s for empty ones.
- migrations/002_member_names.sql fills first_name/last_name from full_name
  (no-space names: last_name ''), keeps all existing data, and creates
  idx_rentals_member and idx_rentals_started.
- The final full check (T14) passes: fresh db, migration applied, all 12
  reports produce sensible, cross-consistent output.

## Tasks
- [x] T0 - Break the goal into small tasks (planning only) [done]
- [x] T1 - report 01_stations_by_district.sql: stations per district, most stations first, then district. Verify: make db && sqlite3 -header -column velo.db < reports/01_stations_by_district.sql
- [x] T2 - report 02_open_rentals.sql: open rentals (no ended_at) with member_name, bike_id, start station name, started_at; oldest first, then rental_id. Verify: same pattern for reports/02_open_rentals.sql
- [ ] T3 - report 03_revenue_by_month.sql: finished rentals and revenue_cents per month of ended_at ('YYYY-MM'); every month from first to last appears, 0/0 for empty ones, oldest first. Verify: same pattern; check an empty month appears (test on a scratch copy if seed has none)
- [ ] T4 - report 04_top_members.sql: top five members by revenue, rentals = finished rentals, spent_cents; revenue desc, tie by lower member_id. Verify: same pattern
- [ ] T5 - report 05_duration_by_kind.sql: per kind (city/ebike/cargo): finished rentals, avg minutes round(...,1), 0/NULL when no finished rentals; by kind. Verify: same pattern
- [ ] T6 - report 06_station_balance.sql: every station, departures (all rentals starting there), arrivals (finished ending there), net = arrivals - departures; lowest net first, then station. Verify: same pattern
- [ ] T7 - report 07_members_without_rentals.sql: members with zero rentals; joined_on then member_id. Verify: same pattern
- [ ] T8 - report 08_busiest_hours.sql: per weekday (strftime('%w',started_at) as integer), the hour (0-23 integer) with most rentals started, tie by earliest hour; weekdays without rentals excluded; by weekday. Verify: same pattern
- [ ] T9 - report 09_daily_revenue.sql: per day with a finished rental: revenue_cents and running_cents (cumulative), oldest first. Verify: same pattern
- [ ] T10 - report 10_frequent_routes.sql: ordered station pairs (different stations) with >=3 finished rentals; trips, avg_price_cents = CAST(round(avg(price_cents)) AS INTEGER); most trips, then from_station, then to_station. Verify: same pattern
- [ ] T11 - report 11_bike_usage.sql: every bike: rentals (all), minutes of finished rentals (0 if none), latest started_at (NULL if never), repairs count, open_repair 'yes'/'no'; most minutes first, then bike_id. Verify: same pattern
- [ ] T12 - report 12_retention.sql: cohort = join month; members, active (first started_at < date(joined_on,'+30 days')), active_pct = round(100.0*active/members,1); oldest cohort first. Verify: same pattern
- [ ] T13 - migrations/002_member_names.sql: add first_name/last_name TEXT columns filled from full_name (before/after first space; no-space => last_name ''), keep all data, create idx_rentals_member and idx_rentals_started. Verify: make db && apply migration && spot-check columns, rows, indexes
- [ ] T14 - Final check: make db, apply migration, run all 12 reports, sanity-check cross-report consistency (e.g. revenue totals in 03/04/09 agree). Verify: full loop command in state.json

## Policy
- One task per session. Target <= 10% of the context window per task, never more than 20%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
