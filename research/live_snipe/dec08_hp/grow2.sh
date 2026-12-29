#!/bin/bash
# Dec 8 growth tickets, phase A (3:05-3:38 PM PT): college legs from games tipping 4:25 PM PT or later only (4:00 PM tips on hold per Blaine 3:02 PM).
cd /workspace/master-betting/research/live_snipe/dec08_hp
export ONLY=cbb BLEND=1 SORT=safe MINTIP_PT=16:25 MINLEAD=15 MAXSHARE=3 MAXPROPNO=6 UNDER_TARGET_OK=1 MINPCT=0.05 WAIVED_POSTED_OK=1 UNBET_FLOOR=0 EXGAMES=NYRCAR
while read b f t p q; do
  [ "$(date +%H%M)" -ge 1538 ] && { echo "STOP time $(date +%T)"; break; }
  MINQ=$q bash run4.sh $b $f $t "${p//_/ }"
done <<'L'
DA 0.75 50 56_66 30
DB 0.80 25 28_33 15
DC 0.75 100 112_135 60
DD 0.70 50 56_66 30
DE 0.75 25 28_33 15
DF 0.70 100 112_135 60
DG 0.70 25 28_33 15
L
echo DONE $(date +%T)
