#!/bin/bash
# usage: sweep.sh  (dry-run each missing cell with NHL/CBB(+NBA if ONLY set))
export PLACER_ID=betplacer-q EXGAMES=${EXGAMES:-UTAPOR} AVOID_PENDING=1 ONLY=${ONLY:-nhl,cbb} MAXPG=99 MINPOSTED_FRAC=0.8 NHLMAXASK=0.895 NMIN=8 NMAX=70 MINLEAD=${MINLEAD:-12} TICKBUF=0 EVMIN=0
for cell in "$@"; do t=${cell%/*}; f=${cell#*/}; for s in gate cheap; do
 FLOOR=0.$f TARGET=$t POSTED=$((t*3/2)) SORT=$s MODEL_FLOOR=0.$f TARGET_MULT=$t python3 build5.py DRY${t}_${f}$s --dry 2>&1 | grep -E "^DRY|below|too few|GUARD" | cut -c1-260
done; done
