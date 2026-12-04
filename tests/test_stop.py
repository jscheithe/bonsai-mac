import os
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (puts src/ on the path)

from bonsai import server
from bonsai.config import Settings


class StopTests(unittest.TestCase):
    def test_stop_signals_only_llama_processes(self):
        names = {101: "llama-swap", 102: "/opt/homebrew/bin/llama-server", 103: "node", 104: "postgres"}
        killed = []
        with mock.patch.object(server, "is_up", return_value=False), \
                mock.patch.object(server, "listening_pids",
                                  side_effect=lambda r: [101, 103] if r == "1235" else [102, 104]), \
                mock.patch.object(server, "_read_pidinfo", return_value={"pid": 105}), \
                mock.patch.object(server, "_alive", side_effect=lambda p: p == 105 and not killed), \
                mock.patch.object(server, "process_name",
                                  side_effect=lambda p: os.path.basename(names.get(p, "bash"))), \
                mock.patch.object(server.os, "kill", side_effect=lambda p, sig: killed.append(p)), \
                mock.patch.object(server, "pid_file", return_value=Path("/nonexistent/server.json")):
            self.assertTrue(server.stop(Settings(), timeout=0))
        self.assertEqual(sorted(set(killed)), [101, 102])   # not node, postgres or the stale pid 105

class MemoryHogsTests(unittest.TestCase):
    def test_footprint_counts_compressed_memory(self):
        ps = " 10 102400 /System/Library/VTDecoderXPCService\n 11 2048000 /Applications/Safari\n" \
             " 12 102400 /usr/bin/kilo\n 13 102400 /usr/bin/kilo\n"
        sizes = {10: 5 * 2**30, 11: 0}          # Safari: footprint unknown, so RSS
        with mock.patch.object(server.subprocess, "run", return_value=mock.Mock(stdout=ps)), \
                mock.patch.object(server, "process_footprint", side_effect=lambda pid: sizes.get(pid, 0)):
            hogs = server.memory_hogs(3)
        self.assertEqual([n for n, _ in hogs], ["VTDecoderXPCService", "Safari", "kilo"])
        self.assertAlmostEqual(hogs[0][1], 5.0)
        self.assertAlmostEqual(hogs[2][1], 0.2, places=2)   # two kilo processes added up


class StopKiloDaemonTests(unittest.TestCase):
    def run_stop(self, running, users):
        from bonsai import cli, kilo, runners
        calls = []
        with mock.patch.object(cli.cfg, "find_kilo", return_value=Path("/usr/bin/kilo")), \
                mock.patch.object(kilo, "daemon_status", return_value={"running": running}), \
                mock.patch.object(kilo, "stop_daemon", side_effect=lambda k: calls.append(k) or True), \
                mock.patch.object(runners, "running_tasks", return_value=users):
            cli._stop_kilo_daemon()
        return calls

    def test_stops_an_idle_daemon(self):
        self.assertEqual(len(self.run_stop(True, [])), 1)

    def test_leaves_a_daemon_a_task_uses(self):
        self.assertEqual(self.run_stop(True, [{"project": "/p", "daemon": True}]), [])

    def test_nothing_to_do_when_not_running(self):
        self.assertEqual(self.run_stop(False, []), [])
