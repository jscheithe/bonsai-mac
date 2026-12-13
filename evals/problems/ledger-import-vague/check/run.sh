#!/bin/sh
# Hidden checks for ledger-import-vague; run in the working copy, $PROBLEM_DIR is the
# problem directory. Prints "ledger checks: N passed, M failed".
set -u
PYTHONDONTWRITEBYTECODE=1 exec python3 -B "$PROBLEM_DIR/check/check_import.py"
