"""Run the unittest suite in tests/ of the current directory; print one JSON object:
{test id: "pass" | "fail" | "error" | "skip"}. Used by run_mutants.py in a fresh process per run."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.getcwd())


class Result(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.outcomes = {}

    def addSuccess(self, test):
        self.outcomes[test.id()] = "pass"

    def addFailure(self, test, err):
        self.outcomes[test.id()] = "fail"

    def addError(self, test, err):
        self.outcomes[test.id()] = "error"

    def addSkip(self, test, reason):
        self.outcomes[test.id()] = "skip"

    def addExpectedFailure(self, test, err):
        self.outcomes[test.id()] = "pass"

    def addUnexpectedSuccess(self, test):
        self.outcomes[test.id()] = "fail"

    def addSubTest(self, test, subtest, err):
        if err is not None:
            self.outcomes[test.id()] = "fail"


suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
result = Result()
with open(os.devnull, "w") as quiet:
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = quiet
    try:
        suite.run(result)
    finally:
        sys.stdout, sys.stderr = old_out, old_err
for test, _ in result.errors:              # import errors of whole modules
    result.outcomes.setdefault(test.id(), "error")
print(json.dumps(result.outcomes))
