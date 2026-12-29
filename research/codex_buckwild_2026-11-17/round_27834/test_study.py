import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

p=Path(__file__).with_name('study.py')
spec=importlib.util.spec_from_file_location('study27834',p)
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def row(week,pct,game=None,player='A',team='X'):
    return dict(game_id=game or str(week),season=2024,game_type='REG',week=week,pfr_player_id=player,position='G',team=team,opponent='Y',offense_snaps=60,offense_pct=pct)

def test_previous_only_and_no_current_leak():
    data=pd.DataFrame([row(i, .95 if i%2 else .40) for i in range(1,8)])
    out,_=s.prepare(data)
    first=out.loc[out.week.eq(6)].iloc[0]
    assert first.n_prior==5 and first.k_prior==3
    weights=np.exp2(-np.arange(4,-1,-1)/4.)
    assert np.isclose(first.candidate,(1+np.dot(weights,[1,0,1,0,1]))/(2+weights.sum()))
    data.loc[data.week.eq(6),'offense_pct']=.99
    other,_=s.prepare(data)
    assert first.candidate==other.loc[other.week.eq(6),'candidate'].iloc[0]

def test_duplicate_and_share_guard():
    data=pd.DataFrame([row(i,.95) for i in range(1,7)]+[row(3,.1)])
    out,counts=s.prepare(data)
    assert counts['duplicate_player_rows']==2 and len(out)==0
    data=pd.DataFrame([row(1,95.)])
    try: s.prepare(data)
    except ValueError: pass
    else: raise AssertionError('invalid share accepted')

def test_clustered_scoring_and_holm():
    x=pd.DataFrame({'game_id':['A','A','B','B'],'pfr_player_id':['a','b','c','d'],'season':[2024]*4,'y':[1,0,1,0],'baseline':[.6,.6,.6,.6],'candidate':[.7,.5,.7,.5]})
    r=s.calculate(x,draws=200)
    assert r['n_games']==2 and r['n_appearances']==4
    assert all(v['difference']<0 and 0<=v['holm_p']<=1 for v in r['scores'])
