# 2026-12-17-0606-m1pro-16g-semver-tests-single-pi-qwen4-fast

- problem: `semver-tests` (single-session)
- model: Qwen4 35B-A3B · UD-IQ2_XXS (`qwen4`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `523c9df`
- status: **stopped** (the context is nearly full (43.7K)), 35m45s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Ran 98 tests in 0.004s |
| hidden bugs caught | pass | semver checks: 50 passed, 0 failed |

## Numbers

- sessions: 1 (1 failed); tasks done: n/a
- tool calls: 30 (2 errors)
- tokens processed: 12,989 in (+649,075 from cache), 32,907 out; peak context 43,747
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 39s in total, 39s per session
- generation speed: 16.0 tokens/s on average
- model time: 32 min generating (32,907 tokens at 16.9 t/s), 3 min reading prompts (12,989 tokens) over 27 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 18.4, 16–24K 17.1, 24–32K 15.7, 32–40K 15.7, 40–48K 17.5
- thinking: 98% of the generated text was reasoning; 2 of 27 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.0 GB, available at least 0.7 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 1.9 GB, worst pressure warn
- files changed: tests/test_picking.py, tests/test_range.py, tests/test_version.py

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
