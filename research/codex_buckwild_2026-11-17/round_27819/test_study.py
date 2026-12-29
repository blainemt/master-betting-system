import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def example():
    r=np.random.default_rng(4); mu=r.uniform(.2,3,800)
    return pd.DataFrame({'season':[2024]*600+[2025]*200,'game':np.arange(800)//4,'player':np.arange(800)%50,'baseline_mu':mu,'strikeouts':r.poisson(mu)})

def test_predictions_train_only_and_no_test_outcome_leak():
    d=example(); a=d[d.season==2024]; b=d[d.season==2025].copy()
    q,c=s.predict(a,b,1); b['strikeouts']=100
    q2,c2=s.predict(a,b,1)
    assert np.allclose(q,q2) and c==c2 and np.all((q>0)&(q<1))

def test_insufficient_training_stops():
    d=example()
    with pytest.raises(ValueError): s.predict(d.iloc[:400],d.iloc[600:],1)
    d.loc[:599,'strikeouts']=0
    with pytest.raises(ValueError): s.predict(d.iloc[:600],d.iloc[600:],1)

def test_scoring_and_finite_adjustment():
    r=s.calculate(example(),draws=100)
    assert r['n_train']==600 and r['n_test']==200 and r['n_games']==50
    assert len(r['scores'])==4
    assert all(np.isfinite(x['difference']) and 0<=x['holm_p']<=1 for x in r['scores'])
