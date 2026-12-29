import numpy as np
import pandas as pd
import study


def game(k, date, season=2024):
    return {'game_pk': k, 'season':season, 'official_date':date, 'game_type':'R', 'status':'Final'}


def bat(k, strikeouts, player=42):
    return {'game_pk':k, 'player_id':player, 'starter':1, 'plateAppearances':4, 'strikeOuts':strikeouts}


def test_prior_only_and_weights():
    games = pd.DataFrame([game(k, f'2024-04-{k:02d}') for k in range(1,8)])
    batters = pd.DataFrame([bat(k, v) for k,v in enumerate([0,0,0,0,4,3,1],1)])
    z,_ = study.prepare(games,batters)
    first = z.loc[z.game.eq(6)].iloc[0]
    assert first.baseline_mu == .8
    weights=np.exp2(-np.arange(5)/4)
    assert np.isclose(first.candidate_mu, 4*weights[0]/weights.sum())
    batters.loc[batters.game_pk.eq(6),'strikeOuts'] = 0
    new,_ = study.prepare(games,batters)
    assert new.loc[new.game.eq(6),'candidate_mu'].iloc[0] == first.candidate_mu


def test_duplicate_same_day_removed():
    games = pd.DataFrame([game(k, f'2024-04-{k:02d}') for k in range(1,6)] + [game(6,'2024-04-06'), game(7,'2024-04-06'), game(8,'2024-04-07')])
    z, counts = study.prepare(games, pd.DataFrame([bat(k, 1) for k in range(1,9)]))
    assert counts['duplicate_batter_date_rows_removed'] == 2
    assert z.game.tolist() == [8]
    assert z.baseline_mu.tolist() == [1.0]


def test_holm_and_zero_mean():
    assert np.allclose(study.holm([.01,.04,.03,.2]), [.04,.09,.09,.2])
    z = pd.DataFrame({'game':[1,2], 'player':[1,2], 'season':[2024,2025], 'strikeouts':[0,1], 'baseline_mu':[0,1], 'candidate_mu':[0,1]})
    out = study.calculate(z, draws=100)
    assert len(out['scores']) == 4
    assert all(np.isfinite(s['candidate']) for s in out['scores'])
    assert all(s['difference'] == 0 for s in out['scores'])
