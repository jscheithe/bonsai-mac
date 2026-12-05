# 2026-12-05-0021-m1pro-16g-parson-json-pointer-multi-lite

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-lite` (48K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **failed**, 6h18m wall clock
- bonsai 0.3.0, kilo 7.8.40, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | FAIL (exit 2) | make: *** [test] Abort trap: 6 |
| hidden pointer tests | FAIL (exit 133) | /Users/jakob/s/bonsai/evals/problems/parson-json-pointer/check/run.sh: line 16:… |

## Numbers

- sessions: 13 (6 failed); tasks done: 7/10
- tool calls: 221 (11 errors)
- tokens processed: 205,274 in (+5,030,739 from cache), 94,768 out; peak context 45,111
- compactions: 0
- sessions ended at full context: 6
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 15m04s in total, 1m09s per session
- generation speed: 5.5 tokens/s on average
- memory: wired peak 10.6 GB, available at least 1.6 GB, swap +0.0 GB (peak 1.0 GB in use), model server footprint 2.1 GB, worst pressure normal
- files changed: check, parson.c, parson.h, tests.c
- **outside the allowed files:** check

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 00:21 | T0 | context full | 44m49s | 17 (1✗) | 44.7K  90% | 5.5 | 10.4 GB |  | 5m12s |
| 02 | 01:06 | T0 | done | 12m06s | 8 | 24.5K  49% | 6.0 | 10.5 GB |  | 45s |
| 03 | 01:18 | T1 | done | 7m43s | 8 | 24.2K  49% | 6.0 | 10.5 GB |  | 45s |
| 04 | 01:26 | T2 | context full | 48m55s | 24 (1✗) | 43.8K  89% | 5.1 | 10.5 GB |  | 49s |
| 05 | 02:15 | T2 | done | 15m29s | 15 | 30.5K  62% | 5.6 | 10.4 GB |  | 42s |
| 06 | 02:30 | T3 | context full | 48m19s | 22 (2✗) | 44.9K  91% | 5.2 | 10.5 GB |  | 55s |
| 07 | 03:18 | T3 | done | 15m21s | 12 | 30.8K  62% | 5.7 | 10.4 GB |  | 46s |
| 08 | 03:34 | T4 | done | 22m05s | 15 | 34.5K  70% | 5.4 | 10.5 GB |  | 51s |
| 09 | 03:56 | T5 | done | 14m25s | 12 | 29.3K  59% | 5.7 | 10.5 GB |  | 51s |
| 10 | 04:10 | T6 | done | 25m17s | 18 (1✗) | 33.5K  68% | 5.5 | 10.5 GB |  | 51s |
| 11 | 04:36 | T7 | context full | 41m08s | 22 (1✗) | 43.1K  87% | 5.2 | 10.6 GB |  | 51s |
| 12 | 05:17 | T7 | context full | 39m16s | 23 (2✗) | 45.1K  91% | 5.2 | 10.5 GB |  | 52s |
| 13 | 05:56 | T7 | context full | 42m36s | 25 (3✗) | 43.1K  87% | 5.1 | 10.5 GB |  | 49s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
