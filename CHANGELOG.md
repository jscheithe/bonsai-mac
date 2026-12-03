# Changelog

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
