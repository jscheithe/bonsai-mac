# What Bonsai 2.5 can and can't do with bonsai-mac

Ternary Bonsai 2.5 27B on one 16 GB M1 Pro, bonsai 0.5.x with Pi, `bonsai task`
on `fast` (48K, f16 cache) unless noted. "Can" means an unattended run passes
checks the agent never saw. Most lines are one or two runs, and identical runs
have differed by 2 hours and a few hidden tests, so read the numbers as
examples, not rates. Sources: the pass analyses in `evals/passes/dev/` and
[`runs/dev/README.md`](runs/dev/README.md).

## The problems

| problem | kind of work | hidden checks | task runs: score, time |
|---|---|---:|---|
| parson-array-find | C, one function in a library | 15 | 15/15 in 0.7-0.9 h |
| parson-json-pointer | C, two functions to a spec (RFC 6901) | 44 | 44/44 in 2.2-3.9 h (3 runs) |
| parson-json-patch | C, a pointer and six patch operations | 124 | 124/124 in 5.4 h, 123/124 in 7.2 h |
| orderdesk-refactor | Python, a module redesigned as a six-module package | 71 | 69/71 in 3.8 h |
| sqlite-reports | SQL, twelve reports and a migration | 32 | 32/32 in 2.8 h, 30/32 in 2.1 h |
| signup-a11y | HTML, CSS and a JS module, accessibility | 35 | 35/35 in 3.3 h, 33/35 in 3.5 h |
| semver-tests | writing the tests of an untested module | 50 | 48/50 in 3.1 h |
| sales-report | data analysis written up as a report | 25 | 25/25 in 1.7 h |

## What it does well

- **A precise spec in an existing codebase**, in C, Python, SQL or JavaScript:
  every problem reached a full or near-full score at least once, and every
  miss but one was the agent misreading a clear prompt (a column named `id`
  instead of `member_id`, a validation message "corrected" to the wrong one).
- **Design across modules.** orderdesk-refactor's plan followed the layers
  (errors, catalog, pricing, inventory, orders, storage, then the old API as a
  thin layer), each session used the interfaces earlier ones wrote without
  rewriting them, and every structure check held: one-way imports, files only
  in storage, the injected clock. The two failures came from a gap in the prompt
  (fixed since).
- **Tests that catch bugs.** semver-tests' suite caught 47 of 49 injected bugs.
- **Long jobs, unattended.** The loop carried json-patch through 10-13 sessions
  without losing work, resuming from checkpoints after a full context.
- **Data work without copying.** sqlite-reports' queries passed on a second
  dataset the agent never saw; sales-report's report.md and answers.json,
  written in separate sessions, agreed on every figure.

## Where it struggles

- **It doesn't stop when told.** When a session nears its limit, or a re-plan
  session should only decide, the agent first finishes the check it is in. Of
  23 nudged sessions so far, 14 then marked their task done and 9 filled their
  window, none of them with the checkpoint the nudge asks for; the 2 re-plan
  sessions kept checking instead of only deciding.
- **Throwaway checks of untested code.** Given an implementation task whose
  check doesn't run the new code, it writes small programs to try it, then
  debugs those (C string quoting, wrong API names): 18-45% of all output in the
  parson runs of 16g-all, and the cause of all 5 context-full sessions there (and
  6 of 10 in December; the other 4 debugged inside test tasks). The checks do find
  real bugs, so 0.6.0 plans a first test into each implementation task instead.
- **Reading whole files** when nothing tells it not to: one single session read a
  60 KB data file and had no room left (0.6.0 adds a rule).
- **Habits from other systems:** `/tmp`, GNU `sed -i`, C99 in C89 code; the
  prompt names each.
- **Speed.** 6-9 tokens/s, 80-90% of it reasoning: a medium job takes hours.

## What a job costs on a 16 GB Mac

- `fast`: 12.3-13.2 GB wired at peak, 8.4 t/s on average, 7.1 past 40K; leave
  the Mac otherwise idle and the desktop still. `lite` (10.6 GB) took 3.3 h on
  json-pointer and leaves room for a browser. `long` (96K) took 11.3 h on
  json-patch.
- One session or the loop: for a job that fits the window, one session is about
  three times faster (signup-a11y: 1.2 h against 3.3-3.5 h, same score); the
  loop pays off once a job doesn't fit, as with json-patch.

## How to give it work

- Spec every behaviour you will check, the way the eval prompts do, and name the
  files that may change.
- Name the test command; the plan's verify commands build on it.
- Small and medium jobs: `bonsai code`. Jobs larger than one window, or that you
  leave overnight: `bonsai task`.

## Open

- Against other models: the cloud suites (Qwen3.8 27B, Bonsai 2, DeepSeek V4.1
  Flash) haven't run yet.
- Whether 0.6.0's planning change (a first test in each implementation task) ends
  the throwaway checking, and what it costs in task size. In the 0.6.0 check
  round (one run each, `passes/dev/check-0.6.0/`), json-pointer, signup-a11y,
  array-find and ledger wrote no throwaway program and filled no context;
  json-patch still did, in a task that merged what earlier plans split in two
  or three.
- Vague requests: every problem but one is a precise spec. Its one run so far
  (ledger-import-vague) made the two sample files import and stopped there: no
  handling of bad rows, missing files or a second import, README not updated
  (13 of 20 checks; the samples alone give 11).
