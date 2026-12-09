#!/bin/sh
# Hidden checks for sqlite-reports; run in the working copy, $PROBLEM_DIR is the
# problem directory. Prints "report tests: N passed, M failed".
set -u
PYTHONDONTWRITEBYTECODE=1 exec python3 -B "$PROBLEM_DIR/check/run_reports.py"
