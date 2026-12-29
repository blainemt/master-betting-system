#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec02_hp
export TICKBUF=0 EVMIN=0
python3 build3.py AA target 50 | grep -E "^AA |LEGS_PER|RFQ|fail"
python3 place2.py --wait 50 AAa 2>&1 | tail -4 | cut -c1-1800; date
python3 build3.py BB target 60 --excl AA | grep -E "^BB |LEGS_PER|RFQ|fail"
python3 place2.py --wait 50 BBa 2>&1 | tail -4 | cut -c1-1800; date
echo ALLDONE
