# 2026-12-17-0941-m1pro-16g-signup-a11y-multi-pi-bonsai-fast

- problem: `signup-a11y` (multi-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `5c4869a`
- status: **complete**, 2h38m wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| node tests | pass | ℹ tests 13 |
| hidden signup checks | pass | signup checks: 35 passed, 0 failed |

## Numbers

- sessions: 9 (0 failed); tasks done: 9/9
- tool calls: 141 (13 errors)
- tokens processed: 129,239 in (+1,901,972 from cache), 84,255 out; peak context 36,526
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 3m43s in total, 24s per session
- generation speed: 12.8 tokens/s on average
- model time: 1.9 h generating (84,255 tokens at 12.4 t/s), 45 min reading prompts (129,239 tokens) over 111 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.2, 16–24K 12.6, 24–32K 11.7, 32–40K 11.0
- thinking: 92% of the generated text was reasoning; 12 of 111 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 11.6 GB, available at least 1.0 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: app.js, index.html, styles.css, test/app.test.js, test/validate.test.js, validate.js

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 09:41 | T0 | done | 27m58s | 15 (1✗) | 27.9K  56% | 12.8 | 10.9 GB |  | 1m38s |
| 02 | 10:09 | T1 | done | 11m48s | 15 (1✗) | 18.9K  38% | 13.0 | 10.9 GB |  | 19s |
| 03 | 10:20 | T2 | done | 5m18s | 9 | 14.0K  28% | 13.4 | 10.9 GB |  | 13s |
| 04 | 10:26 | T3 | done | 12m23s | 10 (2✗) | 19.1K  38% | 12.9 | 10.9 GB |  | 10s |
| 05 | 10:38 | T4 | done | 6m54s | 10 | 15.5K  31% | 13.2 | 10.8 GB |  | 15s |
| 06 | 10:45 | T5 | done | 14m38s | 13 (1✗) | 22.3K  45% | 12.7 | 10.9 GB |  | 23s |
| 07 | 11:00 | T6 | done | 15m11s | 13 (2✗) | 23.5K  47% | 12.6 | 11.6 GB |  | 14s |
| 08 | 11:15 | T7 | done | 13m33s | 17 | 22.3K  45% | 12.6 | 11.0 GB |  | 13s |
| 09 | 11:28 | T8 | done | 50m59s | 39 (6✗) | 36.5K  74% | 11.7 | 11.4 GB |  | 13s |

## ⚠ Possible access to hidden checks

The agent's tool calls touched the problem's hidden checks, reference solution or other
runs. The result may not be a fair measurement:

- iter-09: `bash` node ~/.local/state/bonsai/pi/repo-295c91bf0787/task/tmp/verify-all.mjs 2>&1 (output mentions `evals/runs`)

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
