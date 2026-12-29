#!/usr/bin/env python3
"""Invented inputs only; exercise real-ticket loader key and gate summary."""
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts.real_kalshi_leg_loader import game_of
from scripts.daily_model_reliability_20261115 import gate_pass_table

P = {'leg_prob': {'nba|prop': {'w': .5}}}  # invented parameter, not current/fitted

def case(tickers, override=None):
    rows = []
    for i, ticker in enumerate(tickers):
        rows.append({'source':'real_kalshi', 'league':'nba', 'key':('R-JSONL',ticker,'yes'),
            'gate_placed_at':'2026-11-15T12:00:00-08:00', 'gate_start_utc':'2026-11-16T04:00:00Z',
            'gate_game_day':'2026-11-15', 'gate_in_game':False, 'p':.8, 'gate_ask':.4,
            'y':1-i, 'game':override if override else game_of(ticker)})
    result = gate_pass_table(rows, P, draws=2000, seed=929)
    return {'fixture_physical_games': 1 if override or tickers[1].startswith('KXNBAPTS-26NOV15NYKBOS') else 2,
            'game_keys':[r['game'] for r in rows], 'all':next(r for r in result['rows'] if r['selection']=='all'),
            'pass':next(r for r in result['rows'] if r['selection']=='pass'), 'exclusions':result['exclusions']}

same = ['KXNBAPTS-26NOV15NYKBOSPLAYERA-20','KXNBAPTS-26NOV15NYKBOSPLAYERB-20']
different = [same[0], 'KXNBAPTS-26NOV15LALGSWPLAYERC-20']
cases = {'same_physical_game_loader_keys': case(same), 'same_physical_game_verified_key': case(same,'fictional-game-1'),
         'different_physical_games':case(different)}
for sel in ('all','pass'):
    assert cases['same_physical_game_loader_keys'][sel]['games']==2
    assert cases['same_physical_game_loader_keys'][sel]['ev_ci95'] is not None
    assert cases['same_physical_game_verified_key'][sel]['games']==1
    assert cases['same_physical_game_verified_key'][sel]['ev_ci95'] is None
    assert cases['different_physical_games'][sel]['games']==2
    assert cases['different_physical_games'][sel]['ev_ci95'] is not None
out = {'scope':'invented rows and parameters only; no data files, outcomes, or API calls',
       'cases':cases}
(Path(__file__).parent/'cluster_check.json').write_text(json.dumps(out, indent=2)+'\n')
print(json.dumps(out, indent=2))
