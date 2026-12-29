#!/usr/bin/env python3
"""Non-outcome checks only; never opens receipts, datasets, prices or settlement."""
from datetime import date, timedelta
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
r136 = (root / 'round_136' / 'PREREG.md').read_text()
r141 = (root / 'round_141' / 'PREREG.md').read_text()
checks = {
    'r136_window_literal': 'Dec 1–14 2026 ET' in r136,
    'r136_one_capture_per_date': 'at most one capture per calendar date' in r136,
    'r136_discovery_minimum_literal': '>=15 PT dates' in r136,
    'r136_descriptive_ci_minimum_literal': '>=10 dates' in r136,
    'r136_seal_literal': 'Jan 5 2027 noon PT' in r136,
    'r141_seal_literal': 'Dec 4 noon PT' in r141,
    'r141_reject_stale_rule_literal': 'Reject stale' in r141,
    'r141_cannot_reach_gate_in_one_date': 'single pregame snapshot' in r141 and '10 dates' in r141,
}
if not all(checks.values()):
    raise SystemExit('Protocol text mismatch; stop without inference: ' + json.dumps(checks))
start, end = date(2026, 12, 1), date(2026, 12, 14)
dates = [(start + timedelta(days=i)).isoformat() for i in range((end-start).days+1)]
result = {
    'checks': checks,
    'r136_maximum_target_dates': len(dates),
    'r136_maximum_pt_dates': len(dates),
    'r136_discovery_minimum_pt_dates': 15,
    'r136_date_gate_reachable': len(dates) >= 15,
    'r136_separate_descriptive_ci_minimum_dates': 10,
    'r136_description': 'Dec 1 capture can be Nov 30 PT; Dec 2–14 captures occur on their respective PT dates.',
    'r141_maximum_pt_dates': 1,
    'r141_inference_minimum_dates': 10,
    'gross_break_even': {'750x': 1/750, '1000x': 1/1000},
    'economic_tests_scored': 0,
    'new_economic_cohorts_opened': 0,
}
print(json.dumps(result, indent=2, sort_keys=True))
