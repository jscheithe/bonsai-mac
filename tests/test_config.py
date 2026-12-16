import json
import os
import unittest
from pathlib import Path

from helpers import IsolatedTest

from bonsai import config as cfg


class ProfileTests(unittest.TestCase):
    def test_profile_ids_and_budgets(self):
        long = cfg.PROFILES["long"]
        self.assertEqual(long.model_id, "bonsai-long")
        self.assertEqual(long.model_ref, "bonsai/bonsai-long")
        from bonsai import harness
        self.assertEqual(harness.get("kilo").room(long), long.context - 8192 - 2048 - cfg.KILO_PROMPT_TOKENS)

    def test_every_profile_fits_kilos_prompt(self):
        from bonsai import harness
        for p in cfg.PROFILES.values():
            self.assertGreater(harness.get("kilo").room(p), 20_000, p.name)
            self.assertGreater(harness.get("pi").room(p), harness.get("kilo").room(p), p.name)
            self.assertLess(p.wired_gb, 13.8, f"{p.name} would cross the measured wired-memory cliff")

    def test_every_description_fits_its_column(self):
        # `bonsai profile edit` asks again for a longer one, so Enter would never get past it
        for p in cfg.PROFILES.values():
            self.assertLessEqual(len(p.use), 64, p.name)

    def test_defaults_exist(self):
        self.assertIn(cfg.DEFAULT_PROFILE, cfg.PROFILES)
        self.assertIn(cfg.DEFAULT_TASK_PROFILE, cfg.PROFILES)

    def test_task_default_depends_on_the_harness(self):
        s = cfg.Settings()
        self.assertEqual(s.task_profile_for("pi"), cfg.DEFAULT_TASK_PROFILE)
        self.assertEqual(s.task_profile_for(), cfg.DEFAULT_TASK_PROFILE)
        self.assertEqual(s.task_profile_for("kilo"), cfg.KILO_TASK_PROFILE)
        from bonsai import harness
        for name in ("pi", "kilo"):    # the default leaves the work at least 30K tokens
            self.assertGreater(harness.get(name).room(cfg.PROFILES[s.task_profile_for(name)]), 30_000)
        s.task_profile = "max"          # config.json's "task_profile" wins on both
        self.assertEqual((s.task_profile_for("pi"), s.task_profile_for("kilo")), ("max", "max"))

    def test_defaults_are_never_experimental(self):
        self.assertTrue(cfg.PROFILES["max"].experimental)
        self.assertFalse(cfg.PROFILES[cfg.DEFAULT_PROFILE].experimental)
        self.assertFalse(cfg.PROFILES[cfg.DEFAULT_TASK_PROFILE].experimental)
        self.assertFalse(cfg.PROFILES[cfg.KILO_TASK_PROFILE].experimental)
        # a config.json can still change the flag, like any other profile key
        changed = cfg.profile_override(cfg.PROFILES, "max", {"experimental": False})
        self.assertFalse(changed.experimental)


class SettingsTests(IsolatedTest):
    def write(self, data):
        p = cfg.Settings.path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data))

    def test_state_and_logs_are_private(self):
        state = cfg.state_dir()
        state.mkdir(parents=True, mode=0o755)
        state.chmod(0o755)
        cfg.keep_private()
        self.assertEqual(state.stat().st_mode & 0o777, 0o700)
        self.assertEqual(cfg.log_dir().stat().st_mode & 0o777, 0o700)

    def test_defaults_without_file(self):
        s = cfg.Settings.load()
        self.assertEqual(s.port, cfg.DEFAULT_PORT)
        self.assertEqual(s.profile().name, cfg.DEFAULT_PROFILE)

    def test_file_and_env_overrides(self):
        self.write({"port": 2000, "default_profile": "fast", "profiles": {"lite": {"context": 65536},
                                                                          "tiny": {"context": 32768}}})
        os.environ["BONSAI_PORT"] = "3000"
        s = cfg.Settings.load()
        self.assertEqual(s.port, 3000)
        self.assertEqual(s.profile().name, "fast")
        self.assertEqual(s.profile("lite").context, 65536)
        self.assertEqual(s.profile("lite").kv, cfg.PROFILES["lite"].kv)  # untouched fields keep their defaults
        self.assertEqual(s.profile("tiny").context, 32768)

    def test_sampling_defaults_global_and_per_profile_overrides(self):
        s = cfg.Settings.load()
        self.assertEqual((s.profile("long").temp, s.profile("long").top_p, s.profile("long").min_p), (1.0, 0.95, 0.0))
        self.write({"sampling": {"temp": 0.7, "top_p": 0.8, "bogus": 1},
                    "profiles": {"max": {"temp": 0.6}}})
        s = cfg.Settings.load()
        self.assertEqual((s.profile("lite").temp, s.profile("lite").top_p), (0.7, 0.8))
        self.assertEqual((s.profile("max").temp, s.profile("max").top_p), (0.6, 0.8))  # profile wins
        self.assertEqual(s.profile("lite").top_k, 20)

    def test_profile_lookup_accepts_model_ids(self):
        s = cfg.Settings.load()
        self.assertEqual(s.profile("bonsai-max").name, "max")
        self.assertEqual(s.profile_for_model("bonsai/bonsai-long").name, "long")
        with self.assertRaises(cfg.ConfigError):
            s.profile("huge")

    def test_save_keeps_unknown_keys(self):
        self.write({"profiles": {"lite": {"context": 65536}}})
        s = cfg.Settings.load()
        s.model_dir = "/models"
        s.save()
        raw = json.loads(cfg.Settings.path().read_text())
        self.assertEqual(raw["model_dir"], "/models")
        self.assertEqual(raw["profiles"]["lite"]["context"], 65536)

    def test_environment_overrides_are_not_saved(self):
        os.environ["BONSAI_LLAMA_SERVER"] = "/tmp/experiment/llama-server"
        os.environ["BONSAI_PORT"] = "4000"
        try:
            s = cfg.Settings.load()
            self.assertEqual(s.llama_server, "/tmp/experiment/llama-server")
            s.model_dir = "/models"               # a real change made by setup
            s.save()
        finally:
            del os.environ["BONSAI_LLAMA_SERVER"], os.environ["BONSAI_PORT"]
        raw = json.loads(cfg.Settings.path().read_text())
        self.assertEqual(raw["llama_server"], "")
        self.assertEqual(raw["port"], cfg.DEFAULT_PORT)
        self.assertEqual(raw["model_dir"], "/models")

    def test_model_dir_from_the_environment_is_not_saved(self):
        self.write({"model": "/old/x.gguf"})          # the old path setting: not a model, so the default
        os.environ["BONSAI_MODEL_DIR"] = "/tmp/elsewhere"
        try:
            s = cfg.Settings.load()
            self.assertEqual(cfg.model_path(s), Path("/tmp/elsewhere") / cfg.MODELS[cfg.DEFAULT_MODEL].file)
            s.save()
        finally:
            del os.environ["BONSAI_MODEL_DIR"]
        raw = json.loads(cfg.Settings.path().read_text())
        self.assertEqual(raw["model"], cfg.DEFAULT_FAMILY)
        self.assertNotIn("model_dir", raw)
        self.assertEqual(cfg.model_path(cfg.Settings.load()), cfg.data_dir() / "models" / cfg.MODELS[cfg.DEFAULT_MODEL].file)

    def test_find_model_ignores_partial_downloads(self):
        target = cfg.model_path()
        target.parent.mkdir(parents=True)
        with open(target, "wb") as fh:
            fh.truncate(1024)
        self.assertIsNone(cfg.find_model(cfg.Settings.load()))
        with open(target, "wb") as fh:
            fh.truncate(cfg.MODELS["bonsai"].min_bytes)  # sparse file, no real disk use
        self.assertEqual(cfg.find_model(cfg.Settings.load()), target)


class ModelTests(IsolatedTest):
    """`bonsai model`: which model's profiles `-p lite` … `-p max` mean."""

    def test_categories_follow_the_chosen_model(self):
        s = cfg.Settings.load()
        self.assertEqual(s.model, "bonsai")
        self.assertEqual(s.profile("fast").name, "fast")
        self.assertEqual(s.profile("fast").model, cfg.DEFAULT_MODEL)
        s.model = "qwen4"
        self.assertEqual(s.profile("fast").name, "qwen4-fast")
        self.assertEqual(s.profile().name, "qwen4-lite")                 # default_profile is a category
        self.assertEqual(s.profile("bonsai:fast").name, "fast")          # another model's, once
        self.assertEqual(s.profile("bonsai-fast").name, "fast")          # a server model id is exact
        self.assertEqual(s.profile("qwen4-long").name, "qwen4-long")
        self.assertEqual([p.name for p in s.model_profiles()], [f"qwen4-{c}" for c in cfg.CATEGORIES])
        with self.assertRaisesRegex(cfg.ConfigError, "unknown model 'llama'"):
            s.profile("llama:fast")
        with self.assertRaisesRegex(cfg.ConfigError, "unknown profile 'huge'"):
            s.profile("qwen4:huge")

    def test_every_model_has_all_four(self):
        s = cfg.Settings.load()
        for key in cfg.FAMILIES:
            self.assertEqual(len(s.model_profiles(key)), len(cfg.CATEGORIES), key)
            self.assertTrue(all(p.weights.family == key for p in s.model_profiles(key)), key)
            self.assertTrue(all(p.model == cfg.FAMILIES[key].file and not p.runs_on for p in s.model_profiles(key)), key)
            self.assertFalse(any(p.experimental for p in s.model_profiles(key)[:2]), key)   # lite, fast

    def test_the_model_is_saved_but_not_from_the_environment(self):
        self.write({"model": "qwen4"})
        self.assertEqual(cfg.Settings.load().model, "qwen4")
        os.environ["BONSAI_MODEL"] = "bonsai"
        try:
            s = cfg.Settings.load()
            self.assertEqual(s.model, "bonsai")
            s.save()
        finally:
            del os.environ["BONSAI_MODEL"]
        self.assertEqual(json.loads(cfg.Settings.path().read_text())["model"], "qwen4")
        self.write({"model": "nonsense"})
        self.assertEqual(cfg.Settings.load().model, cfg.DEFAULT_FAMILY)

    def write(self, data):
        cfg.Settings.path().parent.mkdir(parents=True, exist_ok=True)
        cfg.Settings.path().write_text(json.dumps(data))


if __name__ == "__main__":
    unittest.main()
