# 2026-12-17-2319-m1pro-16g-semver-tests-multi-pi-qwen4-fast

- problem: `semver-tests` (multi-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `523c9df`
- status: **complete**, 2h07m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 130 tests in 0.007s |
| hidden bugs caught | FAIL (exit 1) | semver checks: 48 passed, 2 failed |

## Numbers

- sessions: 17 (0 failed); tasks done: 17/17
- tool calls: 178 (4 errors)
- tokens processed: 240,505 in (+1,996,963 from cache), 79,530 out; peak context 23,727
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 15m20s in total, 54s per session
- generation speed: 16.9 tokens/s on average
- model time: 1.3 h generating (79,530 tokens at 17.3 t/s), 51 min reading prompts (240,505 tokens) over 158 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 17.3, 16–24K 17.4
- thinking: 86% of the generated text was reasoning; 4 of 158 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.3 GB, available at least 0.8 GB, swap +0.0 GB (peak 0.3 GB in use), model server footprint 1.9 GB, worst pressure warn
- power (the whole Mac): peak 35 W, average 26 W, 55 Wh
- files changed: tests/test_semver.py

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | Thu 23:19 | T0 | done | 10m52s | 9 | 16.7K  33% | 17.8 | 12.1 GB |  | 52s |
| 02 | Thu 23:30 | T1 | done | 3m44s | 7 | 11.4K  23% | 17.0 | 12.1 GB |  | 51s |
| 03 | Thu 23:34 | T2 | done | 4m46s | 10 | 13.0K  26% | 16.6 | 12.3 GB |  | 49s |
| 04 | Thu 23:39 | T3 | done | 6m07s | 8 | 16.2K  33% | 18.0 | 12.0 GB |  | 53s |
| 05 | Thu 23:45 | T4 | done | 5m36s | 8 | 13.7K  27% | 15.0 | 12.0 GB |  | 53s |
| 06 | Thu 23:50 | T5 | done | 7m11s | 13 | 18.8K  38% | 17.1 | 12.1 GB |  | 56s |
| 07 | Thu 23:58 | T6 | done | 8m28s | 12 | 17.8K  36% | 17.2 | 12.0 GB |  | 58s |
| 08 | Fri 00:06 | T7 | done | 6m29s | 7 | 16.9K  34% | 18.1 | 12.1 GB |  | 54s |
| 09 | Fri 00:13 | T8 | done | 7m20s | 10 | 19.0K  38% | 17.7 | 12.1 GB |  | 53s |
| 10 | Fri 00:20 | T9 | done | 7m07s | 13 (1✗) | 17.7K  35% | 16.4 | 12.1 GB |  | 54s |
| 11 | Fri 00:27 | T10 | done | 7m02s | 10 | 15.9K  32% | 16.7 | 12.0 GB |  | 55s |
| 12 | Fri 00:34 | T11 | done | 7m14s | 13 | 19.6K  39% | 17.0 | 12.0 GB |  | 54s |
| 13 | Fri 00:41 | T12 | done | 9m51s | 14 (1✗) | 23.7K  48% | 18.2 | 12.0 GB |  | 55s |
| 14 | Fri 00:51 | T13 | done | 10m30s | 12 | 22.2K  45% | 16.2 | 12.1 GB |  | 53s |
| 15 | Fri 01:02 | T14 | done | 7m55s | 10 | 21.0K  42% | 17.4 | 12.1 GB |  | 54s |
| 16 | Fri 01:10 | T15 | done | 11m26s | 13 (2✗) | 23.7K  48% | 15.9 | 12.0 GB |  | 55s |
| 17 | Fri 01:21 | T16 | done | 5m45s | 9 | 20.2K  41% | 15.9 | 12.0 GB |  | 54s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
