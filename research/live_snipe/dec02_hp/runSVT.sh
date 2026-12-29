#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec02_hp
export THR=0.65 EXNHL=1 TICKBUF=0
python3 build2.py S target 1000 --excl Q P | grep -E "^S |RFQ|fail"
python3 place2.py --wait 40 Sa 2>&1 | tail -5 | cut -c1-1500; date
python3 build2.py V target 2800 --excl Q P S | grep -E "^V |RFQ|fail"
python3 place2.py --wait 50 Va 2>&1 | tail -5 | cut -c1-1500; date
python3 build2.py T target 1000 --excl Q P S V | grep -E "^T |RFQ|fail"
python3 place2.py --wait 40 Ta 2>&1 | tail -5 | cut -c1-1500; date
echo ALLDONE
