#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
SIXTEENTH_RUN="$ARTIFACTS/level5-checkpoint-leakage-sixteenth"
FINAL="$ARTIFACTS/level5-checkpoint-leakage-saturation"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-checkpoint-leakage-saturation-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-checkpoint-leakage-saturation.lock"
PREVIOUS="$ARTIFACTS/.level5-checkpoint-leakage-saturation.previous-$$"
REFERENCE_DRAGON="$SIXTEENTH_RUN/inputs/Dragon"
DRAGON=${DRAGON:-"$REFERENCE_DRAGON"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

CHECKPOINT="$SIXTEENTH_RUN/level5_pre_return.xsm"
REFERENCE_PROBE="$SIXTEENTH_RUN/sixteenth_probe.log"
REFERENCE_COMPARE_A="$SIXTEENTH_RUN/sixteenth_compare_a.log"
REFERENCE_COMPARE_B="$SIXTEENTH_RUN/sixteenth_compare_b.log"
REFERENCE_CLASSIFICATION="$SIXTEENTH_RUN/classification.txt"
REFERENCE_TRACK="$SIXTEENTH_RUN/sixteenth_track.xsm"
REFERENCE_BASE_FLUX="$SIXTEENTH_RUN/sixteenth_625e10.xsm"
REFERENCE_SIXTEENTH_DECK="$SIXTEENTH_RUN/inputs/checkpoint_leakage_sixteenth.x2m"
REFERENCE_EIGHTH_DECK="$SIXTEENTH_RUN/inputs/reference_checkpoint_leakage_eighth.x2m"
REFERENCE_QUARTER_DECK="$SIXTEENTH_RUN/inputs/reference_checkpoint_leakage_quarter.x2m"
REFERENCE_OPERATOR_DECK="$SIXTEENTH_RUN/inputs/reference_checkpoint_solver.x2m"
REFERENCE_SOURCE="$SIXTEENTH_RUN/inputs/SPOLEQA.f90"

for path in "$CHECKPOINT" "$REFERENCE_PROBE" \
  "$REFERENCE_COMPARE_A" "$REFERENCE_COMPARE_B" \
  "$REFERENCE_CLASSIFICATION" "$REFERENCE_TRACK" \
  "$REFERENCE_BASE_FLUX" "$REFERENCE_SIXTEENTH_DECK" \
  "$REFERENCE_EIGHTH_DECK" "$REFERENCE_QUARTER_DECK" \
  "$REFERENCE_OPERATOR_DECK" "$REFERENCE_SOURCE" \
  "$SIXTEENTH_RUN/input_manifest.sha256" \
  "$SIXTEENTH_RUN/artifact_manifest.sha256" \
  "$SIXTEENTH_RUN/symlink_manifest.txt" \
  "$SIXTEENTH_RUN/inputs/check_symlink_manifest.py" \
  "$SIXTEENTH_RUN/inputs/check_checkpoint_leakage_sixteenth.py" \
  "$SIXTEENTH_RUN/inputs/check_checkpoint_leakage_eighth.py" \
  "$SIXTEENTH_RUN/inputs/check_checkpoint_leakage_quarter.py" \
  "$SIXTEENTH_RUN/inputs/check_checkpoint_leakage_audit.py" \
  "$SIXTEENTH_RUN/inputs/check_checkpoint_solver.py" \
  "$REFERENCE_DRAGON"; do
  test -f "$path"
done
test -L "$CHECKPOINT"
case "$(readlink "$CHECKPOINT")" in
  /*) ;;
  *)
    echo "published sixteenth checkpoint symlink is not absolute" >&2
    exit 2
    ;;
esac
test -x "$DRAGON"
test -x "$REFERENCE_DRAGON"
cmp "$DRAGON" "$REFERENCE_DRAGON"
if ! nm "$DRAGON" | rg -qi '[[:space:]]_?spoleqa_$'; then
  echo "frozen sixteenth Dragon does not contain SPOLEQA" >&2
  exit 2
fi

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-5 saturation audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "LEVEL5 SATURATION LEAKAGE AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs"
for input in \
  checkpoint_leakage_saturation.x2m \
  check_checkpoint_leakage_saturation.py \
  run_checkpoint_leakage_saturation.sh; do
  cp "$ROOT/validation/level5/$input" "$RUN/inputs/"
done
for input in \
  check_checkpoint_leakage_sixteenth.py \
  check_checkpoint_leakage_eighth.py \
  check_checkpoint_leakage_quarter.py \
  check_checkpoint_leakage_audit.py \
  check_symlink_manifest.py; do
  cp "$SIXTEENTH_RUN/inputs/$input" "$RUN/inputs/"
done
cp "$ROOT/validation/level5/check_checkpoint_solver.py" "$RUN/inputs/"
cp "$ROOT/validation/check_method_contract.py" "$RUN/inputs/"
cp "$REFERENCE_SIXTEENTH_DECK" "$RUN/inputs/reference_checkpoint_leakage_sixteenth.x2m"
cp "$REFERENCE_EIGHTH_DECK" "$RUN/inputs/reference_checkpoint_leakage_eighth.x2m"
cp "$REFERENCE_QUARTER_DECK" "$RUN/inputs/reference_checkpoint_leakage_quarter.x2m"
cp "$REFERENCE_OPERATOR_DECK" "$RUN/inputs/reference_checkpoint_solver.x2m"
cp "$REFERENCE_SOURCE" "$RUN/inputs/SPOLEQA.f90"
cp "$DRAGON" "$RUN/inputs/Dragon"
test -x "$RUN/inputs/Dragon"
cmp "$DRAGON" "$RUN/inputs/Dragon"
FROZEN_DRAGON="$RUN/inputs/Dragon"
sed 's/INTEGER compare_mode := 0 ;/INTEGER compare_mode := 1 ;/' \
  "$RUN/inputs/checkpoint_leakage_saturation.x2m" \
  > "$RUN/inputs/checkpoint_leakage_saturation_compare.x2m"

(
  cd "$SIXTEENTH_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  PYTHONDONTWRITEBYTECODE=1 python3 inputs/check_symlink_manifest.py \
    . symlink_manifest.txt
) > "$RUN/reference_sixteenth_manifest_check.log"
python3 "$ROOT/validation/check_method_contract.py" > "$RUN/method_contract.log"
cat "$RUN/reference_sixteenth_manifest_check.log"
cat "$RUN/method_contract.log"

(
  cd "$RUN"
  sha256sum \
    "$CHECKPOINT" \
    "$REFERENCE_PROBE" \
    "$REFERENCE_COMPARE_A" \
    "$REFERENCE_COMPARE_B" \
    "$REFERENCE_CLASSIFICATION" \
    "$REFERENCE_TRACK" \
    "$REFERENCE_BASE_FLUX" \
    "$REFERENCE_SIXTEENTH_DECK" \
    "$REFERENCE_EIGHTH_DECK" \
    "$REFERENCE_QUARTER_DECK" \
    "$REFERENCE_OPERATOR_DECK" \
    "$REFERENCE_SOURCE" \
    "$SIXTEENTH_RUN/input_manifest.sha256" \
    "$SIXTEENTH_RUN/artifact_manifest.sha256" \
    "$SIXTEENTH_RUN/symlink_manifest.txt" \
    "$ROOT/validation/check_method_contract.py" \
    inputs/checkpoint_leakage_saturation.x2m \
    inputs/checkpoint_leakage_saturation_compare.x2m \
    inputs/check_checkpoint_leakage_saturation.py \
    inputs/run_checkpoint_leakage_saturation.sh \
    inputs/check_checkpoint_leakage_sixteenth.py \
    inputs/check_checkpoint_leakage_eighth.py \
    inputs/check_checkpoint_leakage_quarter.py \
    inputs/check_checkpoint_leakage_audit.py \
    inputs/check_checkpoint_solver.py \
    inputs/check_method_contract.py \
    inputs/check_symlink_manifest.py \
    inputs/reference_checkpoint_leakage_sixteenth.x2m \
    inputs/reference_checkpoint_leakage_eighth.x2m \
    inputs/reference_checkpoint_leakage_quarter.x2m \
    inputs/reference_checkpoint_solver.x2m \
    inputs/SPOLEQA.f90 \
    inputs/Dragon \
    > input_manifest.sha256
)
test "$(wc -l < "$RUN/input_manifest.sha256")" -eq 33
test "$(sed 's/^[^ ]*  //' "$RUN/input_manifest.sha256" | sort | uniq -d | wc -l)" -eq 0
{
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "DRAGON_ORIGIN=$DRAGON"
  echo "EXECUTED_DRAGON=inputs/Dragon"
  echo "REFERENCE_SIXTEENTH_RUN=$SIXTEENTH_RUN"
  echo "CHECKPOINT=$CHECKPOINT"
  echo "REFERENCE_PROBE=$REFERENCE_PROBE"
  echo "REFERENCE_COMPARE_A=$REFERENCE_COMPARE_A"
  echo "REFERENCE_COMPARE_B=$REFERENCE_COMPARE_B"
  echo "REFERENCE_BASE_FLUX=$REFERENCE_BASE_FLUX"
  echo "REFERENCE_TRACK=$REFERENCE_TRACK"
  echo "IDENTICAL_POLICY=PRECISION-SATURATED only with exact-zero SP32/DP64/TEL64 spans"
  echo "DIFFERENT_POLICY=TOLERANCE-SPAN-DECREASES/DOES-NOT-DECREASE only"
  echo "E_ZERO_POLICY=finite-precision monitored-iteration stagnation only"
  echo "NOT_INTERPRETATION=not convergence, contraction, physical zero, or acceptance"
  echo "PUBLISHED_XSM_POLICY=absolute checkpoint symlink to the sixteenth artifact plus local outputs"
} > "$RUN/run_environment.txt"

ln -s "$CHECKPOINT" "$RUN/level5_pre_return.xsm"
test "$(readlink "$RUN/level5_pre_return.xsm")" = "$CHECKPOINT"
(
  cd "$RUN"
  "$FROZEN_DRAGON" < inputs/checkpoint_leakage_saturation.x2m \
    > saturation_probe.log 2> saturation_probe.err
)
test ! -s "$RUN/saturation_probe.err"
test -f "$RUN/saturation_base.xsm"
test -f "$RUN/saturation_fine.xsm"
test -f "$RUN/saturation_track.xsm"

run_checker() {
  python3 "$RUN/inputs/check_checkpoint_leakage_saturation.py" \
    --source "$RUN/inputs/SPOLEQA.f90" \
    --deck "$RUN/inputs/checkpoint_leakage_saturation.x2m" \
    --reference-sixteenth-deck "$RUN/inputs/reference_checkpoint_leakage_sixteenth.x2m" \
    --reference-eighth-deck "$RUN/inputs/reference_checkpoint_leakage_eighth.x2m" \
    --reference-quarter-deck "$RUN/inputs/reference_checkpoint_leakage_quarter.x2m" \
    --reference-operator-deck "$RUN/inputs/reference_checkpoint_solver.x2m" \
    --reference-probe "$REFERENCE_PROBE" \
    --reference-compare-a "$REFERENCE_COMPARE_A" \
    --reference-compare-b "$REFERENCE_COMPARE_B" \
    --reference-classification "$REFERENCE_CLASSIFICATION" \
    --reference-track "$REFERENCE_TRACK" \
    --reference-base-flux "$REFERENCE_BASE_FLUX" \
    --new-track "$RUN/saturation_track.xsm" \
    --new-base-flux "$RUN/saturation_base.xsm" \
    --new-fine-flux "$RUN/saturation_fine.xsm" \
    "$@"
}

set +e
run_checker --probe-only "$RUN/saturation_probe.log" > "$RUN/probe_check.log"
probe_status=$?
set -e
cat "$RUN/probe_check.log"

case "$probe_status" in
  0)
    ;;
  10)
    grep -q '^LEVEL5 SATURATION LEAKAGE UNREACHABLE:' "$RUN/probe_check.log"
    test ! -e "$RUN/saturation_compare_a.log"
    test ! -e "$RUN/saturation_compare_b.log"
    echo "UNREACHABLE: 3.125e-8 strict FLU gate not reached; SPOLEQA comparison not run" \
      > "$RUN/classification.txt"
    ;;
  *)
    exit "$probe_status"
    ;;
esac

if test "$probe_status" -eq 0; then
  (
    cd "$RUN"
    "$FROZEN_DRAGON" < inputs/checkpoint_leakage_saturation_compare.x2m \
      > saturation_compare_a.log 2> saturation_compare_a.err
    "$FROZEN_DRAGON" < inputs/checkpoint_leakage_saturation_compare.x2m \
      > saturation_compare_b.log 2> saturation_compare_b.err
  )
  test ! -s "$RUN/saturation_compare_a.err"
  test ! -s "$RUN/saturation_compare_b.err"
  run_checker "$RUN/saturation_probe.log" \
    "$RUN/saturation_compare_a.log" "$RUN/saturation_compare_b.log" \
    > "$RUN/check.log"
  test "$(grep -c '^CLASSIFICATION=' "$RUN/check.log")" -eq 1
  if cmp -s "$RUN/saturation_base.xsm" "$RUN/saturation_fine.xsm"; then
    grep -qx 'CLASSIFICATION=PRECISION-SATURATED' "$RUN/check.log"
  else
    grep -Eq '^CLASSIFICATION=SP32:TOLERANCE-SPAN-(DECREASES|DOES-NOT-DECREASE);DP64:TOLERANCE-SPAN-(DECREASES|DOES-NOT-DECREASE);TEL64:TOLERANCE-SPAN-(DECREASES|DOES-NOT-DECREASE)$' \
      "$RUN/check.log"
  fi
  sed -n 's/^CLASSIFICATION=//p' "$RUN/check.log" > "$RUN/classification.txt"
  cat "$RUN/check.log"
fi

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

if test -e "$FINAL" || test -L "$FINAL"; then
  mv "$FINAL" "$PREVIOUS"
fi
if ! mv "$RUN" "$FINAL"; then
  if test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi
RUN="$FINAL"
rm -rf "$PREVIOUS"
if test "$probe_status" -eq 10; then
  echo "LEVEL5 SATURATION LEAKAGE AUDIT PUBLISHED UNREACHABLE: $FINAL"
else
  echo "LEVEL5 SATURATION LEAKAGE AUDIT PUBLISHED: $FINAL"
fi
