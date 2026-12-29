import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
p=Path(__file__).with_name('study.py'); spec=importlib.util.spec_from_file_location('study27826',p); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

def test_rolling_history_is_prior_only():
    base=m.load_previous()
    games=pd.DataFrame([dict(game_pk=i,season=2024,official_date=f'2024-04-{i:02}',game_type='R',status='Final') for i in range(1,8)])
    pit=pd.DataFrame([dict(game_pk=i,player_id=7,is_starter=1,earnedRuns=2,homeRuns=i) for i in range(1,8)])
    x,_=m.prepare(base,games,pit)
    row=x.loc[x.game_pk.eq(6)].iloc[0]
    assert row.mu==3 and row.n_prior==5
    pit.loc[pit.game_pk.eq(6),'homeRuns']=99
    y,_=m.prepare(base,games,pit)
    assert y.loc[y.game_pk.eq(6),'mu'].iloc[0]==3

def test_invalid_input_and_holm():
    z=pd.DataFrame({'game_pk':[1,1,2,2], 'player_id':[1,2,1,2], 'season':[2024]*4,'mu':[1.,2.,1.,2.], 'home_runs':[0,1,2,3]})
    out=m.calculate(z,draws=100)
    assert len(out['scores'])==4
    assert all(0<=s['holm_p']<=1 and np.isfinite(s['difference']) for s in out['scores'])
    z.loc[0,'mu']=float('nan')
    with pytest.raises(ValueError): m.calculate(z,draws=5)
