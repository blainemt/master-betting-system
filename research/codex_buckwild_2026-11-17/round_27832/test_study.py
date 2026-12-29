import importlib.util
from pathlib import Path
import pandas as pd
import numpy as np

spec=importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def make_rows():
    rows=[]
    for i in range(13):
        for team,opp in [(1,2),(2,1)]:
            rows.append(dict(game_id=100+i,season=2023,season_type=2,game_date=f'2023-01-{i+1:02}',team_id=team,opponent_team_id=opp,team_score=60+team,opponent_team_score=60+opp,field_goals_attempted=60,free_throws_attempted=20,offensive_rebounds=10,turnovers=10+i if team==1 else 12,steals=3+i if team==2 else 4))
    return rows


def test_previous_only_and_matchup():
    rows=make_rows()
    before,_=s.prepare(pd.DataFrame(rows))
    a=before[(before.game_id==110)&(before.team_id==1)].iloc[0]
    rows[20]['turnovers']=500
    rows[21]['steals']=400
    after,_=s.prepare(pd.DataFrame(rows))
    b=after[(after.game_id==110)&(after.team_id==1)].iloc[0]
    assert a.prior_turnover == b.prior_turnover and a.opp_steal == b.opp_steal
    assert np.isclose(a.interaction, a.prior_turnover*a.opp_steal)
    assert before.groupby('game_id').size().eq(2).all()


def test_invalid_steals_removes_game():
    rows=make_rows()
    rows[0]['steals']=None
    d, counts=s.prepare(pd.DataFrame(rows))
    assert counts['invalid_steal_games']==1 and 100 not in set(d.game_id)


def test_cluster_holm():
    d=pd.DataFrame({'game_id':[1,1,2,2,3,3], 'team_id':[1,2]*3, 'season':[2025]*6, 'y':[1,0]*3, 'baseline':[.5]*6, 'candidate':[.6,.4]*3, 'train_n':[40]*6})
    res=s.base.calculate(d,draws=100,seed=27832)
    assert res['games']==3 and all(x['difference']<0 and 0<=x['holm_p']<=1 for x in res['scores'])

if __name__=='__main__':
    test_previous_only_and_matchup()
    test_invalid_steals_removes_game()
    test_cluster_holm()
    print('3 synthetic tests passed')
