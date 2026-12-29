"""Causal replay, distribution, and no-bet safety regressions for the live rebuild."""
import copy
from pathlib import Path
import runpy
import unittest

import numpy as np

from research.live_snipe.rebuild_live import build, market_row
from research.live_snipe.state_model import (
    GAME_FEATURES, PLAYER_FEATURES, RULE_ID, VERSION, StateModel,
    admission, clock_minutes, combo, game_key, replay,
)


def fixture():
    teams = []
    for team_id, abbreviation, aids in [('13', 'LAL', range(1, 7)), ('14', 'MIA', range(11, 17))]:
        athletes = [dict(athlete=dict(id=str(a), displayName='Player '+str(a)), starter=i < 5,
                         active=False, stats=['999', '999']) for i, a in enumerate(aids)]
        teams.append(dict(team=dict(id=team_id, abbreviation=abbreviation),
                          statistics=[dict(keys=['minutes', 'points'], athletes=athletes)]))
    return dict(header=dict(id='999', competitions=[dict(date='2026-11-03T03:00Z',
        status=dict(type=dict(state='in'), period=1, displayClock='10:00'),
        competitors=[dict(id='13', homeAway='home', score='999', team=dict(abbreviation='LAL')),
                     dict(id='14', homeAway='away', score='888', team=dict(abbreviation='MIA'))])]),
        boxscore=dict(players=teams), plays=[
            dict(sequenceNumber='1', period=dict(number=1), clock=dict(displayValue='11:00'),
                 type=dict(text='Jump Shot'), text='Player 1 makes shot', scoringPlay=True,
                 scoreValue=2, homeScore=2, awayScore=0, team=dict(id='13'),
                 participants=[dict(athlete=dict(id='1'))]),
            # Backward source clock: this later substitution must stay at t=1.
            dict(sequenceNumber='2', period=dict(number=1), clock=dict(displayValue='11:30'),
                 type=dict(text='Substitution'), text='Player 6 enters for Player 1',
                 homeScore=2, awayScore=0, team=dict(id='13'),
                 participants=[dict(athlete=dict(id='6')), dict(athlete=dict(id='1'))]),
        ])


class DummyModel:
    def game_draws(self, states):
        return np.array([[[10., 20.], [20., 10.], [15., 15.], [18., 12.]]] * len(states))

    def calibrate(self, family, p):
        return np.atleast_1d(p)


class ReplayTests(unittest.TestCase):
    def test_bare_clock_is_seconds(self):
        self.assertAlmostEqual(clock_minutes('30.0'), .5)
        self.assertAlmostEqual(clock_minutes('7:30'), 7.5)

    def test_backwards_clock_does_not_double_count_minutes(self):
        state = replay(fixture(), [2.])[0]
        self.assertEqual(state['players']['1']['minutes'], 1.)
        self.assertEqual(state['players']['6']['minutes'], 1.)
        self.assertAlmostEqual(sum(p['minutes'] for p in state['players'].values()), 20.)

    def test_final_box_and_future_plays_cannot_change_prefix(self):
        source = fixture()
        expected = replay(source, [2.])
        changed = copy.deepcopy(source)
        changed['header']['competitions'][0]['competitors'][0]['score'] = '1'
        changed['boxscore']['players'][0]['statistics'][0]['athletes'][0]['stats'] = ['0', '0']
        future = copy.deepcopy(changed['plays'][0])
        future.update(sequenceNumber='3', period=dict(number=4), clock=dict(displayValue='1:00'), scoreValue=3)
        changed['plays'].append(future)
        self.assertEqual(expected, replay(changed, [2.]))

    def test_active_flag_does_not_mean_on_court(self):
        state = replay(fixture(), [2.])[0]
        self.assertTrue(state['players']['6']['on_floor'])
        self.assertFalse(state['players']['1']['on_floor'])
        self.assertTrue(state['lineup_valid'])

    def test_live_builder_rejects_final_summary(self):
        source = fixture()
        source['header']['competitions'][0]['status']['type']['state'] = 'post'
        with self.assertRaisesRegex(ValueError, 'never a final'):
            build(source, [], DummyModel(), {}, 100, 100)

    def test_wrong_market_date_cannot_use_another_game_state(self):
        for event in ({}, dict(event_id='999')):
            result = build(fixture(), [dict(ticker='KXNBATOTAL-26NOV01MIALAL-200', ask=.8, **event)], DummyModel(), {}, 100, 100)
            self.assertFalse(result['candidates'][0]['admitted'])
            self.assertIn('does not match', result['candidates'][0]['rejections'][0])

    def test_probability_does_not_follow_market_price(self):
        first = dict(ticker='KXNBAGAME-26NOV02MIALAL-LAL', ask=.1)
        second = dict(first, ask=.9)
        result = build(fixture(), [first, second], DummyModel(), {}, 100, 100)
        self.assertEqual(result['candidates'][0]['p_model'], result['candidates'][1]['p_model'])

    def test_explicit_threshold_settlement_semantics(self):
        self.assertEqual(market_row(dict(ticker='KXNBATOTAL-26NOV02MIALAL-256', floor_strike=255.5))['threshold'], 256)
        with self.assertRaisesRegex(ValueError, 'strict-greater'):
            market_row(dict(ticker='KXNBATOTAL-26NOV02MIALAL-256', floor_strike=256))


class DistributionTests(unittest.TestCase):
    def test_joint_score_donors_and_zero_minute_mass_are_preserved(self):
        games = [dict(**{k: 1. for k in GAME_FEATURES}, future_score=[10., 20.] if i % 2 else [20., 10.]) for i in range(64)]
        players = [dict(**{k: 1. for k in PLAYER_FEATURES}, future_minutes=0. if i % 2 else 1.) for i in range(64)]
        model = StateModel(trees=4).fit(games, players)
        future = model.game_draws(games[:2])
        self.assertTrue(np.all(future.sum(axis=2) == 30.))
        np.testing.assert_array_equal(future[0], model.game_draws(games[:1])[0])
        minutes = model.minute_draws(players[:2])
        self.assertTrue(np.any(minutes == 0))
        self.assertTrue(np.any(minutes == 1))


class SafetyTests(unittest.TestCase):
    def test_old_generators_stop_before_network_or_execution_imports(self):
        directory = Path(__file__).resolve().parents[1]/'research/live_snipe/nov2/live'
        for script in ('gl_cands.py', 'live_cands.py'):
            with self.assertRaisesRegex(SystemExit, 'Retired uncalibrated'):
                runpy.run_path(str(directory/script), run_name='__main__')

    def test_pacific_slate_does_not_split_at_utc_midnight(self):
        script = Path(__file__).resolve().parents[1]/'research/codex_live_2026-11-03/evaluate.py'
        namespace = runpy.run_path(str(script))
        first = namespace['slate_date']('2026-01-14T23:00Z')
        second = namespace['slate_date']('2026-01-15T03:00Z')
        self.assertEqual(first, second)
        self.assertEqual(namespace['split'](second), 'train')

    @staticmethod
    def leg(**changes):
        row = dict(ticker='KXNBAPTS-26NOV02MIALAL-LALPLAYER-20', family='pts', p_model=.95,
                   ask=.89, state_ts=100., quote_ts=100., state='in', period=3,
                   remaining=8., margin=3, lineup_valid=True, on_floor=True, starter=True,
                   fouls=1, prior_games=10, team_starters=4, need=1, admitted=True)
        row.update(changes)
        return row

    @staticmethod
    def evidence():
        return {'pts': dict(status='certified', games=200, lower95=.93,
                            model_version=VERSION, rule_id=RULE_ID, live_quote_validated=True)}

    def test_missing_freshness_never_becomes_current(self):
        row = self.leg()
        row.pop('quote_ts')
        admitted, reasons = admission(row, 100., self.evidence())
        self.assertFalse(admitted)
        self.assertIn('missing_or_stale_quote_ts', reasons)

    def test_benched_blowout_starter_never_admitted(self):
        allowed, reasons = admission(self.leg(on_floor=False, margin=25), 100., self.evidence())
        self.assertFalse(allowed)
        self.assertIn('blowout_or_starter_shutdown', reasons)

    def test_policy_requires_independent_live_quote_validation(self):
        evidence = self.evidence()
        evidence['pts']['live_quote_validated'] = False
        allowed, reasons = admission(self.leg(), 100., evidence)
        self.assertFalse(allowed)
        self.assertIn('no_current_season_synchronized_quote_validation', reasons)

    def test_market_disagreement_and_four_fouls_reject(self):
        allowed, reasons = admission(self.leg(ask=.5, fouls=4), 100., self.evidence())
        self.assertFalse(allowed)
        self.assertIn('market_disagreement_or_no_price_edge', reasons)
        self.assertIn('foul_or_role_uncertainty', reasons)

    def test_game_keys_ignore_series_and_player(self):
        first = self.leg()
        second = self.leg(ticker='KXNBATOTAL-26NOV02MIALAL-256')
        self.assertEqual(game_key(first), game_key(second))

    def test_one_leg_per_game_and_infeasible_target(self):
        rows = [self.leg(), self.leg(ticker='KXNBATOTAL-26NOV02MIALAL-256'),
                self.leg(ticker='KXNBAGAME-26NOV02TORLAC-LAC')]
        infeasible = combo(rows)
        self.assertEqual(infeasible['status'], 'NO_BET_INFEASIBLE')
        self.assertIsNone(infeasible['candidate'])
        result = combo(rows, min_multiplier=1., maker_fraction=1., fee_fraction=0.)
        for choice in (result['candidate'], result['best_attainable']):
            self.assertEqual(len(choice['legs']), len({game_key(r) for r in choice['legs']}))
            self.assertLessEqual(choice['p_dependence_lower'], choice['p_independence'])
            self.assertFalse(choice['order_ready'])


if __name__ == '__main__':
    unittest.main()
