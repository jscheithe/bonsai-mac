"""Kilo CLI integration: provider config, agent files, and the shared daemon.

* Providers go into ~/.config/kilo/config.json. Kilo merges that file with
  your own kilo.json/kilo.jsonc, so your file (and its comments) is never
  touched. Only the `provider.bonsai` key in config.json is managed here.
* The `bonsai-task` agent and `/bonsai-next` command are markdown files in
  ~/.config/kilo/agent and ~/.config/kilo/command.
* Task runs go through Kilo's built-in daemon (`kilo daemon`), so a TUI
  attached to the same daemon (`bonsai watch --tui`) shows them live.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from . import config as cfg
from . import server
from .config import Settings

MANAGED_FILES = {
    "agent/bonsai-task.md": "kilo-agent.md",
    "command/bonsai-next.md": "kilo-command.md",
}


class KiloError(RuntimeError):
    pass


def require_kilo() -> Path:
    kilo = cfg.find_kilo()
    if not kilo:
        raise KiloError("the Kilo CLI is not installed; run `npm install -g @kilocode/cli`")
    return kilo


# --------------------------------------------------------------------------
# Provider config

def provider_block(settings: Settings) -> dict:
    models = {}
    for p in settings.profiles.values():
        if p.weights.family != settings.model and not cfg.find_model(settings, p.model):
            continue     # another model, not downloaded: Kilo would offer what the server can't run
        models[p.model_id] = {
            "name": f"{p.weights.short} · {p.short} ({p.context // 1024}K, {p.kv} KV)",
            "tool_call": True,
            "reasoning": True,
            "limit": {"context": p.context, "output": p.output},
        }
    return {
        "npm": "@ai-sdk/openai-compatible",
        "name": "Bonsai (local)",
        "options": {
            "baseURL": f"{settings.base_url}/v1",
            "apiKey": server.api_key(),
            # A cold 128K prefill takes ~37 minutes on an M1 Pro.
            "timeout": 90 * 60 * 1000,
        },
        "models": models,
    }


def config_file() -> Path:
    return cfg.kilo_config_dir() / "config.json"


def _write_config(path: Path, data: dict) -> None:
    """Replace Kilo's config.json in one step, readable only by you (it holds the server's API key)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write(json.dumps(data, indent=2) + "\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def write_provider(settings: Settings) -> tuple[Path, bool]:
    """Add/refresh provider.bonsai in Kilo's config.json. Returns (path, changed)."""
    path = config_file()
    data: dict = {}
    if path.exists():
        try:
            data = json.loads(path.read_text() or "{}")
        except ValueError as exc:
            raise KiloError(f"{path} is not valid JSON ({exc}); fix or remove it and rerun setup")
        if not isinstance(data, dict):
            raise KiloError(f"{path} does not contain a JSON object")
    before = json.dumps(data, sort_keys=True)
    data.setdefault("$schema", "https://app.kilo.ai/config.json")
    providers = data.setdefault("provider", {})
    providers[cfg.KILO_PROVIDER] = provider_block(settings)
    changed = json.dumps(data, sort_keys=True) != before
    if changed:
        _write_config(path, data)
    return path, changed


def remove_integration() -> list[Path]:
    """Undo write_provider/install_agent_files. Returns what was changed or removed.
    Leaves everything else in Kilo's config alone, including the sandbox setting."""
    changed = []
    path = config_file()
    if path.exists():
        try:
            data = json.loads(path.read_text() or "{}")
        except ValueError:
            data = None
        if isinstance(data, dict) and cfg.KILO_PROVIDER in (data.get("provider") or {}):
            del data["provider"][cfg.KILO_PROVIDER]
            if not data["provider"]:
                del data["provider"]
            if set(data) <= {"$schema"}:
                path.unlink()            # nothing of the user's left in it
            else:
                _write_config(path, data)
            changed.append(path)
    for rel in MANAGED_FILES:
        f = cfg.kilo_config_dir() / rel
        if f.exists():
            f.unlink()
            changed.append(f)
    return changed


def provider_installed() -> bool:
    try:
        data = json.loads(config_file().read_text())
        return cfg.KILO_PROVIDER in (data.get("provider") or {})
    except (OSError, ValueError, AttributeError):
        return False


def install_agent_files(settings: Settings) -> list[tuple[Path, bool]]:
    """Write the agent and command files. Returns [(path, changed), …]."""
    from .harness import SCRATCH_ANY
    from .plan import TARGET_PCT

    task_model = settings.profile(settings.task_profile_for("kilo")).model_ref
    results = []
    for rel, source in MANAGED_FILES.items():
        target = cfg.kilo_config_dir() / rel
        text = (cfg.package_data(source).read_text()
                .replace("{{TASK_MODEL}}", task_model)
                .replace("{{TARGET_PCT}}", str(TARGET_PCT))
                .replace("{{SCRATCH_DIR}}", SCRATCH_ANY))
        changed = not target.exists() or target.read_text() != text
        if changed:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        results.append((target, changed))
    return results


def agent_installed() -> bool:
    return all((cfg.kilo_config_dir() / rel).exists() for rel in MANAGED_FILES)


# --------------------------------------------------------------------------
# Sandbox

USER_CONFIG_FILES = ("config.json", "kilo.json", "kilo.jsonc", "opencode.json", "opencode.jsonc")


def resolved_config(kilo: Path, directory: Path) -> dict | None:
    """The configuration Kilo would use in `directory` (`kilo debug config`); None if unreadable."""
    try:
        res = subprocess.run([str(kilo), "debug", "config"], cwd=str(directory), capture_output=True,
                             text=True, timeout=60)
        out = res.stdout
        data = json.loads(out[out.find("{"):])
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def sandbox_config(kilo: Path, directory: Path) -> dict | None:
    """The sandbox settings Kilo would use for `directory`. None if they cannot be read."""
    data = resolved_config(kilo, directory)
    if data is None:
        return None
    sb = data.get("sandbox")
    return sb if isinstance(sb, dict) else {}


def safety_snapshot(kilo: Path, directory: Path) -> dict | None:
    """The settings that keep an auto-approved session contained, as Kilo resolves them for
    `directory` (your config merged with the project's). None if they cannot be read.

    The project's own kilo.json is inside the project, so the agent can edit it; the
    runner compares this snapshot before every session."""
    data = resolved_config(kilo, directory)
    if data is None:
        return None
    sb = data.get("sandbox")
    return {"sandbox": sb if isinstance(sb, dict) else {}, "remote_control": bool(data.get("remote_control"))}


def remote_enabled(kilo: Path, directory: Path, data: dict | None = None) -> bool:
    """Kilo's remote mode (session relay to the Kilo app/web) switched on by config or env.
    `data`: the resolved config, if it was just read."""
    data = (data if data is not None else resolved_config(kilo, directory)) or {}
    return bool(data.get("remote_control")) or os.environ.get("KILO_REMOTE") not in (None, "", "0")


def enable_sandbox() -> Path:
    """Turn Kilo's sandbox on (writes, network deny) in the config.json bonsai manages."""
    path = config_file()
    data: dict = {}
    if path.exists():
        try:
            data = json.loads(path.read_text() or "{}")
        except ValueError as exc:
            raise KiloError(f"{path} is not valid JSON ({exc})")
    sb = data.setdefault("sandbox", {})
    sb["enabled"] = True
    sb["network"] = "deny"
    _write_config(path, data)
    return path


def config_mtime() -> float:
    newest = 0.0
    for name in USER_CONFIG_FILES:
        try:
            newest = max(newest, (cfg.kilo_config_dir() / name).stat().st_mtime)
        except OSError:
            pass
    return newest


# --------------------------------------------------------------------------
# Daemon

@dataclass
class Daemon:
    url: str
    username: str
    password: str
    started: float = 0.0   # epoch seconds

    @property
    def stale(self) -> bool:
        """Started before the Kilo config last changed: it may run with old (e.g. unsandboxed) settings."""
        return bool(self.started) and config_mtime() > self.started

    def env(self) -> dict:
        env = dict(os.environ)
        env["KILO_SERVER_PASSWORD"] = self.password
        env["KILO_SERVER_USERNAME"] = self.username
        return env


def _daemon_json(kilo: Path, action: str, timeout: float = 60) -> dict | None:
    try:
        res = subprocess.run([str(kilo), "daemon", action, "--json"], capture_output=True, text=True,
                             timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    out = res.stdout.strip()
    start = out.find("{")
    if start < 0:
        return None
    try:
        return json.loads(out[start:])
    except ValueError:
        return None


def _state_file() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return base / "kilo" / "daemon.json"


def daemon_status(kilo: Path | None = None) -> dict | None:
    kilo = kilo or cfg.find_kilo()
    if not kilo:
        return None
    return _daemon_json(kilo, "status", timeout=20)


def ensure_daemon(kilo: Path) -> Daemon | None:
    """Start (or reuse) Kilo's daemon. None if it cannot be started."""
    data = _daemon_json(kilo, "start")
    if not data:
        return None
    # The password is not printed; it lives in the daemon's state file.
    path = Path(data.get("file") or _state_file())
    try:
        state = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    url = state.get("url") or (data.get("state") or {}).get("url")
    if not url or not state.get("password"):
        return None
    started = 0.0
    try:
        from datetime import datetime
        started = datetime.fromisoformat(str(state.get("startedAt", "")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        pass
    return Daemon(url=url, username=state.get("username") or "kilo", password=state["password"], started=started)


def restart_daemon_if_running(kilo: Path) -> bool:
    """Reload config in a running daemon (it reads config only at start)."""
    status = daemon_status(kilo)
    if status and status.get("running"):
        _daemon_json(kilo, "restart")
        return True
    return False


def stop_daemon(kilo: Path) -> bool:
    """Stop Kilo's daemon if it runs; True if it did. Task runs start it again."""
    status = daemon_status(kilo)
    if not (status and status.get("running")):
        return False
    _daemon_json(kilo, "stop", timeout=30)
    after = daemon_status(kilo)
    return not (after and after.get("running"))


def abort_session(daemon: Daemon, session_id: str, directory: str) -> bool:
    """Stop a session running inside the daemon (best effort)."""
    import base64
    import urllib.error
    import urllib.parse
    import urllib.request
    url = (f"{daemon.url}/session/{urllib.parse.quote(session_id)}/abort?"
           + urllib.parse.urlencode({"directory": directory}))
    token = base64.b64encode(f"{daemon.username}:{daemon.password}".encode()).decode()
    req = urllib.request.Request(url, data=b"", method="POST", headers={"Authorization": f"Basic {token}"})
    try:
        with urllib.request.urlopen(req, timeout=5):
            return True
    except (OSError, urllib.error.URLError):
        return False


# --------------------------------------------------------------------------
# Models and sessions

MODELS_CACHE_SECONDS = 3600


def _models_cache() -> Path:
    return cfg.state_dir() / "kilo-models.json"


def list_models(kilo: Path, fresh: bool = False) -> set[str]:
    """All `provider/model` ids Kilo knows (empty if the list cannot be read).

    `kilo models` takes seconds (it starts Kilo and may refresh the provider catalogue), so
    the list is kept for an hour, and read again sooner when Kilo or its config changes."""
    try:
        key = [str(kilo), kilo.stat().st_mtime, config_mtime()]
    except OSError:
        key = None
    cache = _models_cache()
    if key and not fresh:
        try:
            data = json.loads(cache.read_text())
            if data.get("key") == key and time.time() - float(data.get("time", 0)) < MODELS_CACHE_SECONDS:
                return set(data["models"])
        except (OSError, ValueError, KeyError, TypeError):
            pass
    try:
        out = subprocess.run([str(kilo), "models"], capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    models = {line.strip() for line in out.splitlines() if re.fullmatch(r"[\w.@-]+/\S+", line.strip())}
    if key and models:
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"key": key, "time": time.time(), "models": sorted(models)}))
        except OSError:
            pass
    return models


RUNNING_STATUSES = {"busy", "running", "retry", "working", "streaming", "generating"}


@dataclass
class Session:
    id: str
    title: str
    status: str = ""          # "idle" when nothing runs in it

    @property
    def running(self) -> bool:
        """Only a status that says so counts: an unknown or missing one is not a reason to keep it."""
        return self.status.strip().lower() in RUNNING_STATUSES


def _status(value) -> str:
    """A session's status from `kilo session list --format json`: a word, or an object such as {"type": "idle"}."""
    if isinstance(value, dict):
        value = value.get("type") or value.get("status") or ""
    return str(value or "")


def parse_session_list(out: str) -> list[Session]:
    """`kilo session list` as JSON (a list of objects) or as its table:

        Session ID   Title   Status   Project   Updated
        ses_…        …       idle     /path     7:02 PM
    """
    text = out.strip()
    if text.startswith("["):
        try:
            rows = json.loads(text)
        except ValueError:
            rows = []
        return [Session(str(r.get("id")), str(r.get("title") or ""), _status(r.get("status")))
                for r in rows if isinstance(r, dict) and str(r.get("id", "")).startswith("ses_")]
    sessions = []
    for line in out.splitlines():
        cols = re.split(r"\s{2,}", line.strip())
        if len(cols) >= 3 and re.fullmatch(r"ses_\w+", cols[0]):
            sessions.append(Session(cols[0], cols[1], cols[2]))
    return sessions


def list_sessions(kilo: Path) -> list[Session] | None:
    """Every session Kilo has, in all projects. None if Kilo can't be asked."""
    for args in (["session", "list", "--all", "--format", "json"], ["session", "list", "--all"],
                 ["session", "list"]):
        try:
            res = subprocess.run([str(kilo), *args], capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
        if res.returncode == 0:
            return parse_session_list(res.stdout)
    return None


def delete_session(kilo: Path, session_id: str) -> bool:
    try:
        res = subprocess.run([str(kilo), "session", "delete", session_id], capture_output=True,
                             text=True, timeout=60)
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
