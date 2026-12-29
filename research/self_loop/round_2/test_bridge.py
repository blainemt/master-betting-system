import copy
from datetime import timedelta
import json
import unittest

import bridge as b


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.f=dict(sport='nhl',date='2026-11-03',start='2026-11-04T00:00:00+00:00',
                    home=dict(abbreviation='NJD',location='New Jersey'),
                    away=dict(abbreviation='EDM',location='Edmonton'))
        self.m=dict(ticker='KXNHLSPREAD-26NOV03EDMNJ-NJ2',event_ticker='KXNHLSPREAD-26NOV03EDMNJ',
                    market_type='binary',status='active',result='',strike_type='greater',floor_strike=1.5,
                    title='New Jersey wins by over 1.5 goals',yes_sub_title='New Jersey wins by over 1.5 goals',
                    rules_primary='If New Jersey wins by more than 1.5 goals in the Edmonton vs New Jersey game',
                    rules_secondary='Overtime counts.')

    def test_exact_alias_orientation(self):
        sem=b.semantics(self.m,self.f,'SPREAD')
        self.assertEqual(sem['threshold'],1.5)
        self.assertTrue(sem['yes_upper'])
        m=dict(self.m,ticker='KXNHLSPREAD-26NOV03EDMNJ-EDM2',yes_sub_title='Edmonton wins by over 1.5 goals')
        sem=b.semantics(m,self.f,'SPREAD')
        self.assertEqual(sem['threshold'],-1.5)
        self.assertFalse(sem['yes_upper'])

    def test_other_day_or_swapped_fixture_abstains(self):
        self.assertIsNone(b.semantics(dict(self.m,event_ticker='KXNHLSPREAD-26NOV02EDMNJ'),self.f,'SPREAD'))
        f=dict(self.f,home=self.f['away'],away=self.f['home'])
        self.assertIsNone(b.semantics(self.m,f,'SPREAD'))

    def test_rules_title_and_semantics_rejections(self):
        for patch in [dict(rules_primary='Edmonton only'),dict(rules_secondary=''),dict(floor_strike=1),
                      dict(strike_type='less'),dict(result='no'),dict(status='settled'),
                      dict(yes_sub_title='Edmonton wins by over 1.5 goals')]:
            self.assertIsNone(b.semantics(dict(self.m,**patch),self.f,'SPREAD'),patch)

    def test_book_contra_side_size(self):
        x=b.parse_book(dict(orderbook_fp=dict(yes_dollars=[['.40','2'],['.42','3']],no_dollars=[['.55','7']])))
        self.assertEqual(x['yes_ask'],.45)
        self.assertEqual(x['yes_ask_size'],7)
        self.assertEqual(x['no_ask'],.58)
        self.assertEqual(x['no_ask_size'],3)

    def test_empty_crossed_or_invalid_book_is_not_depth(self):
        for y,n in [([],[[.4,3]]),([[.7,2]],[[.5,3]]),([[.4,0]],[[.5,3]]),([[0,2]],[[.5,3]])]:
            self.assertIsNone(b.parse_book(dict(orderbook_fp=dict(yes_dollars=y,no_dollars=n))))
        self.assertIsNone(b.parse_book(dict(yes_ask_size_fp='1000')))

    def test_actual_fee_multiplier_and_rounding(self):
        self.assertEqual(b.fee_cost(.5,dict(fee_type='quadratic',fee_multiplier=1)),.5175)
        self.assertEqual(b.fee_cost(.5,dict(fee_type='quadratic',fee_multiplier=2)),.535)
        self.assertIsNone(b.fee_cost(.5,dict(fee_type='unknown',fee_multiplier=1)))
        self.assertIsNone(b.fee_cost(.5,None))

    def test_time_and_depth_failures_stay_in_denominator(self):
        row=dict(ticker='X',semantics={},forecast={'validated':False},fixture=self.f,
                 fee=dict(fee_type='quadratic',fee_multiplier=1),
                 book=dict(yes_ask=.6,no_ask=.5,yes_ask_size=1,no_ask_size=.5),
                 metadata_receipt=dict(received_at='2026-11-03T23:00:00+00:00'),
                 book_receipt=dict(received_at='2026-11-03T23:03:00+00:00'))
        reasons=b.complete_reasons(row)
        self.assertIn('less_than_one_contract_depth',reasons)
        self.assertIn('metadata_book_span_over_120s_or_reversed',reasons)
        row['book_receipt']['received_at']=self.f['start']
        self.assertIn('not_prestart',b.complete_reasons(row))

    def test_research_forecast_is_prior_only_and_complementary(self):
        f=json.loads((b.HERE/'schema_inspection/nhl_schedule.json').read_text())['events'][0]
        teams={t['homeAway']:t['team'] for t in f['competitions'][0]['competitors']}
        fixture=dict(sport='nhl',date='2026-11-03',home=teams['home'],away=teams['away'])
        forecast=b.make_forecaster()(fixture,dict(quantity='total',threshold=6.5,yes_upper=True))
        self.assertIsNotNone(forecast)
        self.assertLess(forecast['features_asof'],fixture['date'])
        self.assertLess(forecast['residual_cutoff'],fixture['date'])
        self.assertAlmostEqual(forecast['yes_p']+forecast['no_p'],1)
        self.assertFalse(forecast['validated'])


if __name__=='__main__':
    unittest.main()
