import numpy as np
import pandas as pd
import study


def test_only_prior_starts_and_same_date_excluded():
    dates = pd.date_range('2024-04-01', periods=8).strftime('%Y-%m-%d').tolist()
    games = pd.DataFrame([{'game_pk':i+1,'season':2024,'official_date':d,'game_type':'R','status':'Final'} for i,d in enumerate(dates)])
    pitchers = pd.DataFrame([{'game_pk':i+1,'player_id':8,'is_starter':1,'earnedRuns':i} for i in range(8)])
    rows,_ = study.prepare(games,pitchers)
    assert rows.iloc[0].game_pk == 6 and rows.iloc[0].mu == 2
    pitchers.loc[pitchers.game_pk==6,'earnedRuns'] = 100
    changed,_ = study.prepare(games,pitchers)
    assert changed.iloc[0].mu == 2
    games.loc[games.game_pk==7,'official_date'] = dates[5]
    rows, counts = study.prepare(games,pitchers)
    assert counts['duplicate_pitcher_date']==2
    assert not set(rows.game_pk).intersection({6,7})


def test_finite_metrics_and_holm():
    z = pd.DataFrame({'game_pk':[1,1,2,2], 'player_id':[1,2,1,2], 'season':[2024]*4,
                      'mu':[0.,1.,2.,4.], 'earnedRuns':[0,2,4,3]})
    result = study.calculate(z, draws=100)
    assert result['n_games']==2 and len(result['scores'])==4
    assert all(np.isfinite(s['difference']) and 0 <= s['holm_p'] <= 1 for s in result['scores'])
