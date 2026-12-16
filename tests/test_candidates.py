"""16g-showdown-candidates: Qwen4 drafting with its MTP head, and KV rotation off."""
from dataclasses import replace
from pathlib import Path
from unittest import mock

from helpers import IsolatedTest

from bonsai import config as cfg
from bonsai import install, server
from bonsai.config import Settings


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
