#!/bin/sh
# Offline reader only. No Dragon build, transport, or modification of archives.
set -eu
set -C
ROOT=${SPOT_ROOT}
OUT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
MAP="$ROOT/validation/artifacts/d4a-scattering-picard-map1-20260924"
PARENT="$ROOT/validation/artifacts/d4a-scattering-mesh12-bootstrap-run-20260925"
OLD="$ROOT/validation/artifacts/d4a-scattering-map1-pin-diagnostic-20260925"
RUNTIME="$ROOT/validation/artifacts/d4a-scattering-mesh12-picard-runtime-20260925"
CE="$ROOT/validation/artifacts/d4a-corrected-ce-production-20260923"
GANLIB="$ROOT/Ganlib/lib/Darwin_arm64"
PY=/opt/homebrew/bin/python3
export PYTHONDONTWRITEBYTECODE=1
test ! -e "$OUT/export_d4a_region_rates"
bounded() { "$PY" -c 'import subprocess,sys; subprocess.run(sys.argv[1:],check=True,timeout=10)' "$@"; }
shasum -a 256 "$ROOT/validation/iterative/export_d4a_region_rates.f90" \
  "$ROOT/validation/iterative/test_d4a_region_rates.f90" \
  "$ROOT/validation/iterative/test_d4a_region_rates.py" "$ROOT/src/SPORATE.f90" \
  "$GANLIB/libGanlib.a" "$GANLIB/modules/ganlib.mod" \
  "$ROOT/validation/iterative/export_d4a_region_rates" \
  "$ROOT/validation/iterative/export_d4a_pin_geometry" \
  "$ROOT/validation/d4_reference/build_d4a_pin_crosswalk.py" \
  "$ROOT/validation/d4_reference/expand_d4a_pin_rates.py" \
  "$ROOT/validation/d4_reference/compare_d4a_pin_rates.py" \
  "$PARENT/result.sha256" "$MAP/result.sha256" "$OLD/result.sha256" \
  "$RUNTIME/runtime.sha256" "$CE/result_receipt.sha256" \
  "$CE/reference_result.json" > "$OUT/inputs.sha256"
(cd "$PARENT" && bounded shasum -a 256 -c result.sha256) > "$OUT/parent_before.log"
(cd "$MAP" && bounded shasum -a 256 -c result.sha256) > "$OUT/map_before.log"
(cd "$OLD" && bounded shasum -a 256 -c result.sha256) > "$OUT/old_diagnostic.log"
(cd "$RUNTIME" && bounded shasum -a 256 -c runtime.sha256) > "$OUT/runtime_before.log"
(cd "$CE" && bounded shasum -a 256 -c result_receipt.sha256) > "$OUT/ce_before.log"
TMP=$(mktemp -d ${TMPDIR}/d4a-region-export.XXXXXX)
cp "$ROOT/validation/iterative/export_d4a_region_rates.f90" "$TMP/"
cp "$ROOT/src/SPORATE.f90" "$TMP/"
(
  cd "$TMP"
  bounded gfortran -std=f2008 -O0 -g -pedantic -Wall -Wextra -Werror \
    -Wno-compare-reals -Wno-unused-dummy-argument -fcheck=all -ffp-contract=off \
    -fno-fast-math -I "$GANLIB/modules" export_d4a_region_rates.f90 SPORATE.f90 \
    "$GANLIB/libGanlib.a" -lstdc++ -o export_d4a_region_rates
) > "$OUT/build.log" 2>&1
cp "$TMP/export_d4a_region_rates" "$OUT/"
bounded "$PY" "$ROOT/validation/iterative/test_d4a_region_rates.py" \
  --exporter "$OUT/export_d4a_region_rates" > "$OUT/synthetic.log" 2>&1
(
  cd "$MAP"
  bounded "$OUT/export_d4a_region_rates" closed_axial.xsm initial_axial_track.xsm \
    initial_axial_macrolib.xsm "$OUT/region_rates3.csv"
) > "$OUT/old_mesh_export.log" 2>&1
cmp "$OUT/region_rates3.csv" "$OLD/region_rates.csv"
(
  cd "$PARENT"
  bounded "$OUT/export_d4a_region_rates" closed_axial.xsm initial_axial_track.xsm \
    initial_axial_macrolib.xsm "$OUT/region_rates12.csv"
  bounded "$ROOT/validation/iterative/export_d4a_pin_geometry" \
    closed_snapshots.xsm "$OUT/saved_geometry.txt"
) > "$OUT/fine_mesh_export.log" 2>&1
bounded "$PY" "$ROOT/validation/d4_reference/build_d4a_pin_crosswalk.py" \
  --geometry-export "$OUT/saved_geometry.txt" --output-dir "$OUT" > "$OUT/crosswalk.log"
cmp "$OUT/pin_crosswalk.csv" "$OLD/pin_crosswalk.csv"
bounded "$PY" "$ROOT/validation/d4_reference/expand_d4a_pin_rates.py" \
  "$OUT/pin_crosswalk.csv" "$OUT/region_rates12.csv" "$OUT/pin_rates12.csv" \
  > "$OUT/conservation.json"
bounded "$PY" "$ROOT/validation/d4_reference/compare_d4a_pin_rates.py" \
  "$OUT/pin_rates12.csv" "$CE/reference_result.json" "$OUT/comparison" > "$OUT/comparison.log"
(cd "$PARENT" && bounded shasum -a 256 -c result.sha256) > "$OUT/parent_after.log"
(cd "$MAP" && bounded shasum -a 256 -c result.sha256) > "$OUT/map_after.log"
(cd "$RUNTIME" && bounded shasum -a 256 -c runtime.sha256) > "$OUT/runtime_after.log"
bounded shasum -a 256 -c "$OUT/inputs.sha256" > "$OUT/unchanged_inputs.log"
(
  cd "$OUT"
  shasum -a 256 run_checks.sh inputs.sha256 export_d4a_region_rates build.log synthetic.log \
    parent_before.log parent_after.log map_before.log map_after.log old_diagnostic.log \
    runtime_before.log runtime_after.log ce_before.log unchanged_inputs.log \
    old_mesh_export.log fine_mesh_export.log region_rates3.csv region_rates12.csv \
    saved_geometry.txt crosswalk.log pin_crosswalk.csv geometry_checks.json conservation.json \
    pin_rates12.csv comparison.log comparison/pin_comparison.csv comparison/comparison_summary.json
) > "$OUT/result.sha256"
echo 'OFFLINE READER CHECK PASS: 3-cell byte-identical; 12-cell -> 3 physical zones -> 651 pin-zones'
echo 'DIAGNOSTIC_ONLY: parent CLOSED/0, not a coupled fixed point or final accuracy acceptance'
