#!/usr/bin/env python3
"""Fictional inputs only: independently probe the already-frozen R789C selector."""
import datetime as dt
import importlib.util
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
source = Path(__file__).resolve().parent.parent / 'round_789' / 'capture_future.py'
spec = importlib.util.spec_from_file_location('r789c_for_synthetic', source)
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)

SUFFIX = '26DEC03AB'
TOTAL = 'KXNCAAMBTOTAL-' + SUFFIX
GAME = 'KXNCAAMBGAME-' + SUFFIX
UTC = dt.timezone.utc

def market(k, bid='.59', ask='.61', ticker=None, subtitle=None):
    return dict(ticker=ticker or f'{TOTAL}-{k}', event_ticker=TOTAL,
                status='active', yes_sub_title=subtitle or f'Over {k} points',
                floor_strike=k, cap_strike=None, strike_type='greater',
                yes_bid_dollars=bid, yes_ask_dollars=ask)

def fixture(start='2026-12-03T18:00:00Z'):
    event = {'event_ticker': TOTAL, 'markets': [market(130.5), market(135.5, '.50', '.55'), market(140.5)]}
    game = {'event_ticker': GAME, 'markets': [
        {'ticker': GAME+'-A', 'event_ticker': GAME, 'status': 'active', 'yes_sub_title': 'Alpha', 'yes_bid_dollars': '.4', 'yes_ask_dollars': '.6'},
        {'ticker': GAME+'-B', 'event_ticker': GAME, 'status': 'active', 'yes_sub_title': 'Bravo', 'yes_bid_dollars': '.4', 'yes_ask_dollars': '.6'}]}
    schedule = [{'id':'fictional1', 'date':start, 'status':{'type':{'state':'pre'}},
                 'competitions':[{'competitors':[{'team':{'displayName':'Alpha'}}, {'team':{'displayName':'Bravo'}}]}]}]
    return schedule, [event], [game]

def run_fixture(start='2026-12-03T18:00:00Z', cutoff=dt.datetime(2026, 12, 3, 16, 0, tzinfo=UTC)):
    return c.select(*fixture(start), cutoff)

class SyntheticSelectorTests(unittest.TestCase):
    def test_native_middle_and_interpolation(self):
        out, counts = run_fixture()
        self.assertEqual(counts['selected_games'], 1)
        self.assertEqual(out[0]['middle']['strike'], 135.5)
        self.assertAlmostEqual(out[0]['forecast'], .60)
        self.assertEqual(out[0]['ask'], .55)

    def test_start_cutoff_95_minutes(self):
        cutoff=dt.datetime(2026,12,3,16,0,tzinfo=UTC)
        self.assertEqual(len(run_fixture('2026-12-03T17:35:00Z',cutoff)[0]),1)
        self.assertEqual(len(run_fixture('2026-12-03T17:34:59Z',cutoff)[0]),0)

    def test_missing_start_excluded(self):
        sd, ts, gs = fixture()
        del sd[0]['date']
        out, _ = c.select(sd, ts, gs, dt.datetime(2026,12,3,16,tzinfo=UTC))
        self.assertEqual(out, [])

    def test_duplicate_strike_rejected(self):
        with self.assertRaisesRegex(ValueError, 'duplicate strike'):
            c.ladder({'event_ticker': TOTAL, 'markets':[market(130.5),market(130.5)]})

    def test_invalid_and_crossed_quotes_are_excluded(self):
        event={'event_ticker':TOTAL,'markets':[market(130.5,'.7','.6'),market(131.5,'nan','.5'),market(132.5,'.4','.6')]}
        self.assertEqual([x['strike'] for x in c.ladder(event)],[132.5])

    def test_wrong_subtitle_is_excluded(self):
        event={'event_ticker':TOTAL,'markets':[market(130.5,subtitle='Under 130.5 points')]}
        self.assertEqual(c.ladder(event),[])

    @unittest.expectedFailure
    def test_duplicate_ticker_must_be_rejected(self):
        # R789 says to exclude duplicates: two distinct strikes sharing one market identity.
        same = TOTAL+'-SAME'
        with self.assertRaises(ValueError):
            c.ladder({'event_ticker':TOTAL,'markets':[market(130.5,ticker=same),market(135.5,ticker=same),market(140.5)]})

    @unittest.expectedFailure
    def test_exact_five_percentage_point_candidate(self):
        # The registered p - ask >= .05 criterion includes 60% - 55% exactly.
        out, _ = run_fixture()
        self.assertTrue(out[0]['candidate'], repr(out[0]['gap']))

if __name__ == '__main__':
    unittest.main(verbosity=2)
