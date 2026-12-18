#!/usr/bin/env bash
# The gate: every check that must pass before code is allowed to reach the scheduled tasks.
#   scripts/gate.sh          full gate (what CI runs): compile, unit tests, coverage floor, privacy scan, end-to-end rehearsal
#   scripts/gate.sh --fast   pre-commit gate: compile, unit tests, privacy scan on staged files
set -u
cd "$(dirname "$0")/.."
export APPLE_CARD_PLACEHOLDER_OK=${APPLE_CARD_PLACEHOLDER_OK:-1}   # the committed config is placeholders; real tasks do not set this
FAST=0; [ "${1:-}" = "--fast" ] && FAST=1
PY=${PYTHON:-python3}
fail=0
step() { printf '\n== %s\n' "$1"; shift; if "$@"; then echo "   ok"; else echo "   FAILED: $*"; fail=1; fi; }

step "compile every script"          $PY -m compileall -q scripts test
step "unit tests"                    $PY -W ignore -m unittest discover -s test
if [ $FAST -eq 1 ]; then
  step "privacy scan (staged files)" $PY scripts/privacy_scan.py --staged
else
  step "privacy scan (tracked files)" $PY scripts/privacy_scan.py
  if $PY -c "import coverage" 2>/dev/null; then
    INC="scripts/reconcile.py,scripts/sheet_io.py,scripts/analysis.py,scripts/accounts.py,scripts/validate.py,scripts/period.py"
    step "coverage floor 85% on the core modules" bash -c "$PY -W ignore -m coverage run --include='$INC' -m unittest discover -s test >/dev/null 2>&1 && $PY -m coverage report --fail-under=85"
  else
    echo "   (coverage not installed: pip install -r requirements-dev.txt)"
  fi
  step "end-to-end rehearsal"        $PY scripts/e2e.py
fi
printf '\n'; if [ $fail -eq 0 ]; then echo "GATE PASSED"; else echo "GATE FAILED"; fi
exit $fail
