#!/bin/bash
# Dec 8 4:25 PM full-game 250/500/1000x, GATE2 (model preblend & blend >= ask+fee; cbb model gate only, blend n/a)
cd /workspace/master-betting/research/live_snipe/dec08_hp
export CAP_SINCE=${CAP_SINCE:-16:30} G3ASKMIN=${G3ASKMIN:-0.78} MAXSPREAD=${MAXSPREAD:-0.05} NBA_REB_LIGHT=${NBA_REB_LIGHT:-0} FORCE_HIGH_YES=${FORCE_HIGH_YES:-1} LADDER_BY_SERIES=${LADDER_BY_SERIES:-1} CBB_ONE_TOTAL=${CBB_ONE_TOTAL:-1} CUTS=0 MODELMAX=0.995 ASKMAX=0.99 ASKMAX_YES=0.99 NHLMAXASK=0.97 CAPS=1 CBB_LIGHT=0 MAXNHLNO=1 GATE3=1 OVERLAP_MAX=1.0 BLEND=1 GATE2=1 CBB_GATE2_OK=1 MAXCBB=99 SORT=safe MINTIP_PT=${MINTIP_PT:-18:15} MINLEAD=4 MAXPROPNO=12 MAXSHARE=3 UNDER_TARGET_OK=1 WAIVED_POSTED_OK=1 UNBET_FLOOR=0 TC=10500 ONLY=nba,nhl,cbb MINPOSTED_FRAC=0.5 MINQ=${MINQ:-1}
export EXPLAYERS="ryan shea,luca cagnoni,cam spencer,dyson daniels,onyeka okongwu,jalen johnson,isaiah stewart,robert thomas,david pastrnak,andre burakovsky,darnell nurse,porter martone,coward,jerami grant,scotty pippen,ja morant"
bash run4.sh $1 0.50 $2 "$3"
