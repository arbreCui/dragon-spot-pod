#!/bin/sh
# One saved-state diagnostic; uses existing readers only. No build/transport.
set -eu
set -C
ROOT=${SPOT_ROOT}
OUT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
MAP="$ROOT/validation/artifacts/d4a-scattering-picard-map1-20260924"
LEAK="$ROOT/validation/artifacts/d4a-scattering-map1-leakage-diagnostic-20260925"
CE="$ROOT/validation/artifacts/d4a-corrected-ce-production-20260923"
PY=${CONDA_ROOT}/envs/openmc-dev/bin/python
export PYTHONDONTWRITEBYTECODE=1
test "$(shasum -a 256 "$MAP/result.sha256" | awk '{print $1}')" = d45a0ff43100b0f9ec9ce5be693650bcf771e30eb9577d56cb7fa309d943f7ed
test "$(shasum -a 256 "$CE/result_receipt.sha256" | awk '{print $1}')" = 84b0a10c2ad4762344d205c601392b2017534e5e542a7e58c1500e8400a871fe
test ! -e "$OUT/region_rates.csv"
bounded() { "$PY" -c 'import subprocess,sys; subprocess.run(sys.argv[1:],check=True,timeout=10)' "$@"; }
shasum -a 256 "$MAP/result.sha256" "$MAP/closed_snapshots.xsm" \
  "$LEAK/result.sha256" "$LEAK/rates.csv" "$LEAK/summary.json" \
  "$CE/result_receipt.sha256" "$CE/source_manifest.json" \
  "$CE/reference_result.json" "$ROOT/validation/iterative/export_d4a_pin_geometry" \
  "$ROOT/validation/iterative/export_d4a_pin_geometry.f90" \
  "$ROOT/validation/d4_reference/build_d4a_pin_crosswalk.py" \
  "$ROOT/validation/d4_reference/expand_d4a_pin_rates.py" \
  "$ROOT/validation/d4_reference/compare_d4a_pin_rates.py" > "$OUT/inputs.sha256"
(cd "$MAP" && shasum -a 256 -c result.sha256) > "$OUT/map_before.log"
(cd "$LEAK" && shasum -a 256 -c result.sha256 && shasum -a 256 -c inputs.sha256) > "$OUT/leakage_inputs.log"
(cd "$CE" && shasum -a 256 -c result_receipt.sha256 && shasum -a 256 -c source_manifest.sha256) > "$OUT/ce_inputs.log"
(
  cd "$MAP"
  bounded "$ROOT/validation/iterative/export_d4a_pin_geometry" \
    closed_snapshots.xsm "$OUT/saved_geometry.txt"
) > "$OUT/geometry_export.log"
cp "$LEAK/rates.csv" "$OUT/region_rates.csv"
bounded "$PY" "$ROOT/validation/d4_reference/build_d4a_pin_crosswalk.py" \
  --geometry-export "$OUT/saved_geometry.txt" --output-dir "$OUT" > "$OUT/crosswalk.log"
bounded "$PY" "$ROOT/validation/d4_reference/expand_d4a_pin_rates.py" \
  "$OUT/pin_crosswalk.csv" "$OUT/region_rates.csv" "$OUT/pin_rates.csv" > "$OUT/conservation.json"
bounded "$PY" "$ROOT/validation/d4_reference/compare_d4a_pin_rates.py" \
  "$OUT/pin_rates.csv" "$CE/reference_result.json" "$OUT/comparison" > "$OUT/comparison.log"
(cd "$MAP" && shasum -a 256 -c result.sha256) > "$OUT/map_after.log"
shasum -a 256 -c "$OUT/inputs.sha256" > "$OUT/unchanged_inputs.log"
(
  cd "$OUT"
  shasum -a 256 read_saved.sh inputs.sha256 map_before.log map_after.log \
    leakage_inputs.log ce_inputs.log geometry_export.log saved_geometry.txt \
    region_rates.csv crosswalk.log pin_crosswalk.csv geometry_checks.json \
    conservation.json pin_rates.csv comparison.log unchanged_inputs.log \
    comparison/pin_comparison.csv comparison/comparison_summary.json
) > "$OUT/result.sha256"
echo 'DIAGNOSTIC_ONLY: REPAIRED CLOSED/1 NOT_MET; 651 PIN/FLOOR FRACTIONS; NO TRANSPORT OR FINAL ACCURACY ACCEPTANCE'
