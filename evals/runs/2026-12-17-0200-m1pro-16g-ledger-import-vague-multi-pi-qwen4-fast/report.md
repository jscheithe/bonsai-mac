# 2026-12-17-0200-m1pro-16g-ledger-import-vague-multi-pi-qwen4-fast

- problem: `ledger-import-vague` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `456aa5b`
- status: **complete**, 55m14s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 13 tests in 0.552s |
| hidden import checks | FAIL (exit 1) | ledger checks: 17 passed, 3 failed |

## Numbers

- sessions: 8 (0 failed); tasks done: 8/8
- tool calls: 116 (8 errors)
- tokens processed: 87,585 in (+1,087,152 from cache), 35,995 out; peak context 25,008
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 7m12s in total, 54s per session
- generation speed: 17.2 tokens/s on average
- model time: 35 min generating (35,995 tokens at 17.0 t/s), 19 min reading prompts (87,585 tokens) over 96 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 17.2, 16–24K 16.8, 24–32K 15.7
- thinking: 89% of the generated text was reasoning; 3 of 96 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.1 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: README.md, ledger.py, tests/test_ledger.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 02:01 | T0 | done | 10m48s | 15 | 18.3K  37% | 17.7 | 12.0 GB |  | 56s |
| 02 | 02:11 | T1 | done | 3m04s | 9 | 9.3K  18% | 16.8 | 12.0 GB |  | 52s |
| 03 | 02:14 | T2 | done | 3m54s | 11 | 11.0K  22% | 17.1 | 12.0 GB |  | 51s |
| 04 | 02:18 | T3 | done | 3m55s | 11 (1✗) | 11.5K  23% | 17.1 | 12.0 GB |  | 53s |
| 05 | 02:22 | T4 | done | 4m04s | 10 | 12.2K  24% | 17.7 | 12.0 GB |  | 52s |
| 06 | 02:26 | T5 | done | 9m47s | 23 (4✗) | 19.0K  38% | 17.3 | 12.1 GB |  | 56s |
| 07 | 02:36 | T6 | done | 12m33s | 22 (3✗) | 25.0K  50% | 16.6 | 12.0 GB |  | 53s |
| 08 | 02:49 | T7 | done | 6m52s | 15 | 16.9K  34% | 17.1 | 12.1 GB |  | 55s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
