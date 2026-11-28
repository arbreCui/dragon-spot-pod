#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
MAIN_RUN="$ARTIFACTS/level5"
SOLVER_RUN="$ARTIFACTS/level5-checkpoint-solver"
AUDIT_RUN="$ARTIFACTS/level5-checkpoint-leakage-audit"
FINAL="$ARTIFACTS/level5-checkpoint-leakage-quarter"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-checkpoint-leakage-quarter-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-checkpoint-leakage-quarter.lock"
PREVIOUS="$ARTIFACTS/.level5-checkpoint-leakage-quarter.previous-$$"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

FORMAL_LOG="$MAIN_RUN/level5.log"
CHECKPOINT="$MAIN_RUN/level5_pre_return.xsm"
REFERENCE_SOLVER_PROBE="$SOLVER_RUN/checkpoint_solver_probe.log"
REFERENCE_SOLVER_COMPARE="$SOLVER_RUN/checkpoint_solver_compare.log"
REFERENCE_HALF_FLUX="$SOLVER_RUN/solver_5e7.xsm"
REFERENCE_TRACK="$SOLVER_RUN/solver_track.xsm"
REFERENCE_AUDIT_A="$AUDIT_RUN/leakage_audit_a.log"
REFERENCE_AUDIT_B="$AUDIT_RUN/leakage_audit_b.log"
REFERENCE_AUDIT_DECK="$AUDIT_RUN/inputs/checkpoint_leakage_audit.x2m"
REFERENCE_AUDIT_SOURCE="$AUDIT_RUN/inputs/SPOLEQA.f90"

test -x "$DRAGON"
for path in "$FORMAL_LOG" "$CHECKPOINT" \
  "$REFERENCE_SOLVER_PROBE" "$REFERENCE_SOLVER_COMPARE" \
  "$REFERENCE_HALF_FLUX" "$REFERENCE_TRACK" \
  "$REFERENCE_AUDIT_A" "$REFERENCE_AUDIT_B" \
  "$REFERENCE_AUDIT_DECK" "$REFERENCE_AUDIT_SOURCE"; do
  test -f "$path"
done
for source in "$ROOT/src/SPOLEQA.f90" "$ROOT/src/SPOT_LEAKAGE.f90" \
  "$ROOT/src/KDRDRV.F"; do
  if test "$DRAGON" -ot "$source"; then
    echo "Dragon is older than required source: $source" >&2
    echo "rebuild src/Dragon before running the quarter-tolerance audit" >&2
    exit 2
  fi
done
if ! nm "$DRAGON" | rg -qi '[[:space:]]_?spoleqa_$'; then
  echo "Dragon does not contain the SPOLEQA entry point" >&2
  exit 2
fi
cmp "$ROOT/src/SPOLEQA.f90" "$REFERENCE_AUDIT_SOURCE"

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-5 quarter-tolerance audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "LEVEL5 QUARTER LEAKAGE AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs"
for input in \
  checkpoint_leakage_quarter.x2m \
  check_checkpoint_leakage_quarter.py \
  checkpoint_solver.x2m \
  check_checkpoint_solver.py \
  check_checkpoint_leakage_audit.py \
  check_level5.py \
  run_checkpoint_leakage_quarter.sh; do
  cp "$ROOT/validation/level5/$input" "$RUN/inputs/"
done
cp "$ROOT/validation/check_method_contract.py" "$RUN/inputs/"
cp "$ROOT/validation/check_symlink_manifest.py" "$RUN/inputs/"
cp "$ROOT/src/SPOLEQA.f90" "$RUN/inputs/"
cp "$ROOT/src/SPOLEAK.f90" "$RUN/inputs/"
cp "$ROOT/src/SPOT_LEAKAGE.f90" "$RUN/inputs/"
cp "$ROOT/src/KDRDRV.F" "$RUN/inputs/"
cp "$REFERENCE_AUDIT_DECK" "$RUN/inputs/reference_checkpoint_leakage_audit.x2m"
cp "$DRAGON" "$RUN/inputs/Dragon"
test -x "$RUN/inputs/Dragon"
cmp "$DRAGON" "$RUN/inputs/Dragon"
FROZEN_DRAGON="$RUN/inputs/Dragon"
sed 's/INTEGER compare_mode := 0 ;/INTEGER compare_mode := 1 ;/' \
  "$RUN/inputs/checkpoint_leakage_quarter.x2m" \
  > "$RUN/inputs/checkpoint_leakage_quarter_compare.x2m"

python3 "$ROOT/validation/check_method_contract.py" > "$RUN/method_contract.log"
python3 "$RUN/inputs/check_level5.py" "$FORMAL_LOG" > "$RUN/formal_check.log"
python3 "$RUN/inputs/check_checkpoint_solver.py" \
  "$REFERENCE_SOLVER_PROBE" "$REFERENCE_SOLVER_COMPARE" \
  > "$RUN/reference_solver_check.log"
(
  cd "$AUDIT_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  PYTHONDONTWRITEBYTECODE=1 python3 inputs/check_symlink_manifest.py \
    . symlink_manifest.txt
) > "$RUN/reference_audit_manifest_check.log"
cat "$RUN/method_contract.log"
cat "$RUN/formal_check.log"
cat "$RUN/reference_solver_check.log"
cat "$RUN/reference_audit_manifest_check.log"

(
  cd "$RUN"
  sha256sum \
    "$FORMAL_LOG" \
    "$CHECKPOINT" \
    "$REFERENCE_SOLVER_PROBE" \
    "$REFERENCE_SOLVER_COMPARE" \
    "$REFERENCE_HALF_FLUX" \
    "$REFERENCE_TRACK" \
    "$REFERENCE_AUDIT_A" \
    "$REFERENCE_AUDIT_B" \
    "$REFERENCE_AUDIT_DECK" \
    "$REFERENCE_AUDIT_SOURCE" \
    "$ROOT/validation/check_method_contract.py" \
    inputs/checkpoint_leakage_quarter.x2m \
    inputs/checkpoint_leakage_quarter_compare.x2m \
    inputs/check_checkpoint_leakage_quarter.py \
    inputs/checkpoint_solver.x2m \
    inputs/check_checkpoint_solver.py \
    inputs/check_checkpoint_leakage_audit.py \
    inputs/check_level5.py \
    inputs/run_checkpoint_leakage_quarter.sh \
    inputs/check_method_contract.py \
    inputs/check_symlink_manifest.py \
    inputs/Dragon \
    inputs/SPOLEQA.f90 \
    inputs/SPOLEAK.f90 \
    inputs/SPOT_LEAKAGE.f90 \
    inputs/KDRDRV.F \
    inputs/reference_checkpoint_leakage_audit.x2m \
    > input_manifest.sha256
)
{
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "DRAGON_ORIGIN=$DRAGON"
  echo "EXECUTED_DRAGON=inputs/Dragon"
  echo "FORMAL_LOG=$FORMAL_LOG"
  echo "CHECKPOINT=$CHECKPOINT"
  echo "REFERENCE_SOLVER_PROBE=$REFERENCE_SOLVER_PROBE"
  echo "REFERENCE_SOLVER_COMPARE=$REFERENCE_SOLVER_COMPARE"
  echo "REFERENCE_HALF_FLUX=$REFERENCE_HALF_FLUX"
  echo "REFERENCE_TRACK=$REFERENCE_TRACK"
  echo "REFERENCE_AUDIT_A=$REFERENCE_AUDIT_A"
  echo "REFERENCE_AUDIT_B=$REFERENCE_AUDIT_B"
  echo "INTERPRETATION=contraction/noncontraction only; not a convergence proof"
  echo "PUBLISHED_XSM_POLICY=absolute checkpoint symlink plus local outputs; not self-contained"
} > "$RUN/run_environment.txt"

ln -s "$CHECKPOINT" "$RUN/level5_pre_return.xsm"
(
  cd "$RUN"
  "$FROZEN_DRAGON" < inputs/checkpoint_leakage_quarter.x2m \
    > quarter_probe.log 2> quarter_probe.err
)
test ! -s "$RUN/quarter_probe.err"
test -f "$RUN/quarter_5e7.xsm"
test -f "$RUN/quarter_25e8.xsm"
test -f "$RUN/quarter_track.xsm"

run_checker() {
  python3 "$RUN/inputs/check_checkpoint_leakage_quarter.py" \
    --formal "$FORMAL_LOG" \
    --source "$RUN/inputs/SPOLEQA.f90" \
    --deck "$RUN/inputs/checkpoint_leakage_quarter.x2m" \
    --reference-deck "$RUN/inputs/checkpoint_solver.x2m" \
    --reference-audit-deck "$RUN/inputs/reference_checkpoint_leakage_audit.x2m" \
    --reference-solver-probe "$REFERENCE_SOLVER_PROBE" \
    --reference-solver-compare "$REFERENCE_SOLVER_COMPARE" \
    --reference-audit-a "$REFERENCE_AUDIT_A" \
    --reference-audit-b "$REFERENCE_AUDIT_B" \
    --reference-track "$REFERENCE_TRACK" \
    --reference-half-flux "$REFERENCE_HALF_FLUX" \
    --new-track "$RUN/quarter_track.xsm" \
    --new-half-flux "$RUN/quarter_5e7.xsm" \
    "$@"
}

set +e
run_checker --probe-only "$RUN/quarter_probe.log" > "$RUN/probe_check.log"
probe_status=$?
set -e
cat "$RUN/probe_check.log"

case "$probe_status" in
  0)
    echo "REACHABLE" > "$RUN/classification.txt"
    ;;
  10)
    grep -q '^LEVEL5 QUARTER LEAKAGE UNREACHABLE:' "$RUN/probe_check.log"
    test ! -e "$RUN/quarter_compare_a.log"
    test ! -e "$RUN/quarter_compare_b.log"
    echo "UNREACHABLE: 2.5e-7 strict FLU gate not reached; SPOLEQA comparison not run" \
      > "$RUN/classification.txt"
    ;;
  *)
    exit "$probe_status"
    ;;
esac

if test "$probe_status" -eq 0; then
  (
    cd "$RUN"
    "$FROZEN_DRAGON" < inputs/checkpoint_leakage_quarter_compare.x2m \
      > quarter_compare_a.log 2> quarter_compare_a.err
    "$FROZEN_DRAGON" < inputs/checkpoint_leakage_quarter_compare.x2m \
      > quarter_compare_b.log 2> quarter_compare_b.err
  )
  test ! -s "$RUN/quarter_compare_a.err"
  test ! -s "$RUN/quarter_compare_b.err"
  run_checker "$RUN/quarter_probe.log" \
    "$RUN/quarter_compare_a.log" "$RUN/quarter_compare_b.log" \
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
  echo "LEVEL5 QUARTER LEAKAGE AUDIT PUBLISHED UNREACHABLE: $FINAL"
else
  echo "LEVEL5 QUARTER LEAKAGE AUDIT PUBLISHED: $FINAL"
fi
