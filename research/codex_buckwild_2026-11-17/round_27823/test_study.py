import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)

def test_history_excludes_current_and_same_game():
    d=pd.date_range('2022-10-01',periods=21,tz='UTC')
    x=pd.DataFrame({'player':[1]*21,'game':range(21),'date':d,'season':[20222023]*20+[20232024], 'goals':[0]*20+[9],'shots':[1]*20+[9]})
    z=study.make_rows(x,set())
    assert len(z)==1 and z.iloc[0].g==0 and z.iloc[0].s==20
    assert study.make_rows(x,{20}).empty

def test_score_and_cluster():
    z=pd.DataFrame({'n':[10,10,10], 'g':[2,2,1], 's':[20,20,15], 'goals':[0,1,1], 'game':[1,1,2], 'player':[1,2,3], 'season':[20232024]*3})
    a=study.metrics(z,draws=100)
    assert a['n_games']==2 and a['hit_rate']==pytest.approx(2/3)
    assert len(a['scores'])==2 and all(0<=q['holm_p']<=1 for q in a['scores'])

def test_invalid_goals_exceed_shots():
    ids=list(range(1,51)); records={(i,s):{'data':{'seasonId':s,'gameTypeId':2,'gameLog':[]}} for i in ids for s in study.SEASONS}
    records[(1,20222023)]['data']['gameLog']=[{'gameId':2022020001,'gameDate':'2022-10-01','goals':2,'shots':1}]*20
    with pytest.raises(ValueError): study.validate_logs(ids,records)

def test_probability_comparison_equal_when_observed_rate_prior():
    z=pd.DataFrame({'n':[10,10], 'g':[2,2], 's':[20,20], 'goals':[0,1], 'game':[1,2], 'player':[1,2], 'season':[20232024]*2})
    a=study.metrics(z,draws=100)
    assert all(abs(v['difference'])<1e-14 for v in a['scores'])
