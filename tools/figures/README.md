# Figures

Figures for a write-up of the evals, drawn from the runs and benchmarks in `evals/`.

```sh
python3 tools/figures/extract.py      # evals/ -> build/figures/data/*.csv (about a second)
```

`extract.py` flattens every run (dev runs too) and benchmark into tables keyed by run id:
`runs.csv` (setup, status, hidden-check score, metrics), `decode.csv` (speed by context
depth), `sessions.csv`, `steps.csv` (one row per model step), `memory.csv` (the 60 s
samples), `benches.csv`, `tasks.csv` (the tasks T0 planned) and `failed_checks.csv` (each
failed hidden check, with an empty `label` column for sorting failures by hand). Its
docstring says where each column comes from. Standard library only, so it runs with the
Command Line Tools' Python like bonsai. `build/` is not committed: run it again after new
runs.

Read results with the caveats in AGENTS.md: one run is one sample, and the dev runs span
several bonsai versions, llama.cpp builds and weight files, so a change over time is
seldom one cause. Each row names its bonsai version, `llama_server`, `quant` and `profile`.
