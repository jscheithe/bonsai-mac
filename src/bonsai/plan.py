"""The durable plan in <project>/.bonsai/.

state.json is the source of truth. The agent edits it (mostly through
`bonsai checkpoint`); the runner only reads it, picks the next task itself,
and normalises `status`/`next_task_id` between sessions so a forgetful agent
cannot stall the loop or mislabel the next session.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import gitsafe

TARGET_PCT = 10   # target share of the conversation budget per task
MAX_PCT = 20      # hard ceiling: the runner warns above this
CHECKPOINT_TOOL_CALLS = 25

STATUSES = ("pending", "in_progress", "done", "blocked")


class PlanError(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _printable(value) -> str:
    """The agent writes state.json; its strings are printed in the runner's terminal."""
    return re.sub("[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", " ", str(value))


# What the agent writes when it has nothing to list: '--files "none"', '--done "[]"'
_EMPTY_ITEMS = {"[]", "none", "(none)", "n/a", "-", "nothing", "\"\"", "''"}


def _split(value: str) -> list[str]:
    items = [x.strip() for x in re.split(r"[;,]", value or "") if x.strip()]
    return [x for x in items if x.lower() not in _EMPTY_ITEMS]


# --------------------------------------------------------------------------
# Writing where the agent can write too
#
# The agent can create anything inside the project, symlinks included, and its
# background processes may keep running while bonsai works. bonsai writes into
# `.bonsai/` from outside the sandbox, so a planted link such as
# `.bonsai/logs -> ~/Library` would let it write where the agent cannot. Every
# write below walks from the project folder down one directory at a time with
# O_NOFOLLOW and then works relative to that open directory, so a link swapped
# in between a check and the write cannot redirect it.

_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_DIR_FLAGS = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | _NOFOLLOW | getattr(os, "O_CLOEXEC", 0)


def _link_error(path: Path) -> PlanError:
    return PlanError(f"{path} is a symbolic link; bonsai does not write through links in .bonsai/")


def open_dir(root: Path, directory: Path, create: bool = False) -> int:
    """A descriptor for `directory`, reached from `root` (trusted) without following links.
    With `create`, missing folders on the way are made. Raises PlanError for a link."""
    root, directory = Path(root), Path(directory)
    if create:
        root.mkdir(parents=True, exist_ok=True)
    fd = os.open(root, _DIR_FLAGS & ~_NOFOLLOW)
    cur = root
    try:
        for part in directory.relative_to(root).parts:
            cur = cur / part
            if create:
                try:
                    os.mkdir(part, 0o755, dir_fd=fd)
                except FileExistsError:
                    pass
            try:
                child = os.open(part, _DIR_FLAGS, dir_fd=fd)
            except OSError:
                if os.path.islink(cur):
                    raise _link_error(cur) from None
                raise
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def check_dirs(root: Path, directory: Path) -> None:
    """Raise PlanError unless every folder from `root` down to `directory` is a real folder."""
    try:
        os.close(open_dir(root, directory))
    except FileNotFoundError:
        pass


def ensure_dir(root: Path, directory: Path) -> None:
    """mkdir -p below `root`, never through a link."""
    os.close(open_dir(root, directory, create=True))


def open_for_write(path: Path, root: Path, append: bool = False, encoding: str = "utf-8"):
    """Open a file under `root` for writing without following links the agent may have planted.

    Refuses a symlink anywhere below `root` and a file with more than one hard link
    (it could be another name for a file outside the project). Truncates only after
    those checks.
    """
    path = Path(path)
    dfd = open_dir(root, path.parent)
    try:
        flags = os.O_WRONLY | os.O_CREAT | _NOFOLLOW | getattr(os, "O_CLOEXEC", 0) | (os.O_APPEND if append else 0)
        try:
            fd = os.open(path.name, flags, 0o644, dir_fd=dfd)
        except OSError:
            if path.is_symlink():
                raise _link_error(path) from None
            raise
    finally:
        os.close(dfd)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
            raise PlanError(f"{path} is not a plain file (hard link or special file); refusing to write it")
        if not append:
            os.ftruncate(fd, 0)
        return os.fdopen(fd, "a" if append else "w", encoding=encoding)
    except BaseException:
        os.close(fd)
        raise


def write_text_safe(path: Path, root: Path, text: str) -> None:
    with open_for_write(path, root) as fh:
        fh.write(text)


def write_json_atomic(path: Path, data, root: Path) -> None:
    """Replace `path` (below `root`) in one step: a reader never sees half a file."""
    path = Path(path)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    dfd = open_dir(root, path.parent)
    tmp = f".tmp.{path.name}.{os.urandom(4).hex()}"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _NOFOLLOW, 0o644, dir_fd=dfd)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.replace(tmp, path.name, src_dir_fd=dfd, dst_dir_fd=dfd)
        except BaseException:
            try:
                os.unlink(tmp, dir_fd=dfd)
            except OSError:
                pass
            raise
    finally:
        os.close(dfd)


T0 = {
    "id": "T0",
    "title": "Break the goal into small tasks",
    "status": "pending",
    "effort": "small",
    "estimate_pct": 5,
    "estimate": "planning only; no source edits",
    "files": [],
    "read_files": [],
    "read_ranges": [],
    "verify": "true",
    "progress": None,
}

PLAN_TEMPLATE = """# Plan

Goal:
{goal}

Status: pending
Next: T0 - Break the goal into small tasks

## Acceptance criteria
- (T0: derive these from the goal)

## Tasks
- [ ] T0 - Break the goal into small tasks (planning only)

## Policy
- One task per session. Target <= {target}% of the context window per task, never more than {ceiling}%.
- One task: one function, one test group or one fix, ~10-40 minutes. Size the plan to the goal (one function with tests: 2-4 tasks).
- A task's verify runs what it changed: a task that implements code adds a first test of it (a smoke test is enough).
- Tests run in the task that writes them: register new tests with the runner in that same task.
- Checkpoint with `bonsai checkpoint` after each unit of work and before stopping.

## Handoff
- Read ranges: (none)
- Last evidence: (none)
- Open questions: (none)
"""


@dataclass
class Task:
    id: str
    title: str
    status: str
    effort: str
    estimate_pct: int | None
    read_files: list
    raw: dict


class Plan:
    def __init__(self, project: Path):
        self.project = Path(project).resolve()
        self.dir = self.project / ".bonsai"
        self.state_path = self.dir / "state.json"
        self.plan_path = self.dir / "PLAN.md"
        self.journal_path = self.dir / "JOURNAL.jsonl"
        self.logs = self.dir / "logs"
        self.lock_path = self.dir / "lock"

    # ------------------------------------------------------------ lifecycle
    def exists(self) -> bool:
        return self.state_path.exists()

    def check_links(self) -> None:
        """PlanError if `.bonsai/` or its logs folder is a symlink (see open_dir)."""
        check_dirs(self.project, self.logs)

    def create(self, goal: str) -> None:
        ensure_dir(self.project, self.dir)
        state = {
            "goal": goal,
            "status": "pending",
            "next_task_id": "T0",
            "created": now(),
            "policy": {"target_pct": TARGET_PCT, "max_pct": MAX_PCT,
                       "checkpoint_tool_calls": CHECKPOINT_TOOL_CALLS},
            "tasks": [dict(T0)],
            "last_result": None,
        }
        write_json_atomic(self.state_path, state, self.project)
        write_text_safe(self.plan_path, self.project,
                        PLAN_TEMPLATE.format(goal=goal.strip(), target=TARGET_PCT, ceiling=MAX_PCT))
        write_text_safe(self.journal_path, self.project, "")
        self.ensure_gitignore()

    def ensure_gitignore(self) -> None:
        """Keep logs and the lock out of the project's git history."""
        ensure_dir(self.project, self.dir)
        gi = self.dir / ".gitignore"
        if not gi.exists() and not gi.is_symlink():
            write_text_safe(gi, self.project, "logs/\nlock\narchive/\n")

    def archive(self) -> Path:
        """Move the current plan aside (for `bonsai task --new`)."""
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = self.dir / "archive" / stamp
        src_fd = open_dir(self.project, self.dir)
        try:
            dest_fd = open_dir(self.project, dest, create=True)
            try:
                for p in (self.state_path, self.plan_path, self.journal_path, self.logs):
                    try:
                        os.rename(p.name, p.name, src_dir_fd=src_fd, dst_dir_fd=dest_fd)
                    except FileNotFoundError:
                        pass
            finally:
                os.close(dest_fd)
        finally:
            os.close(src_fd)
        return dest

    # ------------------------------------------------------------ reading
    def load(self) -> dict:
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise PlanError(f"no plan in {self.dir}") from None
        except ValueError as exc:
            raise PlanError(f"{self.state_path} is not valid JSON: {exc}") from None
        if not isinstance(data, dict) or not isinstance(data.get("tasks", []), list):
            raise PlanError(f"{self.state_path} has an unexpected shape")
        return data

    @staticmethod
    def tasks(state: dict) -> list[Task]:
        out = []
        for raw in state.get("tasks") or []:
            if not isinstance(raw, dict):
                continue
            est = raw.get("estimate_pct")
            out.append(Task(
                id=_printable(raw.get("id", "?")).strip() or "?",
                title=" ".join(_printable(raw.get("title") or "").split()),
                status=str(raw.get("status") or "pending"),
                effort=str(raw.get("effort") or ""),
                estimate_pct=int(est) if isinstance(est, (int, float)) else None,
                read_files=list(raw.get("read_files") or []),
                raw=raw,
            ))
        return out

    @classmethod
    def next_task(cls, state: dict) -> Task | None:
        """The task the next session works on: in_progress first, then the first pending.

        An in_progress task whose checkpoint names another unfinished task as
        its next step ("T4b: fix the tests") hands over to that task: it waits for it. Without
        this, json-patch 2026-12-18-0234 deadlocked: the re-plan kept T4 (verify `make test`)
        and moved the fix for its failing tests to T4b, and the next two sessions on T4
        would not do T4b's work, could not mark T4 done, and changed nothing."""
        tasks = cls.tasks(state)
        for t in tasks:
            if t.status == "in_progress":
                return cls._handoff(t, tasks) or t
        for t in tasks:
            if t.status == "pending":
                return t
        return None

    @staticmethod
    def _handoff(task: Task, tasks: list[Task]) -> Task | None:
        """The unfinished task that `task`'s next action starts with, if any."""
        nxt = str(task.raw.get("next_action") or (task.raw.get("progress") or {}).get("next_action") or "")
        m = re.match(r"\s*([A-Za-z]+\d+[a-z]*)\b", nxt)
        if not m or m.group(1) == task.id:
            return None
        return next((t for t in tasks if t.id == m.group(1) and t.status in ("pending", "in_progress")), None)

    @classmethod
    def overall_status(cls, state: dict) -> str:
        tasks = cls.tasks(state)
        if state.get("status") == "blocked" or any(t.status == "blocked" for t in tasks):
            return "blocked"
        if tasks and all(t.status == "done" for t in tasks):
            return "done"
        if any(t.status in ("done", "in_progress") for t in tasks):
            return "in_progress"
        return "pending"

    @classmethod
    def counts(cls, state: dict) -> tuple[int, int]:
        tasks = cls.tasks(state)
        return sum(t.status == "done" for t in tasks), len(tasks)

    def normalize(self) -> dict:
        """Fix `status` and `next_task_id` from the task list. Returns the state."""
        state = self.load()
        nxt = self.next_task(state)
        want_status = self.overall_status(state)
        want_next = nxt.id if nxt else None
        if state.get("status") != want_status or state.get("next_task_id") != want_next:
            state["status"] = want_status
            state["next_task_id"] = want_next
            write_json_atomic(self.state_path, state, self.project)
        return state

    def fingerprint(self) -> str:
        """Changes whenever the plan, journal, working tree or commit changes (stall detection).

        The commit counts because `bonsai task --commit` commits each session's work before
        the stall check, which leaves `git status` clean: without HEAD, two sessions that
        only changed code looked like no progress (json-patch, 2026-12-13-2327)."""
        h = hashlib.sha256()
        for p in (self.state_path, self.plan_path, self.journal_path):
            try:
                h.update(p.read_bytes())
            except OSError:
                pass
        for args in (("rev-parse", "-q", "--verify", "HEAD"), ("status", "--porcelain")):
            try:
                h.update(gitsafe.run(self.project, *args, timeout=30).stdout.encode())
            except (OSError, subprocess.SubprocessError):
                pass
        return h.hexdigest()

    # ------------------------------------------------------------ checkpoint
    def checkpoint(self, task_id: str = "", next_action: str = "", done: str = "", remaining: str = "",
                   files: str = "", command: str = "", result: str = "", read_ranges: str = "",
                   status: str = "in_progress") -> str:
        """Record progress for a task (used by the agent via `bonsai checkpoint`)."""
        if status not in STATUSES:
            raise PlanError(f"status must be one of {', '.join(STATUSES)}")
        state = self.load()
        tasks = state.get("tasks") or []
        if not task_id:
            nxt = self.next_task(state)
            task_id = nxt.id if nxt else ""
        task = next((t for t in tasks if isinstance(t, dict) and str(t.get("id")) == task_id), None)
        if task is None:
            raise PlanError(f"task {task_id or '?'} not found in {self.state_path}")
        if status == "in_progress" and not (next_action or task.get("next_action")):
            raise PlanError("--next is required while a task is in progress")

        event = {
            "event": {"done": "task_done", "blocked": "task_blocked"}.get(status, "progress"),
            "task_id": task_id,
            "status": status,
            "time": now(),
            "next_action": next_action or "",
            "done": _split(done),
            "remaining": _split(remaining),
            "files_changed": _split(files),
            "last_command": command,
            "result": result,
            "read_ranges": _split(read_ranges),
        }
        with open_for_write(self.journal_path, self.project, append=True) as fh:
            fh.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")

        task["status"] = status
        if status == "done":
            task["progress"] = None
            task.pop("next_action", None)
            if command or result:
                task["evidence"] = {"command": command, "result": result, "time": event["time"]}
        else:
            task["progress"] = {k: event[k] for k in ("time", "done", "remaining", "files_changed",
                                                     "last_command", "result", "next_action",
                                                     "read_ranges")}
            if next_action:
                task["next_action"] = next_action
        if event["read_ranges"]:
            task["read_ranges"] = event["read_ranges"]
        if result:
            state["last_result"] = result
        if status == "blocked":
            state["status"] = "blocked"
        nxt = self.next_task(state)
        state["next_task_id"] = nxt.id if nxt else None
        if status != "blocked":
            state["status"] = self.overall_status(state)
        write_json_atomic(self.state_path, state, self.project)
        self._update_plan_md(state)

        if status == "done":
            following = f" The supervisor starts {nxt.id} in a fresh session." if nxt else " The plan is complete."
            return (f"{task_id} is done.{following} STOP NOW: do not start another task; end your turn "
                    "with the task id, evidence and files changed.")
        if status == "blocked":
            return f"{task_id} is blocked: {result or next_action}. STOP NOW and end your turn."
        return f"checkpoint {task_id}: {next_action or task.get('next_action')}"

    def _update_plan_md(self, state: dict) -> None:
        """Keep the `Status:` / `Next:` lines and task checkboxes in PLAN.md current."""
        try:
            text = self.plan_path.read_text(encoding="utf-8")
        except OSError:
            return
        nxt = self.next_task(state)
        nxt_line = f"Next: {nxt.id} - {nxt.title}" if nxt else "Next: (none)"
        text = re.sub(r"(?m)^Status:.*$", f"Status: {state.get('status')}", text, count=1)
        text = re.sub(r"(?m)^Next:.*$", nxt_line, text, count=1)
        for t in self.tasks(state):
            box = "x" if t.status == "done" else ("!" if t.status == "blocked" else " ")
            text = re.sub(rf"(?m)^(\s*- )\[[ xX!~]\]( {re.escape(t.id)}\b)", rf"\g<1>[{box}]\g<2>", text)
        write_text_safe(self.plan_path, self.project, text)

    # ------------------------------------------------------------ lock
    def lock_owner(self) -> int | None:
        """PID of a live runner holding the lock, else None (stale locks are ignored)."""
        try:
            pid = int(self.lock_path.read_text().strip() or 0)
        except (OSError, ValueError):
            return None
        return pid if pid > 0 and pid_alive(pid) else None

    def acquire_lock(self) -> None:
        dfd = open_dir(self.project, self.dir, create=True)
        try:
            for attempt in (1, 2):
                try:
                    fd = os.open(self.lock_path.name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | _NOFOLLOW, 0o644,
                                 dir_fd=dfd)
                    break
                except FileExistsError:
                    owner = self.lock_owner()
                    if owner and owner != os.getpid():
                        raise PlanError(f"a task runner is already working on this project (pid {owner})") from None
                    if attempt == 2:
                        raise PlanError(f"could not take the lock {self.lock_path}") from None
                    os.unlink(self.lock_path.name, dir_fd=dfd)      # stale: its runner is gone
        finally:
            os.close(dfd)
        with os.fdopen(fd, "w") as fh:
            fh.write(str(os.getpid()))

    def release_lock(self) -> None:
        if self.lock_owner() not in (None, os.getpid()):
            return
        try:
            dfd = open_dir(self.project, self.dir)
        except (OSError, PlanError):
            return
        try:
            os.unlink(self.lock_path.name, dir_fd=dfd)
        except OSError:
            pass
        finally:
            os.close(dfd)


def pid_alive(pid: int) -> bool:
    """Is a process with this pid running (perhaps another user's)?"""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
