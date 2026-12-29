"""Small synthetic checks of the frozen M1 numerical and time guards."""
import unittest
import numpy as np
import pandas as pd
from scipy.stats import norm
from models.projection_v4.metrics import probability
from models.methods_m1.core import (prob, invert_market, conformal_confidence,
                                     training_rows, bootstrap, bh, features)

class MethodsM1Tests(unittest.TestCase):
    def test_nb_market_inversion(self):
        mu=np.array([.8,2.,7.,25.]);line=np.array([.5,2.,6.5,25.]);alpha=np.array([.1,.3,.05,.2])
        target=prob(mu,line,alpha)
        np.testing.assert_allclose(invert_market(line,target,alpha),mu,rtol=1e-7)
        np.testing.assert_allclose(target, [probability(m,l,a) for m,l,a in zip(mu,line,alpha)])
        target=prob(mu,line,0.)
        np.testing.assert_allclose(invert_market(line,target),mu,rtol=1e-7)

    def test_normal_inversion_and_continuity(self):
        line=np.array([30.5,60.5]);sd=np.array([10.,25.]);mu=np.array([40.,75.])
        p=prob(mu,line,sigma=sd)
        np.testing.assert_allclose(invert_market(line,p,sigma=sd),mu)
        # Integer strike excludes the entire push bin.
        p=prob(np.array([42.]),np.array([40.]),sigma=np.array([9.]))
        over=norm.sf((40.5-42)/9);under=norm.cdf((39.5-42)/9)
        self.assertAlmostEqual(p[0],over/(over+under))
        self.assertAlmostEqual(prob([40.],[40.],sigma=[.001])[0],.5)

    def test_conformal_confidence_monotone(self):
        r=np.linspace(0,3,100)
        c=conformal_confidence(np.arange(7.),np.ones(7),0,np.ones(7,bool),r)
        self.assertTrue(np.all(np.diff(c)>=0));self.assertEqual(c[0],0.)
        self.assertLess(c[-1],1.)
        self.assertEqual(conformal_confidence([5.],[1.],[0.],[False],r)[0],0.)

    def test_walk_forward_guard(self):
        d=pd.DataFrame({'date':['2023-11-01','2024-02-02','2024-11-01','2025-11-01','2026-10-01'],
                        'gid':['2023a','2023b','2024a','2025a','2026a']})
        for sport in ['nba','nhl','nfl']:
            s=training_rows(d,sport,2024,'2024-07-01')
            self.assertEqual(s.index.tolist(),[0,1])
            p=training_rows(d,sport,2025,'2025-07-01')
            self.assertEqual(p.index.tolist(),[0,1,2])
            self.assertTrue((p.date<'2025-07-01').all())
            # F must never fit P, even though P is chronologically earlier.
            f=training_rows(d,sport,2026,'2026-07-01')
            self.assertEqual(f.index.tolist(),[0,1,2])

    def test_cluster_bootstrap_reproducible(self):
        g=['a','a','b','c'];v=[1.,1.,-1.,.5]
        a=bootstrap(g,v,200);self.assertEqual(a,bootstrap(g,v,200))
        # Duplicating every observation preserves whole-game ratio draws exactly.
        self.assertEqual(a,bootstrap(np.repeat(g,2),np.repeat(v,2),200))
        self.assertEqual(bootstrap([],[],200)['p'],1.)

    def test_bh(self):
        np.testing.assert_allclose(bh([.01,.04,.03,.8]),[.04,.053333333333,.053333333333,.8])
        np.testing.assert_allclose(bh([1.,1.]),[1.,1.])

    def test_feature_exclusions(self):
        d=pd.DataFrame({c:[1.] for c in ['stat','opportunity','starter','targets','pp_toi','rate_raw','rate_num',
            'snap_pct','pass_rate','actual','y','team_index','opp_ewm3','snap_pct_ewm5','o_ridge','r_xgb',
            'rate_den','prior_depth','home','blowout','total_line']})
        self.assertEqual(set(features(d,'nfl')),{'opp_ewm3','snap_pct_ewm5','o_ridge','r_xgb','rate_den','prior_depth','home','blowout','total_line'})
        self.assertNotIn('blowout',features(d,'nba'))

if __name__=='__main__':unittest.main()
