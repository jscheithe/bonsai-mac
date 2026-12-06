# debug-16g, pass `legacy`

- status: complete; started 2026-12-03T13:00:19, finished 2026-12-05T13:35:28
- machine: Apple M1 Pro · 16 GB
- versions: bonsai 0.3.0, kilo 7.8.40
- written by `bonsai eval suite debug-16g --report`; interpretation goes in `analysis.md` next to this file

## Runs

| # | problem | mode | model | checks | wall | sessions | ctx-full | out | generating | t/s | prompts | budget hits | wired p50 / max | avail min | run |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 7 | parson-json-pointer | multi | long · kilo · high | FAIL: hidden pointer tests (pointer tests: 43 passed, 1 failed) | 4h15m | 13 | 0 | 60K | 3.1 h | 5.4 | 1.1 h | 3/133 | 11.2 / 12.0 | 0.7 | `2026-12-03-2252-m1pro-16g-parson-json-pointer-multi-long` |
| 8 | parson-json-pointer | multi | long · kilo · medium | pass | 4h17m | 9 | 0 | 64K | 3.5 h | 5.1 | 46 min | 7/124 | 11.1 / 11.7 | 0.9 | `2026-12-04-1122-m1pro-16g-parson-json-pointer-multi-long` |
| 9 | parson-json-pointer | multi | long · kilo · high | pass | 4h25m | 10 | 0 | 71K | 3.7 h | 5.3 | 44 min | 6/125 | 11.1 / 12.2 | 0.8 | `2026-12-04-1540-m1pro-16g-parson-json-pointer-multi-long` |
| 10 | parson-json-pointer | multi | max · kilo · high | pass | 5h15m | 10 | 0 | 78K | 4.3 h | 5.1 | 58 min | 5/144 | 11.9 / 12.7 | 0.6 | `2026-12-04-0307-m1pro-16g-parson-json-pointer-multi-max` |
| 11 | parson-json-pointer | multi | fast · kilo · high | FAIL: hidden pointer tests (pointer tests: 42 passed, 2 failed) | 4h13m | 13 | 3 | 81K | 3.0 h | 7.6 | 1.2 h | 22/167 | 12.1 / 12.8 | 0.6 | `2026-12-04-2006-m1pro-16g-parson-json-pointer-multi-fast` |
| 12 | parson-json-pointer | multi | lite · kilo · high | run failed; FAIL: make test (make: *** [test] Abort trap: 6); hidden pointer tests (~/s/bonsai/evals/problems/parson-json-pointer/check/run.sh:…) | 6h18m | 13 | 6 | 95K | 5.1 h | 5.2 | 1.2 h | 23/176 | 10.4 / 10.6 | 1.6 | `2026-12-05-0021-m1pro-16g-parson-json-pointer-multi-lite` |
| 13 | parson-json-pointer | single | max · kilo · high | pass | 6h55m | 1 | 0 +1c | 67K | 5.8 h | 3.2 | 1.1 h | 5/86 | 12.5 / 13.4 | 0.4 | `2026-12-05-0639-m1pro-16g-parson-json-pointer-single-max` |

ctx-full: sessions ended at a nearly full context (+Nc: compactions). out: tokens generated. generating / prompts: hours of decode and prefill from the server log. budget hits: steps the reasoning budget cut off, of all steps. Memory in GB.

## Generation speed by context (tokens/s)

| # | model | 0–16K | 16–24K | 24–32K | 32–40K | 40–48K | 48–64K | 64–96K | 96–128K |
|---|---|---|---|---|---|---|---|---|---|
| 7 | long · kilo · high |  | 6.2 | 5.5 | 5.0 |  |  |  |  |
| 8 | long · kilo · medium | 6.6 | 6.1 | 5.5 | 5.0 | 4.5 | 4.1 |  |  |
| 9 | long · kilo · high | 6.6 | 6.1 | 5.5 | 5.0 | 4.6 |  |  |  |
| 10 | max · kilo · high | 6.6 | 6.1 | 5.4 | 5.0 | 4.6 | 4.3 |  |  |
| 11 | fast · kilo · high | 8.3 | 8.1 | 7.7 | 7.4 | 7.1 |  |  |  |
| 12 | lite · kilo · high |  | 6.1 | 5.5 | 5.0 | 4.6 |  |  |  |
| 13 | max · kilo · high |  | 6.3 | 5.5 | 4.9 | 4.5 | 4.0 | 3.2 | 2.6 |

## Benchmarks

| # | profile | KV | ub | prompt | prefill t/s | decode t/s | wired | server | pressure | note |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | lite | q4_0 | 512 | 4K | 64.3 | 8.36 | 10.6 | 1.5 | warn |  |
| 1 | lite | q4_0 | 512 | 15K | 61.0 | 6.58 | 10.4 | 1.5 | normal |  |
| 1 | lite | q4_0 | 512 | 30K | 55.8 | 5.36 | 10.5 | 1.5 | normal |  |
| 1 | lite | q4_0 | 512 | 43K | 52.3 | 4.53 | 10.3 | 1.6 | normal |  |
| 2 | fast | f16 | 512 | 4K | 64.7 | 8.97 | 12.5 | 3.6 | warn |  |
| 2 | fast | f16 | 512 | 15K | 61.1 | 8.29 | 12.6 | 3.6 | warn |  |
| 2 | fast | f16 | 512 | 30K | 56.1 | 7.61 | 12.9 | 3.7 | warn |  |
| 2 | fast | f16 | 512 | 43K | 52.4 | 7.07 | 12.3 | 3.7 | warn |  |
| 3 | q8-64k | q8_0 | 512 | 4K | 64.5 | 7.22 | 11.6 | 2.7 | normal |  |
| 3 | q8-64k | q8_0 | 512 | 15K | 61.2 | 4.74 | 11.5 | 2.8 | normal |  |
| 3 | q8-64k | q8_0 | 512 | 30K | 56.1 | 3.21 | 11.5 | 2.8 | normal |  |
| 3 | q8-64k | q8_0 | 512 | 43K | 52.3 | 2.5 | 11.4 | 2.8 | normal |  |
| 3 | q8-64k | q8_0 | 512 | 58K | 48.5 | 2.01 | 11.5 | 2.9 | normal |  |
| 4 | long | q4_0 | 512 | 4K | 65.0 | 8.38 | 11.4 | 2.3 | normal |  |
| 4 | long | q4_0 | 512 | 15K | 61.1 | 6.67 | 11.4 | 2.3 | normal |  |
| 4 | long | q4_0 | 512 | 30K | 56.1 | 5.33 | 11.4 | 2.4 | normal |  |
| 4 | long | q4_0 | 512 | 43K | 52.2 | 4.5 | 12.2 | 2.4 | normal |  |
| 4 | long | q4_0 | 512 | 58K | 48.5 | 3.84 | 11.2 | 2.4 | normal |  |
| 4 | long | q4_0 | 512 | 84K | 42.9 | 3.06 | 11.3 | 2.5 | normal |  |
| 5 | max | q4_0 | 512 | 4K | 64.9 | 8.34 | 12.0 | 2.9 | normal |  |
| 5 | max | q4_0 | 512 | 15K | 61.2 | 6.67 | 11.9 | 2.9 | normal |  |
| 5 | max | q4_0 | 512 | 30K | 56.1 | 5.35 | 12.8 | 2.9 | warn |  |
| 5 | max | q4_0 | 512 | 43K | 51.7 | 4.47 | 12.6 | 3.0 | warn |  |
| 5 | max | q4_0 | 512 | 58K | 47.7 | 3.86 | 12.4 | 3.0 | warn |  |
| 5 | max | q4_0 | 512 | 84K | 42.8 | 3.02 | 12.9 | 3.0 | warn |  |
| 5 | max | q4_0 | 512 | 113K | 38.0 | 2.51 | 12.8 | 3.1 | warn |  |
| 6 | max-ub256 | q4_0 | 256 | 4K | 64.6 | 8.36 | 11.9 | 2.9 | normal |  |
| 6 | max-ub256 | q4_0 | 256 | 30K | 55.7 | 5.35 | 11.9 | 2.9 | normal |  |
| 6 | max-ub256 | q4_0 | 256 | 113K | 37.6 | 2.51 | 11.9 | 3.0 | normal |  |
