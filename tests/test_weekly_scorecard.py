"""Regression tests for the read-only weekly scorecard's source interpretation."""
import importlib.util
from datetime import date
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('weekly_scorecard', Path(__file__).resolve().parents[1] / 'scripts/weekly_scorecard.py')
w = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(w)


class WeeklyScorecardTests(unittest.TestCase):
    def test_la_dates_handle_midnight_and_reject_naive(self):
        self.assertEqual(w.local_date('2026-11-23T02:00:00Z'), date(2026, 11, 22))
        self.assertIsNone(w.local_date('2026-11-23T02:00:00'))

    def test_v1_grades_void_override_and_missing_vs_empty(self):
        c = sqlite3.connect(':memory:')
        c.executescript('''
        CREATE TABLE list_snapshots (id INTEGER, list_date TEXT, tag TEXT, n INTEGER, version INTEGER);
        CREATE TABLE list_grades (snapshot_id INTEGER, idx INTEGER, result TEXT);
        CREATE TABLE list_row_voids (snapshot_id INTEGER, row_key TEXT);
        INSERT INTO list_snapshots VALUES (1, '2026-11-16', 'list:top100_all:nba', 4, 1);
        INSERT INTO list_snapshots VALUES (2, '2026-11-16', 'list:top50_props:nba', 0, 1);
        INSERT INTO list_snapshots VALUES (3, '2026-11-16', 'list:top100_all:nfl', 3, 2);
        INSERT INTO list_grades VALUES (1, 0, 'win'), (1, 1, 'loss'), (1, 2, 'win');
        INSERT INTO list_row_voids VALUES (1, '2');
        ''')
        with patch.object(Path, 'exists', return_value=True), patch.object(w.sqlite3, 'connect', return_value=c):
            result = '\n'.join(w.lists(date(2026, 11, 16), date(2026, 11, 22)))
        self.assertIn('1–1 (1 void, 1 pending) | missing | missing | missing | empty', result)
        c.close()

    def test_calibration_compares_priced_wilson_with_priced_be(self):
        artifact = {'n_rows': 15, 'generated': 'test', 'notable_80plus': [{'n': 15, 'n_priced': 10, 'wilson95': [0.1, 0.9], 'wilson95_priced': [0.6, 0.8], 'break_even_mean': 0.55}]}
        with patch.object(w, 'read_json', return_value=artifact), patch.object(Path, 'exists', return_value=False):
            result = '\n'.join(w.calibration())
        self.assertIn('priced N=10', result)
        self.assertIn('priced Wilson lower 60.0% vs break-even 55.0%', result)

    def test_settlements_deduplicate_and_reconcile_pending_ledger(self):
        root = Path('/scorecard-fixture')
        iteration = root / 'data/iteration'
        old = root / 'research/bankroll_scaling/runs/2026-11-21/settlements_raw.json'
        new = root / 'research/bankroll_scaling/runs/2026-11-22/settlements_raw.json'
        row = {'ticker': 'T1', 'settled_time': '2026-11-22T03:00:00Z', 'market_result': 'no', 'revenue': 0, 'yes_total_cost_dollars': '1.40', 'no_total_cost_dollars': '0', 'fee_cost': '0.10'}
        data = {iteration / 'real_kalshi.json': [{'placed_at': '2026-11-21T11:00:00-08:00', 'market_ticker': 'T1', 'status': 'pending'}], old: [row], new: [row]}
        def fake_glob(path, pattern):
            return [old, new] if pattern == '*/settlements_raw.json' else []
        with patch.object(w, 'ROOT', root), patch.object(w, 'ITER', iteration), patch.object(Path, 'glob', fake_glob), patch.object(w, 'read_json', side_effect=lambda p: data.get(p)):
            result = '\n'.join(w.kalshi(date(2026, 11, 16), date(2026, 11, 22)))
        self.assertIn('pending 1; 1 matched', result)
        self.assertIn('T1=NO', result)
        self.assertIn('1 unique exact tickers settled in week', result)
        self.assertIn('$-1.5000', result)

    def test_missing_money_is_not_zero(self):
        self.assertIsNone(w.money(None))
        self.assertIsNone(w.money('bad'))
        self.assertEqual(str(w.money('0')), '0')


if __name__ == '__main__':
    unittest.main()
