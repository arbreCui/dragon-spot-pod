#!/bin/zsh
set -e
cd /tmp/r2anchor
R=${SPOT_ROOT}
T=$R/validation/iterative
DR=$R/bin/Darwin_arm64/Dragon
for K in 1 2 3 4 5 6; do
  echo "=== MAP $K ==="
  rm -f projected_proposal.xsm parent_axial.xsm
  rm -f candidate_radial.xsm candidate_system.xsm candidate_axial.xsm candidate_snapshots.xsm
  rm -f ax_closed_new.xsm snap_closed_new.xsm
  rm -rf _main001 _DUMMY SpotStepR64.l2m SpotStepR64.o2m 2>/dev/null
  $T/prepare_r64_next_projected ax_closed.xsm snap_closed.xsm initial_axial_track.xsm projected_proposal.xsm > prep_$K.log 2>&1
  grep -q "PROJECT PREPARATION COMPLETE" prep_$K.log
  cp ax_closed.xsm parent_axial.xsm
  rm -f radial.log axial.log
  OMP_NUM_THREADS=1 python3 -c "
from pathlib import Path
import run_bounded_dragon as rbd
rbd.run(Path('$DR'), Path('radial.x2m'), Path('radial.log'), timeout_seconds=1800)
rbd.run(Path('$DR'), Path('axial.x2m'), Path('axial.log'), timeout_seconds=7200)"
  grep -E "^ *>\|.*RAW-DEFECT" axial.log | tail -1
  $T/close_r64_returned candidate_axial.xsm candidate_snapshots.xsm ax_closed_new.xsm snap_closed_new.xsm > close_$K.log 2>&1
  grep -q "CLOSE PASS" close_$K.log
  mv -f ax_closed_new.xsm ax_closed.xsm; mv -f snap_closed_new.xsm snap_closed.xsm
  cp axial.log axial_$K.log
  echo "--- map $K done ---"
done
echo "ANCHOR DONE"
