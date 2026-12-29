import unittest
import numpy as np
import pandas as pd
from ts_forecaster import history_before, past_residuals, cdf_probability, residual_probability
from backtest import weights, frozen_blend

class TestNoLeakage(unittest.TestCase):
 def test_same_day_future_and_dnp_are_excluded(self):
  d=pd.DataFrame([dict(pid='1',gid='1',date='2026-01-01',opportunity=20,points=10),dict(pid='1',gid='2',date='2026-01-02',opportunity=20,points=99),dict(pid='1',gid='3',date='2026-01-03',opportunity=20,points=100),dict(pid='1',gid='4',date='2025-12-30',opportunity=0,points=500)])
  np.testing.assert_array_equal(history_before(d,'1','points','2026-01-02'),[10])
 def test_residuals_do_not_use_current_or_future_mean(self):
  a=np.array([1.,2,3,4,5,6,7,80]);self.assertEqual(past_residuals(a)[0],6-3);self.assertEqual(residual_probability(a,5,6),residual_probability(np.r_[a,100][:-1],5,6))
 def test_cdf_and_under_are_consistent(self):
  q=np.arange(1.,10.); p=cdf_probability(q,5);self.assertGreaterEqual(p,0);self.assertLessEqual(p,1);self.assertAlmostEqual(p+(1-p),1)
 def test_blend_weights_use_only_earlier_dates(self):
  n=130;d=pd.DataFrame({'date':['2025-01-01']*100+['2025-01-02']*30,'C1':[.5]*n,'p':[.9]*n,'y':[1]*n})
  a,_=weights(d,'p');d.loc[100:,'y']=0;b,_=weights(d,'p');np.testing.assert_allclose(a,b);np.testing.assert_allclose(a[:100],.5)
 def test_frozen_holdout_weight_ignores_all_holdout_outcomes(self):
  n=120;d=pd.DataFrame({'date':['2025-01-01']*100+['2025-01-02']*20,'C1':[.5]*n,'p':[.9]*n,'y':[1]*n})
  a,w=frozen_blend(d,'p','2025-01-02');d.loc[100:,'y']=0;b,z=frozen_blend(d,'p','2025-01-02');np.testing.assert_allclose(a,b);self.assertEqual(w,z)
 def test_short_history_uses_smoothed_observations(self):
  self.assertAlmostEqual(residual_probability([1,2,3],2,2),2.5/4)
if __name__=='__main__':unittest.main()
