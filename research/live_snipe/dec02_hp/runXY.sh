#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec02_hp
export THR=0.60 EXNHL=1 TICKBUF=0 MINPCT=0.40
python3 build2.py X target 60 --excl Q P | grep -E "^X |RFQ|fail"
python3 place2.py --wait 45 Xa 2>&1 | tail -4 | cut -c1-1500; date
python3 build2.py Y target 110 --excl Q P X | grep -E "^Y |RFQ|fail"
python3 place2.py --wait 45 Ya 2>&1 | tail -4 | cut -c1-1500; date
echo ALLDONE
