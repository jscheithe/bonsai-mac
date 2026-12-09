"""Tab completion for zsh and bash.

The shell scripts are small: on Tab they run `bonsai __complete N word…` and show
what it prints, so completion always matches the installed bonsai and knows the
current problems, runs, suites and profiles. `bonsai setup` writes the script to
~/.config/bonsai/ and shows the line that sources it from the shell's startup
file (it doesn't edit that file); opening a terminal then runs no Python.

    __complete prints one candidate per line, as `name<TAB>description`, or a single
    `__files__` / `__dirs__` to let the shell complete paths itself.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import config as cfg

ZSH = r"""# bonsai tab completion for zsh (written by `bonsai setup`; `bonsai completion zsh` prints it)
_bonsai() {
  local -a out lines
  local line
  lines=("${(@f)$(bonsai __complete $((CURRENT - 1)) "${(@)words[2,-1]}" 2>/dev/null)}")
  case "${lines[1]}" in
    __files__) _files; return ;;
    __dirs__) _files -/; return ;;
  esac
  for line in "${lines[@]}"; do
    [[ -n $line ]] && out+=("${${line%%$'\t'*}//:/\\:}:${line#*$'\t'}")
  done
  (( ${#out} )) && _describe -V 'bonsai' out
}
if ! (( $+functions[compdef] )); then
  autoload -Uz compinit && compinit
fi
compdef _bonsai bonsai
"""

BASH = r"""# bonsai tab completion for bash (written by `bonsai setup`; `bonsai completion bash` prints it)
_bonsai() {
  local cur="${COMP_WORDS[COMP_CWORD]}" out first i
  local -a args lines
  # copied word by word: bash 3.2 (macOS) mangles "${COMP_WORDS[@]:1}"
  for ((i = 1; i < ${#COMP_WORDS[@]}; i++)); do args+=("${COMP_WORDS[i]}"); done
  out=$(bonsai __complete "$COMP_CWORD" "${args[@]}" 2>/dev/null | cut -f1)
  local IFS=$'\n'
  lines=($out)
  first="${lines[0]}"
  case "$first" in
    __files__) COMPREPLY=($(compgen -f -- "$cur")); return ;;
    __dirs__) COMPREPLY=($(compgen -d -- "$cur")); return ;;
  esac
  COMPREPLY=("${lines[@]}")
}
complete -F _bonsai bonsai
"""

SCRIPTS = {"zsh": ZSH, "bash": BASH}
MARKER = "# bonsai tab completion"


def script_path(shell: str) -> Path:
    return cfg.config_dir() / f"completion.{shell}"


def rc_file(shell: str) -> Path:
    home = Path.home()
    if shell == "zsh":
        return home / ".zshrc"
    # macOS Terminal starts login shells, which read ~/.bash_profile
    profile = home / ".bash_profile"
    return profile if profile.exists() else home / ".bashrc"


def rc_line(shell: str) -> str:
    path = str(script_path(shell)).replace(str(Path.home()), "$HOME", 1)
    return f'[ -f "{path}" ] && . "{path}"  {MARKER}'


def _ours(line: str) -> bool:
    """The line setup shows, or one written by hand: `eval "$(bonsai completion zsh)"`."""
    return MARKER in line or "bonsai completion" in line


def installed_in() -> list[Path]:
    """Startup files that turn on bonsai's completion (uninstall takes the line out)."""
    found = []
    for rc in dict.fromkeys(p for shell in SCRIPTS for p in (rc_file(shell), Path.home() / ".bashrc")):
        try:
            if any(_ours(line) for line in rc.read_text().splitlines()):
                found.append(rc)
        except OSError:
            pass
    return found


def install(shell: str) -> bool:
    """Write (or refresh) the script in bonsai's config folder. True if the shell's startup
    file already sources it; otherwise setup shows the line to add (it never edits the file)."""
    path = script_path(shell)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(SCRIPTS[shell])
    try:
        return any(_ours(line) for line in rc_file(shell).read_text().splitlines())
    except OSError:
        return False


def how_to_turn_on(shell: str) -> list[str]:
    """The line for the startup file, and a command that adds it."""
    from . import ui
    rc, line = ui.home_path(rc_file(shell)), rc_line(shell)
    return [f"    add this line to {rc}:",
            f"      {ui.accent(line)}",
            f"    {ui.muted('or run:')} {ui.accent(f'echo {chr(39)}{line}{chr(39)} >> {rc}')}"]


def uninstall() -> list[Path]:
    """Take bonsai's line out of the shell startup files. Returns the files changed."""
    changed = []
    for rc in installed_in():
        lines = rc.read_text().splitlines(keepends=True)
        rc.write_text("".join(line for line in lines if not _ours(line)))
        changed.append(rc)
    return changed


# --------------------------------------------------------------------------
# What fits where

def _subparsers(parser: argparse.ArgumentParser):
    return next((a for a in parser._actions if isinstance(a, argparse._SubParsersAction)), None)


def _evals_root(words: list[str]) -> Path | None:
    from .evals import collection
    if "--evals" in words[:-1]:
        return Path(words[words.index("--evals") + 1]).expanduser()
    try:
        return collection.find_root()
    except collection.EvalError:
        return None


def _problems(words):
    from .evals import collection
    root = _evals_root(words)
    out = []
    for name in collection.problem_names(root) if root else []:
        try:
            out.append((name, collection.load_problem(root, name)[1].get("description", "")))
        except collection.EvalError:
            out.append((name, ""))
    return out


def _runs(words):
    from .evals import collection
    root = _evals_root(words)
    runs = collection.run_dirs(root) if root else []
    out = []
    for r in runs:
        try:
            info = collection.effective_info(r)
        except (OSError, ValueError):
            info = {}
        checks = info.get("checks") or []
        verdict = f"{sum(1 for c in checks if c.get('passed'))}/{len(checks)} pass" if checks else "not checked"
        out.append((r.name, f"{info.get('status', '?')}, {verdict}"))
    return out


def _suites(words):
    from .evals import suites
    root = _evals_root(words)
    out = []
    retired = suites.retired_names(root) if root else []
    for name in (suites.names(root) + retired) if root else []:
        try:
            about = suites._about(suites.suite_file(root, name).read_text().splitlines())
        except OSError:
            about = []
        out.append((name, ("retired: " if name in retired else "") + (about[0] if about else "suite")))
    return out


def _profiles(words):
    from .config import Settings
    return [(p.name, f"{p.context // 1024}K, {p.kv} KV") for p in Settings.load().profiles.values()]


# Values by the destination of a positional argument or option
DYNAMIC = {"problem": _problems, "run": _runs, "runs": _runs, "profile": _profiles, "profiles": _profiles,
           "base": _profiles,
           "only": _profiles}
PATHS = {"dir": "__dirs__", "evals": "__dirs__", "model_dir": "__dirs__", "against": "__dirs__", "repo": "__dirs__"}


def _values(action: argparse.Action, words: list[str], parser: argparse.ArgumentParser) -> list | str:
    if action.dest in PATHS:
        return PATHS[action.dest]
    if parser.prog == "bonsai eval list" and action.dest == "name":
        return _suites(words)
    if parser.prog in ("bonsai eval run", "bonsai eval report", "bonsai eval info") and action.dest in ("name", "run"):
        both = _suites(words) + (_runs(words) if parser.prog.endswith("report") else _problems(words))
        return both
    if action.dest in DYNAMIC:
        return DYNAMIC[action.dest](words)
    if action.choices:
        return [(str(c), "") for c in action.choices]
    return []


def candidates(parser: argparse.ArgumentParser, words: list[str]) -> list | str:
    """What may come at the last of `words` (the one being typed; may be "")."""
    current, done = (words[-1] if words else ""), words[:-1]
    i, positionals = 0, 0
    while i < len(done):
        w = done[i]
        sub = _subparsers(parser)
        if w.startswith("-"):
            action = parser._option_string_actions.get(w.split("=", 1)[0])
            if action is not None and action.nargs != 0 and "=" not in w:
                if i + 1 == len(done):              # its value is the word being typed
                    return _values(action, words, parser)
                i += 1                              # skip the value
        elif sub is not None and w in sub.choices:
            parser, positionals = sub.choices[w], 0
        else:
            positionals += 1
        i += 1
    options = [(o, a.help or "") for a in parser._actions if a.help != argparse.SUPPRESS
               for o in a.option_strings if o.startswith("--") or len(a.option_strings) == 1]
    if current.startswith("-"):
        return options
    sub = _subparsers(parser)
    if sub is not None:
        return [(c.dest, c.help or "") for c in sub._choices_actions]
    pos = [a for a in parser._actions if not a.option_strings and a.help != argparse.SUPPRESS]
    if pos:
        action = pos[min(positionals, len(pos) - 1)]
        if positionals < len(pos) or action.nargs in ("*", "+"):
            return _values(action, words, parser)
    return []


def complete(args: list[str]) -> int:
    """`bonsai __complete N word…`: N is the 1-based position of the word being typed."""
    from .cli import COMMANDS, build_parser
    try:
        n = int(args[0])
        words = list(args[1:n + 1])
    except (IndexError, ValueError):
        return 0
    words += [""] * (n - len(words))
    parser = build_parser()
    if words[0] == "help" and len(words) > 1:   # `bonsai help eval …` completes like `bonsai eval …`
        words = words[1:]
    if len(words) == 1 and not words[0].startswith("-"):
        # the commands, described as in `bonsai --help`
        described = {name.split()[0]: desc for _, rows in COMMANDS for name, desc in rows}
        found = [(c.dest, described.get(c.dest, c.help or "")) for c in _subparsers(parser)._choices_actions
                 if c.dest not in ("checkpoint",)]
        found += [("help", "help for a command")]
    else:
        try:
            found = candidates(parser, words)
        except Exception:   # never print a traceback into someone's prompt
            return 0
    if isinstance(found, str):
        print(found)
        return 0
    seen = set()
    for name, desc in found:
        if name.startswith(words[-1]) and name not in seen:
            seen.add(name)
            print(f"{name}\t{' '.join(str(desc).split())}")
    return 0
