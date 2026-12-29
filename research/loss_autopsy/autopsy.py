"""Incremental Loss Autopsy rerun.
Usage: python3 research/loss_autopsy/autopsy.py            # rebuild legs (cached fetches), analysis, reports; append new LESSONS lines
       python3 research/loss_autopsy/autopsy.py --no-build # reuse legs_all.jsonl
New settled tickets are picked up automatically from final-regrade rows in data/real_kalshi_combos.jsonl (read-only).
LESSONS.md is append-only: lines already present (same date + leg) are skipped, nothing is rewritten.
Dabble: Dec 4/7 slips come from analyze.DABBLE_SLIPS (catch-up grade ledger); Dec 8+ slips with real entries come from
research/live_tracker/dabble_entries.json + slip files, graded like live_tracker/compute.py (ESPN box). Update analyze.DABBLE_LIVE_ENTRIES if the
registry is archived per date. Settled tickets without a final-regrade row are read from complete leg_grades rows (slates >= build_legs.LEGGRADE_FROM)."""
import sys
sys.path.insert(0, '/workspace/master-betting/research/loss_autopsy')
import build_legs, analyze, render, daily
if __name__ == '__main__':
    if '--no-build' not in sys.argv:
        build_legs.main()
    o = analyze.run()
    # Dec 9+: daily report (autopsies/autopsy_<today>.md, MISS_PATTERNS.md, LESSONS append). render.render() only reproduces the Dec 8 backfill: --backfill
    out = render.render(o) if '--backfill' in sys.argv else daily.run_all(o)
    print('tickets', len(o['tickets']), 'distinct missed legs', len(o['dm']), 'missed ticket-legs', len(o['misses']),
          '1-leg losses', len(o['near'][1]), '2-leg losses', len(o['near'][2]), 'LESSONS lines added', out['lessons_added'])
