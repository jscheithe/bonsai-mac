"""`bonsai setup`: everything needed to go from a fresh Mac to a working agent.

Idempotent: re-running it only fixes what is missing or outdated.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import time
from pathlib import Path

from . import config as cfg
from . import kilo, ui
from .config import Settings

MIN_LLAMA_BUILD = 11556   # first llama.cpp build that loads the ternary Q2_0 GGUF
BREW_PACKAGES = {
    "llama-server": "llama.cpp",
    "llama-swap": "mostlygeek/llama-swap/llama-swap",
}


def _version(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return (res.stdout + res.stderr).strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def parse_llama_version(text: str) -> tuple[int | None, str]:
    """('version: 12720 (33aeb17)') -> (12720, '33aeb17').

    Builds made outside llama.cpp's release pipeline (LM Studio's, local
    builds) report a placeholder number such as 0 or 1; those count as unknown.
    """
    m = re.search(r"version:\s*(\d+)(?:\s*\(([0-9a-f]{6,})\))?", text)
    if not m:
        return None, ""
    build = int(m.group(1))
    return (build if build >= 1000 else None), (m.group(2) or "")


def llama_build(path: Path) -> tuple[int | None, str]:
    return parse_llama_version(_version([str(path), "--version"]))


def source_label(path: Path) -> str:
    s = str(path)
    if "/.lmstudio/" in s:
        return "LM Studio"
    if "/homebrew/" in s or "/Cellar/" in s or s.startswith("/usr/local/bin"):
        return "Homebrew"
    return ui.home_path(path)


def run_logged(cmd: list[str], label: str) -> bool:
    """Run a noisy command behind a spinner; show its tail only on failure."""
    log = cfg.log_dir() / "setup.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with ui.Spinner(label) as sp, open(log, "a") as fh:
        fh.write(f"\n$ {' '.join(cmd)}\n")
        fh.flush()
        try:
            rc = subprocess.call(cmd, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        except OSError as exc:
            sp.failed(f"{label}: {exc}")
            return False
        if rc != 0:
            sp.failed(f"{label} failed (exit {rc})")
            tail = log.read_text(errors="replace").splitlines()[-6:]
            for line in tail:
                ui.hint(line)
            return False
    return True


def brew_install(tool: str, assume_yes: bool) -> bool:
    pkg = BREW_PACKAGES[tool]
    if not shutil.which("brew"):
        ui.fail(f"{tool} not found and Homebrew is not installed")
        ui.hint("install Homebrew from https://brew.sh, then rerun: bonsai setup")
        return False
    if not ui.confirm(f"{tool} is missing. Install it with `brew install {pkg}`?", default=True,
                      assume_yes=assume_yes):
        ui.hint(f"install it yourself: brew install {pkg}")
        return False
    return run_logged(["brew", "install", pkg], f"brew install {pkg}")


# --------------------------------------------------------------------------
# Model download with a progress line

def remote_info(url: str) -> tuple[int, str]:
    """(size, sha256) of a Hugging Face LFS file from its response headers."""
    try:
        out = subprocess.run(["curl", "-sIL", "--max-time", "30", url], capture_output=True, text=True,
                             timeout=40).stdout
    except (OSError, subprocess.SubprocessError):
        return 0, ""
    sizes = re.findall(r"(?im)^(?:content-length|x-linked-size):\s*(\d+)", out)
    sha = re.search(r'(?im)^x-linked-etag:\s*"?([0-9a-f]{64})"?', out)
    return max((int(s) for s in sizes), default=0), (sha.group(1) if sha else "")


def sha256_file(path: Path, label: str) -> str:
    import hashlib
    h = hashlib.sha256()
    total = path.stat().st_size
    done = 0
    with ui.Spinner(label) as sp, open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 * 2**20), b""):
            h.update(chunk)
            done += len(chunk)
            sp.update(detail=f"{ui.progress_bar(done / total)} {ui.gib(done)} / {ui.gib(total)}")
        sp.update(detail="")
    return h.hexdigest()


def download(url: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    total, expected_sha = remote_info(url)
    cmd = ["curl", "-fL", "--retry", "5", "--retry-delay", "3", "-C", "-", "-sS", "-o", str(part), url]
    sp = ui.Spinner(f"downloading {dest.name}").begin()
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    last_size, last_t, rate = (part.stat().st_size if part.exists() else 0), time.monotonic(), 0.0
    try:
        while proc.poll() is None:
            time.sleep(0.5)
            size = part.stat().st_size if part.exists() else 0
            now = time.monotonic()
            if now - last_t >= 2:
                inst = (size - last_size) / (now - last_t)
                rate = inst if rate == 0 else 0.7 * rate + 0.3 * inst
                last_size, last_t = size, now
            if total:
                left = (total - size) / rate if rate > 0 else 0
                sp.update(detail=f"{ui.progress_bar(size / total)} {ui.gib(size)} / {ui.gib(total)}"
                          + (f" · {rate / 2**20:.0f} MB/s · {ui.duration(left)} left" if rate > 0 else ""))
            else:
                sp.update(detail=ui.gib(size))
    except KeyboardInterrupt:
        proc.terminate()
        sp.failed("download interrupted; rerun `bonsai setup` to resume")
        raise SystemExit(130)
    err = (proc.stderr.read() if proc.stderr else "").strip()
    if proc.returncode != 0:
        sp.failed(f"download failed: {err or f'curl exit {proc.returncode}'}")
        ui.hint("rerun `bonsai setup` to resume where it stopped")
        return False
    size = part.stat().st_size if part.exists() else 0
    if size < cfg.MODEL_MIN_BYTES or (total and size != total):
        sp.failed(f"download incomplete ({ui.gib(size)}); rerun `bonsai setup` to resume")
        return False
    sp.done(f"downloaded {dest.name} ({ui.gib(size)})")
    if expected_sha:
        actual = sha256_file(part, "verifying the checksum")
        if actual != expected_sha:
            part.unlink()
            ui.fail(f"checksum mismatch (expected {expected_sha[:12]}…, got {actual[:12]}…); "
                    "the download was deleted, rerun `bonsai setup`")
            return False
        ui.ok(f"SHA-256 matches Hugging Face ({expected_sha[:12]}…)")
    else:
        ui.warn("Hugging Face did not report a checksum; the file was only checked by size")
    part.rename(dest)
    return True


# --------------------------------------------------------------------------

def ensure_sandbox(kilo_bin: Path, assume_yes: bool) -> bool:
    """Make sure Kilo's sandbox is on (bonsai task auto-approves agent actions). True if changed."""
    sb = kilo.sandbox_config(kilo_bin, Path.home())
    if sb is None:
        ui.warn("could not read Kilo's sandbox settings (`kilo debug config`)")
        return False
    if sb.get("enabled") is True and sb.get("network", "deny") == "deny":
        extra = sb.get("writable_paths") or []
        ui.ok("Kilo sandbox on: no network, writes only inside the project"
              + (f" and {', '.join(map(str, extra))}" if extra else ""))
        return False
    ui.warn("Kilo's sandbox is off (or allows network). `bonsai task` approves every agent action "
            "automatically and refuses to run without it.")
    if not ui.confirm("Turn on Kilo's sandbox (no network, writes only inside the project) for all Kilo "
                      "sessions?", default=True, assume_yes=assume_yes):
        ui.hint('to do it yourself: "sandbox": {"enabled": true, "network": "deny"} in your Kilo config')
        return False
    path = kilo.enable_sandbox()
    sb = kilo.sandbox_config(kilo_bin, Path.home()) or {}
    if sb.get("enabled") is True and sb.get("network", "deny") == "deny":
        ui.ok(f"Kilo sandbox on {ui.muted('(' + ui.home_path(path) + ')')}")
        return True
    ui.fail("your own Kilo config overrides it; set \"sandbox\": {\"enabled\": true, \"network\": \"deny\"} "
            f"in {ui.home_path(cfg.kilo_config_dir())}/kilo.jsonc")
    return True


def setup(assume_yes: bool = False, model_dir: str = "", skip_model: bool = False) -> int:
    settings = Settings.load()
    problems = 0
    ui.logo([
        ui.style("bonsai setup", "leaf", "bold"),
        "",
        "Ternary Bonsai 2.5 27B on this Mac,",
        "driven by the Kilo coding agent.",
        "",
        ui.muted("Safe to rerun; only missing pieces are installed."),
    ])

    # -- system ------------------------------------------------------------
    ui.heading("System")
    chip, mem = cfg.machine_summary()
    mem_txt = f" · {mem:.0f} GB" if mem else ""
    if cfg.is_mac() and chip and ("Apple" in chip or chip == "arm64"):
        ui.ok(f"{chip}{mem_txt}")
    else:
        ui.warn(f"{chip}{mem_txt}: bonsai is built for Apple Silicon Macs; other systems are untested")
    if mem and mem < 15.5:
        ui.warn("less than 16 GB of memory: the 7 GB model plus its cache will not fit comfortably")

    # -- runtime -----------------------------------------------------------
    ui.heading("Runtime")
    server_bin = cfg.find_llama_server(settings)
    if not server_bin and brew_install("llama-server", assume_yes):
        server_bin = cfg.find_llama_server(settings)
    if server_bin:
        build, commit = llama_build(server_bin)
        source = source_label(server_bin)
        extra = f" build {build}" if build else (f" {commit}" if commit else "")
        ui.ok(f"llama-server{extra} {ui.muted('(' + source + ')')}")
        if build and build < MIN_LLAMA_BUILD:
            fix = ("run `brew upgrade llama.cpp`" if source == "Homebrew"
                   else "update it, or `brew install llama.cpp` (bonsai prefers Homebrew's)")
            ui.warn(f"this llama.cpp is older than build {MIN_LLAMA_BUILD} and may not load the model; {fix}")
    else:
        problems += 1

    swap_bin = cfg.find_llama_swap(settings)
    if not swap_bin and brew_install("llama-swap", assume_yes):
        swap_bin = cfg.find_llama_swap(settings)
    if swap_bin:
        ver = _version([str(swap_bin), "-version"]).splitlines()
        v = re.search(r"\d+", ver[0]) if ver else None
        ui.ok(f"llama-swap{' v' + v.group(0) if v else ''} {ui.muted('(' + source_label(swap_bin) + ')')}")
    else:
        problems += 1

    kilo_bin = cfg.find_kilo()
    if not kilo_bin and shutil.which("npm"):
        if ui.confirm("The Kilo CLI is missing. Install it with `npm install -g @kilocode/cli`?", default=True,
                      assume_yes=assume_yes):
            run_logged(["npm", "install", "-g", "@kilocode/cli"], "npm install -g @kilocode/cli")
            kilo_bin = cfg.find_kilo()
    if kilo_bin:
        v = re.search(r"\d+\.\d+\.\d+", _version([str(kilo_bin), "--version"]))
        ui.ok(f"kilo {v.group(0) if v else ''}".rstrip())
    else:
        ui.fail("kilo not found")
        ui.hint("install Node.js (brew install node), then: npm install -g @kilocode/cli")
        problems += 1

    # -- model -------------------------------------------------------------
    ui.heading("Model")
    model = cfg.find_model(settings)
    if model:
        ui.ok(f"{model.name} {ui.muted(ui.home_path(model.parent))}")
    elif skip_model:
        ui.warn("model not downloaded (--skip-model)")
        problems += 1
    else:
        dest = (Path(model_dir).expanduser() if model_dir else cfg.default_model_path().parent) / cfg.MODEL_FILE
        ui.info(f"{cfg.MODEL_FILE} (7.1 GB) from huggingface.co/{cfg.MODEL_REPO}")
        if ui.confirm(f"Download it to {ui.home_path(dest.parent)}?", default=True, assume_yes=assume_yes):
            if download(cfg.MODEL_URL, dest):
                model = dest
        if not model:
            problems += 1
            ui.hint("or download it yourself and set \"model\" in " + ui.home_path(Settings.path()))
    if model and model != cfg.default_model_path():
        settings.model = str(model)

    # -- configuration -------------------------------------------------------
    ui.heading("Configuration")
    path = settings.save()
    ui.ok(f"settings {ui.muted(ui.home_path(path))}")
    try:
        kpath, changed = kilo.write_provider(settings)
        ui.ok(f"Kilo provider `bonsai` with {len(settings.profiles)} models "
              f"{ui.muted(ui.home_path(kpath) + ('' if changed else ' (unchanged)'))}")
        files = kilo.install_agent_files(settings)
        ui.ok(f"Kilo agent `{cfg.KILO_AGENT}` and command `/bonsai-next` "
              f"{ui.muted(ui.home_path(cfg.kilo_config_dir()))}")
        if kilo_bin:
            changed = ensure_sandbox(kilo_bin, assume_yes) or changed
        if kilo_bin and (changed or any(c for _, c in files)) and kilo.restart_daemon_if_running(kilo_bin):
            ui.ok("restarted the Kilo daemon so it picks up the new config")
    except kilo.KiloError as exc:
        ui.fail(str(exc))
        problems += 1

    # -- done ----------------------------------------------------------------
    ui.say("")
    if problems:
        ui.say(ui.rule(ui.warn_text(f"{problems} thing{'s' if problems != 1 else ''} left to fix"), "", "warn"))
        ui.hint("fix the items marked above, then rerun: bonsai setup")
        ui.say("")
        return 1
    ui.say(ui.rule(ui.style("ready", "leaf", "bold")))
    ui.say("")
    for cmd, desc in (("bonsai code", "open Kilo on the local model in this directory"),
                      ('bonsai task "…"', "let it work through a bigger job, one small task at a time"),
                      ("bonsai status", "see what is loaded and how much memory is left"),
                      ("bonsai autostart on", "start the model server at login (optional)")):
        ui.say(f"    {ui.accent(cmd.ljust(21))}{desc}")
    ui.say("")
    return 0
