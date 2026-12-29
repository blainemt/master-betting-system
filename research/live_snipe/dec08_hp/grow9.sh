#!/bin/bash
# Dec 8 growth wave v5 (3:28 PM: pro legs only, calibrated blend floors, 80/85% cells first; MAXPROPNO raised 6->12 because NHL props/NBA NO beat the close per Line Movement Watcher and 6 makes pro-only 25x+ unbuildable) (Blaine 3:07 PM: start placing at 3:30 PT, full balance one wave, ~50-100x, all 4:00-tip tickets in by 3:50, nothing after 3:55).
# NBA: fresh forecast 2:54 PM PT (injuries fetched 2:53 PM PT). NBA Specialist DROPs applied as player excludes (MEM non-Edey legs dropped for Coward/Grant/Pippen Q; Edey dropped too, conservative).
cd /workspace/master-betting/research/live_snipe/dec08_hp
while pgrep -f 'bash grow8.sh' >/dev/null; do sleep 3; done

export ONLY=nba,nhl BLEND=1 SORT=safe MINTIP_PT=16:25 MINLEAD=15 MAXSHARE=4 MAXPROPNO=12 UNDER_TARGET_OK=1 MINPCT=0.05 WAIVED_POSTED_OK=1 UNBET_FLOOR=0 EXGAMES=NYRCAR EXPLAYERS="ryan shea,luca cagnoni,cam spencer,dyson daniels,onyeka okongwu,jalen johnson,isaiah stewart,jaylen wells,kris murray,taylor hendricks,zach edey,jayson tatum,robert thomas,david pastrnak,andre burakovsky,darnell nurse,macklin celebrini,tyler toffoli,michael misa,alexander wennberg,ivar stenberg,leon draisaitl,ryan nugent-hopkins,vasily podkolzin,evan bouchard,porter martone"
bal(){ for k in 1 2 3 4; do python3 -c "
import sys;sys.path.insert(0,'/tmp');import kq
s,b=kq.req('GET','/trade-api/v2/portfolio/balance');print(sum(float(x['balance']) for x in b['balance_breakdown']))" 2>/dev/null && return; sleep 3; done; echo 2.2; }
while read b f t p q; do
  [ "$(date +%H%M)" -ge 1553 ] && { echo "STOP time $(date +%T)"; break; }
  B=$(bal); echo "balance $B $(date +%T)"
  TC=$(python3 -c "b=$B; print(0 if b<1.10 else (int((b-0.10)*10000) if b<=3.3 else 10600))")
  [ "$TC" = "0" ] && { echo "STOP balance $B"; break; }
  echo "TC $TC"; TC=$TC MINQ=$q bash run4.sh $b $f $t "${p//_/ }"
done <<'L'
JA 0.70 50 56_66 25
JB 0.75 25 28_33 12
JC 0.70 25 28_33 12
JD 0.70 50 56_66 25
L
echo DONE $(date +%T)
