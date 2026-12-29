#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec02_hp
python3 build2.py M mega 40 | grep -E "^M |RFQ|fail"
TICKBUF=0 python3 place2.py --wait 60 Ma 2>&1 | tail -8 | cut -c1-1200
date
