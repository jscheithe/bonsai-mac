# 2026-12-09-0247-m1pro-16g-parson-json-patch-multi-pi-long

- problem: `parson-json-patch` (multi-session), model `bonsai/bonsai-long` (96K, q4_0 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **complete**, 11h14m wall clock
- bonsai 0.5.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 520 |
| hidden patch tests | FAIL (exit 1) | patch tests: 123 passed, 1 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 9/9
- tool calls: 307 (24 errors)
- tokens processed: 191,076 in (+8,553,430 from cache), 187,263 out; peak context 64,654
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 9m19s in total, 1m02s per session
- generation speed: 5.9 tokens/s on average
- model time: 10.2 h generating (187,263 tokens at 5.1 t/s), 1.1 h reading prompts (191,076 tokens) over 272 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 7.1, 16–24K 6.2, 24–32K 5.5, 32–40K 5.0, 40–48K 4.6, 48–64K 4.0, 64–96K 3.6
- thinking: 92% of the generated text was reasoning; 21 of 272 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +0.7 GB (peak 1.4 GB in use), model server footprint 3.1 GB, worst pressure warn
- files changed: parson.c, parson.h, tests.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 02:47 | T0 | done | 38m08s | 22 | 27.3K  27% | 6.6 | 11.6 GB |  | 1m24s |
| 02 | 03:25 | T1 | done | 28m40s | 14 | 23.0K  23% | 6.6 | 11.5 GB |  | 22s |
| 03 | 03:54 | T2 | done | 2h16m | 63 (10✗) | 60.5K  61% | 5.5 | 11.7 GB |  | 20s |
| 04 | 06:10 | T3 | done | 24m50s | 13 | 21.4K  21% | 6.9 | 11.6 GB |  | 1m32s |
| 05 | 06:35 | T4 | done | 1h12m | 41 (2✗) | 42.9K  43% | 5.5 | 12.6 GB | +0.7 | 22s |
| 06 | 07:47 | T5 | done | 2h03m | 61 (1✗) | 59.8K  60% | 4.9 | 12.7 GB |  | 1m17s |
| 07 | 09:51 | T6 | done | 2h12m | 51 (9✗) | 64.7K  65% | 4.8 | 12.6 GB |  | 1m22s |
| 08 | 12:03 | T7 | done | 1h51m | 34 (2✗) | 53.6K  54% | 5.1 | 12.8 GB |  | 1m17s |
| 09 | 13:55 | T8 | done | 6m26s | 8 | 13.4K  13% | 7.2 | 12.6 GB |  | 1m18s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
