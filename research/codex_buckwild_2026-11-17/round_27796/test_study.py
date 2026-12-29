import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
p=Path(__file__).with_name('study.py'); spec=importlib.util.spec_from_file_location('study',p); s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def test_week_isolation():
    x=pd.DataFrame({'season':[2022,2022,2024,2024,2024,2024], 'week':[1,2,1,1,2,2], 'mu':[1,2,1,2,1,2], 'credits':[0,1,0,1,1,0]})
    a,folds=s.forecast(x); x.loc[x.season.eq(2024)&x.week.eq(1),'credits']=[1,0]
    b,_=s.forecast(x)
    assert np.allclose(a[a.week.eq(1)].candidate,b[b.week.eq(1)].candidate)
    assert folds[0]['training_rows']==2 and folds[1]['training_rows']==4

def test_prior_and_pair_selection():
    rows=[]
    for week in range(1,8):
        for player in ('a','b'):
            rows.append(dict(season_type='REG',position='DE',player_id=player,game_id=f'g{week}',team='X',season=2023 if week<7 else 2024,week=week,def_sacks=0.5 if player=='a' else 0))
    x,counts=s.prepare(pd.DataFrame(rows))
    a=x[(x.season==2024)&(x.player_id=='a')].iloc[0]
    assert a['mu']==1 and len(x[x.season.eq(2024)])==2 and counts['duplicate_player_game_rows_removed']==0
