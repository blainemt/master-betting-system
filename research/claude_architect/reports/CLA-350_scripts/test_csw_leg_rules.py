# NEVER EXECUTED in this session: python3 is refused in the research runner.
# Asserts that csw_leg_rules.py reproduces the golden files written by the jq
# stages that did run (tests/golden_*.jsonl). Run from this folder:
#   python3 -m unittest test_csw_leg_rules.py
import json
import os
import unittest

import csw_leg_rules as R

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")


def jl(name):
    return R.read_jsonl(os.path.join(T, name))


def by_key(rows):
    return {(r["slate"], r["game_pk"], r["pitcher"], r["rung"]): r for r in rows}


class LegStage(unittest.TestCase):
    def test_v1_equals_jq_golden(self):
        self.assertEqual(R.leg_rules(jl("fixture_legs.jsonl"), version=1),
                         jl("golden_stage_rules_leg.jsonl"))

    def test_v2_equals_jq_golden(self):
        rows = jl("fixture_legs.jsonl") + jl("fixture_legs_extra.jsonl")
        self.assertEqual(R.leg_rules(rows, version=2), jl("golden_stage_rules_leg_v2.jsonl"))

    def test_empty_slate(self):
        self.assertEqual(R.leg_rules([], version=2), [])

    def test_width_exactly_three_cents_passes(self):
        out = by_key(R.leg_rules(jl("fixture_legs.jsonl"), version=2))
        row = out[("2026-07-18", 900002, 104, 2)]
        self.assertEqual(row["width_c"], 3)
        self.assertEqual(row["shadow_verdict"], "ELIGIBLE_SHADOW")

    def test_width_four_cents_is_wide(self):
        out = by_key(R.leg_rules(jl("fixture_legs.jsonl"), version=2))
        self.assertEqual(out[("2026-07-18", 900003, 105, 2)]["shadow_verdict"], "WIDE_QUOTE")

    def test_safest_rung_is_picked(self):
        out = by_key(R.leg_rules(jl("fixture_legs.jsonl"), version=2))
        self.assertTrue(out[("2026-07-18", 900003, 106, 2)]["pick"])
        self.assertEqual(out[("2026-07-18", 900003, 106, 3)]["shadow_verdict"], "SAFER_RUNG_PICKED")

    def test_no_reading_is_vetoed(self):
        out = by_key(R.leg_rules(jl("fixture_legs.jsonl"), version=2))
        self.assertEqual(out[("2026-07-18", 900001, 102, 2)]["shadow_verdict"], "VETO_NO_READING")

    def test_null_trend_untagged_in_v2_only(self):
        v1 = by_key(R.leg_rules(jl("fixture_legs.jsonl"), version=1))
        v2 = by_key(R.leg_rules(jl("fixture_legs.jsonl"), version=2))
        key = ("2026-09-12", 900010, 113, 2)
        self.assertIn("CSW_TREND_DOWN", v1[key]["tags"])
        self.assertNotIn("CSW_TREND_DOWN", v2[key]["tags"])

    def test_float_noise_does_not_decide_rank_in_v2(self):
        v1 = by_key(R.leg_rules(jl("fixture_legs.jsonl"), version=1))
        v2 = by_key(R.leg_rules(jl("fixture_legs.jsonl"), version=2))
        noisy, wide3 = ("2026-07-18", 900006, 114, 2), ("2026-07-18", 900005, 108, 2)
        self.assertGreater(v1[noisy]["rank"], v1[wide3]["rank"])
        self.assertLess(v2[noisy]["rank"], v2[wide3]["rank"])

    def test_live_ok_needs_protected_listing(self):
        rows = jl("fixture_legs.jsonl")
        self.assertFalse(any(r["live_ok"] for r in R.leg_rules(rows, version=2)))
        on = R.leg_rules(rows, params={"prot_listed": True}, version=2)
        self.assertEqual(sum(1 for r in on if r["live_ok"]), sum(1 for r in on if r["pick"]))

    def test_no_slate_without_pass_gets_a_rank(self):
        out = [r for r in R.leg_rules(jl("fixture_legs.jsonl"), version=2) if r["slate"] == "2026-08-01"]
        self.assertTrue(out)
        self.assertTrue(all(r["rank"] is None and not r["pick"] for r in out))


class TicketLint(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(T, "fixture_tickets.json")) as fh:
            self.obj = json.load(fh)

    def test_equals_jq_golden(self):
        self.assertEqual(R.lint_wave(self.obj), jl("golden_ticket_lint.jsonl"))

    def test_verdicts(self):
        got = {r["ticket_id"]: r["verdict"] for r in R.lint_wave(self.obj) if "ticket_id" in r}
        self.assertEqual(got["T1_clean"], "PASS")
        self.assertEqual(got["T2_not_prot_and_no_side"], "BLOCK")
        self.assertEqual(got["T5_same_game_dependent_budget_booked"], "WARN")
        self.assertEqual(got["T6_opposing_starters_info_only"], "PASS")

    def test_empty_wave(self):
        rows = R.lint_wave({})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["tickets"], 0)
        self.assertEqual(rows[0]["findings"], [])


if __name__ == "__main__":
    unittest.main()
