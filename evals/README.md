# Evaluations

Repeatable agent runs, kept so they can be compared and interpreted later, by
hand or by a stronger model. Each run takes one *problem* (a repository at a
pinned commit, a prompt and hidden checks), lets the agent (Pi or Kilo) solve it
unattended inside its sandbox, checks the result in a second sandbox and writes a report.

```
evals/
  problems/<name>/       what the agent is asked to solve
    problem.json         repo + commit, checks, allowed files, limits
    PROMPT.md            the prompt (the goal, for multi-session runs)
    check/               hidden tests the agent never sees, and reference.patch
  suites/<name>.txt      a queue of runs (`bonsai eval run <suite>`); legacy/: retired ones
  passes/<name>/         one file per pass through a suite, with its status;
                         <pass>/report.md and analysis.md (`bonsai eval report <suite>`)
  benches/<suite>/       results of a suite's `bench` lines, one JSON file each:
                         <date>-<machine>-<model>-<profile>.json
  runs/README.md         every run and benchmark in one page, by machine (`bonsai eval report`)
  runs/<run-id>/         one run: <date>-<machine>-<problem>-<mode>-<harness>-<model>-<profile>,
                         e.g. 2026-12-17-0526-m1pro-16g-parson-array-find-single-pi-qwen4-fast
                         (a cloud model: its id in place of model and profile; Kilo: no harness)
    run.json, report.md  settings, versions, status, metrics, check results; run.json
                         says "model": "qwen4", "model_name": "Qwen4 35B-A3B",
                         "quant": "UD-IQ2_XXS", "profile": "fast"
    changes.patch        everything the agent changed; commits.txt, one commit per session
    logs/, plan/         every agent event; the final .bonsai/ plan and journal
                         (local runs: memory once a minute, memory-NN.jsonl, and
                         the model server's log, server.log)
    checks/              the output of every check
    analysis.md          an AI interpretation (`bonsai eval analyze`)
    repo/                the working copy (not tracked)
  runs/dev/, passes/dev/, benches/dev/
                         results from developing bonsai and the suites, kept
                         for their analyses; runs/dev/README.md sums them up
```

The `dev/` folders hold everything from before the clean passes of each suite
on the M1 Pro 16 GB. Commands still find those runs by id, but no pass counts
them and `runs/README.md` leaves them out, so a suite's next pass starts fresh.

A *problem* is not a *task*: tasks are the `T0` … `TN` steps of the plan that
multi-session mode (`bonsai task`) splits a problem into.

## Getting started

Problems and suites live in this repository, so run the commands from a clone
(or pass `--evals DIR`). Install bonsai from that clone too
(`uv tool install --editable . --force`); bonsai warns when the checkout you're
in differs from the code it runs.

```sh
git clone https://github.com/jscheithe/bonsai-mac && cd bonsai-mac
bonsai eval                                      # what is here, and how to start
bonsai eval list                                 # every problem, suite and run
bonsai eval list 16g-defaults                    # what a suite compares, its lines by section, its passes
bonsai eval run parson-array-find --dry-run      # what a run would do; nothing starts
bonsai eval run parson-array-find                # the quickest real run (about an hour)
bonsai eval list parson-array-find               # the problem: its checks, prompt and results
bonsai eval run 16g-defaults                     # one night: the defaults, to share (see below)
```

## Running

```sh
bonsai eval run parson-json-pointer                # multi-session: the bonsai task loop on its default profile
bonsai eval run parson-json-pointer --mode single  # one long agent session
bonsai eval run parson-array-find --mode single --no-compact --max-minutes 240
                                                   # one session that stops at a full context
bonsai eval run parson-json-pointer -p max         # another profile
bonsai eval run parson-json-pointer --harness kilo # the other harness (default: Pi if installed)
bonsai eval run parson-json-pointer --model kilo/qwen/qwen3.8-27b   # a cloud model, through Kilo
```

- **One local run at a time.** Two runs on the local model would swap profiles
  under each other and skew the timing, so a run doesn't start while another
  uses the local model, and names it. Runs on cloud models can go alongside.
- **Time limit.** 24 hours by default (`max_minutes` in `problem.json`, or
  `--max-minutes`). A session still running then is stopped, the run is recorded
  as `timeout`, and the checks run on what exists. Eval runs aren't resumed.
- **Compaction.** A single session compacts like `bonsai code` when its context
  fills. With `--no-compact` it ends there instead (status `stopped`): the
  window, not the clock, ends it, so a generous `--max-minutes` stops only a
  stuck run, on a slow Mac or a fast one. `16g-defaults` uses it.
- **Status.** `complete`, `timeout`, `stopped` (the task loop gave up, for
  example on a task that kept filling its context; `run.json` has the
  `stop_reason`), `failed` (sessions failed, or bonsai did) or `interrupted`.
  The checks run either way, so a stopped run can still pass every one: the
  pass report shows both, as in `run stopped; pass`.
- **Afterwards** bonsai commits what's left, exports the patch, logs and plan,
  runs the checks, writes `report.md` and deletes the run's agent sessions (the
  logs keep every event). Machine-specific paths become `<repo>` and `~`, so
  everything but `repo/` can be committed.
- **Cleaning up.** `bonsai eval clean` deletes failed and interrupted runs (it
  lists them and asks); `bonsai eval clean <run>` deletes any run you name.

`report.md` shows the check results, time, sessions, peak context, sessions
ended at full context, start-up time, speed, memory peaks (macOS), the first
compaction (single mode), what a cloud run cost, and a table with one row per
session.

## Suites

A suite is a text file in `suites/` with one run per line, written like the
arguments of `bonsai eval run`. `bonsai eval run <suite>` works through one
*pass*: a collection of eval runs with its own id, so the same suite can be
repeated and its passes compared. Each pass skips entries that already have a
finished run in it and keeps going one after another, keeping the Mac awake.
Ctrl-C stops it; the same command continues that pass. When the last pass is
complete, the same command starts a new pass (`--new` starts one early, `--pass`
selects a specific pass). Two runs in a row that fail within two minutes stop the
suite, since that points at the setup. A line without `--harness` runs on the
harness its pass started with: a new pass takes the one bonsai picks (Pi if
installed) and records it, passes from before Pi count as Kilo's. A line with a
cloud `-m` model runs on Kilo.

A failed eval run ends its entry for that pass: the table shows it as `failed`
and the pass can finish without retrying it. The next pass, which the same
command starts once the current one is complete, tries it again. A run left
`running` by a killed process is treated the same way: it is shown as failed
(and `bonsai eval list` shows it that way too), not as in progress.

```sh
bonsai eval list                  # the suites with their latest pass, among problems and runs
bonsai eval list 16g-defaults        # what it compares, its lines by section with their runs, results,
                                     # time limits and cost estimates, and every pass
bonsai eval run 16g-defaults         # start, or continue the unfinished pass (-y skips the question)
bonsai eval run 16g-defaults --new   # start a new pass even if the last one is unfinished
bonsai eval run 16g-defaults --dry-run # what it would run
bonsai eval run 16g-defaults 16g-hard -y   # one after another, asked once (-y: not at all); Ctrl-C stops
                                     # the rest, a failure doesn't. Problems mix in too
```

Each suite answers one question, and a run line is in one suite only. One run is one sample (identical
runs have differed by two hours and a few hidden tests), so a suite doesn't
repeat its lines: another pass is the repeat.

| suite | the question | time |
|---|---|---|
| `16g-defaults` | **start here, the one to run and share**: what do bonsai's defaults do on this Mac? Benchmarks of both default profiles, the easy problem in one session and in the loop, the medium problem in the loop. | one night, 6–7 h (at most 13) |
| `16g-profile-benchmarks` | how fast is each built-in profile, and how much memory does it take? No agent: after a macOS or llama.cpp update, or for a profile of your own. | 5–6 h |
| `16g-profile-design` | what should each model's lite, fast, long and max profile be? Benchmarks of those cells for PQ2_0, PTQ1_0 and Qwen4, then task runs: PQ2_0 at 48K, PTQ1_0 at 48K and 64K, `qwen4-lite`, the hard problem at 64K, and 64K on a q4_0 cache. | benchmarks 8.5 h, then 12–15 h (40) |
| `16g-variety` | does the task loop work on more than a C function? SQL reports, an accessible page, a test suite and a data report on the task default. | 10–11 h (32) |
| `16g-single-session` | on jobs that fit one window, how far does one session get, and how much faster is it than the loop? The easy problem and `16g-variety`'s four, one session each on the same profile. | 5–6 h (20) |
| `16g-vague-prompt` | how much of what a user expects does the agent do when the prompt doesn't say it? `ledger-import-vague` on the task default. | at most 4 h |
| `16g-hard` | how far does the loop carry a job larger than one window? The hard problem and the Python architecture problem on the task default. | 10–11 h (20) |
| `16g-repeats` | second samples for the Bonsai vs Qwen4 showdown, most telling first: Qwen4's orderdesk-refactor, json-patch and sqlite-reports, Bonsai's sales-report, the vague prompt on both. Lines name the model, so one pass runs both. Stop whenever you like. | about 11.5 h (35) |
| `cloud-qwen3.8-27b` | what does the ternary compression cost? The full-precision model Bonsai 2.5 compresses, on the three parson problems. | |
| `cloud-ternary-bonsai-2-27b` | what did Bonsai 2 → 2.5 improve? | |
| `cloud-deepseek-v4.1-flash-1017` | how far does the same setup get with a much larger, inexpensive model? | |

Times are medians of the dev runs on the M1 Pro; the number in brackets is the
sum of the lines' time limits.

The `16g-` suites are made for a 16 GB Mac; a Mac with more memory gets its own
(`24g-…`, `32g-…`; see [Sharing your results](#sharing-your-results)). The cloud
suites need no local model.

**Retired suites.** Runs and passes record their suite's name, so a suite that
has runs is never renamed or deleted: it moves to `suites/legacy/`, whose first
comment line says what replaced it. `bonsai eval list`, `report` and `info`
still find it, and an unfinished pass can be finished; no new pass starts.
In 0.6.0, `local-16g` became `16g-defaults` and `hard-16g` became `16g-hard`,
and the cloud suites got the `cloud-` prefix; `debug-16g`, `harness-16g` and
`next-16g` answered their questions (their passes' `analysis.md`) and were
retired, with their benchmarks kept in `16g-profile-benchmarks`. `16g-harness`,
which repeated the harness comparison, was deleted before it ever ran: Pi is
the default and the answer stands. Before their first clean pass, `16g-all` (every
problem once) and `16g-breadth` were split into the suites above, one question
each.
When Bonsai and Qwen4 became the two models, `16g-prismml`,
`16g-new-models` and `16g-qwen4` were retired: answered, and the main suites run
on either model now. `16g-showdown-candidates` (one pass, 16 December 2026) asked
what else should go into the Bonsai-against-Qwen4 showdown and was retired with
its answer, no: see docs/measurements.md.

**One pass per model.** A suite's `-p lite` … `-p max` lines (and lines without
`-p`) mean the chosen model's profiles (`bonsai model`), so each model gets passes
of its own: `bonsai eval run 16g-defaults` continues Bonsai's pass, and
`bonsai eval run 16g-defaults -m qwen4` starts or continues Qwen4's
(`BONSAI_MODEL=qwen4` does the same for a whole shell). A pass's id ends in its
model, `-bonsai` or `-qwen4`; Bonsai's passes from before 0.7 have none.
In a suite's own lines a model's profile is `-p qwen4:fast`; `-m` there is for
cloud models. Passes from before there were models ran on Bonsai
(Q2_0 at the windows of their time; each run records its file and window).

The cloud suites cost money, need no local model and can run in a second
terminal. A suite can define profiles for its own runs, and the price of a cloud
model for the cost estimate:

```
profile fast36 {"context": 36864, "kv": "f16", "wired_gb": 12.5}
price kilo/deepseek/deepseek-v4.1-flash-1017 {"input": 0.30, "output": 1.20, "cache_read": 0.006}
```

A `bench` line measures a profile instead of running the agent, like `bonsai
bench`: one cold prompt per size, prefill and decode speed at that context
length, wired memory, swap and the model server's footprint. Minutes per profile
rather than hours per run, and repeatable, so it is the better instrument for
speed and memory; agent runs differ a lot from one run to the next.

```
bench -p long --sizes 4000,32000,90000      # --max-tokens 128 by default
```

**What cloud runs cost.** An agent resends the conversation with every request,
so the bill is mostly prompt tokens: tens of millions on the larger problems.
Prompt caching decides the price. The estimate takes earlier runs of the same
problem and mode (their cost on the same model, else their tokens at the
`price` line), so it is an order of magnitude, not a quote. Runs on other models
send prompts, code and command output to that provider.

## Interpreting

Each run's `report.md` shows where the time went (generating, reading prompts,
tools), generation speed per context band, and how often the reasoning budget
cut a step off. For a whole pass through a suite:

```sh
bonsai eval report debug-16g                 # passes/debug-16g/<pass>/report.md (latest pass)
bonsai eval report debug-16g --pass legacy   # a given pass
```

`report.md` is tables only and can be rewritten at any time. What the pass
found, and which defaults it supports, goes in `analysis.md` next to it,
written by you or a model; bonsai never touches it. Examples:
`passes/dev/debug-16g/legacy/analysis.md`, and the interim one for
`harness-16g`. Check claims against the logs before acting on them, a model's
analysis especially: in debug-16g the per-run AI analyses were mostly right but
miscounted start-up time and misnamed one leak's cause.

```sh
bonsai eval report <run>          # rerun the checks, rewrite report.md (alone: every run without one)
bonsai eval analyze <run>         # write analysis-prompt.md, to paste into any model
bonsai eval analyze <run> --model anthropic/claude-sonnet-4-5   # or let a cloud model write analysis.md
                                  # (through Kilo if installed, else your own Pi and its sign-ins)
bonsai eval analyze json-pointer-single 1943   # several: every run whose id contains one of them
bonsai eval analyze --all -m <provider/model>  # every finished run without analysis.md (--force: all)
```

`<run>` can be any unique part of the run id. For `report` that part must name
one run; for `analyze` it names every run that contains it, newest first. Run
ids are `<date>-<time>-<machine>-<problem>-<mode>-<harness>-<model>-<profile>`, so the date and time alone
usually name a run (`bonsai eval list` and `bonsai eval list <suite>`
show the shortest one). With `--model` and several runs, bonsai asks once
before sending them (`-y` skips that) and sends each run on its own. The analysis bundle holds the
prompt, metrics, per-session facts counted from the logs (checkpoints, refused
tool calls, stray files, budget cut-offs), check output, integrity findings,
patch, plan, journal and a condensed transcript, and asks for scores, a
requirement-by-requirement review, a process review and concrete changes to
bonsai, each with its evidence, how sure it is, and whether it is general or
specific to the problem. If the secret scanner finds
something, `--model` refuses to send it (`--allow-secrets` overrides).

The hidden checks aren't tamper-proof: the agent's sandbox doesn't restrict reads
outside your home folder (Kilo's restricts none).
So the report scans every tool call for the problem's folder, `reference.patch`
and other runs, and lists hits under "Possible access to hidden checks".

## All runs in one page

[`runs/README.md`](runs/README.md) sums up every run and benchmark in the
collection: one section per machine (the M1 Pro 16 GB first), with the agent
runs aggregated by problem, mode and setup (how many passed every check, hidden
tests, time, sessions, speed, peak wired memory) and the benchmarks by profile
and prompt size, then every run in one table, newest first, linked to its
report. Every `bonsai eval report` rewrites it from `run.json` and the benchmark
files, without a model. The runs in
`runs/dev/` get a page of their own there, linked from this one.

It is a Markdown file in `runs/` because GitHub shows a folder's README under
its file list, so whoever opens the runs sees it first, and because the
repository is where the runs are: the HTML docs are built from the code and
published separately. It carries no date, so it only changes when the results
do. `bonsai eval share` doesn't send it, since every pull request would change
it; after merging results, run `bonsai eval report` and commit the page.

## Sharing your results

Runs from other Macs make these numbers worth much more. To send yours:

```sh
bonsai eval share --dry-run       # what would go, and the pull request text
bonsai eval share                 # every finished run and benchmark git doesn't have yet
bonsai eval share 1411-m1pro      # or name runs (any unique part of the id)
```

It checks each run (finished, `report.md` written), then scans every file for
API keys and for what names you or your Mac: your home folder, user name and
computer name. A run replaces these with `~`, `<user>` and `<computer>` in its
own files when it ends, `ls -l` output in a log included, so this finds them
only in older runs and offers the same replacement; a possible key stops it. Then it commits just those files on top of the repository's main
branch, pushes them to a branch (forking the repository if you can't push to
it) and opens the pull request with [gh](https://cli.github.com). Your working
copy and current branch stay as they are. Without `gh` it leaves a local branch
and prints the two steps to finish by hand.

Run names start with the date and a machine tag (`m1pro-16g`, `m4-24g`), so
runs from different Macs sit side by side.

Most useful is a whole pass of `16g-defaults`: it runs overnight and its numbers
compare directly with ours. On stronger Macs, where profiles the 16 GB machine
can't hold become possible, copy it (say `16g-defaults.txt` to `32g-defaults.txt`),
add `profile` lines for the larger windows or f16 caches your memory allows,
run it, then `bonsai eval report <suite>`.
`eval share` sends the runs and benchmarks; it does not send `passes/` yet, so add the pass's
`report.md` (and your `analysis.md`, if you wrote one) to the pull request. Every `run.json` also records the
macOS, llama-server and bonsai versions.

## The size of the runs folder

Runs stay in this repository, on `main`, next to the problems, suites and pass
analyses that refer to them: `bonsai eval share` opens an ordinary pull request,
`report.md` links work on GitHub, and `uv tool install` installs only the
package in `src/bonsai` (it keeps the fetched repository, 7.5 MiB, in its cache). In December 2026, 49 runs took 37 MiB checked out, three quarters of it
the agents' logs (`logs/iter-*.jsonl`), and 6 MiB of the 7.5 MiB a clone
downloads: git compresses the logs about six times. A run adds about 0.75 MiB to
a checkout and 0.12 MiB to a clone.

So nothing needs to change for hundreds of runs. Compressing the logs in the
folder would not make clones smaller (git compresses them already, and the
history keeps the old copies), and moving the runs to another branch or
repository would split every link and make sharing harder. If clones pass about
100 MiB, the plan is a separate results repository with the runs' history,
which is a decision for the maintainer then.

What a checkout holds beyond that is local:

- **Working copies.** Each run keeps `repo/`, the clone the agent worked in, with
  its build output, `.git` and a Pi run's sessions; it is never committed and is
  most of a runs folder's size on disk. `bonsai eval clean --repos` deletes them
  for finished runs (it lists them with their sizes and asks first) and keeps
  everything git has. Rerunning a run's checks needs its working copy.
- **Failed and interrupted runs**: `bonsai eval clean`.
- **Without the logs.** To contribute without other people's logs on disk, check
  out everything else:

  ```sh
  git clone --filter=blob:none --no-checkout https://github.com/jscheithe/bonsai-mac && cd bonsai-mac
  git sparse-checkout set --no-cone '/*' '!/evals/runs/*/logs/'
  git checkout main
  ```

  The runs folder is then about 6 MiB instead of 37; your own runs keep their
  logs, and `bonsai eval share` works as before.

`bonsai eval share` warns about a run over 10 MiB, and `.gitattributes` marks
logs, benchmarks and analysis bundles as generated, so GitHub collapses them in a
pull request.

## Adding a problem

```sh
bonsai eval new my-feature --repo https://github.com/owner/project.git   # pins the current HEAD
```

This creates `problems/my-feature/` with templates. Then:

1. **PROMPT.md**: the exact problem. State every behaviour a hidden test checks.
2. **problem.json**: a one-line description, `allowed_files` (changes elsewhere
   are flagged) and the project's own test command.
3. **check/run.sh**: the hidden tests; print a summary like `12 passed, 0 failed` last.
4. **check/reference.patch**: a known-good solution as `git diff` output.

An AI coding agent does steps 1–3 well: give it the repository, the goal and
`check/README.md`. Then validate the checks:

```sh
bonsai eval check my-feature                    # baseline, then baseline + reference.patch
bonsai eval check my-feature --against <dir>    # any other working copy
```

On the baseline the project's tests pass and the feature checks fail; with the
reference everything passes. Break the reference on purpose to see that a test
notices.

```json
{
  "description": "one line for `bonsai eval list`",
  "repo": "https://github.com/owner/project.git",
  "commit": "abc1234",
  "prompt": "PROMPT.md",
  "allowed_files": ["src/a.c", "tests/test_a.c"],
  "max_iter": 40,
  "max_minutes": 1440,
  "checks": [
    {"name": "unit tests", "run": "make test", "timeout": 300},
    {"name": "hidden tests", "run": "sh \"$PROBLEM_DIR/check/run.sh\""}
  ]
}
```

Checks run in the working copy with `$PROBLEM_DIR` set, pass on exit 0, and run
in a sandbox: no network, no home folder except the working copy and the problem,
writes only to the working copy and a temp folder. `repo` can also be a path
relative to the problem folder: a git repository, or a plain folder such as
`source/`, which bonsai commits with fixed names and dates, so the same files
always give the same commit and `commit` pins them (a changed file stops the
run and names the new commit). Nothing is downloaded then. `allowed_files`
takes paths or glob patterns (`shop/*.py`, `tests/test_*.py`). A `"profile"`
key pins a profile; without one, a run takes `bonsai task`'s default for its
harness (`fast` with Pi, `long` with Kilo), as every problem here does. A problem's
checks are shell commands: only run problems you trust.

## Problems

The three parson problems use [kgabis/parson](https://github.com/kgabis/parson) at
`ec53fb6`, so results compare across difficulty. Their hidden checks build
`parson.c` as strict C89 and count allocations to catch leaks and double frees.
The others ship their source in the problem folder (`source/`). Every check was
validated against the baseline, the reference and deliberately broken references.

| problem | size | what it measures |
|---|---|---|
| `parson-array-find` | small: one function | the overhead of the task setup on a job one session handles easily (15 checks) |
| `parson-json-pointer` | medium: RFC 6901 get/set | the original benchmark; fits one 128K session with care (44 checks) |
| `parson-json-patch` | large: RFC 6901 + all six RFC 6902 operations | where the task setup earns its keep (124 checks; 80 sessions, 24 hours) |
| `sqlite-reports` | easy to medium: twelve SQLite reports and a migration for a bike rental | SQL instead of a program: joins, filling gaps, window functions, a schema change; compared row by row on the given data and on a second dataset the agent never sees (32 checks) |
| `sales-report` | easy to medium: a year of a shop's messy sales export analysed, written up as a report | no code to deliver: the export's known problems to clean, 17 figures in answers.json and a report whose tables and figures must be the true ones (25 checks) |
| `semver-tests` | easy to medium: the test suite of an untested module (semantic versions and npm ranges) | writing tests, not code: scored by how many of 49 hidden one-place bugs the agent's tests catch, plus whether the suite passes on the module (50 checks) |
| `signup-a11y` | easy to medium: a static signup page made accessible, and its validation in JavaScript | frontend without a framework: HTML, CSS and an ES module; accessibility points checked from the markup and styles (contrast computed), validation by Node tests (35 checks; Node 22, which `bonsai setup` installs for Pi) |
| `ledger-import-vague` | easy to medium: "sort out the import" of a small expense book, with two failing bank and spreadsheet exports | how the agent reads a vague request: scored by what a user would expect without saying so (unseen formats, safe failure, no duplicates on a second import, tests, README), by group (20 checks; Python 3.9, standard library) |
| `orderdesk-refactor` | medium to large: a Python module becomes a package of six modules, plus JSON storage | design across sessions: one-way imports, abstract bases with the tests' own subclasses, injected clock and storage, the old API kept as a thin layer (71 checks; Python 3.9, standard library) |

## Runs

- `2026-12-01-parson-json-pointer-single-max`: a single-session run from an
  earlier version, imported. It passes 406 parson tests and 44/44 hidden tests;
  no session logs were kept then.
