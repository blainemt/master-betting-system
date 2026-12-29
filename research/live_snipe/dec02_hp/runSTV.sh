#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec02_hp
export THR=0.72 EXNHL=1 TICKBUF=0
python3 build2.py S target 800 --excl Q P | grep -E "^S |RFQ|fail"
python3 place2.py --wait 45 Sa 2>&1 | tail -5 | cut -c1-1500; date
python3 build2.py T target 800 --excl Q P S | grep -E "^T |RFQ|fail"
python3 place2.py --wait 45 Ta 2>&1 | tail -5 | cut -c1-1500; date
python3 build2.py V target 2500 --excl Q P S T | grep -E "^V |RFQ|fail"
python3 place2.py --wait 60 Va 2>&1 | tail -5 | cut -c1-1500; date
echo ALLDONE
