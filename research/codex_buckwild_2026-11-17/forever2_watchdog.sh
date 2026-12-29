#!/usr/bin/env bash
# Lightweight relauncher for forever2.sh (added Nov 22 2026 by Grok coach). Does NOT edit forever2.sh.
# Every 10 min: if no forever2.sh process is alive, relaunch it (nohup) at the highest existing round
# (forever2 skips rounds that already have REPORT.md). Also: while Codex is in a usage-limit sleep
# (last STATUS line says "usage limit"), run the local non-Codex filler once per hour so work never idles.
# Deletes nothing. Paper only.
cd /workspace/master-betting || exit 1
D=research/codex_buckwild_2026-11-17
LOG=$D/forever2_watchdog.log
FILL=research/grok_work/edge_hunt_2026-11-22/local_filler.sh
exec 9>/tmp/forever2_watchdog.lock; flock -n 9 || { echo "$(date) another watchdog holds the lock; exiting" >> $LOG; exit 0; }
echo "$(date) watchdog start pid $$" >> $LOG
last_fill=0
while true; do
  if ! pgrep -f "bash research/codex_buckwild_2026-11-17/forever2[.]sh" >/dev/null; then
    n=$(ls -d $D/round_* 2>/dev/null | sed 's/.*round_//' | sort -n | tail -1); n=${n:-18}
    nohup bash $D/forever2.sh "$n" >> $D/forever2.out 2>&1 < /dev/null &
    echo "$(date) forever2.sh was dead; relaunched at round $n as pid $!" >> $LOG
    echo "$(date) watchdog relaunched forever2.sh at round $n" >> $D/STATUS.txt
  fi
  now=$(date +%s)
  # Added Nov 22 9:05 PM: during a usage-limit sleep, probe Codex every 10 min and wake the loop as soon as it answers.
  if tail -1 $D/STATUS.txt | grep -q "usage limit" && ! pgrep -f "codex exec" >/dev/null; then
    if timeout 120 codex exec --skip-git-repo-check "Reply with exactly: OK_PROBE" 2>/dev/null | grep -q OK_PROBE; then
      fp=$(pgrep -f "bash research/codex_buckwild_2026-11-17/forever2[.]sh" | head -1)
      sp=$(pgrep -P "$fp" -x sleep | head -1)
      if [ -n "$sp" ]; then kill "$sp"; echo "$(date) codex probe OK; woke forever2 (killed sleep $sp)" >> $LOG; echo "$(date) watchdog: codex available again; resumed" >> $D/STATUS.txt; sleep 30; fi
    fi
  fi
  if tail -1 $D/STATUS.txt | grep -q "usage limit" && ! pgrep -f "codex exec" >/dev/null && [ $((now-last_fill)) -ge 3600 ] && [ -x $FILL ]; then
    echo "$(date) codex in usage-limit sleep; running local filler" >> $LOG
    nice -n 10 timeout 50m bash $FILL >> $LOG 2>&1 < /dev/null
    last_fill=$now
  fi
  sleep 600
done
