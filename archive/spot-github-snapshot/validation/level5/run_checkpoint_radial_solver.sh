#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
python3 "$ROOT/validation/check_method_contract.py"

MAIN_RUN="$ROOT/validation/artifacts/level5"
AX_RUN="$ROOT/validation/artifacts/level5-checkpoint-solver"
RUN="$ROOT/validation/artifacts/level5-checkpoint-radial-solver"
CHECKPOINT="$MAIN_RUN/level5_pre_return.xsm"
AXIAL="$AX_RUN/solver_1e6.xsm"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

test -x "$DRAGON"
test -f "$MAIN_RUN/level5.log"
test -f "$CHECKPOINT"
test -f "$AXIAL"
python3 "$ROOT/validation/level5/check_level5.py" "$MAIN_RUN/level5.log"
python3 "$ROOT/validation/level5/check_checkpoint_solver.py" \
  "$AX_RUN/checkpoint_solver_probe.log" \
  "$AX_RUN/checkpoint_solver_compare.log"

rm -rf "$RUN"
mkdir -p "$RUN"
ln -s "$CHECKPOINT" "$RUN/level5_pre_return.xsm"
ln -s "$AXIAL" "$RUN/solver_1e6.xsm"
ln -s "$ROOT/data/SpotRefFS.c2m" "$RUN/SpotRefFS.c2m"
ln -s "$ROOT/data/SpotPlaneFS.c2m" "$RUN/SpotPlaneFS.c2m"
ln -s "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" \
  "$RUN/irena_pincell.dat"

cd "$RUN"
"$DRAGON" < "$ROOT/validation/level5/checkpoint_radial_solver.x2m" \
  > "$RUN/checkpoint_radial_solver_probe.log" \
  2> "$RUN/checkpoint_radial_solver_probe.err"

if python3 "$ROOT/validation/level5/check_checkpoint_radial_solver.py" \
  --probe "$RUN/checkpoint_radial_solver_probe.log"; then
  :
else
  status=$?
  if [ "$status" -eq 10 ]; then
    exit 0
  fi
  exit "$status"
fi

sed 's/INTEGER compare_mode := 0 ;/INTEGER compare_mode := 1 ;/' \
  "$ROOT/validation/level5/checkpoint_radial_solver.x2m" | "$DRAGON" \
  > "$RUN/checkpoint_radial_solver_compare.log" \
  2> "$RUN/checkpoint_radial_solver_compare.err"
python3 "$ROOT/validation/level5/check_checkpoint_radial_solver.py" \
  "$RUN/checkpoint_radial_solver_probe.log" \
  "$RUN/checkpoint_radial_solver_compare.log"
