#!/bin/bash
# Blaine Nov 4 11:44 PM "run a bunch of tracks": memory-guarded extra streams.
cd /workspace/master-betting; P=research/overnight_nov3/pids; R=research/overnight_nov3
declare -A CUR; declare -A N
STREAMS="memtrim calibaudit sharpgap injuries correlation football"
for s in $STREAMS; do N[$s]=0; CUR[$s]=""; done
alive(){ p=$(cat $P/$1 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null; }
while true; do
 for s in $STREAMS; do
  free=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
  mem=$(free -m | awk '/Mem:/{print $7}')
  if ! alive $s; then
   if [ "$free" -lt 12 ]; then echo "$(date '+%F %T') LOW DISK ${free}G, not starting $s" >> $R/supervisor.log; continue; fi
   if [ "$mem" -lt 2500 ]; then echo "$(date '+%F %T') LOW MEM ${mem}M, waiting to start $s" >> $R/supervisor.log; continue; fi
   n=$(( ${N[$s]} + 1 )); N[$s]=$n; nd=$R/${s}_round_$n; mkdir -p $nd; d=${CUR[$s]}
   if [ $n -gt 1 ] || [ ! -s $nd/PROMPT.md ]; then cat > $nd/PROMPT.md <<PR
You are working in /workspace/master-betting (Blaine's betting model repo). Read research/self_loop/BLAINE.md (including the MEMORY RULE) first and follow its hard rules: commit locally only (never push), place NO real bets/orders/RFQs, never alter frozen lists or existing data/real_bets files, never delete data, never restart :8787 or the recorder. Other Codex runs work in parallel; commit only your own files (never git add -A). Marker: $(basename $nd).
This is round $n of the "$s" workstream. Read the previous round's folder $d (PROMPT.md for the original mission, REPORT.md, or the codex.log tail). Continue the mission: finish anything unfinished, then pick the highest-value next improvement toward winning big on Kalshi sports and Dabble with calibrated legs that truly hit at their stated rate out of sample. Be creative but rigorous; promote only what beats the current version. Write REPORT.md in $nd in plain English and commit locally.
PR
   fi
   CUR[$s]=$nd
   setsid nohup timeout 3h codex exec --dangerously-bypass-approvals-and-sandbox -C /workspace/master-betting -c model_reasoning_effort=xhigh "$(cat $nd/PROMPT.md)" > $nd/codex.log 2>&1 < /dev/null &
   echo $! > $P/$s
   echo "$(date '+%F %T') started $nd" >> $R/supervisor.log
   sleep 90
  fi
 done
 sleep 120
done
