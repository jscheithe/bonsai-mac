# 2026-12-05-2227-m1pro-16g-parson-json-pointer-multi-long

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: kilo
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 8h51m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 427 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 42 passed, 2 failed |

## Numbers

- sessions: 12 (0 failed); tasks done: 12/12
- tool calls: 243 (8 errors)
- tokens processed: 246,376 in (+7,073,702 from cache), 120,997 out; peak context 85,358
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 17m44s in total, 1m28s per session
- generation speed: 5.3 tokens/s on average
- model time: 7.4 h generating (120,997 tokens at 4.5 t/s), 1.4 h reading prompts (246,376 tokens) over 196 requests; tools ran 1 min
- generation speed by context (t/s): 0–16K 6.6, 16–24K 6.2, 24–32K 5.5, 32–40K 5.0, 40–48K 4.5, 48–64K 4.1, 64–96K 3.3
- thinking: 93% of the generated text was reasoning; 14 of 196 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.1 GB, available at least 0.7 GB, swap +0.5 GB (peak 0.8 GB in use), model server footprint 3.0 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Sat 22:27 | T0 | done | 38m41s | 12 | 34.9K  35% | 5.6 | 11.9 GB | +0.1 | 4m51s |
| 02 | Sat 23:06 | T1 | done | 6m30s | 8 | 23.7K  24% | 6.0 | 11.3 GB |  | 49s |
| 03 | Sat 23:13 | T2 | done | 13m18s | 11 | 27.6K  28% | 5.8 | 11.4 GB |  | 51s |
| 04 | Sat 23:26 | T3 | done | 23m38s | 18 | 31.9K  32% | 5.6 | 11.3 GB |  | 51s |
| 05 | Sat 23:50 | T4 | done | 1h38m | 37 (3✗) | 55.9K  56% | 4.7 | 12.1 GB | +0.5 | 52s |
| 06 | Sun 01:28 | T5 | done | 54m40s | 30 (3✗) | 49.8K  50% | 4.9 | 11.3 GB |  | 49s |
| 07 | Sun 02:23 | T6 | done | 24m15s | 20 | 37.7K  38% | 5.3 | 11.3 GB |  | 43s |
| 08 | Sun 02:47 | T7 | done | 19m19s | 12 | 32.2K  32% | 5.6 | 11.3 GB |  | 46s |
| 09 | Sun 03:06 | T8 | done | 18m58s | 15 | 33.1K  33% | 5.5 | 11.3 GB |  | 44s |
| 10 | Sun 03:25 | T9 | done | 31m16s | 18 | 42.2K  42% | 5.1 | 11.3 GB |  | 36s |
| 11 | Sun 03:57 | T10 | done | 3h08m | 52 (2✗) | 85.4K  86% | 4.0 | 11.4 GB |  | 46s |
| 12 | Sun 07:05 | T11 | done | 12m55s | 10 | 27.6K  28% | 5.7 | 11.2 GB |  | 5m01s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
