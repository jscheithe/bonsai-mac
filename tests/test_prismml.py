"""PrismML's llama.cpp, the other packings of Bonsai's weights, and speculative decoding."""
import hashlib
import io
import json
import shlex
import shutil
import tarfile
import unittest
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


class ModelTableTests(unittest.TestCase):
    def test_the_default_file_is_the_pinned_one(self):
        m = cfg.MODELS[cfg.DEFAULT_MODEL]
        self.assertEqual((m.file, m.sha256, m.size, m.runtime), (cfg.MODEL_FILE, cfg.MODEL_SHA256,
                                                                 cfg.MODEL_SIZE, "upstream"))
        self.assertEqual(m.url, cfg.MODEL_URL)

    def test_every_file_is_pinned_and_named_after_its_packing(self):
        for key, m in cfg.MODELS.items():
            self.assertEqual(m.key, key)
            if m.repo != cfg.MODEL_REPO:        # another model (test_models)
                continue
            self.assertRegex(m.sha256, r"^[0-9a-f]{64}$")
            self.assertIn(m.label.split()[0], m.file)
            self.assertEqual(m.mtp, m.file.endswith("-mtp.gguf"))
            self.assertIn(f"/resolve/{cfg.MODEL_REVISION}/", m.url)
        self.assertEqual(len({m.sha256 for m in cfg.MODELS.values()}), len(cfg.MODELS))
        # PTQ1_0 is the smallest: 1.68 GB less than Q2_0
        self.assertAlmostEqual((cfg.MODELS["bonsai"].size - cfg.MODELS["bonsai-ptq1"].size) / 1e9, 1.68, 2)

    def test_only_q2_0_runs_on_upstream_llama_cpp(self):
        self.assertEqual([k for k, m in cfg.MODELS.items() if m.runtime == "upstream" and m.repo == cfg.MODEL_REPO],
                         ["bonsai"])


class ProfileTests(unittest.TestCase):
    def test_runtime_follows_the_file_and_mtp(self):
        lite = cfg.PROFILES["lite"]
        self.assertEqual(lite.server_runtime, "upstream")
        self.assertEqual(lite.runs_on, "")
        self.assertEqual(replace(lite, model="bonsai-ptq1").server_runtime, "prismml")
        self.assertEqual(replace(lite, runtime="prismml").runs_on, "Q2_0 on PrismML's llama.cpp")
        p = replace(lite, model="bonsai-ptq1-mtp", spec="draft-mtp,ngram-mod")
        self.assertEqual(p.runs_on, "PTQ1_0, n-gram drafts, MTP drafts")
        self.assertEqual(replace(p, spec="").runs_on, "PTQ1_0 + MTP")      # the head, unused

    def test_spec_flags(self):
        lite = cfg.PROFILES["lite"]
        self.assertEqual(lite.spec_args, [])
        self.assertEqual(replace(lite, spec="ngram-mod").spec_args, ["--spec-type", "ngram-mod"])
        mtp = replace(lite, model="bonsai-mtp", spec="draft-mtp")
        self.assertEqual(mtp.spec_args, ["--spec-type", "draft-mtp", "--spec-draft-n-max", "1",
                                         "--spec-draft-p-min", "0.6"])
        self.assertIn("2", replace(mtp, spec_draft=2).spec_args)
        self.assertEqual(mtp.server_runtime, "prismml")

    def test_problems(self):
        lite = cfg.PROFILES["lite"]
        self.assertEqual(lite.problem(), "")
        self.assertIn("unknown model", replace(lite, model="nope").problem())
        self.assertIn("unknown spec", replace(lite, spec="ngram-mod,eagle").problem())
        self.assertIn("MTP head", replace(lite, spec="draft-mtp").problem())
        self.assertIn("needs runtime prismml", replace(lite, model="bonsai-ptq1", runtime="upstream").problem())
        self.assertIn("runtime must be", replace(lite, runtime="mlx").problem())

    def test_suite_profiles_are_checked_strictly(self):
        ok = cfg.profile_override({}, "fast-ptq1", {"model": "bonsai-ptq1-mtp", "spec": "draft-mtp"}, strict=True)
        self.assertEqual(ok.server_runtime, "prismml")
        for bad in ({"model": "bonsai-q4"}, {"spec": "draft-mtp"}, {"spec_draft": "2"}):
            with self.assertRaises(ValueError):
                cfg.profile_override({}, "x", bad, strict=True)
        # config.json: a bad value is dropped, the rest of the profile stays
        p = cfg.profile_override(dict(cfg.PROFILES), "lite", {"context": 65536, "model": "bonsai-q4"})
        self.assertEqual((p.context, p.model), (65536, "bonsai"))


class SettingsTests(IsolatedTest):
    def write(self, raw: dict):
        Settings.path().parent.mkdir(parents=True, exist_ok=True)
        Settings.path().write_text(json.dumps(raw))

    def test_weights_switch_every_profile_on_the_default_file(self):
        self.write({"weights": "bonsai-ptq1", "profiles": {"long": {"model": "bonsai-pq2"},
                                                            "mine": {"context": 32768}}})
        s = Settings.load()
        self.assertEqual(s.profiles["lite"].model, "bonsai-ptq1")
        self.assertEqual(s.profiles["mine"].model, "bonsai-ptq1")      # based on lite
        self.assertEqual(s.profiles["long"].model, "bonsai-pq2")       # its own choice wins
        self.assertAlmostEqual(s.profiles["fast"].wired_gb, cfg.PROFILES["fast"].wired_gb - 1.6, 1)
        s.save()
        self.assertEqual(json.loads(Settings.path().read_text())["weights"], "bonsai-ptq1")

    def test_unknown_weights_are_ignored_and_new_keys_not_written(self):
        self.write({"weights": "bonsai-q4"})
        s = Settings.load()
        self.assertEqual({p.model for p in s.profiles.values() if p.weights.repo == cfg.MODEL_REPO}, {"bonsai"})
        s.save()
        self.assertNotIn("prismml_server", json.loads(Settings.path().read_text()))

    def test_models_are_found_beside_the_one_set(self):
        d = self.tmp / "models"
        d.mkdir()
        for key in ("bonsai", "bonsai-ptq1"):
            with open(d / cfg.MODELS[key].file, "wb") as fh:
                fh.truncate(cfg.MODELS[key].min_bytes)          # sparse
        s = Settings.load()
        s.model = str(d / cfg.MODEL_FILE)
        self.assertEqual(cfg.find_model(s, "bonsai-ptq1"), d / cfg.MODELS["bonsai-ptq1"].file)
        self.assertEqual(cfg.find_model(s), d / cfg.MODEL_FILE)
        self.assertIsNone(cfg.find_model(s, "bonsai-pq2"))
        s.model = str(d / cfg.MODELS["bonsai-ptq1"].file)       # the setting names the other file
        self.assertEqual(cfg.find_model(s), d / cfg.MODEL_FILE)

    def test_prismml_server_from_the_data_folder_or_the_setting(self):
        s = Settings.load()
        self.assertIsNone(cfg.find_llama_server(s, "prismml"))
        exe = cfg.prismml_dir() / "llama-server"
        exe.parent.mkdir(parents=True)
        exe.write_text("#!/bin/sh\n")
        exe.chmod(0o755)
        self.assertEqual(cfg.find_llama_server(s, "prismml"), exe)
        own = self.tmp / "llama-server"
        shutil.copy(exe, own)
        s.prismml_server = str(own)
        self.assertEqual(cfg.find_llama_server(s, "prismml"), own)


class SwapConfigTests(IsolatedTest):
    def test_each_profile_gets_its_runtime_and_file(self):
        s = Settings.load()
        s.profiles["fast-ptq1"] = replace(s.profiles["fast"], name="fast-ptq1", model="bonsai-ptq1-mtp",
                                          spec="draft-mtp")
        text = server.swap_config(s, {"upstream": Path("/brew/llama-server"), "prismml": Path("/p/llama-server")},
                                  {"bonsai": Path("/m/q2.gguf"), "bonsai-ptq1-mtp": Path("/m/ptq1.gguf")})
        fast, ptq1 = argv_of(text, "bonsai-fast"), argv_of(text, "bonsai-fast-ptq1")
        self.assertEqual((fast[0], fast[fast.index("-m") + 1]), ("/brew/llama-server", "/m/q2.gguf"))
        self.assertEqual((ptq1[0], ptq1[ptq1.index("-m") + 1]), ("/p/llama-server", "/m/ptq1.gguf"))
        self.assertNotIn("--spec-type", fast)
        self.assertEqual(ptq1[ptq1.index("--spec-type") + 1], "draft-mtp")
        self.assertIn("PTQ1_0, MTP drafts", text)

    def test_profiles_without_their_runtime_or_file_are_left_out(self):
        s = Settings.load()
        s.profiles["fast-ptq1"] = replace(s.profiles["fast"], name="fast-ptq1", model="bonsai-ptq1")
        text = server.swap_config(s, {"upstream": Path("/b/llama-server")}, {"bonsai": Path("/m/q2.gguf")})
        self.assertIn("bonsai-fast:", text)
        self.assertNotIn("bonsai-fast-ptq1:", text)

    def test_unavailable_names_the_fix(self):
        s = Settings.load()
        exe = self.tmp / "llama-server"
        exe.write_text("#!/bin/sh\n")
        exe.chmod(0o755)
        s.llama_server = str(exe)
        ptq1 = replace(s.profiles["fast"], model="bonsai-ptq1")
        self.assertIn("bonsai setup --download bonsai-ptq1", server.unavailable(s, ptq1))
        self.assertIn("PrismML", server.unavailable(s, ptq1))
        self.assertIn(f"{cfg.MODEL_FILE} not found; run `bonsai setup`", server.unavailable(s, s.profiles["fast"]))
        with mock.patch.object(cfg, "find_model", return_value=Path("/m.gguf")):
            self.assertEqual(server.unavailable(s, s.profiles["fast"]), "")
            s.llama_swap = str(exe)
            s.profiles["fast-ptq1"] = replace(ptq1, name="fast-ptq1")
            with self.assertRaises(server.ServerError) as err:
                server.prepare(s, "fast-ptq1")        # pinned to a profile that can't run here
            self.assertIn("PrismML", str(err.exception))
            server.prepare(s)                         # all: the others are served
        text = server.swap_config_file().read_text()
        self.assertIn("bonsai-fast:", text)
        self.assertNotIn("bonsai-fast-ptq1:", text)


class VersionTests(unittest.TestCase):
    def test_both_version_formats(self):
        self.assertEqual(install.parse_llama_version("version: 12720 (33aeb17)"), (12720, "33aeb17"))
        self.assertEqual(install.parse_llama_version("version: b12368 (build 12368, commit cefef7c9d)"),
                         (12368, "cefef7c9d"))


class InstallPrismmlTests(IsolatedTest):
    """The release archive is checked against its pin and unpacked into bonsai's data folder."""

    def archive(self, body: bytes = b"#!/bin/sh\nexit 0\n") -> tuple[Path, str]:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            for name, data in (("llama-x/llama-server", body), ("llama-x/libllama.dylib", b"")):
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(data), 0o755
                tar.addfile(info, io.BytesIO(data))
        path = self.tmp / "release.tar.gz"
        path.write_bytes(buf.getvalue())
        return path, hashlib.sha256(buf.getvalue()).hexdigest()

    def patched(self, path: Path, sha: str):
        return mock.patch.multiple(cfg, PRISMML_URL=path.as_uri(), PRISMML_SHA256=sha,
                                   PRISMML_SIZE=path.stat().st_size, is_mac=lambda: True)

    def setUp(self):
        super().setUp()
        if not shutil.which("curl"):
            self.skipTest("needs curl")
        p = mock.patch.object(install.os, "uname", return_value=mock.Mock(machine="arm64"))
        p.start()
        self.addCleanup(p.stop)

    def test_unpacked_and_found(self):
        path, sha = self.archive()
        with self.patched(path, sha):
            exe, out = self.capture(install.install_prismml, True)
        self.assertEqual(exe, cfg.prismml_dir() / "llama-server", out)
        self.assertEqual(cfg.find_llama_server(Settings.load(), "prismml"), exe)
        self.assertTrue((cfg.prismml_dir() / "libllama.dylib").exists())
        self.assertFalse(any(cfg.prismml_dir().parent.glob("*.tar.gz")))   # the archive is gone

    def test_another_archive_is_refused(self):
        path, _ = self.archive()
        with self.patched(path, "0" * 64):
            exe, out = self.capture(install.install_prismml, True)
        self.assertIsNone(exe)
        self.assertIn("checksum mismatch", out)
        self.assertFalse(cfg.prismml_dir().exists())


if __name__ == "__main__":
    unittest.main()
