# 16g-all, pass `2026-12-10-2241-m1pro-16g`

- status: stopped; started 2026-12-10T22:41:22, finished 2026-12-12T11:56:40
- machine: Apple M1 Pro · 16 GB
- versions: bonsai 0.5.1, pi 1.8.0
- written by `bonsai eval report 16g-all`; interpretation goes in `analysis.md` next to this file

## Runs

| # | problem | mode | model | checks | wall | sessions | ctx-full | out | generating | t/s | prompts | budget hits | wired p50 / max | avail min | run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | parson-array-find | multi | fast · pi · high | pass | 52m05s | 4 | 0 | 21K | 42 min | 8.4 | 10 min | 2/49 | 12.3 / 12.7 | 0.6 | `2026-12-10-2241-m1pro-16g-parson-array-find-multi-pi-fast` |
| 2 | parson-json-pointer | multi | fast · pi · high | pass | 3h35m | 9 | 0 | 78K | 2.7 h | 8.0 | 52 min | 5/150 | 12.4 / 12.8 | 0.6 | `2026-12-10-2333-m1pro-16g-parson-json-pointer-multi-pi-fast` |
| 3 | parson-json-patch | multi | fast · pi · high | FAIL: hidden patch tests (patch tests: 123 passed, 1 failed) | 7h11m | 10 | 2 | 155K | 5.6 h | 7.7 | 1.6 h | 20/219 | 12.5 / 12.9 | 0.5 | `2026-12-11-1919-m1pro-16g-parson-json-patch-multi-pi-fast` |
| 4 | orderdesk-refactor | multi | fast · pi · high | FAIL: hidden shop tests (shop tests: 69 passed, 2 failed) | 3h47m | 11 | 0 | 85K | 2.9 h | 8.0 | 51 min | 10/119 | 12.5 / 12.7 | 0.6 | `2026-12-12-0230-m1pro-16g-orderdesk-refactor-multi-pi-fast` |
| 5 | sqlite-reports | multi | fast · pi · high | FAIL: hidden report tests (report tests: 30 passed, 2 failed) | 2h05m | 15 | 0 | 42K | 1.4 h | 8.4 | 42 min | 2/114 | 12.5 / 12.7 | 0.6 | `2026-12-12-0617-m1pro-16g-sqlite-reports-multi-pi-fast` |
| 6 | signup-a11y | multi | fast · pi · high | FAIL: hidden signup checks (signup checks: 33 passed, 2 failed) | 3h33m | 14 | 0 | 73K | 2.5 h | 8.1 | 1.1 h | 8/133 | 12.5 / 13.2 | 0.5 | `2026-12-12-0823-m1pro-16g-signup-a11y-multi-pi-fast` |

ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens generated. generating / prompts: hours of decode and prefill from the server log. budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.

## Generation speed by context (tokens/s)

| # | model | 0–16K | 16–24K | 24–32K | 32–40K | 40–48K |
|---|---|---|---|---|---|---|
| 1 | fast · pi · high | 8.5 | 8.1 |  |  |  |
| 2 | fast · pi · high | 8.5 | 8.1 | 7.7 | 7.5 |  |
| 3 | fast · pi · high | 8.6 | 8.1 | 7.7 | 7.4 | 7.1 |
| 4 | fast · pi · high | 8.5 | 8.1 | 7.7 | 7.5 |  |
| 5 | fast · pi · high | 8.4 | 8.3 |  |  |  |
| 6 | fast · pi · high | 8.4 | 8.1 | 7.8 | 7.4 |  |

## Not in the tables

- line 7 (semver-tests multi fast · pi · high): attempted (2026-12-12-1156-m1pro-16g-semver-tests-multi-pi-fast)
- line 8 (sales-report multi fast · pi · high): not run
