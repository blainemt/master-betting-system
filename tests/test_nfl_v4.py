"""Wave N leakage, serving-probability, family alias and output immutability checks."""
import importlib.util
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
# NFL scripts deliberately use local absolute core imports (as do existing artifacts).
@pytest.fixture
def nfl_modules(monkeypatch):
 monkeypatch.syspath_prepend(str(ROOT))
 monkeypatch.syspath_prepend(str(ROOT/'models/v2/market'))
 monkeypatch.syspath_prepend(str(ROOT/'models/v2/nfl'))
 old={k:sys.modules.pop(k,None) for k in ('core','v4_data','v4_replay','v4_features','v4_context')}
 import v4_replay,v4_data,v4_features
 yield v4_replay,v4_data,v4_features
 for k,v in old.items():
  sys.modules.pop(k,None)
  if v is not None:sys.modules[k]=v

def test_core_alias_restored_before_fit(nfl_modules,monkeypatch):
 replay,_,_=nfl_modules
 class Fake:
  def __init__(self,family,cols,chain,count):self.family=family;self.cols=cols
  def fit(self,frame):return self
 monkeypatch.setattr(replay,'Core',Fake)
 from types import SimpleNamespace
 saved=SimpleNamespace(family='p0_lightgbm_no_dvp',cols=['rest'],chain='chain',count=True,market='player_receptions')
 model=replay.fit_recipe(saved,pd.DataFrame({'date':['2025-01-01']}),['n4_snap_trend'])
 assert model.family=='p0_lightgbm_no_dvp'
 assert model.cols==['rest','n4_snap_trend']
 # Capture the original constructor alias independently of the exported label.
 calls=[]
 class Capture(Fake):
  def __init__(self,*args):calls.append(args[0]);super().__init__(*args)
 monkeypatch.setattr(replay,'Core',Capture);replay.fit_recipe(saved,pd.DataFrame({'date':['2025-01-01']}))
 assert calls==['v3_lightgbm']

def test_export_probability_matches_shared_runtime_quantization(nfl_modules):
 replay,_,_=nfl_modules
 class Dist:
  def export(self,mu):return {'mean':mu,'quantiles':list(range(1,100))}
 assert replay.served_probability(Dist(),[1.,1.],[49.5,99.5]).tolist()==pytest.approx([.505,.005])
 class Count:
  def export(self,mu):return {'pmf':[.2,.3,.499999]}
 assert replay.served_probability(Count(),[1.],[1.5])[0]==pytest.approx(.5)

def test_form_query_uses_only_supplied_prior_history(nfl_modules):
 _,_,features=nfl_modules
 h=[dict(season=2026,targets=v) for v in (2,4,6,8,10,12)]
 f=features.player_form(h,2026)
 assert f['n4_targets_3']>0
 assert features.player_form(h,2025)['n4_targets_3']==0

def test_forecast_never_overwrites_existing_files(nfl_modules,tmp_path):
 _,data,_=nfl_modules
 p=tmp_path/'nfl_2026-11-01.json';p.write_text('frozen')
 q=tmp_path/'nfl_2026-11-01_v4.json';q.write_text('also frozen')
 out=data.write_forecast({'date':'2026-11-01','players':{}},tmp_path)
 assert out not in (p,q)
 assert p.read_text()=='frozen' and q.read_text()=='also frozen'

def test_cache_hit_and_failed_receipt_do_not_fetch(nfl_modules,tmp_path,monkeypatch):
 _,data,_=nfl_modules;monkeypatch.setattr(data,'CACHE',tmp_path)
 def fail(*a,**k):raise AssertionError('network must not run')
 monkeypatch.setattr(data.urllib.request,'urlopen',fail)
 (tmp_path/'hit.json').write_text('{}');(tmp_path/'failed.json.receipt.json').write_text('{}')
 assert data.cached_get('hit.json','https://unused')==tmp_path/'hit.json'
 assert data.cached_get('failed.json','https://unused') is None

def test_cluster_pairing_and_fail_closed_gate():
 from models.v2.nfl.v4_metrics import cluster_ci,promotion_allowed,reliability
 assert cluster_ci(np.zeros(6),['a','a','b','b','c','c'])==[[0.,0.]]
 assert not promotion_allowed({'loss_gate':True},{'n':10,'brier_gain':1.,'ll_gain':1.},False)
 assert not promotion_allowed({'loss_gate':True},{'n':10,'brier_gain':-.01,'ll_gain':1.},True)
 r=reliability([0,1],[0.,1.]);assert r['ece']==0 and r['deciles'][9]['n']==1

def test_weekend_gate_does_not_rewrite_prior_slates():
 from models.v2.nfl.weekend_gate import allowed
 assert allowed('2026-10-30','player_receptions')
 assert not allowed('2026-10-31','player_receptions')
 assert not allowed('2026-11-02','ML')

def test_same_day_extreme_outcome_does_not_enter_features(nfl_modules):
 _,_,features=nfl_modules
 raw=pd.DataFrame([dict(player_id='p',player_display_name='P',position='WR',team='A',season=2025,game_id='g',date=f'2025-01-0{i}',targets=float(i),receptions=1.,receiving_yards=10.,attempts=0.,passing_yards=0.,carries=0.,rushing_yards=0.,snap=.6,target_share=.2,air_yards_share=.2) for i in range(1,5)])
 games=pd.DataFrame([dict(game_id='g',home_team='A',away_team='B')]).set_index('game_id')
 query=pd.DataFrame([dict(game_id='g',player_id='p',position='WR',team='A',season=2025,date='2025-01-04',rest=7.,market='player_receptions')])
 a=features.enrich_v4(query,raw,games)
 raw.loc[raw.date.eq('2025-01-04'),['targets','receptions','snap']]=1e9
 b=features.enrich_v4(query,raw,games)
 for col in features.GROUPS['full']:assert a[col].iloc[0]==b[col].iloc[0]

def test_promotion_requires_both_test_seasons():
 from models.v2.nfl.v4_metrics import promotion_allowed
 assert not promotion_allowed({'n':6,'loss_gate':True},{'n':6,'brier_gain':.01,'ll_gain':.01},True)
 assert promotion_allowed({'n':106,'loss_gate':True},{'n':6,'brier_gain':.01,'ll_gain':.01},True)
