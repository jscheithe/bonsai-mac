import shlex
import unittest
from unittest import mock
from pathlib import Path

from helpers import IsolatedTest

from bonsai import server
from bonsai.config import Settings

VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               12000.
Pages active:                            300000.
Pages inactive:                          100000.
Pages speculative:                         3000.
Pages wired down:                        700000.
Pages purgeable:                           1000.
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


class MemoryTests(unittest.TestCase):
    def test_parse_vm_stat(self):
        m = server.parse_memory(VM_STAT, "total = 2048.00M  used = 1536.50M  free = 511.50M", 16 * 2**30, "1")
        self.assertEqual(m.wired, 700000 * 16384)
        self.assertEqual(m.free, (12000 + 100000 + 3000 + 1000) * 16384)
        self.assertEqual(m.compressed, 50000 * 16384)
        self.assertEqual(m.swap_used, int(1536.5 * 2**20))
        self.assertEqual(m.pressure, "normal")

    def test_parse_vm_stat_comma_decimal_swap(self):
        m = server.parse_memory(VM_STAT, "total = 2,00G  used = 1,25G  free = 0,75G")
        self.assertEqual(m.swap_used, int(1.25 * 2**30))


class LaunchAgentTests(unittest.TestCase):
    def test_plist_escapes_and_restarts_only_on_crash(self):
        text = server.launch_agent_plist("/Users/a&b/.local/bin/bonsai")
        self.assertIn("/Users/a&amp;b/.local/bin/bonsai", text)
        self.assertIn("<string>start</string><string>--foreground</string>", text)
        self.assertIn("<key>SuccessfulExit</key><false/>", text)


if __name__ == "__main__":
    unittest.main()


class SecretScanTests(unittest.TestCase):
    def test_patterns(self):
        from bonsai.secrets import scan_text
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
        from bonsai.secrets import scan_text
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
