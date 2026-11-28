#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
python3 "$ROOT/validation/check_method_contract.py"
MAIN_RUN="$ROOT/validation/artifacts/level5"
SOURCE="$MAIN_RUN/level5_pre_return.xsm"
RUN="$ROOT/validation/artifacts/level5-checkpoint-mesh"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

test -x "$DRAGON"
test -f "$MAIN_RUN/level5.log"
test -f "$SOURCE"
python3 "$ROOT/validation/level5/check_level5.py" "$MAIN_RUN/level5.log"

rm -rf "$RUN"
mkdir -p "$RUN"
ln -s "$SOURCE" "$RUN/level5_pre_return.xsm"
ln -s "$ROOT/data/SpotLibrary.c2m" "$RUN/SpotLibrary.c2m"

cd "$RUN"
"$DRAGON" < "$ROOT/validation/level5/checkpoint_mesh.x2m" \
  > "$RUN/checkpoint_mesh.log" 2> "$RUN/checkpoint_mesh.err"
python3 "$ROOT/validation/level5/check_checkpoint_mesh.py" \
  "$RUN/checkpoint_mesh.log"
