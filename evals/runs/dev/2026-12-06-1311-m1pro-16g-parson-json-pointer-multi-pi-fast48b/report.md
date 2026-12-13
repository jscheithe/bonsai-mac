# 2026-12-06-1311-m1pro-16g-parson-json-pointer-multi-pi-fast48b

- problem: `parson-json-pointer` (multi-session), model `bonsai/bonsai-fast48b` (48K, f16 KV, variant high)
- harness: pi
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 37m13s wall clock
- bonsai 0.3.0, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | pass | Tests passed: 362 |
| hidden pointer tests | FAIL (exit 1) | FAIL: pointer tests do not link (missing or misdeclared API?) |

## Numbers

- sessions: 3 (0 failed); tasks done: 3/10
- tool calls: 42 (5 errors)
- tokens processed: 25,818 in (+315,583 from cache), 14,858 out; peak context 19,354
- compactions: 0
- sessions ended at full context: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 1m52s in total, 37s per session
- model time: 29 min generating (14,858 tokens at 8.5 t/s), 7 min reading prompts (25,818 tokens) over 34 requests
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.2
- memory: wired peak 13.1 GB, available at least 0.5 GB, swap +0.4 GB (peak 1.0 GB in use), model server footprint 4.1 GB, worst pressure warn
- files changed: parson.c, parson.h

## Sessions

| # | started | task | result | time | tools | peak ctx | t/s | wired | swap | start-up |
|---|---|---|---|---|---|---|---|---|---|---|
| 01 | 13:11 | T0 | done | 20m15s | 15 (1✗) | 19.4K  39% |  | 12.4 GB | +0.3 | 1m13s |
| 02 | 13:31 | T1 | done | 6m15s | 11 (1✗) | 10.9K  22% |  | 12.3 GB |  | 21s |
| 03 | 13:37 | T2 | interrupted | 10m37s | 16 (3✗) | 13.3K  27% |  | 13.1 GB | +0.4 | 16s |

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
