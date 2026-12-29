"""Deterministic tests for CLA-302..308. Synthetic inputs only."""

from __future__ import annotations

import json
import unittest
from datetime import datetime
from pathlib import Path

import combo_and_mlb_hook as hook

LANE = Path(__file__).resolve().parent
SAMPLE = LANE / "shadow_sample.json"


def quote(**overrides):
    base = {
        "sport": "NBA",
        "bid": 0.40,
        "ask": 0.41,
        "depth_usd": 1000.0,
        "best_contracts": 80,
        "quote_age_s": 10.0,
    }
    base.update(overrides)
    return base


def leg(**overrides):
    base = {
        "leg_id": "L",
        "sport": "NBA",
        "event_id": "E1",
        "market_ticker": "NBA-PTS-P1*PROT",
        "side": "YES",
        "prop_type": "player_prop",
        "player_id": "P1",
        "team_id": "T1",
        "stat": "pts",
        "direction": "over",
        "model_hit_prob": 0.70,
        "best_quote": 0.60,
        "bid": 0.58,
        "ask": 0.60,
        "depth_usd": 1000.0,
        "best_contracts": 80,
        "quote_age_s": 10.0,
        "pit_ts": "2026-12-27T18:00:00-05:00",
        "n_eff": 200,
        "role": "core",
    }
    base.update(overrides)
    return base


def combo(legs, **overrides):
    base = {
        "combo_id": "C",
        "stake_usd": 10.00,
        "stake_unit": "USD",
        "currency": "USD",
        "protected_picks": True,
        "cash_before_usd": 100.00,
        "legs": legs,
    }
    base.update(overrides)
    return base


class MarginalLegTests(unittest.TestCase):
    def test_cla302_deltas_match_closed_form_fee_zero(self):
        legs = [
            leg(model_hit_prob=0.80, best_quote=0.70, player_id="A", event_id="EA"),
            leg(model_hit_prob=0.75, best_quote=0.65, player_id="B", event_id="EB"),
        ]
        candidate = leg(model_hit_prob=0.70, best_quote=0.60, n_eff=500, player_id="C", event_id="EC")
        effect = hook.marginal_leg_effect(legs, candidate, fee_on_profit=0.0)
        before = hook.combo_pricing(legs, 0.0)
        p = candidate["model_hit_prob"]
        q = candidate["best_quote"]
        self.assertAlmostEqual(effect["break_even_marginal_hit_prob"], q, places=12)
        self.assertAlmostEqual(effect["delta_multiplier"], before["gross_multiplier"] * (1.0 / q - 1.0), places=12)
        self.assertAlmostEqual(effect["delta_joint_hit_prob"], before["joint_hit_prob"] * (p - 1.0), places=12)
        self.assertAlmostEqual(
            effect["delta_ev"],
            before["joint_hit_prob"] * before["gross_multiplier"] * (p / q - 1.0),
            places=12,
        )
        self.assertGreater(effect["delta_ev"], 0.0)
        self.assertLess(effect["delta_joint_hit_prob"], 0.0)
        self.assertGreater(effect["delta_multiplier"], 0.0)
        self.assertEqual(effect["decision"], "add")

    def test_cla302_breakeven_with_fee_on_profit(self):
        legs = [leg(model_hit_prob=0.80, best_quote=0.70)]
        candidate = leg(model_hit_prob=0.90, best_quote=0.50, n_eff=500, event_id="E2", player_id="P2")
        fee = 0.10
        effect = hook.marginal_leg_effect(legs, candidate, fee_on_profit=fee)
        before = hook.combo_pricing(legs, fee)
        gross_after = before["gross_multiplier"] / candidate["best_quote"]
        expected_be = before["net_return_multiple"] / hook.net_return_multiple(gross_after, fee)
        self.assertAlmostEqual(effect["break_even_marginal_hit_prob"], expected_be, places=12)
        self.assertGreater(effect["break_even_marginal_hit_prob"], candidate["best_quote"])

    def test_cla302_calibration_stop_when_small_sample_overstates_win_rate(self):
        candidate = leg(model_hit_prob=0.70, best_quote=0.58, n_eff=4)
        effect = hook.marginal_leg_effect([leg(model_hit_prob=0.8, best_quote=0.7)], candidate)
        expected_cal = (0.70 * 4.0 + hook.CALIBRATION_PRIOR * hook.CALIBRATION_KAPPA) / (
            4.0 + hook.CALIBRATION_KAPPA
        )
        self.assertAlmostEqual(effect["calibrated_hit_prob"], expected_cal, places=12)
        self.assertGreater(effect["delta_ev"], 0.0)
        self.assertLess(effect["calibrated_hit_prob"], effect["break_even_marginal_hit_prob"])
        self.assertTrue(effect["stop"])
        self.assertIn("marginal_calibration_hurts_true_win_rate", effect["stop_reasons"])
        self.assertEqual(effect["decision"], "stop")

    def test_cla302_large_sample_edge_is_added(self):
        candidate = leg(model_hit_prob=0.70, best_quote=0.58, n_eff=200)
        effect = hook.marginal_leg_effect([leg(model_hit_prob=0.8, best_quote=0.7)], candidate)
        self.assertGreater(effect["calibrated_hit_prob"], effect["break_even_marginal_hit_prob"])
        self.assertFalse(effect["stop"])
        self.assertEqual(effect["decision"], "add")

    def test_cla302_joint_floor_and_dabble_cap(self):
        core = [
            leg(model_hit_prob=0.5, best_quote=0.4, event_id=f"E{i}", player_id=f"P{i}", leg_id=f"L{i}")
            for i in range(9)
        ]
        candidate = leg(model_hit_prob=0.5, best_quote=0.4, n_eff=500, event_id="EX", player_id="PX")
        effect = hook.marginal_leg_effect(core, candidate)
        self.assertLess(effect["after"]["joint_hit_prob"], hook.MIN_POST_ADD_JOINT)
        self.assertIn("joint_hit_below_floor", effect["stop_reasons"])

        full = [
            leg(model_hit_prob=0.8, best_quote=0.5, event_id=f"F{i}", player_id=f"Q{i}", leg_id=f"F{i}")
            for i in range(16)
        ]
        extra = leg(model_hit_prob=0.9, best_quote=0.5, n_eff=500, event_id="FZ", player_id="QZ")
        capped = hook.marginal_leg_effect(full, extra)
        self.assertIn("dabble_leg_cap", capped["stop_reasons"])


class LiquidityTests(unittest.TestCase):
    def test_cla303_nba_boundaries_and_warn_band(self):
        self.assertEqual(hook.liquidity_gate(quote())["decision"], "pass")
        at_cap = hook.liquidity_gate(quote(bid=0.40, ask=0.43))
        self.assertEqual(at_cap["decision"], "warn")
        self.assertIn("spread_near_cap", at_cap["warnings"])
        self.assertNotIn("spread_wide", at_cap["reasons"])
        over = hook.liquidity_gate(quote(bid=0.40, ask=0.44))
        self.assertEqual(over["decision"], "veto")
        self.assertIn("spread_wide", over["reasons"])

        aging = hook.liquidity_gate(quote(quote_age_s=60))
        self.assertEqual(aging["decision"], "warn")
        self.assertIn("quote_aging", aging["warnings"])
        stale = hook.liquidity_gate(quote(quote_age_s=60.1))
        self.assertIn("quote_stale", stale["reasons"])

        preferred = hook.liquidity_gate(quote(depth_usd=500))
        self.assertEqual(preferred["decision"], "pass")
        soft = hook.liquidity_gate(quote(depth_usd=250))
        self.assertEqual(soft["decision"], "warn")
        self.assertIn("depth_below_preferred", soft["warnings"])
        thin = hook.liquidity_gate(quote(depth_usd=249.99))
        self.assertIn("thin_market", thin["reasons"])

        self.assertEqual(hook.liquidity_gate(quote(best_contracts=50))["decision"], "pass")
        self.assertIn("thin_contracts", hook.liquidity_gate(quote(best_contracts=49))["reasons"])

        self.assertEqual(hook.liquidity_gate(quote(fill_fair=0.60))["decision"], "pass")
        below = hook.liquidity_gate(quote(fill_fair=0.599))
        self.assertIn("fill_fair_below_absolute_floor", below["reasons"])

    def test_cla303_series_thresholds_and_non_core_rejection(self):
        wide = quote(bid=0.40, ask=0.44, depth_usd=1000, best_contracts=80, quote_age_s=10)
        self.assertEqual(hook.liquidity_gate(dict(wide, sport="NBA"))["decision"], "veto")
        # 0.04 sits on the MLB cap, so it warns. It is inside the NCAAB cap.
        self.assertEqual(hook.liquidity_gate(dict(wide, sport="MLB"))["decision"], "warn")
        self.assertNotIn("spread_wide", hook.liquidity_gate(dict(wide, sport="MLB"))["reasons"])
        self.assertEqual(hook.liquidity_gate(dict(wide, sport="NCAAB"))["decision"], "pass")
        self.assertEqual(hook.liquidity_gate(quote(sport="MLB", depth_usd=400, best_contracts=40))["decision"], "pass")
        nhl_stale = hook.liquidity_gate(quote(sport="NHL", quote_age_s=45.1, depth_usd=400, best_contracts=30))
        self.assertIn("quote_stale", nhl_stale["reasons"])
        for sport in ("SOCCER", "TENNIS", "UFC", "EPL"):
            gate = hook.liquidity_gate(quote(sport=sport))
            self.assertEqual(gate["decision"], "reject")
            self.assertIn("non_core_sport", gate["reasons"])
        self.assertEqual(hook.TEMPLATE_DATE, "2026-12-26")
        self.assertEqual(hook.pit_window_status(hook.TEMPLATE_DATE), "ok")


class RuleEngineTests(unittest.TestCase):
    def test_cla304_prot_protected_picks_and_dollar_stake(self):
        good = hook.evaluate_gb145(combo([leg()]))
        self.assertEqual(good["decision"], "pass")
        self.assertTrue(good["protected_picks"])
        self.assertTrue(good["dollar_stake"])

        missing = hook.evaluate_gb145(combo([leg(market_ticker="NBA-PTS-P1")]))
        self.assertEqual(missing["decision"], "veto")
        prot = next(item for item in missing["checks"] if item["id"] == "prot_flag")
        self.assertEqual(prot["decision"], "veto")

        no_side = hook.evaluate_gb145(
            combo([leg(side="NO", market_ticker="NBA-PTS-P1", prop_type="player_prop")])
        )
        prot_no = next(item for item in no_side["checks"] if item["id"] == "prot_flag")
        self.assertEqual(prot_no["decision"], "pass")

        off = hook.evaluate_gb145(combo([leg()], protected_picks=False))
        self.assertEqual(off["decision"], "veto")
        picks = next(item for item in off["checks"] if item["id"] == "protected_picks_on")
        self.assertIn("protected_picks_off", picks["detail"])

        contracts = hook.evaluate_gb145(combo([leg()], stake_contracts=25))
        stake = next(item for item in contracts["checks"] if item["id"] == "dollar_stake")
        self.assertEqual(stake["decision"], "veto")
        self.assertIn("contract_stake", stake["detail"])

        cents = hook.evaluate_gb145(combo([leg()], stake_usd=10.001))
        stake_cents = next(item for item in cents["checks"] if item["id"] == "dollar_stake")
        self.assertEqual(stake_cents["decision"], "veto")

        euros = hook.evaluate_gb145(combo([leg()], currency="EUR"))
        stake_eur = next(item for item in euros["checks"] if item["id"] == "dollar_stake")
        self.assertIn("non_usd", stake_eur["detail"])

        broke = hook.evaluate_gb145(combo([leg()], cash_before_usd=5))
        cash = next(item for item in broke["checks"] if item["id"] == "cash_before")
        self.assertEqual(cash["decision"], "veto")

    def test_cla304_independence_warn_and_conflict_veto(self):
        teammates = [
            leg(leg_id="A", player_id="A", team_id="NY", event_id="G1"),
            leg(leg_id="B", player_id="B", team_id="NY", event_id="G1", market_ticker="NBA-REB-B*PROT", stat="reb"),
        ]
        warned = hook.evaluate_gb145(combo(teammates))
        independence = next(item for item in warned["checks"] if item["id"] == "independence")
        self.assertEqual(independence["decision"], "warn")
        self.assertAlmostEqual(warned["max_pairwise_rho"], hook.RHO_SAME_TEAM, places=12)

        same_stat = [
            leg(leg_id="A", player_id="A", stat="pts", direction="over"),
            leg(leg_id="B", player_id="A", stat="pts", direction="over", market_ticker="NBA-PTS-A2*PROT"),
        ]
        vetoed = hook.evaluate_gb145(combo(same_stat))
        independence = next(item for item in vetoed["checks"] if item["id"] == "independence")
        self.assertEqual(independence["decision"], "veto")

        conflicted = [
            leg(leg_id="A", market_ticker="NBA-PTS-A*PROT", side="YES"),
            leg(leg_id="B", market_ticker="NBA-PTS-A*PROT", side="NO", prop_type="player_prop"),
        ]
        blocked = hook.evaluate_gb145(combo(conflicted))
        independence = next(item for item in blocked["checks"] if item["id"] == "independence")
        self.assertEqual(independence["decision"], "veto")
        self.assertIn("conflicting", independence["detail"])

    def test_cla304_exposure_substitution_and_booster_eligibility(self):
        candidate = leg(leg_id="NEW", player_id="HOT", event_id="E9", market_ticker="NBA-PTS-HOT*PROT")
        alternate = leg(leg_id="ALT", player_id="COOL", event_id="E8", market_ticker="NBA-PTS-COOL*PROT")
        book = hook.evaluate_gb145(
            combo([leg(player_id="OTHER", event_id="E1")], stake_usd=15),
            candidate=candidate,
            book_exposure={"HOT": 40.0},
            alternates=[alternate],
        )
        self.assertEqual(book["decision"], "warn")
        self.assertEqual(book["substitution"]["to_player_id"], "COOL")
        self.assertGreater(book["substitution"]["exposure_if_kept_usd"], hook.MAX_PLAYER_EXPOSURE_USD)

        stuck = hook.evaluate_gb145(
            combo([leg(player_id="OTHER", event_id="E1")], stake_usd=15),
            candidate=candidate,
            book_exposure={"HOT": 40.0},
            alternates=[],
        )
        self.assertEqual(stuck["decision"], "veto")

        weak = leg(role="booster", model_hit_prob=0.40, best_quote=0.50, event_id="EB", player_id="PB")
        rejected = hook.evaluate_gb145(combo([leg()]), candidate=weak)
        booster = next(item for item in rejected["checks"] if item["id"] == "booster_eligibility")
        self.assertEqual(booster["decision"], "veto")
        self.assertIn("hit_prob_below_min", booster["detail"])

        strong = leg(
            role="booster",
            model_hit_prob=0.70,
            best_quote=0.50,
            event_id="EB",
            player_id="PB",
            market_ticker="NBA-AST-PB*PROT",
            bid=0.48,
            ask=0.50,
        )
        accepted = hook.evaluate_gb145(combo([leg()]), candidate=strong)
        booster = next(item for item in accepted["checks"] if item["id"] == "booster_eligibility")
        self.assertEqual(booster["decision"], "pass")


class BoosterCountTests(unittest.TestCase):
    def test_cla305_hard_caps_joint_floor_and_ev_argmax(self):
        core = [
            leg(model_hit_prob=0.70, best_quote=0.62, event_id="A", player_id="A"),
            leg(model_hit_prob=0.68, best_quote=0.60, event_id="B", player_id="B", sport="NFL"),
            leg(
                model_hit_prob=0.66,
                best_quote=0.58,
                event_id="C",
                player_id=None,
                sport="NHL",
                prop_type="total",
                side="NO",
                market_ticker="NHL-TOT",
            ),
        ]
        booster = leg(
            model_hit_prob=0.64,
            best_quote=0.55,
            role="booster",
            prop_type="total",
            side="NO",
            market_ticker="BOOST",
            player_id=None,
        )
        table = hook.booster_ladder_table(core, booster, fee_on_profit=0.0)
        self.assertEqual(table["hard_cap_by_ladder"], {"100x": 6, "250x": 8, "500x": 10, "1000x": 12})
        for name, plan in table["ladders"].items():
            evs = [row["ev_per_dollar"] for row in plan["sensitivity"] if not row["below_joint_floor"]]
            self.assertEqual(plan["optimal_boosters"], plan["effective_cap_boosters"])
            self.assertEqual(plan["sensitivity"][plan["optimal_boosters"]]["ev_per_dollar"], max(evs))
            self.assertTrue(plan["target_reachable"])
            self.assertLessEqual(plan["optimal_boosters"], plan["hard_cap_boosters"])

        crowded = [leg(event_id=f"Z{i}", player_id=f"Z{i}", leg_id=f"Z{i}") for i in range(15)]
        tight = hook.booster_sensitivity(crowded, booster, "1000x")
        self.assertEqual(tight["hard_cap_boosters"], 1)
        full = [leg(event_id=f"Y{i}", player_id=f"Y{i}", leg_id=f"Y{i}") for i in range(16)]
        self.assertEqual(hook.booster_sensitivity(full, booster, "100x")["hard_cap_boosters"], 0)

        thin_booster = leg(model_hit_prob=0.50, best_quote=0.40, player_id=None, prop_type="total", side="NO")
        core_joint = [leg(model_hit_prob=0.20, best_quote=0.15, event_id="ONLY", player_id=None, prop_type="total", side="NO", market_ticker="ONLY")]
        floored = hook.booster_sensitivity(core_joint, thin_booster, "100x")
        self.assertLess(floored["effective_cap_boosters"], floored["hard_cap_boosters"])
        next_row = floored["sensitivity"][floored["effective_cap_boosters"] + 1]
        self.assertTrue(next_row["below_joint_floor"])

    def test_cla305_sensitivity_dilution_and_lift_are_monotone(self):
        core = [leg(model_hit_prob=0.8, best_quote=0.7)]
        booster = leg(model_hit_prob=0.64, best_quote=0.55, player_id="B", event_id="B")
        plan = hook.booster_sensitivity(core, booster, "100x", fee_on_profit=0.0)
        rows = plan["sensitivity"]
        for earlier, later in zip(rows, rows[1:]):
            self.assertGreater(later["gross_multiplier"], earlier["gross_multiplier"])
            self.assertGreater(later["multiplier_lift"], earlier["multiplier_lift"])
            self.assertLess(later["joint_hit_prob"], earlier["joint_hit_prob"])
            self.assertGreater(later["hit_prob_dilution"], earlier["hit_prob_dilution"])
            self.assertGreater(later["delta_ev_vs_prev"], 0.0)
        self.assertEqual(rows[0]["n_boosters"], 0)
        self.assertAlmostEqual(rows[0]["hit_prob_dilution"], 0.0, places=12)
        self.assertAlmostEqual(rows[0]["multiplier_lift"], 1.0, places=12)

        losing = leg(model_hit_prob=0.40, best_quote=0.55, player_id="C", event_id="C")
        losing_plan = hook.booster_sensitivity(core, losing, "250x", fee_on_profit=0.0)
        self.assertEqual(losing_plan["optimal_boosters"], 0)
        self.assertLess(losing_plan["sensitivity"][1]["delta_ev_vs_prev"], 0.0)


class EligibilityTests(unittest.TestCase):
    def test_cla306_holdout_guard_and_core6(self):
        self.assertTrue(hook.combo_eligibility(leg())["eligible"])
        self.assertEqual(hook.pit_window_status("2026-12-27"), "ok")
        self.assertEqual(hook.pit_window_status("2026-12-27T23:59:59-05:00"), "ok")
        self.assertEqual(hook.pit_window_status("2026-12-28T04:30:00Z"), "ok")
        for stamp in ("2026-12-28", "2026-12-28T00:00:00-05:00", "2026-12-28T05:00:00Z", "2027-02-25", "2027-02-25T23:00:00-05:00"):
            gate = hook.combo_eligibility(leg(pit_ts=stamp))
            self.assertFalse(gate["eligible"])
            self.assertIn("holdout_window", gate["reasons"])
        after = hook.combo_eligibility(leg(pit_ts="2027-02-26T00:00:00-05:00"))
        self.assertIn("not_pre_holdout", after["reasons"])
        for sport in ("SOCCER", "TENNIS", "UFC"):
            gate = hook.combo_eligibility(leg(sport=sport))
            self.assertFalse(gate["eligible"])
            self.assertIn("non_core_sport", gate["reasons"])
        future = hook.combo_eligibility(leg(pit_ts="2026-12-27T18:00:00-05:00"), as_of="2026-12-20T12:00:00-05:00")
        self.assertIn("future_vs_as_of", future["reasons"])
        same_time = hook.combo_eligibility(leg(), as_of="2026-12-27T18:00:00-05:00")
        self.assertTrue(same_time["eligible"])

    def test_cla306_duplicate_conflict_prot_and_liquidity(self):
        existing = [leg()]
        duplicate = hook.combo_eligibility(leg(leg_id="COPY"), existing)
        self.assertIn("duplicate_leg", duplicate["reasons"])
        opposite = hook.combo_eligibility(
            leg(leg_id="OPP", side="NO", market_ticker="NBA-PTS-P1*PROT"),
            existing,
        )
        self.assertIn("conflicting_event_leg", opposite["reasons"])
        bare = hook.combo_eligibility(leg(market_ticker="NBA-PTS-P1"))
        self.assertIn("yes_player_prop_missing_*PROT", bare["reasons"])
        stale = hook.combo_eligibility(leg(quote_age_s=120))
        self.assertFalse(stale["eligible"])
        self.assertIn("liquidity_veto", stale["reasons"])
        self.assertTrue(hook.combo_eligibility(leg(sport="ncaaf"))["eligible"])


class FatigueAndHookTests(unittest.TestCase):
    def _fastballs(self, n_base, n_recent, base_velo, recent_velo, base_spin=2300.0, recent_spin=2300.0):
        rows = []
        for index in range(n_base):
            rows.append(
                {
                    "pitcher_id": "P1",
                    "sport": "MLB",
                    "pitch_type": "FF",
                    "velo": base_velo,
                    "spin": base_spin,
                    "ts": datetime(2026, 12, 1, 12, 0, index, tzinfo=hook.NY).isoformat(),
                }
            )
        for index in range(n_recent):
            rows.append(
                {
                    "pitcher_id": "P1",
                    "sport": "MLB",
                    "pitch_type": "FF",
                    "velo": recent_velo,
                    "spin": recent_spin,
                    "ts": datetime(2026, 12, 2, 12, 0, index, tzinfo=hook.NY).isoformat(),
                }
            )
        return rows

    def test_cla307_fatigue_floor_future_and_holdout_rows(self):
        as_of = "2026-12-27T20:00:00-05:00"
        rows = self._fastballs(20, 15, 96.0, 94.2, 2300.0, 2240.0)
        leaked = rows + [
            {"pitcher_id": "P1", "sport": "MLB", "pitch_type": "FF", "velo": 70.0, "spin": 500.0, "ts": as_of},
            {
                "pitcher_id": "P1",
                "sport": "MLB",
                "pitch_type": "FF",
                "velo": 70.0,
                "spin": 500.0,
                "ts": "2026-12-28T15:00:00-05:00",
            },
            {
                "pitcher_id": "P1",
                "sport": "SOCCER",
                "pitch_type": "FF",
                "velo": 70.0,
                "spin": 500.0,
                "ts": "2026-12-02T12:00:00-05:00",
            },
            {
                "pitcher_id": "P1",
                "sport": "MLB",
                "pitch_type": "ZZ",
                "velo": 90.0,
                "spin": 2000.0,
                "ts": "2026-12-02T13:00:00-05:00",
            },
        ]
        found = hook.mlb_velocity_spin(leaked, as_of, pitcher_id="P1")
        clean = hook.mlb_velocity_spin(rows, as_of, pitcher_id="P1")
        self.assertEqual(found["groups"]["fastball"]["baseline_velo_mph"], clean["groups"]["fastball"]["baseline_velo_mph"])
        self.assertAlmostEqual(found["groups"]["fastball"]["velo_drop_mph"], 1.8, places=12)
        self.assertAlmostEqual(found["groups"]["fastball"]["spin_drop_rpm"], 60.0, places=12)
        self.assertTrue(found["groups"]["fastball"]["fatigue_flag"])
        self.assertEqual(found["groups"]["fastball"]["severity"], "moderate")
        self.assertEqual(found["rejection_counts"]["future_dated"], 1)
        self.assertEqual(found["rejection_counts"]["holdout_window"], 1)
        self.assertEqual(found["rejection_counts"]["non_mlb"], 1)
        self.assertEqual(found["rejection_counts"]["unknown_pitch_type"], 1)

        severe = hook.mlb_velocity_spin(self._fastballs(8, 10, 96.0, 93.5), as_of)
        self.assertEqual(severe["groups"]["fastball"]["n_baseline"], 8)
        self.assertEqual(severe["groups"]["fastball"]["n_recent"], 10)
        self.assertTrue(severe["groups"]["fastball"]["floor_met"])
        self.assertEqual(severe["groups"]["fastball"]["severity"], "severe")

        short = hook.mlb_velocity_spin(self._fastballs(9, 8, 96.0, 80.0), as_of)
        self.assertFalse(short["groups"]["fastball"]["floor_met"])
        self.assertFalse(short["groups"]["fastball"]["fatigue_flag"])
        self.assertEqual(short["groups"]["fastball"]["n_pitches"], 17)

        spin_only = hook.mlb_velocity_spin(self._fastballs(8, 10, 95.0, 95.0, 2400.0, 2250.0), as_of)
        self.assertAlmostEqual(spin_only["groups"]["fastball"]["spin_drop_rpm"], 150.0, places=12)
        self.assertEqual(spin_only["groups"]["fastball"]["severity"], "severe")

    def test_cla308_hook_score_outs_ks_and_bullpen(self):
        as_of = "2026-12-27T12:00:00-05:00"
        empty = hook.mlb_tto_hook([], self._state(0.0), as_of=as_of)
        self.assertAlmostEqual(empty["hook_propensity"], hook.HOOK_PRIOR_ALPHA / hook.HOOK_PRIOR_STRENGTH, places=12)
        self.assertTrue(empty["low_history"])

        history = []
        for index in range(10):
            history.append(
                {
                    "manager_id": "MGR1",
                    "sport": "MLB",
                    "game_ts": f"2026-08-{index + 1:02d}T19:00:00-04:00",
                    "reached_tto3": True,
                    "hooked_on_tto3": True,
                }
            )
        history.append(
            {
                "manager_id": "MGR1",
                "sport": "MLB",
                "game_ts": "2026-12-28T12:00:00-05:00",
                "reached_tto3": True,
                "hooked_on_tto3": False,
            }
        )
        history.append(
            {
                "manager_id": "MGR1",
                "sport": "MLB",
                "game_ts": "2026-12-27T18:00:00-05:00",
                "reached_tto3": True,
                "hooked_on_tto3": False,
            }
        )
        scored = hook.mlb_tto_hook(history, self._state(1.0), as_of=as_of)
        self.assertEqual(scored["opportunities_tto3"], 10)
        self.assertEqual(scored["hooks_tto3"], 10)
        self.assertAlmostEqual(scored["hook_propensity"], (10.0 + 3.5) / 20.0, places=12)
        self.assertEqual(scored["rejection_counts"]["holdout_window"], 1)
        self.assertEqual(scored["rejection_counts"]["future_dated"], 1)

        fresh = hook.mlb_tto_hook(history, self._state(1.0), as_of=as_of)
        tired = hook.mlb_tto_hook(history, self._state(0.0), as_of=as_of)
        self.assertGreater(fresh["hook_score_effective"], tired["hook_score_effective"])
        self.assertAlmostEqual(fresh["bullpen_modifier"], 1.20, places=12)
        self.assertAlmostEqual(tired["bullpen_modifier"], 0.70, places=12)
        self.assertLess(fresh["adjusted_expected_outs"], tired["adjusted_expected_outs"])

        rested_outs = fresh["adjusted_expected_outs"]
        fatigued = hook.mlb_tto_hook(history, self._state(1.0, fatigue=True), as_of=as_of)
        self.assertAlmostEqual(fatigued["adjusted_expected_outs"], rested_outs, places=12)
        self.assertAlmostEqual(
            fatigued["adjusted_expected_ks"],
            fresh["adjusted_expected_ks"] * hook.FATIGUE_K_MULTIPLIER,
            places=12,
        )
        warned = hook.mlb_tto_hook(history, self._state(1.0, k_line=50.0), as_of=as_of)
        self.assertTrue(warned["k_cap_warning"])
        self.assertTrue(warned["shadow_only"])
        with self.assertRaises(ValueError):
            hook.mlb_tto_hook(history, self._state(1.2), as_of=as_of)

    def _state(self, freshness, fatigue=False, k_line=None):
        return {
            "manager_id": "MGR1",
            "bullpen_freshness": freshness,
            "times_through": 3,
            "base_expected_outs": 18.0,
            "outs_recorded": 12.0,
            "base_expected_ks": 6.0,
            "fatigue_flag": fatigue,
            "k_prop_line": k_line,
        }


class ShadowTests(unittest.TestCase):
    def test_shadow_schema_sample_and_prebet_audit(self):
        shadow = hook.example_shadow()
        self.assertEqual(shadow["schema"], hook.SCHEMA)
        self.assertTrue(shadow["research_only"])
        self.assertFalse(shadow["place_bets"])
        self.assertEqual(shadow["marginal_leg"]["decision"], "stop")
        self.assertIn("marginal_calibration_hurts_true_win_rate", shadow["marginal_leg"]["stop_reasons"])
        self.assertGreater(shadow["marginal_leg"]["delta_ev"], 0.0)
        self.assertEqual(shadow["pre_bet_audit"]["decision"], "warn")
        self.assertTrue(shadow["pre_bet_audit"]["dollar_stake_ok"])
        self.assertTrue(shadow["pre_bet_audit"]["protected_picks_on"])
        self.assertTrue(shadow["pre_bet_audit"]["within_dabble_16"])
        self.assertEqual(shadow["combo"]["n_legs"], 3)
        self.assertIn("100x", shadow["booster_plan"]["ladders"])
        self.assertEqual(len(shadow["booster_plan"]["ladders"]["100x"]["sensitivity"]), 7)
        self.assertTrue(shadow["mlb_fatigue"]["fatigue_flag"])
        self.assertEqual(shadow["mlb_fatigue"]["groups"]["fastball"]["severity"], "moderate")
        self.assertTrue(shadow["mlb_tto_hook"]["shadow_only"])
        self.assertEqual(shadow["mlb_fatigue"]["rejection_counts"]["holdout_window"], 1)
        self.assertEqual(shadow["mlb_tto_hook"]["rejection_counts"]["holdout_window"], 1)

        payload = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], hook.SCHEMA)
        self.assertEqual(payload["shadow"], json.loads(json.dumps(shadow)))
        self.assertEqual(payload["synthetic_walk_forward"]["label"], "synthetic_deterministic_not_market_data")
        self.assertNotIn("\r", SAMPLE.read_text(encoding="utf-8"))

    def test_walk_forward_is_deterministic_and_pre_holdout(self):
        first = hook.synthetic_walk_forward()
        second = hook.synthetic_walk_forward()
        self.assertEqual(first, second)
        self.assertEqual(first["n_days"], 27)
        self.assertEqual(first["n_add"] + first["n_stop"], 27)
        self.assertGreater(first["n_calibration_stop_despite_raw_ev_gain"], 0)
        self.assertGreater(first["mean_delta_ev_when_added"], first["mean_delta_ev_when_stopped"])
        self.assertGreater(
            first["mean_calibrated_hit_prob_when_added"],
            first["mean_calibrated_hit_prob_when_stopped"],
        )
        # The 27-point lattice is allowed to invert. That is a reported limit, not a pass.
        self.assertIn("lattice_separates_hits", first)
        for row in first["rows"]:
            self.assertEqual(hook.pit_window_status(row["pit_ts"]), "ok")
            if row["decision"] == "add":
                self.assertGreaterEqual(row["calibrated_hit_prob"] + 1e-12, row["break_even_marginal_hit_prob"])
            else:
                self.assertTrue(row["stop_reasons"])

    def test_prebet_audit_does_not_veto_on_fatigue_shadow_alone(self):
        inputs = hook.example_inputs()
        inputs["candidate"] = None
        inputs["hook_state"]["k_prop_line"] = None
        shadow = hook.build_shadow(**inputs)
        self.assertTrue(shadow["mlb_fatigue"]["fatigue_flag"])
        self.assertFalse(shadow["mlb_tto_hook"]["k_cap_warning"])
        self.assertEqual(shadow["pre_bet_audit"]["decision"], "pass")
        self.assertEqual(shadow["pre_bet_audit"]["blocking_reasons"], [])
        self.assertIn("CLA-307", shadow["pre_bet_audit"]["shadow_features_are_not_vetoes"])

        inputs["hook_state"]["k_prop_line"] = 50.0
        warned = hook.build_shadow(**inputs)
        self.assertEqual(warned["pre_bet_audit"]["decision"], "warn")
        self.assertEqual(warned["pre_bet_audit"]["blocking_reasons"], [])
        self.assertIn("pitcher_k_cap_below_prop", warned["pre_bet_audit"]["warnings"])


if __name__ == "__main__":
    unittest.main()
