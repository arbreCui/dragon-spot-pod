#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
MAIN_RUN="$ARTIFACTS/level5"
SOLVER_RUN="$ARTIFACTS/level5-checkpoint-solver"
FINAL="$ARTIFACTS/level5-checkpoint-leakage-audit"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-checkpoint-leakage-audit-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-checkpoint-leakage-audit.lock"
PREVIOUS="$ARTIFACTS/.level5-checkpoint-leakage-audit.previous-$$"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

FORMAL_LOG="$MAIN_RUN/level5.log"
CHECKPOINT="$MAIN_RUN/level5_pre_return.xsm"
SOLVER_LOG="$SOLVER_RUN/checkpoint_solver_probe.log"
SOLVER_COMPARE="$SOLVER_RUN/checkpoint_solver_compare.log"
FLUX_1E6="$SOLVER_RUN/solver_1e6.xsm"
FLUX_5E7="$SOLVER_RUN/solver_5e7.xsm"
TRACK="$SOLVER_RUN/solver_track.xsm"

test -x "$DRAGON"
for source in "$ROOT/src/SPOLEQA.f90" "$ROOT/src/SPOT_LEAKAGE.f90" \
  "$ROOT/src/KDRDRV.F"
do
  if test "$DRAGON" -ot "$source"; then
    echo "Dragon is older than required source: $source" >&2
    echo "rebuild src/Dragon before running the leakage audit" >&2
    exit 2
  fi
done
if ! nm "$DRAGON" | rg -qi '[[:space:]]_?spoleqa_$'; then
  echo "Dragon does not contain the SPOLEQA entry point" >&2
  echo "rebuild src/Dragon before running the leakage audit" >&2
  exit 2
fi
test -f "$FORMAL_LOG"
test -f "$CHECKPOINT"
test -f "$SOLVER_LOG"
test -f "$SOLVER_COMPARE"
test -f "$FLUX_1E6"
test -f "$FLUX_5E7"
test -f "$TRACK"

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-5 leakage audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if [ "$status" -ne 0 ]; then
    echo "LEVEL5 LEAKAGE AUDIT FAILED; partial evidence retained at $RUN" >&2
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
cp "$ROOT/validation/level5/checkpoint_leakage_audit.x2m" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_checkpoint_leakage_audit.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_level5.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_checkpoint_solver.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/run_checkpoint_leakage_audit.sh" "$RUN/inputs/"
cp "$ROOT/validation/check_method_contract.py" "$RUN/inputs/"
cp "$ROOT/validation/check_symlink_manifest.py" "$RUN/inputs/"
cp "$ROOT/src/SPOLEQA.f90" "$RUN/inputs/"
cp "$ROOT/src/SPOLEAK.f90" "$RUN/inputs/"
cp "$ROOT/src/SPOT_LEAKAGE.f90" "$RUN/inputs/"
cp "$ROOT/src/KDRDRV.F" "$RUN/inputs/"

python3 "$ROOT/validation/check_method_contract.py" \
  > "$RUN/method_contract.log"
cat "$RUN/method_contract.log"

(
  cd "$RUN"
  sha256sum \
    inputs/Dragon \
    "$FORMAL_LOG" \
    "$CHECKPOINT" \
    "$SOLVER_LOG" \
    "$SOLVER_COMPARE" \
    "$FLUX_1E6" \
    "$FLUX_5E7" \
    "$TRACK" \
    inputs/checkpoint_leakage_audit.x2m \
    inputs/check_checkpoint_leakage_audit.py \
    inputs/check_level5.py \
    inputs/check_checkpoint_solver.py \
    inputs/run_checkpoint_leakage_audit.sh \
    inputs/check_method_contract.py \
    inputs/check_symlink_manifest.py \
    inputs/SPOLEQA.f90 \
    inputs/SPOLEAK.f90 \
    inputs/SPOT_LEAKAGE.f90 \
    inputs/KDRDRV.F \
    > input_manifest.sha256
)
{
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "DRAGON_SOURCE_PATH=$DRAGON"
  echo "DRAGON_SOURCE_SHA256=$DRAGON_SOURCE_SHA256"
  echo "DRAGON_EXECUTED=inputs/Dragon"
  echo "FORMAL_LOG=$FORMAL_LOG"
  echo "CHECKPOINT=$CHECKPOINT"
  echo "SOLVER_LOG=$SOLVER_LOG"
  echo "FLUX_1E6=$FLUX_1E6"
  echo "FLUX_5E7=$FLUX_5E7"
  echo "TRACK=$TRACK"
  echo "PUBLISHED_XSM_POLICY=absolute symlinks with source hashes; not self-contained"
} > "$RUN/run_environment.txt"

python3 "$RUN/inputs/check_level5.py" "$FORMAL_LOG" \
  > "$RUN/formal_check.log"
python3 "$RUN/inputs/check_checkpoint_solver.py" \
  "$SOLVER_LOG" "$SOLVER_COMPARE" > "$RUN/solver_check.log"
cat "$RUN/formal_check.log"
cat "$RUN/solver_check.log"

ln -s "$CHECKPOINT" "$RUN/level5_pre_return.xsm"
ln -s "$FLUX_1E6" "$RUN/solver_1e6.xsm"
ln -s "$FLUX_5E7" "$RUN/solver_5e7.xsm"
ln -s "$TRACK" "$RUN/solver_track.xsm"

(
  cd "$RUN"
  "$RUN/inputs/Dragon" < inputs/checkpoint_leakage_audit.x2m \
    > leakage_audit_a.log 2> leakage_audit_a.err
  "$RUN/inputs/Dragon" < inputs/checkpoint_leakage_audit.x2m \
    > leakage_audit_b.log 2> leakage_audit_b.err
)
test ! -s "$RUN/leakage_audit_a.err"
test ! -s "$RUN/leakage_audit_b.err"

python3 "$RUN/inputs/check_checkpoint_leakage_audit.py" \
  --formal "$FORMAL_LOG" \
  --solver "$SOLVER_LOG" \
  --source "$RUN/inputs/SPOLEQA.f90" \
  --deck "$RUN/inputs/checkpoint_leakage_audit.x2m" \
  "$RUN/leakage_audit_a.log" "$RUN/leakage_audit_b.log" \
  > "$RUN/check.log"
cat "$RUN/check.log"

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
echo "LEVEL5 LEAKAGE ARITHMETIC AUDIT PUBLISHED: $FINAL"
