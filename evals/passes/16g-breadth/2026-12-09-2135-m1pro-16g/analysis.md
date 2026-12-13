# 16g-breadth, pass `2026-12-09-2135-m1pro-16g`: findings

Written on 13 December 2026 from `run.json`, `plan/state.json` and the raw logs
(`iter-*.jsonl`, `iterations.jsonl`, `memory-*.jsonl`, `server.log`) of this
pass; tables in `report.md` next to this file. M1 Pro 16 GB, bonsai 0.5.1, Pi
1.8.0, profile `fast` throughout. The four new problems' first runs on macOS.
One run per line: nothing here ranks settings.

## The runs

| problem | mode | status | hidden | wall | sessions | out tokens | peak ctx | wired peak |
|---|---|---|---|---:|---:|---:|---:|---:|
| sqlite-reports | task | complete | **32/32** | 2.8 h | 15 | 58K | 29.6K | 12.7 |
| signup-a11y | task | complete | **35/35** | 3.3 h | 12 | 76K | 34.1K | 12.3 |
| semver-tests | task | complete | 48/50 | 3.1 h | 9 | 76K | 31.4K | 12.3 |
| sales-report | task | complete | **25/25** | 1.7 h | 7 | 41K | 23.5K | 12.3 |
| sqlite-reports | single, `--no-compact` | stopped at 47.5K | 0/32 | 0.4 h | 1 | 3K | 47.5K | 12.6 |
| signup-a11y | single, `--no-compact` | complete | **35/35** | 1.2 h | 1 | 32K | 42.7K | 12.6 |
| semver-tests | single, `--no-compact` | interrupted by hand at 39 min | (19/50) | 0.7 h | 1 | 16K | 24.8K | 12.8 |
| sales-report | single | not run | | | | | | |

## The new problems work on macOS

All four problems' checks ran in the sandbox on macOS (the Command Line Tools'
python3 3.9, the system sqlite3, Node 22) and produced a full score with at least
one run, so baseline, reference and checks agree on macOS too. No check needed
the network or a file outside the working copy.

Fair and at the right difficulty: every task run finished its plan with 0
context-full sessions, and the misses were the agent's own (semver: two
injected bugs its tests didn't catch, "uppercase V accepted" and "negative
numbers accepted"; both rules are in the module's README). That puts the four
at "easy to medium" for this model, as their descriptions say: they test breadth
(SQL, frontend, writing tests, analysis), not endurance. The pass `16g-all`
repeats them; see its analysis for the second sample.

## Single session vs task loop

- **signup-a11y**: one session did it in 1.2 h with every check passing; the loop
  took 3.3 h for the same score. T0 alone took 24 min, and each of 11 sessions
  re-read the page and the plan.
- **sqlite-reports**: the single session read `seed.sql` whole in its second step
  (51K characters, about 34K tokens: Pi's `read` returns up to 50 KB), so at
  38.7K of 49K it had written nothing; one more step and `--no-compact` ended it.
  The task runs never did that: their T0 read `head -60 seed.sql` because the
  worker prompt's "Reading" rules (grep first, at most 250 lines a read) apply
  only to task sessions. A single session and `bonsai code` get no such rule.
- **semver-tests**: stopped by hand at 39 min (the pass was interrupted then), at
  24.8K and writing its third test file; no result.

So for a job that fits the window, one session is about three times faster; the
loop is the safe choice once a job doesn't fit, or reads big files.

## Defaults

`fast` held: wired 12.3-12.8 GB, at least 0.5 GB available, worst pressure
"warn", 8.4 t/s on average, no swap growth. No memory pause, no nudge (no
session passed 80% of its limit), no re-plan.

## Scratch folder

The session's private folder worked: 1 refused `/tmp` write in 43 task sessions
(before 0.5.1: 41 in 33 of 121), and nothing throwaway committed.

## Integrity findings are false positives

The three single runs list 7, 38 and 12 "possible accesses to hidden checks".
Every one is the run's own working copy: a single run's working copy is
`evals/runs/<run>/repo`, Pi wrote absolute paths, and those runs' logs were never
scrubbed (bonsai saw Pi's `.bonsai/harness/` folder in the working copy and took
the run for a task run), so the path still contained `evals/runs`. The same
bug left the absolute home path, with the user name, in these logs. Fixed in
0.5.1; the logs and reports of the affected runs were rewritten.
