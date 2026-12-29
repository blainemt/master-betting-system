#!/bin/bash
# Head-coach watchdog (Nov 5 2026): Codex runs sometimes hang on "Reconnecting..." after a network drop
# (3:09 AM Nov 5 froze 16 runs for an hour). Every 5 min, stop a run whose codex.log hasn't changed in 25 min (was 50; lowered Nov 5 12:10 PM after an 11:54 AM blip froze 12 runs)
# AND whose process group isn't using CPU (so long-running real jobs are left alone). The supervisor restarts it.
L=/workspace/master-betting/research/overnight_nov3/supervisor.log
while true; do now=$(date +%s)
 for p in $(pgrep -f '^timeout [0-9]+h (nice -n 5 )?codex exec'); do
  log=$(readlink /proc/$p/fd/1 2>/dev/null) || continue; [ -f "$log" ] || continue
  age=$(( now-$(stat -c %Y "$log") )); [ $age -lt 1500 ] && continue
  cpu=$(ps -eo pgid=,pcpu= | awk -v g=$p '$1==g{s+=$2}END{printf "%d", s}')
  [ "${cpu:-0}" -ge 15 ] && continue
  g=$(ps -o pgid= -p $p | tr -d ' '); [ "$g" = "$p" ] || continue
  d=$(dirname "$log"); kill -TERM -- -$g && { case "$d" in */queue/*) [ -f "$d/REPORT.md" ] || rm -f "$d/.started" "$d/.pid";; esac; } && echo "$(date '+%F %T') watchdog: stopped stalled run $log (no output $((age/60))m, cpu ${cpu}%)" >> $L
 done; sleep 300; done
