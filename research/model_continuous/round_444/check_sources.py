#!/usr/bin/env python3
"""Bounded input inventory; does not load or grade any settlement."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = Path(__file__).with_name('source_check.json')
coin = root / 'research/paper_trading/coinflip_log.jsonl'
reb = root / 'research/paper_trading/scale_live_rebounds_v1/decisions.jsonl'

def read(path):
    raw = path.read_bytes()
    return sha256(raw).hexdigest(), [json.loads(s) for s in raw.splitlines() if s.strip()]

coin_hash, scans = read(coin)
reb_hash, decisions = read(reb)
assert all(r.get('kind') == 'scan' for r in scans)
result = {
    'coinflip': {
        'sha256': coin_hash,
        'records': len(scans),
        'kinds': dict(Counter(r['kind'] for r in scans)),
        'flags_per_scan': [r['flags'] for r in scans],
        'in_progress_states_per_scan': [sum(v for k, v in r['states_by_league_state'].items() if k.endswith(':in')) for r in scans],
        'row_keys': sorted({k for r in scans for k in r}),
    },
    'rebounds': {
        'sha256': reb_hash,
        'records': len(decisions),
        'actions': dict(Counter(r['action'] for r in decisions)),
        'sources': dict(Counter(r['source'] for r in decisions)),
        'reasons': dict(Counter(reason for r in decisions for reason in r['reasons'])),
        'null_tickers': sum(r['ticker'] is None for r in decisions),
        'rows_with_recorded_ask_key': sum(any('ask' in k.lower() or 'quote' in k.lower() for k in r['decision_inputs']) for r in decisions),
    },
    'new_clock_snapshots_scored': 0,
    'new_clock_games_scored': 0,
    'new_clock_asks_scored': 0,
}
assert read(coin)[0] == coin_hash and read(reb)[0] == reb_hash, 'source changed'
out.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps(result, indent=2, sort_keys=True))
