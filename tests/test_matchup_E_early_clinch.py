import copy
import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from engine.matchup.early_clinch import Profile,describe,crossing,rank_score,enabled

def rows():
    return [dict(date=f'2026-01-{i:02d}',full=10+i,cp=[i,5+i,8+i],path=[[0,0],[12,i],[24,5+i],[36,8+i],[48,10+i]],minutes=30+i%2,starter=1) for i in range(1,11)]

def test_future_and_same_pt_day_cannot_change_profile():
    h=rows();a=Profile(h,h,'2026-01-11',3,12).predict(15.5,'over')
    future=[dict(h[-1],date='2026-01-11',full=10000),dict(h[-1],date='2026-01-12',full=-10000)]
    b=Profile(h+future,h+future,'2026-01-11',3,12).predict(15.5,'over')
    assert a==b
    assert a['features_asof']<'2026-01-11'

def test_target_mutation_does_not_change_prediction():
    history=rows();target=dict(history[-1],date='2026-01-11');allrows=history+[target]
    a=Profile(allrows,allrows,target['date'],3,12).predict(15.5,'under')
    target.update(full=-999,minutes=0,starter=0,cp=[900,900,900])
    b=Profile(allrows,allrows,target['date'],3,12).predict(15.5,'under')
    assert a==b

def test_negative_yards_crossing_is_not_clinch():
    first,terminal=crossing([[0,0],[14,15],[29,5],[50,20]],10)
    assert first==14 and terminal==50
    assert crossing([[0,0],[14,15],[59,5]],10)==(14,None)

def test_integer_push_excluded_from_both_sides():
    h=[dict(r,full=15,cp=[3,6,10]) for r in rows()]
    assert Profile(h,h,'2026-01-11',3,12).predict(15,'under')['empirical']==.001
    assert Profile(h,h,'2026-01-11',3,12).predict(15,'over')['empirical']==.001

def test_checkpoint_nesting_and_conditional_safety():
    h=rows();p=Profile(h,h,'2026-01-11',3,12);over=p.predict(15.5,'over');under=p.predict(15.5,'under')
    assert over['checkpoint']==sorted(over['checkpoint'])
    assert under['checkpoint']==sorted(under['checkpoint'],reverse=True)
    assert 0<=under['late_bust']<=1
    assert under['empirical']==pytest.approx(under['half_safe']*(1-under['late_bust']))

def test_profile_matches_reference_and_football_minutes():
    h=rows()
    for side in ['over','under']:
        a=describe(h,h,'2026-01-11',15.5,side,3,15)
        b=Profile(h,h,'2026-01-11',3,15).predict(15.5,side,True)
        for k in b:
            if isinstance(b[k],float):assert b[k]==pytest.approx(a[k])
            elif k=='checkpoint':assert b[k]==pytest.approx(a[k])
            else:assert b[k]==a[k]
        assert [r['minute'] for r in b['time_cdf']]==[15,30,45,60]

def test_no_half_safe_observation_is_unknown_not_certainty():
    h=[dict(r,cp=[20,20,20]) for r in rows()];d=Profile(h,h,'2026-01-11',3,12).predict(1,'under')
    assert d['late_bust'] is None
    assert rank_score(.9,d,'under') is None

def test_off_default_does_not_change_model(monkeypatch):
    monkeypatch.delenv('EARLY_CLINCH_SCORE',raising=False);assert not enabled()
    monkeypatch.setenv('EARLY_CLINCH_SCORE','1');assert enabled()
    d=Profile(rows(),rows(),'2026-01-11',3,12).predict(10.5,'over')
    assert rank_score(.9,d,'over')<=.9

def test_min_history_and_prior_embargo():
    assert Profile(rows()[:4],rows(),'2026-01-11',3,12).predict(1,'over') is None
    assert Profile(rows(),[dict(r,date='2026-01-11') for r in rows()],'2026-01-11',3,12).predict(1,'over') is None

def test_bootstrap_zero_and_selection_no_duplicate_player():
    from scripts.matchup_E_eval import bootstrap,select
    a=bootstrap(np.array([[0,0,4],[0,0,3]],dtype=float))
    assert a['brier_ci']==[0,0] and a['ll_ci']==[0,0] and a['draws']==5000
    df=pd.DataFrame([dict(date='2026-01-01',game=str(i//4),player=str(i//2),stat='points',line=i+.5,side='over',p=.9-i*.001) for i in range(16)])
    chosen,_=select(df,'p',6,'same_game_unique_player');assert len(chosen)==6
    assert not chosen.duplicated(['game','player']).any()
    chosen,short=select(df,'p',6,'one_per_game');assert chosen.empty and short==['2026-01-01']

def test_annotation_is_off_and_preserves_incumbent_and_guards(monkeypatch):
    from engine.matchup.early_clinch import annotate_research
    p=Profile(rows(),rows(),'2026-01-11',3,12);leg=dict(model_probability=.9,line=10.5,side='More',injury_ok=False)
    monkeypatch.delenv('EARLY_CLINCH_SCORE',raising=False);assert annotate_research(leg,p,'2026-01-11')==leg
    monkeypatch.setenv('EARLY_CLINCH_SCORE','1');r=annotate_research(leg,p,'2026-01-11')
    assert r['model_probability']==.9 and r['injury_ok'] is False
    assert r['early_clinch_research']['status']=='research_unpromoted'
    assert 'early_clinch_research' not in leg
    assert annotate_research(leg,p,'2026-01-10')==leg

def test_new_period_start_cannot_leak_into_previous_checkpoint():
    from engine.matchup.early_clinch import event_minute
    assert event_minute('nfl',2,15)>15
    assert event_minute('nba',2,12)>12
    assert event_minute('nhl',2,0)>20
    assert event_minute('nfl',5,15,postseason=True)>60
    assert event_minute('nhl',5,0,postseason=True)>80
    assert 60<event_minute('cfb',5,0)<60.01

def test_under_push_is_already_danger_at_checkpoint():
    h=[dict(r,full=15,cp=[3,15,15],path=[[0,0],[24,15]]) for r in rows()]
    d=Profile(h,h,'2026-01-11',3,12).predict(15,'under',True)
    assert d['checkpoint'][1]==0
    assert d['time_cdf_kind']=='under_danger_crossing'
    assert d['time_cdf'][1]['first']==pytest.approx(1)

def test_time_distribution_keeps_never_and_overtime_mass():
    from engine.matchup.early_clinch import timing_distribution
    h=rows();d=timing_distribution(Profile(h,h,'2026-01-11',3,12),15.5,'over')
    for k in ['first','terminal']:
        a=d[k];assert a['cdf'][-1]['p']+a['never_mass']+a['overtime_mass']==pytest.approx(1)
        assert [r['p'] for r in a['cdf']]==sorted(r['p'] for r in a['cdf'])

def test_prior_snap_exposure_is_used_and_missing_is_not_zero():
    h=[dict(r,minutes=None,exposure=.4+i*.05,exposure_kind='snap_fraction') for i,r in enumerate(rows())]
    a=Profile(h,h,'2026-01-11',3,15).predict(15.5,'over')
    assert a['minutes_cv']>0 and a['exposure_available']
    assert a['exposure_kind']=='snap_fraction'
    h[-1]['exposure']=None
    b=Profile(h,h,'2026-01-11',3,15).predict(15.5,'over')
    assert b['minutes_cv']<a['minutes_cv']

def test_zero_role_repair_requires_observed_play_and_plausible_prior_role():
    from scripts.matchup_E_nfl_zero_role import eligible_zero
    assert eligible_zero('WR','receptions',.8)
    assert not eligible_zero('WR','receptions',0)
    assert not eligible_zero('WR','receptions',None)
    assert not eligible_zero('WR','pass_yds',.9)
    assert eligible_zero('WR','rush_yds',.8,prior_positive=True)
    assert not eligible_zero('WR','rush_yds',.8,prior_positive=False)
    assert eligible_zero('QB','rush_yds',.5)

def test_monthly_fitted_predictions_ignore_target_and_same_month_labels():
    from scripts.matchup_E_eval import fit_predict
    from engine.matchup.early_clinch import GROUPS
    records=[]
    for i in range(220):
        test=i>=200
        r=dict(cohort='pseudo',stat='points',side='over',date='2026-01-05' if test else f'2025-12-{i%28+1:02d}',cut='2026-01-05' if test else f'2025-12-{i%28+1:02d}',game=str(i//5),is_test=test,p=.7,empirical=.6,y=i%3!=0)
        r.update({k:.1+(i%7)*.02 for k in GROUPS['combined']});records.append(r)
    frame=pd.DataFrame(records);a,af=fit_predict(frame)
    frame.loc[frame.is_test,'y']=~frame.loc[frame.is_test,'y'].astype(bool)
    b,bf=fit_predict(frame)
    assert af==bf
    assert np.allclose(a[['empirical_blend']+list(GROUPS)],b[['empirical_blend']+list(GROUPS)])
    assert all(r['train_max_date']<'2026-01-01' for r in af if r['status']=='fit')
