import datetime as dt
import unittest
import collector as c

class CollectorTest(unittest.TestCase):
    def setUp(self):
        self.start=dt.datetime(2026,11,23,20,tzinfo=c.UTC)
        self.now=dt.datetime(2026,11,23,19,tzinfo=c.UTC)
        self.row={'league':'nfl','event_id':'1','start_utc':self.start.isoformat(),'ticker':'T','kalshi_event':'E','market':'PROP:player_receptions','player':'P','line':2.5,'yes_ask':.7,'no_ask':.4,'yes_ask_size':1,'no_ask_size':2,'fetched_at':'2026-11-23T18:00:00+00:00'}
    def test_latest_before_filter(self):
        prior=dict(self.row); new=dict(self.row, fetched_at='2026-11-23T18:30:00+00:00',no_ask=.7)
        rows,bad=c.latest([prior,new],'1',self.start,self.now)
        self.assertEqual(rows[0]['no_ask'],.7); self.assertFalse(c.eligible(rows[0],self.start))
    def test_ambiguous_and_conflicting_identity(self):
        rows,bad=c.latest([self.row,dict(self.row,no_ask=.5)],'1',self.start,self.now)
        self.assertEqual(rows,[]); self.assertEqual(bad,['T'])
        rows,bad=c.latest([self.row,dict(self.row,start_utc='2026-11-23T21:00:00+00:00')],'1',self.start,self.now)
        self.assertEqual(rows,[]); self.assertEqual(bad,['T'])
    def test_depth_price_and_boundaries(self):
        self.assertTrue(c.eligible(self.row,self.start))
        for n in [0,None,-1]: self.assertFalse(c.eligible(dict(self.row,no_ask_size=n),self.start))
        for p in [.30,.45,.90]: self.assertTrue(c.eligible(dict(self.row,no_ask=p),self.start))
        for p in [.14,.60,.98,float('nan')]: self.assertFalse(c.eligible(dict(self.row,no_ask=p),self.start))
    def test_time_and_future_receipts(self):
        old=dict(self.row,fetched_at='2026-11-23T06:00:00+00:00')
        future=dict(self.row,fetched_at='2026-11-23T19:30:00+00:00')
        self.assertEqual(c.latest([old,future],'1',self.start,self.now)[0],[])
        self.assertFalse(c.eligible(dict(self.row,fetched_at=self.start.isoformat()),self.start))
    def test_grade_never_leaks(self):
        with self.assertRaisesRegex(RuntimeError,'sealed'): c.grade_gate(c.GRADE_AFTER-dt.timedelta(microseconds=1))
        with self.assertRaisesRegex(RuntimeError,'BLOCKED'): c.grade_gate(c.GRADE_AFTER)


class GradeTest(unittest.TestCase):
    def test_no_early_file_or_network_access(self):
        import grade
        def bomb(_): raise AssertionError('network called')
        with self.assertRaisesRegex(RuntimeError,'sealed'):
            grade.grade('/file-that-must-not-be-opened','/does-not-exist',now=c.GRADE_AFTER-dt.timedelta(seconds=1),fetch=bomb)
    def test_known_cost_and_cluster_interval(self):
        import grade
        import numpy as np
        start=dt.datetime(2026,11,29,20,tzinfo=c.UTC)
        legs=[{'game':str(i),'start':start,'hit':i%2,'ask':.4,'mid_no':.5} for i in range(10)]
        s=grade.stats(legs,np.random.default_rng(1192026))
        self.assertEqual((s['n'],s['games'],s['hits']),(10,10,5))
        self.assertAlmostEqual(s['roi'],(.5-(.4+.07*.4*.6))/(.4+.07*.4*.6))
        self.assertIsNotNone(s['roi_ci90'])
        self.assertAlmostEqual(s['hit_minus_mid_no'],0)
    def test_underpowered_no_interval(self):
        import grade
        import numpy as np
        start=dt.datetime(2026,11,29,20,tzinfo=c.UTC)
        s=grade.stats([{'game':'1','start':start,'hit':1,'ask':.4,'mid_no':.5}],np.random.default_rng(1))
        self.assertEqual(s['p_two_sided'],1)
        self.assertIsNone(s['lcb90'])

if __name__=='__main__': unittest.main()
