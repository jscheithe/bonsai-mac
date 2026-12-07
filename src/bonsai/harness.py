"""Harness selection: Kilo (the default) and Pi.

The task loop and eval runner only need two things from a harness: the command
to start a session, and a stream of events in the shape events.py understands.
Kilo already emits that shape. Pi's JSON mode is translated by PiAdapter below,
so the rest of bonsai (guards, statistics, logs, watch) stays harness-agnostic.

Pi sessions are deliberately lean: an agent directory inside the project's
.bonsai/ with a single local model, a small tool set, no MCP servers, extensions,
skills, prompt templates or project context files. The worker prompt is the same
one Kilo uses.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import config as cfg
from . import sandbox, server, ui

PI_TOOLS = "bash,read,grep,find,ls,edit,write"
PI_THINKING = ("off", "minimal", "low", "medium", "high", "xhigh", "max")
PI_SESSION_PREFIX = "bonsai-"
PI_STATE = Path(".bonsai") / "harness" / "pi"     # task sessions, in the project (`bonsai clean`)
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
# What a project's .git holds that git, run by bonsai or by you outside the sandbox,
# would execute. The agent may commit; it may not change these.
GIT_PROTECTED = (".git/config", ".git/hooks")


class HarnessError(RuntimeError):
    pass


def normalize(name: str | None) -> str:
    name = (name or cfg.DEFAULT_HARNESS).strip().lower()
    if name not in cfg.HARNESSES:
        raise HarnessError(f"unknown harness `{name}` (choose from: {', '.join(cfg.HARNESSES)})")
    return name


def find_pi() -> str | None:
    return shutil.which("pi")


def pi_version() -> str | None:
    try:
        return (Path.home() / ".pi/agent/install/current-version").read_text().strip() or None
    except OSError:
        exe = find_pi()
        if not exe:
            return None
        try:
            out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=10)
            return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr).strip() else None
        except (OSError, subprocess.SubprocessError):
            return None


def require_pi() -> str:
    exe = find_pi()
    if not exe:
        ui.fail("Pi is not installed")
        ui.hint("install it and put `pi` on PATH, or use the default harness (`--harness kilo`)")
        raise SystemExit(1)
    return exe


def config_root(project: Path) -> Path:
    """bonsai's Pi folders for one project, outside it: ~/.local/state/bonsai/pi/<name>-<hash>.

    Pi loads extensions, MCP servers, skills and a SYSTEM.md from its agent directory.
    Inside the project, a cloned repository could ship them and the agent could plant
    them for its next session; out here neither can, and bonsai rebuilds the folder
    before every start (reset_agent_dir)."""
    real = Path(os.path.realpath(project))
    key = hashlib.sha256(str(real).encode()).hexdigest()[:12]
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", real.name)[:40].strip("-.") or "project"
    return cfg.state_dir() / "pi" / f"{name}-{key}"


def agent_dir(project: Path, kind: str = "task") -> Path:
    """Pi's --agent-dir: models.json, settings.json, the worker prompt; Pi writes its
    auth store and locks here too."""
    return config_root(project) / kind


def session_dir(project: Path, kind: str = "task") -> Path:
    """Task sessions stay with the project (`bonsai clean` removes them); `bonsai code`
    keeps its sessions with its config, so `--continue` works and the project stays clean."""
    return project / PI_STATE / "sessions" if kind == "task" else agent_dir(project, kind) / "sessions"


def tmp_dir(project: Path, kind: str = "task") -> Path:
    return agent_dir(project, kind) / "tmp"


def _write(project: Path, path: Path, text: str) -> None:
    # Pi can write its agent directory: do not write through links planted there
    # (the same rule as plan.write_text_safe). The config root itself is not writable to it.
    from .plan import ensure_dir, open_for_write
    root = config_root(project)
    ensure_dir(root, path.parent)
    with open_for_write(path, root) as fh:
        fh.write(text)


def reset_agent_dir(project: Path, kind: str = "task") -> Path:
    """Empty Pi's agent directory except its sessions: whatever a session left there
    (an extension, a SYSTEM.md, a link) is gone before the next one starts."""
    from .plan import ensure_dir
    root = config_root(project)
    cfg.state_dir().mkdir(parents=True, exist_ok=True)
    ensure_dir(cfg.state_dir(), root)
    directory = agent_dir(project, kind)
    if directory.is_symlink():
        directory.unlink()
    ensure_dir(root, directory)
    for entry in os.scandir(directory):
        if entry.name == "sessions" and entry.is_dir(follow_symlinks=False):
            continue
        path = Path(entry.path)
        if entry.is_dir(follow_symlinks=False):
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                path.unlink()
            except OSError:
                pass
    return directory


def ensure_pi_config(project: Path, settings: cfg.Settings, target, worker_prompt: bool = True,
                     kind: str = "task") -> Path:
    """Rebuild Pi's agent directory for this project: one local model, lean settings and,
    for tasks, the worker prompt."""
    profile = target.profile
    if profile is None:
        raise HarnessError("the pi harness currently supports bonsai's local profiles only")
    reset_agent_dir(project, kind)
    base = f"{settings.base_url}/v1"
    models = {
        "$schema": "https://pi.dev/schemas/models.schema.json",
        "providers": {
            cfg.KILO_PROVIDER: {
                "baseUrl": base,
                "api": "openai-completions",
                "apiKey": "${BONSAI_PI_API_KEY}",
                "models": [{
                    "id": profile.model_id,
                    "name": profile.model_id,
                    "reasoning": True,
                    "contextWindow": profile.context,
                    "maxTokens": profile.output,
                    "samplingParams": {
                        "temperature": profile.temp,
                        "top_p": profile.top_p,
                        "top_k": profile.top_k,
                        "min_p": profile.min_p,
                        "presence_penalty": profile.presence_penalty,
                        "repeat_penalty": profile.repeat_penalty,
                    },
                }],
            },
        },
    }
    lean = {
        "$schema": "https://pi.dev/schemas/settings.schema.json",
        "quietStartup": True,
        "defaultTools": PI_TOOLS.split(","),
    }
    if kind == "task":
        lean["defaultProjectTrust"] = "never"
        lean["compaction"] = {"enabled": False}
    _write(project, agent_dir(project, kind) / "models.json", json.dumps(models, indent=2) + "\n")
    _write(project, agent_dir(project, kind) / "settings.json", json.dumps(lean, indent=2) + "\n")
    if kind == "task":
        _write(project, agent_dir(project, kind) / "APPEND_SYSTEM.md",
               worker_system_prompt(target) if worker_prompt else "")
    from .plan import ensure_dir
    ensure_dir(config_root(project), tmp_dir(project, kind))
    if kind == "task":
        ensure_dir(project, session_dir(project, kind))
    else:
        ensure_dir(config_root(project), session_dir(project, kind))
    return agent_dir(project, kind)


def worker_system_prompt(target) -> str:
    """The worker rules without the Markdown frontmatter, for Pi's APPEND_SYSTEM.md."""
    from .plan import TARGET_PCT
    text = cfg.package_data("kilo-agent.md").read_text()
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            text = text[end + 4:].lstrip("\n")
    return text.replace("{{TASK_MODEL}}", target.kilo_model).replace("{{TARGET_PCT}}", str(TARGET_PCT))


def session_id(n: int) -> str:
    return f"{PI_SESSION_PREFIX}{datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}-{n:02d}"


def _pi_paths() -> list[Path]:
    """Read-only paths Pi needs when $HOME is hidden by the sandbox.

    Besides its own install and Node runtime, the agent's `bonsai checkpoint`
    needs the bonsai package, its Python environment and its config.
    """
    home = Path.home()
    package = Path(__file__).resolve().parent
    # An editable install's .pth names the directory that *contains* the
    # package, and Python lists that entry to find it. The sandbox hides
    # $HOME, so the package's parent must be readable too; otherwise
    # `bonsai checkpoint` dies with ModuleNotFoundError.
    paths = [home / ".pi/agent/bin", home / ".pi/agent/install", home / ".local/share/pi-node",
             home / ".local/bin", package, package.parent,
             Path(sys.prefix), Path(sys.base_prefix), Path(sys.executable).resolve().parent,
             cfg.config_dir(), cfg.state_dir(), package / "data",
             home / ".gitconfig", home / ".config/git"]
    return [p for p in paths if p.exists()]


def sandbox_for(project: Path, settings: cfg.Settings, kind: str = "task") -> sandbox.Sandbox | None:
    """Best-effort fence for the whole Pi process.

    Pi has no sandbox of its own. On macOS we wrap the process in Seatbelt with
    writes only inside the project and the model server's localhost port open.
    Elsewhere there is no safe loopback-only fence, so callers must opt in with
    --unsafe-no-sandbox.
    """
    sb = sandbox.Sandbox(writable=[project, agent_dir(project, kind)], readable=_pi_paths(),
                         tmp=tmp_dir(project, kind),
                         # Loopback only: "*:<port>" would be that port on every host.
                         network=(f"localhost:{settings.port}",),
                         protected=[project / p for p in GIT_PROTECTED])
    return sb if sb.kind == "seatbelt" else None


def require_pi_sandbox(project: Path, settings: cfg.Settings, unsafe: bool = False,
                       quiet: bool = False, kind: str = "task") -> bool:
    sb = sandbox_for(project, settings, kind)
    if sb is not None:
        try:
            probe = subprocess.run(sb.wrap(["/usr/bin/true"]), capture_output=True, text=True, timeout=15)
            error = "" if probe.returncode == 0 else (probe.stderr or probe.stdout).strip()
        except (OSError, subprocess.SubprocessError) as exc:
            error = str(exc)
        if not error:
            if not quiet:
                ui.ok("Pi sandbox on: writes only inside the project, network only to the local model")
            return True
        if not unsafe:
            ui.fail(f"Pi's sandbox could not start: {ui.shorten(error, 100)}")
            ui.hint("run bonsai from a normal terminal (not inside another sandbox), in a VM, or "
                    "use --unsafe-no-sandbox")
            return False
        if not quiet:
            ui.warn("Pi's sandbox could not start; running without it (--unsafe-no-sandbox)")
        return True
    if unsafe:
        if not quiet:
            ui.warn("no Pi sandbox available here; running anyway (--unsafe-no-sandbox)")
        return True
    ui.fail("Pi has no sandbox this system can use (Seatbelt on macOS with loopback only)")
    ui.hint("bonsai approves every action automatically; without the fence Pi has full access")
    ui.hint("run in a VM or a throwaway account and add --unsafe-no-sandbox to continue")
    return False


def build_argv(project: Path, settings: cfg.Settings, target, variant: str, title: str,
               sid: str, message: str, *, worker_prompt: bool = True,
               unsafe: bool = False) -> tuple[list[str], dict, Path, sandbox.Sandbox | None]:
    """(argv, env, cwd, sandbox) for one Pi session."""
    exe = str(Path(require_pi()).resolve())
    profile = target.profile
    if profile is None:
        raise HarnessError("the pi harness currently supports bonsai's local profiles only")
    ensure_pi_config(project, settings, target, worker_prompt=worker_prompt)
    argv = [exe, "--mode", "json", "--offline", "--no-approve",
            "--no-extensions", "--no-mcp", "--no-skills", "--no-prompt-templates",
            "--no-context-files", "--tools", PI_TOOLS,
            "--agent-dir", str(agent_dir(project)),
            "--session-dir", str(session_dir(project)),
            "--session-id", sid,
            "--name", title[:100],
            "--model", target.kilo_model,
            "--thinking", variant if variant in PI_THINKING else "high"]
    argv.append(message)
    env = sandbox.check_env()
    cache = tmp_dir(project) / "cache"
    env.update({"BONSAI_PI_API_KEY": server.api_key(), "TMPDIR": str(tmp_dir(project)),
                "XDG_CACHE_HOME": str(cache), "NODE_COMPILE_CACHE": str(cache / "node"),
                "PYTHONDONTWRITEBYTECODE": "1", "PI_OFFLINE": "1"})
    sb = None if unsafe else sandbox_for(project, settings)
    if sb is not None:
        argv = sb.wrap(argv)
    elif not unsafe:
        raise HarnessError("no Pi sandbox available; run with --unsafe-no-sandbox in a VM or throwaway account")
    return argv, env, project, sb


def code_argv(project: Path, settings: cfg.Settings, target, variant: str = "high",
              *, unsafe: bool = False, extra: list[str] | None = None) -> tuple[list[str], dict, Path]:
    """(argv, env, cwd) for Pi's interactive TUI on a local profile. Its own config dir
    (`pi-code`) keeps the task worker's models/settings/prompt untouched."""
    exe = str(Path(require_pi()).resolve())
    if target.profile is None:
        raise HarnessError("the pi harness currently supports bonsai's local profiles only")
    ensure_pi_config(project, settings, target, worker_prompt=False, kind="code")
    argv = [exe, "--offline",
            "--agent-dir", str(agent_dir(project, "code")),
            "--session-dir", str(session_dir(project, "code")),
            "--model", target.kilo_model,
            "--thinking", variant if variant in PI_THINKING else "high",
            *(extra or [])]
    env = sandbox.check_env()
    tmp = tmp_dir(project, "code")
    cache = tmp / "cache"
    env.update({"BONSAI_PI_API_KEY": server.api_key(), "TMPDIR": str(tmp),
                "XDG_CACHE_HOME": str(cache), "NODE_COMPILE_CACHE": str(cache / "node"),
                "PYTHONDONTWRITEBYTECODE": "1", "PI_OFFLINE": "1"})
    sb = None if unsafe else sandbox_for(project, settings, kind="code")
    if sb is not None:
        argv = sb.wrap(argv)
    elif not unsafe:
        raise HarnessError("no Pi sandbox available; run with --unsafe-no-sandbox in a VM or throwaway account")
    return argv, env, project


def delete_session(project: Path, sid: str) -> bool:
    """Remove a session's JSONL files. True if at least one was removed. The id comes
    from logs the agent can write, so it must look like one (no globs, no `..`)."""
    if not sid or not SESSION_ID.fullmatch(sid) or ".." in sid:
        return False
    root = session_dir(project)
    found = False
    try:
        for p in root.rglob(f"*{sid}*.jsonl"):
            try:
                p.unlink()
                found = True
            except OSError:
                pass
    except OSError:
        pass
    return found


# --------------------------------------------------------------------------
# Pi JSON events -> the Kilo-shaped events the rest of bonsai reads

class PiAdapter:
    """Translate Pi's JSON mode into Kilo-like step_finish/tool_use/text events."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._assistant_start: float | None = None
        self._first_token: float | None = None
        self._tool_calls: dict[str, tuple[str, dict]] = {}

    def feed(self, ev: dict) -> list[dict]:
        kind = ev.get("type")
        if kind == "session":
            return [{"type": "session", "sessionID": ev.get("id"),
                     "timestamp": _iso_ms(ev.get("timestamp"))}]
        if kind == "message_start":
            msg = ev.get("message") or {}
            if msg.get("role") == "assistant":
                self._assistant_start = self._clock()
                self._first_token = None
            return []
        if kind == "message_update":
            # Pi's assistant message timestamp stays at the start, so measure
            # decode speed from the first streamed token to the message end.
            if self._first_token is None:
                delta = (ev.get("assistantMessageEvent") or {}).get("type") or ""
                if str(delta).endswith("_delta"):
                    self._first_token = self._clock()
            return []
        if kind == "message_end":
            msg = ev.get("message") or {}
            if msg.get("role") != "assistant":
                return []
            return self._assistant(msg)
        if kind in ("tool_execution_start", "tool_execution_update"):
            # tool_execution_end has the result but not the arguments.
            call_id = str(ev.get("toolCallId") or "")
            if call_id and call_id not in self._tool_calls:
                args = ev.get("args") if isinstance(ev.get("args"), dict) else {}
                self._tool_calls[call_id] = (ev.get("toolName") or "?", args)
            return []
        if kind == "tool_execution_end":
            return [self._tool(ev)]
        if kind == "compaction_end":
            if ev.get("result"):
                return [{"type": "text", "part": {"type": "compaction"},
                         "timestamp": _ms(ev.get("timestamp"))}]
            if ev.get("errorMessage"):
                return [_error(ev["errorMessage"], ev.get("timestamp"))]
            return []
        if kind == "auto_retry_end" and ev.get("success") is False:
            return [_error(ev.get("finalError") or "the request failed after retries", ev.get("timestamp"))]
        return []

    def _assistant(self, msg: dict) -> list[dict]:
        ts = _ms(msg.get("timestamp"))
        out = []
        for block in msg.get("content") or []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text" and block.get("text"):
                out.append({"type": "text", "part": {"type": "text", "text": block["text"]},
                            "timestamp": ts})
            elif block.get("type") == "thinking" and block.get("thinking"):
                out.append({"type": "reasoning", "part": {"type": "reasoning", "text": block["thinking"]},
                            "timestamp": ts})
        usage = msg.get("usage") or {}
        input_tokens = int(usage.get("input") or 0)
        output_tokens = int(usage.get("output") or 0)
        cache = int(usage.get("cacheRead") or 0) + int(usage.get("cacheWrite") or 0)
        total = int(usage.get("totalTokens") or (input_tokens + cache + output_tokens))
        generation = 0.0
        ended = self._clock()
        started = self._first_token if self._first_token is not None else self._assistant_start
        if started is not None and ended > started and output_tokens:
            generation = output_tokens / (ended - started)
        self._assistant_start = None
        self._first_token = None
        cost = (usage.get("cost") or {}).get("total") or 0
        out.append({"type": "step_finish", "timestamp": ts, "part": {
            "tokens": {"total": total, "input": input_tokens, "output": output_tokens,
                       "cache": {"read": int(usage.get("cacheRead") or 0),
                                 "write": int(usage.get("cacheWrite") or 0)}},
            "cost": cost, "metrics": {"generation": round(generation, 2)}}})
        reason = msg.get("stopReason")
        if reason in ("error", "aborted"):
            out.append(_error(msg.get("errorMessage") or reason, ts))
        return out

    def _tool(self, ev: dict) -> dict:
        call_id = str(ev.get("toolCallId") or "")
        started_name, started_args = self._tool_calls.pop(call_id, (None, {}))
        raw_name = ev.get("toolName") or started_name or "?"
        name = _tool_name(raw_name)
        args = ev.get("args") if isinstance(ev.get("args"), dict) else started_args
        result = ev.get("result") or {}
        content = result.get("content") if isinstance(result, dict) else None
        output = ""
        if isinstance(content, list):
            output = "\n".join(str(b.get("text") or "") for b in content if isinstance(b, dict))
        elif content:
            output = str(content)
        details = result.get("details") if isinstance(result, dict) else None
        structured = result.get("structuredContent") if isinstance(result, dict) else None
        meta = {}
        code = None
        if isinstance(structured, dict) and "exit_code" in structured:
            code = structured.get("exit_code")
        elif isinstance(details, dict) and "exitCode" in details:
            code = details.get("exitCode")
        try:
            if code is not None:
                meta["exit"] = int(code)
        except (TypeError, ValueError):
            pass
        if isinstance(details, dict):
            diff = details.get("diff") or details.get("patch")
            if diff:
                meta["diff"] = str(diff)
        try:
            if ev.get("durationMs") is not None:
                meta["duration_ms"] = max(0, int(ev["durationMs"]))
        except (TypeError, ValueError):
            pass
        state = {"status": "error" if ev.get("isError") else "completed",
                 "input": _tool_input(name, args),
                 "output": output,
                 "metadata": meta}
        if ev.get("isError"):
            first = next((l for l in output.splitlines() if l.strip()), "failed")
            state["error"] = first
        return {"type": "tool_use", "timestamp": _ms(ev.get("timestamp")),
                "part": {"tool": name, "state": state}}


def _tool_name(name: str) -> str:
    return {"find": "glob", "ls": "list"}.get(name, name)


def _tool_input(name: str, args: dict) -> dict:
    path = args.get("path") or args.get("file_path") or args.get("filePath")
    if name in ("read", "edit", "write") and path:
        out = dict(args)
        out["filePath"] = path
        return out
    if name == "glob":
        return {"pattern": args.get("pattern") or args.get("glob") or "",
                "path": path or args.get("path")}
    if name == "list":
        return {"path": path or "."}
    return args


def _error(message, timestamp=None) -> dict:
    return {"type": "error", "timestamp": _ms(timestamp) if timestamp else int(time.time() * 1000),
            "error": {"data": {"message": str(message)}}}


def _ms(value) -> int:
    if isinstance(value, (int, float)):
        return int(value)
    return int(time.time() * 1000)


def _iso_ms(value) -> int | None:
    if not value:
        return None
    try:
        return int(datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return None
