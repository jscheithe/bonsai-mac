"""Model and profile of a run or bench record, whichever bonsai wrote it.

Since 0.7 a local run.json (and a bench's record) says `"model": "qwen4"`, `"model_name":
"Qwen4 35B-A3B"`, `"quant": "UD-IQ2_XXS"` and `"profile": "fast"`. Before, `model` was the harness's provider/model
(`bonsai/bonsai-qwen4-fast`; benches had none) and `profile` the profile's full name
(`qwen4-fast`), with `weights` (the file) only where it wasn't the model's own. These
functions read both, so old runs show in tables next to new ones; `tools/migrate_names.py`
rewrites old records in the new form.
"""
from __future__ import annotations

from .. import config as cfg

DOT = cfg.DOT


def is_local(info: dict) -> bool:
    if "local" in info:
        return bool(info["local"])
    return bool(info.get("profile")) or info.get("kind") == "bench"


def _old_family(info: dict) -> str:
    """The model of a record from before 0.7: its file's, else the one its profile names."""
    weights = info.get("weights") or ""
    if weights in cfg.MODELS:
        return cfg.MODELS[weights].family
    if weights:
        return weights                  # a model bonsai no longer knows (aitherzeal)
    name = info.get("profile") or ""
    for key, fam in cfg.FAMILIES.items():
        if fam.prefix and name.startswith(fam.prefix):
            return key
    words = name.split("-")
    return next((key for key in cfg.FAMILIES if key in words), cfg.DEFAULT_FAMILY)


def model_of(info: dict) -> str:
    """Short: "bonsai", "qwen4", or a cloud model's provider/model ("" if unknown)."""
    model = info.get("model") or ""
    if not is_local(info):
        return model
    if model and "/" not in model:
        return model
    return _old_family(info)


def profile_of(info: dict) -> str:
    """The profile without the model: "fast"; a suite's own profile keeps its name."""
    if not is_local(info):
        return ""
    name = info.get("profile") or ""
    prefix = model_of(info) + "-"       # qwen4-fast; and models bonsai no longer has (aitherzeal-fast)
    if name.startswith(prefix) and name[len(prefix):] in cfg.CATEGORIES:
        return name[len(prefix):]
    return name


def model_name_of(info: dict) -> str:
    """In full: "Ternary Bonsai 2.5 27B"; a cloud model's provider/model."""
    if info.get("model_name"):
        return info["model_name"]
    model = model_of(info)
    if model in cfg.FAMILIES:
        return cfg.FAMILIES[model].name
    if model in cfg.MODELS:
        return cfg.MODELS[model].name
    return model or "?"


def quant_of(info: dict) -> str:
    """The file's quantization: "PTQ1_0", "UD-IQ2_XXS" ("" for a cloud model or one bonsai
    no longer knows). Older records name the file only when it wasn't the model's own; then
    Bonsai's was Q2_0 on Homebrew's llama.cpp, and PTQ1_0 on PrismML's (from 0.7's model split)."""
    if not is_local(info):
        return ""
    if info.get("quant"):
        return info["quant"]
    weights = info.get("weights") or ""
    if weights:
        return cfg.MODELS[weights].quant if weights in cfg.MODELS else ""
    fam = cfg.FAMILIES.get(model_of(info))
    if fam is None:
        return ""
    if fam.key == cfg.DEFAULT_FAMILY and not str(info.get("llama_server") or "").startswith("prismml"):
        return cfg.MODELS["bonsai"].quant           # Q2_0, the file before PrismML's packings
    return cfg.MODELS[fam.file].quant


def model_text(info: dict) -> str:
    """The model in full, with its quantization: "Ternary Bonsai 2.5 27B · PTQ1_0"."""
    quant = quant_of(info)
    return f"{model_name_of(info)} {DOT} {quant}" if quant else model_name_of(info)


def setup(info: dict) -> str:
    """For tables: "qwen4 UD-IQ2_XXS · fast", or a cloud model's provider/model."""
    if not is_local(info):
        return model_of(info) or "?"
    model, quant, profile = model_of(info), quant_of(info), profile_of(info)
    model = f"{model} {quant}" if model and quant else model
    return f"{model} {DOT} {profile}" if model and profile else profile or model or "?"


def new_form(info: dict) -> dict:
    """The record with model, model_name and profile as 0.7 writes them (a copy; the rest
    as it was). Used by tools/migrate_names.py."""
    out = dict(info)
    if not is_local(info):
        return out
    fresh = {"model": model_of(info), "model_name": model_name_of(info), "quant": quant_of(info) or None,
             "profile": profile_of(info)}
    # keep the key order: the four together, where model or profile were
    ordered: dict = {}
    for key, value in out.items():
        if key in fresh:
            for k in fresh:
                ordered.setdefault(k, fresh[k])
            continue
        ordered[key] = value
    for k in fresh:
        ordered.setdefault(k, fresh[k])
    return ordered


def slug(info: dict) -> str:
    """Model and profile as run and bench ids spell them: "qwen4-fast"."""
    return cfg.slug(model_of(info), profile_of(info))
