import math
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
import equations as e
import forward_logger as log


class Equations(unittest.TestCase):
    def test_scalar_formulas_and_sides(self):
        self.assertAlmostEqual(e.b1(.8,.6),.7)
        self.assertAlmostEqual(e.b2(.8),.8**1.08/(.8**1.08+.2**1.08))
        self.assertAlmostEqual(e.b2(.2),.2**.92/(.2**.92+.8**.92))
        self.assertEqual(e.b2(.5),.5)
        self.assertAlmostEqual(e.b3(.8,.7),.8-.07*.8*.2-.05)
        a,b=e.b5(.8,.6,.4)
        self.assertAlmostEqual(a,.75); self.assertAlmostEqual(b,.85)
        self.assertLess(e.b5(.01,1,0)[0],0)
        with self.assertRaises(ValueError): e.b3(.5,.6)
        with self.assertRaises(ValueError): e.b1(float('nan'),.5)

    def test_nb(self):
        mean=5
        self.assertAlmostEqual(e.negative_binomial_at_least(mean,1),1-(1/(1+.15*mean))**(1/.15))
        self.assertEqual(e.negative_binomial_at_least(0,1),0)
        self.assertEqual(e.negative_binomial_at_least(10,0),1)
        with self.assertRaises(ValueError): e.negative_binomial_at_least(2,1.5)

    def test_copula_exact_symmetry(self):
        independent,three=e.parlay_joint([.5]*3,['a']*3)
        self.assertAlmostEqual(independent,.125)
        self.assertAlmostEqual(three,.125+3*math.asin(.15)/(4*math.pi),places=9)
        _,two=e.parlay_joint([.5]*3,['a','a','b'])
        self.assertAlmostEqual(two,.5*(.25+math.asin(.15)/(2*math.pi)),places=9)
        self.assertAlmostEqual(e.parlay_joint([.8,.7,.6],['a','b','c'])[1],.8*.7*.6)
        with self.assertRaises(ValueError):e.parlay_joint([.5],['a'])


class Logger(unittest.TestCase):
    def test_timing_sides_and_missing(self):
        now=datetime(2026,12,3,7,tzinfo=timezone.utc)
        row=dict(id=1,league='nba',event_id='1',series='x',ticker='x1',market='PROP:points',player='p',line=5.5,threshold=6,floor_strike=5.5,start_utc=(now+timedelta(hours=3)).isoformat(),fetched_at=(now-timedelta(seconds=20)).isoformat(),yes_bid=.5,yes_ask=.6,no_bid=.4,no_ask=.5,yes_bid_size=2,yes_ask_size=3,no_bid_size=4,no_ask_size=5)
        rows=log.make_rows(row,now,Mock(return_value=None))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['quote_age_seconds'],20)
        self.assertEqual(rows[0]['time_to_tip_seconds'],10800)
        self.assertIsNone(rows[0]['model_p']); self.assertIsNone(rows[0]['b1'])
        row['start_utc']=(now+timedelta(minutes=29)).isoformat()
        self.assertEqual(log.make_rows(row,now,Mock()),[])
        row['start_utc']=(now+timedelta(hours=3)).isoformat()
        row['fetched_at']=(now+timedelta(seconds=1)).isoformat()
        self.assertEqual(log.make_rows(row,now,Mock()),[])
        row['fetched_at']=now.isoformat();row['yes_bid']=.7
        rows=log.make_rows(row,now,Mock(return_value=None))
        self.assertEqual(len(rows),2)
        self.assertIsNone(rows[0]['mid'])

    def test_cutoff(self):
        now=log.CUTOFF-timedelta(hours=4)
        r={'start_utc':(log.CUTOFF-timedelta(seconds=1)).isoformat(),'fetched_at':now.isoformat()}
        self.assertEqual(log.make_rows(r,now,Mock()),[])

if __name__ == '__main__':unittest.main()
