# 16g-all, pass `2026-12-10-2241-m1pro-16g`: findings

From the runs' `run.json`, plans and raw logs; tables in `report.md`. M1 Pro
16 GB, bonsai 0.5.1, Pi 1.8.0, `fast` throughout. The first use of the nudge, the
re-plan session and the memory guard. One run per line.

| problem | status | hidden | wall | sessions | ctx-full | nudged |
|---|---|---|---:|---:|---:|---:|
| parson-array-find | complete | **15/15** | 0.9 h | 4 | 0 | 0 |
| parson-json-pointer | complete | **44/44** | 3.6 h | 9 | 0 | 3 |
| parson-json-patch (1st) | stopped by hand, copy and test not done | 118/124 | 9.5 h | 13 | 3 | 8 |
| parson-json-patch (2nd) | complete | 123/124 (a leak) | 7.2 h | 10 | 2 | 5 |
| orderdesk-refactor | complete | 69/71 | 3.8 h | 11 | 0 | 1 |
| sqlite-reports | complete | 30/32 | 2.1 h | 15 | 0 | 0 |
| signup-a11y | complete | 33/35 | 3.5 h | 14 | 0 | 2 |

semver-tests was interrupted at its start and sales-report didn't run. Times
are within the spread of the 0.5.0 runs, apart from the nudge's own cost (below).

## The nudge

All 19 nudges came mid-session at 34.4-42.2K (80% of the 43.0K limit, or the
first step past it). After them, 14 sessions ended done: 3 were finishing anyway,
11 first completed the throwaway check they were debugging. The other 5 (all
json-patch) filled the window still checking, without a checkpoint; in one,
`make` passed after the nudge and the agent began a new smoke test "before
marking done". The two wordings ("Finish the current step" in 11, "As soon as
possible" in 8) behaved the same.

No done task needed a fix task later, but only because the agents ignored "mark
it done": in at least 4 sessions the checking after the nudge found a real bug
that `make` couldn't see (json-pointer T4; json-patch T8 in the 1st run, T3 and T4 in the 2nd).

**Every nudge made the server read the whole session again**: 18-30K tokens,
6-7.5 minutes each, 2.3 h in the pass (`server.log`: `f_keep = 0.116`). The
server runs with `--no-reasoning-preserve`, and the nudge is a user message, so
every earlier turn loses its reasoning and the prompt no longer matches the cache
after the system prompt. The context shrank by 7.6K on average (0.7-13.7K): the
"magic" shrink on 11 December at 22:26 was session #06 of the 2nd json-patch run, 36.0K to 24.3K. That room
let 5 sessions finish their task; the message itself changed little.

The nudge looked early because the status line measured against the 48K
window (34.4K = 72%) and then showed the shrunken context.

## Context-full sessions

All 5 were json-patch implementation tasks with verify `make`, which builds and
runs parson's existing tests but not the new function. Each wrote throwaway C
programs to try the code and debugged them until the window was full. Steps
that wrote or ran such programs produced at least 23% (json-pointer), 45% and
18% (json-patch) and 28% (signup) of the output. orderdesk's plan paired each
module with its tests (verify `python3 -m unittest tests.test_<module>`): no
throwaway programs, no context-full session.

## Re-plan session

Once (1st json-patch, T8): `make` passed at 18K, then 35 minutes of smoke testing
before marking T8 done. It edited no source file, as told, but didn't stop.

## Memory, defaults, problems

No memory pause or wallpaper warning: wired 12.3-13.2 GB, 0.5 GB available at
least, no swap growth. `fast` holds: 8.0-8.4 t/s, 7.1 past 40K. One refused
`/tmp` write in 76 sessions.

Second samples of the new problems: sqlite 30/32 (report 07's column names) and
signup 33/35 (the agent "corrected" a right verify command) are misreadings of a
clear prompt. orderdesk's 2 failures are a prompt gap: the hidden tests
instantiate a `PricingRule` subclass without arguments, which the prompt didn't
say; fixed in 0.5.1.
