# Changelog

## Unreleased

Overnight runs no longer fill swap. Measured on a 16 GB M1 Pro: llama-server
held 7.5 GB of compressed memory and swap reached 6.6 GB; stopping it freed
8.3 GB. The details are in [docs/measurements.md](docs/measurements.md#host-memory-prompt-cache-and-context-checkpoints).

### Memory

- llama-server runs with `--cache-ram 0 --ctx-checkpoints 6`. Its prompt cache
  saved every finished session (4.4-6.3 GB each) and never served one again,
  and 32 context checkpoints of 150 MiB each came to 4.7 GB. Six checkpoints
  (0.9 GB) still let it step back a turn.
- `max` (128K) is marked experimental: it reached 13.4 GB wired in a task run,
  at the 16 GB Mac's cliff. `bonsai profiles` says so, and every command that
  uses it warns. `long` stays the default for `bonsai task` and eval runs.
- `bonsai profiles` shows the wired memory of overnight runs for `long`
  (12.8 GB) and `max` (13.4 GB), and `long`'s measured decode speed (6.5 tok/s
  at 15K tokens down to 3.1 at 85K).
- Sessions record peak swap in use, memory held compressed, and the model
  server's footprint (`peak_server_footprint_gb`, from `proc_pid_rusage`; RSS
  leaves out compressed and swapped pages). Session summaries and eval reports
  show it.

### Evals

- Suites take `bench -p <profile> --sizes 4000,32000` lines: the measurement of
  `bonsai bench` for one profile, saved to `evals/benches/<suite>/`. Suite
  profiles can set `ubatch` (llama-server `-ub`).
- The `debug` suite: benchmarks of every window and KV cache type, then
  overnight runs of the candidates and a repeat of one, to choose the profiles
  from.
- Local runs keep a memory reading a minute (`logs/memory-NN.jsonl`) and the
  model server's log for the run (`logs/server.log`: per request how much of the
  prompt was reused, prefill and decode timings, cache warnings).
- `bonsai bench` records the decode token count, peak swap, compressed memory
  and the model server's footprint, and asks for a longer answer, so decode
  speed is timed over all `--max-tokens`.

- `bonsai eval share` offers finished runs and benchmarks as a pull request:
  it checks them, offers to replace your home folder, user and computer names,
  stops on possible keys, and commits only those files on a branch (forking if
  needed) without touching your working copy. Eval runs and suites end with a
  one-line pointer to it.
- Run names and benchmark files carry a machine tag after the date
  (`2026-12-03-2019-m1pro-16g-parson-json-pointer-multi-long`), and `run.json`
  records the macOS and llama-server versions.

### Task runs

- A session holding 32K tokens or more ends at its first step after midnight,
  and the next session resumes the task. Kilo's prompt carries the date, so the
  first request of a new day would make the server process the whole session
  again (22 minutes at 62K tokens in one run). These sessions show as
  "midnight" and don't count towards the full-context stop.

## 0.3.0

A review release: security hardening, a clearer command line and code layout,
and shorter docs. Nothing to migrate by hand; old layouts are no longer read.

### Security

- The model server requires an API key (llama-swap `apiKeys`, v179 or newer).
  Other users on the Mac and web pages (DNS rebinding) can no longer use the
  model or read its request log. bonsai and Kilo's `bonsai` provider send the
  key; it and the configs holding it are readable only by you. A server
  that is already running gets the key with `bonsai start --restart`, which
  also updates Kilo's provider.
- Writes into `.bonsai/` walk down from the project with `O_NOFOLLOW` and work
  relative to the open folder, so a link swapped in by an agent's background
  process can't redirect them.
- A `.git` replaced by a `gitdir:` file, or removed, stops the run before
  bonsai's own git calls would write into another repository.
- Eval checks have no clipboard (macOS) and drop all capabilities (Linux).
- Eval problem names are validated, and collected logs skip symlinks.

### Command line

- Sessions show when they ran: `12m22s · 14:08–14:20` after each one, and a
  "started" column in the session table at the end of a run and in eval reports.
- Bash completion works with macOS's bash 3.2.
- `bonsai --help` lists `task` once and groups status, watch and clean.
- Shared options read the same in every command.
- `bonsai task -y` and `bonsai bench -y`; bench asks before unloading a model
  that a running task uses.
- `bonsai eval analyze --force` is now `--allow-secrets`.
- Unknown profiles and unreadable settings are reported like other errors.
- Every listing starts with a title.

### Code

- `task.py` split into `task`, `preflight`, `session`, `summary`, `runners`,
  `watch` and `clean`; help rendering moved from `cli.py` to `clihelp.py`;
  `secrets.py` renamed `secretscan.py`.
- `evals.py` is now the `bonsai.evals` package, one module per eval command,
  with `suites` inside it; `--unsafe-no-sandbox` is passed down explicitly
  instead of through a module global.
- One registry of running runs (`~/.local/state/bonsai/runners/`) instead of
  two; `active-task.json` is gone.
- Removed: the pre-0.2.0 lock directory, the `tasks/` eval layout and
  `$TASK_DIR`, and unused code.

### Docs

- `docs/html/` is built (`python3 tools/gendocs.py`) and published with GitHub
  Pages instead of being committed. The API reference covers subpackages.
- README and the eval guide are about half as long; remote mode and running
  agents under a separate account moved to the security guide.

## 0.2.0 and earlier

See the git history.
