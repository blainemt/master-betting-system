#!/usr/bin/env python3
"""Deterministic tests for the Lane 82 independent synthetic audit."""

from __future__ import annotations

import copy
import datetime as dt
import math
import unittest
from dataclasses import replace

import audit_lane80 as audit


def make_leg(**overrides) -> audit.AuditLeg:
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
        "capped_safer_rung": False,
        "safer_rung_player": "",
        "selected_player": "L1",
        "safer_rung_tier": "TIER_1",
        "selected_rung_tier": "TIER_1",
    }
    values.update(overrides)
    return audit.AuditLeg(**values)


def make_ticket(legs=None, **overrides) -> audit.AuditTicket:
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
        "case_id": "AUDIT-TEST-001",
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
    return audit.AuditTicket(**values)


def reasons(ticket: audit.AuditTicket) -> list[str]:
    return list(audit.classify_ticket(ticket)["reason_codes"])


def one_leg_ticket(leg: audit.AuditLeg) -> audit.AuditTicket:
    return make_ticket(legs=(leg,), sport="NBA", route="KALSHI")


class Lane82AuditTests(unittest.TestCase):
    def test_core_six_only_and_non_core_rejected(self):
        self.assertEqual(
            audit.CORE_SPORTS,
            ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"),
        )
        for sport in audit.CORE_SPORTS:
            self.assertEqual(audit.validate_sport(sport.lower()), sport)
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                audit.validate_sport(sport)
        for sport in ("SOC", "TENNIS", "UFC"):
            with self.subTest(sport=sport):
                result = audit.classify_ticket(make_ticket(sport=sport))
                self.assertEqual(result["row_status"], audit.PAPER_REJECT)
                self.assertIn("unsupported_sport", result["reason_codes"])

    def test_generated_grid_reproduces_reported_counts(self):
        tickets = audit.generate_all_tickets()
        self.assertEqual(list(tickets.keys()), list(audit.BUCKETS))
        all_tickets = [t for b in audit.BUCKETS for t in tickets[b]]
        self.assertEqual(len(all_tickets), 52)
        for sport in audit.CORE_SPORTS:
            self.assertEqual(len(tickets[sport]), 8)
        self.assertEqual(len(tickets[audit.MIXED_BUCKET]), 4)
        analysis = audit.analyze_tickets(all_tickets)
        self.assertEqual(analysis["overall"]["total"], 52)
        self.assertEqual(analysis["overall"][audit.PAPER_PASS], 14)
        self.assertEqual(analysis["overall"][audit.PAPER_REJECT], 38)
        for sport in audit.CORE_SPORTS:
            row = analysis["by_sport"][sport]
            self.assertEqual(row["total"], 8)
            self.assertEqual(row[audit.PAPER_PASS], 2)
            self.assertEqual(row[audit.PAPER_REJECT], 6)
        mixed = analysis["mixed_core6"]
        self.assertEqual(mixed["total"], 4)
        self.assertEqual(mixed[audit.PAPER_PASS], 2)
        self.assertEqual(mixed[audit.PAPER_REJECT], 2)
        self.assertEqual(audit.audit_verdict(analysis), "REPRODUCED")

    def test_deterministic_generation(self):
        first = audit.generate_all_tickets()
        second = audit.generate_all_tickets()
        self.assertEqual(first, second)
        all_tickets = [t for b in audit.BUCKETS for t in first[b]]
        self.assertEqual(len({t.case_id for t in all_tickets}), len(all_tickets))
        for ticket in all_tickets:
            self.assertEqual(ticket.synthetic, "SYNTHETIC")
            for leg in ticket.legs:
                self.assertEqual(leg.synthetic, "SYNTHETIC")

    def test_side_first_directions(self):
        valid_over = make_leg(lean="OVER", side="YES", alt_position="lower")
        valid_under = make_leg(
            leg_id="L2",
            lean="UNDER",
            side="NO",
            alt_position="higher",
            prot_tag=None,
        )
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(valid_over))["row_status"],
            audit.PAPER_PASS,
        )
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(valid_under))["row_status"],
            audit.PAPER_PASS,
        )
        bad_cases = [
            make_leg(lean="OVER", side="NO", alt_position="lower", prot_tag=None),
            make_leg(lean="OVER", side="YES", alt_position="higher"),
            make_leg(lean="UNDER", side="NO", alt_position="lower", prot_tag=None),
            make_leg(lean="UNDER", side="YES", alt_position="higher"),
            make_leg(lean="OVER", side="NO", alt_position="higher", prot_tag=None),
        ]
        for bad_leg in bad_cases:
            with self.subTest(leg=bad_leg):
                result = audit.classify_ticket(one_leg_ticket(bad_leg))
                self.assertEqual(result["row_status"], audit.PAPER_REJECT)
                self.assertIn("against_lean", result["reason_codes"])
        generated = audit.generate_all_tickets()
        against = [
            t for b in audit.BUCKETS for t in generated[b]
            if t.scenario in (
                "against_lean_side_over",
                "against_lean_alt_over",
                "against_lean_under",
                "mixed_against_lean_leg",
            )
        ]
        self.assertGreaterEqual(len(against), 4)
        self.assertEqual(
            {t.scenario for t in against},
            {
                "against_lean_side_over",
                "against_lean_alt_over",
                "against_lean_under",
                "mixed_against_lean_leg",
            },
        )
        for ticket in against:
            self.assertIn("against_lean", reasons(ticket))

    def test_model_p_gate(self):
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
            (replace(base, model_p=1.2), "model_p_invalid"),
            (replace(base, side_ask=None), "side_ask_missing"),
            (replace(base, side_ask="bad"), "side_ask_invalid"),
        ]
        for leg, reason in cases:
            with self.subTest(reason=reason, leg=leg):
                result = audit.classify_ticket(one_leg_ticket(leg))
                self.assertEqual(result["row_status"], audit.PAPER_REJECT)
                self.assertIn(reason, result["reason_codes"])
        boundary = replace(base, model_p=0.85, side_ask=0.85)
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(boundary))["row_status"],
            audit.PAPER_PASS,
        )
        string_values = replace(base, model_p="0.9000", side_ask="0.85")
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(string_values))["row_status"],
            audit.PAPER_PASS,
        )
        ask_missing = replace(base, model_p=None, side_ask=None)
        self.assertIn("model_p_missing", reasons(one_leg_ticket(ask_missing)))
        self.assertIn("side_ask_missing", reasons(one_leg_ticket(ask_missing)))

    def test_prop_role_minutes_and_starter_equivalence(self):
        base = make_leg()
        low = replace(base, starter_equivalent=False, projected_minutes=24.9)
        self.assertIn("prop_minutes_below_25", reasons(one_leg_ticket(low)))
        exactly_25 = replace(base, starter_equivalent=False, projected_minutes=25.0)
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(exactly_25))["row_status"],
            audit.PAPER_PASS,
        )
        for minutes in (None, ""):
            missing = replace(base, starter_equivalent=False, projected_minutes=minutes)
            self.assertIn("prop_minutes_missing", reasons(one_leg_ticket(missing)))
        invalid = replace(base, starter_equivalent=False, projected_minutes="many")
        self.assertIn("prop_minutes_invalid", reasons(one_leg_ticket(invalid)))
        for minutes in (12.0, None):
            starter = replace(
                base, starter_equivalent=True, projected_minutes=minutes
            )
            self.assertEqual(
                audit.classify_ticket(one_leg_ticket(starter))["row_status"],
                audit.PAPER_PASS,
            )
        non_prop = replace(
            base,
            is_prop=False,
            projected_minutes=10.0,
            starter_equivalent=False,
            prot_tag=None,
        )
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(non_prop))["row_status"],
            audit.PAPER_PASS,
        )

    def test_banned_statuses(self):
        base = make_leg()
        banned = (
            "OUT",
            "out",
            "Doubtful",
            "QUESTIONABLE",
            "GTD",
            "DTD",
            "just-traded",
            "Just Traded",
            "JUST_TRADED",
        )
        for status in banned:
            with self.subTest(status=status):
                result = audit.classify_ticket(
                    one_leg_ticket(replace(base, status=status))
                )
                self.assertEqual(result["row_status"], audit.PAPER_REJECT)
                self.assertIn("player_status_banned", result["reason_codes"])
        for status in ("ACTIVE", "PROBABLE", "Available"):
            with self.subTest(status=status):
                result = audit.classify_ticket(
                    one_leg_ticket(replace(base, status=status))
                )
                self.assertEqual(result["row_status"], audit.PAPER_PASS)
        for status in (None, ""):
            self.assertIn(
                "status_missing",
                reasons(one_leg_ticket(replace(base, status=status))),
            )

    def test_exact_prot_on_yes_player_props(self):
        base = make_leg(side="YES", is_prop=True, prot_tag="*PROT")
        for tag in (None, ""):
            self.assertIn(
                "prot_missing", reasons(one_leg_ticket(replace(base, prot_tag=tag)))
            )
        for tag in ("*prot", "PROT", "*PROT ", " *PROT", 123, "**PROT"):
            self.assertIn(
                "prot_not_exact",
                reasons(one_leg_ticket(replace(base, prot_tag=tag))),
            )
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(base))["row_status"],
            audit.PAPER_PASS,
        )
        no_prop = replace(
            base,
            side="NO",
            lean="UNDER",
            alt_position="higher",
            prot_tag=None,
        )
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(no_prop))["row_status"],
            audit.PAPER_PASS,
        )
        non_prop_yes = replace(base, is_prop=False, prot_tag=None)
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(non_prop_yes))["row_status"],
            audit.PAPER_PASS,
        )

    def test_stake_dollar_gate(self):
        cases = [
            (math.nan, "stake_nan_inf"),
            ("NaN", "stake_nan_inf"),
            (math.inf, "stake_nan_inf"),
            ("inf", "stake_nan_inf"),
            (0, "stake_non_positive"),
            (-5, "stake_non_positive"),
            ("0", "stake_non_positive"),
            (True, "stake_bool"),
            (False, "stake_bool"),
            (None, "stake_missing"),
            ("", "stake_missing"),
            ("abc", "stake_non_numeric"),
            ("$5", "stake_non_numeric"),
        ]
        for stake, reason in cases:
            with self.subTest(stake=stake):
                result = audit.classify_ticket(make_ticket(stake=stake))
                self.assertEqual(result["row_status"], audit.PAPER_REJECT)
                self.assertIn(reason, result["reason_codes"])
        for stake in (0.01, 1, 25.0, "25.00", " 10 "):
            with self.subTest(stake=stake):
                result = audit.classify_ticket(make_ticket(stake=stake))
                self.assertEqual(result["row_status"], audit.PAPER_PASS)

    def test_dabble_exactly_16_legs(self):
        tickets = audit.generate_all_tickets()
        for sport in audit.CORE_SPORTS:
            dabble = next(
                t for t in tickets[sport] if t.scenario == "valid_dabble_16_legs"
            )
            self.assertEqual(len(dabble.legs), 16)
            self.assertEqual(
                audit.classify_ticket(dabble)["row_status"], audit.PAPER_PASS
            )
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
                result = audit.classify_ticket(ticket)
                self.assertEqual(result["row_status"], audit.PAPER_REJECT)
                self.assertIn("dabble_legs_not_16", result["reason_codes"])
        sixteen = make_ticket(legs=base_legs[:16], route="DABBLE", sport="NBA")
        self.assertEqual(
            audit.classify_ticket(sixteen)["row_status"], audit.PAPER_PASS
        )

    def test_protected_picks_must_stay_enabled(self):
        for route in ("KALSHI", "DABBLE"):
            with self.subTest(route=route):
                if route == "DABBLE":
                    base = next(
                        t for t in audit.generate_all_tickets()["NBA"]
                        if t.scenario == "valid_dabble_16_legs"
                    )
                    ticket = replace(base, protected_picks_enabled=False)
                else:
                    ticket = make_ticket(protected_picks_enabled=False)
                result = audit.classify_ticket(ticket)
                self.assertEqual(result["row_status"], audit.PAPER_REJECT)
                self.assertIn("protected_picks_disabled", result["reason_codes"])

    def test_mixed_core6_kalshi_and_sport_isolation(self):
        tickets = audit.generate_all_tickets()
        mixed = tickets[audit.MIXED_BUCKET]
        by_scenario = {t.scenario: t for t in mixed}
        for scenario in (
            "mixed_kalshi_six_sports_clean",
            "mixed_kalshi_three_sports_clean",
        ):
            self.assertEqual(
                audit.classify_ticket(by_scenario[scenario])["row_status"],
                audit.PAPER_PASS,
            )
        self.assertIn(
            "unsupported_sport",
            audit.classify_ticket(by_scenario["mixed_noncore_leg_tennis"])[
                "reason_codes"
            ],
        )
        self.assertIn(
            "against_lean",
            audit.classify_ticket(by_scenario["mixed_against_lean_leg"])[
                "reason_codes"
            ],
        )
        nba_legs = tickets["NBA"][0].legs
        one_sport = make_ticket(
            sport=audit.MIXED_BUCKET, legs=nba_legs, route="KALSHI"
        )
        self.assertIn(
            "mixed_requires_multiple_core_sports",
            audit.classify_ticket(one_sport)["reason_codes"],
        )
        mixed_dabble = make_ticket(
            sport=audit.MIXED_BUCKET, legs=nba_legs[:3], route="DABBLE"
        )
        self.assertIn(
            "mixed_sport_requires_kalshi",
            audit.classify_ticket(mixed_dabble)["reason_codes"],
        )
        nfl_leg = audit._valid_leg("NFL", "X1", dt.date(2026, 11, 8), 1)
        cross = make_ticket(sport="NBA", legs=(nfl_leg,), route="KALSHI")
        self.assertIn("sport_mismatch", audit.classify_ticket(cross)["reason_codes"])
        both = make_ticket(
            sport=audit.MIXED_BUCKET,
            legs=(make_leg(sport="NBA"), replace(nfl_leg, leg_id="X2")),
            route="KALSHI",
        )
        self.assertEqual(
            audit.classify_ticket(both)["row_status"], audit.PAPER_PASS
        )

    def test_date_cutoff_and_holdout(self):
        base = make_ticket(legs=(make_leg(),), sport="NBA", route="KALSHI")
        dec27 = dt.date(2026, 12, 27)
        ticket = replace(
            base,
            ticket_date=dec27,
            legs=(replace(base.legs[0], date=dec27),),
        )
        result = audit.classify_ticket(ticket)
        self.assertEqual(result["row_status"], audit.PAPER_REJECT)
        self.assertIn("date_on_or_after_2026_12_27", result["reason_codes"])
        for day in ("2026-12-28", "2026-12-29", "2027-01-15", "2027-02-25"):
            date = dt.date.fromisoformat(day)
            ticket = replace(
                base,
                ticket_date=date,
                legs=(replace(base.legs[0], date=date),),
            )
            result = audit.classify_ticket(ticket)
            self.assertIn("date_on_or_after_2026_12_27", result["reason_codes"])
            self.assertIn("prohibited_holdout_date", result["reason_codes"])
        feb26 = dt.date(2027, 2, 26)
        result = audit.classify_ticket(
            replace(
                base,
                ticket_date=feb26,
                legs=(replace(base.legs[0], date=feb26),),
            )
        )
        self.assertIn("date_on_or_after_2026_12_27", result["reason_codes"])
        self.assertNotIn("prohibited_holdout_date", result["reason_codes"])
        dec26 = dt.date(2026, 12, 26)
        ticket = replace(
            base,
            ticket_date=dec26,
            legs=(replace(base.legs[0], date=dec26),),
        )
        self.assertEqual(
            audit.classify_ticket(ticket)["row_status"], audit.PAPER_PASS
        )

    def test_capped_safer_ceiling_switch(self):
        base = make_leg()
        switched = replace(
            base,
            capped_safer_rung=True,
            safer_rung_player="P-SAFE",
            selected_player="P-ALT",
            safer_rung_tier="TIER_1",
            selected_rung_tier="TIER_1",
        )
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(switched))["row_status"],
            audit.PAPER_PASS,
        )
        same = replace(switched, selected_player="P-SAFE")
        self.assertIn(
            "capped_rung_same_player", reasons(one_leg_ticket(same))
        )
        tighter = replace(switched, selected_rung_tier="TIER_2")
        self.assertIn(
            "capped_rung_dropped_tighter", reasons(one_leg_ticket(tighter))
        )
        safer_tier = replace(
            switched, safer_rung_tier="TIER_2", selected_rung_tier="TIER_1"
        )
        self.assertIn(
            "capped_rung_tier_changed", reasons(one_leg_ticket(safer_tier))
        )
        missing_original = replace(switched, safer_rung_player="")
        self.assertIn(
            "capped_rung_missing_player", reasons(one_leg_ticket(missing_original))
        )
        missing_selected = replace(switched, selected_player=" ")
        self.assertIn(
            "capped_rung_missing_player", reasons(one_leg_ticket(missing_selected))
        )
        invalid_tier = replace(switched, selected_rung_tier="TIER_9")
        self.assertIn(
            "ceiling_tier_invalid", reasons(one_leg_ticket(invalid_tier))
        )
        not_capped = replace(
            switched, capped_safer_rung=False, selected_player="P-SAFE"
        )
        self.assertEqual(
            audit.classify_ticket(one_leg_ticket(not_capped))["row_status"],
            audit.PAPER_PASS,
        )

    def test_all_generated_pass_and_reject_controls(self):
        tickets = audit.generate_all_tickets()
        for bucket in audit.BUCKETS:
            for ticket in tickets[bucket]:
                result = audit.classify_ticket(ticket)
                if ticket.scenario in audit.PASS_SCENARIOS:
                    self.assertEqual(result["row_status"], audit.PAPER_PASS, ticket)
                    self.assertEqual(result["rejection_reasons"], "")
                else:
                    self.assertEqual(result["row_status"], audit.PAPER_REJECT, ticket)
                    self.assertTrue(result["reason_codes"])
                    self.assertTrue(result["rejection_reasons"])

    def test_all_reject_scenarios_present_and_reasons_exercised(self):
        tickets = audit.generate_all_tickets()
        all_tickets = [t for b in audit.BUCKETS for t in tickets[b]]
        scenarios = {t.scenario for t in all_tickets}
        self.assertEqual(
            scenarios,
            set(audit.REJECT_SCENARIOS)
            | audit.PASS_SCENARIOS
            | {"mixed_noncore_leg_tennis", "mixed_against_lean_leg"},
        )
        analysis = audit.analyze_tickets(all_tickets)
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
            "capped_rung_same_player",
            "capped_rung_dropped_tighter",
            "date_on_or_after_2026_12_27",
            "prohibited_holdout_date",
            "unsupported_sport",
            "sport_mismatch",
        }
        self.assertTrue(required.issubset(present), required - present)

    def test_case_rows_and_csv_schema(self):
        tickets = audit.generate_all_tickets()
        all_tickets = [t for b in audit.BUCKETS for t in tickets[b]]
        rows = audit.case_rows(all_tickets)
        self.assertEqual(len(rows), 52)
        self.assertEqual(list(rows[0].keys()), audit.csv_fields())
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertIn(row["row_status"], audit.ROW_STATUSES)
            self.assertEqual(
                row["row_status"] == audit.PAPER_PASS,
                row["rejection_reasons"] == "",
            )
            self.assertEqual(row["leg_count"] > 0, True)

    def test_report_content_and_verdict(self):
        tickets = audit.generate_all_tickets()
        all_tickets = [t for b in audit.BUCKETS for t in tickets[b]]
        analysis = audit.analyze_tickets(all_tickets)
        report = audit.build_report(analysis)
        required_phrases = [
            "**REPRODUCED**",
            "14 PAPER_PASS / 38 PAPER_REJECT",
            "SYNTHETIC",
            "Live placement path: NONE",
            "Against-lean legs excluded: YES",
            "Dabble 16-leg behavior: exactly 16 legs pass for every core sport",
            "protected_picks_enabled",
            "Protected Picks must stay enabled",
            "*PROT",
            "0.85",
            "side_ask",
            "projected minutes >= 25 or starter equivalent",
            "positive finite numeric dollars",
            "different player at the same tier",
            "2026-12-27",
            "2026-12-28",
            "2027-02-25",
            "75%+",
            "near-perfect",
            "0 outcome evaluations",
            "cannot establish a real out-of-sample edge",
            "without Blaine's approval",
            "| **Overall** | 52 | 14 | 38 |",
        ]
        for phrase in required_phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, report)
        for sport in audit.CORE_SPORTS:
            self.assertIn(f"| {sport} | 8 | 2 | 6 |", report)
        self.assertIn(
            "| MIXED_CORE6 (separate mixed core-6 Kalshi bucket, not a sport) | 4 | 2 | 2 |",
            report,
        )

    def test_verdict_states(self):
        analysis = audit.analyze_tickets(
            [t for b in audit.BUCKETS for t in audit.generate_all_tickets()[b]]
        )
        self.assertEqual(audit.audit_verdict(analysis), "REPRODUCED")
        self.assertEqual(
            audit.audit_verdict(analysis, rules_ok=False), "DISPUTED"
        )
        altered = copy.deepcopy(analysis)
        altered["overall"][audit.PAPER_PASS] += 1
        altered["overall"][audit.PAPER_REJECT] -= 1
        self.assertEqual(audit.audit_verdict(altered), "PARTIAL")
        self.assertTrue(audit.rules_hold())

    def test_no_live_path_no_lane80_imports_no_network(self):
        self.assertEqual(audit.PLACEMENT_MODE, "PAPER_ONLY")
        self.assertIs(audit.LIVE_PLACEMENT_PATH, False)
        self.assertIs(audit.live_placement_path_exists(), False)
        for forbidden in (
            "place_bet",
            "place_order",
            "submit_order",
            "execute_order",
        ):
            self.assertFalse(hasattr(audit, forbidden))
        with open(audit.__file__, encoding="utf-8") as handle:
            source = handle.read()
        for earlier in (
            "side_first_combo_assembly",
            "audit_lane80",
            "audit_lane74",
            "audit_lane71",
            "calibration_tail",
        ):
            self.assertNotIn(f"import {earlier}", source)
            self.assertNotIn(f"from {earlier}", source)
        for module_name in (
            "socket",
            "urllib",
            "requests",
            "sqlite3",
            "subprocess",
        ):
            self.assertNotIn(f"import {module_name}", source)
            self.assertNotIn(f"from {module_name}", source)

    def test_analysis_does_not_pool(self):
        tickets = audit.generate_all_tickets()
        nba_only = audit.analyze_tickets(tickets["NBA"])
        self.assertEqual(nba_only["by_sport"]["NBA"]["total"], 8)
        self.assertEqual(nba_only["by_sport"]["NFL"]["total"], 0)
        mixed_with_nba = audit.analyze_tickets(
            list(tickets["NBA"]) + list(tickets[audit.MIXED_BUCKET])
        )
        self.assertEqual(
            mixed_with_nba["by_sport"]["NBA"], nba_only["by_sport"]["NBA"]
        )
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
        ticket = make_ticket(
            legs=(leg,),
            sport="NBA",
            route="KALSHI",
            stake=0,
            protected_picks_enabled=False,
        )
        result = audit.classify_ticket(ticket)
        for reason in (
            "against_lean",
            "player_status_banned",
            "model_p_missing",
            "stake_non_positive",
            "protected_picks_disabled",
        ):
            self.assertIn(reason, result["reason_codes"])
        self.assertEqual(
            len(result["reason_codes"]), len(set(result["reason_codes"]))
        )

    def test_generated_pass_tickets_independently_obey_rules(self):
        tickets = audit.generate_all_tickets()
        for bucket in audit.BUCKETS:
            for ticket in tickets[bucket]:
                if audit.classify_ticket(ticket)["row_status"] != audit.PAPER_PASS:
                    continue
                self.assertLessEqual(ticket.ticket_date, dt.date(2026, 12, 26))
                self.assertTrue(ticket.protected_picks_enabled is True)
                self.assertTrue(ticket.stake > 0 and math.isfinite(ticket.stake))
                if ticket.route == "DABBLE":
                    self.assertEqual(len(ticket.legs), 16)
                for leg in ticket.legs:
                    self.assertTrue(
                        (
                            leg.lean == "OVER"
                            and leg.side == "YES"
                            and leg.alt_position == "lower"
                        )
                        or (
                            leg.lean == "UNDER"
                            and leg.side == "NO"
                            and leg.alt_position == "higher"
                        )
                    )
                    self.assertGreaterEqual(leg.model_p, 0.85)
                    self.assertGreaterEqual(leg.model_p, leg.side_ask)
                    self.assertLessEqual(leg.date, dt.date(2026, 12, 26))
                    if leg.is_prop:
                        self.assertTrue(
                            leg.starter_equivalent is True
                            or (
                                leg.projected_minutes is not None
                                and leg.projected_minutes >= 25
                            )
                        )
                        if leg.side == "YES":
                            self.assertEqual(leg.prot_tag, "*PROT")


if __name__ == "__main__":
    unittest.main()
