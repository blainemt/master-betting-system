import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)


def test_prior_only_and_game_exclusions():
    rows=[]
    for i in range(8):
        for team,opp,score,other in [(1,2,50+i,60+i),(2,1,60+i,50+i)]:
            rows.append(dict(game_id=100+i,season=2023,season_type=2,game_date=f'2023-01-{i+1:02}',team_id=team,opponent_team_id=opp,team_score=score,opponent_team_score=other,field_goals_attempted=60,free_throws_attempted=20,offensive_rebounds=10,turnovers=12))
    d,_=s.prepare(pd.DataFrame(rows))
    row=d[(d.game_id==105)&(d.team_id==1)].iloc[0]
    assert row.own_score==52 and row.opp_allowed==52
    assert abs(row.own_pace-70.8)<1e-9
    rows[-1]['team_score']=99
    d,_=s.prepare(pd.DataFrame(rows))
    assert 107 not in set(d.game_id)


def test_clustered_scoring_and_holm():
    d=pd.DataFrame({'game_id':[1,1,2,2,3,3], 'team_id':[1,2]*3, 'season':[2025]*6,'y':[1,0,1,0,1,0], 'baseline':[.5]*6,'candidate':[.6,.4]*3,'train_n':[40]*6})
    out=s.calculate(d,draws=100)
    assert out['games']==3 and out['rows']==6
    assert all(np.isfinite(x['difference']) and 0<=x['holm_p']<=1 for x in out['scores'])
    assert all(x['difference']<0 for x in out['scores'])
