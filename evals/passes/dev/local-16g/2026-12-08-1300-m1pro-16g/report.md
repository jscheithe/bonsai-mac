# local-16g, pass `2026-12-08-1300-m1pro-16g`

- status: complete; started 2026-12-08T13:00:23, finished 2026-12-08T20:58:35
- machine: Apple M1 Pro · 16 GB
- versions: bonsai 0.5.0, pi 1.8.0
- written by `bonsai eval report local-16g`; interpretation goes in `analysis.md` next to this file

## Runs

| # | problem | mode | model | checks | wall | sessions | ctx-full | out | generating | t/s | prompts | budget hits | wired p50 / max | avail min | run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | parson-array-find | single | lite · pi · high | run timeout; pass | 1h00m | 1 (1 failed) | 0 +1c | 15K | 50 min | 5.7 | 9 min | 1/24 | 10.0 / 10.1 | 2.4 | `2026-12-08-1321-m1pro-16g-parson-array-find-single-pi-lite` |
| 4 | parson-array-find | multi | fast · pi · high | pass | 39m43s | 4 | 0 | 16K | 30 min | 8.5 | 9 min | 1/38 | 12.2 / 12.3 | 0.8 | `2026-12-08-1421-m1pro-16g-parson-array-find-multi-pi-fast` |
| 5 | parson-json-pointer | multi | fast · pi · high | pass | 2h10m | 7 | 0 | 54K | 1.8 h | 8.2 | 21 min | 4/109 | 12.4 / 13.0 | 0.5 | `2026-12-08-1847-m1pro-16g-parson-json-pointer-multi-pi-fast` |

ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens generated. generating / prompts: hours of decode and prefill from the server log. budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.

## Generation speed by context (tokens/s)

| # | model | 0–16K | 16–24K | 24–32K | 32–40K |
|---|---|---|---|---|---|
| 3 | lite · pi · high | 7.9 | 6.0 | 5.6 | 5.0 |
| 4 | fast · pi · high | 8.5 |  |  |  |
| 5 | fast · pi · high | 8.5 | 8.1 | 7.7 | 7.5 |

## Benchmarks

| # | profile | KV | ub | prompt | prefill t/s | decode t/s | wired | server | pressure | note |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | lite | q4_0 | 512 | 4K | 64.1 | 8.34 | 10.2 | 1.4 | normal |  |
| 1 | lite | q4_0 | 512 | 30K | 56.0 | 5.3 | 10.2 | 1.5 | normal |  |
| 2 | fast | f16 | 512 | 4K | 64.8 | 8.92 | 12.3 | 3.6 | normal |  |
| 2 | fast | f16 | 512 | 30K | 56.0 | 7.6 | 12.7 | 3.7 | normal |  |
