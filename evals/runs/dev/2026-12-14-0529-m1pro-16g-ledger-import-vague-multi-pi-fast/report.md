# 2026-12-14-0529-m1pro-16g-ledger-import-vague-multi-pi-fast

- problem: `ledger-import-vague` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `456aa5b`
- status: **complete**, 1h26m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 9 tests in 0.007s |
| hidden import checks | FAIL (exit 1) | ledger checks: 13 passed, 7 failed |

## Numbers

- sessions: 7 (0 failed); tasks done: 7/7
- tool calls: 91 (1 errors)
- tokens processed: 54,202 in (+747,395 from cache), 35,701 out; peak context 22,380
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m24s in total, 37s per session
- generation speed: 8.5 tokens/s on average
- model time: 1.2 h generating (35,701 tokens at 8.4 t/s), 15 min reading prompts (54,202 tokens) over 69 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.2
- thinking: 90% of the generated text was reasoning; 4 of 69 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +0.1 GB (peak 0.8 GB in use), model server footprint 4.2 GB, worst pressure warn
- files changed: ledger.py, tests/test_ledger.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 05:29 | T0 | done | 18m18s | 10 (1✗) | 16.6K  33% | 8.6 | 12.8 GB |  | 1m20s |
| 02 | 05:47 | T1 | done | 7m10s | 14 | 11.8K  24% | 8.7 | 12.7 GB |  | 21s |
| 03 | 05:54 | T2 | done | 8m16s | 12 | 12.7K  25% | 8.6 | 12.8 GB |  | 44s |
| 04 | 06:02 | T3 | done | 11m04s | 11 | 14.2K  28% | 8.6 | 12.8 GB |  | 38s |
| 05 | 06:13 | T4 | done | 8m56s | 13 | 14.0K  28% | 8.6 | 12.7 GB |  | 21s |
| 06 | 06:22 | T5 | done | 20m12s | 20 | 22.4K  45% | 8.2 | 12.7 GB |  | 37s |
| 07 | 06:43 | T6 | done | 12m11s | 11 | 16.6K  33% | 8.5 | 12.7 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
