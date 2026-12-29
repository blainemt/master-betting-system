import unittest
from readiness import certificate, inclusive_dates


class ReadinessTest(unittest.TestCase):
    def test_inclusive_boundaries(self):
        self.assertEqual(inclusive_dates('2026-12-01', '2026-12-01'), 1)
        self.assertEqual(inclusive_dates('2026-12-02', '2026-12-07'), 6)
        self.assertEqual(inclusive_dates('2026-12-15', '2026-12-21'), 7)

    def test_dst_dates_are_calendar_dates(self):
        self.assertEqual(inclusive_dates('2026-03-07', '2026-03-09'), 3)
        self.assertEqual(inclusive_dates('2026-10-31', '2026-11-02'), 3)

    def test_inverted_dates_fail(self):
        with self.assertRaises(ValueError):
            inclusive_dates('2026-12-02', '2026-12-01')

    def test_embargo_and_frozen_windows(self):
        c = certificate()
        self.assertEqual(c['embargo_utc'], '2026-12-11T20:00:00+00:00')
        self.assertEqual([c['calendar_upper_bounds'][r][s]['maximum_dates'] for r, s in
                          [('R139', 'discovery'), ('R139', 'validation'),
                           ('R140', 'discovery'), ('R140', 'validation')]], [1, 6, 7, 7])
        self.assertTrue(all(not v['can_reach_20_dates'] for w in c['calendar_upper_bounds'].values() for v in w.values()))


if __name__ == '__main__':
    unittest.main()
