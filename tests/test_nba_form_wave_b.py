"""Leakage and missing-input guards for offline Wave B features."""
import importlib.util
import sys
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
import pytest

DIR=Path(__file__).resolve().parents[1]/'research/loop_runs/form_audit_2026-10-30'
spec=importlib.util.spec_from_file_location('nba_wave_b_features',DIR/'b_features.py')
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)

class Status:
 def __init__(self,rows=None,known=False):self.rows=rows or {};self.known=known
 def at(self,*args):return self.rows,self.known,set()
class Lines:
 def __init__(self,lines=None):self.lines=lines or {}
 def at(self,*args):return self.lines

def row(i,team='Boston Celtics',points=10,minutes=30):
 return dict(pid='1',name='Player One',team=team,date=f'2026-10-{i:02d}',start=f'2026-10-{i:02d}T23:00:00+00:00',gid=str(i),minutes=minutes,pra=points+7,points=points,rebounds=4,assists=3,threes=1,usage=15,position='G',starter=1,venue='Boston Celtics',possessions=15)
def store(rows,status=None,lines=None):
 s=b.Store(status or Status(),lines or Lines())
 for r in rows:
  s.update([r],{r['gid']:dict(home=r['team'],away='New York Knicks')})
 return s
def feature(s,line=10.5):
 return s.features('1',dict(event='target',home='Boston Celtics',away='New York Knicks',start='2026-10-30T23:00:00+00:00'),'2026-10-30',datetime(2026,10,30,22,tzinfo=timezone.utc),line)

def test_short_history_does_not_fabricate_projection():
 assert feature(store([row(21),row(22)])) is None

def test_feature_schema_finite_and_explicit_prior_date():
 f=feature(store([row(i) for i in range(21,27)]))
 assert np.array(f['x']).shape==(5,20)
 assert np.isfinite(f['x']).all()
 assert f['prior_date']=='2026-10-26'
 assert f['known_injury'] is False and f['known_lines'] is False
 assert np.array(f['x'])[:,6].tolist()==[0.]*5
 assert np.array(f['x'])[:,9:13].tolist()==[[0.]*4]*5

def test_missing_report_does_not_mean_teammate_return():
 rs=[dict(row(i),injury_share=.4) for i in range(21,27)]
 f=feature(store(rs))
 assert f['injury_share'] is None
 assert all(x[6]==0 for x in f['x'])

def test_prior_team_must_match_scheduled_game():
 s=store([row(i,team='Phoenix Suns') for i in range(21,27)])
 assert feature(s) is None

def test_trade_reset_only_after_observed_team_change():
 old=[row(i,team='Phoenix Suns',points=25) for i in range(21,25)]
 new=[row(25,points=5,minutes=12),row(26,points=5,minutes=12)]
 f=feature(store(old+new))
 assert f['trade'] is True
 assert f['x'][0][17]<0 and f['x'][0][18]<0
 assert feature(store([row(i) for i in range(21,27)]))['x'][0][17:19]==[0.,0.]

def test_line_history_is_prior_counts_at_requested_threshold():
 s=store([row(i,points=10) for i in range(21,27)])
 a=feature(s,8.5);c=feature(s,18.5)
 # x19 = Beta(2,2) hit frequency minus incumbent P(More).
 from scipy.stats import nbinom
 for f,line,wins in [(a,8.5,6),(c,18.5,0)]:
  mu=f['mu'][0];p=nbinom.sf(int(line),2,2/(2+mu))
  assert f['x'][0][19]==pytest.approx((wins+2)/10-p)

def test_travel_distance_and_pt_date_boundary():
 assert b.distance('Boston Celtics','Boston Celtics')==0
 assert 4100<b.distance('Boston Celtics','Los Angeles Lakers')<4300
 assert b.day('2026-10-30T02:00:00+00:00')=='2026-10-29'

def test_defense_uses_only_stored_opponent_games():
 s=store([row(i) for i in range(21,27)])
 a=feature(s)['x'][0][7]
 s.allowed[('New York Knicks','G')]=np.array([400.,0,0,0,100.])
 c=feature(s)['x'][0][7]
 assert c>a

def test_implied_total_direction_uses_scheduled_side():
 s=store([row(i) for i in range(21,27)],lines=Lines({'total':230.,'spread':-10.}))
 f=feature(s)
 assert f['known_lines'] is True
 assert f['x'][0][10]==pytest.approx((120-112.5)/15)


def test_earlier_month_fit_cannot_see_holdout_outcomes():
 sys.path.insert(0,str(DIR))
 try:
  from b_run import fit_weights
 finally:sys.path.remove(str(DIR))
 tr=[dict(date='2026-09-25',x=[[.1]*20 for _ in range(5)],mu=[10,5,4,2,19],actual=[12,6,4,3,22]) for _ in range(210)]
 te=dict(date='2026-10-02',x=[[.8]*20 for _ in range(5)],mu=[10,5,4,2,19],actual=[100]*5)
 a=fit_weights(tr+[te],['2026-10-01'])
 te['actual']=[0]*5
 c=fit_weights(tr+[te],['2026-10-01'])
 assert a==c
 assert a['2026-10-01']['n']==210
 assert a['2026-10-01']['last_train']=='2026-09-25'
 assert a['2026-10-01']['weights']['form'][0][0]!=0


def test_integer_push_mass_is_excluded_in_binary_scores():
 from b_run import binary
 from scipy.stats import nbinom
 d=nbinom(2,2/(2+10))
 assert binary(10,10,0)==pytest.approx(d.sf(10)/(d.sf(10)+d.cdf(9)))


def test_old_team_correction_expires_with_incumbent_window():
 rs=[row(1,team='Phoenix Suns')]
 for i in range(25):
  r=row(21);r['date']=f'2026-09-{i+1:02d}';r['gid']=str(i+20);rs.append(r)
 f=feature(store(rs))
 assert f['trade'] is False
 assert all(x[17:19]==[0.,0.] for x in f['x'])


def test_prior_season_does_not_create_current_season_form_sample():
 rs=[]
 for i in range(6):
  r=row(21+i,points=30 if i>2 else 2);r['date']=f'2026-04-{i+1:02d}';rs.append(r)
 f=feature(store(rs))
 assert all(x[:3]==[0.,0.,0.] for x in f['x'])


def test_only_explicit_pregame_out_redistributes_usage():
 rs=[]
 for i in range(21,27):
  own=dict(row(i),injury_share=0.)
  teammate=dict(row(i),pid='2',name='Player Two',usage=25.)
  rs.extend([own,teammate])
 out=Status({'player two':{'status':'Out','detail':''}},True)
 q=Status({'player two':{'status':'Questionable','detail':''}},True)
 a=feature(store(rs,status=out));c=feature(store(rs,status=q))
 assert all(x[6]>0 for x in a['x'])
 assert all(x[6]==0 for x in c['x'])


def test_game_cluster_resampling_keeps_same_game_rows_together():
 from b_run import ci
 events=['a']*100+['b']*100
 values=[0.]*100+[1.]*100
 assert ci(events,values)==[0.,1.]


def test_existing_v2_regular_game_guard_rejects_exhibitions_and_cup_final():
 def event(a='2',z='3',kind='STD',season_type=2):
  return dict(season={'type':season_type},competitions=[dict(type={'abbreviation':kind},competitors=[{'team':{'id':a}},{'team':{'id':z}}])])
 assert b.regular_event(event())
 assert not b.regular_event(event(a='130'))
 assert not b.regular_event(event(kind='CC'))
 assert not b.regular_event(event(season_type=1))
 assert not b.regular_event({})


def test_pra_uses_observed_joint_counts_and_linear_mean():
 rs=[dict(row(i,points=8),rebounds=8,assists=8,pra=24) for i in range(21,27)]
 f=feature(store(rs),line=20.5)
 from scipy.stats import nbinom
 assert f['mu'][4]==pytest.approx(sum(f['mu'][:3]))
 assert f['prior_values'][4]==[24]*6
 reference=nbinom.sf(20,4,4/(4+f['mu'][4]))
 assert f['x'][4][19]==pytest.approx(.8-reference)
