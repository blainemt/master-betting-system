#!/bin/bash
# Swap the live-tree pick-pipeline sources to their HEAD versions, run the proof harness, then restore the wired versions.
# Only touches: engine/cal_blend.py, engine/matchup_terms.py, data/iteration/matchup_terms_v1.json, models/capture_probabilities.py,
# unders_list.py, scripts/best20.py, scripts/daily_plan.py, engine/dabble_less_slips.py
set -u
cd /workspace/master-betting
B=research/codex_manager/matchup_terms_wiring
FILES="engine/cal_blend.py models/capture_probabilities.py unders_list.py scripts/best20.py scripts/daily_plan.py engine/dabble_less_slips.py"
restore() {
  for f in $FILES; do cp -p $B/wired/$f $f; done
  cp -p $B/matchup_terms.py.parked engine/matchup_terms.py 2>/dev/null || cp -p $B/wired/engine/matchup_terms.py engine/matchup_terms.py
  cp -p $B/matchup_terms_v1.json.parked data/iteration/matchup_terms_v1.json 2>/dev/null || cp -p $B/wired/data/iteration/matchup_terms_v1.json data/iteration/matchup_terms_v1.json
  echo "restored wired versions $(date '+%H:%M:%S')"
}
trap restore EXIT
# safety: confirm nobody changed the wired files since snapshot
for f in $FILES; do cmp -s $B/wired/$f $f || { echo "ABORT: $f changed since snapshot"; exit 3; }; done
for f in $FILES; do cp -p $B/head/$f $f; done
mv engine/matchup_terms.py $B/matchup_terms.py.parked
mv data/iteration/matchup_terms_v1.json $B/matchup_terms_v1.json.parked
echo "swapped to HEAD $(date '+%H:%M:%S')"
timeout 2400 nice python3 $B/proof_run2.py /workspace/master-betting $B/out_head_sametree
echo "harness exit $? $(date '+%H:%M:%S')"
