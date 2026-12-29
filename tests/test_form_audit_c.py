"""Temporal and side correctness of research-only NHL form increments."""
import importlib.util
from pathlib import Path
from copy import deepcopy
import pytest
SPEC=importlib.util.spec_from_file_location('form_audit_c',Path(__file__).resolve().parents[1]/'research/loop_runs/form_audit_2026-10-30/c_audit.py')
m=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(m)

def fixture():
 h=[dict(date=f'2026-10-{i:02d}',start=f'2026-10-{i:02d}T20:00:00+00:00',sog=i%4,points=i%2,toi=14+i/2,pp=None,team='NJD') for i in range(1,11)]
 r=dict(date='2026-10-11',capture='2026-10-11T18:00:00+00:00',stat='shots_on_goal',side='over',mu=2.1,team='NJD',line=2.5)
 return h,r

def test_same_day_and_future_observations_cannot_change_features():
 h,r=fixture();base=m.features(h,[],r)
 for date in ('2026-10-11','2026-10-12'):
  h.append(dict(h[0],date=date,start=date+'T01:00:00+00:00',sog=999,toi=999,pp=999))
 assert m.features(h,[],r)==base

def test_six_hour_completion_embargo():
 h,r=fixture();r['capture']='2026-10-11T00:00:00+00:00'
 assert len(m.prior(h,r['date'],r['capture']))==9

def test_more_less_sign_and_missing_pp():
 h,r=fixture();a=m.features(h,[],r);r['side']='under';b=m.features(h,[],r)
 assert a['pp_trend'] is None and b['pp_trend'] is None
 for k,v in a.items():
  if v is not None:assert b[k]==pytest.approx(-v)

def test_explicit_zero_pp_is_observed():
 h,r=fixture()
 for x in h:x['pp']=0.
 assert m.features(h,[],r)['pp_trend'] is not None

def test_no_same_date_training_and_late_grades():
 r=dict(date='2026-10-10',graded='2026-10-11T19:00:00+00:00')
 assert not m.trainable(r,'2026-10-11','2026-10-11T18:00:00+00:00')
 assert not m.trainable(r,'2026-10-10','2026-10-12T18:00:00+00:00')
 r['graded']='2026-10-11T17:00:00+00:00'
 assert m.trainable(r,'2026-10-11','2026-10-11T18:00:00+00:00')
 r['descriptive_only']=True
 assert not m.trainable(r,'2026-10-11','2026-10-11T18:00:00+00:00')

def test_wave_a_reserved_cohort_and_minimum_history():
 h,r=fixture();r.update(stat='points',side='under',line=.5)
 assert m.reserved(r)
 assert all(v is None for v in m.features(h[:2],[],r).values())
 r['side']='over';assert not m.reserved(r)

def test_bootstrap_retains_whole_game_blocks():
 # Duplicating all rows within each cluster must leave interval unchanged.
 a=m.ci([1.,-1.],['a','b'])
 b=m.ci([1.,1.,-1.,-1.],['a','a','b','b'])
 assert a==b
 assert m.ci([1.,1.],['a','a']) is None

def test_features_are_immutable():
 h,r=fixture();a,b=deepcopy(h),deepcopy(r);m.features(h,[],r)
 assert h==a and r==b

def test_context_rejects_future_and_stale_day_receipts():
 c=m.Context.__new__(m.Context)
 c.lines={('e','TOTAL'):[('2026-10-10T18:00:00Z','old',5.5),('2026-10-11T17:00:00Z','book',6.5),('2026-10-11T19:00:00Z','late',7.5)]}
 r=dict(event_id='e',date='2026-10-11',capture='2026-10-11T18:00:00Z')
 assert c.value(r,'TOTAL')==6.5
 r['capture']='2026-10-11T16:00:00Z';assert c.value(r,'TOTAL') is None

def test_context_home_away_and_more_less_signs():
 c=m.Context.__new__(m.Context);c.lines={('e','SPREAD'):[('2026-10-11T17:00:00Z','book',-1.5)]}
 r=dict(event_id='e',date='2026-10-11',capture='2026-10-11T18:00:00Z',side='over',team='NJD',x={})
 c.add(r,'NJD');assert r['x']['spread']==1
 r['side']='under';c.add(r,'NJD');assert r['x']['spread']==-1
 r['side']='over';c.add(r,'NYR');assert r['x']['spread']==-1
