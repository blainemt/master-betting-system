"""Deterministic unit tests for Lane 32 transfer library and walk-forward harness."""

from __future__ import annotations

import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import transfer_features as tf
import walkforward_harness as wh


class TestValidationAndCoreSix(unittest.TestCase):
    def test_core_six_accept_and_non_core_reject(self):
        for sport in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
            self.assertEqual(tf.validate_sport(sport), sport)
        self.assertEqual(tf.validate_sport(" nhl "), "NHL")
        for sport in ("SOCCER", "TENNIS", "UFC", "MMA", "BOXING", "GOLF"):
            with self.assertRaises(tf.NonCoreSportError):
                tf.validate_sport(sport)

    def test_holdout_rejection_and_pre_holdout_accept(self):
        self.assertEqual(tf.validate_row_date("2025-11-01").isoformat(), "2025-11-01")
        self.assertEqual(tf.validate_row_date("2026-12-26").isoformat(), "2026-12-26")
        self.assertEqual(tf.validate_row_date("2026-12-27").isoformat(), "2026-12-27")
        for bad in ("2026-12-28", "2026-12-31", "2027-01-15", "2027-02-25", "2027-02-26"):
            with self.assertRaises(tf.HoldoutLeakageError):
                tf.validate_row_date(bad)
        with self.assertRaises(tf.LaneError):
            tf.parse_iso_date("2026/12/26")

    def test_future_leakage_helpers_reject_future_and_filter_same_day(self):
        prior = {"game_date": "2026-06-09", "x": 1}
        same_day = {"game_date": "2026-06-10", "x": 2}
        future = {"game_date": "2026-06-11", "x": 3}
        self.assertEqual(tf.strict_prior_rows([prior, same_day], "2026-06-10"), [prior])
        with self.assertRaises(tf.FutureLeakageError):
            tf.strict_prior_rows([prior, same_day, future], "2026-06-10")
        with self.assertRaises(tf.FutureLeakageError):
            tf.assert_no_future_leakage([prior, same_day], "2026-06-10")
        self.assertTrue(tf.assert_no_future_leakage([prior], "2026-06-10"))
        with self.assertRaises(tf.HoldoutLeakageError):
            tf.strict_prior_rows([{"game_date": "2026-12-29", "x": 4}], "2026-12-30")


class TestShotAttemptAndBlocking(unittest.TestCase):
    def test_shot_attempt_conservation_law_and_failure(self):
        out = tf.shot_attempt_conservation(3, 2, 1, attempts=6)
        self.assertEqual(out["attempts"], 6.0)
        self.assertEqual(out["residual"], 0.0)
        self.assertAlmostEqual(out["conversion_rate"], 0.5)
        with self.assertRaises(tf.ConservationError):
            tf.shot_attempt_conservation(3, 2, 1, attempts=7)
        with self.assertRaises(tf.ConservationError):
            tf.shot_attempt_conservation(-1, 2, 1)

    def test_shot_conversion_shrinkage_and_rolling_guard(self):
        empty = tf.shot_conversion_feature([], "2026-01-10", prior_rate=0.4, prior_strength=5)
        self.assertAlmostEqual(empty["conversion_rate"], 0.4)
        history = [
            {"game_date": "2026-01-01", "sog": 4, "blocked": 1, "missed": 1, "attempts": 6},
            {"game_date": "2026-01-02", "sog": 4, "blocked": 1, "missed": 1, "attempts": 6},
        ]
        out = tf.shot_conversion_feature(history, "2026-01-10", prior_rate=0.4, prior_strength=5)
        expected = (8 + 5 * 0.4) / (12 + 5)
        self.assertAlmostEqual(out["conversion_rate"], expected)
        self.assertLess(out["conversion_rate"], 8 / 12)
        self.assertGreater(out["conversion_rate"], 0.4)
        future = history + [
            {"game_date": "2026-01-11", "sog": 4, "blocked": 1, "missed": 1, "attempts": 6}
        ]
        with self.assertRaises(tf.FutureLeakageError):
            tf.shot_conversion_feature(future, "2026-01-10")

    def test_opponent_block_rate_shrinkage_and_leakage_rejection(self):
        base = tf.opponent_block_rate_shrunk(0, 0, prior_rate=0.3, prior_strength=20)
        self.assertAlmostEqual(base["shrunk_rate"], 0.3)
        out = tf.opponent_block_rate_shrunk(8, 20, prior_rate=0.3, prior_strength=20)
        self.assertAlmostEqual(out["shrunk_rate"], (8 + 6) / 40)
        self.assertAlmostEqual(out["raw_rate"], 0.4)
        with self.assertRaises(tf.ConservationError):
            tf.opponent_block_rate_shrunk(21, 20)
        history = [{"game_date": "2026-01-01", "blocked": 8, "attempts": 20}]
        roll = tf.opponent_block_rate_rolling(history, "2026-01-10", prior_strength=20)
        self.assertAlmostEqual(roll["shrunk_rate"], (8 + 6) / 40)
        same_day = history + [{"game_date": "2026-01-10", "blocked": 20, "attempts": 20}]
        self.assertAlmostEqual(
            tf.opponent_block_rate_rolling(same_day, "2026-01-10", prior_strength=20)["shrunk_rate"],
            roll["shrunk_rate"],
        )
        future = history + [{"game_date": "2026-01-11", "blocked": 20, "attempts": 20}]
        with self.assertRaises(tf.FutureLeakageError):
            tf.opponent_block_rate_rolling(future, "2026-01-10")


class TestArenaPP1PenaltyReferee(unittest.TestCase):
    def test_arena_paired_residual_shrinkage_and_leakage(self):
        self.assertEqual(tf.paired_arena_residual(2.0, -1.0), 3.0)
        rows = [
            {"game_date": "2026-01-01", "arena_id": "A1", "home_residual": 2.0, "away_residual": -1.0},
            {"game_date": "2026-01-02", "arena_id": "A1", "home_residual": 1.0, "away_residual": -1.0},
            {"game_date": "2026-01-03", "arena_id": "A2", "home_residual": 9.0, "away_residual": 0.0},
        ]
        out = tf.arena_scorer_bias(rows, "A1", "2026-01-10", prior_strength=10)
        self.assertEqual(out["n_games"], 2)
        self.assertAlmostEqual(out["bias"], 5.0 / 12.0)
        self.assertAlmostEqual(out["raw_mean"], 2.5)
        future = rows + [
            {"game_date": "2026-01-11", "arena_id": "A1", "home_residual": 50.0, "away_residual": 0.0}
        ]
        with self.assertRaises(tf.FutureLeakageError):
            tf.arena_scorer_bias(future, "A1", "2026-01-10")
        adj = tf.apply_scorer_bias_adjustment(10.0, 0.5)
        self.assertAlmostEqual(adj["adjusted_sog"], 9.5)

    def test_pp1_share_bounds_conservation(self):
        out = tf.pp1_toi_share(3.5, 5.0)
        self.assertAlmostEqual(out["share"], 0.7)
        self.assertAlmostEqual(tf.pp1_toi_share(0.0, 0.0)["share"], 0.0)
        with self.assertRaises(tf.ConservationError):
            tf.pp1_toi_share(6.0, 5.0)
        with self.assertRaises(tf.ConservationError):
            tf.pp1_toi_share(-1.0, 5.0)

    def test_pp1_rolling_injury_shock_guard(self):
        history = [
            {
                "game_date": f"2026-01-0{i}",
                "pp1_toi": 4.0,
                "total_pp_toi": 5.0,
                "total_toi": 18.0,
                "injured": False,
            }
            for i in range(1, 5)
        ]
        normal = tf.pp1_toi_share_rolling(history, "2026-01-10", prior_share=0.55, shock_drop=0.5)
        self.assertAlmostEqual(normal["share"], 0.8)
        self.assertFalse(normal["shock_guard_triggered"])
        shock_history = history + [
            {
                "game_date": "2026-01-05",
                "pp1_toi": 1.0,
                "total_pp_toi": 5.0,
                "total_toi": 4.0,
                "injured": True,
            }
        ]
        shocked = tf.pp1_toi_share_rolling(shock_history, "2026-01-10", prior_share=0.55, shock_drop=0.5)
        self.assertTrue(shocked["shock_guard_triggered"])
        self.assertAlmostEqual(shocked["share"], 0.55)
        self.assertEqual(shocked["n_games"], 0)
        recovery = shock_history + [
            {
                "game_date": "2026-01-07",
                "pp1_toi": 2.0,
                "total_pp_toi": 5.0,
                "total_toi": 17.0,
                "injured": False,
            }
        ]
        rec = tf.pp1_toi_share_rolling(recovery, "2026-01-10", prior_share=0.55, shock_drop=0.5)
        self.assertAlmostEqual(rec["share"], 0.4)
        self.assertEqual(rec["n_games"], 1)
        future = history + [
            {
                "game_date": "2026-01-11",
                "pp1_toi": 4.0,
                "total_pp_toi": 5.0,
                "total_toi": 18.0,
                "injured": False,
            }
        ]
        with self.assertRaises(tf.FutureLeakageError):
            tf.pp1_toi_share_rolling(future, "2026-01-10")

    def test_pp1_change_confirmed_gate(self):
        unconfirmed = tf.pp1_change_delta(0.25, False, gate="confirmed")
        self.assertEqual(unconfirmed["delta"], 0.0)
        self.assertFalse(unconfirmed["applied"])
        confirmed = tf.pp1_change_delta(0.25, True, gate="confirmed")
        self.assertEqual(confirmed["delta"], 0.25)
        self.assertTrue(confirmed["applied"])
        projected = tf.pp1_change_delta(0.25, False, gate="projected")
        self.assertEqual(projected["delta"], 0.25)
        self.assertFalse(projected["confirmed"])
        with self.assertRaises(tf.LaneError):
            tf.pp1_change_delta(0.1, True, gate="bad")

    def test_penalty_drawing_rate_shrinkage_rolling(self):
        out = tf.penalty_drawing_rate(3, 2.0, prior_rate=1.5, prior_strength=2.0)
        self.assertAlmostEqual(out["rate"], (3 + 3.0) / 4.0)
        self.assertAlmostEqual(out["raw_rate"], 1.5)
        history = [
            {"game_date": "2026-01-01", "penalties_drawn": 2, "toi_minutes": 30.0},
            {"game_date": "2026-01-02", "penalties_drawn": 1, "toi_minutes": 30.0},
        ]
        roll = tf.penalty_draw_rate_rolling(
            history, "2026-01-10", prior_rate=1.5, prior_strength=2.0, exposure_divisor=60.0
        )
        self.assertAlmostEqual(roll["exposure"], 1.0)
        self.assertAlmostEqual(roll["rate"], (3 + 3.0) / 3.0)
        future = history + [
            {"game_date": "2026-01-11", "penalties_drawn": 9, "toi_minutes": 60.0}
        ]
        with self.assertRaises(tf.FutureLeakageError):
            tf.penalty_draw_rate_rolling(future, "2026-01-10")

    def test_pp_value_adjustment_zero_at_reference_and_monotonic(self):
        ref = tf.pp_value_adjustment(0.15, 1.8, 0.55, 1.5)
        self.assertAlmostEqual(ref["uplift_units"], 0.0)
        self.assertAlmostEqual(ref["goal_multiplier"], 1.0)
        self.assertAlmostEqual(ref["sog_multiplier"], 1.0)
        high_share = tf.pp_value_adjustment(0.15, 1.8, 0.80, 1.5)
        high_both = tf.pp_value_adjustment(0.15, 1.8, 0.80, 2.5)
        low_share = tf.pp_value_adjustment(0.15, 1.8, 0.45, 1.5)
        self.assertGreater(high_share["goal_uplift"], 0.0)
        self.assertGreater(high_both["goal_uplift"], high_share["goal_uplift"])
        self.assertEqual(low_share["goal_uplift"], 0.0)
        capped = tf.pp_value_adjustment(1.0, 10.0, 1.0, 99.0, max_multiplier=1.2)
        self.assertLessEqual(capped["goal_multiplier"], 1.2)
        self.assertLessEqual(capped["sog_multiplier"], 1.2)

    def test_referee_whistle_shrinkage_and_pregame_assignment_only(self):
        history = [
            {"game_date": "2026-01-01", "ref_crew": "C1", "penalties_called": 6},
            {"game_date": "2026-01-02", "ref_crew": "C1", "penalties_called": 4},
            {"game_date": "2026-01-03", "ref_crew": "C2", "penalties_called": 9},
        ]
        out = tf.referee_whistle_rate(
            history,
            "C1",
            "2026-01-10",
            assignment_time="2026-01-09T12:00:00",
            game_time="2026-01-10T19:00:00",
            prior_rate=5.0,
            prior_strength=2.0,
        )
        self.assertAlmostEqual(out["whistle_rate"], (10 + 10.0) / 4.0)
        self.assertEqual(out["n_games"], 2)
        with self.assertRaises(tf.RefereeAssignmentError):
            tf.referee_whistle_rate(
                history,
                "C1",
                "2026-01-10",
                assignment_time="2026-01-10T19:00:00",
                game_time="2026-01-10T19:00:00",
            )
        future = history + [
            {"game_date": "2026-01-11", "ref_crew": "C1", "penalties_called": 20}
        ]
        with self.assertRaises(tf.FutureLeakageError):
            tf.referee_whistle_rate(
                future,
                "C1",
                "2026-01-10",
                assignment_time="2026-01-09T12:00:00",
                game_time="2026-01-10T19:00:00",
            )


class TestZoneEmptyNet(unittest.TestCase):
    def test_zone_start_conservation_law(self):
        shares = tf.zone_start_shares(0.3, 0.4, 0.3)
        self.assertAlmostEqual(shares["sum"], 1.0)
        self.assertAlmostEqual(shares["oz_share"], 0.3)
        with self.assertRaises(tf.ConservationError):
            tf.zone_start_shares(0.3, 0.3, 0.3)
        with self.assertRaises(tf.ConservationError):
            tf.zone_start_shares(-0.1, 0.7, 0.4)
        counts = tf.zone_start_shares_from_counts(10, 20, 10)
        self.assertAlmostEqual(counts["oz_share"], 0.25)
        self.assertAlmostEqual(counts["nz_share"], 0.5)
        self.assertAlmostEqual(counts["dz_share"], 0.25)
        self.assertEqual(counts["total_starts"], 40.0)
        with self.assertRaises(tf.ConservationError):
            tf.zone_start_shares_from_counts(0, 0, 0)

    def test_empty_net_bounds_and_tail_effect(self):
        out = tf.empty_net_features(2.0, 10.0, 1.0, 4.0)
        self.assertAlmostEqual(out["en_share"], 0.2)
        self.assertAlmostEqual(out["late_en_share"], 0.25)
        self.assertAlmostEqual(out["pull_timing_tail"], 0.5)
        for args in ((11.0, 10.0, 1.0, 4.0), (2.0, 10.0, 3.0, 4.0), (2.0, 10.0, 1.0, 11.0)):
            with self.assertRaises(tf.ConservationError):
                tf.empty_net_features(*args)
        with self.assertRaises(tf.ConservationError):
            tf.empty_net_features(0.0, 0.0, 0.0, 1.0)


class TestNCAABTransfers(unittest.TestCase):
    def test_foul_bonus_ft_uplift_monotonic_and_bounded(self):
        self.assertAlmostEqual(tf.poisson_cdf(0, 0.0), 1.0)
        self.assertAlmostEqual(tf.poisson_cdf(2, 0.0), 1.0)
        self.assertAlmostEqual(tf.probability_reach_bonus(0.0, threshold=7), 0.0)
        low = tf.foul_bonus_ft_uplift(24.0, 16.0, 15.0)
        high_opp = tf.foul_bonus_ft_uplift(24.0, 16.0, 25.0)
        high_draw = tf.foul_bonus_ft_uplift(24.0, 25.0, 15.0)
        self.assertGreater(high_opp["bonus_probability"], low["bonus_probability"])
        self.assertGreater(high_draw["bonus_probability"], low["bonus_probability"])
        self.assertGreater(high_opp["ft_uplift"], low["ft_uplift"])
        self.assertGreaterEqual(low["bonus_probability"], 0.0)
        self.assertLessEqual(high_opp["bonus_probability"], 1.0)
        self.assertAlmostEqual(high_opp["adjusted_fta_rate"], 24.0 + high_opp["ft_uplift"])

    def test_bench_depth_and_rotation_continuity_index(self):
        minutes = {"p1": 30.0, "p2": 25.0, "p3": 20.0, "p4": 15.0, "p5": 10.0}
        same = tf.rotation_continuity(minutes, minutes)
        self.assertAlmostEqual(same["continuity"], 1.0)
        self.assertAlmostEqual(same["overlap"], 1.0)
        disjoint = tf.rotation_continuity({"a": 10.0}, {"b": 10.0})
        self.assertAlmostEqual(disjoint["continuity"], 0.0)
        depth = tf.bench_depth_index({"a": 10.0, "b": 10.0, "c": 10.0, "d": 10.0})
        self.assertAlmostEqual(depth["effective_depth"], 4.0)
        self.assertAlmostEqual(depth["bench_share"], 1.0)
        composite = tf.bench_depth_continuity_index(
            {"p1": 30.0, "p2": 20.0, "b1": 10.0},
            {"p1": 28.0, "p2": 22.0, "b1": 12.0},
            bench_players=["b1"],
            max_rotation_size=3,
        )
        self.assertGreaterEqual(composite["index"], 0.0)
        self.assertLessEqual(composite["index"], 1.0)
        self.assertGreater(composite["index"], 0.8)
        with self.assertRaises(tf.LaneError):
            tf.rotation_continuity({"a": -1.0}, {"a": 1.0})

    def test_bench_minutes_stability_variance_and_blowout_penalty(self):
        stable = [
            {"game_date": f"2026-01-0{i}", "team_id": "T1", "bench_minutes": 40.0 + (i % 2), "score_margin": 3.0}
            for i in range(1, 7)
        ]
        volatile = [
            {"game_date": f"2026-01-0{i}", "team_id": "T1", "bench_minutes": 25.0 + 6.0 * i, "score_margin": 20.0 if i % 2 else 2.0}
            for i in range(1, 7)
        ]
        s = tf.bench_minutes_stability_rolling(stable, "2026-01-10", team_id="T1", window=10)
        v = tf.bench_minutes_stability_rolling(volatile, "2026-01-10", team_id="T1", window=10)
        self.assertGreater(s["stability"], v["stability"])
        self.assertLess(s["blowout_risk_penalty"], v["blowout_risk_penalty"])
        self.assertGreater(v["blowout_rate"], 0.0)
        self.assertEqual(s["n_games"], 6)
        empty = tf.bench_minutes_stability_rolling([], "2026-01-10")
        self.assertEqual(empty["n_games"], 0)
        self.assertEqual(empty["blowout_risk_penalty"], 0.0)
        future = stable + [
            {"game_date": "2026-01-11", "team_id": "T1", "bench_minutes": 99.0, "score_margin": 30.0}
        ]
        with self.assertRaises(tf.FutureLeakageError):
            tf.bench_minutes_stability_rolling(future, "2026-01-10", team_id="T1")

    def test_tempo_suppression_interaction(self):
        a = tf.tempo_suppression_interaction(65.0, 67.0, 70.0, suppression_strength=0.15)
        b = tf.tempo_suppression_interaction(67.0, 65.0, 70.0, suppression_strength=0.15)
        self.assertAlmostEqual(a["expected_pace"], b["expected_pace"])
        self.assertGreater(a["suppression"], 0.0)
        self.assertLess(a["expected_pace"], a["geometric_pace"])
        fast = tf.tempo_suppression_interaction(75.0, 73.0, 70.0)
        self.assertEqual(fast["suppression"], 0.0)
        self.assertAlmostEqual(fast["expected_pace"], fast["geometric_pace"])
        strong = tf.tempo_suppression_interaction(65.0, 67.0, 70.0, suppression_strength=0.30)
        self.assertLess(strong["expected_pace"], a["expected_pace"])
        with self.assertRaises(tf.LaneError):
            tf.tempo_suppression_interaction(0.0, 70.0, 70.0)

    def test_possession_length_conservation_and_shift(self):
        counts = {"0_6": 20, "7_12": 30, "13_18": 30, "19_24": 20}
        base = (0.2, 0.3, 0.3, 0.2)
        out = tf.possession_length_features(counts, baseline_shares=base)
        self.assertAlmostEqual(out["total"], 100.0)
        self.assertAlmostEqual(sum(out["shares"].values()), 1.0)
        self.assertAlmostEqual(out["transition_frequency"], 0.2)
        self.assertAlmostEqual(out["tv_shift"], 0.0)
        self.assertAlmostEqual(out["kl_shift"], 0.0)
        self.assertAlmostEqual(
            out["mean_length"],
            0.2 * 3.0 + 0.3 * 9.5 + 0.3 * 15.5 + 0.2 * 21.5,
        )
        shifted = tf.possession_length_features([40, 30, 20, 10], baseline_shares=base)
        self.assertAlmostEqual(shifted["transition_frequency"], 0.4)
        self.assertGreater(shifted["tv_shift"], 0.0)
        self.assertLessEqual(shifted["tv_shift"], 1.0)
        with self.assertRaises(tf.ConservationError):
            tf.possession_length_features([0, 0, 0, 0])
        with self.assertRaises(tf.LaneError):
            tf.possession_length_features({"bad_bucket": 10})
        with self.assertRaises(tf.ConservationError):
            tf.possession_length_features(counts, baseline_shares=(0.5, 0.5, 0.5, 0.5))


class TestComboGuards(unittest.TestCase):
    def test_kalshi_protected_picks_and_star_prot_on_yes_player_props(self):
        legs = [
            {"market_type": "player_prop", "side": "YES", "ticker": "KX-NHL-SOG-1*PROT"},
            {"market_type": "team", "side": "YES", "ticker": "KX-NHL-TEAM-2"},
        ]
        out = tf.validate_kalshi_combo(legs, True, 10.0)
        self.assertTrue(out["valid"])
        self.assertTrue(out["legs"][0]["prot_required"])
        self.assertTrue(out["legs"][0]["prot_marked"])
        with self.assertRaises(tf.ComboRuleError):
            tf.validate_kalshi_combo(
                [{"market_type": "player_prop", "side": "YES", "ticker": "KX-NHL-SOG-1"}],
                True,
                10.0,
            )
        with self.assertRaises(tf.ComboRuleError):
            tf.validate_kalshi_combo(legs, False, 10.0)
        no_leg = [{"market_type": "player_prop", "side": "NO", "ticker": "KX-NHL-SOG-1"}]
        self.assertTrue(tf.validate_kalshi_combo(no_leg, True, 10.0)["valid"])
        prot_flag = [{"is_player_prop": True, "side": "YES", "ticker": "KX-X", "prot": True}]
        self.assertTrue(tf.validate_kalshi_combo(prot_flag, True, 10.0)["valid"])

    def test_kalshi_dollar_only_stakes(self):
        self.assertEqual(tf.validate_kalshi_stake(25.0)["currency"], "USD")
        self.assertEqual(tf.validate_kalshi_stake({"amount": 25, "currency": "USD"})["amount"], 25.0)
        self.assertEqual(tf.validate_kalshi_stake({"amount": 25, "unit": "dollars"})["currency"], "USD")
        bad_stakes = [
            {"amount": 25, "currency": "contracts"},
            {"amount": 25, "unit": "shares"},
            {"amount": 25, "unit": "percent"},
            {"amount": 25, "currency": "USD", "contracts": 25},
            {"amount": 0, "currency": "USD"},
            -5.0,
            True,
            "25 USD",
        ]
        for stake in bad_stakes:
            with self.assertRaises(tf.ComboRuleError):
                tf.validate_kalshi_stake(stake)

    def test_dabble_16_leg_independence_flags(self):
        legs16 = [{"event_id": f"E{i}", "independence_flag": True} for i in range(16)]
        out = tf.validate_dabble_16(legs16)
        self.assertTrue(out["valid"])
        self.assertTrue(out["at_max_legs"])
        self.assertTrue(out["all_independent"])
        self.assertEqual(len(out["flags"]), 16)
        missing_flag = [{"event_id": f"E{i}"} for i in range(16)]
        with self.assertRaises(tf.DabbleRuleError):
            tf.validate_dabble_16(missing_flag)
        duplicate = [{"event_id": f"E{i % 15}", "independence_flag": True} for i in range(16)]
        with self.assertRaises(tf.DabbleRuleError):
            tf.validate_dabble_16(duplicate)
        too_many = legs16 + [{"event_id": "E16", "independence_flag": True}]
        with self.assertRaises(tf.DabbleRuleError):
            tf.validate_dabble_16(too_many)
        small_dup = [
            {"event_id": "E1", "independence_flag": True},
            {"event_id": "E1", "independence_flag": True},
        ]
        small = tf.validate_dabble_16(small_dup)
        self.assertFalse(small["all_independent"])
        self.assertEqual(small["flags"][1]["correlated_with"], [0])
        self.assertFalse(small["flags"][1]["independent"])


class TestBootstrapBHFDRAndHarness(unittest.TestCase):
    def test_bh_fdr_adjusted_p_values_and_survivors(self):
        pvals = [0.01, 0.04, 0.03, 0.005]
        out = wh.benjamini_hochberg(pvals, q=0.05)
        expected = [0.02, 0.04, 0.04, 0.02]
        for got, exp in zip(out["adjusted_p"], expected):
            self.assertAlmostEqual(got, exp, places=12)
        self.assertEqual(out["m"], 4)
        self.assertEqual(out["n_survivors"], 4)
        out2 = wh.benjamini_hochberg([0.001, 0.02, 0.03, 0.5, 0.9], q=0.05)
        self.assertEqual(out2["reject"], [True, True, True, False, False])
        with self.assertRaises(ValueError):
            wh.benjamini_hochberg([0.1, 1.2, 0.3])

    def test_paired_bootstrap_identical_variant_zero_delta_and_determinism(self):
        y = [0, 1, 1, 0, 1, 0, 1, 1]
        p = [0.2, 0.7, 0.6, 0.4, 0.8, 0.3, 0.9, 0.6]
        deltas = wh.paired_bootstrap(
            y, p, {"same": list(p)}, reps=25, seed=123
        )
        self.assertTrue(all(abs(v) < 1e-12 for v in deltas["same"]["brier_improvement"]))
        self.assertTrue(all(abs(v) < 1e-12 for v in deltas["same"]["logloss_improvement"]))
        summary = wh.bootstrap_summary(deltas)["same"]
        self.assertEqual(summary["brier_improvement"]["ci95"], [0.0, 0.0])
        self.assertEqual(summary["brier_improvement"]["p_one_sided"], 1.0)
        deltas2 = wh.paired_bootstrap(y, p, {"same": list(p)}, reps=25, seed=123)
        self.assertEqual(deltas, deltas2)
        better = [0.1, 0.9, 0.8, 0.2, 0.9, 0.1, 0.95, 0.85]
        deltas3 = wh.paired_bootstrap(y, p, {"better": better}, reps=40, seed=123)
        self.assertGreater(sum(deltas3["better"]["brier_improvement"]), 0.0)
        self.assertLess(
            wh.bootstrap_summary(deltas3)["better"]["brier_improvement"]["p_one_sided"], 1.0
        )

    def test_predeclared_variant_grid_and_feature_keys(self):
        variants = wh.build_variants()
        self.assertEqual(len(variants), 30)
        self.assertEqual(variants[0]["variant_id"], "baseline_no_transfer")
        non_baseline = [v for v in variants if v["family"] != "baseline"]
        self.assertEqual(len(non_baseline), 29)
        self.assertGreaterEqual(len(non_baseline), 20)
        ids = [v["variant_id"] for v in variants]
        self.assertEqual(len(ids), len(set(ids)))
        for v in non_baseline:
            self.assertTrue(v["features"])
            for key in v["features"]:
                self.assertIn(key, tf.FEATURE_KEYS)
        self.assertEqual(len(tf.FEATURE_KEYS), 15)

    def test_synthetic_dataset_size_date_range_holdout_free_and_deterministic(self):
        rows, meta = wh.generate_synthetic_dataset(seed=wh.SEED, n_per_sport=480)
        rows2, meta2 = wh.generate_synthetic_dataset(seed=wh.SEED, n_per_sport=480)
        self.assertEqual(rows, rows2)
        self.assertEqual(meta, meta2)
        for row in rows:
            self.assertIn(row["sport"], tf.CORE_SPORTS)
            d = tf.validate_synthetic_range(row["game_date"])
            self.assertLess(d, tf.HOLDOUT_START)
            if row["sport"] == "NHL":
                self.assertEqual(
                    row["sog"] + row["blocked"] + row["missed"], row["attempts"]
                )
                zone = tf.zone_start_shares_from_counts(
                    row["oz_starts"], row["nz_starts"], row["dz_starts"]
                )
                self.assertAlmostEqual(zone["sum"], 1.0)
                self.assertEqual(len(row["features"]), 10)
            else:
                self.assertEqual(sum(row["pregame_bucket_counts"].values()), 100)
                self.assertEqual(len(row["features"]), 5)
        full_rows, full_meta = wh.generate_synthetic_dataset()
        self.assertGreaterEqual(len(full_rows), 6000)
        self.assertEqual(full_meta["n_rows"], 7200)
        self.assertEqual(full_meta["n_by_sport"]["NHL"], 3600)
        self.assertEqual(full_meta["n_by_sport"]["NCAAB"], 3600)
        self.assertEqual(full_meta["min_date"], "2025-11-01")
        self.assertEqual(full_meta["max_date"], "2026-12-26")
        self.assertEqual(full_meta["holdout_rows"], 0)
        self.assertTrue(set(full_meta["sports"]).issubset(set(tf.CORE_SPORTS)))

    def test_logistic_fit_positive_signal_and_temperature_calibration(self):
        rng_small = wh.random.Random(7)
        X = [[rng_small.gauss(0.0, 1.0)] for _ in range(400)]
        y = [1 if wh.sigmoid(1.5 * x[0]) > rng_small.random() else 0 for x in X]
        theta = wh.fit_logistic_newton(X, y, [0.0] * len(y), lam=0.01)
        self.assertGreater(theta[1], 0.0)
        grid = wh.TEMPERATURE_GRID
        alpha = wh.choose_temperature([x[0] for x in X], y)
        self.assertIn(alpha, grid)
        metrics = wh.compute_metrics([0, 1, 1, 0], [0.1, 0.9, 0.8, 0.2])
        for key in ("brier", "logloss", "ece", "tail90_error", "tail95_error"):
            self.assertIn(key, metrics)
        self.assertGreaterEqual(metrics["tail90_hit_rate"], 0.0)
        self.assertLessEqual(metrics["tail90_hit_rate"], 1.0)

    def test_small_end_to_end_benchmark_strict_ordering(self):
        summary = wh.run_benchmark(
            seed=123, n_per_sport=480, n_blocks=4, bootstrap_reps=8
        )
        self.assertTrue(summary["walkforward"]["strict_order_checks_passed"])
        self.assertEqual(summary["walkforward"]["holdout_rows_used"], 0)
        self.assertEqual(summary["dataset"]["holdout_rows"], 0)
        self.assertGreaterEqual(summary["walkforward"]["n_folds"], 2)
        self.assertEqual(summary["n_bh_tests"], 29)
        self.assertTrue(summary["combo_guards"]["kalshi_protected_picks_required"])
        self.assertTrue(summary["combo_guards"]["dabble_16_leg_independence_flags_required"])
        self.assertIn("brier", summary["baseline_metrics"])


if __name__ == "__main__":
    unittest.main()
