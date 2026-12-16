"""16g-showdown-candidates: Qwen4 drafting with its MTP head, KV rotation off, and AitherZeal
on a llama-server of your own build (runtime "custom")."""
import json
import shlex
from dataclasses import replace
from pathlib import Path
from unittest import mock

from helpers import IsolatedTest

from bonsai import config as cfg
from bonsai import install, server
from bonsai.config import Settings


def argv_of(text: str, model_id: str) -> list[str]:
    block = text.split(f"  {model_id}:\n", 1)[1]
    return shlex.split(block.split("cmd: |\n", 1)[1].splitlines()[0].replace("${PORT}", "P"))


def block_of(text: str, model_id: str) -> str:
    return text.split(f"  {model_id}:\n", 1)[1].split("\n  bonsai-", 1)[0]


class QwenMtpTests(IsolatedTest):
    def test_drafts_on_upstream_with_unsloths_settings(self):
        q = cfg.PROFILES["qwen4-fast"]
        self.assertEqual(q.spec_args, [])                                   # off unless asked
        mtp = replace(q, spec="draft-mtp")
        self.assertEqual(mtp.server_runtime, "upstream")
        self.assertEqual(mtp.problem(), "")
        self.assertEqual(mtp.spec_args, ["--spec-type", "draft-mtp", "--spec-draft-n-max", "2",
                                         "--spec-draft-p-min", "0"])
        self.assertIn("1", replace(mtp, spec_draft=1).spec_args)
        self.assertEqual(mtp.runs_on, "MTP drafts")
        self.assertEqual(replace(mtp, spec_draft=1).runs_on, "MTP drafts of 1")

    def test_bonsai_keeps_prismmls_settings(self):
        mtp = replace(cfg.PROFILES["fast"], model="bonsai-ptq1-mtp", spec="draft-mtp")
        self.assertEqual(mtp.server_runtime, "prismml")
        self.assertEqual(mtp.spec_args[-3:], ["1", "--spec-draft-p-min", "0.6"])

    def test_a_build_without_the_head_fixes_is_named(self):
        s = Settings.load()
        server._builds.clear()
        q = s.profile("qwen4-fast")
        with mock.patch.object(cfg, "find_llama_server", return_value=self.tmp / "llama-server"), \
                mock.patch.object(cfg, "find_model", return_value=self.tmp / "q.gguf"), \
                mock.patch.object(install, "llama_build", return_value=(12990, "abc1234")):
            self.assertEqual(server.unavailable(s, q), "")                  # 12969 runs it
            why = server.unavailable(s, replace(q, spec="draft-mtp"))
            self.assertIn("drafting with Qwen4 35B-A3B's MTP head needs llama.cpp build 13005", why)
            self.assertIn("brew upgrade llama.cpp", why)
        server._builds.clear()


class RotationTests(IsolatedTest):
    def test_off_sets_llama_cpps_switch_for_that_server_only(self):
        s = Settings.load()
        s.profiles["lite-norot"] = replace(s.profiles["lite"], name="lite-norot", attn_rot=False)
        text = server.swap_config(s, {"prismml": Path("/p/llama-server")},
                                  {cfg.DEFAULT_MODEL: Path("/m/ptq1.gguf")})
        self.assertIn('    env:\n      - "LLAMA_ATTN_ROT_DISABLE=1"', block_of(text, "bonsai-lite-norot"))
        self.assertNotIn("LLAMA_ATTN_ROT_DISABLE", block_of(text, "bonsai-lite"))
        self.assertEqual(text.count("LLAMA_ATTN_ROT_DISABLE"), 1)

    def test_named_only_where_the_cache_is_quantized(self):
        lite = cfg.PROFILES["lite"]
        self.assertEqual(replace(lite, attn_rot=False).runs_on, "no KV rotation")
        self.assertEqual(replace(cfg.PROFILES["fast"], attn_rot=False).runs_on, "")     # f16

    def test_a_suite_can_turn_it_off(self):
        p = cfg.profile_override({}, "norot", {"kv": "q4_0", "attn_rot": False}, strict=True)
        self.assertFalse(p.attn_rot)
        with self.assertRaises(ValueError):
            cfg.profile_override({}, "norot", {"attn_rot": "no"}, strict=True)


class CustomRuntimeTests(IsolatedTest):
    def exe(self, name="llama-server") -> Path:
        path = self.tmp / "build" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\n")
        path.chmod(0o755)
        return path

    def test_aitherzeal_is_pinned_and_needs_your_own_build(self):
        m = cfg.MODELS["aitherzeal"]
        self.assertEqual((m.runtime, m.family), ("custom", "qwen4"))
        self.assertEqual(m.repo, "Aitherium/AitherZeal-35B-Orchestrator-v2-PTQ1_0-MoTE")
        self.assertEqual(m.sha256, "100ba4d5f1bcc919d419416a03ae137d26d902785e11f52207d28cbfbf97c637")
        self.assertEqual(m.size, 23_550_832_512)
        self.assertEqual(m.server_args, cfg.MODELS["qwen4"].server_args)   # the n-gram table on the SSD
        self.assertIn(f"git checkout {cfg.PRISMML_QWEN4_COMMIT}", m.build_steps)
        lines = cfg.build_text(m).splitlines()
        self.assertTrue(lines[0].startswith("Build PrismML's llama.cpp"))
        self.assertEqual(lines[1:1 + len(m.build_steps)], ["      " + s for s in m.build_steps])  # one a line
        self.assertIn('"custom_server": "~/src/llama.cpp-prism-qwen4/build/bin/llama-server"', lines[-1])
        self.assertEqual(cfg.build_text(cfg.MODELS["qwen4"]), "")

    def test_a_profile_runs_it_only_on_that_build(self):
        p = cfg.profile_override({}, "az", {"model": "aitherzeal"}, strict=True)
        self.assertEqual(p.server_runtime, "custom")
        self.assertIn("needs runtime custom", replace(p, runtime="prismml").problem())
        with self.assertRaises(ValueError):
            cfg.profile_override({}, "az", {"model": "aitherzeal", "runtime": "upstream"}, strict=True)

    def test_found_from_the_setting_or_the_environment(self):
        s = Settings.load()
        self.assertIsNone(cfg.find_llama_server(s, "custom"))
        own = self.exe()
        s.custom_server = str(own)
        self.assertEqual(cfg.find_llama_server(s, "custom"), own)
        s.custom_server = str(self.tmp / "missing")
        self.assertIsNone(cfg.find_llama_server(s, "custom"))
        with mock.patch.dict("os.environ", {"BONSAI_CUSTOM_SERVER": str(own)}):
            self.assertEqual(Settings.load().custom_server, str(own))

    def test_saved_only_once_set(self):
        s = Settings.load()
        s.save()
        self.assertNotIn("custom_server", json.loads(Settings.path().read_text()))
        s.custom_server = "~/src/llama.cpp-prism-qwen4/build/bin/llama-server"
        s.save()
        self.assertEqual(json.loads(Settings.path().read_text())["custom_server"], s.custom_server)
        self.assertEqual(Settings.load().custom_server, s.custom_server)

    def test_unavailable_says_how_to_build_it(self):
        s = Settings.load()
        p = cfg.profile_override({}, "az", {"model": "aitherzeal"}, strict=True)
        why = server.unavailable(s, p)
        self.assertIn("a llama-server of your own build", why.splitlines()[0])
        self.assertIn(f"      git checkout {cfg.PRISMML_QWEN4_COMMIT}", why.splitlines())
        s.custom_server = str(self.exe())
        with mock.patch.object(cfg, "find_model", return_value=Path("/m/az.gguf")):
            self.assertEqual(server.unavailable(s, p), "")
        s.profiles["az"] = p
        text = server.swap_config(s, {"custom": Path(s.custom_server)}, {"aitherzeal": Path("/m/az.gguf")})
        argv = argv_of(text, "bonsai-az")
        self.assertEqual((argv[0], argv[argv.index("-m") + 1]), (s.custom_server, "/m/az.gguf"))
        self.assertIn("per_layer_token_embd=CPU", argv)
        self.assertNotIn("bonsai-fast:", text)              # needs PrismML's release, not given
