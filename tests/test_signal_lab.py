import io
import json
import sqlite3
import unittest
from unittest.mock import patch
import numpy as np
import app
import app_picks
import edge_log
import picks
from models.lab.run import bh, correction, metrics


class SignalLabTests(unittest.TestCase):
    def test_global_bh_monotone_known_values(self):
        np.testing.assert_allclose(bh([.04,.001,.03,.9]), [.0533333333,.004,.0533333333,.9])

    def test_training_only_correction(self):
        x=np.arange(100.)[:,None]
        out,_=correction(x, x[:,0]*2, np.array([[101.],[102.]]))
        out2,_=correction(x, x[:,0]*2, np.array([[101.],[9000.]]))
        self.assertEqual(out[0],out2[0])
        self.assertTrue(np.isfinite(out).all())

    def test_native_probability_metrics_and_break_even(self):
        m,_=metrics(np.array([1.,0.]),np.array([1.,0.]),np.array([.5,.5]),np.ones(2),np.array([.8,.2]))
        self.assertAlmostEqual(m['logloss'],-np.log(.8))
        self.assertAlmostEqual(m['brier'],.04)
        self.assertAlmostEqual(m['hit_minus_110_break_even'],1-110/210)

    def test_gap_is_signed_and_recomputed_at_venue_line(self):
        l=app_picks.projection_gap(dict(projected_stat=30.,line=20.,predictive_sd=5.,selection='under'))
        self.assertEqual(l['projection_margin'],10)
        self.assertEqual(l['projection_margin_sd'],2)
        l['line']=35;app_picks.projection_gap(l)
        self.assertEqual(l['projection_margin'],-5)
        self.assertIsNone(app_picks.projection_gap(dict(line=2))['projection_margin'])
        self.assertIsNone(app_picks.projection_gap(dict(projected_stat=3,line=2,predictive_sd=0))['projection_margin_sd'])

    def test_margin_ranking_accounts_for_selection(self):
        legs=[dict(id='over',selection='over',p_model=.6,p_market=.6,projection_margin=3),dict(id='under',selection='under',p_model=.6,p_market=.6,projection_margin=-7),dict(id='unknown',p_model=.9)]
        self.assertEqual([x['id'] for x in picks.rank_legs(legs,'margin')],['under','over','unknown'])

    def test_old_ledger_migration_and_immutable_margins(self):
        c=sqlite3.connect(':memory:')
        legacy=[k for k in edge_log.PICK_COLS if k not in ('projected_stat','projection_margin','projection_margin_sd')]
        c.execute('CREATE TABLE pick_log(id INTEGER PRIMARY KEY, '+', '.join(k+' TEXT' for k in legacy)+', actual REAL, result TEXT, graded_at TEXT, close_fair REAL, close_at TEXT)')
        edge_log.init(c)
        c.execute('insert into pick_log(projected_stat,projection_margin,projection_margin_sd) values(30,10,2)')
        edge_log.init(c)
        with self.assertRaises(sqlite3.IntegrityError):c.execute('update pick_log set projection_margin=0')
        self.assertEqual(c.execute('select projected_stat,projection_margin,projection_margin_sd from pick_log').fetchone(),(30,10,2))

    def test_api_serializes_projection_fields(self):
        leg=dict(projected_stat=30,projection_margin=10,projection_margin_sd=2)
        handler=object.__new__(app.H);handler.path='/api/picks?sort=margin'
        handler.wfile=io.BytesIO();codes=[]
        handler.send_response=codes.append;handler.send_header=lambda *args:None;handler.end_headers=lambda:None
        with patch('app_picks.api_candidates',return_value=[leg]):handler.do_GET()
        self.assertEqual(codes,[200]);self.assertEqual(json.loads(handler.wfile.getvalue()),[leg])

class RuntimeCorrectionTests(unittest.TestCase):
    def test_frozen_correction_matches_offline_and_rejects_stale_or_future_base(self):
        from types import SimpleNamespace
        import pandas as pd
        from models.lab.projection import apply
        frame=pd.DataFrame({'minutes':[10.,20.]})
        model=SimpleNamespace(mean=lambda f:np.ones(len(f))*5,family='base',train_max_date='2025-01-01')
        cfg=dict(train_max_date='2025-01-01',base_family='base',base_train_max_date='2025-01-01',intercept=1.,columns=['minutes'],center=[10.],scale=[5.],coefficients=[.5])
        with patch('models.lab.projection.config',return_value=cfg):
            np.testing.assert_allclose(apply(model,frame,'nba','player_threes','2025-01-02'),[6.,7.])
            with self.assertRaises(ValueError):apply(model,frame,'nba','player_threes','2025-01-01')
            model.family='retrained'
            with self.assertRaises(ValueError):apply(model,frame,'nba','player_threes','2025-01-02')

    def test_missing_correction_preserves_baseline(self):
        from types import SimpleNamespace
        from models.lab.projection import apply
        model=SimpleNamespace(mean=lambda f:np.array([3.]))
        with patch('models.lab.projection.config',return_value=None):
            np.testing.assert_array_equal(apply(model,None,'nhl','player_points','2026-10-22'),[3.])
