# 16g-all, pass `2026-12-10-2241-m1pro-16g`: findings

Written on 13 December 2026 from `run.json`, `plan/state.json` and the raw logs
(`iter-*.jsonl`, `iterations.jsonl`, `memory-*.jsonl`, `server.log`) of this
pass; tables in `report.md` next to this file. M1 Pro 16 GB, bonsai 0.5.1, Pi
1.8.0, profile `fast` throughout. The first real use of the context nudge, the
re-plan session and the memory guard. One run per line: nothing here ranks
settings.

## The runs

| problem | status | hidden | wall | sessions | ctx-full | nudged | out tokens | wired peak |
|---|---|---|---:|---:|---:|---:|---:|---:|
| parson-array-find | complete | **15/15** | 0.9 h | 4 | 0 | 0 | 21K | 12.7 |
| parson-json-pointer | complete | **44/44** | 3.6 h | 9 | 0 | 3 | 78K | 12.9 |
| parson-json-patch (1st) | interrupted by hand at T9 of 12 | 118/124 | 9.5 h | 13 | 3 | 8 (1 re-plan) | 198K | 12.9 |
| parson-json-patch (2nd) | complete | 123/124 | 7.2 h | 10 | 2 | 5 | 155K | 12.9 |
| orderdesk-refactor | complete | 69/71 | 3.8 h | 11 | 0 | 1 | 85K | 12.8 |
| sqlite-reports | complete | 30/32 | 2.1 h | 15 | 0 | 0 | 42K | 12.7 |
| signup-a11y | complete | 33/35 | 3.5 h | 14 | 0 | 2 | 73K | 13.2 |
| semver-tests | interrupted at start | | | | | | | |
| sales-report | not run | | | | | | | |

The first json-patch run was stopped by hand with copy and test still to do
(its 6 failures are those two operations); the second, from the same entry, is
the one the report counts. Its one failure is the memory check (a leak).

Against the December runs on 0.5.0: json-pointer 3.6 h (then 3.9 and 2.2 h),
array-find 0.9 h (0.7), json-patch 7.2 h with 123/124 (5.4 h, 124/124, stopped
with 5 of 9 tasks done). Within the spread of identical runs, except that each
json-patch run lost 35-55 minutes to the nudge itself (below).

## The nudge was delivered, and mostly not followed

19 sessions got the nudge, all mid-session, between 34.4K and 42.2K (80% of the
43.0K limit is 34.4K; one step jumped past it). What came after:

- 14 ended with the task done. 3 of them (orderdesk T9, signup T7 and T13) were
  at their end anyway: verify, checkpoint, done. In the other 11 the agent first
  finished the throwaway check it was debugging, then ran verify and marked done.
- 5 ended at a full context (json-patch: 0309 #08, #10, #11; 1919 #04, #06), all
  still debugging a throwaway C program. None of the 5 checkpointed after the
  nudge. In 1919 #06 `make` passed after the nudge and the agent wrote: "Let me run
  a quick smoke test in the scratch dir to verify runtime behavior before marking
  done"; the window filled during it.
- No nudged task that was marked done got a fix task later, but that is because
  the agents kept checking until their own checks passed, not because "mark it
  done" was safe: in at least 4 sessions the checking after the nudge found a real
  bug that `make` (the verify command) could not see (json-pointer T4: undefined
  behaviour on the last token; json-patch T8: `NULL + 1` and a use-after-free;
  1919 T3: a bad free and an off-by-one parent path; 1919 T4: one failing case
  fixed in parson.c).

**Wording.** Jakob changed "Finish the current step, then" to "As soon as possible,"
before the second json-patch run. 11 nudges had the old wording (json-pointer,
first json-patch), 8 the new (second json-patch, orderdesk, signup). The
behaviour didn't change: with both, a session in the middle of a check finished
it first; with both, sessions at their end were done at once.

## What the nudge really does: the server re-reads the session

Every nudge was followed by one request in which llama-server processed 18-30K
tokens again (`server.log`: "f_keep = 0.116", then `prompt eval ... / 22735
tokens`), 6-7.5 minutes each, 19 times: about 2.3 hours across the pass. And the
context shrank by 0.7-13.7K tokens (7.6K on average): the "context shrank by
magic" on 11 December at 22:26 was 1919 #06 going from 36.0K to 24.3K right after
its nudge.

The cause: llama-server runs with `--no-reasoning-preserve`, so the chat template
keeps the reasoning of assistant turns only after the last user message. A task
session has one user message, so all reasoning stays, and the cache grows step
by step. The nudge is a Pi steering message, which arrives as a user message:
from then on, every earlier turn is rendered without its reasoning, the prompt
differs from the cached one right after the system prompt (the first 3.7K
tokens), and the model's recurrent state can't step back that far, so the whole
session is processed again. Any `bonsai steer`, and every new user message in
`bonsai code` with Pi, does the same (not measured here, but the same template
path).

The dropped reasoning is also why sessions went on so long after the nudge: 10
of the 19 grew by more after it than they had room for with their reasoning
kept (the nudge's context plus the growth after it passes 43K). 5 of
those 10 finished their task inside the freed room (0309 #05 and #06, 1919 #07,
#08 and #09); the other 5 filled it with more checking. So the nudge's effect is
mostly an unplanned trim of old reasoning, bought with 6-7 minutes of prefill.

The watch display adds to the confusion: the status line shows the context
against the 48K window (34.4K is 72%), not against the 43.0K at which the session
ends, and right after the nudge it shows the shrunken context, 55-65%. That is why
the nudge "comes early": it comes at 80% of 43K, as designed.

## Context-full sessions: throwaway checks of untested code

All 5 were json-patch implementation tasks whose verify command was `make`: it
builds and runs parson's existing tests, so it passes without exercising the
new function. Each session wrote a throwaway C program to see whether the new
code worked, then debugged that program (quoting JSON in C strings, wrong
accessor names, its own wrong expectations) until the window was full.

Counted over the pass, steps that wrote or ran a throwaway program produced 23%
(json-pointer), 45% and 18% (json-patch), 28% (signup) of all output tokens (a
lower bound: the reasoning about their results in later steps isn't counted). In
orderdesk, the one plan whose implementation tasks included their tests ("shop/
catalog.py: Product + Catalog with tests", verify `python3 -m unittest
tests.test_catalog`), there were none, no context-full session and one nudge
(at the final task). sqlite-reports, whose verify ran the report itself: 3%.

The checking finds real bugs, so it isn't waste in itself; the waste is that it
is thrown away and then written again as tests by later tasks ("T6 tests for
json_value_patch: ...").

## The re-plan session ran once and ignored its instruction

First json-patch run, T8 (move) filled its context in #10 and #11, so #12 was a
re-plan session: "Do not edit source files ... run T8's verify command. If it
passes, add what is left ... mark T8 done ... Then stop." `make` passed at 18.3K;
the agent then wrote a smoke test in the scratch folder ("to verify the move
semantics before closing T8"), fixed its expectations for 35 minutes and marked T8
done at 34.5K, nudged on the way. It didn't edit a source file, so the letter of
the prompt held, but not its point. One sample.

## Memory guard and defaults

No memory pause and no wallpaper warning: wired 12.3-13.2 GB, at least 0.5 GB
available, worst pressure "warn", no swap growth, video buffers at most 0.44 GB.
`fast` holds as the task default: 8.0-8.4 t/s on average, 7.1 t/s past 40K.

## The new problems, second sample

sqlite-reports 30/32 (report 07 named its columns `id, full_name` instead of
`member_id, member_name`), signup-a11y 33/35 (the agent "corrected" the plan's
right verify command to a wrong message for an empty email), orderdesk 69/71.
The first two are the agent's misreadings of a clear prompt. orderdesk's are a
gap in the prompt: the hidden tests subclass `PricingRule` with only `discount()`
and call `Custom()`, while the prompt names the abstract method but not that the
base class takes no constructor arguments; the agent gave it a required `sku`.

## Scratch folder

1 refused `/tmp` write in 76 sessions (json-pointer #05, which then used the
scratch folder). Nothing throwaway was committed.
