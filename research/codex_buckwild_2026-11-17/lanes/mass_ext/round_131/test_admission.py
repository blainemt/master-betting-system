#!/usr/bin/env python3
"""Synthetic records only: these do not authenticate any actual source."""
import copy, hashlib, unittest
from decimal import Decimal
from admission import admit,economics,Rejected

def receipt():
 p=b'invented body'; return {'payload':p,'sha256':hashlib.sha256(p).hexdigest(),'observed_at':'2025-02-01T16:50:00Z','ingested_at':'2025-02-01T16:51:00Z'}
def example():
 r=dict(game='G1',ticker='T1',market='points',participant='P1',rules_id='same-v1',strike='20.5',side='yes',ask='.51',ask_size='3',decision_at='2025-02-01T17:00:00Z',game_start='2025-02-01T19:00:00Z',settlement=1,identity_verified=True,rules_verified=True,settlement_final=True,exclusion_checked=True)
 r['native']={'side':'yes','ticker':'T1','ask':'.51','ask_size':'3','receipt':receipt()}
 b={k:r[k] for k in ('game','market','participant','rules_id','strike','side')}
 b.update(independence_id='B1',over_decimal='1.9',under_decimal='1.9',receipts=[receipt(),receipt()])
 r['books']=[b,copy.deepcopy(b)];r['books'][1]['independence_id']='B2'
 return r

class Checks(unittest.TestCase):
 def test_yes_no(self):
  r=example();self.assertTrue(admit(r));r['side']='no';r['native']['side']='no'
  for b in r['books']: b['side']='no'
  self.assertTrue(admit(r))
 def test_mutations_rejected(self):
  cases=[('zero depth',lambda r:r.update(ask_size=0)),('negative depth',lambda r:r['native'].update(ask_size=-1)),('wrong native side',lambda r:r['native'].update(side='no')),('wrong ticker',lambda r:r['native'].update(ticker='other')),('late native ingest',lambda r:r['native']['receipt'].update(ingested_at='2025-02-01T17:00:01Z')),('late component',lambda r:r['books'][0]['receipts'][1].update(ingested_at='2025-02-01T17:00:01Z')),('changed payload',lambda r:r['native']['receipt'].update(payload=b'alt')),('stale',lambda r:r['native']['receipt'].update(observed_at='2025-02-01T16:29:59Z')),('wrong strike',lambda r:r['books'][0].update(strike='21.5')),('wrong rules',lambda r:r['books'][0].update(rules_id='other')),('missing under',lambda r:r['books'][0].pop('under_decimal')),('duplicate book',lambda r:r['books'][1].update(independence_id='B1')),('blank book',lambda r:r['books'][0].update(independence_id='')),('unknown finality',lambda r:r.update(settlement_final=False)),('unknown exclusion',lambda r:r.update(exclusion_checked=False)),('NaN ask',lambda r:r.update(ask='NaN')),('boolean depth',lambda r:r.update(ask_size=True)),('same start',lambda r:r.update(game_start=r['decision_at'])),('no receipt',lambda r:r['books'][0].update(receipts=[])),('naive timestamp',lambda r:r.update(decision_at='2025-02-01T17:00:00')),('void',lambda r:r.update(settlement=None)),('late observed',lambda r:r['books'][0]['receipts'][0].update(observed_at='2025-02-01T17:01:00Z'))]
  for name,change in cases:
   with self.subTest(name=name):
    r=example();change(r)
    with self.assertRaises(Rejected): admit(r)
 def test_cross_split(self):
  with self.assertRaises(Rejected):admit(example(),{'G1'})
 def test_split_and_seal(self):
  r=example()
  with self.assertRaises(Rejected):admit(r,split='validation')
  with self.assertRaises(Rejected):admit(r,split='holdout')
  r['game_start']='2026-11-02T19:00:00Z';r['decision_at']='2026-11-02T17:00:00Z'
  with self.assertRaises(Rejected):admit(r)
 def test_economics(self):
  result=economics('.50',1,'.01');self.assertEqual(result['profit'],Decimal('0.472507'));self.assertEqual(result['cost'],Decimal('0.527493'))
  with self.assertRaises(Rejected):economics('.99',1,'.01')
  with self.assertRaises(Rejected):economics('.995',1,'.01')
 def test_boundary(self):
  r=example();r['native']['receipt']['observed_at']='2025-02-01T16:30:00Z';self.assertTrue(admit(r))
if __name__=='__main__': unittest.main(verbosity=2)
