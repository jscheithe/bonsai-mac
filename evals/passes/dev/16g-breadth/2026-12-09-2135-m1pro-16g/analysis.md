# 16g-breadth, pass `2026-12-09-2135-m1pro-16g`: findings

From the runs' `run.json`, plans and raw logs; tables in `report.md`. M1 Pro
16 GB, bonsai 0.5.1, Pi 1.8.0, `fast` throughout. The four new problems' first
runs on macOS. One run per line.

| problem | mode | status | hidden | wall | sessions | peak ctx |
|---|---|---|---|---:|---:|---:|
| sqlite-reports | task | complete | **32/32** | 2.8 h | 15 | 29.6K |
| signup-a11y | task | complete | **35/35** | 3.3 h | 12 | 34.1K |
| semver-tests | task | complete | 48/50 | 3.1 h | 9 | 31.4K |
| sales-report | task | complete | **25/25** | 1.7 h | 7 | 23.5K |
| sqlite-reports | single | ended at a full context | 0/32 | 0.4 h | 1 | 47.5K |
| signup-a11y | single | complete | **35/35** | 1.2 h | 1 | 42.7K |
| semver-tests | single | stopped by hand at 39 min | | 0.7 h | 1 | 24.8K |

sales-report's single session didn't run.

**The problems work on macOS.** Every check ran in the sandbox (python3 3.9,
the system sqlite3, Node 22), and each problem scored full at least once. No
task run filled its window; semver's misses are two injected bugs its tests
didn't catch. Easy to medium, as described: they test breadth, not endurance.

**One session against the loop.** signup-a11y: 1.2 h in one session, 3.3 h in
the loop (T0 alone 24 min), same score. sqlite-reports' single session read the
60 KB `seed.sql` whole (Pi's `read` returns up to 50 KB) and was at 38.7K before
writing anything; the task runs' T0 read `head -60`, following the worker
prompt's reading rules, which single sessions didn't get (0.5.1 adds them).

**Defaults.** Wired 12.3-12.8 GB, 8.4 t/s, no swap growth, no nudge (no session
reached 80% of its limit), no memory pause. One refused `/tmp` write in 43
sessions.

**"Possible access to hidden checks" were false positives** (7, 38 and 12 in the
single runs): Pi single runs' logs were never scrubbed, so the agent's absolute
paths into its own working copy, `evals/runs/<run>/repo`, matched the runs
folder. Fixed in 0.5.1, and these runs' logs and reports rewritten.
