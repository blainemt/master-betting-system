#!/bin/bash
# Dec 8 growth tickets, wave 1 (both specialist checks in; NHL cleared except Ryan Shea; Cagnoni excluded to stay within 1-2 tickets). Accept by 3:50 PM PT.
cd /workspace/master-betting/research/live_snipe/dec08_hp
while pgrep -f "run4.sh D" >/dev/null; do sleep 5; done
export ONLY=nhl,cbb BLEND=1 SORT=safe MINTIP_PT=00:00 MINLEAD=15 MAXSHARE=3 MAXPROPNO=6 UNDER_TARGET_OK=1 MINPCT=0.05 WAIVED_POSTED_OK=1 UNBET_FLOOR=0 EXGAMES=NYRCAR EXPLAYERS="ryan shea,luca cagnoni"
while read b f t p q; do
  [ "$(date +%H%M)" -ge 1547 ] && { echo "STOP time $(date +%T)"; break; }
  MINQ=$q bash run4.sh $b $f $t "${p//_/ }"
done <<'L'
EA 0.80 25 28_33 15
EB 0.75 50 56_66 30
EC 0.75 100 112_135 60
ED 0.70 50 56_66 30
EE 0.80 25 28_33 15
EF 0.70 100 112_135 60
EG 0.75 25 28_33 15
EH 0.75 50 56_66 30
EI 0.70 25 28_33 15
EJ 0.70 50 56_66 30
EK 0.70 100 112_135 60
EL 0.70 25 28_33 15
EM 0.70 50 56_66 30
L
echo DONE $(date +%T)
