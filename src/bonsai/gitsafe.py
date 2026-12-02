"""Run git in a working copy the agent can write to.

The agent runs inside Kilo's sandbox, but bonsai runs git on the same folder
afterwards, outside it (stall detection, `--commit`, eval results). Everything
under `.git/` is inside the project, so the agent can write it, and git runs
programs named there: hooks, `core.fsmonitor`, filter and diff drivers,
`gpg.program` and more. Without care, one prompt-injected session could plant
a command that bonsai then runs with full access to your files and network.

Two layers:

* `run()` passes `-c` overrides that switch off what git would run on its
  own (hooks, fsmonitor, pager, remote helpers). Command-line
  settings beat the repository's own and are inherited by git's child
  processes (submodules).
* `risky_config()` lists settings from the repository's own config that make
  git run a program or look elsewhere. Drivers can have any name, so they
  cannot all be overridden; the runner compares this list before and after
  each session and stops if the agent added or changed one.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

SAFE_CONFIG = (
    "core.hooksPath=/dev/null",
    "core.fsmonitor=false",
    "core.pager=cat",
    "protocol.allow=never",
)

SAFE_ARGS: list[str] = [arg for kv in SAFE_CONFIG for arg in ("-c", kv)]

# Keys (lower-case, as git prints them) that run a program or redirect git.
RISKY_KEYS = re.compile(
    r"^(?:"
    r"filter\..+\.(?:clean|smudge|process)"
    r"|diff\..+\.(?:command|textconv)|diff\.external"
    r"|merge\..+\.driver"
    r"|core\.(?:fsmonitor|hookspath|sshcommand|pager|editor|askpass|gitproxy|worktree|alternaterefscommand)"
    r"|gpg(?:\..+)?\.program"
    r"|credential(?:\..+)?\.helper"
    r"|sequence\.editor"
    r"|(?:diff|merge)tool\..+\.cmd"
    r"|include(?:if\..+)?\.path"
    r"|uploadpack\.packobjectshook"
    r")$"
)


def run(repo: Path, *args: str, timeout: float | None = None) -> subprocess.CompletedProcess:
    """`git -C repo <args>` with the overrides above; raises OSError/SubprocessError like subprocess."""
    return subprocess.run(["git", "-C", str(repo), *SAFE_ARGS, *args], capture_output=True, text=True,
                          timeout=timeout)


def risky_config(repo: Path) -> dict[str, str]:
    """{key: value} of settings from the repository's own config (local or worktree scope,
    including files it includes) that make git run a program. Empty outside a repository."""
    try:
        res = subprocess.run(["git", "-C", str(repo), "config", "--list", "--show-scope", "-z"],
                             capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return {}
    if res.returncode != 0:
        return {}
    found: dict[str, str] = {}
    fields = res.stdout.decode("utf-8", "replace").split("\0")
    # With -z and --show-scope each entry is "<scope>\0<key>\n<value>\0".
    for scope, entry in zip(fields[0::2], fields[1::2]):
        if scope not in ("local", "worktree"):
            continue
        key, _, value = entry.partition("\n")
        if RISKY_KEYS.match(key.lower()):
            found[key.lower()] = value
    return found


def new_risky(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Keys that appeared or changed between two `risky_config()` snapshots."""
    return sorted(k for k, v in after.items() if before.get(k) != v)
