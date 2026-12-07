# harness-16g, pass `2026-12-05-1532-m1pro-16g`

- status: complete; started 2026-12-05T15:32:36, finished 2026-12-07T18:00:33
- machine: Apple M1 Pro · 16 GB
- versions: bonsai 0.3.0, kilo 7.8.40; bonsai 0.3.0, pi 1.8.0; bonsai 0.4.0, kilo 7.8.40; bonsai 0.4.0, pi 1.8.0
- written by `bonsai eval report harness-16g`; interpretation goes in `analysis.md` next to this file

## Runs

| # | problem | mode | model | checks | wall | sessions | ctx-full | out | generating | t/s | prompts | budget hits | wired p50 / max | avail min | run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | parson-json-pointer | multi | long · kilo · high | FAIL: hidden pointer tests (pointer tests: 42 passed, 2 failed) | 8h51m | 12 | 0 | 121K | 7.4 h | 4.5 | 1.4 h | 14/196 | 11.2 / 11.6 | 0.9 | `2026-12-05-2227-m1pro-16g-parson-json-pointer-multi-long` |
| 7 | parson-json-pointer | multi | long · pi · high | pass | 5h51m | 11 | 0 | 115K | 5.2 h | 6.1 | 39 min | 9/206 | 11.2 / 11.4 | 1.1 | `2026-12-06-0718-m1pro-16g-parson-json-pointer-multi-pi-long` |
| 8 | parson-json-pointer | multi | fast48b · pi · high | pass | 3h56m | 11 | 1 | 89K | 3.1 h | 8.0 | 50 min | 10/174 | 12.7 / 13.3 | 0.5 | `2026-12-06-1405-m1pro-16g-parson-json-pointer-multi-pi-fast48b-2` |
| 9 | parson-json-pointer | multi | long · pi · high | pass | 8h28m | 16 | 0 | 149K | 7.3 h | 5.7 | 1.2 h | 15/260 | 11.2 / 12.1 | 0.7 | `2026-12-06-2012-m1pro-16g-parson-json-pointer-multi-pi-long` |
| 10 | parson-json-pointer | multi | long · kilo · high | pass | 6h51m | 9 | 0 | 97K | 5.8 h | 4.6 | 1.0 h | 9/153 | 11.2 / 12.0 | 0.9 | `2026-12-07-0440-m1pro-16g-parson-json-pointer-multi-long` |
| 11 | parson-array-find | multi | long · kilo · high | pass | 2h15m | 10 | 0 | 35K | 1.8 h | 5.6 | 29 min | 2/90 | 11.2 / 11.6 | 1.2 | `2026-12-07-1132-m1pro-16g-parson-array-find-multi-long` |
| 12 | parson-array-find | single | long · kilo · high | pass | 47m41s | 1 | 0 | 9K | 34 min | 4.6 | 14 min | 1/20 | 11.8 / 12.2 | 0.7 | `2026-12-07-1447-m1pro-16g-parson-array-find-single-long` |
| 13 | parson-array-find | multi | long · pi · high | pass | 1h35m | 8 | 0 | 32K | 1.3 h | 6.9 | 18 min | 2/77 | 11.3 / 12.1 | 0.8 | `2026-12-07-1535-m1pro-16g-parson-array-find-multi-pi-long` |
| 14 | parson-array-find | single | long · pi · high | pass | 49m22s | 1 | 0 | 14K | 42 min | 5.6 | 8 min | 1/22 | 11.5 / 12.4 | 0.7 | `2026-12-07-1711-m1pro-16g-parson-array-find-single-pi-long` |

ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens generated. generating / prompts: hours of decode and prefill from the server log. budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.

## Generation speed by context (tokens/s)

| # | model | 0–16K | 16–24K | 24–32K | 32–40K | 40–48K | 48–64K | 64–96K |
|---|---|---|---|---|---|---|---|---|
| 6 | long · kilo · high | 6.6 | 6.2 | 5.5 | 5.0 | 4.5 | 4.1 | 3.3 |
| 7 | long · pi · high | 7.1 | 6.3 | 5.5 | 5.0 | 4.5 |  |  |
| 8 | fast48b · pi · high | 8.5 | 8.1 | 7.7 | 7.4 |  |  |  |
| 9 | long · pi · high | 7.0 | 6.3 | 5.6 | 5.0 | 4.6 | 4.2 |  |
| 10 | long · kilo · high | 6.6 | 6.2 | 5.5 | 5.1 | 4.6 | 4.0 | 3.3 |
| 11 | long · kilo · high | 6.6 | 6.1 | 5.6 | 4.9 | 4.7 |  |  |
| 12 | long · kilo · high |  | 5.8 | 5.5 | 4.7 | 4.4 | 4.2 |  |
| 13 | long · pi · high | 7.2 | 6.3 |  |  |  |  |  |
| 14 | long · pi · high | 7.5 | 6.0 | 5.6 | 5.1 |  |  |  |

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
