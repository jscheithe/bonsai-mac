"""Paths, user settings, and the profile table (the single source of truth).

Settings live in ~/.config/bonsai/config.json and are all optional; anything
missing is detected at runtime. Environment variables override the file.
"""
from __future__ import annotations

import glob
import json
import os
import platform
import re
import shutil
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

APP = "bonsai"

MODEL_REPO = "prism-ml/Ternary-Bonsai-2.5-27B-GGUF"
MODEL_FILE = "Ternary-Bonsai-2.5-27B-Q2_0.gguf"
# The exact build the profiles, measurements and bundled chat template were made with.
# Downloads come from this commit and must match this hash, whatever the server says.
# To move to a newer upload: take the commit and the file's SHA-256 and size from
# https://huggingface.co/api/models/<MODEL_REPO>/revision/main?blobs=true, re-measure, update all three.
MODEL_REVISION = "28a7093cc25bc151cc2b284c5570f12ce343fdcf"
MODEL_SHA256 = "84496171ca79d4d33fb45612a2afd8303ec494baf916281023b7dc9cb3b3b9fa"
MODEL_SIZE = 7_673_194_848
MODEL_URL = f"https://huggingface.co/{MODEL_REPO}/resolve/{MODEL_REVISION}/{MODEL_FILE}"
MODEL_MIN_BYTES = 7 * 2**30  # the GGUF is ~7.1 GiB; anything smaller is partial

DEFAULT_PORT = 1235
KILO_PROVIDER = "bonsai"
KILO_AGENT = "bonsai-task"
# Kilo's system prompt plus tool definitions, measured on Kilo 7.x.
KILO_PROMPT_TOKENS = 15_000

# Default time limits in minutes: `bonsai task` per call (an overnight run), eval runs in total.
TASK_MAX_MINUTES = 720
EVAL_MAX_MINUTES = 1440


# --------------------------------------------------------------------------
# Paths

def _xdg(var: str, default: str) -> Path:
    return Path(os.environ.get(var) or Path.home() / default)


def config_dir() -> Path:
    return Path(os.environ.get("BONSAI_CONFIG_DIR") or _xdg("XDG_CONFIG_HOME", ".config") / APP)


def state_dir() -> Path:
    return Path(os.environ.get("BONSAI_STATE_DIR") or _xdg("XDG_STATE_HOME", ".local/state") / APP)


def data_dir() -> Path:
    return _xdg("XDG_DATA_HOME", ".local/share") / APP


def log_dir() -> Path:
    if sys.platform == "darwin" and not os.environ.get("BONSAI_STATE_DIR"):
        return Path.home() / "Library" / "Logs" / APP
    return state_dir() / "logs"


def keep_private() -> None:
    """bonsai's state and log folders, readable only by you. They hold `bonsai code`
    sessions, the server's log and key; other accounts on a Mac can enter your home
    folder and the folders you make there. Made if missing, tightened if looser."""
    for d in {state_dir(), log_dir()}:
        try:
            if not d.exists():
                d.mkdir(parents=True, mode=0o700)
            elif not d.is_symlink() and d.stat().st_uid == os.getuid() and d.stat().st_mode & 0o077:
                d.chmod(0o700)
        except OSError:
            pass        # read-only here (inside a sandbox): the next command outside does it


def kilo_config_dir() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "kilo"


def package_data(name: str) -> Path:
    return Path(__file__).resolve().parent / "data" / name


# --------------------------------------------------------------------------
# Profiles

@dataclass(frozen=True)
class Profile:
    name: str
    context: int
    kv: str                 # KV cache type for K (and for V unless kv_v is set)
    output: int             # tokens a step may generate, reasoning included (Kilo's output reserve)
    reasoning_budget: int   # server-side thinking cap
    wired_gb: float         # measured or estimated system wired memory, 16 GB M1 Pro
    decode: str             # measured decode speed, short → long context
    use: str
    experimental: bool = False   # works, but not reliably on a 16 GB Mac: never a default, warned about
    ubatch: int = 0              # llama-server -ub (tokens per GPU batch); 0 = its default, 512.
                                 # Smaller shrinks the wired compute buffers and slows prefill.
    kv_v: str = ""               # V cache type when it differs from K (an experiment: is it K or V
                                 # whose dequantization slows decode at long context?)
    # Sampling: the model card's recommendation for thinking mode
    # (huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF). Kilo sends none of
    # these, so the server's values are what the model uses.
    temp: float = 1.0
    top_p: float = 0.95
    top_k: int = 20
    min_p: float = 0.0       # llama.cpp defaults to 0.05; the card asks for 0
    presence_penalty: float = 0.0
    repeat_penalty: float = 1.0

    @property
    def sampling_args(self) -> list[str]:
        return ["--temp", f"{self.temp:g}", "--top-p", f"{self.top_p:g}", "--top-k", str(self.top_k),
                "--min-p", f"{self.min_p:g}", "--presence-penalty", f"{self.presence_penalty:g}",
                "--repeat-penalty", f"{self.repeat_penalty:g}"]

    @property
    def model_id(self) -> str:
        return f"{APP}-{self.name}"

    @property
    def model_ref(self) -> str:
        """provider/model, as both harnesses name it ("bonsai" is the provider bonsai writes)."""
        return f"{KILO_PROVIDER}/{self.model_id}"

    @property
    def label(self) -> str:
        kv = self.kv if not self.kv_v or self.kv_v == self.kv else f"K {self.kv}/V {self.kv_v}"
        return f"{self.context // 1024}K {DOT} {kv} KV"


DOT = "·"

# Numbers from the measurements in docs/measurements.md (16 GB M1 Pro). Wired: peaks seen in
# overnight task runs, which run higher than a short benchmark.
# Every profile has an 8K output limit and a 2K reasoning budget: with 4K/1K, 13-25% of
# steps at 25-40K context were cut off (debug-16g), with 2K 2-8%.
PROFILES: dict[str, Profile] = {
    p.name: p
    for p in (
        Profile("lite", 49152, "q4_0", 8192, 2048, 10.6, "8.4 → 4.5 tok/s",
                "leaves ~4 GB for a browser; tasks while you use the Mac"),
        Profile("fast", 49152, "f16", 8192, 2048, 13.3, "8.5 → 7.4 tok/s",
                "fastest; close browsers and big apps"),
        Profile("long", 98304, "q4_0", 8192, 2048, 12.2, "7.0 → 3.3 tok/s",
                "tasks that outgrow 48K; Kilo's task default"),
        Profile("fast64", 65536, "f16", 8192, 2048, 13.5, "8.5 → 6.2 tok/s",
                "f16 at 64K; at the memory cliff, crashed a 16 GB Mac",
                experimental=True, ubatch=256),
        Profile("max", 131072, "q4_0", 8192, 2048, 13.4, "8.3 → 2.5 tok/s",
                "largest window; slower than long, can stall a 16 GB Mac", experimental=True),
    )
}

SAMPLING_KEYS = ("temp", "top_p", "top_k", "min_p", "presence_penalty", "repeat_penalty")

DEFAULT_PROFILE = "lite"
# `bonsai task`: f16 at 48K decodes 20-50% faster than q4_0 at the depths task sessions reach
# and passed in 2.2 and 3.9 h where `long` took 5.9-8.5 h (harness-16g, local-16g, Pi); on the
# hard problem it had all 124 hidden tests in 5.4 h, `long` 123 in 11.3 h (hard-16g). Kilo's ~15K prompt leaves
# too little of a 48K window (debug-16g: `fast` and `lite` restarted tasks at full context),
# so with Kilo the default is `long`. config.json's "task_profile" overrides both.
DEFAULT_TASK_PROFILE = "fast"
KILO_TASK_PROFILE = "long"
HARNESSES = ("auto", "pi", "kilo")   # auto: Pi if installed, else Kilo (see harness.choose)
DEFAULT_HARNESS = "auto"

# Host-RAM caches of llama-server, which are not wired and so end up in swap. The model is
# a hybrid: its 48 linear-attention layers keep a fixed state that cannot be rolled back,
# so llama-server copies it into a "context checkpoint" (150 MiB each) 1-3 times a request.
# Defaults: up to 32 checkpoints a slot (4.7 GiB) plus a prompt cache of 8 GiB, which keeps
# each finished session (KV + its checkpoints, 4.4-6.3 GiB). With the model wired, a 16 GB
# Mac has about 3 GB left for everything else, so that ran 7-11 GB into swap overnight.
CTX_CHECKPOINTS = 6   # 0.9 GiB; enough to step back one turn when Kilo drops old reasoning
SERVER_FLAGS = [
    "-ngl", "99", "-fa", "on", "-np", "1",
    "--jinja",
    "--reasoning-effort", "medium",
    "--reasoning-format", "auto",
    "--no-reasoning-preserve",
    "--no-mmproj",
    # A new session shares only Kilo's prompt with the last one, and the live slot already
    # holds that: the prompt cache was written ~once a session and never read back.
    "--cache-ram", "0",
    "--ctx-checkpoints", str(CTX_CHECKPOINTS),
]
REASONING_BUDGET_MESSAGE = "Enough planning. Produce the final answer now."


# --------------------------------------------------------------------------
# Settings

PROFILE_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")


class ConfigError(ValueError):
    """Unreadable settings or an unknown profile: the command stops with this message."""


def profile_override(profiles: dict, name: str, over, use: str = "custom profile",
                     strict: bool = False) -> "Profile":
    """`profiles[name]` changed by the keys in `over`, or a new profile based on `lite`.

    The same rules apply in config.json and in suite files. Raises ValueError for a bad
    name or a non-object. Unknown keys and values of the wrong type are skipped, or
    raise ValueError with `strict` (suite files, where a typo would skew a measurement)."""
    if not isinstance(over, dict) or not PROFILE_NAME.fullmatch(name or ""):
        raise ValueError(f"profile `{name}`: needs a lower-case name and a JSON object")
    base = profiles.get(name) or replace(PROFILES["lite"], name=name, use=use, decode="–")
    allowed = {}
    for key, value in over.items():
        if key not in Profile.__dataclass_fields__ or key == "name":
            if strict:
                raise ValueError(f"profile `{name}`: unknown key `{key}`")
            continue
        want = type(getattr(base, key))
        if want is float and isinstance(value, int) and not isinstance(value, bool):
            value = float(value)
        if not isinstance(value, want) or isinstance(value, bool) != (want is bool):
            if strict:
                raise ValueError(f"profile `{name}`: `{key}` must be {want.__name__}")
            continue
        allowed[key] = value
    return replace(base, **allowed)


@dataclass
class Settings:
    port: int = DEFAULT_PORT
    llama_server: str = ""      # empty = detect
    llama_swap: str = ""        # empty = detect
    model: str = ""             # empty = detect
    default_profile: str = DEFAULT_PROFILE
    task_profile: str = ""      # empty: DEFAULT_TASK_PROFILE, or KILO_TASK_PROFILE on Kilo
    harness: str = DEFAULT_HARNESS  # "auto", "pi" or "kilo"
    idle_unload_minutes: int = 60
    status_minutes: int = 10     # a status line during long sessions (speed, context, memory); 0 = off
    profiles: dict[str, Profile] = field(default_factory=lambda: dict(PROFILES))

    # -- loading -----------------------------------------------------------
    @classmethod
    def path(cls) -> Path:
        return config_dir() / "config.json"

    @classmethod
    def load(cls) -> "Settings":
        s = cls()
        raw: dict = {}
        p = cls.path()
        if p.exists():
            try:
                raw = json.loads(p.read_text())
            except (OSError, ValueError) as exc:
                raise ConfigError(f"cannot read {p}: {exc}") from None
        for key in ("llama_server", "llama_swap", "model", "default_profile", "task_profile"):
            if isinstance(raw.get(key), str):
                setattr(s, key, raw[key])
        if raw.get("harness") in HARNESSES:
            s.harness = raw["harness"]
        for key in ("port", "idle_unload_minutes", "status_minutes"):
            if isinstance(raw.get(key), int) and not isinstance(raw.get(key), bool):
                setattr(s, key, raw[key])
        # Sampling for every profile: {"sampling": {"temp": 0.7, "top_p": 0.8}}
        sampling = {k: v for k, v in (raw.get("sampling") or {}).items() if k in SAMPLING_KEYS}
        if sampling:
            s.profiles = {n: replace(p, **sampling) for n, p in s.profiles.items()}
        # Profiles can be tweaked or added: {"profiles": {"lite": {"context": 65536}}}
        for name, over in (raw.get("profiles") or {}).items():
            try:
                s.profiles[name] = profile_override(s.profiles, name, over)
            except ValueError:
                continue
        # Environment wins over the file, but is never written back by save().
        s._file_values = {k: getattr(s, k) for k in ("port", "llama_server", "llama_swap", "model", "harness")}
        env = os.environ
        if env.get("BONSAI_PORT", "").isdigit():
            s.port = int(env["BONSAI_PORT"])
        s.llama_server = env.get("BONSAI_LLAMA_SERVER", s.llama_server)
        s.llama_swap = env.get("BONSAI_LLAMA_SWAP", s.llama_swap)
        s.model = env.get("BONSAI_MODEL", s.model)
        if env.get("BONSAI_HARNESS") in HARNESSES:
            s.harness = env["BONSAI_HARNESS"]
        return s

    def save(self) -> Path:
        """Write the scalar settings; existing extra keys (e.g. profiles) are kept."""
        p = self.path()
        p.parent.mkdir(parents=True, exist_ok=True)
        raw = {}
        if p.exists():
            try:
                raw = json.loads(p.read_text())
            except ValueError:
                raw = {}
        file_values = getattr(self, "_file_values", {})
        env_keys = {"port": "BONSAI_PORT", "llama_server": "BONSAI_LLAMA_SERVER",
                    "llama_swap": "BONSAI_LLAMA_SWAP", "model": "BONSAI_MODEL",
                    "harness": "BONSAI_HARNESS"}
        for key in ("port", "llama_server", "llama_swap", "model", "default_profile", "task_profile",
                    "harness", "idle_unload_minutes"):
            value = getattr(self, key)
            env_value = os.environ.get(env_keys.get(key, ""), None)
            if key in env_keys and env_value is not None and str(value) == env_value:
                value = file_values.get(key, value)  # came from the environment: keep the file's value
            raw[key] = value
        p.write_text(json.dumps(raw, indent=2) + "\n")
        return p

    # -- lookups -----------------------------------------------------------
    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def profile(self, name: str | None = None) -> Profile:
        name = name or self.default_profile
        name = name[len(APP) + 1:] if name.startswith(APP + "-") else name
        if name not in self.profiles:
            raise ConfigError(f"unknown profile '{name}' (choose from: {', '.join(self.profiles)})")
        return self.profiles[name]

    def task_profile_for(self, harness: str = "") -> str:
        """The profile `bonsai task` uses on `harness` ("pi", "kilo") unless -p names one."""
        if self.task_profile:
            return self.task_profile
        return KILO_TASK_PROFILE if harness == "kilo" else DEFAULT_TASK_PROFILE

    def profile_for_model(self, model: str) -> Profile | None:
        model_id = model.split("/", 1)[-1]
        for p in self.profiles.values():
            if p.model_id == model_id:
                return p
        return None


# --------------------------------------------------------------------------
# Discovery

def lmstudio_llama_servers() -> list[Path]:
    """LM Studio's bundled llama.cpp builds, newest version first."""
    pattern = str(Path.home() / ".lmstudio/extensions/backends/llama.cpp-mac-arm64-*/llama-server")

    def version_key(path: str):
        m = re.search(r"-(\d+(?:\.\d+)*)/llama-server$", path)
        return tuple(int(x) for x in m.group(1).split(".")) if m else ()

    found = [p for p in glob.glob(pattern) if os.access(p, os.X_OK)]
    return [Path(p) for p in sorted(found, key=version_key, reverse=True)]


def find_llama_server(settings: Settings) -> Path | None:
    if settings.llama_server and os.access(settings.llama_server, os.X_OK):
        return Path(settings.llama_server)
    on_path = shutil.which("llama-server")
    if on_path:
        return Path(on_path)
    lms = lmstudio_llama_servers()
    return lms[0] if lms else None


def find_llama_swap(settings: Settings) -> Path | None:
    if settings.llama_swap and os.access(settings.llama_swap, os.X_OK):
        return Path(settings.llama_swap)
    on_path = shutil.which("llama-swap")
    return Path(on_path) if on_path else None


def default_model_path() -> Path:
    return data_dir() / "models" / MODEL_FILE


def model_candidates(settings: Settings) -> list[Path]:
    out = []
    if settings.model:
        out.append(Path(settings.model).expanduser())
    out.append(default_model_path())
    out.append(Path.home() / ".lmstudio/models" / MODEL_REPO / MODEL_FILE)
    out.extend(Path(p) for p in glob.glob(str(Path.home() / ".lmstudio/models/**" / MODEL_FILE), recursive=True))
    hf = Path.home() / ".cache/huggingface/hub" / ("models--" + MODEL_REPO.replace("/", "--"))
    out.extend(Path(p) for p in glob.glob(str(hf / "snapshots/*" / MODEL_FILE)))
    seen, unique = set(), []
    for p in out:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def find_model(settings: Settings) -> Path | None:
    for p in model_candidates(settings):
        try:
            if p.is_file() and p.stat().st_size >= MODEL_MIN_BYTES:
                return p
        except OSError:
            continue
    return None


def find_kilo() -> Path | None:
    p = shutil.which("kilo")
    return Path(p) if p else None


def chat_template_path() -> Path:
    return package_data("chat_template.jinja")


def is_mac() -> bool:
    return sys.platform == "darwin"


def machine_tag(chip: str | None = None, mem: float | None = None) -> str:
    """'m1pro-16g': chip and memory, short enough for run names, so runs from different
    Macs can sit side by side in one evals/ folder. Without arguments: this machine."""
    if chip is None:
        chip, mem = machine_summary()
    name = re.sub(r"[^a-z0-9]", "", re.sub(r"(?i)^apple\s+", "", chip or "").lower())[:12] or "unknown"
    return f"{name}-{round(mem)}g" if mem else name


def machine_tag_of(machine: str) -> str:
    """The tag for a run.json `machine` value like 'Apple M1 Pro · 16 GB' (older runs)."""
    m = re.match(r"(.*?)\s*·\s*([\d.]+)\s*GB", machine or "")
    return machine_tag(m.group(1), float(m.group(2))) if m else machine_tag(machine or "unknown", None)


def macos_version() -> str:
    return platform.mac_ver()[0] if is_mac() else ""


def machine_summary() -> tuple[str, float | None]:
    """('Apple M1 Pro', 16.0) on a Mac; best effort elsewhere."""
    chip, mem = platform.machine(), None
    if is_mac():
        import subprocess
        try:
            chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                                  text=True, timeout=3).stdout.strip() or chip
            mem = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True,
                                     timeout=3).stdout.strip()) / 2**30
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    else:
        try:
            with open("/proc/meminfo") as fh:
                mem = int(fh.readline().split()[1]) / 2**20
        except (OSError, ValueError, IndexError):
            pass
    return chip, mem
