#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
python3 "$ROOT/validation/check_method_contract.py"
RUN="$ROOT/validation/artifacts/level5_source"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
DLIB370=${DLIB370:-${DRAGON_ROOT}/Dragon/irena_colorset_assembly_pin/pincell/DLIB_370}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

test -x "$DRAGON"
test -f "$DLIB370"

rm -rf "$RUN"
mkdir -p "$RUN"

ln -s "$DLIB370" "$RUN/DLIB8R1_370"
ln -s "$ROOT/data/SpotSnapBld.c2m" "$RUN/SpotSnapBld.c2m"
ln -s "$ROOT/data/SpotLibrary.c2m" "$RUN/SpotLibrary.c2m"
ln -s "$ROOT/data/rnr_0burn_spot_proc/rnr_cc.c2m" "$RUN/rnr_cc.c2m"
ln -s "$ROOT/data/rnr_0burn_spot_proc/rnr_interpol.c2m" "$RUN/rnr_interpol.c2m"
ln -s "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" "$RUN/irena_pincell.dat"

cd "$RUN"
"$DRAGON" < "$ROOT/validation/level5/source_consistency.x2m" \
  > "$RUN/source.log" 2> "$RUN/source.err"

python3 "$ROOT/validation/level5/check_source_consistency.py" \
  "$RUN/source.log"
