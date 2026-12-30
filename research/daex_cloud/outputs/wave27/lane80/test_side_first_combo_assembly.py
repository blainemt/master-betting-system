#!/usr/bin/env python3
"""Deterministic tests for Lane 80 synthetic side-first combo assembler."""

from __future__ import annotations

import datetime as dt
import math
import unittest
from dataclasses import replace

import side_first_combo_assembly as asm


def make_leg(**overrides) -> asm.PaperLeg:
    values = {
        "leg_id": "L1",
        "synthetic": "SYNTHETIC",
        "sport": "NBA",
        "date": dt.date(2026, 11, 12),
        "lean": "OVER",
        "side": "YES",
        "alt_position": "lower",
        "is_prop": True,
        "model_p": 0.91,
        "side_ask": 0.86,
        "projected_minutes": 30.0,
        "starter_equivalent": False,
        "status": "ACTIVE",
        "prot_tag": "*PROT",
        "safer_rung_capped": False,
        "safer_rung_player": "",
        "selected_player": "L1",
        "safer_rung_tier": "TIER_1",
        "selected_rung_tier": "TIER_1",
    }
    values.update(overrides)
    return asm.PaperLeg(**values)


def make_ticket(legs=None, **overrides) -> asm.PaperTicket:
    if legs is None:
        legs = (
            make_leg(),
            make_leg(
                leg_id="L2",
                lean="UNDER",
                side="NO",
                alt_position="higher",
                prot_tag=None,
                model_p=0.90,
                side_ask=0.85,
            ),
            make_leg(leg_id="L3", model_p=0.92, side_ask=0.87),
        )
    values = {
        "case_id": "TEST-001",
        "synthetic": "SYNTHETIC",
        "sport": "NBA",
        "ticket_date": dt.date(2026, 11, 12),
        "route": "KALSHI",
        "stake": 25.0,
        "protected_picks_enabled": True,
        "legs": tuple(legs),
        "scenario": "unit_test",
    }
    values.update(overrides)
    return asm.PaperTicket(**values)


def reasons(ticket: asm.PaperTicket) -> list[str]:
    return list(asm.classify_ticket(ticket)["reason_codes"])


class Lane80ComboTests(unittest.TestCase):
    def test_core_sports_exact_and_non_core_rejected(self):
        self.assertEqual(
            asm.CORE_SPORTS,
            ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"),
        )
        for sport in asm.CORE_SPORTS:
            self.assertEqual(asm.validate_sport(sport.lower()), sport)
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                asm.validate_sport(sport)
        result = asm.classify_ticket(make_ticket(sport="SOC"))
        self.assertEqual(result["row_status"], asm.PAPER_REJECT)
        self.assertIn("unsupported_sport", result["reason_codes"])

    def test_generated_counts_overall_by_sport_and_mixed(self):
        tickets = asm.generate_all_tickets()
        self.assertEqual(list(tickets.keys()), list(asm.BUCKETS))
        for sport in asm.CORE_SPORTS:
            self.assertEqual(len(tickets[sport]), 8)
        self.assertEqual(len(tickets[asm.MIXED_BUCKET]), 4)
        all_tickets = [t for b in asm.BUCKETS for t in tickets[b]]
        self.assertEqual(len(all_tickets), 52)
        analysis = asm.analyze_tickets(all_tickets)
        self.assertEqual(analysis["overall"]["total"], 52)
        self.assertEqual(analysis["overall"][asm.PAPER_PASS], 14)
        self.assertEqual(analysis["overall"][asm.PAPER_REJECT], 38)
        for sport in asm.CORE_SPORTS:
            row = analysis["by_sport"][sport]
            self.assertEqual(row["total"], 8)
            self.assertEqual(row[asm.PAPER_PASS], 2)
            self.assertEqual(row[asm.PAPER_REJECT], 6)
        mixed = analysis["mixed_core6"]
        self.assertEqual(mixed["total"], 4)
        self.assertEqual(mixed[asm.PAPER_PASS], 2)
        self.assertEqual(mixed[asm.PAPER_REJECT], 2)

    def test_valid_controls_exist_for_every_sport_and_are_kalshi_and_dabble(self):
        tickets = asm.generate_all_tickets()
        for sport in asm.CORE_SPORTS:
            by_scenario = {t.scenario: t for t in tickets[sport]}
            kalshi = by_scenario["valid_kalshi_pure_3_legs"]
            dabble = by_scenario["valid_dabble_16_legs"]
            self.assertEqual(asm.classify_ticket(kalshi)["row_status"], asm.PAPER_PASS)
            self.assertEqual(kalshi.route, "KALSHI")
            self.assertEqual(asm.classify_ticket(dabble)["row_status"], asm.PAPER_PASS)
            self.assertEqual(dabble.route, "DABBLE")
            self.assertEqual(len(dabble.legs), 16)

    def test_generated_tickets_synthetic_unique_and_dated(self):
        tickets = asm.generate_all_tickets()
        all_tickets = [t for b in asm.BUCKETS for t in tickets[b]]
        self.assertEqual(len({t.case_id for t in all_tickets}), len(all_tickets))
        for ticket in all_tickets:
            self.assertEqual(ticket.synthetic, "SYNTHETIC")
            for leg in ticket.legs:
                self.assertEqual(leg.synthetic, "SYNTHETIC")
                if ticket.scenario not in ("holdout_date_dec29", "date_dec27"):
                    self.assertLessEqual(leg.date, dt.date(2026, 12, 26))

    def test_against_lean_directions_rejected(self):
        valid_over = make_leg(lean="OVER", side="YES", alt_position="lower")
        valid_under = make_leg(
            leg_id="L2", lean="UNDER", side="NO", alt_position="higher", prot_tag=None
        )
        self.assertEqual(
            asm.classify_ticket(make_ticket(legs=(valid_over,), sport="NBA", route="KALSHI"))[
                "row_status"
            ],
            asm.PAPER_PASS,
        )
        self.assertEqual(
            asm.classify_ticket(make_ticket(legs=(valid_under,), sport="NBA", route="KALSHI"))[
                "row_status"
            ],
            asm.PAPER_PASS,
        )
        bad_cases = [
            make_leg(lean="OVER", side="NO", alt_position="lower", prot_tag=None),
            make_leg(lean="OVER", side="YES", alt_position="higher"),
            make_leg(lean="UNDER", side="NO", alt_position="lower", prot_tag=None),
            make_leg(lean="UNDER", side="YES", alt_position="higher"),
        ]
        for bad_leg in bad_cases:
            with self.subTest(leg=bad_leg):
                result = asm.classify_ticket(
                    make_ticket(legs=(bad_leg,), sport="NBA", route="KALSHI")
                )
                self.assertEqual(result["row_status"], asm.PAPER_REJECT)
                self.assertIn("against_lean", result["reason_codes"])
        generated = asm.generate_all_tickets()
        generated_against = [
            t for b in asm.BUCKETS for t in generated[b]
            if t.scenario in ("against_lean_side_over", "against_lean_alt_over", "against_lean_under", "mixed_against_lean_leg")
        ]
        self.assertGreater(len(generated_against), 0)
        for ticket in generated_against:
            self.assertIn("against_lean", reasons(ticket))

    def test_model_p_missing_invalid_below_min_and_below_ask(self):
        base = make_leg()
        cases = [
            (replace(base, model_p=None), "model_p_missing"),
            (replace(base, model_p=""), "model_p_missing"),
            (replace(base, model_p=0.8499, side_ask=0.80), "model_p_below_0.85"),
            (replace(base, model_p=0.90, side_ask=0.92), "model_p_below_ask"),
            (replace(base, model_p=float("nan")), "model_p_invalid"),
            (replace(base, model_p=math.inf), "model_p_invalid"),
            (replace(base, model_p=True), "model_p_invalid"),
            (replace(base, model_p="abc"), "model_p_invalid"),
        ]
        for leg, reason in cases:
            with self.subTest(reason=reason, leg=leg):
                result = asm.classify_ticket(
                    make_ticket(legs=(leg,), sport="NBA", route="KALSHI")
                )
                self.assertEqual(result["row_status"], asm.PAPER_REJECT)
                self.assertIn(reason, result["reason_codes"])
        boundary = replace(base, model_p=0.85, side_ask=0.85)
        self.assertEqual(
            asm.classify_ticket(make_ticket(legs=(boundary,), sport="NBA", route="KALSHI"))[
                "row_status"
            ],
            asm.PAPER_PASS,
        )
        string_boundary = replace(base, model_p="0.9000", side_ask="0.85")
        self.assertEqual(
            asm.classify_ticket(
                make_ticket(legs=(string_boundary,), sport="NBA", route="KALSHI")
            )["row_status"],
            asm.PAPER_PASS,
        )

    def test_prop_role_minutes_or_starter_equivalent(self):
        base = make_leg()
        low = replace(base, is_prop=True, starter_equivalent=False, projected_minutes=24.9)
        result = asm.classify_ticket(make_ticket(legs=(low,), sport="NBA", route="KALSHI"))
        self.assertIn("prop_minutes_below_25", result["reason_codes"])

        exactly_25 = replace(base, projected_minutes=25.0, starter_equivalent=False)
        self.assertEqual(
            asm.classify_ticket(
                make_ticket(legs=(exactly_25,), sport="NBA", route="KALSHI")
            )["row_status"],
            asm.PAPER_PASS,
        )

        missing = replace(base, projected_minutes=None, starter_equivalent=False)
        self.assertIn(
            "prop_minutes_missing",
            asm.classify_ticket(make_ticket(legs=(missing,), sport="NBA", route="KALSHI"))[
                "reason_codes"
            ],
        )

        starter = replace(base, projected_minutes=12.0, starter_equivalent=True)
        self.assertEqual(
            asm.classify_ticket(
                make_ticket(legs=(starter,), sport="NBA", route="KALSHI")
            )["row_status"],
            asm.PAPER_PASS,
        )
        starter_no_minutes = replace(base, projected_minutes=None, starter_equivalent=True)
        self.assertEqual(
            asm.classify_ticket(
                make_ticket(legs=(starter_no_minutes,), sport="NBA", route="KALSHI")
            )["row_status"],
            asm.PAPER_PASS,
        )

        non_prop = replace(
            base, is_prop=False, projected_minutes=10.0, starter_equivalent=False, prot_tag=None
        )
        self.assertEqual(
            asm.classify_ticket(
                make_ticket(legs=(non_prop,), sport="NBA", route="KALSHI")
            )["row_status"],
            asm.PAPER_PASS,
        )

    def test_banned_player_statuses_rejected(self):
        base = make_leg()
        banned = (
            "OUT",
            "Doubtful",
            "QUESTIONABLE",
            "GTD",
            "DTD",
            "just-traded",
            "Just Traded",
            "out",
        )
        for status in banned:
            with self.subTest(status=status):
                leg = replace(base, status=status)
                result = asm.classify_ticket(
                    make_ticket(legs=(leg,), sport="NBA", route="KALSHI")
                )
                self.assertEqual(result["row_status"], asm.PAPER_REJECT)
                self.assertIn("player_status_banned", result["reason_codes"])
        for status in ("ACTIVE", "PROBABLE", "Available"):
            with self.subTest(status=status):
                leg = replace(base, status=status)
                self.assertEqual(
                    asm.classify_ticket(
                        make_ticket(legs=(leg,), sport="NBA", route="KALSHI")
                    )["row_status"],
                    asm.PAPER_PASS,
                )
        missing = replace(base, status=None)
        self.assertIn(
            "status_missing",
            asm.classify_ticket(make_ticket(legs=(missing,), sport="NBA", route="KALSHI"))[
                "reason_codes"
            ],
        )

    def test_exact_prot_required_on_yes_player_prop(self):
        base = make_leg(side="YES", is_prop=True)
        for tag in (None, ""):
            result = asm.classify_ticket(
                make_ticket(legs=(replace(base, prot_tag=tag),), sport="NBA", route="KALSHI")
            )
            self.assertIn("prot_missing", result["reason_codes"])
        for tag in ("*prot", "PROT", "*PROT ", " *PROT", 123):
            result = asm.classify_ticket(
                make_ticket(legs=(replace(base, prot_tag=tag),), sport="NBA", route="KALSHI")
            )
            self.assertIn("prot_not_exact", result["reason_codes"])
        self.assertEqual(
            asm.classify_ticket(
                make_ticket(legs=(replace(base, prot_tag="*PROT"),), sport="NBA", route="KALSHI")
            )["row_status"],
            asm.PAPER_PASS,
        )
        no_prop = replace(
            base, side="NO", lean="UNDER", alt_position="higher", prot_tag=None
        )
        self.assertEqual(
            asm.classify_ticket(
                make_ticket(legs=(no_prop,), sport="NBA", route="KALSHI")
            )["row_status"],
            asm.PAPER_PASS,
        )
        non_prop_yes = replace(base, is_prop=False, prot_tag=None)
        self.assertEqual(
            asm.classify_ticket(
                make_ticket(legs=(non_prop_yes,), sport="NBA", route="KALSHI")
            )["row_status"],
            asm.PAPER_PASS,
        )

    def test_stake_rejections_and_valid_dollar_stakes(self):
        cases = [
            (math.nan, "stake_nan_inf"),
            ("NaN", "stake_nan_inf"),
            (math.inf, "stake_nan_inf"),
            ("inf", "stake_nan_inf"),
            (0, "stake_non_positive"),
            (-5, "stake_non_positive"),
            (True, "stake_bool"),
            (False, "stake_bool"),
            (None, "stake_missing"),
            ("", "stake_missing"),
            ("abc", "stake_non_numeric"),
            ("$5", "stake_non_numeric"),
        ]
        for stake, reason in cases:
            with self.subTest(stake=stake):
                result = asm.classify_ticket(make_ticket(stake=stake))
                self.assertEqual(result["row_status"], asm.PAPER_REJECT)
                self.assertIn(reason, result["reason_codes"])
        for stake in (0.01, 1, 25.0, "25.00", " 10 "):
            with self.subTest(stake=stake):
                result = asm.classify_ticket(make_ticket(stake=stake))
                self.assertEqual(result["row_status"], asm.PAPER_PASS)

    def test_dabble_requires_exactly_16_legs(self):
        tickets = asm.generate_all_tickets()
        dabble = next(t for t in tickets["NBA"] if t.scenario == "valid_dabble_16_legs")
        self.assertEqual(asm.classify_ticket(dabble)["row_status"], asm.PAPER_PASS)
        base_legs = tuple(
            make_leg(
                leg_id=f"L{i}",
                lean="OVER" if i % 2 else "UNDER",
                side="YES" if i % 2 else "NO",
                alt_position="lower" if i % 2 else "higher",
                prot_tag="*PROT" if i % 2 else None,
            )
            for i in range(1, 18)
        )
        for count in (15, 17, 0):
            with self.subTest(count=count):
                ticket = make_ticket(
                    legs=base_legs[:count], route="DABBLE", sport="NBA"
                )
                result = asm.classify_ticket(ticket)
                self.assertEqual(result["row_status"], asm.PAPER_REJECT)
                self.assertIn("dabble_legs_not_16", result["reason_codes"])
        sixteen = make_ticket(legs=base_legs[:16], route="DABBLE", sport="NBA")
        self.assertEqual(asm.classify_ticket(sixteen)["row_status"], asm.PAPER_PASS)

    def test_protected_picks_must_stay_enabled(self):
        for route in ("KALSHI", "DABBLE"):
            with self.subTest(route=route):
                if route == "DABBLE":
                    base = next(
                        t for t in asm.generate_all_tickets()["NBA"]
                        if t.scenario == "valid_dabble_16_legs"
                    )
                    ticket = replace(base, protected_picks_enabled=False)
                else:
                    ticket = make_ticket(protected_picks_enabled=False)
                result = asm.classify_ticket(ticket)
                self.assertEqual(result["row_status"], asm.PAPER_REJECT)
                self.assertIn("protected_picks_disabled", result["reason_codes"])

    def test_mixed_core6_kalshi_and_sport_isolation(self):
        tickets = asm.generate_all_tickets()
        mixed = tickets[asm.MIXED_BUCKET]
        by_scenario = {t.scenario: t for t in mixed}
        self.assertEqual(
            asm.classify_ticket(by_scenario["mixed_kalshi_six_sports_clean"])["row_status"],
            asm.PAPER_PASS,
        )
        self.assertEqual(
            asm.classify_ticket(by_scenario["mixed_kalshi_three_sports_clean"])["row_status"],
            asm.PAPER_PASS,
        )
        self.assertIn(
            "unsupported_sport",
            asm.classify_ticket(by_scenario["mixed_noncore_leg_tennis"])["reason_codes"],
        )
        self.assertIn(
            "against_lean",
            asm.classify_ticket(by_scenario["mixed_against_lean_leg"])["reason_codes"],
        )
        # One-sport mixed ticket rejected and mixed Dabble route rejected.
        nba_legs = tickets["NBA"][0].legs
        one_sport = make_ticket(sport=asm.MIXED_BUCKET, legs=nba_legs, route="KALSHI")
        self.assertIn(
            "mixed_requires_multiple_core_sports",
            asm.classify_ticket(one_sport)["reason_codes"],
        )
        mixed_dabble = make_ticket(sport=asm.MIXED_BUCKET, legs=nba_legs[:3], route="DABBLE")
        self.assertIn(
            "mixed_sport_requires_kalshi",
            asm.classify_ticket(mixed_dabble)["reason_codes"],
        )
        # Pure ticket with another core sport's leg rejects sport_mismatch.
        nfl_leg = asm._valid_leg("NFL", "X1", dt.date(2026, 11, 8), 1)
        cross = make_ticket(sport="NBA", legs=(nfl_leg,), route="KALSHI")
        self.assertIn("sport_mismatch", asm.classify_ticket(cross)["reason_codes"])

    def test_dates_dec27_and_holdout_rejected(self):
        base = make_ticket(legs=(make_leg(),), sport="NBA", route="KALSHI")
        dec27 = dt.date(2026, 12, 27)
        ticket = replace(
            base,
            ticket_date=dec27,
            legs=(replace(base.legs[0], date=dec27),),
        )
        result = asm.classify_ticket(ticket)
        self.assertEqual(result["row_status"], asm.PAPER_REJECT)
        self.assertIn("date_on_or_after_2026_12_27", result["reason_codes"])
        for day in ("2026-12-28", "2026-12-29", "2027-01-15", "2027-02-25"):
            d = dt.date.fromisoformat(day)
            ticket = replace(
                base,
                ticket_date=d,
                legs=(replace(base.legs[0], date=d),),
            )
            result = asm.classify_ticket(ticket)
            self.assertIn("date_on_or_after_2026_12_27", result["reason_codes"])
            self.assertIn("prohibited_holdout_date", result["reason_codes"])
        dec26 = dt.date(2026, 12, 26)
        ticket = replace(
            base,
            ticket_date=dec26,
            legs=(replace(base.legs[0], date=dec26),),
        )
        self.assertEqual(asm.classify_ticket(ticket)["row_status"], asm.PAPER_PASS)

    def test_capped_safer_rung_switch_rule(self):
        base = make_leg()
        switched = replace(
            base,
            safer_rung_capped=True,
            safer_rung_player="P-SAFE",
            selected_player="P-ALT",
            safer_rung_tier="TIER_1",
            selected_rung_tier="TIER_1",
        )
        self.assertEqual(
            asm.classify_ticket(make_ticket(legs=(switched,), sport="NBA", route="KALSHI"))[
                "row_status"
            ],
            asm.PAPER_PASS,
        )
        same = replace(switched, selected_player="P-SAFE")
        self.assertIn(
            "capped_safer_rung_same_player",
            asm.classify_ticket(make_ticket(legs=(same,), sport="NBA", route="KALSHI"))[
                "reason_codes"
            ],
        )
        tighter = replace(switched, selected_rung_tier="TIER_2")
        self.assertIn(
            "dropped_to_tighter_rung",
            asm.classify_ticket(make_ticket(legs=(tighter,), sport="NBA", route="KALSHI"))[
                "reason_codes"
            ],
        )
        safer_tier = replace(
            switched, safer_rung_tier="TIER_2", selected_rung_tier="TIER_1"
        )
        self.assertIn(
            "capped_safer_rung_tier_changed",
            asm.classify_ticket(
                make_ticket(legs=(safer_tier,), sport="NBA", route="KALSHI")
            )["reason_codes"],
        )
        not_capped = replace(switched, safer_rung_capped=False, selected_player="P-SAFE")
        self.assertEqual(
            asm.classify_ticket(make_ticket(legs=(not_capped,), sport="NBA", route="KALSHI"))[
                "row_status"
            ],
            asm.PAPER_PASS,
        )

    def test_generated_grid_covers_all_scenarios_and_required_reasons(self):
        tickets = asm.generate_all_tickets()
        all_tickets = [t for b in asm.BUCKETS for t in tickets[b]]
        scenarios = {t.scenario for t in all_tickets}
        for scenario in asm.REJECT_SCENARIOS:
            self.assertIn(scenario, scenarios)
        analysis = asm.analyze_tickets(all_tickets)
        present = set(analysis["reason_counts"])
        required = {
            "against_lean",
            "model_p_missing",
            "model_p_below_0.85",
            "model_p_below_ask",
            "model_p_invalid",
            "prop_minutes_below_25",
            "prop_minutes_missing",
            "player_status_banned",
            "prot_missing",
            "prot_not_exact",
            "stake_non_positive",
            "stake_bool",
            "stake_missing",
            "stake_non_numeric",
            "stake_nan_inf",
            "dabble_legs_not_16",
            "protected_picks_disabled",
            "capped_safer_rung_same_player",
            "dropped_to_tighter_rung",
            "date_on_or_after_2026_12_27",
            "prohibited_holdout_date",
            "unsupported_sport",
            "sport_mismatch",
        }
        self.assertTrue(required.issubset(present), required - present)

    def test_all_generated_reject_scenarios_are_rejected(self):
        tickets = asm.generate_all_tickets()
        pass_scenarios = {
            "valid_kalshi_pure_3_legs",
            "valid_dabble_16_legs",
            "mixed_kalshi_six_sports_clean",
            "mixed_kalshi_three_sports_clean",
        }
        for bucket in asm.BUCKETS:
            for ticket in tickets[bucket]:
                result = asm.classify_ticket(ticket)
                if ticket.scenario in pass_scenarios:
                    self.assertEqual(result["row_status"], asm.PAPER_PASS, ticket)
                    self.assertEqual(result["rejection_reasons"], "")
                else:
                    self.assertEqual(result["row_status"], asm.PAPER_REJECT, ticket)
                    self.assertTrue(result["reason_codes"])
                    self.assertTrue(result["rejection_reasons"])

    def test_case_rows_cover_every_ticket_and_fields(self):
        tickets = asm.generate_all_tickets()
        all_tickets = [t for b in asm.BUCKETS for t in tickets[b]]
        rows = asm.case_rows(all_tickets)
        self.assertEqual(len(rows), 52)
        self.assertEqual(list(rows[0].keys()), asm.csv_fields())
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertIn(row["row_status"], asm.ROW_STATUSES)
            self.assertEqual(
                row["row_status"] == asm.PAPER_PASS,
                row["rejection_reasons"] == "",
            )
            self.assertTrue(row["legs_summary"])

    def test_report_contains_required_behavior_statements(self):
        tickets = asm.generate_all_tickets()
        all_tickets = [t for b in asm.BUCKETS for t in tickets[b]]
        analysis = asm.analyze_tickets(all_tickets)
        report = asm.build_report(analysis)
        self.assertIn("**All legs, paper tickets, and every metric in this report are SYNTHETIC.**", report)
        self.assertIn("No live placement path exists", report)
        self.assertIn("cannot establish a real out-of-sample edge", report)
        self.assertIn("Against-lean legs excluded: YES", report)
        self.assertIn("Dabble 16-leg behavior: exactly 16 legs pass; any other Dabble leg count rejects", report)
        self.assertIn("MIXED_CORE6", report)
        self.assertIn("reported separately and never added to another sport's counts", report)
        self.assertIn("0.85", report)
        self.assertIn("model_p >= side_ask", report)
        self.assertIn("projected minutes >= 25 or starter equivalent", report)
        self.assertIn("*PROT", report)
        self.assertIn("Protected Picks", report)
        self.assertIn("Stakes are positive finite numeric dollars", report)
        self.assertIn("shelved slow-price idea is skipped", report.lower())
        self.assertIn("2026-12-27", report)
        self.assertIn("holdout", report.lower())
        self.assertIn("75%+ main-line accuracy", report)
        self.assertIn("near-perfect alt-line claim", report)
        self.assertIn("not measured here", report)
        for sport in asm.CORE_SPORTS:
            self.assertIn(f"| {sport} |", report)

    def test_no_live_placement_path_and_no_earlier_lane_imports(self):
        self.assertEqual(asm.PLACEMENT_MODE, "PAPER_ONLY")
        self.assertIs(asm.LIVE_PLACEMENT_PATH, False)
        self.assertIs(asm.live_placement_path_exists(), False)
        for forbidden in ("place_bet", "place_order", "submit_order", "execute_order"):
            self.assertFalse(hasattr(asm, forbidden))
        with open(asm.__file__, encoding="utf-8") as handle:
            source = handle.read()
        for earlier in (
            "audit_lane74",
            "audit_lane71",
            "audit_lane68",
            "placement_path_timing",
            "placement_guard_regression",
            "calibration_tail",
        ):
            self.assertNotIn(f"import {earlier}", source)
            self.assertNotIn(f"from {earlier}", source)
        for module_name in ("socket", "urllib", "requests", "sqlite3", "subprocess"):
            self.assertNotIn(f"import {module_name}", source)
            self.assertNotIn(f"from {module_name}", source)

    def test_deterministic_generation_twice_identical(self):
        first = asm.generate_all_tickets()
        second = asm.generate_all_tickets()
        self.assertEqual(first, second)

    def test_analysis_does_not_pool_sport_or_mixed_buckets(self):
        tickets = asm.generate_all_tickets()
        nba_only = asm.analyze_tickets(tickets["NBA"])
        self.assertEqual(nba_only["by_sport"]["NBA"]["total"], 8)
        self.assertEqual(nba_only["by_sport"]["NFL"]["total"], 0)
        mixed_with_nba = asm.analyze_tickets(
            list(tickets["NBA"]) + list(tickets[asm.MIXED_BUCKET])
        )
        self.assertEqual(mixed_with_nba["by_sport"]["NBA"], nba_only["by_sport"]["NBA"])
        self.assertEqual(mixed_with_nba["mixed_core6"]["total"], 4)

    def test_multiple_reasons_collected_and_deduplicated(self):
        leg = make_leg(
            lean="OVER",
            side="NO",
            alt_position="lower",
            prot_tag=None,
            status="OUT",
            model_p=None,
        )
        ticket = make_ticket(legs=(leg,), sport="NBA", route="KALSHI", stake=0, protected_picks_enabled=False)
        result = asm.classify_ticket(ticket)
        self.assertIn("against_lean", result["reason_codes"])
        self.assertIn("player_status_banned", result["reason_codes"])
        self.assertIn("model_p_missing", result["reason_codes"])
        self.assertIn("stake_non_positive", result["reason_codes"])
        self.assertIn("protected_picks_disabled", result["reason_codes"])
        self.assertEqual(len(result["reason_codes"]), len(set(result["reason_codes"])))

    def test_all_generated_pass_tickets_independently_obey_rules(self):
        tickets = asm.generate_all_tickets()
        for bucket in asm.BUCKETS:
            for ticket in tickets[bucket]:
                if asm.classify_ticket(ticket)["row_status"] != asm.PAPER_PASS:
                    continue
                self.assertLessEqual(ticket.ticket_date, dt.date(2026, 12, 26))
                self.assertTrue(ticket.protected_picks_enabled is True)
                self.assertTrue(ticket.stake > 0 and math.isfinite(ticket.stake))
                if ticket.route == "DABBLE":
                    self.assertEqual(len(ticket.legs), 16)
                for leg in ticket.legs:
                    self.assertTrue(
                        (leg.lean == "OVER" and leg.side == "YES" and leg.alt_position == "lower")
                        or (leg.lean == "UNDER" and leg.side == "NO" and leg.alt_position == "higher")
                    )
                    self.assertGreaterEqual(leg.model_p, 0.85)
                    self.assertGreaterEqual(leg.model_p, leg.side_ask)
                    self.assertLessEqual(leg.date, dt.date(2026, 12, 26))
                    if leg.is_prop:
                        self.assertTrue(
                            leg.starter_equivalent is True
                            or (leg.projected_minutes is not None and leg.projected_minutes >= 25)
                        )
                        if leg.side == "YES":
                            self.assertEqual(leg.prot_tag, "*PROT")


if __name__ == "__main__":
    unittest.main()
