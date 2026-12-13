# Working on bonsai-mac

bonsai runs Ternary Bonsai 2.5 27B on a 16 GB Mac behind Pi or Kilo; see README.md.
Evals live in evals/ (evals/README.md), measurements and design notes in
docs/measurements.md.

## Checks

Every commit passes all three:

```sh
python3 -m unittest discover -s tests
ruff check --select F,E9,PLE --target-version py39 src tests tools
python3 tools/gendocs.py
```

The code runs on macOS with the Command Line Tools' Python 3.9 and the standard
library only.

## Changing the task setup

The worker prompt (src/bonsai/data/kilo-agent.md), the nudge and the task loop
decide how runs go, and small wording changes have moved results a lot. Change
them only with evidence from runs, and keep them general: the system is for
any project, not the eval problems.

## Writing

Docs, analyses, changelog entries and commit messages:

- Concise, not superficial. Lead with the finding; keep the evidence (a number,
  a run, a log line) that makes it checkable; leave out what doesn't change a
  decision.
- Claims about runs come from the raw logs (`logs/iter-*.jsonl`, `server.log`,
  `iterations.jsonl`), not from model-written `analysis.md` files.
- One run is one sample. Say so, and don't rank settings on it.
- Plain words and full sentences.

Where things go: a pass's analysis in `evals/passes/<suite>/<pass>/analysis.md`
(the tables are its `report.md`); numbers behind a default in
docs/measurements.md; what the model can do in evals/capabilities.md; user-facing
changes in CHANGELOG.md under the version's existing subsections.
