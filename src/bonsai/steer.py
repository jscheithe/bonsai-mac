"""`bonsai steer`: tell the agent of a running Pi session something, from any terminal.

Pi runs task and eval sessions in RPC mode (harness.build_argv), which takes a
`steer` command while the agent works: Pi delivers the message after the tool
calls of the current step, before the model's next request. `bonsai steer`
appends the message to an inbox for the project; the runner (session.run_session)
takes it from there within a fraction of a second and hands it to Pi. A message
that arrives between sessions goes to the next one.

The inbox lives in bonsai's state folder, not in the project, so the agent
can't steer itself. Kilo sessions are steered by typing into `bonsai watch --tui`.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

from . import config as cfg

MAX_CHARS = 4000     # a steering message is a nudge, not a new task description


def inbox(project: Path) -> Path:
    real = os.path.realpath(project)
    return cfg.state_dir() / "steer" / (hashlib.sha256(real.encode()).hexdigest()[:16] + ".jsonl")


def send(project: Path, message: str) -> Path:
    """Queue `message` for the agent working in `project`."""
    return put(inbox(project), message)


def put(path: Path, message: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    record = {"message": message[:MAX_CHARS], "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return path


def take(path: Path) -> list[str]:
    """The messages waiting in an inbox; they are removed. Renaming first means a message
    written meanwhile lands in a new inbox instead of being lost."""
    if not path.exists():
        return []
    taken = path.with_suffix(f".taken-{os.getpid()}")
    try:
        os.replace(path, taken)
    except OSError:
        return []
    out = []
    try:
        for line in taken.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                msg = str(json.loads(line).get("message") or "").strip()
            except (ValueError, AttributeError):
                continue
            if msg:
                out.append(msg)
    finally:
        try:
            taken.unlink()
        except OSError:
            pass
    return out


def clear(project: Path) -> None:
    """Drop messages nobody took (the run that was meant to read them is over)."""
    try:
        inbox(project).unlink()
    except OSError:
        pass
