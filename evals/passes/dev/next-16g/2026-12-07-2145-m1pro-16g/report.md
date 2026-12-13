# next-16g, pass `2026-12-07-2145-m1pro-16g`

- status: complete; started 2026-12-07T21:45:29, finished 2026-12-08T12:43:53
- machine: Apple M1 Pro · 16 GB
- versions: bonsai 0.5.0, pi 1.8.0
- written by `bonsai eval report next-16g`; interpretation goes in `analysis.md` next to this file

## Runs

| # | problem | mode | model | checks | wall | sessions | ctx-full | out | generating | t/s | prompts | budget hits | wired p50 / max | avail min | run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | parson-json-pointer | multi | lite · pi · high | FAIL: hidden pointer tests (pointer tests: 43 passed, 1 failed) | 3h17m | 7 | 0 | 63K | 2.8 h | 6.2 | 26 min | 19/121 | 10.3 / 11.0 | 0.9 | `2026-12-07-2145-m1pro-16g-parson-json-pointer-multi-pi-lite` |
| 2 | parson-json-pointer | multi | fast-b1k · pi · high | FAIL: hidden pointer tests (pointer tests: 43 passed, 1 failed) | 4h00m | 7 | 2 | 99K | 3.4 h | 7.9 | 33 min | 22/188 | 12.3 / 12.5 | 0.6 | `2026-12-08-0103-m1pro-16g-parson-json-pointer-multi-pi-fast-b1k` |
| 3 | parson-json-pointer | multi | fast · pi · low | run stopped; FAIL: hidden pointer tests (pointer tests: 43 passed, 1 failed) | 4h41m | 9 | 3 | 112K | 3.9 h | 7.9 | 44 min | 12/160 | 12.3 / 13.0 | 0.6 | `2026-12-08-0504-m1pro-16g-parson-json-pointer-multi-pi-fast` |
| 4 | parson-json-pointer | multi | fast64 · pi · high | FAIL: hidden pointer tests (pointer tests: 40 passed, 4 failed) | 2h52m | 7 | 0 | 58K | 2.4 h | 6.6 | 26 min | 6/99 | 13.0 / 13.5 | 0.5 | `2026-12-08-0950-m1pro-16g-parson-json-pointer-multi-pi-fast64` |

ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens generated. generating / prompts: hours of decode and prefill from the server log. budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.

## Generation speed by context (tokens/s)

| # | model | 0–16K | 16–24K | 24–32K | 32–40K | 40–48K |
|---|---|---|---|---|---|---|
| 1 | lite · pi · high | 7.1 | 6.2 | 5.5 | 5.1 |  |
| 2 | fast-b1k · pi · high | 8.5 | 8.1 | 7.7 | 7.4 | 7.1 |
| 3 | fast · pi · low | 8.5 | 8.1 | 7.7 | 7.4 | 7.1 |
| 4 | fast64 · pi · high | 6.7 | 6.6 | 6.4 |  |  |
