import numpy as np
import pandas as pd
from study import prepare, probabilities

def test_probability_formula():
    p1,p2,ind,shared=probabilities([1.,0.],[2.,1.])
    assert np.allclose(ind,p1*p2)
    assert np.isclose(shared[0],1-(1+1/4)**-4-(1+2/4)**-4+(1+3/4)**-4)
    assert shared[0]>ind[0] and np.isclose(shared[1],0)

def test_history_and_pair_selection():
    rows=[]
    for week in range(1,7):
        for player, prior in [('a',1.),('b',.5),('c',.0)]:
            rows.append(dict(player_id=player,game_id=f'g{week}',team='T',season=2024,week=week,
                             season_type='REG',position='DE',def_sacks=5. if week==6 else prior))
    pairs,counts=prepare(pd.DataFrame(rows))
    assert counts['pairs']==1 and list(pairs.player_id_1)==['a'] and list(pairs.player_id_2)==['b']
    assert pairs.mu_1.iloc[0]==2 and pairs.mu_2.iloc[0]==1
    assert pairs.half_credits_1.iloc[0]==10
    duplicate=pd.concat([pd.DataFrame(rows),pd.DataFrame([rows[0]])],ignore_index=True)
    _, c=prepare(duplicate)
    assert c['duplicate_player_game_rows_removed']==2
