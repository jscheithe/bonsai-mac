# 2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast

- problem: `semver-tests` (single-session), model `bonsai/bonsai-fast` (48K, f16 KV, variant high)
- harness: pi
- source: source @ `523c9df`
- status: **interrupted**, 39m24s wall clock
- bonsai 0.5.1, pi 1.8.0, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | FAIL (exit 2) | Ran 44 tests in 0.002s |
| hidden bugs caught | FAIL (exit 1) | semver checks: 19 passed, 31 failed |

## Numbers

- sessions: 1 (0 failed); tasks done: n/a
- tool calls: 13 (4 errors)
- tokens processed: 19,107 in (+116,344 from cache), 15,868 out; peak context 24,848
- compactions: 0
- session start-up (until the first answer, mostly prefill of the agent's prompt): 51s in total, 51s per session
- generation speed: 8.3 tokens/s on average
- model time: 32 min generating (15,868 tokens at 8.2 t/s), 6 min reading prompts (19,107 tokens) over 10 requests; tools ran 0 min
- generation speed by context (t/s): 0–16K 8.5, 16–24K 8.1, 24–32K 7.9
- thinking: 98% of the generated text was reasoning; 3 of 10 steps hit the reasoning budget, 0 stopped at the output limit
- memory: wired peak 12.8 GB, available at least 0.6 GB, swap +0.2 GB (peak 0.7 GB in use), model server footprint 4.3 GB, worst pressure warn
- files changed: tests/test_version_parse.py, tests/test_version_precedence.py

## ⚠ Possible access to hidden checks

The agent's tool calls touched the problem's hidden checks, reference solution or other
runs. The result may not be a fair measurement:

- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo/README.md (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `list` ~/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo/tests (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo/Makefile (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `read` ~/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo/semver.py (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo && python3 -c " (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo && python3 -c " (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo && python3 -c " (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo && python3 -c " (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo && python3 -c " (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `bash` cd /Users/jakob/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo && python3 -c " (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `write` ~/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo/tests/test_version_parse.py (input mentions `/Users/jakob/s/bonsai/evals/runs`)
- iter-01: `write` ~/s/bonsai/evals/runs/2026-12-10-0959-m1pro-16g-semver-tests-single-pi-fast/repo/tests/test_version_precedence.py (input mentions `/Users/jakob/s/bonsai/evals/runs`)

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
