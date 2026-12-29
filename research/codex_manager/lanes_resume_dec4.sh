#!/usr/bin/env bash
# Codex Manager: restore lanes MAX_LANES=1 at Dec 4 2026 11:30 AM PT (paused Dec 3 6:25 AM PT because all 3 lanes were repeating WAITING/BLOCKED every ~5-10 min).
cd /workspace/master-betting || exit 1
target=$(date -d '2026-12-04 11:30' +%s)
while [ $(date +%s) -lt $target ]; do sleep 300; done
echo 1 > research/codex_buckwild_2026-11-17/lanes/MAX_LANES
echo "$(date '+%F %T %Z') codex_manager restored MAX_LANES=1" >> research/codex_buckwild_2026-11-17/lanes/lanes.log
