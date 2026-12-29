"""Reconstruct incident feature chains using only strictly pre-Nov-2 boxes."""
import json
from pathlib import Path
import sys
from itertools import groupby
ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT/'models/v2/nba'), str(ROOT/'models/v2/market')]
import numpy as np
from features import load_games
from v3_features import V3State
from models.harness import norm_name

state = V3State()
for day, games in groupby(load_games(), key=lambda g: g['date']):
    if day >= '2026-11-02':
        break
    for game in games:
        state.update(game)
pred = json.loads((ROOT/'research/codex_review_2026-11-02/evidence/prediction_nba.json').read_text())
rows = []
for name in ['Cade Cunningham', 'Desmond Bane', 'Yaxel Lendeborg']:
    p = pred['players'][norm_name(name)]
    h = state.players[p['athlete_id']]
    pos = h[-1]['position']
    role = int(np.mean([r['starter'] for r in h[-10:]]) >= .5)
    pooled = state.positions[(pos, role)]
    pooled_rate = (pooled['threes']+100*.05)/(pooled['minutes']+100)
    a = h[-60:]
    w = 2.**(-np.arange(len(a)-1, -1, -1)/7.)
    exposure = sum(ww*r['minutes'] for ww, r in zip(w, a))
    makes = sum(ww*r['threes'] for ww, r in zip(w, a))
    own_rate = makes/exposure
    shrunk_rate = (makes+150*pooled_rate)/(exposure+150)
    mins = sum(ww*r['minutes'] for ww, r in zip(w, a))/w.sum()
    rows.append(dict(player=name, available_n=len(h), position=pos, pooled_starter_role=role,
                     v3_chain_minutes=mins, weighted_own_threes_per_minute=own_rate,
                     pooled_role_threes_per_minute=pooled_rate,
                     generic_prior_fraction=150/(exposure+150),
                     shrunk_threes_per_minute=shrunk_rate,
                     mean_before_role_shrink=mins*own_rate,
                     chain_mean_after_role_shrink=mins*shrunk_rate,
                     shrink_delta_makes=mins*(shrunk_rate-own_rate),
                     frozen_final_mean=p['markets']['player_threes']['mean'],
                     saved_market_sample_n=p['markets']['player_threes'].get('sample_n'),
                     saved_player_history_n=p.get('history_n')))
(OUT/'prior_attribution.json').write_text(json.dumps(rows, indent=2)+'\n')
print(json.dumps(rows, indent=2))
