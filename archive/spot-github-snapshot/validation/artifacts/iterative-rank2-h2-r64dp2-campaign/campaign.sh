#!/bin/zsh
cd /tmp/r64c2
PREV=2.6202686933559044E-04
for K in $(seq 17 48); do
  OUT=$(./step.sh $K 0.25 2>&1 | grep "R64-RAW-DEFECT" | tail -1)
  if [ -z "$OUT" ]; then echo "step $K: FAILED" >> campaign.log; break; fi
  echo "step $K: $OUT" >> campaign.log
  RL=$(echo "$OUT" | awk '{print $4}')
  python3 -c "
import sys
rl=float('$RL'.replace('E','e'))
prev=float('$PREV'.replace('E','e'))
if rl > 2.0*prev:
    sys.exit(2)   # spike
if rl <= 5.0e-7:
    sys.exit(3)   # near gate
sys.exit(0)"
  RC=$?
  PREV=$RL
  if [ $RC -eq 2 ]; then echo "SPIKE at step $K - stopping" >> campaign.log; break; fi
  if [ $RC -eq 3 ]; then echo "R_L GATE LEVEL at step $K" >> campaign.log; break; fi
done
echo "CAMPAIGN DONE" >> campaign.log
