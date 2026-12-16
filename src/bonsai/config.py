"""Paths, user settings, and the profile table (the single source of truth).

Settings live in ~/.config/bonsai/config.json and are all optional; anything
missing is detected at runtime. Environment variables override the file.
"""
from __future__ import annotations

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

# PrismML's build of llama.cpp: upstream plus the kernels for its own packings of the same
# ternary weights (PQ2_0, PTQ1_0) and the MTP draft head. bonsai downloads this release into
# its data folder when a profile needs it (`bonsai setup`); the SHA-256 is of the archive.
# To move to a newer release: the tag from https://github.com/PrismML-Eng/llama.cpp/releases
# (Bonsai-demo's scripts/download_binaries.sh pins a tested one), the archive's SHA-256, re-measure.
PRISMML_RELEASE = "prism-b12368-cefef7c"
PRISMML_ASSET = f"llama-{PRISMML_RELEASE}-bin-macos-arm64.tar.gz"
PRISMML_SHA256 = "374fed1bdc94e078476e3c4eb9d83a2747cec2c132e591d41292141a8da80a6f"
PRISMML_SIZE = 13_241_355
PRISMML_URL = f"https://github.com/PrismML-Eng/llama.cpp/releases/download/{PRISMML_RELEASE}/{PRISMML_ASSET}"
# "custom": a llama-server you built yourself, named by the custom_server setting; for a file
# that neither release loads yet (a model's build_steps say how to build it; build_text).
RUNTIMES = ("upstream", "prismml", "custom")   # llama.cpp as Homebrew ships it; PrismML's build of it

# Speculative decoding (a profile's "spec"): llama-server's --spec-type values bonsai knows.
# ngram-mod drafts from text already in the context (no memory, no extra file); draft-mtp
# drafts with the model's own MTP head (a file that carries one, on the build its Model
# names). Output is the same as without; only speed changes. The draft settings below are
# PrismML's measured ones for Bonsai on Metal (presets/llama.cpp/mtp-metal.json): 1 token,
# kept only at p >= 0.6; a model may carry its own (Model.mtp_draft, mtp_p_min).
SPEC_TYPES = ("ngram-mod", "draft-mtp")
MTP_DRAFT_MAX = 1
MTP_DRAFT_P_MIN = 0.6


@dataclass(frozen=True)
class Model:
    """One pinned GGUF file. The Bonsai files hold the same weights packed differently,
    so they give the same answers at different speed and size (docs/measurements.md)."""
    key: str                # what profiles name ("model": "bonsai-ptq1")
    file: str
    sha256: str
    size: int
    label: str              # short, for tables: "Q2_0", "PTQ1_0 + MTP"
    runtime: str = "upstream"    # "prismml": only PrismML's llama.cpp loads it; "custom": a build of your own
    mtp: bool = False            # carries the MTP draft head (speculative decoding: spec "draft-mtp")
    repo: str = MODEL_REPO
    revision: str = MODEL_REVISION
    name: str = "Ternary Bonsai 2.5 27B"   # the model, for the server's list
    short: str = "Bonsai 27B"              # the model, for Kilo's model picker
    template: str = "chat_template.jinja"  # bonsai's own (in data/); "": the one in the GGUF
    kv_kib: int = 64             # KV cache a token at f16, KiB (only full-attention layers keep one)
    moe_layers: int = 0          # layers with experts, which a profile's cpu_moe may move; 0: dense
    expert_gib: float = 0.0      # the experts of one layer, GiB: what each layer of cpu_moe unwires
    family: str = "bonsai"       # the model (FAMILIES) whose profiles may load it
    folder: str = ""             # the file's folder in the repository
    parts: tuple = ()            # the further files of a split GGUF, (file, sha256, size) each: kept
                                 # beside the first, which is the one llama-server is given
    server_args: tuple = ()      # llama-server flags this model needs
    effort: str = "medium"       # llama-server --reasoning-effort: a level the model's template knows
    min_build: int = 0           # the oldest llama.cpp build that runs it (0: any bonsai supports)
    mtp_runtime: str = "prismml"  # the llama-server that drafts with its MTP head
    mtp_min_build: int = 0        # the oldest upstream build whose drafting with that head is right
    mtp_draft: int = MTP_DRAFT_MAX     # draft-mtp defaults for this model: most tokens a draft,
    mtp_p_min: float = MTP_DRAFT_P_MIN  # and the probability below which a drafted token is dropped
    build_hint: str = ""          # runtime "custom": which llama.cpp to build for it (build_text),
    build_steps: tuple = ()       # and the shell commands that build it, one a line

    @property
    def url(self) -> str:
        return self.url_of(self.file)

    def url_of(self, name: str) -> str:
        """Where the file `name` (this one or one of its parts) is downloaded from."""
        return f"https://huggingface.co/{self.repo}/resolve/{self.revision}/{self.folder + '/' if self.folder else ''}{name}"

    @property
    def total_size(self) -> int:
        return self.size + sum(size for _, _, size in self.parts)

    @property
    def min_bytes(self) -> int:
        """Smaller than this is a partial download."""
        return self.size * 9 // 10


def _bonsai(key: str, packing: str, sha256: str, size: int, runtime: str, mtp: bool = False) -> Model:
    return Model(key, f"Ternary-Bonsai-2.5-27B-{packing}{'-mtp' if mtp else ''}.gguf", sha256, size,
                 packing + (" + MTP" if mtp else ""), runtime, mtp)


# Qwen4's n-gram table stays on the CPU, memory-mapped and read from the SSD as needed (Unsloth's
# guide); its derivatives keep the same table.
QWEN4_SERVER_ARGS = ("-ot", "per_layer_token_embd=CPU", "--load-mode", "mmap", "--lazy-mode", "on")
# PrismML's port of upstream's Qwen4 support (branch codex/qwen4-upstream-20261204, not in a
# release yet): what AitherZeal needs, built by hand (MODELS["aitherzeal"].build_steps).
PRISMML_QWEN4_COMMIT = "938a15ff9e26e2d016cb4310bdfa8eddda72f7cc"
CUSTOM_SRC = "~/src/llama.cpp-prism-qwen4"   # where build_steps put it

# Same commit as MODEL_REVISION. PTQ1_0 is the tightest packing (1.68 GB less than Q2_0),
# PQ2_0 the one PrismML's demo uses on Metal; both need PrismML's build. The -mtp files add
# the draft head (+0.24 GB) and need PrismML's build for drafting with it.
MODELS: dict[str, Model] = {m.key: m for m in (
    _bonsai("bonsai", "Q2_0", MODEL_SHA256, MODEL_SIZE, "upstream"),
    _bonsai("bonsai-pq2", "PQ2_0", "103a11c94324029d8bae3f8152f30bba414730064cfb77438f8589db72e1aa85",
            7_253_354_848, "prismml"),
    _bonsai("bonsai-ptq1", "PTQ1_0", "929560ec9d37cf3cadd4b00cc87b51c570082a628dd830b4692dc0b2ed18dbbe",
            5_993_834_848, "prismml"),
    _bonsai("bonsai-mtp", "Q2_0", "b0f83de8481c3200c529aef5fb495dbfedf2a4a3f017f7a3ea0a69c67be1d306",
            7_912_178_944, "prismml", mtp=True),
    _bonsai("bonsai-pq2-mtp", "PQ2_0", "ededc9fc0a8a6a8dd30914d107b2d2ce7674d789f1d05a1a481f240609aa6c23",
            7_492_338_944, "prismml", mtp=True),
    _bonsai("bonsai-ptq1-mtp", "PTQ1_0", "e0fc5f3d47b9c926d52677d303b19df356a2376614b3e1cb9973865fc04ca431",
            6_232_818_944, "prismml", mtp=True),
    # A second model to compare with Bonsai (docs/measurements.md, "Qwen4 35B-A3B"):
    # Qwen4-35B-A3B (3 Dec 2026), a mixture of experts that reads 3B of its 35B parameters a
    # token (40 layers, 10 with a KV cache of 2 heads of 256, so 20 KiB a token at f16) plus a
    # 20B-parameter n-gram table ("engram") that is looked up, not multiplied. In
    # Unsloth's split GGUF the table is the second file (IQ4_NL, 11.5 GB, the same in every
    # quant); llama.cpp keeps it on the CPU and reads it from the SSD as needed, so only the
    # first file (11.9 GB) is on the GPU. Needs llama.cpp b12969 or later; its template knows
    # the efforts xhigh, high, low and off. Apache 2.0.
    Model("qwen4", "Qwen4-35B-A3B-UD-IQ2_XXS-00001-of-00002.gguf",
          "514843cfeff9b3d621db01b91ede4607b8796b2a3ad84a22120914bbc1cfa295", 11_876_524_128,
          "Qwen4 UD-IQ2_XXS", repo="unsloth/Qwen4-35B-A3B-GGUF",
          revision="85a51187d937d87d799be9a10fa30732ee31432c", folder="UD-IQ2_XXS",
          parts=(("Qwen4-35B-A3B-UD-IQ2_XXS-00002-of-00002.gguf",
                  "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4", 11_520_258_240),),
          name="Qwen4 35B-A3B", short="Qwen4 35B-A3B", template="", kv_kib=20, moe_layers=40,
          expert_gib=0.23, family="qwen4", effort="high", min_build=12969,
          # Every Unsloth quant carries Qwen4's MTP head (this upload: the 4 December one, before
          # Unsloth's 7 December update of the head). Upstream llama.cpp drafts with it; builds
          # before 13005 (5 December, #33702 and #33778) fed the head the wrong hidden input.
          # Unsloth recommends 2 tokens a draft and no probability cut.
          mtp=True, mtp_runtime="upstream", mtp_min_build=13005, mtp_draft=2, mtp_p_min=0.0,
          server_args=QWEN4_SERVER_ARGS),
    # A candidate third model (16g-showdown-candidates): AitherZeal-35B v2, Qwen4-35B-A3B with its routed
    # experts trained to ternary weights (distillation, then quantization-aware training against
    # the frozen original), as Bonsai's are, where the IQ2_XXS files compress them after
    # training. 1.75 bits a weight in PrismML's PTQ1_0 packing: 8.8 GiB of the 21.9 GiB file go
    # to the GPU, against 11.1 GiB for Qwen4's IQ2_XXS, so every expert can stay there; the rest
    # is its n-gram table (Q5_0, 13.1 GiB), kept on the SSD as Qwen4's is. Its vendor publishes
    # scores from its own suite only, and runs it in its own engine (CUDA, Vulkan, NEON; no
    # Metal). Neither llama.cpp release loads it on a Mac: upstream has PTQ1_0 since build 13279
    # but only on the CPU, and PrismML's release (b12368) has the Metal kernels but predates
    # Qwen4's tokenizer. PrismML's branch that ported upstream's Qwen4 has both. Apache 2.0.
    # v2, not v2.1: the vendor's daily driver for coding and tool calls; v2.1 is its research
    # line, and its card reports 2 of 5 tool calls (v2: 5 of 5) and loops on 4 of 5 canaries.
    Model("aitherzeal", "AitherZeal-35B-v2-PTQ1_0-MoTE.gguf",
          "100ba4d5f1bcc919d419416a03ae137d26d902785e11f52207d28cbfbf97c637", 23_550_832_512,
          "AitherZeal PTQ1_0", runtime="custom",
          repo="Aitherium/AitherZeal-35B-Orchestrator-v2-PTQ1_0-MoTE",   # renamed from …-v2-PTQ1_0-MoTE
          revision="86133022ac0c874706012520e2c2a85e201efa12",
          name="AitherZeal 35B-A3B", short="AitherZeal 35B-A3B", template="", kv_kib=20, moe_layers=40,
          expert_gib=0.20, family="qwen4", effort="high", server_args=QWEN4_SERVER_ARGS,
          build_hint="PrismML's llama.cpp at its Qwen4 port",
          build_steps=(f"git clone https://github.com/PrismML-Eng/llama.cpp {CUSTOM_SRC}",
                       f"cd {CUSTOM_SRC}",
                       f"git checkout {PRISMML_QWEN4_COMMIT}",
                       "cmake -B build -DLLAMA_CURL=OFF",
                       "cmake --build build -j --target llama-server")),
)}
def build_text(m: Model, indent: str = "    ") -> str:
    """How to build the llama-server a runtime "custom" model needs: a sentence, then one
    command a line, then the setting that names the result (for ui.fail / ui.hint)."""
    if not m.build_steps:
        return ""
    server = f"{CUSTOM_SRC}/build/bin/llama-server"
    return "\n".join([f"Build {m.build_hint or 'a llama-server that loads it'} (~10 min):"]
                      + [indent + "  " + s for s in m.build_steps]
                      + [indent + 'then add to ~/.config/bonsai/config.json (or set BONSAI_CUSTOM_SERVER):',
                         indent + f'  "custom_server": "{server}"'])


# The file a profile loads unless it names another: PTQ1_0, the smallest packing. It decodes
# 7% slower than PQ2_0 but wires 1.2 GB less, which buys a larger window in every profile
# (16g-profile-design, docs/measurements.md). Q2_0 ("bonsai") is the upstream-only file.
DEFAULT_MODEL = "bonsai-ptq1"    # FAMILIES["bonsai"].file


@dataclass(frozen=True)
class Family:
    """A model as `bonsai model` picks it: four profiles, one for each of CATEGORIES, named
    prefix + category. `-p fast` means the chosen model's fast, `-p qwen4:fast` Qwen4's."""
    key: str
    name: str
    prefix: str
    file: str       # the MODELS key its profiles load
    about: str


CATEGORIES = ("lite", "fast", "long", "max")
FAMILIES: dict[str, Family] = {f.key: f for f in (
    Family("bonsai", "Ternary Bonsai 2.5 27B", "", "bonsai-ptq1",
           "PTQ1_0 on PrismML's llama.cpp: the default"),
    Family("qwen4", "Qwen4 35B-A3B", "qwen4-", "qwen4",
           "a 2-bit MoE, llama.cpp b12969+: about twice as fast; experimental"),
)}
DEFAULT_FAMILY = "bonsai"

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
    model: str = DEFAULT_MODEL   # a key of MODELS: which file (packing) the profile loads
    runtime: str = ""            # a RUNTIMES name; empty: what the model needs (MODELS)
    spec: str = ""               # speculative decoding: SPEC_TYPES, comma-separated; empty = off
    spec_draft: int = 0          # most tokens a draft-mtp draft may have; 0 = the model's (Model.mtp_draft)
    cpu_moe: int = 0             # llama-server --n-cpu-moe (a mixture-of-experts model): the experts of
                                 # this many layers stay in ordinary, pageable memory and run on the CPU
    attn_rot: bool = True        # llama.cpp rotates Q, K and V (Hadamard) before a quantized KV cache,
                                 # for accuracy at some decode cost; false sets LLAMA_ATTN_ROT_DISABLE=1
                                 # for the profile's server. No effect on an f16 cache.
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
    def weights(self) -> Model:
        return MODELS[self.model]

    @property
    def server_runtime(self) -> str:
        """Which llama-server runs the profile: the one named, else the one the file needs,
        and PrismML's for drafting with the MTP head."""
        if self.runtime:
            return self.runtime
        if self.weights.runtime != "upstream":
            return self.weights.runtime
        return self.weights.mtp_runtime if "draft-mtp" in self.spec_types else "upstream"

    @property
    def spec_types(self) -> list[str]:
        return [t.strip() for t in self.spec.split(",") if t.strip()]

    @property
    def spec_args(self) -> list[str]:
        types = self.spec_types
        if not types:
            return []
        args = ["--spec-type", ",".join(types)]
        if "draft-mtp" in types:
            args += ["--spec-draft-n-max", str(self.spec_draft or self.weights.mtp_draft),
                     "--spec-draft-p-min", f"{self.weights.mtp_p_min:g}"]
        return args   # ngram-mod keeps llama.cpp's defaults: 24-token match, 48-64-token drafts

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
        return f"{self.context // 1024}K {DOT} {kv} KV" + (f" {DOT} {self.runs_on}" if self.runs_on else "")

    @property
    def runs_on(self) -> str:
        """What differs from the default build, file and decoding: '' or e.g. 'PTQ1_0 + MTP, n-gram drafts'."""
        parts = []
        if self.model != FAMILIES[self.weights.family].file or self.server_runtime != self.weights.runtime:
            label = self.weights.label.replace(" + MTP", "") if "draft-mtp" in self.spec_types else self.weights.label
            parts.append(label + (" on PrismML's llama.cpp" if self.server_runtime == "prismml"
                                  and self.weights.runtime != "prismml" else ""))
        if "ngram-mod" in self.spec_types:
            parts.append("n-gram drafts")
        if "draft-mtp" in self.spec_types:
            parts.append(f"MTP drafts of {self.spec_draft}" if self.spec_draft else "MTP drafts")
        if not self.attn_rot and self.kv != "f16":
            parts.append("no KV rotation")
        return ", ".join(parts)

    def problem(self) -> str:
        """Why the profile can't run as written ('' if it can)."""
        if self.model not in MODELS:
            return f"profile `{self.name}`: unknown model `{self.model}` (one of: {', '.join(MODELS)})"
        if self.runtime and self.runtime not in RUNTIMES:
            return f"profile `{self.name}`: runtime must be one of: {', '.join(RUNTIMES)}"
        bad = [t for t in self.spec_types if t not in SPEC_TYPES]
        if bad:
            return f"profile `{self.name}`: unknown spec `{bad[0]}` (one of: {', '.join(SPEC_TYPES)})"
        if "draft-mtp" in self.spec_types and not self.weights.mtp:
            return (f"profile `{self.name}`: spec draft-mtp needs a model with the MTP head "
                    f"({', '.join(k for k, m in MODELS.items() if m.mtp)})")
        if self.weights.runtime != "upstream" and self.server_runtime != self.weights.runtime:
            return f"profile `{self.name}`: {self.weights.label} needs runtime {self.weights.runtime}"
        if ("draft-mtp" in self.spec_types and self.weights.mtp_runtime != "upstream"
                and self.server_runtime == "upstream"):
            return f"profile `{self.name}`: drafting with {self.weights.label}'s MTP head needs runtime {self.weights.mtp_runtime}"
        if not 0 <= self.cpu_moe <= self.weights.moe_layers:
            return (f"profile `{self.name}`: cpu_moe must be 0 to {self.weights.moe_layers} for {self.weights.label}"
                    if self.weights.moe_layers else f"profile `{self.name}`: cpu_moe needs a mixture-of-experts model")
        return ""


DOT = "·"

# Numbers from the measurements in docs/measurements.md (16 GB M1 Pro, 16g-profile-design).
# Wired: the highest of a benchmark's and an overnight task run's peaks, where both ran.
# Every profile has an 8K output limit and a 2K reasoning budget: with 4K/1K, 13-25% of
# steps at 25-40K context were cut off (debug-16g), with 2K 2-8%.
# Bonsai on PTQ1_0: f16 for fast, which decodes 1.5-2x faster than q4_0 at the
# depths task sessions reach; q4_0 for the large windows. A GPU batch of 256 (-ub) shrinks
# the compute buffers by ~0.8 GB at no cost in prefill on PTQ1_0 (54.7 against 54.5 tok/s):
# 64K wired 11.9 GB with it, 48K 11.7 (without it 10.9-11.8). lite's 9.6 is an estimate
# (64K q4_0 wired 9.3-10.0), to be benchmarked. The q4_0 caches wire little but slow down deep.
PROFILES: dict[str, Profile] = {
    p.name: p
    for p in (
        # fast was 64K for a day: the same JSON-pointer task took 4h15m there against 1h42m at
        # 48K, its sessions ran to 59.6K at 9.5 tok/s and memory stayed at "warn", and the
        # deeper window did not finish the hard task sooner (16g-profile-design, day 2). lite
        # keeps the window (Kilo's prompt needs 48K) and saves ~2 GB on a q4_0 cache instead,
        # as qwen4-lite does with more experts on the CPU; decode from the 64K q4_0 bench.
        Profile("lite", 49152, "q4_0", 8192, 2048, 9.6, "13.0 → 7.0 tok/s",
                "leaves ~6 GB for a browser; slower when deep", ubatch=256),
        Profile("fast", 49152, "f16", 8192, 2048, 11.7, "14.6 → 10.2 tok/s",
                "the task default: 48K at f16; close browsers and big apps", ubatch=256),
        Profile("long", 131072, "q4_0", 8192, 2048, 10.7, "13.0 → 4.6 tok/s",
                "tasks that outgrow 64K; Kilo's task default; slow when full"),
        Profile("max", 196608, "q4_0", 8192, 2048, 12.7, "13.0 → 1.9 tok/s",
                "largest window; very slow when full, can stall a 16 GB Mac", experimental=True),
        # Qwen4-35B-A3B (MODELS["qwen4"]). Its n-gram table and the experts on the CPU are
        # mapped files that share what memory is left, so fewer layers on the CPU is not
        # faster: 8 decoded at 17 tok/s against 10's 22, at "warn" pressure. 128K at f16 (14
        # layers) read 115 GB back from the SSD and crashed at 126K, 256K at q8_0 didn't load;
        # at q4_0, 96K (14 layers) and 192K (18) stay near 11 GB and above 11 tok/s when full
        # (16g-profile-design, day 2). Sampling: the model card's thinking
        # set (Bonsai's), with min_p 0.01 as Unsloth advises for its 2-bit and smaller files.
        Profile("qwen4-lite", 49152, "f16", 8192, 2048, 10.6, "20.6 → 13.4 tok/s",
                "leaves ~5 GB; experts of 18 layers on the CPU", model="qwen4", cpu_moe=18, min_p=0.01),
        Profile("qwen4-fast", 49152, "f16", 8192, 2048, 12.2, "22.8 → 20.8 tok/s",
                "the task default; experts of 10 layers on the CPU", model="qwen4", cpu_moe=10, min_p=0.01),
        Profile("qwen4-long", 98304, "q4_0", 8192, 2048, 10.9, "15.7 → 14.9 tok/s",
                "96K, Kilo's task default; experts of 14 layers on the CPU", model="qwen4", cpu_moe=14,
                min_p=0.01),
        Profile("qwen4-max", 196608, "q4_0", 8192, 2048, 11.2, "12.3 → 11.0 tok/s",
                "192K; experts of 18 layers on the CPU", experimental=True, model="qwen4", cpu_moe=18,
                min_p=0.01),
    )
}

SAMPLING_KEYS = ("temp", "top_p", "top_k", "min_p", "presence_penalty", "repeat_penalty")

DEFAULT_PROFILE = "lite"
# `bonsai task`, the category: each model's fast. On Bonsai, f16 decodes 20-50% faster than
# q4_0 at the depths task sessions reach and passed in 2.2 and 3.9 h where `long` took 5.9-8.5
# h (harness-16g, local-16g, Pi; Q2_0 at 48K then). Kilo's ~15K prompt leaves too little of
# a 48K window (debug-16g: `fast` and `lite` restarted tasks at full context), so with Kilo
# the default is `long`. config.json's "task_profile" overrides both.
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
    # A new profile: 48K on an f16 cache with llama-server's own GPU batch (lite's values
    # until December 2026), pinned so a suite's profile means what it says whatever lite is.
    base = profiles.get(name) or replace(PROFILES["lite"], name=name, use=use, decode="–", ubatch=0,
                                         context=49152, kv="f16", wired_gb=11.0)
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
    prof = replace(base, **allowed)
    if prof.problem():
        if strict:
            raise ValueError(prof.problem())
        prof = replace(prof, **{k: getattr(base, k) for k in ("model", "runtime", "spec", "spec_draft", "cpu_moe")})
    return prof


@dataclass
class Settings:
    port: int = DEFAULT_PORT
    llama_server: str = ""      # empty = detect
    llama_swap: str = ""        # empty = detect
    model_dir: str = ""         # the one folder models are looked for in and downloaded to; empty = models_dir()
    model: str = DEFAULT_FAMILY  # a key of FAMILIES: whose profiles `-p lite` … `-p max` mean (`bonsai model`)
    default_profile: str = DEFAULT_PROFILE
    task_profile: str = ""      # empty: DEFAULT_TASK_PROFILE, or KILO_TASK_PROFILE on Kilo
    harness: str = DEFAULT_HARNESS  # "auto", "pi" or "kilo"
    prismml_server: str = ""    # PrismML's llama-server; empty = the one `bonsai setup` downloads
    custom_server: str = ""     # a llama-server you built, for runtime "custom" (build_text says how)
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
        for key in ("llama_server", "llama_swap", "model_dir", "default_profile", "task_profile", "prismml_server",
                    "custom_server"):
            if isinstance(raw.get(key), str):
                setattr(s, key, raw[key])
        if raw.get("model") in FAMILIES:
            s.model = raw["model"]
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
        s._file_values = {k: getattr(s, k) for k in ("port", "llama_server", "llama_swap", "model_dir", "harness",
                                                     "prismml_server", "custom_server", "model")}
        env = os.environ
        if env.get("BONSAI_PORT", "").isdigit():
            s.port = int(env["BONSAI_PORT"])
        s.llama_server = env.get("BONSAI_LLAMA_SERVER", s.llama_server)
        s.llama_swap = env.get("BONSAI_LLAMA_SWAP", s.llama_swap)
        s.model_dir = env.get("BONSAI_MODEL_DIR", s.model_dir)
        s.prismml_server = env.get("BONSAI_PRISMML_SERVER", s.prismml_server)
        s.custom_server = env.get("BONSAI_CUSTOM_SERVER", s.custom_server)
        if env.get("BONSAI_MODEL") in FAMILIES:
            s.model = env["BONSAI_MODEL"]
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
                    "llama_swap": "BONSAI_LLAMA_SWAP", "model_dir": "BONSAI_MODEL_DIR",
                    "harness": "BONSAI_HARNESS", "prismml_server": "BONSAI_PRISMML_SERVER",
                    "custom_server": "BONSAI_CUSTOM_SERVER", "model": "BONSAI_MODEL"}
        raw.pop("weights", None)    # another packing for every profile: the models took its place
        for key in ("port", "llama_server", "llama_swap", "model_dir", "model", "default_profile", "task_profile",
                    "harness", "idle_unload_minutes", "prismml_server", "custom_server"):
            value = getattr(self, key)
            env_value = os.environ.get(env_keys.get(key, ""), None)
            if key in env_keys and env_value is not None and str(value) == env_value:
                value = file_values.get(key, value)  # came from the environment: keep the file's value
            if key in ("prismml_server", "custom_server", "model_dir") and not value and key not in raw:
                continue    # new keys: written only once set
            raw[key] = value
        p.write_text(json.dumps(raw, indent=2) + "\n")
        return p

    # -- lookups -----------------------------------------------------------
    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def family(self) -> Family:
        return FAMILIES[self.model]

    def resolve(self, name: str | None = None) -> str:
        """A profile's name from what a user or a suite line gives: a category (`fast`: the
        chosen model's), model:category (`qwen4:fast`), a name, or a server model id
        (`bonsai-fast`). Raises ConfigError for an unknown model or category."""
        name = name or self.default_profile
        if name.startswith(APP + "-") and name[len(APP) + 1:] in self.profiles:
            return name[len(APP) + 1:]
        fam, sep, cat = name.partition(":")
        if sep:
            if fam not in FAMILIES:
                raise ConfigError(f"unknown model '{fam}' (choose from: {', '.join(FAMILIES)})")
            if cat not in CATEGORIES:
                raise ConfigError(f"unknown profile '{cat}' (choose from: {', '.join(CATEGORIES)})")
            return FAMILIES[fam].prefix + cat
        return self.family.prefix + name if name in CATEGORIES else name

    def profile(self, name: str | None = None) -> Profile:
        name = self.resolve(name)
        if name not in self.profiles:
            raise ConfigError(f"unknown profile '{name}' (choose from: {', '.join(CATEGORIES)}, "
                              f"model:profile such as qwen4:fast, or one of {', '.join(self.profiles)})")
        return self.profiles[name]

    def model_profiles(self, family: str = "") -> list[Profile]:
        """A model's four profiles (the chosen model's without one), lite to max."""
        prefix = FAMILIES[family or self.model].prefix
        return [self.profiles[prefix + c] for c in CATEGORIES if prefix + c in self.profiles]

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

def find_llama_server(settings: Settings, runtime: str = "upstream") -> Path | None:
    if runtime == "prismml":
        return find_prismml_server(settings)
    if runtime == "custom":
        path = Path(settings.custom_server).expanduser() if settings.custom_server else None
        return path if path and os.access(path, os.X_OK) else None
    if settings.llama_server and os.access(settings.llama_server, os.X_OK):
        return Path(settings.llama_server)
    on_path = shutil.which("llama-server")
    return Path(on_path) if on_path else None


def prismml_dir() -> Path:
    """Where `bonsai setup` unpacks PrismML's release: one folder per release."""
    return data_dir() / "runtimes" / PRISMML_RELEASE


def find_prismml_server(settings: Settings) -> Path | None:
    if settings.prismml_server and os.access(settings.prismml_server, os.X_OK):
        return Path(settings.prismml_server)
    p = prismml_dir() / "llama-server"
    return p if os.access(p, os.X_OK) else None


def find_llama_swap(settings: Settings) -> Path | None:
    if settings.llama_swap and os.access(settings.llama_swap, os.X_OK):
        return Path(settings.llama_swap)
    on_path = shutil.which("llama-swap")
    return Path(on_path) if on_path else None


def models_dir(settings: Settings | None = None) -> Path:
    """The one folder bonsai looks for models in and downloads them to: the model_dir
    setting (`bonsai setup --model-dir`), else ~/.local/share/bonsai/models."""
    if settings and settings.model_dir:
        return Path(settings.model_dir).expanduser()
    return data_dir() / "models"


def model_path(settings: Settings | None = None, key: str = DEFAULT_MODEL) -> Path:
    """Where `key`'s first file is, or goes."""
    return models_dir(settings) / MODELS[key].file


def find_model(settings: Settings, key: str = DEFAULT_MODEL) -> Path | None:
    """The model's first file, where it and its parts (a split GGUF) all are."""
    m = MODELS[key]
    p = model_path(settings, key)
    try:
        if p.is_file() and p.stat().st_size >= m.min_bytes and all(
                (p.parent / f).is_file() and (p.parent / f).stat().st_size >= size * 9 // 10
                for f, _, size in m.parts):
            return p
    except OSError:
        pass
    return None


def find_kilo() -> Path | None:
    p = shutil.which("kilo")
    return Path(p) if p else None


def chat_template_path(key: str = DEFAULT_MODEL) -> Path | None:
    """The chat template bonsai gives llama-server for this model; None: the GGUF's own."""
    name = MODELS[key].template
    return package_data(name) if name else None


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
