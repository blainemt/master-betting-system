#!/usr/bin/env python3
"""Unit tests for cla288_ext_queue_engine.py. Run: python3 -m unittest test_cla288_engine (from this folder)
or python3 cla288_ext_queue_engine.py selftest."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla288_ext_queue_engine as E  # noqa: E402


class FormulaTests(unittest.TestCase):
    def test_live_formula_matches_cla198_claims(self):
        # CLA-198 4.5: symmetric NFL claims 85.4 / 89.9 / 94.2 at 14.25 / 17.25 / 21.25 from a 50% main line.
        for d, want in ((14.25, 0.8544), (17.25, 0.8993), (21.25, 0.9423)):
            got = E.live_formula_total_under(44.5, 44.5 + d, "nfl", 0.5)
            self.assertAlmostEqual(got, want, places=3)

    def test_phi_inv_roundtrip(self):
        for p in (0.01, 0.1, 0.5, 0.9, 0.99):
            self.assertAlmostEqual(E.phi(E.phi_inv(p)), p, places=8)

    def test_formula_margin_symmetric(self):
        c = 6.5
        self.assertAlmostEqual(E.formula_margin_over(c, c + 10, "nfl"), 1 - E.formula_margin_over(c, c - 10, "nfl"), places=9)


class ResidualTests(unittest.TestCase):
    def test_spread_orientation_home_fav(self):
        # PIT@NE 2015: NE -7.5 (sc = -7.5), NE won by 7 -> favourite margin 7, residual -0.5
        self.assertEqual(E.spread_residual({"sc": -7.5, "hm": 7}), (-0.5, 7.5))

    def test_spread_orientation_away_fav(self):
        # home +1 underdog (sc = 1) that won by 13 -> away favourite lost by 13: residual -14
        self.assertEqual(E.spread_residual({"sc": 1, "hm": 13}), (-14.0, 1.0))

    def test_pickem_dropped(self):
        self.assertIsNone(E.spread_residual({"sc": 0, "hm": 3}))
        self.assertIsNone(E.spread_residual({"sc": None, "hm": 3}))

    def test_season_key(self):
        self.assertEqual(E.season_key("nfl", "2026-01-04"), 2025)
        self.assertEqual(E.season_key("nfl", "2025-09-07"), 2025)
        self.assertEqual(E.season_key("mlb", "2024-10-01"), 2024)


class EngineTests(unittest.TestCase):
    def setUp(self):
        # right-skewed toy residuals: upper tail beyond 10 = 3/10, lower tail beyond -10 = 1/10
        self.toy = [-20, -5, -3, -1, 0, 1, 2, 12, 15, 30]

    def test_raw_tails(self):
        e = E.TailEngine.fit("nfl", "total", self.toy)
        self.assertAlmostEqual(e.upper_tail(10), 0.3)
        self.assertAlmostEqual(e.lower_tail(10), 0.1)

    def test_shrinkage_large_sample_approaches_raw(self):
        e = E.TailEngine.fit("nfl", "total", self.toy * 2000)  # n = 20,000
        self.assertAlmostEqual(e.p_leg("ceiling", 10), 0.7, delta=0.004)
        self.assertAlmostEqual(e.p_leg("floor", 10), 0.9, delta=0.004)

    def test_shrinkage_small_sample_pulls_to_symmetric(self):
        e = E.TailEngine.fit("nfl", "total", self.toy)
        sym = e.p_leg("ceiling", 10, use_side=False)
        self.assertAlmostEqual(sym, e.p_leg("floor", 10, use_side=False))
        # with n = 10 and SHRINK_K = 400 the side tails sit within 0.5 pp of symmetric
        self.assertLess(abs(e.p_leg("ceiling", 10) - sym), 0.005)
        self.assertLess(abs(e.p_leg("floor", 10) - sym), 0.005)
        self.assertLess(e.p_leg("ceiling", 10), e.p_leg("floor", 10))

    def test_weights_change_answer(self):
        res = [20] * 10 + [-20] * 10
        w = [1.0] * 10 + [0.0] * 10           # only the upper-tail games count
        e = E.TailEngine.fit("nfl", "total", res, w)
        self.assertAlmostEqual(e.upper_tail(10), 1.0)
        self.assertAlmostEqual(e.lower_tail(10), 0.0)
        self.assertAlmostEqual(e.n_eff, 10.0)

    def test_recency_weights(self):
        w = E.recency_weights([2020, 2023, 2026], 2026, 3.0)
        self.assertAlmostEqual(w[0], 0.25)
        self.assertAlmostEqual(w[1], 0.5)
        self.assertAlmostEqual(w[2], 1.0)

    def test_side_active_gate(self):
        self.assertTrue(E.side_active("total", "nfl", 2000))
        self.assertFalse(E.side_active("total", "nfl", 500))
        self.assertFalse(E.side_active("total", "nba", 5000))
        self.assertFalse(E.side_active("spread", "nfl", 5000))

    def test_negative_distance_rejected(self):
        e = E.TailEngine.fit("nfl", "total", self.toy)
        with self.assertRaises(ValueError):
            e.p_leg("ceiling", -1)


class WalkForwardTests(unittest.TestCase):
    def test_no_lookahead(self):
        # Two seasons of synthetic games where the second season is all huge overs. If the engine
        # looked ahead, block-1 probabilities would move. Block 0 is training only.
        games = []
        for i in range(200):
            games.append({"g": f"a{i}", "d": f"2016-10-{(i % 28) + 1:02d}", "tc": 45.0, "ft": 45 + ((i % 21) - 10), "season": 2016})
        for s in (2017, 2018, 2019):
            for i in range(200):
                games.append({"g": f"{s}{i}", "d": f"{s}-10-{(i % 28) + 1:02d}", "tc": 45.0, "ft": 45 + ((i % 21) - 10), "season": s})
        rows1 = E.walkforward("mlb", "total", [dict(r) for r in games])
        games2 = [dict(r) for r in games]
        for r in games2:
            if r["season"] == 2019:
                r["ft"] = 90
        rows2 = E.walkforward("mlb", "total", games2)
        p1 = [r["pV3"] for r in rows1 if r["season"] < 2019]
        p2 = [r["pV3"] for r in rows2 if r["season"] < 2019]
        self.assertEqual(p1, p2)
        self.assertTrue(rows1)

    def test_rungs_on_half_points(self):
        cl, fl = E._leg_lines(44.5, 13.5, 0.9)
        self.assertEqual(cl % 1, 0.5)
        self.assertEqual(fl % 1, 0.5)
        self.assertGreater(cl, 44.5)
        self.assertLess(fl, 44.5)

    def test_clustered_mean(self):
        m, se = E.clustered_mean([1, 1, 0, 0], ["a", "a", "b", "b"])
        self.assertAlmostEqual(m, 0.5)
        self.assertAlmostEqual(se, math.sqrt(2 * (1 + 1)) / 4)


class LadderTests(unittest.TestCase):
    def test_total_ladder_median_and_interp(self):
        ev = {"markets": [
            {"ticker": "T-40", "floor_strike": 39.5, "yes_bid_dollars": "0.80", "yes_ask_dollars": "0.82"},
            {"ticker": "T-45", "floor_strike": 44.5, "yes_bid_dollars": "0.55", "yes_ask_dollars": "0.57"},
            {"ticker": "T-48", "floor_strike": 47.5, "yes_bid_dollars": "0.39", "yes_ask_dollars": "0.41"},
            {"ticker": "T-60", "floor_strike": 59.5, "yes_bid_dollars": "0.05", "yes_ask_dollars": "0.20"},  # wide, dropped
        ]}
        pts = E.ladder_points_total(ev)
        self.assertEqual(len(pts), 3)
        med = E.ladder_median(pts)
        self.assertAlmostEqual(med, 44.5 + (0.5 - 0.56) * 3 / (0.40 - 0.56), places=6)
        self.assertAlmostEqual(E.interp_survival(pts, 42.0), 0.81 + (0.56 - 0.81) * 2.5 / 5, places=6)
        self.assertIsNone(E.interp_survival(pts, 60))

    def test_spread_ladder_merges_both_teams(self):
        ev = {"markets": [
            {"ticker": "X-CIN3", "floor_strike": 2.5, "yes_bid_dollars": "0.60", "yes_ask_dollars": "0.61"},
            {"ticker": "X-CIN7", "floor_strike": 6.5, "yes_bid_dollars": "0.45", "yes_ask_dollars": "0.46"},
            {"ticker": "X-CIN10", "floor_strike": 9.5, "yes_bid_dollars": "0.35", "yes_ask_dollars": "0.36"},
            {"ticker": "X-IND3", "floor_strike": 2.5, "yes_bid_dollars": "0.20", "yes_ask_dollars": "0.21"},
        ]}
        team, pts = E.ladder_points_spread(ev)
        self.assertEqual(team, "CIN")
        # IND wins by over 2.5 at mid 0.205 -> P(CIN margin > -2.5) = 0.795
        self.assertAlmostEqual(pts[0][0], -2.5)
        self.assertAlmostEqual(pts[0][1], 0.795)
        # its bid/ask flip: bid = 1 - 0.21, ask = 1 - 0.20
        self.assertAlmostEqual(pts[0][2], 0.79)
        self.assertAlmostEqual(pts[0][3], 0.80)


class TagAndTicketTests(unittest.TestCase):
    def test_goalie_bucket(self):
        self.assertEqual(E.goalie_start_bucket(None), "unknown")
        self.assertEqual(E.goalie_start_bucket(0.2), "backup_likely")
        self.assertEqual(E.goalie_start_bucket(0.5), "uncertain")
        self.assertEqual(E.goalie_start_bucket(0.9), "no1_likely")

    def test_two_speed(self):
        out = E.two_speed_projection([30, 30, 30, 10], [15, 15, 15, 5])
        self.assertAlmostEqual(out["rate"], 0.5, places=6)    # constant per-minute rate
        # weights 0.354, 0.5, 0.707, 1 -> (30 * 1.561 + 10) / 2.561 = 22.19
        self.assertAlmostEqual(out["minutes"], 22.1895, places=3)
        slow = E.two_speed_projection([30, 30, 30, 10], [15, 15, 15, 5], hl_minutes=20.0)
        self.assertLess(out["minutes"], slow["minutes"])       # fast minutes half-life reacts more to the 10
        self.assertIsNone(E.two_speed_projection([], []))

    def test_price_band(self):
        self.assertEqual(E.price_band(0.25), "lt30")
        self.assertEqual(E.price_band(0.64), "50_70")
        self.assertEqual(E.price_band(0.93), "90_95")
        self.assertEqual(E.price_band(0.97), "95_plus")

    def test_ticket_value_cla198_example(self):
        # CLA-198 section 7: sixteen independent legs at ask 0.949 and hit/mid 0.938-0.94 on a $10.00 ticket
        legs = [{"ask": 0.949, "mid": 0.940}] * 16
        tv = E.ticket_value(legs, 10.0)
        self.assertAlmostEqual(tv["expected_return_usd"], 8.59, delta=0.01)
        self.assertEqual(tv["n_legs"], 16)
        self.assertAlmostEqual(tv["half_spread_cost_usd"], 1.41, delta=0.01)

    def test_shadow_row_contract(self):
        e = E.TailEngine.fit("nfl", "total", [-20, -5, 0, 5, 30] * 400)
        row = E.shadow_game_line_row(ts_utc="2026-12-26T18:25:07Z", slate_date="2026-12-26", sport="nfl",
                                     market="total", ticker="KXNFLTOTAL-26DEC26CININD-62", side="no",
                                     leg_class="ceiling", line=61.5, center=44.5, center_source="kalshi_ladder_50pct",
                                     engine=e, ask=0.93, bid=0.92, formula_p=0.8993)
        for k in ("schema", "row_type", "p_leg_shadow", "p_engine", "side_active", "flags", "shadow_stake_usd",
                  "shadow_only", "dabble_applicable"):
            self.assertIn(k, row)
        self.assertEqual(row["shadow_stake_usd"], 0.0)
        self.assertTrue(row["shadow_only"])
        self.assertEqual(row["p_leg_shadow"], row["mid"])     # the mid stays the leg probability
        self.assertTrue(row["side_active"])
        self.assertEqual(row["price_band"], "90_95")
        self.assertTrue(row["engine_reliable"])

    def test_small_engine_raises_no_engine_flags(self):
        e = E.TailEngine.fit("ncaaf", "spread", [-30, -10, 0, 10, 30] * 60)   # n = 300
        row = E.shadow_game_line_row(ts_utc="t", slate_date="2026-12-26", sport="ncaaf", market="spread",
                                     ticker="KXNCAAFSPREAD-X-A21", side="no", leg_class="ceiling", line=27.5,
                                     center=7.0, center_source="kalshi_ladder_50pct", engine=e, ask=0.97, bid=0.96,
                                     formula_p=0.80)
        self.assertEqual(row["flags"], ["engine_sample_small"])
        self.assertFalse(row["engine_reliable"])
        self.assertFalse(row["side_active"])


if __name__ == "__main__":
    unittest.main()
