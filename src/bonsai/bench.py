"""`bonsai bench`: measure speed and memory per profile on this machine.

For each profile: load time, then a few prompt sizes. Prefill and decode
speeds come from llama-server's own `timings`; memory is sampled every second
while the request runs (peak wired, lowest free, swap, memory held compressed,
and the model server's own footprint). Eval suites run the same measurement
from `bench` lines (evals/suites.py).
"""
from __future__ import annotations

import json
import random
import threading
import time
import urllib.error
from dataclasses import asdict, dataclass

from . import config as cfg
from . import server, ui
from .config import Profile, Settings

PARAGRAPH = ("The engineer reviews the repository, reads the build logs, runs the unit tests, and "
             "writes a short summary of every change, noting risks and follow-up work. ")
CHARS_PER_TOKEN = 4.6
PAGED_IN_NOTE_GB = 0.5   # more read back from disk during one request: worth a warning


def kv_text(profile) -> str:
    """'q4_0', or 'f16/q4_0' when K and V differ."""
    return profile.kv if not profile.kv_v or profile.kv_v == profile.kv else f"{profile.kv}/{profile.kv_v}"


@dataclass
class Sample:
    profile: str
    context: int
    kv: str
    target_tokens: int
    prompt_tokens: int = 0
    prefill_tps: float = 0.0
    decode_tps: float = 0.0
    decode_tokens: int = 0
    wall_s: float = 0.0
    load_s: float = 0.0
    peak_wired_gb: float = 0.0
    min_free_gb: float = 0.0
    swap_growth_gb: float = 0.0
    pressure: str = ""
    peak_swap_gb: float = 0.0
    peak_compressed_gb: float = 0.0
    peak_server_footprint_gb: float = 0.0
    paged_in_gb: float = 0.0    # read back from disk while the request ran (weights not wired: cpu_moe)
    cpu_moe: int = 0            # layers whose experts ran on the CPU
    ubatch: int = 0
    error: str = ""
    weights: str = ""            # MODELS key, when not the default file
    spec: str = ""               # speculative decoding, when on
    draft_tokens: int = 0        # drafted and accepted tokens (llama-server's timings)
    draft_accepted: int = 0


SLEEP_GAP_SECONDS = 60   # wall clock ahead of the monotonic one by more than this: the Mac slept


def slept_seconds(start_monotonic: float, start_wall: float) -> float:
    """How long the Mac slept since the two starts (0 if not noticeably). The monotonic clock
    stops during sleep, the wall clock doesn't; llama-server's timings include the sleep, so a
    prompt the Mac slept through reads as a prefill of a few tokens a second (16g-prismml,
    2026-12-15: 3 tok/s at 02:48, after the queue's previous suite released its caffeinate)."""
    gap = (time.time() - start_wall) - (time.monotonic() - start_monotonic)
    return gap if gap > SLEEP_GAP_SECONDS else 0.0


class MemorySampler:
    def __init__(self, interval: float = 1.0):
        self.interval = interval
        self.samples: list[server.Memory] = []
        self.footprints: list[int] = []
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            m = server.memory()
            if m:
                self.samples.append(m)
                self.footprints.append(server.model_footprint())
            self._stop.wait(self.interval)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join(timeout=3)

    def peaks(self) -> tuple[float, float, float]:
        """GiB: swap in use, memory held compressed, the model server's footprint."""
        if not self.samples:
            return 0.0, 0.0, 0.0
        return (max(s.swap_used for s in self.samples) / 2**30, max(s.stored for s in self.samples) / 2**30,
                max(self.footprints, default=0) / 2**30)

    def paged_in(self) -> float:
        """GiB read back from disk between the first sample and the last."""
        if len(self.samples) < 2:
            return 0.0
        return max(0, self.samples[-1].pageins - self.samples[0].pageins) / 2**30

    def summary(self, baseline_swap: int) -> tuple[float, float, float, str]:
        if not self.samples:
            return 0.0, 0.0, 0.0, ""
        order = {"": 0, "normal": 0, "warn": 1, "critical": 2}
        worst = max((s.pressure for s in self.samples), key=lambda p: order.get(p, 0))
        return (max(s.wired for s in self.samples) / 2**30,
                min(s.free for s in self.samples) / 2**30,
                max(0, max(s.swap_used for s in self.samples) - baseline_swap) / 2**30,
                worst)


def make_prompt(tokens: int) -> str:
    nonce = f"[run {random.randrange(1 << 30):x}] "  # defeats the server's prompt cache
    text = (PARAGRAPH * (int(tokens * CHARS_PER_TOKEN) // len(PARAGRAPH) + 1))[: int(tokens * CHARS_PER_TOKEN)]
    # Ask for more text than any max_tokens used, so decode is timed over all of them.
    return nonce + text + "\n\nSummarize the text above in about 300 words."


def request(settings: Settings, model_id: str, prompt: str, max_tokens: int) -> dict:
    return server.call(settings, "/v1/chat/completions",
                       {"model": model_id, "max_tokens": max_tokens, "temperature": 0,
                        "messages": [{"role": "user", "content": prompt}]}, timeout=4 * 3600)


def accepted(s: Sample) -> str:
    """'62%': the share of drafted tokens the model kept ('–' without drafts)."""
    return f"{100 * s.draft_accepted / s.draft_tokens:.0f}%" if s.draft_tokens else "–"


def usable(profile: Profile, max_tokens: int) -> int:
    """The largest prompt a profile can be measured with: its window less the answer and a margin."""
    return profile.context - max_tokens - 512


def bench_profile(settings: Settings, profile: Profile, sizes: list[int], max_tokens: int) -> list[Sample]:
    out: list[Sample] = []
    why = server.unavailable(settings, profile)    # the server leaves it out: say why, not "not found"
    if why:
        ui.fail(why)
        return [Sample(profile.name, profile.context, kv_text(profile), 0, error=why.splitlines()[0])]
    server.unload_all(settings)
    time.sleep(2)
    with ui.Spinner(f"{profile.name}: loading {profile.model_id}") as sp:
        try:
            load_s = server.load_model(settings, profile.model_id)
        except server.ServerError as exc:
            sp.failed(f"{profile.name}: {exc}")
            return [Sample(profile.name, profile.context, kv_text(profile), 0, error=str(exc))]
        sp.update(text=f"{profile.name}: loaded in {load_s:.1f}s")
    for size in sizes:
        if size > usable(profile, max_tokens):
            continue
        s = Sample(profile.name, profile.context, kv_text(profile), size, load_s=round(load_s, 1), ubatch=profile.ubatch,
                   weights=profile.model if profile.model != cfg.DEFAULT_MODEL else "", spec=profile.spec,
                   cpu_moe=profile.cpu_moe)
        base = server.memory()
        with ui.Spinner(f"{profile.name}: {ui.tokens(size)}-token prompt") as sp, MemorySampler() as mem:
            start, start_wall = time.monotonic(), time.time()
            try:
                res = request(settings, profile.model_id, make_prompt(size), max_tokens)
            except (urllib.error.URLError, OSError, ValueError) as exc:
                s.error = str(exc)
                sp.failed(f"{profile.name}: {exc}")
                out.append(s)
                continue
            s.wall_s = round(time.monotonic() - start, 1)
            timings = res.get("timings") or {}
            usage = res.get("usage") or {}
            s.prompt_tokens = int(timings.get("prompt_n") or usage.get("prompt_tokens") or 0)
            s.prefill_tps = round(float(timings.get("prompt_per_second") or 0), 1)
            s.decode_tps = round(float(timings.get("predicted_per_second") or 0), 2)
            s.decode_tokens = int(timings.get("predicted_n") or usage.get("completion_tokens") or 0)
            s.draft_tokens = int(timings.get("draft_n") or 0)
            s.draft_accepted = int(timings.get("draft_n_accepted") or 0)
            slept = slept_seconds(start, start_wall)
            if slept:
                s.error = f"the Mac slept {ui.duration(slept)} during this prompt; its speeds are not valid"
                sp.failed(f"{profile.name}: {s.error}")
            else:
                sp.update(text=f"{profile.name}: {ui.tokens(s.prompt_tokens)} prompt · "
                               f"{s.prefill_tps:.0f} prefill · {s.decode_tps:.1f} decode tok/s"
                               + (f" · {accepted(s)} of drafts kept" if s.draft_tokens else ""))
        wired, free, swap, pressure = mem.summary(base.swap_used if base else 0)
        s.peak_wired_gb, s.min_free_gb, s.swap_growth_gb, s.pressure = (
            round(wired, 2), round(free, 2), round(swap, 2), pressure)
        s.peak_swap_gb, s.peak_compressed_gb, s.peak_server_footprint_gb = (round(x, 2) for x in mem.peaks())
        s.paged_in_gb = round(mem.paged_in(), 2)
        out.append(s)
    return out


def run(settings: Settings, names: list[str], sizes: list[int], max_tokens: int = 64) -> int:
    profiles = [settings.profile(n) for n in names] if names else list(settings.profiles.values())
    if not server.is_up(settings):
        with ui.Spinner("starting the model server") as sp:
            try:
                server.start_detached(settings)
            except server.ServerError as exc:
                sp.failed(str(exc))
                return 1
    idle = server.memory()
    ui.title("bonsai bench")
    chip, mem = cfg.machine_summary()
    ui.kv([
        ("machine", f"{chip}" + (f" · {mem:.0f} GB" if mem else "")),
        ("profiles", ", ".join(p.name for p in profiles)),
        ("prompts", ", ".join(ui.tokens(s) for s in sizes) + " tokens"),
        ("idle wired", ui.gib(idle.wired) if idle else "n/a (macOS only)"),
    ])
    ui.hint("close other apps for comparable numbers; each profile is loaded fresh")
    ui.say("")
    results: list[Sample] = []
    try:
        for p in profiles:
            results += bench_profile(settings, p, sizes, max_tokens)
    except KeyboardInterrupt:
        ui.warn("interrupted; showing what was measured")
    server.unload_all(settings)

    ui.say("")
    rows = []
    drafts = any(p.spec for p in profiles)
    for s in results:
        if s.error:
            rows.append([s.profile, ui.ctx(s.context), s.kv, "", ui.error_text("failed: " + ui.shorten(s.error, 40))])
            continue
        rows.append([
            s.profile, ui.ctx(s.context), s.kv, f"{s.load_s:.0f}s", ui.tokens(s.prompt_tokens),
            f"{s.prefill_tps:.0f}", f"{s.decode_tps:.1f}", *([accepted(s)] if drafts else []),
            f"{s.peak_wired_gb:.1f} GB" if s.peak_wired_gb else "–",
            f"{s.min_free_gb:.1f} GB" if s.peak_wired_gb else "–",
            f"{s.swap_growth_gb:.1f} GB" if s.peak_wired_gb else "–",
            {"warn": ui.warn_text("warn"), "critical": ui.error_text("critical")}.get(s.pressure, s.pressure or "–"),
        ])
    ui.table(["profile", "ctx", "KV", "load", "prompt", "prefill t/s", "decode t/s",
              *(["drafts kept"] if drafts else []), "peak wired", "min free", "+swap", "pressure"],
             rows, align="lllrrrr" + ("r" if drafts else "") + "rrrl")
    for s in results:
        if s.paged_in_gb >= PAGED_IN_NOTE_GB:
            ui.warn(f"{s.profile} at {ui.tokens(s.prompt_tokens)}: {s.paged_in_gb:.1f} GB read back from disk "
                    "during the request; weights that aren't wired were evicted, which slows it down")
    out_dir = cfg.state_dir() / "bench"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / time.strftime("bench-%Y%m%d-%H%M%S.json")
    path.write_text(json.dumps({"machine": chip, "memory_gb": mem,
                                "idle_wired_gb": round(idle.wired / 2**30, 2) if idle else None,
                                "results": [asdict(s) for s in results]}, indent=2) + "\n")
    ui.say("")
    ui.hint(f"saved {ui.home_path(path)}")
    return 0 if all(not s.error for s in results) else 1
