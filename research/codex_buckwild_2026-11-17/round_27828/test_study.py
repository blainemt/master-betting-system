import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

def test_history_and_exclusion():
    z=pd.DataFrame([{'player':1,'game':i,'date':pd.Timestamp(f'2024-01-{i:02}'),'season':20232024,'assists':i} for i in range(1,14)])
    out=m.prepare(z,{12}); assert list(out.game)==[11,13]
    assert out.loc[out.game.eq(11),'a'].iloc[0]==55
    z.loc[z.game.eq(11),'assists']=99
    assert m.prepare(z,set()).loc[lambda x:x.game.eq(11),'mu'].iloc[0]==56/12
    z.loc[z.game.eq(12),'date']=z.loc[z.game.eq(11),'date'].iloc[0]
    with pytest.raises(ValueError): m.prepare(z,set())

def test_scores_and_holm():
    z=pd.DataFrame({'player':[1,2,1,2],'game':[1,1,2,2],'season':[20232024]*4,'assists':[0,1,2,3],'mu':[.4,.7,1.,1.3]})
    result=m.calculate(z,draws=100)
    assert len(result['scores'])==4 and result['games']==2
    assert all(np.isfinite(x['difference']) and 0<=x['holm_p']<=1 for x in result['scores'])
    z.loc[0,'mu']=np.nan
    with pytest.raises(ValueError): m.calculate(z,draws=10)
