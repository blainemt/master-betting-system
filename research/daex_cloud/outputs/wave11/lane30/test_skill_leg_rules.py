#!/usr/bin/env python3
"""Deterministic unit tests for the Lane 30 NFL skill-usage rules engine (CLA-318..320)."""

from __future__ import annotations

import copy
import json
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import skill_leg_rules as engine  # noqa: E402


def kalshi_leg(
    leg_id: str = "T-LEG",
    player_id: str = "WR_TEST",
    position: str = "WR",
    market: str = "receiving_yards",
    tier: str = "100x",
    model_prob: float = 0.70,
    usage=None,
    **overrides,
):
    if usage is None:
        usage = engine._wr_usage()
    return engine._kalshi_leg(
        leg_id,
        player_id,
        position,
        market,
        tier,
        model_prob,
        usage,
        team=overrides.pop("team", "DET"),
        opponent=overrides.pop("opponent", "GB"),
        game_id=overrides.pop("game_id", "T-G01"),
        game_date=overrides.pop("game_date", engine.EXAMPLE_DATE),
        stake_usd=overrides.pop("stake_usd", 28.0),
        product_code=overrides.pop("product_code", None),
        protected_picks_enabled=overrides.pop("protected_picks_enabled", True),
        sport=overrides.pop("sport", "NFL"),
        side=overrides.pop("side", "YES"),
        stake_currency=overrides.pop("stake_currency", "USD"),
    )


def dabble_leg(
    leg_id: str = "TDAB-LEG",
    player_id: str = "WR_DAB",
    position: str = "WR",
    market: str = "receiving_yards",
    model_prob: float = 0.70,
    usage=None,
    **overrides,
):
    if usage is None:
        usage = engine._wr_usage()
    return engine._dabble_leg(
        leg_id,
        player_id,
        position,
        market,
        model_prob,
        usage,
        team=overrides.pop("team", "DET"),
        opponent=overrides.pop("opponent", "GB"),
        game_id=overrides.pop("game_id", "T-D01"),
        game_date=overrides.pop("game_date", engine.EXAMPLE_DATE),
        stake_usd=overrides.pop("stake_usd", 10.0),
    )


class TestGlobalRules(unittest.TestCase):
    def test_shrink_rate_beta_binomial_mean(self):
        self.assertAlmostEqual(engine.shrink_rate(12, 50, 0.16, 25), 16 / 75, places=12)
        self.assertAlmostEqual(engine.shrink_rate(0, 0, 0.20, 10), 0.20, places=12)
        self.assertAlmostEqual(
            engine.shrink_rate(7800, 30000, 0.16, 25), 7804 / 30025, places=12
        )
        with self.assertRaises(ValueError):
            engine.shrink_rate(11, 10, 0.2, 25)
        with self.assertRaises(ValueError):
            engine.shrink_rate(5, 10, 0.2, 0)
        with self.assertRaises(ValueError):
            engine.shrink_rate(5, 10, -0.1, 25)

    def test_holdout_date_rejection_boundaries(self):
        ok = kalshi_leg(game_date="2026-12-27", game_id="D-OK")
        res_ok = engine.evaluate_leg(ok)
        self.assertEqual(res_ok["decision"], engine.DECISION_ACCEPT)
        self.assertNotIn(engine.VETO_HOLDOUT_WINDOW, res_ok["reason_codes"])

        for bad_date in ("2026-12-28", "2027-01-15", "2027-02-25"):
            res = engine.evaluate_leg(kalshi_leg(game_date=bad_date, game_id="D-BAD"))
            self.assertEqual(res["decision"], engine.DECISION_VETO)
            self.assertEqual(res["reason_codes"], [engine.VETO_HOLDOUT_WINDOW])

        res_after = engine.evaluate_leg(
            kalshi_leg(game_date="2027-02-26", game_id="D-AFTER")
        )
        self.assertEqual(res_after["reason_codes"], [engine.VETO_AFTER_HOLDOUT])

        res_invalid = engine.evaluate_leg(
            kalshi_leg(game_date="2026-13-40", game_id="D-INVALID")
        )
        self.assertEqual(res_invalid["reason_codes"], [engine.VETO_INVALID_DATE])

    def test_non_core_six_and_non_nfl_rejection(self):
        for sport in ("Soccer", "Tennis", "UFC"):
            res = engine.evaluate_leg(kalshi_leg(sport=sport))
            self.assertEqual(res["decision"], engine.DECISION_VETO)
            self.assertEqual(res["reason_codes"], [engine.VETO_NON_CORE_SPORT])

        for sport in ("NBA", "NHL", "NCAAB", "NCAAF", "MLB"):
            res = engine.evaluate_leg(kalshi_leg(sport=sport))
            self.assertEqual(res["decision"], engine.DECISION_VETO)
            self.assertEqual(res["reason_codes"], [engine.VETO_NOT_NFL])

        res_nfl = engine.evaluate_leg(kalshi_leg(sport="NFL"))
        self.assertEqual(res_nfl["decision"], engine.DECISION_ACCEPT)

    def test_kalshi_prot_protected_picks_and_ladder_validation(self):
        missing = kalshi_leg(product_code="T-LEG-YES")
        res = engine.evaluate_leg(missing)
        self.assertEqual(res["reason_codes"], [engine.VETO_MISSING_PROT_SUFFIX])

        good = kalshi_leg(product_code="T-LEG-PLAYERPROP-YES*PROT")
        self.assertEqual(engine.evaluate_leg(good)["decision"], engine.DECISION_ACCEPT)

        disabled = kalshi_leg(protected_picks_enabled=False)
        self.assertEqual(
            engine.evaluate_leg(disabled)["reason_codes"],
            [engine.VETO_PROTECTED_PICKS_DISABLED],
        )

        bad_tier = kalshi_leg(tier="2000x")
        self.assertEqual(
            engine.evaluate_leg(bad_tier)["reason_codes"],
            [engine.VETO_INVALID_LADDER_TIER],
        )

        no_side = kalshi_leg(side="NO", product_code="T-LEG-NO")
        self.assertEqual(
            engine.evaluate_leg(no_side)["reason_codes"],
            [engine.VETO_SIDE_NOT_SUPPORTED],
        )

        # Ladder rungs are strictly monotonic in probability floor / usage bump.
        tiers = ["100x", "250x", "500x", "1000x"]
        probs = [engine.KALSHI_TIERS[t]["min_prob"] for t in tiers]
        bumps = [engine.KALSHI_TIERS[t]["share_bump"] for t in tiers]
        cvs = [engine.KALSHI_TIERS[t]["max_target_cv"] for t in tiers]
        self.assertEqual(probs, sorted(probs))
        self.assertEqual(len(set(probs)), 4)
        self.assertEqual(bumps, sorted(bumps))
        self.assertEqual(cvs, sorted(cvs, reverse=True))
        self.assertEqual([engine.TIER_ORDER[t] for t in tiers], [1, 2, 3, 4])

    def test_dollar_only_stakes(self):
        for currency in ("units", "shares", "contracts"):
            res = engine.evaluate_leg(kalshi_leg(stake_currency=currency))
            self.assertEqual(res["decision"], engine.DECISION_VETO)
            self.assertEqual(res["reason_codes"], [engine.VETO_NOT_DOLLAR_STAKE])

        for amount in (0, -5.0, "25", float("nan")):
            leg = kalshi_leg()
            leg["stake"]["amount"] = amount
            res = engine.evaluate_leg(leg)
            self.assertEqual(res["decision"], engine.DECISION_VETO)
            self.assertEqual(res["reason_codes"], [engine.VETO_INVALID_STAKE_AMOUNT])

        dabble_units = dabble_leg()
        dabble_units["stake"]["currency"] = "units"
        res_dab = engine.evaluate_leg(dabble_units)
        self.assertEqual(res_dab["reason_codes"], [engine.VETO_NOT_DOLLAR_STAKE])

        valid_legs = engine.build_valid_dabble_slip_legs()
        slip_res = engine.evaluate_dabble_slip(
            valid_legs, stake={"amount": 10.0, "currency": "units"}
        )
        self.assertFalse(slip_res["valid"])
        self.assertEqual(slip_res["reason_codes"], [engine.VETO_NOT_DOLLAR_STAKE])

    def test_qb_passthrough_and_unsupported_markets(self):
        qb = kalshi_leg(
            leg_id="QB-1", player_id="QB_TEST", position="QB", market="passing_yards",
            tier="100x", model_prob=0.68, usage={"qb_status": "starter"},
        )
        res_qb = engine.evaluate_leg(qb)
        self.assertEqual(res_qb["decision"], engine.DECISION_ACCEPT)
        self.assertEqual(res_qb["primary_module"], "QB-PASSTHROUGH")

        qb_low = copy.deepcopy(qb)
        qb_low["model_prob"] = 0.40
        self.assertIn(
            engine.VETO_BELOW_PROB_FLOOR,
            engine.evaluate_leg(qb_low)["reason_codes"],
        )

        qb_backup = copy.deepcopy(qb)
        qb_backup["usage"] = {"qb_status": "backup"}
        self.assertEqual(
            engine.evaluate_leg(qb_backup)["reason_codes"],
            [engine.VETO_QB_NOT_STARTER],
        )

        rb_rec = kalshi_leg(
            leg_id="RB-REC", player_id="RB_TEST", position="RB", market="receptions"
        )
        self.assertEqual(
            engine.evaluate_leg(rb_rec)["reason_codes"],
            [engine.VETO_UNSUPPORTED_MARKET],
        )
        kicker = kalshi_leg(
            leg_id="K-1", player_id="K_TEST", position="K", market="receiving_yards"
        )
        self.assertEqual(
            engine.evaluate_leg(kicker)["reason_codes"],
            [engine.VETO_UNSUPPORTED_POSITION],
        )
        bad_prob = kalshi_leg(model_prob=1.2)
        self.assertEqual(
            engine.evaluate_leg(bad_prob)["reason_codes"],
            [engine.VETO_INVALID_MODEL_PROB],
        )

    def test_invalid_usage_data_handling(self):
        bad_sum = kalshi_leg(usage=engine._wr_usage(targets_by_game=[17, 20, 19, 21]))
        self.assertEqual(
            engine.evaluate_leg(bad_sum)["reason_codes"],
            [engine.VETO_INVALID_USAGE_DATA],
        )
        bad_ratio = kalshi_leg(
            usage=engine._wr_usage(targets=400, team_dropbacks=300)
        )
        self.assertEqual(
            engine.evaluate_leg(bad_ratio)["reason_codes"],
            [engine.VETO_INVALID_USAGE_DATA],
        )
        missing_rb_gl = kalshi_leg(
            leg_id="RB-MISS", player_id="RB_TEST", position="RB", market="anytime_td",
            usage={
                "red_zone_snaps": 20, "team_red_zone_snaps": 40,
                "opp_red_zone_td_rate": 0.55,
            },
        )
        self.assertEqual(
            engine.evaluate_leg(missing_rb_gl)["reason_codes"],
            [engine.VETO_INVALID_USAGE_DATA],
        )

    def test_calibration_scoring_helpers(self):
        probs = [0.8, 0.2]
        outcomes = [1, 0]
        self.assertAlmostEqual(engine.brier_score(probs, outcomes), 0.04, places=12)
        self.assertAlmostEqual(
            engine.expected_calibration_error(probs, outcomes, n_bins=10), 0.2, places=12
        )
        with self.assertRaises(ValueError):
            engine.brier_score([0.5], [0, 1])
        with self.assertRaises(ValueError):
            engine.expected_calibration_error([1.2], [1])


class TestCLA318FirstReadTargetShare(unittest.TestCase):
    def test_ladder_tier_boundaries_and_alpha_pass(self):
        boundary_usage = engine._wr_usage(
            routes_run=160, team_dropbacks=180, targets=45,
            first_read_targets=28, targets_by_game=[11, 12, 10, 12],
        )
        # 100x and 250x pass; 500x and 1000x fail on shrunk floors.
        for tier in ("100x", "250x"):
            res = engine.evaluate_leg(
                kalshi_leg(leg_id=f"B-{tier}", tier=tier, model_prob=0.64, usage=boundary_usage)
            )
            self.assertEqual(res["decision"], engine.DECISION_ACCEPT, tier)
            self.assertAlmostEqual(
                res["raw_features"]["shrunk_target_share"], 0.239024, places=6
            )
            self.assertAlmostEqual(
                res["raw_features"]["shrunk_first_read_share"], 0.147561, places=6
            )

        res_500 = engine.evaluate_leg(
            kalshi_leg(leg_id="B-500", tier="500x", model_prob=0.64, usage=boundary_usage)
        )
        self.assertEqual(res_500["decision"], engine.DECISION_VETO)
        self.assertEqual(res_500["reason_codes"], [engine.VETO_BELOW_TARGET_SHARE_FLOOR])
        self.assertEqual(res_500["raw_features"]["target_share_floor"], 0.24)

        res_1000 = engine.evaluate_leg(
            kalshi_leg(leg_id="B-1000", tier="1000x", model_prob=0.64, usage=boundary_usage)
        )
        self.assertEqual(res_1000["decision"], engine.DECISION_VETO)
        self.assertEqual(
            res_1000["reason_codes"],
            [engine.VETO_BELOW_TARGET_SHARE_FLOOR, engine.VETO_BELOW_FIRST_READ_FLOOR],
        )
        self.assertEqual(res_1000["raw_features"]["first_read_floor"], 0.15)

        # Strong alpha WR clears even the 1000x rung.
        alpha = engine.evaluate_leg(
            kalshi_leg(leg_id="A-1000", tier="1000x", model_prob=0.70)
        )
        self.assertEqual(alpha["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(alpha["raw_features"]["shrunk_target_share"], 0.252308, places=6)
        self.assertAlmostEqual(alpha["raw_features"]["shrunk_first_read_share"], 0.154615, places=6)
        self.assertAlmostEqual(alpha["raw_features"]["target_cv"], 0.09245, places=5)

    def test_bayesian_shrinkage_trap_small_sample(self):
        trap_usage = engine._wr_usage(
            routes_run=45, team_dropbacks=50, targets=12,
            first_read_targets=7, targets_by_game=[3, 3, 3, 3],
        )
        res = engine.evaluate_leg(
            kalshi_leg(leg_id="TRAP", tier="100x", model_prob=0.62, usage=trap_usage)
        )
        self.assertEqual(res["decision"], engine.DECISION_VETO)
        self.assertEqual(res["reason_codes"], [engine.VETO_SHRINKAGE_TRAP])
        self.assertAlmostEqual(res["raw_features"]["raw_target_share"], 0.24, places=6)
        self.assertAlmostEqual(res["raw_features"]["shrunk_target_share"], 0.213333, places=6)
        self.assertLess(
            res["raw_features"]["shrunk_target_share"],
            res["raw_features"]["target_share_floor"],
        )

        # Adequate sample with raw 0.25 above 500x floor 0.24 but shrunk 0.239
        # below floor is a plain floor fail, not a small-sample trap.
        adequate_usage = engine._wr_usage(
            routes_run=160, team_dropbacks=180, targets=45,
            first_read_targets=28, targets_by_game=[11, 12, 10, 12],
        )
        res_ok = engine.evaluate_leg(
            kalshi_leg(leg_id="ADEQ", tier="500x", model_prob=0.64, usage=adequate_usage)
        )
        self.assertEqual(res_ok["reason_codes"], [engine.VETO_BELOW_TARGET_SHARE_FLOOR])
        self.assertNotIn(engine.VETO_SHRINKAGE_TRAP, res_ok["reason_codes"])

    def test_decoy_route_only_and_volatility_vetoes(self):
        res_flag = engine.evaluate_leg(
            kalshi_leg(leg_id="DECOY-F", model_prob=0.70, usage=engine._wr_usage(decoy_flag=True))
        )
        self.assertEqual(res_flag["reason_codes"], [engine.VETO_DECOY_ROUTE_ONLY])

        route_only_usage = engine._wr_usage(
            routes_run=30, team_dropbacks=30, targets=2,
            first_read_targets=1, targets_by_game=[0, 1, 0, 1],
        )
        res_route = engine.evaluate_leg(
            kalshi_leg(leg_id="DECOY-R", model_prob=0.70, usage=route_only_usage)
        )
        self.assertEqual(res_route["decision"], engine.DECISION_VETO)
        self.assertIn(engine.VETO_DECOY_ROUTE_ONLY, res_route["reason_codes"])

        volatile_usage = engine._wr_usage(
            targets=105, first_read_targets=70, routes_run=260,
            targets_by_game=[10, 45, 8, 42],
        )
        res_vol = engine.evaluate_leg(
            kalshi_leg(leg_id="VOL", model_prob=0.70, usage=volatile_usage)
        )
        self.assertEqual(res_vol["decision"], engine.DECISION_VETO)
        self.assertEqual(res_vol["reason_codes"], [engine.VETO_TARGET_VOLATILITY])
        self.assertGreater(res_vol["raw_features"]["target_cv"], 0.45)

    def test_te_role_floors_and_sample_minimum(self):
        res_te = engine.evaluate_leg(
            kalshi_leg(
                leg_id="TE-OK", player_id="TE_A", position="TE", tier="250x",
                model_prob=0.68, usage=engine._te_usage(),
            )
        )
        self.assertEqual(res_te["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(res_te["raw_features"]["shrunk_target_share"], 0.228182, places=6)
        self.assertAlmostEqual(
            res_te["raw_features"]["shrunk_first_read_share"], 0.133636, places=6
        )

        weak_te_usage = engine._te_usage(
            targets=40, first_read_targets=20, targets_by_game=[10, 10, 10, 10]
        )
        res_weak = engine.evaluate_leg(
            kalshi_leg(
                leg_id="TE-LOW", player_id="TE_B", position="TE", tier="100x",
                model_prob=0.68, usage=weak_te_usage,
            )
        )
        self.assertEqual(res_weak["decision"], engine.DECISION_VETO)
        self.assertIn(engine.VETO_BELOW_TARGET_SHARE_FLOOR, res_weak["reason_codes"])
        self.assertIn(engine.VETO_BELOW_FIRST_READ_FLOOR, res_weak["reason_codes"])

        short_usage = engine._wr_usage(
            targets=30, first_read_targets=15, targets_by_game=[10, 10, 10]
        )
        res_short = engine.evaluate_leg(
            kalshi_leg(leg_id="SHORT", model_prob=0.70, usage=short_usage)
        )
        self.assertIn(engine.VETO_INSUFFICIENT_SAMPLE, res_short["reason_codes"])

    def test_dabble_anchor_eligibility_vs_kalshi_tiering(self):
        alpha = dabble_leg(leg_id="DAB-A", player_id="WR_ANCHOR", model_prob=0.70)
        res_alpha = engine.evaluate_leg(alpha)
        self.assertEqual(res_alpha["decision"], engine.DECISION_ACCEPT)
        self.assertTrue(res_alpha["dabble_anchor_eligible"])

        boundary_usage = engine._wr_usage(
            routes_run=160, team_dropbacks=180, targets=45,
            first_read_targets=28, targets_by_game=[11, 12, 10, 12],
        )
        boundary = dabble_leg(
            leg_id="DAB-B", player_id="WR_BOUNDARY", model_prob=0.64, usage=boundary_usage
        )
        res_boundary = engine.evaluate_leg(boundary)
        self.assertEqual(res_boundary["decision"], engine.DECISION_ACCEPT)
        self.assertFalse(res_boundary["dabble_anchor_eligible"])
        self.assertLess(res_boundary["raw_features"]["shrunk_target_share"], 0.24)

        low_prob_alpha = dabble_leg(
            leg_id="DAB-P", player_id="WR_LOWP", model_prob=0.50
        )
        res_lowp = engine.evaluate_leg(low_prob_alpha)
        self.assertEqual(res_lowp["decision"], engine.DECISION_ACCEPT)
        self.assertFalse(res_lowp["dabble_anchor_eligible"])

        below = dabble_leg(
            leg_id="DAB-C", player_id="WR_BELOW", model_prob=0.66,
            usage=engine._wr_usage(
                targets=40, first_read_targets=22, team_dropbacks=300,
                routes_run=230, targets_by_game=[10, 10, 10, 10],
            ),
        )
        res_below = engine.evaluate_leg(below)
        self.assertEqual(res_below["decision"], engine.DECISION_VETO)
        self.assertFalse(res_below["dabble_anchor_eligible"])


class TestCLA319RedZone(unittest.TestCase):
    def test_rb_td_ladder_and_alt_scoring_boundaries(self):
        for tier, expected in (
            ("100x", engine.DECISION_ACCEPT),
            ("250x", engine.DECISION_ACCEPT),
            ("500x", engine.DECISION_VETO),
            ("1000x", engine.DECISION_VETO),
        ):
            market = "alt_anytime_td" if tier == "250x" else "anytime_td"
            res = engine.evaluate_leg(
                kalshi_leg(
                    leg_id=f"TD-{tier}", player_id="RB_TD_A", position="RB",
                    market=market, tier=tier, model_prob=0.58,
                    usage=engine._rb_td_usage(),
                )
            )
            self.assertEqual(res["decision"], expected, tier)
            self.assertAlmostEqual(res["adjusted_prob"], 0.5568, places=6)
            self.assertAlmostEqual(res["raw_features"]["shrunk_rz_snap_share"], 0.565385, places=6)
            if expected == engine.DECISION_VETO:
                self.assertEqual(res["reason_codes"], [engine.VETO_BELOW_PROB_FLOOR])

        # Opponent RZ defense boost: 0.55 * 1.12 = 0.616 -> pass 500x, fail 1000x.
        boost_usage = engine._rb_td_usage(
            goal_line_carries=14, teammate_max_goal_line_carries=6,
            qb_goal_line_carries=0, opp_red_zone_td_rate=0.70,
        )
        res_500 = engine.evaluate_leg(
            kalshi_leg(
                leg_id="TD-BOOST-500", player_id="RB_MATCH", position="RB",
                market="anytime_td", tier="500x", model_prob=0.55, usage=boost_usage,
            )
        )
        self.assertEqual(res_500["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(res_500["adjusted_prob"], 0.616, places=6)
        self.assertAlmostEqual(res_500["adjustments"]["opp_rz_td_multiplier"], 1.12, places=6)

        res_1000 = engine.evaluate_leg(
            kalshi_leg(
                leg_id="TD-BOOST-1000", player_id="RB_MATCH", position="RB",
                market="anytime_td", tier="1000x", model_prob=0.55, usage=boost_usage,
            )
        )
        self.assertEqual(res_1000["reason_codes"], [engine.VETO_BELOW_PROB_FLOOR])

        # WR TD below red-zone snap floor.
        wr_td = engine.evaluate_leg(
            kalshi_leg(
                leg_id="WR-TD-LOW", player_id="WR_TD", position="WR",
                market="anytime_td", tier="100x", model_prob=0.60,
                usage={"red_zone_snaps": 8, "team_red_zone_snaps": 30,
                       "opp_red_zone_td_rate": 0.55},
            )
        )
        self.assertEqual(wr_td["reason_codes"], [engine.VETO_BELOW_RZ_SNAP_FLOOR])
        self.assertAlmostEqual(wr_td["raw_features"]["shrunk_rz_snap_share"], 0.247619, places=6)

    def test_rb_td_rz_floor_tier_bump(self):
        # RZ raw 27/50=0.54; shrunk (27+5.4)/62=0.52258.
        usage = engine._rb_td_usage(
            red_zone_snaps=27, team_red_zone_snaps=50,
            goal_line_carries=14, teammate_max_goal_line_carries=4,
            qb_goal_line_carries=2, opp_red_zone_td_rate=0.55,
        )
        res_500 = engine.evaluate_leg(
            kalshi_leg(
                leg_id="RZ-500", player_id="RB_RZ", position="RB",
                market="anytime_td", tier="500x", model_prob=0.75, usage=usage,
            )
        )
        self.assertEqual(res_500["decision"], engine.DECISION_ACCEPT)
        self.assertEqual(res_500["raw_features"]["rz_snap_share_floor"], 0.52)
        res_1000 = engine.evaluate_leg(
            kalshi_leg(
                leg_id="RZ-1000", player_id="RB_RZ", position="RB",
                market="anytime_td", tier="1000x", model_prob=0.75, usage=usage,
            )
        )
        self.assertEqual(res_1000["reason_codes"], [engine.VETO_BELOW_RZ_SNAP_FLOOR])
        self.assertEqual(res_1000["raw_features"]["rz_snap_share_floor"], 0.53)

    def test_goal_line_vulture_and_split_vetoes(self):
        vulture_usage = engine._rb_td_usage(
            goal_line_carries=5, teammate_max_goal_line_carries=12,
            qb_goal_line_carries=3, opp_red_zone_td_rate=0.55,
        )
        res_v = engine.evaluate_leg(
            kalshi_leg(
                leg_id="VULT", player_id="RB_VULT", position="RB",
                market="anytime_td", tier="100x", model_prob=0.66, usage=vulture_usage,
            )
        )
        self.assertEqual(res_v["reason_codes"], [engine.VETO_GOAL_LINE_VULTURE])
        self.assertAlmostEqual(res_v["raw_features"]["goal_line_share"], 0.25, places=6)
        self.assertAlmostEqual(
            res_v["raw_features"]["teammate_max_goal_line_share"], 0.60, places=6
        )

        split_usage = engine._rb_td_usage(
            goal_line_carries=8, teammate_max_goal_line_carries=7,
            qb_goal_line_carries=2, opp_red_zone_td_rate=0.55,
        )
        res_s = engine.evaluate_leg(
            kalshi_leg(
                leg_id="SPLIT", player_id="RB_SPLIT", position="RB",
                market="anytime_td", tier="100x", model_prob=0.66, usage=split_usage,
            )
        )
        self.assertEqual(res_s["reason_codes"], [engine.VETO_GOAL_LINE_SPLIT])

        # Exactly 0.45 goal-line share passes the 0.45 minimum.
        edge_usage = engine._rb_td_usage(
            goal_line_carries=9, teammate_max_goal_line_carries=8,
            qb_goal_line_carries=3, opp_red_zone_td_rate=0.55,
        )
        res_edge = engine.evaluate_leg(
            kalshi_leg(
                leg_id="GL-EDGE", player_id="RB_EDGE", position="RB",
                market="anytime_td", tier="100x", model_prob=0.66, usage=edge_usage,
            )
        )
        self.assertEqual(res_edge["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(res_edge["raw_features"]["goal_line_share"], 0.45, places=6)

    def test_qb_rush_td_cannibalization_discount(self):
        cannibal_usage = engine._rb_td_usage(
            red_zone_snaps=26, goal_line_carries=10,
            teammate_max_goal_line_carries=3, qb_goal_line_carries=7,
            opp_red_zone_td_rate=0.55,
        )
        res = engine.evaluate_leg(
            kalshi_leg(
                leg_id="CANNIBAL", player_id="RB_CANN", position="RB",
                market="anytime_td", tier="100x", model_prob=0.70,
                usage=cannibal_usage,
            )
        )
        self.assertEqual(res["decision"], engine.DECISION_VETO)
        self.assertEqual(res["reason_codes"], [engine.VETO_BELOW_PROB_FLOOR])
        self.assertAlmostEqual(res["adjustments"]["qb_goal_line_share"], 0.35, places=6)
        self.assertAlmostEqual(res["adjustments"]["qb_cannibal_discount"], 0.40, places=6)
        self.assertAlmostEqual(res["adjusted_prob"], 0.42, places=6)

        # Below 0.20 QB goal-line share: no discount.
        qb_low_usage = engine._rb_td_usage(
            goal_line_carries=14, teammate_max_goal_line_carries=3,
            qb_goal_line_carries=3, opp_red_zone_td_rate=0.55,
        )
        res_low = engine.evaluate_leg(
            kalshi_leg(
                leg_id="QB-LOW", player_id="RB_QBLOW", position="RB",
                market="anytime_td", tier="100x", model_prob=0.70,
                usage=qb_low_usage,
            )
        )
        self.assertEqual(res_low["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(res_low["adjustments"]["qb_cannibal_discount"], 0.0, places=6)
        self.assertAlmostEqual(res_low["adjusted_prob"], 0.70, places=6)

        # Midpoint: QB share 0.25 -> discount 1.25*0.25 = 0.3125.
        mid_usage = engine._rb_td_usage(
            goal_line_carries=12, teammate_max_goal_line_carries=3,
            qb_goal_line_carries=5, opp_red_zone_td_rate=0.55,
        )
        res_mid = engine.evaluate_leg(
            kalshi_leg(
                leg_id="QB-MID", player_id="RB_QBMID", position="RB",
                market="anytime_td", tier="100x", model_prob=0.70,
                usage=mid_usage,
            )
        )
        self.assertEqual(res_mid["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(res_mid["adjustments"]["qb_cannibal_discount"], 0.3125, places=6)
        self.assertAlmostEqual(res_mid["adjusted_prob"], 0.48125, places=6)


class TestCLA320BoxRate(unittest.TestCase):
    def test_stacked_box_rb_veto_vs_play_action_wr_boost(self):
        rb_box = engine.evaluate_leg(
            kalshi_leg(
                leg_id="RB-BOX", player_id="RB_STACKED", position="RB",
                market="rushing_yards", tier="100x", model_prob=0.70,
                usage=engine._rb_rush_usage(opp_8plus_box_rate=0.36, team_spread=-1.0),
            )
        )
        self.assertEqual(rb_box["decision"], engine.DECISION_VETO)
        self.assertEqual(rb_box["reason_codes"], [engine.VETO_STACKED_BOX_RB])
        self.assertAlmostEqual(rb_box["raw_features"]["effective_box_rate"], 0.36, places=6)

        wr_boost = engine.evaluate_leg(
            kalshi_leg(
                leg_id="WR-BOOST", player_id="WR_PA", position="WR",
                market="receiving_yards", tier="1000x", model_prob=0.60,
                usage=engine._wr_usage(
                    opp_8plus_box_rate=0.36, team_play_action_rate=0.30,
                    team_spread=-1.0,
                ),
            )
        )
        self.assertEqual(wr_boost["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(wr_boost["adjusted_prob"], 0.63, places=6)
        self.assertTrue(wr_boost["adjustments"]["play_action_box_active"])
        self.assertAlmostEqual(wr_boost["adjustments"]["play_action_mult"], 1.05, places=6)

        wr_control = engine.evaluate_leg(
            kalshi_leg(
                leg_id="WR-CTRL", player_id="WR_NOPA", position="WR",
                market="receiving_yards", tier="1000x", model_prob=0.60,
                usage=engine._wr_usage(
                    opp_8plus_box_rate=0.22, team_play_action_rate=0.10,
                    team_spread=-1.0,
                ),
            )
        )
        self.assertEqual(wr_control["decision"], engine.DECISION_VETO)
        self.assertEqual(wr_control["reason_codes"], [engine.VETO_BELOW_PROB_FLOOR])
        self.assertAlmostEqual(wr_control["adjusted_prob"], 0.60, places=6)

    def test_game_script_sensitivity_flip(self):
        neutral = engine.evaluate_leg(
            kalshi_leg(
                leg_id="GS-0", player_id="RB_GS", position="RB",
                market="rushing_yards", tier="250x", model_prob=0.54,
                usage=engine._rb_rush_usage(opp_8plus_box_rate=0.34, team_spread=0.0),
            )
        )
        self.assertEqual(neutral["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(neutral["raw_features"]["effective_box_rate"], 0.34, places=6)

        dog = engine.evaluate_leg(
            kalshi_leg(
                leg_id="GS-DOG", player_id="RB_GS", position="RB",
                market="rushing_yards", tier="250x", model_prob=0.64,
                usage=engine._rb_rush_usage(opp_8plus_box_rate=0.34, team_spread=8.0),
            )
        )
        self.assertEqual(dog["decision"], engine.DECISION_VETO)
        self.assertEqual(dog["reason_codes"], [engine.VETO_STACKED_BOX_RB])
        self.assertAlmostEqual(dog["raw_features"]["effective_box_rate"], 0.374, places=6)

        fav = engine.evaluate_leg(
            kalshi_leg(
                leg_id="GS-FAV", player_id="RB_GS", position="RB",
                market="rushing_yards", tier="250x", model_prob=0.54,
                usage=engine._rb_rush_usage(opp_8plus_box_rate=0.34, team_spread=-7.0),
            )
        )
        self.assertEqual(fav["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(fav["raw_features"]["effective_box_rate"], 0.306, places=6)
        self.assertAlmostEqual(fav["adjusted_prob"], 0.5562, places=6)

        big_dog = engine.evaluate_leg(
            kalshi_leg(
                leg_id="GS-BIGDOG", player_id="RB_BIGDOG", position="RB",
                market="rushing_yards", tier="100x", model_prob=0.70,
                usage=engine._rb_rush_usage(opp_8plus_box_rate=0.22, team_spread=10.0),
            )
        )
        self.assertEqual(big_dog["decision"], engine.DECISION_VETO)
        self.assertEqual(big_dog["reason_codes"], [engine.VETO_NEGATIVE_GAME_SCRIPT_RB])
        self.assertAlmostEqual(big_dog["adjusted_prob"], 0.63, places=6)

    def test_ol_qb_availability_gates(self):
        cases = [
            ("RB", "rushing_yards", {"ol_status": "limited"}, engine.VETO_OL_LIMITED),
            ("RB", "rushing_yards", {"ol_status": "out"}, engine.VETO_OL_OUT),
            ("RB", "rushing_yards", {"qb_status": "backup"}, engine.VETO_QB_NOT_STARTER),
            ("WR", "receiving_yards", {"ol_status": "out"}, engine.VETO_OL_OUT),
            ("WR", "receiving_yards", {"qb_status": "backup"}, engine.VETO_QB_NOT_STARTER),
            ("WR", "receiving_yards", {"qb_status": "out"}, engine.VETO_QB_NOT_STARTER),
        ]
        for position, market, overrides, expected_reason in cases:
            if position == "RB":
                usage = engine._rb_rush_usage(**overrides)
            else:
                usage = engine._wr_usage(**overrides)
            res = engine.evaluate_leg(
                kalshi_leg(
                    leg_id=f"GATE-{position}-{list(overrides.items())[0][1]}",
                    player_id=f"{position}_GATE", position=position, market=market,
                    tier="100x", model_prob=0.70, usage=usage,
                )
            )
            self.assertEqual(res["decision"], engine.DECISION_VETO, (position, overrides))
            self.assertEqual(res["reason_codes"], [expected_reason], (position, overrides))

        # WR with limited OL is allowed with 0.97 multiplier: 0.64*0.97=0.6208 >= 0.62.
        res_limited = engine.evaluate_leg(
            kalshi_leg(
                leg_id="WR-OL-LIM", player_id="WR_OL_LIM", position="WR",
                market="receiving_yards", tier="1000x", model_prob=0.64,
                usage=engine._wr_usage(
                    ol_status="limited", opp_8plus_box_rate=0.22,
                    team_play_action_rate=0.10, team_spread=-1.0,
                ),
            )
        )
        self.assertEqual(res_limited["decision"], engine.DECISION_ACCEPT)
        self.assertAlmostEqual(res_limited["adjustments"]["ol_limited_mult"], 0.97, places=6)
        self.assertAlmostEqual(res_limited["adjusted_prob"], 0.6208, places=6)


class TestDabbleSlips(unittest.TestCase):
    def test_valid_16_leg_slip_and_quantitative_counts(self):
        legs = engine.build_valid_dabble_slip_legs()
        res = engine.evaluate_dabble_slip(legs, stake={"amount": 10.0, "currency": "USD"})
        self.assertTrue(res["valid"], res["reason_codes"])
        self.assertEqual(res["reason_codes"], [])
        self.assertEqual(res["leg_count"], 16)
        self.assertEqual(res["required_leg_count"], 16)
        self.assertEqual(res["stake_usd"], 10.0)
        self.assertTrue(all(r["decision"] == engine.DECISION_ACCEPT for r in res["leg_results"]))
        counts = res["counts"]
        self.assertEqual(counts["legs"], 16)
        self.assertEqual(counts["games"], 7)
        self.assertEqual(counts["max_per_game"], 3)
        self.assertEqual(counts["teams"], 14)
        self.assertEqual(counts["max_per_team"], 2)
        self.assertEqual(counts["qb_stacks"], 2)
        self.assertEqual(counts["position_counts"], {"QB": 2, "RB": 4, "TE": 2, "WR": 8})
        self.assertEqual(counts["anchor_eligible_count"], 10)

    def test_dabble_exact_16_enforcement(self):
        legs = engine.build_valid_dabble_slip_legs()
        res_15 = engine.evaluate_dabble_slip(
            legs[:-1], stake={"amount": 10.0, "currency": "USD"}
        )
        self.assertFalse(res_15["valid"])
        self.assertEqual(res_15["leg_count"], 15)
        self.assertEqual(res_15["reason_codes"], [engine.VETO_DABBLE_NOT_16])

        res_17 = engine.evaluate_dabble_slip(
            legs + [copy.deepcopy(legs[0])], stake={"amount": 10.0, "currency": "USD"}
        )
        self.assertFalse(res_17["valid"])
        self.assertIn(engine.VETO_DABBLE_NOT_16, res_17["reason_codes"])

    def test_dabble_stack_game_and_duplicate_limits(self):
        qb_bad = engine.build_dabble_qb_stack_violation_legs()
        res_qb = engine.evaluate_dabble_slip(
            qb_bad, stake={"amount": 10.0, "currency": "USD"}
        )
        self.assertFalse(res_qb["valid"])
        self.assertEqual(res_qb["reason_codes"], [engine.VETO_DABBLE_QB_STACK])
        self.assertEqual(res_qb["counts"]["qb_stacks"], 3)

        team_bad = engine.build_dabble_team_stack_violation_legs()
        res_team = engine.evaluate_dabble_slip(
            team_bad, stake={"amount": 10.0, "currency": "USD"}
        )
        self.assertFalse(res_team["valid"])
        self.assertEqual(res_team["reason_codes"], [engine.VETO_DABBLE_TEAM_STACK])
        self.assertEqual(res_team["counts"]["max_per_team"], 3)

        game_bad = engine.build_dabble_per_game_violation_legs()
        res_game = engine.evaluate_dabble_slip(
            game_bad, stake={"amount": 10.0, "currency": "USD"}
        )
        self.assertFalse(res_game["valid"])
        self.assertEqual(res_game["reason_codes"], [engine.VETO_DABBLE_MAX_PER_GAME])
        self.assertEqual(res_game["counts"]["max_per_game"], 4)

        dup_legs = engine.build_valid_dabble_slip_legs()
        dup_legs[2]["player_id"] = dup_legs[1]["player_id"]
        res_dup = engine.evaluate_dabble_slip(
            dup_legs, stake={"amount": 10.0, "currency": "USD"}
        )
        self.assertFalse(res_dup["valid"])
        self.assertIn(engine.VETO_DABBLE_DUPLICATE_PLAYER, res_dup["reason_codes"])

    def test_dabble_ineligible_and_wrong_platform_legs(self):
        legs = engine.build_valid_dabble_slip_legs()
        bad = copy.deepcopy(legs)
        # Replace BUF WR with a decoy WR on the same team/game.
        for index, leg in enumerate(bad):
            if leg["leg_id"] == "DAB-G01-BUF-WR":
                bad[index] = engine._dabble_leg(
                    "DAB-G01-BUF-WR", "WR_BUF", "WR", "receiving_yards", 0.70,
                    engine._wr_usage(decoy_flag=True), team="BUF", opponent="KC",
                    game_id="EX-G01",
                )
                break
        res = engine.evaluate_dabble_slip(bad, stake={"amount": 10.0, "currency": "USD"})
        self.assertFalse(res["valid"])
        self.assertEqual(res["reason_codes"], [engine.VETO_INELIGIBLE_LEG])

        wrong_platform = copy.deepcopy(legs)
        wrong_platform[0]["platform"] = "kalshi"
        res_wrong = engine.evaluate_dabble_slip(
            wrong_platform, stake={"amount": 10.0, "currency": "USD"}
        )
        self.assertFalse(res_wrong["valid"])
        self.assertIn(engine.VETO_WRONG_PLATFORM, res_wrong["reason_codes"])

    def test_independence_correlation_guard(self):
        qb = kalshi_leg(player_id="QB_X", position="QB", market="passing_yards",
                        usage={"qb_status": "starter"}, game_id="G1", team="KC")
        wr = kalshi_leg(player_id="WR_X", position="WR", market="receiving_yards",
                        game_id="G1", team="KC")
        rb = kalshi_leg(player_id="RB_X", position="RB", market="rushing_yards",
                        usage=engine._rb_rush_usage(), game_id="G1", team="KC")
        opp_wr = kalshi_leg(player_id="WR_Y", position="WR", market="receiving_yards",
                            game_id="G1", team="BUF")
        other_game_wr = kalshi_leg(player_id="WR_Z", position="WR", market="receiving_yards",
                                   game_id="G2", team="DET")
        self.assertAlmostEqual(engine.estimate_pairwise_correlation(qb, wr), 0.35, places=12)
        self.assertAlmostEqual(engine.estimate_pairwise_correlation(qb, rb), 0.15, places=12)
        self.assertAlmostEqual(engine.estimate_pairwise_correlation(wr, opp_wr), -0.05, places=12)
        self.assertAlmostEqual(engine.estimate_pairwise_correlation(wr, other_game_wr), 0.0, places=12)
        self.assertAlmostEqual(engine.estimate_pairwise_correlation(wr, copy.deepcopy(wr)), 1.0, places=12)

        same_game = engine.check_kalshi_independence([wr, opp_wr])
        self.assertIn(engine.VETO_KALSHI_SAME_GAME_CORRELATION, same_game)
        self.assertEqual(engine.check_kalshi_independence([wr, other_game_wr]), [])

        # A QB+WR teammate pair at exactly rho 0.35 is allowed on a Dabble slip;
        # the structural checks only flag rho strictly above 0.35.
        pair = [copy.deepcopy(qb), copy.deepcopy(wr)]
        self.assertEqual(engine.check_dabble_structure(pair), [])
        dup_struct = engine.check_dabble_structure([copy.deepcopy(wr), copy.deepcopy(wr)])
        self.assertIn(engine.VETO_DABBLE_DUPLICATE_PLAYER, dup_struct)


class TestKalshiExposureAndShadow(unittest.TestCase):
    def _sub_fixture(self):
        primary = kalshi_leg(
            leg_id="SUB-01", player_id="WR_PRIMARY", position="WR",
            market="receiving_yards", tier="500x", model_prob=0.70,
            team="DET", opponent="GB", game_id="S-G1", stake_usd=25.0,
        )
        same_high = kalshi_leg(
            leg_id="SUB-02", player_id="WR_SUB_HIGH", position="WR",
            market="receiving_yards", tier="500x", model_prob=0.72,
            team="MIN", opponent="CHI", game_id="S-G2", stake_usd=25.0,
        )
        same_low = kalshi_leg(
            leg_id="SUB-03", player_id="WR_SUB_LOW", position="WR",
            market="receiving_yards", tier="500x", model_prob=0.66,
            team="BAL", opponent="CIN", game_id="S-G3", stake_usd=25.0,
        )
        tighter = kalshi_leg(
            leg_id="SUB-04", player_id="WR_SUB_TIGHTER", position="WR",
            market="receiving_yards", tier="1000x", model_prob=0.80,
            team="SF", opponent="LAR", game_id="S-G4", stake_usd=25.0,
        )
        looser = kalshi_leg(
            leg_id="SUB-05", player_id="WR_SUB_LOOSER", position="WR",
            market="receiving_yards", tier="250x", model_prob=0.66,
            team="PHI", opponent="DAL", game_id="S-G5", stake_usd=25.0,
        )
        return primary, same_high, same_low, tighter, looser

    def test_exposure_cap_accept_and_switch_player_same_tier(self):
        primary, same_high, same_low, tighter, loose = self._sub_fixture()
        book = engine.ExposureBook(cap_usd=100.0)
        res_ok = engine.route_kalshi_leg(primary, substitutes=[same_high], exposure_book=book)
        self.assertEqual(res_ok["decision"], engine.DECISION_ACCEPT)
        self.assertEqual(res_ok["selected_player_id"], "WR_PRIMARY")
        self.assertAlmostEqual(res_ok["exposure_after_usd"], 25.0, places=6)
        self.assertEqual(book.snapshot(), {"WR_PRIMARY": 25.0})

        book2 = engine.ExposureBook(cap_usd=100.0)
        book2.add("WR_PRIMARY", 80.0)
        res_sub = engine.route_kalshi_leg(
            primary,
            substitutes=[same_low, tighter, same_high],
            exposure_book=book2,
        )
        self.assertEqual(res_sub["decision"], engine.DECISION_SUBSTITUTE)
        self.assertEqual(res_sub["reason_codes"], [engine.EXPOSURE_CAP_SUBSTITUTION])
        self.assertEqual(res_sub["selected_player_id"], "WR_SUB_HIGH")
        self.assertEqual(res_sub["selected_leg_id"], "SUB-02")
        self.assertEqual(
            res_sub["substitute_for"],
            {"leg_id": "SUB-01", "player_id": "WR_PRIMARY"},
        )
        self.assertEqual(res_sub["ladder_tier"], "500x")
        self.assertEqual(res_sub["ladder_tier_after"], "500x")
        self.assertFalse(res_sub["rung_changed"])
        self.assertEqual(res_sub["replacement"]["decision"], engine.DECISION_ACCEPT)
        self.assertEqual(res_sub["replacement"]["player_id"], "WR_SUB_HIGH")
        self.assertAlmostEqual(res_sub["replacement"]["adjusted_prob"], 0.72, places=6)
        self.assertEqual(
            book2.snapshot(), {"WR_PRIMARY": 80.0, "WR_SUB_HIGH": 25.0}
        )
        # The 1000x (tighter) and 250x (looser) candidates were ignored,
        # as was the lower-probability same-500x candidate.
        self.assertNotEqual(res_sub["selected_player_id"], "WR_SUB_LOOSER")
        self.assertNotEqual(res_sub["selected_player_id"], "WR_SUB_TIGHTER")
        self.assertNotEqual(res_sub["selected_player_id"], "WR_SUB_LOW")
        self.assertEqual(loose["ladder_tier"], "250x")
        self.assertEqual(tighter["ladder_tier"], "1000x")
        self.assertEqual(same_low["ladder_tier"], "500x")

    def test_exposure_cap_never_changes_rung(self):
        primary, _, _, tighter, loose = self._sub_fixture()
        book = engine.ExposureBook(cap_usd=100.0)
        book.add("WR_PRIMARY", 80.0)
        res = engine.route_kalshi_leg(
            primary, substitutes=[tighter, loose], exposure_book=book
        )
        self.assertEqual(res["decision"], engine.DECISION_VETO)
        self.assertEqual(res["reason_codes"], [engine.VETO_EXPOSURE_CAP_NO_SUBSTITUTE])
        self.assertIsNone(res["selected_leg_id"])
        self.assertIsNone(res["selected_player_id"])
        self.assertFalse(res["rung_changed"])
        self.assertEqual(res["ladder_tier"], "500x")
        self.assertEqual(book.snapshot(), {"WR_PRIMARY": 80.0})

        # Rule vetoes are not cured by exposure substitution.
        decoy_primary = copy.deepcopy(primary)
        decoy_primary["leg_id"] = "SUB-DECOY"
        decoy_primary["usage"] = engine._wr_usage(decoy_flag=True)
        book3 = engine.ExposureBook(cap_usd=100.0)
        res_decoy = engine.route_kalshi_leg(
            decoy_primary,
            substitutes=[kalshi_leg(
                leg_id="SUB-FREE", player_id="WR_FREE", position="WR",
                market="receiving_yards", tier="500x", model_prob=0.72,
                team="MIN", opponent="CHI", game_id="S-G9", stake_usd=25.0,
            )],
            exposure_book=book3,
        )
        self.assertEqual(res_decoy["decision"], engine.DECISION_VETO)
        self.assertIn(engine.VETO_DECOY_ROUTE_ONLY, res_decoy["reason_codes"])
        self.assertIsNone(res_decoy["selected_leg_id"])
        self.assertEqual(book3.snapshot(), {})

    def test_shadow_output_schema_round_trip(self):
        decisions = [
            engine.evaluate_leg(
                kalshi_leg(leg_id="SH-1", player_id="WR_1", tier="100x")
            ),
            engine.evaluate_leg(
                kalshi_leg(
                    leg_id="SH-2", player_id="WR_2", tier="100x",
                    usage=engine._wr_usage(decoy_flag=True),
                )
            ),
        ]
        payload = engine.build_shadow_output(
            decisions,
            run_id="unit-test-run",
            generated_at="2026-12-27T12:00:00Z",
            metadata={"note": "synthetic only"},
        )
        self.assertEqual(set(payload.keys()), set(engine.SHADOW_OUTPUT_SCHEMA["required"]))
        self.assertEqual(engine.validate_shadow_output(payload), [])
        dumped = json.dumps(payload, allow_nan=False)
        loaded = json.loads(dumped)
        self.assertEqual(loaded["schema_version"], engine.SHADOW_SCHEMA_VERSION)
        self.assertEqual(loaded["mode"], "shadow")
        self.assertEqual(loaded["summary"]["total"], 2)
        self.assertEqual(loaded["summary"]["accepted"], 1)
        self.assertEqual(loaded["summary"]["vetoed"], 1)
        self.assertEqual(
            loaded["summary"]["veto_reason_counts"],
            {engine.VETO_DECOY_ROUTE_ONLY: 1},
        )

        bad_payload = copy.deepcopy(payload)
        del bad_payload["decisions"]
        self.assertTrue(engine.validate_shadow_output(bad_payload))
        bad_decision = copy.deepcopy(payload)
        bad_decision["decisions"][0]["decision"] = "MAYBE"
        self.assertTrue(engine.validate_shadow_output(bad_decision))


class TestWorkedExamplesAndDeliverables(unittest.TestCase):
    def test_worked_examples_file_in_sync_and_coverage(self):
        path = HERE / "worked_examples.json"
        text = path.read_text(encoding="utf-8")
        loaded = json.loads(text)
        self.assertEqual(loaded, engine.build_worked_examples())
        self.assertNotIn("NaN", text)
        self.assertNotIn("Infinity", text)

        examples = loaded["kalshi_examples"]
        self.assertGreaterEqual(len(examples), 20)
        by_tier: dict[str, set[str]] = {"100x": set(), "250x": set(), "500x": set(), "1000x": set()}
        for example in examples:
            tier = example["leg"]["ladder_tier"]
            self.assertIn(tier, by_tier)
            by_tier[tier].add(example["decision"]["decision"])
        for tier in ("100x", "250x", "500x", "1000x"):
            self.assertIn(engine.DECISION_ACCEPT, by_tier[tier], tier)
            self.assertIn(engine.DECISION_VETO, by_tier[tier], tier)

        global_examples = loaded["global_gate_examples"]
        good_dates = [e for e in global_examples if e["example_id"] == "global_pre_holdout_date_pass"]
        self.assertEqual(good_dates[0]["decision"]["decision"], engine.DECISION_ACCEPT)
        bad_dates = [e for e in global_examples if "holdout" in e["example_id"] and e["example_id"] != "global_pre_holdout_date_pass"]
        self.assertTrue(all(engine.VETO_HOLDOUT_WINDOW in e["decision"]["reason_codes"] for e in bad_dates))

        subs = loaded["substitution_examples"]
        sub_ok = [e for e in subs if e["example_id"] == "exposure_cap_substitution_same_tier_500x"][0]
        self.assertEqual(sub_ok["decision"]["decision"], engine.DECISION_SUBSTITUTE)
        self.assertEqual(sub_ok["decision"]["ladder_tier"], "500x")
        self.assertEqual(sub_ok["decision"]["ladder_tier_after"], "500x")
        sub_none = [e for e in subs if e["example_id"] == "exposure_cap_no_same_tier_substitute_500x_veto"][0]
        self.assertEqual(sub_none["decision"]["decision"], engine.DECISION_VETO)
        self.assertEqual(sub_none["decision"]["reason_codes"], [engine.VETO_EXPOSURE_CAP_NO_SUBSTITUTE])

        dabble = loaded["dabble_examples"]
        valid = dabble["valid_16_leg_slip"]
        self.assertEqual(len(valid["legs"]), 16)
        self.assertTrue(valid["evaluation"]["valid"])
        self.assertEqual(valid["evaluation"]["leg_count"], 16)
        self.assertTrue(all(d["decision"] == engine.DECISION_ACCEPT for d in valid["evaluation"]["leg_decisions"]))
        self.assertEqual(dabble["invalid_15_leg_slip"]["evaluation"]["reason_codes"], [engine.VETO_DABBLE_NOT_16])
        anchors = {e["leg"]["player_id"]: e["decision"] for e in dabble["anchor_eligibility"]["evaluations"]}
        self.assertTrue(anchors["WR_ANCHOR_A"]["dabble_anchor_eligible"])
        self.assertFalse(anchors["WR_BOUNDARY_B"]["dabble_anchor_eligible"])
        self.assertEqual(anchors["WR_BELOW_FLOOR"]["decision"], engine.DECISION_VETO)

    def test_deliverables_are_lf_only(self):
        for name in (
            "skill_leg_rules.py",
            "test_skill_leg_rules.py",
            "worked_examples.json",
            "REPORT.md",
        ):
            path = HERE / name
            self.assertTrue(path.exists(), name)
            data = path.read_bytes()
            self.assertNotIn(b"\r", data, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
