# hard-16g, pass `2026-12-08-2121-m1pro-16g`

- status: running; started 2026-12-08T21:21:56
- machine: Apple M1 Pro · 16 GB
- versions: bonsai 0.5.0, pi 1.8.0
- written by `bonsai eval report hard-16g`; interpretation goes in `analysis.md` next to this file

## Runs

| # | problem | mode | model | checks | wall | sessions | ctx-full | out | generating | t/s | prompts | budget hits | wired p50 / max | avail min | run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | parson-json-patch | multi | fast · pi · high | run stopped; pass | 5h24m | 9 | 4 | 132K | 4.7 h | 7.8 | 43 min | 20/151 | 12.6 / 12.9 | 0.6 | `2026-12-08-2122-m1pro-16g-parson-json-patch-multi-pi-fast` |
| 2 | parson-json-patch | multi | long · pi · high | FAIL: hidden patch tests (patch tests: 123 passed, 1 failed) | 11h14m | 9 | 0 | 187K | 10.2 h | 5.1 | 1.1 h | 21/272 | 12.5 / 12.8 | 0.6 | `2026-12-09-0247-m1pro-16g-parson-json-patch-multi-pi-long` |

ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens generated. generating / prompts: hours of decode and prefill from the server log. budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.

## Generation speed by context (tokens/s)

| # | model | 0–16K | 16–24K | 24–32K | 32–40K | 40–48K | 48–64K | 64–96K |
|---|---|---|---|---|---|---|---|---|
| 1 | fast · pi · high | 8.5 | 8.1 | 7.8 | 7.4 | 7.2 |  |  |
| 2 | long · pi · high | 7.1 | 6.2 | 5.5 | 5.0 | 4.6 | 4.0 | 3.6 |

## Not in the tables

- line 3 (parson-json-patch multi fast64 · pi · high): failed (2026-12-09-1402-m1pro-16g-parson-json-patch-multi-pi-fast64)
