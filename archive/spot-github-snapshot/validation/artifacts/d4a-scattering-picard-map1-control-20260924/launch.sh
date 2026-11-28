#!/bin/sh
set -eu
export RADIAL_TIMEOUT_SECONDS=32400
export AXIAL_TIMEOUT_SECONDS=180
export OMP_NUM_THREADS=1
export GFORTRAN_UNBUFFERED_ALL=y
export PYTHONDONTWRITEBYTECODE=1
exec /bin/sh ${SPOT_ROOT}/validation/iterative/run_d4a_rank2_picard_map.sh \
  --repaired-runtime ${SPOT_ROOT}/validation/artifacts/d4a-scattering-picard-runtime-20260924 \
  ${SPOT_ROOT}/validation/artifacts/d4a-scattering-bootstrap-run-20260924 \
  ${SPOT_ROOT}/validation/artifacts/d4a-scattering-picard-map1-20260924
