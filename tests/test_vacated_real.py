import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from models.lab import vacated
from models.lab.vacated_real import pra_quotes, per_row, summary, pra_pass


class RealClosingTests(unittest.TestCase):
    def test_proxy_same_book_all_components_and_pregame_only(self):
        db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
        db.execute('CREATE TABLE prop_lines(sport,event_id,commence_time,home,away,snapshot_ts,book,market,player,line,over_price,under_price)')
        rows=[]
        for book,parts in [('a',[('player_points',20.5),('player_rebounds',5.5),('player_assists',4.5)]),('b',[('player_points',21.5)])]:
            for market,line in parts:rows.append(('basketball_nba','e','2025-01-01T20:00:00Z','H','A','2025-01-01T19:50:00Z',book,market,'One Player',line,-120,-110))
        # A later in-play component must never replace a valid pregame quote.
        rows.append(('basketball_nba','e','2025-01-01T20:00:00Z','H','A','2025-01-01T20:01:00Z','a','player_points','One Player',99.5,-110,-110))
        db.executemany('INSERT INTO prop_lines VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',rows)
        p=pra_quotes(db);db.close()
        self.assertEqual(len(p),1);self.assertEqual(p[0]['line'],30.5);self.assertEqual(p[0]['book'],'a');self.assertEqual(p[0]['over_price'],-110)

    def test_real_roi_fair_roi_and_model_side(self):
        rows=[dict(y=1,pb=.4,pa=.6,market_p=.55,actual_over_decimal=2.,actual_under_decimal=1.8,cluster_date='2025-01-01',gid='g')]
        a=per_row(rows)
        self.assertEqual(a.pb_hit.iloc[0],0);self.assertEqual(a.pa_hit.iloc[0],1)
        self.assertAlmostEqual(a.pa_priced_roi.iloc[0],1)
        self.assertAlmostEqual(a.pa_fair_roi.iloc[0],1/.55-1)
        self.assertAlmostEqual(a.market_logloss.iloc[0],-np.log(.55))
        rows[0]['market_p']=None
        a=per_row(rows);self.assertNotIn('market_logloss',a);self.assertNotIn('pa_fair_roi',a);self.assertIn('neutral_proxy_logloss',a)

    def test_date_bootstrap_deterministic(self):
        rows=[dict(y=i%2,pb=.4,pa=.6,market_p=.5,actual_over_decimal=1.9,actual_under_decimal=1.9,cluster_date='2025-01-0'+str(1+i//2),gid=str(i)) for i in range(6)]
        a=summary(rows);b=summary(rows)
        self.assertEqual(a,b);self.assertEqual(a['dates'],3);self.assertEqual(a['n'],6)
        self.assertLessEqual(a['ci95']['pa_hit'][0],a['metrics']['pa_hit'])

    def test_subset_retention_requires_confirmation_and_roi(self):
        good=dict(n=10,ci95=dict(pa_priced_roi=[.01,.1],logloss_lift=[.001,.01]),q_values=dict(pa_priced_roi=.05))
        self.assertTrue(pra_pass(good,good))
        bad=dict(good,ci95=dict(pa_priced_roi=[-.01,.1],logloss_lift=[.001,.01]))
        self.assertFalse(pra_pass(good,bad));self.assertFalse(pra_pass(good,{'n':0}))

    def test_demotion_blocks_runtime_and_repromotion(self):
        class Model:
            family='test';train_max_date='2024-01-01'
        cfg=dict(status='kept',base_family='test',base_train_max_date='2024-01-01',train_max_date='2024-01-01',columns=['x'],center=[0],scale=[1],coefficients=[2],intercept=1)
        status=dict(absent=['b'],flags=[])
        context=dict(status=status,features={'a':dict(x=1,count=1)},roster=[])
        with tempfile.TemporaryDirectory() as td,patch.object(vacated,'ROOT',Path(td)):
            folder=Path(td)/'models/lab/artifacts';folder.mkdir(parents=True)
            (folder/'vacated_nba_player_points_rebounds_assists.json').write_text(json.dumps(cfg))
            (folder/'vacated_runtime_policy.json').write_text(json.dumps(dict(blocked_markets=[dict(sport='nba',market='player_points_rebounds_assists',reason='test demotion')])))
            self.assertEqual(vacated.runtime_delta('nba','player_points_rebounds_assists',{'x':1},status,cfg),0)
            means,meta=vacated.adjust_daily(Model(),[10.],'nba','player_points_rebounds_assists','2025-01-01',context,['a'])
            self.assertEqual(means[0],10.);self.assertEqual(meta[0]['vacated_adj'],0)
            self.assertIn('research-only',meta[0]['flags'][0])
            with self.assertRaisesRegex(ValueError,'demotion'):vacated.promote('nba','player_points_rebounds_assists','learned')
            with patch.object(vacated,'snapshot_status',return_value=status),patch.object(vacated,'raw',side_effect=AssertionError('blocked market loaded history')):
                self.assertEqual(vacated.prepare_daily('nba',[],'2025-01-01')['features'],{})

    def test_discrete_real_line_probabilities_condition_out_pushes(self):
        from odds_hist.models import probability
        class Distribution:
            def sf(self,line,mu):
                return np.where(np.asarray(line)>=2,.4,.6)
        # P(over)=.4, P(under)=.4, P(push)=.2 at integer strike 2.
        self.assertAlmostEqual(probability(Distribution(),np.array([2.]),np.array([2.]),True)[0],.5)
