import csv
import json
import importlib.util
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('score_forward', HERE / 'score_forward.py')
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class TestForwardScorer(unittest.TestCase):
    def test_seal_checked_before_ledger_or_observations(self):
        with self.assertRaisesRegex(ValueError, 'before conservative scoring date'):
            s.authorize({}, '/no-such-ledger', datetime(2026, 12, 4, tzinfo=timezone.utc))

    def test_matching_registration_and_closed_look_guard(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            prereg = root / 'prereg'; prereg.write_text('synthetic protocol')
            ledger = root / 'research/codex_manager/look_ledger/CBB_CM_20261204_PRESAFE_LOOK.jsonl'
            ledger.parent.mkdir(parents=True)
            old = s.ROOT, s.PREREG, s.PREREG_HASH
            s.ROOT, s.PREREG, s.PREREG_HASH = root, prereg, s.digest(prereg)
            try:
                clearance = dict(sample_id=s.SAMPLE, prereg_sha256=s.PREREG_HASH,
                    family_id='synthetic', input_sha256='hash', reviewer='tester', review_notes='fixture',
                    all_applicable_seals_released=True, closed_and_sealed_overlaps_excluded=True,
                    all_cohort_games_final_or_excluded=True, source_custody_and_completeness_reviewed=True,
                    first_forecasts_and_last_eligible_quotes_verified=True, hypothesis_family_open_under_three_look_cap=True)
                entry = dict(sample_id=s.SAMPLE, family_id='synthetic', prereg_sha256=s.PREREG_HASH,
                    input_sha256='hash', status='registered_before_scoring', registered_at_utc='2026-12-18T21:00:00Z')
                ledger.write_text(json.dumps(entry)+'\n')
                now = datetime(2026, 12, 18, 22, tzinfo=timezone.utc)
                s.authorize(clearance, ledger, now)
                with ledger.open('a') as f:
                    f.write(json.dumps(dict(sample_id=s.SAMPLE, status='scored'))+'\n')
                with self.assertRaisesRegex(ValueError, 'already scored'):
                    s.authorize(clearance, ledger, now)
            finally:
                s.ROOT, s.PREREG, s.PREREG_HASH = old

    def test_side_selection_and_ties(self):
        common = dict(game_id='1', family='winner')
        rows = [dict(common, p=.60, ask=.50, ticker='Z', side='NO'),
                dict(common, p=.60, ask=.50, ticker='A', side='NO'),
                dict(common, p=.60, ask=.50, ticker='A', side='YES')]
        chosen = s.select(rows)
        self.assertEqual((chosen[0]['ticker'], chosen[0]['side']), ('A', 'YES'))

    def test_holm_and_fee_and_degenerate_bootstrap(self):
        np.testing.assert_allclose(s.holm([.04, .01, 1]), [.08, .03, 1])
        row = dict(p=.60, ask=.55, outcome=1, day='2026-12-04', game_id='1')
        paper, p = s.paper([row], np.random.default_rng(1))
        self.assertEqual(paper['entries'], 1)
        self.assertAlmostEqual(paper['cost'], .57)
        self.assertAlmostEqual(paper['net_profit'], .43)
        self.assertIsNone(p)
        rows = [dict(row, day=f'2026-12-{day:02}', game_id=str(day)) for day in range(4, 18)]
        _, p = s.paper(rows, np.random.default_rng(1))
        self.assertIsNone(p)

    def test_date_bootstrap_and_simultaneous_game_intervals(self):
        rows = [dict(p=.70, ask=.60, bid=.58, outcome=int(i % 3 != 0),
                     day=f'2026-12-{4+i:02}', game_id=str(i)) for i in range(14)]
        result, p = s.paper(rows, np.random.default_rng(20261204))
        self.assertEqual(result['dates'], 14)
        self.assertIsNotNone(p)
        self.assertGreaterEqual(p, 1/10001)
        intervals = s.game_intervals(rows, np.random.default_rng(1567))
        self.assertEqual(len(intervals['model_minus_ask_log_loss_ci']), 2)
        self.assertEqual(len(intervals['paper_roi_ci']), 2)

    def test_input_gates_and_quote_times(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'synthetic.csv'
            fields = ['game_id','family','ticker','side','quote_source','mapping_evidence',
                      'settlement_source','start_utc','forecast_utc','quote_utc','settled_utc',
                      'p','bid','ask','outcome','strike']
            data = []
            for i in range(210):
                day = 4 + i % 14
                data.append(dict(game_id=str(i), family='total', ticker='T'+str(i), side='YES',
                    quote_source='synthetic', mapping_evidence='synthetic', settlement_source='synthetic',
                    start_utc=f'2026-12-{day:02}T20:00:00Z', forecast_utc='2026-12-03T20:00:00Z',
                    quote_utc=f'2026-12-{day:02}T19:00:00Z', settled_utc=f'2026-12-{day:02}T23:00:00Z',
                    p='0.6', bid='0.49', ask='0.51', outcome=str(i%2), strike='140.5'))
            def write():
                with path.open('w', newline='') as f:
                    w = csv.DictWriter(f, fields); w.writeheader(); w.writerows(data)
            write()
            self.assertEqual(len(s.read_rows(path, datetime(2026, 12, 20, tzinfo=timezone.utc))), 210)
            data[0]['quote_utc'] = data[0]['start_utc']; write()
            with self.assertRaisesRegex(ValueError, 'invalid forecast, quote or settlement'):
                s.read_rows(path, datetime(2026, 12, 20, tzinfo=timezone.utc))


if __name__ == '__main__':
    unittest.main()
