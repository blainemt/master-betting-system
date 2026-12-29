"""Only synthetic forecasts and finals; never opens actual forward results."""
import datetime as dt
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import grade_v2_when_settled as grader


def forecast(i, p=0.75):
    return {'game_id': i, 'game_date': '2026-12-04', 'home': 'AAA', 'away': 'BBB',
            'known_at': '2026-12-04T12:00:00+00:00', 'start_utc': '2026-12-05T00:00:00Z',
            'home_win_prob': p}


def final(i, hs=3, away=2):
    return {'id': i, 'gameDate': '2026-12-04', 'gameState': 'OFF',
            'homeTeam': {'abbrev': 'AAA', 'score': hs}, 'awayTeam': {'abbrev': 'BBB', 'score': away}}


class GraderTests(unittest.TestCase):
    def test_gate_before_inputs_or_network(self):
        with mock.patch.object(grader, 'GATE', dt.datetime.max.replace(tzinfo=dt.timezone.utc)), \
             mock.patch.object(grader, 'validate_registration') as registration, \
             mock.patch.object(grader, 'get_score') as api:
            with self.assertRaisesRegex(RuntimeError, 'sealed'):
                grader.main()
            registration.assert_not_called()
            api.assert_not_called()
        with self.assertRaises(RuntimeError):
            grader.gate(dt.datetime(2026, 12, 6, 12))
        grader.gate(grader.GATE)

    def test_registration_binds_hash_time_and_look(self):
        with tempfile.TemporaryDirectory() as d:
            ledger, forecasts, prereg = [Path(d)/x for x in ('ledger', 'forecast', 'prereg')]
            forecasts.write_text('frozen'); prereg.write_text('rules')
            row = {'sample_id': grader.SAMPLE, 'status': 'PLANNED', 'look_index': 1, 'n_frozen': 4,
                   'eligible_not_before_pt': grader.GATE.isoformat(), 'forecast_sha256': grader.sha(forecasts),
                   'prereg_sha256': grader.sha(prereg)}
            ledger.write_text(json.dumps(row) + '\n')
            grader.validate_registration(ledger, forecasts, prereg)
            forecasts.write_text('changed')
            with self.assertRaisesRegex(RuntimeError, 'mismatch'):
                grader.validate_registration(ledger, forecasts, prereg)
            forecasts.write_text('frozen')
            ledger.write_text(json.dumps(row) + '\n' + json.dumps({**row, 'status': 'scored'}) + '\n')
            with self.assertRaisesRegex(RuntimeError, 'registration'):
                grader.validate_registration(ledger, forecasts, prereg)

    def test_forecast_timestamp_duplicate_and_probability_guards(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'forecasts'
            path.write_text(json.dumps(forecast(1)) + '\n')
            grader.read_forecasts(path, 1)
            for row in ({**forecast(1), 'known_at': '2026-12-05T00:00:00Z'},
                        {**forecast(1), 'home_win_prob': float('nan')},
                        {**forecast(1), 'known_at': '2026-12-04T12:00:00'}):
                path.write_text(json.dumps(row) + '\n')
                with self.assertRaises(ValueError):
                    grader.read_forecasts(path, 1)
            path.write_text((json.dumps(forecast(1)) + '\n') * 2)
            with self.assertRaises(ValueError):
                grader.read_forecasts(path, 2)

    def test_full_cohort_metrics_bins_and_v1_overlap(self):
        fs = [forecast(1, 0.75), forecast(2, 0.85), forecast(3, 0.25), forecast(4, 0.5)]
        v1 = [forecast(i, 0.5) for i in range(1, 5)]
        rows = grader.pair_results(fs, v1, [final(1), final(2, 1, 3), final(3, 1, 3), final(4)])
        out = grader.summarize(rows)
        self.assertEqual((out['n'], out['home_wins'], out['away_wins']), (4, 2, 2))
        self.assertAlmostEqual(out['v2_metrics']['brier'], (0.25**2 + 0.85**2 + 0.25**2 + 0.5**2)/4)
        self.assertAlmostEqual(out['v1_overlap_metrics_descriptive']['log_loss'], math.log(2))
        self.assertEqual(out['calibration_both_sides'][0]['n'], 2)
        self.assertEqual(out['calibration_both_sides'][0]['hit_rate'], 1)
        self.assertEqual(out['calibration_both_sides'][1]['n'], 1)
        self.assertEqual(out['calibration_both_sides'][1]['hit_rate'], 0)
        self.assertIn('unavailable', out['paper_roi'])

    def test_unsettled_postponed_mismatch_and_invalid_score_fail_closed(self):
        f = [forecast(1)]; v1 = [forecast(1)]
        changed = [[], [{**final(1), 'gameState': 'LIVE'}],
                   [{**final(1), 'gameDate': '2026-12-08'}],
                   [{**final(1), 'homeTeam': {'abbrev': 'CCC', 'score': 3}}],
                   [final(1, 2, 2)], [final(1), final(1)]]
        for games in changed:
            with self.subTest(games=games), self.assertRaises((RuntimeError, ValueError)):
                grader.pair_results(f, v1, games)
        with self.assertRaises(RuntimeError):
            grader.pair_results(f, [], [final(1)])

    def test_empty_bins_explicit(self):
        out = grader.summarize(grader.pair_results([forecast(1, 0.5)], [forecast(1, 0.5)], [final(1)]))
        self.assertEqual([b['n'] for b in out['calibration_both_sides']], [0, 0])
        self.assertIsNone(out['calibration_both_sides'][0]['hit_rate'])


if __name__ == '__main__':
    unittest.main()
