"""`bonsai setup`: everything needed to go from a fresh Mac to a working agent.

Idempotent: re-running it only fixes what is missing or outdated.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from . import config as cfg
from . import harness as harnesses
from . import kilo, ui
from .config import Settings

MIN_LLAMA_BUILD = 11556   # first llama.cpp build that loads the ternary Q2_0 GGUF
MIN_LLAMA_SWAP = 179      # first llama-swap release that checks API keys (apiKeys)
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

    Builds made outside llama.cpp's release pipeline (local builds, some
    bundled ones) report a placeholder number such as 0 or 1; those count as unknown.
    """
    # newer builds name the build: 'version: b12368 (build 12368, commit cefef7c9d)',
    # Homebrew's 'version: 1.1.1 (build 12977, commit 1579b0254)'
    m = re.search(r"version:.*?\(build\s+(\d+),\s*commit\s+([0-9a-f]{6,})", text)
    if not m:
        m = re.search(r"version:\s*(\d+)(?:\s*\(([0-9a-f]{6,})\))?", text)
    if not m:
        return None, ""
    build = int(m.group(1))
    return (build if build >= 1000 else None), (m.group(2) or "")


def llama_build(path: Path) -> tuple[int | None, str]:
    return parse_llama_version(_version([str(path), "--version"]))


def llama_swap_release(path: Path) -> int | None:
    """`llama-swap -version` → 179 (None if it can't be read)."""
    m = re.search(r"\d+", _version([str(path), "-version"]))
    return (int(m.group(0)) or None) if m else None   # dev builds say 0


# Where other apps keep their downloads. Only named before a download, never searched:
# bonsai looks for models in one folder, the one `--model-dir` picks.
OTHER_MODEL_FOLDERS = (("LM Studio", ".lmstudio/models"), ("Hugging Face", ".cache/huggingface/hub"))


def model_dir_hint(folder: Path) -> None:
    """Before the first download: where models are looked for, and how to point at a copy
    another app already has."""
    ui.hint(f"bonsai looks for models in {ui.home_path(folder)} only; if you have them already, "
            "run: bonsai setup --model-dir <their folder>")
    for app, rel in OTHER_MODEL_FOLDERS:
        if (Path.home() / rel).is_dir():
            ui.hint(f"{app} keeps its models in ~/{rel}")


def source_label(path: Path) -> str:
    s = str(path)
    if "/homebrew/" in s or "/Cellar/" in s or s.startswith("/usr/local/bin"):
        return "Homebrew"
    return ui.home_path(path)


def run_logged(cmd: list[str], label: str) -> bool:
    """Run a noisy command behind a spinner; show its tail only on failure."""
    log = cfg.log_dir() / "setup.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    from .server import trim_log
    trim_log(log)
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


def download_model(model: cfg.Model, dest: Path) -> bool:
    """The model's file to `dest`, and the further parts of a split GGUF beside it. A part
    already there at its full size is kept (setup verifies it)."""
    for name, sha, size in ((model.file, model.sha256, model.size), *model.parts):
        path = dest.parent / name
        if path.is_file() and path.stat().st_size == size:
            continue
        if not download(model.url_of(name), path, sha, size):
            return False
    return True


def download(url: str, dest: Path, expected_sha: str, expected_size: int, remember: bool = True) -> bool:
    """Download with resume; the result must match the pinned size and SHA-256 or it is deleted."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    total, served_sha = remote_info(url)
    if served_sha and expected_sha and served_sha != expected_sha:
        ui.fail(f"Hugging Face serves a different file than the pinned one "
                f"(SHA-256 {served_sha[:12]}…, expected {expected_sha[:12]}…); not downloading it")
        ui.hint("if the file was updated upstream, bonsai needs a new pin (config.MODELS)")
        return False
    total = expected_size or total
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
    if size < expected_size * 9 // 10 or (total and size != total):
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
        ui.ok(f"SHA-256 matches the pinned build ({expected_sha[:12]}…)")
        if remember:
            remember_verified(dest, expected_sha, part.stat())
    else:
        ui.warn("no checksum to compare with; the file was only checked by size")
    part.rename(dest)
    return True


class _SkipKilo(Exception):
    """Kilo isn't installed: nothing of it to configure."""


def _verified_file() -> Path:
    return cfg.state_dir() / "model-verified.json"


def _stamp(st, sha256: str) -> dict:
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": sha256}


def remember_verified(path: Path, sha256: str, st=None) -> None:
    try:
        f = _verified_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(f.read_text()) if f.exists() else {}
        data[str(path)] = _stamp(st or path.stat(), sha256)
        f.write_text(json.dumps(data, indent=2) + "\n")
    except (OSError, ValueError):
        pass


def verify_model(path: Path, model: cfg.Model | None = None) -> bool | None:
    """True if `path` is the pinned build of `model` (and the parts of a split GGUF beside it
    are too), False if not, None if it could not be read. Hashing 7-12 GB takes a while, so a
    match is remembered until the file changes."""
    model = model or cfg.MODELS[cfg.DEFAULT_MODEL]
    results = [_verify_file(path, model.sha256, model.size)]
    results += [_verify_file(path.parent / name, sha, size) for name, sha, size in model.parts]
    return False if False in results else None if None in results else True


def _verify_file(path: Path, sha256: str, size: int) -> bool | None:
    try:
        st = path.stat()
        data = json.loads(_verified_file().read_text()) if _verified_file().exists() else {}
    except (OSError, ValueError):
        return None
    if data.get(str(path)) == _stamp(st, sha256):
        return True
    if st.st_size != size:
        return False
    try:
        ok = sha256_file(path, f"checking {path.name} against the pinned SHA-256") == sha256
    except OSError:
        return None
    if ok:
        remember_verified(path, sha256, st)
    return ok


# --------------------------------------------------------------------------
# PrismML's llama.cpp: a pinned release archive, unpacked into bonsai's data folder

def install_prismml(assume_yes: bool) -> Path | None:
    """Download, check and unpack PrismML's release; its llama-server, or None."""
    if not (cfg.is_mac() and os.uname().machine == "arm64"):
        ui.fail("bonsai downloads PrismML's llama.cpp for Apple Silicon Macs only")
        ui.hint('build it yourself (github.com/PrismML-Eng/llama.cpp) and set "prismml_server" in '
                + ui.home_path(Settings.path()))
        return None
    dest = cfg.prismml_dir()
    if not ui.confirm(f"Download PrismML's llama.cpp {cfg.PRISMML_RELEASE} ({ui.size(cfg.PRISMML_SIZE)}) "
                      "from github.com/PrismML-Eng/llama.cpp?", default=True, assume_yes=assume_yes):
        ui.hint(f"or unpack {cfg.PRISMML_URL} yourself into {ui.home_path(dest)}")
        return None
    archive = dest.parent / cfg.PRISMML_ASSET
    if not download(cfg.PRISMML_URL, archive, cfg.PRISMML_SHA256, cfg.PRISMML_SIZE, remember=False):
        return None
    staging = dest.with_name(dest.name + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    try:
        # checked against the pinned SHA-256 above; one top folder, llama-<release>/
        res = subprocess.run(["tar", "-xzf", str(archive), "-C", str(staging), "--strip-components", "1"],
                             capture_output=True, text=True)
        if res.returncode != 0 or not (staging / "llama-server").is_file():
            ui.fail(f"unpacking {archive.name} failed: {(res.stderr or 'no llama-server inside').strip()}")
            return None
        shutil.rmtree(dest, ignore_errors=True)
        staging.rename(dest)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        archive.unlink(missing_ok=True)
    server = dest / "llama-server"
    if not _runs(server):
        # Gatekeeper or a missing signature: the release's binaries are built in CI, unsigned
        subprocess.run(["xattr", "-cr", str(dest)], capture_output=True)
        for f in dest.iterdir():
            if f.is_file() and not f.is_symlink() and (f.name.startswith(("llama-", "lib")) or f.suffix == ".dylib"):
                subprocess.run(["codesign", "--force", "-s", "-", str(f)], capture_output=True)
    if not _runs(server):
        ui.fail(f"{ui.home_path(server)} does not start on this Mac")
        ui.hint("see `" + ui.home_path(server) + " --version`; macOS may ask to allow it in "
                "System Settings > Privacy & Security")
        return None
    return server


def _runs(path: Path) -> bool:
    try:
        return subprocess.run([str(path), "--version"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _chosen(settings: Settings) -> list[cfg.Profile]:
    """The chosen model's four profiles, and the default and task profiles if they are others."""
    found = settings.model_profiles()
    for name in (settings.default_profile, settings.task_profile):
        try:
            if name and settings.profile(name) not in found:
                found.append(settings.profile(name))
        except cfg.ConfigError:
            continue
    return found


def needed_models(settings: Settings) -> list[str]:
    """The files the chosen model's profiles load (and the default and task profiles')."""
    return list(dict.fromkeys(p.model for p in _chosen(settings)))


def needed_runtimes(settings: Settings, wanted) -> set[str]:
    """The llama-servers those profiles and the files in `wanted` need."""
    return {p.server_runtime for p in _chosen(settings)} | {cfg.MODELS[k].runtime for k in wanted}


def other_models(settings: Settings) -> list[cfg.Family]:
    """The models not chosen whose files aren't here."""
    return [f for key, f in cfg.FAMILIES.items() if key != settings.model
            and not all(cfg.find_model(settings, p.model) for p in settings.model_profiles(key))]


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


HARNESS_CHOICE = [
    ("Pi", "recommended", [
        "a small prompt (~4K tokens): ~40K of a 48K window stays free for the work",
        "a session's first answer in about a minute; all its eval runs passed (Kilo's: 1 of 2)",
        "steer a running task from any terminal: bonsai steer \"…\"",
        "runs inside bonsai's macOS sandbox; the local model only",
    ]),
    ("Kilo", "", [
        "its own sandbox and TUI: watch a running task in Kilo and type into it (watch --tui)",
        "cloud models too (-m), and Kilo's phone relay",
        "a ~15K-token prompt: less room for the work, minutes of reading at each session start",
    ]),
]


def explain_harnesses() -> None:
    ui.info("bonsai drives the model through a coding agent (a harness). It works with two:")
    for name, tag, lines in HARNESS_CHOICE:
        head = f"{ui.leaf(name)}" + (f" {ui.muted('(' + tag + ')')}" if tag else "")
        ui.say(f"    {head}")
        for line in lines:
            ui.say(f"      {ui.muted('·')} {line}")
    found = [f"{h.title} {h.version() or ''}".rstrip() for h in harnesses.installed()]
    ui.hint(f"installed: {', '.join(found) or 'neither'}   ·   change later: bonsai setup --harness kilo")


def install_harness(h, assume_yes: bool) -> bool:
    """Offer to install `h` with npm (and Node.js with Homebrew when Pi needs a newer one)."""
    command = list(h.install_command)
    if h.name == "pi":
        want = ".".join(map(str, harnesses.PI_MIN_NODE))
        node = harnesses.node_version()
        if node is None or node < harnesses.PI_MIN_NODE:
            what = "is not installed" if node is None else f"is {'.'.join(map(str, node))}"
            ui.info(f"Pi needs Node.js {want} or newer, which {what}")
            if not shutil.which("brew"):
                ui.hint(f"install Node.js {want}+ (https://nodejs.org), then rerun: bonsai setup")
                return False
            verb = "install" if node is None else "upgrade"
            if not ui.confirm(f"{verb.capitalize()} it with `brew {verb} node`?", default=True,
                              assume_yes=assume_yes):
                ui.hint(f"do it yourself: brew {verb} node")
                return False
            if not run_logged(["brew", verb, "node"], f"brew {verb} node"):
                return False
    elif not shutil.which("npm"):
        ui.info(f"{h.title} installs with npm, which comes with Node.js")
        ui.hint(f"brew install node, then: {' '.join(command)}")
        return False
    if not ui.confirm(f"Install {h.title} with `{' '.join(command)}`?", default=True, assume_yes=assume_yes):
        ui.hint(f"install it yourself: {' '.join(command)}")
        return False
    return run_logged(command, " ".join(command)) and h.installed()


def install_pi(assume_yes: bool) -> bool:
    return install_harness(harnesses.get("pi"), assume_yes)


def choose_harness(settings: Settings, assume_yes: bool, wanted: str = "") -> int:
    """The Agent step of setup: which harness bonsai uses, installed if needed and saved in
    settings. Asks (recommending Pi, whatever is installed) unless --harness says, or a
    choice saved earlier still holds. Returns the number of problems."""
    saved = settings.harness if settings.harness != harnesses.AUTO else ""
    name = wanted or (saved if saved and harnesses.get(saved).installed() else "")
    if not name:
        explain_harnesses()
        name = ui.choose("Which one should bonsai use?", ["pi", "kilo"], default="pi", assume_yes=assume_yes)
    h = harnesses.get(name)
    if not h.installed() and not install_harness(h, assume_yes):
        others = [o for o in harnesses.installed() if o is not h]
        if others:
            ui.warn(f"{h.title} is not installed; bonsai uses {others[0].title} until it is")
            settings.harness = harnesses.AUTO
        else:
            ui.fail("no agent harness: bonsai needs Pi or Kilo")
            for o in harnesses.all_harnesses():
                ui.hint(f"{o.title}: {' '.join(o.install_command)}")
            settings.harness = harnesses.AUTO
            return 1
    else:
        settings.harness = h.name
        ui.ok(f"{h.title} {h.version() or ''}".rstrip() + ui.muted(" · bonsai uses this one"
                                                                    + ("" if wanted or not saved else
                                                                       "   (bonsai setup --harness … changes it)")))
    for other in harnesses.installed():
        if other is not h:
            ui.ok(f"{other.title} {other.version() or ''}".rstrip()
                  + ui.muted(f" · also installed: --harness {other.name} uses it"))
    return 0


def check_pi_sandbox(settings: Settings) -> bool:
    """Pi has no sandbox of its own; bonsai wraps it in Seatbelt. Does that work here?"""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="bonsai-setup-") as d:
        sb = harnesses.sandbox_for(Path(d), settings)
        if sb is None:
            ui.warn("no sandbox for Pi on this system (bonsai uses Seatbelt on macOS): task runs need "
                    "--unsafe-no-sandbox, so only use them in a VM or a throwaway account")
            return False
        return harnesses.require_pi_sandbox(Path(d), settings)


def setup(assume_yes: bool = False, model_dir: str = "", skip_model: bool = False, harness: str = "",
          model: str = "", download: tuple = ()) -> int:
    settings = Settings.load()
    problems = 0
    if model:
        # the model `-p lite` … `-p max` mean: saved first, so everything below sets it up
        settings.model = model
        settings.save()
        settings = Settings.load()
    if model_dir:
        # the one folder models are looked for in and downloaded to, from now on
        settings.model_dir = str(Path(model_dir).expanduser().resolve())
        settings.save()
        settings = Settings.load()
    ui.logo([
        ui.style("bonsai setup", "leaf", "bold"),
        "",
        f"{settings.family.name} on this Mac,",
        "driven by the Pi or Kilo coding agent.",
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
    wanted = needed_models(settings) + [k for k in download if k not in needed_models(settings)]
    runtimes = needed_runtimes(settings, wanted)
    server_bin = cfg.find_llama_server(settings)
    if not server_bin and "upstream" in runtimes and brew_install("llama-server", assume_yes):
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
        newest = max((cfg.MODELS[k].min_build for k in wanted if cfg.MODELS[k].runtime == "upstream"), default=0)
        if build and build < newest:
            ui.warn(f"{settings.family.name} needs llama.cpp build {newest} or later; run `brew upgrade llama.cpp`")
    elif "upstream" in runtimes:
        problems += 1
    else:
        ui.info("llama.cpp from Homebrew: not needed for " + settings.family.name
                + ui.muted(" (other models: brew install llama.cpp)"))

    if "prismml" in runtimes:
        prism = cfg.find_prismml_server(settings) or install_prismml(assume_yes)
        if prism:
            where = cfg.PRISMML_RELEASE if prism.parent == cfg.prismml_dir() else ui.home_path(prism)
            labels = ", ".join(dict.fromkeys(cfg.MODELS[k].label for k in wanted if cfg.MODELS[k].runtime == "prismml"))
            ui.ok(f"PrismML's llama-server {where}" + (f" {ui.muted('(for ' + labels + ')')}" if labels else ""))
        else:
            problems += 1

    if "custom" in runtimes:
        # A llama-server built by hand, for files no release loads yet: setup can only say how.
        custom = cfg.find_llama_server(settings, "custom")
        need = [cfg.MODELS[k] for k in wanted if cfg.MODELS[k].runtime == "custom"]
        if custom:
            ui.ok(f"your llama-server {ui.muted(ui.home_path(custom))}"
                  + (f" {ui.muted('(for ' + ', '.join(m.label for m in need) + ')')}" if need else ""))
        else:
            ui.warn("no llama-server of your own build (custom_server in config.json)"
                    + (f"; {need[0].label} needs one" if need else ""))
            for m in need:
                for line in cfg.build_text(m, indent="").splitlines():
                    ui.hint(line)

    swap_bin = cfg.find_llama_swap(settings)
    if not swap_bin and brew_install("llama-swap", assume_yes):
        swap_bin = cfg.find_llama_swap(settings)
    if swap_bin:
        release = llama_swap_release(swap_bin)
        ui.ok(f"llama-swap{f' v{release}' if release else ''} {ui.muted('(' + source_label(swap_bin) + ')')}")
        if release and release < MIN_LLAMA_SWAP:
            ui.warn(f"this llama-swap is older than v{MIN_LLAMA_SWAP} and does not check the server's API key, "
                    "so any program on this Mac can use the model; run `brew upgrade llama-swap`")
    else:
        problems += 1

    # -- agent harness -------------------------------------------------------
    ui.heading("Agent")
    problems += choose_harness(settings, assume_yes, harness)
    kilo_bin = cfg.find_kilo()

    # -- model -------------------------------------------------------------
    ui.heading("Model")
    ui.info(f"{settings.family.name} " + ui.muted(f"(bonsai model: {', '.join(cfg.FAMILIES)})"))
    hinted = False
    for key in wanted:
        m = cfg.MODELS[key]
        model = cfg.find_model(settings, key)
        if model:
            verified = verify_model(model, m)
            if verified is False:
                ui.warn(f"{ui.home_path(model)} is not the pinned build of {m.file} "
                        f"(SHA-256 {m.sha256[:12]}…); the profiles and chat template were measured with that one")
                ui.hint("delete it and rerun `bonsai setup` to download the pinned file, or keep it at your own risk")
            else:
                ui.ok(f"{model.name} {ui.muted(ui.home_path(model.parent))}"
                      + (f" {ui.muted('· SHA-256 matches the pin')}" if verified else ""))
        elif skip_model:
            ui.warn(f"{m.file} not downloaded (--skip-model)")
            problems += 1
        else:
            dest = cfg.model_path(settings, key)
            if not hinted:
                hinted = True
                model_dir_hint(dest.parent)
            ui.info(f"{m.file} ({ui.size(m.size)}) from huggingface.co/{m.repo}"
                    + (f", and {len(m.parts)} more file{'s' if len(m.parts) > 1 else ''} beside it "
                       f"({ui.size(m.total_size - m.size)})" if m.parts else ""))
            if ui.confirm(f"Download it to {ui.home_path(dest.parent)}?", default=True, assume_yes=assume_yes):
                if download_model(m, dest):
                    model = dest
            if not model:
                problems += 1
                ui.hint(f"or put {m.file} in a folder yourself and run: bonsai setup --model-dir <folder>")
    for fam in other_models(settings):
        size = sum(cfg.MODELS[k].total_size for k in dict.fromkeys(p.model for p in settings.model_profiles(fam.key)))
        ui.info(f"{fam.name} ({ui.size(size)}): not downloaded "
                + ui.muted(f"(to try it: bonsai setup --model {fam.key})"))

    # -- configuration -------------------------------------------------------
    ui.heading("Configuration")
    path = settings.save()
    ui.ok(f"settings {ui.muted(ui.home_path(path))}")
    if harnesses.get("pi").installed():
        check_pi_sandbox(settings)
    try:
        if not kilo_bin:
            raise _SkipKilo
        kpath, changed = kilo.write_provider(settings)
        ui.ok(f"Kilo provider `bonsai` with {len(settings.profiles)} models "
              f"{ui.muted(ui.home_path(kpath) + ('' if changed else ' (unchanged)'))}")
        files = kilo.install_agent_files(settings)
        ui.ok(f"Kilo agent `{cfg.KILO_AGENT}` and command `/bonsai-next` "
              f"{ui.muted(ui.home_path(cfg.kilo_config_dir()))}")
        if kilo_bin:
            changed = ensure_sandbox(kilo_bin, assume_yes) or changed
        if kilo_bin and (changed or any(c for _, c in files)):
            from .runners import restart_daemon_when_free
            restart_daemon_when_free(kilo_bin, "so it picks up the new config")
    except _SkipKilo:
        pass
    except kilo.KiloError as exc:
        ui.fail(str(exc))
        problems += 1
    shell = os.path.basename(os.environ.get("SHELL", ""))
    from . import completion
    if shell in completion.SCRIPTS:
        try:
            if completion.install(shell):
                ui.ok(f"tab completion for {shell} {ui.muted('(' + ui.home_path(completion.script_path(shell)) + ')')}")
            else:
                ui.info(f"tab completion for {shell} is ready; to turn it on (in new terminals):")
                for line in completion.how_to_turn_on(shell):
                    ui.say(line)
        except OSError as exc:
            ui.warn(f"tab completion not set up: {exc}")

    # -- done ----------------------------------------------------------------
    ui.say("")
    if problems:
        ui.say(ui.rule(ui.warn_text(f"{problems} thing{'s' if problems != 1 else ''} left to fix"), "", "warn"))
        ui.hint("fix the items marked above, then rerun: bonsai setup")
        ui.say("")
        return 1
    ui.say(ui.rule(ui.style("ready", "leaf", "bold")))
    ui.say("")
    for cmd, desc in (("bonsai code", "open the agent on the local model in this directory"),
                      ('bonsai task "…"', "let it work through a bigger job, one small task at a time"),
                      ("bonsai status", "see what is loaded and how much memory is left"),
                      ("bonsai eval", "measure it: real problems scored by hidden tests (in a clone)")):
        ui.say(f"    {ui.accent(cmd.ljust(21))}{desc}")
    ui.say("")
    return 0


# --------------------------------------------------------------------------
# uninstall

def safe_to_delete(path: Path) -> bool:
    """Only folders that are clearly bonsai's own: named `bonsai` or directly inside one,
    and never the home folder, one of its parents, or a filesystem root."""
    p = path.resolve()
    home = Path.home().resolve()
    if p == Path(p.anchor):
        return False
    try:
        home.relative_to(p)  # succeeds if p is the home folder or a parent of it
        return False
    except ValueError:
        pass
    return p.name == cfg.APP or p.parent.name == cfg.APP


def _size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def uninstall(assume_yes: bool = False, keep_model: bool = False) -> int:
    """Remove what `bonsai setup` and bonsai itself created. Asks before deleting."""
    import shutil
    from . import server
    settings = Settings.load()

    ui.title("bonsai uninstall")
    # What bonsai owns. Folders shared with other tools (Kilo itself, Homebrew,
    # projects' .bonsai/ folders, a model_dir outside bonsai's data folder) are never touched.
    folders, skipped = [], []
    for p in (cfg.config_dir(), cfg.state_dir(), cfg.log_dir()):
        if p.exists():
            (folders if safe_to_delete(p) else skipped).append(p)
    for p in skipped:
        ui.warn(f"not deleting {p}: it doesn't look like a bonsai folder (check BONSAI_* variables)")
    # A folder inside another listed folder goes with its parent.
    folders = [p for p in folders if not any(q != p and q in p.parents for q in folders)]
    kilo_files = [p for p in (kilo.config_file(),) if p.exists() and kilo.provider_installed()]
    kilo_files += [cfg.kilo_config_dir() / rel for rel in kilo.MANAGED_FILES
                   if (cfg.kilo_config_dir() / rel).exists()]
    models_dir = cfg.data_dir()
    elsewhere = cfg.models_dir(settings)
    elsewhere = None if models_dir.resolve() in (elsewhere.resolve(), *elsewhere.resolve().parents) else elsewhere
    own_model = models_dir.exists() and safe_to_delete(models_dir) and any(models_dir.rglob("*"))
    running = server.is_up(settings)
    autostart = server.autostart_enabled()
    from . import completion
    shell_files = completion.installed_in()

    if not (folders or kilo_files or own_model or running or autostart or shell_files):
        ui.ok("nothing of bonsai is left on this Mac")
        _final_hints()
        return 0

    ui.say("  This removes:")
    if running:
        ui.info(f"the running model server on {settings.base_url} (stopped)")
    if autostart:
        ui.info(f"the login item {ui.home_path(server.launch_agent_path())}")
    for p in kilo_files:
        what = "the `bonsai` provider in" if p.name == "config.json" else "Kilo file"
        ui.info(f"{what} {ui.home_path(p)}")
    for p in shell_files:
        ui.info(f"the tab-completion line in {ui.home_path(p)}")
    for p in folders:
        ui.info(f"{ui.home_path(p)} {ui.muted('(' + ui.size(_size(p)) + ')')}")
    ui.say("")
    if not ui.confirm("Remove these?", default=False, assume_yes=assume_yes):
        ui.info("nothing removed")
        return 1

    if running or server.server_pid(settings):
        with ui.Spinner("stopping the model server") as sp:
            server.stop(settings)
            sp.update(text="model server stopped")
    if autostart:
        server.autostart_off()
        ui.ok("login item removed")
    for p in kilo.remove_integration():
        ui.ok(f"removed the `bonsai` provider from {ui.home_path(p)}" if p.name == "config.json"
              else f"deleted {ui.home_path(p)}")
    k = cfg.find_kilo()
    if k and kilo_files:
        from .runners import restart_daemon_when_free
        restart_daemon_when_free(k, "so it forgets the provider")
    for p in completion.uninstall():
        ui.ok(f"removed the tab-completion line from {ui.home_path(p)}")
    for p in folders:
        shutil.rmtree(p, ignore_errors=True)
        ui.ok(f"deleted {ui.home_path(p)}")

    if own_model:
        model_size = _size(models_dir)
        ui.say("")
        if keep_model:
            ui.info(f"kept the model in {ui.home_path(models_dir)} (--keep-model)")
        elif ui.confirm(f"Also delete the downloaded model in {ui.home_path(models_dir)} ({ui.size(model_size)})? "
                        "This cannot be undone; a new setup downloads it again.",
                        default=False, assume_yes=assume_yes):
            shutil.rmtree(models_dir, ignore_errors=True)
            ui.ok(f"deleted {ui.home_path(models_dir)}")
        else:
            ui.info(f"kept the model in {ui.home_path(models_dir)}")
    if elsewhere and elsewhere.exists():
        ui.info(f"the models in {ui.home_path(elsewhere)} (your model_dir) were left alone")
    _final_hints()
    return 0


def _final_hints() -> None:
    ui.say("")
    ui.heading("Left in place")
    ui.hint("other tools may use them")
    ui.hint("Kilo's sandbox setting in ~/.config/kilo/config.json   (keep it: it protects all Kilo sessions)")
    ui.hint("Homebrew packages:  brew uninstall llama-swap llama.cpp")
    ui.hint("Pi:                 npm uninstall -g @earendil-works/pi-coding-agent")
    ui.hint("Kilo:               npm uninstall -g @kilocode/cli")
    ui.hint("task plans in your projects:  the .bonsai/ folders")
    ui.say("")
    ui.say(f"  Last step, remove the command itself:  {ui.accent('uv tool uninstall bonsai-mac')}"
           f"  {ui.muted('(or: pipx uninstall bonsai-mac)')}")
    ui.say("")
