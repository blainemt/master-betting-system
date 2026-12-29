#!/usr/bin/env python3
"""Verify source-method facts without reading or scoring outcomes."""
import hashlib
import json
from pathlib import Path

paths = {
    'scout233': Path('research/web_scout/scout233_edge_outcomes_by_book.py'),
    'scout235': Path('research/web_scout/scout235_early_ask_pnl.py'),
    'tracker': Path('research/forward_tracker/README.md'),
    'clock': Path('research/model_continuous/live_clock_2026-11-29/PREREG.md'),
    'cbb_clock': Path('research/codex_manager/builds/2026-12-09_live_clock_wf/REPORT.md'),
    'refresh': Path('research/model_continuous/reliability_2026-11-29/2026-12-09_REFRESH.md'),
}
s = {k: p.read_text() for k, p in paths.items()}
checks = {
    'both_scout_scripts_use_settlements': all("research/forward_tracker/results.jsonl" in s[k] for k in ('scout233','scout235')),
    'both_use_forward_tracker_quotes': all("research/forward_tracker/log.jsonl" in s[k] for k in ('scout233','scout235')),
    'scout235_earliest_18h_and_price_grid': all(t in s['scout235'] for t in ('if lead<18: continue', 'for th in [0.0,0.03,0.06,0.10]', 'pnl=y-a-fee')),
    'scout235_naive_standard_error': 'pnl.std()/np.sqrt(len(v))' in s['scout235'],
    'tracker_selected_and_seeded': all(t in s['tracker'] for t in ('Kept when max(model_p, cal_p)', 'selected post-slate import')),
    'cbb_clock_no_matched_live_ask': 'no matched historical executable live ask' in s['cbb_clock'],
    'frozen_clock_player_prop_scope': 'pregame counting-stat per minute' in s['clock'],
    'dated_reliability_exists': 'Printed Model % reliability — December 9, 2026' in s['refresh'],
}
assert all(checks.values()), checks
out = {'checks': checks, 'sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths.values()}, 'outcomes_read': False}
Path('research/model_continuous/round_491/source_verification.json').write_text(json.dumps(out, indent=2, sort_keys=True)+'\n')
print(json.dumps(checks, indent=2))
