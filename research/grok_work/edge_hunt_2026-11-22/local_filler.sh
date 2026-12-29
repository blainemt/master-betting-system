#!/usr/bin/env bash
# Local (non-Codex) research filler, run by forever2_watchdog.sh while Codex is in a usage-limit sleep.
# Refreshes market-level ladder calibration (NFL, NHL, NBA) and the sacks forward freeze. Paper only; deletes nothing.
cd /workspace/master-betting/research/grok_work/edge_hunt_2026-11-22 || exit 1
exec 8>/tmp/edge_hunt_filler.lock; flock -w 1800 8 || { echo "$(date) filler busy"; exit 0; }
while pgrep -f "ladder_calib.py" >/dev/null; do sleep 30; done
echo "$(date) filler start"
df_free=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
if [ "${df_free:-0}" -lt 15 ]; then echo "$(date) filler skipped: only ${df_free}G free"; exit 0; fi
python3 ladder_calib.py nfl > run_nfl.log 2>&1
python3 ladder_calib.py nhl > run_nhl.log 2>&1
python3 ladder_calib.py nba > run_nba.log 2>&1
latest=$(ls -td /workspace/master-betting/research/dabble_tracking/builders/*/ 2>/dev/null | head -1)
[ -f "$latest/cands.json" ] && python3 sacks_model.py "$latest/cands.json" > run_sacks.log 2>&1
python3 grade_forward.py >> forward_grades.log 2>&1 || true
echo "$(date) filler done"
