#!/bin/sh
# Hidden acceptance tests: build parson.c as strict C89, link the pointer tests.
# Runs in the run's working copy; $PROBLEM_DIR points at this problem directory.
set -u
tmp="${TMPDIR:-/tmp}/bonsai-pointer-$$"
trap 'rm -f "$tmp" "$tmp.o"' EXIT
if ! cc -std=c89 -pedantic-errors -Wall -Wextra -c parson.c -o "$tmp.o"; then
  echo "FAIL: parson.c does not compile as strict C89"
  exit 1
fi
echo "ok: parson.c compiles with -std=c89 -pedantic-errors"
cc -std=c99 -I. "$PROBLEM_DIR/check/pointer_test.c" "$tmp.o" -o "$tmp" || {
  echo "FAIL: pointer tests do not link (missing or misdeclared API?)"
  exit 1
}
"$tmp"
rc=$?
if [ "$rc" -gt 128 ]; then
  echo "FAIL: the tests crashed (signal $((rc - 128)), e.g. a double free); the FAIL lines above came before it"
fi
exit "$rc"
