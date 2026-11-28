#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
python3 "$ROOT/validation/check_method_contract.py"

ARTIFACTS="$ROOT/validation/artifacts"
FINAL="$ARTIFACTS/level3-rank-tolerance"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level3-rank-tolerance-${STAMP}-$$"
LOCK="$ARTIFACTS/.level3-rank-tolerance.lock"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
DLIB370=${DLIB370:-${DRAGON_ROOT}/Dragon/irena_colorset_assembly_pin/pincell/DLIB_370}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
RANK_TOL_PARALLEL=${RANK_TOL_PARALLEL:-0}
export OMP_NUM_THREADS

test -x "$DRAGON"
test -f "$DLIB370"
case "$RANK_TOL_PARALLEL" in
  0|1) ;;
  *) echo "RANK_TOL_PARALLEL must be 0 or 1" >&2; exit 2 ;;
esac

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-3 rank-tolerance run owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if [ "$status" -ne 0 ]; then
    echo "LEVEL3 RANK RUN FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs"
DRAGON_SOURCE_SHA256=$(sha256sum "$DRAGON" | awk '{print $1}')
cp "$DRAGON" "$RUN/inputs/Dragon"
test -x "$RUN/inputs/Dragon"
test "$DRAGON_SOURCE_SHA256" = \
  "$(sha256sum "$RUN/inputs/Dragon" | awk '{print $1}')"
cp "$ROOT/validation/level3/rank_tolerance.x2m" "$RUN/inputs/"
cp "$ROOT/validation/level3/compare_rank_tolerances.x2m" "$RUN/inputs/"
cp "$ROOT/validation/level3/check_rank_case.py" "$RUN/inputs/"
cp "$ROOT/validation/level3/check_rank_tolerance.py" "$RUN/inputs/"
cp "$ROOT/validation/level3/rank_case_contract.py" "$RUN/inputs/"
cp "$ROOT/validation/check_symlink_manifest.py" "$RUN/inputs/"
cp "$ROOT/data/SpotSnapBld.c2m" "$RUN/inputs/"
cp "$ROOT/data/SpotLibrary.c2m" "$RUN/inputs/"
cp "$ROOT/data/rnr_0burn_spot_proc/rnr_cc.c2m" "$RUN/inputs/"
cp "$ROOT/data/rnr_0burn_spot_proc/rnr_interpol.c2m" "$RUN/inputs/"
cp "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" "$RUN/inputs/"

(
  cd "$RUN"
  sha256sum \
    inputs/Dragon \
    "$DLIB370" \
    inputs/rank_tolerance.x2m \
    inputs/compare_rank_tolerances.x2m \
    inputs/check_rank_case.py \
    inputs/check_rank_tolerance.py \
    inputs/rank_case_contract.py \
    inputs/check_symlink_manifest.py \
    inputs/SpotSnapBld.c2m \
    inputs/SpotLibrary.c2m \
    inputs/rnr_cc.c2m \
    inputs/rnr_interpol.c2m \
    inputs/irena_pincell.dat \
    > input_manifest.sha256
)
{
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "RANK_TOL_PARALLEL=$RANK_TOL_PARALLEL"
  echo "DRAGON_SOURCE_PATH=$DRAGON"
  echo "DRAGON_SOURCE_SHA256=$DRAGON_SOURCE_SHA256"
  echo "DRAGON_EXECUTED=inputs/Dragon"
  echo "DLIB370=$DLIB370"
} > "$RUN/run_environment.txt"

run_case() {
  label=$1
  epsilon=$2
  case_run="$RUN/$label"
  mkdir -p "$case_run"
  ln -s "$DLIB370" "$case_run/DLIB8R1_370"
  ln -s ../inputs/SpotSnapBld.c2m "$case_run/SpotSnapBld.c2m"
  ln -s ../inputs/SpotLibrary.c2m "$case_run/SpotLibrary.c2m"
  ln -s ../inputs/rnr_cc.c2m "$case_run/rnr_cc.c2m"
  ln -s ../inputs/rnr_interpol.c2m "$case_run/rnr_interpol.c2m"
  ln -s ../inputs/irena_pincell.dat "$case_run/irena_pincell.dat"
  sed "s/REAL solver_eps := 1.0E-6 ;/REAL solver_eps := $epsilon ;/" \
    "$RUN/inputs/rank_tolerance.x2m" > "$case_run/input.x2m"
  (
    cd "$case_run"
    "$RUN/inputs/Dragon" < input.x2m > rank.log 2> rank.err
  )
  test ! -s "$case_run/rank.err"
  test -s "$case_run/rank1_flux.xsm"
  test -s "$case_run/rank2_flux.xsm"
  test -s "$case_run/rank3_flux.xsm"
  test -s "$case_run/rank_track.xsm"
  python3 "$RUN/inputs/check_rank_case.py" \
    "$case_run/rank.log" "$epsilon" > "$case_run/check.log"
}

if [ "$RANK_TOL_PARALLEL" -eq 1 ]; then
  run_case t4 1.0E-4 & p4=$!
  run_case t5 1.0E-5 & p5=$!
  run_case t6 1.0E-6 & p6=$!
  run_case half 5.0E-7 & ph=$!
  case_status=0
  for pid in "$p4" "$p5" "$p6" "$ph"; do
    if wait "$pid"; then :; else case_status=1; fi
  done
  test "$case_status" -eq 0
else
  run_case t4 1.0E-4
  run_case t5 1.0E-5
  run_case t6 1.0E-6
  run_case half 5.0E-7
fi
for label in t4 t5 t6 half; do
  cat "$RUN/$label/check.log"
done

# One TRACK can be shared only after exact serialized identity is established.
cmp "$RUN/t4/rank_track.xsm" "$RUN/t5/rank_track.xsm"
cmp "$RUN/t5/rank_track.xsm" "$RUN/t6/rank_track.xsm"
cmp "$RUN/t6/rank_track.xsm" "$RUN/half/rank_track.xsm"
echo "RANK TOLERANCE TRACK IDENTITY PASS"

COMPARE="$RUN/compare"
mkdir -p "$COMPARE"
for label in t4 t5 t6 half; do
  for rank in 1 2 3; do
    source="$RUN/$label/rank${rank}_flux.xsm"
    copy="$COMPARE/${label}_rank${rank}.xsm"
    cp "$source" "$copy"
    cmp "$source" "$copy"
  done
done
ln -s ../t6/rank_track.xsm "$COMPARE/rank_track.xsm"

(
  cd "$COMPARE"
  "$RUN/inputs/Dragon" < "$RUN/inputs/compare_rank_tolerances.x2m" \
    > compare.log 2> compare.err
)
test ! -s "$COMPARE/compare.err"
python3 "$RUN/inputs/check_rank_tolerance.py" \
  "$RUN/t4/rank.log" "$RUN/t5/rank.log" "$RUN/t6/rank.log" \
  "$RUN/half/rank.log" "$COMPARE/compare.log" \
  > "$RUN/selection.log"
cat "$RUN/selection.log"
selected_rank=$(sed -n \
  's/^LEVEL3 RANK SCREEN PASS: largest admissible rank=\([123]\);.*/\1/p' \
  "$RUN/selection.log")
case "$selected_rank" in
  1|2|3) ;;
  *) echo "could not recover the checked selected rank" >&2; exit 2 ;;
esac
echo "$selected_rank" > "$RUN/selected_rank.txt"

# Recheck every frozen input after all numerical and comparison work.
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
  find . -type l -print | sort | while IFS= read -r link; do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt \
    > symlink_manifest_check.log
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
)

# Publish only a fully checked run. The pre-strict artifact tree is obsolete.
rm -rf "$FINAL"
mv "$RUN" "$FINAL"
RUN="$FINAL"
echo "LEVEL3 RANK TOLERANCE EVIDENCE PUBLISHED: $FINAL"
