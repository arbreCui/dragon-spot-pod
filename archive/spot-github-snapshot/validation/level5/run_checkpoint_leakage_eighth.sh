#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
QUARTER_RUN="$ARTIFACTS/level5-checkpoint-leakage-quarter"
FINAL="$ARTIFACTS/level5-checkpoint-leakage-eighth"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-checkpoint-leakage-eighth-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-checkpoint-leakage-eighth.lock"
PREVIOUS="$ARTIFACTS/.level5-checkpoint-leakage-eighth.previous-$$"
REFERENCE_DRAGON="$QUARTER_RUN/inputs/Dragon"
DRAGON=${DRAGON:-"$REFERENCE_DRAGON"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

CHECKPOINT="$QUARTER_RUN/level5_pre_return.xsm"
REFERENCE_PROBE="$QUARTER_RUN/quarter_probe.log"
REFERENCE_COMPARE_A="$QUARTER_RUN/quarter_compare_a.log"
REFERENCE_COMPARE_B="$QUARTER_RUN/quarter_compare_b.log"
REFERENCE_CLASSIFICATION="$QUARTER_RUN/classification.txt"
REFERENCE_TRACK="$QUARTER_RUN/quarter_track.xsm"
REFERENCE_QUARTER_FLUX="$QUARTER_RUN/quarter_25e8.xsm"
REFERENCE_QUARTER_DECK="$QUARTER_RUN/inputs/checkpoint_leakage_quarter.x2m"
REFERENCE_OPERATOR_DECK="$QUARTER_RUN/inputs/checkpoint_solver.x2m"
REFERENCE_SOURCE="$QUARTER_RUN/inputs/SPOLEQA.f90"

for path in "$CHECKPOINT" "$REFERENCE_PROBE" \
  "$REFERENCE_COMPARE_A" "$REFERENCE_COMPARE_B" \
  "$REFERENCE_CLASSIFICATION" "$REFERENCE_TRACK" \
  "$REFERENCE_QUARTER_FLUX" "$REFERENCE_QUARTER_DECK" \
  "$REFERENCE_OPERATOR_DECK" "$REFERENCE_SOURCE" \
  "$QUARTER_RUN/input_manifest.sha256" \
  "$QUARTER_RUN/artifact_manifest.sha256" \
  "$QUARTER_RUN/symlink_manifest.txt" \
  "$QUARTER_RUN/inputs/check_symlink_manifest.py" \
  "$REFERENCE_DRAGON"; do
  test -f "$path"
done
test -x "$DRAGON"
test -x "$REFERENCE_DRAGON"
cmp "$DRAGON" "$REFERENCE_DRAGON"
if ! nm "$DRAGON" | rg -qi '[[:space:]]_?spoleqa_$'; then
  echo "frozen quarter Dragon does not contain SPOLEQA" >&2
  exit 2
fi

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-5 eighth-tolerance audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "LEVEL5 EIGHTH LEAKAGE AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs"
for input in \
  checkpoint_leakage_eighth.x2m \
  check_checkpoint_leakage_eighth.py \
  run_checkpoint_leakage_eighth.sh \
  check_checkpoint_leakage_quarter.py \
  check_checkpoint_leakage_audit.py \
  check_checkpoint_solver.py; do
  cp "$ROOT/validation/level5/$input" "$RUN/inputs/"
done
cp "$ROOT/validation/check_method_contract.py" "$RUN/inputs/"
cp "$ROOT/validation/check_symlink_manifest.py" "$RUN/inputs/"
cp "$REFERENCE_QUARTER_DECK" "$RUN/inputs/reference_checkpoint_leakage_quarter.x2m"
cp "$REFERENCE_OPERATOR_DECK" "$RUN/inputs/reference_checkpoint_solver.x2m"
cp "$REFERENCE_SOURCE" "$RUN/inputs/SPOLEQA.f90"
cp "$DRAGON" "$RUN/inputs/Dragon"
test -x "$RUN/inputs/Dragon"
cmp "$DRAGON" "$RUN/inputs/Dragon"
FROZEN_DRAGON="$RUN/inputs/Dragon"
sed 's/INTEGER compare_mode := 0 ;/INTEGER compare_mode := 1 ;/' \
  "$RUN/inputs/checkpoint_leakage_eighth.x2m" \
  > "$RUN/inputs/checkpoint_leakage_eighth_compare.x2m"

(
  cd "$QUARTER_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  PYTHONDONTWRITEBYTECODE=1 python3 inputs/check_symlink_manifest.py \
    . symlink_manifest.txt
) > "$RUN/reference_quarter_manifest_check.log"
python3 "$ROOT/validation/check_method_contract.py" > "$RUN/method_contract.log"
cat "$RUN/reference_quarter_manifest_check.log"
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
    "$REFERENCE_QUARTER_FLUX" \
    "$REFERENCE_QUARTER_DECK" \
    "$REFERENCE_OPERATOR_DECK" \
    "$REFERENCE_SOURCE" \
    "$QUARTER_RUN/input_manifest.sha256" \
    "$QUARTER_RUN/artifact_manifest.sha256" \
    "$QUARTER_RUN/symlink_manifest.txt" \
    "$ROOT/validation/check_method_contract.py" \
    inputs/checkpoint_leakage_eighth.x2m \
    inputs/checkpoint_leakage_eighth_compare.x2m \
    inputs/check_checkpoint_leakage_eighth.py \
    inputs/run_checkpoint_leakage_eighth.sh \
    inputs/check_checkpoint_leakage_quarter.py \
    inputs/check_checkpoint_leakage_audit.py \
    inputs/check_checkpoint_solver.py \
    inputs/check_method_contract.py \
    inputs/check_symlink_manifest.py \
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
  echo "REFERENCE_QUARTER_RUN=$QUARTER_RUN"
  echo "CHECKPOINT=$CHECKPOINT"
  echo "REFERENCE_PROBE=$REFERENCE_PROBE"
  echo "REFERENCE_COMPARE_A=$REFERENCE_COMPARE_A"
  echo "REFERENCE_COMPARE_B=$REFERENCE_COMPARE_B"
  echo "REFERENCE_QUARTER_FLUX=$REFERENCE_QUARTER_FLUX"
  echo "REFERENCE_TRACK=$REFERENCE_TRACK"
  echo "INTERPRETATION=TOLERANCE-SPAN-DECREASES/DOES-NOT-DECREASE only"
  echo "NOT_INTERPRETATION=not Picard contraction, not convergence proof, not acceptance gate"
  echo "PUBLISHED_XSM_POLICY=absolute checkpoint symlink plus local outputs; not self-contained"
} > "$RUN/run_environment.txt"

ln -s "$CHECKPOINT" "$RUN/level5_pre_return.xsm"
(
  cd "$RUN"
  "$FROZEN_DRAGON" < inputs/checkpoint_leakage_eighth.x2m \
    > eighth_probe.log 2> eighth_probe.err
)
test ! -s "$RUN/eighth_probe.err"
test -f "$RUN/eighth_25e8.xsm"
test -f "$RUN/eighth_125e9.xsm"
test -f "$RUN/eighth_track.xsm"

run_checker() {
  python3 "$RUN/inputs/check_checkpoint_leakage_eighth.py" \
    --source "$RUN/inputs/SPOLEQA.f90" \
    --deck "$RUN/inputs/checkpoint_leakage_eighth.x2m" \
    --reference-quarter-deck "$RUN/inputs/reference_checkpoint_leakage_quarter.x2m" \
    --reference-operator-deck "$RUN/inputs/reference_checkpoint_solver.x2m" \
    --reference-probe "$REFERENCE_PROBE" \
    --reference-compare-a "$REFERENCE_COMPARE_A" \
    --reference-compare-b "$REFERENCE_COMPARE_B" \
    --reference-classification "$REFERENCE_CLASSIFICATION" \
    --reference-track "$REFERENCE_TRACK" \
    --reference-quarter-flux "$REFERENCE_QUARTER_FLUX" \
    --new-track "$RUN/eighth_track.xsm" \
    --new-quarter-flux "$RUN/eighth_25e8.xsm" \
    "$@"
}

set +e
run_checker --probe-only "$RUN/eighth_probe.log" > "$RUN/probe_check.log"
probe_status=$?
set -e
cat "$RUN/probe_check.log"

case "$probe_status" in
  0)
    echo "REACHABLE" > "$RUN/classification.txt"
    ;;
  10)
    grep -q '^LEVEL5 EIGHTH LEAKAGE UNREACHABLE:' "$RUN/probe_check.log"
    test ! -e "$RUN/eighth_compare_a.log"
    test ! -e "$RUN/eighth_compare_b.log"
    echo "UNREACHABLE: 1.25e-7 strict FLU gate not reached; SPOLEQA comparison not run" \
      > "$RUN/classification.txt"
    ;;
  *)
    exit "$probe_status"
    ;;
esac

if test "$probe_status" -eq 0; then
  (
    cd "$RUN"
    "$FROZEN_DRAGON" < inputs/checkpoint_leakage_eighth_compare.x2m \
      > eighth_compare_a.log 2> eighth_compare_a.err
    "$FROZEN_DRAGON" < inputs/checkpoint_leakage_eighth_compare.x2m \
      > eighth_compare_b.log 2> eighth_compare_b.err
  )
  test ! -s "$RUN/eighth_compare_a.err"
  test ! -s "$RUN/eighth_compare_b.err"
  run_checker "$RUN/eighth_probe.log" \
    "$RUN/eighth_compare_a.log" "$RUN/eighth_compare_b.log" \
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
  echo "LEVEL5 EIGHTH LEAKAGE AUDIT PUBLISHED UNREACHABLE: $FINAL"
else
  echo "LEVEL5 EIGHTH LEAKAGE AUDIT PUBLISHED: $FINAL"
fi
