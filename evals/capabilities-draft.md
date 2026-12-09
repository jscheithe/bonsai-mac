# DRAFT: What Bonsai 2.5 can and can't do with bonsai-mac

> Outline only, to be completed after runs of the new problems. Not linked
> from the docs yet. Once complete, a short version goes into README.md and
> the numbers into docs/measurements.md. Every claim needs a run or pass to
> point at; "one run" stays visible where it is one run.

## 1. How this was measured

- Ternary Bonsai 2.5 27B on a 16 GB M1 Pro, bonsai 0.5.x, Pi, `bonsai task`
  on `fast` unless noted; hidden checks the agent never sees.
- Which problems, and what each one stands for (table: problem, language,
  kind of work, size, hidden tests): the three parson problems,
  orderdesk-refactor (16g-hard) and the four of 16g-breadth (all of them in 16g-all).
- "Can" means: an unattended run passes the hidden checks. Partial scores
  count, and so does wall time.
- Limits: one Mac, mostly one run per setting; identical runs differ by
  ±2 h and a few hidden tests.

## 2. What it does well (evidence so far: parson, C)

- A precise spec of one or two functions in an existing C codebase:
  parson-array-find, parson-json-pointer 44/44 in 2.2-3.9 h.
- A larger spec when the loop splits it: parson-json-patch's work complete
  (124/124) in 5.4 h on `fast`, 11.3 h on `long`.
- Plans of 5-9 tasks that follow the goal's structure; tests that run in
  the task that writes them.
- TODO: the same for Python and for design work (orderdesk-refactor).

## 3. Where it struggles (evidence so far)

- Doesn't stop when the task's check passes: throwaway checking programs in
  32 of 119 sessions, the cause of every context-full session in December.
- Rarely checkpoints mid-task; can't see its own context (0.5.1 nudges).
- Tool habits from Linux and other setups: `/tmp`, GNU `sed`, C99 in C89 code.
- Speed: 6-9 tokens/s, about 90% of it reasoning; a medium job is hours.
- TODO: failures that only show outside C and outside parson.

## 4. Design across modules (orderdesk-refactor) — TODO after runs

- Does T0 plan by layer (errors → catalog → pricing → inventory → orders →
  storage → orderdesk.py) or by feature?
- Do later sessions use the interfaces earlier sessions wrote, or rewrite them?
- Which structure rules hold (one-way imports, files only in storage,
  injected clock, a facade without logic), and which break?
- Score: hidden tests passed of 71, per area (structure, catalog, pricing,
  inventory, orders, storage, orderdesk).
- Compared with the medium and hard parson problems: time, tokens, sessions,
  context-full sessions, plan size.

## 5. Other kinds of work — TODO after runs (16g-breadth)

For each: score, time, sessions, what went wrong, and task loop against one
session on the same profile (the suite's second half).

- SQL (sqlite-reports, 32 checks): twelve independent queries; which kinds
  fail (gap filling, window functions, ties), and does the second dataset
  catch values copied from the first?
- Frontend (signup-a11y, 35): markup, CSS and a JS module in one job; does it
  keep the page's ids, compute contrast, and write validation to the letter?
- Tests (semver-tests, 50): how many of 49 bugs its tests catch; happy paths
  or edge cases (ranges, prereleases, bump rules)?
- Analysis and writing (sales-report, 25): does it apply the export's known
  problems, and do the report's figures match answers.json when they are
  written in different sessions?

## 6. What a job costs on a 16 GB Mac

- Table: problem size → wall time, sessions, output tokens, memory (fast,
  long, lite).
- What else can run on the Mac meanwhile (lite vs fast; no moving wallpaper).

## 7. How to give it work

- Spec every behaviour you will check, as the eval prompts do.
- Size: when `bonsai code` is enough, when `bonsai task` pays off.
- Name the verify command; say which files may change.
- Kinds of work to keep for a larger model (to be filled from sections 4-5).

## 8. Against other models — TODO

- The cloud suites on the same problems: Qwen3.8 27B (what ternary
  compression costs), Bonsai 2 (what 2.5 improved), DeepSeek V4.1 Flash
  (what the setup gets from a much larger model).

## 9. Open questions

- Is a full design problem within reach unattended, or only its layers?
- Does a Python job go faster than a C job of the same size?
- Does the nudge (0.5.1) and the re-plan session end the context-full loops?
