# 2026-12-10-0341-m1pro-16g-semver-tests-multi-pi-fast

- problem: `semver-tests` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `523c9df`
- status: **complete**, 3h04m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 166 tests in 0.006s |
| hidden bugs caught | FAIL (exit 1) | semver checks: 48 passed, 2 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 9/9
- tool calls: 135 (4 errors)
- tokens processed: 103,371 in (+1,453,183 from cache), 75,776 out; peak context 31,380
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 4m13s in total, 28s per session
- generation speed: 8.4 tokens/s on average
- model time: 2.6 h generating (75,776 tokens at 8.2 t/s), 30 min reading prompts (103,371 tokens) over 101 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.2, 24–32K 7.7
- thinking: 92% of the generated text was reasoning; 11 of 101 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.3 GB, available at least 0.7 GB, swap +0.1 GB (peak 0.5 GB in use), model server footprint 4.2 GB, worst pressure warn
- files changed: tests/test_bump.py, tests/test_compare.py, tests/test_parse.py, tests/test_range.py, tests/test_range_hyphen.py, tests/test_range_prerelease.py, tests/test_range_tilde_caret.py, tests/test_satisfying.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 03:41 | T0 | done | 14m35s | 12 (1✗) | 16.3K  33% | 8.6 | 12.2 GB |  | 1m21s |
| 02 | 03:56 | T1 | done | 11m05s | 10 | 14.8K  30% | 8.5 | 12.2 GB |  | 21s |
| 03 | 04:07 | T2 | done | 14m08s | 11 | 16.3K  33% | 8.5 | 12.3 GB |  | 21s |
| 04 | 04:21 | T3 | done | 13m45s | 13 | 16.5K  33% | 8.5 | 12.2 GB |  | 21s |
| 05 | 04:35 | T4 | done | 31m09s | 17 | 27.9K  56% | 8.1 | 12.2 GB | +0.1 | 21s |
| 06 | 05:06 | T5 | done | 16m42s | 15 | 19.0K  38% | 8.5 | 12.2 GB |  | 21s |
| 07 | 05:23 | T6 | done | 33m55s | 19 | 30.4K  61% | 8.0 | 12.2 GB |  | 21s |
| 08 | 05:57 | T7 | done | 35m43s | 19 (2✗) | 31.4K  63% | 8.0 | 12.2 GB |  | 21s |
| 09 | 06:32 | T8 | done | 13m32s | 19 (1✗) | 17.7K  36% | 8.4 | 12.2 GB |  | 21s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
