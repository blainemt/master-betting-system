#!/usr/bin/env python3
"""Unit tests for cla267_findings_shadow.py.  Run: python3 test_cla267_findings_shadow.py"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla267_findings_shadow as m  # noqa: E402


def mk(n, ask, prefix="KXNBAPTS-26DEC27AAABBB-P", side="no"):
    return [{"ticker": "%s%02d-20" % (prefix, i), "side": side, "ask": ask} for i in range(n)]


class CurveTests(unittest.TestCase):
    def test_goldens_from_cla206(self):
        self.assertAlmostEqual(m.markup(math.log(1000)), 0.9248, places=3)
        self.assertAlmostEqual(m.p_hat(math.log(1000)), 0.0026, places=6)
        self.assertAlmostEqual(m.grid(0.0091), 0.0091, places=6)
        self.assertAlmostEqual(m.grid(0.0126), 0.013, places=6)

    def test_no_markup_below_20x(self):
        self.assertEqual(m.markup(math.log(19.9)), 0.0)

    def test_fit_recovers_known_slopes(self):
        true_b = (0.15, 0.28, 0.40)
        rows = [{"u": u / 10.0, "y": m.markup(u / 10.0, true_b)} for u in range(5, 110)]
        for got, want in zip(m.fit_curve(rows), true_b):
            self.assertAlmostEqual(got, want, places=3)

    def test_walk_forward_uses_only_earlier_days(self):
        panel = [{"day": "2026-12-%02d" % d, "u": 4.0 + d / 10.0, "y": 0.1 * d} for d in range(1, 9)]
        curves = m.walk_forward_curves(panel, burn_in=5)
        self.assertEqual(sorted(curves), ["2026-12-06", "2026-12-07", "2026-12-08"])
        self.assertEqual(curves["2026-12-06"], m.fit_curve(panel[:5]))


class TrimTests(unittest.TestCase):
    def test_overshoot_ticket_is_trimmed_highest_ask_first(self):
        legs = mk(30, 0.90) + mk(4, 0.97, prefix="KXNHLTOTAL-26DEC27CCCDDD-T")
        u = -sum(math.log(l["ask"]) for l in legs)
        price = m.p_hat(u)                      # quote exactly on the curve
        rung = (1.0 / price) / 1.12             # quote lands 12% above the rung
        out = m.trim_to_rung(legs, price, rung)
        self.assertTrue(out["valid"])
        self.assertGreaterEqual(len(out["surplus"]), 1)
        self.assertTrue(all(l["ask"] == 0.97 for l in out["surplus"][:4]))
        self.assertGreaterEqual(1.0 / out["p_hat_after"], rung * 0.999999)
        self.assertGreater(out["win_chance_gain"], 1.0)

    def test_no_trim_when_within_5pct_or_short(self):
        legs = mk(30, 0.90)
        u = -sum(math.log(l["ask"]) for l in legs)
        price = m.p_hat(u)
        self.assertEqual(m.trim_to_rung(legs, price, (1.0 / price) / 1.03)["surplus"], [])
        self.assertEqual(m.trim_to_rung(legs, price, (1.0 / price) * 1.20)["surplus"], [])

    def test_rung_above_posted_is_invalid(self):
        legs = mk(5, 0.90)
        self.assertFalse(m.trim_to_rung(legs, 0.6, 50)["valid"])

    def test_never_empties_ticket_far_above_3000x(self):
        legs = mk(120, 0.90)
        u = -sum(math.log(l["ask"]) for l in legs)
        price = m.p_hat(u)
        out = m.trim_to_rung(legs, price, 250)
        self.assertGreater(len(out["keep"]), 20)


class GateTests(unittest.TestCase):
    def test_r3(self):
        self.assertEqual(m.r3_action(0.98, "surplus"), "OK")
        self.assertEqual(m.r3_action(0.985, "surplus"), "BLOCK")
        self.assertEqual(m.r3_action(0.99, "core"), "WARN")

    def test_surcharge_flag(self):
        self.assertEqual(m.surcharge_flag([0.002, -0.004], [0.059, 0.052], True, 0.02, 1.5), "SAME_GAME_SURCHARGE")
        self.assertEqual(m.surcharge_flag([0.002, -0.004], [0.059, 0.012], True, 0.02, 1.5), "NONE")
        self.assertEqual(m.surcharge_flag([0.002, -0.052], [0.059, 0.052], True, 0.02, 1.5), "VOID_BASE")
        self.assertEqual(m.surcharge_flag([0.002, 0.0], [0.059, 0.052], False, 0.02, 1.5), "INVALID")
        self.assertEqual(m.surcharge_flag([0.002, 0.0], [0.059, 0.052], True, 0.47, 1.5), "INVALID")

    def test_same_second_ratio_matches_gb145_base(self):
        # GB-145 base ticket, first quote: 0.765 against asks 0.94, 0.95, 0.90, 0.95
        y = m.same_second_ratio(0.765, [0.94, 0.95, 0.90, 0.95])
        self.assertAlmostEqual(y, math.log(0.765 / 0.763515), places=4)

    def test_quote_stats_and_sanity(self):
        qs = m.quote_stats([0.82, 0.78, 0.813, 0.999], accepted=0.78)
        self.assertEqual(qs["best"], 0.78)
        self.assertTrue(qs["took_best"])
        self.assertFalse(m.quote_stats([0.82, 0.78], accepted=0.82)["took_best"])
        self.assertEqual(m.quote_sanity(0.35, 1, 0.6, False), ["QUOTE_DEAR", "QUOTE_THIN", "QUOTE_WIDE", "NOT_BEST_QUOTE"])
        self.assertEqual(m.quote_sanity(-0.31), ["QUOTE_CHEAP"])
        self.assertEqual(m.quote_sanity(0.1, None, None, None), [])


class RuleTests(unittest.TestCase):
    def test_prot_required_on_yes_props(self):
        f = m.leg_rule_flags({"ticker": "KXNBAPTS-26DEC27MINGSW-X-10", "side": "yes", "ask": 0.93})
        self.assertIn("PROT_MISSING", f)
        f = m.leg_rule_flags({"ticker": "KXNBAPTSPROT-26DEC27MINGSW-X-10", "side": "yes", "ask": 0.96})
        self.assertEqual(f, [])
        f = m.leg_rule_flags({"ticker": "KXNBAPTSPROT-26DEC27MINGSW-X-10", "side": "yes", "ask": 0.93})
        self.assertEqual(f, ["PROT_YES_BELOW_95"])
        f = m.leg_rule_flags({"ticker": "KXNBAPTS-26DEC27MINGSW-X-30", "side": "no", "ask": 0.94})
        self.assertEqual(f, [])
        f = m.leg_rule_flags({"ticker": "KXNHLGOAL-26DEC27NYIBOS-X-1", "side": "yes", "ask": 0.9})
        self.assertIn("YES_PROP_NO_PROT_SERIES", f)

    def test_sport_scope(self):
        self.assertIn("NON_CORE_SPORT", m.leg_rule_flags({"ticker": "KXEPLTOTAL-26DEC27AAA-5", "side": "no", "ask": 0.97}))
        f = m.leg_rule_flags({"ticker": "KXNCAAMBTOTAL-26DEC27AAA-170", "side": "no", "ask": 0.93})
        self.assertIn("NCAAB_KALSHI_POOL_EXCLUDED", f)
        self.assertIn("NCAAB_GAME_TOTAL", f)

    def test_classes_and_bands(self):
        self.assertEqual(m.leg_class("KXNHLTOTAL", "no"), "game_total")
        self.assertEqual(m.leg_class("KXNBATEAMTOTAL", "no"), "team_total")
        self.assertEqual(m.leg_class("KXNBAREBPROT", "yes"), "prot_yes")
        self.assertEqual(m.band(0.949), "93-95")
        self.assertEqual(m.band(0.97), "97+")
        self.assertIsNone(m.kappa_mid(0.96, 0.60))
        self.assertAlmostEqual(m.kappa_mid(0.94, 0.91), math.log(0.94) / math.log(0.925), places=4)

    def test_dabble_exactly_16(self):
        legs = [{"player": "P%d" % i, "sport": "nba", "p_hit": 0.93} for i in range(16)]
        ok = m.dabble16_check(legs)
        self.assertTrue(ok["ok"])
        self.assertAlmostEqual(ok["p_all_hit_indep"], 0.93 ** 16, places=4)
        self.assertIn("NOT_16_LEGS", m.dabble16_check(legs[:15])["flags"])
        dup = legs[:15] + [dict(legs[0])]
        self.assertIn("DUPLICATE_PLAYER", m.dabble16_check(dup)["flags"])
        self.assertIn("NON_CORE_SPORT", m.dabble16_check(legs[:15] + [{"player": "Z", "sport": "ufc", "p_hit": 0.9}])["flags"])

    def test_database_paths_refused(self):
        for bad in ("master.db", "x/pm.db-wal", "snapshots.db-shm", "a.sqlite", "m.db.box-store-snap-1"):
            with self.assertRaises(ValueError):
                m.safe_path(bad)
        self.assertEqual(m.safe_path("a/b.jsonl"), "a/b.jsonl")


class ShadowRowTests(unittest.TestCase):
    def test_row_shape_and_flags(self):
        legs = mk(30, 0.90) + [
            {"ticker": "KXNHLTOTAL-26DEC27CCCDDD-9", "side": "no", "ask": 0.99, "bid": 0.98},
            {"ticker": "KXNBAPTSPROT-26DEC27EEEFFF-STAR-10", "side": "yes", "ask": 0.93, "bid": 0.91, "player": "Star"},
        ]
        u = -sum(math.log(l["ask"]) for l in legs)
        price = m.p_hat(u)
        row = m.shadow_ticket("T1", "2026-12-27T09:00:00-08:00", legs, price, (1.0 / price) / 1.10,
                              quotes=[price, price * 1.2], n_quotes_received=2, stake_usd=5.0, protected_picks=True)
        self.assertEqual(row["schema"], m.SCHEMA)
        self.assertTrue(row["shadow_only"])
        self.assertEqual(row["n_legs"], 32)
        self.assertEqual(row["payout_usd"], round(5.0 / price, 2))
        by = {l["ticker"]: l for l in row["legs"]}
        self.assertEqual(by["KXNHLTOTAL-26DEC27CCCDDD-9"]["role"], "surplus")
        self.assertIn("SURPLUS_ASK_985", by["KXNHLTOTAL-26DEC27CCCDDD-9"]["flags"])
        self.assertEqual(by["KXNHLTOTAL-26DEC27CCCDDD-9"]["kalshi_action"], "BLOCK")
        self.assertIn("PROT_YES_BELOW_95", by["KXNBAPTSPROT-26DEC27EEEFFF-STAR-10"]["flags"])
        self.assertTrue(by["KXNBAPTSPROT-26DEC27EEEFFF-STAR-10"]["is_prot"])
        self.assertIn("TRIM_AVAILABLE", row["ticket_flags"])
        for key in ("rung", "over_ratio", "resid", "trim", "surcharge_test", "legs", "ticket_flags", "curve_b"):
            self.assertIn(key, row)


if __name__ == "__main__":
    unittest.main(verbosity=1)
