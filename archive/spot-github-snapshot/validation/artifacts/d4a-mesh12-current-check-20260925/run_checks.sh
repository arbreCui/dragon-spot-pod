#!/bin/sh
# Independent offline reader: no solver build, transport or active-state write.
set -eu
set -C
ROOT=${SPOT_ROOT}
OUT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PARENT="$ROOT/validation/artifacts/d4a-scattering-mesh12-bootstrap-run-20260925"
MAP="$ROOT/validation/artifacts/d4a-scattering-picard-map1-20260924"
OLD="$ROOT/validation/artifacts/d4a-scattering-map1-leakage-diagnostic-20260925"
RUNTIME="$ROOT/validation/artifacts/d4a-scattering-mesh12-picard-runtime-20260925"
LIVE="$ROOT/validation/artifacts/d4a-scattering-mesh12-picard-map1-20260925/runtime"
GANLIB="$ROOT/Ganlib/lib/Darwin_arm64"
PY=/opt/homebrew/bin/python3
export PYTHONDONTWRITEBYTECODE=1
test ! -e "$OUT/diagnose_d4a_axial_current"
bounded() { "$PY" -c 'import subprocess,sys; subprocess.run(sys.argv[1:],check=True,timeout=10)' "$@"; }
shasum -a 256 "$ROOT/validation/iterative/diagnose_d4a_axial_current.f90" \
  "$ROOT/validation/iterative/test_d4a_axial_current.py" "$ROOT/src/SPOT_LEAKAGE.f90" \
  "$ROOT/src/SPOSTATE.f90" "$GANLIB/libGanlib.a" "$GANLIB/modules/ganlib.mod" \
  "$PARENT/result.sha256" "$MAP/result.sha256" "$OLD/result.sha256" \
  "$RUNTIME/runtime.sha256" "$LIVE/runtime.sha256" > "$OUT/inputs.sha256"
(cd "$PARENT" && bounded shasum -a 256 -c result.sha256) > "$OUT/parent_before.log"
(cd "$MAP" && bounded shasum -a 256 -c result.sha256) > "$OUT/map_before.log"
(cd "$OLD" && bounded shasum -a 256 -c result.sha256) > "$OUT/old_diagnostic.log"
(cd "$RUNTIME" && bounded shasum -a 256 -c runtime.sha256) > "$OUT/runtime_before.log"
(cd "$LIVE" && bounded shasum -a 256 -c runtime.sha256) > "$OUT/live_before.log"
TMP=$(mktemp -d ${TMPDIR}/d4a-current-reader.XXXXXX)
cp "$ROOT/validation/iterative/diagnose_d4a_axial_current.f90" "$TMP/"
(
  cd "$TMP"
  bounded gfortran -std=f2008 -O0 -g -pedantic -Wall -Wextra -Werror \
    -Wno-compare-reals -fcheck=all -ffp-contract=off -fno-fast-math \
    -I "$GANLIB/modules" diagnose_d4a_axial_current.f90 "$GANLIB/libGanlib.a" \
    -lstdc++ -o diagnose_d4a_axial_current
) > "$OUT/build.log" 2>&1
cp "$TMP/diagnose_d4a_axial_current" "$OUT/"
bounded "$PY" "$ROOT/validation/iterative/test_d4a_axial_current.py" \
  --host "$OUT/diagnose_d4a_axial_current" > "$OUT/synthetic.log" 2>&1
(
  cd "$MAP"
  bounded "$OUT/diagnose_d4a_axial_current" initial_axial_track.xsm closed_axial.xsm "$OUT/current3.csv"
) > "$OUT/current3.log" 2>&1
cmp "$OUT/current3.csv" "$OLD/current.csv"
(
  cd "$PARENT"
  bounded "$OUT/diagnose_d4a_axial_current" initial_axial_track.xsm closed_axial.xsm "$OUT/current12.csv"
) > "$OUT/current12.log" 2>&1
bounded "$PY" "$OUT/verify_csv.py" > "$OUT/verification.log" 2>&1
(cd "$PARENT" && bounded shasum -a 256 -c result.sha256) > "$OUT/parent_after.log"
(cd "$MAP" && bounded shasum -a 256 -c result.sha256) > "$OUT/map_after.log"
(cd "$RUNTIME" && bounded shasum -a 256 -c runtime.sha256) > "$OUT/runtime_after.log"
(cd "$LIVE" && bounded shasum -a 256 -c runtime.sha256) > "$OUT/live_after.log"
bounded shasum -a 256 -c "$OUT/inputs.sha256" > "$OUT/unchanged_inputs.log"
(
  cd "$OUT"
  shasum -a 256 run_checks.sh verify_csv.py inputs.sha256 diagnose_d4a_axial_current \
    build.log synthetic.log parent_before.log parent_after.log map_before.log map_after.log \
    old_diagnostic.log runtime_before.log runtime_after.log live_before.log live_after.log \
    unchanged_inputs.log current3.csv current3.log current12.csv current12.log summary.json verification.log
) > "$OUT/result.sha256"
echo 'OFFLINE CURRENT READER PASS; OLD CSV UNCHANGED; CLOSED/0 DIAGNOSTIC ONLY'
