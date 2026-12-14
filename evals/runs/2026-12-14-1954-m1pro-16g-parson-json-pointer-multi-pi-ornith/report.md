# 2026-12-14-1954-m1pro-16g-parson-json-pointer-multi-pi-ornith

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-ornith` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 2h31m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | FAIL (exit 1) | Tests failed: 2 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 8 (0 failed); tasks done: 1/6
- tool calls: 309 (31 errors)
- tokens processed: 294,140 in (+6,342,125 from cache), 204,401 out; peak context 43,725
- compactions: 0
- sessions ended at full context: 4
- session start-up (until the first answer, mostly prefill of the agent's prompt): 1m20s in total, 10s per session
- generation speed: 28.2 tokens/s on average
- model time: 2.1 h generating (204,401 tokens at 26.6 t/s), 22 min reading prompts (294,140 tokens) over 277 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 32.1, 16–24K 28.5, 24–32K 26.5, 32–40K 25.1, 40–48K 24.7
- thinking: 91% of the generated text was reasoning; 51 of 277 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.4 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.5 GB in use), model server footprint 1.8 GB, worst pressure warn
- files changed: dbg, dbg.c, parson.c, parson.h, tests.c
- **outside the allowed files:** dbg, dbg.c

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 19:54 | T0 | done | 7m30s | 29 (3✗) | 33.0K  67% | 30.0 | 11.9 GB |  | 20s |
| 02 | 20:01 | T1 | context full | 13m43s | 43 | 43.3K  88% | 26.5 | 12.0 GB |  | 4s |
| 03 | 20:15 | T1 | context full | 26m51s | 60 (7✗) | 43.4K  88% | 26.4 | 12.4 GB |  | 11s |
| 04 | 20:42 | T1 | context full | 27m27s | 53 (9✗) | 43.7K  88% | 28.4 | 12.2 GB |  | 5s |
| 05 | 21:09 | T1 | continues | 24m22s | 27 (3✗) | 39.6K  80% | 29.1 | 12.2 GB |  | 6s |
| 06 | 21:34 | T1 | context full | 24m32s | 52 (8✗) | 43.7K  88% | 27.2 | 12.3 GB |  | 9s |
| 07 | 21:58 | T1 | continues | 15m55s | 18 | 42.2K  85% | 26.6 | 11.8 GB |  | 11s |
| 08 | 22:14 | T1 | interrupted | 10m31s | 27 (1✗) | 33.7K  68% | 31.4 | 12.1 GB |  | 10s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
