# 2026-12-17-0046-m1pro-16g-ledger-import-vague-multi-pi-bonsai-fast

- problem: `ledger-import-vague` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `456aa5b`
- status: **complete**, 1h13m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 8 tests in 0.012s |
| hidden import checks | FAIL (exit 1) | ledger checks: 13 passed, 7 failed |

## Numbers

- sessions: 6 (0 failed); tasks done: 6/6
- tool calls: 98 (1 errors)
- tokens processed: 45,899 in (+1,014,323 from cache), 45,285 out; peak context 23,978
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 2m40s in total, 26s per session
- generation speed: 13.2 tokens/s on average
- model time: 58 min generating (45,285 tokens at 13.0 t/s), 16 min reading prompts (45,899 tokens) over 79 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.3, 16–24K 12.6
- thinking: 92% of the generated text was reasoning; 9 of 79 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.0 GB, available at least 1.6 GB, swap +0.0 GB (peak 0.3 GB in use), model server footprint 4.1 GB, worst pressure normal
- files changed: ledger.py, tests/test_ledger.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 00:46 | T0 | done | 15m48s | 17 | 19.2K  39% | 13.3 | 10.9 GB |  | 1m27s |
| 02 | 01:02 | T1 | done | 7m26s | 12 | 14.7K  29% | 13.4 | 11.0 GB |  | 15s |
| 03 | 01:10 | T2 | done | 11m16s | 15 | 17.2K  35% | 13.2 | 10.9 GB |  | 14s |
| 04 | 01:21 | T3 | done | 12m40s | 16 | 18.0K  36% | 13.1 | 10.9 GB |  | 16s |
| 05 | 01:34 | T4 | done | 9m02s | 16 | 16.6K  33% | 13.3 | 10.8 GB |  | 13s |
| 06 | 01:43 | T5 | done | 17m33s | 22 (1✗) | 24.0K  48% | 12.7 | 10.9 GB |  | 14s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
