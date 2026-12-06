# 2026-12-06-0718-m1pro-16g-parson-json-pointer-multi-pi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 5h51m wall clock
- bonsai 0.3.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 457 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 11 (0 failed); tasks done: 11/11
- tool calls: 240 (36 errors)
- tokens processed: 129,634 in (+3,614,944 from cache), 114,788 out; peak context 45,240
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 7m09s in total, 39s per session
- model time: 5.2 h generating (114,788 tokens at 6.1 t/s), 39 min reading prompts (129,634 tokens) over 206 requests
- generation speed by context (t/s): 0–16K 7.1, 16–24K 6.3, 24–32K 5.5, 32–40K 5.0, 40–48K 4.5
- memory: wired peak 11.4 GB, available at least 1.1 GB, swap +0.0 GB (peak 0.4 GB in use), model server footprint 3.1 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 07:19 | T0 | done | 41m43s | 17 (2✗) | 30.4K  30% |  | 11.3 GB |  | 1m40s |
| 02 | 08:00 | T1 | done | 12m11s | 16 (2✗) | 14.5K  14% |  | 11.3 GB |  | 46s |
| 03 | 08:12 | T2 | done | 28m10s | 21 (2✗) | 22.1K  22% |  | 11.3 GB |  | 22s |
| 04 | 08:41 | T3 | done | 54m52s | 36 (11✗) | 33.7K  34% |  | 11.3 GB |  | 22s |
| 05 | 09:35 | T4 | done | 1h32m | 45 (9✗) | 45.2K  46% |  | 11.2 GB |  | 22s |
| 06 | 11:08 | T5 | done | 22m29s | 22 (2✗) | 22.2K  22% |  | 11.4 GB |  | 1m16s |
| 07 | 11:30 | T6 | done | 29m49s | 24 (3✗) | 23.8K  24% |  | 11.2 GB |  | 39s |
| 08 | 12:00 | T7 | done | 15m12s | 13 (1✗) | 16.7K  16% |  | 11.3 GB |  | 33s |
| 09 | 12:15 | T8 | done | 18m51s | 15 (2✗) | 18.5K  18% |  | 11.3 GB |  | 21s |
| 10 | 12:34 | T9 | done | 27m53s | 18 (1✗) | 24.5K  24% |  | 11.3 GB |  | 21s |
| 11 | 13:02 | T10 | done | 8m24s | 13 (1✗) | 12.7K  12% |  | 11.3 GB |  | 22s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
