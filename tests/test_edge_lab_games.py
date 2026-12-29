"""Frozen-family guards, using synthetic data only."""
import unittest
from unittest.mock import patch
import numpy as np
from edge_lab.games import adjust, no_vig, settle, decimal, metrics
from edge_lab.games_models import folds, transform, predict
from edge_lab.games_data import consensus,features
from edge_lab.games_rules import trigger


class GamesTests(unittest.TestCase):
    def rows(self):
        return [dict(id=f'G{i+1:03d}',p=1.,N=0,eligible=False,price_assumed=False,N_2025_plus=0,ROI_2025_plus=None) for i in range(173)]

    def test_bh_keeps_all_173_noneligible_p_one(self):
        r=self.rows();r[0].update(p=.0001,N=400,eligible=True,N_2025_plus=10,ROI_2025_plus=.1)
        r[1]['p']=.00001
        adjust(r)
        self.assertEqual(len(r),173);self.assertEqual(r[1]['p'],1.)
        self.assertAlmostEqual(r[0]['q'],.0173);self.assertEqual(r[0]['verdict'],'SURVIVES')
        self.assertTrue(all(x['q']==1 for x in r[1:]))

    def test_assumed_price_excluded_and_small_n(self):
        r=self.rows();r[0].update(p=.0001,N=400,eligible=True,price_assumed=True,N_2025_plus=50,ROI_2025_plus=1.)
        r[1].update(p=.0001,N=29,eligible=True)
        adjust(r)
        self.assertEqual(r[0]['p'],1);self.assertEqual(r[0]['verdict'],'price_assumed-report-only')
        self.assertEqual(r[1]['p'],1)

    def test_integer_spread_total_push_and_units(self):
        self.assertEqual(settle(24,21,-3,'spread','home',-110),0)
        self.assertEqual(settle(24,21,-3,'spread','away',120),0)
        self.assertEqual(settle(24,21,45,'total','over',-110),0)
        self.assertEqual(settle(24,21,45,'total','under',-110),0)
        self.assertEqual(settle(25,21,-3,'spread','away',120),-1)
        self.assertAlmostEqual(settle(25,21,-3,'spread','home',-110),100/110)
        bets=[dict(profit=v,event_key=str(i),season=2025,date='2025-01-01',hit=None if v==0 else float(v>0),no_vig=.5) for i,v in enumerate([0.,1.,-1.])]
        m=metrics(bets,np.random.SeedSequence(20261021))
        self.assertEqual(m['N'],3);self.assertEqual(m['ROI'],0)

    def test_moneyline_no_vig_and_tie(self):
        self.assertAlmostEqual(no_vig(-150,130),(.6)/(.6+1/2.3))
        self.assertAlmostEqual(no_vig(-150,130)+no_vig(130,-150),1)
        self.assertAlmostEqual(decimal(-200),1.5)
        self.assertIsNone(settle(21,21,None,'moneyline','home',-110))

    def test_folds_and_preprocessing_no_lookahead(self):
        seasons=np.repeat([2020,2021,2022,2023,2024],3)
        for season,tr,te in folds(seasons):
            self.assertTrue(np.all(seasons[tr]<season));self.assertTrue(np.all(seasons[te]==season))
        a,b=transform([[1,np.nan],[3,4]],[[1000,np.nan]])
        self.assertEqual(b[0,0],998);self.assertEqual(a.shape,(2,4));self.assertEqual(b.shape,(1,4))
        self.assertEqual(b[0,1],0)

    def test_walkforward_predictions_ignore_test_outcomes(self):
        # Mock the tree estimator to isolate season plumbing; real deterministic
        # offset logistic/ridge still fit only earlier observations.
        class Tree:
            best_iteration=1
            def __init__(self,**kw):pass
            def fit(self,x,y,**kw):self.mean=float(np.mean(y));return self
            def predict_proba(self,x,base_margin):
                p=np.full(len(x),self.mean);return np.column_stack((1-p,p))
        rng=np.random.default_rng(12);x=rng.normal(size=(500,3));y=rng.integers(0,2,500);p=np.full(500,.5)
        seasons=np.repeat([2020,2021,2022,2023],[150,150,150,50])
        with patch('edge_lab.games_models.XGBClassifier',Tree):
            a=predict(x,y,p,seasons);changed=y.copy();changed[450:]=1-changed[450:];b=predict(x,changed,p,seasons)
        self.assertEqual(a,b);self.assertEqual(len(a),50)

    def test_consensus_offered_line_and_no_outcome_input(self):
        q=[dict(source=s,book_or_source=s,line=l) for s,l in [('a',-3),('b',-4)]]
        self.assertEqual(consensus(q)[0]['line'],-3)

    def test_early_rule_uses_frozen_rating_and_key_direction(self):
        t=dict(family='NFL spread key',sport='NFL',rule='absolute home spread = 3 (key 3, offset +0)',pick='underdog',market='spread')
        self.assertEqual(trigger(t,{},dict(line=-3)),('away',None))
        t.update(family='early staleness',rule='both teams within first 2 regular-season games; prior-rating total gap >= sport threshold',market='total')
        e=dict(features=dict(pred_margin=3,pred_total=50,home_count=2,away_count=2))
        self.assertEqual(trigger(t,e,dict(line=45)),('over',None))
        e['features']['away_count']=3;self.assertEqual(trigger(t,e,dict(line=45)),(None,None))


if __name__=='__main__':unittest.main()
