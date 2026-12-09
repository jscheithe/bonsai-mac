#!/bin/sh
# Hidden checks for sales-report; run in the working copy, $PROBLEM_DIR is the
# problem directory. Prints "report checks: N passed, M failed".
set -u
PYTHONDONTWRITEBYTECODE=1 exec python3 -B "$PROBLEM_DIR/check/check_report.py"
