import json
import unittest
from datetime import datetime, timedelta, timezone

from edge_lab import nfl_alt_dist as nad


class NflAltDistTest(unittest.TestCase):
    def test_shape_and_location(self):
        sp, tot = nad.residuals('data', 2024)
        s = nad.Shape(sp)
        self.assertTrue(12 < s.sd < 13.5)
        pts = [(x, 1, s.p(x, 1, 6.0)) for x in (2.5, 5.5, 9.5)] + [(x, -1, s.p(x, -1, 6.0)) for x in (0.5,)]
        self.assertAlmostEqual(s.fit_location(pts), 6.0, delta=.3)
        # away strike: P(home margin < -x) + P(home margin > x... ) complements
        self.assertAlmostEqual(s.p(3.5, -1, 0) + s.p(-3.5, 1, 0) + s._atom(-3.5, 0), 1, places=6)

    def test_fee_and_quote(self):
        self.assertEqual(nad.kfee(.5), .02)
        t = datetime(2025, 12, 1, 20, tzinfo=timezone.utc)
        ts = int(t.timestamp())
        self.assertEqual(nad.quote([(ts - 700, .4, .45), (ts - 300, .41, .44), (ts + 60, .9, .95)], t), (.41, .44))
        self.assertIsNone(nad.quote([(ts - 700, .4, .45)], t))

    def test_forward_candidates(self):
        from recorder import nfl_alt_dist_paper as p
        dec = datetime(2026, 10, 23, 0, 15, tzinfo=timezone.utc) - timedelta(hours=1)
        f = (dec - timedelta(seconds=30)).isoformat()
        ev = dict(event_id='e1', start_utc='2026-10-23T00:15:00+00:00', home='Los Angeles Chargers', away='Minnesota Vikings', home_abbr='LAC', away_abbr='MIN')
        sh = p.shapes()['SPREAD']
        lad = []
        for i, x in enumerate((0.5, 3.5, 6.5, 13.5)):
            fy = sh.p(x, 1, 3.0)
            ask = .97 if x == 13.5 else round(fy + .01, 2)
            bid = .01 if x == 13.5 else round(fy - .01, 2)  # far strike: YES too rich, NO cheap
            if x == 13.5:
                ask, bid = .40, .38
            lad.append(dict(event_id='e1', market='SPREAD', ticker=f'T{i}', line=-x, team='Los Angeles C', raw_json=json.dumps(dict(yes_sub_title='Los Angeles C wins by over %s points' % x)),
                            yes_bid=bid, yes_ask=ask, no_ask=round(1 - bid, 2), yes_ask_size=10, no_ask_size=10, yes_bid_size=10, fetched_at=f))
        legs = p.candidates(ev, lad, dec)
        self.assertTrue(any(l['leg_key'] == 'nfl-alt-dist:T3:no' for l in legs))
        self.assertTrue(all(l['abs_edge'] >= .05 for l in legs))


if __name__ == '__main__':
    unittest.main()
