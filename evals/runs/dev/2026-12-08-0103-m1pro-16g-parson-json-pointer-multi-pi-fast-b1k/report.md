# 2026-12-08-0103-m1pro-16g-parson-json-pointer-multi-pi-fast-b1k

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast-b1k` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 4h00m wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 402 |
| hidden pointer tests | FAIL (exit 1) | pointer tests: 43 passed, 1 failed |

## Numbers

- sessions: 7 (0 failed); tasks done: 5/5
- tool calls: 214 (11 errors)
- tokens processed: 105,890 in (+4,043,484 from cache), 98,503 out; peak context 44,253
- compactions: 0
- sessions ended at full context: 2
- session start-up (until the first answer, mostly prefill of the agent's prompt): 5m52s in total, 50s per session
- generation speed: 8.1 tokens/s on average
- model time: 3.4 h generating (98,503 tokens at 7.9 t/s), 33 min reading prompts (105,890 tokens) over 188 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.7, 32–40K 7.4, 40–48K 7.1
- thinking: 94% of the generated text was reasoning; 22 of 188 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.5 GB, available at least 0.6 GB, swap +0.5 GB (peak 1.7 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 01:03 | T0 | done | 14m28s | 13 (1✗) | 18.1K  36% | 8.5 | 12.5 GB | +0.5 | 1m19s |
| 02 | 01:17 | T1 | context full | 57m42s | 47 (2✗) | 44.3K  90% | 7.7 | 12.4 GB | +0.3 | 22s |
| 03 | 02:15 | T1 | done | 32m54s | 30 (1✗) | 28.2K  57% | 8.2 | 12.4 GB |  | 1m27s |
| 04 | 02:48 | T2 | context full | 58m08s | 41 (1✗) | 44.2K  89% | 7.7 | 12.5 GB | +0.4 | 38s |
| 05 | 03:46 | T2 | done | 43m02s | 37 (3✗) | 33.6K  68% | 8.0 | 12.4 GB |  | 1m16s |
| 06 | 04:29 | T3 | done | 15m23s | 18 | 19.2K  39% | 8.4 | 12.3 GB |  | 27s |
| 07 | 04:45 | T4 | done | 19m08s | 28 (3✗) | 22.6K  45% | 8.3 | 12.4 GB | +0.1 | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
