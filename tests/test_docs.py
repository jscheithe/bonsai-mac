import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DocsTests(unittest.TestCase):
    def test_docs_are_up_to_date(self):
        """docs/html must be what tools/gendocs.py makes from the current code and docs/src.

        Fails on a [[reference]] to something that no longer exists, a link to a missing
        page, or a code change without `python3 tools/gendocs.py` afterwards."""
        res = subprocess.run([sys.executable, str(ROOT / "tools" / "gendocs.py"), "--check"],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
