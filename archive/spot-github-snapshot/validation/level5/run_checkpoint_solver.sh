#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
python3 "$ROOT/validation/check_method_contract.py"
MAIN_RUN="$ROOT/validation/artifacts/level5"
SOURCE="$MAIN_RUN/level5_pre_return.xsm"
RUN="$ROOT/validation/artifacts/level5-checkpoint-solver"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

test -x "$DRAGON"
test -f "$MAIN_RUN/level5.log"
test -f "$SOURCE"
python3 "$ROOT/validation/level5/check_level5.py" "$MAIN_RUN/level5.log"
grep -Eq '^>\|LEVEL5-UNRELAXED-COMPLETE[[:space:]]+6([[:space:]]|$)' \
  "$MAIN_RUN/level5.log"

rm -rf "$RUN"
mkdir -p "$RUN"
ln -s "$SOURCE" "$RUN/level5_pre_return.xsm"

cd "$RUN"
"$DRAGON" < "$ROOT/validation/level5/checkpoint_solver.x2m" \
  > "$RUN/checkpoint_solver_probe.log" \
  2> "$RUN/checkpoint_solver_probe.err"

if python3 "$ROOT/validation/level5/check_checkpoint_solver.py" \
  --probe "$RUN/checkpoint_solver_probe.log"; then
  :
else
  status=$?
  if [ "$status" -eq 10 ]; then
    exit 0
  fi
  exit "$status"
fi

sed 's/INTEGER compare_mode := 0 ;/INTEGER compare_mode := 1 ;/' \
  "$ROOT/validation/level5/checkpoint_solver.x2m" | "$DRAGON" \
  > "$RUN/checkpoint_solver_compare.log" \
  2> "$RUN/checkpoint_solver_compare.err"
python3 "$ROOT/validation/level5/check_checkpoint_solver.py" \
  "$RUN/checkpoint_solver_probe.log" "$RUN/checkpoint_solver_compare.log"
