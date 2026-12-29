#!/usr/bin/env python3
"""Outcome-blind inventory of the specifically checked SCH-P04 sources."""
import collections
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).with_name('source_audit.json')
paths = {
    'archive': ROOT / 'research/strategy_lab/c1_rfq_quotes.json',
    'safe_log': ROOT / 'research/bankroll_scaling/safe_leg_requote_log.jsonl',
    'previous_script': ROOT / 'research/strategy_lab/exp6_markup_curve.py',
    'previous_result': ROOT / 'research/strategy_lab/exp6_results.json',
    'collector': ROOT / 'research/strategy_lab/rfq_collect.py',
}
def metadata(p):
    content = p.read_bytes()
    return {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest(),
            'mtime_utc': datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()}

archive = json.loads(paths['archive'].read_text())
logs = [json.loads(line) for line in paths['safe_log'].read_text().splitlines() if line.strip()]
sets = [s for line in logs for s in line.get('sets', []) if isinstance(s, dict)]
dates = [r['date'] for r in archive if r.get('date')]
legrows = [r for r in archive if isinstance(r.get('legs'), dict)]
audit = {
    'prereg_utc_minute': '2026-11-29T06:17Z',
    'files': {k: metadata(v) for k, v in paths.items()},
    'archive': {'rows': len(archive), 'with_date': len(dates),
                'first_date': min(dates), 'last_date': max(dates),
                'unique_dates': len(set(dates)), 'with_leg_metadata': len(legrows),
                'with_timestamp_field': sum(any(k in r for k in ('timestamp', 'ts', 'ts_pt', 'quote_timestamp', 'created_time')) for r in archive),
                'with_filled_ratio_field_populated': sum(r.get('ratio_filled') is not None for r in archive),
                'with_best_quote_ratio_field_populated': sum(r.get('best_quote_ratio') is not None for r in archive)},
    'safe_log': {'entries': len(logs), 'nested_sets': len(sets),
                 'entry_timestamps': [r.get('ts_pt') for r in logs],
                 'set_keys': dict(collections.Counter(','.join(sorted(s)) for s in sets))},
    'limits': ['Inventory only: no quote-payout outcomes were scored.',
               'File modification times do not prove original quote receipt or forecast issuance.',
               'Top-level timestamp-field inventory does not exclude timestamps in source files.',
               'No complete repository-wide search for independent sealed forecasts was performed.'],
}
OUT.write_text(json.dumps(audit, indent=2, sort_keys=True) + '\n')
print(json.dumps(audit, indent=2, sort_keys=True))
