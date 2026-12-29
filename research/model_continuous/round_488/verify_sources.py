#!/usr/bin/env python3
"""Verify documented source limitations without reading any grades or outcomes."""
from pathlib import Path
import hashlib, json
import pyarrow.parquet as pq
R = Path(__file__).resolve().parents[3]
paths = {
    'scout_script': 'research/web_scout/scout225_cbb_gametype_cushions.py',
    'cbb_audit': 'research/cbb/build_report.py',
    'forward_logger': 'research/forward_tracker/logger.py',
    'family_rule': 'research/codex_manager/look_ledger/RULES.md',
    'prior_report': 'research/model_continuous/round_487/REPORT.md',
    'reliability_refresh': 'research/model_continuous/reliability_2026-11-29/2026-12-08_REFRESH.md',
}
texts = {k:(R / p).read_text() for k,p in paths.items()}
schema = pq.ParquetFile(R / 'data/cbb/closing_lines.parquet').schema_arrow.names
checks = {
 'scout_uses_current_final_games': "g=g[g.final==True]" in texts['scout_script'],
 'scout_uses_retrospective_close': "data/cbb/closing_lines.parquet" in texts['scout_script'],
 'closing_has_fetch_time_not_odds_observation_time': 'fetched_at' in schema and not ({'observed_at','quote_time','last_update'} & set(schema)),
 'close_report_disclaims_tradable_time': 'cannot prove their last tradable timestamp' in texts['cbb_audit'],
 'tracker_handles_cbb_spreads': "'KXNCAAMBSPREAD'" in texts['forward_logger'] and "'synthetic_alt_spread'" in texts['forward_logger'],
 'tracker_output_has_no_book_main_spread': "home_spread" not in texts['forward_logger'] and "away_spread" not in texts['forward_logger'],
 'look_cap_applies_across_windows': 'across ALL sample windows' in texts['family_rule'],
 'prior_audit_reports_overlap': '193 were repeats and 14 were newly scored' in texts['prior_report'],
 'daily_refresh_exists': bool(texts['reliability_refresh'].strip()),
}
assert all(checks.values()), checks
result={'checks':checks,'closing_schema':schema,'source_sha256':{paths[k]:hashlib.sha256((R/p).read_bytes()).hexdigest() for k,p in paths.items()}}
print(json.dumps(result, indent=2, sort_keys=True))
