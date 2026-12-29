#!/bin/bash
# Dec 8 bankroll-growth $1 tickets (Blaine 2:50/2:52/2:54 PM): blend-ranked safe legs, 25/50/100x, low overlap, no unbet floor.
cd /workspace/master-betting/research/live_snipe/dec08_hp
export BLEND=1 SORT=safe MINTIP_PT=15:45 MINLEAD=15 MAXSHARE=3 MAXPROPNO=6 UNDER_TARGET_OK=1 MINPCT=0.05 WAIVED_POSTED_OK=1 UNBET_FLOOR=0 EXGAMES=NYRCAR
while read b f t p q; do
  [ "$(date +%H%M)" -ge 1548 ] && { echo "STOP time $(date +%T)"; break; }
  MINQ=$q bash run4.sh $b $f $t "${p//_/ }"
done <<'L'
CA 0.80 25 28_33 15
CB 0.75 50 56_66 30
CC 0.75 100 112_135 60
CD 0.80 25 28_33 15
CE 0.70 50 56_66 30
CF 0.70 100 112_135 60
CG 0.75 25 28_33 15
CH 0.75 50 56_66 30
CI 0.70 25 28_33 15
CJ 0.70 50 56_66 30
CK 0.70 100 112_135 60
CL 0.70 25 28_33 15
L
echo DONE $(date +%T)
