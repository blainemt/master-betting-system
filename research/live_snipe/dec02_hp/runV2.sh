#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec02_hp
export THR=0.65 EXNHL=1 TICKBUF=0 MINPCT=0.15 MINQ=700
python3 build2.py V target 3900 --excl Q P S T | grep -E "^V |RFQ|fail"
python3 place2.py --wait 50 Va 2>&1 | tail -4 | cut -c1-1500; date
echo ALLDONE
