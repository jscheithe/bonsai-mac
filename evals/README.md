# Evaluations

A collection of repeatable agent runs, kept so they can be compared and
interpreted later, by hand or by a stronger model.

```
evals/
  tasks/<task>/            what to do
    task.json              source repo + commit, checks, allowed files, limits
    PROMPT.md              the prompt (the goal, for multi-session runs)
    check/                 hidden acceptance tests the agent never sees
  runs/<run-id>/           one run, named <date>-<task>-<mode>-<profile>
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

## Running

```sh
bonsai eval list                                   # tasks and runs
bonsai eval run parson-json-pointer                # multi-session (bonsai task loop, 96K `long`)
bonsai eval run parson-json-pointer --mode single  # one long Kilo session
bonsai eval run parson-json-pointer -p max         # another profile
```

Runs require Kilo's sandbox (`bonsai setup` turns it on), because the agent
works without asking for approval. See [Security](../README.md#security).

A run clones the task's repository at the pinned commit into `runs/<id>/repo/`
and removes the remote. In multi-session mode the agent's work is committed
after every session, so `repo/` has a readable history.

When the run ends, or you press Ctrl-C, bonsai commits whatever is left. It
then exports the patch, logs and plan, runs the checks and writes `report.md`.
Machine-specific paths are replaced with `<repo>` and `~`, so everything except
`repo/` can be committed.

`repo/` is ignored by the outer git repository. A directory with its own `.git`
cannot be tracked as files, and `changes.patch` plus `commits.txt` hold
everything needed to review the result. Keep `repo/` locally to rerun the checks.

## Interpreting

```sh
bonsai eval report <run>                      # rerun the checks, rewrite report.md
bonsai eval analyze <run>                     # write analysis-prompt.md
bonsai eval analyze <run> --model anthropic/claude-sonnet-4-5
```

`<run>` can be any unique part of the run id.

`analyze` bundles the prompt, metrics, check output, patch, final plan, journal
and a condensed transcript (one line per tool call, thinking and messages cut
to their first and last lines). It asks for a verdict with scores, a
requirement-by-requirement correctness review, a process review, and concrete
changes to bonsai. With `--model`, the bundle runs through Kilo's read-only
`ask` agent using any model you have configured in Kilo, and the answer is
saved as `analysis.md`. Without it, paste `analysis-prompt.md` into any model.

## Adding a task

```sh
bonsai eval new my-feature --repo https://github.com/owner/project.git   # pins the current HEAD
```

This creates `tasks/my-feature/` with a `task.json`, a `PROMPT.md` template and a
`check/` folder for hidden tests. The rest is writing:

1. **PROMPT.md**: the exact task. State every behaviour a hidden test checks,
   because the agent never sees `check/`.
2. **task.json**: a one-line description, `allowed_files` (changes elsewhere are
   flagged in the report), and the project's own test command.
3. **check/run.sh**: hidden acceptance tests. Print a summary line such as
   `12 passed, 0 failed` last; it appears in the report.

A capable AI coding agent does steps 1-3 well. Give it the repository, the
goal, and `check/README.md`, and ask it for a precise prompt and tests that
cover every stated requirement. The parson task is a worked example.

Then validate the checks before the first real run:

```sh
bonsai eval check my-feature                    # on the untouched baseline
bonsai eval check my-feature --against <dir>    # on a known-good solution
```

On the baseline, the project's own tests should pass and the feature checks must
fail. A feature check that passes on the baseline doesn't test the task. On a
good solution, everything passes. A solution can be your own implementation or
the `repo/` of an earlier run.

`task.json` reference:

```json
{
  "description": "one line for `bonsai eval list`",
  "repo": "https://github.com/owner/project.git",
  "commit": "abc1234",
  "prompt": "PROMPT.md",
  "profile": "long",
  "allowed_files": ["src/a.c", "tests/test_a.c"],
  "max_iter": 40,
  "max_minutes": 600,
  "checks": [
    {"name": "unit tests", "run": "make test", "timeout": 300},
    {"name": "hidden tests", "run": "sh \"$TASK_DIR/check/run.sh\""}
  ]
}
```

Checks run in the working copy with `$TASK_DIR` set to the task directory and
pass when they exit 0. They run inside a sandbox, because they build and run code
the agent wrote: no network, no access to your home folder except the working
copy and the task directory, and writes only to the working copy and a temp
folder. bonsai tests the sandbox before use and refuses to run checks if it
doesn't hold. `--unsafe-no-sandbox` overrides that; use it only in a VM. `repo` can also be a local path, relative to the task
directory.

## Tasks

- **parson-json-pointer**: add RFC 6901 JSON Pointer `get`/`set` to
  [kgabis/parson](https://github.com/kgabis/parson) at `ec53fb6`. The hidden
  check builds `parson.c` as strict C89 and runs 44 cases covering every
  requirement in the prompt. It also counts allocations through parson's
  allocator hooks to catch leaks, double frees and old values that were never
  freed.

## Runs

- `2026-12-01-parson-json-pointer-single-max`: the single-session run from
  bonsai 1.x, imported. It passes both checks: 406 parson tests and 44/44 hidden
  tests. No session logs were kept at the time.
