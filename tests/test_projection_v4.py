"""Small scientific-contract tests; no local datasets required."""
import unittest
import numpy as np
import pandas as pd
from scipy.stats import poisson,nbinom
from models.projection_v4.fit import train_mask, block
from models.projection_v4.panels import lag_features
from models.projection_v4.metrics import probability,bh,decompose,cluster_ci

class ProjectionV4Tests(unittest.TestCase):
    def test_walkforward_strict_cutoff(self):
        d=pd.DataFrame({'date':['2024-12-30','2025-01-01','2025-01-02'],'asof':['2024-12-01','2024-12-30','2025-01-01']})
        self.assertEqual(train_mask(d,'2025-01-01').tolist(),[True,False,False])
        d.loc[0,'asof']='2024-12-30'
        self.assertFalse(train_mask(d,'2025-01-01').iloc[0])

    def test_features_ignore_current_and_future_outcomes(self):
        d=pd.DataFrame({'gid':['1','2','3','4'],'pid':['p']*4,'team':['t']*4,'date':['2024-01-01','2024-01-03','2024-01-05','2024-01-07'],'home':[1,0,1,0],'opportunity':[10.,20.,30.,40.],'points':[5.,8.,12.,20.]})
        a,cols=lag_features(d,'opportunity','points');d.loc[2:,['opportunity','points']]=10000
        b,_=lag_features(d,'opportunity','points')
        np.testing.assert_allclose(a.loc[2,cols].astype(float),b.loc[2,cols].astype(float),equal_nan=True)
        self.assertEqual(a.loc[2,'asof'],'2024-01-03')

    def test_same_day_repeat_cannot_enter_fit(self):
        d=pd.DataFrame({'gid':['1','2','3'],'pid':['p']*3,'team':['t']*3,'date':['2024-01-01','2024-01-03','2024-01-03'],'home':[1,0,1],'opportunity':[10.,20.,30.],'points':[5.,8.,12.]})
        f,_=lag_features(d,'opportunity','points')
        self.assertEqual(f.loc[2,'asof'],'2024-01-03')
        self.assertFalse(train_mask(f,'2024-01-04').iloc[2])
        self.assertTrue(train_mask(f,'2024-01-04').iloc[1])

    def test_half_line_and_integer_push(self):
        mu=np.array([3.,3.]);lines=np.array([2.5,3.])
        p=probability(mu,lines,kind='poisson')
        self.assertAlmostEqual(p[0],poisson.sf(2,3))
        self.assertAlmostEqual(p[1],poisson.sf(3,3)/(1-poisson.pmf(3,3)))
        self.assertNotAlmostEqual(p[1],poisson.sf(3,3))

    def test_nfl_january_belongs_to_game_id_season(self):
        d=pd.DataFrame({'gid':['2024_18_A_B','2025_18_A_B','2025_01_A_B'],'date':['2025-01-05','2026-01-04','2025-09-07']})
        self.assertEqual(block(d,'nfl').tolist(),['secondary','primary','primary'])

    def test_bh(self):
        np.testing.assert_allclose(bh([.01,.04,.03,1]),[.04,.053333333333,.053333333333,1])
        self.assertEqual(bh([]),[])

    def test_negbin_sanity(self):
        p=probability(np.array([1.,4.,9.]),np.array([3.5]*3),.3)
        self.assertTrue(np.all(np.diff(p)>0));self.assertTrue(np.all((p>0)&(p<1)))
        self.assertAlmostEqual(p[1],nbinom.sf(3,1/.3,1/(1+.3*4)))
        np.testing.assert_allclose(probability([2.],[2.5],0),probability([2.],[2.5],kind='poisson'))

    def test_oracle_math(self):
        r=decompose([12.,24.],[3.,6.],[2.,4.],[3.,3.])
        self.assertEqual(r['mse'],90.)
        self.assertEqual(r['oracle_opportunity_mse'],22.5)
        self.assertEqual(r['oracle_rate_mse'],40.)
        self.assertEqual(r['opportunity_share'],.75)
        a=decompose([0.,2.],[0.,1.],[1.,1.],[1.,1.])
        self.assertEqual(a['oracle_rate_undefined_zero_opportunity'],1)

    def test_cluster_seed_reproducible(self):
        a=cluster_ci(['a','a','b','c'],[1.,-1.,2.,3.],reps=100)
        self.assertEqual(a,cluster_ci(['a','a','b','c'],[1.,-1.,2.,3.],reps=100))

if __name__=='__main__':unittest.main()
