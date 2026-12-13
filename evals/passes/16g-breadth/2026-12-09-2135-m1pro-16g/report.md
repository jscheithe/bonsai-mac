# 16g-breadth, pass `2026-12-09-2135-m1pro-16g`

- status: stopped; started 2026-12-09T21:35:58, finished 2026-12-10T10:39:19
- machine: Apple M1 Pro · 16 GB
- versions: bonsai 0.5.1, pi 1.8.0
- written by `bonsai eval report 16g-breadth`; interpretation goes in `analysis.md` next to this file

## Runs

| # | problem | mode | model | checks | wall | sessions | ctx-full | out | generating | t/s | prompts | budget hits | wired p50 / max | avail min | run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | sqlite-reports | multi | fast · pi · high | pass | 2h47m | 15 | 0 | 58K | 2.0 h | 8.3 | 49 min | 2/153 | 12.2 / 12.6 | 0.6 | `2026-12-09-2136-m1pro-16g-sqlite-reports-multi-pi-fast` |
| 2 | signup-a11y | multi | fast · pi · high | pass | 3h18m | 12 | 0 | 76K | 2.6 h | 8.1 | 42 min | 10/113 | 12.1 / 12.2 | 0.7 | `2026-12-10-0023-m1pro-16g-signup-a11y-multi-pi-fast` |
| 3 | semver-tests | multi | fast · pi · high | FAIL: hidden bugs caught (semver checks: 48 passed, 2 failed) | 3h04m | 9 | 0 | 76K | 2.6 h | 8.2 | 30 min | 11/101 | 12.2 / 12.2 | 0.7 | `2026-12-10-0341-m1pro-16g-semver-tests-multi-pi-fast` |
| 4 | sales-report | multi | fast · pi · high | pass | 1h39m | 7 | 0 | 41K | 1.4 h | 8.3 | 18 min | 3/71 | 12.1 / 12.2 | 0.7 | `2026-12-10-0646-m1pro-16g-sales-report-multi-pi-fast` |
| 5 | sqlite-reports | single | fast · pi · high | run stopped; FAIL: hidden report tests (report tests: 0 passed, 32 failed) | 21m03s | 1 (1 failed) | 0 | 3K | 6 min | 7.2 | 15 min | 1/4 | 12.4 / 12.5 | 0.7 | `2026-12-10-0826-m1pro-16g-sqlite-reports-single-pi-fast` |
| 6 | signup-a11y | single | fast · pi · high | pass | 1h12m | 1 | 0 | 32K | 1.1 h | 7.9 | 6 min | 3/32 | 12.4 / 12.6 | 0.6 | `2026-12-10-0847-m1pro-16g-signup-a11y-single-pi-fast` |

ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens generated. generating / prompts: hours of decode and prefill from the server log. budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.

## Generation speed by context (tokens/s)

| # | model | 0–16K | 16–24K | 24–32K | 32–40K | 40–48K |
|---|---|---|---|---|---|---|
| 1 | fast · pi · high | 8.4 | 8.2 | 7.8 |  |  |
| 2 | fast · pi · high | 8.4 | 8.1 | 7.8 | 7.5 |  |
| 3 | fast · pi · high | 8.5 | 8.2 | 7.7 |  |  |
| 4 | fast · pi · high | 8.4 | 8.1 |  |  |  |
| 5 | fast · pi · high | 9.0 |  |  |  | 6.9 |
| 6 | fast · pi · high | 8.5 | 8.1 | 7.7 | 7.4 | 7.2 |

## Not in the tables

- line 7 (semver-tests single fast · pi · high): attempted (2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast)
- line 8 (sales-report single fast · pi · high): not run
