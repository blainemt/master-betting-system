#!/bin/bash
cd /workspace/master-betting/research/live_snipe/dec03_hp
while pgrep -f "runR.sh" > /dev/null; do sleep 3; done
./runS.sh > runS.log 2>&1
