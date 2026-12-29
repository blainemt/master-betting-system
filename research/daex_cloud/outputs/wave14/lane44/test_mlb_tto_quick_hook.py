"""Deterministic unit tests for Lane 44 MLB TTO quick-hook rules (CLA-353)."""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import mlb_tto_quick_hook as qh


def _leg(leg_id="T1", player="P1", game="G1", event="E1", **kwargs):
    params = {
        "leg_id": leg_id,
        "game_date": "2026-05-01",
        "player_id": player,
        "game_id": game,
        "event_id": event,
        "prop_side": "UNDER",
        "calibrated_prob": 0.66,
        "quote_shade": 0.97,
        "tto_features": qh._high_q_features(),
    }
    params.update(kwargs)
    return qh.make_synthetic_leg(**params)


class TestValidationAndIndex(unittest.TestCase):
    def test_core_six_accept_and_non_core_reject(self):
        for sport in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
            self.assertEqual(qh.validate_sport(sport), sport)
        for bad in ("SOCCER", "TENNIS", "UFC", "MMA", "BOXING"):
            with self.assertRaises(qh.NonCoreSportError):
                qh.validate_sport(bad)

    def test_synthetic_date_window_and_holdout_rejection(self):
        self.assertEqual(qh.validate_synthetic_date("2025-11-01").isoformat(), "2025-11-01")
        self.assertEqual(qh.validate_synthetic_date("2026-12-26").isoformat(), "2026-12-26")
        for bad in (
            "2025-10-31",
            "2026-12-27",
            "2026-12-28",
            "2027-01-15",
            "2027-02-25",
            "2027-02-26",
        ):
            with self.assertRaises(qh.HoldoutError):
                qh.validate_synthetic_date(bad)
        with self.assertRaises(qh.Lane44Error):
            qh.parse_iso_date("2026/12/26")

    def test_quick_hook_index_bounds_components_and_alignment(self):
        high = qh.quick_hook_breakdown(**qh._high_q_features())
        mid = qh.quick_hook_breakdown(**qh._mid_q_features())
        low = qh.quick_hook_breakdown(**qh._low_q_features())
        self.assertAlmostEqual(high["index"], 95.08333333333333, places=8)
        self.assertAlmostEqual(mid["index"], 61.16666666666667, places=8)
        self.assertAlmostEqual(low["index"], 14.749999999999988, places=6)
        self.assertGreater(high["index"], mid["index"])
        self.assertGreater(mid["index"], low["index"])
        for b in (high, mid, low):
            self.assertGreaterEqual(b["index"], 0.0)
            self.assertLessEqual(b["index"], 100.0)
            for v in b["components"].values():
                self.assertGreaterEqual(v, 0.0)
                self.assertLessEqual(v, 1.0)
        self.assertAlmostEqual(
            qh.alignment_score(high["index"], "UNDER"), high["index"]
        )
        self.assertAlmostEqual(
            qh.alignment_score(high["index"], "OVER"), 100.0 - high["index"]
        )
        with self.assertRaises(qh.Lane44Error):
            qh.alignment_score(101.0, "UNDER")
        with self.assertRaises(qh.Lane44Error):
            qh.alignment_score(50.0, "SIDEWAYS")
        with self.assertRaises(qh.Lane44Error):
            qh.quick_hook_index(0.8, 0.8, 90, 1.2, 0.5, 0.8)

    def test_ladder_thresholds_and_caps_are_monotonic(self):
        rungs = list(qh.LADDER_ORDER)
        self.assertEqual(rungs, ["100x", "250x", "500x", "1000x"])
        self.assertEqual(
            [qh.KALSHI_LADDERS[r]["target_multiplier"] for r in rungs],
            [100.0, 250.0, 500.0, 1000.0],
        )
        supports = [qh.KALSHI_LADDERS[r]["min_tto_support"] for r in rungs]
        probs = [qh.KALSHI_LADDERS[r]["min_prob"] for r in rungs]
        shades = [qh.KALSHI_LADDERS[r]["max_quote_shade"] for r in rungs]
        caps = [qh.KALSHI_LADDERS[r]["player_cap_usd"] for r in rungs]
        self.assertEqual(supports, sorted(supports))
        self.assertEqual(probs, sorted(probs))
        self.assertEqual(shades, sorted(shades, reverse=True))
        self.assertEqual(caps, sorted(caps, reverse=True))
        self.assertGreaterEqual(min(caps), qh.STAKE_DOLLARS)
        self.assertEqual(qh.DABBLE_CONFIG["exact_legs"], 16)


class TestGuards(unittest.TestCase):
    def test_kalshi_protected_picks_prot_and_dollar_guards(self):
        good = [
            {"market_type": "player_prop", "side": "YES", "ticker": "SYN-MLB-P1*PROT"},
            {"market_type": "team", "side": "NO", "ticker": "SYN-MLB-TEAM"},
        ]
        out = qh.validate_kalshi_combo(good, True, 10.0)
        self.assertTrue(out["valid"])
        self.assertEqual(out["stake"], {"amount": 10.0, "currency": "USD"})
        self.assertTrue(out["protected_picks_enabled"])
        with self.assertRaises(qh.ComboRuleError):
            qh.validate_kalshi_combo(
                [{"market_type": "player_prop", "side": "YES", "ticker": "SYN-MLB-P1"}],
                True,
                10.0,
            )
        with self.assertRaises(qh.ComboRuleError):
            qh.validate_kalshi_combo(good, False, 10.0)
        for stake in (
            0,
            -5,
            True,
            "10 USD",
            {"amount": 10, "currency": "contracts"},
            {"amount": 10, "unit": "shares"},
            {"amount": 10, "unit": "percent"},
            {"amount": 10, "currency": "USD", "contracts": 10},
        ):
            with self.assertRaises(qh.ComboRuleError):
                qh.validate_kalshi_stake(stake)
        self.assertTrue(
            qh.validate_kalshi_combo(
                [{"is_player_prop": True, "side": "YES", "ticker": "X", "prot": True}],
                True,
                {"amount": 5, "unit": "dollars"},
            )["valid"]
        )

    def test_dabble_exact_16_and_independence_guards(self):
        legs = [
            {
                "event_id": f"E{i}",
                "player_id": f"P{i}",
                "game_id": f"G{i}",
                "independence_flag": True,
            }
            for i in range(16)
        ]
        out = qh.validate_dabble_slip(legs)
        self.assertTrue(out["valid"])
        self.assertTrue(out["exact_16"])
        with self.assertRaises(qh.DabbleRuleError):
            qh.validate_dabble_slip(legs[:15])
        with self.assertRaises(qh.DabbleRuleError):
            qh.validate_dabble_slip(legs + [{"event_id": "E16", "player_id": "P16", "game_id": "G16", "independence_flag": True}])
        for mutate in (
            lambda x: x[0].__setitem__("independence_flag", False),
            lambda x: x[1].__setitem__("event_id", "E0"),
            lambda x: x[1].__setitem__("player_id", "P0"),
            lambda x: x[1].__setitem__("game_id", "G0"),
            lambda x: x[1].pop("independence_flag"),
        ):
            bad = copy.deepcopy(legs)
            mutate(bad)
            with self.assertRaises(qh.DabbleRuleError):
                qh.validate_dabble_slip(bad)


class TestEvaluationAndSelection(unittest.TestCase):
    def test_inclusion_thresholds_on_worked_legs(self):
        high = _leg("HIGH", "P1", "G1", "E1")
        mid = _leg(
            "MID",
            "P2",
            "G2",
            "E2",
            calibrated_prob=0.58,
            quote_shade=1.02,
            tto_features=qh._mid_q_features(),
        )
        low = _leg(
            "LOW",
            "P3",
            "G3",
            "E3",
            calibrated_prob=0.56,
            quote_shade=1.00,
            tto_features=qh._low_q_features(),
        )
        for ladder in qh.LADDER_ORDER:
            self.assertTrue(qh.evaluate_leg(high, "kalshi", ladder)["eligible"], ladder)
        self.assertTrue(qh.evaluate_leg(mid, "kalshi", "100x")["eligible"])
        for ladder in ("250x", "500x", "1000x"):
            self.assertFalse(qh.evaluate_leg(mid, "kalshi", ladder)["eligible"], ladder)
        self.assertFalse(qh.evaluate_leg(low, "kalshi", "100x")["eligible"])
        self.assertIn(
            "support_below_threshold",
            qh.evaluate_leg(low, "kalshi", "100x")["veto_reasons"],
        )

    def test_vetoes_injury_lineup_prob_shade_prot_sport_date(self):
        cases = [
            ("injury_flag", {"injury_flag": True}, "injury_flag"),
            ("lineup_unconfirmed", {"lineup_confirmed": False}, "lineup_unconfirmed"),
            ("bad_shade", {"quote_shade": 1.10}, "quote_shade_above_max"),
            ("low_prob", {"calibrated_prob": 0.50}, "prob_below_threshold"),
            ("non_mlb", {"sport": "NBA"}, "sport_not_mlb"),
        ]
        for i, (name, kwargs, expected) in enumerate(cases):
            leg = _leg(name, f"PV{i}", f"GV{i}", f"EV{i}", **kwargs)
            ev = qh.evaluate_leg(leg, "kalshi", "100x")
            self.assertFalse(ev["eligible"], name)
            self.assertIn(expected, ev["veto_reasons"], name)
        leg_missing_prot = _leg("NOPROT", "PN", "GN", "EN")
        leg_missing_prot["ticker"] = "SYN-MLB-UNDER-PN-NOPROT"
        ev = qh.evaluate_leg(leg_missing_prot, "kalshi", "100x")
        self.assertIn("missing_star_prot", ev["veto_reasons"])
        leg_holdout = _leg("HOLD", "PH", "GH", "EH")
        leg_holdout["game_date"] = "2026-12-28"
        ev = qh.evaluate_leg(leg_holdout, "kalshi", "100x")
        self.assertIn("holdout_window_date", ev["veto_reasons"])
        leg_noncore = _leg("SOC", "PS", "GS", "ES", sport="MLB")
        leg_noncore["sport"] = "SOCCER"
        self.assertIn(
            "non_core_sport", qh.evaluate_leg(leg_noncore, "kalshi", "100x")["veto_reasons"]
        )

    def test_target_player_and_ladder_exposure_caps(self):
        a = _leg("A", "PA", "GA", "EA")
        b = _leg("B", "PB", "GB", "EB")
        exp = qh.empty_kalshi_exposure()
        exp["player_rung"][("PA", "100x")] = 50.0  # at $50 player cap
        # Request 300x? use 100x target cap test: A at cap skipped, B selected.
        res = qh.select_kalshi_ladder([a, b], "100x", exposure=exp, stake_dollars=10.0)
        self.assertEqual(res["selected_ids"], ["B"])
        self.assertEqual(res["vetoed_counts"].get("player_rung_exposure_cap_reached"), 1)
        exp_ladder = qh.empty_kalshi_exposure()
        exp_ladder["ladder"]["100x"] = 595.0  # +10 > $600 ladder cap
        res2 = qh.select_kalshi_ladder([a, b], "100x", exposure=exp_ladder, stake_dollars=10.0)
        self.assertEqual(res2["selected_count"], 0)
        self.assertEqual(res2["vetoed_counts"].get("ladder_exposure_cap_reached"), 2)
        self.assertFalse(res2["guards"]["valid"])

    def test_safer_ceiling_rung_cap_blocks_tightening_and_switches_player(self):
        a = _leg("A", "PA", "GA", "EA")
        b = _leg("B", "PB", "GB", "EB")
        # A qualifies for both 100x and 250x; 100x safer rung is at $50 cap.
        self.assertTrue(qh.evaluate_leg(a, "kalshi", "100x")["eligible"])
        self.assertTrue(qh.evaluate_leg(a, "kalshi", "250x")["eligible"])
        exp = qh.empty_kalshi_exposure()
        exp["player_rung"][("PA", "100x")] = 50.0
        res = qh.select_kalshi_ladder([a, b], "250x", exposure=exp, stake_dollars=10.0)
        self.assertEqual(res["selected_ids"], ["B"])
        self.assertEqual(
            res["vetoed_counts"].get("safer_ceiling_rung_capped_switch_player"), 1
        )
        self.assertNotIn("A", res["selected_ids"])
        # If A's safer 100x rung has room, A is allowed to be selected at 250x.
        exp_room = qh.empty_kalshi_exposure()
        exp_room["player_rung"][("PA", "100x")] = 40.0  # 40+10 == cap, still capacity
        # Wait: 40+10 == 50 means cap is full after adding, so should be treated
        # as at cap (no remaining room); use 30.0 for genuine room.
        exp_room["player_rung"][("PA", "100x")] = 30.0
        res_room = qh.select_kalshi_ladder([a, b], "250x", exposure=exp_room, stake_dollars=10.0)
        self.assertIn("A", res_room["selected_ids"])
        self.assertNotIn(
            "safer_ceiling_rung_capped_switch_player", res_room["vetoed_counts"]
        )

    def test_independence_rejects_duplicates_in_selection(self):
        a = _leg("A", "PA", "GA", "EA")
        dup_player = _leg("A2", "PA", "GB", "EB")
        dup_event = _leg("A3", "PC", "GC", "EA")
        dup_game = _leg("A4", "PD", "GA", "ED")
        b = _leg("B", "PB", "GX", "EX")
        res = qh.select_kalshi_ladder([a, dup_player, dup_event, dup_game, b], "100x")
        self.assertEqual(res["selected_ids"], ["A", "B"])
        self.assertGreaterEqual(res["vetoed_counts"].get("duplicate_player", 0), 1)
        self.assertGreaterEqual(res["vetoed_counts"].get("duplicate_event", 0), 1)
        self.assertGreaterEqual(res["vetoed_counts"].get("duplicate_game", 0), 1)
        self.assertTrue(res["independence"]["valid"])

    def test_dabble_selection_exact16_duplicates_and_insufficient_pool(self):
        pool = [
            _leg(
                f"D{j:02d}",
                f"PD{j:02d}",
                f"GD{j:02d}",
                f"ED{j:02d}",
                calibrated_prob=0.62,
                quote_shade=0.98,
            )
            for j in range(20)
        ]
        sel = qh.select_dabble16(pool, stake_dollars=10.0)
        self.assertTrue(sel["complete"])
        self.assertEqual(sel["selected_count"], 16)
        self.assertTrue(sel["guards"]["exact_16"])
        self.assertTrue(sel["independence"]["valid"])
        self.assertEqual(sel["exposure_after"]["slip"], 160.0)
        # Duplicate event is vetoed and an alternate fills to 16.
        dup = copy.deepcopy(pool[2])
        dup["leg_id"] = "AA-DUP"
        dup["event_id"] = pool[0]["event_id"]
        dup["tto_support_score"] = 100.0
        sel_dup = qh.select_dabble16([pool[0], pool[1], dup] + pool[3:19], stake_dollars=10.0)
        self.assertTrue(sel_dup["complete"])
        self.assertGreaterEqual(sel_dup["vetoed_counts"].get("duplicate_event", 0), 1)
        # Too few eligible legs cannot complete exact 16.
        short = qh.select_dabble16(pool[:10], stake_dollars=10.0)
        self.assertFalse(short["complete"])
        self.assertEqual(short["selected_count"], 10)
        self.assertIsNone(short["guards"])
        self.assertIn("insufficient_eligible_legs", short["vetoed_counts"])
        # Player exposure ledger cap blocks repeated player.
        exp = qh.empty_dabble_exposure()
        exp["player"]["PD00"] = 10.0
        sel_exp = qh.select_dabble16(pool, exposure=exp, stake_dollars=10.0)
        self.assertNotIn("D00", sel_exp["selected_ids"])
        self.assertGreaterEqual(
            sel_exp["vetoed_counts"].get("dabble_player_exposure_cap_reached", 0), 1
        )
        self.assertTrue(sel_exp["complete"])


class TestDatasetResultsAndArtifacts(unittest.TestCase):
    def test_synthetic_dataset_deterministic_bounds_and_no_holdout(self):
        legs1 = qh.generate_synthetic_legs(n_legs=90, seed=77)
        legs2 = qh.generate_synthetic_legs(n_legs=90, seed=77)
        legs3 = qh.generate_synthetic_legs(n_legs=90, seed=78)
        self.assertEqual(legs1, legs2)
        self.assertNotEqual(legs1, legs3)
        self.assertEqual(len(legs1), 90)
        for leg in legs1:
            self.assertEqual(leg["sport"], "MLB")
            d = qh.parse_iso_date(leg["game_date"])
            self.assertGreaterEqual(d, qh.SYNTHETIC_START)
            self.assertLessEqual(d, qh.MAX_SYNTHETIC_DATE)
            self.assertLess(d, qh.HOLDOUT_START)
            self.assertIn("*PROT", leg["ticker"])
            self.assertEqual(leg["side"], "YES")
            self.assertEqual(leg["market_type"], "player_prop")
            self.assertGreaterEqual(leg["tto_support_score"], 0.0)
            self.assertLessEqual(leg["tto_support_score"], 100.0)

    def test_build_results_structure_synthetic_summary(self):
        res = qh.build_results(seed=qh.MASTER_SEED, n_legs=240)
        self.assertEqual(res["lane"], "lane44")
        self.assertEqual(res["task"], "CLA-353")
        self.assertTrue(res["all_metrics_synthetic"])
        self.assertFalse(res["subject_lane31"]["present"])
        self.assertIn("not present", res["subject_lane31"]["note"])
        self.assertEqual(res["synthetic_data"]["n_legs"], 240)
        self.assertEqual(res["synthetic_data"]["holdout_rows"], 0)
        self.assertEqual(res["synthetic_data"]["sports"], ["MLB"])
        # All selected legs respect ladder thresholds and guards.
        summary = res["synthetic_selection_summary"]
        elig = summary["per_ladder_eligibility_counts"]
        self.assertGreaterEqual(elig["100x"], elig["250x"])
        self.assertGreaterEqual(elig["250x"], elig["500x"])
        self.assertGreaterEqual(elig["500x"], elig["1000x"])
        for ladder in qh.LADDER_ORDER:
            s = summary["kalshi_ladders"][ladder]
            cfg = qh.KALSHI_LADDERS[ladder]
            self.assertTrue(s["guards_valid"], ladder)
            self.assertTrue(s["independence_valid"], ladder)
            self.assertGreaterEqual(s["min_selected_support"], cfg["min_tto_support"] - 1e-9)
            self.assertGreaterEqual(s["min_selected_prob"], cfg["min_prob"] - 1e-9)
            self.assertLessEqual(s["max_selected_shade"], cfg["max_quote_shade"] + 1e-9)
            self.assertLessEqual(s["exposure_used_usd"], cfg["ladder_cap_usd"] + 1e-9)
        ds = summary["dabble16"]
        self.assertTrue(ds["complete"])
        self.assertEqual(ds["selected_count"], 16)
        self.assertTrue(ds["guards_valid"])
        self.assertTrue(ds["independence_valid"])
        self.assertEqual(ds["exposure_used_usd"], 160.0)

    def test_worked_examples_thresholds_cap_switch_dabble_and_holdout(self):
        res = qh.build_results(seed=qh.MASTER_SEED, n_legs=120)
        w = res["worked_examples"]
        self.assertEqual(len(w["threshold_matrix"]), 8)
        by_id = {row["leg_id"]: row for row in w["threshold_matrix"]}
        self.assertTrue(all(by_id["EX-HIGH"][r]["eligible"] for r in qh.LADDER_ORDER))
        self.assertTrue(by_id["EX-MID"]["100x"]["eligible"])
        self.assertFalse(by_id["EX-MID"]["250x"]["eligible"])
        self.assertIn("support_below_threshold", by_id["EX-LOW"]["100x"]["veto_reasons"])
        self.assertIn("injury_flag", by_id["EX-INJURED"]["100x"]["veto_reasons"])
        self.assertIn("lineup_unconfirmed", by_id["EX-UNCONFIRMED"]["100x"]["veto_reasons"])
        self.assertIn("quote_shade_above_max", by_id["EX-BAD-SHADE"]["100x"]["veto_reasons"])
        self.assertIn("prob_below_threshold", by_id["EX-LOW-PROB"]["100x"]["veto_reasons"])
        cap = w["safer_ceiling_cap_switch"]
        self.assertEqual(cap["selected_ids"], ["EX-CAP-B"])
        self.assertEqual(cap["vetoed_counts"].get("safer_ceiling_rung_capped_switch_player"), 1)
        self.assertEqual(cap["exposure_before_usd"], {"MLBP-CAP-A|100x": 50.0})
        dab = w["dabble16_selection"]
        self.assertTrue(dab["complete"])
        self.assertEqual(dab["selected_count"], 16)
        self.assertTrue(dab["guards_valid"])
        self.assertGreater(dab["synthetic_combo_multiplier"], 0.0)
        dup = w["independence_veto_example"]
        self.assertTrue(dup["duplicate_event_vetoed"])
        hold = w["holdout_rejection_example"]
        self.assertEqual(hold["game_date"], "2026-12-28")
        self.assertIn("holdout_window_date", hold["evaluate_100x"]["veto_reasons"])

    def test_write_results_lf_and_committed_json_matches_fresh(self):
        res = qh.build_results(seed=qh.MASTER_SEED, n_legs=120)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "rules_results.json")
            qh.write_results(res, path)
            with open(path, "rb") as fh:
                raw = fh.read()
            self.assertNotIn(b"\r", raw)
            loaded = json.loads(raw.decode("utf-8"))
            self.assertEqual(loaded["lane"], "lane44")
            self.assertTrue(loaded["all_metrics_synthetic"])
        self.assertTrue(os.path.exists(qh.RESULTS_PATH))
        with open(qh.RESULTS_PATH, "rb") as fh:
            raw_committed = fh.read()
        self.assertNotIn(b"\r", raw_committed)
        committed = json.loads(raw_committed.decode("utf-8"))
        self.assertEqual(committed["lane"], "lane44")
        self.assertEqual(committed["task"], "CLA-353")
        self.assertTrue(committed["all_metrics_synthetic"])
        self.assertEqual(committed["synthetic_data"]["n_legs"], qh.N_SYNTHETIC_LEGS)
        self.assertEqual(committed["synthetic_data"]["holdout_rows"], 0)
        fresh = qh.build_results()
        self.assertEqual(committed["synthetic_selection_summary"], fresh["synthetic_selection_summary"])
        self.assertEqual(committed["worked_examples"], fresh["worked_examples"])
        self.assertEqual(committed["rules"], fresh["rules"])
        self.assertIn("safer ceiling rung", committed["rules"]["ceiling_rung_rule"].lower())


if __name__ == "__main__":
    unittest.main()
