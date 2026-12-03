import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENDOCS = ROOT / "tools" / "gendocs.py"


class DocsTests(unittest.TestCase):
    """docs/html is built from docs/src and the code (`python3 tools/gendocs.py`), not kept in git."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "html"
        cls.res = subprocess.run([sys.executable, str(GENDOCS), "--out", str(cls.out)],
                                 capture_output=True, text=True, cwd=ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_docs_build(self):
        """Fails on a [[reference]] to something that no longer exists or a link to a missing page."""
        self.assertEqual(self.res.returncode, 0, self.res.stdout + self.res.stderr)

    def test_search_index_covers_pages_and_code(self):
        text = (self.out / "search-index.js").read_text()
        index = json.loads(text[text.index("=") + 1:].strip().rstrip(";"))
        urls = {e[2] for e in index}
        self.assertIn("api-task.html#run_task", urls)                  # functions
        self.assertIn("api-config.html#MODEL_SHA256", urls)            # constants
        self.assertIn("api-evals.run.html#run", urls)                  # modules in the evals package
        self.assertIn("security.html#guards", urls)                    # learning-page sections
        leftovers = [e[2] for e in index if len(e) != 5 or not e[0]
                     or any(tag in e[3] for tag in ('class="', "<div", "<span", "<code>"))]
        self.assertEqual(leftovers, [])                                  # plain text, no HTML
        js = (self.out / "search.js").read_text()
        self.assertIn('t.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\$&")', js)   # regex escaping survived


if __name__ == "__main__":
    unittest.main()
