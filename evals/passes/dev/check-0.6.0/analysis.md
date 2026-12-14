# Check round before tagging 0.6.0: findings

Six single runs on the M1 Pro 16 GB, 13-14 December, bonsai 0.6.0, Pi 1.8.0
`fast` unless noted. They check the 0.6.0 changes before the tag, not a suite
pass: one run per line, so each line is one sample. From `run.json`,
`iterations.jsonl`, the session logs, `server.log` and the plans; the runs are
in `runs/dev/`.

| run | problem | result | hidden | time | sessions | ctx-full | before (0.5.x, same setup) |
|---|---|---|---:|---:|---:|---:|---|
| 2026-12-13-1809 | parson-json-pointer | complete | **44/44** | 1.8 h | 6 | 0 | 2.2-4.7 h, 7-9 sessions |
| 2026-12-13-1959 | signup-a11y | complete | **35/35** | 3.5 h | 10 | 0 | 3.3-3.5 h, 12-14 sessions |
| 2026-12-13-2327 | parson-json-patch | failed (stall stop, a bug) | aborts at the 1st | 6.0 h | 7 | 4 | 5.4-9.5 h, 2-4 ctx-full |
| 2026-12-14-0529 | ledger-import-vague | complete | 13/20 | 1.4 h | 7 | 0 | new problem |
| 2026-12-14-0655 | sqlite-reports, single, `--no-compact` | stopped at 43.5K | **32/32** | 0.8 h | 1 | – | 0/32 (read the data whole) |
| 2026-12-14-0745 | parson-array-find, Kilo `long` | complete | **15/15** | 1.0 h | 4 | 0 | 2.3-2.4 h, 9-10 sessions (0.2-0.3) |

## What 0.6.0 changed, and what the runs show

- **An implementation task adds a first test of its code.** Every plan did
  this (all five multi-session runs). Four runs wrote no throwaway program and
  filled no context; json-pointer and signup earlier wrote 0-3 each. json-patch
  wrote 5, as before (2, 7, 3).
- **Kilo no longer reloads the model.** `server.log` of the Kilo run has one
  `load_model`; the 2026-12-09 Kilo run on `fast` spent 22 minutes in swaps.
- **The reading rules.** The single sqlite session read the data file in
  ranges and passed every hidden test; the 0.5.1 single run read it whole and
  passed none.
- **The nudge.** Sent 4 times, all in json-patch; none of the 4 sessions
  checkpointed after it. That matches every run so far: of 23 nudged sessions
  in all runs, the 14 that ended marked their task done, and none of the 9 that
  filled their context checkpointed. The agent reads the context drop the nudge
  causes (35.1K to 25.5K in session 02) as room to go on. No harm came of it: the
  runner commits each session, and session 03 finished T1 in 11 minutes from
  session 02's code alone.
- **The re-plan session.** Used once (json-patch session 07, T3). It edited no
  file of the project, but it did not split or close T3 either: it copied
  `tests.c` into its temp folder, built it with ASan and found two real bugs
  (`json_patch_apply_op` takes the result by value, so replacing the root is
  lost; array insertion fails). The nudge in that session asked for a
  checkpoint, which the re-plan message doesn't. The only re-plan session
  before (16g-all) marked its task done, but only after 35 minutes of checks.

## Why json-patch stopped

The stop ("no progress in the plan, journal or files for two sessions") was a
bug. Eval runs use `--commit`, which commits each session's work before the
stall check, so `git status` is clean before and after every session and the
fingerprint saw only the plan files. Session 06 committed 215 changed lines and
counted as no progress; the re-plan session 07 then changed nothing, and the run
stopped. Fixed in 0.6.0: the fingerprint includes the commit. With the fix the
run would have gone on with T3 (one stall, not two).

Behind it, T3 was too big for one session: "implement json_value_patch: deep
copy, op validation, add and test ops; first patch tests". The 0.5.1 plans
split the same work into two or three tasks. Session 05 spent 36.7K of its
context reading code before writing any, 06 fixed its own ownership bugs and
left a syntax error in a test string, 07 debugged. One plan; whether the
first-test rule makes T0 merge tasks needs more runs.

## ledger-import-vague

A new problem with a vague request, first run. The plan made the two sample
files import (4/4 visible, 5/6 inferred formats) and nothing beyond: no euro
sign, a bad row or a missing file gives a traceback, a bad row leaves the rows
before it, the same file imported twice adds its rows twice, and README still
describes the old format. 13/20, between "just the samples" (11) and the
reference (20).

## Other

- The Mac slept for about an hour during the Kilo run (Kilo's timestamps
  jump 29 minutes before T0's first step and 15 minutes between two later
  ones). Run and session times use a
  clock that stops during sleep, so they leave it out (1.0 h of 2.0 h wall
  clock); the run went on normally afterwards.
- Memory: no watchdog pause; Kilo `long` peaked at 12.7 GB wired with 0.6 GB
  available.

## For after 0.6.0

Neither the nudge's checkpoint request nor the re-plan session works, but both
behave as in 0.5.1 and the runner covers for them (commits, resume). Changing
them is an experiment for the clean passes' baseline, not a reason to hold the
tag.
