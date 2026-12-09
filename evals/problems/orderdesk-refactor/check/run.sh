#!/bin/sh
# Hidden acceptance tests for orderdesk-refactor; run in the working copy,
# $PROBLEM_DIR is the problem directory. Prints "shop tests: N passed, M failed".
set -u
PYTHONDONTWRITEBYTECODE=1 exec python3 -B "$PROBLEM_DIR/check/run_tests.py"
