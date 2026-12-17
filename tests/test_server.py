import shlex
import unittest
from unittest import mock
from pathlib import Path

from helpers import IsolatedTest

from bonsai import config as cfg
from bonsai import preflight, runners, server
from bonsai.config import Settings

VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               12000.
Pages active:                            300000.
Pages inactive:                          100000.
Pages speculative:                         3000.
Pages wired down:                        700000.
Pages purgeable:                           1000.
Pages stored in compressor:              400000.
Pages occupied by compressor:             50000.
"""


class SwapConfigTests(IsolatedTest):
    def render(self, only=None):
        s = Settings.load()
        return s, server.swap_config(s, Path("/opt/My Tools/llama-server"), Path("/models/b.gguf"), only)

    def test_all_profiles_present(self):
        s, text = self.render()
        for p in s.profiles.values():
            self.assertIn(f"  {p.model_id}:\n", text)
            self.assertIn(f"-c {p.context} -ctk {p.kv} -ctv {p.kv}", text)
        self.assertIn("ttl: 3600", text)
        self.assertNotIn("routing:", text)  # llama-swap swaps by default; no group needed

    def test_v_cache_type_and_ubatch(self):
        from dataclasses import replace
        s = Settings.load()
        s.profiles = {"mixed": replace(s.profiles["lite"], name="mixed", kv="f16", kv_v="q4_0", ubatch=256)}
        text = server.swap_config(s, Path("/opt/llama-server"), Path("/models/b.gguf"))
        self.assertIn("-ctk f16 -ctv q4_0", text)
        self.assertIn("-ub 256", text)
        self.assertEqual(s.profiles["mixed"].label, "48K · K f16/V q4_0 KV")

    def test_requests_need_the_api_key(self):
        _, text = self.render()
        key = server.api_key()
        self.assertRegex(key, r"^sk-bonsai-[0-9a-f]{48}$")
        self.assertIn(f'apiKeys: ["{key}"]', text)
        self.assertEqual(server.api_key(), key)                     # made once, then kept
        self.assertEqual(server.api_key_file().stat().st_mode & 0o777, 0o600)
        req = server._request(Settings.load(), "/running")
        self.assertEqual(req.get_header("Authorization"), f"Bearer {key}")
        # the model process's own port needs it too: it reads the same file
        for line in text.split("cmd: |\n")[1:]:
            argv = shlex.split(line.splitlines()[0].replace("${PORT}", "P"))
            self.assertEqual(argv[argv.index("--api-key-file") + 1], str(server.api_key_file()))

    def test_asking_the_server_makes_no_key(self):
        self.assertFalse(server.is_up(Settings.load(), timeout=0.2))
        self.assertFalse(server.api_key_file().exists())

    def test_only_pins_one_profile(self):
        s, text = self.render("long")
        self.assertIn("bonsai-long:", text)
        self.assertNotIn("bonsai-lite:", text)

    def test_command_is_shell_parsable_with_spaces(self):
        _, text = self.render("lite")
        cmd_line = text.split("cmd: |\n", 1)[1].splitlines()[0].strip()
        argv = shlex.split(cmd_line)
        self.assertEqual(argv[0], "/opt/My Tools/llama-server")
        self.assertEqual(argv[argv.index("--port") + 1], "${PORT}")
        self.assertEqual(argv[argv.index("--reasoning-budget-message") + 1],
                         "Enough planning. Produce the final answer now.")
        self.assertIn("--chat-template-file", argv)

    def test_sampling_flags(self):
        _, text = self.render("long")
        cmd = text.split("cmd: |\n", 1)[1].splitlines()[0]
        self.assertIn("--temp 1 --top-p 0.95 --top-k 20 --min-p 0 --presence-penalty 0 --repeat-penalty 1", cmd)
        self.assertEqual(cmd.count("--temp"), 1)

    def test_host_caches_are_off(self):
        # The prompt cache and 32 context checkpoints took 7-11 GB of swap on a 16 GB Mac.
        _, text = self.render("long")
        argv = shlex.split(text.split("cmd: |\n", 1)[1].splitlines()[0].replace("${PORT}", "P"))
        self.assertEqual(argv[argv.index("--cache-ram") + 1], "0")
        self.assertEqual(argv[argv.index("--ctx-checkpoints") + 1], str(cfg.CTX_CHECKPOINTS))
        self.assertLessEqual(cfg.CTX_CHECKPOINTS * 150, 1024)        # MiB at 150 MiB each

    def test_ttl_follows_settings(self):
        s = Settings.load()
        s.idle_unload_minutes = 0
        text = server.swap_config(s, Path("/x"), Path("/y"))
        self.assertIn("ttl: 0", text)


class ServerLogTests(IsolatedTest):
    def test_the_model_process_output_is_logged(self):
        settings = Settings.load()
        text = server.swap_config(settings, Path("/bin/llama-server"), Path("/m.gguf"))
        self.assertIn("logToStdout: both", text)

    def test_log_is_trimmed_not_endless(self):
        log = self.tmp / "server.log"
        log.write_bytes(b"x" * 100)
        self.assertFalse(server.trim_log(log, limit=200))
        with open(log, "ab") as writer:                       # the server keeps appending
            writer.write(b"y" * 200)
            writer.flush()
            self.assertTrue(server.trim_log(log, limit=200))
            writer.write(b"after\n")
        self.assertEqual(log.read_bytes(), b"after\n")
        self.assertEqual(len((self.tmp / "server.log.1").read_bytes()), 300)
        log.write_bytes(b"z" * 300)
        server.trim_log(log, limit=200)                        # one old log is kept, not more
        self.assertEqual((self.tmp / "server.log.1").read_bytes(), b"z" * 300)
        self.assertEqual(sorted(p.name for p in self.tmp.glob("server.log*")), ["server.log", "server.log.1"])

    def test_log_tail_skips_the_repeats(self):
        server.log_file().parent.mkdir(parents=True, exist_ok=True)
        server.log_file().write_text(
            "srv load_model: failed to allocate 11.2 GiB on Metal\n"
            + "[WARN] non-200 response, recording partial metrics: status=500\n"
              "[WARN] group: starting bonsai-long failed: upstream command exited prematurely\n" * 5
            + "[INFO] performance: periodic check, checking which monitors are needed\n")
        self.assertEqual(server.log_tail(), [
            "srv load_model: failed to allocate 11.2 GiB on Metal",
            "[WARN] group: starting bonsai-long failed: upstream command exited prematurely"])

    def test_leftover_model_processes_are_found_and_stopped(self):
        ps = ("  111  12000000 /opt/homebrew/bin/llama-server -m /m.gguf --port 10002 --alias bonsai-long -c 98304\n"
              "  222    500000 /usr/bin/python3 something --alias bonsai-long\n"
              "  333   9000000 /opt/homebrew/bin/llama-server -m other.gguf --alias someone-else\n")
        with mock.patch.object(server.subprocess, "run",
                               return_value=mock.Mock(stdout=ps, returncode=0)):
            procs = server.model_processes()
        self.assertEqual([(pid, name) for pid, _, name in procs], [(111, "bonsai-long")])
        self.assertAlmostEqual(procs[0][1], 11.4, places=1)
        killed = []
        with mock.patch.object(server, "is_up", return_value=False), \
                mock.patch.object(server, "listening_pids", return_value=[]), \
                mock.patch.object(server, "model_processes", return_value=procs), \
                mock.patch.object(server, "is_own_process", return_value=True), \
                mock.patch.object(server, "_alive", return_value=False), \
                mock.patch.object(server.os, "kill", side_effect=lambda pid, sig: killed.append(pid)):
            server.stop(Settings.load())
        self.assertEqual(killed, [111])                       # also one that listens on no port


class ReinstallTests(IsolatedTest):
    """Reinstalling bonsai deleted the chat template the running server's config pointed at."""

    def test_the_server_uses_a_copy_of_the_template(self):
        settings = Settings.load()
        binaries = self.tmp / "bin"
        binaries.mkdir()
        for name in ("llama-server", "llama-swap"):
            (binaries / name).write_text("#!/bin/sh\n")
            (binaries / name).chmod(0o755)
        model = self.tmp / "m.gguf"
        model.write_text("")
        settings.llama_server, settings.llama_swap = str(binaries / "llama-server"), str(binaries / "llama-swap")
        settings.prismml_server = settings.llama_server       # Bonsai's PTQ1_0 runs on PrismML's build
        with mock.patch.object(cfg, "find_model", return_value=model):
            server.prepare(settings)
        text = server.swap_config_file().read_text()
        copy = server.template_copy()
        self.assertIn(f"--chat-template-file {copy}", text)
        self.assertNotIn("site-packages", text)
        self.assertEqual(copy.read_bytes(), cfg.chat_template_path().read_bytes())
        self.assertEqual(server.missing_files(), [])
        copy.unlink()                                          # e.g. bonsai reinstalled the old way
        model.unlink()
        self.assertEqual(server.missing_files(), [str(model), str(copy)])

    def test_a_running_server_with_missing_files_is_restarted(self):
        s = Settings.load()
        with mock.patch.object(server, "is_up", return_value=True), \
                mock.patch.object(server, "current_mode", return_value="all"), \
                mock.patch.object(server, "missing_files", return_value=["/gone/chat_template.jinja"]), \
                mock.patch.object(server, "unavailable", return_value=""), \
                mock.patch.object(server, "served_models", return_value=[]), \
                mock.patch.object(runners, "running_tasks", return_value=[]), \
                mock.patch.object(server, "stop") as stop, mock.patch.object(server, "start_detached") as start:
            rc, out = self.capture(preflight.ensure_server, s, s.profile("long"), load=False)
        stop.assert_called_once()
        start.assert_called_once()
        self.assertIn("with the current files", out)
        with mock.patch.object(server, "is_up", return_value=True), \
                mock.patch.object(server, "current_mode", return_value="all"), \
                mock.patch.object(server, "missing_files", return_value=["/gone/chat_template.jinja"]), \
                mock.patch.object(runners, "running_tasks", return_value=[{"project": "/p", "local": True}]), \
                mock.patch.object(server, "unavailable", return_value=""), \
                mock.patch.object(server, "stop") as stop:
            with self.assertRaises(SystemExit):
                self.capture(preflight.ensure_server, s, s.profile("long"), load=False)
        stop.assert_not_called()                               # a run depends on it: only say so


class MemoryTests(unittest.TestCase):
    def test_parse_vm_stat(self):
        m = server.parse_memory(VM_STAT, "total = 2048.00M  used = 1536.50M  free = 511.50M", 16 * 2**30, "1")
        self.assertEqual(m.wired, 700000 * 16384)
        self.assertEqual(m.free, (12000 + 100000 + 3000 + 1000) * 16384)
        self.assertEqual(m.compressed, 50000 * 16384)
        self.assertEqual(m.stored, 400000 * 16384)
        self.assertEqual(m.swap_used, int(1536.5 * 2**20))
        self.assertEqual(m.pressure, "normal")

    def test_parse_vm_stat_comma_decimal_swap(self):
        m = server.parse_memory(VM_STAT, "total = 2,00G  used = 1,25G  free = 0,75G")
        self.assertEqual(m.swap_used, int(1.25 * 2**30))


    def test_parse_power(self):
        import plistlib
        entry = {"ExternalConnected": True, "PowerTelemetryData": {
            "SystemLoad": 32259, "SystemPowerIn": 32259, "SystemVoltageIn": 19922, "SystemCurrentIn": 1619,
            "AccumulatedSystemLoad": 5626599737, "SystemLoadAccumulatorCount": 160692,
            "AccumulatedSystemPowerIn": 5601593495, "SystemPowerInAccumulatorCount": 158430}}
        p = server.parse_power(plistlib.dumps([entry]))
        self.assertEqual((p.watts, p.source, p.accumulated, p.count), (32.259, "adapter", 5626599737, 160692))
        battery = {"ExternalConnected": False, "PowerTelemetryData": {"SystemLoad": 9500, "SystemPowerIn": 0}}
        self.assertEqual(server.parse_power(plistlib.dumps([battery])), server.Power(9.5, "battery"))   # no sums
        self.assertIsNone(server.parse_power(plistlib.dumps([{"ExternalConnected": True}])))   # older macOS
        self.assertIsNone(server.parse_power(b""))                                           # no battery
        self.assertIsNone(server.parse_power(b"not a plist"))
        with mock.patch.object(cfg, "is_mac", return_value=False):
            self.assertIsNone(server.power())

    def test_footprint_is_zero_where_unknown(self):
        self.assertEqual(server.process_footprint(0), 0)
        with mock.patch.object(cfg, "is_mac", return_value=False):
            self.assertEqual(server.process_footprint(1), 0)
        with mock.patch.object(server, "model_processes", return_value=[]):
            self.assertEqual(server.model_footprint(), 0)


if __name__ == "__main__":
    unittest.main()


class SecretScanTests(unittest.TestCase):
    def test_patterns(self):
        from bonsai.secretscan import scan_text
        text = "\n".join([
            "nothing here",
            "-----BEGIN RSA " + "PRIVATE KEY-----",
            "aws AKIA" + "ABCDEFGHIJKLMNOP",
            "token gh" + "p_" + "a" * 36,
            "the word sk-learn is fine",
        ])
        kinds = {kind for _, kind in scan_text(text)}
        self.assertEqual(kinds, {"private key", "AWS access key", "GitHub token"})

    def test_more_formats(self):
        from bonsai.secretscan import scan_text
        samples = {
            "PGP private key": "-----BEGIN PGP " + "PRIVATE KEY BLOCK-----",
            "AWS secret key": "aws_secret_access_key = " + "wJalrXUtnFEMI/K7MDENG/bPxRfiCY" + "EXAMPLEKEY",
            "GitLab token": "glpat-" + "x" * 20,
            "Stripe live key": "sk_live_" + "4" * 24,
            "Slack webhook": "https://hooks.slack.com/services/" + "T000/B000/" + "x" * 24,
        }
        for kind, line in samples.items():
            self.assertEqual([k for _, k in scan_text(line)], [kind], line)
        self.assertEqual(scan_text("sk_test_" + "4" * 24 + " and glpat- short"), [])
