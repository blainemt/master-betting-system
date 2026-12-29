"""Meaningful accounting, dependence, timing and confidence-bound checks."""
import importlib.util
import itertools
import math
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from near_lock import covering_wheel, quote_cost, wilson, kelly, NearLock
from study import bounds, ticket_value, leg_prob, day, arm_summary


class StrategyTests(unittest.TestCase):
    def test_coverage_for_arbitrary_misses(self):
        for n,c in [(18,3),(24,4),(46,4)]:
            wheel=covering_wheel(n,12,c)
            counts=[sum(i in t for t in wheel) for i in range(n)]
            self.assertEqual(counts,[c]*n)
            for missed in itertools.combinations(range(n),3):
                survivors=sum(not(set(t)&set(missed)) for t in wheel)
                self.assertGreaterEqual(survivors,max(0,12-3*c))
            self.assertLessEqual(max(map(len,wheel))-min(map(len,wheel)),1)
            self.assertEqual(len({tuple(sorted(t)) for t in wheel}),12)

    def test_price_retention_is_on_payout(self):
        a=.01;r=.8
        cost=quote_cost(a,r)
        self.assertAlmostEqual(cost,a/r+.07*(a/r)*(1-a/r))
        self.assertLess(1/cost,r/a)
        self.assertIsNone(quote_cost(.9,.22))

    def test_pending_never_disappears(self):
        self.assertEqual(bounds([{'y':1},{'y':None}],.1),(0,10))
        self.assertEqual(bounds([{'y':0},{'y':None}],.1),(0,0))
        self.assertEqual(bounds([{'y':1},{'y':1}],.1),(10,10))

    def test_no_probability_from_market(self):
        r=dict(model_p=None,ask=.99,league='nba',mode='pregame')
        self.assertIsNone(leg_prob(r,[],'2026-11-01'))

    def test_settlement_is_prior_to_decision_day(self):
        r=dict(model_p=.95,league='nba',mode='pregame')
        future=dict(r,y=0,settled_date='2026-11-02')
        self.assertAlmostEqual(leg_prob(r,[future],'2026-11-02'),.92)
        self.assertAlmostEqual(leg_prob(r,[future],'2026-11-03'),.95+(-.95)/41-.03*40/41)

    def test_wilson_is_not_perfect_after_few_wins(self):
        self.assertLess(wilson(20,20)[0],.85)
        self.assertGreater(wilson(160,165)[0],.93)
        self.assertLess(wilson(160,165)[0],.95)
        self.assertEqual(wilson(0,0),[0,1])

    def test_no_edge_means_no_kelly(self):
        self.assertEqual(kelly(.02,40),0)
        self.assertAlmostEqual(kelly(.04,40),.6/39)

    def test_date_dst(self):
        self.assertEqual(day('2026-11-02T07:30:00Z'),'2026-11-01')
        self.assertEqual(day('2026-11-02T08:30:00Z'),'2026-11-02')

    def test_shared_packet_risk_aggregates_once_per_slate(self):
        rows=[dict(lo=0,hi=0,active=1),dict(lo=2,hi=2,active=1)]
        s=arm_summary(rows,['2026-11-02']*2,.05)
        self.assertAlmostEqual(s['log_growth'],0)
        self.assertEqual(s['dates'],1)

    def test_infeasible_quote_holds_cash(self):
        r=ticket_value([dict(ask=.99,y=0)],.22)
        self.assertFalse(r['active'])
        self.assertEqual(r['lo'],1)


if __name__=='__main__':unittest.main()
