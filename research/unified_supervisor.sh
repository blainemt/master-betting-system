#!/bin/bash
# One supervisor for all streams with GLOBAL caps (Nov 5 2026, after 20+ parallel streams thrashed the box: load 108, OOM kills).
export PATH=/home/box/.local/bin:/usr/local/bin:$PATH
until command -v codex >/dev/null 2>&1; do echo "$(date "+%F %T") SUPERVISOR ALERT: codex not found on PATH ($PATH); retrying in 60s" | tee -a /workspace/master-betting/research/ALERTS.md; sleep 60; export PATH=/home/box/.local/bin:/usr/local/bin:$PATH; done
cd /workspace/master-betting; P=research/overnight_nov3/pids; R=research/overnight_nov3; Q=$R/queue
MAX=${MAX:-11}
# priority order: first = most important
STREAMS="dabble16 coach gamelines megaparlay calibaudit backtest dabble props engine lockalts coinflip modelzoo bookmodel sharpgap injuries correlation football deepresearch catchup nhl_fb cbb live parlay scale exp1 exp2 memtrim"
alive(){ p=$(cat $1 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null; }
count(){ c=0; for f in $P/*; do alive $f && c=$((c+1)); done; for f in $Q/*/.pid; do [ -e "$f" ] && alive $f && c=$((c+1)); done; echo $c; }
ok(){ mem=$(free -m | awk '/Mem:/{print $7}'); free=$(df --output=avail -BG / | tail -1 | tr -dc 0-9); load=$(cut -d' ' -f1 /proc/loadavg | cut -d. -f1)
 [ "$mem" -ge 3500 ] && [ "$free" -ge 12 ] && [ "$load" -lt 14 ] && [ $(count) -lt $MAX ]; }
launch(){ setsid nohup timeout 3h nice -n 5 codex exec --dangerously-bypass-approvals-and-sandbox -C /workspace/master-betting -c model_reasoning_effort=xhigh "$(cat $1/PROMPT.md)" > $1/codex.log 2>&1 < /dev/null & echo $!; }
while true; do
 # coach queue first (max 3 at a time)
 for d in $Q/*/; do d=${d%/}; [ -s $d/PROMPT.md ] || continue; [ -e $d/.started ] && continue
  qn=0; for f in $Q/*/.pid; do [ -e "$f" ] && alive $f && qn=$((qn+1)); done; [ $qn -ge 3 ] && break
  ok || break
  launch $d > $d/.pid; touch $d/.started; echo "$(date '+%F %T') queue started $d" >> $R/supervisor.log; sleep 120
 done
 for s in $STREAMS; do
  alive $P/$s && continue
  ok || break
  last=$(ls -d $R/${s}_round_* 2>/dev/null | sed 's/.*_round_//' | sort -n | tail -1); last=${last:-0}
  if [ -s $R/${s}_round_$last/PROMPT.md ] && [ ! -s $R/${s}_round_$last/codex.log ]; then n=$last; else n=$((last+1)); fi
  nd=$R/${s}_round_$n; d=$R/${s}_round_$last; mkdir -p $nd
  if [ ! -s $nd/PROMPT.md ]; then cat > $nd/PROMPT.md <<PR
You are working in /workspace/master-betting (Blaine's betting model repo). Read research/self_loop/BLAINE.md (including the MEMORY RULE and COACH NOTES) first and follow its hard rules: commit locally only (never push), place NO real bets/orders/RFQs, never alter frozen lists or existing data/real_bets files, never delete data, never restart :8787 or the recorder. Other Codex runs work in parallel on an 8-core/16 GB box; keep jobs light, and commit only your own files (never git add -A). Marker: $(basename $nd).
This is round $n of the "$s" workstream. Read the previous round's folder $d (PROMPT.md for the original mission, REPORT.md, or the codex.log tail) and research/COACH_NOTES_$s.md if it exists. Continue the mission: finish anything unfinished, then pick the highest-value next improvement toward winning big on Kalshi sports and Dabble with calibrated legs that truly hit at their stated rate out of sample. Be creative but rigorous; promote only what beats the current version. Write REPORT.md in $nd in plain English and commit locally.
PR
  fi
  launch $nd > $P/$s; echo "$(date '+%F %T') started $nd" >> $R/supervisor.log; sleep 120; continue 2  # recheck the priority queue before each stream launch (head coach, Nov 5 12:20 PM)
 done
 sleep 60
done
