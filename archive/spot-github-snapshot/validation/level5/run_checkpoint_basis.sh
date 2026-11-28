#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
python3 "$ROOT/validation/check_method_contract.py"
MAIN_RUN="$ROOT/validation/artifacts/level5"
SOURCE="$MAIN_RUN/level5_pre_return.xsm"
RUN="$ROOT/validation/artifacts/level5-checkpoint-basis"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

test -x "$DRAGON"
test -f "$MAIN_RUN/level5.log"
test -f "$SOURCE"
python3 "$ROOT/validation/level5/check_level5.py" "$MAIN_RUN/level5.log"

rm -rf "$RUN"
mkdir -p "$RUN"
cp "$SOURCE" "$RUN/checkpoint_before.xsm"
ln -s "$SOURCE" "$RUN/level5_pre_return.xsm"

cd "$RUN"
"$DRAGON" < "$ROOT/validation/level5/checkpoint_basis.x2m" \
  > "$RUN/checkpoint_basis.log" 2> "$RUN/checkpoint_basis.err"
test ! -s "$RUN/checkpoint_basis.err"
cmp "$SOURCE" "$RUN/checkpoint_before.xsm"
rm "$RUN/checkpoint_before.xsm"
echo "LEVEL5 BASIS CHECKPOINT BYTE IDENTITY PASS"
test -s "$RUN/basis_rank1_flux.xsm"
test -s "$RUN/basis_phys8_flux.xsm"
python3 "$ROOT/validation/level5/check_checkpoint_basis.py" \
  "$RUN/checkpoint_basis.log" "$MAIN_RUN/level5.log"
