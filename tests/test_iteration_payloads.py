"""Regression coverage for mixed Kalshi-anchor / sportsbook iteration inputs."""
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

from models.iterate import paired_book_probabilities, run_iteration


class IterationPayloadTests(unittest.TestCase):
    def setUp(self):
        self.app = Mock()
        self.app.novig.return_value = (.61, .39)
        self.row = dict(venue='Dabble', selection='over', line=10.5)

    def test_anchor_does_not_crash_or_discard_real_pair(self):
        payload = json.dumps([
            dict(ticker='KXNBAPTS-EXAMPLE', ask=.9, anchor_prob=.8),
            dict(book='Pinnacle', selection='over', price=-150, line=10.5),
            dict(book='Pinnacle', selection='under', price=130, line=10.5),
            dict(book='Kalshi', selection='over', price=-500, line=10.5),
        ])
        self.assertEqual(paired_book_probabilities(self.app, self.row, payload), {'Pinnacle': .61})
        self.assertEqual(paired_book_probabilities(self.app, dict(self.row, selection='under'), payload), {'Pinnacle': .39})

    def test_malformed_and_one_sided_quotes_cannot_make_a_pair(self):
        for payload in ('{', '{}', 'null', '42', '[null,1,"quote"]'):
            self.assertEqual(paired_book_probabilities(self.app, self.row, payload), {})
        payload = json.dumps([
            dict(book='Pinnacle', selection='over', price=-150, line=10.5),
            dict(book='Pinnacle', selection='under', price=None, line=10.5),
            dict(book='Pinnacle', selection='under', price=130, line=11.5),
            dict(book='Bovada', selection='under', price=130, line=10.5),
            dict(book=[], selection='over', price=100, line=10.5),
            dict(book='Pinnacle', selection='under', price=True, line=10.5),
        ])
        self.assertEqual(paired_book_probabilities(self.app, self.row, payload), {})
        self.app.novig.assert_not_called()

    def test_offline_replay_requires_date_and_separate_directory(self):
        with self.assertRaisesRegex(ValueError, 'through'):
            run_iteration(self.app, offline=True)
        with self.assertRaisesRegex(ValueError, 'separate output'):
            run_iteration(self.app, 'data/iteration', offline=True, through='2026-11-14')
        self.app.grade_forecasts.assert_not_called()


if __name__ == '__main__':
    unittest.main()
