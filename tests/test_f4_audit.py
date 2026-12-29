"""Safeguards for the offline F4 chronological audit."""
import importlib.util
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parents[1]/'research/loop_runs/fix_2026-10-29/f4_audit.py'
sp=importlib.util.spec_from_file_location('f4_audit',P);f=importlib.util.module_from_spec(sp);sp.loader.exec_module(f)
def row(d,g,p=.8,y=1,t='nhl:no_goal',side='no',player=None,ask=.8):
    return dict(date=d,event_id=g,game=g,league=t.split(':')[0],type=t,side=side,player=player or g,ticker=g+':'+t,p=p,q=p,ask=ask,y=y)
def test_fit_uses_only_earlier_dates_and_type():
    rr=[row('2026-10-21',str(i),.8,0) for i in range(6)]+[row('2026-10-22','test',.8,1)]
    a,fit=f.fit_predict(rr,'type_rate');rr[-1]['y']=0;b,_=f.fit_predict(rr,'type_rate')
    assert a[-1]['q']==b[-1]['q'] and a[-1]['q']<.8
    assert all(r['last_train_date'] is None or r['last_train_date']<r['date'] for r in fit)
    c,_=f.fit_predict(rr+[row('2026-10-21','other',.8,1,t='nba:floor_points')],'type_rate')
    assert next(r for r in c if r['event_id']=='test')['q']==a[-1]['q']
def test_missing_ask_and_minimum_games():
    rr=[row('2026-10-21',str(i),y=0) for i in range(4)]+[row('2026-10-22','test',ask=None)]
    assert all(r['q']==r['p'] for r in f.fit_predict(rr,'ask')[0])
def test_whole_game_resampling():
    assert f.interval([1,0],['a','a']) is None
    assert np.allclose(f.interval([0,1],['a','b']),f.interval([0,0,1,1],['a','a','b','b']))
def test_specific_nhl_incompatibility_and_cap():
    rr=[row('2026-10-29','g',p=.95,player='a'),row('2026-10-29','g',p=.94,t='nhl:alt_total',side='under'),row('2026-10-29','g',p=.93,player='b'),row('2026-10-29','g',p=.92,player='c')]
    picked=f.select(rr,rule='correlation');assert len(picked)==2
    assert all(r['type']=='nhl:no_goal' for r in picked)
    assert len(f.select(rr))==3
def test_type_exclusion_only_large_and_prior_residual():
    rr=[row('2026-10-29',str(i)) for i in range(12)]
    for r in rr:r['prior_residual']=-.04
    assert len(f.select(rr,8,'bad_type'))==8
    assert f.select(rr,12,'bad_type')==[]
def test_one_player_across_stats_and_rungs():
    rr=[row('2026-10-29','g',t='nba:floor_points',player='same'),row('2026-10-29','g',t='nba:floor_assists',player='same')]
    assert len(f.select(rr))==1
def test_side_asks_and_pt_ticker_date():
    r=f.normal(dict(ticker='KXNHLGOAL-26OCT29OTTLA-LABDUMOULIN2-1',side='no',model=.9,yes_ask=97),'saved')
    assert r['date']=='2026-10-29' and r['game']=='OTTLA' and r['ask']==.97 and r['type']=='nhl:no_goal'
def test_fee_inclusive_roi_log_and_infeasible():
    rr=[row('2026-10-29',str(i),p=.8,ask=.5) for i in range(3)]
    x=f.price_combo(rr,1);assert x['feasible'] and x['fee']>0
    assert x['cost']<=1 and x['roi']>0 and x['expected_log_growth']<x['realized_log_growth']
    rr[0]['y']=0;x=f.price_combo(rr,1);assert x['roi']==-1 and x['realized_log_growth']<0
    assert not f.price_combo(rr,10)['feasible']
def test_baseline_price_uses_incumbent_probabilities():
    rr=[row('2026-10-29',str(i),p=.8,ask=.5) for i in range(3)]
    for r in rr:r['q']=.2
    assert np.isclose(f.price_combo(rr,1)['model_product'],.8**3)
    assert np.isclose(f.price_combo(rr,1,'q')['model_product'],.2**3)
def test_scalar_settlement_uses_cash_payout_and_exact_log():
    rr=[row('2026-10-29',str(i),p=.8,ask=.5) for i in range(3)]
    rr[0]['y']=.9
    x=f.price_combo(rr,1)
    assert x['all_hit']==0 and np.isclose(x['settlement_factor'],.9)
    assert np.isclose(x['roi'],(.9*x['contracts']-x['cost'])/x['cost'])
    assert np.isclose(x['realized_log_growth'],np.log1p((.9*x['contracts']-x['cost'])/100))
