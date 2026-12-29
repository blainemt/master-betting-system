#!/usr/bin/env python3
"""Unit tests for cla271_gap_context.py. Standard library only.
Run from research/claude_architect/reports/:  python3 CLA-271_scripts/test_cla271_gap_context.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla271_gap_context as g  # noqa: E402


def leg(sport="ncaab", cal_p=0.95, ask=0.94, bid=0.90, series="KXNCAAMBSPREAD", side="no", market="spread",
        ticker="T1"):
    return g.leg_features(sport, cal_p, ask, bid, series=series, side=side, market=market, ticker=ticker)


class LegFeatureTests(unittest.TestCase):
    def test_ncaab_cap_and_anchors(self):
        a = leg()
        self.assertAlmostEqual(a["p_cap_ask"], 0.94)
        self.assertAlmostEqual(a["p_cap_q"], 0.93)
        self.assertAlmostEqual(a["p_cap_mid"], 0.92)
        self.assertAlmostEqual(a["p_used"], 0.94)
        self.assertEqual(a["p_used_rule"], "min_calp_ask")
        self.assertEqual(a["width_bucket"], "3to5c")
        self.assertAlmostEqual(a["audit_est"], 0.92)       # width over 2c: show the mid
        self.assertTrue(a["counts_as_90_raw"] and a["counts_as_90_capped"])
        self.assertEqual(a["kalshi_action"], "KEEP_USE_P_USED")

    def test_model_below_ask_is_untouched(self):
        self.assertEqual(leg(cal_p=0.91, ask=0.94, bid=0.93)["p_used"], 0.91)

    def test_capped_screen_fails_and_asks_for_a_different_game(self):
        a = leg(cal_p=0.95, ask=0.88, bid=0.86)
        self.assertTrue(a["counts_as_90_raw"])
        self.assertFalse(a["counts_as_90_capped"])
        self.assertEqual(a["kalshi_action"], "SWAP_DIFFERENT_PLAYER_OR_GAME")
        self.assertIn("model_above_price_5pp", a["flags"])

    def test_cap_is_ncaab_only(self):
        a = leg(sport="nba", cal_p=0.95, ask=0.88, bid=0.86, series="KXNBAPTS", side="no", market="player_points")
        self.assertEqual(a["p_used"], 0.95)
        self.assertTrue(a["counts_as_90_capped"])
        self.assertNotIn("model_above_price_5pp", a["flags"])

    def test_no_cap_below_090(self):
        self.assertEqual(leg(cal_p=0.85, ask=0.80, bid=0.78)["p_used"], 0.85)

    def test_sport_aliases(self):
        self.assertEqual(leg(sport="CBB")["sport"], "ncaab")
        self.assertEqual(leg(sport="cfb", series="KXNCAAFSPREAD")["sport"], "ncaaf")

    def test_no_usable_ask_falls_back_to_0945(self):
        a = leg(cal_p=0.97, ask=None, bid=None)
        self.assertAlmostEqual(a["p_used"], 0.945)
        self.assertEqual(a["p_used_rule"], "no_quote_cap_0945")
        self.assertIn("no_usable_ask", a["flags"])
        self.assertIsNone(a["audit_est"])
        b = leg(cal_p=0.97, ask=0.995, bid=0.99)
        self.assertEqual(b["price_basis"], "none")

    def test_wide_quote_flag_and_estimate(self):
        a = leg(cal_p=0.97, ask=0.97, bid=0.85)
        self.assertIn("wide_quote", a["flags"])
        self.assertEqual(a["width_bucket"], "8c_plus")
        self.assertAlmostEqual(a["wide_est"], 0.97 - 0.37 * 0.12)
        self.assertAlmostEqual(a["audit_est"], 0.91)

    def test_tight_quote_shows_the_ask(self):
        a = leg(cal_p=0.93, ask=0.94, bid=0.92)
        self.assertEqual(a["width_bucket"], "le2c")
        self.assertAlmostEqual(a["audit_est"], 0.94)

    def test_width_bucket_edges(self):
        self.assertEqual(g.width_bucket(0.95, 0.90), "3to5c")
        self.assertEqual(g.width_bucket(0.95, 0.89), "6to7c")
        self.assertEqual(g.width_bucket(0.95, 0.87), "8c_plus")
        self.assertEqual(g.width_bucket(0.95, None), "no_bid")
        self.assertEqual(g.width_bucket(None, None), "no_quote")

    def test_prot_rules(self):
        a = leg(sport="nba", cal_p=0.93, ask=0.93, bid=0.92, series="KXNBAPTS", side="yes", market="player_points")
        self.assertIn("prot_missing", a["flags"])
        self.assertEqual(a["kalshi_action"], "BLOCK_PROT_MISSING")
        b = leg(sport="nba", cal_p=0.93, ask=0.93, bid=0.92, series="KXNBAPTSPROT", side="yes", market="player_points")
        self.assertEqual(b["leg_class"], "PROT_YES")
        self.assertIn("prot_yes_under_96c", b["flags"])
        self.assertEqual(b["kalshi_action"], "KEEP_USE_P_USED")
        c = leg(sport="nba", cal_p=0.97, ask=0.97, bid=0.96, series="KXNBAPTSPROT", side="yes", market="player_points")
        self.assertNotIn("prot_yes_under_96c", c["flags"])
        d = leg(sport="nhl", cal_p=0.93, ask=0.93, bid=0.92, series="KXNHLPTS", side="yes", market="player_points")
        self.assertIn("yes_prop_no_prot_series", d["flags"])
        self.assertNotIn("prot_missing", d["flags"])

    def test_leg_classes(self):
        self.assertEqual(g.leg_class("KXNBAREB", "no", "player_rebounds"), "NO_CEIL")
        self.assertEqual(g.leg_class("KXNCAAMBTOTAL", "yes", "total"), "TAIL")
        self.assertEqual(g.leg_class("KXNFLGAME", "yes", "moneyline"), "ML")

    def test_out_of_scope_sport_is_blocked(self):
        a = leg(sport="soccer", series="KXEPLGAME", market="moneyline")
        self.assertFalse(a["in_scope"])
        self.assertEqual(a["kalshi_action"], "BLOCK_SCOPE")
        self.assertEqual(a["dabble_action"], "EXCLUDE_SCOPE")

    def test_price_only_leg(self):
        a = leg(sport="nfl", cal_p=None, ask=0.95, bid=0.94, series="KXNFLSPREAD", market="spread")
        self.assertIn("no_tracked_model", a["flags"])
        self.assertAlmostEqual(a["p_used"], 0.95)
        self.assertEqual(a["p_used_rule"], "price_only")


class RankingTests(unittest.TestCase):
    def test_tie_order(self):
        legs = [{"cal_p": 0.95, "ask": 0.93, "ticker": "B"}, {"cal_p": 0.95, "ask": 0.94, "ticker": "C"},
                {"cal_p": 0.95, "ask": 0.94, "ticker": "A"}, {"cal_p": 0.96, "ask": 0.90, "ticker": "Z"}]
        self.assertEqual([l["ticker"] for l in g.rank_legs(legs)], ["Z", "A", "C", "B"])
        self.assertEqual(legs[3]["rank_in_slate"], 1)

    def test_five_leg_check_is_order_independent(self):
        legs = []
        for i in range(12):
            legs.append({"cal_p": 0.95, "ask": 0.90 + 0.005 * (i % 4), "ticker": "T%02d" % i, "game": "G%d" % (i % 6),
                         "y": 0 if i == 3 else 1, "p_used": 0.9})
        a = g.five_leg_check(legs)
        b = g.five_leg_check(list(reversed(legs)))
        self.assertEqual(a, b)
        self.assertEqual(a[0], 1)
        self.assertAlmostEqual(a[2], 0.9 ** 5)


class DriftTests(unittest.TestCase):
    def rows(self, hit_every, n_dates=4, per_date=100, cal_p=0.95, p_used=0.93, vary=True):
        out = []
        for d in range(n_dates):
            for i in range(per_date):
                miss = (i % hit_every == 0) or (vary and d == 0 and i == 1)
                out.append({"d": "2026-12-%02d" % (10 + d), "y": 0 if miss else 1,
                            "cal_p": cal_p, "p_used": p_used, "ask": 0.93})
        return out

    def test_alert_fires_on_overconfident_model(self):
        st = g.drift_state(self.rows(10), "2026-12-14", "ncaab")      # 41 misses in 400 against cal_p 0.95
        self.assertTrue(st["enough_data"])
        self.assertAlmostEqual(st["gap_model_win"], 359 / 400 - 0.95)
        self.assertLess(st["z_model_win"], -2)
        self.assertIn("MODEL_OVERCONFIDENT_90", st["alerts"])
        self.assertIn("P_USED_OVERCONFIDENT_90", st["alerts"])        # 0.8975 against 0.93

    def test_identical_dates_give_a_capped_z_not_a_crash(self):
        st = g.drift_state(self.rows(10, vary=False), "2026-12-14", "ncaab")
        self.assertAlmostEqual(st["gap_model_win"], -0.05)
        self.assertEqual(st["z_model_win"], -g.Z_CAP)
        self.assertIn("MODEL_OVERCONFIDENT_90", st["alerts"])

    def test_no_alert_when_calibrated(self):
        st = g.drift_state(self.rows(20), "2026-12-14", "nba")        # hit 0.95
        self.assertEqual(st["alerts"], [])

    def test_thin_window_is_not_ready(self):
        st = g.drift_state(self.rows(10, n_dates=2), "2026-12-12", "nhl")
        self.assertFalse(st["enough_data"])
        self.assertEqual(st["alerts"], [])

    def test_refuses_rows_from_the_build_date(self):
        with self.assertRaises(ValueError):
            g.drift_state(self.rows(10), "2026-12-13", "ncaab")

    def test_window_excludes_old_rows(self):
        rows = self.rows(10) + [{"d": "2026-11-20", "y": 1, "cal_p": 0.95, "p_used": 0.93, "ask": 0.93}]
        st = g.drift_state(rows, "2026-12-14", "ncaab")
        self.assertEqual(st["n_win"], 400)
        self.assertEqual(st["n_exp"], 401)


class RfqTests(unittest.TestCase):
    def test_price_hat(self):
        self.assertAlmostEqual(g.price_hat(0.001, 0.0011), 0.0021)        # fair 1000x
        self.assertAlmostEqual(g.price_hat(0.05, 0.0011), 0.05)           # fair 20x: no floor
        self.assertAlmostEqual(g.price_hat_0006(0.02), 0.02)              # fair 50x: rule starts at 100x
        self.assertAlmostEqual(g.price_hat_0006(0.001), 0.0016)

    def test_fit_k100_uses_only_high_multiples_and_defaults(self):
        self.assertEqual(g.fit_k100([]), g.K_DEFAULT)
        fills = [{"P": 0.002 + 0.0001 * i, "A": 0.001} for i in range(5)] + [{"P": 0.5, "A": 0.2}]
        self.assertAlmostEqual(g.fit_k100(fills), 0.0012)

    def test_delivered_payout(self):
        self.assertEqual(g.delivered_payout(5.0, 0.0021), 2173)
        self.assertEqual(g.delivered_payout(5.0, 0.0016), 2777)


class TicketTests(unittest.TestCase):
    def test_ticket_audit(self):
        legs = [leg(ticker="A"), leg(cal_p=0.95, ask=0.88, bid=0.86, ticker="B"),
                leg(sport="nba", cal_p=0.93, ask=0.93, bid=0.92, series="KXNBAPTS", side="yes",
                    market="player_points", ticker="C"),
                leg(sport="nhl", cal_p=0.92, ask=0.92, bid=0.91, series="KXNHLPTS", side="no",
                    market="player_points", ticker="D")]
        t = g.ticket_audit("X1", legs, 5.0, protected_picks=False)
        self.assertIn("PROTECTED_PICKS_OFF", t["ticket_flags"])
        self.assertIn("PROT_MISSING_ON_YES_PROP", t["ticket_flags"])
        self.assertIn("THREE_SPORT_TICKET_SPLIT_RULE", t["ticket_flags"])
        self.assertEqual(t["swap_legs"], ["B"])
        self.assertAlmostEqual(t["joint_p_used"], 0.94 * 0.88 * 0.93 * 0.92)
        self.assertAlmostEqual(t["joint_p_raw"], 0.95 * 0.95 * 0.93 * 0.92)
        self.assertAlmostEqual(t["expected_misses_audit"], (1 - 0.92) + (1 - 0.88) + (1 - 0.93) + (1 - 0.92))
        self.assertEqual(t["weakest_leg"]["ticker"], "B")
        self.assertAlmostEqual(t["product_of_asks"], 0.94 * 0.88 * 0.93 * 0.92)
        self.assertAlmostEqual(t["price_hat"], t["product_of_asks"])      # fair multiple under 25x

    def test_ticket_with_protected_picks_on(self):
        t = g.ticket_audit("X2", [leg(ticker="A")], 2.0, protected_picks=True)
        self.assertEqual(t["ticket_flags"], [])


class DabbleTests(unittest.TestCase):
    def legs(self, n):
        return [{"sport": "nba", "player": "P%d" % i, "stat": "points", "line": 10.5, "side": "more",
                 "model_p": 0.8, "novig_p": 0.7 if i == 0 else None} for i in range(n)]

    def test_exactly_sixteen(self):
        for n in (15, 17):
            with self.assertRaises(ValueError):
                g.dabble_slip("S", self.legs(n))
        slip, rows = g.dabble_slip("S", self.legs(16))
        self.assertEqual(slip["n_legs"], 16)
        self.assertAlmostEqual(slip["expected_hits"], 12.8)
        self.assertAlmostEqual(slip["p_all_16_independent"], 0.8 ** 16)
        self.assertEqual(rows[0]["p_hit"], 0.8)              # model, not the min
        self.assertAlmostEqual(rows[0]["min_p"], 0.7)
        self.assertIn("model_above_novig_5pp", rows[0]["flags"])

    def test_scope_and_duplicates(self):
        legs = self.legs(16)
        legs[1]["sport"] = "tennis"
        legs[2]["player"] = "P3"
        slip, _ = g.dabble_slip("S", legs)
        self.assertIn("OUT_OF_SCOPE_SPORT", slip["slip_flags"])
        self.assertIn("DUPLICATE_PLAYER_STAT", slip["slip_flags"])


class PromotionAndIoTests(unittest.TestCase):
    def test_promotion_checks(self):
        rows = []
        for d in range(6):
            for i in range(300):
                weak = i % 5 == 0                       # 20% of legs: model above a low ask
                cal_p, ask = (0.95, 0.80) if weak else (0.95, 0.96)
                y = (0 if i % 25 == 0 else 1) if weak else (0 if i % 20 == 1 else 1)
                f = g.leg_features("ncaab", cal_p, ask, ask - 0.01, series="KXNCAAMBSPREAD", side="no",
                                   market="spread", ticker="D%dL%03d" % (d, i))
                f.update({"d": "2026-12-%02d" % (10 + d), "y": y, "game": "G%d" % (i % 60)})
                rows.append(f)
        pc = g.promotion_checks(rows)
        self.assertEqual(pc["n"], 1800)
        self.assertTrue(pc["evaluable"])
        self.assertIn("check1_brier", pc)
        self.assertEqual(pc["big_dates"], 6)

    def test_cluster_mean_se_matches_hand_value(self):
        rows = [{"d": "a", "v": 1.0}, {"d": "a", "v": 0.0}, {"d": "b", "v": 1.0}, {"d": "b", "v": 1.0}]
        m, se = g.cluster_mean_se(rows, lambda r: r["v"])
        self.assertAlmostEqual(m, 0.75)
        # cluster sums 1 and 2, e*n = 1.5 each: ss = 0.5, times D/(D-1) = 2 -> sqrt(1)/4
        self.assertAlmostEqual(se, 0.25)

    def test_database_paths_are_refused(self):
        for p in ("master.db", "x/pm.db-wal", "a.sqlite", "snapshots.db.box-store-snap-1"):
            with self.assertRaises(ValueError):
                g.safe_path(p)
        self.assertEqual(g.safe_path("legs.jsonl"), "legs.jsonl")


if __name__ == "__main__":
    unittest.main(verbosity=1)
