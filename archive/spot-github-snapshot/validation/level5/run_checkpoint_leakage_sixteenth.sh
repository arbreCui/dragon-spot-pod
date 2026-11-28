#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
EIGHTH_RUN="$ARTIFACTS/level5-checkpoint-leakage-eighth"
FINAL="$ARTIFACTS/level5-checkpoint-leakage-sixteenth"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-checkpoint-leakage-sixteenth-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-checkpoint-leakage-sixteenth.lock"
PREVIOUS="$ARTIFACTS/.level5-checkpoint-leakage-sixteenth.previous-$$"
REFERENCE_DRAGON="$EIGHTH_RUN/inputs/Dragon"
DRAGON=${DRAGON:-"$REFERENCE_DRAGON"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

CHECKPOINT="$EIGHTH_RUN/level5_pre_return.xsm"
REFERENCE_PROBE="$EIGHTH_RUN/eighth_probe.log"
REFERENCE_COMPARE_A="$EIGHTH_RUN/eighth_compare_a.log"
REFERENCE_COMPARE_B="$EIGHTH_RUN/eighth_compare_b.log"
REFERENCE_CLASSIFICATION="$EIGHTH_RUN/classification.txt"
REFERENCE_TRACK="$EIGHTH_RUN/eighth_track.xsm"
REFERENCE_EIGHTH_FLUX="$EIGHTH_RUN/eighth_125e9.xsm"
REFERENCE_EIGHTH_DECK="$EIGHTH_RUN/inputs/checkpoint_leakage_eighth.x2m"
REFERENCE_QUARTER_DECK="$EIGHTH_RUN/inputs/reference_checkpoint_leakage_quarter.x2m"
REFERENCE_OPERATOR_DECK="$EIGHTH_RUN/inputs/reference_checkpoint_solver.x2m"
REFERENCE_SOURCE="$EIGHTH_RUN/inputs/SPOLEQA.f90"

for path in "$CHECKPOINT" "$REFERENCE_PROBE" \
  "$REFERENCE_COMPARE_A" "$REFERENCE_COMPARE_B" \
  "$REFERENCE_CLASSIFICATION" "$REFERENCE_TRACK" \
  "$REFERENCE_EIGHTH_FLUX" "$REFERENCE_EIGHTH_DECK" \
  "$REFERENCE_QUARTER_DECK" "$REFERENCE_OPERATOR_DECK" \
  "$REFERENCE_SOURCE" "$EIGHTH_RUN/input_manifest.sha256" \
  "$EIGHTH_RUN/artifact_manifest.sha256" \
  "$EIGHTH_RUN/symlink_manifest.txt" \
  "$EIGHTH_RUN/inputs/check_symlink_manifest.py" \
  "$REFERENCE_DRAGON"; do
  test -f "$path"
done
test -x "$DRAGON"
test -x "$REFERENCE_DRAGON"
cmp "$DRAGON" "$REFERENCE_DRAGON"
if ! nm "$DRAGON" | rg -qi '[[:space:]]_?spoleqa_$'; then
  echo "frozen eighth Dragon does not contain SPOLEQA" >&2
  exit 2
fi

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-5 sixteenth-tolerance audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "LEVEL5 SIXTEENTH LEAKAGE AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs"
for input in \
  checkpoint_leakage_sixteenth.x2m \
  check_checkpoint_leakage_sixteenth.py \
  run_checkpoint_leakage_sixteenth.sh \
  check_checkpoint_leakage_eighth.py \
  check_checkpoint_leakage_quarter.py \
  check_checkpoint_leakage_audit.py \
  check_checkpoint_solver.py; do
  cp "$ROOT/validation/level5/$input" "$RUN/inputs/"
done
cp "$ROOT/validation/check_method_contract.py" "$RUN/inputs/"
cp "$ROOT/validation/check_symlink_manifest.py" "$RUN/inputs/"
cp "$REFERENCE_EIGHTH_DECK" "$RUN/inputs/reference_checkpoint_leakage_eighth.x2m"
cp "$REFERENCE_QUARTER_DECK" "$RUN/inputs/reference_checkpoint_leakage_quarter.x2m"
cp "$REFERENCE_OPERATOR_DECK" "$RUN/inputs/reference_checkpoint_solver.x2m"
cp "$REFERENCE_SOURCE" "$RUN/inputs/SPOLEQA.f90"
cp "$DRAGON" "$RUN/inputs/Dragon"
test -x "$RUN/inputs/Dragon"
cmp "$DRAGON" "$RUN/inputs/Dragon"
FROZEN_DRAGON="$RUN/inputs/Dragon"
sed 's/INTEGER compare_mode := 0 ;/INTEGER compare_mode := 1 ;/' \
  "$RUN/inputs/checkpoint_leakage_sixteenth.x2m" \
  > "$RUN/inputs/checkpoint_leakage_sixteenth_compare.x2m"

(
  cd "$EIGHTH_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  PYTHONDONTWRITEBYTECODE=1 python3 inputs/check_symlink_manifest.py \
    . symlink_manifest.txt
) > "$RUN/reference_eighth_manifest_check.log"
python3 "$ROOT/validation/check_method_contract.py" > "$RUN/method_contract.log"
cat "$RUN/reference_eighth_manifest_check.log"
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
    "$REFERENCE_EIGHTH_FLUX" \
    "$REFERENCE_EIGHTH_DECK" \
    "$REFERENCE_QUARTER_DECK" \
    "$REFERENCE_OPERATOR_DECK" \
    "$REFERENCE_SOURCE" \
    "$EIGHTH_RUN/input_manifest.sha256" \
    "$EIGHTH_RUN/artifact_manifest.sha256" \
    "$EIGHTH_RUN/symlink_manifest.txt" \
    "$ROOT/validation/check_method_contract.py" \
    inputs/checkpoint_leakage_sixteenth.x2m \
    inputs/checkpoint_leakage_sixteenth_compare.x2m \
    inputs/check_checkpoint_leakage_sixteenth.py \
    inputs/run_checkpoint_leakage_sixteenth.sh \
    inputs/check_checkpoint_leakage_eighth.py \
    inputs/check_checkpoint_leakage_quarter.py \
    inputs/check_checkpoint_leakage_audit.py \
    inputs/check_checkpoint_solver.py \
    inputs/check_method_contract.py \
    inputs/check_symlink_manifest.py \
    inputs/reference_checkpoint_leakage_eighth.x2m \
    inputs/reference_checkpoint_leakage_quarter.x2m \
    inputs/reference_checkpoint_solver.x2m \
    inputs/SPOLEQA.f90 \
    inputs/Dragon \
    > input_manifest.sha256
)
{
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "DRAGON_ORIGIN=$DRAGON"
  echo "EXECUTED_DRAGON=inputs/Dragon"
  echo "REFERENCE_EIGHTH_RUN=$EIGHTH_RUN"
  echo "CHECKPOINT=$CHECKPOINT"
  echo "REFERENCE_PROBE=$REFERENCE_PROBE"
  echo "REFERENCE_COMPARE_A=$REFERENCE_COMPARE_A"
  echo "REFERENCE_COMPARE_B=$REFERENCE_COMPARE_B"
  echo "REFERENCE_EIGHTH_FLUX=$REFERENCE_EIGHTH_FLUX"
  echo "REFERENCE_TRACK=$REFERENCE_TRACK"
  echo "INTERPRETATION=TOLERANCE-SPAN-DECREASES/DOES-NOT-DECREASE only"
  echo "NOT_INTERPRETATION=not Picard contraction, not convergence proof, not acceptance gate"
  echo "PUBLISHED_XSM_POLICY=absolute checkpoint symlink plus local outputs; not self-contained"
} > "$RUN/run_environment.txt"

ln -s "$CHECKPOINT" "$RUN/level5_pre_return.xsm"
(
  cd "$RUN"
  "$FROZEN_DRAGON" < inputs/checkpoint_leakage_sixteenth.x2m \
    > sixteenth_probe.log 2> sixteenth_probe.err
)
test ! -s "$RUN/sixteenth_probe.err"
test -f "$RUN/sixteenth_125e9.xsm"
test -f "$RUN/sixteenth_625e10.xsm"
test -f "$RUN/sixteenth_track.xsm"

run_checker() {
  python3 "$RUN/inputs/check_checkpoint_leakage_sixteenth.py" \
    --source "$RUN/inputs/SPOLEQA.f90" \
    --deck "$RUN/inputs/checkpoint_leakage_sixteenth.x2m" \
    --reference-eighth-deck "$RUN/inputs/reference_checkpoint_leakage_eighth.x2m" \
    --reference-quarter-deck "$RUN/inputs/reference_checkpoint_leakage_quarter.x2m" \
    --reference-operator-deck "$RUN/inputs/reference_checkpoint_solver.x2m" \
    --reference-probe "$REFERENCE_PROBE" \
    --reference-compare-a "$REFERENCE_COMPARE_A" \
    --reference-compare-b "$REFERENCE_COMPARE_B" \
    --reference-classification "$REFERENCE_CLASSIFICATION" \
    --reference-track "$REFERENCE_TRACK" \
    --reference-eighth-flux "$REFERENCE_EIGHTH_FLUX" \
    --new-track "$RUN/sixteenth_track.xsm" \
    --new-eighth-flux "$RUN/sixteenth_125e9.xsm" \
    "$@"
}

set +e
run_checker --probe-only "$RUN/sixteenth_probe.log" > "$RUN/probe_check.log"
probe_status=$?
set -e
cat "$RUN/probe_check.log"

case "$probe_status" in
  0)
    echo "REACHABLE" > "$RUN/classification.txt"
    ;;
  10)
    grep -q '^LEVEL5 SIXTEENTH LEAKAGE UNREACHABLE:' "$RUN/probe_check.log"
    test ! -e "$RUN/sixteenth_compare_a.log"
    test ! -e "$RUN/sixteenth_compare_b.log"
    echo "UNREACHABLE: 6.25e-8 strict FLU gate not reached; SPOLEQA comparison not run" \
      > "$RUN/classification.txt"
    ;;
  *)
    exit "$probe_status"
    ;;
esac

if test "$probe_status" -eq 0; then
  (
    cd "$RUN"
    "$FROZEN_DRAGON" < inputs/checkpoint_leakage_sixteenth_compare.x2m \
      > sixteenth_compare_a.log 2> sixteenth_compare_a.err
    "$FROZEN_DRAGON" < inputs/checkpoint_leakage_sixteenth_compare.x2m \
      > sixteenth_compare_b.log 2> sixteenth_compare_b.err
  )
  test ! -s "$RUN/sixteenth_compare_a.err"
  test ! -s "$RUN/sixteenth_compare_b.err"
  run_checker "$RUN/sixteenth_probe.log" \
    "$RUN/sixteenth_compare_a.log" "$RUN/sixteenth_compare_b.log" \
    > "$RUN/check.log"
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
  echo "LEVEL5 SIXTEENTH LEAKAGE AUDIT PUBLISHED UNREACHABLE: $FINAL"
else
  echo "LEVEL5 SIXTEENTH LEAKAGE AUDIT PUBLISHED: $FINAL"
fi
