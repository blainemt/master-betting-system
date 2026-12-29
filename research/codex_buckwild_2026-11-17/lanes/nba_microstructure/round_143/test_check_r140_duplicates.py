#!/usr/bin/env python3
"""Synthetic path-name fixtures only; no files, network, or outcomes."""
import datetime as dt
import unittest
from pathlib import Path
import check_r140_duplicates as check

DAY = dt.date(2026, 12, 2)
LANE = Path('/synthetic/lane')


def walker(entries):
    def fake(path, **kwargs):
        assert path == LANE
        for root, dirs, files in entries:
            yield root, dirs[:], files[:]
    return fake


class TestScan(unittest.TestCase):
    def scan(self, entries, day=DAY):
        return check.scan(day, LANE, walker(entries))

    def test_cross_round_reservation(self):
        r = self.scan([('/synthetic/lane/round_142', ['r140_2026-12-02'], [])])
        self.assertFalse(r['clear'])
        self.assertEqual(r['conflicts'], ['/synthetic/lane/round_142/r140_2026-12-02'])

    def test_failed_empty_reservation_is_conflict(self):
        self.assertFalse(self.scan([('/synthetic/lane/round_77', ['r140_2026-12-02'], [])])['clear'])

    def test_original_capture_and_cohort(self):
        files = ['capture_2026-12-02.json.gz', 'cohort_2026-12-02.json']
        r = self.scan([('/synthetic/lane/round_140', [], files)])
        self.assertEqual(len(r['conflicts']), 2)

    def test_unrelated_round_capture_and_another_date_are_not_conflicts(self):
        files = ['capture_2026-12-02.json.gz', 'r140_2026-12-03']
        self.assertTrue(self.scan([('/synthetic/lane/round_139', [], files)])['clear'])

    def test_invalid_dates_fail_closed(self):
        for day in (dt.date(2026, 12, 1), dt.date(2026, 12, 15), dt.date(2026, 12, 29)):
            with self.assertRaises(ValueError):
                self.scan([], day)

    def test_walk_error_fails_closed(self):
        def failed(path, **kwargs):
            kwargs['onerror'](PermissionError('unreadable'))
            yield
        with self.assertRaises(PermissionError):
            check.scan(DAY, LANE, failed)

    def test_reserved_file_is_conflict(self):
        self.assertFalse(self.scan([('/synthetic/lane/round_7', [], ['r140_2026-12-02'])])['clear'])

    def test_unrelated_tree_is_clear(self):
        self.assertTrue(self.scan([('/synthetic/lane/round_1', ['foo'], ['notes'])])['clear'])


if __name__ == '__main__':
    unittest.main()
