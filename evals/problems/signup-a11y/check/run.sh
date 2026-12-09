#!/bin/sh
# Hidden checks for signup-a11y; run in the working copy, $PROBLEM_DIR is the
# problem directory. The page checks need python3, the validate.js tests Node.
# Prints "signup checks: N passed, M failed" last.
set -u
out=$(PYTHONDONTWRITEBYTECODE=1 python3 -B "$PROBLEM_DIR/check/check_page.py" 2>&1)
printf '%s\n' "$out" | grep -v '^page checks:'
page=$(printf '%s\n' "$out" | sed -n 's/^page checks: \([0-9]*\) passed, \([0-9]*\) failed$/\1 \2/p')
[ -n "$page" ] || { echo "FAIL page checks did not run"; page="0 15"; }
if command -v node >/dev/null 2>&1; then
  out=$(node "$PROBLEM_DIR/check/check_validate.mjs" 2>&1)
else
  out="FAIL validate: node is not installed"
fi
printf '%s\n' "$out" | grep -v '^validate checks:'
js=$(printf '%s\n' "$out" | sed -n 's/^validate checks: \([0-9]*\) passed, \([0-9]*\) failed$/\1 \2/p')
[ -n "$js" ] || js="0 20"
set -- $page $js
echo "signup checks: $(($1 + $3)) passed, $(($2 + $4)) failed"
[ $(($2 + $4)) -eq 0 ]
