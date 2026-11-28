#!/bin/sh
set -eu
[ "${SPOT_MESH12_ONE_SHOT:-}" = '32400-600-120' ] || {
  echo 'use the separately approved one-shot controller; no map started' >&2
  exit 2
}
export RADIAL_TIMEOUT_SECONDS=32400
export AXIAL_TIMEOUT_SECONDS=600
export OMP_NUM_THREADS=1
export GFORTRAN_UNBUFFERED_ALL=y
export PYTHONDONTWRITEBYTECODE=1
exec /bin/sh ${SPOT_ROOT}/validation/iterative/run_d4a_rank2_picard_map.sh \
  --repaired-runtime ${SPOT_ROOT}/validation/artifacts/d4a-scattering-mesh12-picard-runtime-20260925 \
  ${SPOT_ROOT}/validation/artifacts/d4a-scattering-mesh12-bootstrap-run-20260925 \
  ${SPOT_ROOT}/validation/artifacts/d4a-scattering-mesh12-picard-map1-20260925
