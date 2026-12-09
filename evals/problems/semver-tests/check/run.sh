#!/bin/sh
# Hidden checks for semver-tests: how many hidden bugs the agent's tests catch.
# Runs in the working copy; $PROBLEM_DIR is the problem directory.
set -u
PYTHONDONTWRITEBYTECODE=1 exec python3 -B "$PROBLEM_DIR/check/run_mutants.py"
