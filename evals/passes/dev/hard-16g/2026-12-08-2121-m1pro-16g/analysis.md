# hard-16g, pass `2026-12-08-2121-m1pro-16g`: findings

Written on 9 December 2026 from the runs and logs of this pass (tables:
`report.md` next to this file), and, for the questions that span them, from
all Pi task runs since 6 December (harness-16g's Pi lines, next-16g, local-16g
and this pass: 119 task sessions). M1 Pro, 16 GB, bonsai 0.5.0, Pi 1.8.0.
The problem: parson-json-patch, JSON Pointer plus the six JSON Patch
operations, 124 hidden tests. First local runs.

## The runs

| line | profile | status | hidden | wall | tasks done (sessions) | out tokens | t/s | ctx-full | peak ctx | wired peak |
|---|---|---|---|---:|---|---:|---:|---:|---:|---:|
| 1 | `fast` (f16 48K) | stopped (0.5.0 said failed) | **124/124** | 5.4 h | 5/9 (9) | 132K | 7.8 | 4 | 44.5K | 15.1 (12.9 after T0) |
| 2 | `long` (q4_0 96K) | complete | 123/124 | 11.3 h | 9/9 (9) | 187K | 5.1 | 0 | 64.7K | 12.8 |
| 3 | `fast64` (f16 64K) | crashed the Mac | – | – | – | – | – | – | – | – |

## Line 1: "failed", but the work was done

The loop stops a run when one task fills the context three sessions in a row
(`CONTEXT_FULL_STOP`), and T5 ("implement json_value_patch: deep copy, op
validation, move/copy/test") did. By then T5's code was complete and correct:
124/124 hidden tests and 447 of parson's own. The three test tasks (T6-T8) never
ran, so `tests.c` has no patch tests, and the agent's three throwaway programs
(`smoke_patch.c` and its binaries) were committed outside the allowed files.

What the three T5 sessions did:

| session | task's `make` passed | then | last checkpoint |
|---|---|---|---|
| #07 | at 34K | a "sanity" program: `/tmp` refused, rewritten in `.bonsai/`, then compile errors (wrong API names) until the window was full | 10K (the opening one) |
| #08 | at 18K (code on disk) | a smoke program found a real heap overflow in a helper and fixed it | none |
| #09 | at 18K | an edge-case program found a real gap (move/copy to `""`), fixed it, then debugged its own test program | none |

So the window was not filled by T5's scope: each session had a passing verify
command early and spent the rest checking behaviour with programs it wrote
and threw away. Two of those found real bugs, which the planned test tasks would
have had to find instead. T1 went the same way (#02: `make` passed at 37.5K, then
five programs testing C's `const` rules and a pointer sanity check; #03 marked
it done in 14 minutes).

The run status said "failed" while the result passes everything: the run
table couldn't tell a stopped loop from a broken result. Since 0.5.1 such a run
is `stopped`, with the reason, and this one is relabelled.

## Line 2: `long` finishes, at twice the time

9/9 tasks, 123/124 (a leak on a failure path), 11.3 h. It generated 187K
tokens at 5.1 tok/s on average: 7.1 below 16K, 4.6 at 40-48K, 4.0 at 48-64K,
3.6 at 64-96K, against `fast`'s 8.5 → 7.2. Four implementation tasks took
72-136 minutes each with peaks of 43-65K; in all of them the agent wrote
throwaway programs (15-18 compiles in T2 and T5). From the first throwaway
program to the end of the session `long` produced 47% of its output; `fast` 46%.
The larger window let those loops run longer instead of ending them.

Had line 1 marked T5 done when `make` passed and run its three test tasks
(its T2 and T3 took 14-16 minutes each), it would most likely have finished in
well under `long`'s 11.3 h, with the two bugs T5's later sessions found turned
into fix tasks. One run each; the gap matches the decode speed difference
(×1.5) times the extra tokens (×1.4).

## Does q4_0 think worse in a deep context?

Not that the logs show. Per step, by context band (hard-16g lines 1 and 2, and
all Pi task runs since 6 December):

| context | f16 out/step median (mean) | q4_0 out/step median (mean) | f16 budget cut | q4_0 budget cut |
|---|---|---|---:|---:|
| 8-16K | 206 (416) | 214 (405) | 6% | 5% |
| 16-24K | 393 (774) | 320 (738) | 13% | 13% |
| 24-32K | 396 (812) | 296 (671) | 10% | 6% |
| 32-40K | 356 (716) | 355 (709) | 5% | 3% |
| 40-48K | 393 (739) | 505 (935) | 5% | 12% |
| 48-64K | – | 348 (633) | – | 3% |

The 40-48K row leans toward q4_0 thinking longer, the 48-64K row the other
way; the bands below 40K agree. In line 2 alone, the 48-64K band had the
shortest steps of the run (median 290 tokens, 1% cut off). What deep q4_0
sessions cost is decode speed: 4.0 tok/s at 48-64K against 7.2 for f16 at
40-48K. Depth still goes with hard tasks, so this can't rule out a small effect.

## Line 3: the crash, and the 15.1 GB in line 1

`fast64` crashed the Mac on 9 December (the terminal stuttered first; a
fullscreen terminal ran much faster). Nothing of the run was pushed: its logs
were in the working copy, `repo/.bonsai/logs/`, which `finalize` never ran for.
If that folder still exists on the Mac, its `memory-01.jsonl` holds a reading a
minute up to the crash.

Line 1's 15.1 GB is the same story and has data. It occurred only in T0
(every later session: 12.5-12.9 GB). At T0's start, `VTDecoderXPCService`
held 3.9 GB and `WallpaperAerialsExtension` 1.0 GB, and 8.3 GB sat compressed:
macOS's moving "Aerial" wallpaper (or its screen saver) decoding video on the
GPU. The model's 12.3 GB on top reached 15.1 GB wired, 0.15 GB available and
3.1 GB of new swap. The only other run above 14 GB, `2026-12-06-1802` (14.35 GB,
stopped by hand after 90 s), started with the same two processes at 3.7 and
0.85 GB. A fullscreen app covers the desktop, so the wallpaper stops
decoding, which fits the user's observation. `fast64` needs ~13.5 GB without
it, so a few GB of video buffers are enough to cross the cliff. This is the
likeliest cause of the crash; without its logs it is not proven.

So: a still wallpaper, no Aerial screen saver, for any long run on 16 GB
(0.5.1 warns before a run and has a memory watchdog).

## Across all Pi task runs: why sessions fill their context

Ten sessions on 48K profiles ended at a full context (4 here, 3 in next-16g's
low-effort run, 2 in its 1K-budget run, 1 in harness-16g's `fast48b`).

- **Six were implementation tasks whose verify command had already passed**
  (here #02, #07, #08, #09; next-16g 1K budget #02, #04). Each then wrote
  throwaway programs to check behaviour. In two of the six that found a real bug.
- **Four were test tasks whose new tests failed** (next-16g low effort #07-#09,
  harness-16g `fast48b` #09). They debugged with throwaway programs; three times
  the bug was in the test (an allocation counter reset at the wrong place), once
  in set (a real leak, named in the last step of the third session).
- All ten wrote throwaway programs. Six tasks filled the context at least
  once. After the first time, four of them were finished by the next session in
  13-43 minutes; the other two (here T5, next-16g's T6) filled it twice more and
  ended their runs.

So "tasks too big" explains few of them; "work beyond the task" (checks after
verify passed) and "debugging inside a test task" explain all ten. A session
that only splits the task after the *first* full context would have cost a
session in the four cases that finished anyway; after the *second*, both
observed cases went on to fill the context a third time.

Task sizes, for the record (all Pi task runs since 6 December, tokens to finish
a task over all its sessions): implementation tasks median 10K tokens and 28
minutes (38 tasks; max 72K), test tasks median 6K and 17 minutes (37 tasks; max
30K). Testing is cheaper than implementing, except where a test finds a bug.

## Throwaway programs and `/tmp`

- 32 of 119 task sessions wrote throwaway programs (a `.c` file outside the
  allowed ones, or a compile outside `make`); nearly all were implementation
  sessions. From the first such program to the end of the session they generated
  369K of 1.15M output tokens (32%; an upper bound on their cost, since the
  final edit and checkpoint are in it). In 9 of the 32 the code changed
  afterwards (some real bugs, see above); in 23 nothing changed, and most of
  those debugged the program itself ("my test had a bug", C89 declaration
  errors, wrong parson names).
- 41 writes to `/tmp` were refused in 33 of 121 Pi sessions. Each refused step
  had already generated the whole file (up to 5.3K tokens), which was then
  generated again in the project: 61K tokens (5% of all output) went into
  refused steps. The sandbox gives the agent a private, writable `$TMPDIR`, but
  the prompt doesn't say so, and the `write` tool doesn't expand variables.
- Other recurring tool errors in these sessions: 33 C89 "mixing declarations
  and code" (nearly all in throwaway programs), 13 BSD `sed` syntax errors
  (`sed -i` without `''` on macOS), 11 wrong parson function names, 9 `edit`
  mismatches.

## Checkpoints

Of 99 task sessions (not T0), 31 never checkpointed before `done`, 65 only once
(the opening "mark in progress", at a median of 10K context), and 3 more than
once. Of the 31 sessions longer than 30 minutes, 29 had at most the opening
checkpoint. In the ten context-full sessions the last checkpoint was 13-35K
tokens before the end, or there was none. The prompt asks for a checkpoint
"after each coherent unit (a function, a test group, a build or test run)",
and a task is one such unit, so the agent checkpoints at the start and the end.
It can't see how full its context is: Pi doesn't show it, and nothing in the
loop tells it. The runner knows the context after every step.

## Reasoning budget: too early, or too late?

8-16% of steps hit the 2K budget and they hold 27-45% of the output tokens. In
the step that follows a cut-off, the agent edited or wrote a file 45% of the
time and read or ran something 55% of the time: the long thinking was a draft
of code about half the time, the other half it did not converge on an action.
The 1K budget (next-16g) cut more steps and saved nothing per step. Nothing
here argues for moving it either way; 2K stays.

## Decisions this pass supports

- `fast` stays the task default with Pi. Medium problem: 2.2 and 3.9 h, 44/44
  (and 4.0-4.7 h with the budget and effort variants); hard: all 124 hidden
  tests in 5.4 h, but the loop stopped. Its wired memory, 12.5-13.1 GB without
  a video wallpaper, holds on an idle Mac.
- `long` stays the profile for jobs whose tasks outgrow 48K and for Kilo; it
  costs about twice the time on this problem.
- `fast64` stays experimental and should not run on a 16 GB Mac.
- The changes this pass argued for are in 0.5.1 (CHANGELOG): the scratch
  folder and macOS `sed` in the worker prompt, the context nudge, a re-plan
  session instead of the stop, `stopped` runs with a reason, the memory
  watchdog, and the eval fixes.
