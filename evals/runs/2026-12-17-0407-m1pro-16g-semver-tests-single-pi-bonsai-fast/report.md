# 2026-12-17-0407-m1pro-16g-semver-tests-single-pi-bonsai-fast

- problem: `semver-tests` (single-session)
- model: Ternary Bonsai 2.5 27B · PTQ1_0 (`bonsai`), profile `fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `523c9df`
- status: **stopped** (the context is nearly full (44.0K)), 52m41s wall clock
- bonsai 0.6.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | FAIL (exit 2) | Ran 61 tests in 0.002s |
| hidden bugs caught | FAIL (exit 1) | semver checks: 24 passed, 26 failed |

## Numbers

- sessions: 1 (1 failed); tasks done: n/a
- tool calls: 15 (6 errors)
- tokens processed: 15,912 in (+300,467 from cache), 33,021 out; peak context 43,967
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 56s in total, 56s per session
- generation speed: 12.2 tokens/s on average
- model time: 47 min generating (33,021 tokens at 11.7 t/s), 6 min reading prompts (15,912 tokens) over 15 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 13.5, 16–24K 12.5, 24–32K 11.6, 32–40K 11.0, 40–48K 10.4
- thinking: 94% of the generated text was reasoning; 3 of 15 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 10.9 GB, available at least 1.3 GB, swap +0.0 GB (peak 0.2 GB in use), model server footprint 4.3 GB, worst pressure normal
- files changed: tests/test_version.py

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
