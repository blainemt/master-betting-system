"""Synthetic seal-boundary checks; no actual outcome file is opened."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import paper_gate_reliability as paper
from scripts import daily_model_reliability_20261115 as monitor

PARAMS = {'leg_prob': {'nba|prop': {'w': .5, 'model_cap': .95}}}

class SealReview(unittest.TestCase):
    def test_mixed_file_is_read_before_market_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / '2026-11-14'
            folder.mkdir()
            grade = folder / 'leg_grades_fixture.json.gz'
            grade.touch()
            opened = []
            def fake_read(path):
                opened.append(path)
                return [dict(ticker='KXNBASPREAD-26NOV14ABCD-X', side='no', grade='win',
                             model_p=.8, ask=.7, league='nba')]
            with patch.object(paper, '_read', side_effect=fake_read):
                result = paper.paper_gate_table(tmp, PARAMS, draws=10)
            self.assertEqual(opened, [grade])
            self.assertEqual(result['exclusions']['unsupported_sport_or_market'], 1)
            self.assertFalse(result['rows'])

    def test_outside_folder_is_not_opened(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / '2026-11-25'
            folder.mkdir()
            (folder / 'leg_grades_fixture.json.gz').touch()
            with patch.object(paper, '_read', side_effect=AssertionError('must not read')):
                result = paper.paper_gate_table(tmp, PARAMS, draws=10)
            self.assertEqual(result['loaded_dates'], [])

    def test_monitor_remains_disabled(self):
        self.assertFalse(monitor.PAPER_GATE_ENABLED)

if __name__ == '__main__':
    unittest.main()
