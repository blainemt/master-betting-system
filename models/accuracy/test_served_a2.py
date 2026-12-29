"""A2 integrity: chronological selection, clustered uncertainty, exact replay."""
import numpy as np
import pandas as pd
import pytest
from unittest.mock import patch
from models.accuracy import served_a2 as a2


def test_date_bootstrap_uses_whole_clusters_and_is_reproducible():
    dates=['a','a','b','b'];y=np.array([1,1,0,0]);before=np.full(4,.5);after=np.array([.8,.8,.2,.2])
    out=a2.bootstrap(dates,y,before,after)
    assert out==a2.bootstrap(dates,y,before,after)
    assert out['date_clusters']==2 and out['reps']==2000
    expected=np.log(.8/.5)
    assert out['improvement_ci95']==pytest.approx([expected,expected])
    assert a2.bootstrap(dates,y,before,before)['improvement_ci95']==[0.,0.]


def test_reliability_gate_uses_binomial_uncertainty_and_new_bins_fail():
    before={'reliability':[dict(bucket=4,n=100,actual=.5,gap=0.)]}
    slight={'reliability':[dict(bucket=4,n=100,actual=.5,gap=.02)]}
    large={'reliability':[dict(bucket=4,n=100,actual=.5,gap=.2)]}
    assert a2.reliability_gate(before,slight)[0]['passed']
    assert not a2.reliability_gate(before,large)[0]['passed']
    assert not a2.reliability_gate(before,{'reliability':[dict(bucket=5,n=100,actual=.5,gap=0.)]})[0]['passed']


def test_a2_test_outcomes_cannot_change_validation_selection():
    rng=np.random.default_rng(57);p=rng.uniform(.15,.85,1000)
    d=pd.DataFrame(dict(date=pd.date_range('2020-01-01',periods=1000).strftime('%Y-%m-%d'),p=p,raw=p,market_p=.3+.4*p,y=rng.binomial(1,p)))
    first=a2.experiment(d);cut=first['split']['test']['dates'][0]
    altered=d.copy();ix=altered.date>=cut;altered.loc[ix,'y']=1-altered.loc[ix,'y']
    second=a2.experiment(altered)
    assert first['chosen']==second['chosen']
    assert first['parameters']==second['parameters']
    for name in first['candidates']:
        assert first['candidates'][name]['validation']==second['candidates'][name]['validation']
    assert not first['shipped'] and not second['shipped']


def test_adjust_c1_identity_is_not_raw_input_equivalence():
    d=pd.DataFrame(dict(market=['player_points'],C1=[.8],raw=[.6],market_p=[.5]))
    with patch.object(a2.runtime,'_load',return_value={'markets':{}}):
        actual,_=a2.adjust_rows(d,'nhl','raw');counterfactual,_=a2.adjust_rows(d,'nhl','C1')
    assert actual[0]==.6 and counterfactual[0]==.8


def test_empirical_replay_rejects_obsolete_probability_arrays():
    d=pd.DataFrame(dict(market=['player_points']))
    out,meta=a2.oof_replay(d,'nba','points',{'chosen':'v3_glm_empirical'})
    assert out.empty
    assert meta['sources']==[] and 'older NB arrays rejected' in meta['reason']


def test_replay_only_joins_exact_strikes_dates_targets_and_prior_features(tmp_path,monkeypatch):
    art=tmp_path/'models/v2/nfl/artifacts/p0';art.mkdir(parents=True)
    f=pd.DataFrame(dict(market=['player_receptions']*3,game_id=['g1','g2','g3'],player_id=['p1','p2','p3'],date=['2025-01-01']*3,
                        features_asof=['2024-12-31','2024-12-31','2025-01-01'],line=[2.5]*3,fixed_line=[4.5]*3))
    f.to_pickle(art/'features.pkl.gz')
    for suffix in ['cv','chosen_holdout']:
        np.savez(art/f'player_receptions_{suffix}.npz',id=['g1:p1','g2:p2','g3:p3'],date=['2025-01-01']*3,p=[[.6,.3],[.7,.4],[.8,.5]],target=[3,4,5])
    d=pd.DataFrame(dict(market=['player_receptions']*5,gid=['g1','g1','g1','g2','g3'],pid=['p1','p1','p1','p2','p3'],
                        date=['2025-01-01','2025-01-01','2025-01-02','2025-01-01','2025-01-01'],line=[2.5,3.5,4.5,2.5,2.5],actual=[3,3,3,999,5]))
    monkeypatch.setattr(a2,'ROOT',tmp_path)
    out,_=a2.oof_replay(d,'nfl','receptions',{'chosen':'chosen'})
    assert len(out)==1 and out.iloc[0].raw==.6 and out.iloc[0].line==2.5
