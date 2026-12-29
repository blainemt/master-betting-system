#!/bin/bash
# Blaine (Nov 4 10:31 PM): never stop working. Keeps every research stream going with new xhigh Codex rounds indefinitely.
cd /workspace/master-betting; P=research/overnight_nov3/pids; mkdir -p $P
declare -A CUR=( [catchup]=research/overnight_nov3/catchup_round_6 [nhl_fb]=research/overnight_nov3/nhl_fb_round_4 [cbb]=research/overnight_nov3/cbb_round_6 [live]=research/overnight_nov3/live_round_6 [parlay]=research/overnight_nov3/parlay_round_2 [gamelines]=research/codex_gamelines_overhaul_2026-11-04 [megaparlay]=research/codex_megaparlay_engine_2026-11-04 [scale]=research/codex_scale_plan_2026-11-04 )
declare -A N=( [catchup]=6 [nhl_fb]=4 [cbb]=6 [live]=6 [parlay]=2 [gamelines]=1 [megaparlay]=1 [scale]=1 )
alive(){ p=$(cat $P/$1 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null; }
while true; do
 free=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
 for s in catchup nhl_fb cbb live parlay gamelines megaparlay scale; do
  d=${CUR[$s]}
  if ! alive $s; then
   if [ "$free" -lt 12 ]; then echo "$(date '+%F %T') LOW DISK ${free}G, not starting $s" >> research/overnight_nov3/supervisor.log; continue; fi
   n=$(( ${N[$s]} + 1 )); N[$s]=$n; nd=research/overnight_nov3/${s}_round_$n; mkdir -p $nd
   cat > $nd/PROMPT.md <<PR
You are working in /workspace/master-betting (Blaine's betting model repo). Read research/self_loop/BLAINE.md first and follow its hard rules: commit locally only (never push), place NO real bets/orders/RFQs, never alter frozen lists or existing data/real_bets files (adding new files is fine), never delete data, never restart the :8787 server or the recorder. Other Codex runs work in parallel; stage and commit only your own files (never git add -A). Your marker: $(basename $nd).

This is round $n of the "$s" workstream. Read the previous round's folder $d (PROMPT.md, REPORT.md, or the codex.log tail if there's no REPORT). Continue that work: finish anything unfinished, then pick the highest-value next improvement toward Blaine's goal of winning big on Kalshi sports. That means sharp, calibrated legs (game lines AND player props) that truly hit at their stated rate out of sample; overlapping safe parlays at 30-50x+ and big 100x+ tickets built only from certified legs; and a scalable edge (singles, maker orders, news and live sniping) that can grow to large stakes. Lesson from Nov 4: every Kalshi ticket lost to NBA team/game-total OVERS rated 81-93%, so uncertified confidence is the enemy. Test everything out of sample and only promote changes that beat the current version. Grade any newly settled real bets and Dabble slips you touch. Write REPORT.md in $nd in plain English and commit locally.
PR
   CUR[$s]=$nd
   setsid nohup timeout 3h codex exec --dangerously-bypass-approvals-and-sandbox -C /workspace/master-betting -c model_reasoning_effort=xhigh "$(cat $nd/PROMPT.md)" > $nd/codex.log 2>&1 < /dev/null &
   echo $! > $P/$s
   echo "$(date '+%F %T') started $nd" >> research/overnight_nov3/supervisor.log
  fi
 done
 sleep 120
done
