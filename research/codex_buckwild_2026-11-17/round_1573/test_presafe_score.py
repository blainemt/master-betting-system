import unittest
from datetime import datetime, timezone

from presafe_score import _fee, _holm, _score


def evidence():
    return {'all_cohort_games_settled_or_excluded': True, 'all_applicable_seals_released': True,
            'overlap_exclusions_verified': True, 'source_and_selection_verified': True,
            'look_registered_before_outcomes': True, 'registration_reference': 'synthetic-only',
            'eligible_game_dates': 14, 'eligible_settled_games': 200}


def row(day=4, game='1', outcome=1):
    return {'game_id': game, 'family': 'winner', 'start_utc': f'2026-12-{day:02}T20:00:00Z',
            'forecast_known_at': '2026-12-04T01:00:00Z', 'quote_observed_at': f'2026-12-{day:02}T19:00:00Z',
            'model_probability': .75, 'side_bid': .60, 'side_ask': .70, 'outcome': outcome}


LATER = datetime(2026, 12, 20, tzinfo=timezone.utc)


class PresafeTests(unittest.TestCase):
    def test_gate_precedes_row_access(self):
        def forbidden():
            raise AssertionError('cohort was consumed')
            yield
        with self.assertRaisesRegex(ValueError, 'cannot yet'):
            _score(forbidden(), evidence(), datetime(2026, 12, 4, tzinfo=timezone.utc))
        e = evidence(); e['all_applicable_seals_released'] = False
        with self.assertRaisesRegex(ValueError, 'gate evidence'):
            _score(forbidden(), e, LATER)
        e = evidence(); e['eligible_settled_games'] = 199
        with self.assertRaisesRegex(ValueError, 'sample gates'):
            _score(forbidden(), e, LATER)

    def test_scores_fees_and_unavailable_inference(self):
        out = _score([row()], evidence(), LATER)
        winner = out['families']['winner']
        self.assertAlmostEqual(winner['scores']['model']['brier'], .0625)
        self.assertAlmostEqual(winner['scores']['blend']['brier'], .09)
        self.assertEqual(winner['calibration']['70-80']['hits'], 1)
        self.assertEqual(winner['paper']['entries'], 1)  # exact 5 pp threshold
        self.assertAlmostEqual(winner['paper']['profit'], .28)
        self.assertIsNone(winner['paper']['holm_p'])
        self.assertIsNone(out['families']['total']['paper']['roi'])
        self.assertEqual(_fee(.5), .02)

    def test_duplicate_and_posttip_rejected(self):
        r = row()
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            _score([r, r], evidence(), LATER)
        r['quote_observed_at'] = r['start_utc']
        with self.assertRaisesRegex(ValueError, 'timestamps'):
            _score([r], evidence(), LATER)

    def test_holm_and_clustered_inference(self):
        self.assertEqual(_holm({'a': .01, 'b': .03, 'c': 1}), {'a': .03, 'b': .06, 'c': 1})
        rows = [row(d, str(d), int(d != 4)) for d in range(4, 18)]
        out = _score(rows, evidence(), LATER)
        paper = out['families']['winner']['paper']
        self.assertEqual(paper['entry_dates'], 14)
        self.assertGreater(paper['holm_p'], 0)
        self.assertLessEqual(paper['holm_p'], 1)
        self.assertIsNone(out['families']['spread']['paper']['holm_p'])


if __name__ == '__main__':
    unittest.main()
