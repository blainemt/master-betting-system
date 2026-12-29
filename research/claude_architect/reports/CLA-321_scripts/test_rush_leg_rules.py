#!/usr/bin/env python3
"""Tests for rush_leg_rules.py (CLA-321).

NEVER EXECUTED in the runner that wrote it (python3 was refused there on
2026-12-27). Expected files in tests/ are outputs of the jq stages
s1_leg_tagger.jq and s2_ticket_audit.jq, which did run. A failing test is a
port bug unless the jq stage was changed afterwards.

Run from this folder:  python3 -m unittest test_rush_leg_rules -v
"""
import os
import unittest

import rush_leg_rules as R

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tests")
REPORTS = os.path.dirname(HERE)


def _strip(rows):
    out = []
    for r in rows:
        r = dict(r)
        r.pop("generated_at_utc", None)
        out.append(r)
    return out


class Buckets(unittest.TestCase):
    def test_cut_boundaries(self):
        self.assertEqual(R.eff_bucket(3.3099), "low")
        self.assertEqual(R.eff_bucket(3.31), "mid")
        self.assertEqual(R.eff_bucket(3.8299), "mid")
        self.assertEqual(R.eff_bucket(3.83), "high")

    def test_thin(self):
        self.assertEqual(R.eff_bucket(None), "thin")
        self.assertEqual(R.eff_bucket(3.9, 29), "thin")
        self.assertEqual(R.eff_bucket(3.9, 30), "high")
        self.assertEqual(R.eff_bucket(3.9, None), "thin")

    def test_cell_spread(self):
        self.assertEqual(R.cell("low", -0.5), "LD")
        self.assertEqual(R.cell("low", 0), "LN")
        self.assertEqual(R.cell("mid", -3), "ND")
        self.assertEqual(R.cell("thin", 3), "NN")

    def test_cell_null_spread_differs_by_stage(self):
        self.assertEqual(R.cell("mid", None), "NN")
        self.assertEqual(R.cell("mid", None, null_fav_is_dog=True), "ND")

    def test_script_side(self):
        self.assertEqual(R.script_side(None), "unknown")
        self.assertEqual(R.script_side(0), "notdog")
        self.assertEqual(R.script_side(-1), "dog")


class Tagger(unittest.TestCase):
    def test_fixture_matches_jq(self):
        feed = R.read_jsonl(os.path.join(T, "fixture_feed.jsonl"))
        exp = R.read_jsonl(os.path.join(T, "expected_tagger.jsonl"))
        got = _strip([R.tag_leg(r) for r in feed])
        self.assertEqual(len(got), 14)
        self.assertEqual(len(got), len(exp))
        for g, e in zip(got, exp):
            self.assertEqual(g, e, msg=e.get("player_name"))

    def test_actions_on_fixture(self):
        feed = R.read_jsonl(os.path.join(T, "fixture_feed.jsonl"))
        by = {r["player_name"]: R.tag_leg(r) for r in feed}
        self.assertEqual(by["Fixture LowDog"]["shadow_action"], "SWITCH_PLAYER")
        self.assertEqual(by["Fixture MidFav"]["shadow_action"], "ELIGIBLE")
        self.assertEqual(by["Fixture LightRole"]["shadow_action"], "RANK_DOWN")
        self.assertEqual(by["Fixture NullSpreadMid"]["script"], "unknown")
        self.assertEqual(by["Fixture NullSpreadMid"]["cell"], "NN")
        self.assertIn("ROLE_LIGHT", by["Fixture NullCarriesL4"]["flags"])
        self.assertIn("STUFF_VETO", by["Fixture StuffAtVeto"]["flags"])
        self.assertNotIn("SAME_GAME_NO_OVER", by["Fixture MidFav"]["forbidden_partners"])
        self.assertIn("SAME_GAME_NO_OVER", by["Fixture MidDog"]["forbidden_partners"])

    def test_every_row_is_shadow(self):
        feed = R.read_jsonl(os.path.join(T, "fixture_feed.jsonl"))
        for r in feed:
            t = R.tag_leg(r)
            self.assertEqual(t["mode"], "shadow")
            self.assertIs(t["promoted"], False)
            self.assertEqual(t["stake_change_usd"], 0)
            self.assertEqual(len(t), 26)

    @unittest.skipUnless(
        os.path.exists(os.path.join(REPORTS, "CLA-226_scripts", "shadow_nfl10_2026w16.jsonl"))
        and os.path.exists(os.path.join(HERE, "shadow_rush_rules_2026w16.jsonl")),
        "week 16 feed not on disk",
    )
    def test_shipped_week16_feed(self):
        feed = R.read_jsonl(os.path.join(REPORTS, "CLA-226_scripts", "shadow_nfl10_2026w16.jsonl"))
        exp = _strip(R.read_jsonl(os.path.join(HERE, "shadow_rush_rules_2026w16.jsonl")))
        got = _strip([R.tag_leg(r) for r in feed])
        self.assertEqual(len(got), 43)
        self.assertEqual(got, exp)


class Audit(unittest.TestCase):
    def setUp(self):
        self.rows = R.read_jsonl(os.path.join(T, "fixture_tickets.jsonl"))
        self.got = R.audit_tickets(self.rows)
        self.by = {a["combo"]: a for a in self.got}

    def test_fixture_matches_jq(self):
        exp = R.read_jsonl(os.path.join(T, "expected_audit.jsonl"))
        self.assertEqual(len(self.got), 16)
        self.assertEqual(len(self.got), len(exp))
        for g, e in zip(self.got, exp):
            self.assertEqual(g, e, msg=e.get("combo"))

    def test_ticket_without_rushing_leg_is_skipped(self):
        self.assertNotIn("FIX-T17", self.by)

    def test_standing_rule_failures(self):
        self.assertEqual(self.by["FIX-T01"]["flags"]["RUSH_YES_NOT_PROT"], 1)
        self.assertEqual(self.by["FIX-T02"]["flags"]["RUSH_NO_CEILING"], 1)
        self.assertEqual(self.by["FIX-T03"]["flags"]["NESTED_RUNG"], 1)
        self.assertEqual(self.by["FIX-T04"]["flags"]["BAND"], 1)
        for c in ("FIX-T01", "FIX-T02", "FIX-T03", "FIX-T04", "FIX-T16"):
            self.assertEqual(self.by[c]["audit_status"], "FAIL_STANDING_RULE")

    def test_shadow_warnings(self):
        self.assertEqual(self.by["FIX-T05"]["flags"]["ANTI_SCRIPT_PAIR"], 1)
        self.assertEqual(self.by["FIX-T05"]["flags"]["LD_CELL"], 1)
        self.assertEqual(self.by["FIX-T07"]["flags"]["DOG_RB_NO_OVER"], 1)
        self.assertEqual(self.by["FIX-T08"]["flags"]["MULTI_RUSH_FLOOR_GAME"], 1)
        for c in ("FIX-T05", "FIX-T07", "FIX-T08"):
            self.assertEqual(self.by[c]["audit_status"], "WARN_SHADOW")

    def test_pass_cases(self):
        self.assertEqual(self.by["FIX-T06"]["flags"]["ALIGNED_PAIR"], 2)
        self.assertEqual(self.by["FIX-T10"]["flags"]["IN_GAME"], 1)
        for c in ("FIX-T06", "FIX-T09", "FIX-T10", "FIX-T11"):
            self.assertEqual(self.by[c]["audit_status"], "PASS")

    def test_documented_edge_behaviours(self):
        # D1 prefix collision: Dan Dowling is read as Dan Dow.
        self.assertEqual(self.by["FIX-T12"]["yes_legs"][0]["player"], "Dan Dow")
        self.assertEqual(self.by["FIX-T12"]["yes_legs"][0]["cell"], "LN")
        # D2 suffix on the panel side only: no match.
        self.assertEqual(self.by["FIX-T13"]["yes_legs"][0]["cell"], "NA")
        # D4 null team on the rushing leg counts as an anti-script pair.
        self.assertEqual(self.by["FIX-T14"]["flags"]["ANTI_SCRIPT_PAIR"], 1)
        # D5 own-team moneyline NO is not counted.
        self.assertEqual(self.by["FIX-T15"]["flags"]["ANTI_SCRIPT_PAIR"], 0)
        self.assertEqual(self.by["FIX-T15"]["audit_status"], "PASS")
        # D3 two rungs on an unmatched player whose ledger strings differ.
        self.assertEqual(self.by["FIX-T16"]["flags"]["NESTED_RUNG"], 0)
        self.assertEqual(self.by["FIX-T16"]["flags"]["RUSH_NO_CEILING"], 2)
        # Quarterback leg: no panel row.
        self.assertEqual(self.by["FIX-T09"]["yes_legs"][0]["cell"], "NA")
        self.assertEqual(self.by["FIX-T09"]["yes_legs"][0]["eff"], "thin")

    def test_ticker_key_helper(self):
        self.assertEqual(R.player_key_from_ticker("KXNFLRSHYDS-26DEC21NEKC-KCPMAHOMES15-15"), "KCPMAHOMES15")
        self.assertIsNone(R.player_key_from_ticker(None))

    @unittest.skipUnless(
        os.path.exists(os.path.join(REPORTS, "CLA-217_scripts", "shadow_rows_placed_nfl.jsonl"))
        and os.path.exists(os.path.join(REPORTS, "CLA-312_scripts", "led_nfl.jsonl"))
        and os.path.exists(os.path.join(HERE, "rpg.jsonl"))
        and os.path.exists(os.path.join(HERE, "ticket_audit_placed.jsonl")),
        "placed-ticket inputs not on disk",
    )
    def test_shipped_placed_tickets(self):
        rows = (
            R.read_jsonl(os.path.join(REPORTS, "CLA-217_scripts", "shadow_rows_placed_nfl.jsonl"))
            + R.read_jsonl(os.path.join(REPORTS, "CLA-312_scripts", "led_nfl.jsonl"))
            + R.read_jsonl(os.path.join(HERE, "rpg.jsonl"))
        )
        exp = R.read_jsonl(os.path.join(HERE, "ticket_audit_placed.jsonl"))
        got = R.audit_tickets(rows)
        self.assertEqual(len(got), 17)
        self.assertEqual(got, exp)


if __name__ == "__main__":
    unittest.main()
