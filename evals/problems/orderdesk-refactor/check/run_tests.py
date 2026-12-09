"""Run every hidden_*.py here against the working copy (the current directory).

Each test imports what it needs itself, so a missing or broken module fails
only the tests that need it, and the count is always the same: the last line
says "shop tests: N passed, M failed". Exit 0 only if every test passes.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.getcwd(), HERE]

loader = unittest.TestLoader()
suite = unittest.TestSuite()
for name in sorted(f[:-3] for f in os.listdir(HERE) if f.startswith("hidden_") and f.endswith(".py")):
    suite.addTests(loader.loadTestsFromName(name))

result = unittest.TestResult()
suite.run(result)
failed = {}
for test, trace in result.failures + result.errors:
    last = [line for line in trace.strip().splitlines() if line.strip()][-1]
    failed[test.id()] = last
for test_id, last in sorted(failed.items()):
    print("FAIL %s: %s" % (test_id.split(".", 1)[1], last[:200]))
total = result.testsRun
print("shop tests: %d passed, %d failed" % (total - len(failed), len(failed)))
sys.exit(0 if not failed and total else 1)
