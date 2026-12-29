import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch
import app
import cappers
import picks

class CapperTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.old=app.DB;app.DB=self.tmp.name+'/db';app.init()
 def tearDown(self):
  app.DB=self.old;self.tmp.cleanup()
 def form(self,**kw):
  d=dict(capper='A',league='nba',player='Player',market='pts',selection='over',line='10.5',price='-110',posted_at='2026-01-01T10:00:00+00:00',stake_units='2');d.update(kw);return {k:[v] for k,v in d.items()}
 def test_bulk_is_atomic_and_timezone_required(self):
  with self.assertRaises(ValueError):cappers.save(app,self.form(bulk='A | nba | Player | pts | over | 10.5 | -110 | 2026-01-01T10:00:00Z\nbroken'))
  with app.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM capper_picks').fetchone()[0],0)
  with self.assertRaises(ValueError):cappers.save(app,self.form(posted_at='2026-01-01T10:00:00'))
 def test_grade_and_metrics_no_fetch(self):
  with app.db() as c:c.execute("INSERT INTO events(event_id,league,start_utc,home,away,completed,home_score,away_score) VALUES('e','nba','2026-01-02T12:00:00+00:00','H','A',1,100,90)")
  cappers.save(app,self.form(event_id='e',market='ML',selection='home',prob='.7'))
  with patch('app.fetch',side_effect=AssertionError('offline')):self.assertEqual(cappers.grade(app),1)
  self.assertEqual(cappers.grade(app),0)
  with app.db() as c:rs=[dict(r) for r in c.execute('SELECT * FROM capper_picks')]
  score=cappers.scoreboard(rs)[0];self.assertEqual(score['n'],1);self.assertEqual(score['hit_rate'],1);self.assertAlmostEqual(score['roi'],100/110);self.assertIsNotNone(score['logloss']);self.assertIsNone(score['clv'])
 def test_missing_box_stays_pending(self):
  with app.db() as c:c.execute("INSERT INTO events(event_id,league,start_utc,completed,home_score,away_score) VALUES('e','nba','2026-01-02T12:00:00+00:00',1,100,90)")
  cappers.save(app,self.form(event_id='e'))
  with patch('app.box_stat',return_value=None):self.assertEqual(cappers.grade(app),0)
 def test_handler_without_socket(self):
  h=object.__new__(app.H);h.path='/cappers';h.wfile=io.BytesIO();codes=[];h.send_response=codes.append;h.send_header=lambda *args:None;h.end_headers=lambda:None
  with patch('app.fetch',side_effect=AssertionError('offline')):h.do_GET()
  self.assertEqual(codes,[200]);self.assertIn('Capper tracker',h.wfile.getvalue().decode())
 def test_correlation_file_validation(self):
  path=self.tmp.name+'/corr.json'
  with open(path,'w') as f:json.dump({'leagues':{'nba':{'same_player':{'outcome':{'n':100,'value':.2}},'bad':{'outcome':{'n':2,'value':.9}}}}},f)
  self.assertEqual(picks.load_correlations('nba',path),{'same_player':.2});self.assertEqual(picks.load_correlations('nhl',path),{})
  with open(path,'w') as f:f.write('broken')
  self.assertEqual(picks.load_correlations('nba',path),{})

class AngleTests(unittest.TestCase):
 def test_bh_global_step_up(self):
  from models.angles.harness import bh
  self.assertEqual(bh([.001,.04,.07,.8],.1).tolist(),[True,True,True,False])
 def test_date_cluster_not_independent_rows(self):
  from models.angles.harness import bootstrap
  import numpy as np
  a=bootstrap([1,1,-1,-1],['a','a','b','b'],reps=1000)
  self.assertEqual(a[0],0);self.assertLess(a[1],0);self.assertGreater(a[2],0)
 def test_probe_does_not_fit_future_labels(self):
  from models.angles.harness import probe
  import numpy as np
  p=np.full(600,.5);y=np.tile([0,1],300).astype(float);x=np.tile([0,1],300).astype(float);dates=np.array(['2024-01-01']*300+['2024-02-01']*300);folds=dates.astype('U7')
  ok,a,_=probe(p,y,x,dates,folds);y[300:]=1-y[300:];_,b,_=probe(p,y,x,dates,folds)
  np.testing.assert_allclose(a[ok],b[ok]);self.assertEqual(ok.sum(),300)

class V4Tests(unittest.TestCase):
 def test_cdf_tilt_exports_monotone_distribution(self):
  import numpy as np
  import pandas as pd
  from scipy.stats import norm
  from models.angles.v4 import AngleModel
  class Base:
   count=False;market='player_reception_yds';cols=[];res=np.array([0.]);band=1
   def mean(self,d):return np.full(len(d),10.)
   def scale(self,mu):return np.full(len(mu),2.)
   def prob(self,d,line):return np.clip(norm.sf(line,10,2),1e-6,1-1e-6)*np.ones(len(d))
  d=pd.DataFrame({'snap3':[.5]})
  m=AngleModel(Base(),dict(angles=['snap_share_level'],mean=[.5],scale=[1],coef=[0,0]))
  q=m.export(d)['quantiles'];np.testing.assert_allclose(q,norm.ppf(np.arange(1,100)/100,10,2),atol=1e-7)
  m.spec['coef']=[.5,0];higher=m.export(d)['quantiles'];self.assertTrue(all(a>b for a,b in zip(higher,q)))
 def test_correlation_pairwise_missing_pit(self):
  from models.angles.correlations import estimate
  import math
  r=estimate(list(range(40))+[math.nan],list(range(40))+[1],['a']*20+['b']*20+['c'])
  self.assertEqual(r['n'],40);self.assertAlmostEqual(r['value'],1)

class CapperCloseTests(unittest.TestCase):
 setUp=CapperTests.setUp
 tearDown=CapperTests.tearDown
 form=CapperTests.form
 def test_close_excludes_after_start_quotes(self):
  with app.db() as c:
   c.execute("INSERT INTO events(event_id,league,start_utc,home,away,completed,home_score,away_score) VALUES('close','nba','2026-01-02T12:00:00+00:00','H','A',1,100,90)")
   for side in ['home','away']:
    c.execute("INSERT INTO quotes(event_id,league,book,market,selection,price,fetched_at,pregame) VALUES('close','nba','B','ML',?,-110,'2026-01-02T11:59:00+00:00',1)",(side,))
   c.execute("INSERT INTO quotes(event_id,league,book,market,selection,price,fetched_at,pregame) VALUES('close','nba','B','ML','home',-900,'2026-01-02T12:01:00+00:00',1)")
  cappers.save(app,self.form(event_id='close',market='ML',selection='home',price='120'))
  cappers.grade(app)
  with app.db() as c:r=dict(c.execute('SELECT * FROM capper_picks').fetchone())
  self.assertAlmostEqual(r['close_prob'],.5);self.assertAlmostEqual(cappers.scoreboard([r])[0]['clv'],.1)
 def test_tick_invokes_capper_grading(self):
  from datetime import datetime,timezone
  with app.db() as c:
   c.execute("INSERT OR REPLACE INTO meta VALUES('last_data_update',?)",(datetime.now(timezone.utc).isoformat(),))
   c.execute("INSERT OR REPLACE INTO meta VALUES('last_iteration',?)",(datetime.now(app.PT).date().isoformat(),))
  with patch.dict(app.LEAGUES,{},clear=True), patch('app.poll_news'),patch('app.edge_log.capture_close'),patch('app.lock_forecasts'),patch('app.grade_forecasts'),patch('app.grade_tickets'),patch('app.cappers.grade') as grade, patch('outside_models.collector.run'):
   app.tick()
  grade.assert_called_once_with(app)
