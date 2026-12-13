# 2026-12-08-2122-m1pro-16g-parson-json-patch-multi-pi-fast

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **stopped** (T5 filled the context 3 sessions in a row: split it in .bonsai/state.json or use a profile with a larger window), 5h24m wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 447 |
| hidden patch tests | pass | patch tests: 124 passed, 0 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 5/9
- tool calls: 185 (15 errors)
- tokens processed: 140,579 in (+3,273,729 from cache), 131,824 out; peak context 44,547
- compactions: 0
- sessions ended at full context: 4
- session start-up (until the first answer, mostly prefill of the agent's prompt): 6m35s in total, 43s per session
- generation speed: 8.1 tokens/s on average
- model time: 4.7 h generating (131,824 tokens at 7.8 t/s), 43 min reading prompts (140,579 tokens) over 151 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.8, 32–40K 7.4, 40–48K 7.2
- thinking: 94% of the generated text was reasoning; 20 of 151 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 15.1 GB, available at least 0.1 GB, swap +3.1 GB (peak 3.8 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, smoke_patch, smoke_patch.c, smoke_patch_asan, tests.c
- **outside the allowed files:** smoke_patch, smoke_patch.c, smoke_patch_asan

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Tue 21:22 | T0 | done | 26m24s | 14 | 26.7K  54% | 8.2 | 15.1 GB | +3.1 | 34s |
| 02 | Tue 21:48 | T1 | context full | 59m12s | 37 (3✗) | 43.8K  89% | 7.7 | 12.7 GB | +0.1 | 22s |
| 03 | Tue 22:47 | T1 | done | 14m12s | 14 | 18.8K  38% | 8.4 | 12.6 GB |  | 1m18s |
| 04 | Tue 23:02 | T2 | done | 15m55s | 14 | 19.4K  39% | 8.4 | 12.5 GB |  | 20s |
| 05 | Tue 23:18 | T3 | done | 14m12s | 14 | 19.2K  39% | 8.4 | 12.6 GB |  | 20s |
| 06 | Tue 23:32 | T4 | done | 18m06s | 14 | 21.6K  43% | 8.3 | 12.9 GB |  | 22s |
| 07 | Tue 23:50 | T5 | context full | 59m52s | 25 (3✗) | 44.5K  90% | 7.8 | 12.8 GB | +0.2 | 20s |
| 08 | Wed 00:50 | T5 | context full | 55m09s | 27 (3✗) | 43.2K  87% | 7.8 | 12.8 GB |  | 1m35s |
| 09 | Wed 01:45 | T5 | context full | 1h01m | 26 (6✗) | 43.1K  87% | 7.8 | 12.7 GB |  | 1m19s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
