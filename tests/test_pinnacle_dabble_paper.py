import json, os, sqlite3, tempfile, unittest
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import edge_log
import pinnacle_dabble_paper as pd
import dabble_payouts as dp
from recorder.storage import connect, insert

NOW = datetime(2026, 10, 21, 11, 5, tzinfo=timezone.utc)



class _FrozenDT(datetime):
    """Freeze the generator and logger at the same fixture time."""
    FROZEN = None
    @classmethod
    def now(cls, tz=None):
        return cls.FROZEN.replace(tzinfo=None) if tz is None else cls.FROZEN.astimezone(tz)

class PinnacleDabbleTests(unittest.TestCase):
    def setUp(self):
        _FrozenDT.FROZEN = NOW
        for module in ('edge_log', 'pinnacle_dabble_paper'):
            clock = patch(module + '.datetime', _FrozenDT)
            clock.start()
            self.addCleanup(clock.stop)
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        self.env = patch.dict(os.environ, MB_DATA_DIR=str(self.root), MB_SNAPSHOT_DB=str(self.root/'snapshots.db')); self.env.start()
        connect().close(); self.path = self.root/'app.db'
        @contextmanager
        def db():
            c = sqlite3.connect(self.path); c.row_factory = sqlite3.Row
            try:
                with c: yield c
            finally: c.close()
        self.a = type('App', (), {'db': staticmethod(db)})()
        with db() as c:
            edge_log.init(c); c.execute('CREATE TABLE events(event_id TEXT, start_utc TEXT)')
            c.execute("INSERT INTO events VALUES('e','2026-10-22T12:00:00Z')"); c.execute("INSERT INTO events VALUES('old','2026-10-21T10:00:00Z')")

    def tearDown(self):  self.env.stop(); self.tmp.cleanup()

    def quote(self, book, over, under, at='2026-10-21T11:00:00+00:00', line=4.5, event='e', player='P'):
        with connect() as c:
            for side, price in (('over', over), ('under', under)):
                if price is not None:
                    insert(c, 'line_snapshot', source=book, league='nba', event_id=event, market='PROP:player_assists', player=player, selection=side, line=line, price=price, fetched_at=at, slot='T-6h')

    def test_power_devig_even(self):
        self.assertAlmostEqual(pd.power_devig(.5, .5), .5)

    def test_qualifying_leg_frozen_once(self):
        self.quote('Dabble', -150, 120); self.quote('Pinnacle', -170, 140, at='2026-10-21T11:03:00+00:00')
        legs = pd.generate(self.a, NOW)
        self.assertEqual(len(legs), 1); self.assertEqual(legs[0]['selection'], 'over'); self.assertGreaterEqual(legs[0]['p'], .58)
        self.assertEqual(pd.generate(self.a, NOW), [])
        with self.a.db() as c: row = dict(c.execute('SELECT * FROM pick_log').fetchone())
        self.assertIn(pd.TAG, json.loads(row['flags'])); self.assertEqual(row['venue'], 'Dabble')

    def test_below_threshold_strike_mismatch_window_and_started(self):
        self.quote('Dabble', -110, -110); self.quote('Pinnacle', -115, -105)  # fair < .58
        self.quote('Dabble', -150, 120, player='Q'); self.quote('Pinnacle', -170, 140, player='Q', line=5.5)  # different strike
        self.quote('Dabble', -150, 120, player='R'); self.quote('Pinnacle', -170, 140, player='R', at='2026-10-21T10:30:00+00:00')  # >10 min apart
        self.quote('Dabble', -150, 120, event='old'); self.quote('Pinnacle', -170, 140, event='old')  # already started
        self.assertEqual(pd.generate(self.a, NOW), [])

    def test_side_must_be_offered_on_dabble(self):
        self.quote('Dabble', None, 120); self.quote('Pinnacle', -170, 140)
        self.assertEqual(pd.generate(self.a, NOW), [])

    def test_review_gate(self):
        std = json.dumps(dict(adjustment='standard'))
        rows = [dict(event_id=str(i), start_utc='2026-10-22T02:00:00Z', flags=json.dumps([std]), result='win' if i % 10 < 7 else 'loss', market_nv=.6) for i in range(40)]
        rows.append(dict(event_id='x', start_utc='2026-10-22T02:00:00Z', flags='[]', venue_price=-400, result='win', market_nv=.8))  # lopsided price: flagged
        rows.append(dict(event_id='solo', start_utc='2026-10-25T02:00:00Z', flags=json.dumps([std]), result='win', market_nv=.6))  # only game that day
        r = pd.review(rows)
        self.assertEqual(r['n'], 40); self.assertAlmostEqual(r['hit_rate'], .7); self.assertAlmostEqual(r['break_even'], 3**-.5)
        self.assertEqual(r['frozen_flagged_adjusted'], 1); self.assertEqual(r['frozen_same_game_only'], 1)
        self.assertAlmostEqual(pd.review(rows, 13, 'hedge')['break_even'], dp.break_even(13, 'hedge'))

    def test_leg_multipliers(self):
        self.assertEqual(dp.leg_multiplier(120, -120), (1.1, dp.BOOSTED))
        self.assertEqual(dp.leg_multiplier(-120, 120), (.9, dp.SHIELDED))
        self.assertEqual(dp.leg_multiplier(112, -111), (1.0, dp.STANDARD))
        self.assertEqual(dp.leg_multiplier(102, -101), (1.0, dp.STANDARD))
        self.assertEqual(dp.leg_multiplier(-385, 396), (.5, dp.SHIELDED))
        self.assertEqual(dp.leg_multiplier(110, None), (None, dp.ADJUSTED))
        self.assertAlmostEqual(dp.leg_break_even(2, 'all_in', 1.1), 3**-.5/1.1)
        self.assertIsNone(dp.leg_break_even(multiplier=None))
        self.assertIsNone(dp.leg_break_even(multiplier=.1))
        self.assertAlmostEqual(dp.leg_break_even(5, 'hedge', 1.1), dp.break_even(5, 'hedge')/1.1)
        self.assertEqual(dp.classify(112, -111), (dp.STANDARD, dp.DEFAULT_BREAK_EVEN))

    def test_freeze_inferred_multiplier(self):
        self.quote('Dabble', 120, -120)
        self.quote('Pinnacle', -170, 140)
        leg = pd.generate(self.a, NOW)[0]
        d = pd._details(leg)
        self.assertEqual(d['adjustment'], dp.BOOSTED)
        self.assertEqual(d['leg_multiplier'], 1.1)
        self.assertAlmostEqual(d['leg_break_even'], 3**-.5/1.1)
        self.assertEqual(d['inferred_flag'], dp.INFERRED_FLAG)

    def test_review_uses_each_leg_break_even(self):
        # Every game has the same 55% hit rate: clustering has no sampling
        # variation, and this clears boosted BE but not standard BE.
        rows = [dict(event_id=str(game), start_utc='2026-10-22T02:00:00Z',
                     flags=json.dumps([json.dumps({'dabble_other_side': -120})]),
                     venue_price=120, result='win' if leg < 11 else 'loss')
                for game in range(10) for leg in range(20)]
        r = pd.review(rows)
        self.assertEqual(r['n'], 200)
        self.assertEqual(r['frozen_boosted'], 200)
        self.assertEqual(r['frozen_unknown'], 0)
        self.assertAlmostEqual(r['mean_leg_break_even'], 3**-.5/1.1)
        self.assertLess(r['hit_ci95'][0], r['break_even'])
        self.assertTrue(r['hit_gate'])
        rows.append(dict(event_id='shield', start_utc='2026-10-22T02:00:00Z',
                         flags=json.dumps([json.dumps({'dabble_other_side': 120})]),
                         venue_price=-120, result='loss'))
        r = pd.review(rows)
        self.assertEqual(r['n'], 201)
        self.assertEqual(r['frozen_shielded'], 1)
        self.assertAlmostEqual(r['mean_leg_break_even'],
                               (200 * 3**-.5/1.1 + 3**-.5/.9)/201)

    def test_joint_entry_math(self):
        self.assertAlmostEqual(dp.entry_payout(2, 'all_in', (1., .9)), 2.7)
        self.assertAlmostEqual(dp.entry_payout(2, 'all_in', (1.1, 1.)), 3.3)
        self.assertAlmostEqual(dp.entry_ev([.6, .6], [1, 1]), .6*.6*3-1)
        self.assertFalse(dp.leg_is_positive(.62, .5))
        self.assertTrue(dp.leg_is_positive(.55, 1.1))
        self.assertIsNone(dp.leg_break_even(2, 'all_in', 1.1, [(.6, .9)]))
        self.assertIsNone(dp.leg_break_even(2, 'all_in', .5, [(.6, .9)]))
        self.assertIsNone(dp.entry_ev([.6, .6], [1, None]))
        self.assertIsNone(dp.entry_payout(13))
        self.assertIsNone(dp.entry_break_even_product(2, [None, 1]))
        self.assertIsNone(dp.leg_break_even(2, 'all_in', 1, [(.6, None)]))

    def test_joint_review_pairs_by_contribution_within_day(self):
        def row(event, p, m, result='win', day='22'):
            return dict(event_id=event, start_utc=f'2026-10-{day}T02:00:00Z',
                        flags=json.dumps([json.dumps(dict(leg_multiplier=m, pinnacle_fair=p))]),
                        market_nv=.1, result=result)
        rows = [row('a', .8, 1.1), row('a', .7, 1), row('b', .6, .9, 'loss'),
                row('c', .6, 1), row('d', .9, 1, day='23')]
        joint = pd.review(rows)['joint']
        self.assertEqual(joint['n_pairs'], 2)
        self.assertAlmostEqual(joint['mean_entry_ev'],
                               (dp.entry_ev([.8, .6], [1.1, 1]) + dp.entry_ev([.7, .6], [1, .9]))/2)
        self.assertEqual(joint['pair_hit_rate'], .5)
        self.assertAlmostEqual(joint['mean_required_product_break_even'], (1/3.3 + 1/2.7)/2)
        self.assertEqual(pd.review([])['joint']['n_pairs'], 0)

    def test_observed_payouts_and_bands(self):
        for n, multipliers, payout in [
                (2, [.5, 1.0], 2.1), (2, [.6, 1.0], 2.1),
                (2, [.7, 1.0], 2.1), (2, [.9, 1.0], 2.7),
                (2, [.5, .6], 1.6), (2, [1.0, 1.5], 4.5),
                (3, [1.1, 1, 1], 6*1.1)]:
            self.assertAlmostEqual(dp.entry_payout(n, 'all_in', multipliers), payout)
        self.assertIsNone(dp.entry_payout(2, 'all_in', [.9, .9]))
        self.assertIsNone(dp.entry_payout(3, 'all_in', [.5, 1, 1]))
        for price, other, boost, shield, confidence in [(120, -120, 1.1, .9, 'medium'),
                (131, -130, 1.1, .7, 'low'), (140, -143, 1.2, .7, 'low'),
                (229, -227, 1.2, .6, 'low'), (276, -270, 1.5, .5, 'low')]:
            self.assertEqual(dp.leg_tier(price, other)['multiplier'], boost)
            self.assertEqual(dp.leg_tier(other, price)['multiplier'], shield)
            self.assertEqual(dp.leg_tier(price, other)['confidence'], confidence)
        self.assertTrue(dp.leg_is_positive(.84, .5))
        self.assertFalse(dp.floor_lifted(3, [.5]))
        self.assertEqual(dp.payout_flags(3), ['floor unknown for n!=2'])
        self.assertEqual(dp.payout_flags(2, [.5, .6]), ['two-shield floor unconfirmed'])
        self.assertAlmostEqual(dp.entry_payout(2, 'all_in', [.5, .6]), 1.6)

    def test_floor_pair_report_without_logging(self):
        with self.a.db() as c:
            c.execute("INSERT INTO events VALUES('second','2026-10-22T12:00:00Z')")
        self.quote('Dabble', 276, -270)
        self.quote('Pinnacle', 900, -1000)
        self.quote('Dabble', -110, -110, event='second')
        self.quote('Pinnacle', -170, 140, event='second')
        report = pd.floor_report(now=NOW)
        self.assertEqual(len(report), 1)
        self.assertGreater(report[0]['joint_ev'], 0)
        with patch('edge_log.log_legs') as log:
            self.assertEqual(pd.generate_floor(self.a, NOW), [])
            log.assert_not_called()
        with self.a.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM pick_log').fetchone()[0], 0)

    def test_unknown_payouts_excluded_from_review_and_pairs(self):
        def row(event, m):
            return dict(event_id=event, start_utc='2026-10-22T02:00:00Z',
                        flags=json.dumps([json.dumps(dict(leg_multiplier=m))]),
                        market_nv=.8, result='win')
        r = pd.review([row('a', .9), row('b', .9), row('c', .8)])
        self.assertEqual(r['n'], 2)
        self.assertAlmostEqual(r['mean_leg_break_even'], dp.leg_break_even(2, 'all_in', .9))
        self.assertEqual(r['joint']['n_pairs'], 0)
        options = [dict(event_id=str(i), multiplier=.9, fair=.9) for i in range(2)]
        self.assertEqual(pd._floor_pairs(options), [])

    def test_floor_nonqualifying(self):
        self.quote('Dabble', -110, -110)
        self.quote('Pinnacle', -110, -110)
        self.quote('Dabble', -110, -110, event='old')
        self.quote('Pinnacle', -110, -110, event='old')
        self.assertEqual(pd.floor_report(now=NOW), [])
        self.assertEqual(pd.generate_floor(self.a, NOW), [])

    def test_config_break_evens(self):
        self.assertAlmostEqual(dp.DEFAULT_BREAK_EVEN, 3**-.5)
        self.assertAlmostEqual(dp.break_even(6, 'all_in'), 40**(-1/6))
        self.assertIsNone(dp.break_even(13, 'all_in'))
        self.assertEqual(dp.classify(100, 100)[0], dp.STANDARD); self.assertEqual(dp.classify(-385, 396)[0], dp.SHIELDED)
        self.assertIn('Dabble 2-pick All-In (57.7%)', dp.chip_styles())

if __name__ == '__main__':
    unittest.main()
