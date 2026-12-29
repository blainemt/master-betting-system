"""Synthetic-only test of score_look.py (never reads real outcomes)."""
import numpy as np, pandas as pd, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_look as S


def fake(n_games, yes_hit, seed=0):
    rng = np.random.default_rng(seed); rows = []
    for g in range(n_games):
        for i in range(8):
            side = 'yes' if i < 4 else 'no'
            rows.append(dict(league='nfl', day='2026-12-06', event_id=f'g{g}', side=side, family='player_rec_other' if i % 2 else 'player_rush_yds',
                             ask=.75, model_p_raw=.87, y=int(rng.random() < (yes_hit if side == 'yes' else .75))))
    return pd.DataFrame(rows)


def test_verdicts_and_cells():
    r = S.score(fake(14, .5), ['2026-12-06']); assert r['verdict'] == 'INSUFFICIENT_GAMES' and r['primary_yes_p80']['games'] == 14
    r = S.score(fake(30, .4), ['2026-12-06']); assert r['verdict'] == 'KEEP_RULE_YES_BELOW_ASK' and r['primary_yes_p80']['hit_minus_ask_ci'][1] < 0
    r = S.score(fake(30, .75), ['2026-12-06']); assert r['verdict'] == 'NO_RULE_CI_INCLUDES_0'
    r = S.score(fake(30, 1.0), ['2026-12-06']); assert r['verdict'] == 'NO_RULE_EDGE_CLAIMED'
    assert S.score(fake(3, .5), ['2026-12-09'])['verdict'] == 'NO_DATA'
    assert r['descriptive']['yes|player_rush_yds']['n'] > 0 and r['descriptive']['no|other']['n'] > 0
    a = S.score(fake(30, .4), ['2026-12-06']); b = S.score(fake(30, .4), ['2026-12-06']); assert a == b  # deterministic
