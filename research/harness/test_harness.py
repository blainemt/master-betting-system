"""Adversarial tests of information boundaries and financial settlement."""
import unittest
import numpy as np
import pandas as pd
from .core import Feature, audit, date_splits, scores, wilson, reliability, promotion_gate
from .calibration import Calibrator, EventConformal
from .finance import kalshi_fee,kalshi_settle,dabble_settle


def evidence(n=160):
 days=pd.date_range('2024-01-01',periods=n,tz='UTC')
 return pd.DataFrame({'row_id':[f'r{i:05}' for i in range(n)],'event_id':[f'g{i}' for i in range(n)],
  'sport':'nba','market':'points','side':'over','captured_at':(days+pd.Timedelta(hours=12)).astype(str),
  'start_at':(days+pd.Timedelta(hours=20)).astype(str),'label_end':(days+pd.Timedelta(days=1)).astype(str),
  'label_known_at':(days+pd.Timedelta(days=2)).astype(str),'prior_at':(days-pd.Timedelta(days=1)).astype(str),
  'x':np.arange(n,dtype=float),'y':np.arange(n)%2,'evidence':'observed_audited','line':9.5})


class BoundaryTests(unittest.TestCase):
 def setUp(self):self.d=evidence();self.f=[Feature('x','historical_scores','prior_at','strict_prior: lagged')]
 def test_valid_audit(self):self.assertTrue(audit(self.d,self.f)['passed'])
 def test_categorical_timestamp_audit_and_splits(self):
  self.d=evidence(400)
  for c in ('captured_at','start_at','label_end','label_known_at','prior_at'):
   self.d[c]=pd.Categorical(self.d[c])
  self.assertTrue(audit(self.d,self.f)['passed'])
  split,_=date_splits(self.d,'2024-11-01','2025-02-01',gap_days=3)
  self.assertGreater(len(split['test']),20)
 def test_future_feature_rejected(self):
  self.d.loc[0,'prior_at']=self.d.loc[0,'start_at']
  with self.assertRaisesRegex(ValueError,'future'):audit(self.d,self.f)
 def test_equal_feature_capture_rejected(self):
  self.d.loc[0,'prior_at']=self.d.loc[0,'captured_at']
  with self.assertRaises(ValueError):audit(self.d,self.f)
 def test_unknown_timestamp_rejected(self):
  self.d.loc[0,'prior_at']=None
  with self.assertRaises(ValueError):audit(self.d,self.f)
 def test_forbidden_actual_minutes(self):
  self.d['minutes_played']=30.
  with self.assertRaisesRegex(ValueError,'post-event'):audit(self.d,[Feature('minutes_played','box','prior_at','identity')])
 def test_close_market_in_pure_rejected(self):
  with self.assertRaises(ValueError):audit(self.d,[Feature('x','price','prior_at','identity',True)])
 def test_reconstruction_cannot_certify(self):
  self.d['evidence']='reconstructed'
  with self.assertRaises(ValueError):audit(self.d,self.f,require_live=True)
 def test_duplicate_snapshot_rejected(self):
  with self.assertRaises(ValueError):audit(pd.concat([self.d,self.d.iloc[:1]]),self.f)
 def test_embargo_and_late_publication(self):
  self.d=evidence(400)
  split,meta=date_splits(self.d,'2024-11-01','2025-02-01',gap_days=3)
  for name,right in zip(['train','calibration','conformal','selection'],meta['boundaries']):
   z=self.d.iloc[split[name]];bound=pd.Timestamp(right)-pd.Timedelta(days=3)
   self.assertTrue((pd.to_datetime(z.label_known_at,utc=True)<bound).all())
  groups=[set(self.d.iloc[ix].event_id) for ix in split.values()]
  self.assertTrue(all(not a&b for i,a in enumerate(groups) for b in groups[i+1:]))
 def test_multiple_rungs_do_not_inflate_wilson_n(self):
  d=pd.concat([self.d]*10,ignore_index=True);d['row_id']=np.arange(len(d)).astype(str)
  row=reliability(d,np.full(len(d),.95))[0]
  self.assertEqual(row['independent_event_n'],len(self.d));self.assertEqual(row['contracts'],len(d))
 def test_missing_evidence_blocks_promotion(self):
  g=promotion_gate(audit_ok=False,paired_loss_ci=[-.1,-.01],tail_certified=True,roi_ci=[.01,.1],clv_ci=[.01,.1],prospective=True)
  self.assertFalse(g['promoted'])


class ProbabilityTests(unittest.TestCase):
 def test_invalid_scores_cannot_be_clipped_into_validity(self):
  for p in ([1.2],[-.2],[np.nan],[[.5]],[.5,.5]):
   with self.assertRaises(ValueError):scores([1],p)
 def test_scores_and_wilson(self):
  self.assertAlmostEqual(scores([0,1],[.5,.5])['brier'],.25)
  self.assertAlmostEqual(scores([0,1],[.5,.5])['log_loss'],np.log(2))
  self.assertLess(wilson(10,10)[0],.8)
 def test_calibrators_bounded_and_monotone(self):
  p=np.linspace(.01,.99,300);y=(np.arange(300)%5 < (p*5)).astype(int)
  for name in ('platt','isotonic','beta'):
   c=Calibrator(name).fit(p,y);q=c.predict(p)
   self.assertTrue(((q>0)&(q<1)).all());self.assertTrue((np.diff(q)>=-1e-8).all())
 def test_conformal_counts_events_not_rungs(self):
  d=evidence();d=pd.concat([d,d],ignore_index=True);p=np.where(d.y, .7,.3)
  c=EventConformal().fit(d,p)
  self.assertEqual(c.n,160);self.assertFalse(c.evaluate(d,p)['certifies_tail_probability'])


class SettlementTests(unittest.TestCase):
 def test_effective_fee_rounding(self):
  self.assertAlmostEqual(kalshi_fee(.5),.0175)
  self.assertAlmostEqual(kalshi_fee(.1),.0063)
  self.assertAlmostEqual(kalshi_fee(.5,effective='2026-02-05'),.02)
  self.assertAlmostEqual(kalshi_fee(.5,100),1.75)
  self.assertEqual(kalshi_fee(.5,role='maker'),0.)
  self.assertAlmostEqual(kalshi_fee(.5,role='maker',multiplier=2),.0088)
 def test_observed_liquidity_required(self):
  with self.assertRaises(ValueError):kalshi_settle(ask=.5,size=None,contracts=1,y=1)
  with self.assertRaises(ValueError):kalshi_settle(ask=.5,size=1,contracts=2,y=1)
 def test_void_refunds_settlement_cash_but_fee_remains(self):
  r=kalshi_settle(ask=.5,size=1,contracts=1,y=.5)
  self.assertAlmostEqual(r['net'],-.0175)
 def test_dabble_gross_and_partial_payout(self):
  r=dabble_settle([1,1,0],stake=5,payout_table={'0':2.5,'1':1.25})
  self.assertAlmostEqual(r['net'],1.25);self.assertEqual(r['hit'],0)
 def test_unknown_void_adjustment_rejected(self):
  with self.assertRaises(ValueError):dabble_settle([1,None],stake=5,payout_table={'0':3})


if __name__=='__main__':unittest.main()
