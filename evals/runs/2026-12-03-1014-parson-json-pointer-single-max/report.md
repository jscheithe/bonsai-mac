# 2026-12-03-1014-parson-json-pointer-single-max

- problem: `parson-json-pointer` (single-session), model `bonsai/bonsai-max` (128K, q4_0 KV, variant high)
- source: https://github.com/kgabis/parson.git @ `ec53fb6`
- status: **interrupted**, 1h21m wall clock
- bonsai 0.2.0, kilo 7.8.32, Apple M1 Pro · 16 GB

## Checks

| check | result | summary |
|---|---|---|
| make test | FAIL (exit 2) | make: *** [test] Error 1 |
| hidden pointer tests | FAIL (exit 1) | FAIL: parson.c does not compile as strict C89 |

## Numbers

- sessions: 1 (1 failed); tasks done: n/a
- tool calls: 23 (0 errors)
- tokens processed: 47,669 in (+591,840 from cache), 14,951 out; peak context 60,356
- compactions: 0
- session start-up (until the first answer, mostly prefill of Kilo's prompt): 4m56s in total, 4m56s per session
- generation speed: 4.8 tokens/s on average
- memory: wired peak 13.4 GB, available at least 0.5 GB, swap +6.3 GB, worst pressure warn
- files changed: parson.c, parson.h

Artifacts: `changes.patch`, `commits.txt`, `logs/`, `plan/`, `checks/`.
Interpretation: `bonsai eval analyze` writes `analysis.md`.
