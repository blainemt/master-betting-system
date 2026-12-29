#!/bin/bash
# usage: dry.sh TAG FLOOR TARGET POSTED [extra env]
cd /workspace/master-betting/research/live_snipe/dec08_hp
export PLACER_ID=betplacer-q ONLY=${ONLY:-nhl,cbb} MAXPG=999 MINLEAD=${MINLEAD:-12} REUSE=${REUSE:-0} SORT=${SORT:-cheap} NMIN=${NMIN:-4} NMAX=${NMAX:-40} NHLMAXASK=0.895 MINPOSTED_FRAC=${MINPOSTED_FRAC:-0.8}
FLOOR=$2 TARGET=$3 POSTED=$4 MODEL_FLOOR=$2 TARGET_MULT=$3 python3 build5.py $1 --dry
