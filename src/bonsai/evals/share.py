"""`bonsai eval share`: offer finished runs and benchmarks as a pull request.

Results from many Macs make the measurements worth more than results from one,
so sharing should take one command. It:

1. picks what to share: the runs and benchmark files named, or by default every
   finished one that git does not have yet;
2. checks them: finished, a report written, no API key and nothing that names
   you or your Mac (home folder, user name, computer name: `ls -l` output in a
   log carries your user name). Those it offers to replace with `~`, `<user>` and
   `<computer>` in the files; a possible secret stops it (--force shares anyway;
   the scanner shows where, never the secret);
3. builds one commit with only those files on top of the repository's default
   branch, without touching your working copy or your current branch (a
   temporary index, `git commit-tree`);
4. pushes it as a branch and opens the pull request with `gh`, forking the
   repository first if you can't push to it. Without `gh`, it leaves a local
   branch and prints the two commands to finish by hand.
"""
from __future__ import annotations

import getpass
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from .. import config as cfg
from .. import server, ui
from ..secretscan import scan_text
from .collection import REPO_URL, EvalError, effective_info, resolve_run

UPSTREAM = REPO_URL.removeprefix("https://github.com/")
DONE = ("complete", "timeout", "stopped")
LARGE_MB = 10      # a run bigger than this is worth a second look (logs of a very long run)
PUSH_ROLES = ("ADMIN", "MAINTAIN", "WRITE")


# --------------------------------------------------------------------------
# What to share

def _git(repo: Path, *args: str, env: dict | None = None, check: bool = True, stdin: str | None = None) -> str:
    """git in your own clone of bonsai-mac (not an agent's working copy: no gitsafe here,
    since pushing needs your credential helper)."""
    res = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=300,
                         env={**os.environ, **(env or {})}, input=stdin)
    if check and res.returncode != 0:
        # git's own "hint:" lines suggest git flags (like -f), which would read as bonsai's
        msg = "\n".join(l for l in (res.stderr or res.stdout).splitlines() if not l.startswith("hint:"))
        raise EvalError(f"git {' '.join(args[:2])}: {msg.strip()}")
    return res.stdout


def _top(root: Path) -> Path:
    try:
        return Path(_git(root, "rev-parse", "--show-toplevel").strip())
    except (EvalError, OSError):
        raise EvalError(f"{ui.home_path(root)} is not in a git clone; clone {REPO_URL} to share results") from None


def _unshared(root: Path, top: Path) -> set[Path]:
    """Run folders and bench files with files git doesn't have yet (untracked or changed)."""
    out = _git(top, "status", "--porcelain", "--untracked-files=all", "--",
               str(root / "runs"), str(root / "benches"))
    found = set()
    for line in out.splitlines():
        path = (top / line[3:].strip().strip('"')).resolve()
        try:
            rel = path.relative_to(root.resolve())
        except ValueError:
            continue
        if rel.parts[0] == "runs" and len(rel.parts) >= 3 and rel.parts[2] != "repo":
            found.add(root / "runs" / rel.parts[1])
        elif rel.parts[0] == "benches" and path.suffix == ".json":
            found.add(root / rel)
    return found


def _info(path: Path) -> dict:
    try:
        return effective_info(path) if path.is_dir() else json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def _resolve(root: Path, refs: list[str]) -> list[Path]:
    picked = []
    for ref in refs:
        bench = [p for p in (root / "benches").glob(f"*/*{ref}*.json")] if (root / "benches").is_dir() else []
        try:
            picked.append(resolve_run(root, ref))
        except EvalError:
            if len(bench) == 1:
                picked.append(bench[0])
            elif bench:
                raise EvalError(f"'{ref}' matches {len(bench)} benchmark files; name one more exactly") from None
            else:
                raise
    return picked


# --------------------------------------------------------------------------
# Checks

def _personal() -> list[tuple[str, re.Pattern, str]]:
    """(kind, pattern, replacement) for what identifies you or your Mac."""
    out = [("home folder", re.compile(re.escape(str(Path.home()))), "~")]
    host = socket.gethostname()
    hosts = {host, host.split(".")[0]}
    if cfg.is_mac():
        for key in ("ComputerName", "LocalHostName"):
            try:
                hosts.add(subprocess.run(["scutil", "--get", key], capture_output=True, text=True,
                                         timeout=5).stdout.strip())
            except (OSError, subprocess.SubprocessError):
                pass
    generic = {"localhost", "mac", "macbook", "admin", "user", "root", "runner", "staff"}
    words = [(getpass.getuser(), "user name", "<user>")] + [(h, "computer name", "<computer>") for h in sorted(hosts)]
    for word, kind, alias in sorted(words, key=lambda w: -len(w[0])):   # the longest first: "MBP-von-Jakob"
        if len(word) >= 4 and word.lower() not in generic:
            out.append((kind, re.compile(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", re.I), alias))
    return out


def _secrets() -> list[tuple[str, re.Pattern]]:
    key = server.api_key(create=False)
    return [("bonsai's local API key", re.compile(re.escape(key)))] if key else []


def _files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(p for p in path.rglob("*") if p.is_file() and "repo" not in p.relative_to(path).parts[:1])


def _where(path: Path, f: Path, n: int, kind: str) -> str:
    rel = f"{path.name}/{f.relative_to(path)}" if path.is_dir() else path.name
    return f"{rel} line {n}: {kind}"


def check(paths: list[Path]) -> tuple[list[str], list[str], list[str]]:
    """(problems that stop sharing, personal details that can be replaced, notes).
    Findings name the file and line, never what matched."""
    problems, personal_hits, notes = [], [], []
    personal, extra = _personal(), _secrets()
    for path in paths:
        info = _info(path)
        name = path.name
        if path.is_dir():
            if info.get("status") not in DONE:
                problems.append(f"{name}: status {info.get('status', 'unknown')}; only finished runs are shared")
            if not (path / "report.md").exists():
                problems.append(f"{name}: no report.md yet (bonsai eval report {name})")
        elif info.get("kind") != "bench":
            problems.append(f"{name}: not a benchmark result")
        size = 0
        for f in _files(path):
            size += f.stat().st_size
            try:
                text = f.read_text(errors="replace")
            except OSError:
                continue
            secret = set(scan_text(text))
            mine = set()
            for n, line in enumerate(text.splitlines(), 1):
                secret |= {(n, kind) for kind, rx in extra if rx.search(line)}
                mine |= {(n, kind) for kind, rx, _ in personal if rx.search(line)}
            problems += [_where(path, f, n, kind) for n, kind in sorted(secret)]
            personal_hits += [_where(path, f, n, kind) for n, kind in sorted(mine)]
        if size > LARGE_MB * 2**20:
            notes.append(f"{name} is {size / 2**20:.0f} MB")
    return problems, personal_hits, notes


def redact(paths: list[Path]) -> int:
    """Replace the home folder, user and computer names in these files; returns files changed."""
    personal, changed = _personal(), 0
    for path in paths:
        for f in _files(path):
            try:
                text = f.read_text()
            except (OSError, UnicodeDecodeError):
                continue
            new = text
            for _, rx, alias in personal:
                new = rx.sub(alias, new)
            if new != text:
                f.write_text(new)
                changed += 1
    return changed


# --------------------------------------------------------------------------
# The pull request

def _gh(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    res = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=300, cwd=cwd)
    if check and res.returncode != 0:
        raise EvalError(f"gh {' '.join(args[:2])}: {(res.stderr or res.stdout).strip()}")
    return res.stdout


def _row(path: Path) -> list[str]:
    info = _info(path)
    if path.is_file():
        res = [r for r in info.get("results") or [] if not r.get("error")]
        decode = [r["decode_tps"] for r in res if r.get("decode_tps")]
        wired = max((r.get("peak_wired_gb") or 0 for r in res), default=0)
        return [f"bench {info.get('profile', '?')}", f"{len(res)} sizes",
                f"decode {decode[0]:.1f}–{decode[-1]:.1f} tok/s" if decode else "", "",
                f"{wired:.1f}" if wired else ""]
    checks = info.get("checks") or []
    passed = sum(1 for c in checks if c.get("passed"))
    m = info.get("metrics") or {}
    hours = (m.get("seconds") or info.get("seconds") or 0) / 3600
    return [f"{info.get('problem', '?')} ({info.get('mode', '?')})", info.get("profile") or info.get("model", "?"),
            f"{info.get('status', '?')}, {passed}/{len(checks)} checks" if checks else info.get("status", "?"),
            f"{hours:.1f} h" if hours else "", f"{m['peak_wired_gb']:.1f}" if m.get("peak_wired_gb") else ""]


def pr_text(paths: list[Path]) -> tuple[str, str]:
    infos = [_info(p) for p in paths]
    machines = sorted({i.get("machine") or "" for i in infos} - {""})
    tags = sorted({i.get("machine_tag") or cfg.machine_tag_of(i.get("machine", "")) for i in infos})
    runs = sum(1 for p in paths if p.is_dir())
    benches = len(paths) - runs
    what = ", ".join(x for x in (f"{runs} run{'s' if runs != 1 else ''}" if runs else "",
                                 f"{benches} benchmark{'s' if benches != 1 else ''}" if benches else "") if x)
    title = f"Results from {', '.join(tags)}: {what}"
    versions = sorted({f"macOS {i['macos']}" for i in infos if i.get("macos")}
                      | {f"llama-server {i['llama_server']}" for i in infos if i.get("llama_server")}
                      | {f"bonsai {i['bonsai']}" for i in infos if i.get("bonsai")})
    lines = [f"Machine: {', '.join(machines) or 'unknown'}", ""]
    if versions:
        lines += [" · ".join(versions), ""]
    lines += ["| what | profile / sizes | result | time | wired GB |", "|---|---|---|---:|---:|"]
    lines += ["| " + " | ".join(_row(p)) + " |" for p in paths]
    lines += ["", "Shared with `bonsai eval share`. The files were checked for home folders, user and "
              "computer names and API keys."]
    return title, "\n".join(lines) + "\n"


def _url(repo: str) -> str:
    return f"https://github.com/{repo}.git"


def _commit(top: Path, paths: list[Path], base: str, message: str) -> str:
    """A commit of `paths` on top of `base`, made with a temporary index: the working
    copy, the real index and the current branch stay as they are."""
    # The files one by one, never a run's working copy (repo/), and none that .gitignore
    # keeps out: naming an ignored path makes `git add` fail.
    top = top.resolve()
    rels = [str(f.resolve().relative_to(top)) for p in paths for f in _files(p)]
    ignored = set(_git(top, "check-ignore", "--no-index", "--stdin", stdin="\n".join(rels) + "\n",
                       check=False).splitlines())
    rels = [r for r in rels if r not in ignored]
    if not rels:
        raise EvalError("nothing to add: every file of these runs is ignored by .gitignore")
    with tempfile.TemporaryDirectory() as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
        _git(top, "read-tree", base, env=env)
        _git(top, "add", "--pathspec-from-file=-", "--pathspec-file-nul", env=env, stdin="\0".join(rels))
        tree = _git(top, "write-tree", env=env).strip()
    if tree == _git(top, "rev-parse", f"{base}^{{tree}}").strip():
        raise EvalError("the repository already has all of these files")
    return _git(top, "commit-tree", tree, "-p", base, "-m", message).strip()


def share(root: Path, refs: list[str], dry_run: bool = False, assume_yes: bool = False,
          force: bool = False) -> int:
    top = _top(root)
    if refs:
        paths = _resolve(root, refs)
    else:
        paths = sorted((p for p in _unshared(root, top) if _info(p).get("status") in DONE),
                       key=lambda p: p.name, reverse=True)      # newest first, like every list of runs
    if not paths:
        ui.ok("nothing to share: every finished run and benchmark is in git already")
        ui.hint("name runs to share them anyway: bonsai eval share <run> …")
        return 0
    ui.title("eval share")
    rows = [[ui.accent(p.name)] + _row(p)[:4] for p in paths]
    ui.table(["", "what", "profile / sizes", "result", "time"], rows, align="lllll", indent=4)
    problems, mine, notes = check(paths)
    for n in notes:
        ui.warn(n)
    if mine:
        ui.warn(f"{len(mine)} line(s) name you or your Mac, for example:")
        for line in mine[:5]:
            ui.say(f"      {line}")
        if dry_run:
            ui.hint("sharing would offer to replace them with ~, <user> and <computer>")
        elif not ui.confirm("replace them with ~, <user> and <computer> in these files?", default=True,
                            assume_yes=assume_yes):
            problems += mine
        else:
            ui.ok(f"replaced in {redact(paths)} file(s)")
            problems += check(paths)[1]          # anything the replacement missed
    if problems:
        for p in problems[:30]:
            ui.warn(p)
        if len(problems) > 30:
            ui.warn(f"… and {len(problems) - 30} more")
        if not force:
            ui.fail("not shared: fix the lines above (edit the files, or `bonsai eval report <run>`)")
            ui.hint("or share anyway with --force, if those are not what they look like")
            return 1
    title, body = pr_text(paths)
    files = sum(len(_files(p)) for p in paths)
    if problems:   # --force
        ui.warn(f"shared with --force: {len(problems)} finding(s) above stay in the files")
    elif dry_run and mine:
        ui.ok(f"checked {files} file(s): no keys in the formats bonsai knows; the {len(mine)} line(s) "
              "naming you or your Mac would be replaced before sharing")
    else:
        ui.ok(f"checked {files} file(s): no keys in the formats bonsai knows, and no home folder, "
              "user or computer name")
    ui.hint("a pull request is public: anyone can read these files, including the agent's logs and code")
    if dry_run:
        ui.hint("dry run: nothing committed or pushed. The pull request would say:")
        ui.say("")
        ui.say(f"    {title}")
        for line in body.splitlines():
            ui.say(f"    {line}")
        return 0

    gh = shutil.which("gh")
    authed = bool(gh) and subprocess.run(["gh", "auth", "status"], capture_output=True).returncode == 0
    repo: dict = {}
    if authed:
        origin = _git(top, "remote", "get-url", "origin", check=False).strip()
        m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", origin)
        repo = json.loads(_gh("repo", "view", m.group(1) if m else UPSTREAM,
                              "--json", "nameWithOwner,parent,viewerPermission") or "{}")
        parent = repo.get("parent") or {}
        target = (f"{parent['owner']['login']}/{parent['name']}" if parent.get("name")
                  else repo.get("nameWithOwner") or UPSTREAM)
    else:
        parent, target = {}, UPSTREAM
    branch = f"results/{cfg.machine_tag()}-{datetime.now():%Y-%m-%d-%H%M}"
    if not ui.confirm(f"open a pull request on {target} with these {len(paths)} item(s)?", default=True,
                      assume_yes=assume_yes):
        return 1

    with ui.Spinner("fetching the default branch"):
        default = (_gh("repo", "view", target, "--json", "defaultBranchRef", "-q", ".defaultBranchRef.name")
                   .strip() if authed else "main") or "main"
        _git(top, "fetch", "--quiet", _url(target), default)
    commit = _commit(top, paths, "FETCH_HEAD", title + "\n\n" + body)

    if not authed:
        _git(top, "branch", "--force", branch, commit)
        ui.ok(f"committed to the local branch {branch} (your working copy is unchanged)")
        ui.hint("gh (GitHub's command line tool) is not installed or not signed in; to finish by hand:")
        ui.say(f"      git push <your fork> {branch}")
        ui.say(f"      then open https://github.com/{UPSTREAM}/compare and pick that branch")
        ui.hint("or install gh (brew install gh), run `gh auth login` and share again")
        return 0

    if repo.get("viewerPermission") in PUSH_ROLES and not parent.get("name"):
        push_to, owner = _url(target), target.split("/")[0]
    elif parent.get("name"):                          # this clone is already a fork
        push_to, owner = _url(repo["nameWithOwner"]), repo["nameWithOwner"].split("/")[0]
    else:
        with ui.Spinner("forking the repository"):
            _gh("repo", "fork", target, "--clone=false")
        owner = _gh("api", "user", "-q", ".login").strip()
        push_to = _url(f"{owner}/{target.split('/')[1]}")
    with ui.Spinner(f"pushing {branch}"):
        _git(top, "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential",
             "push", push_to, f"{commit}:refs/heads/{branch}")
    with ui.Spinner("opening the pull request"):
        url = _gh("pr", "create", "--repo", target, "--base", default, "--head", f"{owner}:{branch}",
                  "--title", title, "--body", body).strip()
    ui.ok(f"pull request: {url}")
    ui.hint("your working copy is unchanged; the files are on that branch. Thank you!")
    return 0
