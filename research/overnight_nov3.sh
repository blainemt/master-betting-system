#!/bin/bash
# Keeps 4 Codex workstreams running until 6:30 AM PT Nov 4 (Blaine's Codex reset). Each new round continues from the previous REPORT.md.
cd /workspace/master-betting; mkdir -p research/overnight_nov3/pids
END=$(date -d '2026-11-05 06:00' +%s)
declare -A CUR=( [catchup]=research/overnight_nov3/catchup_round_4 [nhl_fb]=research/overnight_nov3/nhl_fb_round_2 [cbb]=research/overnight_nov3/cbb_round_4 [live]=research/overnight_nov3/live_round_3 [parlay]=research/codex_parlay_strategy_2026-11-04 )
declare -A N=( [catchup]=4 [nhl_fb]=2 [cbb]=4 [live]=3 [parlay]=1 )
running(){ pgrep -f "codex exec.*$1/PROMPT" >/dev/null || pgrep -f -- "-C /workspace/master-betting.*$(basename $1)" >/dev/null; }
alive(){ p=$(cat research/overnight_nov3/pids/$s 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null; }
while [ $(date +%s) -lt $END ]; do
 for s in catchup nhl_fb cbb live parlay; do
  d=${CUR[$s]}
  if ! alive $d; then
   left=$(( END - $(date +%s) )); [ $left -lt 1800 ] && continue
   n=$(( ${N[$s]} + 1 )); N[$s]=$n; nd=research/overnight_nov3/${s}_round_$n; mkdir -p $nd
   cat > $nd/PROMPT.md <<P
You are working in /workspace/master-betting (Blaine's betting model repo). Read research/self_loop/BLAINE.md first and follow its hard rules: commit locally only (never push), place NO real bets, never alter frozen lists or existing data/real_bets files (adding new files is fine), never delete anything, never restart the :8787 server or the recorder. Other Codex runs are working in parallel on other workstreams; stage and commit only your own files (git add specific paths, never git add -A). Workstream "$nd" folder name is your marker: $(basename $nd).

This is round $n of the "$s" workstream overnight. Read the previous round's folder: $d (PROMPT.md, REPORT.md, codex.log tail if no REPORT). Continue that work: finish anything unfinished, then pick the highest-value next improvement toward Blaine's goal (calibrated models that win normal-line More/Less and Kalshi parlay legs at 90%+ on chosen legs), test it out of sample, and only promote changes that beat the current version. Write REPORT.md in $nd with a plain-English summary and commit locally.
P
   CUR[$s]=$nd
   setsid nohup timeout 3h codex exec --dangerously-bypass-approvals-and-sandbox -C /workspace/master-betting -c model_reasoning_effort=xhigh "$(cat $nd/PROMPT.md)" > $nd/codex.log 2>&1 < /dev/null &
   echo $! > research/overnight_nov3/pids/$s
   echo "$(date '+%F %T') started $nd" >> research/overnight_nov3/supervisor.log
  fi
 done
 sleep 120
done
