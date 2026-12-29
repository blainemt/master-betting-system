"""Data-free checks of the actual shared registry's NBA game binding."""
import copy
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from models import registry
from models import nba_event_forecasts as bound


class RegistryDailyIdentityTests(unittest.TestCase):
    def setUp(self):
        self.event = dict(league='nba', event_id='SYNTHETIC_GAME', home_abbr='H', away_abbr='A',
                          start_utc='2099-01-02T02:00:00+00:00')
        self.player = dict(display='Synthetic Player', athlete_id='12345', team='H',
                           event_id='SYNTHETIC_GAME', markets={
                               'player_points': dict(mean=2., pmf=[.1, .1, .2, .3, .3])})
        self.payload = dict(league='nba', date='2099-01-01', players={'synthetic player': self.player})
        self.days = {('nba', '2099-01-01'): self.payload}
        self.load = patch.object(bound.runtime, '_load', side_effect=lambda lg, day: self.days.get((lg, day)))
        self.load.start()
        self.addCleanup(self.load.stop)
        self.legacy = SimpleNamespace(ok=True, predict=Mock(return_value=.23))
        self.rt = patch.dict(registry.RT, nba=self.legacy)
        self.rt.start()
        self.addCleanup(self.rt.stop)

    def prob(self, side='over', line=2.5, event=None):
        return registry.prop_side_prob(event or self.event, 'player_points', side, line, 'Synthetic Player')

    def test_valid_direct_and_registry_fn_values(self):
        self.assertAlmostEqual(registry.v2_prob(self.event, 'player_points', 2.5, 'Synthetic Player'), .6)
        self.assertAlmostEqual(registry.prop_prob(self.event, 'player_points', 2.5, 'Synthetic Player'), .6)
        self.assertAlmostEqual(self.prob(), .6)
        self.assertAlmostEqual(self.prob('under'), .4)
        self.assertAlmostEqual(registry.make_model_fn('nba')(
            self.event, 'PROP:player_points', 'over', 2.5, 'Synthetic Player'), .6)
        self.legacy.predict.assert_not_called()

    def test_wrong_game_cannot_use_same_team_or_legacy(self):
        self.player['event_id'] = 'OTHER_GAME'
        for side in ('over', 'under'):
            self.assertIsNone(self.prob(side))
        self.assertIsNone(registry.prop_prob(self.event, 'player_points', 2.5, 'Synthetic Player'))
        self.assertIsNone(registry.v2_prob(self.event, 'player_points', 2.5, 'Synthetic Player'))
        self.legacy.predict.assert_not_called()

    def test_missing_conflicting_identities_fail_closed(self):
        changes = [dict(event_id=None), dict(team=None), dict(team='OTHER'), dict(athlete_id=None),
                   dict(athlete_id='bad'), dict(display='Another Player')]
        for changed in changes:
            with self.subTest(changed=changed):
                self.payload['players']['synthetic player'] = dict(self.player, **changed)
                self.assertIsNone(self.prob())
        self.payload['players']['synthetic player'] = self.player
        for changed in [dict(event_id=None), dict(home_abbr=None), dict(away_abbr='H')]:
            with self.subTest(target=changed):
                self.assertIsNone(self.prob(event=dict(self.event, **changed)))
        self.legacy.predict.assert_not_called()

    def test_export_slate_and_league_conflict(self):
        for changed in [dict(date='OTHER'), dict(league='nhl')]:
            with self.subTest(changed=changed):
                self.days['nba', '2099-01-01'] = dict(self.payload, **changed)
                self.assertIsNone(self.prob())

    def test_duplicate_native_identity_is_ambiguous(self):
        self.payload['players']['different name'] = dict(self.player, display='Different Name')
        self.assertIsNone(self.prob())

    def test_utc_fallback_uses_matching_event(self):
        utc = copy.deepcopy(self.payload)
        utc['date'] = '2099-01-02'
        self.player['event_id'] = 'OTHER_GAME'
        self.days['nba', '2099-01-02'] = utc
        self.assertAlmostEqual(self.prob(), .6)

    def test_missing_et_uses_utc(self):
        self.days.clear()
        self.days['nba', '2099-01-02'] = dict(self.payload, date='2099-01-02')
        self.assertAlmostEqual(self.prob(), .6)

    def test_no_second_probability_source(self):
        with patch.object(bound.runtime, 'p_over', side_effect=AssertionError('second source')), \
             patch.object(bound.runtime, 'probabilities', side_effect=AssertionError('second source')), \
             patch.object(bound.runtime, '_load', return_value=self.payload) as load:
            self.assertAlmostEqual(self.prob(), .6)
            self.assertEqual(load.call_args_list, [call('nba', '2099-01-01'), call('nba', '2099-01-02')])

    def test_rejected_source_does_not_reread_to_legacy(self):
        with patch.object(bound.runtime, '_load', side_effect=[dict(players=[]), None]) as load:
            self.assertIsNone(self.prob())
            self.assertEqual(load.call_count, 2)
        self.legacy.predict.assert_not_called()

    def test_absent_market_preserves_v1_fallback(self):
        self.player['markets'] = {}
        self.assertAlmostEqual(registry.prop_prob(self.event, 'player_points', 2.5, 'Synthetic Player'), .23)
        self.legacy.predict.assert_called_once_with('Synthetic Player', '2099-01-02', 'player_points', 2.5)

    def test_strict_under_push_and_legacy_switch(self):
        self.assertAlmostEqual(self.prob('under', 2.), .2)
        self.assertAlmostEqual(self.prob('over', 2.), .6)
        with patch('engine.projection_guard.enabled', return_value=False):
            self.assertAlmostEqual(self.prob('under', 2.), .4)
        # Historical policy is intentionally retained, including its push behavior.
        old = dict(self.event, start_utc='2026-10-30T02:00:00+00:00')
        self.days['nba', '2026-10-29'] = dict(self.payload, date='2026-10-29')
        self.assertAlmostEqual(self.prob('under', 2., old), .4)

    def test_quantile_smoothing_and_strict_less(self):
        self.player['markets']['player_points'] = dict(mean=1., quantiles=[0., 1., 1., 2.])
        self.assertAlmostEqual(self.prob('over', 1.), .3)
        self.assertAlmostEqual(self.prob('under', 1.), .3)
        self.assertAlmostEqual(self.prob('under', 1.5), .7)

    def test_participation_rejection_still_blocks_probability_and_discovery(self):
        self.payload['participation_schema'] = 'SYNTHETIC_UNSUPPORTED'
        self.assertIsNone(self.prob())
        with patch.dict(registry.SHIPPED, nba={'player_points': 'SYNTHETIC'}):
            self.assertEqual(registry.v2_lock_set(self.event, {}), [])
        self.legacy.predict.assert_not_called()

    def test_actual_resolved_participation_still_requires_matching_game(self):
        schema = 'nba_conditional_participation_v1'
        stamp = datetime.now(timezone.utc).isoformat()
        self.payload.update(participation_schema=schema, generated=stamp)
        self.player.update(injury_status='Active', participation=dict(
            schema=schema, raw_status='Active', source_rows=[], feed_asof=stamp))
        market = self.player['markets']['player_points']
        market.update(probability_scope='conditional_on_appearance', conditional_generated_at=stamp,
                      conditional_forecast=copy.deepcopy(market))
        if not hasattr(bound.runtime, 'participation_review'):
            # A clean checkout need not include the separate pending feature.
            self.assertIsNone(self.prob())
            return
        self.assertAlmostEqual(self.prob(), .6)
        self.player['event_id'] = 'OTHER_GAME'
        self.assertIsNone(self.prob())

    def test_legacy_runtime_without_pending_participation_code(self):
        # This repair must work without committing another worker's runtime edits.
        runtime = SimpleNamespace(_load=lambda lg, day: self.days.get((lg, day)))
        with patch.object(bound, 'runtime', runtime):
            self.assertAlmostEqual(self.prob(), .6)
            self.payload['participation_schema'] = 'SYNTHETIC_UNSUPPORTED'
            self.assertIsNone(self.prob())

    def test_rejected_matched_source_cannot_fall_through_to_utc_discovery(self):
        utc = copy.deepcopy(self.payload)
        utc['date'] = '2099-01-02'
        self.days['nba', '2099-01-02'] = utc
        self.payload['participation_schema'] = 'SYNTHETIC_UNSUPPORTED'
        self.assertIsNone(self.prob())
        with patch.dict(registry.SHIPPED, nba={'player_points': 'SYNTHETIC'}):
            self.assertEqual(registry.v2_lock_set(self.event, {}), [])

    def test_second_date_tagged_rejection_preserves_existing_global_guard(self):
        utc = copy.deepcopy(self.payload)
        utc.update(date='2099-01-02', participation_schema='SYNTHETIC_UNSUPPORTED')
        self.days['nba', '2099-01-02'] = utc
        self.assertIsNone(self.prob())
        with patch.dict(registry.SHIPPED, nba={'player_points': 'SYNTHETIC'}):
            self.assertEqual(registry.v2_lock_set(self.event, {}), [])

    def test_wrong_event_tagged_source_cannot_restore_other_date(self):
        utc = copy.deepcopy(self.payload)
        utc['date'] = '2099-01-02'
        self.days['nba', '2099-01-02'] = utc
        self.player['event_id'] = 'OTHER_GAME'
        self.payload['participation_schema'] = 'SYNTHETIC_UNSUPPORTED'
        self.assertIsNone(self.prob())
        with patch.dict(registry.SHIPPED, nba={'player_points': 'SYNTHETIC'}):
            self.assertEqual(registry.v2_lock_set(self.event, {}), [])

    def test_lock_discovery_and_price_use_single_identity(self):
        with patch.dict(registry.SHIPPED, nba={'player_points': 'SYNTHETIC'}), \
             patch.object(bound.runtime, 'p_over', side_effect=AssertionError('second source')):
            rows = registry.v2_lock_set(self.event, {})
            self.assertEqual(len(rows), 1)
            self.assertAlmostEqual(rows[0]['prob'], .6)
            self.player['event_id'] = 'OTHER_GAME'
            self.assertEqual(registry.v2_lock_set(self.event, {}), [])

    def test_same_day_deduplicates_reads_and_input_unchanged(self):
        event = dict(self.event, start_utc='2099-01-01T20:00:00+00:00')
        original = copy.deepcopy(self.payload)
        with patch.object(bound.runtime, '_load', return_value=self.payload) as load:
            self.assertAlmostEqual(self.prob(event=event), .6)
            self.assertEqual(load.call_count, 1)
        self.assertEqual(self.payload, original)

    def test_invalid_values_have_no_probability(self):
        for value in (None, True, float('nan'), float('inf')):
            with self.subTest(value=value):
                self.assertIsNone(self.prob(line=value))

    def test_other_sports_keep_existing_route(self):
        event = dict(self.event, league='nhl')
        with patch.object(registry.v2, 'p_over', return_value=.37) as over:
            self.assertAlmostEqual(registry.prop_prob(event, 'player_shots_on_goal', 2.5, 'Synthetic Player'), .37)
            over.assert_called_once_with('nhl', '2099-01-01', 'Synthetic Player', 'player_shots_on_goal', 2.5)


if __name__ == '__main__':
    unittest.main()
