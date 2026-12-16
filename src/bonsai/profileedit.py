"""`bonsai profile add|edit|remove|reset`: your own profiles in config.json, asked for one value at a time.

    "profiles": {"fast36": {"context": 36864, "kv": "f16", ...},   a profile of your own: every value
                 "lite": {"context": 65536}}                         a built-in one: only what you changed

Each question shows the current value in brackets ([48K]); Enter keeps it. Answers are
checked as they are typed and asked again when they don't fit, so config.json only ever
gets values bonsai can start a server with. Built-in profiles can be changed (and reset)
but not removed. Suites define their own profiles in their files; this is for yours.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from typing import Callable

from . import ui
from . import config as cfg
from .config import ConfigError, Profile, Settings

KV_TYPES = ("f16", "bf16", "q8_0", "q5_1", "q5_0", "q4_1", "q4_0", "iq4_nl")   # llama.cpp's -ctk/-ctv
MIN_CONTEXT, MAX_CONTEXT = 8 * 1024, 256 * 1024
WIRED_CLIFF_GB = 13.8      # past this, a 16 GB Mac stalled or crashed (docs/measurements.md)


class Invalid(ValueError):
    """An answer that doesn't fit; the message says what would."""


def tokens_text(n: int) -> str:
    """49152 → 48K; 1500 → 1500."""
    return f"{n // 1024}K" if n and n % 1024 == 0 else str(n)


def parse_tokens(text: str) -> int:
    """'48K', '48k', '49152' or '48 K' → tokens (K is 1024)."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([kK]?)\s*", text)
    if not m:
        raise Invalid("a number of tokens, like 48K or 49152")
    value = float(m.group(1)) * (1024 if m.group(2) else 1)
    if value != int(value):
        raise Invalid("a whole number of tokens")
    return int(value)


def _context(text: str, p: Profile) -> int:
    n = parse_tokens(text)
    if n % 1024:
        raise Invalid("a multiple of 1K (1024 tokens), like 48K or 64K")
    if not MIN_CONTEXT <= n <= MAX_CONTEXT:
        raise Invalid(f"between {tokens_text(MIN_CONTEXT)} and {tokens_text(MAX_CONTEXT)}")
    return n


def _kv(text: str, p: Profile) -> str:
    value = text.strip().lower()
    if value not in KV_TYPES:
        raise Invalid("one of " + ", ".join(KV_TYPES))
    return value


def _output(text: str, p: Profile) -> int:
    n = parse_tokens(text)
    if not 1024 <= n <= p.context // 2:
        raise Invalid(f"between 1K and half the window ({tokens_text(p.context // 2)})")
    return n


def _budget(text: str, p: Profile) -> int:
    n = parse_tokens(text)
    if not 0 <= n < p.output:
        raise Invalid(f"less than the output limit ({tokens_text(p.output)}); 0 turns thinking off")
    return n


def _wired(text: str, p: Profile) -> float:
    try:
        value = float(text.strip().lower().removesuffix("gb").strip())
    except ValueError:
        raise Invalid("gigabytes, like 12.5") from None
    if not 4 <= value <= 512:
        raise Invalid("between 4 and 512 GB")
    return round(value, 1)


def _ubatch(text: str, p: Profile) -> int:
    value = text.strip().lower()
    if value in ("default", "0"):
        return 0
    try:
        n = int(value)
    except ValueError:
        raise Invalid("a power of two from 64 to 4096, or `default` (512)") from None
    if n < 64 or n > 4096 or n & (n - 1):
        raise Invalid("a power of two from 64 to 4096, or `default` (512)")
    return n


def _cpu_moe(text: str, p: Profile) -> int:
    layers = cfg.MODELS[p.model].moe_layers
    try:
        n = int(text.strip() or "0")
    except ValueError:
        raise Invalid(f"a number of layers from 0 to {layers}") from None
    if not 0 <= n <= layers:
        raise Invalid(f"a number of layers from 0 to {layers}")
    return n


def _yes_no(text: str, p: Profile) -> bool:
    value = text.strip().lower()
    if value in ("y", "yes"):
        return True
    if value in ("n", "no"):
        return False
    raise Invalid("yes or no")


USE_MAX = 64   # `bonsai profile` wraps it once in a 100-column terminal


def _use(text: str, p: Profile) -> str:
    value = " ".join(text.split())
    if not value:
        raise Invalid("a few words on when to use it")
    if len(value) > USE_MAX:
        raise Invalid(f"{USE_MAX} characters at most; `bonsai profile` shows it in a column")
    return value


@dataclass(frozen=True)
class Field:
    key: str
    question: str
    hint: str
    parse: Callable[[str, Profile], object]
    show: Callable[[object], str] = str
    asked: Callable[[Profile], bool] = lambda p: True   # whether the question applies to this profile


FIELDS = (
    Field("context", "Context window", "tokens the model can hold; larger needs more memory and decodes slower",
          _context, tokens_text),
    Field("kv", "KV cache type",
          "the cache that holds the context: q4_0 needs a quarter of f16's memory for it (48K: 0.75\n"
          "instead of 3 GiB) but decodes slower as the context fills (M1 Pro at 43K: 4.5 against 7.1 tok/s).\n"
          "The runs so far showed no difference in quality. q8_0 is slower than both.\n"
          "one of " + ", ".join(KV_TYPES), _kv),
    Field("output", "Output limit", "tokens one step may write, thinking included", _output, tokens_text),
    Field("reasoning_budget", "Reasoning budget", "tokens of thinking before the server cuts it off",
          _budget, tokens_text),
    Field("wired_gb", "Wired memory (GB)", "your estimate with the model loaded; `bonsai bench <name>` measures it",
          _wired, lambda v: f"{v:g}"),
    Field("ubatch", "GPU batch (-ub)", "tokens per GPU batch; smaller saves memory, slows reading prompts",
          _ubatch, lambda v: str(v) if v else "default"),
    Field("cpu_moe", "Layers with experts on the CPU",
          "a mixture-of-experts model only: the experts of this many layers stay in ordinary memory and\n"
          "run on the CPU; each layer wires ~0.22 GB less and decodes slower (0: all on the GPU)",
          _cpu_moe, str, asked=lambda p: cfg.MODELS[p.model].moe_layers > 0),
    Field("experimental", "Experimental", "warned about, never a default", _yes_no,
          lambda v: "yes" if v else "no"),
    Field("use", "When to use it", "a few words for `bonsai profile`", _use),
)
KEYS = tuple(f.key for f in FIELDS)


def ask_values(base: Profile, ask: Callable[[str], str] | None = None) -> Profile:
    """Ask for each value, one by one, starting from `base`'s. Enter keeps the value in
    brackets; an answer that doesn't fit is asked again with what would. Later questions
    are checked against the answers before them (the output limit against the window)."""
    ask = ask or input     # looked up now, so a test can stand in for the keyboard
    p = base
    for f in FIELDS:
        if not f.asked(p):
            continue
        current = getattr(p, f.key)
        for line in f.hint.splitlines():
            ui.say(f"    {ui.muted(line)}")
        while True:
            try:
                answer = ask(f"  {ui.accent('?')} {f.question} {ui.muted('[' + f.show(current) + ']')} ")
            except EOFError:
                answer = ""
            if not answer.strip():
                try:            # the kept value must fit the answers before it, too
                    f.parse(f.show(current), p)
                    break
                except Invalid as exc:
                    ui.say(f"    {ui.error_text('needs a new value: ' + str(exc))}")
                    continue
            try:
                p = replace(p, **{f.key: f.parse(answer, p)})
                break
            except Invalid as exc:
                ui.say(f"    {ui.error_text(str(exc))}")
    return p


def check(p: Profile) -> list[str]:
    """Warnings about a profile whose values each fit but which may not work well together."""
    from . import harness
    out = []
    room = harness.get("pi").room(p)
    if room < 16_000:
        out.append(f"a task session would have only {ui.tokens(room)} tokens for its work with Pi "
                   f"({ui.tokens(harness.get('kilo').room(p))} with Kilo)")
    if p.wired_gb >= WIRED_CLIFF_GB and not p.experimental:
        out.append(f"{p.wired_gb:g} GB wired is past where a 16 GB Mac stalled ({WIRED_CLIFF_GB:g} GB); "
                   "on such a Mac, mark it experimental")
    return out


# --------------------------------------------------------------------------
# config.json

def _read() -> dict:
    path = Settings.path()
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from None
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: expected a JSON object")
    return raw


def _write(raw: dict) -> None:
    path = Settings.path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(raw, indent=2) + "\n")


def stored(p: Profile) -> dict:
    """What config.json keeps for `p`: every asked value for a profile of your own, only the
    changed ones for a built-in."""
    builtin = cfg.PROFILES.get(p.name)
    values = {f.key: getattr(p, f.key) for f in FIELDS if f.asked(p)}
    if builtin is None:
        # a profile of your own is read back as `lite` changed by these values, so what it
        # took from another base (the model, its sampling) is kept too
        lite = cfg.PROFILES["lite"]
        return {**values, **{k: getattr(p, k) for k in Profile.__dataclass_fields__
                             if k not in KEYS and k not in ("name", "decode") and getattr(p, k) != getattr(lite, k)}}
    return {k: v for k, v in values.items() if getattr(builtin, k) != v}


def save(p: Profile) -> None:
    raw = _read()
    profiles = raw.get("profiles") if isinstance(raw.get("profiles"), dict) else {}
    old = profiles.get(p.name) if isinstance(profiles.get(p.name), dict) else {}
    # keys this command doesn't ask (sampling, kv_v) stay as they were
    kept = {k: v for k, v in old.items() if k not in KEYS}
    changed = {**kept, **stored(p)}
    if changed:
        profiles[p.name] = changed
    else:
        profiles.pop(p.name, None)
    raw["profiles"] = profiles
    if not profiles:
        raw.pop("profiles")
    _write(raw)


# --------------------------------------------------------------------------
# Commands

def _name(name: str) -> str:
    name = name[len(cfg.APP) + 1:] if name.startswith(cfg.APP + "-") else name
    if not cfg.PROFILE_NAME.fullmatch(name or "") or len(name) > 32:
        raise ConfigError(f"`{name}` can't be a profile name: lower-case letters, digits and dashes, "
                          "starting with a letter or digit, at most 32")
    return name


def _summary(p: Profile) -> None:
    ui.kv([(f.question, f.show(getattr(p, f.key))) for f in FIELDS if f.asked(p)], indent=4)


def _done(s: Settings, p: Profile, verb: str) -> int:
    for line in check(p):
        ui.warn(line)
    ui.ok(f"{verb} profile {ui.accent(p.name)} in {ui.home_path(Settings.path())}")
    from . import server
    if server.is_up(s) and p.model_id in server.served_models(s):
        ui.hint("the running model server has the old values until: bonsai start --restart")
    ui.hint(f"measure it: bonsai bench {p.name}      use it: bonsai code -p {p.name}")
    return 0


def add(s: Settings, name: str, base_name: str = "", ask: Callable[[str], str] | None = None) -> int:
    name = _name(name)
    if name in s.profiles:
        kind = "built-in" if name in cfg.PROFILES else "your"
        raise ConfigError(f"`{name}` is already {'a built-in' if kind == 'built-in' else 'one of your'} "
                          f"profile{'' if kind == 'built-in' else 's'}; change it with: bonsai profile edit {name}")
    base = s.profile(base_name or cfg.DEFAULT_PROFILE)
    ui.title(f"New profile {name}  {ui.muted('starting from ' + base.name)}")
    ui.hint("Enter keeps the value in brackets")
    ui.say("")
    p = ask_values(replace(base, name=name, decode="–", use=f"based on {base.name}"), ask)
    ui.say("")
    _summary(p)
    save(p)
    return _done(s, p, "added")


def edit(s: Settings, name: str, ask: Callable[[str], str] | None = None) -> int:
    name = _name(s.resolve(name))
    p = s.profile(name)
    builtin = name in cfg.PROFILES
    ui.title(f"Profile {name}  {ui.muted('built in: config.json keeps only what you change' if builtin else 'yours')}")
    ui.hint("Enter keeps the value in brackets")
    ui.say("")
    new = ask_values(p, ask)
    ui.say("")
    if new == p:
        ui.ok("nothing changed")
        return 0
    _summary(new)
    save(new)
    return _done(s, new, "changed")


def _in_use(s: Settings, raw: dict, name: str) -> str:
    for key in ("default_profile", "task_profile"):
        if raw.get(key) == name:
            return key
    return ""


def remove(s: Settings, name: str) -> int:
    name = _name(s.resolve(name))
    if name in cfg.PROFILES:
        raise ConfigError(f"`{name}` is built in and can't be removed"
                          + (f"; to undo your changes to it: bonsai profile reset {name}"
                             if name in (_read().get("profiles") or {}) else ""))
    raw = _read()
    profiles = raw.get("profiles") if isinstance(raw.get("profiles"), dict) else {}
    if name not in profiles:
        raise ConfigError(f"no profile `{name}` in {ui.home_path(Settings.path())}"
                          + (" (it is defined in a suite file)" if name not in s.profiles else ""))
    key = _in_use(s, raw, name)
    if key:
        raise ConfigError(f"`{name}` is your \"{key}\" in {ui.home_path(Settings.path())}; "
                          "choose another there first")
    del profiles[name]
    if not profiles:
        raw.pop("profiles")
    _write(raw)
    ui.ok(f"removed profile {ui.accent(name)} from {ui.home_path(Settings.path())}")
    return 0


def reset(s: Settings, name: str) -> int:
    name = _name(s.resolve(name))
    if name not in cfg.PROFILES:
        raise ConfigError(f"`{name}` is not a built-in profile; yours are removed with: bonsai profile remove {name}")
    raw = _read()
    profiles = raw.get("profiles") if isinstance(raw.get("profiles"), dict) else {}
    if name not in profiles:
        ui.ok(f"{name} already has its built-in values")
        return 0
    del profiles[name]
    if not profiles:
        raw.pop("profiles")
    _write(raw)
    ui.ok(f"{ui.accent(name)} has its built-in values again")
    return 0
