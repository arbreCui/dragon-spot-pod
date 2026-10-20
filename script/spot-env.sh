#!/bin/sh
# Run a command with the locally restored scientific tools. No solver is
# started by activation, and historical runtimes/artifacts are not changed.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
TOOLS=${SPOT_TOOLS_ROOT:-"$(dirname -- "$ROOT")/_tools"}
PYTHON_BIN="$TOOLS/envs/openmc-dev/bin"
FORTRAN_BIN="$TOOLS/envs/fortran-build/bin"
for executable in "$PYTHON_BIN/python3" "$FORTRAN_BIN/gfortran"; do
  if [ ! -x "$executable" ]; then
    printf 'SPOT environment missing executable: %s\nSet SPOT_TOOLS_ROOT to the restored _tools directory.\n' "$executable" >&2
    exit 1
  fi
done

export PATH="$TOOLS/spot/bin:$PYTHON_BIN:$FORTRAN_BIN:$TOOLS/bin:$PATH"
export FC="$FORTRAN_BIN/gfortran"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export TMPDIR="${SPOT_TMPDIR:-/tmp}"
export XDG_CACHE_HOME="$ROOT/.spot-local/cache"
export MPLCONFIGDIR="$XDG_CACHE_HOME/matplotlib"
mkdir -p "$MPLCONFIGDIR"

cross_sections="$(dirname -- "$TOOLS")/openmc-workspace/data/endfb-viii.1-hdf5/cross_sections.xml"
if [ -z "${OPENMC_CROSS_SECTIONS:-}" ] && [ -f "$cross_sections" ]; then
  export OPENMC_CROSS_SECTIONS="$cross_sections"
fi

if [ "$#" -eq 0 ]; then
  printf '%s\n' 'Usage: sh script/spot-env.sh COMMAND [ARG ...]' \
    'Check: sh script/spot-env.sh python3 script/check_spot_environment.py' \
    'Tests: sh script/spot-env.sh make spot-fast'
  exit 0
fi
exec "$@"
