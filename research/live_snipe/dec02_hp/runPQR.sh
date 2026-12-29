#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec02_hp
for spec in "P 60" "Q 120" "R 280"; do
  set -- $spec; b=$1; t=$2
  python3 build2.py $b target $t | grep -E "^$b |RFQ|fail"
  TICKBUF=0 python3 place2.py --wait 60 ${b}a 2>&1 | tail -6 | cut -c1-1500
  date
done
echo ALLDONE
