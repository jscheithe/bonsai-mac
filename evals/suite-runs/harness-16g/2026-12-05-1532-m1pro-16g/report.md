# harness-16g, pass `2026-12-05-1532-m1pro-16g`

- status: stopped; started 2026-12-05T15:32:36, finished 2026-12-06T18:03:56
- machine: Apple M1 Pro · 16 GB
- versions: bonsai 0.3.0, kilo 7.8.40; bonsai 0.3.0, pi 1.8.0
- written by `bonsai eval suite harness-16g --report`; interpretation goes in `analysis.md` next to this file

## Runs

| # | problem | mode | model | checks | wall | sessions | ctx-full | out | generating | t/s | prompts | budget hits | wired p50 / max | avail min | run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | parson-json-pointer | multi | long · kilo · high | FAIL: hidden pointer tests (pointer tests: 42 passed, 2 failed) | 8h51m | 12 | 0 | 121K | 7.4 h | 4.5 | 1.4 h | 14/196 | 11.2 / 11.6 | 0.9 | `2026-12-05-2227-m1pro-16g-parson-json-pointer-multi-long` |
| 7 | parson-json-pointer | multi | long · pi · high | pass | 5h51m | 11 | 0 | 115K | 5.2 h | 6.1 | 39 min | 9/206 | 11.2 / 11.4 | 1.1 | `2026-12-06-0718-m1pro-16g-parson-json-pointer-multi-pi-long` |
| 8 | parson-json-pointer | multi | fast48b · pi · high | pass | 3h56m | 11 | 1 | 89K | 3.1 h | 8.0 | 50 min | 10/174 | 12.7 / 13.3 | 0.5 | `2026-12-06-1405-m1pro-16g-parson-json-pointer-multi-pi-fast48b-2` |

ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens generated. generating / prompts: hours of decode and prefill from the server log. budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.

## Generation speed by context (tokens/s)

| # | model | 0–16K | 16–24K | 24–32K | 32–40K | 40–48K | 48–64K | 64–96K |
|---|---|---|---|---|---|---|---|---|
| 6 | long · kilo · high | 6.6 | 6.2 | 5.5 | 5.0 | 4.5 | 4.1 | 3.3 |
| 7 | long · pi · high | 7.1 | 6.3 | 5.5 | 5.0 | 4.5 |  |  |
| 8 | fast48b · pi · high | 8.5 | 8.1 | 7.7 | 7.4 |  |  |  |

## Benchmarks

| # | profile | KV | ub | prompt | prefill t/s | decode t/s | wired | server | pressure | note |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | fast-ub256 | f16 | 256 | 4K | 64.3 | 8.96 | 12.7 | 3.6 | warn |  |
| 1 | fast-ub256 | f16 | 256 | 43K | 51.7 | 7.06 | 12.5 | 3.7 | warn |  |
| 2 | kf16-vq4 | f16/q4_0 | 256 | 4K | 29.5 | 6.06 | 11.9 | 3.2 | warn |  |
| 2 | kf16-vq4 | f16/q4_0 | 256 | 8K | 18.0 | 3.77 | 11.9 | 3.2 | warn |  |
| 3 | kq4-vf16 | q4_0/f16 | 256 | 4K | 44.2 | 7.24 | 11.8 | 3.2 | normal |  |
| 3 | kq4-vf16 | q4_0/f16 | 256 | 8K | 31.2 | 5.2 | 11.8 | 3.2 | normal |  |
| 4 | fast64 | f16 | 256 | 4K | 63.1 | 8.48 | 13.3 | 4.6 | warn |  |
| 4 | fast64 | f16 | 256 | 30K | 55.2 | 7.09 | 13.2 | 4.6 | warn |  |
| 4 | fast64 | f16 | 256 | 58K | 47.7 | 6.19 | 13.2 | 4.7 | warn |  |
| 5 | max | q4_0 | 256 | 4K | 64.2 | 8.34 | 12.3 | 2.9 | normal |  |
| 5 | max | q4_0 | 256 | 30K | 55.3 | 5.33 | 12.2 | 2.9 | normal |  |
| 5 | max | q4_0 | 256 | 113K | 37.4 | 2.52 | 12.7 | 3.0 | normal |  |

## Not in the tables

- line 9 (parson-json-pointer multi long · pi · high): attempted (2026-12-06-1802-m1pro-16g-parson-json-pointer-multi-pi-long)
- line 10 (parson-json-pointer multi long · kilo · high): not run
- line 11 (parson-array-find multi long · kilo · high): not run
- line 12 (parson-array-find multi long · pi · high): not run
- line 13 (parson-json-pointer single long · kilo · high): not run
