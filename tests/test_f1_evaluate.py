"""Verify F1 temporal and clustered evaluation mechanics without production data."""
import importlib.util
from pathlib import Path
import pytest
P=Path(__file__).resolve().parents[1]/'research/loop_runs/fix_2026-10-29/f1_evaluate.py'
spec=importlib.util.spec_from_file_location('f1_eval',P)
f1=importlib.util.module_from_spec(spec);spec.loader.exec_module(f1)

def test_date_and_grade_embargo():
 assert f1.date('2026-10-29T02:00:00+00:00')=='2026-10-28'
 assert not f1.timely(dict(slate='2026-10-28',graded='2026-10-28T01:00:00+00:00'),'2026-10-28','2026-10-28T18:00:00+00:00')
 assert not f1.timely(dict(slate='2026-10-27',graded='2026-10-28T18:00:00+00:00'),'2026-10-28','2026-10-28T18:00:00+00:00')
 assert f1.timely(dict(slate='2026-10-27',graded='2026-10-28T17:00:00+00:00'),'2026-10-28','2026-10-28T18:00:00+00:00')

def row(**kw):
 return dict(id=1,league='nhl',market='player_shots_on_goal',side='under',p=.85,nv=.55,honest=.75,cal=.70,y=0,event='nhl:1',player='A',slate='2026-10-22',**kw)

def test_fit_parameters_are_prior_only_and_cap_never_raises():
 prior=[row()]
 a=row();b=row();b['y']=1
 pa=f1.apply_candidates([a],prior);pb=f1.apply_candidates([b],prior)
 assert pa==pb
 assert 0<=pa['cap8']['c']<=1
 assert a['cap8']<=a['honest']
 assert a['cap15']<=a['honest']
 assert a['half_all']==pytest.approx(.65)
 assert pa['fit_all']['max_date']=='2026-10-22'

def test_whole_event_bootstrap_and_identical_selector():
 # Within-game conflicting legs stay together, so game mean remains 0.5.
 assert f1.ci([0,1,0,1],['a','a','b','b'])==[[.5,.5]]
 rs=[]
 for i in range(4):
  r=row();r.update(id=i,event=f'nhl:{i}',player=str(i),y=i%2)
  rs.append(r)
 f1.apply_candidates(rs,[])
 out=f1.selection_comparison(rs,'book_agree',20,False)
 assert out['gain_ci95']==[0,0]
 assert out['selected_loss_gain']==[0,0]
 assert out['selected_loss_gain_ci95']==[[0,0],[0,0]]

def test_selection_caps_and_missing_book_fails_closed():
 rs=[]
 for i in range(8):
  r=row();r.update(id=i,player=str(i),event='nhl:1')
  rs.append(r)
 f1.apply_candidates(rs,[])
 assert len(f1.select(rs,'honest'))==4
 rs[0]['nv']=None
 assert rs[0] not in f1.select(rs,'book_agree')
