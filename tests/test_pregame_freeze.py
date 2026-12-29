"""Freezing is pregame-only; scheduled freezes fire on T-6h/T-2h/T-60m slots."""
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import app
import app_picks
import edge_log
import pregame_freeze
from tests.test_app_picks import AppPicksTests


class PregameFreezeTests(unittest.TestCase):
    def setUp(self):
        AppPicksTests.setUp(self)
        hook = patch('pregame_freeze.freeze_early_season_spreads')
        hook.start()
        self.addCleanup(hook.stop)
    tearDown = AppPicksTests.tearDown
    fixture = AppPicksTests.fixture

    def leg(self, **kw):
        return dict(dict(league='nba', event_id='g', player='Good', market='PROP:player_points', selection='over', line=20.5,
                         book='Bovada', price=-110, p_model=.6, p_market=.52, p=.57, flags=[]), **kw)

    def set_start(self, delta):
        start = (datetime.now(timezone.utc)+delta).isoformat()
        with app.db() as c: c.execute('UPDATE events SET start_utc=?', (start,))
        return start

    def count(self, table='pick_log'):
        with app.db() as c: return c.execute(f'SELECT count(*) FROM {table}').fetchone()[0]

    def test_started_event_not_frozen_but_flagged(self):
        self.fixture(); self.set_start(-timedelta(minutes=1))
        leg = self.leg()
        self.assertEqual(edge_log.log_legs(app, [leg]), 0)
        self.assertTrue(leg['started']); self.assertIn('started', leg['flags'])
        self.assertEqual(self.count(), 0)

    def test_events_table_beats_stale_leg_start(self):
        self.fixture(); self.set_start(-timedelta(hours=1))
        far = (datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
        edge_log.surface(app, [self.leg(start_utc=far)], 'props')
        self.assertEqual(self.count(), 0)

    def test_unknown_start_not_frozen(self):
        self.fixture()
        self.assertEqual(edge_log.log_legs(app, [self.leg(event_id='nope')]), 0)
        self.assertEqual(self.count(), 0)

    def test_future_event_frozen_with_pregame_shown_at(self):
        self.fixture(); start = self.set_start(timedelta(hours=2))
        self.assertEqual(edge_log.log_legs(app, [self.leg()]), 1)
        with app.db() as c:
            row = c.execute('SELECT shown_at,start_utc,model_prob,blended_prob FROM pick_log').fetchone()
            shown = row[0]
            self.assertEqual(row[1], start)
            self.assertEqual(tuple(row[2:]), (.6, .57))
        self.assertLess(shown, start)

    def test_frozen_row_is_settled_by_daily_grader(self):
        from models.iterate import grade_pending
        self.fixture(); start = self.set_start(timedelta(hours=2))
        edge_log.log_legs(app, [self.leg(ranking_source='scheduled_pregame', freeze_slot='T-2h')])
        with app.db() as c:
            c.execute('UPDATE events SET completed=1,home_score=100,away_score=90')
        with patch('models.real_entries.load'), patch('models.real_entries.report'), \
             patch('models.real_kalshi.load'), patch('models.real_kalshi.report'), \
             patch.object(app, 'box_stat', return_value=25):
            grade_pending(app)
        with app.db() as c:
            row = c.execute('SELECT result,actual,start_utc,model_prob,freeze_slot FROM pick_log').fetchone()
        self.assertEqual(tuple(row), ('win', 25, start, .6, 'T-2h'))

    def test_mixed_batch_keeps_only_pregame(self):
        self.fixture(); self.set_start(timedelta(hours=1))
        with app.db() as c:
            c.execute("INSERT INTO events(event_id,league,start_utc,home,away,home_abbr,away_abbr,state,completed,status) VALUES('late','nba',?,'A','B','A','B','in',0,'In Progress')", ((datetime.now(timezone.utc)-timedelta(minutes=30)).isoformat(),))
        self.assertEqual(edge_log.log_legs(app, [self.leg(), self.leg(event_id='late')]), 1)
        with app.db() as c: self.assertEqual([r[0] for r in c.execute('SELECT event_id FROM pick_log')], ['g'])

    def test_ticket_with_started_leg_not_logged(self):
        self.fixture(); self.set_start(-timedelta(minutes=5))
        edge_log.log_ticket(app, [self.leg(leg_key='k')], {'p_joint': .5, 'ev': .1, 'stake': 5, 'payouts': {0: 3}}, 'Dabble', 'all_in')
        self.assertEqual(self.count('ticket_log'), 0); self.assertEqual(self.count(), 0)

    def test_ticket_all_pregame_logged(self):
        self.fixture(); self.set_start(timedelta(hours=3))
        edge_log.log_ticket(app, [self.leg(leg_key='k')], {'p_joint': .5, 'ev': .1, 'stake': 5, 'payouts': {0: 3}}, 'Dabble', 'all_in')
        self.assertEqual(self.count('ticket_log'), 1)

    def test_due_slots(self):
        start = datetime(2026, 10, 21, 2, tzinfo=timezone.utc)
        self.assertEqual(pregame_freeze.due(start, start-timedelta(hours=7)), [])
        self.assertEqual(pregame_freeze.due(start, start-timedelta(hours=5)), ['T-6h'])
        self.assertEqual(pregame_freeze.due(start, start-timedelta(minutes=30), {'T-6h', 'T-2h'}), ['T-60m'])
        self.assertEqual(pregame_freeze.due(start, start), [])

    def test_scheduled_run_freezes_once_per_slot_pregame(self):
        self.fixture(); self.set_start(timedelta(hours=5))
        with patch('app_picks.candidates', side_effect=lambda a, d, lg='': [self.leg()]), \
             patch('edge_log.enrich', side_effect=lambda a, ls, *x, **k: ls), \
             patch('app_picks.api_rankings', return_value={}) as rankings:
            first = pregame_freeze.run(app)
            second = pregame_freeze.run(app)
        self.assertEqual(list(first.values()), [1]); self.assertEqual(second, {})
        self.assertEqual(rankings.call_count, 1)
        with app.db() as c:
            self.assertEqual([r[0] for r in c.execute('SELECT slot FROM pregame_freeze_run')], ['T-6h'])
            self.assertEqual(c.execute("SELECT ranking_source FROM pick_log").fetchone()[0], 'scheduled_pregame')
            self.assertEqual(c.execute('SELECT freeze_slot FROM pick_log').fetchone()[0], 'T-6h')
        # Next slot opens: identical probabilities still have a distinct slot identity.
        with patch('pregame_freeze.datetime') as dt, patch('app_picks.candidates', side_effect=lambda a, d, lg='': [self.leg()]), \
             patch('edge_log.enrich', side_effect=lambda a, ls, *x, **k: ls), patch('app_picks.api_rankings', return_value={}):
            dt.now.return_value = datetime.now(timezone.utc)+timedelta(hours=3, minutes=30)
            self.assertEqual(len(pregame_freeze.run(app)), 1)

    def test_scheduled_run_ignores_started_and_far_events(self):
        self.fixture(); self.set_start(-timedelta(minutes=10))
        with patch('app_picks.candidates') as cand:
            self.assertEqual(pregame_freeze.run(app), {})
        cand.assert_not_called()

    def test_empty_model_capture_retries_and_counts_each_event(self):
        self.fixture(); start = self.set_start(timedelta(hours=5))
        with app.db() as c:
            c.execute("INSERT INTO events(event_id,league,start_utc,home,away,state,completed) VALUES('empty','nba',?,'C','D','pre',0)", (start,))
        missing = self.leg(event_id='empty', p_model=None)
        with patch('app_picks.candidates', return_value=[self.leg(), missing]), \
             patch('edge_log.enrich', side_effect=lambda a, ls: ls), \
             patch('app_picks.api_rankings', return_value={}), \
             patch.object(app, 'model_prob', return_value=None):
            pregame_freeze.run(app)
        with app.db() as c:
            counts = dict(c.execute('SELECT event_id,frozen FROM pregame_freeze_run'))
        self.assertEqual(counts, {'g': 1, 'empty': 0})
        # A later local prediction arrival is a new pregame observation, not an
        # UPDATE to the original NULL-model row or a repeat of the complete event.
        with patch('app_picks.candidates', return_value=[self.leg(), missing]), \
             patch('edge_log.enrich', side_effect=lambda a, ls: ls), \
             patch('app_picks.api_rankings', return_value={}), \
             patch.object(app, 'model_prob', return_value=.65):
            self.assertEqual(list(pregame_freeze.run(app).values()), [1])
        with app.db() as c:
            self.assertEqual(dict(c.execute('SELECT event_id,frozen FROM pregame_freeze_run')), {'g': 1, 'empty': 1})
            self.assertEqual([r[0] for r in c.execute("SELECT model_prob FROM pick_log WHERE event_id='empty' ORDER BY id")], [None, .65])

    def test_ledger_captures_calibration_aliases_and_deduplicates(self):
        import json
        self.fixture(); self.set_start(timedelta(hours=5))
        leg = self.leg(entry_snapshot_json=json.dumps({'prob_source': 'model', 'receipt': 'immutable-source'}))
        leg['model_prob'] = leg.pop('p_model')
        leg['market_nv'] = leg.pop('p_market')
        with patch('engine.cal_blend.cal_prob', return_value=.61):
            self.assertEqual(edge_log.log_legs(app, [leg]), 1)
            self.assertEqual(edge_log.log_legs(app, [leg]), 0)
        with app.db() as c:
            row = c.execute('SELECT model_prob,market_nv,cal_p,blended_prob,entry_snapshot_json FROM pick_log').fetchone()
            self.assertEqual(tuple(row[:4]), (.6, .52, .61, .57))
            self.assertEqual(json.loads(row[4])['capture_probabilities']['cal_p'], .61)
            self.assertEqual(json.loads(row[4])['receipt'], 'immutable-source')
            self.assertEqual(json.loads(row[4])['prob_source'], 'model')
            with self.assertRaises(__import__('sqlite3').IntegrityError):
                c.execute('UPDATE pick_log SET cal_p=.9')

    def test_future_timestamp_does_not_allow_completed_or_graded_capture(self):
        self.fixture(); self.set_start(timedelta(hours=5))
        with app.db() as c: c.execute('UPDATE events SET completed=1')
        with patch.object(app, 'model_prob', side_effect=AssertionError('no post-result prediction')):
            self.assertEqual(edge_log.log_legs(app, [self.leg(p_model=None)]), 0)
        with app.db() as c: c.execute('UPDATE events SET completed=0')
        self.assertEqual(edge_log.log_legs(app, [self.leg(result='win')]), 0)
        self.assertEqual(self.count(), 0)


if __name__ == '__main__':
    unittest.main()
