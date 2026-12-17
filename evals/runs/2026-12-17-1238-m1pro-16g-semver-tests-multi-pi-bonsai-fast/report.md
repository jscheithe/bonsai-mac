# 2026-12-17-1238-m1pro-16g-semver-tests-multi-pi-bonsai-fast

- problem: `semver-tests` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `523c9df`
- status: **complete**, 2h26m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 226 tests in 0.008s |
| hidden bugs caught | FAIL (exit 1) | semver checks: 47 passed, 3 failed |

## Numbers

- sessions: 10 (0 failed); tasks done: 10/10
- tool calls: 141 (1 errors)
- tokens processed: 113,162 in (+1,570,109 from cache), 80,669 out; peak context 32,928
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m38s in total, 21s per session
- generation speed: 13.0 tokens/s on average
- model time: 1.8 h generating (80,669 tokens at 12.6 t/s), 39 min reading prompts (113,162 tokens) over 110 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.3, 16–24K 12.5, 24–32K 11.7, 32–40K 11.1
- thinking: 91% of the generated text was reasoning; 10 of 110 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.7 GB, available at least 1.1 GB, swap +0.0 GB (peak 0.3 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: tests/test_bump.py, tests/test_precedence.py, tests/test_range_comparators.py, tests/test_range_hyphen.py, tests/test_range_prerelease.py, tests/test_range_tilde_caret.py, tests/test_satisfying.py, tests/test_version.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 12:38 | T0 | done | 12m05s | 10 | 18.6K  37% | 13.3 | 10.9 GB |  | 50s |
| 02 | 12:50 | T1 | done | 12m20s | 17 | 18.7K  38% | 13.0 | 10.9 GB |  | 13s |
| 03 | 13:03 | T2 | done | 11m53s | 15 | 17.2K  35% | 13.1 | 11.0 GB |  | 23s |
| 04 | 13:14 | T3 | done | 6m54s | 9 | 14.2K  28% | 13.4 | 11.4 GB |  | 10s |
| 05 | 13:21 | T4 | done | 26m09s | 19 (1✗) | 30.0K  61% | 12.3 | 11.0 GB |  | 23s |
| 06 | 13:48 | T5 | done | 17m46s | 18 | 23.6K  48% | 12.8 | 10.9 GB |  | 13s |
| 07 | 14:05 | T6 | done | 14m25s | 15 | 21.5K  43% | 12.9 | 11.0 GB |  | 23s |
| 08 | 14:20 | T7 | done | 27m21s | 18 | 32.9K  66% | 12.3 | 11.7 GB |  | 23s |
| 09 | 14:47 | T8 | done | 13m17s | 12 | 21.0K  42% | 13.0 | 11.3 GB |  | 14s |
| 10 | 15:00 | T9 | done | 3m46s | 8 | 11.5K  23% | 13.6 | 10.8 GB |  | 23s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
