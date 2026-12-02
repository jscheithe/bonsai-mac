"""Small helpers about processes on this machine."""
from __future__ import annotations

import os
import subprocess

from . import config as cfg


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


def keep_awake() -> subprocess.Popen | None:
    """Prevent idle sleep while this process runs (macOS). Terminate the result when done."""
    if not cfg.is_mac():
        return None
    try:
        return subprocess.Popen(["caffeinate", "-i", "-m", "-w", str(os.getpid())],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None
