#!/usr/bin/env bash
# Mass edge search daemon. Paper research only: never bets, never edits promotion rules, never touches the recorder,
# stall_watchdog, :8787 app, forever2.sh/watchdog or *.box-store-snap-* files. Reads DBs read-only.
# Caps: nice 19 + ionice idle, 2 worker processes, 6 GB virtual-memory ulimit, skips when 1-min load > 7 or disk < 21 GB free.
# Runs a pass when new paper-trial grades land (input fingerprint changes) or every 24 h; checks every 30 min.
cd /workspace/master-betting/research/mass_search || exit 1
LOG=logs/daemon.log; echo $$ > daemon.pid
ulimit -v 6000000
log(){ echo "$(date '+%F %T %Z') $*" >> $LOG; }
log "daemon start pid $$"
while true; do
  free_gb=$(df -BG --output=avail / | tail -1 | tr -dc 0-9); load=$(cut -d' ' -f1 /proc/loadavg)
  if [ "$free_gb" -lt 21 ]; then log "skip: disk ${free_gb}G free (<21G)"; sleep 1800; continue; fi
  if awk "BEGIN{exit !($load > 7)}"; then log "skip: load $load"; sleep 600; continue; fi
  old=$(cat data/inputs_fingerprint.txt 2>/dev/null)
  nice -n 19 ionice -c3 python3 build_data.py > logs/build_last.log 2>&1 || { log "build failed (see logs/build_last.log)"; sleep 1800; continue; }
  new=$(cat data/inputs_fingerprint.txt); last=$(stat -c %Y TEST_COUNTS.csv 2>/dev/null || echo 0); age=$(( $(date +%s) - last ))
  if [ "$new" != "$old" ] || [ "$age" -gt 86400 ] || [ ! -f TEST_COUNTS.csv ]; then
    log "pass start (fingerprint $old -> $new, last pass ${age}s ago)"
    if nice -n 19 ionice -c3 python3 search.py --workers 2 --null-runs 2 > logs/search_last.log 2>&1 && nice -n 19 python3 publish.py >> logs/search_last.log 2>&1; then
      log "pass done: $(tail -1 TEST_COUNTS.csv)"
      ls -1d passes/*/ | head -n -5 | while read d; do rm -f "$d/all_tests.parquet"; done   # keep 5 newest full test tables
      cd /workspace/master-betting
      for i in 1 2 3 4 5; do
        if [ -f .git/index.lock ]; then sleep 20; continue; fi
        git add research/mass_search $(ls research/edge_lab/MS-R*_SURVIVOR.md 2>/dev/null) 2>/dev/null
        git commit -q -m "mass_search: pass $(date +%Y%m%dT%H%M) (auto, local only)" -- research/mass_search $(ls research/edge_lab/MS-R*_SURVIVOR.md 2>/dev/null) >> research/mass_search/$LOG 2>&1
        break
      done
      cd research/mass_search
    else log "pass FAILED (see logs/search_last.log)"; fi
  fi
  sleep 1800
done
