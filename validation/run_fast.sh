#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
# Some small Fortran tests emit .mod files into their current directory.
# Keep all such outputs away from the restored source/runtime tree.
FAST_WORKDIR=$(mktemp -d "${TMPDIR:-/tmp}/spot-fast.XXXXXX")
trap 'rm -rf "$FAST_WORKDIR"' EXIT HUP INT TERM
cd "$FAST_WORKDIR"

PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/d4_reference/test_evidence_diagnostics.py"

PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/d4_reference/test_d4a_spot_ce_receipts.py"

printf '%s\n' 'SPOT ACTIVE FAST PASS'
