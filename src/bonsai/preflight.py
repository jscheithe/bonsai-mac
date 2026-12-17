"""What every run checks and prepares before its first session.

Shared by `bonsai code`, `bonsai task`, eval runs and suites: the harness is set
up (harness.py), its sandbox holds, the target model is known, and for a local profile the model
server runs, serves that profile and has it loaded. When the model can't load,
explain_server_failure() shows why, as far as bonsai can tell.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from . import config as cfg
from . import kilo, runners, server, ui
from .config import Profile, Settings

@dataclass
class Target:
    """What a run talks to: a local bonsai profile, or any other model configured in Kilo."""
    model_ref: str                # provider/model as the harness names it, e.g. bonsai/bonsai-qwen4-fast
    name: str                     # the profile's full name (qwen4-fast), or provider/model
    label: str                    # the model in the banner: "Qwen4 35B-A3B · UD-IQ2_XXS", "anthropic/… (via Kilo; …)"
    context: int = 0              # 0 = unknown (other models)
    profile: Profile | None = None

    @classmethod
    def local(cls, p: Profile) -> "Target":
        return cls(p.model_ref, p.name, f"{p.family_name} {cfg.DOT} {p.quant}", p.context, p)

    @classmethod
    def other(cls, model: str) -> "Target":
        return cls(model, model, f"{model} (via Kilo; not a local model)")

    @property
    def model(self) -> str:
        """The model, short: "bonsai", "qwen4", or a cloud model's provider/model."""
        return self.profile.family if self.profile else self.model_ref

    @property
    def profile_label(self) -> str:
        """The profile in the banner: "fast (48K · f16 KV)"; "" for a cloud model."""
        return f"{self.profile.short} ({self.profile.label})" if self.profile else ""

    def banner_rows(self) -> list[tuple[str, str]]:
        """("model", "Ternary Bonsai 2.5 27B · PTQ1_0"), ("profile", "fast (48K · f16 KV)")."""
        return [("model", self.label)] + ([("profile", self.profile_label)] if self.profile else [])


def is_local(settings: Settings, model: str = "") -> bool:
    """Does --model (if any) name one of bonsai's local profiles?"""
    return not model or settings.profile_for_model(model) is not None


def resolve_target(settings: Settings, k: Path | None, profile: str = "", model: str = "",
                   default_profile: str = "", announce: bool = True) -> Target:
    """--model wins (validated against `kilo models`), else a local profile."""
    if model and profile:
        ui.fail("use either --profile (local model) or --model (any Kilo model), not both")
        raise SystemExit(2)
    if not model:
        return Target.local(settings.profile(profile or default_profile or settings.task_profile_for()))
    if settings.profile_for_model(model):
        return Target.local(settings.profile_for_model(model))
    if k is None:
        ui.fail(f"`{model}` is not a local bonsai profile; other models run through Kilo, "
                "which is not installed")
        raise SystemExit(1)
    known = kilo.list_models(k)
    if known and model not in known:      # the list may be an hour old: ask Kilo again
        known = kilo.list_models(k, fresh=True)
    if known and model not in known:
        ui.fail(f"Kilo has no model '{model}'")
        close = [m for m in sorted(known) if model.split("/")[-1] in m][:5]
        if close:
            ui.hint("did you mean: " + ", ".join(close))
        if "/" not in model:
            ui.hint("local models: " + ", ".join(cfg.FAMILIES) + "; a cloud model's id names its provider, "
                    "e.g. anthropic/claude-sonnet-4-5")
        ui.hint("list them with: kilo models")
        raise SystemExit(1)
    if announce:
        ui.info(f"using {model}: prompts, code and command output go to that model's provider, "
                "and the run may cost money")
    return Target.other(model)


def ensure_target(settings: Settings, target: Target, sync_kilo: bool = True) -> None:
    if target.profile is not None:
        if target.profile.experimental:
            warn_experimental(target.profile)
        if sync_kilo:
            sync_kilo_profiles(settings)
        ensure_server(settings, target.profile)


VIDEO_WARN_GB = 0.5   # the wallpaper's video decoding holds this much or more: say so


def memory_notes(profile: Profile | None, harness: str = "pi") -> None:
    """Before a local run: what could push wired memory over the cliff. A profile that wires
    13 GB or more needs an otherwise idle Mac, and a moving wallpaper's video buffers alone
    took two runs past 14 GB on a 16 GB Mac (server.VIDEO_PROGRAMS). The profile to use while
    working: `lite` with Pi, `long` with Kilo, whose prompt leaves too little of 48K."""
    if profile is None:
        return
    video = server.video_memory()
    if video >= VIDEO_WARN_GB:
        ui.warn(f"macOS's moving wallpaper or screen saver holds {video:.1f} GB for decoding video")
        ui.hint("choose a still wallpaper (System Settings → Wallpaper) and no Aerial screen saver, or keep "
                "a fullscreen app in front; the model needs that memory")
    if profile.wired_gb >= 13:
        ui.hint(f"{profile.tag} wires ~{profile.wired_gb:.1f} GB: close browsers and other big apps"
                + (f", or use `-p {'long' if harness == 'kilo' else 'lite'}` while you work on this Mac"
                   if not profile.experimental else ""))


def warn_experimental(profile: Profile) -> None:
    ui.warn(f"profile {profile.tag} is experimental: ~{profile.wired_gb:.1f} GB wired leaves "
            "little for macOS and the agent")
    ui.hint("on a 16 GB Mac expect swap and slowdowns, and possibly a stall; close other apps, "
            "or use `long` for unattended runs")


def sync_kilo_profiles(settings: Settings) -> None:
    """Profiles added or changed in config.json, and a new version's worker prompt, reach Kilo
    without rerunning setup."""
    try:
        _, changed = kilo.write_provider(settings)
    except kilo.KiloError as exc:
        ui.warn(str(exc))
        return
    if changed:
        ui.ok("updated Kilo's bonsai provider (profiles, server address and key)")
    if kilo.agent_installed():
        agents = [path.name for path, new in kilo.install_agent_files(settings) if new]
        if agents:
            ui.ok("updated bonsai's Kilo agent files (" + ", ".join(agents) + ")")
            changed = True
    if changed:
        k = cfg.find_kilo()
        if k:
            runners.restart_daemon_when_free(k, "so it sees them")


def ensure_server(settings: Settings, profile: Profile, load: bool = True) -> None:
    """Make sure llama-swap answers and (optionally) the profile is loaded."""
    def servable():
        why = server.unavailable(settings, profile)   # a missing file or PrismML's build: say which
        if why:
            ui.fail(why)
            raise SystemExit(1)

    server.trim_log(server.log_file())
    gone = server.missing_files() if server.is_up(settings) and server.current_mode() else []
    if gone:
        servable()
        restart_server(settings, f"it refers to {ui.home_path(gone[0])}, which is gone "
                                 "(bonsai or llama.cpp reinstalled?)", "with the current files")
    if not server.is_up(settings):
        servable()
        with ui.Spinner("starting the model server") as sp:
            try:
                server.start_detached(settings)
            except server.ServerError as exc:
                sp.failed(str(exc))
                raise SystemExit(1)
            sp.update(text=f"model server on {settings.base_url}")
    served = server.served_models(settings)
    if served and profile.model_id not in served:   # a profile added since it started (config.json, a suite)
        servable()
        restart_server(settings, f"it doesn't serve profile `{profile.name}` yet", f"with profile {profile.name}")
    if not load:
        return
    if any(r.get("model") == profile.model_id and r.get("state") == "ready"
           for r in server.running_models(settings)):
        return
    with ui.Spinner(f"loading {profile.model_id}") as sp:
        sp.update(detail="cold start can take ~40 s; swapping profiles ~6 s")
        try:
            server.load_model(settings, profile.model_id)
        except server.ServerError as exc:
            sp.failed(str(exc))
            explain_server_failure()
            raise SystemExit(1)
        sp.update(text=f"{profile.model_id} loaded", detail="")


SERVER_GONE = "upstream command exited prematurely"   # llama-swap: the model process ended while answering


def explain_server_failure() -> None:
    """The model process ended or wouldn't start: show why, as far as bonsai can tell."""
    others = runners.local_runs()
    if others:
        o = others[0]
        ui.warn(f"another run uses the model server: {ui.home_path(o['project'])} "
                f"({o.get('profile') or 'local'}, pid {o['pid']}); a different profile there unloads this one")
    procs = server.model_processes()
    if procs:
        ui.hint("model processes running: " + ", ".join(f"{name} (pid {pid}, {gb:.1f} GB)" for pid, gb, name in procs))
        ui.hint("one left over from an earlier server holds memory (and maybe its port): bonsai stop ends it")
    tail = server.log_tail(10)
    if tail:
        ui.hint(f"the server log ends with ({ui.home_path(server.log_file())}):")
        for line in tail:
            ui.hint("  " + ui.shorten(line, ui.width() - 6))
    else:
        ui.hint(f"server log: {ui.home_path(server.log_file())}")
    users = server.memory_hogs(4)
    if users:
        ui.hint("most memory now: " + ", ".join(f"{name} {gb:.1f} GB" for name, gb in users))
    ui.hint("free memory (close browsers), or try a smaller profile: --profile lite")


def restart_server(settings: Settings, problem: str, result: str) -> None:
    """Restart the model server because of `problem`, unless a run depends on it or bonsai
    didn't start it in its default mode (then stop with a hint)."""
    mode = server.current_mode()
    other = next((Path(r["project"]) for r in runners.local_runs()), None)
    why = ("it was not started by `bonsai start`" if mode is None else
           f"it is pinned to `{mode}` (bonsai start --pin {mode})" if mode != "all" else
           f"another run uses it ({ui.home_path(other)})" if other else "")
    if why:
        ui.fail(f"the model server needs a restart: {problem}; but {why}")
        ui.hint("restart it when that's done: bonsai start --restart")
        raise SystemExit(1)
    with ui.Spinner(f"restarting the model server: {problem}") as sp:
        try:
            server.stop(settings)
            server.start_detached(settings)
        except server.ServerError as exc:
            sp.failed(str(exc))
            raise SystemExit(1)
        sp.update(text=f"model server restarted {result}")


def require_kilo_setup() -> Path:
    try:
        k = kilo.require_kilo()
    except kilo.KiloError as exc:
        ui.fail(str(exc))
        if shutil.which("pi"):
            ui.hint("or use Pi, which is installed: --harness pi")
        raise SystemExit(1)
    if not kilo.provider_installed() or not kilo.agent_installed():
        ui.fail("Kilo is not configured for Bonsai yet")
        ui.hint("run: bonsai setup")
        raise SystemExit(1)
    return k


def require_sandbox(k: Path, project: Path, unsafe: bool = False, quiet: bool = False) -> bool:
    """Auto-approved runs need Kilo's sandbox (no writes outside the project, no network).

    Returns True if it is safe to continue. With `unsafe`, problems are only warned about.
    """
    data = kilo.resolved_config(k, project)     # one `kilo debug config`: it takes a while
    sb = None if data is None else (data.get("sandbox") if isinstance(data.get("sandbox"), dict) else {})
    problems = []
    if sb is None:
        problems.append("could not read Kilo's configuration (`kilo debug config`)")
    elif sb.get("enabled") is not True:
        problems.append("Kilo's sandbox is off")
    elif sb.get("network", "deny") != "deny":
        problems.append("Kilo's sandbox allows network access (sandbox.network is not \"deny\")")
    if not problems:
        if quiet:
            return True
        extra = sb.get("writable_paths") or []
        ui.ok("Kilo sandbox on: no network, writes only inside the project"
              + (f" and {', '.join(map(str, extra))}" if extra else ""))
        if kilo.remote_enabled(k, project, data):
            ui.info("Kilo remote mode is on: these sessions are relayed to the Kilo app, and anyone "
                    "signed in to your Kilo account can message this agent")
        return True
    if unsafe:
        for p in problems:
            ui.warn(f"{p}; running anyway (--unsafe-no-sandbox)")
        return True
    for p in problems:
        ui.fail(p)
    ui.hint("bonsai task approves every action of the agent automatically. Without the sandbox that")
    ui.hint("means full access to your files and the internet, steered by whatever text the model reads.")
    ui.hint("turn it on:  bonsai setup   (or \"sandbox\": {\"enabled\": true} in your Kilo config)")
    ui.hint("--unsafe-no-sandbox skips this check; only use it in a VM or a throwaway user account")
    return False
