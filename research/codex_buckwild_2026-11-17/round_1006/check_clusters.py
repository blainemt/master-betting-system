#!/usr/bin/env python3
"""Exercise the disabled paper gate with invented rows only; writes local fixtures."""
import gzip
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
alt = types.ModuleType('engine.alt_ladder')
alt.cal_prob = lambda p, ask, sport, typ, params: p
fee = types.ModuleType('research.live_snipe.preplacement_check')
fee.kalshi_taker_fee = lambda ask, n: 0.02
sys.modules['engine.alt_ladder'] = alt
sys.modules['research.live_snipe.preplacement_check'] = fee
gate = types.ModuleType('scripts.placer_gate')
gate.MARGIN = .01
sys.modules['scripts.placer_gate'] = gate
from scripts.paper_gate_reliability import paper_gate_table

base = Path(__file__).resolve().parent / 'fixtures'
tickers = ['KXNBAPTS-26NOV15NYKBOSPLAYERA-20', 'KXNBAPTS-26NOV15NYKBOSPLAYERB-20']
def run(name, tickers, event_ids):
    folder = base / name / '2026-11-15'
    folder.mkdir(parents=True, exist_ok=True)
    rows = [dict(ticker=t, side='yes', grade='win', model_p=.7, ask=.4, league='nba') for t in tickers]
    candidates = [dict(ticker=t, side='yes', event_id=e) for t,e in zip(tickers,event_ids) if e is not None]
    with gzip.open(folder / 'leg_grades_test.json.gz', 'wt') as f:
        json.dump(rows, f)
    (folder / 'candidates.json').write_text(json.dumps({'candidates_included': candidates}))
    result = paper_gate_table(folder.parent, {'synthetic': True}, draws=100, seed=933)
    row = next(x for x in result['rows'] if x['selection'] == 'all')
    return {'physical_games_known_by_fixture': len(set(e for e in event_ids if e)) if all(event_ids) else 1,
            'reported_games': row['games'], 'n': row['n'], 'ev_ci95': row['ev_ci95'],
            'fallback_count': result['exclusions'].get('fallback_event_id', 0)}

cases = {
    'same_game_fallback': run('fallback', tickers, [None, None]),
    'same_game_explicit': run('same', tickers, ['NYK-BOS', 'NYK-BOS']),
    'different_games_explicit': run('different', tickers, ['NYK-BOS', 'LAL-GSW']),
    'same_game_player_specific_event_ids': run('player_ids', tickers, ['26NOV15NYKBOSPLAYERA', '26NOV15NYKBOSPLAYERB']),
}
assert cases['same_game_fallback']['reported_games'] == 2
assert cases['same_game_fallback']['ev_ci95'] is not None
assert cases['same_game_explicit']['reported_games'] == 1
assert cases['same_game_explicit']['ev_ci95'] is None
assert cases['different_games_explicit']['reported_games'] == 2
assert cases['same_game_player_specific_event_ids']['reported_games'] == 2
cases['same_game_player_specific_event_ids']['physical_games_known_by_fixture'] = 1
out = {'source': 'fabricated data only; no real outcomes', 'cases': cases}
(Path(__file__).resolve().parent / 'cluster_check.json').write_text(json.dumps(out, indent=2) + '\n')
print(json.dumps(out, indent=2))
