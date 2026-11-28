#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
python3 "$ROOT/validation/check_method_contract.py"
RUN="$ROOT/validation/artifacts/level4-formal"
LEVEL3_RUN=${LEVEL3_RUN:-"$ROOT/validation/artifacts/level3-oneshot-v3"}
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
DLIB370=${DLIB370:-${DRAGON_ROOT}/Dragon/irena_colorset_assembly_pin/pincell/DLIB_370}
OPENMC_PYTHON=${OPENMC_PYTHON:-${CONDA_ROOT}/envs/openmc-dev/bin/python}
OPENMC_EXECUTABLE=${OPENMC_EXECUTABLE:-${CONDA_ROOT}/envs/openmc-dev/bin/openmc}
OPENMC_THREADS=${OPENMC_THREADS:-8}

test -x "$DRAGON"
test -f "$DLIB370"
test -x "$OPENMC_PYTHON"
test -x "$OPENMC_EXECUTABLE"
test -f "$LEVEL3_RUN/level3.log"
env FINAL_DIR="$LEVEL3_RUN" DRAGON="$DRAGON" DLIB370="$DLIB370" \
  sh "$ROOT/validation/level3/run_level3_oneshot.sh"

rm -rf "$RUN"
mkdir -p "$RUN"

ln -s "$DLIB370" "$RUN/DLIB8R1_370"
ln -s "$ROOT/data/SpotSnapBld.c2m" "$RUN/SpotSnapBld.c2m"
ln -s "$ROOT/data/SpotLibrary.c2m" "$RUN/SpotLibrary.c2m"
ln -s "$ROOT/data/rnr_0burn_spot_proc/rnr_cc.c2m" "$RUN/rnr_cc.c2m"
ln -s "$ROOT/data/rnr_0burn_spot_proc/rnr_interpol.c2m" "$RUN/rnr_interpol.c2m"
ln -s "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" "$RUN/irena_pincell.dat"

cd "$RUN"
"$DRAGON" < "$ROOT/validation/level4/export_370.x2m" \
  > "$RUN/export.log" 2> "$RUN/export.err"
grep "LEVEL4-EXPORT-COMPLETE" "$RUN/export.log"
if grep -q "CONVERGENCE NOT REACHED" "$RUN/export.log"; then
  echo "Level-4 export contains an unconverged FLU solve" >&2
  exit 1
fi

"$OPENMC_PYTHON" "$ROOT/validation/level4/build_reference.py" \
  "$RUN/dragon370.mgx" --output "$RUN/openmc" \
  --particles 20000 --batches 200 --inactive 50

cd "$RUN/openmc"
env OMP_NUM_THREADS="$OPENMC_THREADS" "$OPENMC_EXECUTABLE" \
  > "$RUN/openmc.log" 2> "$RUN/openmc.err"

cd "$ROOT"
"$OPENMC_PYTHON" validation/level4/check_reference.py "$RUN/openmc" \
  --spod-log "$LEVEL3_RUN/level3.log"
