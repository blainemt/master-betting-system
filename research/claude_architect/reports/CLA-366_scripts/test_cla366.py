"""Unit tests for CLA-366 helpers. Run: python3 -I test_cla366.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script folder from sys.path
import cla366_lib as L  # noqa: E402
import analyze as A  # noqa: E402


def ml(ticker, side, bid, ask, q, game="NCAAF:26NOV07BSUCSU"):
    return {"date": "2026-11-07", "sport": "NCAAF", "game": game, "player": "", "team": "", "stat_family": "ML",
            "leg_type": "game_team", "kalshi_ticker": ticker, "side": side, "bid": bid, "ask": ask,
            "quote_minutes_before_start": q, "outcome_hit": 1.0}


def leg(fam, ticker, side, bid, ask, q, hit, game="NCAAF:26NOV07BSUCSU", date="2026-11-07"):
    return {"date": date, "sport": "NCAAF", "game": game, "player": "", "team": "", "stat_family": fam,
            "leg_type": "game_team" if fam != "Total" else "game_total", "kalshi_ticker": ticker, "side": side,
            "bid": bid, "ask": ask, "quote_minutes_before_start": q, "outcome_hit": hit}


class TestParsing(unittest.TestCase):
    def test_teams_and_other(self):
        self.assertEqual(L.teams_string("NCAAB:25NOV03AMERWAKE"), "AMERWAKE")
        self.assertEqual(L.other_team("AMERWAKE", "AMER"), "WAKE")
        self.assertEqual(L.other_team("AMERWAKE", "WAKE"), "AMER")
        self.assertIsNone(L.other_team("AMERWAKE", "DUKE"))
        self.assertIsNone(L.other_team("AMER", "AMER"))

    def test_spread_ticker(self):
        self.assertEqual(L.spread_ticker_team("KXNBASPREAD-26DEC21DENLAC-DEN32", "DENLAC"), ("DEN", 32))
        self.assertEqual(L.spread_ticker_team("KXNBASPREAD-26DEC21DENLAC-LAC2", "DENLAC"), ("LAC", 2))
        self.assertEqual(L.spread_ticker_team("KXNBASPREAD-26DEC21DENLAC-XYZ2", "DENLAC"), (None, None))

    def test_split_and_band(self):
        self.assertEqual(L.split_of("2026-09-30"), "train")
        self.assertEqual(L.split_of("2026-10-01"), "test")
        self.assertEqual(L.split_of("2026-11-30"), "test")
        self.assertEqual(L.split_of("2026-12-01"), "holdout")
        self.assertEqual(L.split_of("2026-12-26"), "holdout")
        self.assertEqual(L.split_of("2026-12-27"), "after")
        self.assertEqual(L.band_of(0.85), "lo")
        self.assertEqual(L.band_of(0.89), "lo")
        self.assertEqual(L.band_of(0.90), "hi")
        self.assertEqual(L.band_of(0.95), "hi")
        self.assertIsNone(L.band_of(0.96))

    def test_fee_and_profit(self):
        self.assertAlmostEqual(L.fee(0.90), 0.0063)
        self.assertAlmostEqual(L.profit(1.0, 0.90), 0.0937)
        self.assertAlmostEqual(L.profit(0.0, 0.90), -0.9063)
        # break-even hit rate at 0.90 is ask + fee
        self.assertAlmostEqual(0.9063 * L.profit(1.0, 0.90) + (1 - 0.9063) * L.profit(0.0, 0.90), 0.0)


class TestDominant(unittest.TestCase):
    def setUp(self):
        self.teams = "BSUCSU"
        self.mls = [ml("KXNCAAFGAME-26NOV07BSUCSU-BSU", "yes", 0.86, 0.87, 60.0),
                    ml("KXNCAAFGAME-26NOV07BSUCSU-CSU", "no", 0.86, 0.88, 60.0)]

    def test_yes_and_no_rows_agree(self):
        self.assertEqual(L.dominant_asof(self.mls, self.teams, 60.0), ("BSU", 0.88))
        self.assertEqual(L.dominant_asof(self.mls, self.teams, 30.0), ("BSU", 0.88))

    def test_asof_blocks_later_ml_quote(self):
        # leg quoted 90 minutes before start, ML quoted 60 minutes before start: ML is later -> not usable
        self.assertEqual(L.dominant_asof(self.mls, self.teams, 90.0), (None, None))

    def test_no_row_only(self):
        self.assertEqual(L.dominant_asof(self.mls[1:], self.teams, 60.0), ("BSU", 0.88))
        self.assertEqual(L.dominant_asof(self.mls[1:], self.teams, 60.0, yes_only=True), (None, None))

    def test_wide_ml_quote_ignored(self):
        wide = [ml("KXNCAAFGAME-26NOV07BSUCSU-BSU", "yes", 0.05, 0.95, 60.0)]
        self.assertEqual(L.dominant_asof(wide, self.teams, 60.0), (None, None))
        self.assertEqual(L.dominant_asof(wide, self.teams, 60.0, tight_only=False), ("BSU", 0.95))

    def test_conflict(self):
        both = [ml("KXNCAAFGAME-26NOV07BSUCSU-BSU", "yes", 0.86, 0.87, 60.0),
                ml("KXNCAAFGAME-26NOV07BSUCSU-CSU", "yes", 0.86, 0.87, 60.0)]
        self.assertEqual(L.dominant_asof(both, self.teams, 60.0), ("CONFLICT", None))


class TestBuildLegs(unittest.TestCase):
    def test_direction_tags(self):
        rows = [ml("KXNCAAFGAME-26NOV07BSUCSU-BSU", "yes", 0.86, 0.87, 60.0),
                leg("Spread", "KXNCAAFSPREAD-26NOV07BSUCSU-BSU2", "yes", 0.85, 0.86, 60.0, 1.0),
                leg("Spread", "KXNCAAFSPREAD-26NOV07BSUCSU-BSU34", "no", 0.86, 0.87, 60.0, 1.0),
                leg("Spread", "KXNCAAFSPREAD-26NOV07BSUCSU-CSU2", "no", 0.88, 0.89, 60.0, 0.0),
                leg("Spread", "KXNCAAFSPREAD-26NOV07BSUCSU-CSU3", "no", 0.20, 0.90, 90.0, 1.0),
                leg("Total", "KXNCAAFTOTAL-26NOV07BSUCSU-60", "no", 0.88, 0.90, 60.0, 1.0)]
        legs, skips = A.build_legs(rows)
        by = {r["ticker"].rsplit("-", 1)[1] + ":" + r["side"]: r for r in legs}
        self.assertEqual(by["BSU2:yes"]["kind"], "DOM_yes")
        self.assertEqual(by["BSU34:no"]["kind"], "NON_no")
        self.assertEqual(by["CSU2:no"]["kind"], "DOM_no")
        self.assertIsNone(by["CSU3:no"]["dir"])        # quoted before the ML quote -> no as-of dominance
        self.assertFalse(by["CSU3:no"]["ml"])
        self.assertFalse(by["CSU3:no"]["tight"])
        self.assertTrue(by["60:no"]["ml"])
        self.assertAlmostEqual(by["CSU2:no"]["y"], 0.0 - 0.89 - 0.07 * 0.89 * 0.11)
        self.assertEqual(skips, {})


class TestStats(unittest.TestCase):
    def test_mean_cluster_se(self):
        # two games, perfectly correlated legs inside each game: cluster SE must exceed the naive SE
        recs = [{"y": 1.0, "game": "a", "date": "d1"}, {"y": 1.0, "game": "a", "date": "d1"},
                {"y": 0.0, "game": "b", "date": "d2"}, {"y": 0.0, "game": "b", "date": "d2"}]
        st = L.mean_stats(recs)
        self.assertAlmostEqual(st["mean"], 0.5)
        # cluster sums of psi: +0.25, -0.25 -> var = 2/1 * (0.0625*2) = 0.25 -> se 0.5
        self.assertAlmostEqual(st["se"], 0.5)
        naive = math.sqrt(0.25 / 4)
        self.assertGreater(st["se"], naive)

    def test_larger_se_is_reported(self):
        recs = [{"y": 1.0, "game": "a", "date": "d1"}, {"y": 0.0, "game": "b", "date": "d1"},
                {"y": 1.0, "game": "c", "date": "d2"}, {"y": 0.0, "game": "d", "date": "d2"}]
        st = L.mean_stats(recs)
        self.assertAlmostEqual(st["se_date"], 0.0)
        self.assertGreater(st["se_game"], 0.0)
        self.assertEqual(st["se"], st["se_game"])

    def test_diff_shared_clusters(self):
        a = [{"y": 1.0, "game": "a", "date": "d1"}, {"y": 0.0, "game": "b", "date": "d2"}, {"y": 1.0, "game": "c", "date": "d3"}]
        b = [{"y": 0.0, "game": "a", "date": "d1"}, {"y": 1.0, "game": "b", "date": "d2"}, {"y": 0.0, "game": "c", "date": "d3"}]
        st = L.diff_stats(a, b)
        self.assertAlmostEqual(st["mean"], 1.0 / 3.0)
        # paired differences are +1, -1, +1: mean 1/3, sample sd = 1.1547, se = 0.6667
        self.assertAlmostEqual(st["se_game"], math.sqrt(sum((d - 1 / 3) ** 2 for d in (1, -1, 1)) / 2 / 3), places=6)

    def test_empty(self):
        self.assertEqual(L.mean_stats([]), {"n": 0})
        self.assertEqual(L.diff_stats([], [{"y": 1.0, "game": "a", "date": "d"}])["n"], 1)


if __name__ == "__main__":
    unittest.main()
