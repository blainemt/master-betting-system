#!/usr/bin/env python3
"""Tests for pp1_change_rules.py (CLA-338 stage R port).

UNEXECUTED DRAFT. python3 was refused in the session that wrote this file, so
neither this file nor the port has ever been run. The same 35 named checks
were run in jq against tests/out_stage_r.jsonl and all passed; the results are
in tests/assertions_result.json.

Two things are tested once this can run:
  1. Parity: the port, fed tests/fx_legs.jsonl + tests/fx_tickets.jsonl +
     tests/fx_tickets_edge_null.jsonl, must equal tests/out_stage_r.jsonl
     (84 rows: 65 leg rows + 19 ticket rows), row by row and field by field.
  2. The 35 named checks, repeated on the port's own output.

Run from this folder:
  python3 -m unittest -v test_pp1_change_rules.py
"""
import os
import unittest

import pp1_change_rules as R

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "tests")
G = "nhl:pp1:2030-01-01:"


def load_inputs():
    return (
        R.read_jsonl(os.path.join(TESTS, "fx_legs.jsonl"))
        + R.read_jsonl(os.path.join(TESTS, "fx_tickets.jsonl"))
        + R.read_jsonl(os.path.join(TESTS, "fx_tickets_edge_null.jsonl"))
    )


def codes(row):
    return [rule["code"] for rule in row["rules"]]


class StageRPortTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = R.stage_r(load_inputs())
        cls.golden = R.read_jsonl(os.path.join(TESTS, "out_stage_r.jsonl"))
        cls.legs = [row for row in cls.out if row["schema"] == R.LEG_SCHEMA]
        cls.tickets = [row for row in cls.out if row["schema"] == R.TICKET_SCHEMA]

    def tk(self, ticket_id):
        rows = [row for row in self.tickets if row["ticket_id"] == ticket_id]
        self.assertEqual(len(rows), 1, ticket_id)
        return rows[0]

    def lg(self, ticket_id, suffix):
        rows = [
            row for row in self.legs
            if row["ticket_id"] == ticket_id and row["leg"].endswith(suffix)
        ]
        self.assertGreaterEqual(len(rows), 1, ticket_id + " " + suffix)
        return rows[0]

    # ---- parity with the jq reference ----

    def test_parity_with_jq_output(self):
        self.assertIsNone(R.compare_rows(self.out, self.golden))

    def test_validators_accept_every_row(self):
        for row in self.legs:
            self.assertEqual(R.validate_leg_row(row), [], row["leg"])
        for row in self.tickets:
            self.assertEqual(R.validate_ticket_row(row), [], row["ticket_id"])

    # ---- the 35 named checks (same names as tests/assertions_result.json) ----

    def test_row_count_84(self):
        self.assertEqual(len(self.out), 84)

    def test_ticket_rows_19(self):
        self.assertEqual(len(self.tickets), 19)

    def test_clean_ticket_no_rules(self):
        t = self.tk("T01_CLEAN")
        self.assertEqual(codes(t), [])
        self.assertEqual(t["same_side_unit_pairs"], 0)
        self.assertEqual(t["opposite_side_unit_pairs"], 0)
        self.assertEqual(t["effective_exposures"], 4)

    def test_goal_leg_not_linked_but_grouped(self):
        leg = self.lg("T01_CLEAN", "BBBHEIGHT88-1:no")
        self.assertIs(leg["linked_stat"], False)
        self.assertEqual(leg["exposure_group"], G + "BBB")

    def test_null_flags_off_player(self):
        leg = self.lg("T01_CLEAN", "AAAEFIVE55-2:no")
        self.assertEqual(leg["pp1_call"], "OFF")
        self.assertIs(leg["confirmed"], True)
        self.assertIs(leg["touched"], False)
        self.assertIsNone(leg["exposure_group"])
        self.assertEqual(leg["rules"], [])

    def test_same_side_pair_allowed(self):
        t = self.tk("T02_SAME_SIDE")
        self.assertEqual(t["same_side_unit_pairs"], 1)
        self.assertEqual(codes(t), [])
        self.assertEqual(t["effective_exposures"], 1)

    def test_stale_unit_advisory(self):
        leg = self.lg("T02_SAME_SIDE", "AAABTWO22-2:no")
        self.assertEqual(codes(leg), ["REALIZED_UNIT_STALE"])
        self.assertIs(leg["realized_fresh"], False)

    def test_opposite_side_pair_shadow_veto(self):
        t = self.tk("T03_OPP_SIDE")
        self.assertEqual(t["opposite_side_unit_pairs"], 1)
        self.assertEqual(codes(t), ["OPPOSITE_SIDE_UNIT_PAIR"])
        self.assertEqual(t["rules"][0]["level"], "SHADOW_VETO")

    def test_prot_series_yes_incumbent_clean(self):
        leg = self.lg("T03_OPP_SIDE", "BBBFSIX66-1:yes")
        self.assertIs(leg["is_prot_series"], True)
        self.assertEqual(leg["rules"], [])

    def test_injury_tag_unconfirmed(self):
        leg = self.lg("T03_OPP_SIDE", "BBBGSEVEN77-1:no")
        self.assertIs(leg["confirmed"], False)
        self.assertEqual(codes(leg), ["PP1_UNCONFIRMED"])
        self.assertEqual(leg["market"], "assists")
        self.assertIs(leg["linked_stat"], True)

    def test_three_players_unit_cap(self):
        t = self.tk("T04_THREE_IN_UNIT")
        self.assertEqual(t["max_players_in_unit"], 3)
        self.assertEqual(codes(t), ["UNIT_CAP_EXCEEDED"])
        self.assertEqual(t["same_side_unit_pairs"], 3)

    def test_promoted_no_leg_role_rising(self):
        leg = self.lg("T04_THREE_IN_UNIT", "AAACTHREE33-2:no")
        self.assertEqual(leg["pp1_call"], "CHANGED_UP")
        self.assertEqual(codes(leg), ["ROLE_RISING_CEILING"])
        self.assertIs(leg["touched"], True)

    def test_rung_stack_not_a_pair(self):
        t = self.tk("T05_RUNG_STACK")
        self.assertEqual(t["same_player_rung_stacks"], 1)
        self.assertEqual(t["same_side_unit_pairs"], 0)
        self.assertEqual(codes(t), ["SAME_PLAYER_RUNG_STACK"])

    def test_dabble_16_passes(self):
        t = self.tk("T06_DABBLE_16")
        self.assertIs(t["dabble_16_ok"], True)
        self.assertEqual(codes(t), [])
        self.assertEqual(t["n_legs"], 16)

    def test_dabble_15_blocked(self):
        t = self.tk("T07_DABBLE_15")
        self.assertIs(t["dabble_16_ok"], False)
        self.assertEqual(codes(t), ["DABBLE_NOT_16"])
        self.assertEqual(t["rules"][0]["level"], "BLOCK_STANDING")

    def test_goal_leg_creates_no_pair(self):
        t = self.tk("T08_GOAL_IN_UNIT")
        self.assertEqual(t["same_side_unit_pairs"], 1)
        self.assertEqual(t["groups"][0]["linked_legs"], 2)
        self.assertEqual(len(t["groups"][0]["players"]), 2)

    def test_protas_ticker_not_prot(self):
        leg = self.lg("T09_PROTAS_YES", "BBBIPROTAS21-1:yes")
        self.assertIs(leg["is_prot_series"], False)
        self.assertIn("YES_PLAYER_PROP_NOT_PROT", codes(leg))

    def test_protas_ticket_blocked(self):
        self.assertEqual(codes(self.tk("T09_PROTAS_YES")), ["YES_PLAYER_PROP_NOT_PROT"])

    def test_empty_legs_ticket(self):
        t = self.tk("T10_EMPTY")
        self.assertEqual(t["n_legs"], 0)
        self.assertEqual(codes(t), [])
        self.assertEqual(t["effective_exposures"], 0)
        self.assertEqual(t["max_players_in_unit"], 0)

    def test_duplicate_leg_flagged_not_stack(self):
        t = self.tk("T11_DUP_LEG")
        self.assertEqual(t["duplicate_legs"], 1)
        self.assertEqual(t["n_unique_legs"], 2)
        self.assertEqual(t["same_player_rung_stacks"], 0)
        self.assertEqual(t["same_side_unit_pairs"], 1)
        self.assertEqual(codes(t), ["DUPLICATE_LEG"])

    def test_ambiguous_yes_still_blocked(self):
        leg = self.lg("T12_AMBIG_YES", "BBBJTEN10-1:yes")
        self.assertEqual(leg["join"], "AMBIGUOUS_NAME")
        self.assertEqual(leg["pp1_call"], "UNKNOWN")
        self.assertEqual(codes(leg), ["YES_PLAYER_PROP_NOT_PROT"])

    def test_unlisted_player_yes_blocked_team_total_not(self):
        self.assertEqual(
            codes(self.lg("T13_NOT_IN_FILE_YES", "AAAZZED99-1:yes")),
            ["YES_PLAYER_PROP_NOT_PROT"],
        )
        self.assertEqual(self.lg("T13_NOT_IN_FILE_YES", "AAA2:yes")["rules"], [])

    def test_demoted_is_not_safer(self):
        leg = self.lg("T14_CLASSES", "AAADFOUR44-2:no")
        self.assertEqual(leg["pp1_call"], "CHANGED_DOWN")
        self.assertIs(leg["touched"], True)
        self.assertEqual(codes(leg), ["DROP_IS_NOT_A_SAFER_CEILING", "PP1_UNCONFIRMED"])

    def test_carry_forward_unconfirmed(self):
        leg = self.lg("T14_CLASSES", "BBBKELEVEN12-2:no")
        self.assertIs(leg["confirmed"], False)
        self.assertEqual(codes(leg), ["PP1_UNCONFIRMED"])

    def test_prot_yes_on_promoted_floor_veto_only(self):
        leg = self.lg("T15_PROT_YES_PROMOTED", "AAACTHREE33-1:yes")
        self.assertIs(leg["is_prot_series"], True)
        self.assertEqual(codes(leg), ["FLOOR_NEEDS_CONFIRMED_INCUMBENT"])

    def test_leg_rule_rollup_on_ticket(self):
        t = self.tk("T15_PROT_YES_PROMOTED")
        self.assertEqual(t["leg_rule_counts"].get("FLOOR_NEEDS_CONFIRMED_INCUMBENT"), 1)

    def test_upper_case_side_joins(self):
        t = self.tk("T16_UPPER_SIDE")
        self.assertEqual(t["n_nhl_player_legs"], 2)
        self.assertEqual(t["same_side_unit_pairs"], 1)

    def test_market_from_series_when_null(self):
        leg = self.lg("T17_MARKET_NULL", "BBBLTWELVE13-1:no")
        self.assertEqual(leg["market"], "assists")
        self.assertIs(leg["linked_stat"], True)

    def test_null_legs_ticket_survives(self):
        t = self.tk("T18_NULL_LEGS")
        self.assertEqual(t["n_legs"], 0)
        self.assertEqual(codes(t), [])

    def test_bad_leg_ids_survive(self):
        t = self.tk("T19_BAD_IDS")
        self.assertEqual(t["n_legs"], 3)
        self.assertEqual(t["n_not_joined"], 3)
        self.assertEqual(codes(t), [])

    def test_nothing_applied_anywhere(self):
        for row in self.out:
            self.assertIs(row["applied"], False)
            self.assertEqual(row["stake_usd_change"], 0)
            self.assertEqual(row["action"], "LOG_ONLY")

    def test_leg_rows_p_adjustment_zero(self):
        for row in self.legs:
            self.assertEqual(row["p_adjustment"], 0)

    def test_false_booleans_not_null(self):
        for row in self.legs:
            for name in ("confirmed", "touched", "linked_stat", "is_prot_series"):
                self.assertIsInstance(row[name], bool, row["leg"] + " " + name)

    def test_player_pair_counts(self):
        t = self.tk("T04_THREE_IN_UNIT")
        self.assertEqual(t["same_side_unit_player_pairs"], 3)
        self.assertEqual(t["opposite_side_unit_player_pairs"], 0)

    def test_protected_picks_always_required(self):
        for row in self.tickets:
            self.assertIs(row["protected_picks_required"], True)

    # ---- unit checks on the helpers (port only) ----

    def test_parse_leg_id_shapes(self):
        self.assertEqual(R.parse_leg_id(""), (":", "", "", ""))
        self.assertEqual(R.parse_leg_id(42), ("42:", "42", "", "42"))
        self.assertEqual(R.parse_leg_id("NOCOLON"), ("NOCOLON:", "NOCOLON", "", "NOCOLON"))
        self.assertEqual(
            R.parse_leg_id("KXNHLPTS-30JAN01AAABBB-AAAAONE11-2:NO"),
            ("KXNHLPTS-30JAN01AAABBB-AAAAONE11-2:no",
             "KXNHLPTS-30JAN01AAABBB-AAAAONE11-2", "no", "KXNHLPTS"),
        )

    def test_market_of_series_fallback(self):
        self.assertEqual(R.market_of({"market": None}, "KXNHLAST"), "assists")
        self.assertEqual(R.market_of({"market": None}, "KXNHLPTSPROT"), "points")
        self.assertEqual(R.market_of({"market": None}, "KXNHLGOAL"), "goals")
        self.assertEqual(R.market_of({"market": "points"}, "KXNHLAST"), "points")
        self.assertIsNone(R.market_of({"market": None}, "KXNHLTEAMTOTAL"))

    def test_validators_reject_applied_rows(self):
        leg = dict(self.legs[0])
        leg["applied"] = True
        self.assertNotEqual(R.validate_leg_row(leg), [])
        ticket = dict(self.tickets[0])
        ticket["stake_usd_change"] = 1
        self.assertNotEqual(R.validate_ticket_row(ticket), [])


if __name__ == "__main__":
    unittest.main()
