"""Contract tests for money accounting, leakage, shared-leg risk and coverage."""
import itertools
import math
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

from analyze import rr_returns
from build_portfolio import (build, calibrate, coverage_certificate, latent_outcomes,
                             matrix_for, modeled_multipliers, player_key, safe_candidate_wheels,
                             stamp, wheel)
from collect import normalize


def leg(i, p=.9, ask=.8, player=None):
    return dict(ticker=f'KXNBAPTS-26NOV03CHIPHI-PLAYER{i}-10', side='yes',
                model_p=p, p_cal=p, ask=ask, mode='pregame', league='nba',
                series='KXNBAPTS', player=player or f'Player {i}', game='CHIPHI',
                team='PHI', key=f'leg-{i}', y=1, settlement_ts='2026-11-03T07:00:00Z')


class PortfolioTests(unittest.TestCase):
    def test_balanced_wheel_caps_every_leg(self):
        ts = wheel(39, 12, 13)
        self.assertEqual(len(ts), 12)
        exposures = matrix_for(ts, 39).mean(axis=0)
        np.testing.assert_allclose(exposures, 1/3)
        c = coverage_certificate(ts, 39)
        self.assertEqual(c['1']['min_survivors'], 8)
        self.assertGreaterEqual(c['2']['min_survivors'], 4)

    def test_three_failures_survive_quarter_wheel(self):
        ts = wheel(48, 12, 12)
        c = coverage_certificate(ts, 48)
        self.assertGreaterEqual(c['3']['min_survivors'], 3)

    def test_round_robin_returns_match_all_exact_subsets(self):
        legs = [leg(i, ask=.55+.04*i) for i in range(7)]
        outcomes = np.array([[1, 1, 0, 1, 0, 1, 1], [0]*7, [1]*7], dtype=bool)
        for size in [2, 3]:
            ts = list(itertools.combinations(range(7), size))
            for ratio in [.4, .8, .9]:
                _, multiples = modeled_multipliers(legs, ts, ratio)
                exact = np.column_stack([outcomes[:, list(t)].all(axis=1) for t in ts])
                expected = (exact*multiples).mean(axis=1)-1
                approximate = rr_returns(np.array([l['ask'] for l in legs]), outcomes, size, ratio)
                np.testing.assert_allclose(approximate, expected, atol=1e-8)

    def test_history_uses_settlement_time_not_filename(self):
        early = leg(0)
        future = dict(leg(1), y=0, settlement_ts='2026-11-04T07:00:00Z')
        history = [dict(date='2026-11-01', id='early', legs=[early]),
                   dict(date='2026-11-01', id='future', legs=[future])]
        cutoff = stamp('2026-11-03T08:00:00Z')
        a = calibrate([leg(3)], history, cutoff)[0]
        b = calibrate([leg(3)], history[:1], cutoff)[0]
        self.assertEqual(a['p_cal'], b['p_cal'])
        self.assertEqual(a['calibration']['series_mode_n'], 1)

    def test_duplicate_tickets_do_not_inflate_calibration_n(self):
        early = leg(0)
        history = [dict(date='2026-11-01', id=str(i), legs=[early]) for i in range(20)]
        out = calibrate([leg(4)], history, stamp('2026-11-03T08:00:00Z'))[0]
        self.assertEqual(out['calibration']['series_mode_n'], 1)

    def test_yes_no_on_same_ticker_are_complements(self):
        yes = leg(0, p=.7)
        no = dict(yes, side='no', p_cal=.3)
        outcomes = latent_outcomes([yes, no], 1000)
        self.assertTrue((outcomes.sum(axis=1) == 1).all())

    def test_same_shared_leg_is_same_draw_in_every_ticket(self):
        x = leg(0)
        outcomes = latent_outcomes([x, dict(x)], 1000)
        self.assertTrue((outcomes[:, 0] == outcomes[:, 1]).all())

    def test_no_player_repeated_and_player_exposure_capped(self):
        legs = [leg(i, player='Player '+str(i//2)) for i in range(72)]
        designs = safe_candidate_wheels(legs, 12, 12, trials=5)
        for design in designs:
            for t in design:
                self.assertEqual(len({legs[i]['player'] for i in t}), len(t))
        # Only two distinct players cannot support a 12-leg ticket.
        invalid = [leg(i, player=str(i%2)) for i in range(72)]
        self.assertEqual(safe_candidate_wheels(invalid, 12, 12), [])

    def test_builder_keeps_250x_floor(self):
        result = build([leg(i, ask=.98) for i in range(48)], count=12, size=12,
                       min_multiple=250, samples=200)
        self.assertEqual(result['status'], 'no_feasible_portfolio')
        self.assertEqual(result['suggested_real_stake'], 0)
        self.assertEqual(result['tickets'], [])

    def test_builder_cent_stakes_and_exposures(self):
        # A synthetic high-edge case exercises the successful result path.
        result = build([leg(i, p=.93, ask=.75) for i in range(48)], budget=4.5,
                       count=12, size=12, min_multiple=1, samples=1000)
        self.assertEqual(len(result['tickets']), 12)
        self.assertAlmostEqual(sum(t['stake'] for t in result['tickets']), 4.5)
        self.assertLessEqual(max(result['leg_exposures'].values()), .4+1e-9)
        self.assertLessEqual(result['max_player_stake_exposure'], .4+1e-9)
        self.assertTrue(all(math.isclose(t['stake']*100, round(t['stake']*100)) for t in result['tickets']))
        self.assertEqual(result['suggested_real_stake'], 0)

    def test_no_side_selected_ask_not_complemented(self):
        row = dict(ticker='KXNHLGOAL-26NOV03CHIPHI-PLAYER-1', side='no',
                   yes_ask=.86, model=.9)
        n = normalize(row, Path('data/real_bets/kalshi_test_2026-11-03_legs.json').resolve(), {}, 0)
        self.assertEqual(n['ask'], .86)
        self.assertEqual(n['model_p'], .9)

    def test_short_combo_price_never_exceeds_contract_payout(self):
        legs = [leg(i, ask=.99) for i in range(4)]
        _, net = modeled_multipliers(legs, [(0, 1)], maker_ratio=.8)
        self.assertGreater(net[0], 1)

    def test_game_line_families_distinguish_games_and_not_rungs(self):
        a = dict(leg(0), ticker='KXNHLTOTAL-26NOV03CHIPHI-4', series='KXNHLTOTAL', player='Over 3.5 goals')
        b = dict(a, ticker='KXNHLTOTAL-26NOV03CHIPHI-5')
        c = dict(a, ticker='KXNHLTOTAL-26NOV03NYRBOS-4')
        self.assertEqual(player_key(a), player_key(b))
        self.assertNotEqual(player_key(a), player_key(c))

    def test_protected_cli_path_refused_before_any_write(self):
        script = Path(__file__).with_name('build_portfolio.py')
        root = script.resolve().parents[2]
        result = subprocess.run([sys.executable, str(script), '--input', 'irrelevant.json',
                                 '--output', str(root/'data/real_bets/forbidden.json'),
                                 '--as-of', '2026-11-03T08:00:00Z'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Protected output path', result.stderr)
        self.assertFalse((root/'data/real_bets/forbidden.json').exists())


if __name__ == '__main__':
    unittest.main()
