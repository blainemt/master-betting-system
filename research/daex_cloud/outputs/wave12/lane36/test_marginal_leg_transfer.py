"""Deterministic unit tests for Lane 36 marginal-leg transfer math and guards."""

from __future__ import annotations

import csv
import math
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import marginal_leg_transfer as mlt


class TestValidationAndConfigs(unittest.TestCase):
    def test_core_six_accept_and_non_core_reject(self):
        for sport in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
            self.assertEqual(mlt.validate_sport(sport), sport)
            self.assertEqual(mlt.get_sport_config(sport)["sport"], sport)
        self.assertEqual(mlt.validate_sport(" nhl "), "NHL")
        for bad in ("SOCCER", "TENNIS", "UFC", "MMA", "BOXING", "GOLF"):
            with self.assertRaises(mlt.NonCoreSportError):
                mlt.validate_sport(bad)
            with self.assertRaises(mlt.NonCoreSportError):
                mlt.get_sport_config(bad)

    def test_synthetic_date_window_and_holdout_rejection(self):
        self.assertEqual(
            mlt.validate_synthetic_date("2025-11-01").isoformat(), "2025-11-01"
        )
        self.assertEqual(
            mlt.validate_synthetic_date("2026-12-26").isoformat(), "2026-12-26"
        )
        for bad in (
            "2025-10-31",
            "2026-12-27",
            "2026-12-28",
            "2027-01-15",
            "2027-02-25",
            "2027-02-26",
        ):
            with self.assertRaises(mlt.HoldoutError):
                mlt.validate_synthetic_date(bad)
        with self.assertRaises(mlt.Lane36Error):
            mlt.parse_iso_date("2026/12/26")

    def test_sport_configs_differ_and_are_defensive_copies(self):
        configs = {s: mlt.get_sport_config(s) for s in mlt.CORE_SPORTS}
        quote_bands = [configs[s]["quote_band"] for s in mlt.CORE_SPORTS]
        p_bands = [configs[s]["p_band"] for s in mlt.CORE_SPORTS]
        self.assertEqual(len(set(quote_bands)), len(mlt.CORE_SPORTS))
        self.assertGreater(len(set(p_bands)), 1)
        for sport, cfg in configs.items():
            qlo, qhi = cfg["quote_band"]
            plo, phi = cfg["p_band"]
            self.assertGreater(qlo, 0)
            self.assertLessEqual(qlo, qhi)
            self.assertGreater(plo, 0)
            self.assertLessEqual(plo, phi)
            self.assertLessEqual(phi, 1)
            self.assertEqual(cfg["base_legs"], 4)
        cfg = configs["NBA"]
        cfg["quote_band"] = (99.0, 100.0)
        self.assertEqual(mlt.get_sport_config("NBA")["quote_band"], (0.90, 0.98))


class TestPricingAndJointProbability(unittest.TestCase):
    def test_leg_multiplier_and_combo_multiplier_product(self):
        m1 = mlt.leg_multiplier(0.6, 1.05)
        self.assertAlmostEqual(m1, 1.0 / (0.6 * 1.05))
        combo = mlt.combo_multiplier([0.6, 0.7], [1.05, 0.98])
        self.assertAlmostEqual(combo, m1 * mlt.leg_multiplier(0.7, 0.98))
        self.assertEqual(mlt.combo_multiplier([], []), 1.0)
        with self.assertRaises(mlt.Lane36Error):
            mlt.leg_multiplier(0.0, 1.0)
        with self.assertRaises(mlt.Lane36Error):
            mlt.leg_multiplier(0.6, 0.0)
        with self.assertRaises(mlt.Lane36Error):
            mlt.combo_multiplier([0.6], [1.0, 1.1])

    def test_joint_hit_probability_independent_product_and_delta(self):
        probs = [0.6, 0.65, 0.58]
        self.assertAlmostEqual(mlt.joint_hit_probability(probs), 0.6 * 0.65 * 0.58)
        base_effect = mlt.marginal_leg_effect(
            [0.6, 0.65], [1.02, 0.98], 0.58, 0.97
        )
        self.assertAlmostEqual(
            base_effect["base_calibrated_hit_prob"], 0.6 * 0.65
        )
        self.assertAlmostEqual(
            base_effect["combo_calibrated_hit_prob"], 0.6 * 0.65 * 0.58
        )
        self.assertAlmostEqual(
            base_effect["delta_joint_hit_prob"], 0.6 * 0.65 * (0.58 - 1.0)
        )

    def test_joint_hit_probability_protected_miss_extension(self):
        self.assertAlmostEqual(
            mlt.joint_hit_probability([0.6, 0.7], [True, True], 0),
            0.6 * 0.7,
        )
        self.assertAlmostEqual(
            mlt.joint_hit_probability([0.6, 0.7], [True, True], 1),
            1.0 - (0.4 * 0.3),
        )
        # If only p1 is protected, one miss among protected means p1 can miss,
        # but unprotected p2 must hit.
        self.assertAlmostEqual(
            mlt.joint_hit_probability([0.6, 0.7], [True, False], 1),
            0.7,
        )
        self.assertAlmostEqual(
            mlt.joint_hit_probability([0.6, 0.7], [False, False], 1),
            0.6 * 0.7,
        )
        with self.assertRaises(mlt.Lane36Error):
            mlt.joint_hit_probability([0.6], [True], -1)

    def test_marginal_leg_effect_exact_formulas(self):
        base_p = [0.6, 0.65]
        base_s = [1.02, 0.98]
        add_p = 0.58
        add_s = 0.97
        stake = 10.0
        out = mlt.marginal_leg_effect(base_p, base_s, add_p, add_s, stake_dollars=stake)
        base_mult = 1.0 / (0.6 * 1.02) * 1.0 / (0.65 * 0.98)
        add_mult = 1.0 / (0.58 * 0.97)
        combo_mult = base_mult * add_mult
        base_hit = 0.6 * 0.65
        combo_hit = base_hit * 0.58
        self.assertAlmostEqual(out["base_multiplier"], base_mult)
        self.assertAlmostEqual(out["add_leg_multiplier"], add_mult)
        self.assertAlmostEqual(out["combo_multiplier"], combo_mult)
        self.assertAlmostEqual(out["delta_multiplier"], combo_mult - base_mult)
        self.assertAlmostEqual(out["base_calibrated_hit_prob"], base_hit)
        self.assertAlmostEqual(out["combo_calibrated_hit_prob"], combo_hit)
        self.assertAlmostEqual(out["delta_joint_hit_prob"], combo_hit - base_hit)
        base_ev = base_hit * base_mult - 1.0
        combo_ev = combo_hit * combo_mult - 1.0
        self.assertAlmostEqual(out["base_ev_per_dollar"], base_ev)
        self.assertAlmostEqual(out["combo_ev_per_dollar"], combo_ev)
        self.assertAlmostEqual(out["delta_ev_per_dollar"], combo_ev - base_ev)
        self.assertAlmostEqual(out["delta_ev_dollars"], (combo_ev - base_ev) * stake)
        self.assertAlmostEqual(out["base_break_even_prob"], 1.0 / base_mult)
        self.assertAlmostEqual(out["combo_break_even_prob"], 1.0 / combo_mult)
        self.assertAlmostEqual(out["add_leg_break_even_prob"], 0.58 * 0.97)
        self.assertAlmostEqual(out["combo_calibration_edge"], combo_hit - 1.0 / combo_mult)
        self.assertAlmostEqual(out["add_leg_calibration_edge"], 0.58 - 0.58 * 0.97)
        self.assertTrue(out["add_decision"])
        self.assertTrue(out["combo_positive_ev"])

    def test_delta_ev_sign_and_invariance_from_probabilities(self):
        shades = [1.02, 0.98]
        add_shade = 0.97
        e1 = mlt.marginal_leg_effect([0.55, 0.60], shades, 0.50, add_shade)
        e2 = mlt.marginal_leg_effect([0.75, 0.70], shades, 0.68, add_shade)
        self.assertAlmostEqual(e1["delta_ev_per_dollar"], e2["delta_ev_per_dollar"])
        self.assertGreater(e1["delta_ev_per_dollar"], 0.0)
        self.assertNotAlmostEqual(e1["delta_multiplier"], e2["delta_multiplier"])
        self.assertNotAlmostEqual(
            e1["delta_joint_hit_prob"], e2["delta_joint_hit_prob"]
        )
        fair = mlt.marginal_leg_effect([0.55, 0.60], shades, 0.50, 1.0)
        self.assertAlmostEqual(fair["delta_ev_per_dollar"], 0.0, places=12)
        self.assertFalse(fair["add_decision"])
        worse = mlt.marginal_leg_effect([0.55, 0.60], shades, 0.50, 1.03)
        self.assertLess(worse["delta_ev_per_dollar"], 0.0)
        self.assertFalse(worse["add_decision"])

    def test_quote_band_decisions_flip_and_boundaries(self):
        base_p = [0.6, 0.65]
        base_s = [1.02, 0.98]
        favorable = mlt.quote_band_decisions(base_p, base_s, 0.58, (0.90, 0.98))
        self.assertTrue(favorable["add_decision_at_low_shade"])
        self.assertTrue(favorable["add_decision_at_mid_shade"])
        self.assertTrue(favorable["add_decision_at_high_shade"])
        self.assertFalse(favorable["decision_flips_within_band"])
        unfavorable = mlt.quote_band_decisions(base_p, base_s, 0.58, (1.02, 1.10))
        self.assertFalse(unfavorable["add_decision_at_low_shade"])
        self.assertFalse(unfavorable["add_decision_at_high_shade"])
        self.assertFalse(unfavorable["decision_flips_within_band"])
        straddle = mlt.quote_band_decisions(base_p, base_s, 0.58, (0.96, 1.08))
        self.assertTrue(straddle["add_decision_at_low_shade"])
        self.assertFalse(straddle["add_decision_at_mid_shade"])
        self.assertFalse(straddle["add_decision_at_high_shade"])
        self.assertTrue(straddle["decision_flips_within_band"])
        boundary = mlt.quote_band_decisions(base_p, base_s, 0.58, (1.0, 1.10))
        self.assertFalse(boundary["add_decision_at_low_shade"])
        self.assertFalse(boundary["decision_flips_within_band"])
        with self.assertRaises(mlt.Lane36Error):
            mlt.quote_band_decisions(base_p, base_s, 0.58, (0.0, 1.0))
        with self.assertRaises(mlt.Lane36Error):
            mlt.quote_band_decisions(base_p, base_s, 0.58, (1.2, 1.1))
        with self.assertRaises(mlt.Lane36Error):
            mlt.quote_band_decisions(base_p, base_s, 0.58, (1.0,))


class TestComboGuardsAndBuilders(unittest.TestCase):
    def _valid_kalshi_legs(self):
        return [
            {"market_type": "player_prop", "side": "YES", "ticker": "SYN-NBA-P1*PROT"},
            {"market_type": "team", "side": "NO", "ticker": "SYN-NBA-TEAM"},
        ]

    def test_kalshi_protected_picks_prot_and_dollar_guards(self):
        legs = self._valid_kalshi_legs()
        out = mlt.validate_kalshi_combo(legs, True, 10.0)
        self.assertTrue(out["valid"])
        self.assertTrue(out["stake_dollar_only"])
        self.assertEqual(out["stake"], {"amount": 10.0, "currency": "USD"})
        self.assertTrue(out["legs"][0]["prot_required"])
        self.assertTrue(out["legs"][0]["prot_marked"])
        with self.assertRaises(mlt.ComboRuleError):
            mlt.validate_kalshi_combo(
                [{"market_type": "player_prop", "side": "YES", "ticker": "SYN-X"}],
                True,
                10.0,
            )
        with self.assertRaises(mlt.ComboRuleError):
            mlt.validate_kalshi_combo(legs, False, 10.0)
        # NO player prop does not need *PROT; prot flag also satisfies marker.
        self.assertTrue(
            mlt.validate_kalshi_combo(
                [{"market_type": "player_prop", "side": "NO", "ticker": "SYN-X"}],
                True,
                10.0,
            )["valid"]
        )
        self.assertTrue(
            mlt.validate_kalshi_combo(
                [{"is_player_prop": True, "side": "YES", "ticker": "SYN-X", "prot": True}],
                True,
                {"amount": 5, "currency": "USD"},
            )["valid"]
        )

    def test_kalshi_dollar_only_stake_rejections(self):
        self.assertEqual(mlt.validate_kalshi_stake(25.0)["currency"], "USD")
        self.assertEqual(
            mlt.validate_kalshi_stake({"amount": 25, "unit": "dollars"})["amount"], 25.0
        )
        bad = [
            0,
            -5.0,
            True,
            "10 USD",
            {"amount": 25, "currency": "contracts"},
            {"amount": 25, "unit": "shares"},
            {"amount": 25, "unit": "percent"},
            {"amount": 25, "currency": "USD", "contracts": 25},
            {"amount": 0, "currency": "USD"},
            {"amount": 25},
        ]
        for stake in bad:
            with self.assertRaises(mlt.ComboRuleError):
                mlt.validate_kalshi_stake(stake)

    def test_dabble_exact_16_and_independence_guards(self):
        legs = [
            {"event_id": f"E{i}", "independence_flag": True}
            for i in range(mlt.DABBLE_EXACT_LEGS)
        ]
        out = mlt.validate_dabble_slip(legs)
        self.assertTrue(out["valid"])
        self.assertTrue(out["exact_16"])
        self.assertEqual(out["n_legs"], 16)
        with self.assertRaises(mlt.DabbleRuleError):
            mlt.validate_dabble_slip(legs[:15])
        with self.assertRaises(mlt.DabbleRuleError):
            mlt.validate_dabble_slip(legs + [{"event_id": "E16", "independence_flag": True}])
        missing = [{"event_id": f"E{i}"} for i in range(16)]
        with self.assertRaises(mlt.DabbleRuleError):
            mlt.validate_dabble_slip(missing)
        duplicate = [
            {"event_id": f"E{i % 15}", "independence_flag": True} for i in range(16)
        ]
        with self.assertRaises(mlt.DabbleRuleError):
            mlt.validate_dabble_slip(duplicate)
        false_flag = [dict(leg) for leg in legs]
        false_flag[3]["independence_flag"] = False
        with self.assertRaises(mlt.DabbleRuleError):
            mlt.validate_dabble_slip(false_flag)

    def test_synthetic_leg_builders(self):
        k = mlt.make_kalshi_leg("NHL", 2, 0.6, 1.05)
        self.assertEqual(k["side"], "YES")
        self.assertEqual(k["market_type"], "player_prop")
        self.assertIn("*PROT", k["ticker"])
        self.assertAlmostEqual(k["decimal_multiplier"], 1.0 / (0.6 * 1.05))
        d = mlt.make_dabble_leg("MLB", 4, 0.55, 1.02)
        self.assertTrue(d["independence_flag"])
        self.assertEqual(d["event_id"], "SYN-MLB-EVENT-004")
        other = mlt.make_dabble_leg("MLB", 5, 0.56, 1.02)
        self.assertNotEqual(d["event_id"], other["event_id"])
        with self.assertRaises(mlt.NonCoreSportError):
            mlt.make_kalshi_leg("SOCCER", 0, 0.6, 1.0)


class TestBooksEvaluationAndCSV(unittest.TestCase):
    def test_generate_sport_books_deterministic_and_in_bounds(self):
        books1 = mlt.generate_sport_books("NHL", n_books=50, seed=123)
        books2 = mlt.generate_sport_books("NHL", n_books=50, seed=123)
        self.assertEqual(books1, books2)
        self.assertEqual(len(books1), 50)
        qlo, qhi = mlt.get_sport_config("NHL")["quote_band"]
        plo, phi = mlt.get_sport_config("NHL")["p_band"]
        for book in books1:
            self.assertEqual(len(book["base_probs"]), 4)
            self.assertEqual(len(book["base_shades"]), 4)
            for p in book["base_probs"] + [book["add_prob"]]:
                self.assertGreaterEqual(p, plo)
                self.assertLessEqual(p, phi)
            for s in book["base_shades"] + [book["add_shade"]]:
                self.assertGreaterEqual(s, qlo)
                self.assertLessEqual(s, qhi)
        self.assertNotEqual(books1, mlt.generate_sport_books("NHL", n_books=50, seed=124))
        self.assertNotEqual(books1, mlt.generate_sport_books("NBA", n_books=50, seed=123))
        with self.assertRaises(mlt.Lane36Error):
            mlt.generate_sport_books("NHL", n_books=0)
        with self.assertRaises(mlt.Lane36Error):
            mlt.generate_sport_books("NHL", n_books=2, quote_band=(1.2, 1.1))

    def test_evaluate_sport_deterministic_decisions_and_guards(self):
        nba1 = mlt.evaluate_sport("NBA", n_books=120, seed=77)
        nba2 = mlt.evaluate_sport("NBA", n_books=120, seed=77)
        self.assertEqual(nba1, nba2)
        self.assertTrue(nba1["synthetic_only"])
        self.assertEqual(nba1["base_legs"], 4)
        self.assertEqual(nba1["combo_legs"], 5)
        self.assertAlmostEqual(nba1["add_rate_actual_quote"], 1.0)
        self.assertAlmostEqual(nba1["add_rate_at_band_mid"], 1.0)
        self.assertFalse(nba1["decision_changes_with_quote_band"])
        self.assertAlmostEqual(nba1["kalshi_guard_valid_rate"], 1.0)
        self.assertGreater(nba1["mean_delta_multiplier"], 0.0)
        self.assertLess(nba1["mean_delta_joint_hit_prob"], 0.0)
        self.assertGreater(nba1["mean_delta_ev_dollars"], 0.0)
        ncaaf = mlt.evaluate_sport("NCAAF", n_books=120, seed=77)
        self.assertAlmostEqual(ncaaf["add_rate_actual_quote"], 0.0)
        self.assertAlmostEqual(ncaaf["add_rate_at_band_low"], 0.0)
        self.assertFalse(ncaaf["decision_changes_with_quote_band"])
        nfl = mlt.evaluate_sport("NFL", n_books=120, seed=77)
        self.assertTrue(nfl["decision_changes_with_quote_band"])
        self.assertAlmostEqual(nfl["add_rate_at_band_low"], 1.0)
        self.assertAlmostEqual(nfl["add_rate_at_band_high"], 0.0)
        self.assertGreater(nfl["decision_flip_rate_within_band"], 0.0)
        self.assertAlmostEqual(nfl["kalshi_guard_valid_rate"], 1.0)
        self.assertGreater(nfl["mean_delta_multiplier"], 0.0)

    def test_evaluate_dabble16_exact_sensitivity(self):
        kalshi = mlt.evaluate_sport("NHL", n_books=80, seed=55)
        dabble = mlt.evaluate_sport_dabble16("NHL", n_books=80, seed=55)
        self.assertEqual(dabble["base_legs"], 15)
        self.assertEqual(dabble["combo_legs"], 16)
        self.assertAlmostEqual(dabble["dabble_guard_valid_rate"], 1.0)
        self.assertGreater(dabble["mean_delta_multiplier"], kalshi["mean_delta_multiplier"])
        self.assertLess(dabble["mean_delta_joint_hit_prob"], 0.0)
        self.assertGreater(dabble["mean_delta_joint_hit_prob"], -0.01)
        self.assertGreater(dabble["mean_add_leg_multiplier"], 1.0)
        self.assertTrue(dabble["decision_changes_with_quote_band"])

    def test_compare_sports_six_rows_and_structure(self):
        rows = mlt.compare_sports(n_books=60, seed=99)
        self.assertEqual([r["sport"] for r in rows], list(mlt.CORE_SPORTS))
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertTrue(row["synthetic_only"])
            self.assertEqual(row["n_books"], 60)
            self.assertEqual(row["kalshi_base_legs"], 4)
            self.assertEqual(row["kalshi_combo_legs"], 5)
            self.assertEqual(row["dabble_base_legs"], 15)
            self.assertEqual(row["dabble_combo_legs"], 16)
            self.assertAlmostEqual(row["kalshi_guard_valid_rate"], 1.0)
            self.assertAlmostEqual(row["dabble_guard_valid_rate"], 1.0)
            self.assertGreater(row["kalshi_mean_delta_multiplier"], 0.0)
            self.assertLess(row["kalshi_mean_delta_joint_hit_prob"], 0.0)
            self.assertGreaterEqual(row["kalshi_mean_combo_calibrated_hit_prob"], 0.0)
            self.assertLessEqual(row["kalshi_mean_combo_calibrated_hit_prob"], 1.0)
            self.assertIn("kalshi_mean_combo_break_even_prob", row)
            self.assertIn("kalshi_mean_combo_calibration_edge", row)
        self.assertEqual(len({r["quote_band_lo"] for r in rows}), 6)
        by_sport = {r["sport"]: r for r in rows}
        self.assertEqual(by_sport["NBA"]["kalshi_add_rate_actual_quote"], 1.0)
        self.assertEqual(by_sport["MLB"]["kalshi_add_rate_actual_quote"], 0.0)
        self.assertGreater(
            by_sport["NBA"]["kalshi_mean_delta_ev_dollars"],
            by_sport["MLB"]["kalshi_mean_delta_ev_dollars"],
        )
        self.assertTrue(by_sport["NFL"]["kalshi_decision_changes_with_quote_band"])
        self.assertFalse(by_sport["NBA"]["kalshi_decision_changes_with_quote_band"])

    def test_csv_writer_lf_only_and_expected_header_rows(self):
        rows = mlt.compare_sports(n_books=25, seed=11)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sport_comparison.csv")
            mlt.write_sport_comparison_csv(rows, path)
            with open(path, "rb") as fh:
                raw = fh.read()
            self.assertNotIn(b"\r", raw)
            lines = raw.decode("utf-8").splitlines()
            self.assertEqual(len(lines), 7)
            self.assertTrue(lines[0].startswith("sport,synthetic_only,"))
            with open(path, "r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                self.assertEqual(reader.fieldnames, mlt.CSV_FIELDS)
                loaded = list(reader)
            self.assertEqual([r["sport"] for r in loaded], list(mlt.CORE_SPORTS))
            self.assertEqual(loaded[0]["synthetic_only"], "true")
            self.assertEqual(loaded[0]["kalshi_base_legs"], "4")
            self.assertEqual(loaded[0]["dabble_combo_legs"], "16")
            with self.assertRaises(mlt.Lane36Error):
                mlt.write_sport_comparison_csv([{"sport": "NBA"}], path)


if __name__ == "__main__":
    unittest.main()
