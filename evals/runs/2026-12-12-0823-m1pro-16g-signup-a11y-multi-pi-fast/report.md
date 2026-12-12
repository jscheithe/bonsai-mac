# 2026-12-12-0823-m1pro-16g-signup-a11y-multi-pi-fast

- problem: `signup-a11y` (multi-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `5c4869a`
- status: **complete**, 3h33m wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| node tests | pass | ℹ tests 37 |
| hidden signup checks | FAIL (exit 1) | signup checks: 33 passed, 2 failed |

## Numbers

- sessions: 14 (0 failed); tasks done: 14/14
- tool calls: 168 (9 errors)
- tokens processed: 215,551 in (+2,078,515 from cache), 72,909 out; peak context 35,501
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 6m40s in total, 28s per session
- generation speed: 8.3 tokens/s on average
- model time: 2.5 h generating (72,909 tokens at 8.1 t/s), 1.1 h reading prompts (215,551 tokens) over 133 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.4, 16–24K 8.1, 24–32K 7.8, 32–40K 7.4
- thinking: 89% of the generated text was reasoning; 8 of 133 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 13.2 GB, available at least 0.5 GB, swap +0.4 GB (peak 1.3 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: app.js, index.html, styles.css, test/validate.test.js, validate.js

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 08:23 | T0 | done | 22m21s | 12 | 18.2K  36% | 8.5 | 12.5 GB |  | 1m20s |
| 02 | 08:45 | T1 | done | 6m58s | 9 | 14.2K  28% | 8.5 | 12.6 GB |  | 21s |
| 03 | 08:52 | T2 | done | 7m57s | 9 | 15.2K  30% | 8.5 | 12.8 GB |  | 23s |
| 04 | 09:00 | T3 | done | 8m11s | 7 | 14.9K  30% | 8.5 | 12.8 GB |  | 21s |
| 05 | 09:08 | T4 | done | 6m53s | 10 | 14.4K  29% | 8.5 | 12.8 GB |  | 37s |
| 06 | 09:15 | T5 | done | 16m24s | 15 (1✗) | 20.4K  41% | 8.3 | 12.8 GB | +0.1 | 23s |
| 07 | 09:32 | T6 | done | 10m22s | 8 | 15.9K  32% | 8.4 | 12.6 GB |  | 38s |
| 08 | 09:42 | T7 | done | 51m24s | 23 (3✗) | 35.5K  72% | 7.8 | 12.6 GB | +0.1 | 21s |
| 09 | 10:34 | T8 | done | 5m14s | 8 | 15.1K  30% | 8.5 | 12.6 GB |  | 21s |
| 10 | 10:39 | T9 | done | 8m23s | 10 | 17.5K  35% | 8.4 | 12.6 GB |  | 22s |
| 11 | 10:47 | T10 | done | 8m25s | 10 | 18.2K  36% | 8.4 | 12.6 GB |  | 21s |
| 12 | 10:56 | T11 | done | 14m07s | 8 | 21.3K  43% | 8.3 | 12.8 GB |  | 22s |
| 13 | 11:10 | T12 | done | 9m12s | 9 | 20.9K  42% | 8.3 | 12.7 GB |  | 21s |
| 14 | 11:19 | T13 | done | 36m59s | 30 (5✗) | 34.9K  70% | 7.8 | 13.2 GB | +0.4 | 23s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
