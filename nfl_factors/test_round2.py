"""Offline guard tests for the preregistered research harness."""
import numpy as np
import pandas as pd
from nfl_factors.round2 import registry, score, reliable, evaluate, MARKETS


def test_unavailable_tests_remain_in_family():
    tests=registry()
    assert len(tests)==22
    assert len(tests)==len(set(tests))
    assert sum(f=='CAL_PRODUCTION' for _,f in tests)==3
    assert sum(f=='ROUTE_PARTICIPATION' for _,f in tests)==2


def test_reliability_rejects_degradation_despite_better_aggregate():
    a={'ece':.1,'reliability':[{'lower':.5,'n':200,'pred':.55,'hit':.55}]}
    b={'ece':.09,'reliability':[{'lower':.5,'n':200,'pred':.59,'hit':.55}]}
    assert not reliable(a,b)


def test_metrics_and_buckets_cover_each_observation():
    y=np.array([0,1,1]);p=np.array([.2,.6,.8])
    s=score(y,p)
    assert np.isclose(s['brier'],np.mean((y-p)**2))
    assert np.isclose(s['logloss'],-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
    assert sum(z['n'] for z in s['reliability'])==len(y)


def test_confirmation_fit_excludes_future_and_push_rows():
    # Future outcomes must not affect the earlier fit or confirmation scores.
    rng=np.random.default_rng(17);n=1500
    d=pd.DataFrame({'season':np.repeat([2023,2024,2025],500),'gid':[str(i//5) for i in range(n)],'market':MARKETS[0],'actual':rng.integers(0,2,n),'line':.5,'market_p':.5,'AIR_SHARE':rng.normal(size=n),'over':1.91,'under':1.91})
    d['y']=(d.actual>d.line).astype(int)
    a=evaluate(d,'AIR_SHARE',2024)
    d.loc[d.season==2025,'y']=1-d.loc[d.season==2025,'y']
    b=evaluate(d,'AIR_SHARE',2024)
    assert a==b
    assert a['n_train']==500
    d['actual']=d.actual.astype(float)
    d.loc[0,'actual']=.5
    assert evaluate(d,'AIR_SHARE',2024)['status']=='insufficient'


def test_calibration_join_rejects_quote_day_and_ambiguous_rows(monkeypatch):
    from nfl_factors.round2 import calibration_rows
    base=pd.DataFrame([dict(gid='a',pid='p',market=MARKETS[0],line=.5,cutoff='2025-09-01'),dict(gid='b',pid='p',market=MARKETS[0],line=.5,cutoff='2025-09-01'),dict(gid='c',pid='p',market=MARKETS[0],line=.5,cutoff='2025-09-01')])
    cache=base.drop(columns='cutoff').assign(modal=True,C1=.6,asof='2025-08-31',team_asof='2025-08-31')
    cache.loc[1,'asof']='2025-09-01'
    cache=pd.concat([cache,cache.iloc[[2]]],ignore_index=True)
    monkeypatch.setattr(pd,'read_pickle',lambda _:cache)
    assert calibration_rows(base,MARKETS[0]).gid.tolist()==['a']
