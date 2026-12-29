import datetime as dt
import unittest
import capture

class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime.fromisoformat('2026-12-02T14:00:00+00:00')
        self.row={'schedule_id':'1','event_suffix':'event','start':'2026-12-03T00:00:00+00:00',
          'lower':{'strike':150,'mid':.4,'quote_time':'2026-12-02T13:50:00Z'},
          'target':{'strike':155,'bid':.2,'ask':.23,'quote_time':'2026-12-02T13:30:00Z'},
          'upper':{'strike':160,'mid':.2,'quote_time':'2026-12-02T13:55:00Z'}}
        self.source={'pilot_excluded':False,'errors':[],'selected':[self.row]}
    def test_boundaries_and_price(self):
        rows,exc=capture.transform(self.source,self.now)
        self.assertEqual(exc,{});self.assertEqual(len(rows),1)
        self.assertAlmostEqual(rows[0]['p1_yes'],.3)
        self.assertAlmostEqual(rows[0]['yes_margin_fee_proxy'],.3-.23-.07*.23*.77)
        self.assertTrue(rows[0]['yes_screen'])
        self.assertFalse(rows[0]['yes_stress'])
    def test_stale_and_future_excluded(self):
        self.row['target']['quote_time']='2026-12-02T13:30:01Z'
        self.assertEqual(capture.transform(self.source,self.now)[1],{'target not stale':1})
        self.row['target']['quote_time']='2026-12-02T13:00:00Z'
        self.row['lower']['quote_time']='2026-12-02T14:00:01Z'
        self.assertEqual(capture.transform(self.source,self.now)[1],{'future timestamp':1})
    def test_old_neighbor_and_missing_timestamp(self):
        self.row['lower']['quote_time']='2026-12-02T13:49:59Z'
        self.assertEqual(capture.transform(self.source,self.now)[1],{'neighbor not fresh':1})
        self.row['lower']['quote_time']=None
        self.assertEqual(capture.transform(self.source,self.now)[1],{'missing quote timestamp':1})
    def test_duplicate_and_pilot_rejected(self):
        self.source['selected'].append(self.row)
        with self.assertRaisesRegex(ValueError,'duplicate'):capture.transform(self.source,self.now)
        self.source['pilot_excluded']=True
        with self.assertRaisesRegex(ValueError,'pilot'):capture.transform(self.source,self.now)

if __name__=='__main__':unittest.main()
