"""Research integrity tests; cache-independent, no network or production writes."""
import numpy as np
import pandas as pd
import pytest
from models.nhl_situ import analysis as A
from models.nhl_situ.bootstrap import sums_draws, corr_from_sums, tail
from models.nhl_situ.round2 import metrics, calibration


def test_cluster_draws_keep_whole_games():
    values=np.array([[1,2],[1,3],[1,5],[1,7]])
    draws=sums_draws(values,['a','a','b','b'],np.random.default_rng(12),100)
    assert set(draws[:,0])=={4}
    assert set(draws[:,1]) <= {10,17,24}


def test_correlation_sufficient_statistics_match_numpy():
    x=np.array([1.,2,4,7]);y=np.array([0.,1,0,1])
    v=np.c_[np.ones(len(x)),x,y,x*x,y*y,x*y]
    assert corr_from_sums(v.sum(axis=0)[None])[0]==pytest.approx(np.corrcoef(x,y)[0,1])
    assert tail(np.array([.4,.5,.6]),.5)==.25


def test_full_probability_buckets_account_for_boundaries():
    p=np.array([0,.1,.2,.3,.4,.5,.6,.7,.8,.9,1.]);y=(p>.4).astype(float)
    m=metrics(p,y)
    assert sum(b['n'] for b in m['bins'])==len(y)
    assert m['brier']==pytest.approx(np.mean((p-y)**2))
    assert np.isfinite(m['logloss'])


def test_bh_keeps_unavailable_hypotheses():
    q=A.bh({'signal':.01,'missing':1.,'null':.7})
    assert q['signal']==pytest.approx(.03)
    assert q['missing']==1


def test_calibration_parameters_ignore_confirmatory_labels(monkeypatch):
    monkeypatch.setattr(A,'B',50)
    n=120
    p=np.tile(np.linspace(.15,.85,n),3)
    y=(np.arange(3*n)%3==0).astype(int)
    d=pd.DataFrame(dict(p=p,y=y,season=np.repeat([2023,2024,2025],n),date=np.repeat(['2023-12-01','2024-12-01','2025-12-01'],n),gid=np.repeat(np.arange(3*n//4),4)))
    a=calibration(d,'p');d.loc[d.season>=2025,'y']=1-d.loc[d.season>=2025,'y'];b=calibration(d,'p')
    assert a['kind']==b['kind']
    for k in ('coef','intercept','x','y'):
        if k in a:assert a[k]==b[k]
    assert a['train_max_date']<a['test_min_date']


def test_live_providers_are_excluded_case_insensitively(tmp_path,monkeypatch):
    import gzip,json
    from models.nhl_situ import markets as M
    folder=tmp_path/'nhl_espn';folder.mkdir()
    odds=[dict(provider=dict(name=name)) for name in ['Book','Live Odds','LIVE ODDS','live odds']]
    with gzip.open(folder/'x.json.gz','wt') as f:json.dump(dict(events=[dict(id='g',date='2024-01-01',teams=dict(home=dict(name='Home'),away=dict(name='Away')),odds=odds)]),f)
    monkeypatch.setattr(M,'RAW',str(tmp_path))
    rows=M.provider_rows()
    assert set(rows.provider)=={'Book'}
    assert len(rows)==2


def test_paper_rule_uses_only_top_signed_tercile(monkeypatch):
    monkeypatch.setattr(A,'B',30)
    n=103
    df=pd.DataFrame(dict(y=np.ones(n),dpos=np.full(n,2.),dneg=np.full(n,2.),season=[2023]*100+[2025]*3,cl=np.arange(n)))
    s=pd.Series(list(range(100))+[0,50,100],dtype=float)
    paper=A.paper_factor(df,s)
    assert paper['all']['n']==1
    assert paper['all']['hit']==1


def test_served_replay_uses_retained_exact_strikes_without_final_bundle(tmp_path):
    from models.nhl_situ.served_oof import load
    folder=tmp_path/'models/v2/nhl/artifacts/v3';folder.mkdir(parents=True)
    for suffix,year in [('cv',2024),('holdout',2025)]:
        payload={'f_id':np.array([f'{year}020001:10']),'f_date':np.array([f'{year}-10-01']),'f_p':np.array([[.99,.6,.2]]),'f_target':np.array([1])}
        np.savez(folder/f'player_points_{suffix}.npz',**payload)
    keys=pd.DataFrame(dict(gid=['2024020001','2025020001','2025020001'],pid=['10']*3,line=[.5,1.5,2.5]))
    d=load(tmp_path,'player_points','f',keys)
    assert d.p.tolist()==[.6,.2]
    assert d.line.tolist()==[.5,1.5]
    assert d.y.tolist()==[1,0]
