import json
import unittest

import source_reconciliation as s


class SourceTests(unittest.TestCase):
    def fixture(self):
        return dict(date='2026-11-02', sport='nba', event_id='h'), dict(home_abbr='HOU', away_abbr='BOS')

    def market(self, **kwargs):
        raw = dict(floor_strike=208.5, strike_type='greater', market_type='binary',
                   rules_primary='Over 208.5 total points', rules_secondary='Final official result',
                   status='active', result='', yes_sub_title='Over 208.5 points')
        return dict(kalshi_event='KXNBATOTAL-26NOV02BOSHOU', league='nba', event_id='',
                    market='TOTAL', ticker='KXNBATOTAL-26NOV02BOSHOU-209', raw_json=json.dumps(raw)) | kwargs

    def test_exact_token_and_native_id(self):
        f, event = self.fixture()
        self.assertEqual(s.ladder_constraint(self.market(), f, event), (208.5, True))
        self.assertIsNone(s.ladder_constraint(self.market(event_id='wrong'), f, event))
        self.assertIsNone(s.ladder_constraint(self.market(kalshi_event='KXNBATOTAL-26NOV01BOSHOU'), f, event))

    def test_both_spread_orientations(self):
        f, event = self.fixture()
        raw = json.loads(self.market()['raw_json'])
        raw.update(floor_strike=3.5, yes_sub_title='Houston wins by over 3.5 points',
                   rules_primary='If Houston wins by more than 3.5 points, the market resolves Yes.')
        m = self.market(market='SPREAD', ticker='KXNBASPREAD-26NOV02BOSHOU-HOU4',
                        kalshi_event='KXNBASPREAD-26NOV02BOSHOU', raw_json=json.dumps(raw))
        self.assertEqual(s.ladder_constraint(m, f, event), (3.5, True))
        self.assertEqual(s.ladder_constraint(m | dict(ticker='KXNBASPREAD-26NOV02BOSHOU-BOS4'), f, event), (-3.5, False))

    def test_unknown_settlement_or_integer_is_refused(self):
        f, event = self.fixture()
        m = self.market()
        raw = json.loads(m['raw_json'])
        raw['floor_strike'] = 208
        self.assertIsNone(s.ladder_constraint(m | dict(raw_json=json.dumps(raw)), f, event))
        raw['floor_strike'] = 208.5
        raw['strike_type'] = 'less'
        self.assertIsNone(s.ladder_constraint(m | dict(raw_json=json.dumps(raw)), f, event))

    def test_aliases_do_not_merge_distinct_los_angeles_teams(self):
        self.assertNotEqual(s.aliases('LAC', 'nba'), s.aliases('LAL', 'nba'))
        self.assertEqual(s.aliases('GS', 'nba'), s.aliases('GSW', 'nba'))


if __name__ == '__main__':
    unittest.main()
