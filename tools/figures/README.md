# Figures

Figures for a write-up of the evals, drawn from the runs and benchmarks in `evals/`.

```sh
python3 tools/figures/figures.py      # extract, then draw: build/figures/site/index.html
python3 tools/figures/figures.py 1 9  # only figures 1 and 9
python3 tools/figures/extract.py      # only the tables: build/figures/data/*.csv (about a second)
```

`extract.py` flattens every run (dev runs too) and benchmark into tables keyed by run id:
`runs.csv` (setup, status, hidden-check score, metrics), `decode.csv` (speed by context
depth), `sessions.csv`, `steps.csv` (one row per model step), `memory.csv` (the 60 s
samples), `benches.csv`, `tasks.csv` (the tasks T0 planned) and `checks.csv` (every check
line, ok or failed, with an empty `label` column for sorting failures by hand). Its
docstring says where each column comes from. Standard library only, so it runs with the
Command Line Tools' Python like bonsai. `build/` is not committed: run it again after new
runs.

`figures.py` draws each figure as a [Vega-Lite 6](https://vega.github.io/vega-lite/) spec
with its data inline (`build/figures/site/specs/NN-name.vl.json`) and writes one page that
shows them all with tooltips. The page loads Vega from a CDN and needs no build step, so
the `site/` folder can go on GitHub Pages as it is. One function per figure,
`figNN_name(data) -> spec`; the palette and type are set once at the top. For a static
image, `npx -p vega -p vega-lite vl2svg spec.vl.json`. Figures whose cells are still to
run show them as pending.

Read results with the caveats in AGENTS.md: one run is one sample, and the dev runs span
several bonsai versions, llama.cpp builds and weight files, so a change over time is
seldom one cause. Each row names its bonsai version, `llama_server`, `quant` and `profile`.
