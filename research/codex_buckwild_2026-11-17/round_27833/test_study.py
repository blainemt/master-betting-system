import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def make_rows():
    rows=[]
    for i in range(13):
        for team, opp in [(1,2),(2,1)]:
            rows.append(dict(game_id=100+i,season=2023,season_type=2,game_date=f'2023-01-{i+1:02}',team_id=team,opponent_team_id=opp,team_score=60+team,opponent_team_score=60+opp,field_goals_attempted=60,free_throws_attempted=20,offensive_rebounds=10,turnovers=10,three_point_field_goals_attempted=10+i if team==1 else 20,fouls=5+i if team==2 else 10))
    return rows


def test_strict_prior_and_opponent_match():
    rows = make_rows()
    before, _ = s.prepare(pd.DataFrame(rows))
    a = before[(before.game_id==110)&(before.team_id==1)].iloc[0]
    rows[20]['three_point_field_goals_attempted'] = 55
    rows[21]['fouls'] = 99
    after, _ = s.prepare(pd.DataFrame(rows))
    b = after[(after.game_id==110)&(after.team_id==1)].iloc[0]
    assert a.prior_three_share == b.prior_three_share and a.opp_foul_rate == b.opp_foul_rate
    assert np.isclose(a.opp_foul_rate, np.mean([(5+i)/68.8 for i in range(5,10)]))
    assert np.isclose(a.interaction, a.prior_three_share * a.opp_foul_rate)
    assert before.groupby('game_id').size().eq(2).all()


def test_invalid_game_excluded():
    rows = make_rows()
    rows[0]['three_point_field_goals_attempted'] = 61
    d, counts = s.prepare(pd.DataFrame(rows))
    assert counts['invalid_three_or_foul_games'] == 1 and 100 not in set(d.game_id)


def test_game_cluster_and_holm():
    d = pd.DataFrame({'game_id':[1,1,2,2,3,3],'team_id':[1,2]*3,'season':[2025]*6,'y':[1,0]*3,'baseline':[.5]*6,'candidate':[.6,.4]*3,'train_n':[40]*6})
    result = s.base.calculate(d, draws=100, seed=27833)
    assert result['games']==3 and all(x['difference']<0 and 0<=x['holm_p']<=1 for x in result['scores'])
