import math
import unittest
from travel_feature import travel_feature


def point(lat, lon, **extra):
    return {'identity': 'synthetic', 'source': 'fixture', 'source_sha256': 'a'*64,
            'received_at': '2026-11-28T12:00:00+00:00', 'latitude': lat,
            'longitude': lon, **extra}


class TravelTests(unittest.TestCase):
    def feature(self, h, a, v):
        return travel_feature(h, a, v, '2026-11-28T13:00:00Z')

    def test_same_site_and_quarter_equator(self):
        r = self.feature(point(0, 0), point(0, 90), point(0, 0))
        self.assertAlmostEqual(r['home_km'], 0)
        self.assertAlmostEqual(r['away_km'], math.pi * 6371.0088 / 2)
        self.assertAlmostEqual(r['away_minus_home_thousand_km'], r['away_km']/1000)

    def test_neutral_venue_and_reversal(self):
        a, b, v = point(0, 0), point(0, 90), point(0, 30)
        x, y = self.feature(a, b, v), self.feature(b, a, v)
        self.assertGreater(x['home_km'], 0)
        self.assertGreater(x['away_km'], x['home_km'])
        self.assertAlmostEqual(x['away_minus_home_thousand_km'], -y['away_minus_home_thousand_km'])

    def test_dateline(self):
        r = self.feature(point(0, 179), point(0, -179), point(0, 180))
        self.assertAlmostEqual(r['home_km'], r['away_km'])
        self.assertAlmostEqual(r['home_km'], math.pi * 6371.0088 / 180)

    def test_reject_bad_or_missing_coordinates(self):
        for invalid in (None, point(91, 0), point(0, -181), point(float('nan'), 0), point(True, 0)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.feature(invalid, point(0, 0), point(0, 0))

    def test_reject_late_missing_or_malformed_receipt(self):
        for invalid in (point(0, 0, received_at='2026-11-28T13:00:01Z'),
                        point(0, 0, received_at='2026-11-28T12:00:00'),
                        point(0, 0, source_sha256='bad'), point(0, 0, source='')):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.feature(point(0, 0), invalid, point(0, 0))


if __name__ == '__main__':
    unittest.main()
