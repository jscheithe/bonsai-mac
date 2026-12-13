# 2026-12-10-2333-m1pro-16g-parson-json-pointer-multi-pi-fast

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 3h35m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 422 |
| hidden pointer tests | pass | pointer tests: 44 passed, 0 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 9/9
- tool calls: 179 (5 errors)
- tokens processed: 173,247 in (+2,648,888 from cache), 78,371 out; peak context 34,747
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m30s in total, 30s per session
- generation speed: 8.3 tokens/s on average
- model time: 2.7 h generating (78,371 tokens at 8.0 t/s), 52 min reading prompts (173,247 tokens) over 150 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.5
- thinking: 90% of the generated text was reasoning; 5 of 150 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.9 GB, available at least 0.5 GB, swap +0.2 GB (peak 1.1 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Thu 23:33 | T0 | done | 20m21s | 19 | 23.7K  48% | 8.3 | 12.7 GB | +0.1 | 1m19s |
| 02 | Thu 23:53 | T1 | done | 3m26s | 6 | 9.5K  19% | 8.7 | 12.6 GB |  | 20s |
| 03 | Thu 23:57 | T2 | done | 9m27s | 10 | 13.4K  27% | 8.6 | 12.9 GB | +0.1 | 23s |
| 04 | Fri 00:06 | T3 | done | 17m15s | 15 | 18.6K  37% | 8.4 | 12.6 GB |  | 21s |
| 05 | Fri 00:24 | T4 | done | 48m00s | 46 (2✗) | 34.4K  70% | 8.0 | 12.8 GB | +0.2 | 21s |
| 06 | Fri 01:12 | T5 | done | 46m41s | 26 (3✗) | 34.5K  70% | 7.9 | 12.6 GB | +0.1 | 37s |
| 07 | Fri 01:58 | T6 | done | 15m42s | 16 | 19.9K  40% | 8.3 | 12.4 GB |  | 22s |
| 08 | Fri 02:14 | T7 | done | 50m32s | 34 | 34.7K  70% | 8.0 | 12.5 GB | +0.1 | 22s |
| 09 | Fri 03:05 | T8 | done | 3m54s | 7 | 11.4K  23% | 8.6 | 12.4 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
