import importlib.util
import math
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

SCRIPT = Path(__file__).with_name("audit_lane48.py")
SPEC = importlib.util.spec_from_file_location("lane52_audit", SCRIPT)
audit = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = audit
SPEC.loader.exec_module(audit)


def make_leg(
    *,
    sport="NBA",
    day="2026-12-18",
    player="Player A",
    ask=0.90,
    outcome_hit=1,
    tier=1,
    leg_type="player_prop",
    side="YES",
    ticker="KXNBA-T-01*PROT",
):
    return audit.Leg(
        sport=sport,
        date=day,
        game="G1",
        player=player,
        stat_family="STAT1",
        leg_type=leg_type,
        side=side,
        ticker=ticker,
        ask=ask,
        outcome_hit=outcome_hit,
        ladder_tier=tier,
    )


def make_ticket(
    *,
    sport="NBA",
    ticket_id="T1",
    style="kalshi_combo",
    legs=None,
    protected_picks=True,
    rho=0.20,
    stake=10.0,
    day="2026-12-18",
):
    if legs is None:
        legs = (
            make_leg(sport=sport, player="Player A"),
            make_leg(sport=sport, player="Player B", ask=0.88, ticker="KXNBA-T-02*PROT"),
        )
    return audit.Ticket(
        ticket_id=ticket_id,
        sport=sport,
        date=day,
        style=style,
        legs=tuple(legs),
        protected_picks=protected_picks,
        rho=rho,
        stake_dollars=stake,
    )


class Lane52AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.summaries, cls.verdict = audit.build_audit()
        cls.by_sport = {summary["sport"]: summary for summary in cls.summaries}

    def test_fee_exact_dollars_no_100x(self):
        fee = audit.fee_per_contract(0.90)
        self.assertAlmostEqual(fee, 0.0063, places=12)
        self.assertAlmostEqual(fee, 0.07 * 0.90 * 0.10, places=12)
        self.assertNotAlmostEqual(fee, 0.63, places=3)
        self.assertAlmostEqual(audit.profit_per_contract(1, 0.90), 0.0937, places=12)
        self.assertAlmostEqual(audit.profit_per_contract(0, 0.90), -0.9063, places=12)

    def test_invalid_prices_rejected(self):
        for bad in (0, 1, -0.1, 1.5, float("nan"), float("inf"), True, "0.9"):
            with self.subTest(price=bad), self.assertRaises(ValueError):
                audit.fee_per_contract(bad)

    def test_invalid_stakes_rejected(self):
        self.assertEqual(audit.validate_dollar_stake(5), 5.0)
        self.assertEqual(audit.validate_dollar_stake(7.5), 7.5)
        for bad in (
            0,
            -1,
            -0.01,
            float("nan"),
            float("inf"),
            float("-inf"),
            True,
            False,
            "10",
            None,
            [10],
            1 + 2j,
        ):
            with self.subTest(stake=bad), self.assertRaises(ValueError):
                audit.validate_dollar_stake(bad)

    def test_stake_checked_before_multiplier_and_copula(self):
        ticket = make_ticket()
        with mock.patch.object(
            audit, "decimal_product", side_effect=AssertionError("multiplier ran")
        ), mock.patch.object(
            audit,
            "copula_joint_probability",
            side_effect=AssertionError("copula ran"),
        ):
            for bad in (float("nan"), float("inf"), 0, -3, True, "10", None):
                with self.subTest(stake=bad), self.assertRaises(ValueError):
                    audit.evaluate_ticket(ticket, bad)

    def test_raw_product_versus_corr_adjusted_multiplier(self):
        prices = [0.90, 0.90, 0.90, 0.90]
        product = audit.decimal_product(prices)
        self.assertAlmostEqual(product, 0.6561, places=12)
        independent = audit.copula_joint_probability(prices, 0.0)
        self.assertAlmostEqual(independent, product, places=12)
        correlated = audit.copula_joint_probability(prices, 0.25)
        self.assertGreater(correlated, product)
        self.assertLess(1.0 / correlated, 1.0 / product)
        self.assertEqual(
            correlated,
            audit.copula_joint_probability(prices, 0.25),
        )

    def test_copula_monotone_and_rho_validation(self):
        prices = [0.93, 0.91, 0.90]
        values = [
            audit.copula_joint_probability(prices, rho)
            for rho in (0.0, 0.10, 0.20, 0.30)
        ]
        self.assertTrue(all(a <= b for a, b in zip(values, values[1:])))
        self.assertGreater(values[-1], values[0])
        for bad in (-0.01, 1.0, 1.5, float("nan"), float("inf"), True, "0.2"):
            with self.subTest(rho=bad), self.assertRaises(ValueError):
                audit.validate_rho(bad)

    def test_core_sports_and_rejected_sports(self):
        for sport in audit.CORE_SPORTS:
            self.assertEqual(audit.validate_sport(sport), sport)
            self.assertEqual(audit.validate_sport(f" {sport.lower()} "), sport)
        for bad in ("SOCCER", "TENNIS", "UFC", "soccer", "Tennis", "ufc"):
            with self.subTest(sport=bad), self.assertRaises(ValueError):
                audit.validate_sport(bad)
        with self.assertRaises(ValueError):
            audit.validate_sport("BOXING")

    def test_date_gate_rejects_holdout_and_post_cutoff(self):
        self.assertEqual(audit.validate_date("2026-12-26"), date(2026, 12, 26))
        self.assertEqual(audit.validate_date("2025-11-03"), date(2025, 11, 3))
        for bad in (
            "2026-12-27",
            "2027-01-15",
            "2027-02-25",
            "2027-02-26",
            "2026-1-02",
            "not-a-date",
        ):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.validate_date(bad)
        for bad in (None, 20261226):
            with self.subTest(day=bad), self.assertRaises(ValueError):
                audit.validate_date(bad)

    def test_kalshi_combo_requires_protected_picks(self):
        with self.assertRaises(ValueError):
            audit.validate_ticket(make_ticket(protected_picks=False))
        self.assertTrue(audit.validate_ticket(make_ticket(protected_picks=True)).protected_picks)

    def test_yes_player_prop_requires_prot_suffix(self):
        missing = make_ticket(
            legs=(
                make_leg(player="A", ticker="KXNBA-A-01"),
                make_leg(player="B", ticker="KXNBA-B-01*PROT", ask=0.88),
            )
        )
        with self.assertRaises(ValueError):
            audit.validate_ticket(missing)
        no_leg = make_leg(player="A", side="NO", ticker="KXNBA-A-01", ask=0.88, tier=2)
        self.assertEqual(audit.validate_leg(no_leg).side, "NO")
        game_leg = make_leg(
            player="", leg_type="game_line", side="YES", ticker="KXNBA-GAME-01"
        )
        self.assertEqual(audit.validate_leg(game_leg).leg_type, "game_line")

    def test_dabble_slip_exactly_16_legs(self):
        sixteen = tuple(
            make_leg(
                player=f"P{i}",
                ask=round(0.88 + (i % 5) * 0.01, 4),
                ticker=f"KXNBA-D-{i:02d}*PROT",
            )
            for i in range(16)
        )
        self.assertEqual(
            len(audit.validate_ticket(make_ticket(style="dabble_slip", legs=sixteen)).legs),
            16,
        )
        for count in (15, 17):
            legs = sixteen[:count] if count <= 16 else sixteen + (sixteen[0],)
            with self.subTest(count=count), self.assertRaises(ValueError):
                audit.validate_ticket(make_ticket(style="dabble_slip", legs=legs))

    def test_cross_sport_and_bad_style_rejected(self):
        mixed = make_ticket(
            legs=(
                make_leg(sport="NBA", player="A"),
                make_leg(sport="NFL", player="B", ticker="KXNFL-B-01*PROT"),
            )
        )
        with self.assertRaises(ValueError):
            audit.validate_ticket(mixed)
        with self.assertRaises(ValueError):
            audit.validate_ticket(make_ticket(style="mystery"))
        with self.assertRaises(ValueError):
            audit.validate_ticket(make_ticket(legs=()))

    def test_exposure_replacement_same_tier_not_tighter(self):
        capped = make_leg(player="Capped Star", ask=0.92, tier=1, ticker="KXNBA-C*PROT")
        same_tier = make_leg(
            player="Same Tier Alt", ask=0.91, tier=1, ticker="KXNBA-S*PROT"
        )
        tighter = make_leg(
            player="Tighter Rung", ask=0.80, tier=2, ticker="KXNBA-T*PROT"
        )
        chosen = audit.replace_capped_ceiling(
            [capped, same_tier, tighter],
            sport="NBA",
            tier=1,
            capped_player="Capped Star",
        )
        self.assertEqual(chosen.ladder_tier, 1)
        self.assertEqual(chosen.player, "Same Tier Alt")
        self.assertNotEqual(chosen.player, "Capped Star")
        self.assertTrue(chosen.ticker.endswith("*PROT"))

    def test_exposure_replacement_refuses_tighter_when_no_same_tier(self):
        capped = make_leg(player="Capped Star", ask=0.92, tier=1, ticker="KXNBA-C*PROT")
        tighter = make_leg(player="Tighter Rung", ask=0.80, tier=2, ticker="KXNBA-T*PROT")
        with self.assertRaises(ValueError):
            audit.replace_capped_ceiling(
                [capped, tighter],
                sport="NBA",
                tier=1,
                capped_player="Capped Star",
            )
        with self.assertRaises(ValueError):
            audit.replace_capped_ceiling(
                [capped, tighter],
                sport="NFL",
                tier=1,
                capped_player="Capped Star",
            )

    def test_exposure_changes_selected_ticket_all_six(self):
        for sport in audit.CORE_SPORTS:
            exposure = self.by_sport[sport]["exposure"]
            with self.subTest(sport=sport):
                self.assertEqual(exposure["replacement_tier"], exposure["target_tier"])
                self.assertNotEqual(exposure["replacement_player"], exposure["capped_player"])
                self.assertTrue(exposure["selected_changed"])
                self.assertTrue(exposure["selected_after"].endswith("__CEILING_REPLACED"))
                self.assertTrue(exposure["tighter_rung_available"])
                self.assertGreater(exposure["tighter_rung_tier"], exposure["target_tier"])

    def test_dollar_stake_sizing_profit_loss(self):
        win_ticket = make_ticket(
            legs=(
                make_leg(player="A", ask=0.90, outcome_hit=1),
                make_leg(
                    player="B", ask=0.88, outcome_hit=1, ticker="KXNBA-T-02*PROT"
                ),
            ),
            stake=50.0,
        )
        win = audit.evaluate_ticket(win_ticket, 50.0)
        total_cost = win["ticket_ask"] + win["ticket_fee"]
        self.assertAlmostEqual(win["contracts_from_ticket_stake"], 50.0 / total_cost)
        self.assertAlmostEqual(
            win["sized_pnl_dollars"],
            50.0 * (1.0 - win["ticket_ask"] - win["ticket_fee"]) / total_cost,
        )
        self.assertNotIn("units", win)
        loss_ticket = make_ticket(
            legs=(
                make_leg(player="A", ask=0.90, outcome_hit=0),
                make_leg(
                    player="B", ask=0.88, outcome_hit=1, ticker="KXNBA-T-02*PROT"
                ),
            ),
            stake=50.0,
        )
        loss = audit.evaluate_ticket(loss_ticket, 50.0)
        self.assertEqual(loss["outcome_hit"], 0)
        self.assertAlmostEqual(loss["sized_pnl_dollars"], -50.0, places=10)

    def test_generated_cases_constraints(self):
        self.assertEqual(len(self.rows), 30)
        for sport in audit.CORE_SPORTS:
            sport_rows = [row for row in self.rows if row["sport"] == sport]
            self.assertEqual(len(sport_rows), 5)
            self.assertTrue(any(row["ticket_style"] == "dabble_slip" for row in sport_rows))
            self.assertEqual(
                sum(1 for row in sport_rows if row["ticket_style"] == "kalshi_combo"),
                4,
            )
        for row in self.rows:
            self.assertEqual(row["synthetic_label"], "SYNTHETIC")
            self.assertLessEqual(date.fromisoformat(row["date"]), audit.MAX_SYNTHETIC_DATE)
            self.assertTrue(row["protected_picks"])
            if row["ticket_style"] == "dabble_slip":
                self.assertEqual(row["leg_count"], 16)
            else:
                self.assertGreaterEqual(row["leg_count"], 2)
        tickets = audit.make_tickets()
        self.assertEqual(len(tickets), 30)
        for ticket in tickets:
            audit.validate_ticket(ticket)
            self.assertIn(ticket.sport, audit.CORE_SPORTS)
            for leg in ticket.legs:
                if leg.leg_type == "player_prop" and leg.side == "YES":
                    self.assertTrue(leg.ticker.endswith("*PROT"))
                    self.assertTrue(leg.player.strip())

    def test_sport_parameters_not_pooled(self):
        rhos = [audit.SPORT_CONFIG[sport]["rho"] for sport in audit.CORE_SPORTS]
        self.assertEqual(len(set(rhos)), len(audit.CORE_SPORTS))
        for sport in audit.CORE_SPORTS:
            sport_rows = [row for row in self.rows if row["sport"] == sport]
            self.assertTrue(
                all(row["rho"] == audit.SPORT_CONFIG[sport]["rho"] for row in sport_rows)
            )

    def test_row_profit_fee_formulas(self):
        for row in self.rows:
            fee = 0.07 * row["ticket_ask"] * (1.0 - row["ticket_ask"])
            self.assertAlmostEqual(row["ticket_fee"], fee, places=12)
            self.assertAlmostEqual(
                row["profit_per_contract"],
                row["outcome_hit"] - row["ticket_ask"] - row["ticket_fee"],
                places=12,
            )
            self.assertNotAlmostEqual(
                row["profit_per_contract"],
                row["outcome_hit"] - row["ticket_ask"] - 100.0 * row["ticket_fee"],
                places=3,
            )
            self.assertAlmostEqual(
                row["corr_adjusted_multiplier"],
                1.0 / row["ticket_ask"],
                places=12,
            )

    def test_rankings_and_claim_verdict(self):
        for sport in audit.CORE_SPORTS:
            summary = self.by_sport[sport]
            sport_rows = [row for row in self.rows if row["sport"] == sport]
            for metric, rank_key in (
                ("raw_multiplier", "rank_raw_multiplier"),
                ("corr_adjusted_multiplier", "rank_corr_multiplier"),
                ("after_fee_multiplier_ticket", "rank_after_fee_ticket"),
                ("after_fee_multiplier_legsum", "rank_after_fee_legsum"),
            ):
                expected = audit.rank_by(sport_rows, metric)
                for row in sport_rows:
                    self.assertEqual(row[rank_key], expected[row["ticket_id"]])
            self.assertFalse(summary["ticket_fee_rank_changed"])
            self.assertTrue(summary["raw_vs_corr_rank_changed"])
        self.assertTrue(self.by_sport["NBA"]["legsum_fee_rank_changed"])
        for sport in ("NFL", "NHL", "NCAAB", "NCAAF", "MLB"):
            self.assertFalse(self.by_sport[sport]["legsum_fee_rank_changed"])
        self.assertEqual(self.verdict["verdict"], "REPRODUCED")
        self.assertEqual(self.verdict["claims"]["legsum_changed_sports"], ["NBA"])

    def test_ticket_outcome_requires_all_legs(self):
        all_hit = make_ticket(
            legs=(
                make_leg(player="A", outcome_hit=1),
                make_leg(player="B", outcome_hit=1, ticker="KXNBA-T-02*PROT"),
            )
        )
        one_miss = make_ticket(
            legs=(
                make_leg(player="A", outcome_hit=1),
                make_leg(player="B", outcome_hit=0, ticker="KXNBA-T-02*PROT"),
            )
        )
        self.assertEqual(audit.evaluate_ticket(all_hit, 10.0)["outcome_hit"], 1)
        self.assertEqual(audit.evaluate_ticket(one_miss, 10.0)["outcome_hit"], 0)

    def test_invalid_leg_inputs_rejected(self):
        for bad in (
            make_leg(sport="SOCCER", ticker="KXSOC-01*PROT"),
            make_leg(day="2026-12-27"),
            make_leg(ask=0.0),
            make_leg(ask=1.0),
            make_leg(outcome_hit=2),
            make_leg(tier=5),
            make_leg(side="MAYBE"),
        ):
            with self.subTest(leg=bad), self.assertRaises(ValueError):
                audit.validate_leg(bad)


if __name__ == "__main__":
    unittest.main()
