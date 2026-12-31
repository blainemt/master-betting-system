#!/usr/bin/env python3
"""Deterministic tests for the Lane 84 independent synthetic audit."""

from __future__ import annotations

import ast
import copy
import datetime as dt
import math
import unittest
from dataclasses import replace
from pathlib import Path

import audit_lane79 as audit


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
        legs = (make_leg(),)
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


def one(leg: audit.AuditLeg) -> audit.AuditTicket:
    return make_ticket(legs=(leg,))


class Lane84AuditTests(unittest.TestCase):
    def test_core_six_only_and_non_core_rejected(self):
        self.assertEqual(audit.CORE_SPORTS, ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"))
        for sport in audit.CORE_SPORTS:
            self.assertEqual(audit.validate_sport(sport.lower()), sport)
        for sport in ("SOC", "SOCCER", "TEN", "TENNIS", "UFC", "MMA", ""):
            with self.assertRaisesRegex(ValueError, "unsupported sport"):
                audit.validate_sport(sport)
        for sport in ("SOC", "TENNIS", "UFC"):
            result = audit.classify_ticket(make_ticket(sport=sport))
            self.assertEqual(result["row_status"], audit.PAPER_REJECT)
            self.assertIn("unsupported_sport", result["reason_codes"])

    def test_generated_counts_overall_by_sport_and_verdict(self):
        tickets = audit.generate_all_tickets()
        self.assertEqual(list(tickets.keys()), list(audit.CORE_SPORTS))
        all_tickets = [t for s in audit.CORE_SPORTS for t in tickets[s]]
        self.assertEqual(len(all_tickets), 183)
        analysis = audit.analyze_tickets(all_tickets)
        self.assertEqual(analysis["overall"]["total"], 183)
        self.assertEqual(analysis["overall"][audit.PAPER_PASS], 18)
        self.assertEqual(analysis["overall"][audit.PAPER_REJECT], 165)
        for sport, exp in audit.EXPECTED_BY_SPORT.items():
            row = analysis["by_sport"][sport]
            self.assertEqual((row["total"], row[audit.PAPER_PASS], row[audit.PAPER_REJECT]), exp, sport)
        self.assertEqual(analysis["against_lean_high_prob"]["total"], 12)
        self.assertEqual(analysis["against_lean_high_prob"][audit.PAPER_REJECT], 12)
        self.assertEqual(audit.audit_verdict(analysis), "REPRODUCED")

    def test_deterministic_generation_and_unique_ids(self):
        first = audit.generate_all_tickets()
        second = audit.generate_all_tickets()
        self.assertEqual(first, second)
        all_tickets = [t for s in audit.CORE_SPORTS for t in first[s]]
        self.assertEqual(len({t.case_id for t in all_tickets}), len(all_tickets))
        for ticket in all_tickets:
            self.assertEqual(ticket.synthetic, "SYNTHETIC")
            for leg in ticket.legs:
                self.assertEqual(leg.synthetic, "SYNTHETIC")

    def test_side_first_directions(self):
        good_over = make_leg(lean="OVER", side="YES", alt_position="lower")
        good_under = make_leg(leg_id="L2", lean="UNDER", side="NO", alt_position="higher", prot_tag=None)
        self.assertEqual(audit.classify_ticket(one(good_over))["row_status"], audit.PAPER_PASS)
        self.assertEqual(audit.classify_ticket(one(good_under))["row_status"], audit.PAPER_PASS)
        bad = [
            make_leg(lean="OVER", side="NO", alt_position="lower", prot_tag=None),
            make_leg(lean="OVER", side="YES", alt_position="higher"),
            make_leg(lean="UNDER", side="NO", alt_position="lower", prot_tag=None),
            make_leg(lean="UNDER", side="YES", alt_position="higher"),
        ]
        for leg in bad:
            result = audit.classify_ticket(one(leg))
            self.assertEqual(result["row_status"], audit.PAPER_REJECT)
            self.assertIn("against_lean", result["reason_codes"])

    def test_all_12_high_probability_against_lean_rejected(self):
        all_tickets = [t for s in audit.CORE_SPORTS for t in audit.generate_all_tickets()[s]]
        anti = [t for t in all_tickets if t.scenario.startswith("against_lean_high_prob")]
        self.assertEqual(len(anti), 12)
        for ticket in anti:
            result = audit.classify_ticket(ticket)
            self.assertEqual(result["row_status"], audit.PAPER_REJECT)
            self.assertEqual(result["reason_codes"], ("against_lean",))
            leg = ticket.legs[0]
            self.assertGreaterEqual(leg.model_p, 0.95)
            self.assertGreaterEqual(leg.model_p, leg.side_ask)
        self.assertEqual({(t.legs[0].lean, t.legs[0].side, t.legs[0].alt_position) for t in anti},
                         set(audit.AGAINST_LEAN_DIRECTIONS))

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
        ]
        for leg, reason in cases:
            result = audit.classify_ticket(one(leg))
            self.assertEqual(result["row_status"], audit.PAPER_REJECT)
            self.assertIn(reason, result["reason_codes"])
        boundary = replace(base, model_p=0.85, side_ask=0.85)
        self.assertEqual(audit.classify_ticket(one(boundary))["row_status"], audit.PAPER_PASS)
        numeric = replace(base, model_p="0.9000", side_ask="0.85")
        self.assertEqual(audit.classify_ticket(one(numeric))["row_status"], audit.PAPER_PASS)

    def test_prop_role_minutes_and_starter_equivalent(self):
        base = make_leg()
        low = replace(base, starter_equivalent=False, projected_minutes=24.9)
        self.assertIn("prop_minutes_below_25", reasons(one(low)))
        at_25 = replace(base, starter_equivalent=False, projected_minutes=25.0)
        self.assertEqual(audit.classify_ticket(one(at_25))["row_status"], audit.PAPER_PASS)
        for minutes in (None, ""):
            missing = replace(base, starter_equivalent=False, projected_minutes=minutes)
            self.assertIn("prop_minutes_missing", reasons(one(missing)))
        invalid = replace(base, starter_equivalent=False, projected_minutes="many")
        self.assertIn("prop_minutes_invalid", reasons(one(invalid)))
        for minutes in (12.0, None):
            starter = replace(base, starter_equivalent=True, projected_minutes=minutes)
            self.assertEqual(audit.classify_ticket(one(starter))["row_status"], audit.PAPER_PASS)
        non_prop = replace(base, is_prop=False, projected_minutes=10.0, starter_equivalent=False, prot_tag=None)
        self.assertEqual(audit.classify_ticket(one(non_prop))["row_status"], audit.PAPER_PASS)

    def test_banned_statuses_and_missing_status(self):
        base = make_leg()
        banned = ("OUT", "out", "Doubtful", "QUESTIONABLE", "GTD", "DTD", "just-traded", "Just Traded", "JUST_TRADED")
        for status in banned:
            result = audit.classify_ticket(one(replace(base, status=status)))
            self.assertEqual(result["row_status"], audit.PAPER_REJECT)
            self.assertIn("player_status_banned", result["reason_codes"])
        for status in ("ACTIVE", "PROBABLE", "Available"):
            self.assertEqual(audit.classify_ticket(one(replace(base, status=status)))["row_status"], audit.PAPER_PASS)
        for status in (None, ""):
            self.assertIn("status_missing", reasons(one(replace(base, status=status))))

    def test_exact_prot_on_yes_player_props(self):
        base = make_leg(side="YES", is_prop=True, prot_tag="*PROT")
        for tag in (None, ""):
            self.assertIn("prot_missing", reasons(one(replace(base, prot_tag=tag))))
        for tag in ("*prot", "PROT", "*PROT ", " *PROT", 123, "**PROT"):
            self.assertIn("prot_not_exact", reasons(one(replace(base, prot_tag=tag))))
        self.assertEqual(audit.classify_ticket(one(base))["row_status"], audit.PAPER_PASS)
        no_prop = replace(base, side="NO", lean="UNDER", alt_position="higher", prot_tag=None)
        self.assertEqual(audit.classify_ticket(one(no_prop))["row_status"], audit.PAPER_PASS)
        non_prop_yes = replace(base, is_prop=False, prot_tag=None)
        self.assertEqual(audit.classify_ticket(one(non_prop_yes))["row_status"], audit.PAPER_PASS)

    def test_stake_dollar_gate(self):
        cases = [
            (math.nan, "stake_nan_inf"), ("NaN", "stake_nan_inf"), (math.inf, "stake_nan_inf"),
            ("inf", "stake_nan_inf"), (0, "stake_non_positive"), (-5, "stake_non_positive"),
            ("0", "stake_non_positive"), (True, "stake_bool"), (False, "stake_bool"),
            (None, "stake_missing"), ("", "stake_missing"), ("abc", "stake_non_numeric"),
            ("$5", "stake_non_numeric"),
        ]
        for stake, reason in cases:
            result = audit.classify_ticket(make_ticket(stake=stake))
            self.assertEqual(result["row_status"], audit.PAPER_REJECT)
            self.assertIn(reason, result["reason_codes"])
        for stake in (0.01, 1, 25.0, "25.00", " 10 "):
            self.assertEqual(audit.classify_ticket(make_ticket(stake=stake))["row_status"], audit.PAPER_PASS)

    def test_protected_picks_must_stay_enabled(self):
        for route in ("KALSHI", "DABBLE"):
            if route == "DABBLE":
                base = next(t for t in audit.generate_all_tickets()["NBA"] if t.scenario == "valid_dabble_16_legs")
                ticket = replace(base, protected_picks_enabled=False)
            else:
                ticket = make_ticket(protected_picks_enabled=False)
            result = audit.classify_ticket(ticket)
            self.assertEqual(result["row_status"], audit.PAPER_REJECT)
            self.assertIn("protected_picks_disabled", result["reason_codes"])

    def test_dabble_exactly_16_legs(self):
        tickets = audit.generate_all_tickets()
        for sport in audit.CORE_SPORTS:
            dabble = next(t for t in tickets[sport] if t.scenario == "valid_dabble_16_legs")
            self.assertEqual(len(dabble.legs), 16)
            self.assertEqual(audit.classify_ticket(dabble)["row_status"], audit.PAPER_PASS)
        base_legs = tuple(
            make_leg(leg_id=f"L{i}", lean="OVER" if i % 2 else "UNDER",
                     side="YES" if i % 2 else "NO",
                     alt_position="lower" if i % 2 else "higher",
                     prot_tag="*PROT" if i % 2 else None)
            for i in range(1, 18)
        )
        for count in (15, 17, 0):
            ticket = make_ticket(legs=base_legs[:count], route="DABBLE", sport="NBA")
            result = audit.classify_ticket(ticket)
            self.assertEqual(result["row_status"], audit.PAPER_REJECT)
            self.assertIn("dabble_legs_not_16", result["reason_codes"])
        self.assertEqual(audit.classify_ticket(make_ticket(legs=base_legs[:16], route="DABBLE"))["row_status"], audit.PAPER_PASS)

    def test_capped_safer_ceiling_switch(self):
        base = make_leg(capped_safer_rung=True, safer_rung_player="P-SAFE",
                        selected_player="P-ALT", safer_rung_tier="TIER_1", selected_rung_tier="TIER_1")
        self.assertEqual(audit.classify_ticket(one(base))["row_status"], audit.PAPER_PASS)
        self.assertIn("capped_rung_same_player", reasons(one(replace(base, selected_player="P-SAFE"))))
        self.assertIn("capped_rung_dropped_tighter", reasons(one(replace(base, selected_rung_tier="TIER_2"))))
        self.assertIn("capped_rung_tier_changed", reasons(one(replace(base, safer_rung_tier="TIER_2", selected_rung_tier="TIER_1"))))
        self.assertIn("capped_rung_missing_player", reasons(one(replace(base, safer_rung_player=""))))
        self.assertIn("capped_rung_missing_player", reasons(one(replace(base, selected_player=" "))))
        self.assertIn("ceiling_tier_invalid", reasons(one(replace(base, selected_rung_tier="TIER_9"))))
        self.assertEqual(audit.classify_ticket(one(replace(base, capped_safer_rung=False, selected_player="P-SAFE")))["row_status"], audit.PAPER_PASS)

    def test_dates_cutoff_holdout_and_sport_mismatch(self):
        base = make_ticket(legs=(make_leg(),))
        dec27 = dt.date(2026, 12, 27)
        result = audit.classify_ticket(replace(base, ticket_date=dec27, legs=(replace(base.legs[0], date=dec27),)))
        self.assertIn("date_on_or_after_2026_12_27", result["reason_codes"])
        for day in ("2026-12-28", "2026-12-29", "2027-01-15", "2027-02-25"):
            d = dt.date.fromisoformat(day)
            result = audit.classify_ticket(replace(base, ticket_date=d, legs=(replace(base.legs[0], date=d),)))
            self.assertIn("date_on_or_after_2026_12_27", result["reason_codes"])
            self.assertIn("prohibited_holdout_date", result["reason_codes"])
        feb26 = dt.date(2027, 2, 26)
        result = audit.classify_ticket(replace(base, ticket_date=feb26, legs=(replace(base.legs[0], date=feb26),)))
        self.assertIn("date_on_or_after_2026_12_27", result["reason_codes"])
        self.assertNotIn("prohibited_holdout_date", result["reason_codes"])
        dec26 = dt.date(2026, 12, 26)
        result = audit.classify_ticket(replace(base, ticket_date=dec26, legs=(replace(base.legs[0], date=dec26),)))
        self.assertEqual(result["row_status"], audit.PAPER_PASS)
        other = audit._valid_leg("NFL", "X1", dt.date(2026, 11, 8), 1)
        self.assertIn("sport_mismatch", reasons(make_ticket(legs=(other,), sport="NBA")))

    def test_all_generated_controls_and_scenarios(self):
        all_tickets = [t for s in audit.CORE_SPORTS for t in audit.generate_all_tickets()[s]]
        for ticket in all_tickets:
            result = audit.classify_ticket(ticket)
            if ticket.scenario in audit.PASS_SCENARIOS:
                self.assertEqual(result["row_status"], audit.PAPER_PASS, ticket)
                self.assertEqual(result["rejection_reasons"], "")
            else:
                self.assertEqual(result["row_status"], audit.PAPER_REJECT, ticket)
                self.assertTrue(result["reason_codes"])
                self.assertTrue(result["rejection_reasons"])
        scenarios = {t.scenario for t in all_tickets}
        for scenario in audit.REJECT_SCENARIOS:
            self.assertIn(scenario, scenarios)
        self.assertEqual(len([t for t in all_tickets if t.scenario.startswith("against_lean_high_prob")]), 12)

    def test_case_rows_and_csv_schema(self):
        all_tickets = [t for s in audit.CORE_SPORTS for t in audit.generate_all_tickets()[s]]
        rows = audit.case_rows(all_tickets)
        self.assertEqual(len(rows), 183)
        self.assertEqual(list(rows[0].keys()), audit.csv_fields())
        for row in rows:
            self.assertEqual(row["synthetic"], "SYNTHETIC")
            self.assertIn(row["row_status"], audit.ROW_STATUSES)
            self.assertEqual(row["row_status"] == audit.PAPER_PASS, row["rejection_reasons"] == "")
            self.assertGreater(row["leg_count"], 0)

    def test_report_content_and_verdict(self):
        all_tickets = [t for s in audit.CORE_SPORTS for t in audit.generate_all_tickets()[s]]
        analysis = audit.analyze_tickets(all_tickets)
        report = audit.build_report(analysis)
        for phrase in (
            "**REPRODUCED**", "18 PAPER_PASS / 165 PAPER_REJECT", "183 synthetic cases",
            "SYNTHETIC", "All 12 against-lean high-probability alts rejected: YES",
            "against-lean", "Dabble 16-leg behavior", "exactly 16", "dabble_legs_not_16",
            "*PROT", "Protected Picks", "0.85", "side_ask", "projected minutes >= 25",
            "positive finite numeric dollars", "2026-12-27", "2026-12-28", "2027-02-25",
            "holdout", "75%+", "near-perfect", "0 synthetic outcome evaluations",
            "not yet measured", "cannot establish a real out-of-sample edge",
            "without Blaine's approval", "Live placement path: NONE",
            "| **Overall** | 183 | 18 | 165 |", "| NBA | 30 | 3 | 27 |",
            "| NCAAB | 31 | 3 | 28 |",
        ):
            self.assertIn(phrase, report, phrase)

    def test_verdict_states_and_partial(self):
        analysis = audit.analyze_tickets([t for s in audit.CORE_SPORTS for t in audit.generate_all_tickets()[s]])
        self.assertEqual(audit.audit_verdict(analysis), "REPRODUCED")
        self.assertEqual(audit.audit_verdict(analysis, rules_ok=False), "DISPUTED")
        altered = copy.deepcopy(analysis)
        altered["overall"][audit.PAPER_PASS] += 1
        altered["overall"][audit.PAPER_REJECT] -= 1
        self.assertEqual(audit.audit_verdict(altered), "PARTIAL")

    def test_no_live_path_no_lane79_imports_no_network(self):
        self.assertEqual(audit.PLACEMENT_MODE, "PAPER_ONLY")
        self.assertIs(audit.LIVE_PLACEMENT_PATH, False)
        self.assertIs(audit.live_placement_path_exists(), False)
        for forbidden in ("place_bet", "place_order", "submit_order", "execute_order"):
            self.assertFalse(hasattr(audit, forbidden))
        src = Path(audit.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
        self.assertTrue(imports.issubset({"__future__", "argparse", "csv", "datetime", "math", "dataclasses", "functools", "pathlib", "typing"}), imports)
        for earlier in ("audit_lane79", "audit_lane80", "side_first_combo_assembly"):
            self.assertNotIn(f"import {earlier}", src)
            self.assertNotIn(f"from {earlier}", src)
        for bad in ("sqlite3", "socket", "urllib", "requests", "master.db", "pm.db", "snapshots.db", "8787"):
            self.assertNotIn(bad, src)
        self.assertNotIn("import subprocess", src)
        self.assertNotIn("from subprocess", src)

    def test_analysis_does_not_pool(self):
        tickets = audit.generate_all_tickets()
        nba_only = audit.analyze_tickets(tickets["NBA"])
        self.assertEqual(nba_only["by_sport"]["NBA"]["total"], 30)
        self.assertEqual(nba_only["by_sport"]["NFL"]["total"], 0)
        self.assertEqual(nba_only["overall"]["total"], 30)

    def test_multiple_reasons_collected_and_deduplicated(self):
        leg = make_leg(lean="OVER", side="NO", alt_position="lower", prot_tag=None, status="OUT", model_p=None)
        ticket = make_ticket(legs=(leg,), stake=0, protected_picks_enabled=False)
        result = audit.classify_ticket(ticket)
        for reason in ("against_lean", "player_status_banned", "model_p_missing",
                       "stake_non_positive", "protected_picks_disabled"):
            self.assertIn(reason, result["reason_codes"])
        self.assertEqual(len(result["reason_codes"]), len(set(result["reason_codes"])))

    def test_generated_pass_tickets_independently_obey_rules(self):
        for sport in audit.CORE_SPORTS:
            for ticket in audit.generate_all_tickets()[sport]:
                if audit.classify_ticket(ticket)["row_status"] != audit.PAPER_PASS:
                    continue
                self.assertLessEqual(ticket.ticket_date, dt.date(2026, 12, 26))
                self.assertTrue(ticket.protected_picks_enabled is True)
                self.assertTrue(ticket.stake > 0 and math.isfinite(ticket.stake))
                if ticket.route == "DABBLE":
                    self.assertEqual(len(ticket.legs), 16)
                for leg in ticket.legs:
                    self.assertIn(leg.sport, audit.CORE_SPORTS)
                    self.assertEqual(leg.sport, ticket.sport)
                    self.assertTrue((leg.lean == "OVER" and leg.side == "YES" and leg.alt_position == "lower")
                                    or (leg.lean == "UNDER" and leg.side == "NO" and leg.alt_position == "higher"))
                    self.assertGreaterEqual(leg.model_p, 0.85)
                    self.assertGreaterEqual(leg.model_p, leg.side_ask)
                    self.assertLessEqual(leg.date, dt.date(2026, 12, 26))
                    if leg.is_prop:
                        self.assertTrue(leg.starter_equivalent is True
                                        or (leg.projected_minutes is not None and leg.projected_minutes >= 25))
                        if leg.side == "YES":
                            self.assertEqual(leg.prot_tag, "*PROT")


if __name__ == "__main__":
    unittest.main()
