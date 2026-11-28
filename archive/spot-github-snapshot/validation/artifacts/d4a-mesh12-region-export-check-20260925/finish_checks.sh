#!/bin/sh
# Finish only the offline Python stages using the existing OpenMC environment.
# The first script already compiled/tested/exported; do not repeat those stages.
set -eu
set -C
ROOT=${SPOT_ROOT}
OUT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
MAP="$ROOT/validation/artifacts/d4a-scattering-picard-map1-20260924"
PARENT="$ROOT/validation/artifacts/d4a-scattering-mesh12-bootstrap-run-20260925"
OLD="$ROOT/validation/artifacts/d4a-scattering-map1-pin-diagnostic-20260925"
RUNTIME="$ROOT/validation/artifacts/d4a-scattering-mesh12-picard-runtime-20260925"
CE="$ROOT/validation/artifacts/d4a-corrected-ce-production-20260923"
PY=${CONDA_ROOT}/envs/openmc-dev/bin/python
export PYTHONDONTWRITEBYTECODE=1
bounded() { "$PY" -c 'import subprocess,sys; subprocess.run(sys.argv[1:],check=True,timeout=10)' "$@"; }
test ! -e "$OUT/pin_crosswalk.csv"
test ! -e "$OUT/result.sha256"
cmp "$OUT/region_rates3.csv" "$OLD/region_rates.csv"
bounded "$PY" "$ROOT/validation/d4_reference/build_d4a_pin_crosswalk.py" \
  --geometry-export "$OUT/saved_geometry.txt" --output-dir "$OUT" > "$OUT/crosswalk_completed.log" 2>&1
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
  shasum -a 256 run_checks.sh finish_checks.sh inputs.sha256 export_d4a_region_rates build.log synthetic.log \
    parent_before.log parent_after.log map_before.log map_after.log old_diagnostic.log \
    runtime_before.log runtime_after.log ce_before.log unchanged_inputs.log \
    old_mesh_export.log fine_mesh_export.log region_rates3.csv region_rates12.csv \
    saved_geometry.txt crosswalk.log crosswalk_completed.log pin_crosswalk.csv geometry_checks.json \
    conservation.json pin_rates12.csv comparison.log comparison/pin_comparison.csv \
    comparison/comparison_summary.json
) > "$OUT/result.sha256"
echo 'OFFLINE READER CHECK PASS: 3-cell byte-identical; 12-cell -> 3 physical zones -> 651 pin-zones'
echo 'DIAGNOSTIC_ONLY: parent CLOSED/0, not a coupled fixed point or final accuracy acceptance'
