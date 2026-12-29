import collections
import datetime as dt
import unittest
import real_ticket_monitor as m


class SealTrap(dict):
    def get(self, key, default=None):
        if key in ('result','market_status','status'):
            raise AssertionError('sealed outcome or status inspected')
        return super().get(key,default)


class MonitorTests(unittest.TestCase):
    def leg(self, **extra):
        return {'ticker':'KXNBAPOINTS-26NOV30BOSNYK-PLAYER20', 'side':'yes',
                'model_p':.8,'entry_ask':.75,'market_status':'final','result':'yes', **extra}

    def test_sealed_date_stops_before_result_access(self):
        for ticker in ('KXNBAPOINTS-26DEC01BOSNYK-PLAYER20', 'unknown'):
            leg=SealTrap(self.leg(ticker=ticker)); self.assertIsNone(m.take_leg(leg,'t',collections.Counter()))

    def test_cutoff_rejected_before_file_access(self):
        with self.assertRaises(ValueError): m.run(None, dt.date(2026,11,1),dt.date(2026,12,1))

    def test_no_side_and_finality(self):
        c=collections.Counter()
        r=m.take_leg(self.leg(side='no', result='yes'),'t',c)
        self.assertEqual(r['y'],0)
        self.assertIsNone(m.take_leg(self.leg(market_status='open'),'t',c))
        self.assertIsNone(m.take_leg(self.leg(result='void'),'t',c))
        self.assertIsNone(m.take_leg(self.leg(probability_source='market fallback'),'t',c))
        self.assertIsNone(m.take_leg(self.leg(side='nope'),'t',c))

    def test_price_and_probability_are_not_guessed(self):
        self.assertIsNone(m.prob(True)); self.assertIsNone(m.prob(75)); self.assertIsNone(m.prob(float('nan')))
        r=m.take_leg(self.leg(entry_ask=None,yes_ask=.6),'t',collections.Counter())
        self.assertIsNone(r['ask'])
        self.assertIsNone(m.when('2026-11-30T12:00:00'))

    def test_costs_and_paired_metrics(self):
        r=m.take_leg(self.leg(),'t',collections.Counter()); out=m.summarize([r])
        cost=.75+.07*.75*.25; stressed=.76+.07*.76*.24
        self.assertAlmostEqual(out['hypothetical_one_contract_net_dollars'],1-cost)
        self.assertAlmostEqual(out['hypothetical_roi_plus_1c'],(1-stressed)/stressed)
        self.assertAlmostEqual(out['model_brier'],.04)
        self.assertAlmostEqual(out['ask_brier'],.0625)
        self.assertIsNone(out['calibration_ci_game_clustered'])

    def test_clustered_interval_reproducible(self):
        rows=[m.take_leg(self.leg(ticker=t,result=y),'t',collections.Counter()) for t,y in
              [('KXNBAPOINTS-26NOV30BOSNYK-P20','yes'),('KXNBAPOINTS-26NOV30LALDEN-P20','no')]]
        self.assertEqual(m.clustered_ci(rows,lambda r:r['y']-r['p'],100),m.clustered_ci(rows,lambda r:r['y']-r['p'],100))

if __name__ == '__main__': unittest.main()
