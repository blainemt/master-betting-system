"""Safeguards for F3's offline chronological cushion evaluator."""
import importlib.util
from pathlib import Path
import sys
import numpy as np
RUN=Path(__file__).resolve().parents[1]/'research/loop_runs/fix_2026-10-29'
sys.path.insert(0,str(RUN))
spec=importlib.util.spec_from_file_location('f3_under_test',RUN/'f3_audit.py')
f3=importlib.util.module_from_spec(spec);spec.loader.exec_module(f3)

def row(i=0,**kw):
 r=dict(id=str(i),date='2026-10-22',capture='2026-10-22T18:00:00+00:00',graded='2026-10-23T08:00:00+00:00',event='nba:'+str(i%6),league='nba',player='Test Player',stat='points',side='over',line=10.5,p=.65,base=.62,y=i%2,z=.8,geometry=.4,minutes_cv=.12,easy=i%2,panel='dabble',ask=.85)
 r.update(kw);return r

def test_date_and_grade_embargo():
 r=row()
 assert f3.timely(r,'2026-10-28','2026-10-28T17:00:00+00:00')
 assert not f3.timely(r,'2026-10-22','2026-10-23T17:00:00+00:00')
 assert not f3.timely(dict(r,graded='2026-10-28T18:00:00+00:00'),'2026-10-28','2026-10-28T17:00:00+00:00')
 assert not f3.timely(dict(r,graded=None),'2026-10-28','2026-10-28T17:00:00+00:00')

def test_test_outcome_invariance_both_candidates():
 train=[row(i) for i in range(36)];test=[row(100,date='2026-10-29',y=0,easy=0)]
 for name in ('geometry','auxiliary_easy'):
  a,pa=f3.predict(train,test,name)
  b,pb=f3.predict(train,[dict(test[0],y=1,easy=1)],name)
  assert a==b and pa==pb
  assert pa['max_train_date']<'2026-10-29'

def test_prediction_fit_minimum_independent_games():
 train=[row(i,event='one') for i in range(40)]
 q,params=f3.predict(train,[row()], 'geometry')
 assert not params['active'] and q==[.62]

def test_cushion_sign_and_geometry():
 raw=dict(actual=8,projected_stat=9,projection_margin=1.5,projection_margin_sd=.5)
 under=f3.enrich(row(side='under'),raw,{})
 over=f3.enrich(row(side='over'),raw,{})
 assert under['sd']==3 and under['cushion']==2.5/3
 assert over['cushion']==-2.5/3
 assert under['z']==.5 and over['z']==-.5

def test_history_requires_earlier_date_and_six_hour_buffer():
 hist={('nba','test player'):{'2026-10-21':dict(date='2026-10-21',start='2026-10-21T23:00:00+00:00'),'2026-10-22':dict(date='2026-10-22',start='2026-10-22T01:00:00+00:00')}}
 assert [r['date'] for r in f3.prior_records(hist,row())]==['2026-10-21']
 assert f3.prior_records(hist,row(capture='2026-10-22T02:00:00+00:00'))==[]

def test_whole_event_bootstrap_not_row_independence():
 a=f3.interval([0.,1.],['a','b'])
 b=f3.interval([0.]*40+[1.]*40,['a']*40+['b']*40)
 assert a==b==[[0.,1.]]
 assert f3.interval([0.,1.],['one','one']) is None

def test_selection_union_pairs_dropped_games():
 rr=[row(0,event='a',base=.9,new=.6,y=0),row(1,event='b',base=.6,new=.9,y=1)]
 s=f3.compare_selection(rr,'new',1,'Dabble')
 assert s['before_hit']==0 and s['after_hit']==1
 assert s['hit_gain']==1 and s['hit_gain_ci']==[1.,1.]

def test_no_target_stat_imputed_into_sd():
 r=f3.enrich(row(),dict(actual=30,projected_stat=20),{})
 assert r['sd'] is None and r['cushion'] is None and r['geometry'] is None
