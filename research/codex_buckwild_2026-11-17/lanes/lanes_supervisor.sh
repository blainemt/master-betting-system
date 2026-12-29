#!/usr/bin/env bash
# Parallel Codex lane supervisor (Nov 24 2026, Grok head coach). Blaine: "i have a huge codex subscription so use as much as you need".
# Runs alongside (never modifies) forever2.sh / forever2_watchdog.sh / stall_watchdog.sh / mass_search daemon.
# Each lane runs rounds forever: lanes/<lane>/round_N/{PROMPT.md,codex.log,REPORT.md}. Paper only. Deletes nothing.
# Concurrency cap: lanes/MAX_LANES (re-read every loop; edit to change). Health gates before each launch:
#   MemAvailable >= 4500 MB, 1-min load < 8, disk >= 21 GB free, IO pressure some-avg60 < 50.
# Launch command form matches stall_watchdog.sh's pattern so hung runs are stopped automatically.
# Usage limit: if a lane log shows usage_limit_exceeded, pause all new launches 1 h (logged to STATUS.txt + lanes/lanes.log).
export PATH=/home/box/.local/bin:/usr/local/bin:$PATH
cd /workspace/master-betting || exit 1
L=research/codex_buckwild_2026-11-17/lanes; LOG=$L/lanes.log; ST=research/codex_buckwild_2026-11-17/STATUS.txt
exec 9>/tmp/lanes_supervisor.lock; flock -n 9 || { echo "$(date '+%F %T %Z') another lanes_supervisor holds the lock" >> $LOG; exit 0; }
echo $$ > $L/supervisor.pid; echo "$(date '+%F %T %Z') lanes_supervisor start pid $$" >> $LOG
LANES="alt_line_coeffs quant_equations nba_gamelines"
pause_until=0
alive(){ p=$(cat $1 2>/dev/null); [ -n "$p" ] && kill -0 $p 2>/dev/null; }
running(){ c=0; for s in $LANES; do alive $L/$s/.pid && c=$((c+1)); done; echo $c; }
health(){
  mem=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); disk=$(df -BG --output=avail / | tail -1 | tr -dc 0-9)
  load=$(cut -d' ' -f1 /proc/loadavg); io=$(awk '/^some/{split($3,a,"=");print int(a[2])}' /proc/pressure/io 2>/dev/null); io=${io:-0}
  H="mem=${mem}MB disk=${disk}G load=$load io=$io"
  [ "$mem" -ge 4500 ] && [ "$disk" -ge 21 ] && awk "BEGIN{exit !($load < 8)}" && [ "$io" -lt 50 ]; }
while true; do
  now=$(date +%s); MAX=$(cat $L/MAX_LANES 2>/dev/null | tr -dc 0-9); MAX=${MAX:-6}
  for s in $LANES; do
    d=$L/$s; alive $d/.pid && continue
    last=$(ls -d $d/round_* 2>/dev/null | sed 's/.*round_//' | sort -n | tail -1); last=${last:-0}
    # finished run: check for usage limit, else mark done
    if [ "$last" -gt 0 ] && [ -f $d/round_$last/codex.log ] && [ ! -f $d/round_$last/.done ]; then
      if rg -q "usage_limit_exceeded" $d/round_$last/codex.log; then
        mv $d/round_$last/codex.log $d/round_$last/codex.limit.$now.log; pause_until=$((now+3600))
        echo "$(date '+%F %T %Z') lane $s round $last hit Codex usage limit; pausing lane launches 1h" | tee -a $LOG >> $ST; continue
      fi
      touch $d/round_$last/.done; echo "$(date '+%F %T %Z') lane $s round $last finished (REPORT: $([ -f $d/round_$last/REPORT.md ] && echo yes || echo NO))" >> $LOG
    fi
    [ $now -lt $pause_until ] && break
    [ $(running) -ge $MAX ] && break
    health || { echo "$(date '+%F %T %Z') hold launches: $H" >> $LOG; break; }
    if [ "$last" -gt 0 ] && [ ! -f $d/round_$last/.done ] && [ ! -f $d/round_$last/codex.log ]; then n=$last; else n=$((last+1)); fi
    R=$d/round_$n; mkdir -p $R
    prev="(none — first round of this lane)"; [ $n -gt 1 ] && prev="$d/round_$((n-1))/REPORT.md (if missing, read the tail of that round's codex.log and finish its work)"
    { cat research/codex_buckwild_2026-11-17/BRIEF.md; echo; cat $L/COMMON.md; echo; cat $d/MISSION.md; echo
      echo "This is round $n of lane $s. Work only in $R (plus appending to shared logs FEATURE_LOG.md / IDEAS_BANK.md / SCOREBOARD.md if relevant). Previous lane round: $prev."
      echo "Start with COACH_AS_BLAINE (write $R/COACH_PROMPTS.md), then $R/PREREG.md (commit it), then test, then $R/REPORT.md, then commit your files locally."
    } > $R/PROMPT.md
    setsid nohup timeout 3h nice -n 5 codex exec --dangerously-bypass-approvals-and-sandbox -C /workspace/master-betting -c model_reasoning_effort=xhigh "$(cat $R/PROMPT.md)" > $R/codex.log 2>&1 < /dev/null &
    echo $! > $d/.pid; echo "$(date '+%F %T %Z') launched lane $s round $n pid $! ($H, running now $(running)/$MAX)" >> $LOG
    sleep 150; now=$(date +%s)
  done
  sleep 60
done
