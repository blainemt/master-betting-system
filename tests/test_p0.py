import json,os,sqlite3,tempfile,unittest
from unittest.mock import patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'models/v2/market'))
import numpy as np
import picks
from models.v2 import runtime
from models.v2.market.ledger import Ledger
from models.v2.market.probability import masses,convert,devig
from models.v2.market.calibration import compare,block_interval
from p0 import NB2,nba_features,nhl_features

class P0Tests(unittest.TestCase):
 def test_unconfirmed_blocks_shipped(self):
  e={'chosen':'v4','families':{'v1':{'holdout':{'logloss':.7}},'v4':{'holdout':{'logloss':.6},'unconfirmed':True}}}
  with patch.object(runtime,'results',return_value={'markets':{'x':e}}):
   self.assertEqual(runtime.shipped('nfl'),{})
   e['families']['v4']['unconfirmed']=False;self.assertEqual(runtime.shipped('nfl'),{'x':'v4'})
   e['unconfirmed']=True;self.assertEqual(runtime.shipped('nfl'),{})
 def test_confidence_not_probability(self):
  self.assertEqual(picks.rank_legs([dict(p_model=.99)])[0]['confidence'],'Low')
  x=dict(probability_interval=[.42,.46],uncertainty_validated=True,provenance_complete=True,validation_gate_passed=True)
  self.assertEqual(picks.uncertainty_label(x),'High')
  x['probability_interval']=[.7,.95];self.assertEqual(picks.uncertainty_label(x),'Low')
 def test_market_registry_overrides_fallback(self):
  with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,MB_ITERATION_DIR=d):
   Path(d,'registry.json').write_text(json.dumps({'current':'v2','versions':[{'version':'v2','params':{'prop':{'w':.35,'shrink':.85}},'market_params':{'nba:player_points':{'w':0,'shrink':1}},'fit_window':{'end':'2025'},'promoted_at':'2026'}]}))
   leg=dict(league='nba',player='P',market='PROP:player_points',p_model=.9,p_market=.6)
   self.assertAlmostEqual(picks.true_prob(leg)[0],.6);self.assertIn('out-of-sample',picks.calibration_source(leg))
 def test_exact_push_and_conversion(self):
  d=NB2();d.alpha=.12
  for line in (0,1,2.5,4):
   m=masses(d,3.,line);self.assertAlmostEqual(sum(m.values()),1)
  self.assertEqual(masses(d,3.,2.5)['push'],0)
  m=masses(d,3.,3);fair=m['over']/(1-m['push']);got=convert(d,3,fair,4.5,True)
  self.assertAlmostEqual(got['mean'],3);self.assertAlmostEqual(got['over'],masses(d,3.,4.5)['over'])
 def test_pmf_mass_and_monotonicity(self):
  d=NB2();d.alpha=.2;x=d.export(4.)
  self.assertGreater(sum(x['pmf']),.999);self.assertTrue(all(p>=0 for p in x['pmf']))
  self.assertGreater(d.sf(2,4),d.sf(3,4))
 def test_sog_shrunk_exposure(self):
  h=[dict(season='2025',sog=2,toi=20)]*12
  f=nhl_features(h,'2025');self.assertAlmostEqual(f['sog_p0_chain'],(24+150*.12)/(240+150)*20);self.assertEqual(f['sog_p0_replicated'],1)
 def test_nba_ewma_and_joint_pra(self):
  h=[dict(minutes=30,points=10,rebounds=5,assists=3),dict(minutes=20,points=20,rebounds=3,assists=4)]
  f=nba_features(h,'points');self.assertAlmostEqual(f['points_p0_ewma'],10*2**(-.1)+20*(1-2**(-.1)))
  self.assertAlmostEqual(nba_features(h,'pra')['pra_p0_ewma'],sum(nba_features(h,s)[s+'_p0_ewma'] for s in ('points','rebounds','assists')))
 def test_power_shin_pairs(self):
  for method in ('power','shin'):
   p=devig([1.9,1.9],method);self.assertAlmostEqual(sum(p),1);self.assertAlmostEqual(p[0],.5)
  self.assertIsNone(devig([1.9]));self.assertIsNone(devig([3,3]))
 def test_ledger_immutable_replay_and_future(self):
  with tempfile.TemporaryDirectory() as d:
   l=Ledger(d+'/ledger.db');self.addCleanup(l.db.close);r=dict(sport='nba',event_id='e',period='full',captured_at='2026-01-01T01:00:00+00:00',first_seen_at='2026-01-01T01:00:00+00:00');key=l.append('quote',r)
   decision=dict(r,captured_at='2026-01-01T02:00:00+00:00');self.assertEqual(l.replay([key],decision),l.replay([key],decision))
   with self.assertRaises(sqlite3.IntegrityError):l.db.execute('DELETE FROM p0_ledger')
   with self.assertRaises(ValueError):l.replay([key],dict(decision,event_id='other'))
   with self.assertRaises(ValueError):l.replay([key],dict(decision,captured_at='2025-01-01T00:00:00+00:00'))
   self.assertFalse(l.eligible_news(r,decision['captured_at']))
 def test_sparse_calibration_unknown(self):
  self.assertIn('insufficient',compare([.5,.6],[0,1],['2026-01-01','2026-01-02'])['status'])
  self.assertIsNone(block_interval([.5],['2026-01-01']))
 def test_empirical_count_boundary_and_mass(self):
  from p0 import EmpiricalCount
  d=EmpiricalCount().fit(np.array([0,1,3,0,5]),np.array([1.,1.,2.,1.,3.]))
  result=d.export(1.)
  self.assertGreater(sum(result['pmf']),.999);self.assertTrue(all(x>=0 for x in result['pmf']));self.assertEqual(float(d.sf(-1,1.)),1.)
 def test_bootstrap_book_weights_need_evidence(self):
  from models.v2.market.consensus import fit
  self.assertFalse(fit([],[])['promoted'])
 def test_runtime_push_masses(self):
  with patch.object(runtime,'_load',return_value={'players':{'p':{'markets':{'x':{'pmf':[.2,.3,.5]}}}}}):
   m=runtime.probabilities('nba','2099-01-01','P','x',1)
   self.assertAlmostEqual(m['under'],.2);self.assertAlmostEqual(m['push'],.3);self.assertAlmostEqual(m['over'],.5)

 def test_calibration_fits_only_earlier_clusters(self):
  import datetime
  dates=np.array([(datetime.date(2020,1,1)+datetime.timedelta(days=i//4)).isoformat() for i in range(1600)])
  p=np.tile([.3,.7],800);y=np.tile([0,1],800)
  first=compare(p,y,dates);changed=y.copy();changed[1200:]=1-changed[1200:];second=compare(p,changed,dates)
  self.assertLess(first['fit_max_date'],first['validation_min_date'])
  self.assertEqual(first['platt_coefficients'],second['platt_coefficients'])
  self.assertGreaterEqual(first['platt_coefficients'][1],0)
