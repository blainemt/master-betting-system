import unittest
from copy import deepcopy
import numpy as np
from team_score import fit, ladder, simulate


def games():
    return [
        {'game_id':'a','home_team':'A','away_team':'B','start':'2025-11-01T00:00:00Z','available_at':'2025-11-01T03:00:00Z','home_score':101,'away_score':95,'home_rest_minus_away':1},
        {'game_id':'b','home_team':'B','away_team':'C','start':'2025-11-02T00:00:00Z','available_at':'2025-11-02T03:00:00Z','home_score':110,'away_score':106,'home_rest_minus_away':-1},
        {'game_id':'c','home_team':'C','away_team':'A','start':'2025-11-03T00:00:00Z','available_at':'2025-11-03T03:00:00Z','home_score':120,'away_score':105,'home_rest_minus_away':0},
        {'game_id':'d','home_team':'A','away_team':'C','start':'2025-11-04T00:00:00Z','available_at':'2025-11-04T03:00:00Z','home_score':98,'away_score':112,'home_rest_minus_away':0}]

ASOF='2025-11-05T00:00:00Z'

class ScoreTests(unittest.TestCase):
    def test_fit_is_order_independent(self):
        rows=games(); a=fit(rows,ASOF); b=fit(list(reversed(rows)),ASOF)
        np.testing.assert_allclose(a.beta,b.beta,atol=0,rtol=0)
        np.testing.assert_allclose(a.residual_cov,b.residual_cov,atol=0,rtol=0)

    def test_no_unavailable_or_protected_training(self):
        rows=games(); rows[0]['available_at']=ASOF
        with self.assertRaises(ValueError): fit(rows,ASOF)
        rows=games(); rows[0]['available_at']='2026-08-01T00:00:00Z'
        with self.assertRaises(ValueError): fit(rows,'2026-08-02T00:00:00Z')
        with self.assertRaises(ValueError): fit(games(),'2026-08-02T00:00:00Z')
        rows=games(); rows[0]['available_at']=rows[0]['start']
        with self.assertRaises(ValueError): fit(rows,ASOF)

    def test_duplicate_bad_identity_and_scores_rejected(self):
        rows=games(); rows.append(deepcopy(rows[0]))
        with self.assertRaises(ValueError): fit(rows,ASOF)
        rows=games(); rows[0]['away_team']='A'
        with self.assertRaises(ValueError): fit(rows,ASOF)
        rows=games(); rows[0]['home_score']=float('nan')
        with self.assertRaises(ValueError): fit(rows,ASOF)
        rows=games(); rows[0]['home_score']=95
        with self.assertRaises(ValueError): fit(rows,ASOF)

    def test_joint_sample_and_monotone_complements(self):
        model=fit(games(),ASOF)
        sample=simulate(model,'A','B',0,seed=145)
        np.testing.assert_array_equal(sample,simulate(model,'A','B',0,seed=145))
        for kind,thresholds in [('home_margin',[-10,0,10]),('total',[190,210,230]),('home_total',[95,105,115]),('away_total',[95,105,115])]:
            rows=ladder(sample,kind,thresholds)
            self.assertTrue(all(a['yes'] >= b['yes'] for a,b in zip(rows,rows[1:])))
            self.assertTrue(all(r['yes']+r['no']==1 for r in rows))
        margin=(sample[:,0]>sample[:,1]); over=(sample.sum(axis=1)>210)
        self.assertLessEqual(float(np.mean(margin & over)), min(float(np.mean(margin)),float(np.mean(over))))

    def test_input_and_game_identity_validation(self):
        model=fit(games(),ASOF)
        with self.assertRaises(ValueError): simulate(model,'A','Z',0)
        with self.assertRaises(ValueError): simulate(model,'A','A',0)
        with self.assertRaises(ValueError): simulate(model,'A','B',0,draws=9999)
        with self.assertRaises(ValueError): ladder(np.array([[1,float('nan')]]),'total',[10])
        with self.assertRaises(ValueError): ladder(np.array([[1,2]]),'total',[float('nan')])
        with self.assertRaises(ValueError): fit(games(),'2025-11-05T00:00:00')

if __name__=='__main__': unittest.main()
