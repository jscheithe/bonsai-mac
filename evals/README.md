# Evaluations

A collection of repeatable agent runs, kept so they can be compared and
interpreted later, by hand or by a stronger model.

```
evals/
  problems/<name>/         what the agent is asked to solve
    problem.json           source repo + commit, checks, allowed files, limits
    PROMPT.md              the prompt (the goal, for multi-session runs)
    check/                 hidden acceptance tests (not in the agent's prompt) and
                           reference.patch, a known-good solution
  suites/<name>.txt        a list of runs to work through (`bonsai eval suite`)
  runs/<run-id>/           one run, named <date>-<problem>-<mode>-<profile>
    run.json               settings, versions, status, metrics, check results
    report.md              human-readable summary
    prompt.md              the prompt as used
    changes.patch          everything the agent changed (vs. the pinned commit)
    commits.txt            the agent's commits, one per session
    logs/                  raw Kilo events per session + iterations.jsonl
    plan/                  final .bonsai/ state, PLAN.md and JOURNAL.jsonl
    checks/                output of every check
    analysis.md            AI interpretation (`bonsai eval analyze`)
    repo/                  the working copy (not tracked, see below)
```

An eval *problem* is not a *task*: tasks are the `T0` … `TN` steps of the plan
that multi-session mode (`bonsai task`) splits a problem into.

Collections from before this naming (`tasks/<name>/task.json`) need their
folder renamed to `problems/` and each `task.json` to `problem.json`; bonsai-mac
says so when it finds one. Checks may keep using `$TASK_DIR`. Runs made before
the rename need nothing: they are listed, reported and analysed as they are, and
`run.json` gets the new key (`"problem"` for `"task"`) the next time
`bonsai eval report` rewrites it.

## Getting started

The problems and suites live in this repository, not in the installed tool, so run
the commands from a clone (or pass `--evals DIR`). Install bonsai from that clone
too (`uv tool install --editable . --force`), so `bonsai` is always the code you
see: a copy installed from GitHub stays as it was, and bonsai warns when the
checkout you're in differs from the code it runs.

```sh
git clone https://github.com/jscheithe/bonsai-mac && cd bonsai-mac
bonsai eval                                        # what is here, and how to start
bonsai eval run parson-array-find --dry-run        # what a run would do; nothing starts
bonsai eval run parson-array-find                  # the quickest real run (about an hour)
bonsai eval suite local --list                     # a planned series, and what it compares
```

Every run works unattended: it clones the problem's repository, lets the agent
work without asking (inside Kilo's sandbox), checks the result in a second
sandbox and writes `runs/<run-id>/report.md`.

## Running

```sh
bonsai eval list                                   # problems and runs
bonsai eval run parson-json-pointer                # multi-session (bonsai task loop, 96K `long`)
bonsai eval run parson-json-pointer --mode single  # one long Kilo session
bonsai eval run parson-json-pointer -p max         # another profile
bonsai eval run parson-json-pointer --model kilo/qwen/qwen3.8-27b   # any Kilo model
```

Runs require Kilo's sandbox (`bonsai setup` turns it on), because the agent
works without asking for approval. See [Security](../README.md#security).

One run at a time uses the local model. Two runs that need different profiles
would load them in turn, and every load ends the other run's request
("upstream command exited prematurely"); even with the same profile, sharing it
skews time and speed. So an eval run, or a suite with local runs, doesn't start
while another run uses the local model; it names that run and how to stop it.
Cloud runs can go alongside. When the model can't load or its process ends,
bonsai shows the end of the server log, any other run using the server, and
what takes the most memory.

### Suites: everything worth running, queued

A suite is a text file in `suites/` with one run per line, written like the
arguments of `bonsai eval run`. `bonsai eval suite <name>` runs every line that
has no finished run from that suite yet, one after another, and keeps the Mac
awake meanwhile. Ctrl-C stops it; the same command continues with the next
line, and an interrupted run starts over. A line listed twice gets two runs.
Keeping awake covers idle sleep only: leave the lid open (or use an external
display) and the power adapter connected.

```sh
bonsai eval suite list            # the suites and their progress
bonsai eval suite local --list    # the lines, their runs and results
bonsai eval suite local           # start or continue
```

These suites come with the collection:

- **`local`**: the local experiments, quickest answers first. Task setup vs one
  session on the easy problem; the reference job on `long` and in one 128K session;
  window vs speed with `fast` and a 36K `fast36` (defined in the suite); and the hard job in one
  session and with the task setup. About 2-4 days in total.
- One suite per cloud model, each running every problem in both modes (six
  runs), named after the model:
  - **`qwen3.8-27b`**: the full-precision model Bonsai 2.5 is a compression of.
  - **`ternary-bonsai-2-27b`**: Bonsai 2, the previous release.
  - **`deepseek-v4.1-flash-1017`**: a much larger, inexpensive model as a
    reference point for the setup itself.

  They cost money and need no local model, so they can run in a second terminal
  while `local` runs. Each one lists the problems in full rather than "all
  problems": a suite is a fixed record of what was run, so a problem added later
  doesn't quietly turn a finished suite into an unfinished one. Add the new
  lines when you want them.

Before a suite starts, bonsai-mac shows its description (the comment block at
the top of the file), how many runs are left, their time limits and whether
any send code to a cloud provider, and asks once (`-y` skips the question).
Kilo's setup and sandbox are checked once up front, and two runs in a row that
fail within two minutes stop the suite: that points at the setup, not the problem.

A line that can't run (an unknown problem, an unknown profile, or a model Kilo
doesn't have) is shown as invalid and skipped. A run counts as finished when
its status is `complete`, `timeout` or `stopped`.

A suite can define its own profiles, with the same keys as `profiles` in
`config.json` (based on `lite`), so an experiment needs no setup:

```
profile fast36 {"context": 36864, "kv": "f16", "wired_gb": 12.5}
parson-json-pointer -p fast36
```

These profiles exist only for the suite's runs, and can't replace a built-in
one. If the model server is already running without the profile, bonsai-mac
restarts it, unless another task run uses it or it is pinned with
`bonsai start --only`.

### Comparing with other models

`--model` runs the same problem, prompt and checks with any model you have in
Kilo (`kilo models` lists them), so results sit next to the local runs in
`bonsai eval list`:

```sh
bonsai eval run parson-json-pointer --model kilo/qwen/qwen3.8-27b             # multi-session
bonsai eval run parson-json-pointer --model kilo/qwen/qwen3.8-27b --mode single
```

`kilo/qwen/qwen3.8-27b` is the natural opponent. Ternary Bonsai 2.5 27B is a
ternary compression of **Qwen3.8-27B**, and the model card claims it keeps 90% of
the full model's agentic-coding score. Running the full-precision model through
Kilo's gateway shows how much of that holds on a real multi-session run,
and how much time the local run costs in exchange for privacy and zero API
spend. Kilo also hosts the previous Bonsai (`kilo/prism-ml/ternary-bonsai-2-27b`),
which isolates the 2 → 2.5 improvement.

Runs with a non-local model send prompts, code and command output to that
model's provider, and they cost money: the multi-session mode can take up to
`max_iter` sessions. See [What cloud runs cost](#what-cloud-runs-cost). Kilo's sandbox and the check sandbox apply all the same.
Reasoning settings differ between providers, so note the `--variant` you use;
`run.json` records it.

### What cloud runs cost

An agent resends the whole conversation with every request, so a run's bill is
mostly prompt tokens: tens of millions on the larger problems, far more than
the code it writes. Two things decide the price:

- **Prompt caching.** Most of each request is the same prefix as the last one.
  Providers that bill cached tokens cheaply (DeepSeek: 2% of the input price)
  make long runs cheap; without that, every request pays for everything again.
- **Single mode on a big window.** A cloud model with a 262K or 1M window
  doesn't compact where the local 128K session did, so the hard problem's
  single session can grow far larger, and every request with it.

Kilo prices every request, and bonsai-mac adds it up: `report.md` and
`bonsai eval list` show what each cloud run cost.

Before a suite with cloud runs starts, it estimates their cost. For each line
it looks for finished runs of the same problem and mode: on the same model, it
uses what they cost; otherwise it takes their token counts (local runs count)
at the price from the suite's `price` line, in dollars per million tokens:

```
price kilo/deepseek/deepseek-v4.1-flash-1017 {"input": 0.30, "output": 1.20, "cache_read": 0.006}
```

With a `cache_read` price, the estimate is a range: the provider caching all but
each session's new context, or billing every prompt token in full. Another
model can need far more or fewer steps, so it's an order of magnitude, not a
quote. Lines without a reference run or a price get no estimate, and the suite
says so. `bonsai eval suite <name> --list` shows the estimate per line and in
total. A suite with cloud runs asks before starting, with No as the default,
and without a terminal it only starts with `-y`.

**Time limit.** A run may take 24 hours by default, in both modes. Set
`max_minutes` in `problem.json` or pass `--max-minutes` to change it; the start of
the run shows when the limit ends. A session still running when it's reached is stopped cleanly,
the run is recorded as `timeout`, and the checks run on whatever exists by then.
Eval runs aren't resumed, so the limit is the total. `report.md` also records the
first compaction: in which session, after how many minutes, steps and tool calls,
and at what context size. For example, to see how far one 128K session gets on
the hard problem:

```sh
bonsai eval run parson-json-patch --mode single -p max
```

**Window or speed?** Multi-session mode never compacts: a session that fills its
context ends, and the next one resumes from the checkpoint. That makes small,
fast profiles a fair experiment. `fast` (48K, f16) decodes ~35% faster than
`long` (96K, q4_0), but every session that ends at full context costs a fresh
start-up and some re-reading. `report.md` counts both: "sessions ended at full
context" and "session start-up" (the wait for the first answer, mostly the
prefill of Kilo's prompt). It also lists the average generation speed and, on
macOS, the memory peaks (wired, lowest available, swap growth, worst memory
pressure), sampled every 15 seconds while the sessions ran, and a table with one
row per session. Compare, for example:

```sh
bonsai eval run parson-json-pointer -p long
bonsai eval run parson-json-pointer -p fast
bonsai eval run parson-json-pointer -p fast36   # a custom profile: add it to config.json first (see the main README)
```

A run clones the problem's repository at the pinned commit into `runs/<id>/repo/`
and removes the remote. In multi-session mode the agent's work is committed
after every session, so `repo/` has a readable history.

When the run ends, or you press Ctrl-C, bonsai-mac commits whatever is left. It
then exports the patch, logs and plan, runs the checks and writes `report.md`.
The run's sessions in Kilo are deleted then: `logs/` keeps every event of them,
and an eval session is never resumed. Sessions in Kilo are titled with the run
id (`<run id> #03 T2: …`). For sessions left by older runs: `bonsai clean --all`.
Machine-specific paths are replaced with `<repo>` and `~`, so everything except
`repo/` can be committed.
Build noise is left out of the commits and the changed files: the `*.dSYM`
debug-symbol folders that macOS compilers write next to binaries built with
`-g`, and `.DS_Store`. `bonsai eval report <run>` applies this to older runs too.

`repo/` is ignored by the outer git repository. A directory with its own `.git`
cannot be tracked as files, and `changes.patch` plus `commits.txt` hold
everything needed to review the result. Keep `repo/` locally to rerun the checks.

```sh
bonsai eval clean                 # delete failed and interrupted runs (asks first)
bonsai eval clean <run> …         # delete these runs, whatever their status
```

`clean` lists what it would delete (with sizes) and asks; `-y` skips the
question. It removes each run folder, its working copy and the run's sessions
in Kilo. Without names it takes runs whose status is `failed` or `interrupted`,
and folders without `run.json` (a run whose clone failed). Finished runs
(`complete`, `timeout`, `stopped`) go only when named, and a run marked
`running` also needs `--force`. Suites don't mind: a deleted attempt is simply
not there, and the entry still runs again.

## Interpreting

```sh
bonsai eval report <run>                      # rerun the checks, rewrite report.md
bonsai eval report --all                      # the same for every finished run without report.md
bonsai eval analyze <run>                     # write analysis-prompt.md
bonsai eval analyze <run> --model anthropic/claude-sonnet-4-5
```

`<run>` can be any unique part of the run id. `--all` skips runs that already
have a report (add `--force` to redo them, e.g. after changing a check) and runs
still marked running.

`analyze` bundles the prompt, metrics, check output, integrity findings, patch,
final plan, journal and a condensed transcript (one line per tool call, thinking and messages cut
to their first and last lines). It asks for a verdict with scores, a
requirement-by-requirement correctness review, a process review, and concrete
changes to bonsai. With `--model`, the bundle runs through Kilo's read-only
`ask` agent using any model you have configured in Kilo, and the answer is
saved as `analysis.md`. Without it, paste `analysis-prompt.md` into any model.

## Adding a problem

```sh
bonsai eval new my-feature --repo https://github.com/owner/project.git   # pins the current HEAD
```

This creates `problems/my-feature/` with a `problem.json`, a `PROMPT.md` template and a
`check/` folder for hidden tests. The rest is writing:

1. **PROMPT.md**: the exact problem. State every behaviour a hidden test checks,
   because the agent never sees `check/`.
2. **problem.json**: a one-line description, `allowed_files` (changes elsewhere are
   flagged in the report), and the project's own test command.
3. **check/run.sh**: hidden acceptance tests. Print a summary line such as
   `12 passed, 0 failed` last; it appears in the report.

A capable AI coding agent does steps 1-3 well. Give it the repository, the
goal, and `check/README.md`, and ask it for a precise prompt and tests that
cover every stated requirement. The parson problems are worked examples.

4. **check/reference.patch**: a known-good solution, as `git diff` output from
   a solved copy. It can be your own implementation or `changes.patch` of a
   successful run.

Then validate the checks before the first real run:

```sh
bonsai eval check my-feature                    # baseline, then baseline + reference.patch
bonsai eval check my-feature --against <dir>    # any other working copy
```

On the baseline, the project's own tests should pass and the feature checks must
fail. A feature check that passes on the baseline doesn't test the problem. With the
reference applied, every check must pass. To see whether the tests are strict
enough, break the reference on purpose (an off-by-one, a missing free, a wrong
error case) and confirm that a test fails. That's how the parson problems were
checked.

The hidden checks keep the tests out of the prompt, but they aren't tamper-proof:
Kilo's sandbox doesn't restrict reads, so an agent could find `check/` on disk.
`bonsai eval report` therefore scans every tool call of every session, input and
output, for the problem's folder, `evals/problems` (and the old `evals/tasks`), `reference.patch`
and other runs.
A direct read is caught, and so is a broad `grep` whose output reveals a hidden
test. Hits appear in `report.md` under "Possible access to hidden checks", in
`run.json` as `hidden_access`, and in the analysis bundle, which asks the model
to judge whether the result is tainted.

`problem.json` reference:

```json
{
  "description": "one line for `bonsai eval list`",
  "repo": "https://github.com/owner/project.git",
  "commit": "abc1234",
  "prompt": "PROMPT.md",
  "profile": "long",
  "allowed_files": ["src/a.c", "tests/test_a.c"],
  "max_iter": 40,
  "max_minutes": 1440,
  "checks": [
    {"name": "unit tests", "run": "make test", "timeout": 300},
    {"name": "hidden tests", "run": "sh \"$PROBLEM_DIR/check/run.sh\""}
  ]
}
```

Checks run in the working copy with `$PROBLEM_DIR` set to the problem directory and
pass when they exit 0. They run inside a sandbox, because they build and run code
the agent wrote: no network, no access to your home folder except the working
copy and the problem directory, and writes only to the working copy and a temp
folder. bonsai-mac tests the sandbox before use and refuses to run checks if it
doesn't hold. `--unsafe-no-sandbox` overrides that; use it only in a VM. `repo` can also be a local path, relative to the problem
directory.

## Problems

All three use [kgabis/parson](https://github.com/kgabis/parson) at `ec53fb6`, so
results are comparable across difficulty. Each hidden check builds `parson.c` as
strict C89 and counts allocations through parson's allocator hooks, catching
leaks, double frees and old values that were never freed. Each problem has a
reference solution, and every check was validated against the baseline (fails),
the reference (passes) and deliberately broken references (fail).

| problem | size | what it measures |
|---|---|---|
| `parson-array-find` | small: one function, ~20 lines | The overhead of the task setup. A single session should handle it easily, so compare `--mode single` with the multi-session default to see what planning and fresh sessions cost on a small job. 15 hidden checks. |
| `parson-json-pointer` | medium: RFC 6901 get/set | The original benchmark. It fits in one 128K session with care. 44 hidden checks. |
| `parson-json-patch` | large: RFC 6901 lookup plus all six RFC 6902 operations, array insertion (parson has none), deep copies, atomic failure | Where the task setup earns its keep. One 128K session can't hold the reading, the code and the tests, so it pushes planning, task sizing and checkpoints to their limits. 124 hidden checks; limits are 80 sessions and 24 hours. |

## Runs

- `2026-12-01-parson-json-pointer-single-max`: the single-session run from
  an earlier version of bonsai-mac, imported. It passes both checks: 406 parson tests and 44/44 hidden
  tests. No session logs were kept at the time.
